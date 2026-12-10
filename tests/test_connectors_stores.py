from datetime import datetime, timezone
import json
from pathlib import Path

import httpx

from app.config.settings import Settings
from connectors.app_store import AppStoreConnector
from connectors.base import Query
from connectors.google_play import GooglePlayConnector

FIXTURES = Path(__file__).parent / "fixtures"


async def test_app_store_collects_listing_and_reviews_with_parent_id():
    search_json = (FIXTURES / "app_store/search.json").read_text()
    reviews_json = (FIXTURES / "app_store/reviews.json").read_text()
    review_pages_hit: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "itunes.apple.com/search" in url:
            return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
        review_pages_hit.append(url)
        if "page=1/" in url:
            return httpx.Response(200, text=reviews_json, headers={"content-type": "application/json"})
        return httpx.Response(200, json={"feed": {}}, headers={"content-type": "application/json"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = AppStoreConnector(Settings(_env_file=None), http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="quản lý chi tiêu", lang="vi", market="vn", limit=50),
        budget=50,
    )
    await client.aclose()

    assert res.error is None
    listings = [i for i in res.items if i.kind == "app_listing"]
    reviews = [i for i in res.items if i.kind == "review"]
    assert len(listings) == 1
    assert listings[0].platform_item_id == "555123"
    assert listings[0].meta["developer"] == "Acme Co"
    assert len(reviews) == 1
    assert reviews[0].parent_id == "555123"
    assert reviews[0].engagement["rating"] == 2
    assert any("/vn/rss/customerreviews/" in u for u in review_pages_hit)


async def test_app_store_seed_app_skips_search_and_fetches_reviews():
    reviews_json = (FIXTURES / "app_store/reviews.json").read_text()
    urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        urls.append(str(req.url))
        if "page=1/" in str(req.url):
            return httpx.Response(200, text=reviews_json, headers={"content-type": "application/json"})
        return httpx.Response(200, json={"feed": {}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = AppStoreConnector(Settings(_env_file=None), http_client=client)
    res = await conn.collect(
        Query(
            watch_id="w1",
            text="seed:555123:vn",
            lang="vi",
            market="vn",
            extra={"seed_app_id": "555123", "seed_country": "vn"},
        ),
        budget=50,
    )
    await client.aclose()

    assert res.error is None
    assert not any("/search" in u for u in urls)
    assert len(res.items) == 1
    assert res.items[0].platform_item_id == "rev-1"


async def test_google_play_collects_listings_and_reviews():
    search_data = json.loads((FIXTURES / "google_play/search.json").read_text())
    rev_raw = json.loads((FIXTURES / "google_play/reviews.json").read_text())
    for r in rev_raw:
        r["at"] = datetime.fromisoformat(r["at"])

    conn = GooglePlayConnector(
        Settings(_env_file=None),
        search_fn=lambda q, **kw: search_data,
        reviews_fn=lambda app_id, **kw: (rev_raw, None),
    )
    res = await conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us", limit=50),
        budget=50,
    )

    assert res.error is None
    assert len(res.items) == 2
    listing = next(i for i in res.items if i.kind == "app_listing")
    review = next(i for i in res.items if i.kind == "review")
    assert listing.platform_item_id == "com.acme.budget"
    assert review.parent_id == "com.acme.budget"
    assert review.engagement == {"rating": 1, "likes": 9}


async def test_app_store_respects_budget_and_handles_invalid_json_and_4xx():
    called = False

    def no_call_handler(req: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    zero_client = httpx.AsyncClient(transport=httpx.MockTransport(no_call_handler))
    zero_conn = AppStoreConnector(Settings(_env_file=None), http_client=zero_client)
    zero_res = await zero_conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=0,
    )
    await zero_client.aclose()
    assert not called
    assert zero_res.quota_used == 0
    assert zero_res.error is not None
    assert zero_res.error.kind == "QUOTA_EXHAUSTED"
    assert zero_res.error.retryable is False

    # budget=1 performs search only and stops before review RSS calls
    search_json = (FIXTURES / "app_store/search.json").read_text()
    seen_urls: list[str] = []

    def budget_one_handler(req: httpx.Request) -> httpx.Response:
        seen_urls.append(str(req.url))
        return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})

    b1_client = httpx.AsyncClient(transport=httpx.MockTransport(budget_one_handler))
    b1_conn = AppStoreConnector(Settings(_env_file=None), http_client=b1_client)
    b1_res = await b1_conn.collect(
        Query(watch_id="w1", text="budget", lang="vi", market="vn"),
        budget=1,
    )
    await b1_client.aclose()
    assert b1_res.error is None
    assert b1_res.quota_used == 1
    assert len(seen_urls) == 1
    assert len(b1_res.items) == 1

    # Search invalid JSON -> TRANSIENT (never raises)
    bad_json_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text="{truncated", headers={"content-type": "application/json"})
        )
    )
    bad_json_conn = AppStoreConnector(Settings(_env_file=None), http_client=bad_json_client)
    bad_json_res = await bad_json_conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=10,
    )
    await bad_json_client.aclose()
    assert bad_json_res.error is not None
    assert bad_json_res.error.kind == "TRANSIENT"
    assert bad_json_res.error.retryable is True

    # Review RSS invalid JSON -> TRANSIENT (never raises)
    rev_bad_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text="not-json", headers={"content-type": "application/json"})
        )
    )
    rev_bad_conn = AppStoreConnector(Settings(_env_file=None), http_client=rev_bad_client)
    rev_bad_res = await rev_bad_conn.collect(
        Query(
            watch_id="w1",
            text="seed:555123:vn",
            lang="vi",
            market="vn",
            extra={"seed_app_id": "555123", "seed_country": "vn"},
        ),
        budget=10,
    )
    await rev_bad_client.aclose()
    assert rev_bad_res.error is not None
    assert rev_bad_res.error.kind == "TRANSIENT"
    assert rev_bad_res.error.retryable is True

    # Review RSS 400 fallback -> BAD_QUERY (never raises)
    rev_400_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(400, text="Bad Request", headers={"content-type": "text/plain"})
        )
    )
    rev_400_conn = AppStoreConnector(Settings(_env_file=None), http_client=rev_400_client)
    rev_400_res = await rev_400_conn.collect(
        Query(
            watch_id="w1",
            text="seed:555123:vn",
            lang="vi",
            market="vn",
            extra={"seed_app_id": "555123", "seed_country": "vn"},
        ),
        budget=10,
    )
    await rev_400_client.aclose()
    assert rev_400_res.error is not None
    assert rev_400_res.error.kind == "BAD_QUERY"
    assert rev_400_res.error.retryable is False


