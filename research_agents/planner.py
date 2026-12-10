"""Planner agent: expands user brief into search plan (JSON)."""

from __future__ import annotations

from typing import Any

from agents import Agent

from app.config.settings import Settings
from pipelines.llm_utils import RunBudget, gateway_model, parse_json_object, run_agent


def build_planner_agent(settings: Settings) -> Agent:
    return Agent(
        name="ResearchPlanner",
        model=gateway_model(settings),
        instructions=(
            "You are a market research planner. Given a user brief, output ONLY a JSON object with keys: "
            "search_queries (array of 3-6 strings for forum/search), "
            "subreddits (optional array of subreddit names without r/), "
            "github_queries (array of 1-3 strings for GitHub repo search), "
            "focus_notes (string). "
            "Do not include markdown fences or commentary outside JSON."
        ),
    )


async def run_planner(
    user_brief: str,
    settings: Settings,
    budget: RunBudget | None,
) -> dict[str, Any]:
    if not settings.llm_enabled:
        return {
            "search_queries": [user_brief[:200]],
            "subreddits": [],
            "github_queries": [user_brief.split()[0] if user_brief else "saas"],
            "focus_notes": "Offline planner (no AI_GATEWAY_API_KEY).",
        }

    agent = build_planner_agent(settings)
    result = await run_agent(
        agent,
        f"User research brief:\n{user_brief}\n\nRespond with JSON only.",
    )
    if budget:
        await budget.track_call(estimated_tokens=800)
    raw = str(result.final_output)
    return parse_json_object(raw)
