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
