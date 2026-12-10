from pathlib import Path

import httpx

from app.config.settings import Settings
from connectors.base import Query
from connectors.github import GitHubIssuesConnector
from connectors.hackernews import HackerNewsConnector
from connectors.rss import RssConnector

FIXTURES = Path(__file__).parent / "fixtures"


async def test_hackernews_collects_stories_and_comments_and_stops_on_last_seen():
    stories = (FIXTURES / "hackernews/stories.json").read_text()
    comments = (FIXTURES / "hackernews/comments.json").read_text()

    def handler(req: httpx.Request) -> httpx.Response:
        assert "search_by_date" in str(req.url)
        tags = req.url.params.get("tags")
        if tags == "story":
            return httpx.Response(200, text=stories, headers={"content-type": "application/json"})
        return httpx.Response(200, text=comments, headers={"content-type": "application/json"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = HackerNewsConnector(Settings(_env_file=None), http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="invoice", lang="en", market="us", last_seen_ids=["40999"], limit=20),
        budget=20,
    )
    await client.aclose()

    assert res.error is None
    ids = [it.platform_item_id for it in res.items]
    assert "41001" in ids
    assert "41002" in ids
    assert "40999" not in ids
    comment = next(it for it in res.items if it.platform_item_id == "41002")
    assert comment.kind == "comment"
    assert comment.parent_id == "41001"
    assert res.newest_seen is not None


async def test_github_issues_adds_is_issue_qualifier_and_classifies_rate_limit():
    seen_q: list[str] = []
    payload = (FIXTURES / "github/issues.json").read_text()

    def handler(req: httpx.Request) -> httpx.Response:
        seen_q.append(req.url.params.get("q", ""))
        return httpx.Response(200, text=payload, headers={"content-type": "application/json"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = GitHubIssuesConnector(Settings(_env_file=None, GITHUB_TOKEN="ghp_test"), http_client=client)
    res = await conn.collect(Query(watch_id="w1", text="mobile sync", lang="en", market="us"), budget=50)
    await client.aclose()

    assert res.error is None
    assert seen_q[0] == "mobile sync is:issue"
    assert len(res.items) == 1
    assert res.items[0].kind == "issue"
    assert res.items[0].engagement == {"likes": 15, "replies": 7}
    assert res.quota_used == 1

    # 403 rate limit -> RATE_LIMITED
    rl_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(403, json={"message": "API rate limit exceeded"}, headers={"x-ratelimit-remaining": "0"})
        )
    )
    rl_conn = GitHubIssuesConnector(Settings(_env_file=None), http_client=rl_client)
    rl_res = await rl_conn.collect(Query(watch_id="w1", text="sync", lang="en", market="us"), budget=50)
    await rl_client.aclose()
    assert rl_res.error is not None
    assert rl_res.error.kind == "RATE_LIMITED"
    assert rl_res.error.retryable is True


async def test_rss_parses_feed_and_detects_block_page():
    xml = (FIXTURES / "rss/sample.xml").read_text()
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text=xml, headers={"content-type": "application/rss+xml"})
        )
    )
    conn = RssConnector(Settings(_env_file=None), http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="https://blog.example.com/rss", lang="vi", market="vn"),
        budget=50,
    )
    await client.aclose()
    assert res.error is None
    assert len(res.items) == 1
    assert res.items[0].platform_item_id == "post-1"
    assert res.items[0].kind == "post"

    # 200 CAPTCHA -> BLOCKED
    blk_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text="<html>Just a moment... cf-browser-verification</html>", headers={"content-type": "text/html"})
        )
    )
    blk_conn = RssConnector(Settings(_env_file=None), http_client=blk_client)
    blk_res = await blk_conn.collect(
        Query(watch_id="w1", text="https://blocked.example.com/rss", lang="en", market="us"),
        budget=50,
    )
    await blk_client.aclose()
    assert blk_res.error is not None
    assert blk_res.error.kind == "BLOCKED"
    assert blk_res.error.retryable is False


async def test_github_issues_classifies_4xx_as_bad_query_and_403_html_as_blocked():
    # 404 -> BAD_QUERY
    not_found_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(404, json={"message": "Not Found"})
        )
    )
    nf_conn = GitHubIssuesConnector(Settings(_env_file=None), http_client=not_found_client)
    nf_res = await nf_conn.collect(Query(watch_id="w1", text="sync", lang="en", market="us"), budget=50)
    await not_found_client.aclose()
    assert nf_res.error is not None
    assert nf_res.error.kind == "BAD_QUERY"
    assert nf_res.error.retryable is False

    # 403 HTML block page without rate-limit markers -> BLOCKED
    waf_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                403,
                text="<html><title>Attention Required! | Cloudflare</title></html>",
                headers={"content-type": "text/html"},
            )
        )
    )
    waf_conn = GitHubIssuesConnector(Settings(_env_file=None), http_client=waf_client)
    waf_res = await waf_conn.collect(Query(watch_id="w1", text="sync", lang="en", market="us"), budget=50)
    await waf_client.aclose()
    assert waf_res.error is not None
    assert waf_res.error.kind == "BLOCKED"
    assert waf_res.error.retryable is False

    # 403 JSON forbidden without rate-limit markers -> AUTH
    auth_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                403,
                json={"message": "Resource not accessible by integration"},
                headers={"content-type": "application/json"},
            )
        )
    )
    auth_conn = GitHubIssuesConnector(Settings(_env_file=None), http_client=auth_client)
    auth_res = await auth_conn.collect(Query(watch_id="w1", text="sync", lang="en", market="us"), budget=50)
    await auth_client.aclose()
    assert auth_res.error is not None
    assert auth_res.error.kind == "AUTH"
    assert auth_res.error.retryable is False


async def test_github_and_hackernews_handle_malformed_json_as_transient():
    gh_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text="{truncated", headers={"content-type": "application/json"})
        )
    )
    gh_conn = GitHubIssuesConnector(Settings(_env_file=None), http_client=gh_client)
    gh_res = await gh_conn.collect(Query(watch_id="w1", text="sync", lang="en", market="us"), budget=50)
    await gh_client.aclose()
    assert gh_res.error is not None
    assert gh_res.error.kind == "TRANSIENT"
    assert gh_res.error.retryable is True

    hn_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text="not-json", headers={"content-type": "application/json"})
        )
    )
    hn_conn = HackerNewsConnector(Settings(_env_file=None), http_client=hn_client)
    hn_res = await hn_conn.collect(Query(watch_id="w1", text="invoice", lang="en", market="us"), budget=20)
    await hn_client.aclose()
    assert hn_res.error is not None
    assert hn_res.error.kind == "TRANSIENT"
    assert hn_res.error.retryable is True

    # Non-dict JSON payload -> TRANSIENT
    hn_list_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json=["unexpected"], headers={"content-type": "application/json"})
        )
    )
    hn_list_conn = HackerNewsConnector(Settings(_env_file=None), http_client=hn_list_client)
    hn_list_res = await hn_list_conn.collect(Query(watch_id="w1", text="invoice", lang="en", market="us"), budget=20)
    await hn_list_client.aclose()
    assert hn_list_res.error is not None
    assert hn_list_res.error.kind == "TRANSIENT"
    assert hn_list_res.error.retryable is True
