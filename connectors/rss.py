"""RSS/Atom feed connector using httpx + feedparser."""

from __future__ import annotations

from calendar import timegm
from datetime import datetime, timezone
import hashlib

import feedparser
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


def _entry_published(entry: dict) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime.fromtimestamp(timegm(parsed), tz=timezone.utc)


class RssConnector(Connector):
    """Collects entries from RSS/Atom feeds using httpx and feedparser."""

    name = "rss"
    markets = frozenset({"vn", "us", "cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 0.5

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No RSS budget remaining")
            )
        feed_url = str(query.extra.get("feed_url") or query.text)
        client = self._http_client or httpx.AsyncClient(timeout=30.0, follow_redirects=True)
        close_after = self._http_client is None
        try:
            try:
                resp = await client.get(
                    feed_url, headers={"User-Agent": "research-agent-platform/0.1"}
                )
            except httpx.HTTPError as exc:
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("TRANSIENT", True, f"RSS fetch failed: {exc}"),
                )
        finally:
            if close_after:
                await client.aclose()

        if resp.status_code == 429:
            return ConnectorResult(
                quota_used=1, error=ConnectorError("RATE_LIMITED", True, "RSS 429")
            )
        if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BLOCKED", False, f"RSS blocked ({resp.status_code})"),
            )
        if resp.status_code >= 500:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"RSS server error {resp.status_code}"),
            )
        if resp.status_code >= 400:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BAD_QUERY", False, f"RSS HTTP {resp.status_code}"),
            )

        parsed = feedparser.parse(resp.text)
        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        for entry in parsed.entries[: query.limit]:
            link = str(entry.get("link") or feed_url)
            raw_id = str(entry.get("id") or entry.get("guid") or "")
            pid = raw_id or hashlib.sha256(link.encode("utf-8")).hexdigest()[:24]
            if pid in seen:
                break
            pub = _entry_published(entry)
            if query.since and pub and pub <= query.since:
                continue
            if pub and (newest is None or pub > newest):
                newest = pub
            title = str(entry.get("title") or "")
            summary = str(entry.get("summary") or entry.get("description") or title)
            items.append(
                ItemDraft(
                    platform="rss",
                    platform_item_id=pid,
                    kind="post",
                    url=link,
                    title=title,
                    text=summary[:8000],
                    lang=query.lang,
                    author_raw=entry.get("author"),
                    published_at=pub,
                    meta={"feed_url": feed_url},
                )
            )
        return ConnectorResult(items=items, newest_seen=newest, quota_used=1)
