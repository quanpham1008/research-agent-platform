"""Part 2: 180-day raw text retention cleanup job (privacy / compliance)."""

from __future__ import annotations

from datetime import datetime
import logging

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config.settings import Settings
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import ConnectorRunStats, JobRunDoc

logger = logging.getLogger(__name__)


async def run_retention_cleanup(
    settings: Settings,
    db: AsyncIOMotorDatabase,
    *,
    older_than_days: int | None = None,
    now: datetime | None = None,
) -> tuple[int, JobRunDoc]:
    """Scrub raw `items.text` older than retention window while preserving metadata & extracted pains."""
    days = older_than_days if older_than_days is not None else settings.raw_text_retention_days
    repo = CorpusRepository(db)
    job = JobRunDoc(job="cleanup", status="running")
    job_id = await repo.create_job_run(job)
    try:
        scrubbed = await repo.scrub_expired_raw_text(older_than_days=days, now=now)
        stats = {"retention": ConnectorRunStats(updated=scrubbed)}
        await repo.finish_job_run(job_id, status="done", stats=stats)
        job.id = job_id
        job.status = "done"
        job.stats = stats
        logger.info("Retention cleanup scrubbed %d items older than %d days", scrubbed, days)
        return scrubbed, job
    except Exception as exc:
        await repo.finish_job_run(job_id, status="failed", stats={}, error=str(exc))
        raise
