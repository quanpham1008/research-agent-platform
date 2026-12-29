"""Tests for Task 5: FinOps Telegram Alerts, Governance REST API, Scheduler & /ui Portfolio Cockpit."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient
import httpx
import pytest
from pymongo.errors import DuplicateKeyError

from analysis.validation_gate import evaluate_validation_experiment
from app.config.settings import Settings
from app.main import app
from jobs.scheduler import SCHEDULER_TIMEZONE, _scheduled_finops_check, build_scheduler
from persistence.models.studio_governance import (
    FinopsSnapshotDoc,
    StudioPostmortemDoc,
    ValidationExperimentDoc,
)


class _FakeAlertsCollection:
    """In-memory Mongo alerts collection enforcing unique alert_key."""

    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    async def insert_one(self, doc: dict[str, Any]) -> Any:
        for existing in self.docs:
            if existing.get("alert_key") == doc.get("alert_key"):
                raise DuplicateKeyError("duplicate alert_key")
        stored = dict(doc)
        stored.setdefault("_id", f"alert-{len(self.docs) + 1}")
        self.docs.append(stored)
        return type("InsertRes", (), {"inserted_id": stored["_id"]})()

    async def find_one(self, flt: dict[str, Any]) -> dict[str, Any] | None:
        for d in self.docs:
            if all(d.get(k) == v for k, v in flt.items()):
                return dict(d)
        return None

    async def update_one(self, flt: dict[str, Any], upd: dict[str, Any], upsert: bool = False) -> None:
        for d in self.docs:
            if all(d.get(k) == v for k, v in flt.items()):
                d.update(upd.get("$set", {}))


class _FakeAlertDB:
    def __init__(self) -> None:
        self.alerts = _FakeAlertsCollection()


class _MemGovernanceRepo:
    """In-memory GovernanceRepository double for offline FastAPI tests."""

    def __init__(self, db: Any | None = None) -> None:
        self.db = db
        self.experiments: dict[str, ValidationExperimentDoc] = {}
        self.postmortems: list[StudioPostmortemDoc] = []
        self.snapshots: list[FinopsSnapshotDoc] = []

    async def upsert_experiment(self, doc: ValidationExperimentDoc) -> ValidationExperimentDoc:
        saved = doc.model_copy(deep=True)
        saved.id = saved.id or f"exp-{len(self.experiments) + 1}"
        self.experiments[saved.experiment_id] = saved
        return saved

    async def get_experiment(self, experiment_id: str) -> ValidationExperimentDoc | None:
        exp = self.experiments.get(experiment_id)
        return exp.model_copy(deep=True) if exp else None

    async def list_experiments(
        self,
        *,
        status: str | None = None,
        app_id: str | None = None,
        watch_slug: str | None = None,
        limit: int = 100,
    ) -> list[ValidationExperimentDoc]:
        items = list(self.experiments.values())
        if status is not None:
            items = [e for e in items if e.status == status]
        if app_id is not None:
            items = [e for e in items if e.app_id == app_id]
        if watch_slug is not None:
            items = [e for e in items if e.watch_slug == watch_slug]
        return items[:limit]

    async def insert_postmortem(self, doc: StudioPostmortemDoc) -> StudioPostmortemDoc:
        saved = doc.model_copy(deep=True)
        saved.id = f"pm-{len(self.postmortems) + 1}"
        self.postmortems.append(saved)
        return saved

    async def list_postmortems(
        self,
        *,
        app_id: str | None = None,
        outcome: str | None = None,
        watch_slug: str | None = None,
        limit: int = 200,
    ) -> list[StudioPostmortemDoc]:
        items = list(reversed(self.postmortems))
        if app_id is not None:
            items = [p for p in items if p.app_id == app_id]
        if outcome is not None:
            items = [p for p in items if p.outcome == outcome]
        if watch_slug is not None:
            items = [p for p in items if p.watch_slug == watch_slug]
        return items[:limit]

    async def save_finops_snapshot(self, doc: FinopsSnapshotDoc) -> FinopsSnapshotDoc:
        saved = doc.model_copy(deep=True)
        saved.id = f"snap-{len(self.snapshots) + 1}"
        self.snapshots.append(saved)
        return saved

    async def list_latest_finops_snapshots(self, *, limit: int = 20) -> list[FinopsSnapshotDoc]:
        seen: set[str] = set()
        out: list[FinopsSnapshotDoc] = []
        for snap in sorted(self.snapshots, key=lambda s: s.evaluated_at, reverse=True):
            if snap.app_id in seen:
                continue
            seen.add(snap.app_id)
            out.append(snap)
            if len(out) >= limit:
                break
        return out


# ---------------------------------------------------------------------------
# 1. FinOps & Validation Gate Telegram Alert Deduplication
# ---------------------------------------------------------------------------


async def test_finops_margin_breach_alert_deduplicated_same_iso_day():
    from collection.alerts import evaluate_and_dispatch_finops_alerts

    fake_db = _FakeAlertDB()
    tg_calls: list[dict[str, Any]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        tg_calls.append({"url": str(req.url), "body": req.content.decode("utf-8")})
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = Settings(
        _env_file=None,
        TELEGRAM_BOT_TOKEN="tg_secret_bot_token_123",
        TELEGRAM_CHAT_ID="chat-42",
        POSTHOG_PERSONAL_API_KEY="phx_secret_key_xyz",
        SUPABASE_SERVICE_READONLY_KEY="sb_secret_key_xyz",
    )
    snap = FinopsSnapshotDoc(
        app_id="tarot-vn",
        status="RE-ARCHITECT",
        gross_margin_pct=48.5,
        override_rate_pct=18.0,
        share_rate_pct=12.0,
        net_revenue_usd=120.0,
        ai_cost_usd=55.0,
        paid_orders_count=15,
        reasons=["gross_margin_below_60pct"],
    )
    now_morning = datetime(2026, 12, 19, 8, 15, tzinfo=timezone.utc)
    now_evening = datetime(2026, 12, 19, 20, 45, tzinfo=timezone.utc)

    first = await evaluate_and_dispatch_finops_alerts(
        settings, fake_db, [snap], now=now_morning, http_client=client  # type: ignore[arg-type]
    )
    second = await evaluate_and_dispatch_finops_alerts(
        settings, fake_db, [snap], now=now_evening, http_client=client  # type: ignore[arg-type]
    )
    await client.aclose()

    assert len(first) == 1
    assert first[0].alert_key == "finops_margin_breach:tarot-vn:2026-12-19"
    assert first[0].kind == "finops_margin_breach"
    assert first[0].severity == "high"
    assert first[0].delivered_channels == ["telegram"]
    assert len(second) == 0
    assert len(tg_calls) == 1

    # Ensure no secrets leak into alert message, payload, or Telegram message body
    serialized = f"{first[0].title} {first[0].message} {first[0].payload} {tg_calls[0]['body']}"
    assert "tg_secret_bot_token_123" not in serialized
    assert "phx_secret_key_xyz" not in serialized
    assert "sb_secret_key_xyz" not in serialized


async def test_finops_anomaly_15m_bucket_and_override_breach_deduplication():
    from collection.alerts import evaluate_and_dispatch_finops_alerts

    fake_db = _FakeAlertDB()
    tg_calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        tg_calls.append(req.content.decode("utf-8"))
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = Settings(
        _env_file=None,
        TELEGRAM_BOT_TOKEN="bot-tok",
        TELEGRAM_CHAT_ID="chat-42",
    )
    snap = FinopsSnapshotDoc(
        app_id="sleep-coach",
        status="RE-ARCHITECT",
        gross_margin_pct=72.0,
        override_rate_pct=41.5,
        share_rate_pct=5.0,
        net_revenue_usd=200.0,
        ai_cost_usd=20.0,
        paid_orders_count=20,
    )
    anomalies = [
        {
            "app_id": "sleep-coach",
            "breached": True,
            "app_hourly_cost_usd": 14.2,
            "anomalies": [
                {"type": "user_15m_spend", "distinct_id": "anon-1", "spend_usd": 0.92, "threshold_usd": 0.50}
            ],
        },
        {
            "app_id": "healthy-app",
            "breached": False,
            "app_hourly_cost_usd": 0.5,
            "anomalies": [],
        },
    ]

    t1 = datetime(2026, 12, 19, 10, 5, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 19, 10, 12, tzinfo=timezone.utc)  # Same 15m bucket (10:00) & same day
    t3 = datetime(2026, 12, 19, 10, 17, tzinfo=timezone.utc)  # Next 15m bucket (10:15), same day

    r1 = await evaluate_and_dispatch_finops_alerts(
        settings, fake_db, [snap], anomalies, now=t1, http_client=client  # type: ignore[arg-type]
    )
    r2 = await evaluate_and_dispatch_finops_alerts(
        settings, fake_db, [snap], anomalies, now=t2, http_client=client  # type: ignore[arg-type]
    )
    r3 = await evaluate_and_dispatch_finops_alerts(
        settings, fake_db, [snap], anomalies, now=t3, http_client=client  # type: ignore[arg-type]
    )
    await client.aclose()

    assert {a.alert_key for a in r1} == {
        "finops_anomaly:sleep-coach:2026-12-19T10:00",
        "finops_override_breach:sleep-coach:2026-12-19",
    }
    assert len(r2) == 0
    assert [a.alert_key for a in r3] == ["finops_anomaly:sleep-coach:2026-12-19T10:15"]
    assert len(tg_calls) == 3


async def test_weekly_studio_digest_formats_all_metrics_and_deduplicates():
    from collection.alerts import evaluate_and_dispatch_finops_alerts

    fake_db = _FakeAlertDB()
    tg_calls: list[str] = []

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: (tg_calls.append(req.content.decode("utf-8")), httpx.Response(200, json={"ok": True}))[1]
        )
    )
    settings = Settings(
        _env_file=None,
        TELEGRAM_BOT_TOKEN="bot-tok",
        TELEGRAM_CHAT_ID="chat-42",
    )
    snaps = [
        FinopsSnapshotDoc(
            app_id="tarot-vn",
            status="SCALE",
            gross_margin_pct=78.5,
            override_rate_pct=11.2,
            share_rate_pct=24.0,
            net_revenue_usd=450.0,
            ai_cost_usd=42.5,
            paid_orders_count=38,
        ),
        FinopsSnapshotDoc(
            app_id="focus-buddy",
            status="VALIDATING",
            gross_margin_pct=66.0,
            override_rate_pct=15.0,
            share_rate_pct=8.5,
            net_revenue_usd=60.0,
            ai_cost_usd=12.0,
            paid_orders_count=4,
        ),
    ]
    sunday = datetime(2026, 12, 20, 1, 0, tzinfo=timezone.utc)  # 08:00 Asia/Ho_Chi_Minh, ISO W51

    r1 = await evaluate_and_dispatch_finops_alerts(
        settings, fake_db, snaps, now=sunday, http_client=client, include_weekly_digest=True  # type: ignore[arg-type]
    )
    r2 = await evaluate_and_dispatch_finops_alerts(
        settings, fake_db, snaps, now=sunday, http_client=client, include_weekly_digest=True  # type: ignore[arg-type]
    )
    await client.aclose()

    assert len(r1) == 1
    digest = r1[0]
    assert digest.kind == "studio_weekly_digest"
    assert digest.severity == "info"
    assert digest.alert_key == "studio_weekly_digest:2026-W51"
    for token in ("tarot-vn", "SCALE", "38", "450.00", "42.50", "78.5", "11.2", "24.0", "focus-buddy", "VALIDATING"):
        assert token in digest.message
    assert len(r2) == 0
    assert len(tg_calls) == 1


async def test_validation_decision_alert_fires_only_on_go_or_kill_and_deduplicates():
    from collection.alerts import dispatch_validation_decision_alert

    fake_db = _FakeAlertDB()
    tg_calls: list[str] = []
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda req: (tg_calls.append(req.content.decode("utf-8")), httpx.Response(200, json={"ok": True}))[1]
        )
    )
    settings = Settings(_env_file=None, TELEGRAM_BOT_TOKEN="bot-tok", TELEGRAM_CHAT_ID="chat-42")
    now = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)

    exp_val = ValidationExperimentDoc(
        experiment_id="exp-val-1",
        app_id="tarot-vn",
        watch_slug="vn-healing",
        cluster_slug="tarot-overthinking",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=3),
        unique_visitors=200,
    )
    dec_val = evaluate_validation_experiment(exp_val, now=now)
    assert dec_val.status == "validating"
    assert await dispatch_validation_decision_alert(
        settings, fake_db, exp_val, dec_val, now=now, http_client=client  # type: ignore[arg-type]
    ) is None
    assert len(tg_calls) == 0

    exp_go = ValidationExperimentDoc(
        experiment_id="exp-go-1",
        app_id="tarot-vn",
        watch_slug="vn-healing",
        cluster_slug="tarot-overthinking",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=5),
        unique_visitors=600,
        cta_clicks=120,
        intent_conversions=48,
        paid_orders=8,
        revenue_usd=96.0,
    )
    dec_go = evaluate_validation_experiment(exp_go, now=now)
    assert dec_go.status == "go"
    a1 = await dispatch_validation_decision_alert(
        settings, fake_db, exp_go, dec_go, now=now, http_client=client  # type: ignore[arg-type]
    )
    a2 = await dispatch_validation_decision_alert(
        settings, fake_db, exp_go, dec_go, now=now, http_client=client  # type: ignore[arg-type]
    )
    await client.aclose()

    assert a1 is not None
    assert a1.alert_key == "validation_decision:exp-go-1:go"
    assert a1.kind == "validation_decision"
    assert a1.severity == "high"
    assert a2 is None
    assert len(tg_calls) == 1


# ---------------------------------------------------------------------------
# 2. Governance REST API CRUD & Evaluation
# ---------------------------------------------------------------------------


def test_governance_experiments_crud_and_evaluate():
    from app.api.governance import (
        get_governance_db,
        get_governance_repo,
        get_governance_settings,
    )

    fake_db = _FakeAlertDB()
    repo = _MemGovernanceRepo(db=fake_db)
    settings = Settings(_env_file=None)

    app.dependency_overrides[get_governance_repo] = lambda: repo
    app.dependency_overrides[get_governance_db] = lambda: fake_db
    app.dependency_overrides[get_governance_settings] = lambda: settings
    try:
        client = TestClient(app)

        # 1. Create B2C GO experiment
        go_payload = {
            "experiment_id": "exp-tarot-go",
            "app_id": "tarot-vn",
            "watch_slug": "vn-healing",
            "cluster_slug": "tarot-overthinking",
            "segment": "b2c",
            "market": "vn",
            "unique_visitors": 600,
            "cta_clicks": 120,
            "intent_conversions": 45,
            "paid_orders": 8,
            "revenue_usd": 80.0,
        }
        r_create = client.post("/api/governance/experiments", json=go_payload)
        assert r_create.status_code == 200
        assert r_create.json()["experiment_id"] == "exp-tarot-go"

        # 2. Create Vague Curiosity Trap KILL experiment
        kill_payload = {
            "experiment_id": "exp-curiosity-kill",
            "app_id": "horoscope-x",
            "watch_slug": "vn-healing",
            "cluster_slug": "horoscope-daily",
            "segment": "b2c",
            "market": "vn",
            "unique_visitors": 700,
            "cta_clicks": 140,  # 20% CTR
            "intent_conversions": 3,  # 0.43% intent < 1% -> trap!
            "paid_orders": 0,
        }
        assert client.post("/api/governance/experiments", json=kill_payload).status_code == 200

        # 3. Create low-traffic VALIDATING experiment
        val_payload = {
            "experiment_id": "exp-early-val",
            "app_id": "shift-pay",
            "watch_slug": "shift-work",
            "cluster_slug": "overtime-calc",
            "segment": "b2b",
            "market": "global",
            "unique_visitors": 120,
            "cta_clicks": 20,
            "intent_conversions": 5,
            "paid_orders": 0,
        }
        assert client.post("/api/governance/experiments", json=val_payload).status_code == 200

        # List all experiments
        r_list = client.get("/api/governance/experiments")
        assert r_list.status_code == 200
        assert len(r_list.json()) == 3

        # Evaluate each deterministically
        r_eval_go = client.post("/api/governance/experiments/exp-tarot-go/evaluate")
        assert r_eval_go.status_code == 200
        body_go = r_eval_go.json()
        assert body_go["decision"]["status"] == "go"
        assert body_go["experiment"]["status"] == "go"
        assert body_go["experiment"]["evaluated_at"] is not None

        r_eval_kill = client.post("/api/governance/experiments/exp-curiosity-kill/evaluate")
        assert r_eval_kill.status_code == 200
        body_kill = r_eval_kill.json()
        assert body_kill["decision"]["status"] == "kill"
        assert "vague_curiosity_trap" in body_kill["decision"]["reasons"]
        assert body_kill["experiment"]["status"] == "kill"

        r_eval_val = client.post("/api/governance/experiments/exp-early-val/evaluate")
        assert r_eval_val.status_code == 200
        assert r_eval_val.json()["decision"]["status"] == "validating"

        # Unknown experiment -> 404
        r_missing = client.post("/api/governance/experiments/does-not-exist/evaluate")
        assert r_missing.status_code == 404

        # Filter by status
        r_go_only = client.get("/api/governance/experiments?status=go")
        assert r_go_only.status_code == 200
        assert [e["experiment_id"] for e in r_go_only.json()] == ["exp-tarot-go"]

        # Alerts created for GO and KILL only (not VALIDATING)
        alert_keys = {d["alert_key"] for d in fake_db.alerts.docs}
        assert alert_keys == {
            "validation_decision:exp-tarot-go:go",
            "validation_decision:exp-curiosity-kill:kill",
        }
    finally:
        app.dependency_overrides.clear()


def test_governance_postmortems_create_and_list():
    from app.api.governance import (
        get_governance_db,
        get_governance_repo,
        get_governance_settings,
    )

    repo = _MemGovernanceRepo()
    app.dependency_overrides[get_governance_repo] = lambda: repo
    app.dependency_overrides[get_governance_db] = lambda: _FakeAlertDB()
    app.dependency_overrides[get_governance_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)

        r_pm1 = client.post(
            "/api/governance/postmortems",
            json={
                "app_id": "tarot-vn",
                "experiment_id": "exp-tarot-go",
                "watch_slug": "vn-healing",
                "cluster_slug": "tarot-overthinking",
                "outcome": "scale",
                "primary_failure_or_win_reason": "Strong organic TikTok VN share loop + 78% margin",
                "lessons": ["Keep 1-tap Zalo/TikTok share card", "Bundle 3-card pack at 49k VND"],
                "features_snapshot": {"odi": 0.85, "wtp": 0.9, "freq": 0.75},
            },
        )
        assert r_pm1.status_code == 200
        assert r_pm1.json()["app_id"] == "tarot-vn"
        assert r_pm1.json()["outcome"] == "scale"

        r_pm2 = client.post(
            "/api/governance/postmortems",
            json={
                "app_id": "horoscope-x",
                "watch_slug": "vn-healing",
                "cluster_slug": "horoscope-daily",
                "outcome": "kill",
                "primary_failure_or_win_reason": "High CTR but 0.4% intent conversion (curiosity trap)",
                "lessons": ["Avoid generic daily horoscope hooks"],
            },
        )
        assert r_pm2.status_code == 200

        r_all = client.get("/api/governance/postmortems")
        assert r_all.status_code == 200
        assert len(r_all.json()) == 2

        r_filtered = client.get("/api/governance/postmortems?app_id=tarot-vn")
        assert r_filtered.status_code == 200
        assert len(r_filtered.json()) == 1
        assert r_filtered.json()[0]["app_id"] == "tarot-vn"
    finally:
        app.dependency_overrides.clear()


def test_governance_finops_get_and_evaluate_unconfigured_and_manual_no_secrets():
    from app.api.governance import (
        get_governance_db,
        get_governance_repo,
        get_governance_settings,
    )

    fake_db = _FakeAlertDB()
    repo = _MemGovernanceRepo(db=fake_db)
    unconfigured_settings = Settings(_env_file=None)

    app.dependency_overrides[get_governance_repo] = lambda: repo
    app.dependency_overrides[get_governance_db] = lambda: fake_db
    app.dependency_overrides[get_governance_settings] = lambda: unconfigured_settings
    try:
        client = TestClient(app)

        # GET /api/governance/finops when unconfigured
        r_get = client.get("/api/governance/finops")
        assert r_get.status_code == 200
        data_get = r_get.json()
        assert data_get["configured"] is False
        assert data_get["snapshots"] == []

        # POST /api/governance/finops/evaluate with no manual metrics -> graceful unconfigured
        r_unconf = client.post("/api/governance/finops/evaluate", json={})
        assert r_unconf.status_code == 200
        body_unconf = r_unconf.json()
        assert body_unconf["status"] == "unconfigured"
        assert body_unconf["configured"] is False
        assert body_unconf["snapshots"] == []

        # POST /api/governance/finops/evaluate with manual metrics -> SCALE persisted
        r_manual = client.post(
            "/api/governance/finops/evaluate",
            json={
                "days_live": 20,
                "metrics": {
                    "app_id": "tarot-vn",
                    "paid_orders_count": 25,
                    "net_revenue_usd": 300.0,
                    "payment_fee_usd": 1.5,
                    "ai_cost_usd": 30.0,
                    "fixed_infra_usd": 5.0,
                    "unique_visitors": 900,
                    "tool_starts": 500,
                    "tool_completions": 400,
                    "ai_accepted": 350,
                    "ai_overridden": 30,
                    "share_exports": 90,
                    "tfvc_median_sec": 18.5,
                },
            },
        )
        assert r_manual.status_code == 200
        body_manual = r_manual.json()
        assert body_manual["status"] == "ok"
        assert body_manual["decision"]["status"] == "SCALE"
        assert body_manual["snapshot"]["app_id"] == "tarot-vn"

        # Now GET /api/governance/finops returns the saved snapshot
        r_get2 = client.get("/api/governance/finops")
        assert r_get2.status_code == 200
        assert len(r_get2.json()["snapshots"]) == 1
        assert r_get2.json()["snapshots"][0]["status"] == "SCALE"
    finally:
        app.dependency_overrides.clear()

    # Verify secret keys NEVER leak even when configured
    secret_settings = Settings(
        _env_file=None,
        POSTHOG_PROJECT_ID="12345",
        POSTHOG_PERSONAL_API_KEY="phx_super_secret_do_not_leak",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_READONLY_KEY="sb_super_secret_do_not_leak",
        TELEGRAM_BOT_TOKEN="tg_super_secret_do_not_leak",
    )
    app.dependency_overrides[get_governance_repo] = lambda: repo
    app.dependency_overrides[get_governance_db] = lambda: fake_db
    app.dependency_overrides[get_governance_settings] = lambda: secret_settings
    try:
        client = TestClient(app)
        r_get_sec = client.get("/api/governance/finops")
        assert r_get_sec.status_code == 200
        raw_text = r_get_sec.text
        assert r_get_sec.json()["configured"] is True
        assert "phx_super_secret_do_not_leak" not in raw_text
        assert "sb_super_secret_do_not_leak" not in raw_text
        assert "tg_super_secret_do_not_leak" not in raw_text
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# 3. Web UI /ui Portfolio FinOps & 14-Day Experiments Cockpit
# ---------------------------------------------------------------------------


def test_ui_renders_portfolio_finops_and_experiments_panel_without_regressions():
    client = TestClient(app)
    resp = client.get("/ui")
    assert resp.status_code == 200
    html = resp.text

    # Existing HITL shell assertions preserved
    assert "Research Agent Platform" in html
    assert "Hiệu chỉnh trọng số" in html
    assert 'data-screen="portfolio"' in html
    assert 'id="screen-portfolio"' in html
    assert "/static/dashboard/main.js" in html

    # Served ES modules carry API wiring for reviews and Studio Governance
    opps_js = client.get("/static/dashboard/screens/opportunities.js")
    portfolio_js = client.get("/static/dashboard/screens/portfolio.js")
    modals_js = client.get("/static/dashboard/modals.js")
    assert opps_js.status_code == 200 and "/api/reviews" in opps_js.text
    assert portfolio_js.status_code == 200
    assert "Thí nghiệm kiểm chứng 14 ngày" in portfolio_js.text
    assert "/api/governance/experiments" in portfolio_js.text
    assert "/api/governance/postmortems" in portfolio_js.text
    assert "/api/governance/finops" in portfolio_js.text
    assert modals_js.status_code == 200
    assert "/api/governance/finops/evaluate" in modals_js.text


# ---------------------------------------------------------------------------
# 4. Scheduler Jobs & Graceful Unconfigured Skip
# ---------------------------------------------------------------------------


def test_scheduler_registers_finops_hourly_and_weekly_digest():
    settings = Settings(
        _env_file=None,
        COLLECT_CRON="0 7 * * *",
        ANALYZE_CRON="0 6 * * 0",
    )
    sched = build_scheduler(settings)
    jobs = {j.id: j for j in sched.get_jobs()}

    assert set(jobs.keys()) == {
        "collect",
        "analyze",
        "finops_hourly",
        "finops_anomaly_15m",
        "studio_weekly_digest",
    }
    for job in jobs.values():
        assert str(job.trigger.timezone) == SCHEDULER_TIMEZONE
        assert job.max_instances == 1

    # Verify exact cron fields for finops_hourly (minute=15)
    hourly_fields = {f.name: str(f) for f in jobs["finops_hourly"].trigger.fields}
    assert hourly_fields["minute"] == "15"
    assert hourly_fields["hour"] == "*"

    # Verify exact cron fields for studio_weekly_digest (Sunday 08:00)
    digest_fields = {f.name: str(f) for f in jobs["studio_weekly_digest"].trigger.fields}
    assert digest_fields["day_of_week"] == "sun"
    assert digest_fields["hour"] == "8"
    assert digest_fields["minute"] == "0"


async def test_scheduled_finops_check_skips_cleanly_when_unconfigured(monkeypatch: pytest.MonkeyPatch):
    import jobs.scheduler as sched_mod

    db_called = False

    def fail_if_db_called(_settings):
        nonlocal db_called
        db_called = True
        raise AssertionError("get_db should not be called when PostHog & Supabase are unconfigured")

    monkeypatch.setattr(sched_mod, "get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(sched_mod, "get_db", fail_if_db_called)

    await _scheduled_finops_check()
    assert db_called is False


# ---------------------------------------------------------------------------
# 5. Final-Review Regressions (Packaging, Postmortem Calibration, Live FinOps,
#    Experiment started_at Preservation, and /ui XSS Hardening)
# ---------------------------------------------------------------------------


def test_dockerfile_and_pyproject_include_governance_package():
    from pathlib import Path
    import tomllib

    root = Path(__file__).resolve().parent.parent
    dockerfile_text = (root / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY governance ./governance" in dockerfile_text

    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    includes = pyproject["tool"]["setuptools"]["packages"]["find"]["include"]
    assert "governance*" in includes


def test_postmortem_auto_hydrates_features_snapshot_from_pain_clusters():
    from app.api.governance import (
        get_governance_db,
        get_governance_repo,
        get_governance_settings,
    )

    class _FakePainClustersCollection:
        def __init__(self, docs: list[dict[str, Any]]) -> None:
            self.docs = docs

        async def find_one(self, flt: dict[str, Any]) -> dict[str, Any] | None:
            for d in self.docs:
                if all(d.get(k) == v for k, v in flt.items()):
                    return dict(d)
            return None

    class _FakeDBWithClusters(_FakeAlertDB):
        def __init__(self) -> None:
            super().__init__()
            self.pain_clusters = _FakePainClustersCollection(
                [
                    {
                        "_id": "cluster-1",
                        "watch_slug": "vn-healing",
                        "cluster_slug": "tarot-overthinking",
                        "title": "Tarot Overthinking",
                        "latest_score": 82.0,
                        "feature_snapshot": {
                            "odi": 0.88,
                            "freq": 0.72,
                            "wtp": 0.95,
                            "trend": 0.80,
                            "feasibility": 0.85,
                        },
                    }
                ]
            )

    fake_db = _FakeDBWithClusters()
    repo = _MemGovernanceRepo(db=fake_db)
    app.dependency_overrides[get_governance_repo] = lambda: repo
    app.dependency_overrides[get_governance_db] = lambda: fake_db
    app.dependency_overrides[get_governance_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/governance/postmortems",
            json={
                "app_id": "tarot-vn",
                "watch_slug": "vn-healing",
                "cluster_slug": "tarot-overthinking",
                "outcome": "scale",
                "primary_failure_or_win_reason": "Organic share loop converted",
                "lessons": ["Keep 1-tap share card"],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["features_snapshot"] == {
            "odi": 0.88,
            "freq": 0.72,
            "wtp": 0.95,
            "trend": 0.80,
            "feasibility": 0.85,
        }
    finally:
        app.dependency_overrides.clear()


def test_reviews_calibrate_includes_persisted_postmortems_at_2x_weight():
    from analysis.calibration import calibrate_weights_from_reviews
    from app.api.reviews import get_review_repo
    from persistence.models.corpus import OpportunityReviewDoc

    class _FakeAsyncCursor:
        def __init__(self, docs: list[dict[str, Any]]) -> None:
            self._docs = list(docs)

        def sort(self, *_args: Any, **_kwargs: Any) -> "_FakeAsyncCursor":
            return self

        def limit(self, n: int) -> "_FakeAsyncCursor":
            self._docs = self._docs[:n]
            return self

        def __aiter__(self):
            self._iter = iter(self._docs)
            return self

        async def __anext__(self) -> dict[str, Any]:
            try:
                return dict(next(self._iter))
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _FakePostmortemsCollection:
        def __init__(self, docs: list[StudioPostmortemDoc]) -> None:
            self._docs = []
            for idx, d in enumerate(docs, start=1):
                raw = d.model_dump(by_alias=True, exclude={"id"})
                raw["_id"] = f"pm-{idx}"
                self._docs.append(raw)

        def find(self, flt: dict[str, Any]) -> _FakeAsyncCursor:
            matched = [d for d in self._docs if all(d.get(k) == v for k, v in flt.items())]
            return _FakeAsyncCursor(matched)

    class _FakeDBWithPostmortems:
        def __init__(self, pms: list[StudioPostmortemDoc]) -> None:
            self.studio_postmortems = _FakePostmortemsCollection(pms)

    reviews = [
        OpportunityReviewDoc(
            watch_slug="w1",
            cluster_slug="rev-pos-1",
            label="approve",
            feature_snapshot={"odi": 0.90, "freq": 0.50, "wtp": 0.40, "trend": 0.50, "feasibility": 0.60},
        ),
        OpportunityReviewDoc(
            watch_slug="w1",
            cluster_slug="rev-pos-2",
            label="approve",
            feature_snapshot={"odi": 0.85, "freq": 0.55, "wtp": 0.45, "trend": 0.50, "feasibility": 0.60},
        ),
        OpportunityReviewDoc(
            watch_slug="w1",
            cluster_slug="rev-neg-1",
            label="reject",
            feature_snapshot={"odi": 0.25, "freq": 0.50, "wtp": 0.50, "trend": 0.50, "feasibility": 0.60},
        ),
        OpportunityReviewDoc(
            watch_slug="w1",
            cluster_slug="rev-neg-2",
            label="reject",
            feature_snapshot={"odi": 0.30, "freq": 0.55, "wtp": 0.55, "trend": 0.50, "feasibility": 0.60},
        ),
    ]
    postmortems = [
        StudioPostmortemDoc(
            app_id="win-1",
            watch_slug="w1",
            cluster_slug="pm-win-1",
            outcome="scale",
            primary_failure_or_win_reason="High WTP",
            features_snapshot={"odi": 0.60, "freq": 0.55, "wtp": 0.98, "trend": 0.60, "feasibility": 0.70},
        ),
        StudioPostmortemDoc(
            app_id="win-2",
            watch_slug="w1",
            cluster_slug="pm-win-2",
            outcome="scale",
            primary_failure_or_win_reason="High WTP",
            features_snapshot={"odi": 0.55, "freq": 0.55, "wtp": 0.95, "trend": 0.60, "feasibility": 0.70},
        ),
        StudioPostmortemDoc(
            app_id="lose-1",
            watch_slug="w1",
            cluster_slug="pm-lose-1",
            outcome="kill",
            primary_failure_or_win_reason="No WTP",
            features_snapshot={"odi": 0.60, "freq": 0.55, "wtp": 0.10, "trend": 0.60, "feasibility": 0.70},
        ),
        StudioPostmortemDoc(
            app_id="lose-2",
            watch_slug="w1",
            cluster_slug="pm-lose-2",
            outcome="kill",
            primary_failure_or_win_reason="No WTP",
            features_snapshot={"odi": 0.55, "freq": 0.55, "wtp": 0.15, "trend": 0.60, "feasibility": 0.70},
        ),
    ]

    class _FakeReviewRepoWithDB:
        def __init__(self) -> None:
            self.db = _FakeDBWithPostmortems(postmortems)
            self.saved_cal = None

        async def list_opportunity_reviews(self, *, watch_slug=None, limit=500):
            return list(reviews)

        async def save_scoring_calibration(self, doc):
            doc.id = "cal-pm-1"
            self.saved_cal = doc
            return doc

    expected = calibrate_weights_from_reviews(reviews, postmortems=postmortems)
    assert expected.method == "logistic_regression"
    assert expected.sample_count == 8

    repo = _FakeReviewRepoWithDB()
    app.dependency_overrides[get_review_repo] = lambda: repo
    try:
        client = TestClient(app)
        resp = client.post("/api/reviews/calibrate")
        assert resp.status_code == 200
        body = resp.json()
        assert body["method"] == "logistic_regression"
        assert body["sample_count"] == 8
        assert body["approved_count"] == 4
        assert body["rejected_count"] == 4
        assert body["weights"] == expected.weights
    finally:
        app.dependency_overrides.clear()


def test_live_finops_skips_on_supabase_error_and_handles_posthog_only_mode(monkeypatch: pytest.MonkeyPatch):
    import app.api.governance as gov_api
    from app.api.governance import (
        get_governance_db,
        get_governance_repo,
        get_governance_settings,
    )
    from governance.posthog_client import PostHogFinopsClient
    from governance.supabase_finops_client import SupabaseFinopsClient

    fake_db = _FakeAlertDB()
    repo = _MemGovernanceRepo(db=fake_db)
    # Pre-seed an existing healthy SCALE snapshot for a 35-day-old app
    existing_snap = FinopsSnapshotDoc(
        app_id="healthy-app",
        status="SCALE",
        gross_margin_pct=82.0,
        override_rate_pct=8.0,
        share_rate_pct=20.0,
        net_revenue_usd=400.0,
        ai_cost_usd=25.0,
        paid_orders_count=35,
        reasons=["scale_thresholds_met"],
    )
    repo.snapshots.append(existing_snap)

    # Mock PostHog returning healthy metrics & no anomalies
    def ph_handler(request: httpx.Request) -> httpx.Response:
        body = request.content.decode("utf-8")
        if "INTERVAL 15 MINUTE" in body:
            return httpx.Response(200, json={"columns": ["distinct_id", "ip_hash", "spend_usd"], "results": []})
        if "INTERVAL 1 HOUR" in body:
            return httpx.Response(200, json={"columns": ["app_hourly_cost_usd"], "results": [[0.5]]})
        return httpx.Response(
            200,
            json={
                "columns": [
                    "unique_visitors",
                    "tool_starts",
                    "tool_completions",
                    "tfvc_median_sec",
                    "ai_accepted",
                    "ai_overridden",
                    "share_exports",
                    "ai_cost_usd",
                    "ai_generations_count",
                ],
                "results": [[600, 200, 120, 25.0, 100, 8, 20, 12.0, 140]],
            },
        )

    # Mock Supabase returning HTTP 503 outage
    def sb_503_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Upstream Supabase outage")

    ph_http = httpx.AsyncClient(transport=httpx.MockTransport(ph_handler))
    sb_http = httpx.AsyncClient(transport=httpx.MockTransport(sb_503_handler))

    settings = Settings(
        _env_file=None,
        POSTHOG_PROJECT_ID="proj-1",
        POSTHOG_PERSONAL_API_KEY="phx_secret",
        SUPABASE_URL="https://demo.supabase.co",
        SUPABASE_SERVICE_READONLY_KEY="sb_secret",
    )

    # Case 1: Supabase returns 503 -> must skip app, NOT overwrite SCALE with KILL, report error
    monkeypatch.setattr(
        gov_api,
        "_build_clients",
        lambda _s: (
            PostHogFinopsClient(
                host="https://us.posthog.com",
                project_id="proj-1",
                api_key="phx_secret",
                http_client=ph_http,
            ),
            SupabaseFinopsClient(
                url="https://demo.supabase.co",
                readonly_key="sb_secret",
                http_client=sb_http,
            ),
        ),
    )

    app.dependency_overrides[get_governance_repo] = lambda: repo
    app.dependency_overrides[get_governance_db] = lambda: fake_db
    app.dependency_overrides[get_governance_settings] = lambda: settings
    try:
        client = TestClient(app)
        r_err = client.post(
            "/api/governance/finops/evaluate",
            json={"app_ids": ["healthy-app"], "days_live": 35, "dispatch_alerts": False},
        )
        assert r_err.status_code == 200
        body_err = r_err.json()
        assert body_err["snapshots"] == []
        assert len(body_err["errors"]) == 1
        assert body_err["errors"][0]["app_id"] == "healthy-app"
        # Existing SCALE snapshot must remain untouched (no false KILL snapshot saved)
        assert len(repo.snapshots) == 1
        assert repo.snapshots[0].status == "SCALE"

        # Case 2: PostHog-only mode (Supabase unconfigured) on 35d app -> VALIDATING, not KILL/RE-ARCHITECT
        monkeypatch.setattr(
            gov_api,
            "_build_clients",
            lambda _s: (
                PostHogFinopsClient(
                    host="https://us.posthog.com",
                    project_id="proj-1",
                    api_key="phx_secret",
                    http_client=ph_http,
                ),
                SupabaseFinopsClient(url=None, readonly_key=None),
            ),
        )
        r_ph_only = client.post(
            "/api/governance/finops/evaluate",
            json={"app_ids": ["posthog-only-app"], "days_live": 35, "dispatch_alerts": False},
        )
        assert r_ph_only.status_code == 200
        body_ph = r_ph_only.json()
        assert body_ph["errors"] == []
        assert len(body_ph["snapshots"]) == 1
        assert body_ph["snapshots"][0]["app_id"] == "posthog-only-app"
        assert body_ph["snapshots"][0]["status"] == "VALIDATING"
    finally:
        app.dependency_overrides.clear()


def test_upsert_experiment_preserves_started_at_and_triggers_day14_window_expiry():
    from app.api.governance import (
        get_governance_db,
        get_governance_repo,
        get_governance_settings,
    )

    fake_db = _FakeAlertDB()
    repo = _MemGovernanceRepo(db=fake_db)
    app.dependency_overrides[get_governance_repo] = lambda: repo
    app.dependency_overrides[get_governance_db] = lambda: fake_db
    app.dependency_overrides[get_governance_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        fifteen_days_ago = (datetime.now(timezone.utc) - timedelta(days=15)).replace(microsecond=0)

        r_create = client.post(
            "/api/governance/experiments",
            json={
                "experiment_id": "exp-window-15d",
                "app_id": "slow-app",
                "watch_slug": "vn-healing",
                "cluster_slug": "slow-cluster",
                "segment": "b2c",
                "market": "vn",
                "started_at": fifteen_days_ago.isoformat(),
                "unique_visitors": 120,
                "cta_clicks": 10,
                "intent_conversions": 2,
                "paid_orders": 0,
            },
        )
        assert r_create.status_code == 200

        # Update metrics WITHOUT sending started_at (simulates /ui form update)
        r_update = client.post(
            "/api/governance/experiments",
            json={
                "experiment_id": "exp-window-15d",
                "app_id": "slow-app",
                "watch_slug": "vn-healing",
                "cluster_slug": "slow-cluster",
                "segment": "b2c",
                "market": "vn",
                "unique_visitors": 600,
                "cta_clicks": 60,  # 10% CTR (< 15% B2C)
                "intent_conversions": 20,  # 3.3% intent (not trap, < 6% B2C)
                "paid_orders": 0,
            },
        )
        assert r_update.status_code == 200
        updated_started = datetime.fromisoformat(r_update.json()["started_at"].replace("Z", "+00:00"))
        assert updated_started == fifteen_days_ago

        # Evaluate must now trigger Day-14 window_expired kill!
        r_eval = client.post("/api/governance/experiments/exp-window-15d/evaluate")
        assert r_eval.status_code == 200
        dec = r_eval.json()["decision"]
        assert dec["status"] == "kill"
        assert "window_expired" in dec["reasons"]
    finally:
        app.dependency_overrides.clear()


def test_ui_portfolio_uses_safe_data_attributes_without_inline_onclick_xss():
    client = TestClient(app)
    resp = client.get("/ui")
    assert resp.status_code == 200
    html = resp.text
    assert "onclick=" not in html.lower()

    portfolio_js = client.get("/static/dashboard/screens/portfolio.js").text
    main_js = client.get("/static/dashboard/main.js").text

    assert 'onclick="evaluateExperiment(' not in portfolio_js
    assert 'onclick="openPostmortemModal(' not in portfolio_js
    assert "data-experiment-id" in portfolio_js
    assert 'data-action="evaluate-experiment"' in portfolio_js
    assert 'data-action="open-postmortem"' in portfolio_js
    assert "addEventListener('click'" in main_js

