"""Pain extraction from raw text (LLM JSON or heuristic fallback)."""

from __future__ import annotations

import re

from app.config.settings import Settings
from pipelines.llm_utils import RunBudget, chat_json


async def extract_pains_from_text(
    text: str,
    settings: Settings,
    budget: RunBudget | None,
) -> list[str]:
    if not text.strip():
        return []
    if settings.openai_api_key:
        data = await chat_json(
            settings,
            [
                {
                    "role": "system",
                    "content": (
                        "Extract distinct user pain points from the text. "
                        'Return JSON: {"pains": ["...", ...]} with 1-5 concise pains.'
                    ),
                },
                {"role": "user", "content": text[:8000]},
            ],
            budget,
            max_tokens=settings.openai_max_tokens_extract,
        )
        pains = data.get("pains", [])
        return [p for p in pains if isinstance(p, str) and p.strip()]

    return _fallback_pains(text)


def _fallback_pains(text: str) -> list[str]:
    parts = re.split(r"[\n.!?]\s+", text)
    out = [p.strip() for p in parts if len(p.strip()) > 35]
    return out[:5] if out else [text[:240]]
