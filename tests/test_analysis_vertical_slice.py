"""Unit tests for the vertical-slice discovery analysis, Google Trends verifier, and report generator."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from analysis.cluster import build_competitor_profiles, cluster_pain_signals
from analysis.competitor_intel import analyze_competitors
from analysis.filter import extract_pain_signals
from analysis.google_trends import fetch_google_trend, parse_trends_timeseries
from analysis.report import render_discovery_report
from analysis.scoring import score_cluster
from analysis.user_research import analyze_user_research
from app.config.settings import Settings
from persistence.models.corpus import ItemDoc, WatchDoc, WatchKeywords


def _item(
    *,
    pid: str,
    platform: str,
    market: str,
    lang: str,
    kind: str,
    text: str,
    author_hash: str,
    rating: int | None = None,
    parent_id: str | None = None,
    content_hash: str | None = None,
) -> ItemDoc:
    eng = {"rating": rating} if rating is not None else {"likes": 5}
    return ItemDoc(
        id=pid,
        platform=platform,
        platform_item_id=pid,
        kind=kind,  # type: ignore[arg-type]
        parent_id=parent_id,
        url=f"https://example.com/{platform}/{pid}",
        title="",
        text=text,
        lang=lang,
        market=market,  # type: ignore[arg-type]
        author_hash=author_hash,
        published_at=datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc),
        engagement=eng,
        watch_ids=["w1"],
        content_hash=content_hash or f"hash-{pid}",
    )


def test_filter_cluster_score_and_render_with_author_cap_and_reliability_audit():
    # 5 posts from the SAME noisy author should be capped at 3 per cluster
    items = [
        _item(
            pid=f"spam-{i}",
            platform="app_store",
            market="vn",
            lang="vi",
            kind="review",
            text=f"App quảng cáo quá nhiều và bắt trả phí gói pro quá đắt #{i}",
            author_hash="noisy_author_1",
            rating=1,
            parent_id="app1",
        )
        for i in range(5)
    ] + [
        _item(
            pid="gp-1",
            platform="google_play",
            market="us",
            lang="en",
            kind="review",
            text="Too many ads and expensive subscription paywall, I would pay for a one-time purchase!",
            author_hash="user_2",
            rating=2,
            parent_id="app2",
        ),
        _item(
            pid="hn-1",
            platform="hackernews",
            market="us",
            lang="en",
            kind="comment",
            text="Every expense tracker app forces an expensive monthly subscription just to export CSV.",
            author_hash="user_3",
        ),
        _item(
            pid="v2-1",
            platform="v2ex",
            market="cn",
            lang="zh",
            kind="comment",
            text="现在的记账软件广告太多而且订阅太贵，有没有买断制离线记账 App？",
            author_hash="user_4",
        ),
        ItemDoc(
            id="app1",
            platform="app_store",
            platform_item_id="app1",
            kind="app_listing",
            url="https://apps.apple.com/vn/app/id1",
            title="Money App VN",
            text="Expense app",
            lang="vi",
            market="vn",
            engagement={"rating": 3.5, "rating_count": 1200},
            watch_ids=["w1"],
            content_hash="h-app1",
            meta={"price": 0, "currency": "VND", "updated_at": "2025-08-01"},
        ),
    ]

    signals = extract_pain_signals(
        items
        + [
            _item(
                pid="gp-5star",
                platform="google_play",
                market="us",
                lang="en",
                kind="review",
                text="Love this app! Minimal ads and I happily paid for pro!",
                author_hash="happy_user",
                rating=5,
                parent_id="app2",
            )
        ]
    )
    assert len(signals) == 8
    assert all(s.item_id != "gp-5star" for s in signals)

    clusters = cluster_pain_signals(signals)
    paywall = next(c for c in clusters if c.slug == "paywall-ads-pricing")
    # 5 from noisy_author_1 capped to 3 + 3 distinct others = 6 capped mentions, 4 unique authors
    assert paywall.capped_mentions == 6
    assert paywall.unique_authors == 4
    assert paywall.wtp_explicit_count >= 2
    assert len(paywall.platforms) == 4

    comps = build_competitor_profiles(items)
    assert len(comps) == 1
    assert comps[0].low_star_reviews_collected == 5

    trend_sample = parse_trends_timeseries(
        "free expense tracker app",
        "US",
        {
            "interest_over_time": {
                "timeline_data": [
                    {"values": [{"extracted_value": v}]}
                    for v in ([40] * 13 + [55] * 13)
                ]
            }
        },
    )
    assert trend_sample.direction == "rising"
    assert trend_sample.momentum_pct == 37.5

    opp = score_cluster(paywall, comps, [trend_sample], extraction_mode="heuristic_lexicon")
    assert opp.total_score > 50
    assert opp.reliability is not None
    assert any("Google Trends" in ch for ch in opp.reliability.passed_checks)

    watch = WatchDoc(
        id="w1",
        slug="personal-finance",
        name="Personal Finance Apps",
        markets=["vn", "us", "cn"],
        keywords=WatchKeywords(vi=["quản lý chi tiêu"], en=["expense tracker app"], zh=["记账 app"]),
    )
    landscape = analyze_competitors(items)
    assert len(landscape.teardowns) == 1
    assert landscape.teardowns[0].capabilities["fair_pricing"].status == "broken"

    user_res = analyze_user_research(
        items
        + [
            _item(
                pid="wish-1",
                platform="app_store",
                market="vn",
                lang="vi",
                kind="review",
                text="Mong app thêm tính năng đồng bộ Google Drive và xuất Excel không lỗi font!",
                author_hash="wish_user",
                rating=3,
                parent_id="app1",
            ),
            _item(
                pid="sw-1",
                platform="hackernews",
                market="us",
                lang="en",
                kind="comment",
                text="I switched from Spendee back to a local spreadsheet because of the subscription paywall.",
                author_hash="switch_user",
            ),
        ]
    )
    assert user_res.total_wishes_found >= 1
    assert user_res.total_switch_stories >= 1
    assert len(user_res.personas) >= 1

    md = render_discovery_report(
        watch,
        items,
        len(signals),
        [opp],
        comps,
        generated_at=datetime(2026, 12, 10, 13, 30, tzinfo=timezone.utc),
        extraction_mode="heuristic_lexicon",
        competitive_landscape=landscape,
        user_research=user_res,
    )
    assert "## 2. Nghiên cứu Người dùng" in md
    assert "## 3. Nghiên cứu Đối thủ" in md
    assert "## 4. Khoảng trống Cạnh tranh" in md
    assert "## 5. Bảng xếp hạng Cơ hội" in md
    assert "Google Trends" in md
    assert "Kiểm toán độ tin cậy" in md
    assert "https://example.com/" in md


async def test_fetch_google_trend_handles_missing_key_and_live_mock():
    res_missing = await fetch_google_trend(
        "expense tracker", "US", Settings(_env_file=None, SERPAPI_API_KEY=None)
    )
    assert res_missing.direction == "unknown"
    assert res_missing.error is not None

    payload = {
        "interest_over_time": {
            "timeline_data": [{"values": [{"extracted_value": 50}]} for _ in range(26)]
        }
    }
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload))
    )
    res_ok = await fetch_google_trend(
        "expense tracker",
        "US",
        Settings(_env_file=None, SERPAPI_API_KEY="serp-test"),
        http_client=client,
    )
    await client.aclose()
    assert res_ok.direction == "steady"
    assert res_ok.avg_interest == 50.0
    assert res_ok.momentum_pct == 0.0
