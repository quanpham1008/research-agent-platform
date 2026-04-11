"""GitHub REST search for related repos (optional token for rate limits)."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.config.settings import Settings
from core.cache import TTLCache

logger = logging.getLogger(__name__)

GITHUB_SEARCH = "https://api.github.com/search/repositories"


async def search_github_repos(
    query: str,
    settings: Settings,
    *,
    per_page: int = 5,
    cache: TTLCache | None = None,
) -> list[dict[str, Any]]:
    cache = cache or TTLCache(ttl_seconds=settings.http_cache_ttl_seconds)
    key = f"gh:{query}:{per_page}"
    cached = cache.get(key)
    if cached:
        return list(json.loads(cached))

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": settings.reddit_user_agent,
    }
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(
            GITHUB_SEARCH,
            params={"q": query, "per_page": per_page},
            headers=headers,
        )
        if r.status_code == 403:
            logger.warning("GitHub search rate limited or forbidden")
            return []
        r.raise_for_status()
        data = r.json()
        items = data.get("items", [])
        cache.set(key, json.dumps(items))
        logger.info("GitHub search '%s' -> %d repos", query, len(items))
        return items
