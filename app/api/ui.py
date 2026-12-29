"""Web UI routes serving the human-in-the-loop review and discovery dashboard."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.calibration import DEFAULT_SCORING_WEIGHTS, MIN_DECISIVE_SAMPLES
from app.api.jobs import STUCK_JOB_MINUTES, get_inflight_jobs
from app.config.settings import Settings, get_settings
from connectors.registry import build_default_registry
from governance.posthog_client import PostHogFinopsClient
from governance.supabase_finops_client import SupabaseFinopsClient
from persistence.corpus_repository import CorpusRepository
from persistence.governance_repository import GovernanceRepository
from persistence.models.documents import utcnow
from persistence.mongo import get_db

router = APIRouter(tags=["ui"])

_TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "ui_templates" / "dashboard.html"
_STATIC_DASHBOARD_DIR = Path(__file__).resolve().parent.parent / "static" / "dashboard"
_DASHBOARD_ASSET_RE = re.compile(r'(/static/dashboard/([^"\'?]+))(\?[^"\']*)?')
_CACHED_HTML: str | None = None


def get_ui_settings() -> Settings:
    return get_settings()


def get_ui_db(
    settings: Annotated[Settings, Depends(get_ui_settings)],
) -> AsyncIOMotorDatabase:
    return get_db(settings)


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _format_timestamp(ts: Any) -> str | None:
    if isinstance(ts, datetime):
        return _as_utc(ts).isoformat()
    if isinstance(ts, str):
        return ts
    return None


def _parse_timestamp_dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return _as_utc(value)
    if isinstance(value, str) and value.strip():
        try:
            return _as_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))
        except ValueError:
            return None
    return None


def _later_timestamp(current: Any, candidate: Any) -> Any:
    if candidate is None:
        return current
    if current is None:
        return candidate
    cur_dt = _parse_timestamp_dt(current)
    cand_dt = _parse_timestamp_dt(candidate)
    if cur_dt is not None and cand_dt is not None:
        return candidate if cand_dt > cur_dt else current
    if cand_dt is not None:
        return candidate
    if cur_dt is not None:
        return current
    return candidate if str(candidate) > str(current) else current


def _inject_dashboard_asset_versions(html: str) -> str:
    """Append ?v=<sha256[:8]> to existing /static/dashboard/* asset links only.

    Leaves /static/ui-kit/* and already-versioned URLs untouched.
    """
    dash_root = _STATIC_DASHBOARD_DIR.resolve()

    def _replace(match: re.Match[str]) -> str:
        if match.group(3):
            return match.group(0)
        rel = match.group(2)
        try:
            target = (dash_root / rel).resolve()
            target.relative_to(dash_root)
        except (OSError, ValueError):
            return match.group(0)
        if not target.is_file():
            return match.group(0)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()[:8]
        return f"{match.group(1)}?v={digest}"

    return _DASHBOARD_ASSET_RE.sub(_replace, html)


def _render_dashboard_html(debug: bool = False) -> str:
    global _CACHED_HTML
    if not debug and _CACHED_HTML is not None:
        return _CACHED_HTML
    raw = _TEMPLATE_PATH.read_text(encoding="utf-8")
    rendered = _inject_dashboard_asset_versions(raw)
    if not debug:
        _CACHED_HTML = rendered
    return rendered


async def _fetch_cluster_summaries(
    db: AsyncIOMotorDatabase,
) -> dict[str, tuple[int, int]]:
    coll = getattr(db, "pain_clusters", None)
    if coll is None:
        return {}
    if hasattr(coll, "aggregate"):
        pipeline: list[dict[str, Any]] = [
            {
                "$group": {
                    "_id": "$watch_slug",
                    "opportunity_count": {"$sum": 1},
                    "build_count": {
                        "$sum": {"$cond": [{"$eq": ["$latest_verdict", "BUILD"]}, 1, 0]}
                    },
                }
            }
        ]
        out: dict[str, tuple[int, int]] = {}
        async for row in coll.aggregate(pipeline):
            slug = row.get("_id")
            if slug:
                out[str(slug)] = (
                    int(row.get("opportunity_count") or 0),
                    int(row.get("build_count") or 0),
                )
        return out

    counts: dict[str, list[int]] = {}
    async for doc in coll.find({}):
        slug = doc.get("watch_slug")
        if not slug:
            continue
        entry = counts.setdefault(str(slug), [0, 0])
        entry[0] += 1
        if doc.get("latest_verdict") == "BUILD":
            entry[1] += 1
    return {slug: (pair[0], pair[1]) for slug, pair in counts.items()}


async def _fetch_report_summaries(
    db: AsyncIOMotorDatabase,
) -> dict[str, str | None]:
    coll = getattr(db, "discovery_reports", None)
    if coll is None:
        return {}
    if hasattr(coll, "aggregate"):
        pipeline: list[dict[str, Any]] = [
            {
                "$group": {
                    "_id": "$watch_slug",
                    "last_report_at": {"$max": "$generated_at"},
                }
            }
        ]
        out: dict[str, str | None] = {}
        async for row in coll.aggregate(pipeline):
            slug = row.get("_id")
            if slug:
                out[str(slug)] = _format_timestamp(row.get("last_report_at"))
        return out

    latest_dt: dict[str, datetime | None] = {}
    latest_raw: dict[str, str | None] = {}
    async for doc in coll.find({}):
        slug = doc.get("watch_slug")
        if not slug:
            continue
        key = str(slug)
        if key not in latest_raw:
            latest_raw[key] = None
            latest_dt[key] = None
        ts = doc.get("generated_at")
        if isinstance(ts, datetime):
            ts_utc = _as_utc(ts)
            prev = latest_dt[key]
            if prev is None or ts_utc > prev:
                latest_dt[key] = ts_utc
                latest_raw[key] = ts_utc.isoformat()
        elif isinstance(ts, str) and latest_dt[key] is None:
            if latest_raw[key] is None or ts > latest_raw[key]:
                latest_raw[key] = ts
    return latest_raw


async def _fetch_unack_alerts_summary(
    db: AsyncIOMotorDatabase,
) -> dict[str, Any]:
    coll = getattr(db, "alerts", None)
    if coll is None:
        return {
            "unacknowledged_total": 0,
            "unacknowledged_by_watch": {},
            "unacknowledged_global": 0,
        }
    by_watch: dict[str, int] = {}
    global_count = 0
    total = 0
    if hasattr(coll, "aggregate"):
        pipeline: list[dict[str, Any]] = [
            {"$match": {"acknowledged": False}},
            {"$group": {"_id": "$watch_slug", "count": {"$sum": 1}}},
        ]
        async for row in coll.aggregate(pipeline):
            cnt = int(row.get("count") or 0)
            if cnt <= 0:
                continue
            slug = row.get("_id")
            if slug:
                key = str(slug)
                by_watch[key] = by_watch.get(key, 0) + cnt
            else:
                global_count += cnt
            total += cnt
    else:
        async for doc in coll.find({"acknowledged": False}):
            if doc.get("acknowledged"):
                continue
            slug = doc.get("watch_slug")
            if slug:
                key = str(slug)
                by_watch[key] = by_watch.get(key, 0) + 1
            else:
                global_count += 1
            total += 1
    return {
        "unacknowledged_total": total,
        "unacknowledged_by_watch": by_watch,
        "unacknowledged_global": global_count,
    }


async def _fetch_collection_summaries(
    db: AsyncIOMotorDatabase,
) -> dict[str, str | None]:
    coll = getattr(db, "cursors", None)
    if coll is None:
        return {}
    raw_latest: dict[str, Any] = {}
    if hasattr(coll, "aggregate"):
        pipeline: list[dict[str, Any]] = [
            {"$match": {"last_ok_at": {"$ne": None}}},
            {"$group": {"_id": "$watch_id", "last_ok_at": {"$max": "$last_ok_at"}}},
        ]
        async for row in coll.aggregate(pipeline):
            watch_key = row.get("_id")
            ts = row.get("last_ok_at")
            if watch_key and ts is not None:
                key = str(watch_key)
                raw_latest[key] = _later_timestamp(raw_latest.get(key), ts)
    else:
        async for doc in coll.find({}):
            watch_key = doc.get("watch_id")
            ts = doc.get("last_ok_at")
            if watch_key and ts is not None:
                key = str(watch_key)
                raw_latest[key] = _later_timestamp(raw_latest.get(key), ts)
    return {k: _format_timestamp(v) for k, v in raw_latest.items()}


async def _fetch_postmortems(
    gov_repo: GovernanceRepository,
    db: AsyncIOMotorDatabase,
) -> list[Any]:
    if getattr(db, "studio_postmortems", None) is None:
        return []
    return await gov_repo.list_postmortems(limit=500)


@router.get("/", include_in_schema=False)
async def root_redirect() -> RedirectResponse:
    return RedirectResponse(url="/ui")


@router.get("/ui", response_class=HTMLResponse)
async def review_dashboard(
    settings: Annotated[Settings, Depends(get_ui_settings)],
) -> HTMLResponse:
    return HTMLResponse(content=_render_dashboard_html(debug=settings.debug))


@router.get("/api/dashboard/bootstrap")
async def dashboard_bootstrap(
    settings: Annotated[Settings, Depends(get_ui_settings)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_ui_db)],
) -> dict[str, Any]:
    corpus_repo = CorpusRepository(db)
    gov_repo = GovernanceRepository(db)

    (
        watches,
        latest_cal,
        reviews,
        postmortems,
        alerts_summary,
        recent_jobs,
        cluster_summaries,
        report_summaries,
        collection_summaries,
    ) = await asyncio.gather(
        corpus_repo.list_watches(active_only=False),
        corpus_repo.get_latest_scoring_calibration(),
        corpus_repo.list_opportunity_reviews(limit=500),
        _fetch_postmortems(gov_repo, db),
        _fetch_unack_alerts_summary(db),
        corpus_repo.list_job_runs(limit=20),
        _fetch_cluster_summaries(db),
        _fetch_report_summaries(db),
        _fetch_collection_summaries(db),
    )

    collect_job_by_watch: dict[str, Any] = {}
    collect_job_global: Any = None
    for run in recent_jobs:
        if run.job != "collect" or run.status not in ("done", "partial"):
            continue
        job_ts = run.finished_at or run.started_at
        if run.watch_slug:
            collect_job_by_watch[run.watch_slug] = _later_timestamp(
                collect_job_by_watch.get(run.watch_slug), job_ts
            )
        else:
            collect_job_global = _later_timestamp(collect_job_global, job_ts)

    watch_items: list[dict[str, Any]] = []
    for watch in watches:
        item = watch.model_dump(by_alias=True, mode="json")
        opp_count, build_count = cluster_summaries.get(watch.slug, (0, 0))
        item["opportunity_count"] = opp_count
        item["build_count"] = build_count
        item["has_report"] = watch.slug in report_summaries
        item["last_report_at"] = report_summaries.get(watch.slug)

        last_collected_raw: Any = None
        if watch.id:
            last_collected_raw = _later_timestamp(
                last_collected_raw, collection_summaries.get(str(watch.id))
            )
        last_collected_raw = _later_timestamp(
            last_collected_raw, collection_summaries.get(watch.slug)
        )
        last_collected_raw = _later_timestamp(
            last_collected_raw, collect_job_by_watch.get(watch.slug)
        )
        if watch.active and collect_job_global is not None:
            last_collected_raw = _later_timestamp(
                last_collected_raw, collect_job_global
            )
        last_collected_at = _format_timestamp(last_collected_raw)
        item["has_collected"] = last_collected_at is not None
        item["last_collected_at"] = last_collected_at
        watch_items.append(item)

    if latest_cal is None:
        calibration: dict[str, Any] = {
            "weights": dict(DEFAULT_SCORING_WEIGHTS),
            "sample_count": 0,
            "approved_count": 0,
            "rejected_count": 0,
            "method": "default_prior",
            "created_at": None,
        }
    else:
        calibration = latest_cal.model_dump(by_alias=True, mode="json")

    review_approve = sum(1 for r in reviews if r.label == "approve")
    review_reject = sum(1 for r in reviews if r.label == "reject")
    postmortem_scale = sum(1 for p in postmortems if p.outcome == "scale")
    postmortem_kill = sum(1 for p in postmortems if p.outcome == "kill")
    positive_count = review_approve + postmortem_scale
    negative_count = review_reject + postmortem_kill
    total_decisive = positive_count + negative_count
    calibration_readiness = {
        "review_approve": review_approve,
        "review_reject": review_reject,
        "postmortem_scale": postmortem_scale,
        "postmortem_kill": postmortem_kill,
        "positive_count": positive_count,
        "negative_count": negative_count,
        "total_decisive": total_decisive,
        "min_required": MIN_DECISIVE_SAMPLES,
        "ready": (
            total_decisive >= MIN_DECISIVE_SAMPLES
            and positive_count > 0
            and negative_count > 0
        ),
    }

    cutoff = utcnow() - timedelta(minutes=STUCK_JOB_MINUTES)
    running_jobs: list[dict[str, Any]] = []
    seen_job_keys: set[tuple[str | None, str | None]] = set()
    for run in recent_jobs:
        if run.status != "running":
            continue
        if not isinstance(run.started_at, datetime) or _as_utc(run.started_at) <= cutoff:
            continue
        key = (run.job, run.watch_slug)
        if key in seen_job_keys:
            continue
        seen_job_keys.add(key)
        running_jobs.append(run.model_dump(by_alias=True, mode="json"))

    for inflight in get_inflight_jobs():
        key = (inflight.get("job"), inflight.get("watch_slug"))
        if key in seen_job_keys:
            continue
        seen_job_keys.add(key)
        running_jobs.append(inflight)

    ph_client = PostHogFinopsClient(
        host=settings.posthog_host,
        project_id=settings.posthog_project_id,
        api_key=settings.posthog_personal_api_key,
    )
    sb_client = SupabaseFinopsClient(
        url=settings.supabase_url,
        readonly_key=settings.supabase_readonly_key,
    )
    finops_status = {
        "configured": bool(ph_client.configured or sb_client.configured),
        "posthog_configured": ph_client.configured,
        "supabase_configured": sb_client.configured,
    }

    return {
        "watches": watch_items,
        "available_sources": build_default_registry(settings).list_names(),
        "calibration": calibration,
        "calibration_readiness": calibration_readiness,
        "alerts_summary": alerts_summary,
        "running_jobs": running_jobs,
        "finops_status": finops_status,
        "retention_days": settings.raw_text_retention_days,
    }
