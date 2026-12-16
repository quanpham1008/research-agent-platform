"""Unit tests for Part 4: expansion connectors (X, Apify, Reddit, Bilibili), alerts, CLI & API."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient
import httpx

from app.api.jobs import get_jobs_db, get_jobs_repo, get_jobs_settings
from app.api.watches import get_corpus_repo, get_watch_settings
from app.config.settings import Settings
from app.main import app
from collection.alerts import evaluate_and_dispatch_alerts
from connectors.apify import ApifyConnector
from connectors.base import Query
from connectors.bilibili import BilibiliConnector
from connectors.reddit import RedditOAuthConnector
from connectors.registry import build_default_registry
from connectors.x_api import XApiConnector
from jobs.__main__ import build_parser
from persistence.models.corpus import (
    AlertDoc,
    CursorDoc,
    PersistentClusterDoc,
    QuotaUsageDoc,
    WatchDoc,
)


async def test_x_api_connector_parses_tweets_and_handles_errors():
    payload = {
        "data": [
            {
                "id": "1001",
                "text": "Hate paying $15/mo for a simple habit app!",
                "lang": "en",
                "author_id": "u42",
                "created_at": "2026-12-10T08:00:00Z",
                "public_metrics": {"like_count": 12, "reply_count": 3, "retweet_count": 1, "impression_count": 500},
            },
            {
                "id": "1000",
                "text": "Already seen tweet",
                "lang": "en",
            },
        ],
        "meta": {"next_token": "tok_2"},
    }
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
    )
    settings = Settings(_env_file=None, X_BEARER_TOKEN="x-tok")
    conn = XApiConnector(settings, http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="habit app", lang="en", market="us", last_seen_ids=["1000"]),
        budget=50,
    )
    await client.aclose()
    assert res.error is None
    assert len(res.items) == 1
    assert res.items[0].platform_item_id == "1001"
    assert res.next_page_token == "tok_2"
    assert res.quota_used == 2

    # Low budget guard
    res_low = await conn.collect(
        Query(watch_id="w1", text="habit app", lang="en", market="us"), budget=5
    )
    assert res_low.error is not None and res_low.error.kind == "QUOTA_EXHAUSTED"


async def test_apify_connector_parses_dataset_and_handles_402():
    dataset = [
        {
            "id": "fb-1",
            "url": "https://facebook.com/groups/1/posts/1",
            "text": "Có app nào quản lý ca làm không bị quảng cáo không?",
            "author": "userA",
            "likes": 9,
            "comments": 4,
            "createdAt": "2026-12-10T07:00:00Z",
        }
    ]
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json=dataset))
    )
    settings = Settings(
        _env_file=None,
        APIFY_TOKEN="apify-tok",
        APIFY_ACTORS="apify~facebook-groups-scraper",
    )
    conn = ApifyConnector(settings, http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="quản lý ca làm", lang="vi", market="vn"), budget=3
    )
    await client.aclose()
    assert res.error is None
    assert len(res.items) == 1
    assert res.items[0].platform == "apify"
    assert res.quota_used == 1

    client_402 = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(402, text="Payment required"))
    )
    conn_402 = ApifyConnector(settings, http_client=client_402)
    res_402 = await conn_402.collect(
        Query(watch_id="w1", text="test", lang="en", market="us"), budget=3
    )
    await client_402.aclose()
    assert res_402.error is not None and res_402.error.kind == "QUOTA_EXHAUSTED"


async def test_reddit_oauth_connector_caches_token_and_parses_posts():
    token_hits = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal token_hits
        if "access_token" in str(req.url):
            token_hits += 1
            return httpx.Response(200, json={"access_token": "tok123", "expires_in": 3600})
        return httpx.Response(
            200,
            json={
                "data": {
                    "after": "t3_next",
                    "children": [
                        {
                            "data": {
                                "id": "abc1",
                                "title": "Need an offline flashcard app",
                                "selftext": "Anki iOS is clunky, looking for alternatives.",
                                "permalink": "/r/apps/comments/abc1/test/",
                                "author": "alice",
                                "created_utc": 1765350000,
                                "score": 25,
                                "num_comments": 7,
                                "subreddit": "apps",
                            }
                        }
                    ],
                }
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = Settings(
        _env_file=None, REDDIT_CLIENT_ID="cid", REDDIT_CLIENT_SECRET="csec"
    )
    conn = RedditOAuthConnector(settings, http_client=client)
    q = Query(watch_id="w1", text="flashcard app", lang="en", market="us")
    r1 = await conn.collect(q, budget=5)
    r2 = await conn.collect(q, budget=5)
    await client.aclose()

    assert token_hits == 1  # Token cached across calls
    assert r1.error is None and r2.error is None
    assert len(r1.items) == 1
    assert r1.items[0].platform_item_id == "abc1"
    assert r1.next_page_token == "t3_next"


async def test_bilibili_connector_strips_html_and_detects_412_block():
    payload = {
        "code": 0,
        "data": {
            "result": [
                {
                    "bvid": "BV1xx411c7mD",
                    "title": "<em class=\"keyword\">记账</em>软件推荐避坑",
                    "description": "广告太多，求买断制离线记账 App",
                    "mid": 9988,
                    "pubdate": 1765350000,
                    "play": 1200,
                    "review": 45,
                    "favorites": 80,
                }
            ]
        },
    }
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
    )
    settings = Settings(_env_file=None, ENABLE_BILIBILI=True)
    conn = BilibiliConnector(settings, http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="记账软件", lang="zh", market="cn"), budget=5
    )
    await client.aclose()
    assert res.error is None
    assert len(res.items) == 1
    assert res.items[0].title == "记账软件推荐避坑"

    client_block = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"code": -412}))
    )
    conn_block = BilibiliConnector(settings, http_client=client_block)
    res_block = await conn_block.collect(
        Query(watch_id="w1", text="记账软件", lang="zh", market="cn"), budget=5
    )
    await client_block.aclose()
    assert res_block.error is not None and res_block.error.kind == "BLOCKED"


def test_registry_gates_part4_connectors_by_risk_and_keys():
    s_high = Settings(
        _env_file=None,
        MAX_TOS_RISK="high",
        X_BEARER_TOKEN="xt",
        APIFY_TOKEN="at",
        APIFY_ACTORS="apify~test",
        REDDIT_CLIENT_ID="rc",
        REDDIT_CLIENT_SECRET="rs",
        ENABLE_BILIBILI=True,
    )
    reg = build_default_registry(s_high)
    names = set(reg.list_names())
    assert {"x_api", "apify", "reddit", "bilibili"}.issubset(names)
    # Paid/high-risk opt-in connectors should NOT be enabled by default on new watches
    defaults = set(reg.default_sources_for_markets(["us", "vn", "cn"]))
    assert not (defaults & {"x_api", "apify", "reddit", "github"})
    assert "bilibili" in defaults


async def test_alert_evaluator_creates_deduped_alerts_and_delivers_webhooks():
    from pymongo.errors import DuplicateKeyError

    class _AlertFakeColl:
        def __init__(self, docs=None, unique_key=None):
            self.docs = list(docs or [])
            self.unique_key = unique_key

        def find(self, flt):
            from tests.test_part3_deep_dive_mcp import _FakeAsyncCursor

            matched = []
            for d in self.docs:
                ok = True
                for k, v in flt.items():
                    val = d.get(k)
                    if isinstance(v, dict):
                        if "$gt" in v and (val is None or val <= v["$gt"]):
                            ok = False
                        if "$in" in v and val not in v["$in"]:
                            ok = False
                    elif val != v:
                        ok = False
                if ok:
                    matched.append(d)
            return _FakeAsyncCursor(matched)

        async def find_one(self, flt):
            async for d in self.find(flt):
                return d
            return None

        async def insert_one(self, doc):
            if self.unique_key:
                for existing in self.docs:
                    if existing.get(self.unique_key) == doc.get(self.unique_key):
                        raise DuplicateKeyError("dup")
            d = dict(doc)
            d.setdefault("_id", f"id-{len(self.docs)+1}")
            self.docs.append(d)
            return type("Res", (), {"inserted_id": d["_id"]})()

        async def update_one(self, flt, upd, upsert=False):
            for d in self.docs:
                if all(d.get(k) == v for k, v in flt.items()):
                    d.update(upd.get("$set", {}))

    now = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
    fake_db = type("DB", (), {})()
    fake_db.watches = _AlertFakeColl(
        [WatchDoc(id="w1", slug="finance", name="Finance", active=True).model_dump(by_alias=True)]
    )
    fake_db.pain_clusters = _AlertFakeColl(
        [
            PersistentClusterDoc(
                id="c1",
                watch_slug="finance",
                cluster_slug="paywall",
                title="Paywall fatigue",
                latest_score=78.0,
                latest_verdict="BUILD",
                weeks_active=3,
                trend_status="rising",
                growth_pct=42.0,
                total_mentions=30,
                unique_authors=20,
                platforms=["app_store", "hackernews"],
            ).model_dump(by_alias=True)
        ]
    )
    fake_db.cursors = _AlertFakeColl(
        [
            CursorDoc(
                id="cur1",
                watch_id="w1",
                connector="google_play",
                query_key="qk1",
                consecutive_failures=5,
                paused_until=now + timedelta(days=3),
            ).model_dump(by_alias=True)
        ]
    )
    fake_db.quota_usage = _AlertFakeColl(
        [
            QuotaUsageDoc(
                id="q1",
                connector="youtube",
                period="2026-12-16",
                units_used=9500,
                calls=100,
                exhausted=False,
            ).model_dump(by_alias=True)
        ]
    )
    fake_db.alerts = _AlertFakeColl(unique_key="alert_key")

    delivered_urls: list[str] = []

    def delivery_handler(req: httpx.Request) -> httpx.Response:
        delivered_urls.append(str(req.url))
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(delivery_handler))
    settings = Settings(
        _env_file=None,
        YOUTUBE_API_KEY="yt-key",
        ALERT_WEBHOOK_URL="https://hooks.example.com/alert",
        TELEGRAM_BOT_TOKEN="bot123",
        TELEGRAM_CHAT_ID="999",
        ALERT_MIN_SCORE=70.0,
    )

    first = await evaluate_and_dispatch_alerts(
        settings, fake_db, now=now, http_client=client  # type: ignore[arg-type]
    )
    second = await evaluate_and_dispatch_alerts(
        settings, fake_db, now=now, http_client=client  # type: ignore[arg-type]
    )
    await client.aclose()

    kinds = {a.kind for a in first}
    assert kinds == {"opportunity_build", "cluster_rising", "connector_paused", "quota_warning"}
    assert all(set(a.delivered_channels) == {"webhook", "telegram"} for a in first)
    assert len(second) == 0  # Deduplicated: no repeat spam


def test_cli_parser_supports_all_part2_to_part4_commands():
    parser = build_parser()
    assert parser.parse_args(["analyze", "--no-llm", "--no-alerts"]).command == "analyze"
    dd = parser.parse_args(["deep-dive", "--watch", "finance", "--cluster", "paywall"])
    assert dd.command == "deep-dive" and dd.watch == "finance" and dd.cluster == "paywall"
    sc = parser.parse_args(["scout", "--mode", "broad"])
    assert sc.command == "scout" and sc.mode == "broad"
    cl = parser.parse_args(["cleanup", "--retention-days", "90"])
    assert cl.command == "cleanup" and cl.retention_days == 90
    al = parser.parse_args(["alerts", "--watch", "finance"])
    assert al.command == "alerts" and al.watch == "finance"


def test_new_api_endpoints_for_analyze_cleanup_alerts_and_opportunities(monkeypatch):
    import app.api.jobs as jobs_api

    class _MiniRepo:
        def __init__(self) -> None:
            self.db = None
            self.watch = WatchDoc(id="w1", slug="finance", name="Finance")
            self.alert = AlertDoc(
                id="507f1f77bcf86cd799439011",
                alert_key="k1",
                kind="opportunity_build",
                severity="high",
                watch_slug="finance",
                title="BUILD",
                message="msg",
            )

        async def get_watch_by_slug(self, slug: str):
            return self.watch if slug == "finance" else None

        async def list_persistent_clusters(self, slug: str, *, min_score=0.0, limit=20):
            return [
                PersistentClusterDoc(
                    id="c1",
                    watch_slug=slug,
                    cluster_slug="paywall",
                    title="Paywall",
                    latest_score=75.0,
                    latest_verdict="BUILD",
                )
            ]

        async def list_alerts(self, **kwargs):
            return [self.alert]

        async def acknowledge_alert(self, alert_id: str):
            if alert_id != self.alert.id:
                return None
            self.alert.acknowledged = True
            return self.alert

    called: list[str] = []

    async def fake_analyze(*args, **kwargs):
        called.append("analyze")

    async def fake_cleanup(*args, **kwargs):
        called.append("cleanup")
        return 0, None

    repo = _MiniRepo()
    monkeypatch.setattr(jobs_api, "_run_analyze_job", fake_analyze)
    monkeypatch.setattr(jobs_api, "run_retention_cleanup", fake_cleanup)

    app.dependency_overrides[get_jobs_repo] = lambda: repo
    app.dependency_overrides[get_jobs_db] = lambda: object()
    app.dependency_overrides[get_jobs_settings] = lambda: Settings(_env_file=None)
    app.dependency_overrides[get_corpus_repo] = lambda: repo
    app.dependency_overrides[get_watch_settings] = lambda: Settings(_env_file=None)
    try:
        client = TestClient(app)
        assert client.post("/api/jobs/analyze?watch=finance").status_code == 202
        assert client.post("/api/jobs/analyze?watch=missing").status_code == 404
        assert client.post("/api/jobs/cleanup?older_than_days=180").status_code == 202
        assert called == ["analyze", "cleanup"]

        opps_resp = client.get("/api/watches/finance/opportunities")
        assert opps_resp.status_code == 200
        assert opps_resp.json()[0]["cluster_slug"] == "paywall"

        alerts_resp = client.get("/api/alerts")
        assert alerts_resp.status_code == 200
        assert len(alerts_resp.json()) == 1

        ack_resp = client.post(f"/api/alerts/{repo.alert.id}/ack")
        assert ack_resp.status_code == 200
        assert ack_resp.json()["acknowledged"] is True
    finally:
        app.dependency_overrides.clear()
