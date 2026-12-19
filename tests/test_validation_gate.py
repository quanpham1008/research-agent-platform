"""Tests for Studio Governance models, settings, and async Mongo repository."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from pymongo import ReturnDocument

from app.config.settings import Settings
from persistence.governance_repository import GovernanceRepository
from persistence.models.studio_governance import (
    FinopsSnapshotDoc,
    StudioPostmortemDoc,
    ValidationExperimentDoc,
)
from persistence.mongo import ensure_indexes


class _FakeAsyncCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, field: str, direction: int = 1):
        self._docs.sort(
            key=lambda d: (d.get(field) is not None, d.get(field)),
            reverse=(direction < 0),
        )
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return dict(next(self._iter))
        except StopIteration as exc:
            raise StopAsyncIteration from exc


class _FakeCollection:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []
        self.indexes: list[tuple[Any, dict[str, Any]]] = []
        self._seq = 0

    def _matches(self, doc: dict[str, Any], flt: dict[str, Any]) -> bool:
        for k, v in flt.items():
            if doc.get(k) != v:
                return False
        return True

    async def create_index(self, keys: Any, **kwargs: Any) -> str:
        self.indexes.append((keys, kwargs))
        return "idx"

    async def insert_one(self, doc: dict[str, Any]):
        self._seq += 1
        d = dict(doc)
        d.setdefault("_id", f"507f1f77bcf86cd7994391{self._seq:02d}")
        self.docs.append(d)
        return type("InsertRes", (), {"inserted_id": d["_id"]})()

    async def find_one(self, flt: dict[str, Any]):
        for d in self.docs:
            if self._matches(d, flt):
                return dict(d)
        return None

    async def find_one_and_update(
        self,
        flt: dict[str, Any],
        update: dict[str, Any],
        *,
        upsert: bool = False,
        return_document: ReturnDocument = ReturnDocument.BEFORE,
    ):
        for d in self.docs:
            if self._matches(d, flt):
                before = dict(d)
                if "$set" in update:
                    d.update(update["$set"])
                return dict(d) if return_document == ReturnDocument.AFTER else before
        if upsert:
            self._seq += 1
            new_doc = dict(flt)
            if "$setOnInsert" in update:
                new_doc.update(update["$setOnInsert"])
            if "$set" in update:
                new_doc.update(update["$set"])
            new_doc.setdefault("_id", f"507f1f77bcf86cd7994391{self._seq:02d}")
            self.docs.append(new_doc)
            return dict(new_doc) if return_document == ReturnDocument.AFTER else None
        return None

    def find(self, flt: dict[str, Any]):
        return _FakeAsyncCursor([d for d in self.docs if self._matches(d, flt)])


class _FakeDB:
    def __init__(self) -> None:
        self._collections: dict[str, _FakeCollection] = {}

    def __getattr__(self, name: str) -> _FakeCollection:
        if name.startswith("_"):
            raise AttributeError(name)
        if name not in self._collections:
            self._collections[name] = _FakeCollection()
        return self._collections[name]


def test_settings_defaults_and_governance_models():
    s = Settings(_env_file=None)
    assert s.llm_extract_batch_size == 8
    assert s.llm_extract_max_tokens == 3000
    assert s.finops_anomaly_user_usd_15m == 0.50
    assert s.finops_anomaly_app_usd_1h == 10.0
    assert s.posthog_host is None
    assert s.posthog_project_id is None
    assert s.posthog_personal_api_key is None
    assert s.supabase_url is None
    assert s.supabase_readonly_key is None

    exp = ValidationExperimentDoc(
        experiment_id="exp-tarot-vn-1",
        app_id="tarot-calm",
        watch_slug="vn-healing-wellness",
        cluster_slug="tarot-overthinking",
        segment="b2c",
        market="vn",
    )
    assert exp.status == "validating"
    assert exp.window_days == 14
    assert exp.unique_visitors == 0
    assert exp.cta_clicks == 0
    assert exp.intent_conversions == 0
    assert exp.paid_orders == 0
    assert exp.revenue_usd == 0.0
    assert exp.decision_reasons == []

    pm = StudioPostmortemDoc(
        app_id="tarot-calm",
        experiment_id="exp-tarot-vn-1",
        watch_slug="vn-healing-wellness",
        cluster_slug="tarot-overthinking",
        outcome="scale",
        primary_failure_or_win_reason="Strong repeat ritual share loop",
        lessons=["Keep onboarding under 30s"],
        features_snapshot={"pain": 85.0, "monetization": 72.0},
    )
    assert pm.outcome == "scale"
    assert pm.lessons == ["Keep onboarding under 30s"]

    snap = FinopsSnapshotDoc(app_id="tarot-calm")
    assert snap.status == "VALIDATING"
    assert snap.gross_margin_pct == 0.0
    assert snap.reasons == []


def test_settings_supabase_readonly_key_aliases(monkeypatch):
    monkeypatch.delenv("SUPABASE_SERVICE_READONLY_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_READONLY_KEY", raising=False)
    assert Settings(_env_file=None).supabase_readonly_key is None

    monkeypatch.setenv("SUPABASE_SERVICE_READONLY_KEY", "svc-readonly-key")
    assert Settings(_env_file=None).supabase_readonly_key == "svc-readonly-key"

    monkeypatch.delenv("SUPABASE_SERVICE_READONLY_KEY", raising=False)
    monkeypatch.setenv("SUPABASE_READONLY_KEY", "alt-readonly-key")
    assert Settings(_env_file=None).supabase_readonly_key == "alt-readonly-key"


async def test_governance_repository_ensure_indexes_and_mongo_wiring():
    db = _FakeDB()
    await ensure_indexes(db)

    exp_indexes = db.validation_experiments.indexes
    assert any(
        keys == "experiment_id" and kwargs.get("unique") is True
        for keys, kwargs in exp_indexes
    )

    pm_indexes = db.studio_postmortems.indexes
    assert len(pm_indexes) >= 2

    finops_indexes = db.finops_snapshots.indexes
    assert any(
        keys == [("app_id", 1), ("evaluated_at", -1)] for keys, _ in finops_indexes
    )


async def test_governance_repository_experiments_crud():
    db = _FakeDB()
    repo = GovernanceRepository(db)
    t1 = datetime(2026, 12, 1, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 5, tzinfo=timezone.utc)

    exp1 = ValidationExperimentDoc(
        experiment_id="exp-1",
        app_id="app-a",
        watch_slug="w1",
        cluster_slug="c1",
        segment="b2c",
        market="vn",
        started_at=t1,
    )
    saved1 = await repo.upsert_experiment(exp1)
    assert saved1.id is not None
    assert saved1.experiment_id == "exp-1"
    assert saved1.unique_visitors == 0

    # Upsert update on same experiment_id should not duplicate
    exp1_updated = saved1.model_copy(
        update={"unique_visitors": 650, "cta_clicks": 120, "status": "go"}
    )
    updated = await repo.upsert_experiment(exp1_updated)
    assert updated.unique_visitors == 650
    assert updated.status == "go"
    assert len(db.validation_experiments.docs) == 1

    exp2 = ValidationExperimentDoc(
        experiment_id="exp-2",
        app_id="app-b",
        watch_slug="w2",
        cluster_slug="c2",
        segment="b2b",
        market="global",
        started_at=t2,
    )
    await repo.upsert_experiment(exp2)

    fetched = await repo.get_experiment("exp-1")
    assert fetched is not None
    assert fetched.status == "go"
    assert await repo.get_experiment("missing") is None

    all_exps = await repo.list_experiments()
    assert [e.experiment_id for e in all_exps] == ["exp-2", "exp-1"]

    go_only = await repo.list_experiments(status="go")
    assert [e.experiment_id for e in go_only] == ["exp-1"]

    app_b_only = await repo.list_experiments(app_id="app-b")
    assert [e.experiment_id for e in app_b_only] == ["exp-2"]


async def test_governance_repository_postmortems_crud():
    db = _FakeDB()
    repo = GovernanceRepository(db)
    t1 = datetime(2026, 12, 1, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 10, tzinfo=timezone.utc)

    pm1 = await repo.insert_postmortem(
        StudioPostmortemDoc(
            app_id="app-a",
            experiment_id="exp-1",
            watch_slug="w1",
            cluster_slug="c1",
            outcome="kill",
            primary_failure_or_win_reason="Low intent conversion",
            created_at=t1,
        )
    )
    pm2 = await repo.insert_postmortem(
        StudioPostmortemDoc(
            app_id="app-b",
            experiment_id="exp-2",
            watch_slug="w2",
            cluster_slug="c2",
            outcome="scale",
            primary_failure_or_win_reason="High retention and gross margin",
            created_at=t2,
        )
    )
    assert pm1.id is not None
    assert pm2.id is not None

    all_pms = await repo.list_postmortems()
    assert [p.app_id for p in all_pms] == ["app-b", "app-a"]

    scale_only = await repo.list_postmortems(outcome="scale")
    assert [p.app_id for p in scale_only] == ["app-b"]

    app_a_only = await repo.list_postmortems(app_id="app-a")
    assert [p.app_id for p in app_a_only] == ["app-a"]


async def test_governance_repository_finops_snapshots_latest_per_app():
    db = _FakeDB()
    repo = GovernanceRepository(db)
    base = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)

    await repo.save_finops_snapshot(
        FinopsSnapshotDoc(
            app_id="app-a",
            status="VALIDATING",
            gross_margin_pct=50.0,
            evaluated_at=base,
        )
    )
    await repo.save_finops_snapshot(
        FinopsSnapshotDoc(
            app_id="app-a",
            status="SCALE",
            gross_margin_pct=78.5,
            paid_orders_count=25,
            evaluated_at=base + timedelta(hours=6),
        )
    )
    await repo.save_finops_snapshot(
        FinopsSnapshotDoc(
            app_id="app-b",
            status="RE-ARCHITECT",
            gross_margin_pct=42.0,
            evaluated_at=base + timedelta(hours=3),
        )
    )
    await repo.save_finops_snapshot(
        FinopsSnapshotDoc(
            app_id="app-c",
            status="KILL",
            gross_margin_pct=0.0,
            evaluated_at=base + timedelta(hours=1),
        )
    )

    latest = await repo.list_latest_finops_snapshots(limit=10)
    assert [s.app_id for s in latest] == ["app-a", "app-b", "app-c"]
    assert latest[0].status == "SCALE"
    assert latest[0].gross_margin_pct == 78.5
    assert latest[0].paid_orders_count == 25

    limited = await repo.list_latest_finops_snapshots(limit=2)
    assert [s.app_id for s in limited] == ["app-a", "app-b"]


# ---------------------------------------------------------------------------
# Task 2: 14-Day Validation Gate Evaluator & Postmortem 2.0x Calibration Loop
# ---------------------------------------------------------------------------


def test_b2c_vague_curiosity_trap_kills_immediately():
    from analysis.validation_gate import evaluate_validation_experiment

    now = datetime(2026, 12, 19, tzinfo=timezone.utc)
    exp = ValidationExperimentDoc(
        experiment_id="exp-trap",
        app_id="app-trap",
        watch_slug="w",
        cluster_slug="c",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=5),
        unique_visitors=600,
        cta_clicks=120,  # 20% CTR
        intent_conversions=3,  # 0.5% intent -> Vague Curiosity Trap!
        paid_orders=0,
    )
    decision = evaluate_validation_experiment(exp, now=now)
    assert decision.status == "kill"
    assert "vague_curiosity_trap" in decision.reasons
    assert decision.ctr == 120 / 600
    assert decision.intent_rate == 3 / 600
    assert decision.presell_rate == 0.0


def test_b2b_and_b2c_go_and_day14_kill_rules():
    from analysis.validation_gate import evaluate_validation_experiment

    now = datetime(2026, 12, 19, tzinfo=timezone.utc)
    b2b_go = ValidationExperimentDoc(
        experiment_id="exp-b2b",
        app_id="util-1",
        watch_slug="w",
        cluster_slug="c",
        segment="b2b",
        market="global",
        started_at=now - timedelta(days=8),
        unique_visitors=500,
        cta_clicks=50,  # 10% >= 8%
        intent_conversions=20,  # 4% >= 3%
        paid_orders=8,  # 1.6% >= 1.5%
    )
    assert evaluate_validation_experiment(b2b_go, now=now).status == "go"

    # B2B GO via paid_orders >= 3 even if presell_rate < 1.5%
    b2b_go_orders = ValidationExperimentDoc(
        experiment_id="exp-b2b-orders",
        app_id="util-2",
        watch_slug="w",
        cluster_slug="c",
        segment="b2b",
        market="global",
        started_at=now - timedelta(days=6),
        unique_visitors=1000,
        cta_clicks=80,  # 8% >= 8%
        intent_conversions=30,  # 3% >= 3%
        paid_orders=3,  # 0.3% < 1.5%, but paid_orders >= 3
    )
    assert evaluate_validation_experiment(b2b_go_orders, now=now).status == "go"

    # B2C GO via presell_rate >= 1%
    b2c_go_rate = ValidationExperimentDoc(
        experiment_id="exp-b2c-rate",
        app_id="b2c-1",
        watch_slug="w",
        cluster_slug="c",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=7),
        unique_visitors=500,
        cta_clicks=80,  # 16% >= 15%
        intent_conversions=35,  # 7% >= 6%
        paid_orders=5,  # 1.0% >= 1%
    )
    assert evaluate_validation_experiment(b2c_go_rate, now=now).status == "go"

    # B2C GO via paid_orders >= 5 even if presell_rate < 1%
    b2c_go_orders = ValidationExperimentDoc(
        experiment_id="exp-b2c-orders",
        app_id="b2c-orders",
        watch_slug="w",
        cluster_slug="c",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=7),
        unique_visitors=1000,
        cta_clicks=150,  # 15% >= 15%
        intent_conversions=60,  # 6% >= 6%
        paid_orders=5,  # 0.5% < 1%, but paid_orders >= 5
    )
    assert evaluate_validation_experiment(b2c_go_orders, now=now).status == "go"

    # Day-14 expired fail -> KILL with window_expired and unmet metric reasons
    expired_fail = ValidationExperimentDoc(
        experiment_id="exp-fail",
        app_id="b2c-2",
        watch_slug="w",
        cluster_slug="c",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=15),
        unique_visitors=800,
        cta_clicks=90,  # 11.25% < 15%
        intent_conversions=30,  # 3.75% < 6%
        paid_orders=0,
    )
    dec = evaluate_validation_experiment(expired_fail, now=now)
    assert dec.status == "kill"
    assert "window_expired" in dec.reasons
    assert "ctr_below_threshold" in dec.reasons
    assert "intent_rate_below_threshold" in dec.reasons
    assert "presell_below_threshold" in dec.reasons


def test_validation_gate_insufficient_sample_zero_visitors_and_naive_datetimes():
    from analysis.validation_gate import evaluate_validation_experiment

    now = datetime(2026, 12, 19, tzinfo=timezone.utc)

    # Zero visitors -> safe division, stays validating
    zero_exp = ValidationExperimentDoc(
        experiment_id="exp-zero",
        app_id="app-zero",
        watch_slug="w",
        cluster_slug="c",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=2),
        unique_visitors=0,
        cta_clicks=0,
        intent_conversions=0,
        paid_orders=0,
    )
    zero_dec = evaluate_validation_experiment(zero_exp, now=now)
    assert zero_dec.status == "validating"
    assert zero_dec.ctr == 0.0
    assert zero_dec.intent_rate == 0.0
    assert zero_dec.presell_rate == 0.0
    assert "insufficient_sample" in zero_dec.reasons

    # < 500 visitors inside window stays validating even if CTR/intent look bad
    small_exp = ValidationExperimentDoc(
        experiment_id="exp-small",
        app_id="app-small",
        watch_slug="w",
        cluster_slug="c",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=5),
        unique_visitors=499,
        cta_clicks=100,
        intent_conversions=1,
        paid_orders=0,
    )
    small_dec = evaluate_validation_experiment(small_exp, now=now)
    assert small_dec.status == "validating"
    assert "insufficient_sample" in small_dec.reasons

    # < 500 visitors after window expires -> validating with insufficient_sample_after_window
    small_after = small_exp.model_copy(
        update={"started_at": now - timedelta(days=16)}
    )
    small_after_dec = evaluate_validation_experiment(small_after, now=now)
    assert small_after_dec.status == "validating"
    assert "insufficient_sample_after_window" in small_after_dec.reasons

    # Naive started_at vs aware now should not raise TypeError
    naive_exp = ValidationExperimentDoc(
        experiment_id="exp-naive",
        app_id="app-naive",
        watch_slug="w",
        cluster_slug="c",
        segment="b2b",
        market="global",
        started_at=datetime(2026, 12, 10),  # naive
        unique_visitors=600,
        cta_clicks=40,  # 6.67% < 8%
        intent_conversions=20,  # 3.33% >= 3%
        paid_orders=1,
    )
    naive_dec = evaluate_validation_experiment(naive_exp, now=now)
    assert naive_dec.status == "validating"


def test_postmortems_receive_double_sample_weight_in_calibration():
    from analysis.calibration import build_calibration_training_samples

    pm_scale = StudioPostmortemDoc(
        app_id="tarot-calm",
        experiment_id="exp-1",
        watch_slug="w",
        cluster_slug="c",
        outcome="scale",
        primary_failure_or_win_reason="Strong VietQR conversion",
        features_snapshot={
            "pain": 80.0,
            "frequency": 75.0,
            "monetization": 85.0,
            "market": 70.0,
            "competition_gap": 80.0,
            "growth": 90.0,
        },
    )
    pm_kill = StudioPostmortemDoc(
        app_id="tarot-flop",
        experiment_id="exp-2",
        watch_slug="w",
        cluster_slug="c2",
        outcome="kill",
        primary_failure_or_win_reason="No willingness to pay",
        features_snapshot={
            "odi": 0.40,
            "freq": 0.50,
            "wtp": 0.20,
            "trend": 0.30,
            "feasibility": 0.60,
        },
    )
    pm_pivot = StudioPostmortemDoc(
        app_id="tarot-pivot",
        experiment_id="exp-3",
        watch_slug="w",
        cluster_slug="c3",
        outcome="pivot",
        primary_failure_or_win_reason="Needs B2B angle",
        features_snapshot={
            "odi": 0.60,
            "freq": 0.60,
            "wtp": 0.50,
            "trend": 0.50,
            "feasibility": 0.60,
        },
    )

    samples = build_calibration_training_samples(
        reviews=[], postmortems=[pm_scale, pm_kill, pm_pivot]
    )
    assert len(samples) == 2
    assert samples[0]["label"] == 1
    assert samples[0]["weight"] == 2.0
    assert samples[0]["source"] == "postmortem"
    assert samples[0]["features"]["odi"] == 0.80
    assert samples[0]["features"]["freq"] == 0.75
    assert samples[0]["features"]["wtp"] == 0.85
    assert samples[0]["features"]["trend"] == 0.90
    assert samples[0]["features"]["feasibility"] == 0.75

    assert samples[1]["label"] == 0
    assert samples[1]["weight"] == 2.0
    assert samples[1]["source"] == "postmortem"


def test_fit_calibrated_weights_postmortems_shift_weights_more_than_equal_reviews():
    from analysis.calibration import (
        calibrate_weights_from_reviews,
        fit_calibrated_weights,
    )
    from persistence.models.corpus import OpportunityReviewDoc

    assert fit_calibrated_weights is calibrate_weights_from_reviews

    # Base reviews: WTP predicts approve, trend is constant
    base_reviews = []
    for i in range(4):
        base_reviews.append(
            OpportunityReviewDoc(
                watch_slug="w",
                cluster_slug=f"rev-pos-{i}",
                label="approve",
                feature_snapshot={
                    "odi": 0.60,
                    "freq": 0.50,
                    "wtp": 0.95,
                    "trend": 0.50,
                    "feasibility": 0.60,
                },
            )
        )
        base_reviews.append(
            OpportunityReviewDoc(
                watch_slug="w",
                cluster_slug=f"rev-neg-{i}",
                label="reject",
                feature_snapshot={
                    "odi": 0.60,
                    "freq": 0.50,
                    "wtp": 0.10,
                    "trend": 0.50,
                    "feasibility": 0.60,
                },
            )
        )

    # Extra signal: trend strongly predicts scale/approve, while wtp is constant
    trend_pos_snap = {
        "odi": 0.60,
        "freq": 0.50,
        "wtp": 0.50,
        "trend": 0.98,
        "feasibility": 0.60,
    }
    trend_neg_snap = {
        "odi": 0.60,
        "freq": 0.50,
        "wtp": 0.50,
        "trend": 0.05,
        "feasibility": 0.60,
    }

    extra_reviews = [
        OpportunityReviewDoc(
            watch_slug="w",
            cluster_slug=f"extra-pos-{i}",
            label="approve",
            feature_snapshot=dict(trend_pos_snap),
        )
        for i in range(2)
    ] + [
        OpportunityReviewDoc(
            watch_slug="w",
            cluster_slug=f"extra-neg-{i}",
            label="reject",
            feature_snapshot=dict(trend_neg_snap),
        )
        for i in range(2)
    ]

    postmortems = [
        StudioPostmortemDoc(
            app_id=f"scale-{i}",
            watch_slug="w",
            cluster_slug=f"pm-pos-{i}",
            outcome="scale",
            primary_failure_or_win_reason="Organic viral growth",
            features_snapshot=dict(trend_pos_snap),
        )
        for i in range(2)
    ] + [
        StudioPostmortemDoc(
            app_id=f"kill-{i}",
            watch_slug="w",
            cluster_slug=f"pm-neg-{i}",
            outcome="kill",
            primary_failure_or_win_reason="Stagnant trend",
            features_snapshot=dict(trend_neg_snap),
        )
        for i in range(2)
    ]

    cal_with_extra_reviews = fit_calibrated_weights(base_reviews + extra_reviews)
    cal_with_postmortems = fit_calibrated_weights(
        base_reviews, postmortems=postmortems
    )

    assert cal_with_extra_reviews.method == "logistic_regression"
    assert cal_with_postmortems.method == "logistic_regression"
    assert cal_with_postmortems.sample_count == len(base_reviews) + len(postmortems)
    # 2.0x sample_weight on postmortems must shift trend weight strictly higher than 1.0x reviews
    assert (
        cal_with_postmortems.weights["trend"]
        > cal_with_extra_reviews.weights["trend"]
    )

