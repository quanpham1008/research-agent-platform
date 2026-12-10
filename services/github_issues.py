"""GitHub Issues search API (public)."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.config.settings import Settings
from core.cache import TTLCache

logger = logging.getLogger(__name__)

GITHUB_ISSUES_SEARCH = "https://api.github.com/search/issues"


def build_issue_query(query: str) -> str:
    """GitHub issue search rejects queries without an is:issue / is:pull-request qualifier."""
    if "is:issue" in query or "is:pull-request" in query or "is:pr" in query:
        return query
    return f"{query} is:issue"


async def search_github_issues(
    query: str,
    settings: Settings,
    *,
    per_page: int = 5,
    cache: TTLCache | None = None,
) -> list[dict[str, Any]]:
    """Return issue items (title, html_url, body snippet) for pain-mining signals."""
    cache = cache or TTLCache(ttl_seconds=settings.http_cache_ttl_seconds)
    key = f"ghi:{query}:{per_page}"
    hit = cache.get(key)
    if hit:
        return list(json.loads(hit))

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": settings.reddit_user_agent,
    }
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(
            GITHUB_ISSUES_SEARCH,
            params={"q": build_issue_query(query), "per_page": per_page},
            headers=headers,
        )
        if r.status_code == 403:
            logger.warning("GitHub issues search rate limited or forbidden")
            return []
        r.raise_for_status()
        data = r.json()
        items = data.get("items", [])
        cache.set(key, json.dumps(items))
        logger.info("GitHub issues search '%s' -> %d items", query, len(items))
        return items
