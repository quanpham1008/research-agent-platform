from datetime import datetime, timezone
from pathlib import Path

import httpx

from app.config.settings import Settings
from connectors.base import Query
from connectors.youtube import YouTubeConnector

FIXTURES = Path(__file__).parent / "fixtures"


async def test_youtube_collects_videos_and_comments_within_budget():
    search_json = (FIXTURES / "youtube/search.json").read_text()
    comments_json = (FIXTURES / "youtube/comments.json").read_text()
    seen_params: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_params.append(dict(req.url.params))
        if "/search" in str(req.url):
            return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
        return httpx.Response(200, text=comments_json, headers={"content-type": "application/json"})

    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = YouTubeConnector(settings, http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="app chi tiêu", lang="vi", market="vn", limit=50),
        budget=105,
    )
    await client.aclose()

    assert res.error is None
    # 100 units for search.list + 1 unit for commentThreads.list
    assert res.quota_used == 101
    assert seen_params[0]["relevanceLanguage"] == "vi"
    assert seen_params[0]["regionCode"] == "VN"
    assert res.next_page_token is None
    assert len(res.items) == 2
    comment = next(i for i in res.items if i.kind == "comment")
    assert comment.parent_id == "vid_001"
    assert comment.engagement == {"likes": 14, "replies": 3}


async def test_youtube_stops_before_exceeding_budget_and_classifies_quota_exceeded():
    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")
    conn = YouTubeConnector(settings)
    # Budget < 100 cannot pay for search.list -> cleanly skips without error or false lockout
    res_low = await conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=50,
    )
    assert res_low.items == []
    assert res_low.quota_used == 0
    assert res_low.error is None

    # 403 quotaExceeded from Google -> QUOTA_EXHAUSTED
    err_body = {"error": {"errors": [{"reason": "quotaExceeded"}], "message": "Quota exceeded"}}
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(403, json=err_body))
    )
    conn2 = YouTubeConnector(settings, http_client=client)
    res_err = await conn2.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=200,
    )
    await client.aclose()
    assert res_err.quota_used == 100
    assert res_err.error is not None
    assert res_err.error.kind == "QUOTA_EXHAUSTED"


async def test_youtube_handles_invalid_json_without_raising():
    search_json = (FIXTURES / "youtube/search.json").read_text()
    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")

    # Invalid JSON on search.list
    client_search = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text="not-json{", headers={"content-type": "application/json"})
        )
    )
    conn_search = YouTubeConnector(settings, http_client=client_search)
    res_search = await conn_search.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=200,
    )
    await client_search.aclose()
    assert res_search.quota_used == 100
    assert res_search.error is not None
    assert res_search.error.kind == "TRANSIENT"
    assert res_search.error.retryable is True

    # Invalid JSON on commentThreads.list preserves search items and returns TRANSIENT
    def handler(req: httpx.Request) -> httpx.Response:
        if "/search" in str(req.url):
            return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
        return httpx.Response(200, text="<html>broken</html>", headers={"content-type": "application/json"})

    client_comments = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn_comments = YouTubeConnector(settings, http_client=client_comments)
    res_comments = await conn_comments.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=200,
    )
    await client_comments.aclose()
    assert res_comments.quota_used == 101
    assert len(res_comments.items) == 1
    assert res_comments.error is not None
    assert res_comments.error.kind == "TRANSIENT"
    assert res_comments.error.retryable is True


async def test_youtube_detects_block_page_on_200_html():
    search_json = (FIXTURES / "youtube/search.json").read_text()
    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")
    block_html = "<html><body>Attention Required! | Cloudflare - verify you are human</body></html>"

    # 200-OK HTML block page on search.list
    client_search = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text=block_html, headers={"content-type": "text/html"})
        )
    )
    res_search = await YouTubeConnector(settings, http_client=client_search).collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=200,
    )
    await client_search.aclose()
    assert res_search.quota_used == 100
    assert res_search.error is not None
    assert res_search.error.kind == "BLOCKED"
    assert res_search.error.retryable is False

    # 200-OK HTML block page on commentThreads.list
    def handler(req: httpx.Request) -> httpx.Response:
        if "/search" in str(req.url):
            return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
        return httpx.Response(200, text=block_html, headers={"content-type": "text/html"})

    client_comments = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    res_comments = await YouTubeConnector(settings, http_client=client_comments).collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=200,
    )
    await client_comments.aclose()
    assert res_comments.quota_used == 101
    assert len(res_comments.items) == 1
    assert res_comments.error is not None
    assert res_comments.error.kind == "BLOCKED"


