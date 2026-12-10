"""Google Play connector wrapping google-play-scraper (no login, polite rate)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Callable

from google_play_scraper import Sort, reviews as gp_reviews, search as gp_search

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
)

MAX_APPS_PER_QUERY = 5
REVIEWS_PER_APP = 50


def _as_utc(dt: Any) -> datetime | None:
    if not isinstance(dt, datetime):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_BLOCK_MARKERS = ("403", "captcha", "blocked", "unusual traffic")


def _classify_scraper_error(exc: Exception, *, source: str) -> ConnectorError:
    msg = str(exc)
    lower = msg.lower()
    if "429" in msg:
        return ConnectorError("RATE_LIMITED", True, f"{source}: {exc}")
    if any(marker in lower for marker in _BLOCK_MARKERS):
        return ConnectorError("BLOCKED", False, f"{source}: {exc}")
    return ConnectorError("TRANSIENT", True, f"{source}: {exc}")


class GooglePlayConnector(Connector):
    """Collects Google Play app listings and recent reviews."""

    name = "google_play"
    markets = frozenset({"vn", "us"})
    tos_risk = "medium"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 1.0

    def __init__(
        self,
        settings: Settings,
        *,
        search_fn: Callable[..., list[dict[str, Any]]] | None = None,
        reviews_fn: Callable[..., tuple[list[dict[str, Any]], Any]] | None = None,
    ) -> None:
        self.settings = settings
        self._search_fn = search_fn or gp_search
        self._reviews_fn = reviews_fn or gp_reviews

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No Google Play budget remaining")
            )

        country = str(query.extra.get("seed_country") or query.market).lower()
        lang = query.lang.lower()
        seed_app_id = query.extra.get("seed_app_id")
        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        quota_used = 0
        app_ids: list[str] = []

        if seed_app_id:
            app_ids = [str(seed_app_id)]
        else:
            quota_used += 1
            try:
                apps = await asyncio.to_thread(
                    self._search_fn,
                    query.text,
                    lang=lang,
                    country=country,
                    n_hits=MAX_APPS_PER_QUERY,
                )
            except Exception as exc:
                return ConnectorResult(
                    quota_used=quota_used,
                    error=_classify_scraper_error(exc, source="Google Play search error"),
                )

            for app in (apps or [])[:MAX_APPS_PER_QUERY]:
                aid = str(app.get("appId") or "")
                if not aid:
                    continue
                app_ids.append(aid)
                items.append(
                    ItemDraft(
                        platform="google_play",
                        platform_item_id=aid,
                        kind="app_listing",
                        url=f"https://play.google.com/store/apps/details?id={aid}",
                        title=str(app.get("title") or ""),
                        text=str(app.get("description") or "")[:8000],
                        lang=lang,
                        engagement={"rating": app.get("score")},
                        meta={
                            "developer": app.get("developer"),
                            "installs": app.get("installs"),
                            "free": app.get("free"),
                            "price": app.get("price"),
                            "country": country,
                        },
                    )
                )

        for app_id in app_ids:
            if len(items) >= query.limit or quota_used >= budget:
                break
            quota_used += 1
            try:
                revs, _ = await asyncio.to_thread(
                    self._reviews_fn,
                    app_id,
                    lang=lang,
                    country=country,
                    sort=Sort.NEWEST,
                    count=min(REVIEWS_PER_APP, max(1, query.limit - len(items))),
                )
            except Exception as exc:
                return ConnectorResult(
                    items=items,
                    newest_seen=newest,
                    quota_used=quota_used,
                    error=_classify_scraper_error(exc, source="Google Play reviews error"),
                )

            for rev in revs or []:
                rid = str(rev.get("reviewId") or "")
                if not rid:
                    continue
                if rid in seen:
                    break
                pub = _as_utc(rev.get("at"))
                if query.since and pub and pub <= query.since:
                    break
                if pub and (newest is None or pub > newest):
                    newest = pub
                items.append(
                    ItemDraft(
                        platform="google_play",
                        platform_item_id=rid,
                        kind="review",
                        parent_id=app_id,
                        url=f"https://play.google.com/store/apps/details?id={app_id}",
                        title="",
                        text=str(rev.get("content") or "")[:8000],
                        lang=lang,
                        author_raw=rev.get("userName"),
                        published_at=pub,
                        engagement={
                            "rating": rev.get("score"),
                            "likes": rev.get("thumbsUpCount") or 0,
                        },
                        meta={"country": country},
                    )
                )
                if len(items) >= query.limit:
                    break

        return ConnectorResult(items=items, newest_seen=newest, quota_used=quota_used)
