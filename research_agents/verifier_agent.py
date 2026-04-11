"""Lightweight consistency pass on draft report."""

from __future__ import annotations

from agents import Agent, Runner

from app.config.settings import Settings
from pipelines.llm_utils import RunBudget


def build_verifier_agent(settings: Settings) -> Agent:
    return Agent(
        name="Verifier",
        model=settings.openai_model,
        instructions=(
            "Review the report for internal consistency, missing citations for factual claims, "
            "and overstated conclusions. Output a short markdown section "
            "## Verification notes with bullet points only."
        ),
    )


async def run_verifier(
    draft_report: str,
    settings: Settings,
    budget: RunBudget | None,
) -> str:
    if not settings.openai_api_key:
        return "## Verification notes\n\n- Offline mode: manual review recommended."
    agent = build_verifier_agent(settings)
    result = await Runner.run(
        agent,
        f"Draft report:\n\n{draft_report[:16000]}",
    )
    if budget:
        await budget.track_call(estimated_tokens=500)
    return str(result.final_output)
