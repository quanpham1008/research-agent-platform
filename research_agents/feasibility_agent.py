"""Feasibility narrative via Agents SDK."""

from __future__ import annotations

from agents import Agent, Runner

from app.config.settings import Settings
from pipelines.llm_utils import RunBudget


def build_feasibility_agent(settings: Settings) -> Agent:
    return Agent(
        name="FeasibilityAnalyst",
        model=settings.openai_model,
        instructions=(
            "Assess MVP feasibility in 2 short paragraphs: technical complexity, "
            "data/legal constraints, distribution risk. Be concrete; if uncertain, say so."
        ),
    )


async def run_feasibility(
    opportunity_summary: str,
    settings: Settings,
    budget: RunBudget | None,
) -> str:
    if not settings.openai_api_key:
        return (
            "Feasibility (offline): assume standard web SaaS; validate data sources and "
            "compliance for your jurisdiction before building."
        )
    agent = build_feasibility_agent(settings)
    result = await Runner.run(
        agent,
        f"Opportunity and context:\n{opportunity_summary}\n\nGive feasibility assessment.",
    )
    if budget:
        await budget.track_call(estimated_tokens=600)
    return str(result.final_output)
