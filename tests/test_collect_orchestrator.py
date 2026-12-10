from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

import pytest
from motor.motor_asyncio import AsyncIOMotorClient

from app.config.settings import Settings
from collection.collect import run_collect
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
)
from connectors.registry import ConnectorRegistry
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import WatchDoc, WatchKeywords
from persistence.mongo import ensure_corpus_indexes


class _ScriptedConnector(Connector):
    def __init__(self, name: str, script: list[ConnectorResult], period="day", limit=1000):
        self.name = name
        self.markets = frozenset({"vn", "us", "cn"})
        self.tos_risk = "low"
        self.quota = QuotaSpec(unit="unit", limit=limit, period=period, requires_key=False)
        self.min_delay_seconds = 0.0
        self._script = list(script)
        self.calls: list[Query] = []

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        self.calls.append(query)
        if not self._script:
            return ConnectorResult()
        return self._script.pop(0)


@pytest.fixture
async def mongo_db():
    settings = Settings(_env_file=None)
    client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=2000)
    try:
        await client.admin.command("ping")
    except Exception as exc:
        client.close()
        pytest.skip(f"MongoDB not reachable: {exc}")
    db_name = f"test_collect_{uuid.uuid4().hex[:12]}"
    db = client[db_name]
    await ensure_corpus_indexes(db)
    yield db
    await client.drop_database(db_name)
    client.close()


async def _noop_sleep(_: float) -> None:
    return None


async def test_collect_fails_fast_when_salt_missing(mongo_db):
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT=None)
    job = await run_collect(settings, mongo_db, sleep_fn=_noop_sleep)
    assert job.status == "failed"
    assert job.error and "AUTHOR_HASH_SALT" in job.error


async def test_collect_isolates_connector_errors_retries_transient_and_records_quota(mongo_db):
    repo = CorpusRepository(mongo_db)
    await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["invoicing"]),
            sources=["good_conn", "flaky_conn", "auth_conn", "badq_conn"],
        )
    )
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    reg = ConnectorRegistry(settings)

    good = _ScriptedConnector(
        "good_conn",
        [
            ConnectorResult(
                items=[
                    ItemDraft(
                        platform="good_conn",
                        platform_item_id="i1",
                        kind="post",
                        url="https://example.com/1",
                        title="Pain",
                        text="Invoicing takes too long",
                        author_raw="alice",
                    )
                ],
                quota_used=3,
            )
        ],
    )
    # Fails twice transiently, succeeds on 3rd try (2 retries)
    flaky = _ScriptedConnector(
        "flaky_conn",
        [
            ConnectorResult(quota_used=1, error=ConnectorError("TRANSIENT", True, "timeout 1")),
            ConnectorResult(quota_used=1, error=ConnectorError("RATE_LIMITED", True, "429")),
            ConnectorResult(quota_used=1, items=[]),
        ],
    )
    auth_bad = _ScriptedConnector(
        "auth_conn",
        [ConnectorResult(quota_used=2, error=ConnectorError("AUTH", False, "bad key"))],
    )
    badq = _ScriptedConnector(
        "badq_conn",
        [ConnectorResult(quota_used=1, error=ConnectorError("BAD_QUERY", False, "syntax"))],
    )
    for c in (good, flaky, auth_bad, badq):
        reg.register(c)

    sleeps: list[float] = []

    async def capture_sleep(sec: float) -> None:
        sleeps.append(sec)

    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    job = await run_collect(
        settings, mongo_db, registry=reg, sleep_fn=capture_sleep, now_fn=lambda: now
    )

    # One connector failed -> partial (never failed)
    assert job.status == "partial"
    assert job.stats["good_conn"].new == 1
    assert len(flaky.calls) == 3
    assert sleeps == [2.0, 8.0]
    # Quota recorded even on AUTH error
    q_auth = await repo.get_quota_usage("auth_conn", "2026-12-10")
    assert q_auth is not None and q_auth.units_used == 2
    # BAD_QUERY must NOT increment consecutive_failures
    cur_badq = await mongo_db.cursors.find_one({"connector": "badq_conn"})
    assert cur_badq is None or cur_badq.get("consecutive_failures", 0) == 0


async def test_collect_does_not_advance_cursor_when_bulk_upsert_fails(mongo_db, monkeypatch):
    repo = CorpusRepository(mongo_db)
    await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["invoicing"]),
            sources=["good_conn"],
        )
    )
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    reg = ConnectorRegistry(settings)
    reg.register(
        _ScriptedConnector(
            "good_conn",
            [
                ConnectorResult(
                    items=[
                        ItemDraft(
                            platform="good_conn",
                            platform_item_id="i1",
                            kind="post",
                            url="https://example.com/1",
                            text="hello",
                        )
                    ],
                    quota_used=1,
                )
            ],
        )
    )

    async def boom(self, items: Any):
        raise RuntimeError("mongo write error")

    monkeypatch.setattr(CorpusRepository, "bulk_upsert_items", boom)
    job = await run_collect(settings, mongo_db, registry=reg, sleep_fn=_noop_sleep)
    assert job.status == "partial"
    assert await mongo_db.cursors.count_documents({"connector": "good_conn"}) == 0


