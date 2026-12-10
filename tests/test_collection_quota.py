from datetime import datetime, timezone

from app.config.settings import Settings
from collection.quota import QuotaLedger, calculate_connector_budget, period_key
from connectors.base import QuotaSpec
from persistence.models.corpus import QuotaUsageDoc


def test_period_keys():
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    assert period_key("day", now) == "2026-12-10"
    assert period_key("month", now) == "2026-12"
    assert period_key(None, now) is None


def test_daily_quota_keeps_20_percent_reserve_and_divides_by_watches():
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    spec = QuotaSpec(unit="units", limit=10_000, period="day", requires_key=True)
    # 10_000 * 0.8 = 8_000; 8_000 - 2_000 = 6_000; / 3 watches = 2_000
    budget = calculate_connector_budget(
        spec, used=2_000, exhausted=False, active_watch_count=3, now=now, max_items_cap=500
    )
    assert budget == 2_000


def test_monthly_quota_splits_across_remaining_days_and_watches():
    # Dec has 31 days; on Dec 10 there are 22 days remaining (10..31 inclusive).
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    spec = QuotaSpec(unit="credits", limit=1_000, period="month", requires_key=True)
    # (1000 - 120) = 880 / 22 days = 40 / 2 watches = 20
    budget = calculate_connector_budget(
        spec, used=120, exhausted=False, active_watch_count=2, now=now, max_items_cap=500
    )
    assert budget == 20


def test_exhausted_quota_returns_zero_and_unlimited_returns_cap():
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    limited = QuotaSpec(unit="credits", limit=1000, period="month")
    assert (
        calculate_connector_budget(
            limited, used=0, exhausted=True, active_watch_count=1, now=now, max_items_cap=500
        )
        == 0
    )
    unlimited = QuotaSpec(unit="items", limit=None, period=None)
    assert (
        calculate_connector_budget(
            unlimited, used=999, exhausted=False, active_watch_count=4, now=now, max_items_cap=500
        )
        == 500
    )


class _FakeQuotaRepo:
    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], QuotaUsageDoc] = {}

    async def get_quota_usage(self, connector: str, period: str) -> QuotaUsageDoc | None:
        return self.docs.get((connector, period))

    async def increment_quota_usage(
        self, connector: str, period: str, *, units: int, calls: int = 1
    ) -> None:
        doc = self.docs.get((connector, period))
        if doc is None:
            doc = QuotaUsageDoc(connector=connector, period=period)
            self.docs[(connector, period)] = doc
        doc.units_used += units
        doc.calls += calls

    async def mark_quota_exhausted(
        self, connector: str, period: str, *, limit: int | None = None
    ) -> None:
        doc = self.docs.get((connector, period))
        if doc is None:
            doc = QuotaUsageDoc(connector=connector, period=period)
            self.docs[(connector, period)] = doc
        doc.exhausted = True
        if limit is not None:
            doc.units_used = max(doc.units_used, limit)


async def test_quota_ledger_budget_record_and_exhaust():
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    repo = _FakeQuotaRepo()
    settings = Settings(_env_file=None, MAX_ITEMS_PER_CONNECTOR_RUN=500)
    ledger = QuotaLedger(repo=repo, settings=settings)  # type: ignore[arg-type]
    spec = QuotaSpec(unit="units", limit=10_000, period="day", requires_key=True)

    assert await ledger.budget_for("youtube", spec, active_watch_count=2, now=now) == 4_000

    await ledger.record("youtube", spec, units=2_000, calls=3, now=now)
    assert await ledger.budget_for("youtube", spec, active_watch_count=2, now=now) == 3_000
    doc = repo.docs[("youtube", "2026-12-10")]
    assert doc.units_used == 2_000
    assert doc.calls == 3

    await ledger.mark_exhausted("youtube", spec, now=now)
    assert await ledger.budget_for("youtube", spec, active_watch_count=2, now=now) == 0
    assert doc.units_used == 10_000
