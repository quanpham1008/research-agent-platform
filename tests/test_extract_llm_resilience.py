"""Tests for Task 6: resilient multilingual batch split-retry in analysis/extract_llm.py."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

import pytest

from analysis.extract_llm import (
    _call_batch_with_split_retry,
    _extract_batch_resilient,
    enrich_signals_with_llm,
)
from analysis.filter import extract_pain_signals
from app.config.settings import Settings
from persistence.models.corpus import ItemDoc
from pipelines.llm_utils import LLMRateLimited


def _make_multilingual_item(idx: int) -> ItemDoc:
    if idx % 2 == 0:
        text = f"App quá nhiều quảng cáo và ép mua gói trả phí quá đắt lần thứ {idx}!"
        lang, market = "vi", "vn"
    else:
        text = f"广告太多而且强制订阅太贵了，根本无法正常使用第{idx}次！"
        lang, market = "zh", "cn"
    return ItemDoc(
        id=f"ml-{idx}",
        platform="app_store",
        platform_item_id=f"ml-{idx}",
        kind="review",
        url=f"https://apps.apple.com/review/{idx}",
        title="",
        text=text,
        lang=lang,
        market=market,  # type: ignore[arg-type]
        author_hash=f"u-{idx}",
        published_at=datetime(2026, 12, 19, 8, 0, tzinfo=timezone.utc),
        engagement={"rating": 1},
        watch_ids=["w-ml"],
        content_hash=f"ch-ml-{idx}",
    )


@pytest.mark.asyncio
async def test_splits_truncated_8_item_multilingual_batch_into_4_and_4():
    calls = []

    async def fake_llm(batch):
        calls.append(len(batch))
        if len(batch) > 4:
            raise json.JSONDecodeError("Unterminated string", "{", 4700)
        return [{"idx": i, "is_pain_point": True} for i in range(len(batch))]

    items = list(range(8))
    results, split_count, failed_items = await _call_batch_with_split_retry(items, fake_llm)
    assert calls == [8, 4, 4]
    assert len(results) == 8
    assert split_count == 1
    assert failed_items == []
    assert _extract_batch_resilient is _call_batch_with_split_retry


@pytest.mark.asyncio
async def test_429_rate_limit_propagates_immediately_without_splitting():
    calls = []

    async def fake_429(batch):
        calls.append(len(batch))
        raise LLMRateLimited("429")

    with pytest.raises(LLMRateLimited):
        await _call_batch_with_split_retry(list(range(8)), fake_429)
    assert calls == [8]


@pytest.mark.asyncio
async def test_atomic_subbatch_len_le_2_stops_recursing_and_returns_failed_items():
    calls = []

    async def always_malformed(batch):
        calls.append(len(batch))
        raise ValueError("No JSON object found in model output")

    items = ["a", "b", "c", "d", "e"]
    results, split_count, failed_items = await _call_batch_with_split_retry(items, always_malformed)
    # 5 -> (2, 3) -> (2, (1, 2)); base case len <= 2 does NOT split further
    assert calls == [5, 2, 3, 1, 2]
    assert results == []
    assert split_count == 2
    assert failed_items == items


@pytest.mark.asyncio
async def test_enrich_signals_with_llm_recovers_truncated_8_item_vn_cn_batch_and_passes_max_tokens_3000():
    items = [_make_multilingual_item(i) for i in range(8)]
    signals = extract_pain_signals(items)
    assert len(signals) == 8

    observed_max_tokens: list[int | None] = []
    batch_sizes: list[int] = []

    async def fake_llm(settings: Settings, messages: list[dict[str, str]], budget: Any, **kwargs: Any):
        observed_max_tokens.append(kwargs.get("max_tokens"))
        user_msg = messages[1]["content"]
        # Count items sent in payload by counting "'idx':" occurrences
        count = user_msg.count("'idx':")
        batch_sizes.append(count)
        if count > 4:
            raise json.JSONDecodeError("Unterminated string", "{", 4700)
        return {
            "results": [
                {
                    "idx": i,
                    "is_pain_point": True,
                    "problem_statement": f"Aggressive paywall and ad wall #{count}-{i}",
                    "severity": 5,
                    "frequency_signal": "daily",
                    "wtp_level": "implicit",
                    "evidence_quote": "too short",  # will safely fallback to verbatim excerpt
                    "confidence": 0.9,
                }
                for i in range(count)
            ]
        }

    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test", LLM_EXTRACT_ENABLED=True)
    assert settings.llm_extract_batch_size == 8
    assert settings.llm_extract_max_tokens == 3000

    enriched, stats = await enrich_signals_with_llm(
        signals, items, settings, db=None, llm_fn=fake_llm
    )

    assert batch_sizes == [8, 4, 4]
    assert all(mt == 3000 for mt in observed_max_tokens)
    assert stats.split_retries == 1
    assert stats.llm_extracted == 8
    assert stats.rate_limited is False
    assert stats.mode == "llm_batch"
    assert len(enriched) == 8
    assert all("Aggressive paywall" in s.problem_statement for s in enriched)


@pytest.mark.asyncio
async def test_enrich_signals_with_llm_atomic_failure_only_falls_back_failed_subbatch():
    items = [_make_multilingual_item(i) for i in range(4)]
    signals = extract_pain_signals(items)
    assert len(signals) == 4

    async def partial_malformed(settings: Settings, messages: list[dict[str, str]], budget: Any, **kwargs: Any):
        user_msg = messages[1]["content"]
        count = user_msg.count("'idx':")
        if count > 2:
            raise json.JSONDecodeError("Truncated", "{", 4700)
        # Fail only the Vietnamese sub-batch or second sub-batch deterministically
        if "ml-2" in user_msg or "lần thứ 2" in user_msg or "第3次" in user_msg:
            raise ValueError("No JSON object found")
        return {
            "results": [
                {
                    "idx": i,
                    "is_pain_point": True,
                    "problem_statement": f"Recovered pain {i}",
                    "severity": 4,
                    "frequency_signal": "recurring",
                    "wtp_level": "none",
                    "confidence": 0.85,
                }
                for i in range(count)
            ]
        }

    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test", LLM_EXTRACT_ENABLED=True)
    enriched, stats = await enrich_signals_with_llm(
        signals, items, settings, db=None, llm_fn=partial_malformed
    )

    assert stats.split_retries == 1
    assert stats.llm_extracted == 2
    assert stats.rate_limited is False
    assert len(enriched) == 4
    recovered = [s for s in enriched if s.problem_statement.startswith("Recovered pain")]
    heuristic_fallback = [s for s in enriched if not s.problem_statement.startswith("Recovered pain")]
    assert len(recovered) == 2
    assert len(heuristic_fallback) == 2
