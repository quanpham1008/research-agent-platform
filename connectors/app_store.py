"""Apple App Store connector: iTunes Search API + Customer Reviews RSS (up to 10 pages x 50)."""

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

ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
REVIEWS_URL_TEMPLATE = (
    "https://itunes.apple.com/{country}/rss/customerreviews/page={page}/id={app_id}/sortby=mostrecent/json"
)
MAX_REVIEW_PAGES = 10
MAX_SEARCH_REVIEW_PAGES = 1
MAX_SEARCH_REVIEWS_PER_APP = 30
MAX_APPS_PER_QUERY = 5


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def _rss_label(obj: Any) -> str | None:
    """Extract the `label` string from an RSS dict node, or None if malformed."""
    if isinstance(obj, dict):
        val = obj.get("label")
        return str(val) if val is not None else None
    return None


def _rss_link_href(obj: Any) -> str | None:
    """Extract `attributes.href` from an RSS link dict or list of link dicts."""
    candidates = obj if isinstance(obj, list) else [obj]
    for item in candidates:
        if not isinstance(item, dict):
            continue
        attrs = item.get("attributes")
        if isinstance(attrs, dict) and attrs.get("href"):
            return str(attrs["href"])
    return None


def _classify_http_error(resp: httpx.Response, *, source: str) -> ConnectorError | None:
    """Map non-2xx HTTP responses to structured ConnectorError."""
    if resp.status_code == 429:
        return ConnectorError("RATE_LIMITED", True, f"{source} 429")
    if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
        return ConnectorError("BLOCKED", False, f"{source} blocked ({resp.status_code})")
    if resp.status_code >= 500:
        return ConnectorError("TRANSIENT", True, f"{source} {resp.status_code}")
    if resp.status_code >= 400:
        return ConnectorError("BAD_QUERY", False, f"{source} {resp.status_code}")
    return None


def _parse_json_dict(
    resp: httpx.Response, *, source: str
) -> tuple[dict[str, Any] | None, ConnectorError | None]:
    """Parse JSON body safely, returning TRANSIENT ConnectorError on invalid or non-dict payloads."""
    try:
        data = resp.json()
    except ValueError as exc:
        return None, ConnectorError("TRANSIENT", True, f"{source} invalid JSON: {exc}")
    if not isinstance(data, dict):
        return None, ConnectorError("TRANSIENT", True, f"{source} unexpected JSON payload")
    return data, None


