# Research Desk UX 3-Stage Overhaul, Modular UI, Performance & P0 Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign Research Desk into a clear 3-stage guided workflow (Khám phá → Phân tích → Kiểm chứng & Vận hành) with a zero-build modular frontend, expanded Style B `ui-kit`, fast-path backend APIs/MongoDB aggregation, and fixes for all 7 confirmed P0 bugs.

**Architecture:** The backend adds a single lightweight `GET /api/dashboard/bootstrap` endpoint, enriches `PersistentClusterDoc` with verified verbatim quotes and cluster content hashes (powering zero-extra-query UI cards and fixing MCP cluster cross-contamination), caches Niche Scout 24h in `validation_cache`, moves watch LLM keyword expansion to `BackgroundTasks`, adds per-`(job, watch)` concurrency guards, and upgrades MongoDB indexing + `$group` aggregation. The frontend splits the monolithic 1,205-line `dashboard.html` into a ~220-line accessible shell plus native ES modules under `app/static/dashboard/` and reusable WCAG-compliant Style B components in `app/static/ui-kit/`.

**Tech Stack:** Python 3.12, FastAPI, Motor (async MongoDB), Pydantic v2, APScheduler 3.x, `markdown-it-py`, `mcp` (FastMCP), vanilla HTML/CSS/ES Modules (zero bundler), `pytest`, `pytest-asyncio`, Node.js (for JS unit tests), Playwright (for visual QA).

**Spec:** [docs/superpowers/specs/2026-12-29-research-desk-ux-performance-design.md](../specs/2026-12-29-research-desk-ux-performance-design.md)

## Global Constraints

- Zero frontend build tools: pure HTML/CSS/ES Modules served statically by FastAPI at `/static/`.
- Style B ("calm light") WCAG AA contrast `>= 4.5:1` using existing `app/static/ui-kit/tokens.css` variables only; no purple/indigo hex codes (`#6366f1`, `#8b5cf6`, `#7c3aed`, `#4f46e5`), no emoji icons, no generic CTA text (`Submit`, `Click here`, `Learn more`).
- Preserve exact 6 screen IDs (`opportunities`, `report`, `alerts`, `scout`, `portfolio`, `weights`) matching `app/guides/*.md`, `tests/test_guides.py`, `tests/test_dashboard_shell.py`, and MCP `get_operating_guide`.
- `app/static/ui-kit/` remains the source of truth synced via `python scripts/ui_kit_checksums.py --write` into `DESIGN.md` and cache-busted in `app/ui_templates/dashboard.html`.
- Zero inline `onclick="..."` handlers in `dashboard.html`; all interactive elements use delegated `data-action="..."`.
- Zero regression across all existing non-live tests (`pytest tests/ -m "not live"`).
- Explicitly declare `mcp>=1.19.0,<2` in `pyproject.toml` and `requirements.txt`.

## Review Focus

1. **Legacy `pain_clusters` without `item_content_hashes` / `evidence_quotes`:** Pre-upgrade Mongo documents lack both fields; MCP exports (`export_viral_hook_bank`, `export_seo_brief`) must gracefully fall back to watch-level evidence instead of returning empty arrays, and UI cards must render cleanly without errors (pinned in Task 2 & Task 7 tests).
2. **Concurrent vs stuck (>120 min) job deduplication:** Triggering `collect`/`analyze` while an active `running` job (< 2h old) matches `(job, watch_slug)` must return `409 Conflict`, whereas a stuck `running` job older than 120 minutes must NOT block a fresh trigger, and a different watch must succeed with `202` (pinned in Task 4 tests).
3. **Empty DB & Calibrate Gate deadlock prevention:** Fresh DB with 0 watches/reviews/postmortems and unconfigured PostHog/Supabase must return `200` on `/api/dashboard/bootstrap` with `calibration_readiness.ready == False`; adding live decisive reviews/postmortems (`>= 6` total with both positive and negative) must immediately make `ready == True` even when saved calibration has `0/0` counts (pinned in Task 5 & Task 7 tests).
4. **XSS payloads in scraped quotes / Deep-Dive HTML:** Raw `<script>`, `<img onerror=...>`, and `javascript:` links in scraped quotes or Deep-Dive markdown must be escaped/stripped in `POST /api/watches/{slug}/deep-dive` (`html` field) and in frontend `esc()` / `quote-box` rendering (pinned in Task 4 & Task 7 tests).
5. **In-memory test doubles lacking `.aggregate()`:** Offline tests injecting fake collections without MongoDB `.aggregate()` must continue passing via clean fallback, while real MongoDB executes the `$sort -> $group` pipeline (pinned in Task 1 & Task 5 tests).

---

## File Structure Map

### Modified Backend Files
- `pyproject.toml`, `requirements.txt` — explicit `mcp>=1.19.0,<2` dependency.
- `persistence/mongo.py` — add `deep_dives`, `validation_cache` (+ TTL), `cursors.paused_until`, `quota_usage.period` indexes; remove duplicate `pain_points.run_id` call.
- `persistence/governance_repository.py` — rewrite `list_latest_finops_snapshots` to `$sort -> $group -> $replaceRoot -> $sort -> $limit` with fake-collection fallback.
- `persistence/models/corpus.py` — add optional `evidence_quotes`, `item_content_hashes`, `confidence`, `reliability_score`, `platform_verdict`, `wtp_explicit_count`, `top_terms` to `PersistentClusterDoc`.
- `analysis/persistence_tracker.py` — populate enriched `PersistentClusterDoc` fields in `persist_scored_clusters`.
- `mcp_server/server.py` — filter `_gather_cluster_evidence` by `cluster.item_content_hashes` (with legacy fallback).
- `connectors/base.py` — add `persist_page_token: bool = False` on `Connector`.
- `connectors/apify.py` — check both `f"{actor_id}:{raw_id}"` and `raw_id` against `seen_set`.
- `collection/collect.py` — only persist `res.next_page_token` when `connector.persist_page_token` is `True`.
- `collection/alerts.py` — when explicit `watch_slug` is not found, evaluate `watches = []` instead of falling back to all active watches.
- `governance/live_evaluator.py` — verify 30-day revenue window when `days_live >= 30` and short window reports 0 paid orders.
- `jobs/scheduler.py` — add `_scheduled_finops_anomaly_check()` registered as `finops_anomaly_15m` (`minute="*/15"`).
- `app/api/watches.py` — move `expand_watch_keywords` to `BackgroundTasks` on `POST /api/watches`; return sanitized `html` in `POST /api/watches/{slug}/deep-dive`; coerce report counters to `int`.
- `app/api/jobs.py` — pass `db` to `niche_scout`, add 24h `validation_cache` + `refresh` param + niche `description`/`keywords`; add `_INFLIGHT_JOBS` + active-running DB dedup (`409` if < 2h); wrap per-watch `try/except` in `_run_analyze_job`; expose `get_inflight_jobs()` for bootstrap.
- `app/api/ui.py` — add `GET /api/dashboard/bootstrap`; cache `dashboard.html` in memory with automatic `?v=<sha8>` hashing for `/static/dashboard/*`.

### Modified / Created Frontend & Guide Files
- `app/static/ui-kit/components.css`, `app/static/ui-kit/guide-drawer.js`, `DESIGN.md` — add shared Style B components (`.stepper`, `.subtabs`, `.filter-bar`, `.progress-bar`, `.skeleton`, `.detail-drawer`, `.nav-badge`, `.sparkline`, `.quote-box`) and update checksums.
- `app/ui_templates/dashboard.html` — ~220-line clean semantic shell + 5 accessible modals, 0 inline `onclick`.
- `app/static/dashboard/dashboard.css` — Research Desk domain styles.
- `app/static/dashboard/api.js` — tiered timeouts + `AbortController` per key.
- `app/static/dashboard/state.js` — centralized store + per-tab/watch TTL cache + sequence guards.
- `app/static/dashboard/logic.js` — pure functions (`scopedAlerts`, `computeCalibrateReadiness`, `computeWatchStage`, `filterOpportunities`, `buildSparklineData`, `alertMeta`, `slugify`).
- `app/static/dashboard/ui.js` — `esc()`, `codeSpans()`, `withBusy()`, `renderSkeleton()`, accessible modals (`openModal`/`closeModal` with focus trap & `Esc`), `toast()`.
- `app/static/dashboard/jobs-poller.js` — 3s live polling when jobs are running + topbar `#job-status-pill` + auto-refresh on completion.
- `app/static/dashboard/modals.js` — Watch create/edit, Deep-Dive HTML/MD toggle, Experiment create/edit (dropdowns + number inputs + `revenue_usd`/`window_days`), Postmortem, Manual FinOps entry.
- `app/static/dashboard/detail-drawer.js` — cluster slide-over drawer (SVG sparkline + weekly table + 5 score bars + full quotes + 1-click Deep-Dive / Experiment).
- `app/static/dashboard/screens/{scout,opportunities,report,portfolio,alerts,weights}.js` — 6 modular screen renderers.
- `app/static/dashboard/main.js` — bootstrap -> hash router -> lazy tab loader -> single delegated click/input handler.
- `app/guides/{scout,opportunities,report,portfolio,alerts,weights}.md` — synced guides matching new UX and API routes.

