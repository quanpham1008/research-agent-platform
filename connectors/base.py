"""Base interfaces and result contracts for all collection connectors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
import re
from typing import Any, Literal

from app.config.settings import Settings
from persistence.models.corpus import ItemKind, Market

TosRisk = Literal["low", "medium", "high"]
TOS_RISK_ORDER: dict[TosRisk, int] = {"low": 0, "medium": 1, "high": 2}

ErrorKind = Literal[
    "RATE_LIMITED",
    "QUOTA_EXHAUSTED",
    "AUTH",
    "BLOCKED",
    "TRANSIENT",
    "BAD_QUERY",
]
QuotaPeriod = Literal["day", "month"] | None


@dataclass(frozen=True)
class QuotaSpec:
    """Quota metadata for a connector."""

    unit: str
    limit: int | None
    period: QuotaPeriod
    requires_key: bool = False


@dataclass
class Query:
    """Normalized query parameters passed to a connector."""

    watch_id: str
    text: str
    lang: str
    market: Market
    since: datetime | None = None
    page_token: str | None = None
    last_seen_ids: list[str] = field(default_factory=list)
    limit: int = 100
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class ItemDraft:
    """Raw normalized item yielded by a connector before persistence hashing."""

    platform: str
    platform_item_id: str
    kind: ItemKind
    url: str
    title: str = ""
    text: str = ""
    parent_id: str | None = None
    lang: str | None = None
    author_raw: str | None = None
    published_at: datetime | None = None
    engagement: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ConnectorError:
    """Structured non-raising error returned inside ConnectorResult."""

    kind: ErrorKind
    retryable: bool
    message: str


@dataclass
class ConnectorResult:
    """Outcome of a single connector collect() call."""

    items: list[ItemDraft] = field(default_factory=list)
    next_page_token: str | None = None
    newest_seen: datetime | None = None
    quota_used: int = 0
    error: ConnectorError | None = None


_BLOCK_PATTERNS = re.compile(
    r"(cf-browser-verification|attention required! \| cloudflare|"
    r"just a moment\.\.\.|verify you are human|complete the captcha|"
    r"g-recaptcha|hcaptcha|access denied|bot detection|unusual traffic)",
    re.IGNORECASE,
)


def detect_block_page(status_code: int, body: str, content_type: str = "") -> bool:
    """Detect HTTP 403/451 or 200-OK HTML block/CAPTCHA challenge pages."""
    if status_code in (403, 451):
        return True
    ct = content_type.lower()
    if "application/json" in ct and not body.lstrip().startswith("<"):
        return False
    return bool(_BLOCK_PATTERNS.search(body[:8000]))


class Connector(ABC):
    """Abstract base class implemented by all source connectors."""

    name: str
    markets: frozenset[Market]
    tos_risk: TosRisk
    quota: QuotaSpec
    min_delay_seconds: float = 0.0
    persist_page_token: bool = False

    def is_configured(self, settings: Settings) -> bool:
        return not self.quota.requires_key

    @abstractmethod
    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        """Collect items without exceeding `budget` quota units. Never raise on API errors."""
