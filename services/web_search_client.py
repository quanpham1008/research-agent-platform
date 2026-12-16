"""
Web search abstraction. Prefer a real API (Brave, SerpAPI) in production.

Without API keys, returns an empty list; competitor agent must not invent URLs.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import httpx

from app.config.settings import Settings
from core.cache import TTLCache

logger = logging.getLogger(__name__)


async def web_search(
    query: str,
    settings: Settings,
    *,
    max_results: int = 5,
    cache: TTLCache | None = None,
) -> list[dict[str, Any]]:
    """
    Returns [{title, url, snippet}, ...].
    """
    cache = cache or TTLCache(ttl_seconds=settings.http_cache_ttl_seconds)
    brave_key = settings.brave_api_key or os.environ.get("BRAVE_API_KEY")
    if not brave_key:
        logger.info("No BRAVE_API_KEY; web search disabled")
        return []

    cache_key = f"brave:{query}:{max_results}"
    hit = cache.get(cache_key)
    if hit:
        return list(json.loads(hit))

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": query, "count": max_results},
            headers={
                "Accept": "application/json",
                "X-Subscription-Token": brave_key,
            },
        )
        r.raise_for_status()
        data = r.json()
        results = []
        for item in data.get("web", {}).get("results", [])[:max_results]:
            results.append(
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "snippet": item.get("description"),
                }
            )
        cache.set(cache_key, json.dumps(results))
        return results