### Test Files Created / Updated
- `tests/test_dashboard_bootstrap_and_perf.py` (new)
- `tests/test_p0_reliability_fixes.py` (new)
- `tests/test_hook_and_seo_exports.py`, `tests/test_governance_api_and_mcp.py`, `tests/test_jobs_cli.py`, `tests/test_watches_jobs_api.py`, `tests/test_dashboard_js.py`, `tests/test_dashboard_shell.py`, `tests/test_ui_kit.py`, `tests/test_guides.py`

---

### Task 1: Dependency Declaration, MongoDB Indexes/TTL & FinOps `$group` Aggregation

**Files:**
- Modify: `pyproject.toml:6-27`, `requirements.txt:1-21`
- Modify: `persistence/mongo.py:27-100`
- Modify: `persistence/governance_repository.py:146-164`
- Create: `tests/test_dashboard_bootstrap_and_perf.py`

**Interfaces:**
- Consumes: `GovernanceRepository`, `persistence.mongo.ensure_indexes`
- Produces:
  - `GovernanceRepository.list_latest_finops_snapshots(limit: int = 20) -> list[FinopsSnapshotDoc]` using MongoDB aggregation pipeline when `hasattr(self.db.finops_snapshots, "aggregate")`, with fallback for fake test doubles.
  - `ensure_corpus_indexes(db)` creating indexes on `deep_dives`, `validation_cache` (`cache_key` unique + `expires_at` TTL), `cursors.paused_until`, `quota_usage.period`.

- [ ] **Step 1: Write failing tests for Mongo indexes, `$group` aggregation, and fake-collection fallback**

Create `tests/test_dashboard_bootstrap_and_perf.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_dashboard_bootstrap_and_perf.py -v`
Expected: FAIL on missing `deep_dives`/`validation_cache` indexes, duplicate `pain_points.run_id`, and `AssertionError: Must use aggregate()`.

- [ ] **Step 3: Implement dependency declaration, Mongo indexes/TTL, and `$group` aggregation**

1. Add `"mcp>=1.19.0,<2",` to `dependencies` in `pyproject.toml` and `mcp>=1.19.0,<2` to `requirements.txt`.
2. In `persistence/mongo.py`:
   - Remove the duplicate `await db.pain_points.create_index("run_id")` on line 44 (already created in the loop on lines 32–40).
   - In `ensure_corpus_indexes(db)`:
     ```python
     await db.cursors.create_index("paused_until")
     await db.quota_usage.create_index("period")
     await db.deep_dives.create_index(
         [("watch_slug", 1), ("cluster_slug", 1), ("generated_at", -1)]
     )
     await db.validation_cache.create_index("cache_key", unique=True)
     await db.validation_cache.create_index("expires_at", expireAfterSeconds=0)
     ```
3. In `persistence/governance_repository.py`, replace `list_latest_finops_snapshots`:
   ```python
   async def list_latest_finops_snapshots(
       self, *, limit: int = 20
   ) -> list[FinopsSnapshotDoc]:
       """Return strictly the latest FinOps snapshot per app_id, newest first."""
       coll = self.db.finops_snapshots
       if hasattr(coll, "aggregate"):
           pipeline: list[dict[str, Any]] = [
               {"$sort": {"evaluated_at": -1}},
               {"$group": {"_id": "$app_id", "doc": {"$first": "$$ROOT"}}},
               {"$replaceRoot": {"newRoot": "$doc"}},
               {"$sort": {"evaluated_at": -1}},
               {"$limit": limit},
           ]
           out: list[FinopsSnapshotDoc] = []
           async for raw in coll.aggregate(pipeline):
               if not raw.get("app_id"):
                   continue
               raw["_id"] = str(raw["_id"])
               out.append(FinopsSnapshotDoc.model_validate(raw))
           return out

       seen_apps: set[str] = set()
       out = []
       cursor = coll.find({}).sort("evaluated_at", -1)
       async for raw in cursor:
           app_id = raw.get("app_id")
           if not app_id or app_id in seen_apps:
               continue
           seen_apps.add(app_id)
           raw["_id"] = str(raw["_id"])
           out.append(FinopsSnapshotDoc.model_validate(raw))
           if len(out) >= limit:
               break
       return out
   ```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_dashboard_bootstrap_and_perf.py tests/test_governance_api_and_mcp.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml requirements.txt persistence/mongo.py persistence/governance_repository.py tests/test_dashboard_bootstrap_and_perf.py
git commit -m "perf(mongo): add missing perf/TTL indexes, FinOps \$group aggregation and explicit mcp dep"
```

---

### Task 2: Enrich `PersistentClusterDoc` with Evidence Quotes & Hashes + Fix P0-2 MCP Cluster Isolation

**Files:**
- Modify: `persistence/models/corpus.py:168-196`
- Modify: `analysis/persistence_tracker.py:167-228`
- Modify: `mcp_server/server.py:240-315`
- Modify: `tests/test_hook_and_seo_exports.py`

**Interfaces:**
- Consumes: `PainCluster.top_quotes`, `PainCluster.top_terms`, `PainCluster.wtp_explicit_count`, `PainCluster.signals[i].content_hash`, `ScoredOpportunity.reliability`, `ScoredOpportunity.app_vs_web`.
- Produces:
  - `PersistentClusterDoc` new optional fields (defaults safe for legacy DB docs):
    - `evidence_quotes: list[dict[str, Any]] = []` (each `{quote, platform, market, rating, url, kind}`)
    - `item_content_hashes: list[str] = []` (up to 100 unique hashes)
    - `confidence: Literal["HIGH", "MEDIUM", "LOW"] | None = None`
    - `reliability_score: int | None = None`
    - `platform_verdict: str | None = None`
    - `wtp_explicit_count: int = 0`
    - `top_terms: list[str] = []`
  - `ResearchMCPService._gather_cluster_evidence(watch_slug, cluster_slug)` filtering strictly by `cluster.item_content_hashes` when present, with legacy fallback when empty.

- [ ] **Step 1: Write failing tests for cluster evidence persistence and MCP cluster isolation (including legacy fallback)**

Append to `tests/test_hook_and_seo_exports.py`:

```python
async def test_persist_scored_clusters_stores_evidence_quotes_and_content_hashes():
    from analysis.cluster import EvidenceQuote, PainCluster
    from analysis.filter import PainSignal
    from analysis.persistence_tracker import persist_scored_clusters, summarize_weekly_series
    from analysis.scoring import AppVsWebVerdict, ReliabilityAudit, ScoredOpportunity
    from persistence.models.corpus import WatchDoc

    stored_clusters: list[dict] = []

    class _FakeClusterColl:
        async def find_one_and_update(self, flt, upd, upsert=False, return_document=None):
            doc = dict(upd.get("$set", {}))
            doc.update(upd.get("$setOnInsert", {}))
            doc["_id"] = "cl-1"
            stored_clusters.append(doc)
            return doc

    class _FakeMetricsColl:
        async def update_one(self, *args, **kwargs):
            return None

    fake_db = type("DB", (), {"pain_clusters": _FakeClusterColl(), "cluster_metrics": _FakeMetricsColl()})()
    watch = WatchDoc(id="w1", slug="finance", name="Finance", markets=["vn"])
    sig = PainSignal(
        item_id="i1", platform="app_store", market="vn", lang="vi", kind="review",
        parent_id="app1", url="https://apps.apple.com/1", title="", excerpt="Mất hết dữ liệu sau khi đổi máy",
        full_text="Mất hết dữ liệu sau khi đổi máy", author_hash="a1", published_at=None,
        rating=1, likes=3, severity=5.0, wtp_signal="explicit", content_hash="hash-sync-1",
    )
    quote = EvidenceQuote(
        item_id="i1", platform="app_store", market="vn", lang="vi", kind="review",
        url="https://apps.apple.com/1", excerpt="Mất hết dữ liệu sau khi đổi máy",
        rating=1, likes=3, wtp_signal="explicit", author_prefix="a1", published_at=None,
    )
    cl = PainCluster(
        slug="sync-backup-data-loss", title="Mất dữ liệu & đồng bộ", description="Backup fail",
        trend_query_en="backup", trend_query_vi="sao lưu", total_raw_mentions=5, capped_mentions=5,
        unique_authors=4, platforms=["app_store"], markets=["vn"], weeks_active=2,
        review_1_3_count=5, social_count=0, avg_severity=4.8, wtp_explicit_count=2,
        wtp_implicit_count=1, platform_hint_counts={"mobile:offline": 3},
        top_terms=["mất dữ liệu", "sao lưu"], top_quotes=[quote], signals=[sig],
    )
    opp = ScoredOpportunity(
        cluster=cl, importance=8.0, satisfaction=5.0, odi_score=11.0,
        freq_norm=0.7, wtp_norm=1.0, trend_norm=0.8, feasibility_norm=0.78,
        total_score=74.5, verdict="BUILD",
        app_vs_web=AppVsWebVerdict("MOBILE_APP", 6, 0, ["mobile:offline"], "mobile"),
        reliability=ReliabilityAudit("HIGH", 78),
    )

    saved = await persist_scored_clusters(
        fake_db, watch, [opp], {"sync-backup-data-loss": summarize_weekly_series(cl.slug, {"2026-W52": 5})}
    )
    assert len(saved) == 1
    assert saved[0].item_content_hashes == ["hash-sync-1"]
    assert len(saved[0].evidence_quotes) == 1
    assert saved[0].evidence_quotes[0]["quote"] == "Mất hết dữ liệu sau khi đổi máy"
    assert saved[0].confidence == "HIGH"
    assert saved[0].reliability_score == 78
    assert saved[0].platform_verdict == "MOBILE_APP"
    assert saved[0].top_terms == ["mất dữ liệu", "sao lưu"]