async def test_collect_skips_paused_cursor_queries(mongo_db):
    repo = CorpusRepository(mongo_db)
    watch = await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["invoicing"]),
            sources=["c1"],
        )
    )
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    from collection.planner import make_query_key

    qk = make_query_key("c1", "us", "en", "invoicing")
    await mongo_db.cursors.insert_one(
        {
            "watch_id": watch.id,
            "connector": "c1",
            "query_key": qk,
            "consecutive_failures": 5,
            "paused_until": now + timedelta(days=3),
            "last_seen_ids": [],
        }
    )

    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    reg = ConnectorRegistry(settings)
    conn = _ScriptedConnector("c1", [ConnectorResult(quota_used=1)])
    reg.register(conn)

    job = await run_collect(
        settings, mongo_db, registry=reg, sleep_fn=_noop_sleep, now_fn=lambda: now
    )
    assert job.status == "done"
    assert len(conn.calls) == 0


async def test_collect_does_not_retry_with_zero_budget_or_falsely_mark_exhausted(mongo_db):
    repo = CorpusRepository(mongo_db)
    await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["invoicing"]),
            sources=["c1"],
        )
    )
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    # Daily limit=10 -> safety reserve 80% = 8; pre-used=7 -> remaining budget = 1
    await repo.increment_quota_usage("c1", "2026-12-10", units=7, calls=1)

    class _BudgetGuardedConnector(Connector):
        name = "c1"
        markets = frozenset({"us"})
        tos_risk = "low"
        quota = QuotaSpec(unit="unit", limit=10, period="day", requires_key=False)
        min_delay_seconds = 0.0

        def __init__(self) -> None:
            self.budgets_seen: list[int] = []

        async def collect(self, query: Query, budget: int) -> ConnectorResult:
            self.budgets_seen.append(budget)
            if budget <= 0:
                return ConnectorResult(
                    error=ConnectorError("QUOTA_EXHAUSTED", False, "budget <= 0")
                )
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, "timeout on last unit"),
            )

    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    reg = ConnectorRegistry(settings)
    conn = _BudgetGuardedConnector()
    reg.register(conn)

    sleeps: list[float] = []

    async def capture_sleep(sec: float) -> None:
        sleeps.append(sec)

    job = await run_collect(
        settings, mongo_db, registry=reg, sleep_fn=capture_sleep, now_fn=lambda: now
    )
    assert job.status == "partial"
    assert conn.budgets_seen == [1]
    assert sleeps == []
    q_doc = await repo.get_quota_usage("c1", "2026-12-10")
    assert q_doc is not None
    assert q_doc.units_used == 8
    assert q_doc.exhausted is False


async def test_collect_allocates_per_watch_budget_and_item_cap_across_multiple_watches(mongo_db):
    repo = CorpusRepository(mongo_db)
    w1 = await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["kw1", "kw2", "kw3"]),
            sources=["c1"],
        )
    )
    w2 = await repo.create_watch(
        WatchDoc(
            slug="w2",
            name="Watch 2",
            markets=["us"],
            keywords=WatchKeywords(en=["kw4"]),
            sources=["c1"],
        )
    )

    class _PerWatchConnector(Connector):
        name = "c1"
        markets = frozenset({"us"})
        tos_risk = "low"
        # Daily limit=10 -> 80% = 8 -> 2 watches -> budget=4 per watch
        quota = QuotaSpec(unit="unit", limit=10, period="day", requires_key=False)
        min_delay_seconds = 0.0

        def __init__(self) -> None:
            self.calls: list[tuple[str, str, int]] = []

        async def collect(self, query: Query, budget: int) -> ConnectorResult:
            self.calls.append((query.watch_id, query.text, budget))
            return ConnectorResult(
                items=[
                    ItemDraft(
                        platform="c1",
                        platform_item_id=f"{query.watch_id}:{query.text}",
                        kind="post",
                        url=f"https://example.com/{query.watch_id}/{query.text}",
                        text=f"Pain for {query.text}",
                    )
                ],
                quota_used=2,
            )

    settings = Settings(
        _env_file=None,
        AUTHOR_HASH_SALT="salt-abc",
        MAX_ITEMS_PER_CONNECTOR_RUN=2,
    )
    reg = ConnectorRegistry(settings)
    conn = _PerWatchConnector()
    reg.register(conn)

    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    job = await run_collect(
        settings, mongo_db, registry=reg, sleep_fn=_noop_sleep, now_fn=lambda: now
    )
    assert job.status == "done"
    # w1 gets budget=4 (runs kw1@4, kw2@2 -> budget 0 & items 0; skips kw3),
    # w2 ALSO gets its own budget=4 and max_items=2 (runs kw4@4)
    assert conn.calls == [
        (w1.id, "kw1", 4),
        (w1.id, "kw2", 2),
        (w2.id, "kw4", 4),
    ]
    assert job.stats["c1"].fetched == 3
    assert job.stats["c1"].quota_used == 6


