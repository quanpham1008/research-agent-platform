"""REST API for triggering collection jobs, inspecting job_runs, and viewing current quota."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
import logging
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.niche_scout import scout_best_niche, scout_underserved_niches
from analysis.pipeline import run_discovery_analysis
from analysis.retention import run_retention_cleanup
from app.config.settings import Settings, get_settings
from collection.alerts import evaluate_and_dispatch_alerts
from collection.collect import run_collect
from collection.quota import period_key
from connectors.registry import build_default_registry
from persistence.corpus_repository import CorpusRepository
from persistence.models.documents import utcnow
from persistence.mongo import get_db

router = APIRouter(prefix="/api", tags=["jobs"])
logger = logging.getLogger(__name__)

STUCK_JOB_MINUTES = 120
SCOUT_CACHE_TTL = timedelta(hours=24)
_INFLIGHT_JOBS: dict[tuple[str, str | None], dict[str, Any]] = {}


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def get_inflight_jobs() -> list[dict[str, Any]]:
    """Return a snapshot of currently running in-process jobs for dashboard bootstrap."""
    return [dict(item) for item in _INFLIGHT_JOBS.values()]


async def _acquire_inflight(
    repo: CorpusRepository | None, job: str, watch: str | None
) -> tuple[str, str | None]:
    key = (job, watch)
    if key in _INFLIGHT_JOBS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Job '{job}' for watch '{watch or 'all'}' is already running",
        )
    if repo is not None and hasattr(repo, "list_job_runs"):
        now = utcnow()
        cutoff = now - timedelta(minutes=STUCK_JOB_MINUTES)
        runs = await repo.list_job_runs(limit=50)
        for run in runs:
            if run.status != "running" or run.job != job or run.watch_slug != watch:
                continue
            started_at = run.started_at
            if isinstance(started_at, datetime) and _as_utc(started_at) > cutoff:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Job '{job}' for watch '{watch or 'all'}' is already running "
                        f"(started {_as_utc(started_at).isoformat()})"
                    ),
                )
    # Atomic check-and-insert (no await between check and set) prevents async TOCTOU races.
    if key in _INFLIGHT_JOBS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Job '{job}' for watch '{watch or 'all'}' is already running",
        )
    _INFLIGHT_JOBS[key] = {
        "job": job,
        "watch_slug": watch,
        "status": "running",
        "started_at": utcnow().isoformat(),
    }
    return key


async def _track_inflight(
    key: tuple[str, str | None],
    coro_fn: Callable[..., Awaitable[Any]],
    *args: Any,
    **kwargs: Any,
) -> None:
    try:
        await coro_fn(*args, **kwargs)
    finally:
        _INFLIGHT_JOBS.pop(key, None)


async def _schedule_inflight(
    background_tasks: BackgroundTasks,
    repo: CorpusRepository | None,
    job: str,
    watch: str | None,
    coro_fn: Callable[..., Awaitable[Any]],
    *args: Any,
    **kwargs: Any,
) -> None:
    key = await _acquire_inflight(repo, job, watch)
    try:
        background_tasks.add_task(_track_inflight, key, coro_fn, *args, **kwargs)
    except BaseException:
        _INFLIGHT_JOBS.pop(key, None)
        raise


def get_jobs_settings() -> Settings:
    return get_settings()


def get_jobs_db(
    settings: Annotated[Settings, Depends(get_jobs_settings)],
) -> AsyncIOMotorDatabase:
    return get_db(settings)


def get_jobs_repo(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_jobs_db)],
) -> CorpusRepository:
    return CorpusRepository(db)


@router.post("/jobs/collect", status_code=status.HTTP_202_ACCEPTED)
async def trigger_collect(
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_jobs_settings)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_jobs_db)],
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
    watch: str | None = Query(default=None),
) -> dict:
    if watch is not None and await repo.get_watch_by_slug(watch) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Watch not found: {watch}",
        )
    await _schedule_inflight(
        background_tasks, repo, "collect", watch, run_collect, settings, db, watch_slug=watch
    )
    return {"status": "scheduled", "job": "collect", "watch": watch}


@router.get("/jobs")
async def list_jobs(
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict]:
    runs = await repo.list_job_runs(limit=limit)
    return [r.model_dump(by_alias=True, mode="json") for r in runs]


@router.get("/quota")
async def get_quota(
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
    settings: Annotated[Settings, Depends(get_jobs_settings)],
) -> list[dict]:
    now = utcnow()
    periods = [p for p in (period_key("day", now), period_key("month", now)) if p]
    docs = await repo.list_quota_usage(periods)
    registry = build_default_registry(settings)
    items: list[dict[str, Any]] = []
    for d in docs:
        row = d.model_dump(by_alias=True, mode="json")
        conn = registry.get(d.connector)
        if conn is not None:
            if row.get("limit") is None:
                row["limit"] = conn.quota.limit
            if row.get("unit") is None:
                row["unit"] = conn.quota.unit
        items.append(row)
    return items


async def _run_analyze_job(
    settings: Settings,
    db: AsyncIOMotorDatabase,
    *,
    watch_slug: str | None = None,
    run_trends: bool = True,
    use_llm: bool = True,
) -> None:
    repo = CorpusRepository(db)
    slugs = (
        [watch_slug]
        if watch_slug
        else [w.slug for w in await repo.list_watches(active_only=True)]
    )
    for slug in slugs:
        try:
            await run_discovery_analysis(
                settings,
                db,
                watch_slug=slug,
                run_trends=run_trends,
                use_llm=use_llm,
                output_path=f"reports/discovery-{slug}.md",
            )
        except Exception:
            logger.exception("Discovery analysis failed for watch=%s; continuing", slug)
    await evaluate_and_dispatch_alerts(settings, db, watch_slug=watch_slug)


@router.post("/jobs/analyze", status_code=status.HTTP_202_ACCEPTED)
async def trigger_analyze(
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_jobs_settings)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_jobs_db)],
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
    watch: str | None = Query(default=None),
    run_trends: bool = Query(default=True),
    use_llm: bool = Query(default=True),
) -> dict:
    if watch is not None and await repo.get_watch_by_slug(watch) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Watch not found: {watch}",
        )
    await _schedule_inflight(
        background_tasks,
        repo,
        "analyze",
        watch,
        _run_analyze_job,
        settings,
        db,
        watch_slug=watch,
        run_trends=run_trends,
        use_llm=use_llm,
    )
    return {"status": "scheduled", "job": "analyze", "watch": watch}


@router.post("/jobs/cleanup", status_code=status.HTTP_202_ACCEPTED)
async def trigger_cleanup(
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_jobs_settings)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_jobs_db)],
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
    older_than_days: int | None = Query(default=None, ge=1, le=3650),
) -> dict:
    await _schedule_inflight(
        background_tasks,
        repo,
        "cleanup",
        None,
        run_retention_cleanup,
        settings,
        db,
        older_than_days=older_than_days,
    )
    return {
        "status": "scheduled",
        "job": "cleanup",
        "older_than_days": older_than_days or settings.raw_text_retention_days,
    }


def _niche_keywords_dict(niche: Any) -> dict[str, list[str]]:
    return {
        "vi": [niche.vi_keyword] if niche.vi_keyword else [],
        "en": [niche.en_keyword] if niche.en_keyword else [],
        "zh": [niche.zh_keyword] if niche.zh_keyword else [],
    }


@router.post("/jobs/scout")
async def trigger_scout(
    settings: Annotated[Settings, Depends(get_jobs_settings)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_jobs_db)],
    mode: Literal["broad", "blue-ocean"] = Query(default="blue-ocean"),
    refresh: bool = Query(default=False),
) -> dict:
    cache_key = f"niche_scout:{mode}"
    now = utcnow()
    has_cache = db is not None and hasattr(db, "validation_cache")

    if not refresh and has_cache:
        cached_doc = await db.validation_cache.find_one({"cache_key": cache_key})
        if cached_doc:
            exp = cached_doc.get("expires_at")
            if isinstance(exp, datetime) and _as_utc(exp) > now:
                cached_at = cached_doc.get("cached_at")
                if isinstance(cached_at, datetime):
                    cached_at_str: str | None = _as_utc(cached_at).isoformat()
                else:
                    cached_at_str = cached_at if isinstance(cached_at, str) else None
                return {
                    "mode": mode,
                    "cached": True,
                    "cached_at": cached_at_str,
                    "niches": list(cached_doc.get("niches") or []),
                }

    if mode == "broad":
        scores = await scout_best_niche(settings, db=db)
        niches = [
            {
                "slug": s.niche.slug,
                "name": s.niche.name,
                "description": s.niche.description,
                "keywords": _niche_keywords_dict(s.niche),
                "score": s.scout_score,
                "apps_found": s.apps_found,
                "dissatisfaction_pct": s.dissatisfaction_pct,
            }
            for s in scores
        ]
    else:
        scores = await scout_underserved_niches(settings, db=db)
        niches = [
            {
                "slug": s.niche.slug,
                "name": s.niche.name,
                "description": s.niche.description,
                "keywords": _niche_keywords_dict(s.niche),
                "score": s.blue_ocean_score,
                "apps_found": s.apps_found,
                "max_app_ratings": s.max_app_ratings,
                "dissatisfaction_pct": s.dissatisfaction_pct,
            }
            for s in scores
        ]

    if has_cache:
        await db.validation_cache.update_one(
            {"cache_key": cache_key},
            {
                "$set": {
                    "cache_key": cache_key,
                    "mode": mode,
                    "niches": niches,
                    "cached_at": now,
                    "expires_at": now + SCOUT_CACHE_TTL,
                }
            },
            upsert=True,
        )

    return {
        "mode": mode,
        "cached": False,
        "cached_at": now.isoformat(),
        "niches": niches,
    }


@router.get("/alerts")
async def list_alerts(
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
    watch: str | None = Query(default=None),
    unacknowledged_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict]:
    alerts = await repo.list_alerts(
        watch_slug=watch, unacknowledged_only=unacknowledged_only, limit=limit
    )
    return [a.model_dump(by_alias=True, mode="json") for a in alerts]


@router.post("/alerts/{alert_id}/ack")
async def ack_alert(
    alert_id: str,
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
) -> dict:
    updated = await repo.acknowledge_alert(alert_id)
    if updated is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return updated.model_dump(by_alias=True, mode="json")