async def test_mcp_hook_bank_isolates_quotes_by_cluster_and_falls_back_for_legacy_clusters():
    from mcp_server.server import ResearchMCPService
    from persistence.models.corpus import ExtractedPainDoc, ItemDoc, PersistentClusterDoc, WatchDoc

    class _FakeCursor:
        def __init__(self, rows):
            self._rows = list(rows)

        def sort(self, *args, **kwargs):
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

    class _FakeColl:
        def __init__(self, rows):
            self.rows = list(rows)

        async def find_one(self, flt, sort=None):
            for r in self.rows:
                if all(r.get(k) == v for k, v in flt.items()):
                    return dict(r)
            return None

        def find(self, flt):
            out = []
            for r in self.rows:
                ok = True
                for k, v in flt.items():
                    if isinstance(v, dict) and "$in" in v:
                        val = r.get(k)
                        if isinstance(val, list):
                            if not any(x in v["$in"] for x in val):
                                ok = False
                        elif val not in v["$in"]:
                            ok = False
                    elif r.get(k) != v:
                        ok = False
                if ok:
                    out.append(dict(r))
            return _FakeCursor(out)

    watch = WatchDoc(id="w1", slug="finance", name="Finance", markets=["vn"])
    cl_sync = PersistentClusterDoc(
        id="c1", watch_slug="finance", cluster_slug="sync-loss", title="Sync Loss",
        item_content_hashes=["h-sync"],
    )
    cl_ads = PersistentClusterDoc(
        id="c2", watch_slug="finance", cluster_slug="ads-pain", title="Ads Pain",
        item_content_hashes=["h-ads"],
    )
    cl_legacy = PersistentClusterDoc(
        id="c3", watch_slug="finance", cluster_slug="legacy-cluster", title="Legacy",
        item_content_hashes=[],
    )
    items = [
        ItemDoc(
            id="i1", platform="app_store", platform_item_id="1", kind="review",
            url="https://example.com/1", text="Đổi máy là mất hết dữ liệu cả năm rất bực",
            market="vn", lang="vi", watch_ids=["w1"], content_hash="h-sync",
        ).model_dump(by_alias=True),
        ItemDoc(
            id="i2", platform="google_play", platform_item_id="2", kind="review",
            url="https://example.com/2", text="Mở app lên là quảng cáo che hết màn hình",
            market="vn", lang="vi", watch_ids=["w1"], content_hash="h-ads",
        ).model_dump(by_alias=True),
    ]
    pains = [
        ExtractedPainDoc(
            id="p1", content_hash="h-sync", model="gemini", item_id="i1",
            platform="app_store", market="vn", lang="vi",
            evidence_quote="Đổi máy là mất hết dữ liệu cả năm",
        ).model_dump(by_alias=True),
        ExtractedPainDoc(
            id="p2", content_hash="h-ads", model="gemini", item_id="i2",
            platform="google_play", market="vn", lang="vi",
            evidence_quote="Mở app lên là quảng cáo che hết màn hình",
        ).model_dump(by_alias=True),
    ]
    db = type(
        "DB",
        (),
        {
            "watches": _FakeColl([watch.model_dump(by_alias=True)]),
            "pain_clusters": _FakeColl([
                cl_sync.model_dump(by_alias=True),
                cl_ads.model_dump(by_alias=True),
                cl_legacy.model_dump(by_alias=True),
            ]),
            "items": _FakeColl(items),
            "extracted_pains": _FakeColl(pains),
            "validation_cache": _FakeColl([]),
        },
    )()

    svc = ResearchMCPService(db)  # type: ignore[arg-type]
    sync_bank = await svc.export_viral_hook_bank("finance", "sync-loss", market="vn")
    ads_bank = await svc.export_viral_hook_bank("finance", "ads-pain", market="vn")
    legacy_bank = await svc.export_viral_hook_bank("finance", "legacy-cluster", market="vn")

    sync_quotes = [q["quote"] for axis in sync_bank["axes"].values() for q in axis]
    ads_quotes = [q["quote"] for axis in ads_bank["axes"].values() for q in axis]
    legacy_quotes = [q["quote"] for axis in legacy_bank["axes"].values() for q in axis]

    assert any("mất hết dữ liệu" in q for q in sync_quotes)
    assert not any("quảng cáo" in q for q in sync_quotes)
    assert any("quảng cáo" in q for q in ads_quotes)
    assert not any("mất hết dữ liệu" in q for q in ads_quotes)
    assert len(legacy_quotes) >= 1  # Legacy cluster without hashes still degrades cleanly
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_hook_and_seo_exports.py -k "persist_scored_clusters or isolates_quotes" -v`
Expected: FAIL (`PersistentClusterDoc` lacks `item_content_hashes`, and `sync_quotes` contains `"quảng cáo"`).

- [ ] **Step 3: Implement `PersistentClusterDoc` enrichment and MCP cluster filtering**

1. In `persistence/models/corpus.py`, add optional fields to `PersistentClusterDoc`:
   ```python
   evidence_quotes: list[dict[str, Any]] = Field(default_factory=list)
   item_content_hashes: list[str] = Field(default_factory=list)
   confidence: Literal["HIGH", "MEDIUM", "LOW"] | None = None
   reliability_score: int | None = None
   platform_verdict: str | None = None
   wtp_explicit_count: int = 0
   top_terms: list[str] = Field(default_factory=list)
   ```
2. In `analysis/persistence_tracker.py` inside `persist_scored_clusters()`:
   ```python
   evidence_quotes = [
       {
           "quote": q.excerpt,
           "platform": q.platform,
           "market": q.market,
           "rating": q.rating,
           "url": q.url,
           "kind": q.kind,
       }
       for q in cl.top_quotes[:5]
   ]
   item_content_hashes = list(
       dict.fromkeys(s.content_hash for s in cl.signals if getattr(s, "content_hash", ""))
   )[:100]
   confidence = opp.reliability.confidence if opp.reliability else None
   reliability_score = opp.reliability.confidence_score if opp.reliability else None
   platform_verdict = opp.app_vs_web.recommendation if opp.app_vs_web else None
   ```
   Pass these fields into `PersistentClusterDoc(...)`.
3. In `mcp_server/server.py` inside `_gather_cluster_evidence()`:
   - Load `items` for competitor profiles (`app_listing`) and quotes.
   - Build `cluster_hashes = set(cluster.item_content_hashes or [])`.
   - When `cluster_hashes` is non-empty:
     - Fetch items matching `{"watch_ids": {"$in": watch_keys}, "content_hash": {"$in": list(cluster_hashes)}}` (limit 200) for `cluster_items`, and build `items_by_hash` / `items_by_id` from `cluster_items` so `db.extracted_pains.find({"content_hash": {"$in": list(items_by_hash.keys())}})` and the review/post fallback strictly include ONLY items belonging to `cluster_slug`.
     - Keep `comp_items = await self.repo.search_items(watch_keys=watch_keys, limit=200)` for `build_competitor_profiles(comp_items)` so competitor metadata stays complete.
   - When `cluster_hashes` is empty (legacy pre-upgrade clusters): fall back to watch-level items exactly as before.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_hook_and_seo_exports.py tests/test_part2_extraction_persistence.py tests/test_part3_deep_dive_mcp.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add persistence/models/corpus.py analysis/persistence_tracker.py mcp_server/server.py tests/test_hook_and_seo_exports.py
git commit -m "feat(clusters,mcp): persist evidence quotes/hashes on pain_clusters and isolate MCP exports by cluster_slug"
```

---

### Task 3: Fix P0-3, P0-4, P0-5, P0-6, P0-7 Backend Reliability Bugs

**Files:**
- Modify: `connectors/base.py:102-123`
- Modify: `connectors/apify.py:125-155`
- Modify: `collection/collect.py:165-178`
- Modify: `collection/alerts.py:96-105`
- Modify: `governance/live_evaluator.py:100-156`
- Modify: `jobs/scheduler.py:85-185`
- Modify: `tests/test_jobs_cli.py:30-45`, `tests/test_governance_api_and_mcp.py:675-695`
- Create: `tests/test_p0_reliability_fixes.py`

**Interfaces:**
- Produces:
  - `Connector.persist_page_token: bool = False` (default `False` so incremental runs do not drift backward via pagination tokens).
  - `jobs.scheduler._scheduled_finops_anomaly_check()` registered under ID `"finops_anomaly_15m"` (`CronTrigger(minute="*/15")`).
  - `evaluate_and_dispatch_alerts(..., watch_slug="missing")` returning `[]` without scanning unrelated watches.

- [ ] **Step 1: Write failing tests covering P0-3, P0-4, P0-5, P0-6, P0-7**

Create `tests/test_p0_reliability_fixes.py`:

```python
"""Regression tests for P0-3..P0-7: Apify dedup, cursor pagination, FinOps 30d window, 15m anomaly job, alert watch scope."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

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
    ledger = QuotaLedger(repo)  # type: ignore[arg-type]
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-123")
    pq = PlannedQuery(
        connector="dummy",
        query_key="qk1",
        query=Query(watch_id="w1", text="kw", lang="en", market="us"),
    )
    await _run_connector_queries(
        _DummyConnector(), [pq], repo=repo, ledger=ledger, settings=settings, budget=10, salt="salt-123"  # type: ignore[arg-type]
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


def test_scheduler_registers_15m_finops_anomaly_job():
    sched = build_scheduler(Settings(_env_file=None))
    jobs = {j.id: j for j in sched.get_jobs()}
    assert "finops_anomaly_15m" in jobs
    fields = {f.name: str(f) for f in jobs["finops_anomaly_15m"].trigger.fields}
    assert fields["minute"] == "*/15"
    assert str(jobs["finops_anomaly_15m"].trigger.timezone) == SCHEDULER_TIMEZONE
    assert jobs["finops_anomaly_15m"].max_instances == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_p0_reliability_fixes.py -v`
Expected: FAIL across all 5 tests.

- [ ] **Step 3: Implement P0-3..P0-7 fixes and update existing scheduler job-set assertions**

1. `connectors/base.py`: Add `persist_page_token: bool = False` class attribute on `Connector`.
2. `connectors/apify.py:130`:
   ```python
   item_id = f"{actor_id}:{raw_id}"
   if item_id in seen_set or raw_id in seen_set:
       continue
   ```
   and reuse `platform_item_id=item_id`.
3. `collection/collect.py:173`:
   ```python
   page_token=res.next_page_token if getattr(connector, "persist_page_token", False) else None,
   ```
4. `collection/alerts.py:98-100`:
   ```python
   if watch_slug is not None:
       w = await repo.get_watch_by_slug(watch_slug)
       watches = [w] if w is not None else []
   else:
       watches = await repo.list_watches(active_only=True)
   ```
   Also skip paused-cursor / quota alerts when an explicit `watch_slug` was requested and not found (`if watch_slug is not None and not watches: return []`).
5. `governance/live_evaluator.py`: After computing `days_live`, if `sb_client.configured and days_live >= 30 and window_days < 30 and int(sb_rev.get("paid_orders_count", 0)) == 0`:
   ```python
   sb_30d = await sb_client.fetch_revenue_summary(app_id, window_days=30)
   if sb_30d.get("status") != "error" and int(sb_30d.get("paid_orders_count", 0)) > 0:
       sb_rev = sb_30d
   ```
6. `jobs/scheduler.py`: Add `async def _scheduled_finops_anomaly_check() -> None` (skips if `not ph_client.configured`, collects target `app_id`s from `GovernanceRepository`, runs `ph_client.fetch_15m_anomalies`, dispatches breached anomalies via `evaluate_and_dispatch_finops_alerts(settings, db, [], anomalies, now=now)`) and register in `build_scheduler()` under `id="finops_anomaly_15m"`, `trigger=CronTrigger(minute="*/15", timezone=SCHEDULER_TIMEZONE)`, `max_instances=1`.
7. Update expected scheduler job ID sets in `tests/test_jobs_cli.py:38` and `tests/test_governance_api_and_mcp.py:681` to include `"finops_anomaly_15m"`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_p0_reliability_fixes.py tests/test_part4_connectors_alerts_api.py tests/test_jobs_cli.py tests/test_governance_api_and_mcp.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add connectors/base.py connectors/apify.py collection/collect.py collection/alerts.py governance/live_evaluator.py jobs/scheduler.py tests/test_p0_reliability_fixes.py tests/test_jobs_cli.py tests/test_governance_api_and_mcp.py
git commit -m "fix(p0): apify dedup, cross-run page_token, 30d FinOps window, 15m anomaly schedule and alert watch scope"
```

---

### Task 4: API Fast-Paths — Async Watch Expansion, Scout 24h Cache, Job Dedup Lock & Deep-Dive HTML

**Files:**
- Modify: `app/api/watches.py:55-95`, `app/api/watches.py:130-223`
- Modify: `app/api/jobs.py:1-180`
- Modify: `tests/test_dashboard_bootstrap_and_perf.py`

**Interfaces:**
- Consumes: `render_untrusted_html`, `expand_watch_keywords`, `scout_best_niche`, `scout_underserved_niches`.
- Produces:
  - `POST /api/watches` returns `201` immediately (`keywords_expanded=False`) and schedules keyword expansion in `BackgroundTasks` when `settings.llm_enabled`.
  - `POST /api/jobs/scout?mode=blue-ocean|broad&refresh=false` returns `{mode, cached, cached_at, niches: [{slug, name, description, keywords, score, apps_found, dissatisfaction_pct, ...}]}` cached 24h in `db.validation_cache` under `niche_scout:{mode}` and passing `db=db` to `niche_scout`.
  - `POST /api/jobs/{collect,analyze,cleanup}` returns `409 Conflict` if an identical `(job, watch)` is already running (`< 120` min old) or in `_INFLIGHT_JOBS`; `_run_analyze_job` isolates per-watch errors; `get_inflight_jobs() -> list[dict]` exported for Task 5 bootstrap.
  - `POST /api/watches/{slug}/deep-dive` returns sanitized `"html"` alongside `"markdown"`.

- [ ] **Step 1: Write failing tests for async Watch creation, Scout 24h cache, Job dedup 409 (including >2h stuck bypass), per-watch analyze error isolation, and Deep-Dive XSS-safe HTML**

Append to `tests/test_dashboard_bootstrap_and_perf.py`:

```python
from fastapi.testclient import TestClient

from app.api.jobs import _INFLIGHT_JOBS, get_jobs_db, get_jobs_repo, get_jobs_settings
from app.api.watches import get_corpus_repo, get_watch_settings
from app.config.settings import Settings
from app.main import app
from persistence.models.corpus import JobRunDoc, WatchDoc, WatchKeywords


def test_create_watch_schedules_async_keyword_expansion_and_returns_fast(monkeypatch):
    import app.api.watches as watches_api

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
    finally:
        app.dependency_overrides.clear()


