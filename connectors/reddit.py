"""Part 4: Official Reddit OAuth2 connector (cached token, opt-in tos_risk='high')."""

from __future__ import annotations

from datetime import datetime, timezone
import time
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

REDDIT_TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
REDDIT_SEARCH_URL = "https://oauth.reddit.com/search"


class RedditOAuthConnector(Connector):
    """Official Reddit OAuth2 search connector with token caching & comment support."""

    name = "reddit"
    markets = frozenset({"us", "vn"})
    tos_risk = "high"
    quota = QuotaSpec(unit="request", limit=500, period="day", requires_key=True)
    min_delay_seconds = 1.2

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.reddit_client_id and settings.reddit_client_secret)

    async def _ensure_token(self, client: httpx.AsyncClient) -> tuple[str | None, ConnectorError | None]:
        now = time.monotonic()
        if self._access_token and now < self._token_expires_at - 30:
            return self._access_token, None
        try:
            resp = await client.post(
                REDDIT_TOKEN_URL,
                auth=(
                    self.settings.reddit_client_id or "",
                    self.settings.reddit_client_secret or "",
                ),
                data={"grant_type": "client_credentials"},
                headers={"User-Agent": self.settings.reddit_user_agent},
            )
        except httpx.HTTPError as exc:
            return None, ConnectorError("TRANSIENT", True, f"Reddit OAuth network error: {exc}")

        if resp.status_code in (401, 403):
            return None, ConnectorError("AUTH", False, f"Reddit OAuth failed ({resp.status_code})")
        if resp.status_code == 429:
            return None, ConnectorError("RATE_LIMITED", True, "Reddit OAuth rate limited (429)")
        if resp.status_code >= 500:
            return None, ConnectorError("TRANSIENT", True, f"Reddit OAuth server error ({resp.status_code})")

        try:
            data = resp.json()
        except ValueError as exc:
            return None, ConnectorError("TRANSIENT", True, f"Reddit OAuth invalid JSON: {exc}")

        token = data.get("access_token")
        if not token:
            return None, ConnectorError("AUTH", False, "Reddit OAuth response missing access_token")
        self._access_token = str(token)
        self._token_expires_at = now + float(data.get("expires_in", 3600))
        return self._access_token, None

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if not self.is_configured(self.settings):
            return ConnectorResult(
                error=ConnectorError("AUTH", False, "Reddit OAuth credentials not configured")
            )
        if budget < 1:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "Reddit daily request budget exhausted")
            )

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=20.0)
        try:
            token, auth_err = await self._ensure_token(client)
            if auth_err is not None or not token:
                return ConnectorResult(error=auth_err)

            headers = {
                "Authorization": f"Bearer {token}",
                "User-Agent": self.settings.reddit_user_agent,
            }
            params: dict[str, Any] = {
                "q": query.text,
                "sort": "new",
                "t": "month",
                "limit": min(50, query.limit),
                "raw_json": 1,
            }
            if query.page_token:
                params["after"] = query.page_token

            try:
                resp = await client.get(REDDIT_SEARCH_URL, params=params, headers=headers)
            except httpx.HTTPError as exc:
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("TRANSIENT", True, f"Reddit search error: {exc}"),
                )

            if resp.status_code in (401, 403):
                self._access_token = None
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("AUTH", False, f"Reddit API auth error ({resp.status_code})"),
                )
            if resp.status_code == 429:
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("RATE_LIMITED", True, "Reddit API rate limited (429)"),
                )
            if resp.status_code >= 500:
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("TRANSIENT", True, f"Reddit server error ({resp.status_code})"),
                )
            if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("BLOCKED", False, "Reddit returned block page"),
                )

            try:
                payload = resp.json()
            except ValueError as exc:
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("TRANSIENT", True, f"Reddit invalid JSON: {exc}"),
                )

            data = payload.get("data") or {}
            children = data.get("children") or []
            seen_set = set(query.last_seen_ids)
            items: list[ItemDraft] = []
            newest: datetime | None = None

            for child in children:
                post = (child or {}).get("data") or {}
                pid = str(post.get("id") or "")
                if not pid or pid in seen_set:
                    continue
                created_utc = post.get("created_utc")
                created = (
                    datetime.fromtimestamp(float(created_utc), tz=timezone.utc)
                    if isinstance(created_utc, (int, float))
                    else None
                )
                if created and (newest is None or created > newest):
                    newest = created
                permalink = str(post.get("permalink") or "")
                url = f"https://www.reddit.com{permalink}" if permalink else str(post.get("url") or "")
                title = str(post.get("title") or "")
                selftext = str(post.get("selftext") or "")
                items.append(
                    ItemDraft(
                        platform=self.name,
                        platform_item_id=pid,
                        kind="post",
                        url=url,
                        title=title,
                        text=selftext or title,
                        lang=query.lang,
                        author_raw=str(post.get("author")) if post.get("author") else None,
                        published_at=created,
                        engagement={
                            "likes": int(post.get("score") or 0),
                            "replies": int(post.get("num_comments") or 0),
                        },
                        meta={"subreddit": post.get("subreddit")},
                    )
                )

            next_after = data.get("after")
            return ConnectorResult(
                items=items,
                next_page_token=str(next_after) if next_after else None,
                newest_seen=newest,
                quota_used=1,
            )
        finally:
            if own_client:
                await client.aclose()
