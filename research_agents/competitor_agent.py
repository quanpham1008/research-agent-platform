"""Competitor snapshot from GitHub + optional web search (citations required)."""

from __future__ import annotations

import json

from app.config.settings import Settings
from persistence.models.documents import CompetitorDoc, OpportunityDoc
from pipelines.llm_utils import LLMRateLimited, RunBudget, chat_json
from services.github_client import search_github_repos
from services.web_search_client import web_search


async def build_competitors_for_opportunity(
    opp: OpportunityDoc,
    settings: Settings,
    budget: RunBudget | None,
) -> list[CompetitorDoc]:
    if not opp.id:
        return []
    q = opp.title
    gh_items = await search_github_repos(q, settings)
    web_hits = await web_search(f"{q} SaaS pricing", settings)

    competitors: list[CompetitorDoc] = []
    for item in gh_items[:3]:
        url = item.get("html_url")
        name = item.get("full_name") or "repo"
        competitors.append(
            CompetitorDoc(
                run_id=opp.run_id,
                opportunity_id=opp.id,
                name=name,
                url=url,
                positioning=item.get("description"),
                pricing_signal=None,
                features=[],
                weaknesses=[],
                evidence_urls=[url] if url else [],
            )
        )

    for hit in web_hits[:2]:
        u = hit.get("url")
        competitors.append(
            CompetitorDoc(
                run_id=opp.run_id,
                opportunity_id=opp.id,
                name=hit.get("title") or "result",
                url=u,
                positioning=hit.get("snippet"),
                pricing_signal=None,
                features=[],
                weaknesses=[],
                evidence_urls=[u] if u else [],
            )
        )

    if settings.llm_enabled and competitors and budget:
        try:
            payload = {
                "opportunity": opp.title,
                "candidates": [
                    {"name": c.name, "url": c.url, "note": c.positioning}
                    for c in competitors[:8]
                ],
            }
            data = await chat_json(
                settings,
                [
                    {
                        "role": "system",
                        "content": (
                            "Given competitors with URLs, return a JSON object with key "
                            '"analysis" whose value is an array of objects with keys '
                            '"name" (string), "weaknesses" (array of strings), '
                            '"pricing_signal" (string or null). Only use provided URLs.'
                        ),
                    },
                    {"role": "user", "content": json.dumps(payload)},
                ],
                budget,
                max_tokens=700,
            )
            analysis = data.get("analysis", [])
            by_name = {a.get("name"): a for a in analysis if isinstance(a, dict)}
            for c in competitors:
                a = by_name.get(c.name)
                if not a:
                    continue
                ws = a.get("weaknesses")
                if isinstance(ws, list):
                    c.weaknesses = [str(w) for w in ws][:5]
                ps = a.get("pricing_signal")
                if isinstance(ps, str):
                    c.pricing_signal = ps[:200]
        except LLMRateLimited:
            raise
        except Exception:
            pass

    return competitors
