"""End-to-end research run: ingest → pains → insights → score → competitors → report."""

from __future__ import annotations

import logging
from typing import Any

from app.config.settings import Settings, get_settings
from research_agents.competitor_agent import build_competitors_for_opportunity
from research_agents.feasibility_agent import run_feasibility
from research_agents.insight_agent import refine_insight_title
from research_agents.pain_agent import extract_pains_from_text
from research_agents.planner import run_planner
from research_agents.report_agent import run_report_writer
from research_agents.verifier_agent import run_verifier
from core.clustering import cluster_pains_to_insights
from core.embeddings import embed_texts
from core.normalization import normalize_text
from core.scoring_engine import score_opportunity_for_insight
from core.cache import TTLCache
from persistence.models.documents import (
    InsightDoc,
    OpportunityDoc,
    PainPointDoc,
    RawSourceDoc,
    ReportDoc,
    ResearchRunDoc,
    RunStatus,
)
from persistence.mongo import ensure_indexes, get_db
from persistence.repositories import ResearchRepository
from pipelines.llm_utils import LLMRateLimited, RunBudget
from services.github_client import search_github_repos
from services.github_issues import search_github_issues
from services.hn_client import search_hn
from services.reddit_client import search_reddit

logger = logging.getLogger(__name__)


def dedupe_raw(sources: list[RawSourceDoc]) -> list[RawSourceDoc]:
    seen: set[str] = set()
    out: list[RawSourceDoc] = []
    for s in sources:
        key = s.content_hash or s.url
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


