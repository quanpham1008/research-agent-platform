from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorResult,
    Query,
    QuotaSpec,
    detect_block_page,
)
from connectors.registry import ConnectorRegistry, build_default_registry


class _DummyConnector(Connector):
    def __init__(self, name: str, markets, tos_risk, requires_key: bool, configured: bool):
        self.name = name
        self.markets = frozenset(markets)
        self.tos_risk = tos_risk
        self.quota = QuotaSpec(
            unit="request", limit=100, period="day", requires_key=requires_key
        )
        self._configured = configured

    def is_configured(self, settings: Settings) -> bool:
        return self._configured

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        return ConnectorResult()


class _DefaultConfigConnector(Connector):
    def __init__(self, requires_key: bool):
        self.name = "default_cfg"
        self.markets = frozenset({"us"})
        self.tos_risk = "low"
        self.quota = QuotaSpec(
            unit="request", limit=10, period="day", requires_key=requires_key
        )

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        return ConnectorResult()


def test_registry_filters_by_tos_risk_and_keys():
    settings = Settings(_env_file=None, MAX_TOS_RISK="low")
    reg = ConnectorRegistry(settings)

    assert reg.register(_DummyConnector("app_store", ["vn", "us"], "low", False, True)) is True
    assert reg.register(_DummyConnector("google_play", ["vn", "us"], "medium", False, True)) is False
    assert reg.register(_DummyConnector("youtube", ["vn", "us"], "low", True, False)) is False
    assert reg.list_names() == ["app_store"]


def test_default_sources_for_markets_excludes_github_and_filters_by_market():
    settings = Settings(_env_file=None, MAX_TOS_RISK="medium")
    reg = ConnectorRegistry(settings)
    reg.register(_DummyConnector("app_store", ["vn", "us", "cn"], "low", False, True))
    reg.register(_DummyConnector("v2ex", ["cn"], "low", False, True))
    reg.register(_DummyConnector("github", ["us"], "low", False, True))

    assert reg.default_sources_for_markets(["vn"]) == ["app_store"]
    assert sorted(reg.default_sources_for_markets(["cn"])) == ["app_store", "v2ex"]
    assert "github" not in reg.default_sources_for_markets(["us"])


def test_detect_block_page_catches_200_captcha_and_cloudflare():
    assert detect_block_page(200, "<html><title>Just a moment...</title>cf-browser-verification</html>", "text/html") is True
    assert detect_block_page(200, "<html>Please complete the CAPTCHA to continue</html>", "text/html") is True
    assert detect_block_page(403, "Access denied", "text/html") is True
    assert detect_block_page(200, '{"hits": []}', "application/json") is False


def test_detect_block_page_edge_cases():
    assert detect_block_page(451, "Unavailable for legal reasons", "text/plain") is True
    assert detect_block_page(200, "  <html>Verify you are human</html>", "application/json") is True
    assert detect_block_page(200, "<html><body>Normal forum discussion</body></html>", "text/html") is False


def test_registry_get_all_and_build_default_registry():
    settings_low = Settings(_env_file=None, MAX_TOS_RISK="low")
    reg_low = build_default_registry(settings_low)
    assert isinstance(reg_low, ConnectorRegistry)
    # Without API keys and with MAX_TOS_RISK=low: app_store, hackernews, github, rss pass
    assert sorted(reg_low.list_names()) == ["app_store", "github", "hackernews", "rss"]

    settings_all = Settings(
        _env_file=None,
        MAX_TOS_RISK="medium",
        YOUTUBE_API_KEY="yt-key",
        TAVILY_API_KEY="tv-key",
    )
    reg_all = build_default_registry(settings_all)
    assert sorted(reg_all.list_names()) == [
        "app_store",
        "github",
        "google_play",
        "hackernews",
        "rss",
        "v2ex",
        "web",
        "youtube",
    ]
    assert len(reg_all.all()) == 8

    manual = ConnectorRegistry(settings_low)
    conn = _DummyConnector("app_store", ["us"], "low", False, True)
    assert manual.register(conn) is True
    assert manual.get("app_store") is conn
    assert manual.get("missing") is None
    assert manual.all() == [conn]


def test_connector_default_is_configured_uses_requires_key():
    settings = Settings(_env_file=None)
    assert _DefaultConfigConnector(requires_key=False).is_configured(settings) is True
    assert _DefaultConfigConnector(requires_key=True).is_configured(settings) is False
