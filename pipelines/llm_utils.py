"""Shared LLM calls through the AI gateway, with run-level budgets.

Any failure to get a response from the gateway (HTTP error, timeout, connection
refused outside the gateway's opening hours) or an exhausted run budget is
raised as LLMRateLimited (429) so the run can be retried later instead of failing.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx
import openai
from agents import Agent, OpenAIChatCompletionsModel, Runner, set_tracing_disabled
from openai import AsyncOpenAI

from app.config.settings import Settings
from persistence.repositories import ResearchRepository

logger = logging.getLogger(__name__)

# Agents SDK tracing exports to OpenAI's servers; we never want that.
set_tracing_disabled(True)


class LLMRateLimited(RuntimeError):
    """An LLM call could not be served now; retry the run later."""

    status_code = 429


def build_gateway_client(
    settings: Settings,
    *,
    http_client: httpx.AsyncClient | None = None,
    max_retries: int = 2,
) -> AsyncOpenAI:
    return AsyncOpenAI(
        base_url=settings.ai_gateway_base_url,
        api_key=settings.ai_gateway_api_key or "missing-key",
        timeout=settings.ai_gateway_timeout_seconds,
        max_retries=max_retries,
        http_client=http_client,
    )


def gateway_model(
    settings: Settings,
    model_name: str | None = None,
    *,
    client: AsyncOpenAI | None = None,
) -> OpenAIChatCompletionsModel:
    return OpenAIChatCompletionsModel(
        model=model_name or settings.ai_gateway_model,
        openai_client=client or build_gateway_client(settings),
    )


async def run_agent(agent: Agent, user_input: str) -> Any:
    try:
        return await Runner.run(agent, user_input)
    except openai.APIError as e:
        raise LLMRateLimited(f"gateway call failed: {type(e).__name__}: {e}") from e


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
            raise LLMRateLimited("LLM call budget exceeded for this run")


async def chat_json(
    settings: Settings,
    messages: list[dict[str, str]],
    budget: RunBudget | None,
    *,
    max_tokens: int | None = None,
    client: AsyncOpenAI | None = None,
) -> dict[str, Any]:
    if not settings.llm_enabled:
        raise ValueError("AI_GATEWAY_API_KEY required for this operation")
    client = client or build_gateway_client(settings)
    mt = max_tokens or settings.openai_max_tokens_extract
    try:
        resp = await client.chat.completions.create(
            model=settings.ai_gateway_extract_model,
            messages=messages,
            max_tokens=mt,
            response_format={"type": "json_object"},
        )
    except openai.APIError as e:
        raise LLMRateLimited(f"gateway call failed: {type(e).__name__}: {e}") from e
    if budget:
        await budget.track_call(estimated_tokens=mt)
    content = resp.choices[0].message.content or "{}"
    return parse_json_object(content)
