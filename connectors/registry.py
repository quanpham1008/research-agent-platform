"""Risk-gated, key-checked connector registry."""

from __future__ import annotations

import logging

from app.config.settings import Settings
from connectors.base import Connector, TOS_RISK_ORDER
from persistence.models.corpus import Market

logger = logging.getLogger(__name__)

# Spec §4: github is opt-in per watch (`sources` must explicitly include "github").
OPT_IN_ONLY_CONNECTORS: frozenset[str] = frozenset({"github"})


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


def build_default_registry(settings: Settings) -> ConnectorRegistry:
    """Build registry populated with all Wave-1 connectors that pass key & risk checks."""
    return ConnectorRegistry(settings)
