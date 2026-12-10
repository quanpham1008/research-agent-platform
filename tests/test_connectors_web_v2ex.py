from pathlib import Path

import httpx

from app.config.settings import Settings
from connectors.base import Query
from connectors.v2ex import V2exConnector
from connectors.web import WebConnector
from connectors.web_providers import WebProviderClient, is_blocked_scrape_domain

FIXTURES = Path(__file__).parent / "fixtures"


def test_blocked_scrape_domains_match_subdomains_and_uppercase():
    assert is_blocked_scrape_domain("https://old.reddit.com/r/saas/comments/1") is True
    assert is_blocked_scrape_domain("https://m.facebook.com/groups/123") is True
    assert is_blocked_scrape_domain("https://www.xiaohongshu.com/explore/1") is True
    assert is_blocked_scrape_domain("https://LINKEDIN.COM/posts/abc") is True
    assert is_blocked_scrape_domain("https://Sub.LinkedIn.Com./in/abc") is True
    assert is_blocked_scrape_domain("https://voz.vn/t/123/") is False


async def test_web_provider_falls_back_on_quota_and_respects_blocklist_and_robots():
    tavily_json = (FIXTURES / "web/tavily.json").read_text()
    scraped_urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "api.tavily.com" in url:
            return httpx.Response(200, text=tavily_json, headers={"content-type": "application/json"})
        if url == "https://voz.vn/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if "api.firecrawl.dev/v1/scrape" in url:
            # Simulate Firecrawl out of credit -> should fall back to Jina Reader
            return httpx.Response(402, json={"error": "Payment required"})
        if url.startswith("https://r.jina.ai/"):
            scraped_urls.append(url)
            return httpx.Response(200, text="# Full VOZ Thread\nDetailed pain points here.")
        return httpx.Response(404)

    settings = Settings(
        _env_file=None,
        WEB_SEARCH_PROVIDERS="tavily,serper",
        TAVILY_API_KEY="tvly-test",
        FIRECRAWL_API_KEY="fc-test",
        WEB_MAX_PAGES_PER_WATCH=5,
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    conn = WebConnector(settings, providers=providers)

    res = await conn.collect(
        Query(watch_id="w1", text="app chi tiêu", lang="vi", market="vn"),
        budget=10,
    )
    await client.aclose()

    assert res.error is None
    # old.reddit.com must NOT be scraped -> kept as search_result; voz.vn IS scraped -> page
    assert len(scraped_urls) == 1
    assert "voz.vn" in scraped_urls[0]
    by_url = {it.url: it for it in res.items}
    assert by_url["https://voz.vn/t/app-chi-tieu.123/"].kind == "page"
    assert by_url["https://old.reddit.com/r/personalfinance/comments/abc/budget/"].kind == "search_result"


async def test_web_search_falls_back_from_exhausted_tavily_to_serper():
    serper_json = (FIXTURES / "web/serper.json").read_text()

    def handler(req: httpx.Request) -> httpx.Response:
        if "api.tavily.com" in str(req.url):
            return httpx.Response(429, json={"error": "quota exceeded"})
        if "google.serper.dev" in str(req.url):
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        return httpx.Response(404)

    settings = Settings(
        _env_file=None,
        WEB_SEARCH_PROVIDERS="tavily,serper",
        TAVILY_API_KEY="tvly-test",
        SERPER_API_KEY="serper-test",
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    sr = await providers.search("site:v2ex.com 记账")
    await client.aclose()

    assert sr.error is None
    assert sr.provider == "serper"
    assert len(sr.hits) == 1


async def test_v2ex_discovers_via_web_search_and_fetches_public_v1_topic_and_replies():
    serper_json = (FIXTURES / "web/serper.json").read_text()
    topic_json = (FIXTURES / "v2ex/topic.json").read_text()
    replies_json = (FIXTURES / "v2ex/replies.json").read_text()
    web_quota_charged: list[int] = []

    async def record_web_quota(units: int) -> None:
        web_quota_charged.append(units)

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "google.serper.dev" in url:
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        if "v2ex.com/api/topics/show.json" in url:
            return httpx.Response(200, text=topic_json, headers={"content-type": "application/json"})
        if "v2ex.com/api/replies/show.json" in url:
            return httpx.Response(200, text=replies_json, headers={"content-type": "application/json"})
        return httpx.Response(404)

    settings = Settings(_env_file=None, WEB_SEARCH_PROVIDERS="serper", SERPER_API_KEY="serper-test")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    conn = V2exConnector(
        settings,
        providers=providers,
        http_client=client,
        on_web_quota=record_web_quota,
    )

    res = await conn.collect(
        Query(watch_id="w1", text="记账", lang="zh", market="cn"),
        budget=50,
    )
    await client.aclose()

    assert res.error is None
    assert sum(web_quota_charged) == 1
    assert len(res.items) == 2
    post = next(i for i in res.items if i.kind == "post")
    reply = next(i for i in res.items if i.kind == "comment")
    assert post.platform_item_id == "topic:109001"
    assert reply.parent_id == "topic:109001"


async def test_v2ex_detects_200_cloudflare_block_page():
    serper_json = (FIXTURES / "web/serper.json").read_text()

    def handler(req: httpx.Request) -> httpx.Response:
        if "google.serper.dev" in str(req.url):
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        return httpx.Response(
            200,
            text="<html><title>Just a moment...</title>cf-browser-verification</html>",
            headers={"content-type": "text/html"},
        )

    settings = Settings(_env_file=None, WEB_SEARCH_PROVIDERS="serper", SERPER_API_KEY="serper-test")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    conn = V2exConnector(settings, providers=providers, http_client=client)
    res = await conn.collect(Query(watch_id="w1", text="记账", lang="zh", market="cn"), budget=50)
    await client.aclose()

    assert res.error is not None
    assert res.error.kind == "BLOCKED"
    assert res.error.retryable is False


async def test_web_providers_guard_invalid_json_and_200_html_block_pages():
    settings = Settings(
        _env_file=None,
        WEB_SEARCH_PROVIDERS="tavily",
        TAVILY_API_KEY="tvly-test",
        FIRECRAWL_API_KEY="fc-test",
    )

    # 1. Invalid JSON on search -> TRANSIENT, retryable=True
    client_bad_json = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text="not-json{", headers={"content-type": "application/json"})
        )
    )
    sr_bad = await WebProviderClient(settings, http_client=client_bad_json).search("budget")
    await client_bad_json.aclose()
    assert sr_bad.error is not None
    assert sr_bad.error.kind == "TRANSIENT"
    assert sr_bad.error.retryable is True

    # 2. 200-OK HTML block page on search -> BLOCKED, retryable=False
    block_html = "<html><title>Just a moment...</title>cf-browser-verification</html>"
    client_block = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text=block_html, headers={"content-type": "text/html"})
        )
    )
    sr_block = await WebProviderClient(settings, http_client=client_block).search("budget")
    await client_block.aclose()
    assert sr_block.error is not None
    assert sr_block.error.kind == "BLOCKED"
    assert sr_block.error.retryable is False

    # 3. Invalid JSON on Firecrawl scrape -> TRANSIENT, retryable=True
    def scrape_bad_json_handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == "https://voz.vn/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if "api.firecrawl.dev/v1/scrape" in str(req.url):
            return httpx.Response(200, text="{broken", headers={"content-type": "application/json"})
        return httpx.Response(404)

    client_scrape_bad = httpx.AsyncClient(transport=httpx.MockTransport(scrape_bad_json_handler))
    sc_bad = await WebProviderClient(settings, http_client=client_scrape_bad).scrape_page(
        "https://voz.vn/t/1/"
    )
    await client_scrape_bad.aclose()
    assert sc_bad.error is not None
    assert sc_bad.error.kind == "TRANSIENT"
    assert sc_bad.error.retryable is True


