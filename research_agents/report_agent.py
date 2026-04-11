"""Final markdown report via Agents SDK."""

from __future__ import annotations

from agents import Agent, Runner

from app.config.settings import Settings
from pipelines.llm_utils import RunBudget


def build_report_agent(settings: Settings) -> Agent:
    return Agent(
        name="ResearchReportWriter",
        model=settings.openai_model,
        instructions=(
            "Write a professional markdown research report with sections: "
            "## Executive Summary, ## Top Pain Themes, ## Opportunities (with scores), "
            "## Competitive landscape, ## Feasibility & MVP suggestion, ## Risks & next steps. "
            "Cite evidence URLs where provided; never invent competitor URLs."
        ),
    )


async def run_report_writer(
    context_blob: str,
    settings: Settings,
    budget: RunBudget | None,
) -> str:
    if not settings.openai_api_key:
        return (
            "# Research report (offline)\n\n"
            + context_blob[:12000]
            + "\n\n_Enable OPENAI_API_KEY for LLM-formatted report._"
        )
    agent = build_report_agent(settings)
    result = await Runner.run(
        agent,
        f"Compile the following structured research into the final report:\n\n{context_blob[:24000]}",
    )
    if budget:
        await budget.track_call(estimated_tokens=settings.openai_max_tokens_report)
    return str(result.final_output)
