"""Lightweight APScheduler daemon invoking the same collect/analyze job functions."""

from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config.settings import Settings, get_settings
from collection.collect import run_collect
from jobs.__main__ import run_analyze_stub
from persistence.mongo import close_client, ensure_indexes, get_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

SCHEDULER_TIMEZONE = "Asia/Ho_Chi_Minh"


async def _scheduled_collect() -> None:
    settings = get_settings()
    db = get_db(settings)
    await ensure_indexes(db)
    job = await run_collect(settings, db)
    logger.info("Scheduled collect finished: status=%s", job.status)


async def _scheduled_analyze() -> None:
    await run_analyze_stub()


def build_scheduler(settings: Settings) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=SCHEDULER_TIMEZONE)
    scheduler.add_job(
        _scheduled_collect,
        trigger=CronTrigger.from_crontab(
            settings.collect_cron, timezone=SCHEDULER_TIMEZONE
        ),
        id="collect",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        _scheduled_analyze,
        trigger=CronTrigger.from_crontab(
            settings.analyze_cron, timezone=SCHEDULER_TIMEZONE
        ),
        id="analyze",
        replace_existing=True,
        max_instances=1,
    )
    return scheduler


async def run_forever() -> None:
    settings = get_settings()
    scheduler = build_scheduler(settings)
    scheduler.start()
    logger.info(
        "Scheduler started (tz=%s, collect='%s', analyze='%s')",
        SCHEDULER_TIMEZONE,
        settings.collect_cron,
        settings.analyze_cron,
    )
    try:
        await asyncio.Event().wait()
    finally:
        scheduler.shutdown(wait=False)
        await close_client()


if __name__ == "__main__":
    asyncio.run(run_forever())
