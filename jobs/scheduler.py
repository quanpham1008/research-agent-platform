"""Lightweight APScheduler daemon invoking the collect and full weekly analyze/retention/alerts jobs."""

from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from analysis.pipeline import run_discovery_analysis
from analysis.retention import run_retention_cleanup
from app.config.settings import Settings, get_settings
from collection.alerts import evaluate_and_dispatch_alerts
from collection.collect import run_collect
from persistence.corpus_repository import CorpusRepository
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
    alerts = await evaluate_and_dispatch_alerts(settings, db)
    if alerts:
        logger.info("Dispatched %d post-collect alerts", len(alerts))


async def _scheduled_analyze() -> None:
    settings = get_settings()
    db = get_db(settings)
    await ensure_indexes(db)
    repo = CorpusRepository(db)
    watches = await repo.list_watches(active_only=True)
    for watch in watches:
        try:
            res = await run_discovery_analysis(
                settings,
                db,
                watch_slug=watch.slug,
                run_trends=True,
                use_llm=True,
                output_path=f"reports/discovery-{watch.slug}.md",
            )
            logger.info(
                "Scheduled analyze finished for %s: items=%d pains=%d opps=%d",
                watch.slug,
                res.total_items,
                res.pain_signal_count,
                len(res.opportunities),
            )
        except Exception as exc:
            logger.exception("Scheduled analyze failed for %s: %s", watch.slug, exc)

    try:
        scrubbed, _ = await run_retention_cleanup(settings, db)
        logger.info("Scheduled retention cleanup scrubbed %d expired items", scrubbed)
    except Exception as exc:
        logger.exception("Scheduled retention cleanup failed: %s", exc)

    try:
        alerts = await evaluate_and_dispatch_alerts(settings, db)
        logger.info("Scheduled analyze dispatched %d alerts", len(alerts))
    except Exception as exc:
        logger.exception("Scheduled alert evaluation failed: %s", exc)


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
