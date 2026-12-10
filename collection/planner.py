"""Deterministic watch -> connector query planner."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, cast

from app.config.settings import Settings
from connectors.base import Query
from connectors.registry import ConnectorRegistry
from persistence.models.corpus import Market, WatchDoc

MARKET_LANG: dict[Market, str] = {
    "vn": "vi",
    "us": "en",
    "cn": "zh",
}

MARKET_SITE_DOMAINS: dict[Market, tuple[str, ...]] = {
    "vn": ("voz.vn", "tinhte.vn"),
    "us": (),
    "cn": ("zhihu.com",),
}

_VALID_MARKETS: frozenset[str] = frozenset(MARKET_LANG)


@dataclass(frozen=True)
class PlannedQuery:
    """Single connector query paired with its deterministic cursor key."""

    connector: str
    query_key: str
    query: Query


def make_query_key(connector: str, market: Market, lang: str, text: str) -> str:
    """Return a stable 32-char SHA-256 hex digest identifying a query."""
    payload = json.dumps([connector, market, lang, text], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def _keywords_for_lang(watch: WatchDoc, lang: str) -> list[str]:
    raw = getattr(watch.keywords, lang, []) or []
    return list(dict.fromkeys(k.strip() for k in raw if k and k.strip()))


def plan_queries_for_watch(
    watch: WatchDoc,
    registry: ConnectorRegistry,
    settings: Settings,
) -> list[PlannedQuery]:
    """Build deterministic, deduplicated connector queries for a watch."""
    watch_id = watch.id or watch.slug
    sources = watch.sources or registry.default_sources_for_markets(watch.markets)
    limit = settings.max_items_per_connector_run
    planned: list[PlannedQuery] = []
    seen_keys: set[tuple[str, str]] = set()

    def _add(
        connector_name: str,
        market: Market,
        lang: str,
        text: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        qk = make_query_key(connector_name, market, lang, text)
        if (connector_name, qk) in seen_keys:
            return
        seen_keys.add((connector_name, qk))
        planned.append(
            PlannedQuery(
                connector=connector_name,
                query_key=qk,
                query=Query(
                    watch_id=watch_id,
                    text=text,
                    lang=lang,
                    market=market,
                    limit=limit,
                    extra=extra or {},
                ),
            )
        )

    for source_name in sources:
        conn = registry.get(source_name)
        if conn is None:
            continue

        if source_name == "rss":
            raw_feeds = watch.rss_feeds or settings.rss_feed_list()
            feeds = list(dict.fromkeys([u.strip() for u in raw_feeds if u and u.strip()]))
            default_market: Market = watch.markets[0] if watch.markets else "us"
            default_lang = MARKET_LANG[default_market]
            for feed_url in feeds:
                _add("rss", default_market, default_lang, feed_url, extra={"feed_url": feed_url})
            continue

        for market in watch.markets:
            if market not in conn.markets:
                continue
            lang = MARKET_LANG[market]
            for kw in _keywords_for_lang(watch, lang):
                _add(source_name, market, lang, kw)
                if source_name == "web":
                    for domain in MARKET_SITE_DOMAINS.get(market, ()):
                        _add(source_name, market, lang, f"site:{domain} {kw}")

        if source_name in ("app_store", "google_play"):
            for seed in watch.seed_apps:
                if seed.store != source_name:
                    continue
                country = seed.country.lower()
                seed_market: Market = cast(Market, country) if country in _VALID_MARKETS else "us"
                if seed_market not in conn.markets:
                    continue
                _add(
                    source_name,
                    seed_market,
                    MARKET_LANG[seed_market],
                    f"seed:{seed.app_id}:{country}",
                    extra={"seed_app_id": seed.app_id, "seed_country": country},
                )

    return planned
