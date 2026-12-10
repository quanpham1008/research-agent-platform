"""REST API for triggering collection jobs, inspecting job_runs, and viewing current quota."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config.settings import Settings, get_settings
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
