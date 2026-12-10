"""Quota calculation and ledger backed by MongoDB quota_usage."""

from __future__ import annotations

import calendar
from datetime import datetime, timezone
from typing import Literal

from app.config.settings import Settings
from connectors.base import QuotaSpec
from persistence.corpus_repository import CorpusRepository
from persistence.models.documents import utcnow

DAILY_SAFETY_FACTOR = 0.8


def _to_utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def period_key(period: Literal["day", "month"] | None, now: datetime) -> str | None:
    """Format the UTC period bucket key for a quota period, or None if unbounded."""
    if period is None:
        return None
    utc_now = _to_utc(now)
    if period == "day":
        return utc_now.strftime("%Y-%m-%d")
    if period == "month":
        return utc_now.strftime("%Y-%m")
    raise ValueError(f"Unsupported quota period: {period}")


def calculate_connector_budget(
    quota: QuotaSpec,
    *,
    used: int,
    exhausted: bool,
    active_watch_count: int,
    now: datetime,
    max_items_cap: int,
) -> int:
    """Compute per-watch quota budget with safety reserve or remaining-days pacing."""
    if exhausted:
        return 0
    if quota.period is None or quota.limit is None:
        return max(1, max_items_cap)

    watches = max(1, active_watch_count)
    if quota.period == "day":
        available = max(0.0, quota.limit * DAILY_SAFETY_FACTOR - used)
        return int(available // watches)

    if quota.period == "month":
        utc_now = _to_utc(now)
        days_in_month = calendar.monthrange(utc_now.year, utc_now.month)[1]
        days_remaining = max(1, days_in_month - utc_now.day + 1)
        remaining = max(0.0, quota.limit - used)
        daily_share = remaining / days_remaining
        return int(daily_share // watches)

    return max(1, max_items_cap)


class QuotaLedger:
    """Async quota ledger reading and updating connector usage in CorpusRepository."""

    def __init__(self, repo: CorpusRepository, settings: Settings) -> None:
        self.repo = repo
        self.settings = settings

    async def budget_for(
        self,
        connector: str,
        quota: QuotaSpec,
        *,
        active_watch_count: int,
        now: datetime | None = None,
    ) -> int:
        """Return the available quota budget for a connector on one watch run."""
        ts = now or utcnow()
        pk = period_key(quota.period, ts)
        used = 0
        exhausted = False
        if pk is not None:
            doc = await self.repo.get_quota_usage(connector, pk)
            if doc is not None:
                used = doc.units_used
                exhausted = doc.exhausted
        return calculate_connector_budget(
            quota,
            used=used,
            exhausted=exhausted,
            active_watch_count=active_watch_count,
            now=ts,
            max_items_cap=self.settings.max_items_per_connector_run,
        )

    async def record(
        self,
        connector: str,
        quota: QuotaSpec,
        *,
        units: int,
        calls: int = 1,
        now: datetime | None = None,
    ) -> None:
        """Record consumed quota units and API calls for the current period."""
        ts = now or utcnow()
        pk = period_key(quota.period or "day", ts)
        assert pk is not None
        await self.repo.increment_quota_usage(connector, pk, units=units, calls=calls)

    async def mark_exhausted(
        self,
        connector: str,
        quota: QuotaSpec,
        *,
        now: datetime | None = None,
    ) -> None:
        """Mark the connector's current quota period as exhausted."""
        ts = now or utcnow()
        pk = period_key(quota.period or "day", ts)
        assert pk is not None
        await self.repo.mark_quota_exhausted(connector, pk, limit=quota.limit)
