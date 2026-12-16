"""Unit tests for Part 2: batched LLM extraction, citation checks, weekly persistence, and retention."""

from __future__ import annotations

from datetime import datetime, timezone

from analysis.cluster import cluster_pain_signals
from analysis.extract_llm import enrich_signals_with_llm, verify_verbatim_quote
from analysis.filter import extract_pain_signals
from analysis.persistence_tracker import iso_week_key, summarize_weekly_series
from analysis.scoring import score_cluster
from app.config.settings import Settings
from persistence.models.corpus import ItemDoc
from pipelines.llm_utils import LLMRateLimited


def _make_item(pid: str, text: str, *, rating: int | None = 2, platform: str = "app_store") -> ItemDoc:
    return ItemDoc(
        id=pid,
        platform=platform,
        platform_item_id=pid,
        kind="review" if platform == "app_store" else "comment",
        url=f"https://example.com/{pid}",
        title="",
        text=text,
        lang="en",
        market="us",
        author_hash=f"author-{pid}",
        published_at=datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc),
        engagement={"rating": rating} if rating is not None else {"likes": 3},
        watch_ids=["w1"],
        content_hash=f"ch-{pid}",
    )


def test_verify_verbatim_quote():
    src = "App crashes every single time I try to export CSV! Would happily pay $10 one-time."
    assert verify_verbatim_quote("crashes every single time I try to export CSV", src) is True
    assert verify_verbatim_quote("  CRASHES   every single time ", src) is True
    assert verify_verbatim_quote("completely invented quote not in text", src) is False
    assert verify_verbatim_quote("short", src) is False


async def test_enrich_signals_with_llm_verifies_quotes_drops_non_pain_and_embeds():
    items = [
        _make_item("i1", "Too many ads and expensive subscription paywall, I would pay for a one-time fee!"),
        _make_item("i2", "App crashes when syncing across iPhone and Android, lost all my data."),
        _make_item("i3", "Just testing something slow maybe not a real issue."),
    ]
    signals = extract_pain_signals(items)
    assert len(signals) == 3

    async def fake_llm(settings, messages, budget, **kwargs):
        return {
            "results": [
                {
                    "idx": 0,
                    "is_pain_point": True,
                    "problem_statement": "Aggressive subscription paywall blocks core features",
                    "job_to_be_done": "When I track expenses, I want fair one-time pricing",
                    "persona": "Budget-conscious solo user",
                    "severity": 5,
                    "frequency_signal": "daily",
                    "current_workaround": "Spreadsheet",
                    "existing_tools_mentioned": ["Spendee"],
                    "wtp_level": "explicit",
                    "wtp_quote": "would pay for a one-time fee",
                    "evidence_quote": "expensive subscription paywall",
                    "platform_need_hints": ["mobile:quick_entry"],
                    "confidence": 0.92,
                },
                {
                    "idx": 1,
                    "is_pain_point": True,
                    "problem_statement": "Cross-device sync causes data loss",
                    "severity": 5,
                    "frequency_signal": "recurring",
                    "wtp_level": "none",
                    "evidence_quote": "HALLUCINATED QUOTE NOT IN SOURCE TEXT",
                    "platform_need_hints": ["mobile:offline"],
                    "confidence": 0.9,
                },
                {
                    "idx": 2,
                    "is_pain_point": False,
                    "problem_statement": "",
                    "severity": 1,
                    "confidence": 0.95,
                },
            ]
        }

    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test", LLM_EXTRACT_ENABLED=True)
    enriched, stats = await enrich_signals_with_llm(
        signals, items, settings, db=None, llm_fn=fake_llm
    )
    assert stats.mode == "llm_batch"
    assert stats.llm_calls == 1
    assert stats.llm_extracted == 3
    assert stats.dropped_non_pain == 1
    assert stats.embedded_count == 3
    assert len(enriched) == 2

    # First signal uses verified LLM verbatim quote + embedding
    s0 = next(s for s in enriched if s.item_id == "i1")
    assert s0.excerpt == "expensive subscription paywall"
    assert s0.problem_statement == "Aggressive subscription paywall blocks core features"
    assert s0.embedding is not None and len(s0.embedding) == 256

    # Second signal rejected hallucinated quote and fell back to deterministic excerpt
    s1 = next(s for s in enriched if s.item_id == "i2")
    assert "HALLUCINATED" not in s1.excerpt
    assert "crashes" in s1.excerpt.lower()


async def test_enrich_signals_with_llm_falls_back_cleanly_on_429():
    items = [_make_item("i1", "Too many ads and expensive subscription paywall!")]
    signals = extract_pain_signals(items)

    async def rate_limited_llm(*args, **kwargs):
        raise LLMRateLimited("gateway closed")

    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test")
    enriched, stats = await enrich_signals_with_llm(
        signals, items, settings, db=None, llm_fn=rate_limited_llm
    )
    assert stats.rate_limited is True
    assert stats.mode == "heuristic_lexicon"
    assert len(enriched) == 1


def test_summarize_weekly_series_and_persistence_scoring():
    assert iso_week_key(datetime(2026, 12, 10, tzinfo=timezone.utc)) == "2026-W50"

    rising = summarize_weekly_series(
        "c1", {"2026-W47": 3, "2026-W48": 4, "2026-W49": 8, "2026-W50": 10}
    )
    assert rising.weeks_active == 4
    assert rising.trend_status == "rising"
    assert rising.growth_pct is not None and rising.growth_pct > 100

    persistent = summarize_weekly_series(
        "c2", {"2026-W47": 5, "2026-W48": 5, "2026-W49": 5, "2026-W50": 5}
    )
    assert persistent.trend_status == "persistent"
    assert persistent.growth_pct == 0.0

    declining = summarize_weekly_series(
        "c3", {"2026-W47": 12, "2026-W48": 10, "2026-W49": 4, "2026-W50": 3}
    )
    assert declining.trend_status == "declining"

    spike = summarize_weekly_series("c4", {"2026-W50": 15})
    assert spike.trend_status == "spike"

    items = [
        _make_item("p1", "Too many ads and expensive subscription paywall!", platform="app_store"),
        _make_item("p2", "Overpriced subscription paywall, I would pay one-time fee.", platform="hackernews", rating=None),
    ]
    clusters = cluster_pain_signals(extract_pain_signals(items))
    cl = clusters[0]

    opp_rising = score_cluster(cl, [], [], extraction_mode="llm_batch", persistence=rising)
    opp_spike = score_cluster(cl, [], [], extraction_mode="heuristic_lexicon", persistence=spike)
    assert opp_rising.trend_norm > opp_spike.trend_norm
    assert opp_rising.total_score > opp_spike.total_score
    assert any("bền vững" in c for c in opp_rising.reliability.passed_checks)
    assert any("spike" in f for f in opp_spike.reliability.red_flags)
