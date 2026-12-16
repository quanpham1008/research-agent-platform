"""End-to-end discovery analysis pipeline: load items -> filter -> cluster -> Google Trends -> score -> Markdown report."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
from pathlib import Path

from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.cluster import build_competitor_profiles, cluster_pain_signals
from analysis.competitor_intel import analyze_competitors
from analysis.extract_llm import enrich_signals_with_llm
from analysis.filter import extract_pain_signals
from analysis.google_trends import TrendCheck, fetch_google_trend
from analysis.persistence_tracker import persist_scored_clusters, track_clusters_over_time
from analysis.report import render_discovery_report
from analysis.scoring import ScoredOpportunity, score_cluster
from analysis.user_research import analyze_user_research
from app.config.settings import Settings
from collection.watch_service import expand_watch_keywords
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import ConnectorRunStats, ItemDoc, JobRunDoc, WatchDoc
from persistence.models.documents import utcnow

logger = logging.getLogger(__name__)

TRENDS_GEO_BY_MARKET: dict[str, str] = {
    "vn": "VN",
    "us": "US",
}


@dataclass
class DiscoveryReportResult:
    watch_slug: str
    markdown: str
    output_path: str | None
    total_items: int
    pain_signal_count: int
    opportunities: list[ScoredOpportunity]
    generated_at: datetime


async def _load_watch_items(db: AsyncIOMotorDatabase, watch: WatchDoc) -> list[ItemDoc]:
    watch_keys = [k for k in (watch.id, watch.slug) if k]
    out: list[ItemDoc] = []
    async for raw in db.items.find({"watch_ids": {"$in": watch_keys}}):
        raw["_id"] = str(raw["_id"])
        out.append(ItemDoc.model_validate(raw))
    return out


async def run_discovery_analysis(
    settings: Settings,
    db: AsyncIOMotorDatabase,
    *,
    watch_slug: str,
    run_trends: bool = True,
    use_llm: bool = True,
    max_trend_themes: int = 5,
    output_path: str | Path | None = None,
) -> DiscoveryReportResult:
    """Analyze all collected items for a watch, run optional LLM batch extraction, track cross-week clusters, cross-check Google Trends, and emit a report."""
    repo = CorpusRepository(db)
    job_doc = JobRunDoc(job="analyze", watch_slug=watch_slug, status="running")
    job_id = await repo.create_job_run(job_doc)

    try:
        watch = await repo.get_watch_by_slug(watch_slug)
        if watch is None:
            raise LookupError(f"Watch not found: {watch_slug}")

        # Spec §3: retry keyword expansion for watches created during gateway 429
        if not watch.keywords_expanded and settings.llm_enabled:
            expanded_kw, ok = await expand_watch_keywords(
                watch.name, watch.description, watch.markets, watch.keywords, settings
            )
            if ok:
                updated_watch = await repo.update_watch(
                    watch.slug,
                    {"keywords": expanded_kw.model_dump(), "keywords_expanded": True},
                )
                if updated_watch is not None:
                    watch = updated_watch

        items = await _load_watch_items(db, watch)
        signals = extract_pain_signals(items)
        extraction_mode = "heuristic_lexicon"
        if use_llm and settings.llm_enabled and settings.llm_extract_enabled:
            signals, llm_stats = await enrich_signals_with_llm(
                signals, items, settings, db
            )
            extraction_mode = llm_stats.mode

        competitors = build_competitor_profiles(items)
        competitive_landscape = analyze_competitors(items)
        user_research = analyze_user_research(items)
        default_en = (watch.keywords.en or ["expense tracker app"])[0]
        default_vi = (watch.keywords.vi or ["app quản lý chi tiêu"])[0]
        clusters = cluster_pain_signals(
            signals, default_trend_en=default_en, default_trend_vi=default_vi
        )

        # Part 2: persist weekly metrics & compute multi-week persistence/growth
        persistence_by_slug = await track_clusters_over_time(db, watch, clusters)

        # Cross-verify Top N themes on Google Trends (VN and/or US based on watch.markets)
        trend_geos = [
            (m, TRENDS_GEO_BY_MARKET[m])
            for m in watch.markets
            if m in TRENDS_GEO_BY_MARKET
        ]
        trends_by_slug: dict[str, list[TrendCheck]] = {}
        trend_calls = 0
        if run_trends and trend_geos:
            for cl in clusters[:max_trend_themes]:
                checks: list[TrendCheck] = []
                for market, geo in trend_geos:
                    q = cl.trend_query_vi if market == "vn" else cl.trend_query_en
                    chk = await fetch_google_trend(q, geo, settings, db=db)
                    checks.append(chk)
                    if not chk.cached and chk.error is None:
                        trend_calls += 1
                trends_by_slug[cl.slug] = checks

        latest_cal = await repo.get_latest_scoring_calibration()
        cal_weights = latest_cal.weights if latest_cal and latest_cal.weights else None

        opportunities = [
            score_cluster(
                cl,
                competitors,
                trends_by_slug.get(cl.slug, []),
                extraction_mode=extraction_mode,
                persistence=persistence_by_slug.get(cl.slug),
                weights=cal_weights,
            )
            for cl in clusters
        ]
        opportunities.sort(key=lambda o: o.total_score, reverse=True)

        now = utcnow()
        await persist_scored_clusters(
            db, watch, opportunities, persistence_by_slug, now=now
        )
        markdown = render_discovery_report(
            watch,
            items,
            len(signals),
            opportunities,
            competitors,
            generated_at=now,
            extraction_mode=extraction_mode,
            competitive_landscape=competitive_landscape,
            user_research=user_research,
        )

        # Persist in MongoDB `discovery_reports`
        await db.discovery_reports.insert_one(
            {
                "watch_slug": watch.slug,
                "watch_id": watch.id,
                "generated_at": now,
                "extraction_mode": extraction_mode,
                "total_items": len(items),
                "pain_signal_count": len(signals),
                "opportunity_count": len(opportunities),
                "markdown": markdown,
            }
        )

        saved_path: str | None = None
        if output_path is not None:
            p = Path(output_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(markdown, encoding="utf-8")
            saved_path = str(p)

        await repo.finish_job_run(
            job_id,
            status="done",
            stats={
                "analysis": ConnectorRunStats(
                    fetched=len(items),
                    new=len(opportunities),
                    updated=len(signals),
                    quota_used=trend_calls,
                )
            },
        )
        return DiscoveryReportResult(
            watch_slug=watch.slug,
            markdown=markdown,
            output_path=saved_path,
            total_items=len(items),
            pain_signal_count=len(signals),
            opportunities=opportunities,
            generated_at=now,
        )
    except Exception as exc:
        logger.exception("Discovery analysis failed for watch %s", watch_slug)
        await repo.finish_job_run(job_id, status="failed", stats={}, error=str(exc))
        raise