async def execute_research_run(run_id: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    db = get_db(settings)
    repo = ResearchRepository(db)
    budget = RunBudget(settings, repo, run_id)
    cache = TTLCache(ttl_seconds=settings.http_cache_ttl_seconds)

    await repo.update_run(run_id, status=RunStatus.RUNNING)
    run = await repo.get_run(run_id)
    if not run:
        logger.error("Run %s not found", run_id)
        return

    try:
        brief = _brief_from_run(run)
        plan = await run_planner(brief, settings, budget)

        queries: list[str] = list(plan.get("search_queries") or [brief])[:6]
        subreddits = plan.get("subreddits") or []

        raw_all: list[RawSourceDoc] = []
        for q in queries:
            raw_all.extend(await search_hn(q, run_id, settings, cache=cache))
            if settings.max_sources_per_run <= len(raw_all):
                break
        for q in queries:
            if len(raw_all) >= settings.max_sources_per_run:
                break
            for sub in (subreddits[:2] if subreddits else [None]):
                raw_all.extend(
                    await search_reddit(q, run_id, settings, subreddit=sub, cache=cache)
                )
                if len(raw_all) >= settings.max_sources_per_run:
                    break

        raw_all = dedupe_raw(raw_all)[: settings.max_sources_per_run]
        if not raw_all:
            raw_all = _fixture_raw_fallback(run_id, brief)

        await repo.insert_raw_sources(raw_all)
        raws = await repo.list_raw_sources(run_id)

        pains: list[PainPointDoc] = []
        for raw in raws:
            for ptext in await extract_pains_from_text(raw.content, settings, budget):
                pains.append(
                    PainPointDoc(
                        run_id=run_id,
                        text=ptext,
                        normalized_text=normalize_text(ptext),
                        industry=run.industry,
                        source_ids=[raw.id] if raw.id else [],
                        tags=[],
                    )
                )

        if not pains:
            pains.append(
                PainPointDoc(
                    run_id=run_id,
                    text=brief[:500],
                    normalized_text=normalize_text(brief),
                    industry=run.industry,
                    source_ids=[],
                    tags=["fallback"],
                )
            )

        pain_ids = await repo.insert_pain_points(pains)
        for p, pid in zip(pains, pain_ids):
            p.id = pid

        emb = await embed_texts(
            [p.normalized_text or p.text for p in pains],
            settings,
            use_api=settings.llm_enabled,
        )

        draft_insights = cluster_pains_to_insights(run_id, pains, emb)
        refined: list[InsightDoc] = []
        for ins in draft_insights:
            refined.append(await refine_insight_title(ins, settings, budget))

        insight_ids = await repo.insert_insights(refined)
        for ins, iid in zip(refined, insight_ids):
            ins.id = iid

        opportunities: list[OpportunityDoc] = []
        pain_by_id = {p.id: p for p in pains if p.id}

        for ins in refined:
            if not ins.id:
                continue
            texts = [
                pain_by_id[pid].text
                for pid in ins.pain_ids
                if pid in pain_by_id
            ] or [ins.summary]
            gh_q = (plan.get("github_queries") or [ins.title])[:1]
            gh_n = 0
            if gh_q:
                gh_n = len(await search_github_repos(str(gh_q[0]), settings, cache=cache))
            gap = 8.0 if gh_n < 4 else 5.5
            opp = score_opportunity_for_insight(
                ins,
                texts,
                settings,
                competitor_gap_override=gap,
            )
            opp.insight_id = ins.id
            opportunities.append(opp)

        opp_ids = await repo.insert_opportunities(opportunities)
        for o, oid in zip(opportunities, opp_ids):
            o.id = oid

        competitors_saved = 0
        top_opps = sorted(
            opportunities,
            key=lambda x: x.scores.total,
            reverse=True,
        )[:3]
        for opp in top_opps:
            comps = await build_competitors_for_opportunity(opp, settings, budget)
            if comps:
                await repo.insert_competitors(comps)
                competitors_saved += len(comps)

        ghi_q = (plan.get("github_queries") or queries[:1])[:1]
        issue_hits = 0
        if ghi_q:
            issues = await search_github_issues(str(ghi_q[0]), settings, cache=cache)
            issue_hits = len(issues)

        context = _build_context_blob(
            run,
            raws,
            pains,
            refined,
            opportunities,
            plan,
            competitors_saved,
            github_issue_hits=issue_hits,
        )
        feas = await run_feasibility(context, settings, budget)
        draft = await run_report_writer(
            context + f"\n\n## Feasibility\n\n{feas}",
            settings,
            budget,
        )
        verified = await run_verifier(draft, settings, budget)
        final_md = f"{draft}\n\n{verified}"

        await repo.insert_report(
            ReportDoc(
                run_id=run_id,
                markdown=final_md,
                opportunity_ids=[oid for oid in opp_ids],
            )
        )
        await repo.update_run(run_id, status=RunStatus.COMPLETED)
        logger.info("Run %s completed", run_id)
    except Exception as e:
        status, error = status_for_exception(e)
        if status is RunStatus.RATE_LIMITED:
            logger.warning("Run %s rate limited: %s", run_id, e)
        else:
            logger.exception("Run %s failed", run_id)
        await repo.update_run(run_id, status=status, error=error)


def status_for_exception(exc: Exception) -> tuple[RunStatus, str]:
    if isinstance(exc, LLMRateLimited):
        return RunStatus.RATE_LIMITED, f"429: {exc}"
    return RunStatus.FAILED, str(exc)


def _brief_from_run(run: ResearchRunDoc) -> str:
    parts = [run.user_query]
    if run.industry:
        parts.append(f"Industry: {run.industry}")
    if run.audience:
        parts.append(f"Audience: {run.audience}")
    if run.keywords:
        parts.append("Keywords: " + ", ".join(run.keywords))
    return "\n".join(parts)


def _fixture_raw_fallback(run_id: str, brief: str) -> list[RawSourceDoc]:
    """Deterministic offline content so clustering always has input."""
    from core.normalization import content_hash

    text = (
        f"Users discuss: {brief}. "
        "Common complaints: invoicing is broken, tax reporting takes hours, "
        "no unified dashboard, tools are too expensive for solo freelancers."
    )
    return [
        RawSourceDoc(
            run_id=run_id,
            source="fixture",
            url="https://example.com/fixture-thread",
            title="Fixture discussion",
            content=text,
            content_hash=content_hash(text, "fixture"),
            metadata={"fixture": True},
        )
    ]


def _build_context_blob(
    run: ResearchRunDoc,
    raws: list,
    pains: list,
    insights: list,
    opps: list,
    plan: dict[str, Any],
    competitors_saved: int,
    github_issue_hits: int = 0,
) -> str:
    lines = [
        f"# Brief\n{run.user_query}",
        f"\n## Planner\n{plan}",
        f"\n## Sources ({len(raws)})\n",
    ]
    for r in raws[:15]:
        lines.append(f"- ({r.source}) {r.title or r.url}")
    lines.append(f"\n## Sample pains ({len(pains)})\n")
    for p in pains[:12]:
        lines.append(f"- {p.text[:300]}")
    lines.append(f"\n## Insights ({len(insights)})\n")
    for i in insights:
        lines.append(f"- **{i.title}** (confidence {i.confidence:.2f})")
    lines.append(f"\n## Opportunities\n")
    for o in sorted(opps, key=lambda x: x.scores.total, reverse=True)[:8]:
        lines.append(
            f"- {o.title}: score={o.scores.total:.1f} verdict={o.verdict} "
            f"(evidence sources: {o.evidence_source_count})"
        )
    lines.append(f"\n## Competitor rows saved: {competitors_saved}\n")
    lines.append(f"\n## GitHub issues matched (signal): {github_issue_hits}\n")
    return "\n".join(lines)