async def test_web_and_v2ex_respect_zero_budget_and_v2ex_guards_invalid_json():
    called = False

    def fail_if_called(req: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    settings = Settings(_env_file=None, WEB_SEARCH_PROVIDERS="serper", SERPER_API_KEY="serper-test")
    client = httpx.AsyncClient(transport=httpx.MockTransport(fail_if_called))
    providers = WebProviderClient(settings, http_client=client)

    web_res = await WebConnector(settings, providers=providers).collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=0,
    )
    v2ex_res = await V2exConnector(settings, providers=providers, http_client=client).collect(
        Query(watch_id="w1", text="记账", lang="zh", market="cn"),
        budget=0,
    )
    await client.aclose()

    assert called is False
    assert web_res.error is not None
    assert web_res.error.kind == "QUOTA_EXHAUSTED"
    assert web_res.quota_used == 0
    assert v2ex_res.error is not None
    assert v2ex_res.error.kind == "QUOTA_EXHAUSTED"
    assert v2ex_res.quota_used == 0

    # Invalid JSON on V2EX topic API -> TRANSIENT, retryable=True
    serper_json = (FIXTURES / "web/serper.json").read_text()

    def v2ex_bad_topic_handler(req: httpx.Request) -> httpx.Response:
        if "google.serper.dev" in str(req.url):
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        if "v2ex.com/api/topics/show.json" in str(req.url):
            return httpx.Response(200, text="bad-json{", headers={"content-type": "application/json"})
        return httpx.Response(404)

    client2 = httpx.AsyncClient(transport=httpx.MockTransport(v2ex_bad_topic_handler))
    res_bad_topic = await V2exConnector(
        settings,
        providers=WebProviderClient(settings, http_client=client2),
        http_client=client2,
    ).collect(Query(watch_id="w1", text="记账", lang="zh", market="cn"), budget=10)
    await client2.aclose()

    assert res_bad_topic.error is not None
    assert res_bad_topic.error.kind == "TRANSIENT"
    assert res_bad_topic.error.retryable is True

    # Invalid JSON on V2EX replies API preserves topic item and returns TRANSIENT
    topic_json = (FIXTURES / "v2ex/topic.json").read_text()

    def v2ex_bad_replies_handler(req: httpx.Request) -> httpx.Response:
        if "google.serper.dev" in str(req.url):
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        if "v2ex.com/api/topics/show.json" in str(req.url):
            return httpx.Response(200, text=topic_json, headers={"content-type": "application/json"})
        if "v2ex.com/api/replies/show.json" in str(req.url):
            return httpx.Response(200, text="bad-json{", headers={"content-type": "application/json"})
        return httpx.Response(404)

    client3 = httpx.AsyncClient(transport=httpx.MockTransport(v2ex_bad_replies_handler))
    res_bad_replies = await V2exConnector(
        settings,
        providers=WebProviderClient(settings, http_client=client3),
        http_client=client3,
    ).collect(Query(watch_id="w1", text="记账", lang="zh", market="cn"), budget=10)
    await client3.aclose()

    assert len(res_bad_replies.items) == 1
    assert res_bad_replies.items[0].platform_item_id == "topic:109001"
    assert res_bad_replies.error is not None
    assert res_bad_replies.error.kind == "TRANSIENT"
    assert res_bad_replies.error.retryable is True