class AppStoreConnector(Connector):
    """Collects Apple App Store listings and customer reviews."""

    name = "app_store"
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
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No App Store budget remaining")
            )

        country = str(query.extra.get("seed_country") or query.market).lower()
        seed_app_id = query.extra.get("seed_app_id")
        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        quota_used = 0
        app_ids: list[str] = []

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            if seed_app_id:
                app_ids = [str(seed_app_id)]
            else:
                quota_used += 1
                try:
                    resp = await client.get(
                        ITUNES_SEARCH_URL,
                        params={
                            "term": query.text,
                            "country": country,
                            "entity": "software",
                            "limit": MAX_APPS_PER_QUERY,
                        },
                    )
                except httpx.HTTPError as exc:
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"iTunes search error: {exc}"),
                    )

                err = _classify_http_error(resp, source="iTunes")
                if err is not None:
                    return ConnectorResult(quota_used=quota_used, error=err)

                data, parse_err = _parse_json_dict(resp, source="iTunes")
                if parse_err is not None or data is None:
                    return ConnectorResult(quota_used=quota_used, error=parse_err)

                results = data.get("results")
                if isinstance(results, list):
                    for app in results[:MAX_APPS_PER_QUERY]:
                        if not isinstance(app, dict):
                            continue
                        aid = str(app.get("trackId") or "")
                        if not aid:
                            continue
                        app_ids.append(aid)
                        items.append(
                            ItemDraft(
                                platform="app_store",
                                platform_item_id=aid,
                                kind="app_listing",
                                url=str(
                                    app.get("trackViewUrl")
                                    or f"https://apps.apple.com/{country}/app/id{aid}"
                                ),
                                title=str(app.get("trackName") or ""),
                                text=str(app.get("description") or "")[:8000],
                                lang=query.lang,
                                engagement={
                                    "rating": app.get("averageUserRating"),
                                    "rating_count": app.get("userRatingCount") or 0,
                                },
                                meta={
                                    "developer": app.get("sellerName"),
                                    "price": app.get("price"),
                                    "currency": app.get("currency"),
                                    "updated_at": app.get("currentVersionReleaseDate"),
                                    "country": country,
                                },
                            )
                        )

            pages_limit = MAX_REVIEW_PAGES if seed_app_id else MAX_SEARCH_REVIEW_PAGES
            for app_id in app_ids:
                if len(items) >= query.limit or quota_used >= budget:
                    break
                app_review_count = 0
                for page in range(1, pages_limit + 1):
                    if len(items) >= query.limit or quota_used >= budget:
                        break
                    if not seed_app_id and app_review_count >= MAX_SEARCH_REVIEWS_PER_APP:
                        break
                    url = REVIEWS_URL_TEMPLATE.format(country=country, page=page, app_id=app_id)
                    quota_used += 1
                    try:
                        r = await client.get(url)
                    except httpx.HTTPError as exc:
                        return ConnectorResult(
                            items=items,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=ConnectorError("TRANSIENT", True, f"App Store RSS error: {exc}"),
                        )
                    if r.status_code == 404:
                        break

                    err = _classify_http_error(r, source="App Store RSS")
                    if err is not None:
                        return ConnectorResult(
                            items=items,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=err,
                        )

                    data, parse_err = _parse_json_dict(r, source="App Store RSS")
                    if parse_err is not None or data is None:
                        return ConnectorResult(
                            items=items,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=parse_err,
                        )

                    feed = data.get("feed")
                    entries = feed.get("entry", []) if isinstance(feed, dict) else []
                    if isinstance(entries, dict):
                        entries = [entries]
                    if not isinstance(entries, list) or not entries:
                        break

                    hit_seen = False
                    for entry in entries:
                        if not isinstance(entry, dict):
                            continue
                        rid = _rss_label(entry.get("id")) or ""
                        if not rid:
                            continue
                        if rid in seen:
                            hit_seen = True
                            break
                        pub = _parse_iso(_rss_label(entry.get("updated")))
                        if query.since and pub and pub <= query.since:
                            hit_seen = True
                            break
                        if pub and (newest is None or pub > newest):
                            newest = pub
                        rating_str = _rss_label(entry.get("im:rating"))
                        rating = int(rating_str) if rating_str and rating_str.isdigit() else None
                        author_node = entry.get("author")
                        author = (
                            _rss_label(author_node.get("name"))
                            if isinstance(author_node, dict)
                            else None
                        )
                        link_href = _rss_link_href(entry.get("link"))
                        items.append(
                            ItemDraft(
                                platform="app_store",
                                platform_item_id=rid,
                                kind="review",
                                parent_id=app_id,
                                url=str(
                                    link_href or f"https://apps.apple.com/{country}/app/id{app_id}"
                                ),
                                title=_rss_label(entry.get("title")) or "",
                                text=(_rss_label(entry.get("content")) or "")[:8000],
                                lang=query.lang,
                                author_raw=author,
                                published_at=pub,
                                engagement={"rating": rating},
                                meta={"country": country},
                            )
                        )
                        app_review_count += 1
                        if len(items) >= query.limit:
                            break
                        if not seed_app_id and app_review_count >= MAX_SEARCH_REVIEWS_PER_APP:
                            break
                    if hit_seen:
                        break
        finally:
            if close_after:
                await client.aclose()

        return ConnectorResult(items=items, newest_seen=newest, quota_used=quota_used)
