"""Part 4: Bilibili public video search connector for CN market (no login, opt-in)."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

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

BILIBILI_SEARCH_URL = "https://api.bilibili.com/x/web-interface/search/type"
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return _HTML_TAG_RE.sub("", text or "").strip()


class BilibiliConnector(Connector):
    """Public Bilibili video search connector for Chinese-market pain signals (no login)."""

    name = "bilibili"
    markets = frozenset({"cn"})
    tos_risk = "medium"
    quota = QuotaSpec(unit="request", limit=200, period="day", requires_key=False)
    min_delay_seconds = 1.5

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.enable_bilibili)

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget < 1:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "Bilibili daily request budget exhausted")
            )

        page = 1
        if query.page_token and query.page_token.isdigit():
            page = max(1, int(query.page_token))

        params: dict[str, Any] = {
            "search_type": "video",
            "keyword": query.text,
            "page": page,
            "page_size": min(20, query.limit),
            "order": "pubdate",
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; research-agent-platform/0.1)",
            "Referer": "https://search.bilibili.com/",
        }

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=20.0)
        try:
            resp = await client.get(BILIBILI_SEARCH_URL, params=params, headers=headers)
        except httpx.HTTPError as exc:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"Bilibili network error: {exc}"),
            )
        finally:
            if own_client:
                await client.aclose()

        if resp.status_code in (403, 412):
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BLOCKED", False, f"Bilibili anti-bot block ({resp.status_code})"),
            )
        if resp.status_code == 429:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("RATE_LIMITED", True, "Bilibili rate limited (429)"),
            )
        if resp.status_code >= 500:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"Bilibili server error ({resp.status_code})"),
            )
        if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BLOCKED", False, "Bilibili returned challenge page"),
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"Bilibili invalid JSON: {exc}"),
            )

        if payload.get("code") == -412:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BLOCKED", False, "Bilibili code -412 risk control"),
            )

        rows = (payload.get("data") or {}).get("result") or []
        seen_set = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest: datetime | None = None

        for row in rows:
            if not isinstance(row, dict):
                continue
            bvid = str(row.get("bvid") or row.get("aid") or "")
            if not bvid or bvid in seen_set:
                continue
            pubdate = row.get("pubdate")
            created = (
                datetime.fromtimestamp(float(pubdate), tz=timezone.utc)
                if isinstance(pubdate, (int, float))
                else None
            )
            if created and (newest is None or created > newest):
                newest = created
            title = _strip_html(str(row.get("title") or ""))
            desc = _strip_html(str(row.get("description") or ""))
            items.append(
                ItemDraft(
                    platform=self.name,
                    platform_item_id=bvid,
                    kind="video",
                    url=f"https://www.bilibili.com/video/{bvid}",
                    title=title,
                    text=desc or title,
                    lang="zh",
                    author_raw=str(row.get("mid")) if row.get("mid") else None,
                    published_at=created,
                    engagement={
                        "views": int(row.get("play") or 0),
                        "replies": int(row.get("review") or 0),
                        "likes": int(row.get("favorites") or 0),
                    },
                )
            )

        next_token = str(page + 1) if len(rows) >= 20 else None
        return ConnectorResult(
            items=items,
            next_page_token=next_token,
            newest_seen=newest,
            quota_used=1,
        )
