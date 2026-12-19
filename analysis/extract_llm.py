"""Part 2: Batched LLM pain-point extraction with citation verification, Mongo cache, and 429 fallback."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
from typing import Any, Awaitable, Callable, Sequence, TypeVar

from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.filter import PainSignal
from app.config.settings import Settings
from core.embeddings import embed_texts
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import ExtractedPainDoc, ItemDoc
from pipelines.llm_utils import LLMRateLimited, chat_json

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are a multilingual product research analyst extracting verifiable user pain points "
    "from social posts and app reviews (Vietnamese, English, Chinese). "
    "For each input item (identified by `idx`), decide if it contains a genuine product/app pain point. "
    "Return ONLY valid JSON: {\"results\": [ ... ]} where each object has:\n"
    "- idx (int): matching input index\n"
    "- is_pain_point (bool)\n"
    "- problem_statement (str): concise canonical problem statement in English (empty if not a pain point)\n"
    "- job_to_be_done (str): 'When I ..., I want to ..., so I can ...'\n"
    "- persona (str): brief user role/segment\n"
    "- severity (int): 1..5\n"
    "- frequency_signal (str): one of 'one-off', 'recurring', 'daily', 'unknown'\n"
    "- current_workaround (str): what user currently does instead\n"
    "- existing_tools_mentioned (list[str]): app/tool names explicitly mentioned\n"
    "- wtp_level (str): 'none', 'implicit', or 'explicit'\n"
    "- wtp_quote (str): verbatim substring from source text if wtp_level != 'none', else ''\n"
    "- evidence_quote (str): verbatim substring copied EXACTLY from the source text proving the pain\n"
    "- platform_need_hints (list[str]): subset of ['mobile:offline','mobile:camera_ocr','mobile:bank_sms_sync',"
    "'mobile:quick_entry','mobile:push_reminder','web:export_reporting','web:multi_user_collab']\n"
    "- confidence (float): 0.0..1.0\n"
    "NEVER invent quotes. Every evidence_quote MUST appear verbatim in the source text."
)

_VALID_FREQ = frozenset({"one-off", "recurring", "daily", "unknown"})
_VALID_WTP = frozenset({"none", "implicit", "explicit"})
_VALID_HINTS = frozenset(
    {
        "mobile:offline",
        "mobile:camera_ocr",
        "mobile:bank_sms_sync",
        "mobile:quick_entry",
        "mobile:push_reminder",
        "web:export_reporting",
        "web:multi_user_collab",
    }
)


@dataclass
class LLMExtractionStats:
    mode: str  # llm_cached | llm_batch | llm_partial | heuristic_lexicon
    total_candidates: int = 0
    cache_hits: int = 0
    llm_extracted: int = 0
    dropped_non_pain: int = 0
    llm_calls: int = 0
    split_retries: int = 0
    rate_limited: bool = False
    embedded_count: int = 0


_T = TypeVar("_T")
_R = TypeVar("_R")


async def _call_batch_with_split_retry(
    batch: Sequence[_T],
    call_fn: Callable[[Sequence[_T]], Awaitable[Sequence[_R]]],
) -> tuple[list[_R], int, list[_T]]:
    """Run an async batch extraction call, recursively halving on JSON/ValueError truncation.

    - Propagates `LLMRateLimited` (429) immediately without splitting.
    - Stops recursing when `len(batch) <= 2` and returns those items in `failed_items`
      so only the atomic failing sub-batch falls back to heuristic extraction.
    """
    if not batch:
        return [], 0, []
    try:
        results = await call_fn(batch)
        return list(results), 0, []
    except LLMRateLimited:
        raise
    except (json.JSONDecodeError, ValueError) as exc:
        if len(batch) <= 2:
            logger.warning(
                "Atomic LLM extraction sub-batch (size=%d) failed JSON parse; falling back to heuristic: %s",
                len(batch),
                type(exc).__name__,
            )
            return [], 0, list(batch)
        mid = len(batch) // 2
        logger.warning(
            "LLM extraction batch (size=%d) failed JSON parse (%s); splitting into %d + %d",
            len(batch),
            type(exc).__name__,
            mid,
            len(batch) - mid,
        )
        left_res, left_splits, left_failed = await _call_batch_with_split_retry(
            batch[:mid], call_fn
        )
        right_res, right_splits, right_failed = await _call_batch_with_split_retry(
            batch[mid:], call_fn
        )
        return (
            [*left_res, *right_res],
            1 + left_splits + right_splits,
            [*left_failed, *right_failed],
        )


_extract_batch_resilient = _call_batch_with_split_retry


def verify_verbatim_quote(quote: str, source_text: str) -> bool:
    """Deterministically verify that a quote (ignoring extra whitespace/case) appears in source_text."""
    q = " ".join((quote or "").split()).strip()
    if len(q) < 6:
        return False
    src = " ".join((source_text or "").split())
    if q.lower() in src.lower():
        return True
    # Allow slight punctuation trimming at edges
    trimmed = q.strip("\"'.,;:!?()[] ")
    return len(trimmed) >= 6 and trimmed.lower() in src.lower()


def _coerce_extracted_doc(
    raw: dict[str, Any],
    sig: PainSignal,
    item: ItemDoc,
    *,
    extractor_version: str,
    model: str,
) -> ExtractedPainDoc:
    is_pain = bool(raw.get("is_pain_point", True))
    severity = raw.get("severity", sig.severity)
    try:
        severity_int = max(1, min(5, int(round(float(severity)))))
    except (TypeError, ValueError):
        severity_int = max(1, min(5, int(round(sig.severity))))

    freq = str(raw.get("frequency_signal", "unknown")).strip().lower()
    if freq not in _VALID_FREQ:
        freq = "unknown"

    wtp = str(raw.get("wtp_level", sig.wtp_signal)).strip().lower()
    if wtp not in _VALID_WTP:
        wtp = sig.wtp_signal

    full_source = f"{item.title} {item.text}".strip()
    quote = str(raw.get("evidence_quote") or "").strip()
    if not verify_verbatim_quote(quote, full_source):
        # Fallback to deterministic Tier-0 excerpt so citation is always authentic
        quote = sig.excerpt

    wtp_quote = str(raw.get("wtp_quote") or "").strip()
    if wtp_quote and not verify_verbatim_quote(wtp_quote, full_source):
        wtp_quote = ""

    raw_hints = raw.get("platform_need_hints") or []
    hints = [h for h in raw_hints if isinstance(h, str) and h in _VALID_HINTS]

    tools_raw = raw.get("existing_tools_mentioned") or []
    tools = [str(t).strip()[:80] for t in tools_raw if isinstance(t, str) and t.strip()][:10]

    try:
        conf = max(0.0, min(1.0, float(raw.get("confidence", 0.75))))
    except (TypeError, ValueError):
        conf = 0.75

    return ExtractedPainDoc(
        content_hash=item.content_hash,
        extractor_version=extractor_version,
        model=model,
        item_id=sig.item_id,
        platform=sig.platform,
        market=sig.market,  # type: ignore[arg-type]
        lang=sig.lang,
        is_pain_point=is_pain,
        problem_statement=str(raw.get("problem_statement") or "").strip()[:300],
        problem_statement_original=sig.excerpt[:300],
        job_to_be_done=str(raw.get("job_to_be_done") or "").strip()[:300],
        persona=str(raw.get("persona") or "").strip()[:160],
        severity=severity_int,
        frequency_signal=freq,  # type: ignore[arg-type]
        current_workaround=str(raw.get("current_workaround") or "").strip()[:240],
        existing_tools_mentioned=tools,
        wtp_level=wtp,  # type: ignore[arg-type]
        wtp_quote=wtp_quote[:240],
        evidence_quote=quote[:280],
        platform_need_hints=hints,
        confidence=conf,
    )


def _apply_extracted_to_signal(sig: PainSignal, doc: ExtractedPainDoc) -> PainSignal:
    """Merge verified LLM extraction fields into an existing PainSignal without losing provenance."""
    merged_hints = list(dict.fromkeys([*sig.platform_hints, *doc.platform_need_hints]))
    wtp_rank = {"none": 0, "implicit": 1, "explicit": 2}
    best_wtp = (
        doc.wtp_level
        if wtp_rank.get(doc.wtp_level, 0) >= wtp_rank.get(sig.wtp_signal, 0)
        else sig.wtp_signal
    )
    return PainSignal(
        item_id=sig.item_id,
        platform=sig.platform,
        market=sig.market,
        lang=sig.lang,
        kind=sig.kind,
        parent_id=sig.parent_id,
        url=sig.url,
        title=sig.title,
        excerpt=doc.evidence_quote or sig.excerpt,
        full_text=sig.full_text,
        author_hash=sig.author_hash,
        published_at=sig.published_at,
        rating=sig.rating,
        likes=sig.likes,
        severity=max(float(sig.severity), float(doc.severity)),
        wtp_signal=best_wtp,
        platform_hints=merged_hints,
        matched_lexicon=sig.matched_lexicon,
        content_hash=sig.content_hash,
        problem_statement=doc.problem_statement or sig.problem_statement,
        job_to_be_done=doc.job_to_be_done or sig.job_to_be_done,
        workaround=doc.current_workaround or sig.workaround,
        frequency_signal=doc.frequency_signal,
        embedding=doc.embedding,
    )


async def enrich_signals_with_llm(
    signals: Sequence[PainSignal],
    items: Sequence[ItemDoc],
    settings: Settings,
    db: AsyncIOMotorDatabase | None = None,
    *,
    llm_fn: Callable[..., Any] = chat_json,
    embed_fn: Callable[..., Any] = embed_texts,
) -> tuple[list[PainSignal], LLMExtractionStats]:
    """Run cached, batched LLM extraction over Tier-0 PainSignals with 429 fallback."""
    stats = LLMExtractionStats(mode="heuristic_lexicon", total_candidates=len(signals))
    if not signals:
        return [], stats

    if not settings.llm_enabled or not settings.llm_extract_enabled:
        return list(signals), stats

    items_by_id: dict[str, ItemDoc] = {}
    for it in items:
        key = it.id or f"{it.platform}:{it.platform_item_id}"
        items_by_id[key] = it

    repo = CorpusRepository(db) if db is not None else None
    model = settings.ai_gateway_extract_model
    version = settings.llm_extractor_version

    # 1. Lookup cached extractions by content_hash
    hashes = [s.content_hash for s in signals if s.content_hash]
    cached: dict[str, ExtractedPainDoc] = {}
    if repo is not None and hashes:
        cached = await repo.get_extracted_pains_by_hashes(
            hashes, extractor_version=version, model=model
        )

    uncached: list[PainSignal] = []
    for sig in signals:
        if sig.content_hash in cached:
            stats.cache_hits += 1
        else:
            uncached.append(sig)

    # Cap LLM spend per run, prioritizing higher-severity & store reviews first
    uncached.sort(
        key=lambda s: (
            1 if s.kind == "review" else 0,
            s.severity,
            1 if s.wtp_signal != "none" else 0,
        ),
        reverse=True,
    )
    to_extract = uncached[: max(0, settings.llm_extract_max_items)]

    async def _invoke_sub_batch(
        sub_batch: Sequence[PainSignal],
    ) -> list[tuple[PainSignal, dict[str, Any]]]:
        payload_items = []
        for idx, sig in enumerate(sub_batch):
            it = items_by_id.get(sig.item_id)
            snippet = (
                f"{it.title} — {it.text}"
                if it and it.title
                else (it.text if it else sig.full_text)
            )[:650]
            payload_items.append(
                {
                    "idx": idx,
                    "platform": sig.platform,
                    "market": sig.market,
                    "lang": sig.lang,
                    "rating": sig.rating,
                    "text": snippet,
                }
            )

        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Extract pain points from these items:\n{payload_items}"},
        ]
        resp = await llm_fn(
            settings,
            messages,
            None,
            max_tokens=settings.llm_extract_max_tokens,
        )
        stats.llm_calls += 1

        results = resp.get("results", []) if isinstance(resp, dict) else []
        by_idx: dict[int, dict[str, Any]] = {}
        for entry in results:
            if isinstance(entry, dict) and isinstance(entry.get("idx"), int):
                by_idx[entry["idx"]] = entry

        return [
            (sig, by_idx[idx])
            for idx, sig in enumerate(sub_batch)
            if idx in by_idx
        ]

    newly_extracted: list[ExtractedPainDoc] = []
    batch_size = max(1, settings.llm_extract_batch_size)
    for start in range(0, len(to_extract), batch_size):
        batch = to_extract[start : start + batch_size]
        try:
            pairs, split_count, _failed = await _call_batch_with_split_retry(
                batch, _invoke_sub_batch
            )
            stats.split_retries += split_count
        except LLMRateLimited as exc:
            logger.warning("Gateway 429 during batch LLM extraction: %s", exc)
            stats.rate_limited = True
            break
        except Exception as exc:
            logger.warning("Batch LLM extraction failed (falling back): %s", exc)
            stats.rate_limited = True
            break

        for sig, raw in pairs:
            item = items_by_id.get(sig.item_id) or ItemDoc(
                id=sig.item_id,
                platform=sig.platform,
                platform_item_id=sig.item_id,
                kind=sig.kind,  # type: ignore[arg-type]
                url=sig.url,
                title=sig.title,
                text=sig.full_text,
                lang=sig.lang,
                market=sig.market,  # type: ignore[arg-type]
                content_hash=sig.content_hash or sig.item_id,
            )
            doc = _coerce_extracted_doc(
                raw, sig, item, extractor_version=version, model=model
            )
            newly_extracted.append(doc)
            cached[doc.content_hash] = doc
            stats.llm_extracted += 1

    # 2. Compute embeddings for newly extracted pain statements (gateway or deterministic fallback)
    if newly_extracted:
        texts_to_embed = [
            d.problem_statement or d.evidence_quote or d.problem_statement_original
            for d in newly_extracted
        ]
        try:
            vectors = await embed_fn(texts_to_embed, settings)
        except LLMRateLimited:
            vectors = await embed_fn(texts_to_embed, settings, use_api=False)
        except Exception as exc:
            logger.warning("Embedding call failed, using deterministic fallback: %s", exc)
            vectors = await embed_fn(texts_to_embed, settings, use_api=False)
        for doc, vec in zip(newly_extracted, vectors):
            doc.embedding = vec
            stats.embedded_count += 1

        if repo is not None:
            await repo.upsert_extracted_pains(newly_extracted)

    # 3. Merge extracted results back onto signals
    out: list[PainSignal] = []
    for sig in signals:
        doc = cached.get(sig.content_hash)
        if doc is None:
            out.append(sig)
            continue
        if not doc.is_pain_point and doc.confidence >= 0.7:
            stats.dropped_non_pain += 1
            continue
        out.append(_apply_extracted_to_signal(sig, doc))

    if stats.llm_extracted > 0 and not stats.rate_limited:
        stats.mode = "llm_batch"
    elif stats.llm_extracted > 0 or (stats.cache_hits > 0 and stats.rate_limited):
        stats.mode = "llm_partial"
    elif stats.cache_hits > 0:
        stats.mode = "llm_cached"
    else:
        stats.mode = "heuristic_lexicon"

    return out, stats
