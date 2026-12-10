"""Optional LLM polish for cluster titles (MVP uses clustering stubs)."""

from __future__ import annotations

from app.config.settings import Settings
from persistence.models.documents import InsightDoc
from pipelines.llm_utils import LLMRateLimited, RunBudget, chat_json


async def refine_insight_title(
    insight: InsightDoc,
    settings: Settings,
    budget: RunBudget | None,
) -> InsightDoc:
    if not settings.llm_enabled:
        return insight
    try:
        data = await chat_json(
            settings,
            [
                {
                    "role": "system",
                    "content": "Return JSON {\"title\": string, \"summary\": string} — short product-friendly phrasing.",
                },
                {
                    "role": "user",
                    "content": f"Cluster title draft:\n{insight.title}\n\nSummary draft:\n{insight.summary}",
                },
            ],
            budget,
            max_tokens=512,
        )
        t = data.get("title")
        s = data.get("summary")
        if isinstance(t, str) and t.strip():
            insight.title = t.strip()[:200]
        if isinstance(s, str) and s.strip():
            insight.summary = s.strip()
    except LLMRateLimited:
        raise
    except Exception:
        pass
    return insight
