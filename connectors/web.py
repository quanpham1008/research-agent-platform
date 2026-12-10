"""Web search + selective page reading connector."""

from __future__ import annotations

import hashlib

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
)
from connectors.web_providers import WebProviderClient, is_blocked_scrape_domain


class WebConnector(Connector):
    """Collects web search hits and selectively scrapes allowed pages within budget."""

    name = "web"
    markets = frozenset({"vn", "us", "cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="credit", limit=1000, period="month", requires_key=True)
    min_delay_seconds = 0.5

    def __init__(
        self,
        settings: Settings,
        *,
        providers: WebProviderClient | None = None,
    ) -> None:
        self.settings = settings
        self._providers = providers or WebProviderClient(settings)
        self._pages_scraped_by_watch: dict[str, int] = {}

    def is_configured(self, settings: Settings) -> bool:
        return self._providers.has_any_search_key(settings)

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No web quota budget remaining")
            )
        if query.limit <= 0:
            return ConnectorResult(items=[], quota_used=0)

        sr = await self._providers.search(
            query.text,
            max_results=min(query.limit, 10),
            max_budget=budget,
        )
        quota_used = sr.quota_used
        if sr.error is not None:
            return ConnectorResult(quota_used=quota_used, error=sr.error)

        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        pages_used = self._pages_scraped_by_watch.get(query.watch_id, 0)
        max_pages = self.settings.web_max_pages_per_watch

        for hit in sr.hits:
            pid = hashlib.sha256(hit.url.encode("utf-8")).hexdigest()[:24]
            if pid in seen:
                continue

            kind = "search_result"
            text = hit.snippet
            meta = {"search_provider": sr.provider}

            if (
                not is_blocked_scrape_domain(hit.url)
                and pages_used < max_pages
                and quota_used + 1 <= budget
            ):
                scraped = await self._providers.scrape_page(hit.url)
                quota_used += scraped.quota_used
                if scraped.error is None and scraped.markdown:
                    kind = "page"
                    text = scraped.markdown[:8000]
                    meta["scrape_provider"] = scraped.provider
                    pages_used += 1

            items.append(
                ItemDraft(
                    platform="web",
                    platform_item_id=pid,
                    kind=kind,  # type: ignore[arg-type]
                    url=hit.url,
                    title=hit.title,
                    text=text[:8000],
                    lang=query.lang,
                    published_at=hit.published_at,
                    meta=meta,
                )
            )
            if len(items) >= query.limit:
                break

        self._pages_scraped_by_watch[query.watch_id] = pages_used
        return ConnectorResult(items=items, quota_used=quota_used)
