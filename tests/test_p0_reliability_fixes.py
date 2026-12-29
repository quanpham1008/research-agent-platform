"""Regression tests for P0-3..P0-7: Apify dedup, cursor pagination, FinOps 30d window, 15m anomaly job, alert watch scope."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import pytest

from app.config.settings import Settings
from collection.alerts import evaluate_and_dispatch_alerts
from collection.collect import _run_connector_queries
from collection.planner import PlannedQuery
from collection.quota import QuotaLedger
from connectors.apify import ApifyConnector
from connectors.base import Connector, ConnectorResult, ItemDraft, Query, QuotaSpec
from governance.live_evaluator import evaluate_live_apps_finops
from jobs.scheduler import SCHEDULER_TIMEZONE, _scheduled_finops_anomaly_check, build_scheduler
from persistence.models.corpus import PersistentClusterDoc, WatchDoc
from persistence.models.studio_governance import ValidationExperimentDoc


async def test_apify_dedupes_prefixed_platform_item_id_in_last_seen_ids():
    dataset = [
        {"id": "fb-1", "url": "https://facebook.com/p/1", "text": "Already seen post"},
        {"id": "fb-2", "url": "https://facebook.com/p/2", "text": "Brand new post"},
    ]
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=dataset)))
    settings = Settings(_env_file=None, APIFY_TOKEN="tok", APIFY_ACTORS="apify~fb")
    conn = ApifyConnector(settings, http_client=client)
    res = await conn.collect(
        Query(
            watch_id="w1",
            text="test",
            lang="vi",
            market="vn",
            last_seen_ids=["apify~fb:fb-1"],
        ),
        budget=3,
    )
    await client.aclose()
    assert res.error is None
    assert [it.platform_item_id for it in res.items] == ["apify~fb:fb-2"]


async def test_collect_does_not_persist_backward_page_token_by_default():
    saved_cursors: list[dict[str, Any]] = []

    class _DummyConnector(Connector):
        name = "dummy"
        markets = frozenset({"us"})
        tos_risk = "low"
        quota = QuotaSpec("req", 100, "day")

        async def collect(self, query: Query, budget: int) -> ConnectorResult:
            return ConnectorResult(
                items=[
                    ItemDraft(
                        platform="dummy", platform_item_id="d1", kind="post",
                        url="https://example.com/1", text="Pain point text here",
                    )
                ],
                next_page_token="older_page_2",
                quota_used=1,
            )

    class _FakeRepo:
        async def get_cursor(self, *args, **kwargs):
            return None

        async def bulk_upsert_items(self, items):
            return len(items), 0

        async def save_cursor_success(self, *args, **kwargs):
            saved_cursors.append(kwargs)

        async def increment_quota_usage(self, *args, **kwargs):
            return None

    repo = _FakeRepo()
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-123")
    ledger = QuotaLedger(repo, settings)  # type: ignore[arg-type]
    pq = PlannedQuery(
        connector="dummy",
        query_key="qk1",
        query=Query(watch_id="w1", text="kw", lang="en", market="us"),
    )
    async def _noop_sleep(_s: float) -> None:
        return None

    await _run_connector_queries(
        _DummyConnector(),
        [pq],
        budget=10,
        repo=repo,  # type: ignore[arg-type]
        ledger=ledger,
        salt="salt-123",
        max_items=50,
        sleep_fn=_noop_sleep,
        now_fn=lambda: datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc),
    )
    assert len(saved_cursors) == 1
    assert saved_cursors[0]["page_token"] is None


async def test_alerts_unknown_watch_slug_returns_empty_instead_of_scanning_all():
    class _FakeCursor:
        def __init__(self, rows):
            self._rows = list(rows)

        def sort(self, *a, **kw):
            return self

        def limit(self, n):
            self._rows = self._rows[:n]
            return self

        def __aiter__(self):
            self._iter = iter(self._rows)
            return self

        async def __anext__(self):
            try:
                return next(self._iter)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _Coll:
        def __init__(self, rows):
            self.rows = rows

        async def find_one(self, flt):
            for r in self.rows:
                if all(r.get(k) == v for k, v in flt.items()):
                    return dict(r)
            return None

        def find(self, flt):
            return _FakeCursor(self.rows)

        async def insert_one(self, doc):
            self.rows.append(doc)
            return type("Res", (), {"inserted_id": "a1"})()

    watch = WatchDoc(id="w1", slug="real-watch", name="Real", markets=["vn"], active=True)
    cluster = PersistentClusterDoc(
        id="c1", watch_slug="real-watch", cluster_slug="sync", title="Sync",
        latest_score=85.0, latest_verdict="BUILD", unique_authors=20, platforms=["app_store"],
    )
    db = type(
        "DB",
        (),
        {
            "watches": _Coll([watch.model_dump(by_alias=True)]),
            "pain_clusters": _Coll([cluster.model_dump(by_alias=True)]),
            "cursors": _Coll([]),
            "quota_usage": _Coll([]),
            "alerts": _Coll([]),
        },
    )()
    alerts = await evaluate_and_dispatch_alerts(
        Settings(_env_file=None), db, watch_slug="does-not-exist"  # type: ignore[arg-type]
    )
    assert alerts == []


async def test_live_finops_checks_30d_revenue_before_killing_30d_app():
    now = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
    exp = ValidationExperimentDoc(
        id="e1", experiment_id="exp-1", app_id="so-chi", watch_slug="finance",
        cluster_slug="sync", segment="b2c", market="vn",
        started_at=now - timedelta(days=32), status="go",
    )

    class _Repo:
        async def list_experiments(self, **kw):
            return [exp]

        async def list_latest_finops_snapshots(self, **kw):
            return []

        async def save_finops_snapshot(self, doc):
            return doc

    class _PH:
        configured = True

        async def fetch_app_metrics(self, app_id, window_days=14):
            return {
                "status": "ok", "unique_visitors": 300, "tool_starts": 100,
                "tool_completions": 50, "ai_accepted": 45, "ai_overridden": 2,
                "share_exports": 10, "ai_cost_usd": 1.0, "tfvc_median_sec": 12.0,
            }

        async def fetch_15m_anomalies(self, app_id, **kw):
            return {"status": "ok", "app_id": app_id, "breached": False}

    class _SB:
        configured = True
        calls: list[int] = []

        async def fetch_revenue_summary(self, app_id, window_days=14):
            self.calls.append(window_days)
            if window_days == 14:
                return {"status": "ok", "paid_orders_count": 0, "net_usd": 0.0, "payment_fee_usd": 0.0}
            return {"status": "ok", "paid_orders_count": 6, "net_usd": 60.0, "payment_fee_usd": 0.3}

    sb = _SB()
    res = await evaluate_live_apps_finops(
        repo=_Repo(), ph_client=_PH(), sb_client=sb,  # type: ignore[arg-type]
        settings=Settings(_env_file=None), window_days=14, now=now,
    )
    assert 30 in sb.calls
    assert len(res.snapshots) == 1
    assert res.snapshots[0].status != "KILL"
    assert res.snapshots[0].paid_orders_count == 6


async def test_live_finops_skips_classification_when_30d_supabase_errors():
    now = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
    exp = ValidationExperimentDoc(
        id="e1", experiment_id="exp-1", app_id="so-chi", watch_slug="finance",
        cluster_slug="sync", segment="b2c", market="vn",
        started_at=now - timedelta(days=32), status="go",
    )
    saved_snapshots: list[Any] = []

    class _Repo:
        async def list_experiments(self, **kw):
            return [exp]

        async def list_latest_finops_snapshots(self, **kw):
            return []

        async def save_finops_snapshot(self, doc):
            saved_snapshots.append(doc)
            return doc

    class _PH:
        configured = True

        async def fetch_app_metrics(self, app_id, window_days=14):
            return {
                "status": "ok", "unique_visitors": 300, "tool_starts": 100,
                "tool_completions": 50, "ai_accepted": 45, "ai_overridden": 2,
                "share_exports": 10, "ai_cost_usd": 1.0, "tfvc_median_sec": 12.0,
            }

        async def fetch_15m_anomalies(self, app_id, **kw):
            return {"status": "ok", "app_id": app_id, "breached": False}

    class _SB:
        configured = True

        def __init__(self) -> None:
            self.calls: list[int] = []

        async def fetch_revenue_summary(self, app_id, window_days=14):
            self.calls.append(window_days)
            if window_days == 14:
                return {"status": "ok", "paid_orders_count": 0, "net_usd": 0.0, "payment_fee_usd": 0.0}
            return {"status": "error", "error": "http_503"}

    sb = _SB()
    res = await evaluate_live_apps_finops(
        repo=_Repo(), ph_client=_PH(), sb_client=sb,  # type: ignore[arg-type]
        settings=Settings(_env_file=None), window_days=14, now=now,
    )
    assert sb.calls == [14, 30]
    assert res.snapshots == []
    assert saved_snapshots == []
    assert any(
        err.get("app_id") == "so-chi" and "supabase_30d:http_503" in err.get("error", "")
        for err in res.errors
    )


def test_scheduler_registers_15m_finops_anomaly_job():
    sched = build_scheduler(Settings(_env_file=None))
    jobs = {j.id: j for j in sched.get_jobs()}
    assert "finops_anomaly_15m" in jobs
    fields = {f.name: str(f) for f in jobs["finops_anomaly_15m"].trigger.fields}
    assert fields["minute"] == "*/15"
    assert str(jobs["finops_anomaly_15m"].trigger.timezone) == SCHEDULER_TIMEZONE
    assert jobs["finops_anomaly_15m"].max_instances == 1


async def test_scheduled_finops_anomaly_check_skips_cleanly_when_posthog_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
):
    import jobs.scheduler as sched_mod

    db_called = False

    def fail_if_db_called(_settings):
        nonlocal db_called
        db_called = True
        raise AssertionError("get_db should not be called when PostHog is unconfigured")

    monkeypatch.setattr(sched_mod, "get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(sched_mod, "get_db", fail_if_db_called)

    await _scheduled_finops_anomaly_check()
    assert db_called is False
