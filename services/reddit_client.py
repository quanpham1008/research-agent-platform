"""Reddit OAuth + subreddit search (requires REDDIT_CLIENT_ID/SECRET)."""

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

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
OAUTH_BASE = "https://oauth.reddit.com"


async def _get_token(settings: Settings) -> str | None:
    if not settings.reddit_client_id or not settings.reddit_client_secret:
        logger.warning("Reddit credentials missing; skipping Reddit ingestion")
        return None
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            TOKEN_URL,
            data={"grant_type": "client_credentials"},
            auth=(settings.reddit_client_id, settings.reddit_client_secret),
            headers={"User-Agent": settings.reddit_user_agent},
        )
        r.raise_for_status()
        data = r.json()
        return data.get("access_token")


async def search_reddit(
    query: str,
    run_id: str,
    settings: Settings,
    *,
    subreddit: str | None = None,
    limit: int = 25,
    cache: TTLCache | None = None,
) -> list[RawSourceDoc]:
    cache = cache or TTLCache(ttl_seconds=settings.http_cache_ttl_seconds)
    token = await _get_token(settings)
    if not token:
        return []

    path = f"/r/{subreddit}/search" if subreddit else "/search"
    params: dict[str, str | int] = {
        "q": query,
        "limit": min(limit, settings.max_sources_per_run),
        "sort": "relevance",
        "restrict_sr": "true" if subreddit else "false",
    }
    cache_key = f"reddit:{path}:{params}"
    ck = cache.get(cache_key)
    if ck:
        payload = json.loads(ck)
    else:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(
                f"{OAUTH_BASE}{path}",
                params=params,
                headers={
                    "Authorization": f"bearer {token}",
                    "User-Agent": settings.reddit_user_agent,
                },
            )
            r.raise_for_status()
            payload = r.json()
            cache.set(cache_key, json.dumps(payload))

    children: list[dict[str, Any]] = payload.get("data", {}).get("children", [])
    out: list[RawSourceDoc] = []
    for c in children:
        d = c.get("data", {})
        title = d.get("title", "")
        selftext = d.get("selftext", "") or ""
        text = f"{title}\n\n{selftext}".strip()
        if not text:
            continue
        url = f"https://reddit.com{d.get('permalink', '')}"
        ch = content_hash(text, url)
        out.append(
            RawSourceDoc(
                run_id=run_id,
                source="reddit",
                url=url,
                title=title,
                content=text[:8000],
                author=d.get("author"),
                content_hash=ch,
                metadata={
                    "score": d.get("score"),
                    "num_comments": d.get("num_comments"),
                },
            )
        )
    logger.info("Reddit search '%s' -> %d documents", query, len(out))
    return out
