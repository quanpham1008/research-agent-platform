"""Deterministic opportunity scoring + guards."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.config.settings import Settings, scoring_weights_from_settings
from persistence.models.documents import InsightDoc, OpportunityDoc, OpportunityScores


HYPE_PATTERNS = re.compile(
    r"\b(ai|crypto|nft|web3|metaverse|gpt)\b",
    re.IGNORECASE,
)


@dataclass
class InsightSignals:
    """Heuristic 0-10 subscores before weighting."""

    pain: float
    frequency: float
    monetization: float
    market: float
    competition_gap: float
    growth: float
    evidence_sources: int
    failed_false_demand: bool


def false_demand_heuristic(text: str) -> bool:
    """Return True if likely hype/noise (should down-rank or skip)."""
    if not text.strip():
        return True
    if len(text) < 40:
        return True
    # Too many hype tokens
    if len(HYPE_PATTERNS.findall(text)) >= 3:
        return True
    return False


def _score_from_insight(insight: InsightDoc, pain_texts: list[str]) -> InsightSignals:
    combined = " ".join(pain_texts + [insight.title, insight.summary])
    failed = false_demand_heuristic(combined)

    # Heuristic mapping to 0-10
    pain = min(10.0, 3.0 + insight.confidence * 7.0)
    frequency = min(10.0, 5.0 + (insight.cluster_stats.get("size", 1) - 1) * 0.8)
    monetization = 5.0
    if re.search(r"\b(money|invoice|pay|revenue|tax|cost|debt)\b", combined, re.I):
        monetization = 8.0
    market = min(10.0, 4.0 + insight.confidence * 5.0)
    competition_gap = 6.0  # default until competitor pass fills
    growth = 5.5

    evidence_sources = insight.cluster_stats.get("size", 0)
    return InsightSignals(
        pain=pain,
        frequency=frequency,
        monetization=monetization,
        market=market,
        competition_gap=competition_gap,
        growth=growth,
        evidence_sources=int(evidence_sources) if evidence_sources else len(pain_texts),
        failed_false_demand=failed,
    )


def weighted_total(signals: InsightSignals, weights: dict[str, float]) -> float:
    parts = {
        "pain": signals.pain * weights["pain"],
        "frequency": signals.frequency * weights["frequency"],
        "monetization": signals.monetization * weights["monetization"],
        "market": signals.market * weights["market"],
        "competition_gap": signals.competition_gap * weights["competition_gap"],
        "growth": signals.growth * weights["growth"],
    }
    return round(sum(parts.values()), 2)


def score_opportunity_for_insight(
    insight: InsightDoc,
    pain_texts: list[str],
    settings: Settings,
    *,
    competitor_gap_override: float | None = None,
) -> OpportunityDoc:
    weights = scoring_weights_from_settings(settings)
    sig = _score_from_insight(insight, pain_texts)
    if competitor_gap_override is not None:
        sig.competition_gap = max(0.0, min(10.0, competitor_gap_override))

    total = weighted_total(sig, weights)
    if sig.failed_false_demand:
        total *= 0.5

    if sig.evidence_sources < settings.min_evidence_sources:
        total *= 0.7

    scores = OpportunityScores(
        pain=round(sig.pain, 2),
        frequency=round(sig.frequency, 2),
        monetization=round(sig.monetization, 2),
        market=round(sig.market, 2),
        competition_gap=round(sig.competition_gap, 2),
        growth=round(sig.growth, 2),
        total=min(100.0, total * 10.0),
    )

    verdict = "SKIP"
    if scores.total >= 60 and not sig.failed_false_demand:
        verdict = "BUILD"
    elif scores.total >= 40:
        verdict = "REVIEW"

    title = insight.title
    rationale = (
        f"Weighted score using configurable weights; evidence_sources={sig.evidence_sources}. "
        f"False-demand filter: {sig.failed_false_demand}."
    )

    return OpportunityDoc(
        run_id=insight.run_id,
        insight_id=insight.id or "",
        title=title,
        scores=scores,
        verdict=verdict,
        rationale=rationale,
        evidence_source_count=sig.evidence_sources,
    )
