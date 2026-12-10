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
