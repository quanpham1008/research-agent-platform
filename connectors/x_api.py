"""Part 4: Official X (Twitter) API v2 recent search connector with monthly USD budget guard."""

from __future__ import annotations

from datetime import datetime, timezone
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

X_RECENT_SEARCH_URL = "https://api.x.com/2/tweets/search/recent"
# ~$0.005 per post read -> 200 posts per $1; default $5/month -> cap 800 posts/month (80% safety)
_ESTIMATED_POSTS_PER_USD = 160


def _parse_x_time(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class XApiConnector(Connector):
    """Official X API v2 recent search (requires X_BEARER_TOKEN; opt-in & budget-capped)."""

    name = "x_api"
    markets = frozenset({"us", "vn", "cn"})
    tos_risk = "low"
    min_delay_seconds = 1.0

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client
        monthly_post_limit = max(10, int(settings.monthly_budget_usd * _ESTIMATED_POSTS_PER_USD))
        self.quota = QuotaSpec(
            unit="post_read",
            limit=monthly_post_limit,
            period="month",
            requires_key=True,
        )

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.x_bearer_token)

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if not self.settings.x_bearer_token:
            return ConnectorResult(
                error=ConnectorError("AUTH", False, "X_BEARER_TOKEN not configured")
            )
        if budget < 10:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "X API post_read budget < 10")
            )

        max_results = max(10, min(100, query.limit, budget))
        lang_filter = query.lang if query.lang in ("en", "vi", "zh") else None
        q_text = f"{query.text} -is:retweet"
        if lang_filter:
            q_text += f" lang:{lang_filter}"

        params: dict[str, Any] = {
            "query": q_text,
            "max_results": max_results,
            "tweet.fields": "created_at,lang,public_metrics,author_id,conversation_id",
        }
        if query.since is not None:
            ts = (
                query.since.astimezone(timezone.utc)
                if query.since.tzinfo
                else query.since.replace(tzinfo=timezone.utc)
            )
            params["start_time"] = ts.strftime("%Y-%m-%dT%H:%M:%SZ")
        if query.page_token:
            params["next_token"] = query.page_token

        headers = {"Authorization": f"Bearer {self.settings.x_bearer_token}"}
        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=20.0)
        try:
            resp = await client.get(X_RECENT_SEARCH_URL, params=params, headers=headers)
        except httpx.HTTPError as exc:
            return ConnectorResult(
                error=ConnectorError("TRANSIENT", True, f"X API network error: {exc}")
            )
        finally:
            if own_client:
                await client.aclose()

        if resp.status_code in (401, 403):
            return ConnectorResult(
                error=ConnectorError("AUTH", False, f"X API auth error ({resp.status_code})")
            )
        if resp.status_code == 429:
            return ConnectorResult(
                error=ConnectorError("RATE_LIMITED", True, "X API rate limited (429)")
            )
        if resp.status_code == 400:
            return ConnectorResult(
                error=ConnectorError("BAD_QUERY", False, f"X API bad query: {resp.text[:200]}")
            )
        if resp.status_code >= 500:
            return ConnectorResult(
                error=ConnectorError("TRANSIENT", True, f"X API server error ({resp.status_code})")
            )
        if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
            return ConnectorResult(
                error=ConnectorError("BLOCKED", False, "X API returned block/challenge page")
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            return ConnectorResult(
                error=ConnectorError("TRANSIENT", True, f"X API invalid JSON: {exc}")
            )

        tweets = payload.get("data") or []
        seen_set = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest: datetime | None = None

        for tw in tweets:
            if not isinstance(tw, dict):
                continue
            tid = str(tw.get("id") or "")
            if not tid or tid in seen_set:
                continue
            created = _parse_x_time(tw.get("created_at"))
            if created and (newest is None or created > newest):
                newest = created
            metrics = tw.get("public_metrics") or {}
            items.append(
                ItemDraft(
                    platform=self.name,
                    platform_item_id=tid,
                    kind="post",
                    url=f"https://x.com/i/web/status/{tid}",
                    text=str(tw.get("text") or ""),
                    parent_id=(
                        str(tw["conversation_id"])
                        if tw.get("conversation_id") and str(tw["conversation_id"]) != tid
                        else None
                    ),
                    lang=tw.get("lang") or query.lang,
                    author_raw=str(tw.get("author_id")) if tw.get("author_id") else None,
                    published_at=created,
                    engagement={
                        "likes": int(metrics.get("like_count", 0)),
                        "replies": int(metrics.get("reply_count", 0)),
                        "reposts": int(metrics.get("retweet_count", 0)),
                        "views": int(metrics.get("impression_count", 0)),
                    },
                )
            )

        meta = payload.get("meta") or {}
        next_token = meta.get("next_token")
        return ConnectorResult(
            items=items,
            next_page_token=str(next_token) if next_token else None,
            newest_seen=newest,
            quota_used=max(1, len(tweets)),
        )
