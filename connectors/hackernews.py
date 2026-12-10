"""Hacker News connector using Algolia search_by_date for both stories and comments."""

from __future__ import annotations

from datetime import datetime, timezone
import html
import re

import httpx

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
    detect_block_page,
)

HN_SEARCH_BY_DATE = "https://hn.algolia.com/api/v1/search_by_date"
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    return _HTML_TAG_RE.sub(" ", html.unescape(raw)).strip()


class HackerNewsConnector(Connector):
    """Collects Hacker News stories and comments via the Algolia HN API."""

    name = "hackernews"
    markets = frozenset({"us"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 0.25

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No budget remaining")
            )
        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest: datetime | None = query.since
        quota_used = 0
        per_tag = max(1, min(query.limit // 2 or 20, 50))

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            for tag, kind in (("comment", "comment"), ("story", "post")):
                if quota_used >= budget or len(items) >= query.limit:
                    break
                params: dict[str, str | int] = {
                    "query": query.text,
                    "tags": tag,
                    "hitsPerPage": per_tag,
                }
                if query.since is not None:
                    params["numericFilters"] = f"created_at_i>{int(query.since.timestamp())}"

                quota_used += 1
                try:
                    resp = await client.get(HN_SEARCH_BY_DATE, params=params)
                except httpx.HTTPError as exc:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"HN HTTP error: {exc}"),
                    )

                if resp.status_code == 429:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("RATE_LIMITED", True, "HN Algolia 429"),
                    )
                if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, f"HN blocked ({resp.status_code})"),
                    )
                if resp.status_code >= 500:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"HN server error {resp.status_code}"),
                    )
                if resp.status_code >= 400:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("BAD_QUERY", False, f"HN HTTP {resp.status_code}"),
                    )

                try:
                    data = resp.json()
                except ValueError as exc:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"HN invalid JSON: {exc}"),
                    )
                if not isinstance(data, dict):
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, "HN unexpected JSON payload"),
                    )
                for hit in data.get("hits", []):
                    oid = str(hit.get("objectID") or "")
                    if not oid:
                        continue
                    if oid in seen:
                        break
                    ts_i = hit.get("created_at_i")
                    pub = (
                        datetime.fromtimestamp(int(ts_i), tz=timezone.utc)
                        if ts_i is not None
                        else None
                    )
                    if pub and (newest is None or pub > newest):
                        newest = pub

                    if tag == "comment":
                        title = str(hit.get("story_title") or "")
                        text = _strip_html(hit.get("comment_text"))
                        parent_id = str(hit["story_id"]) if hit.get("story_id") else None
                    else:
                        title = str(hit.get("title") or "")
                        text = _strip_html(hit.get("story_text")) or title
                        parent_id = None

                    url = (
                        hit.get("url")
                        or f"https://news.ycombinator.com/item?id={oid}"
                    )
                    items.append(
                        ItemDraft(
                            platform="hackernews",
                            platform_item_id=oid,
                            kind=kind,
                            parent_id=parent_id,
                            url=str(url),
                            title=title,
                            text=text[:8000],
                            lang="en",
                            author_raw=hit.get("author"),
                            published_at=pub,
                            engagement={
                                "likes": hit.get("points") or 0,
                                "replies": hit.get("num_comments") or 0,
                            },
                        )
                    )
                    if len(items) >= query.limit:
                        break
        finally:
            if close_after:
                await client.aclose()

        return ConnectorResult(items=items, newest_seen=newest, quota_used=quota_used)