async def test_google_play_respects_budget_and_classifies_errors():
    called = False

    def no_call_search(q, **kw):
        nonlocal called
        called = True
        return []

    zero_conn = GooglePlayConnector(
        Settings(_env_file=None),
        search_fn=no_call_search,
        reviews_fn=lambda app_id, **kw: ([], None),
    )
    zero_res = await zero_conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=0,
    )
    assert not called
    assert zero_res.quota_used == 0
    assert zero_res.error is not None
    assert zero_res.error.kind == "QUOTA_EXHAUSTED"
    assert zero_res.error.retryable is False

    # budget=1 stops after search before calling reviews_fn
    search_data = json.loads((FIXTURES / "google_play/search.json").read_text())
    reviews_called = False

    def fail_if_reviews_called(app_id, **kw):
        nonlocal reviews_called
        reviews_called = True
        return ([], None)

    b1_conn = GooglePlayConnector(
        Settings(_env_file=None),
        search_fn=lambda q, **kw: search_data,
        reviews_fn=fail_if_reviews_called,
    )
    b1_res = await b1_conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=1,
    )
    assert not reviews_called
    assert b1_res.error is None
    assert b1_res.quota_used == 1
    assert len(b1_res.items) == 1

    # 429 in exception -> RATE_LIMITED
    def rate_limit_search(q, **kw):
        raise RuntimeError("HTTP 429 Too Many Requests")

    rl_conn = GooglePlayConnector(
        Settings(_env_file=None),
        search_fn=rate_limit_search,
        reviews_fn=lambda app_id, **kw: ([], None),
    )
    rl_res = await rl_conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=5,
    )
    assert rl_res.error is not None
    assert rl_res.error.kind == "RATE_LIMITED"
    assert rl_res.error.retryable is True


