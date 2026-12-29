"""Part 4: Apify public-data actor connector (opt-in, tos_risk='high', budget-capped)."""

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
)

APIFY_API_BASE = "https://api.apify.com/v2"
# Approximate monthly runs under $5/month free tier (~25 lightweight actor runs)
_ESTIMATED_RUNS_PER_USD = 5


def _parse_iso_dt(raw: Any) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class ApifyConnector(Connector):
    """Runs configured public logged-off Apify actors synchronously and normalizes dataset items."""

    name = "apify"
    markets = frozenset({"vn", "us", "cn"})
    tos_risk = "high"
    min_delay_seconds = 2.0

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client
        run_limit = max(5, int(settings.monthly_budget_usd * _ESTIMATED_RUNS_PER_USD))
        self.quota = QuotaSpec(
            unit="actor_run",
            limit=run_limit,
            period="month",
            requires_key=True,
        )

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.apify_token and settings.apify_actor_list())

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        actors = self.settings.apify_actor_list()
        if not self.settings.apify_token or not actors:
            return ConnectorResult(
                error=ConnectorError(
                    "AUTH", False, "APIFY_TOKEN and APIFY_ACTORS are required"
                )
            )
        if budget < 1:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "Apify monthly run budget exhausted")
            )

        actor_id = str(query.extra.get("actor_id") or actors[0])
        url = f"{APIFY_API_BASE}/acts/{actor_id}/run-sync-get-dataset-items"
        params = {"token": self.settings.apify_token, "limit": min(query.limit, 50)}
        body = {
            "search": query.text,
            "queries": [query.text],
            "maxItems": min(query.limit, 50),
        }

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=60.0)
        try:
            resp = await client.post(url, params=params, json=body)
        except httpx.HTTPError as exc:
            return ConnectorResult(
                error=ConnectorError("TRANSIENT", True, f"Apify network error: {exc}")
            )
        finally:
            if own_client:
                await client.aclose()

        if resp.status_code in (401, 403):
            return ConnectorResult(
                error=ConnectorError("AUTH", False, f"Apify auth error ({resp.status_code})")
            )
        if resp.status_code == 402:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "Apify credit limit reached (402)")
            )
        if resp.status_code == 429:
            return ConnectorResult(
                error=ConnectorError("RATE_LIMITED", True, "Apify rate limited (429)")
            )
        if resp.status_code >= 500:
            return ConnectorResult(
                error=ConnectorError("TRANSIENT", True, f"Apify server error ({resp.status_code})")
            )
        if resp.status_code >= 400:
            return ConnectorResult(
                error=ConnectorError("BAD_QUERY", False, f"Apify error ({resp.status_code})")
            )

        try:
            rows = resp.json()
        except ValueError as exc:
            return ConnectorResult(
                error=ConnectorError("TRANSIENT", True, f"Apify invalid JSON: {exc}")
            )

        if not isinstance(rows, list):
            return ConnectorResult(quota_used=1)

        seen_set = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest: datetime | None = None

        for idx, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            item_url = str(row.get("url") or row.get("postUrl") or row.get("link") or "")
            raw_id = str(row.get("id") or row.get("postId") or item_url or f"{actor_id}:{idx}")
            item_id = f"{actor_id}:{raw_id}"
            if item_id in seen_set or raw_id in seen_set:
                continue
            text = str(
                row.get("text")
                or row.get("body")
                or row.get("content")
                or row.get("description")
                or ""
            ).strip()
            title = str(row.get("title") or "").strip()
            if not text and not title:
                continue
            created = _parse_iso_dt(
                row.get("createdAt") or row.get("publishedAt") or row.get("timestamp")
            )
            if created and (newest is None or created > newest):
                newest = created
            author = row.get("author") or row.get("username") or row.get("authorName")
            items.append(
                ItemDraft(
                    platform=self.name,
                    platform_item_id=item_id,
                    kind="post",
                    url=item_url or f"https://apify.com/{actor_id}/{raw_id}",
                    title=title,
                    text=text,
                    lang=query.lang,
                    author_raw=str(author) if author else None,
                    published_at=created,
                    engagement={
                        "likes": int(row.get("likes") or row.get("upvotes") or 0),
                        "replies": int(row.get("comments") or row.get("numComments") or 0),
                    },
                    meta={"actor_id": actor_id},
                )
            )

        return ConnectorResult(
            items=items,
            newest_seen=newest,
            quota_used=1,
        )
