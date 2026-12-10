"""REST API for research runs."""

from __future__ import annotations

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from app.config.settings import Settings, get_settings
from persistence.models.documents import ResearchRunDoc, RunStatus
from persistence.mongo import get_db
from persistence.repositories import ResearchRepository
from pipelines.research_pipeline import execute_research_run

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["research"])


class ResearchCreate(BaseModel):
    user_query: str = Field(..., min_length=3, max_length=4000)
    industry: str | None = None
    audience: str | None = None
    geography: str | None = None
    keywords: list[str] = Field(default_factory=list)
    depth: Literal["fast", "thorough"] = "fast"


class ResearchCreateResponse(BaseModel):
    run_id: str
    status: str


def get_repo(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ResearchRepository:
    return ResearchRepository(get_db(settings))


@router.post("/research", response_model=ResearchCreateResponse)
async def start_research(
    body: ResearchCreate,
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[ResearchRepository, Depends(get_repo)],
) -> ResearchCreateResponse:
    run = ResearchRunDoc(
        user_query=body.user_query,
        industry=body.industry,
        audience=body.audience,
        geography=body.geography,
        keywords=body.keywords,
        depth=body.depth,
        status=RunStatus.PENDING,
    )
    run_id = await repo.create_run(run)
    logger.info("Scheduled research run %s", run_id)
    background_tasks.add_task(execute_research_run, run_id, settings)
    return ResearchCreateResponse(run_id=run_id, status=RunStatus.PENDING.value)


@router.get("/runs/{run_id}")
async def get_run(
    run_id: str,
    repo: Annotated[ResearchRepository, Depends(get_repo)],
) -> dict:
    run = await repo.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run.model_dump(by_alias=True, mode="json")


@router.get("/runs/{run_id}/report")
async def get_report(
    run_id: str,
    repo: Annotated[ResearchRepository, Depends(get_repo)],
) -> dict:
    run = await repo.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status == RunStatus.RATE_LIMITED:
        raise HTTPException(status_code=429, detail=run.error or "Rate limited; retry later")
    report = await repo.get_report(run_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not ready")
    return {"run_id": run_id, "markdown": report.markdown, "version": report.version}
