import logging
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)

_client: AsyncIOMotorClient | None = None


def get_client(settings: Settings | None = None) -> AsyncIOMotorClient:
    global _client
    if _client is None:
        s = settings or get_settings()
        _client = AsyncIOMotorClient(s.mongodb_uri)
        logger.info("MongoDB client created")
    return _client


def get_db(settings: Settings | None = None) -> AsyncIOMotorDatabase:
    s = settings or get_settings()
    return get_client(s)[s.mongodb_db]


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create indexes idempotently."""
    await db.research_runs.create_index("created_at")
    await db.research_runs.create_index("status")

    for coll in (
        db.raw_sources,
        db.pain_points,
        db.insights,
        db.opportunities,
        db.competitors,
        db.reports,
    ):
        await coll.create_index("run_id")

    await db.raw_sources.create_index("content_hash")
    await db.raw_sources.create_index([("run_id", 1), ("url", 1)])
    await db.opportunities.create_index([("run_id", 1), ("scores.total", -1)])

    await ensure_corpus_indexes(db)
    from persistence.governance_repository import GovernanceRepository

    await GovernanceRepository(db).ensure_indexes()


async def ensure_corpus_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create indexes for the collection framework collections idempotently."""
    await db.watches.create_index("slug", unique=True)
    await db.watches.create_index("active")

    await db.items.create_index(
        [("platform", 1), ("platform_item_id", 1)], unique=True
    )
    await db.items.create_index("watch_ids")
    await db.items.create_index("content_hash")
    await db.items.create_index("collected_at")
    await db.items.create_index([("platform", 1), ("kind", 1), ("published_at", -1)])

    await db.cursors.create_index(
        [("watch_id", 1), ("connector", 1), ("query_key", 1)], unique=True
    )
    await db.cursors.create_index("paused_until")
    await db.quota_usage.create_index(
        [("connector", 1), ("period", 1)], unique=True
    )
    await db.quota_usage.create_index("period")
    await db.job_runs.create_index([("started_at", -1)])

    # Part 2-4 collections
    await db.extracted_pains.create_index(
        [("content_hash", 1), ("extractor_version", 1), ("model", 1)], unique=True
    )
    await db.extracted_pains.create_index("item_id")

    await db.pain_clusters.create_index(
        [("watch_slug", 1), ("cluster_slug", 1)], unique=True
    )
    await db.pain_clusters.create_index([("watch_slug", 1), ("latest_score", -1)])

    await db.cluster_metrics.create_index(
        [("watch_slug", 1), ("cluster_slug", 1), ("week", 1)], unique=True
    )
    await db.cluster_metrics.create_index([("watch_slug", 1), ("week", -1)])

    await db.discovery_reports.create_index([("watch_slug", 1), ("generated_at", -1)])
    await db.deep_dives.create_index(
        [("watch_slug", 1), ("cluster_slug", 1), ("generated_at", -1)]
    )
    await db.validation_cache.create_index("cache_key", unique=True)
    await db.validation_cache.create_index("expires_at", expireAfterSeconds=0)

    await db.alerts.create_index("alert_key", unique=True)
    await db.alerts.create_index([("created_at", -1)])

    # HITL review & weight calibration
    await db.opportunity_reviews.create_index(
        [("watch_slug", 1), ("cluster_slug", 1)], unique=True
    )
    await db.opportunity_reviews.create_index([("reviewed_at", -1)])
    await db.scoring_calibrations.create_index([("created_at", -1)])


async def close_client() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