async def test_app_store_handles_list_link_non_dict_fields_block_429_and_incremental():
    # Non-dict / list RSS nested fields (e.g., link as a list) must not raise AttributeError
    rss_with_list_link = {
        "feed": {
            "entry": [
                {
                    "id": {"label": "rev-list-link"},
                    "author": {"name": "not-a-dict"},
                    "im:rating": {"label": "4"},
                    "title": {"label": "Good"},
                    "content": {"label": "Works well"},
                    "updated": {"label": "2026-12-10T10:00:00+00:00"},
                    "link": [
                        {"attributes": {"rel": "alternate", "href": "https://apps.apple.com/vn/review/1"}}
                    ],
                },
                {
                    "id": "not-a-dict",
                    "title": ["unexpected"],
                },
            ]
        }
    }
    list_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                200,
                json=rss_with_list_link if "page=1/" in str(r.url) else {"feed": {}},
                headers={"content-type": "application/json"},
            )
        )
    )
    list_conn = AppStoreConnector(Settings(_env_file=None), http_client=list_client)
    list_res = await list_conn.collect(
        Query(
            watch_id="w1",
            text="seed:555123:vn",
            lang="vi",
            market="vn",
            extra={"seed_app_id": "555123", "seed_country": "vn"},
        ),
        budget=10,
    )
    await list_client.aclose()
    assert list_res.error is None
    assert len(list_res.items) == 1
    assert list_res.items[0].platform_item_id == "rev-list-link"
    assert list_res.items[0].url == "https://apps.apple.com/vn/review/1"
    assert list_res.items[0].author_raw is None

    # 200-OK HTML block/CAPTCHA page -> BLOCKED
    blk_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                200,
                text="<html>Just a moment... cf-browser-verification</html>",
                headers={"content-type": "text/html"},
            )
        )
    )
    blk_conn = AppStoreConnector(Settings(_env_file=None), http_client=blk_client)
    blk_res = await blk_conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=10,
    )
    await blk_client.aclose()
    assert blk_res.error is not None
    assert blk_res.error.kind == "BLOCKED"
    assert blk_res.error.retryable is False

    # 429 -> RATE_LIMITED
    rl_client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(429, text="Too Many Requests"))
    )
    rl_conn = AppStoreConnector(Settings(_env_file=None), http_client=rl_client)
    rl_res = await rl_conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=10,
    )
    await rl_client.aclose()
    assert rl_res.error is not None
    assert rl_res.error.kind == "RATE_LIMITED"
    assert rl_res.error.retryable is True

    # Incremental stopping on last_seen_ids and since
    inc_feed = {
        "feed": {
            "entry": [
                {
                    "id": {"label": "rev-new"},
                    "im:rating": {"label": "5"},
                    "title": {"label": "New"},
                    "content": {"label": "Fresh review"},
                    "updated": {"label": "2026-12-10T10:00:00+00:00"},
                },
                {
                    "id": {"label": "rev-seen"},
                    "im:rating": {"label": "3"},
                    "title": {"label": "Seen"},
                    "content": {"label": "Already seen"},
                    "updated": {"label": "2026-12-10T09:00:00+00:00"},
                },
            ]
        }
    }
    pages_hit: list[str] = []

    def inc_handler(req: httpx.Request) -> httpx.Response:
        pages_hit.append(str(req.url))
        return httpx.Response(200, json=inc_feed, headers={"content-type": "application/json"})

    inc_client = httpx.AsyncClient(transport=httpx.MockTransport(inc_handler))
    inc_conn = AppStoreConnector(Settings(_env_file=None), http_client=inc_client)
    inc_res = await inc_conn.collect(
        Query(
            watch_id="w1",
            text="seed:555123:vn",
            lang="vi",
            market="vn",
            last_seen_ids=["rev-seen"],
            extra={"seed_app_id": "555123", "seed_country": "vn"},
        ),
        budget=10,
    )
    await inc_client.aclose()
    assert inc_res.error is None
    assert len(pages_hit) == 1
    assert [i.platform_item_id for i in inc_res.items] == ["rev-new"]

    # Incremental stopping on since
    since_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json=inc_feed, headers={"content-type": "application/json"})
        )
    )
    since_conn = AppStoreConnector(Settings(_env_file=None), http_client=since_client)
    since_res = await since_conn.collect(
        Query(
            watch_id="w1",
            text="seed:555123:vn",
            lang="vi",
            market="vn",
            since=datetime(2026, 12, 10, 9, 30, tzinfo=timezone.utc),
            extra={"seed_app_id": "555123", "seed_country": "vn"},
        ),
        budget=10,
    )
    await since_client.aclose()
    assert since_res.error is None
    assert [i.platform_item_id for i in since_res.items] == ["rev-new"]