async def test_web_robots_disallow_jina_block_and_v2ex_loop_budget_cap():
    # 1. robots.txt Disallow: / blocks scrape_page, and Jina 200-OK block page returns BLOCKED
    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if url == "https://blocked.example/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        if url == "https://open.example/robots.txt":
            return httpx.Response(404)
        if url == "https://r.jina.ai/https://open.example/page":
            return httpx.Response(
                200,
                text="<html><body>Attention Required! | Cloudflare - verify you are human</body></html>",
                headers={"content-type": "text/html"},
            )
        return httpx.Response(404)

    settings = Settings(_env_file=None, WEB_SEARCH_PROVIDERS="serper", SERPER_API_KEY="serper-test")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)

    assert WebConnector(settings, providers=providers).is_configured(settings) is True
    assert WebConnector(Settings(_env_file=None)).is_configured(Settings(_env_file=None)) is False
    assert V2exConnector(settings, providers=providers, http_client=client).is_configured(settings) is True

    robots_res = await providers.scrape_page("https://blocked.example/secret")
    jina_block_res = await providers.scrape_page("https://open.example/page")
    await client.aclose()

    assert robots_res.error is not None
    assert robots_res.error.kind == "BLOCKED"
    assert jina_block_res.error is not None
    assert jina_block_res.error.kind == "BLOCKED"

    # 2. V2exConnector stops before exceeding budget=1 (only topic API, skips replies API)
    serper_json = (FIXTURES / "web/serper.json").read_text()
    topic_json = (FIXTURES / "v2ex/topic.json").read_text()
    seen_urls: list[str] = []

    def v2ex_budget_handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen_urls.append(url)
        if "google.serper.dev" in url:
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        if "v2ex.com/api/topics/show.json" in url:
            return httpx.Response(200, text=topic_json, headers={"content-type": "application/json"})
        return httpx.Response(500)

    client2 = httpx.AsyncClient(transport=httpx.MockTransport(v2ex_budget_handler))
    res_b1 = await V2exConnector(
        settings,
        providers=WebProviderClient(settings, http_client=client2),
        http_client=client2,
    ).collect(Query(watch_id="w1", text="记账", lang="zh", market="cn"), budget=1)
    await client2.aclose()

    assert res_b1.error is None
    assert res_b1.quota_used == 1
    assert len(res_b1.items) == 1
    assert not any("replies/show.json" in u for u in seen_urls)


