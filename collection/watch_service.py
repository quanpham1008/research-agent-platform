"""Watch creation helpers, including one-time LLM keyword expansion with 429 fallback."""

from __future__ import annotations

import logging
from typing import Any, Callable

from app.config.settings import Settings
from persistence.models.corpus import Market, WatchKeywords
from pipelines.llm_utils import LLMRateLimited, chat_json

logger = logging.getLogger(__name__)

MAX_KEYWORDS_PER_LANG = 15


def _extract_new_strings(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [item.strip() for item in raw if isinstance(item, str) and item.strip()]


def _merge_list(base: list[str], extra: Any) -> list[str]:
    merged: list[str] = []
    for source in (base, _extract_new_strings(extra)):
        for item in source:
            if isinstance(item, str):
                cleaned = item.strip()
                if cleaned and cleaned not in merged:
                    merged.append(cleaned)
    return merged[:MAX_KEYWORDS_PER_LANG]


async def expand_watch_keywords(
    name: str,
    description: str,
    markets: list[Market],
    base_keywords: WatchKeywords,
    settings: Settings,
    *,
    llm_fn: Callable[..., Any] = chat_json,
) -> tuple[WatchKeywords, bool]:
    """Expand keywords once via AI gateway. On 429/offline, keep originals and return expanded=False."""
    if not settings.llm_enabled:
        return base_keywords, False

    messages = [
        {
            "role": "system",
            "content": (
                "You expand search keywords for social listening pain-point discovery. "
                'Return ONLY JSON: {"vi": [...], "en": [...], "zh": [...]} with 3-8 short '
                "search phrases per requested language (vn->vi, us->en, cn->zh)."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Watch: {name}\nDescription: {description}\nMarkets: {markets}\n"
                f"Seed keywords: {base_keywords.model_dump()}"
            ),
        },
    ]
    try:
        data = await llm_fn(settings, messages, None, max_tokens=512)
    except LLMRateLimited as exc:
        logger.warning("Gateway 429 during watch keyword expansion: %s", exc)
        return base_keywords, False
    except Exception as exc:
        logger.warning("Watch keyword expansion failed: %s", exc)
        return base_keywords, False

    if not isinstance(data, dict):
        return base_keywords, False

    expanded_ok = any(
        bool(_extract_new_strings(data.get(lang))) for lang in ("vi", "en", "zh")
    )
    expanded = WatchKeywords(
        vi=_merge_list(base_keywords.vi, data.get("vi")),
        en=_merge_list(base_keywords.en, data.get("en")),
        zh=_merge_list(base_keywords.zh, data.get("zh")),
    )
    return expanded, expanded_ok
