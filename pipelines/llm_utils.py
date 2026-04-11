"""Shared OpenAI calls with run-level budgets."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from openai import AsyncOpenAI

from app.config.settings import Settings
from persistence.repositories import ResearchRepository

logger = logging.getLogger(__name__)


def parse_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        raise ValueError("No JSON object found in model output")
    return json.loads(m.group(0))


class RunBudget:
    def __init__(
        self,
        settings: Settings,
        repo: ResearchRepository,
        run_id: str,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.run_id = run_id
        self.llm_calls = 0
        self.token_estimate = 0

    async def track_call(self, estimated_tokens: int = 500) -> None:
        self.llm_calls += 1
        self.token_estimate += estimated_tokens
        await self.repo.update_run(
            self.run_id,
            llm_calls_delta=1,
            token_delta=estimated_tokens,
        )
        if self.llm_calls > self.settings.max_llm_calls_per_run:
            raise RuntimeError("LLM call budget exceeded for this run")


async def chat_json(
    settings: Settings,
    messages: list[dict[str, str]],
    budget: RunBudget | None,
    *,
    max_tokens: int | None = None,
) -> dict[str, Any]:
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY required for this operation")
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    mt = max_tokens or settings.openai_max_tokens_extract
    resp = await client.chat.completions.create(
        model=settings.openai_model,
        messages=messages,
        max_tokens=mt,
        response_format={"type": "json_object"},
    )
    if budget:
        await budget.track_call(estimated_tokens=mt)
    content = resp.choices[0].message.content or "{}"
    return parse_json_object(content)
