"""Unit tests for Task 3: Downstream MCP contracts (viral hook bank, SEO brief, portfolio health)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

import pytest

from analysis.hook_bank import (
    build_seo_brief,
    build_viral_hook_bank,
    classify_viral_axis,
)
from app.config.settings import Settings
from mcp_server.server import ResearchMCPService, build_mcp_server, create_mcp_server
from persistence.models.corpus import (
    ExtractedPainDoc,
    ItemDoc,
    PersistentClusterDoc,
    WatchDoc,
)
from persistence.models.studio_governance import FinopsSnapshotDoc


def test_classifies_quotes_into_4_viral_axes_and_drops_unverified_quotes():
    assert (
        classify_viral_axis("Mình hay overthinking muốn hiểu bản thân qua tarot")
        == "identity_mirror"
    )
    assert (
        classify_viral_axis("1 giờ sáng mất ngủ lo âu quá không ngủ được")
        == "acute_pain_relief"
    )
    assert (
        classify_viral_axis("App này thu phí 1 triệu đắt quá cần tool miễn phí nhanh hơn")
        == "utility_shortcut"
    )
    assert (
        classify_viral_axis("Muốn nuôi thú cưng nhắc bạn bè uống nước cùng nhau")
        == "social_bond"
    )

    bank = build_viral_hook_bank(
        watch_slug="vn-healing-wellness",
        cluster_slug="tarot-overthinking",
        market="vn",
        quotes_with_sources=[
            {
                "quote": "Mới mở app lên là ép mua gói trả phí",
                "source_text": "Thật sự chán, Mới mở app lên là ép mua gói trả phí luôn rồi.",
                "source_url": "https://apps.apple.com/vn/1",
                "platform": "app_store",
            },
            {
                "quote": "Hallucinated fake quote not in source",
                "source_text": "Completely unrelated review text about battery drain.",
                "source_url": "https://apps.apple.com/vn/2",
                "platform": "app_store",
            },
        ],
        competitors=[
            {
                "app_name": "Tu Vi 2027",
                "rating": 4.5,
                "top_complaint_quote": "Quảng cáo quá nhiều",
            }
        ],
    )
    all_exported = [q for axis_list in bank["axes"].values() for q in axis_list]
    assert len(all_exported) == 1
    assert all_exported[0]["quote"] == "Mới mở app lên là ép mua gói trả phí"
    assert "threads_vn" in bank["recommended_channels"]
    assert bank["competitor_weaknesses"] == [
        {
            "app_name": "Tu Vi 2027",
            "rating": 4.5,
            "top_complaint_quote": "Quảng cáo quá nhiều",
        }
    ]


def test_classify_viral_axis_multilingual_and_channel_mapping():
    assert classify_viral_axis("Always overthinking my MBTI personality and astrology chart") == "identity_mirror"
    assert classify_viral_axis("3am panic and insomnia, I cannot sleep at all") == "acute_pain_relief"
    assert classify_viral_axis("Expensive subscription paywall, need a faster free tool") == "utility_shortcut"
    assert classify_viral_axis("Want to raise a virtual pet together with my friends") == "social_bond"

    assert classify_viral_axis("经常内耗想通过塔罗了解自己") == "identity_mirror"
    assert classify_viral_axis("凌晨三点失眠焦虑睡不着") == "acute_pain_relief"
    assert classify_viral_axis("收费太贵广告太多想要免费工具") == "utility_shortcut"
    assert classify_viral_axis("想和朋友一起养宠物互相陪伴") == "social_bond"

    cn_bank = build_viral_hook_bank(
        watch_slug="cn-healing",
        cluster_slug="tarot",
        market="cn",
        quotes_with_sources=[],
        competitors=[],
    )
    assert cn_bank["recommended_channels"] == ["douyin", "xiaohongshu", "bilibili"]

    us_bank = build_viral_hook_bank(
        watch_slug="us-healing",
        cluster_slug="tarot",
        market="us",
        quotes_with_sources=[],
        competitors=[],
    )
    assert us_bank["recommended_channels"] == ["tiktok", "reels", "yt_shorts"]


def test_build_seo_brief_includes_trends_competitor_gaps_and_drops_unverified_quotes():
    brief = build_seo_brief(
        watch_slug="vn-healing-wellness",
        cluster_slug="tarot-overthinking",
        cluster={
            "title": "Tarot & Overthinking Self-Reflection",
            "description": "Users seek affordable late-night clarity without aggressive paywalls.",
        },
        trends=[
            {
                "keyword": "xem tarot online",
                "avg_interest": 68.5,
                "trend_status": "rising",
                "momentum_pct": 24.3,
            }
        ],
        competitors=[
            {
                "app_name": "Tu Vi 2027",
                "rating": 4.2,
                "top_complaint_quote": "Quảng cáo quá nhiều và ép mua VIP",
            }
        ],
        quotes_with_sources=[
            {
                "quote": "Mình hay overthinking lúc nửa đêm cần rút bài tarot miễn phí",
                "source_text": "Thật sự mình hay overthinking lúc nửa đêm cần rút bài tarot miễn phí để bớt lo.",
                "source_url": "https://apps.apple.com/vn/10",
                "platform": "app_store",
                "persona": "Gen Z office worker",
            },
            {
                "quote": "Totally invented SEO quote",
                "source_text": "Nothing related to that quote exists here.",
                "source_url": "https://apps.apple.com/vn/11",
                "platform": "app_store",
                "persona": "Ghost persona",
            },
        ],
    )

    assert brief["watch_slug"] == "vn-healing-wellness"
    assert brief["cluster_slug"] == "tarot-overthinking"
    assert "Tarot" in brief["primary_problem"]
    assert brief["personas"] == ["Gen Z office worker"]
    assert brief["keywords_with_trends"] == [
        {
            "keyword": "xem tarot online",
            "avg_interest": 68.5,
            "trend_status": "rising",
            "momentum_pct": 24.3,
        }
    ]
    assert len(brief["competitor_gaps"]) == 1
    assert "Tu Vi 2027" in brief["competitor_gaps"][0]
    assert len(brief["recommended_free_tools"]) >= 1
    assert len(brief["verified_quotes"]) == 1
    assert (
        brief["verified_quotes"][0]["quote"]
        == "Mình hay overthinking lúc nửa đêm cần rút bài tarot miễn phí"
    )


class _FakeAsyncCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, field: str, direction: int = 1):
        self._docs.sort(key=lambda d: d.get(field) or "", reverse=(direction < 0))
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return dict(next(self._iter))
        except StopIteration as exc:
            raise StopAsyncIteration from exc


class _FakeCollection:
    def __init__(self, docs: list[dict[str, Any]] | None = None) -> None:
        self.docs: list[dict[str, Any]] = list(docs or [])

    def _matches(self, doc: dict[str, Any], flt: dict[str, Any]) -> bool:
        for k, v in flt.items():
            if k == "$or":
                if not any(self._matches(doc, sub) for sub in v):
                    return False
                continue
            val = doc.get(k)
            if isinstance(v, dict):
                if "$in" in v:
                    if isinstance(val, list):
                        if not any(x in v["$in"] for x in val):
                            return False
                    elif val not in v["$in"]:
                        return False
                if "$gte" in v and (val is None or val < v["$gte"]):
                    return False
                if "$regex" in v:
                    import re

                    if not re.search(v["$regex"], str(val or ""), re.IGNORECASE):
                        return False
            elif val != v:
                return False
        return True

    async def find_one(self, flt: dict[str, Any], projection=None, sort=None):
        matches = [dict(d) for d in self.docs if self._matches(d, flt)]
        if not matches:
            return None
        if sort:
            field, direction = sort[0]
            matches.sort(key=lambda d: d.get(field) or "", reverse=(direction < 0))
        return matches[0]

    def find(self, flt: dict[str, Any]):
        return _FakeAsyncCursor([dict(d) for d in self.docs if self._matches(d, flt)])


class _FakeDB:
    def __init__(self) -> None:
        self.watches = _FakeCollection()
        self.items = _FakeCollection()
        self.extracted_pains = _FakeCollection()
        self.pain_clusters = _FakeCollection()
        self.cluster_metrics = _FakeCollection()
        self.discovery_reports = _FakeCollection()
        self.deep_dives = _FakeCollection()
        self.quota_usage = _FakeCollection()
        self.alerts = _FakeCollection()
        self.validation_cache = _FakeCollection()
        self.finops_snapshots = _FakeCollection()


@pytest.mark.asyncio
async def test_mcp_service_export_viral_hook_bank_and_seo_brief_from_db():
    db = _FakeDB()
    db.watches.docs.append(
        WatchDoc(
            id="w-vn",
            slug="vn-healing-wellness",
            name="VN Healing & Wellness",
            markets=["vn"],
            sources=["app_store"],
            active=True,
        ).model_dump(by_alias=True)
    )
    db.pain_clusters.docs.append(
        PersistentClusterDoc(
            id="c-tarot",
            watch_slug="vn-healing-wellness",
            cluster_slug="tarot-overthinking",
            title="Tarot & Overthinking",
            description="Late-night overthinking users frustrated by paywall-heavy tarot apps.",
            latest_score=78.0,
            latest_verdict="BUILD",
            platforms=["app_store"],
            markets=["vn"],
        ).model_dump(by_alias=True)
    )
    # Competitor app listing + low-star review
    db.items.docs.append(
        ItemDoc(
            id="app-1",
            platform="app_store",
            platform_item_id="app-tuvi-2027",
            kind="app_listing",
            url="https://apps.apple.com/vn/app/tuvi-2027",
            title="Tu Vi 2027",
            text="Tarot and astrology app",
            lang="vi",
            market="vn",
            engagement={"rating": 4.4, "rating_count": 1200},
            watch_ids=["w-vn"],
            content_hash="hash-app-1",
            published_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        ).model_dump(by_alias=True)
    )
    db.items.docs.append(
        ItemDoc(
            id="rev-1",
            platform="app_store",
            platform_item_id="rev-1",
            kind="review",
            parent_id="app-tuvi-2027",
            url="https://apps.apple.com/vn/review/1",
            title="Ép mua gói",
            text="Thật sự chán, Mới mở app lên là ép mua gói trả phí luôn rồi.",
            lang="vi",
            market="vn",
            engagement={"rating": 1},
            watch_ids=["w-vn"],
            content_hash="hash-rev-1",
            published_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
        ).model_dump(by_alias=True)
    )
    db.items.docs.append(
        ItemDoc(
            id="rev-2",
            platform="app_store",
            platform_item_id="rev-2",
            kind="review",
            parent_id="app-tuvi-2027",
            url="https://apps.apple.com/vn/review/2",
            title="Mất ngủ",
            text="1 giờ sáng mất ngủ lo âu quá không ngủ được mà app bắt nạp tiền.",
            lang="vi",
            market="vn",
            engagement={"rating": 2},
            watch_ids=["w-vn"],
            content_hash="hash-rev-2",
            published_at=datetime(2026, 12, 11, tzinfo=timezone.utc),
        ).model_dump(by_alias=True)
    )
    # Verified extracted pain + one hallucinated extracted pain
    db.extracted_pains.docs.append(
        ExtractedPainDoc(
            id="ep-1",
            content_hash="hash-rev-1",
            model="test-model",
            item_id="rev-1",
            platform="app_store",
            market="vn",
            lang="vi",
            is_pain_point=True,
            problem_statement="Aggressive upfront paywall",
            persona="VN young adult",
            evidence_quote="Mới mở app lên là ép mua gói trả phí",
        ).model_dump(by_alias=True)
    )
    db.extracted_pains.docs.append(
        ExtractedPainDoc(
            id="ep-2-hallucinated",
            content_hash="hash-rev-2",
            model="test-model",
            item_id="rev-2",
            platform="app_store",
            market="vn",
            lang="vi",
            is_pain_point=True,
            problem_statement="Fabricated complaint",
            persona="Fake persona",
            evidence_quote="This fabricated quote does not exist in rev-2 at all",
        ).model_dump(by_alias=True)
    )
    db.validation_cache.docs.append(
        {
            "_id": "vc-1",
            "cache_key": "gtrends:VN:tarot overthinking",
            "result": {
                "avg_interest": 72.0,
                "momentum_pct": 18.5,
                "direction": "rising",
            },
        }
    )

    svc = ResearchMCPService(db, Settings(_env_file=None))  # type: ignore[arg-type]

    hook_bank = await svc.export_viral_hook_bank(
        "vn-healing-wellness", "tarot-overthinking", market="vn", limit_per_axis=5
    )
    exported_quotes = [
        q["quote"] for axis_list in hook_bank["axes"].values() for q in axis_list
    ]
    assert "Mới mở app lên là ép mua gói trả phí" in exported_quotes
    assert "This fabricated quote does not exist in rev-2 at all" not in exported_quotes
    assert "threads_vn" in hook_bank["recommended_channels"]
    assert any(c["app_name"] == "Tu Vi 2027" for c in hook_bank["competitor_weaknesses"])

    seo_brief = await svc.export_seo_brief("vn-healing-wellness", "tarot-overthinking")
    assert seo_brief["watch_slug"] == "vn-healing-wellness"
    assert seo_brief["cluster_slug"] == "tarot-overthinking"
    assert len(seo_brief["verified_quotes"]) == 1
    assert seo_brief["verified_quotes"][0]["quote"] == "Mới mở app lên là ép mua gói trả phí"
    assert seo_brief["personas"] == ["VN young adult"]
    assert len(seo_brief["keywords_with_trends"]) == 1
    assert seo_brief["keywords_with_trends"][0]["trend_status"] == "rising"
    assert seo_brief["keywords_with_trends"][0]["momentum_pct"] == 18.5


@pytest.mark.asyncio
async def test_mcp_service_list_portfolio_health_sanitized_and_tools_registered():
    db = _FakeDB()
    # Two snapshots for app-a (older and newer) + one for app-b
    db.finops_snapshots.docs.extend(
        [
            FinopsSnapshotDoc(
                id="f1",
                app_id="tarot-vn",
                status="VALIDATING",
                gross_margin_pct=45.0,
                override_rate_pct=22.0,
                share_rate_pct=10.0,
                tfvc_median_sec=38.0,
                cpao_usd=0.12,
                net_revenue_usd=100.0,
                ai_cost_usd=20.0,
                paid_orders_count=4,
                evaluated_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
            ).model_dump(by_alias=True),
            FinopsSnapshotDoc(
                id="f2",
                app_id="tarot-vn",
                status="SCALE",
                gross_margin_pct=74.5,
                override_rate_pct=12.0,
                share_rate_pct=28.0,
                tfvc_median_sec=24.0,
                cpao_usd=0.05,
                net_revenue_usd=850.0,
                ai_cost_usd=45.0,
                paid_orders_count=25,
                evaluated_at=datetime(2026, 12, 18, tzinfo=timezone.utc),
            ).model_dump(by_alias=True),
            FinopsSnapshotDoc(
                id="f3",
                app_id="sleep-coach",
                status="RE-ARCHITECT",
                gross_margin_pct=42.0,
                override_rate_pct=31.0,
                share_rate_pct=5.0,
                tfvc_median_sec=65.0,
                cpao_usd=0.25,
                net_revenue_usd=120.0,
                ai_cost_usd=60.0,
                paid_orders_count=3,
                evaluated_at=datetime(2026, 12, 17, tzinfo=timezone.utc),
            ).model_dump(by_alias=True),
        ]
    )

    secret_settings = Settings(
        _env_file=None,
        openai_api_key="sk-secret-openai-value",
        telegram_bot_token="tg-secret-bot-token",
        posthog_personal_api_key="phx-secret-posthog-key",
        supabase_service_readonly_key="sb-secret-readonly-key",
    )
    svc = ResearchMCPService(db, secret_settings)  # type: ignore[arg-type]
    health = await svc.list_portfolio_health(limit=20)

    assert len(health) == 2
    assert health[0]["app_id"] == "tarot-vn"
    assert health[0]["status"] == "SCALE"
    assert health[0]["paid_orders_count"] == 25
    assert health[1]["app_id"] == "sleep-coach"
    assert health[1]["status"] == "RE-ARCHITECT"

    expected_keys = {
        "app_id",
        "status",
        "gross_margin_pct",
        "override_rate_pct",
        "share_rate_pct",
        "tfvc_median_sec",
        "cpao_usd",
        "net_revenue_usd",
        "ai_cost_usd",
        "paid_orders_count",
        "evaluated_at",
    }
    for row in health:
        assert set(row.keys()) == expected_keys

    serialized = json.dumps(health)
    for secret in (
        "sk-secret-openai-value",
        "tg-secret-bot-token",
        "phx-secret-posthog-key",
        "sb-secret-readonly-key",
    ):
        assert secret not in serialized

    assert create_mcp_server is build_mcp_server
    server = create_mcp_server(db=db, settings=secret_settings)  # type: ignore[arg-type]
    tools = await server.list_tools()
    tool_names = {t.name for t in tools}
    assert {
        "export_viral_hook_bank",
        "export_seo_brief",
        "list_portfolio_health",
    }.issubset(tool_names)


@pytest.mark.asyncio
async def test_persist_scored_clusters_stores_evidence_quotes_and_content_hashes():
    from analysis.cluster import EvidenceQuote, PainCluster
    from analysis.filter import PainSignal
    from analysis.persistence_tracker import persist_scored_clusters, summarize_weekly_series
    from analysis.scoring import AppVsWebVerdict, ReliabilityAudit, ScoredOpportunity
    from persistence.models.corpus import WatchDoc

    stored_clusters: list[dict] = []

    class _FakeClusterColl:
        async def find_one_and_update(self, flt, upd, upsert=False, return_document=None):
            doc = dict(upd.get("$set", {}))
            doc.update(upd.get("$setOnInsert", {}))
            doc["_id"] = "cl-1"
            stored_clusters.append(doc)
            return doc

    class _FakeMetricsColl:
        async def update_one(self, *args, **kwargs):
            return None

    fake_db = type("DB", (), {"pain_clusters": _FakeClusterColl(), "cluster_metrics": _FakeMetricsColl()})()
    watch = WatchDoc(id="w1", slug="finance", name="Finance", markets=["vn"])
    sig = PainSignal(
        item_id="i1", platform="app_store", market="vn", lang="vi", kind="review",
        parent_id="app1", url="https://apps.apple.com/1", title="", excerpt="Mất hết dữ liệu sau khi đổi máy",
        full_text="Mất hết dữ liệu sau khi đổi máy", author_hash="a1", published_at=None,
        rating=1, likes=3, severity=5.0, wtp_signal="explicit", content_hash="hash-sync-1",
    )
    quote = EvidenceQuote(
        item_id="i1", platform="app_store", market="vn", lang="vi", kind="review",
        url="https://apps.apple.com/1", excerpt="Mất hết dữ liệu sau khi đổi máy",
        rating=1, likes=3, wtp_signal="explicit", author_prefix="a1", published_at=None,
    )
    cl = PainCluster(
        slug="sync-backup-data-loss", title="Mất dữ liệu & đồng bộ", description="Backup fail",
        trend_query_en="backup", trend_query_vi="sao lưu", total_raw_mentions=5, capped_mentions=5,
        unique_authors=4, platforms=["app_store"], markets=["vn"], weeks_active=2,
        review_1_3_count=5, social_count=0, avg_severity=4.8, wtp_explicit_count=2,
        wtp_implicit_count=1, platform_hint_counts={"mobile:offline": 3},
        top_terms=["mất dữ liệu", "sao lưu"], top_quotes=[quote], signals=[sig],
    )
    opp = ScoredOpportunity(
        cluster=cl, importance=8.0, satisfaction=5.0, odi_score=11.0,
        freq_norm=0.7, wtp_norm=1.0, trend_norm=0.8, feasibility_norm=0.78,
        total_score=74.5, verdict="BUILD",
        app_vs_web=AppVsWebVerdict("MOBILE_APP", 6, 0, ["mobile:offline"], "mobile"),
        reliability=ReliabilityAudit("HIGH", 78),
    )

    saved = await persist_scored_clusters(
        fake_db, watch, [opp], {"sync-backup-data-loss": summarize_weekly_series(cl.slug, {"2026-W52": 5})}
    )
    assert len(saved) == 1
    assert saved[0].item_content_hashes == ["hash-sync-1"]
    assert len(saved[0].evidence_quotes) == 1
    assert saved[0].evidence_quotes[0]["quote"] == "Mất hết dữ liệu sau khi đổi máy"
    assert saved[0].confidence == "HIGH"
    assert saved[0].reliability_score == 78
    assert saved[0].platform_verdict == "MOBILE_APP"
    assert saved[0].top_terms == ["mất dữ liệu", "sao lưu"]


@pytest.mark.asyncio
async def test_mcp_hook_bank_isolates_quotes_by_cluster_and_falls_back_for_legacy_clusters():
    from mcp_server.server import ResearchMCPService
    from persistence.models.corpus import ExtractedPainDoc, ItemDoc, PersistentClusterDoc, WatchDoc

    class _FakeCursor:
        def __init__(self, rows):
            self._rows = list(rows)

        def sort(self, *args, **kwargs):
            return self

        def limit(self, n):
            self._rows = self._rows[:n]
            return self

        def __aiter__(self):
            self._iter = iter(self._rows)
            return self

        async def __anext__(self):
            try:
                return next(self._iter)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _FakeColl:
        def __init__(self, rows):
            self.rows = list(rows)

        async def find_one(self, flt, sort=None):
            for r in self.rows:
                if all(r.get(k) == v for k, v in flt.items()):
                    return dict(r)
            return None

        def find(self, flt):
            out = []
            for r in self.rows:
                ok = True
                for k, v in flt.items():
                    if isinstance(v, dict) and "$in" in v:
                        val = r.get(k)
                        if isinstance(val, list):
                            if not any(x in v["$in"] for x in val):
                                ok = False
                        elif val not in v["$in"]:
                            ok = False
                    elif r.get(k) != v:
                        ok = False
                if ok:
                    out.append(dict(r))
            return _FakeCursor(out)

    watch = WatchDoc(id="w1", slug="finance", name="Finance", markets=["vn"])
    cl_sync = PersistentClusterDoc(
        id="c1", watch_slug="finance", cluster_slug="sync-loss", title="Sync Loss",
        item_content_hashes=["h-sync"],
    )
    cl_ads = PersistentClusterDoc(
        id="c2", watch_slug="finance", cluster_slug="ads-pain", title="Ads Pain",
        item_content_hashes=["h-ads"],
    )
    cl_legacy = PersistentClusterDoc(
        id="c3", watch_slug="finance", cluster_slug="legacy-cluster", title="Legacy",
        item_content_hashes=[],
    )
    items = [
        ItemDoc(
            id="i1", platform="app_store", platform_item_id="1", kind="review",
            url="https://example.com/1", text="Đổi máy là mất hết dữ liệu cả năm rất bực",
            market="vn", lang="vi", watch_ids=["w1"], content_hash="h-sync",
        ).model_dump(by_alias=True),
        ItemDoc(
            id="i2", platform="google_play", platform_item_id="2", kind="review",
            url="https://example.com/2", text="Mở app lên là quảng cáo che hết màn hình",
            market="vn", lang="vi", watch_ids=["w1"], content_hash="h-ads",
        ).model_dump(by_alias=True),
    ]
    pains = [
        ExtractedPainDoc(
            id="p1", content_hash="h-sync", model="gemini", item_id="i1",
            platform="app_store", market="vn", lang="vi",
            evidence_quote="Đổi máy là mất hết dữ liệu cả năm",
        ).model_dump(by_alias=True),
        ExtractedPainDoc(
            id="p2", content_hash="h-ads", model="gemini", item_id="i2",
            platform="google_play", market="vn", lang="vi",
            evidence_quote="Mở app lên là quảng cáo che hết màn hình",
        ).model_dump(by_alias=True),
    ]
    db = type(
        "DB",
        (),
        {
            "watches": _FakeColl([watch.model_dump(by_alias=True)]),
            "pain_clusters": _FakeColl([
                cl_sync.model_dump(by_alias=True),
                cl_ads.model_dump(by_alias=True),
                cl_legacy.model_dump(by_alias=True),
            ]),
            "items": _FakeColl(items),
            "extracted_pains": _FakeColl(pains),
            "validation_cache": _FakeColl([]),
        },
    )()

    svc = ResearchMCPService(db, Settings(_env_file=None))  # type: ignore[arg-type]
    sync_bank = await svc.export_viral_hook_bank("finance", "sync-loss", market="vn")
    ads_bank = await svc.export_viral_hook_bank("finance", "ads-pain", market="vn")
    legacy_bank = await svc.export_viral_hook_bank("finance", "legacy-cluster", market="vn")

    sync_quotes = [q["quote"] for axis in sync_bank["axes"].values() for q in axis]
    ads_quotes = [q["quote"] for axis in ads_bank["axes"].values() for q in axis]
    legacy_quotes = [q["quote"] for axis in legacy_bank["axes"].values() for q in axis]

    assert any("mất hết dữ liệu" in q for q in sync_quotes)
    assert not any("quảng cáo" in q for q in sync_quotes)
    assert any("quảng cáo" in q for q in ads_quotes)
    assert not any("mất hết dữ liệu" in q for q in ads_quotes)
    assert len(legacy_quotes) >= 1  # Legacy cluster without hashes still degrades cleanly


@pytest.mark.asyncio
async def test_mcp_gather_cluster_evidence_falls_back_to_cluster_evidence_quotes_after_scrub():
    db = _FakeDB()
    scrubbed_at = datetime(2026, 12, 20, tzinfo=timezone.utc)
    saved_quote = "Mới mở app lên là ép mua gói trả phí hàng tháng rất phiền"

    db.watches.docs.append(
        WatchDoc(
            id="w-scrub",
            slug="vn-scrubbed",
            name="VN Scrubbed",
            markets=["vn"],
            sources=["app_store"],
            active=True,
        ).model_dump(by_alias=True)
    )
    db.pain_clusters.docs.append(
        PersistentClusterDoc(
            id="c-scrub",
            watch_slug="vn-scrubbed",
            cluster_slug="paywall-scrubbed",
            title="Aggressive Paywall",
            description="Users complain about upfront paywall",
            item_content_hashes=["hash-scrubbed-1"],
            evidence_quotes=[
                {
                    "quote": saved_quote,
                    "url": "https://apps.apple.com/vn/review/99",
                    "platform": "app_store",
                },
                {
                    "quote": "   ",
                    "url": "https://apps.apple.com/vn/review/empty",
                    "platform": "app_store",
                },
            ],
        ).model_dump(by_alias=True)
    )
    # Item raw text has been scrubbed by 180-day retention cleanup
    db.items.docs.append(
        ItemDoc(
            id="item-scrubbed-1",
            platform="app_store",
            platform_item_id="rev-99",
            kind="review",
            url="https://apps.apple.com/vn/review/99",
            title="",
            text="",
            lang="vi",
            market="vn",
            watch_ids=["w-scrub"],
            content_hash="hash-scrubbed-1",
            raw_text_scrubbed_at=scrubbed_at,
        ).model_dump(by_alias=True)
    )
    db.extracted_pains.docs.append(
        ExtractedPainDoc(
            id="ep-scrubbed-1",
            content_hash="hash-scrubbed-1",
            model="test-model",
            item_id="item-scrubbed-1",
            platform="app_store",
            market="vn",
            lang="vi",
            is_pain_point=True,
            evidence_quote=saved_quote,
        ).model_dump(by_alias=True)
    )

    svc = ResearchMCPService(db, Settings(_env_file=None))  # type: ignore[arg-type]
    _, quotes_with_sources, _, _ = await svc._gather_cluster_evidence(
        "vn-scrubbed", "paywall-scrubbed"
    )
    assert quotes_with_sources == [
        {
            "quote": saved_quote,
            "source_text": saved_quote,
            "source_url": "https://apps.apple.com/vn/review/99",
            "platform": "app_store",
            "persona": "",
            "jtbd": "",
        }
    ]

    hook_bank = await svc.export_viral_hook_bank("vn-scrubbed", "paywall-scrubbed", market="vn")
    exported_quotes = [q["quote"] for axis in hook_bank["axes"].values() for q in axis]
    assert saved_quote in exported_quotes

    seo_brief = await svc.export_seo_brief("vn-scrubbed", "paywall-scrubbed")
    assert any(q["quote"] == saved_quote for q in seo_brief["verified_quotes"])
