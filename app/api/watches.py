"""REST API for managing continuous collection watches."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from analysis.deep_dive import run_deep_dive
from app.config.settings import Settings, get_settings
from app.guides import render_untrusted_html
from collection.watch_service import expand_watch_keywords
from connectors.registry import build_default_registry
from persistence.corpus_repository import CorpusRepository, DuplicateWatchError
from persistence.models.corpus import Market, SeedApp, WatchDoc, WatchKeywords
from persistence.mongo import get_db

router = APIRouter(prefix="/api/watches", tags=["watches"])
logger = logging.getLogger(__name__)


class WatchCreate(BaseModel):
    slug: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    markets: list[Market] = Field(default_factory=lambda: ["vn", "us"], min_length=1)
    keywords: WatchKeywords = Field(default_factory=WatchKeywords)
    seed_apps: list[SeedApp] = Field(default_factory=list)
    sources: list[str] | None = None
    rss_feeds: list[str] = Field(default_factory=list)
    active: bool = True


class WatchPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    markets: list[Market] | None = Field(default=None, min_length=1)
    keywords: WatchKeywords | None = None
    seed_apps: list[SeedApp] | None = None
    sources: list[str] | None = None
    rss_feeds: list[str] | None = None
    active: bool | None = None


def get_watch_settings() -> Settings:
    return get_settings()


def get_corpus_repo(
    settings: Annotated[Settings, Depends(get_watch_settings)],
) -> CorpusRepository:
    return CorpusRepository(get_db(settings))


async def _expand_watch_keywords_bg(
    slug: str,
    name: str,
    description: str,
    markets: list[Market],
    base_keywords: WatchKeywords,
    settings: Settings,
    repo: CorpusRepository,
) -> None:
    try:
        keywords, expanded = await expand_watch_keywords(
            name, description, markets, base_keywords, settings
        )
        if expanded:
            await repo.update_watch(
                slug,
                {
                    "keywords": keywords.model_dump(),
                    "keywords_expanded": True,
                },
            )
    except Exception as exc:
        logger.warning("Background watch keyword expansion failed for %s: %s", slug, exc)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_watch(
    body: WatchCreate,
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_watch_settings)],
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    if await repo.get_watch_by_slug(body.slug) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Watch slug already exists: {body.slug}",
        )
    sources = (
        body.sources
        if body.sources is not None
        else build_default_registry(settings).default_sources_for_markets(body.markets)
    )
    doc = WatchDoc(
        slug=body.slug,
        name=body.name,
        description=body.description,
        markets=body.markets,
        keywords=body.keywords,
        keywords_expanded=False,
        seed_apps=body.seed_apps,
        sources=sources,
        rss_feeds=body.rss_feeds,
        active=body.active,
    )
    try:
        created = await repo.create_watch(doc)
    except DuplicateWatchError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if settings.llm_enabled:
        background_tasks.add_task(
            _expand_watch_keywords_bg,
            created.slug,
            created.name,
            created.description,
            created.markets,
            created.keywords,
            settings,
            repo,
        )
    return created.model_dump(by_alias=True, mode="json")


@router.get("")
async def list_watches(
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
    active_only: bool = False,
) -> list[dict]:
    watches = await repo.list_watches(active_only=active_only)
    return [w.model_dump(by_alias=True, mode="json") for w in watches]


@router.get("/{slug}")
async def get_watch(
    slug: str,
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    watch = await repo.get_watch_by_slug(slug)
    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found")
    return watch.model_dump(by_alias=True, mode="json")


@router.patch("/{slug}")
async def patch_watch(
    slug: str,
    body: WatchPatch,
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    updates = body.model_dump(exclude_none=True)
    if "keywords" in updates:
        updates["keywords_expanded"] = True
    updated = await repo.update_watch(slug, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Watch not found")
    return updated.model_dump(by_alias=True, mode="json")


@router.get("/{slug}/report")
async def get_watch_report(
    slug: str,
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    watch = await repo.get_watch_by_slug(slug)
    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found")
    doc = await repo.db.discovery_reports.find_one(
        {"watch_slug": slug}, sort=[("generated_at", -1)]
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Discovery report not generated yet")
    return {
        "watch_slug": slug,
        "generated_at": doc.get("generated_at").isoformat() if doc.get("generated_at") else None,
        "extraction_mode": doc.get("extraction_mode"),
        "total_items": int(doc.get("total_items") or 0),
        "pain_signal_count": int(doc.get("pain_signal_count") or 0),
        "opportunity_count": int(doc.get("opportunity_count") or 0),
        "markdown": doc.get("markdown", ""),
        # Same safe renderer as the guides (raw HTML escaped) so the dashboard can show formatted text.
        "html": render_untrusted_html(doc.get("markdown") or ""),
    }


@router.get("/{slug}/opportunities")
async def list_watch_opportunities(
    slug: str,
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
    min_score: float = Query(default=0.0, ge=0.0, le=100.0),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict]:
    watch = await repo.get_watch_by_slug(slug)
    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found")
    clusters = await repo.list_persistent_clusters(slug, min_score=min_score, limit=limit)
    return [c.model_dump(by_alias=True, mode="json") for c in clusters]


@router.get("/{slug}/clusters/{cluster_slug}")
async def get_watch_cluster_detail(
    slug: str,
    cluster_slug: str,
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    cluster = await repo.get_persistent_cluster(slug, cluster_slug)
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")
    metrics = await repo.list_cluster_metrics(slug, cluster_slug, limit=52)
    return {
        "cluster": cluster.model_dump(by_alias=True, mode="json"),
        "weekly_metrics": [m.model_dump(by_alias=True, mode="json") for m in metrics],
    }


class DeepDiveRequest(BaseModel):
    cluster_slug: str | None = None
    use_llm: bool = True
    run_trends: bool = False


@router.post("/{slug}/deep-dive")
async def create_watch_deep_dive(
    slug: str,
    body: DeepDiveRequest,
    settings: Annotated[Settings, Depends(get_watch_settings)],
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    try:
        res = await run_deep_dive(
            settings,
            repo.db,
            watch_slug=slug,
            cluster_slug=body.cluster_slug,
            use_llm=body.use_llm,
            run_trends=body.run_trends,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "watch_slug": res.watch_slug,
        "cluster_slug": res.cluster_slug,
        "cluster_title": res.cluster_title,
        "mode": res.mode,
        "score": res.opportunity.total_score,
        "verdict": res.opportunity.verdict,
        "citation_audit": {
            "passed": res.citation_audit.passed,
            "verified_count": len(res.citation_audit.verified_citations),
            "dropped_count": res.citation_audit.dropped_count,
            "dropped_reasons": res.citation_audit.dropped_reasons,
        },
        "markdown": res.markdown,
        "html": render_untrusted_html(res.markdown),
        "generated_at": res.generated_at.isoformat(),
    }