async def test_collect_unknown_watch_slug_marks_job_failed(mongo_db):
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    job = await run_collect(
        settings, mongo_db, watch_slug="missing-watch", sleep_fn=_noop_sleep
    )
    assert job.status == "failed"
    assert job.error and "missing-watch" in job.error


async def test_collect_upstream_quota_exhausted_marks_exhausted_and_stops_queries(mongo_db):
    repo = CorpusRepository(mongo_db)
    await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["kw1", "kw2"]),
            sources=["c1"],
        )
    )
    await repo.create_watch(
        WatchDoc(
            slug="w2",
            name="Watch 2",
            markets=["us"],
            keywords=WatchKeywords(en=["kw3"]),
            sources=["c1"],
        )
    )

    # 1. Upstream QUOTA_EXHAUSTED (quota_used > 0) marks period exhausted and stops remaining queries
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    reg = ConnectorRegistry(settings)
    conn = _ScriptedConnector(
        "c1",
        [
            ConnectorResult(
                quota_used=100,
                error=ConnectorError("QUOTA_EXHAUSTED", False, "upstream quotaExceeded"),
            ),
            ConnectorResult(quota_used=100),
            ConnectorResult(quota_used=100),
        ],
    )
    reg.register(conn)

    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    job = await run_collect(
        settings, mongo_db, registry=reg, sleep_fn=_noop_sleep, now_fn=lambda: now
    )
    assert job.status == "partial"
    assert len(conn.calls) == 1
    q_doc = await repo.get_quota_usage("c1", "2026-12-10")
    assert q_doc is not None
    assert q_doc.exhausted is True

    # 2. Local QUOTA_EXHAUSTED (quota_used == 0) does NOT mark exhausted and skips only that watch
    reg2 = ConnectorRegistry(settings)
    conn2 = _ScriptedConnector(
        "c2",
        [
            ConnectorResult(
                quota_used=0,
                error=ConnectorError("QUOTA_EXHAUSTED", False, "local watch budget too small"),
            ),
            ConnectorResult(quota_used=5, items=[]),
        ],
    )
    reg2.register(conn2)
    # Create watches targeting c2
    await repo.create_watch(
        WatchDoc(
            slug="w3",
            name="Watch 3",
            markets=["us"],
            keywords=WatchKeywords(en=["kw1", "kw2"]),
            sources=["c2"],
        )
    )
    await repo.create_watch(
        WatchDoc(
            slug="w4",
            name="Watch 4",
            markets=["us"],
            keywords=WatchKeywords(en=["kw3"]),
            sources=["c2"],
        )
    )
    job2 = await run_collect(
        settings, mongo_db, registry=reg2, sleep_fn=_noop_sleep, now_fn=lambda: now
    )
    assert job2.status == "partial"
    # kw1 skipped w3 (so kw2 was skipped too), kw3 ran on w4
    assert [c.text for c in conn2.calls] == ["kw1", "kw3"]
    q_doc2 = await repo.get_quota_usage("c2", "2026-12-10")
    assert q_doc2 is not None
    assert q_doc2.exhausted is False


async def test_collect_v2ex_web_exhaustion_marks_web_not_v2ex(mongo_db, monkeypatch):
    import httpx
    from collection.quota import QuotaLedger, period_key
    from connectors.registry import build_default_registry
    from connectors.v2ex import V2exConnector
    from connectors.web_providers import WebProviderClient
    from persistence.models.documents import utcnow

    repo = CorpusRepository(mongo_db)
    await repo.create_watch(
        WatchDoc(
            slug="w-cn",
            name="Watch CN",
            markets=["cn"],
            keywords=WatchKeywords(zh=["记账", "预算"]),
            sources=["v2ex"],
        )
    )

    search_calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal search_calls
        search_calls += 1
        return httpx.Response(402, json={"error": "out of credits"})

    settings = Settings(
        _env_file=None,
        AUTHOR_HASH_SALT="salt-abc",
        WEB_SEARCH_PROVIDERS="serper",
        SERPER_API_KEY="serper-test",
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    ledger = QuotaLedger(repo, settings)
    reg = build_default_registry(settings, quota_ledger=ledger, active_watch_count=1)
    # Swap V2exConnector's provider http_client with our mock client
    v2ex_conn = reg.get("v2ex")
    assert isinstance(v2ex_conn, V2exConnector)
    v2ex_conn._providers = WebProviderClient(settings, http_client=client)
    v2ex_conn._http_client = client

    now = utcnow()
    job = await run_collect(
        settings, mongo_db, registry=reg, sleep_fn=_noop_sleep, now_fn=lambda: now
    )
    await client.aclose()

    assert job.status == "partial"
    # Only the first query hit search; second query stopped on break
    assert search_calls == 1
    month_pk = period_key("month", now)
    day_pk = period_key("day", now)
    assert month_pk is not None and day_pk is not None
    web_quota = await repo.get_quota_usage("web", month_pk)
    assert web_quota is not None
    assert web_quota.exhausted is True
    v2ex_quota = await repo.get_quota_usage("v2ex", day_pk)
    assert v2ex_quota is None or v2ex_quota.exhausted is False
