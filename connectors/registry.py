"""Risk-gated, key-checked connector registry."""

from __future__ import annotations

import logging

from app.config.settings import Settings
from connectors.base import Connector, TOS_RISK_ORDER
from persistence.models.corpus import Market

logger = logging.getLogger(__name__)

# Spec §4 + Part 4: opt-in connectors must be explicitly included in `watch.sources`.
OPT_IN_ONLY_CONNECTORS: frozenset[str] = frozenset(
    {"github", "x_api", "apify", "reddit"}
)


class ConnectorRegistry:
    """Registry that gates connector availability by ToS risk and configuration."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._connectors: dict[str, Connector] = {}

    def register(self, connector: Connector) -> bool:
        max_rank = TOS_RISK_ORDER[self.settings.max_tos_risk]
        conn_rank = TOS_RISK_ORDER[connector.tos_risk]
        if conn_rank > max_rank:
            logger.info(
                "Skipping connector %s: tos_risk=%s exceeds MAX_TOS_RISK=%s",
                connector.name,
                connector.tos_risk,
                self.settings.max_tos_risk,
            )
            return False
        if not connector.is_configured(self.settings):
            logger.info("Skipping connector %s: required key missing", connector.name)
            return False
        self._connectors[connector.name] = connector
        return True

    def get(self, name: str) -> Connector | None:
        return self._connectors.get(name)

    def list_names(self) -> list[str]:
        return list(self._connectors.keys())

    def all(self) -> list[Connector]:
        return list(self._connectors.values())

    def default_sources_for_markets(self, markets: list[Market]) -> list[str]:
        market_set = set(markets)
        return [
            name
            for name, conn in self._connectors.items()
            if name not in OPT_IN_ONLY_CONNECTORS and bool(conn.markets & market_set)
        ]


def build_default_registry(
    settings: Settings,
    *,
    quota_ledger: object | None = None,
    active_watch_count: int = 1,
) -> ConnectorRegistry:
    """Build registry populated with all Wave-1 & Part-4 connectors that pass key & risk checks."""
    from connectors.apify import ApifyConnector
    from connectors.app_store import AppStoreConnector
    from connectors.bilibili import BilibiliConnector
    from connectors.github import GitHubIssuesConnector
    from connectors.google_play import GooglePlayConnector
    from connectors.hackernews import HackerNewsConnector
    from connectors.reddit import RedditOAuthConnector
    from connectors.rss import RssConnector
    from connectors.v2ex import V2exConnector
    from connectors.web import WebConnector
    from connectors.web_providers import WebProviderClient
    from connectors.x_api import XApiConnector
    from connectors.youtube import YouTubeConnector

    reg = ConnectorRegistry(settings)
    providers = WebProviderClient(settings)
    web_conn = WebConnector(settings, providers=providers)

    async def _charge_web_quota(units: int) -> None:
        if quota_ledger is not None:
            await quota_ledger.record("web", web_conn.quota, units=units, calls=1)  # type: ignore[attr-defined]

    async def _mark_web_exhausted() -> None:
        if quota_ledger is not None:
            await quota_ledger.mark_exhausted("web", web_conn.quota)  # type: ignore[attr-defined]

    async def _get_web_budget() -> int:
        if quota_ledger is None:
            return settings.max_items_per_connector_run
        return await quota_ledger.budget_for(  # type: ignore[attr-defined]
            "web", web_conn.quota, active_watch_count=active_watch_count
        )

    v2ex_conn = V2exConnector(
        settings,
        providers=providers,
        on_web_quota=_charge_web_quota if quota_ledger is not None else None,
        on_web_exhausted=_mark_web_exhausted if quota_ledger is not None else None,
        get_web_budget=_get_web_budget if quota_ledger is not None else None,
    )

    for conn in (
        AppStoreConnector(settings),
        GooglePlayConnector(settings),
        YouTubeConnector(settings),
        web_conn,
        v2ex_conn,
        HackerNewsConnector(settings),
        GitHubIssuesConnector(settings),
        RssConnector(settings),
        # Part 4 expansion connectors (risk-gated & key/flag-checked)
        XApiConnector(settings),
        ApifyConnector(settings),
        RedditOAuthConnector(settings),
        BilibiliConnector(settings),
    ):
        reg.register(conn)
    return reg
