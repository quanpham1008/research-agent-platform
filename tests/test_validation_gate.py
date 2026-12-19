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
