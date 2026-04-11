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
    await db.pain_points.create_index("run_id")
    await db.opportunities.create_index([("run_id", 1), ("scores.total", -1)])


async def close_client() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
