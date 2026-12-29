"""Tests for MongoDB performance indexes, aggregation, bootstrap API, Scout cache & job dedup."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from persistence.governance_repository import GovernanceRepository
from persistence.models.studio_governance import FinopsSnapshotDoc
from persistence.mongo import ensure_indexes


class _RecordingCollection:
    def __init__(self) -> None:
        self.indexes: list[tuple[Any, dict[str, Any]]] = []

    async def create_index(self, keys: Any, **kwargs: Any) -> str:
        self.indexes.append((keys, kwargs))
        return "idx"


class _RecordingDB:
    def __init__(self) -> None:
        self._colls: dict[str, _RecordingCollection] = {}

    def __getattr__(self, name: str) -> _RecordingCollection:
        return self._colls.setdefault(name, _RecordingCollection())


async def test_ensure_indexes_creates_missing_perf_and_ttl_indexes_without_duplicates():
    db = _RecordingDB()
    await ensure_indexes(db)  # type: ignore[arg-type]

    pain_point_runs = [k for k, _ in db.pain_points.indexes if k == "run_id"]
    assert len(pain_point_runs) == 1

    deep_dive_keys = [k for k, _ in db.deep_dives.indexes]
    assert [("watch_slug", 1), ("cluster_slug", 1), ("generated_at", -1)] in deep_dive_keys

    cache_indexes = db.validation_cache.indexes
    assert ("cache_key", {"unique": True}) in cache_indexes
    assert ("expires_at", {"expireAfterSeconds": 0}) in cache_indexes

    assert any(k == "paused_until" for k, _ in db.cursors.indexes)
    assert any(k == "period" for k, _ in db.quota_usage.indexes)


async def test_list_latest_finops_snapshots_uses_aggregation_pipeline():
    now = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
    captured_pipelines: list[list[dict[str, Any]]] = []

    class _AggCursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = rows

        def __aiter__(self):
            self._iter = iter(self._rows)
            return self

        async def __anext__(self) -> dict[str, Any]:
            try:
                return next(self._iter)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _AggColl:
        def aggregate(self, pipeline: list[dict[str, Any]]):
            captured_pipelines.append(pipeline)
            return _AggCursor(
                [
                    {
                        "_id": "snap-2",
                        "app_id": "so-chi",
                        "status": "SCALE",
                        "evaluated_at": now,
                    }
                ]
            )

        def find(self, *args: Any, **kwargs: Any):
            raise AssertionError("Must use aggregate(), not full-collection find()")

    fake_db = type("DB", (), {"finops_snapshots": _AggColl()})()
    repo = GovernanceRepository(fake_db)  # type: ignore[arg-type]
    snaps = await repo.list_latest_finops_snapshots(limit=15)

    assert len(snaps) == 1
    assert snaps[0].app_id == "so-chi"
    assert len(captured_pipelines) == 1
    stages = [next(iter(s.keys())) for s in captured_pipelines[0]]
    assert stages == ["$sort", "$group", "$replaceRoot", "$sort", "$limit"]
    assert captured_pipelines[0][-1]["$limit"] == 15


async def test_list_latest_finops_snapshots_falls_back_when_collection_has_no_aggregate():
    now = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
    docs = [
        {"_id": "s1", "app_id": "app-a", "status": "VALIDATING", "evaluated_at": now - timedelta(hours=2)},
        {"_id": "s2", "app_id": "app-a", "status": "SCALE", "evaluated_at": now},
        {"_id": "s3", "app_id": "app-b", "status": "KILL", "evaluated_at": now - timedelta(hours=1)},
    ]

    class _FindCursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = list(rows)

        def sort(self, key: str, direction: int):
            self._rows.sort(key=lambda r: r[key], reverse=(direction < 0))
            return self

        def __aiter__(self):
            self._iter = iter(self._rows)
            return self

        async def __anext__(self) -> dict[str, Any]:
            try:
                return next(self._iter)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _FindOnlyColl:
        def find(self, flt: dict[str, Any]):
            return _FindCursor(docs)

    fake_db = type("DB", (), {"finops_snapshots": _FindOnlyColl()})()
    repo = GovernanceRepository(fake_db)  # type: ignore[arg-type]
    snaps = await repo.list_latest_finops_snapshots(limit=10)
    assert [s.app_id for s in snaps] == ["app-a", "app-b"]
    assert snaps[0].status == "SCALE"


def test_create_watch_schedules_async_keyword_expansion_and_returns_fast(monkeypatch):
    from fastapi.testclient import TestClient

    import app.api.watches as watches_api
    from app.api.watches import get_corpus_repo, get_watch_settings
    from app.config.settings import Settings
    from app.main import app
    from persistence.models.corpus import WatchDoc, WatchKeywords

    expanded_calls: list[str] = []

    async def _fake_expand(name, desc, markets, base, settings):
        expanded_calls.append(name)
        return WatchKeywords(vi=["sổ thu chi"], en=["budget app"]), True

    monkeypatch.setattr(watches_api, "expand_watch_keywords", _fake_expand)

    class _Repo:
        def __init__(self):
            self.watches: dict[str, WatchDoc] = {}
            self.updates: list[tuple[str, dict]] = []

        async def get_watch_by_slug(self, slug):
            return self.watches.get(slug)

        async def create_watch(self, doc):
            doc.id = "w-1"
            self.watches[doc.slug] = doc
            return doc

        async def update_watch(self, slug, updates):
            self.updates.append((slug, updates))
            return self.watches[slug]

    repo = _Repo()
    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-live")
    app.dependency_overrides[get_corpus_repo] = lambda: repo
    app.dependency_overrides[get_watch_settings] = lambda: settings
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/watches",
            json={"slug": "fast-watch", "name": "Fast Watch", "markets": ["vn", "us"]},
        )
        assert resp.status_code == 201
        # Initial response returned immediately before background expansion persisted
        assert resp.json()["keywords_expanded"] is False
        # TestClient runs BackgroundTasks after response — expansion applied in background
        assert expanded_calls == ["Fast Watch"]
        assert len(repo.updates) == 1
        assert repo.updates[0][1]["keywords_expanded"] is True
        assert repo.updates[0][1]["keywords"] == {"vi": ["sổ thu chi"], "en": ["budget app"], "zh": []}
    finally:
        app.dependency_overrides.clear()


def test_scout_endpoint_caches_24h_passes_db_and_includes_watch_prefill_fields(monkeypatch):
    from fastapi.testclient import TestClient

    from analysis.google_trends import TrendCheck
    from analysis.niche_scout import BlueOceanNicheScore, CandidateNiche
    import app.api.jobs as jobs_api
    from app.api.jobs import get_jobs_db, get_jobs_settings
    from app.config.settings import Settings
    from app.main import app

    calls: list[Any] = []

    async def _fake_scout(settings, *, db=None):
        calls.append(db)
        niche = CandidateNiche(
            slug="shift-work-pay",
            name="Shift Work",
            description="Overtime tracking",
            vi_keyword="tính lương ca",
            en_keyword="shift tracker",
            zh_keyword="排班",
            trends_vi="lương ca",
            trends_en="shift tracker",
        )
        return [
            BlueOceanNicheScore(
                niche=niche,
                apps_found=10,
                total_ratings=12000,
                max_app_ratings=8000,
                avg_rating=3.9,
                stale_apps_count=2,
                reviews_sampled=40,
                low_star_reviews=17,
                dissatisfaction_pct=42.5,
                trend_vn=TrendCheck(query="lương ca", geo="VN", direction="steady"),
                trend_us=TrendCheck(query="shift tracker", geo="US", direction="rising"),
                blue_ocean_score=75.0,
            )
        ]

    monkeypatch.setattr(jobs_api, "scout_underserved_niches", _fake_scout)

    cache_store: dict[str, dict] = {}

    class _CacheColl:
        async def find_one(self, flt):
            return cache_store.get(flt.get("cache_key"))

        async def update_one(self, flt, upd, upsert=False):
            cache_store[flt["cache_key"]] = dict(upd["$set"])

    fake_db = type("DB", (), {"validation_cache": _CacheColl()})()
    app.dependency_overrides[get_jobs_db] = lambda: fake_db
    app.dependency_overrides[get_jobs_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        r1 = client.post("/api/jobs/scout?mode=blue-ocean")
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["cached"] is False
        assert d1["cached_at"] is not None
        assert d1["niches"][0]["description"] == "Overtime tracking"
        assert d1["niches"][0]["keywords"]["vi"] == ["tính lương ca"]
        assert d1["niches"][0]["keywords"]["en"] == ["shift tracker"]
        assert d1["niches"][0]["keywords"]["zh"] == ["排班"]
        assert calls == [fake_db]

        # Second call hits 24h cache without calling scout again
        r2 = client.post("/api/jobs/scout?mode=blue-ocean")
        assert r2.status_code == 200
        assert r2.json()["cached"] is True
        assert len(calls) == 1

        # refresh=true bypasses cache
        r3 = client.post("/api/jobs/scout?mode=blue-ocean&refresh=true")
        assert r3.status_code == 200
        assert r3.json()["cached"] is False
        assert len(calls) == 2
    finally:
        app.dependency_overrides.clear()


def test_job_dedup_rejects_active_duplicate_allows_stuck_or_other_watch(monkeypatch):
    from fastapi.testclient import TestClient

    import app.api.jobs as jobs_api
    from app.api.jobs import _INFLIGHT_JOBS, STUCK_JOB_MINUTES, get_inflight_jobs, get_jobs_db, get_jobs_repo, get_jobs_settings
    from app.config.settings import Settings
    from app.main import app
    from persistence.models.corpus import JobRunDoc, WatchDoc

    ran: list[str | None] = []

    async def _fake_collect(settings, db, *, watch_slug=None):
        ran.append(watch_slug)

    monkeypatch.setattr(jobs_api, "run_collect", _fake_collect)
    _INFLIGHT_JOBS.clear()

    assert STUCK_JOB_MINUTES == 120
    now = datetime.now(timezone.utc)
    # Include naive UTC datetime to verify MongoDB naive-datetime normalization
    naive_recent = (now - timedelta(minutes=5)).replace(tzinfo=None)
    active_job = JobRunDoc(id="j-live", job="collect", watch_slug="w-busy", status="running", started_at=naive_recent)
    stuck_job = JobRunDoc(id="j-stuck", job="collect", watch_slug="w-stuck", status="running", started_at=now - timedelta(minutes=150))

    class _Repo:
        async def get_watch_by_slug(self, slug):
            return WatchDoc(id=slug, slug=slug, name=slug, markets=["vn"])

        async def list_job_runs(self, limit=20):
            return [active_job, stuck_job]

    app.dependency_overrides[get_jobs_repo] = lambda: _Repo()
    app.dependency_overrides[get_jobs_db] = lambda: None
    app.dependency_overrides[get_jobs_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        # Same watch with recent running job -> 409
        r_dup = client.post("/api/jobs/collect?watch=w-busy")
        assert r_dup.status_code == 409

        # Inflight in-memory lock -> 409 and exposed via get_inflight_jobs()
        _INFLIGHT_JOBS[("collect", "w-mem")] = {
            "job": "collect",
            "watch_slug": "w-mem",
            "status": "running",
            "started_at": now.isoformat(),
        }
        assert len(get_inflight_jobs()) == 1
        assert client.post("/api/jobs/collect?watch=w-mem").status_code == 409
        _INFLIGHT_JOBS.pop(("collect", "w-mem"), None)

        # Stuck job (>120m) does NOT block re-running
        r_stuck = client.post("/api/jobs/collect?watch=w-stuck")
        assert r_stuck.status_code == 202

        # Different watch succeeds
        r_other = client.post("/api/jobs/collect?watch=w-free")
        assert r_other.status_code == 202
        assert ran == ["w-stuck", "w-free"]
        assert get_inflight_jobs() == []
    finally:
        _INFLIGHT_JOBS.clear()
        app.dependency_overrides.clear()


def test_deep_dive_returns_sanitized_html_escaping_xss(monkeypatch):
    from fastapi.testclient import TestClient

    import app.api.watches as watches_api
    from app.api.watches import get_corpus_repo, get_watch_settings
    from app.config.settings import Settings
    from app.main import app

    class _DummyAudit:
        passed = True
        verified_citations = [object()]
        dropped_count = 0
        dropped_reasons: list[str] = []

    class _DummyOpp:
        total_score = 72.0
        verdict = "BUILD"

    class _DummyRes:
        watch_slug = "finance"
        cluster_slug = "sync"
        cluster_title = "Sync"
        mode = "deterministic"
        opportunity = _DummyOpp()
        citation_audit = _DummyAudit()
        markdown = "# Memo\n\n<script>alert(1)</script>\n\n[click](javascript:alert(2))\n\n![img](https://evil.test/p.png)"
        generated_at = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)

    async def _fake_dd(*args, **kwargs):
        return _DummyRes()

    monkeypatch.setattr(watches_api, "run_deep_dive", _fake_dd)
    fake_repo = type("Repo", (), {"db": None})()
    app.dependency_overrides[get_corpus_repo] = lambda: fake_repo
    app.dependency_overrides[get_watch_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        resp = client.post("/api/watches/finance/deep-dive", json={"cluster_slug": "sync"})
        assert resp.status_code == 200
        html = resp.json()["html"]
        assert "<script>" not in html
        assert 'href="javascript:' not in html.lower()
        assert "<p>[click](javascript:alert(2))</p>" in html
        assert "<img" not in html
        assert "<h1>Memo</h1>" in html
    finally:
        app.dependency_overrides.clear()


async def test_run_analyze_job_isolates_per_watch_failure_and_still_dispatches_alerts(monkeypatch):
    import app.api.jobs as jobs_api
    from app.config.settings import Settings
    from persistence.models.corpus import WatchDoc

    analyzed: list[str] = []
    alerts_called: list[str | None] = []

    async def _fake_analyze(settings, db, *, watch_slug, **kw):
        analyzed.append(watch_slug)
        if watch_slug == "bad-watch":
            raise RuntimeError("boom")

    async def _fake_alerts(settings, db, *, watch_slug=None):
        alerts_called.append(watch_slug)
        return []

    class _FakeCursor:
        def __init__(self, rows):
            self._rows = rows

        def sort(self, *a, **kw):
            return self

        def __aiter__(self):
            self._it = iter(self._rows)
            return self

        async def __anext__(self):
            try:
                return next(self._it)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _WatchesColl:
        def find(self, flt):
            return _FakeCursor(
                [
                    WatchDoc(id="w1", slug="bad-watch", name="Bad", markets=["vn"]).model_dump(by_alias=True),
                    WatchDoc(id="w2", slug="good-watch", name="Good", markets=["vn"]).model_dump(by_alias=True),
                ]
            )

    monkeypatch.setattr(jobs_api, "run_discovery_analysis", _fake_analyze)
    monkeypatch.setattr(jobs_api, "evaluate_and_dispatch_alerts", _fake_alerts)
    fake_db = type("DB", (), {"watches": _WatchesColl()})()

    await jobs_api._run_analyze_job(Settings(_env_file=None), fake_db)  # type: ignore[arg-type]
    assert analyzed == ["bad-watch", "good-watch"]
    assert alerts_called == [None]


def test_scout_broad_mode_and_expired_cache_refetches(monkeypatch):
    from fastapi.testclient import TestClient

    from analysis.google_trends import TrendCheck
    from analysis.niche_scout import CandidateNiche, NicheProbeScore
    import app.api.jobs as jobs_api
    from app.api.jobs import get_jobs_db, get_jobs_settings
    from app.config.settings import Settings
    from app.main import app

    calls: list[Any] = []

    async def _fake_broad(settings, *, db=None):
        calls.append(db)
        niche = CandidateNiche(
            slug="habit-focus-timer",
            name="Habit Tracker",
            description="Habit pain points",
            vi_keyword="theo dõi thói quen",
            en_keyword="habit tracker",
            zh_keyword="习惯打卡",
            trends_vi="quản lý thời gian",
            trends_en="habit tracker",
        )
        return [
            NicheProbeScore(
                niche=niche,
                apps_found=8,
                total_ratings=50000,
                avg_rating=4.1,
                reviews_sampled=30,
                low_star_reviews=12,
                dissatisfaction_pct=40.0,
                trend_vn=TrendCheck(query="quản lý thời gian", geo="VN", direction="steady"),
                trend_us=TrendCheck(query="habit tracker", geo="US", direction="rising"),
                scout_score=68.5,
            )
        ]

    monkeypatch.setattr(jobs_api, "scout_best_niche", _fake_broad)

    expired_at = datetime.now(timezone.utc) - timedelta(hours=1)
    cache_store: dict[str, dict] = {
        "niche_scout:broad": {
            "cache_key": "niche_scout:broad",
            "mode": "broad",
            "niches": [{"slug": "stale"}],
            "cached_at": expired_at - timedelta(hours=24),
            "expires_at": expired_at.replace(tzinfo=None),  # naive UTC expired
        }
    }

    class _CacheColl:
        async def find_one(self, flt):
            return cache_store.get(flt.get("cache_key"))

        async def update_one(self, flt, upd, upsert=False):
            cache_store[flt["cache_key"]] = dict(upd["$set"])

    fake_db = type("DB", (), {"validation_cache": _CacheColl()})()
    app.dependency_overrides[get_jobs_db] = lambda: fake_db
    app.dependency_overrides[get_jobs_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        resp = client.post("/api/jobs/scout?mode=broad")
        assert resp.status_code == 200
        body = resp.json()
        assert body["cached"] is False
        assert body["niches"][0]["slug"] == "habit-focus-timer"
        assert body["niches"][0]["description"] == "Habit pain points"
        assert body["niches"][0]["keywords"]["en"] == ["habit tracker"]
        assert calls == [fake_db]
    finally:
        app.dependency_overrides.clear()


def test_job_dedup_also_guards_analyze_and_cleanup(monkeypatch):
    from fastapi.testclient import TestClient

    import app.api.jobs as jobs_api
    from app.api.jobs import _INFLIGHT_JOBS, get_jobs_db, get_jobs_repo, get_jobs_settings
    from app.config.settings import Settings
    from app.main import app
    from persistence.models.corpus import JobRunDoc, WatchDoc

    async def _noop(*args, **kwargs):
        return None

    monkeypatch.setattr(jobs_api, "_run_analyze_job", _noop)
    monkeypatch.setattr(jobs_api, "run_retention_cleanup", _noop)
    _INFLIGHT_JOBS.clear()

    now = datetime.now(timezone.utc)
    running_analyze = JobRunDoc(
        id="j-a", job="analyze", watch_slug="finance", status="running", started_at=now - timedelta(minutes=10)
    )
    running_cleanup = JobRunDoc(
        id="j-c", job="cleanup", watch_slug=None, status="running", started_at=now - timedelta(minutes=2)
    )

    class _Repo:
        async def get_watch_by_slug(self, slug):
            return WatchDoc(id=slug, slug=slug, name=slug, markets=["vn"])

        async def list_job_runs(self, limit=20):
            return [running_analyze, running_cleanup]

    app.dependency_overrides[get_jobs_repo] = lambda: _Repo()
    app.dependency_overrides[get_jobs_db] = lambda: None
    app.dependency_overrides[get_jobs_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        assert client.post("/api/jobs/analyze?watch=finance").status_code == 409
        assert client.post("/api/jobs/analyze?watch=other").status_code == 202
        assert client.post("/api/jobs/cleanup").status_code == 409
    finally:
        _INFLIGHT_JOBS.clear()
        app.dependency_overrides.clear()


def test_get_watch_report_coerces_null_counters_to_zero():
    from fastapi.testclient import TestClient

    from app.api.watches import get_corpus_repo
    from app.main import app

    class _Reports:
        async def find_one(self, *args, **kwargs):
            return {
                "generated_at": datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc),
                "extraction_mode": "deterministic",
                "total_items": None,
                "pain_signal_count": None,
                "opportunity_count": None,
                "markdown": "# Report",
            }

    class _Repo:
        db = type("DB", (), {"discovery_reports": _Reports()})()

        async def get_watch_by_slug(self, slug):
            return {"slug": slug}

    app.dependency_overrides[get_corpus_repo] = lambda: _Repo()
    try:
        resp = TestClient(app).get("/api/watches/demo/report")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_items"] == 0
        assert data["pain_signal_count"] == 0
        assert data["opportunity_count"] == 0
    finally:
        app.dependency_overrides.clear()


async def test_concurrent_trigger_collect_prevents_toctou_race(monkeypatch):
    import asyncio
    from fastapi import BackgroundTasks, HTTPException

    import app.api.jobs as jobs_api
    from app.api.jobs import _INFLIGHT_JOBS, trigger_collect
    from app.config.settings import Settings
    from persistence.models.corpus import WatchDoc

    ran: list[str | None] = []

    async def _fake_collect(settings, db, *, watch_slug=None):
        ran.append(watch_slug)

    monkeypatch.setattr(jobs_api, "run_collect", _fake_collect)
    _INFLIGHT_JOBS.clear()

    gate = asyncio.Event()
    waiters = 0

    class _SlowRepo:
        async def get_watch_by_slug(self, slug):
            return WatchDoc(id=slug, slug=slug, name=slug, markets=["vn"])

        async def list_job_runs(self, limit=20):
            nonlocal waiters
            waiters += 1
            if waiters == 2:
                gate.set()
            await gate.wait()
            return []

    repo = _SlowRepo()
    settings = Settings(_env_file=None)
    bg1, bg2 = BackgroundTasks(), BackgroundTasks()

    async def _call(bg: BackgroundTasks):
        try:
            res = await trigger_collect(bg, settings, None, repo, watch="race-watch")  # type: ignore[arg-type]
            return 202, res
        except HTTPException as exc:
            return exc.status_code, exc.detail

    try:
        r1, r2 = await asyncio.gather(_call(bg1), _call(bg2))
        statuses = sorted([r1[0], r2[0]])
        assert statuses == [202, 409]
        assert len(bg1.tasks) + len(bg2.tasks) == 1
        assert len(_INFLIGHT_JOBS) == 1

        for bg in (bg1, bg2):
            await bg()
        assert ran == ["race-watch"]
        assert _INFLIGHT_JOBS == {}
    finally:
        _INFLIGHT_JOBS.clear()


def test_bootstrap_empty_db_returns_valid_payload():
    from fastapi.testclient import TestClient

    from app.api.ui import get_ui_db, get_ui_settings
    from app.config.settings import Settings
    from app.main import app

    class _EmptyColl:
        def find(self, *a, **kw):
            class _C:
                def sort(self, *a, **kw):
                    return self

                def limit(self, *a, **kw):
                    return self

                def __aiter__(self):
                    return self

                async def __anext__(self):
                    raise StopAsyncIteration

            return _C()

        async def find_one(self, *a, **kw):
            return None

    fake_db = type(
        "DB",
        (),
        {
            "watches": _EmptyColl(),
            "pain_clusters": _EmptyColl(),
            "discovery_reports": _EmptyColl(),
            "scoring_calibrations": _EmptyColl(),
            "opportunity_reviews": _EmptyColl(),
            "studio_postmortems": _EmptyColl(),
            "alerts": _EmptyColl(),
            "job_runs": _EmptyColl(),
        },
    )()
    app.dependency_overrides[get_ui_db] = lambda: fake_db
    app.dependency_overrides[get_ui_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        resp = client.get("/api/dashboard/bootstrap")
        assert resp.status_code == 200
        data = resp.json()
        assert data["watches"] == []
        assert data["calibration"]["method"] == "default_prior"
        assert data["calibration"]["sample_count"] == 0
        assert data["calibration_readiness"]["ready"] is False
        assert data["calibration_readiness"]["min_required"] == 6
        assert data["alerts_summary"] == {
            "unacknowledged_total": 0,
            "unacknowledged_by_watch": {},
            "unacknowledged_global": 0,
        }
        assert data["running_jobs"] == []
        assert data["finops_status"] == {
            "configured": False,
            "posthog_configured": False,
            "supabase_configured": False,
        }
        assert data["retention_days"] == 180
        assert "app_store" in data["available_sources"]
    finally:
        app.dependency_overrides.clear()


def test_bootstrap_computes_live_calibration_readiness_and_watch_summaries():
    from fastapi.testclient import TestClient

    from app.api.ui import get_ui_db, get_ui_settings
    from app.config.settings import Settings
    from app.main import app
    from persistence.models.corpus import (
        AlertDoc,
        OpportunityReviewDoc,
        PersistentClusterDoc,
        WatchDoc,
    )
    from persistence.models.studio_governance import StudioPostmortemDoc

    now = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)

    class _ListColl:
        def __init__(self, rows):
            self.rows = rows

        def find(self, flt=None):
            flt = flt or {}
            matched = []
            for r in self.rows:
                ok = True
                for k, v in flt.items():
                    if r.get(k) != v:
                        ok = False
                if ok:
                    matched.append(dict(r))

            class _C:
                def __init__(self, items):
                    self._items = items

                def sort(self, *a, **kw):
                    return self

                def limit(self, n):
                    self._items = self._items[:n]
                    return self

                def __aiter__(self):
                    self._it = iter(self._items)
                    return self

                async def __anext__(self):
                    try:
                        return next(self._it)
                    except StopIteration as exc:
                        raise StopAsyncIteration from exc

            return _C(matched)

        async def find_one(self, *a, **kw):
            return dict(self.rows[0]) if self.rows else None

    reviews = [
        OpportunityReviewDoc(
            id=f"r{i}", watch_slug="finance", cluster_slug=f"c{i}", label="approve"
        ).model_dump(by_alias=True)
        for i in range(4)
    ] + [
        OpportunityReviewDoc(
            id=f"rj{i}", watch_slug="finance", cluster_slug=f"x{i}", label="reject"
        ).model_dump(by_alias=True)
        for i in range(2)
    ]
    postmortems = [
        StudioPostmortemDoc(
            id="pm1",
            app_id="so-chi",
            watch_slug="finance",
            cluster_slug="c0",
            outcome="scale",
            primary_failure_or_win_reason="Good retention",
        ).model_dump(by_alias=True)
    ]
    clusters = [
        PersistentClusterDoc(
            id="cl1",
            watch_slug="finance",
            cluster_slug="c0",
            title="Sync",
            latest_score=78.0,
            latest_verdict="BUILD",
        ).model_dump(by_alias=True),
        PersistentClusterDoc(
            id="cl2",
            watch_slug="finance",
            cluster_slug="c1",
            title="Ads",
            latest_score=55.0,
            latest_verdict="REVIEW",
        ).model_dump(by_alias=True),
    ]
    alerts = [
        AlertDoc(
            id="a1",
            alert_key="k1",
            kind="opportunity_build",
            watch_slug="finance",
            title="T",
            message="M",
            acknowledged=False,
        ).model_dump(by_alias=True),
        AlertDoc(
            id="a2",
            alert_key="k2",
            kind="quota_warning",
            watch_slug=None,
            title="Q",
            message="M",
            acknowledged=False,
        ).model_dump(by_alias=True),
    ]
    fake_db = type(
        "DB",
        (),
        {
            "watches": _ListColl(
                [WatchDoc(id="w1", slug="finance", name="Finance", markets=["vn"]).model_dump(by_alias=True)]
            ),
            "pain_clusters": _ListColl(clusters),
            "discovery_reports": _ListColl(
                [{"_id": "rep1", "watch_slug": "finance", "generated_at": now}]
            ),
            "scoring_calibrations": _ListColl([]),
            "opportunity_reviews": _ListColl(reviews),
            "studio_postmortems": _ListColl(postmortems),
            "alerts": _ListColl(alerts),
            "job_runs": _ListColl([]),
        },
    )()

    app.dependency_overrides[get_ui_db] = lambda: fake_db
    app.dependency_overrides[get_ui_settings] = lambda: Settings(
        _env_file=None, RAW_TEXT_RETENTION_DAYS=90
    )
    try:
        client = TestClient(app)
        resp = client.get("/api/dashboard/bootstrap")
        assert resp.status_code == 200
        data = resp.json()
        # Even with 0 saved calibrations, live reviews (4 approve + 2 reject + 1 scale) unlock Calibrate!
        cr = data["calibration_readiness"]
        assert cr["ready"] is True
        assert cr["review_approve"] == 4
        assert cr["review_reject"] == 2
        assert cr["postmortem_scale"] == 1
        assert cr["postmortem_kill"] == 0
        assert cr["positive_count"] == 5
        assert cr["negative_count"] == 2
        assert cr["total_decisive"] == 7
        assert cr["min_required"] == 6

        w = data["watches"][0]
        assert w["opportunity_count"] == 2
        assert w["build_count"] == 1
        assert w["has_report"] is True
        assert w["last_report_at"] == now.isoformat()

        assert data["alerts_summary"]["unacknowledged_total"] == 2
        assert data["alerts_summary"]["unacknowledged_by_watch"] == {"finance": 1}
        assert data["alerts_summary"]["unacknowledged_global"] == 1
        assert data["retention_days"] == 90
    finally:
        app.dependency_overrides.clear()


def test_bootstrap_uses_aggregation_merges_inflight_jobs_and_finops_status():
    from fastapi.testclient import TestClient

    from app.api.jobs import _INFLIGHT_JOBS
    from app.api.ui import get_ui_db, get_ui_settings
    from app.config.settings import Settings
    from app.main import app
    from persistence.models.corpus import JobRunDoc, ScoringCalibrationDoc, WatchDoc

    now = datetime.now(timezone.utc)
    captured_pipelines: dict[str, list[dict[str, Any]]] = {}

    class _Cursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = list(rows)

        def sort(self, *a, **kw):
            return self

        def limit(self, n):
            self._rows = self._rows[:n]
            return self

        def __aiter__(self):
            self._it = iter(self._rows)
            return self

        async def __anext__(self):
            try:
                return next(self._it)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _AggColl:
        def __init__(self, name: str, rows: list[dict[str, Any]]) -> None:
            self._name = name
            self._rows = rows

        def aggregate(self, pipeline: list[dict[str, Any]]):
            captured_pipelines[self._name] = pipeline
            return _Cursor(self._rows)

        def find(self, *a, **kw):
            raise AssertionError(f"{self._name} must use aggregate(), not find()")

    class _SimpleColl:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = rows

        def find(self, *a, **kw):
            return _Cursor([dict(r) for r in self._rows])

        async def find_one(self, *a, **kw):
            return dict(self._rows[0]) if self._rows else None

    naive_recent = (now - timedelta(minutes=10)).replace(tzinfo=None)
    stuck_old = now - timedelta(minutes=150)
    report_ts = datetime(2026, 12, 29, 7, 30, tzinfo=timezone.utc)

    jobs = [
        JobRunDoc(
            id="j-live",
            job="collect",
            watch_slug="finance",
            status="running",
            started_at=naive_recent,
        ).model_dump(by_alias=True),
        JobRunDoc(
            id="j-stuck",
            job="analyze",
            watch_slug="finance",
            status="running",
            started_at=stuck_old,
        ).model_dump(by_alias=True),
        JobRunDoc(
            id="j-done",
            job="collect",
            watch_slug="other",
            status="done",
            started_at=naive_recent,
        ).model_dump(by_alias=True),
    ]
    cal = ScoringCalibrationDoc(
        id="cal-1",
        weights={"odi": 0.4, "freq": 0.15, "wtp": 0.25, "trend": 0.1, "feasibility": 0.1},
        sample_count=10,
        approved_count=6,
        rejected_count=4,
        method="logistic_regression",
    ).model_dump(by_alias=True)

    fake_db = type(
        "DB",
        (),
        {
            "watches": _SimpleColl(
                [WatchDoc(id="w1", slug="finance", name="Finance", markets=["vn"]).model_dump(by_alias=True)]
            ),
            "pain_clusters": _AggColl(
                "pain_clusters",
                [{"_id": "finance", "opportunity_count": 5, "build_count": 2}],
            ),
            "discovery_reports": _AggColl(
                "discovery_reports",
                [{"_id": "finance", "last_report_at": report_ts.replace(tzinfo=None)}],
            ),
            "scoring_calibrations": _SimpleColl([cal]),
            "opportunity_reviews": _SimpleColl([]),
            "studio_postmortems": _SimpleColl([]),
            "alerts": _SimpleColl([]),
            "job_runs": _SimpleColl(jobs),
        },
    )()

    _INFLIGHT_JOBS.clear()
    # Duplicate of DB running job should be deduped; distinct inflight job should be appended.
    _INFLIGHT_JOBS[("collect", "finance")] = {
        "job": "collect",
        "watch_slug": "finance",
        "status": "running",
        "started_at": now.isoformat(),
    }
    _INFLIGHT_JOBS[("cleanup", None)] = {
        "job": "cleanup",
        "watch_slug": None,
        "status": "running",
        "started_at": now.isoformat(),
    }

    settings = Settings(
        _env_file=None,
        POSTHOG_PROJECT_ID="12345",
        POSTHOG_PERSONAL_API_KEY="phx_test",
    )
    app.dependency_overrides[get_ui_db] = lambda: fake_db
    app.dependency_overrides[get_ui_settings] = lambda: settings
    try:
        client = TestClient(app)
        resp = client.get("/api/dashboard/bootstrap")
        assert resp.status_code == 200
        data = resp.json()

        assert "pain_clusters" in captured_pipelines
        assert "discovery_reports" in captured_pipelines
        assert "$group" in captured_pipelines["pain_clusters"][0]
        assert "$group" in captured_pipelines["discovery_reports"][0]

        w = data["watches"][0]
        assert w["opportunity_count"] == 5
        assert w["build_count"] == 2
        assert w["has_report"] is True
        assert w["last_report_at"] == report_ts.isoformat()

        assert data["calibration"]["method"] == "logistic_regression"
        assert data["calibration"]["sample_count"] == 10

        job_keys = [(j["job"], j["watch_slug"]) for j in data["running_jobs"]]
        assert job_keys == [("collect", "finance"), ("cleanup", None)]

        assert data["finops_status"] == {
            "configured": True,
            "posthog_configured": True,
            "supabase_configured": False,
        }
    finally:
        _INFLIGHT_JOBS.clear()
        app.dependency_overrides.clear()


def test_ui_template_caches_and_hashes_only_dashboard_assets(tmp_path, monkeypatch):
    import hashlib

    from fastapi.testclient import TestClient

    import app.api.ui as ui_api
    from app.api.ui import _render_dashboard_html, get_ui_settings
    from app.config.settings import Settings
    from app.main import app

    dash_dir = tmp_path / "dashboard"
    dash_dir.mkdir()
    js_file = dash_dir / "app.js"
    js_bytes = b"console.log('desk');\n"
    js_file.write_bytes(js_bytes)
    expected_hash = hashlib.sha256(js_bytes).hexdigest()[:8]

    tpl = tmp_path / "dashboard.html"
    tpl.write_text(
        '<link rel="stylesheet" href="/static/ui-kit/tokens.css?v=36f3ebe2" />'
        '<script src="/static/dashboard/app.js"></script>'
        '<script src="/static/dashboard/missing.js"></script>'
        '<script src="/static/dashboard/app.js?v=existing"></script>',
        encoding="utf-8",
    )

    monkeypatch.setattr(ui_api, "_TEMPLATE_PATH", tpl)
    monkeypatch.setattr(ui_api, "_STATIC_DASHBOARD_DIR", dash_dir)
    monkeypatch.setattr(ui_api, "_CACHED_HTML", None)

    rendered = _render_dashboard_html(debug=False)
    assert f'/static/dashboard/app.js?v={expected_hash}' in rendered
    # Missing file left untouched; existing ?v= not duplicated; ui-kit untouched
    assert 'src="/static/dashboard/missing.js"' in rendered
    assert 'src="/static/dashboard/app.js?v=existing"' in rendered
    assert 'href="/static/ui-kit/tokens.css?v=36f3ebe2"' in rendered

    # Subsequent non-debug call uses cache even if file changes
    tpl.write_text("UPDATED", encoding="utf-8")
    assert _render_dashboard_html(debug=False) == rendered
    # Debug mode bypasses cache
    assert _render_dashboard_html(debug=True) == "UPDATED"

    app.dependency_overrides[get_ui_settings] = lambda: Settings(_env_file=None, debug=True)
    try:
        r = TestClient(app).get("/ui")
        assert r.status_code == 200
        assert r.text == "UPDATED"
    finally:
        app.dependency_overrides.clear()
        monkeypatch.setattr(ui_api, "_CACHED_HTML", None)


async def test_fetch_unack_alerts_summary_uses_aggregation_and_keeps_exact_counts_over_200():
    from app.api.ui import _fetch_unack_alerts_summary

    captured_pipelines: list[list[dict[str, Any]]] = []

    class _Cursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = list(rows)

        def __aiter__(self):
            self._it = iter(self._rows)
            return self

        async def __anext__(self):
            try:
                return next(self._it)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _AggAlerts:
        def aggregate(self, pipeline: list[dict[str, Any]]):
            captured_pipelines.append(pipeline)
            return _Cursor(
                [
                    {"_id": "finance", "count": 176},
                    {"_id": "health", "count": 85},
                    {"_id": None, "count": 14},
                ]
            )

        def find(self, *a, **kw):
            raise AssertionError("Must use aggregate(), not find()")

    agg_db = type("DB", (), {"alerts": _AggAlerts()})()
    summary = await _fetch_unack_alerts_summary(agg_db)  # type: ignore[arg-type]

    assert len(captured_pipelines) == 1
    assert captured_pipelines[0] == [
        {"$match": {"acknowledged": False}},
        {"$group": {"_id": "$watch_slug", "count": {"$sum": 1}}},
    ]
    assert summary == {
        "unacknowledged_total": 275,
        "unacknowledged_by_watch": {"finance": 176, "health": 85},
        "unacknowledged_global": 14,
    }

    # Fallback without aggregate() must also stream past 200 without truncation
    fallback_rows = [
        {"_id": f"f-{i}", "watch_slug": "finance", "acknowledged": False}
        for i in range(215)
    ] + [
        {"_id": f"g-{i}", "watch_slug": None, "acknowledged": False}
        for i in range(10)
    ] + [
        {"_id": "ack-1", "watch_slug": "finance", "acknowledged": True},
    ]

    class _FindOnlyAlerts:
        def find(self, flt: dict[str, Any]):
            assert flt == {"acknowledged": False}
            return _Cursor([r for r in fallback_rows if not r.get("acknowledged")])

    fallback_db = type("DB", (), {"alerts": _FindOnlyAlerts()})()
    fallback_summary = await _fetch_unack_alerts_summary(fallback_db)  # type: ignore[arg-type]
    assert fallback_summary == {
        "unacknowledged_total": 225,
        "unacknowledged_by_watch": {"finance": 215},
        "unacknowledged_global": 10,
    }


def test_bootstrap_emits_has_collected_and_last_collected_at_from_cursors_and_jobs():
    from fastapi.testclient import TestClient

    from app.api.ui import get_ui_db, get_ui_settings
    from app.config.settings import Settings
    from app.main import app
    from persistence.models.corpus import JobRunDoc, WatchDoc

    t_cursor_id = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)
    t_cursor_slug = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)
    t_job_done = datetime(2026, 12, 29, 6, 30, tzinfo=timezone.utc)
    t_job_global = datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)
    captured_cursor_pipeline: list[list[dict[str, Any]]] = []

    class _Cursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = list(rows)

        def sort(self, *a, **kw):
            return self

        def limit(self, n):
            self._rows = self._rows[:n]
            return self

        def __aiter__(self):
            self._it = iter(self._rows)
            return self

        async def __anext__(self):
            try:
                return next(self._it)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _SimpleColl:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = rows

        def find(self, *a, **kw):
            return _Cursor([dict(r) for r in self._rows])

        async def find_one(self, *a, **kw):
            return dict(self._rows[0]) if self._rows else None

    class _AggCursors:
        def aggregate(self, pipeline: list[dict[str, Any]]):
            captured_cursor_pipeline.append(pipeline)
            return _Cursor(
                [
                    {"_id": "id-cursor-watch", "last_ok_at": t_cursor_id.replace(tzinfo=None)},
                    {"_id": "slug-cursor-watch", "last_ok_at": t_cursor_slug},
                ]
            )

        def find(self, *a, **kw):
            raise AssertionError("cursors should use aggregate() when available")

    watches = [
        WatchDoc(id="id-cursor-watch", slug="w-by-id", name="By ID", markets=["vn"]).model_dump(by_alias=True),
        WatchDoc(id="id-slug-watch", slug="slug-cursor-watch", name="By Slug", markets=["vn"]).model_dump(by_alias=True),
        WatchDoc(id="id-job-watch", slug="w-by-job", name="By Job", markets=["vn"]).model_dump(by_alias=True),
        WatchDoc(id="id-brand-new", slug="w-brand-new", name="Brand New", markets=["vn"]).model_dump(by_alias=True),
    ]
    jobs = [
        JobRunDoc(
            id="j-done",
            job="collect",
            watch_slug="w-by-job",
            status="partial",
            started_at=t_job_done - timedelta(minutes=5),
            finished_at=t_job_done,
        ).model_dump(by_alias=True),
        JobRunDoc(
            id="j-failed",
            job="collect",
            watch_slug="w-brand-new",
            status="failed",
            started_at=t_job_done,
            finished_at=t_job_done,
        ).model_dump(by_alias=True),
    ]

    fake_db = type(
        "DB",
        (),
        {
            "watches": _SimpleColl(watches),
            "pain_clusters": _SimpleColl([]),
            "discovery_reports": _SimpleColl([]),
            "cursors": _AggCursors(),
            "scoring_calibrations": _SimpleColl([]),
            "opportunity_reviews": _SimpleColl([]),
            "studio_postmortems": _SimpleColl([]),
            "alerts": _SimpleColl([]),
            "job_runs": _SimpleColl(jobs),
        },
    )()

    app.dependency_overrides[get_ui_db] = lambda: fake_db
    app.dependency_overrides[get_ui_settings] = lambda: Settings(_env_file=None)
    try:
        resp = TestClient(app).get("/api/dashboard/bootstrap")
        assert resp.status_code == 200
        by_slug = {w["slug"]: w for w in resp.json()["watches"]}

        assert captured_cursor_pipeline == [[
            {"$match": {"last_ok_at": {"$ne": None}}},
            {"$group": {"_id": "$watch_id", "last_ok_at": {"$max": "$last_ok_at"}}},
        ]]

        assert by_slug["w-by-id"]["opportunity_count"] == 0
        assert by_slug["w-by-id"]["has_collected"] is True
        assert by_slug["w-by-id"]["last_collected_at"] == t_cursor_id.isoformat()

        assert by_slug["slug-cursor-watch"]["has_collected"] is True
        assert by_slug["slug-cursor-watch"]["last_collected_at"] == t_cursor_slug.isoformat()

        assert by_slug["w-by-job"]["opportunity_count"] == 0
        assert by_slug["w-by-job"]["has_collected"] is True
        assert by_slug["w-by-job"]["last_collected_at"] == t_job_done.isoformat()

        assert by_slug["w-brand-new"]["has_collected"] is False
        assert by_slug["w-brand-new"]["last_collected_at"] is None
    finally:
        app.dependency_overrides.clear()

    # Global collect job (watch_slug=None, status=done) marks older active watches collected, not paused watches,
    # and cursors .find() fallback merges cursor last_ok_at (ignoring last_ok_at=None)
    t_fallback_cursor = datetime(2026, 12, 29, 9, 15, tzinfo=timezone.utc)
    global_watches = [
        WatchDoc(
            id="wa",
            slug="w-active",
            name="Active",
            markets=["vn"],
            active=True,
            created_at=t_job_global - timedelta(days=1),
        ).model_dump(by_alias=True),
        WatchDoc(
            id="wp",
            slug="w-paused",
            name="Paused",
            markets=["vn"],
            active=False,
            created_at=t_job_global - timedelta(days=1),
        ).model_dump(by_alias=True),
        WatchDoc(
            id="wc",
            slug="w-cursor-fb",
            name="Fallback Cursor",
            markets=["vn"],
            active=False,
            created_at=t_job_global - timedelta(days=1),
        ).model_dump(by_alias=True),
    ]
    global_jobs = [
        JobRunDoc(
            id="j-global",
            job="collect",
            watch_slug=None,
            status="done",
            started_at=t_job_global - timedelta(minutes=3),
            finished_at=t_job_global,
        ).model_dump(by_alias=True),
    ]
    fallback_cursors = [
        {"_id": "cur-ok", "watch_id": "wc", "connector": "app_store", "query_key": "q1", "last_ok_at": t_fallback_cursor},
        {"_id": "cur-none", "watch_id": "wp", "connector": "app_store", "query_key": "q2", "last_ok_at": None},
    ]
    fallback_db = type(
        "DB",
        (),
        {
            "watches": _SimpleColl(global_watches),
            "pain_clusters": _SimpleColl([]),
            "discovery_reports": _SimpleColl([]),
            "cursors": _SimpleColl(fallback_cursors),
            "scoring_calibrations": _SimpleColl([]),
            "opportunity_reviews": _SimpleColl([]),
            "studio_postmortems": _SimpleColl([]),
            "alerts": _SimpleColl([]),
            "job_runs": _SimpleColl(global_jobs),
        },
    )()
    app.dependency_overrides[get_ui_db] = lambda: fallback_db
    app.dependency_overrides[get_ui_settings] = lambda: Settings(_env_file=None)
    try:
        resp = TestClient(app).get("/api/dashboard/bootstrap")
        assert resp.status_code == 200
        by_slug = {w["slug"]: w for w in resp.json()["watches"]}
        assert by_slug["w-active"]["has_collected"] is True
        assert by_slug["w-active"]["last_collected_at"] == t_job_global.isoformat()
        assert by_slug["w-paused"]["has_collected"] is False
        assert by_slug["w-paused"]["last_collected_at"] is None
        assert by_slug["w-cursor-fb"]["has_collected"] is True
        assert by_slug["w-cursor-fb"]["last_collected_at"] == t_fallback_cursor.isoformat()
    finally:
        app.dependency_overrides.clear()


def test_bootstrap_global_collect_does_not_mark_newly_created_watch_collected():
    from fastapi.testclient import TestClient

    from app.api.ui import get_ui_db, get_ui_settings
    from app.config.settings import Settings
    from app.main import app
    from persistence.models.corpus import JobRunDoc, WatchDoc

    t_job_started = datetime(2026, 12, 27, 8, 57, tzinfo=timezone.utc)
    t_job_finished = datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)

    class _Cursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = list(rows)

        def sort(self, *a, **kw):
            return self

        def limit(self, n):
            self._rows = self._rows[:n]
            return self

        def __aiter__(self):
            self._it = iter(self._rows)
            return self

        async def __anext__(self):
            try:
                return next(self._it)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _SimpleColl:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = rows

        def find(self, *a, **kw):
            return _Cursor([dict(r) for r in self._rows])

        async def find_one(self, *a, **kw):
            return dict(self._rows[0]) if self._rows else None

    watches = [
        WatchDoc(
            id="w-old",
            slug="old-active",
            name="Old Active",
            markets=["vn"],
            active=True,
            created_at=t_job_started - timedelta(hours=2),
        ).model_dump(by_alias=True),
        WatchDoc(
            id="w-new",
            slug="brand-new-active",
            name="Brand New Active",
            markets=["vn"],
            active=True,
            created_at=t_job_finished + timedelta(hours=1),
        ).model_dump(by_alias=True),
        WatchDoc(
            id="w-mid",
            slug="created-after-start",
            name="Created After Start",
            markets=["vn"],
            active=True,
            created_at=t_job_started + timedelta(seconds=30),
        ).model_dump(by_alias=True),
    ]
    jobs = [
        JobRunDoc(
            id="j-global-past",
            job="collect",
            watch_slug=None,
            status="done",
            started_at=t_job_started,
            finished_at=t_job_finished,
        ).model_dump(by_alias=True),
    ]

    fake_db = type(
        "DB",
        (),
        {
            "watches": _SimpleColl(watches),
            "pain_clusters": _SimpleColl([]),
            "discovery_reports": _SimpleColl([]),
            "cursors": _SimpleColl([]),
            "scoring_calibrations": _SimpleColl([]),
            "opportunity_reviews": _SimpleColl([]),
            "studio_postmortems": _SimpleColl([]),
            "alerts": _SimpleColl([]),
            "job_runs": _SimpleColl(jobs),
        },
    )()

    app.dependency_overrides[get_ui_db] = lambda: fake_db
    app.dependency_overrides[get_ui_settings] = lambda: Settings(_env_file=None)
    try:
        resp = TestClient(app).get("/api/dashboard/bootstrap")
        assert resp.status_code == 200
        by_slug = {w["slug"]: w for w in resp.json()["watches"]}

        assert by_slug["old-active"]["has_collected"] is True
        assert by_slug["old-active"]["last_collected_at"] == t_job_finished.isoformat()

        assert by_slug["brand-new-active"]["has_collected"] is False
        assert by_slug["brand-new-active"]["last_collected_at"] is None

        assert by_slug["created-after-start"]["has_collected"] is False
        assert by_slug["created-after-start"]["last_collected_at"] is None
    finally:
        app.dependency_overrides.clear()


async def test_fetch_review_and_postmortem_counts_use_group_aggregation_and_fallback():
    from fastapi.testclient import TestClient

    from app.api.ui import (
        _fetch_postmortem_outcome_counts,
        _fetch_review_label_counts,
        get_ui_db,
        get_ui_settings,
    )
    from app.config.settings import Settings
    from app.main import app

    captured: dict[str, list[dict[str, Any]]] = {}

    class _Cursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = list(rows)

        def sort(self, *a, **kw):
            return self

        def limit(self, n):
            self._rows = self._rows[:n]
            return self

        def __aiter__(self):
            self._it = iter(self._rows)
            return self

        async def __anext__(self):
            try:
                return next(self._it)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _AggColl:
        def __init__(self, name: str, rows: list[dict[str, Any]]) -> None:
            self._name = name
            self._rows = rows

        def aggregate(self, pipeline: list[dict[str, Any]]):
            captured[self._name] = pipeline
            return _Cursor(self._rows)

        def find(self, *a, **kw):
            raise AssertionError(f"{self._name} must use aggregate(), not find()")

    class _FindOnlyColl:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = rows

        def find(self, *a, **kw):
            return _Cursor(self._rows)

        async def find_one(self, *a, **kw):
            return None

    agg_db = type(
        "DB",
        (),
        {
            "opportunity_reviews": _AggColl(
                "opportunity_reviews",
                [
                    {"_id": "approve", "count": 5},
                    {"_id": "reject", "count": 3},
                    {"_id": "watch", "count": 2},
                ],
            ),
            "studio_postmortems": _AggColl(
                "studio_postmortems",
                [
                    {"_id": "scale", "count": 2},
                    {"_id": "kill", "count": 1},
                    {"_id": "pivot", "count": 4},
                ],
            ),
        },
    )()

    rev_counts = await _fetch_review_label_counts(agg_db)  # type: ignore[arg-type]
    pm_counts = await _fetch_postmortem_outcome_counts(agg_db)  # type: ignore[arg-type]

    assert captured["opportunity_reviews"] == [
        {"$group": {"_id": "$label", "count": {"$sum": 1}}}
    ]
    assert captured["studio_postmortems"] == [
        {"$group": {"_id": "$outcome", "count": {"$sum": 1}}}
    ]
    assert rev_counts == {"approve": 5, "reject": 3, "watch": 2}
    assert pm_counts == {"scale": 2, "kill": 1, "pivot": 4}

    # Verify bootstrap wires those aggregated counts into calibration_readiness without calling find()
    full_agg_db = type(
        "DB",
        (),
        {
            "watches": _FindOnlyColl([]),
            "pain_clusters": _FindOnlyColl([]),
            "discovery_reports": _FindOnlyColl([]),
            "cursors": _FindOnlyColl([]),
            "scoring_calibrations": _FindOnlyColl([]),
            "opportunity_reviews": agg_db.opportunity_reviews,
            "studio_postmortems": agg_db.studio_postmortems,
            "alerts": _FindOnlyColl([]),
            "job_runs": _FindOnlyColl([]),
        },
    )()
    app.dependency_overrides[get_ui_db] = lambda: full_agg_db
    app.dependency_overrides[get_ui_settings] = lambda: Settings(_env_file=None)
    try:
        resp = TestClient(app).get("/api/dashboard/bootstrap")
        assert resp.status_code == 200
        cr = resp.json()["calibration_readiness"]
        assert cr == {
            "review_approve": 5,
            "review_reject": 3,
            "postmortem_scale": 2,
            "postmortem_kill": 1,
            "positive_count": 7,
            "negative_count": 4,
            "total_decisive": 11,
            "min_required": 6,
            "ready": True,
        }
    finally:
        app.dependency_overrides.clear()

    # Fallback when collections lack aggregate() or are absent
    fb_db = type(
        "DB",
        (),
        {
            "opportunity_reviews": _FindOnlyColl(
                [{"label": "approve"}, {"label": "approve"}, {"label": "reject"}]
            ),
            "studio_postmortems": _FindOnlyColl(
                [{"outcome": "scale"}, {"outcome": "kill"}]
            ),
        },
    )()
    assert await _fetch_review_label_counts(fb_db) == {"approve": 2, "reject": 1}  # type: ignore[arg-type]
    assert await _fetch_postmortem_outcome_counts(fb_db) == {"scale": 1, "kill": 1}  # type: ignore[arg-type]
    assert await _fetch_postmortem_outcome_counts(type("EmptyDB", (), {})()) == {}  # type: ignore[arg-type]


def test_gzip_compression_on_large_report_and_immutable_cache_on_versioned_static():
    from fastapi.testclient import TestClient

    from app.api.watches import get_corpus_repo
    from app.guides import render_untrusted_html
    from app.main import app

    big_markdown = "# Big Discovery Report\n\n" + (
        "- Recurring pain point paragraph with concrete user quotes and score details.\n" * 80
    )

    class _Reports:
        async def find_one(self, *args, **kwargs):
            return {
                "generated_at": datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc),
                "extraction_mode": "deterministic",
                "total_items": 42,
                "pain_signal_count": 12,
                "opportunity_count": 3,
                "markdown": big_markdown,
            }

    class _Repo:
        db = type("DB", (), {"discovery_reports": _Reports()})()

        async def get_watch_by_slug(self, slug):
            return {"slug": slug}

    assert hasattr(render_untrusted_html, "cache_clear")
    render_untrusted_html.cache_clear()

    app.dependency_overrides[get_corpus_repo] = lambda: _Repo()
    try:
        client = TestClient(app)

        r1 = client.get("/api/watches/demo/report", headers={"Accept-Encoding": "gzip"})
        assert r1.status_code == 200
        assert r1.headers.get("content-encoding") == "gzip"
        assert "immutable" not in r1.headers.get("cache-control", "")
        assert "<h1>Big Discovery Report</h1>" in r1.json()["html"]
        info1 = render_untrusted_html.cache_info()
        assert info1.misses == 1
        assert info1.hits == 0

        r2 = client.get("/api/watches/demo/report?v=ignored", headers={"Accept-Encoding": "gzip"})
        assert r2.status_code == 200
        assert "immutable" not in r2.headers.get("cache-control", "")
        info2 = render_untrusted_html.cache_info()
        assert info2.hits == 1

        # Versioned static file gets immutable Cache-Control
        s_ver = client.get("/static/dashboard/main.js?v=test")
        assert s_ver.status_code == 200
        assert s_ver.headers.get("cache-control") == "public, max-age=31536000, immutable"

        # Unversioned static file & 404 static file do NOT get immutable Cache-Control
        s_unver = client.get("/static/dashboard/main.js")
        assert s_unver.status_code == 200
        assert "immutable" not in s_unver.headers.get("cache-control", "")

        s_missing = client.get("/static/dashboard/does-not-exist-xyz.js?v=test")
        assert s_missing.status_code == 404
        assert "immutable" not in s_missing.headers.get("cache-control", "")
    finally:
        app.dependency_overrides.clear()


def test_get_quota_attaches_connector_limit_and_unit_from_registry():
    from fastapi.testclient import TestClient

    from app.api.jobs import get_jobs_repo, get_jobs_settings
    from app.config.settings import Settings
    from app.main import app
    from persistence.models.corpus import QuotaUsageDoc

    class _PresetQuotaDoc(QuotaUsageDoc):
        limit: int | None = None
        unit: str | None = None

    docs = [
        QuotaUsageDoc(id="q1", connector="x_api", period="2026-12", units_used=120, calls=4),
        QuotaUsageDoc(id="q2", connector="apify", period="2026-12", units_used=5, calls=5),
        QuotaUsageDoc(id="q3", connector="app_store", period="2026-12-29", units_used=10, calls=10),
        QuotaUsageDoc(id="q4", connector="unregistered_src", period="2026-12", units_used=3, calls=1),
        _PresetQuotaDoc(
            id="q5",
            connector="x_api",
            period="2026-11",
            units_used=50,
            calls=2,
            limit=999,
            unit="custom_unit",
        ),
    ]

    class _Repo:
        async def list_quota_usage(self, periods):
            return docs

    settings = Settings(
        _env_file=None,
        X_BEARER_TOKEN="x-test-token",
        APIFY_TOKEN="apify-test-token",
        APIFY_ACTORS="actor/one",
        MAX_TOS_RISK="high",
        MONTHLY_BUDGET_USD=10.0,
    )
    app.dependency_overrides[get_jobs_repo] = lambda: _Repo()
    app.dependency_overrides[get_jobs_settings] = lambda: settings
    try:
        resp = TestClient(app).get("/api/quota")
        assert resp.status_code == 200
        by_id = {row["_id"]: row for row in resp.json()}

        assert by_id["q1"]["limit"] == 1600
        assert by_id["q1"]["unit"] == "post_read"

        assert by_id["q2"]["limit"] == 50
        assert by_id["q2"]["unit"] == "actor_run"

        assert by_id["q3"]["limit"] is None
        assert by_id["q3"]["unit"] == "request"

        assert "limit" not in by_id["q4"]
        assert "unit" not in by_id["q4"]

        assert by_id["q5"]["limit"] == 999
        assert by_id["q5"]["unit"] == "custom_unit"
    finally:
        app.dependency_overrides.clear()
