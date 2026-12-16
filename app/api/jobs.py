"""REST API for triggering collection jobs, inspecting job_runs, and viewing current quota."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.niche_scout import scout_best_niche, scout_underserved_niches
from analysis.pipeline import run_discovery_analysis
from analysis.retention import run_retention_cleanup
from app.config.settings import Settings, get_settings
from collection.alerts import evaluate_and_dispatch_alerts
from collection.collect import run_collect
from collection.quota import period_key
from persistence.corpus_repository import CorpusRepository
from persistence.models.documents import utcnow
from persistence.mongo import get_db

router = APIRouter(prefix="/api", tags=["jobs"])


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
    background_tasks.add_task(run_collect, settings, db, watch_slug=watch)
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
) -> list[dict]:
    now = utcnow()
    periods = [p for p in (period_key("day", now), period_key("month", now)) if p]
    docs = await repo.list_quota_usage(periods)
    return [d.model_dump(by_alias=True, mode="json") for d in docs]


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
        await run_discovery_analysis(
            settings,
            db,
            watch_slug=slug,
            run_trends=run_trends,
            use_llm=use_llm,
            output_path=f"reports/discovery-{slug}.md",
        )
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
    background_tasks.add_task(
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
    older_than_days: int | None = Query(default=None, ge=1, le=3650),
) -> dict:
    background_tasks.add_task(
        run_retention_cleanup, settings, db, older_than_days=older_than_days
    )
    return {
        "status": "scheduled",
        "job": "cleanup",
        "older_than_days": older_than_days or settings.raw_text_retention_days,
    }


@router.post("/jobs/scout")
async def trigger_scout(
    settings: Annotated[Settings, Depends(get_jobs_settings)],
    mode: Literal["broad", "blue-ocean"] = Query(default="blue-ocean"),
) -> dict:
    if mode == "broad":
        scores = await scout_best_niche(settings)
        return {
            "mode": mode,
            "niches": [
                {
                    "slug": s.niche.slug,
                    "name": s.niche.name,
                    "score": s.scout_score,
                    "apps_found": s.apps_found,
                    "dissatisfaction_pct": s.dissatisfaction_pct,
                }
                for s in scores
            ],
        }
    scores = await scout_underserved_niches(settings)
    return {
        "mode": mode,
        "niches": [
            {
                "slug": s.niche.slug,
                "name": s.niche.name,
                "score": s.blue_ocean_score,
                "apps_found": s.apps_found,
                "max_app_ratings": s.max_app_ratings,
                "dissatisfaction_pct": s.dissatisfaction_pct,
            }
            for s in scores
        ],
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
