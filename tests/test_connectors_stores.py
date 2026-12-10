from datetime import datetime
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
