"""Real-MongoDB integration tests for Parts 2-4 (pipeline, retention, deep-dive, MCP, alerts)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

import pytest
from motor.motor_asyncio import AsyncIOMotorClient

from analysis.deep_dive import run_deep_dive
from analysis.pipeline import run_discovery_analysis
from analysis.retention import run_retention_cleanup
from app.config.settings import Settings
from collection.alerts import evaluate_and_dispatch_alerts
from mcp_server.server import ResearchMCPService
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import ItemDoc, WatchDoc, WatchKeywords
from persistence.mongo import ensure_indexes
from persistence.repositories import ResearchRepository


@pytest.fixture
async def mongo_db():
    settings = Settings(_env_file=None)
    client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=2000)
    try:
        await client.admin.command("ping")
    except Exception as exc:
        client.close()
        pytest.skip(f"MongoDB not reachable at {settings.mongodb_uri}: {exc}")

    db_name = f"test_parts2_4_{uuid.uuid4().hex[:12]}"
    db = client[db_name]
    await ensure_indexes(db)
    yield db
    await client.drop_database(db_name)
    client.close()


async def test_end_to_end_analysis_persistence_deep_dive_mcp_and_alerts(mongo_db, tmp_path):
    repo = CorpusRepository(mongo_db)
    watch = await repo.create_watch(
        WatchDoc(
            slug="shift-pay",
            name="Shift Work & Overtime Apps",
            markets=["vn", "us"],
            keywords=WatchKeywords(vi=["tính lương ca"], en=["shift pay tracker"]),
            keywords_expanded=True,
            sources=["app_store", "hackernews"],
        )
    )
    assert watch.id is not None

    base_dt = datetime(2026, 11, 20, 8, 0, tzinfo=timezone.utc)
    items: list[ItemDoc] = []
    # Spread across 3 ISO weeks so persistence & weekly cluster_metrics are verified
    for week_idx in range(3):
        dt = base_dt + timedelta(days=7 * week_idx)
        for j in range(3):
            pid = f"rev-w{week_idx}-{j}"
            items.append(
                ItemDoc(
                    platform="app_store" if j % 2 == 0 else "hackernews",
                    platform_item_id=pid,
                    kind="review" if j % 2 == 0 else "comment",
                    url=f"https://example.com/{pid}",
                    text=f"Too many ads and expensive subscription paywall, I would pay for a one-time purchase! (w{week_idx}-{j})",
                    lang="en",
                    market="us",
                    author_hash=f"author-{week_idx}-{j}",
                    published_at=dt,
                    collected_at=dt,
                    engagement={"rating": 1} if j % 2 == 0 else {"likes": 15},
                    watch_ids=[watch.id],
                    content_hash=f"ch-{pid}",
                )
            )
    items.append(
        ItemDoc(
            platform="app_store",
            platform_item_id="app-incumbent",
            kind="app_listing",
            url="https://apps.apple.com/us/app/id1",
            title="ShiftMaster",
            text="Shift calendar tracker",
            lang="en",
            market="us",
            engagement={"rating": 3.2, "rating_count": 400},
            watch_ids=[watch.id],
            content_hash="ch-app1",
        )
    )
    new_cnt, _ = await repo.bulk_upsert_items(items)
    assert new_cnt == len(items)

    settings = Settings(_env_file=None, ALERT_MIN_SCORE=50.0)
    report_path = tmp_path / "discovery-shift-pay.md"
    result = await run_discovery_analysis(
        settings,
        mongo_db,
        watch_slug="shift-pay",
        run_trends=False,
        use_llm=False,
        output_path=report_path,
    )
    assert result.total_items == len(items)
    assert result.pain_signal_count == 9
    assert len(result.opportunities) >= 1
    assert report_path.exists()

    # Persistent clusters & weekly metrics stored in Mongo
    clusters = await repo.list_persistent_clusters("shift-pay")
    assert len(clusters) >= 1
    top_cl = clusters[0]
    assert top_cl.weeks_active >= 3
    metrics = await repo.list_cluster_metrics("shift-pay", top_cl.cluster_slug)
    assert len(metrics) == 3

    # Deep-dive with citation verification
    dd_path = tmp_path / "deep-dive.md"
    dd = await run_deep_dive(
        settings,
        mongo_db,
        watch_slug="shift-pay",
        cluster_slug=top_cl.cluster_slug,
        use_llm=False,
        output_path=dd_path,
    )
    assert dd.citation_audit.passed is True
    assert len(dd.citation_audit.verified_citations) >= 3
    assert dd_path.exists()

    # Read-only MCP service queries real Mongo
    mcp_svc = ResearchMCPService(mongo_db, settings)
    summary = await mcp_svc.get_watch_summary("shift-pay")
    assert summary["total_items"] == len(items)
    assert len(summary["top_clusters"]) >= 1

    detail = await mcp_svc.get_opportunity_detail("shift-pay", top_cl.cluster_slug)
    assert detail["latest_deep_dive_markdown"] is not None
    assert len(detail["weekly_metrics"]) == 3

    found = await mcp_svc.search_corpus_items("shift-pay", query="paywall")
    assert len(found) == 9

    latest_rep = await mcp_svc.get_latest_report("shift-pay")
    assert "Shift Work & Overtime Apps" in latest_rep["markdown"]

    # Alerts dedup & acknowledge in real Mongo
    alerts_first = await evaluate_and_dispatch_alerts(
        settings, mongo_db, watch_slug="shift-pay"
    )
    alerts_second = await evaluate_and_dispatch_alerts(
        settings, mongo_db, watch_slug="shift-pay"
    )
    assert len(alerts_second) == 0
    if alerts_first:
        acked = await repo.acknowledge_alert(alerts_first[0].id or "")
        assert acked is not None and acked.acknowledged is True


async def test_retention_cleanup_scrubs_only_expired_raw_text(mongo_db):
    repo = CorpusRepository(mongo_db)
    now = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
    old_dt = now - timedelta(days=200)
    fresh_dt = now - timedelta(days=10)

    await repo.bulk_upsert_items(
        [
            ItemDoc(
                platform="hackernews",
                platform_item_id="old-1",
                kind="comment",
                url="https://news.ycombinator.com/item?id=old1",
                text="Old raw user text that should be scrubbed after 180 days",
                lang="en",
                market="us",
                collected_at=old_dt,
                watch_ids=["w1"],
                content_hash="h-old-1",
            ),
            ItemDoc(
                platform="hackernews",
                platform_item_id="fresh-1",
                kind="comment",
                url="https://news.ycombinator.com/item?id=fresh1",
                text="Fresh user text within 180 day retention window",
                lang="en",
                market="us",
                collected_at=fresh_dt,
                watch_ids=["w1"],
                content_hash="h-fresh-1",
            ),
        ]
    )

    scrubbed, job = await run_retention_cleanup(
        Settings(_env_file=None), mongo_db, older_than_days=180, now=now
    )
    assert scrubbed == 1
    assert job.status == "done"

    old_doc = await mongo_db.items.find_one({"platform_item_id": "old-1"})
    fresh_doc = await mongo_db.items.find_one({"platform_item_id": "fresh-1"})
    assert old_doc["text"] == ""
    assert old_doc["raw_text_scrubbed_at"] is not None
    assert old_doc["content_hash"] == "h-old-1"  # Metadata preserved
    assert "Fresh user text" in fresh_doc["text"]


async def test_legacy_research_repository_handles_invalid_objectid(mongo_db):
    repo = ResearchRepository(mongo_db)
    assert await repo.get_run("not-a-valid-object-id") is None