def test_scout_endpoint_caches_24h_passes_db_and_includes_watch_prefill_fields(monkeypatch):
    import app.api.jobs as jobs_api
    from analysis.niche_scout import BlueOceanScore, CandidateNiche

    calls: list[Any] = []

    async def _fake_scout(settings, *, db=None):
        calls.append(db)
        niche = CandidateNiche(
            slug="shift-work-pay", name="Shift Work", description="Overtime tracking",
            vi_keyword="tính lương ca", en_keyword="shift tracker", zh_keyword="排班",
            trends_vi="lương ca", trends_en="shift tracker",
        )
        return [
            BlueOceanScore(
                niche=niche, apps_found=10, total_ratings=12000, max_app_ratings=8000,
                avg_rating=3.9, stale_apps_count=2, dissatisfaction_pct=42.5,
                trends=[], low_competition_score=30.0, incumbent_weakness_score=25.0,
                proven_demand_score=20.0, blue_ocean_score=75.0,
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
        assert d1["niches"][0]["description"] == "Overtime tracking"
        assert d1["niches"][0]["keywords"]["vi"] == ["tính lương ca"]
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
    import app.api.jobs as jobs_api

    ran: list[str | None] = []

    async def _fake_collect(settings, db, *, watch_slug=None):
        ran.append(watch_slug)

    monkeypatch.setattr(jobs_api, "run_collect", _fake_collect)
    _INFLIGHT_JOBS.clear()

    now = datetime.now(timezone.utc)
    active_job = JobRunDoc(id="j-live", job="collect", watch_slug="w-busy", status="running", started_at=now - timedelta(minutes=5))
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

        # Stuck job (>120m) does NOT block re-running
        r_stuck = client.post("/api/jobs/collect?watch=w-stuck")
        assert r_stuck.status_code == 202

        # Different watch succeeds
        r_other = client.post("/api/jobs/collect?watch=w-free")
        assert r_other.status_code == 202
        assert ran == ["w-stuck", "w-free"]
    finally:
        _INFLIGHT_JOBS.clear()
        app.dependency_overrides.clear()


def test_deep_dive_returns_sanitized_html_escaping_xss(monkeypatch):
    import app.api.watches as watches_api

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
        assert "javascript:" not in html
        assert "<img" not in html
        assert "<h1>Memo</h1>" in html
    finally:
        app.dependency_overrides.clear()


async def test_run_analyze_job_isolates_per_watch_failure_and_still_dispatches_alerts(monkeypatch):
    import app.api.jobs as jobs_api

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
        def __init__(self, rows): self._rows = rows
        def sort(self, *a, **kw): return self
        def __aiter__(self): self._it = iter(self._rows); return self
        async def __anext__(self):
            try: return next(self._it)
            except StopIteration as exc: raise StopAsyncIteration from exc

    class _WatchesColl:
        def find(self, flt):
            return _FakeCursor([
                WatchDoc(id="w1", slug="bad-watch", name="Bad", markets=["vn"]).model_dump(by_alias=True),
                WatchDoc(id="w2", slug="good-watch", name="Good", markets=["vn"]).model_dump(by_alias=True),
            ])

    monkeypatch.setattr(jobs_api, "run_discovery_analysis", _fake_analyze)
    monkeypatch.setattr(jobs_api, "evaluate_and_dispatch_alerts", _fake_alerts)
    fake_db = type("DB", (), {"watches": _WatchesColl()})()

    await jobs_api._run_analyze_job(Settings(_env_file=None), fake_db)  # type: ignore[arg-type]
    assert analyzed == ["bad-watch", "good-watch"]
    assert alerts_called == [None]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_dashboard_bootstrap_and_perf.py -k "create_watch or scout_endpoint or job_dedup or deep_dive" -v`
Expected: FAIL across all 4 tests.

- [ ] **Step 3: Implement API fast-paths in `app/api/watches.py` and `app/api/jobs.py`**

1. In `app/api/watches.py`:
   - Accept `background_tasks: BackgroundTasks` in `create_watch`.
   - Save watch immediately with `keywords=body.keywords, keywords_expanded=False`.
   - When `settings.llm_enabled`, schedule `_expand_watch_keywords_bg(created.slug, created.name, created.description, created.markets, created.keywords, settings, repo)` via `background_tasks.add_task(...)` which calls `expand_watch_keywords(...)` and updates the watch if `expanded` is `True` (swallowing exceptions with `logger.warning`).
   - In `get_watch_report`: coerce `int(doc.get("total_items") or 0)`, `int(doc.get("pain_signal_count") or 0)`, `int(doc.get("opportunity_count") or 0)`.
   - In `create_watch_deep_dive`: include `"html": render_untrusted_html(res.markdown)` in the returned dict.
2. In `app/api/jobs.py`:
   - Add module-level `_INFLIGHT_JOBS: dict[tuple[str, str | None], dict[str, Any]] = {}`, `STUCK_JOB_MINUTES = 120`, and helpers:
     - `get_inflight_jobs() -> list[dict[str, Any]]`
     - `async def _ensure_not_running(repo: CorpusRepository, job: str, watch: str | None) -> None` (checks `_INFLIGHT_JOBS` + recent `running` `JobRunDoc`s within `STUCK_JOB_MINUTES`; raises `HTTPException(status_code=409, detail=...)`).
     - Small async wrapper `_track_inflight(key, coro_fn, *args, **kwargs)` that removes `key` in `finally:` while still invoking `run_collect(settings, db, watch_slug=watch)` with exact existing kwargs.
   - In `_run_analyze_job`: wrap each `run_discovery_analysis(...)` in `try/except Exception as exc: logger.exception(...)` so remaining watches and `evaluate_and_dispatch_alerts` still run.
   - In `trigger_scout`: accept `db: Annotated[AsyncIOMotorDatabase, Depends(get_jobs_db)]` and `refresh: bool = Query(default=False)`.
     - Cache key `f"niche_scout:{mode}"` in `db.validation_cache` (when `db is not None` and `hasattr(db, "validation_cache")`), TTL `timedelta(hours=24)`.
     - Return `{"mode": mode, "cached": False, "cached_at": now.isoformat(), "niches": [...]}` where each niche includes `description` and `keywords: {"vi": [s.niche.vi_keyword], "en": [s.niche.en_keyword], "zh": [s.niche.zh_keyword]}`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_dashboard_bootstrap_and_perf.py tests/test_watches_jobs_api.py tests/test_part4_connectors_alerts_api.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/api/watches.py app/api/jobs.py tests/test_dashboard_bootstrap_and_perf.py
git commit -m "perf(api): async watch keyword expansion, 24h scout cache, job dedup guard and deep-dive HTML"
```

---

### Task 5: `GET /api/dashboard/bootstrap` & Template Asset Caching

**Files:**
- Modify: `app/api/ui.py:1-23`
- Modify: `tests/test_dashboard_bootstrap_and_perf.py`

**Interfaces:**
- Consumes: `CorpusRepository`, `GovernanceRepository`, `build_default_registry`, `get_inflight_jobs`, `DEFAULT_SCORING_WEIGHTS`, `MIN_DECISIVE_SAMPLES`.
- Produces:
  - `GET /api/dashboard/bootstrap` returning `{watches, available_sources, calibration, calibration_readiness, alerts_summary, running_jobs, finops_status, retention_days}`.
  - `GET /ui` serving cached HTML with automatic `?v=<sha8>` query hashes injected onto `/static/dashboard/*` links.

- [ ] **Step 1: Write failing tests for `/api/dashboard/bootstrap` (empty DB, live calibration readiness, watch summaries, unconfigured FinOps) and `/ui` asset cache-busting**

Append to `tests/test_dashboard_bootstrap_and_perf.py`:

```python
from app.api.ui import get_ui_db, get_ui_settings
from persistence.models.corpus import AlertDoc, OpportunityReviewDoc, PersistentClusterDoc
from persistence.models.studio_governance import StudioPostmortemDoc


def test_bootstrap_empty_db_returns_valid_payload():
    class _EmptyColl:
        def find(self, *a, **kw):
            class _C:
                def sort(self, *a, **kw): return self
                def limit(self, *a, **kw): return self
                def __aiter__(self): return self
                async def __anext__(self): raise StopAsyncIteration
            return _C()

        async def find_one(self, *a, **kw):
            return None

    fake_db = type(
        "DB", (), {
            "watches": _EmptyColl(), "pain_clusters": _EmptyColl(), "discovery_reports": _EmptyColl(),
            "scoring_calibrations": _EmptyColl(), "opportunity_reviews": _EmptyColl(),
            "studio_postmortems": _EmptyColl(), "alerts": _EmptyColl(), "job_runs": _EmptyColl(),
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
        assert data["calibration_readiness"]["ready"] is False
        assert data["calibration_readiness"]["min_required"] == 6
        assert data["finops_status"]["configured"] is False
        assert data["retention_days"] == 180
        assert "app_store" in data["available_sources"]
    finally:
        app.dependency_overrides.clear()


def test_bootstrap_computes_live_calibration_readiness_and_watch_summaries():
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
                def __init__(self, items): self._items = items
                def sort(self, *a, **kw): return self
                def limit(self, n): self._items = self._items[:n]; return self
                def __aiter__(self): self._it = iter(self._items); return self
                async def __anext__(self):
                    try: return next(self._it)
                    except StopIteration as exc: raise StopAsyncIteration from exc
            return _C(matched)

        async def find_one(self, *a, **kw):
            return dict(self.rows[0]) if self.rows else None

    reviews = [
        OpportunityReviewDoc(id=f"r{i}", watch_slug="finance", cluster_slug=f"c{i}", label="approve").model_dump(by_alias=True)
        for i in range(4)
    ] + [
        OpportunityReviewDoc(id=f"rj{i}", watch_slug="finance", cluster_slug=f"x{i}", label="reject").model_dump(by_alias=True)
        for i in range(2)
    ]
    postmortems = [
        StudioPostmortemDoc(
            id="pm1", app_id="so-chi", watch_slug="finance", cluster_slug="c0",
            outcome="scale", primary_failure_or_win_reason="Good retention",
        ).model_dump(by_alias=True)
    ]
    clusters = [
        PersistentClusterDoc(id="cl1", watch_slug="finance", cluster_slug="c0", title="Sync", latest_score=78.0, latest_verdict="BUILD").model_dump(by_alias=True),
        PersistentClusterDoc(id="cl2", watch_slug="finance", cluster_slug="c1", title="Ads", latest_score=55.0, latest_verdict="REVIEW").model_dump(by_alias=True),
    ]
    alerts = [
        AlertDoc(id="a1", alert_key="k1", kind="opportunity_build", watch_slug="finance", title="T", message="M", acknowledged=False).model_dump(by_alias=True),
        AlertDoc(id="a2", alert_key="k2", kind="quota_warning", watch_slug=None, title="Q", message="M", acknowledged=False).model_dump(by_alias=True),
    ]
    fake_db = type(
        "DB", (), {
            "watches": _ListColl([WatchDoc(id="w1", slug="finance", name="Finance", markets=["vn"]).model_dump(by_alias=True)]),
            "pain_clusters": _ListColl(clusters),
            "discovery_reports": _ListColl([{"_id": "rep1", "watch_slug": "finance", "generated_at": now}]),
            "scoring_calibrations": _ListColl([]),
            "opportunity_reviews": _ListColl(reviews),
            "studio_postmortems": _ListColl(postmortems),
            "alerts": _ListColl(alerts),
            "job_runs": _ListColl([]),
        },
    )()

    app.dependency_overrides[get_ui_db] = lambda: fake_db
    app.dependency_overrides[get_ui_settings] = lambda: Settings(_env_file=None, RAW_TEXT_RETENTION_DAYS=90)
    try:
        client = TestClient(app)
        resp = client.get("/api/dashboard/bootstrap")
        assert resp.status_code == 200
        data = resp.json()
        # Even with 0 saved calibrations, live reviews (4 approve + 2 reject + 1 scale) unlock Calibrate!
        cr = data["calibration_readiness"]
        assert cr["ready"] is True
        assert cr["positive_count"] == 5
        assert cr["negative_count"] == 2
        assert cr["total_decisive"] == 7

        w = data["watches"][0]
        assert w["opportunity_count"] == 2
        assert w["build_count"] == 1
        assert w["has_report"] is True

        assert data["alerts_summary"]["unacknowledged_total"] == 2
        assert data["alerts_summary"]["unacknowledged_by_watch"] == {"finance": 1}
        assert data["alerts_summary"]["unacknowledged_global"] == 1
        assert data["retention_days"] == 90
    finally:
        app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_dashboard_bootstrap_and_perf.py -k "bootstrap" -v`
Expected: FAIL (`ImportError: cannot import name 'get_ui_db'`).

- [ ] **Step 3: Implement `GET /api/dashboard/bootstrap` and cached asset-hashed `/ui` in `app/api/ui.py`**

Implement in `app/api/ui.py`:
- Dependencies `get_ui_settings() -> Settings` and `get_ui_db(settings) -> AsyncIOMotorDatabase`.
- `_render_dashboard_html(debug: bool) -> str`: caches HTML in module variable `_CACHED_HTML` (bypassed when `debug=True`), scanning `/static/dashboard/([^"'?]+)` and appending `?v=<sha256[:8]>` from disk.
- `GET /api/dashboard/bootstrap`:
  - Uses `asyncio.gather` to fetch `watches`, `calibration`, `reviews` (limit 500), `postmortems` (limit 500), unacknowledged `alerts` (limit 200), recent `job_runs` (limit 20), plus watch cluster counts & latest report timestamps (using `$group` aggregation when `hasattr(coll, "aggregate")`, else lightweight `.find()` fallback).
  - Computes `calibration_readiness` matching `analysis/calibration.py` (`MIN_DECISIVE_SAMPLES = 6`, counting `approve` + `scale` as positive and `reject` + `kill` as negative).
  - Merges active `running` jobs from DB (`< 120` min old) with `get_inflight_jobs()`.
  - Returns `finops_status` via `PostHogFinopsClient.configured` & `SupabaseFinopsClient.configured`, `available_sources` from `build_default_registry(settings).list_names()`, and `retention_days = settings.raw_text_retention_days`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_dashboard_bootstrap_and_perf.py tests/test_reviews_calibration_ui.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/api/ui.py tests/test_dashboard_bootstrap_and_perf.py
git commit -m "feat(ui-api): add single-call /api/dashboard/bootstrap and cached asset-hashed /ui"
```

---

### Task 6: Shared `ui-kit` Expansion (Style B Components) & `DESIGN.md` Checksums

**Files:**
- Modify: `app/static/ui-kit/components.css`
- Modify: `app/static/ui-kit/guide-drawer.js`
- Modify: `DESIGN.md` (via `python scripts/ui_kit_checksums.py --write`)
- Verify: `tests/test_ui_kit.py`

**Interfaces:**
- Produces: Reusable Style B CSS classes consuming ONLY existing `tokens.css` variables:
  - `.nav-item` with `.nav-badge` (fixed min-width `22px`, tabular-nums, zero CLS)
  - `.job-pill` + `.pulse-dot` (animated only when `prefers-reduced-motion: no-preference`)
  - `.stepper` / `.step` / `.step.is-done` / `.step.is-current`
  - `.subtabs` / `.subtab[aria-selected="true"]`
  - `.filter-bar`
  - `.progress-track` / `.progress-fill` (`.ok` / `.warn` / `.danger` / `.info`)
  - `.skeleton` / `.skeleton-line` / `.skeleton-card`
  - `.quote-box` / `.quote-meta`
  - `.detail-drawer` / `.detail-scrim` (480px wide on desktop, accessible slide-over)
  - `.sparkline` (responsive SVG container)
  - `GuideDrawer.open()` dispatches custom event `guide-drawer:open` so `detail-drawer.js` can close cleanly without overlapping drawers.

- [ ] **Step 1: Add component styles to `app/static/ui-kit/components.css` and drawer coordination event to `app/static/ui-kit/guide-drawer.js`**

Append clean, token-only CSS blocks to `app/static/ui-kit/components.css`:
- `.sidenav .nav-item` upgraded to `display: flex; justify-content: space-between; align-items: center; gap: 8px;`
- `.nav-badge { min-width: 22px; height: 20px; padding: 0 6px; border-radius: 999px; font-family: var(--font-num); font-size: 11px; font-weight: 600; display: inline-flex; align-items: center; justify-content: center; background: var(--surface); border: 1px solid var(--border); color: var(--ink-muted); }` and `.nav-badge.is-alert { background: var(--danger-soft); color: var(--danger); border-color: transparent; }` and `.nav-badge.is-ok { background: var(--ok-soft); color: var(--ok); border-color: transparent; }`
- `.job-pill { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px; background: var(--warn-soft); color: var(--warn); font-size: 12px; font-weight: 600; border: 1px solid transparent; cursor: pointer; white-space: nowrap; }` with `.pulse-dot`
- `.stepper` (4-column horizontal grid collapsing cleanly to 2×2 on `< 860px`), `.step` with `.step-num`, `.step.is-done`, `.step.is-current`, `.step-cta`
- `.subtabs` horizontal underline/pill bar with `.subtab[aria-selected="true"]`
- `.filter-bar` flex wrap toolbar for search + segmented filters + sort select
- `.progress-track { height: 7px; border-radius: 999px; background: var(--surface-subtle); overflow: hidden; }` + `.progress-fill`
- `.skeleton` / `.skeleton-card` / `.skeleton-line` subtle shimmer respecting `prefers-reduced-motion: reduce`
- `.quote-box { margin: 8px 0; padding: 10px 12px; border-left: 3px solid var(--accent); background: var(--surface-subtle); border-radius: 0 var(--radius-sm) var(--radius-sm) 0; font-size: 13px; }`
- `.detail-scrim` & `.detail-drawer` (same pattern as `.guide-drawer`, width `min(520px, 100vw)`, `z-index: 45` so guide drawer stays cleanly on top or closes it)
- `.sparkline svg { width: 100%; height: 84px; display: block; }`

In `app/static/ui-kit/guide-drawer.js`, inside `open(id)` right before opening:
```javascript
document.dispatchEvent(new CustomEvent('guide-drawer:open'));
```

- [ ] **Step 2: Run checksum writer and verify `test_ui_kit.py`**

Run: `.venv/bin/python scripts/ui_kit_checksums.py --write && .venv/bin/pytest tests/test_ui_kit.py -v`
Expected: PASS (WCAG AA contrast >= 4.5:1, no banned purple palette, `DESIGN.md` checksums match, `dashboard.html` cache-busted).

- [ ] **Step 3: Commit**

```bash
git add app/static/ui-kit/components.css app/static/ui-kit/guide-drawer.js DESIGN.md app/ui_templates/dashboard.html
git commit -m "feat(ui-kit): add stepper, subtabs, filter-bar, progress-bar, skeleton, quote-box and detail-drawer components"
```

---

### Task 7: Frontend Core Modules (`api.js`, `state.js`, `logic.js`, `ui.js`, `jobs-poller.js`, `dashboard.css`) + Node ESM Unit Tests

**Files:**
- Create: `app/static/dashboard/dashboard.css`
- Create: `app/static/dashboard/api.js`
- Create: `app/static/dashboard/state.js`
- Create: `app/static/dashboard/logic.js`
- Create: `app/static/dashboard/ui.js`
- Create: `app/static/dashboard/jobs-poller.js`
- Modify: `tests/test_dashboard_js.py`

**Interfaces:**
- Produces:
  - `api.js`: `api(path, { method, body, timeoutMs, abortKey })`, `TIMEOUTS` (`READ: 15000, WRITE: 30000, FINOPS: 60000, SCOUT: 120000, DEEP_DIVE: 180000`).
  - `state.js`: `state` store, `isFresh(key, ttlMs=30000)`, `markLoaded(key)`, `invalidate(keys)`.
  - `logic.js` (zero DOM dependencies — directly testable in Node ESM):
    - `scopedAlerts(alerts, scope, selectedSlug)`
    - `computeCalibrateReadiness(bootstrapReadiness, reviewsByKey, postmortems)`
    - `computeWatchStage(watch, opportunities, reviewsByKey, runningJobs)`
    - `filterOpportunities(opportunities, reviewsByKey, filters)`
    - `buildSparklineData(weeklyMetrics, width=420, height=76)`
    - `alertMeta(kind, severity)` covering all 10 `AlertDoc.kind` values
    - `slugify(text)`
  - `ui.js`: `esc(s)`, `codeSpans(s)`, `fmtDate(iso)`, `withBusy(key, btn, fn)`, `renderSkeleton(rows)`, `openModal(id, triggerEl)`, `closeModal(id)`, `toast(msg)`.
  - `jobs-poller.js`: `syncJobPoller({ onJobFinished })`, `renderJobPill()`.

- [ ] **Step 1: Write Node ESM unit tests in `tests/test_dashboard_js.py` first**

Update `tests/test_dashboard_js.py` to test `app/static/dashboard/logic.js` directly with `node --input-type=module`:

```python
"""Run pure dashboard JS logic under Node ESM to pin UX & P0-fix invariants."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

LOGIC_PATH = (Path(__file__).resolve().parent.parent / "app" / "static" / "dashboard" / "logic.js").as_uri()
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _run_node(expr: str):
    script = f"""
import * as L from {json.dumps(LOGIC_PATH)};
const result = (() => {{ {expr} }})();
console.log(JSON.stringify(result));
"""
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_alerts_without_a_watch_are_always_in_scope():
    res = _run_node("""
return L.scopedAlerts([
  { kind: 'quota_warning', watch_slug: null },
  { kind: 'connector_paused' },
  { kind: 'opportunity_build', watch_slug: 'personal-finance' },
  { kind: 'opportunity_build', watch_slug: 'other' }
], 'watch', 'personal-finance').map(a => a.kind);
""")
    assert res == ["quota_warning", "connector_paused", "opportunity_build"]


def test_calibrate_readiness_uses_live_reviews_and_postmortems_avoiding_deadlock():
    res = _run_node("""
const reviews = {
  'w:c1': { label: 'approve' }, 'w:c2': { label: 'approve' },
  'w:c3': { label: 'approve' }, 'w:c4': { label: 'watch' },
  'w:c5': { label: 'reject' }, 'w:c6': { label: 'reject' },
};
const postmortems = [{ outcome: 'scale' }, { outcome: 'pivot' }];
return L.computeCalibrateReadiness(null, reviews, postmortems);
""")
    assert res["ready"] is True
    assert res["positiveCount"] == 4
    assert res["negativeCount"] == 2
    assert res["totalDecisive"] == 6


def test_all_10_alert_kinds_mapped_with_correct_severity_tone():
    res = _run_node("""
const kinds = [
  ['opportunity_build', 'high'], ['cluster_rising', 'info'], ['connector_paused', 'warning'],
  ['quota_warning', 'warning'], ['finops_anomaly', 'high'], ['finops_margin_breach', 'high'],
  ['finops_override_breach', 'high'], ['validation_decision', 'high'], ['studio_weekly_digest', 'info'],
];
return kinds.map(([k, s]) => ({ kind: k, ...L.alertMeta(k, s) }));
""")
    by_kind = {r["kind"]: r for r in res}
    assert by_kind["finops_anomaly"]["tone"] == "danger"
    assert by_kind["finops_margin_breach"]["tone"] == "danger"
    assert by_kind["connector_paused"]["tone"] == "warn"
    assert by_kind["opportunity_build"]["tone"] == "ok"
    assert all(r["label"] != r["kind"] for r in res)


def test_filter_opportunities_and_watch_stage_and_sparkline_and_slugify():
    res = _run_node("""
const opps = [
  { cluster_slug: 'sync', title: 'Sync Loss', latest_score: 75, latest_verdict: 'BUILD', growth_pct: 40, unique_authors: 12, top_terms: ['backup'] },
  { cluster_slug: 'ads', title: 'Too Many Ads', latest_score: 52, latest_verdict: 'REVIEW', growth_pct: -5, unique_authors: 30, top_terms: ['banner'] },
];
const filtered = L.filterOpportunities(opps, { 'w:sync': { label: 'approve' } }, { verdict: 'BUILD', review: 'approve', query: 'backup', sort: 'score' });
const stage = L.computeWatchStage({ slug: 'w', opportunity_count: 2, has_report: true }, opps, { 'w:sync': { label: 'approve' } }, []);
const spark = L.buildSparklineData([{ week: '2026-W50', mentions: 4 }, { week: '2026-W51', mentions: 9 }, { week: '2026-W52', mentions: 14 }]);
return {
  filteredSlugs: filtered.map(o => o.cluster_slug),
  stageStep: stage.currentStep,
  sparkHasPath: spark.path.startsWith('M'),
  slug: L.slugify('Quản lý Chi tiêu & Sổ nợ 2026!'),
};
""")
    assert res["filteredSlugs"] == ["sync"]
    assert res["stageStep"] == 4
    assert res["sparkHasPath"] is True
    assert res["slug"] == "quan-ly-chi-tieu-so-no-2026"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_dashboard_js.py -v`
Expected: FAIL (`ERR_MODULE_NOT_FOUND` for `logic.js`).

- [ ] **Step 3: Implement `dashboard.css`, `api.js`, `state.js`, `logic.js`, `ui.js`, and `jobs-poller.js`**

Create each focused file cleanly in `app/static/dashboard/`:
- `logic.js`: Implement and export `MIN_DECISIVE_SAMPLES`, `ALERT_META`, `alertMeta`, `scopedAlerts`, `computeCalibrateReadiness`, `computeWatchStage`, `filterOpportunities`, `buildSparklineData`, `slugify`.
- `api.js`: Export `TIMEOUTS`, `api(path, opts)` with `AbortController` registry keyed by `abortKey`, clean error messages for timeout/403/409/500.
- `state.js`: Export `state`, `isFresh(key, ttlMs)`, `markLoaded(key)`, `invalidate(keys)`, `nextSeq(key)`, `isCurrentSeq(key, seq)`.
- `ui.js`: Export `esc`, `codeSpans`, `fmtDate`, `labelTables`, `withBusy`, `renderSkeleton`, `openModal`, `closeModal`, `initModals`, `toast`, `setErrorBanner`.
- `jobs-poller.js`: Export `updateRunningJobs`, `syncJobPoller`, `renderJobPill` (polls `GET /api/jobs?limit=10` every 3s while `state.runningJobs.length > 0 && !document.hidden`, detects completion, emits toast & triggers `onJobFinished`).
- `dashboard.css`: Research Desk specific layout styles (`.opp-header`, `.opp-score`, `.quote-list`, `.toc-bar`, `.weights-bars`, domain status pill classes).

- [ ] **Step 4: Run JS unit tests to verify they pass**

Run: `.venv/bin/pytest tests/test_dashboard_js.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/static/dashboard/dashboard.css app/static/dashboard/api.js app/static/dashboard/state.js app/static/dashboard/logic.js app/static/dashboard/ui.js app/static/dashboard/jobs-poller.js tests/test_dashboard_js.py
git commit -m "feat(frontend): add modular dashboard core (api, state, logic, ui, jobs-poller) and Node ESM tests"
```

---

### Task 8: Modular Dashboard Shell, 6 Screens, Detail Drawer & 5 Accessible Modals

**Files:**
- Modify: `app/ui_templates/dashboard.html`
- Create: `app/static/dashboard/modals.js`
- Create: `app/static/dashboard/detail-drawer.js`
- Create: `app/static/dashboard/screens/scout.js`
- Create: `app/static/dashboard/screens/opportunities.js`
- Create: `app/static/dashboard/screens/report.js`
- Create: `app/static/dashboard/screens/portfolio.js`
- Create: `app/static/dashboard/screens/alerts.js`
- Create: `app/static/dashboard/screens/weights.js`
- Create: `app/static/dashboard/main.js`
- Modify: `tests/test_dashboard_shell.py`, `tests/test_reviews_calibration_ui.py`, `tests/test_governance_api_and_mcp.py`

**Interfaces:**
- Consumes: `GET /api/dashboard/bootstrap`, all existing `/api/*` endpoints, `GuideDrawer`, `app/static/dashboard/{api,state,logic,ui,jobs-poller}.js`.
- Produces: Complete 3-stage Research Desk UI with 0 inline `onclick` attributes, accessible modals/drawers, lazy tab loading, 1-click flows (`Scout -> Watch`, `Cluster Drawer -> Deep-Dive / Experiment`), and manual FinOps submission.

- [ ] **Step 1: Strengthen `tests/test_dashboard_shell.py` to enforce 0 inline `onclick`, 3-stage nav labels, accessible modal attributes, and ES module entrypoint**

Update `tests/test_dashboard_shell.py`:

```python
def test_no_inline_onclick_anywhere():
    assert not re.search(r"\bonclick\s*=", HTML, re.IGNORECASE)


def test_three_stage_nav_and_accessible_modals():
    assert "Khám phá" in HTML and "Phân tích" in HTML and "Kiểm chứng" in HTML
    assert 'type="module"' in HTML and "/static/dashboard/main.js" in HTML
    assert HTML.count('role="dialog"') >= 5
    assert HTML.count('aria-modal="true"') >= 5
```

- [ ] **Step 2: Run `test_dashboard_shell.py` to verify the new assertions fail on the old monolith**

Run: `.venv/bin/pytest tests/test_dashboard_shell.py -v`
Expected: FAIL (`onclick=` exists on old modals, no `/static/dashboard/main.js`, no `role="dialog"`).

- [ ] **Step 3: Build `dashboard.html`, `modals.js`, `detail-drawer.js`, all 6 `screens/*.js`, and `main.js`**

1. Rewrite `app/ui_templates/dashboard.html` (~220 lines):
   - Single `<link rel="icon" href="data:," />` (removes duplicate).
   - Loads `tokens.css`, `components.css`, `/static/dashboard/dashboard.css`, `guide-drawer.js`, and `<script type="module" src="/static/dashboard/main.js"></script>`.
   - Topbar with brand `Research Desk`, `#watch-select`, `#job-status-pill` (hidden by default), `+ Watch`, `Thu thập`, **`Phân tích`** (`.primary`), `Làm mới`, and mobile `<details class="topbar-more">`.
   - Sidenav grouped into **3 stages** (`Giai đoạn 1 · Khám phá`, `Giai đoạn 2 · Phân tích`, `Giai đoạn 3 · Kiểm chứng & Vận hành`) preserving exact 6 `data-screen` IDs (`scout`, `opportunities`, `report`, `portfolio`, `alerts`, `weights`), plus `<span class="nav-badge">` slots on `opportunities` and `alerts`.
   - 6 `<section class="screen" id="screen-...">` containers, each with `.screen-head`, `data-guide-summary="..."`, and `data-action="open-guide" data-guide="..."`.
   - 5 accessible `<div class="modal-backdrop">` dialogs (`deep-dive-modal`, `watch-modal`, `experiment-modal`, `postmortem-modal`, `finops-manual-modal`), all with `role="dialog"`, `aria-modal="true"`, `aria-labelledby`, Vietnamese labels, `type="number"` numeric inputs, and `data-action="close-modal"` (0 `onclick`).
2. Create `app/static/dashboard/detail-drawer.js`:
   - Fetches `GET /api/watches/{slug}/clusters/{cluster_slug}` (cached per `watch:cluster`).
   - Renders SVG trend sparkline (`buildSparklineData`), accessible weekly table, 5 score bars (`ODI`, `WTP`, `Tần suất`, `Xu hướng`, `Khả thi`), all verified `evidence_quotes` (escaped with `esc()`), `top_terms`, and 2 buttons: `Chạy Deep-Dive` and `Tạo thí nghiệm 14 ngày`.
   - Listens to `guide-drawer:open` to close itself cleanly; supports `Esc` and focus restoration.
3. Create `app/static/dashboard/modals.js`:
   - `openWatchModal(existingWatchOrPrefill)` supporting both `POST /api/watches` (auto-slugify, market checkboxes `vn/us/cn`, source checkboxes from `state.availableSources`) and `PATCH /api/watches/{slug}` (edit mode with slug locked).
   - `openDeepDiveModal(clusterSlug, btn)` calling `POST /api/watches/{slug}/deep-dive` (180s timeout, `withBusy`), rendering server-sanitized `res.html` inside `.prose`, with toggle button for raw Markdown + copy `.md` button + citation audit summary banner.
   - `openExperimentModal(existingExpOrPrefill)` with `<select>` dropdowns for Watch & Cluster (populated dynamically + custom option), `revenue_usd`, `window_days`, `withBusy()`.
   - `openPostmortemModal(prefill)` with dropdowns + Vietnamese outcome labels + `withBusy()`.
   - `openManualFinopsModal()` submitting `{ metrics: {...}, dispatch_alerts: true }` to `POST /api/governance/finops/evaluate` with `withBusy()`.
4. Create all 6 `app/static/dashboard/screens/*.js` modules:
   - `scout.js`: 3 sub-tabs (`Quản lý Watch`, `Tìm ngách`, `Lịch sử Job`), 1-click `+ Tạo Watch` pre-filling modal from Niche Scout item, cache status badge + `Quét lại trực tiếp` (`?refresh=true`), edit/toggle-active Watch inline.
   - `opportunities.js`: 4-step `.stepper` with next-step CTA, 4 KPIs, `.filter-bar` (Verdict, Review, Search, Sort), enhanced opportunity cards with `.quote-box` verbatim quotes, confidence/platform pills, HITL note & buttons, `Chi tiết & Xu hướng` (opens detail drawer), `Deep-Dive`.
   - `report.js`: Lazy-loads `GET /api/watches/{slug}/report`, distinguishes Loading / 404 Empty (with *Chạy Phân tích* button) / Real Error (with *Thử lại* button), builds auto-TOC from rendered `h2` headings, adds `.md` download button.
   - `portfolio.js`: Lazy-loads experiments/finops/postmortems, renders sample progress bars (`visitors/500`), Edit/Evaluate/Postmortem row actions, FinOps status + *Nhập số liệu thủ công* button, Postmortems table.
   - `alerts.js`: Lazy-loads alerts & quota, renders quota progress bars (`%`), scope + unack toggles, and uses `alertMeta()` for all 10 alert kinds.
   - `weights.js`: Uses bootstrap calibration + live `computeCalibrateReadiness()`, renders 5 weight progress bars, unlocks Calibrate properly, reads `state.retentionDays` for cleanup section (`withBusy`).
5. Create `app/static/dashboard/main.js`:
   - Loads `GET /api/dashboard/bootstrap` + `/api/guides` summaries in parallel, initializes `GuideDrawer.attach({ getCurrentScreen })`, `initModals()`, hash router, lazy tab loader, job poller, and single delegated event listener.
6. Run `.venv/bin/python scripts/ui_kit_checksums.py --cache-bust` so `dashboard.html` has exact `?v=<sha8>` hashes for `ui-kit`.
7. Update the 3 existing `/ui` HTML-string smoke tests (`tests/test_reviews_calibration_ui.py:test_ui_routes_serve_dashboard_html`, `tests/test_governance_api_and_mcp.py:test_ui_renders_portfolio_finops_and_experiments_panel_without_regressions`, and `test_ui_portfolio_uses_safe_data_attributes_without_inline_onclick_xss`) so they assert both `GET /ui` (shell headings, screen sections, zero inline `onclick`) AND the served ES modules (`/static/dashboard/main.js`, `/static/dashboard/screens/portfolio.js`, `/static/dashboard/screens/opportunities.js`, `/static/dashboard/modals.js`) for API wiring (`/api/reviews`, `/api/governance/*`) and safe `data-action` / `addEventListener('click'` delegation.

- [ ] **Step 4: Run shell, UI-kit, JS, governance UI, and UI API tests**

Run: `.venv/bin/pytest tests/test_dashboard_shell.py tests/test_ui_kit.py tests/test_dashboard_js.py tests/test_reviews_calibration_ui.py tests/test_governance_api_and_mcp.py tests/test_dashboard_bootstrap_and_perf.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/ui_templates/dashboard.html app/static/dashboard/modals.js app/static/dashboard/detail-drawer.js app/static/dashboard/screens/ app/static/dashboard/main.js tests/test_dashboard_shell.py tests/test_reviews_calibration_ui.py tests/test_governance_api_and_mcp.py
git commit -m "feat(ui): 3-stage modular Research Desk dashboard with evidence quotes, cluster drawer, live job tracker and accessible modals"
```

---

### Task 9: Sync 6 Operating Guides, Full Regression Suite & Playwright Multi-Viewport Visual QA

**Files:**
- Modify: `app/guides/scout.md`, `app/guides/opportunities.md`, `app/guides/report.md`, `app/guides/portfolio.md`, `app/guides/alerts.md`, `app/guides/weights.md`
- Verify: `tests/test_guides.py` + full `pytest` suite + Playwright screenshots (`1440px`, `1024px`, `390px`)

**Interfaces:**
- Consumes: Finalized OpenAPI paths from `app.main:app`, exact 6 screen IDs.
- Produces: 6 accurate, code-verified Vietnamese operating guides passing `tests/test_guides.py` and MCP `get_operating_guide`.

- [ ] **Step 1: Update all 6 `app/guides/*.md` files to match the new 3-stage UX and verified backend behavior**

Update:
- `scout.md`: Title `Khám phá & Watch`, document 3 sub-tabs (Quản lý Watch, Niche Scout cache 24h + 1-click tạo Watch, Lịch sử Job), add `PATCH /api/watches/{slug}` in `## Dành cho agent`.
- `opportunities.md`: Document workflow stepper, verbatim quote previews, cluster detail drawer (`GET /api/watches/{slug}/clusters/{cluster_slug}`), remove unimplemented `BrightData`, add `GET /api/dashboard/bootstrap` and `GET /api/watches/{slug}/clusters/{cluster_slug}` in `## Dành cho agent`.
- `report.md`: Document auto-TOC and `.md` download, keep existing agent endpoints.
- `portfolio.md`: Document dropdown forms, manual FinOps modal, and explicit `>= 30 ngày` rule on `override > 35%` KILL condition.
- `alerts.md`: Document all 10 alert kinds (opportunity, cluster rising, paused connector, quota, FinOps anomaly/margin/override, validation decision, weekly digest) and quota progress bars.
- `weights.md`: Document live decisive count (`Approve/Reject` + `Postmortem scale/kill` >= 6) and dynamic `RAW_TEXT_RETENTION_DAYS` cleanup (no hardcoded 180).

- [ ] **Step 2: Run the entire non-live pytest suite and checksum verification**

Run:
```bash
.venv/bin/python scripts/ui_kit_checksums.py --check && .venv/bin/pytest tests/ -q
```
Expected: ALL non-live tests PASS (0 failed).

- [ ] **Step 3: Run Playwright Visual & Functional QA across 3 viewports (1440px, 1024px, 390px)**

Start local `uvicorn app.main:app --port 8099` (or test server with stubbed/local data), visit `/ui` using Playwright MCP (`browser_navigate`, `browser_resize`, `browser_console_messages`, `browser_click`, `browser_take_screenshot`), verify across `1440×900`, `1024×768`, `390×844`:
- Zero JS console errors and zero uncaught page errors.
- Zero horizontal overflow (`document.documentElement.scrollWidth <= window.innerWidth`).
- All 6 screens render cleanly with 3-stage Sidenav, working Guide Drawer (`?` and `Esc`), working Cluster Detail Drawer, and working Watch/Experiment/Manual FinOps modals.
- Cleanly stop the temporary local server after verification.

- [ ] **Step 4: Commit updated guides**

```bash
git add app/guides/
git commit -m "docs(guides): update all 6 operating guides to match 3-stage UX, bootstrap API and verified rules"
```