async def test_youtube_handles_naive_and_aware_since():
    search_json = (FIXTURES / "youtube/search.json").read_text()
    comments_json = (FIXTURES / "youtube/comments.json").read_text()
    seen_params: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_params.append(dict(req.url.params))
        if "/search" in str(req.url):
            return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
        return httpx.Response(200, text=comments_json, headers={"content-type": "application/json"})

    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")
    # Naive since after video publishedAt (2026-12-08T10:00:00Z) and before comment (2026-12-09T06:00:00Z)
    naive_since = datetime(2026, 12, 8, 12, 0, 0)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    res = await YouTubeConnector(settings, http_client=client).collect(
        Query(watch_id="w1", text="app", lang="vi", market="vn", since=naive_since),
        budget=105,
    )
    await client.aclose()

    assert res.error is None
    assert seen_params[0]["publishedAfter"] == "2026-12-08T12:00:00Z"
    assert res.newest_seen == datetime(2026, 12, 9, 6, 0, 0, tzinfo=timezone.utc)
    assert len(res.items) == 2

    # Aware since at/after comment publishedAt filters out comment
    aware_since = datetime(2026, 12, 9, 6, 0, 0, tzinfo=timezone.utc)
    client2 = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    res2 = await YouTubeConnector(settings, http_client=client2).collect(
        Query(watch_id="w1", text="app", lang="vi", market="vn", since=aware_since),
        budget=105,
    )
    await client2.aclose()
    assert res2.error is None
    assert [i.kind for i in res2.items] == ["video"]


async def test_youtube_missing_key_and_comments_disabled():
    unconfigured = YouTubeConnector(Settings(_env_file=None))
    assert unconfigured.is_configured(Settings(_env_file=None)) is False
    res_auth = await unconfigured.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=200,
    )
    assert res_auth.error is not None
    assert res_auth.error.kind == "AUTH"
    assert res_auth.quota_used == 0

    search_json = (FIXTURES / "youtube/search.json").read_text()
    disabled_body = {"error": {"errors": [{"reason": "commentsDisabled"}]}}

    def handler(req: httpx.Request) -> httpx.Response:
        if "/search" in str(req.url):
            return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
        return httpx.Response(403, json=disabled_body)

    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    res = await YouTubeConnector(settings, http_client=client).collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=200,
    )
    await client.aclose()
    assert res.error is None
    assert res.quota_used == 101
    assert len(res.items) == 1
    assert res.items[0].kind == "video"


async def test_youtube_comments_classifies_429_401_and_403_html_block_page():
    search_json = (FIXTURES / "youtube/search.json").read_text()
    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")

    async def _run_comment_status(resp: httpx.Response):
        def handler(req: httpx.Request) -> httpx.Response:
            if "/search" in str(req.url):
                return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
            return resp

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        res = await YouTubeConnector(settings, http_client=client).collect(
            Query(watch_id="w1", text="budget", lang="en", market="us"),
            budget=200,
        )
        await client.aclose()
        return res

    res_429 = await _run_comment_status(httpx.Response(429, json={"error": {"message": "rate limit"}}))
    assert res_429.quota_used == 101
    assert len(res_429.items) == 1
    assert res_429.error is not None
    assert res_429.error.kind == "RATE_LIMITED"
    assert res_429.error.retryable is True

    res_401 = await _run_comment_status(httpx.Response(401, json={"error": {"message": "invalid key"}}))
    assert res_401.quota_used == 101
    assert res_401.error is not None
    assert res_401.error.kind == "AUTH"
    assert res_401.error.retryable is False

    res_403_html = await _run_comment_status(
        httpx.Response(
            403,
            text="<html><body>Access denied by proxy</body></html>",
            headers={"content-type": "text/html"},
        )
    )
    assert res_403_html.quota_used == 101
    assert res_403_html.error is not None
    assert res_403_html.error.kind == "BLOCKED"
    assert res_403_html.error.retryable is False

    res_403_auth = await _run_comment_status(
        httpx.Response(403, json={"error": {"errors": [{"reason": "forbidden"}]}})
    )
    assert res_403_auth.quota_used == 101
    assert res_403_auth.error is not None
    assert res_403_auth.error.kind == "AUTH"
    assert res_403_auth.error.retryable is False
