"""REST API for human-in-the-loop opportunity reviews and scoring weight calibration."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from analysis.calibration import DEFAULT_SCORING_WEIGHTS, calibrate_weights_from_reviews
from app.config.settings import Settings, get_settings
from persistence.corpus_repository import CorpusRepository
from persistence.governance_repository import GovernanceRepository
from persistence.models.corpus import OpportunityReviewDoc, ReviewLabel
from persistence.models.studio_governance import StudioPostmortemDoc
from persistence.mongo import get_db

router = APIRouter(prefix="/api/reviews", tags=["reviews"])


class ReviewCreate(BaseModel):
    watch_slug: str = Field(..., min_length=1, max_length=64)
    cluster_slug: str = Field(..., min_length=1, max_length=120)
    label: ReviewLabel
    note: str = Field(default="", max_length=2000)
    feature_snapshot: dict[str, float] | None = None
    score_at_review: float | None = None


def get_review_settings() -> Settings:
    return get_settings()


def get_review_repo(
    settings: Annotated[Settings, Depends(get_review_settings)],
) -> CorpusRepository:
    return CorpusRepository(get_db(settings))


@router.post("")
async def upsert_review(
    body: ReviewCreate,
    repo: Annotated[CorpusRepository, Depends(get_review_repo)],
) -> dict:
    snapshot = body.feature_snapshot
    score = body.score_at_review
    if snapshot is None or score is None:
        cluster = await repo.get_persistent_cluster(body.watch_slug, body.cluster_slug)
        if cluster is None and snapshot is None:
            raise HTTPException(
                status_code=404,
                detail=f"Cluster '{body.cluster_slug}' not found in watch '{body.watch_slug}'",
            )
        if cluster is not None:
            snapshot = snapshot if snapshot is not None else dict(cluster.feature_snapshot)
            score = score if score is not None else float(cluster.latest_score)

    doc = OpportunityReviewDoc(
        watch_slug=body.watch_slug,
        cluster_slug=body.cluster_slug,
        label=body.label,
        note=body.note.strip(),
        score_at_review=float(score or 0.0),
        feature_snapshot=snapshot or {},
    )
    saved = await repo.upsert_opportunity_review(doc)
    return saved.model_dump(by_alias=True, mode="json")


@router.get("")
async def list_reviews(
    repo: Annotated[CorpusRepository, Depends(get_review_repo)],
    watch: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
) -> list[dict]:
    reviews = await repo.list_opportunity_reviews(watch_slug=watch, limit=limit)
    return [r.model_dump(by_alias=True, mode="json") for r in reviews]


@router.post("/calibrate")
async def run_calibration(
    repo: Annotated[CorpusRepository, Depends(get_review_repo)],
) -> dict:
    reviews = await repo.list_opportunity_reviews(limit=500)
    postmortems: list[StudioPostmortemDoc] = []
    if hasattr(repo, "list_postmortems"):
        postmortems = await repo.list_postmortems(limit=500)
    elif hasattr(repo, "db") and repo.db is not None and hasattr(repo.db, "studio_postmortems"):
        postmortems = await GovernanceRepository(repo.db).list_postmortems(limit=500)
    cal = calibrate_weights_from_reviews(reviews, postmortems=postmortems)
    saved = await repo.save_scoring_calibration(cal)
    return saved.model_dump(by_alias=True, mode="json")


@router.get("/calibration")
async def get_calibration(
    repo: Annotated[CorpusRepository, Depends(get_review_repo)],
) -> dict:
    latest = await repo.get_latest_scoring_calibration()
    if latest is None:
        return {
            "weights": dict(DEFAULT_SCORING_WEIGHTS),
            "sample_count": 0,
            "approved_count": 0,
            "rejected_count": 0,
            "method": "default_prior",
            "created_at": None,
        }
    return latest.model_dump(by_alias=True, mode="json")
