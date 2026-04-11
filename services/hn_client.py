"""Hacker News search via Algolia public API."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.config.settings import Settings
from core.cache import TTLCache
from core.normalization import content_hash
from persistence.models.documents import RawSourceDoc

logger = logging.getLogger(__name__)

HN_SEARCH = "https://hn.algolia.com/api/v1/search"


async def search_hn(
    query: str,
    run_id: str,
    settings: Settings,
    *,
    hits_per_page: int = 20,
    cache: TTLCache | None = None,
) -> list[RawSourceDoc]:
    cache = cache or TTLCache(ttl_seconds=settings.http_cache_ttl_seconds)
    cache_key = f"hn:{query}:{hits_per_page}"
    cached = cache.get(cache_key)
    if cached:
        payload = json.loads(cached)
    else:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(
                HN_SEARCH,
                params={"query": query, "tags": "story", "hitsPerPage": hits_per_page},
            )
            r.raise_for_status()
            payload = r.json()
            cache.set(cache_key, json.dumps(payload))

    hits: list[dict[str, Any]] = payload.get("hits", [])
    out: list[RawSourceDoc] = []
    for h in hits[: settings.max_sources_per_run]:
        title = h.get("title") or ""
        url = h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}"
        text = h.get("story_text") or title
        author = h.get("author")
        meta = {"points": h.get("points"), "num_comments": h.get("num_comments")}
        ch = content_hash(text, url)
        out.append(
            RawSourceDoc(
                run_id=run_id,
                source="hackernews",
                url=url,
                title=title,
                content=text[:8000],
                author=author,
                content_hash=ch,
                metadata=meta,
            )
        )
    logger.info("HN search '%s' -> %d documents", query, len(out))
    return out