async def test_web_search_respects_max_budget_and_v2ex_respects_web_budget_and_exhaustion():
    called_urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        called_urls.append(url)
        if "api.firecrawl.dev/v1/search" in url:
            return httpx.Response(200, json={"data": []})
        if "google.serper.dev" in url:
            return httpx.Response(402, json={"error": "quota exceeded"})
        return httpx.Response(404)

    # Firecrawl costs 2; with max_budget=1 it must be skipped and fallback serper (cost 1) is called
    settings = Settings(
        _env_file=None,
        WEB_SEARCH_PROVIDERS="firecrawl,serper",
        FIRECRAWL_API_KEY="fc-test",
        SERPER_API_KEY="serper-test",
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    sr = await providers.search("test", max_budget=1)
    assert not any("firecrawl" in u for u in called_urls)
    assert any("serper" in u for u in called_urls)
    assert sr.quota_used == 1
    assert sr.error is not None
    assert sr.error.kind == "QUOTA_EXHAUSTED"

    # WebConnector with only firecrawl configured and budget=1 skips search cleanly without exceeding budget
    called_urls.clear()
    fc_only = Settings(
        _env_file=None,
        WEB_SEARCH_PROVIDERS="firecrawl",
        FIRECRAWL_API_KEY="fc-test",
    )
    web_res = await WebConnector(
        fc_only, providers=WebProviderClient(fc_only, http_client=client)
    ).collect(Query(watch_id="w1", text="budget", lang="en", market="us"), budget=1)
    assert called_urls == []
    assert web_res.error is None
    assert web_res.quota_used == 0
    assert web_res.items == []

    # V2exConnector with get_web_budget=0 skips paid search immediately
    async def zero_web_budget() -> int:
        return 0

    exhausted_calls = 0

    async def mark_web_exhausted() -> None:
        nonlocal exhausted_calls
        exhausted_calls += 1

    v2ex_zero = await V2exConnector(
        settings,
        providers=providers,
        http_client=client,
        get_web_budget=zero_web_budget,
        on_web_exhausted=mark_web_exhausted,
    ).collect(Query(watch_id="w1", text="记账", lang="zh", market="cn"), budget=10)
    assert called_urls == []
    assert v2ex_zero.items == []
    assert v2ex_zero.quota_used == 0
    assert v2ex_zero.error is None
    assert exhausted_calls == 0

    # V2exConnector with get_web_budget=1 skips firecrawl (cost 2), hits serper 402 -> calls on_web_exhausted
    async def one_web_budget() -> int:
        return 1

    v2ex_exh = await V2exConnector(
        settings,
        providers=providers,
        http_client=client,
        get_web_budget=one_web_budget,
        on_web_exhausted=mark_web_exhausted,
    ).collect(Query(watch_id="w1", text="记账", lang="zh", market="cn"), budget=10)
    await client.aclose()
    assert not any("firecrawl" in u for u in called_urls)
    assert exhausted_calls == 1
    assert v2ex_exh.quota_used == 0
    assert v2ex_exh.error is not None
    assert v2ex_exh.error.kind == "QUOTA_EXHAUSTED"


async def test_robots_403_redirect_and_jina_5xx_classification():
    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if url == "https://forbidden.example/robots.txt":
            return httpx.Response(403, text="Forbidden")
        if url == "https://redir.example/robots.txt":
            return httpx.Response(301, headers={"Location": "https://cdn.example/robots-disallow.txt"})
        if url == "https://cdn.example/robots-disallow.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        if url == "https://ok.example/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if url == "https://r.jina.ai/https://ok.example/post":
            return httpx.Response(503, text="Service Unavailable")
        return httpx.Response(404)

    settings = Settings(_env_file=None, WEB_SEARCH_PROVIDERS="serper", SERPER_API_KEY="serper-test")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)

    res_403 = await providers.scrape_page("https://forbidden.example/page")
    res_redir = await providers.scrape_page("https://redir.example/page")
    res_jina_503 = await providers.scrape_page("https://ok.example/post")
    await client.aclose()

    assert res_403.error is not None and res_403.error.kind == "BLOCKED"
    assert res_redir.error is not None and res_redir.error.kind == "BLOCKED"
    assert res_jina_503.error is not None
    assert res_jina_503.error.kind == "TRANSIENT"
    assert res_jina_503.error.retryable is True