async def test_google_play_seed_blocked_transient_and_incremental():
    # seed_app_id skips search_fn and fetches reviews directly
    search_called = False

    def fail_search(q, **kw):
        nonlocal search_called
        search_called = True
        return []

    rev_raw = json.loads((FIXTURES / "google_play/reviews.json").read_text())
    for r in rev_raw:
        r["at"] = datetime.fromisoformat(r["at"])

    seed_conn = GooglePlayConnector(
        Settings(_env_file=None),
        search_fn=fail_search,
        reviews_fn=lambda app_id, **kw: (rev_raw, None),
    )
    seed_res = await seed_conn.collect(
        Query(
            watch_id="w1",
            text="seed:com.acme.budget:vn",
            lang="vi",
            market="vn",
            extra={"seed_app_id": "com.acme.budget", "seed_country": "vn"},
        ),
        budget=10,
    )
    assert not search_called
    assert seed_res.error is None
    assert len(seed_res.items) == 1
    assert seed_res.items[0].platform_item_id == "gp-rev-1"

    # Block signals (403, captcha, blocked, unusual traffic) -> BLOCKED (retryable=False)
    for err_msg in (
        "HTTP 403 Forbidden",
        "CAPTCHA challenge required",
        "Request blocked by Play Store",
        "Unusual traffic from your computer network",
    ):
        blk_conn = GooglePlayConnector(
            Settings(_env_file=None),
            search_fn=lambda q, msg=err_msg, **kw: (_ for _ in ()).throw(RuntimeError(msg)),
            reviews_fn=lambda app_id, **kw: ([], None),
        )
        blk_res = await blk_conn.collect(
            Query(watch_id="w1", text="budget", lang="en", market="us"),
            budget=5,
        )
        assert blk_res.error is not None
        assert blk_res.error.kind == "BLOCKED"
        assert blk_res.error.retryable is False

    # Generic scraper exception -> TRANSIENT (retryable=True)
    tr_conn = GooglePlayConnector(
        Settings(_env_file=None),
        search_fn=lambda q, **kw: (_ for _ in ()).throw(RuntimeError("Connection timed out")),
        reviews_fn=lambda app_id, **kw: ([], None),
    )
    tr_res = await tr_conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=5,
    )
    assert tr_res.error is not None
    assert tr_res.error.kind == "TRANSIENT"
    assert tr_res.error.retryable is True

    # Incremental stopping on last_seen_ids and since
    revs = [
        {
            "reviewId": "gp-new",
            "userName": "A",
            "content": "New",
            "score": 5,
            "thumbsUpCount": 1,
            "at": datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
        },
        {
            "reviewId": "gp-seen",
            "userName": "B",
            "content": "Old",
            "score": 2,
            "thumbsUpCount": 0,
            "at": datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc),
        },
    ]
    inc_conn = GooglePlayConnector(
        Settings(_env_file=None),
        search_fn=lambda q, **kw: [],
        reviews_fn=lambda app_id, **kw: (revs, None),
    )
    seen_res = await inc_conn.collect(
        Query(
            watch_id="w1",
            text="seed:com.acme.budget:us",
            lang="en",
            market="us",
            last_seen_ids=["gp-seen"],
            extra={"seed_app_id": "com.acme.budget", "seed_country": "us"},
        ),
        budget=5,
    )
    assert seen_res.error is None
    assert [i.platform_item_id for i in seen_res.items] == ["gp-new"]

    since_res = await inc_conn.collect(
        Query(
            watch_id="w1",
            text="seed:com.acme.budget:us",
            lang="en",
            market="us",
            since=datetime(2026, 12, 10, 9, 30, tzinfo=timezone.utc),
            extra={"seed_app_id": "com.acme.budget", "seed_country": "us"},
        ),
        budget=5,
    )
    assert since_res.error is None
    assert [i.platform_item_id for i in since_res.items] == ["gp-new"]
