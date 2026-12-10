from app.config.settings import Settings
from collection.planner import make_query_key, plan_queries_for_watch
from connectors.base import Connector, ConnectorResult, Query, QuotaSpec
from connectors.registry import ConnectorRegistry
from persistence.models.corpus import SeedApp, WatchDoc, WatchKeywords


class _StubConnector(Connector):
    def __init__(self, name: str, markets):
        self.name = name
        self.markets = frozenset(markets)
        self.tos_risk = "low"
        self.quota = QuotaSpec(unit="req", limit=None, period=None)

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        return ConnectorResult()


def test_query_key_is_stable_and_unique():
    k1 = make_query_key("web", "vn", "vi", "quản lý chi tiêu")
    k2 = make_query_key("web", "vn", "vi", "quản lý chi tiêu")
    k3 = make_query_key("web", "us", "en", "quản lý chi tiêu")
    assert k1 == k2
    assert k1 != k3


def test_plan_queries_maps_market_to_lang_adds_site_queries_and_rss_and_seeds():
    settings = Settings(_env_file=None, MAX_ITEMS_PER_CONNECTOR_RUN=250)
    reg = ConnectorRegistry(settings)
    for name, mkts in [
        ("web", ["vn", "us", "cn"]),
        ("app_store", ["vn", "us", "cn"]),
        ("v2ex", ["cn"]),
        ("rss", ["vn", "us", "cn"]),
        ("github", ["us"]),
    ]:
        reg.register(_StubConnector(name, mkts))

    watch = WatchDoc(
        id="w1",
        slug="finance",
        name="Finance",
        markets=["vn", "cn"],
        keywords=WatchKeywords(vi=["sổ thu chi"], en=["budget"], zh=["记账"]),
        seed_apps=[SeedApp(store="app_store", app_id="12345", country="vn")],
        sources=["web", "app_store", "v2ex", "rss", "github"],
        rss_feeds=["https://example.com/feed.xml"],
    )

    planned = plan_queries_for_watch(watch, reg, settings)
    by_conn: dict[str, list[str]] = {}
    for p in planned:
        by_conn.setdefault(p.connector, []).append(p.query.text)

    # github only supports "us", so it must produce 0 queries for vn/cn watch.
    assert "github" not in by_conn
    # web gets direct keywords + site:voz.vn + site:tinhte.vn (vn) + site:zhihu.com (cn)
    assert "sổ thu chi" in by_conn["web"]
    assert "site:voz.vn sổ thu chi" in by_conn["web"]
    assert "site:tinhte.vn sổ thu chi" in by_conn["web"]
    assert "site:zhihu.com 记账" in by_conn["web"]
    # v2ex gets cn/zh only
    assert by_conn["v2ex"] == ["记账"]
    # rss gets feed URL once
    assert by_conn["rss"] == ["https://example.com/feed.xml"]
    # app_store gets keywords plus seed app query
    seed_queries = [
        p for p in planned if p.connector == "app_store" and p.query.extra.get("seed_app_id") == "12345"
    ]
    assert len(seed_queries) == 1


def test_plan_queries_uses_default_sources_when_watch_sources_empty_and_deduplicates():
    settings = Settings(_env_file=None, MAX_ITEMS_PER_CONNECTOR_RUN=100)
    reg = ConnectorRegistry(settings)
    reg.register(_StubConnector("web", ["vn", "us"]))
    reg.register(_StubConnector("github", ["us"]))  # opt-in only, excluded from defaults

    watch = WatchDoc(
        slug="notes",
        name="Notes",
        markets=["us"],
        keywords=WatchKeywords(en=["note taking", " note taking "]),
        sources=[],
    )

    planned = plan_queries_for_watch(watch, reg, settings)
    assert len(planned) == 1
    assert planned[0].connector == "web"
    assert planned[0].query.watch_id == "notes"
    assert planned[0].query.text == "note taking"
    assert planned[0].query.limit == 100


def test_plan_queries_strips_and_skips_blank_rss_feeds():
    settings = Settings(_env_file=None)
    reg = ConnectorRegistry(settings)
    reg.register(_StubConnector("rss", ["us"]))

    watch = WatchDoc(
        slug="feeds",
        name="Feeds",
        markets=["us"],
        sources=["rss"],
        rss_feeds=["", "   ", " https://example.com/a.xml ", "https://example.com/a.xml"],
    )
    planned = plan_queries_for_watch(watch, reg, settings)
    assert [p.query.text for p in planned] == ["https://example.com/a.xml"]
    assert planned[0].query.extra["feed_url"] == "https://example.com/a.xml"
