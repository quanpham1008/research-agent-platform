"""Lightweight APScheduler daemon invoking the collect and full weekly analyze/retention/alerts jobs."""

from __future__ import annotations

from datetime import timezone
import asyncio
import logging
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from analysis.pipeline import run_discovery_analysis
from analysis.retention import run_retention_cleanup
from app.config.settings import Settings, get_settings
from collection.alerts import (
    evaluate_and_dispatch_alerts,
    evaluate_and_dispatch_finops_alerts,
)
from collection.collect import run_collect
from governance.finops_evaluator import AppFinopsInput, classify_app_health
from governance.posthog_client import PostHogFinopsClient
from governance.supabase_finops_client import SupabaseFinopsClient
from persistence.corpus_repository import CorpusRepository
from persistence.governance_repository import GovernanceRepository
from persistence.models.documents import utcnow
from persistence.models.studio_governance import FinopsSnapshotDoc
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


async def _scheduled_finops_check() -> None:
    """Hourly FinOps check & 15m AI burn circuit breaker; skips cleanly when unconfigured."""
    settings = get_settings()
    ph_client = PostHogFinopsClient(
        host=settings.posthog_host,
        project_id=settings.posthog_project_id,
        api_key=settings.posthog_personal_api_key,
    )
    sb_client = SupabaseFinopsClient(
        url=settings.supabase_url,
        readonly_key=settings.supabase_readonly_key,
    )
    if not ph_client.configured and not sb_client.configured:
        logger.info("Scheduled FinOps check skipped: PostHog and Supabase are unconfigured")
        return

    db = get_db(settings)
    await ensure_indexes(db)
    gov_repo = GovernanceRepository(db)

    now = utcnow()
    exps = await gov_repo.list_experiments(limit=200)
    latest_snaps = await gov_repo.list_latest_finops_snapshots(limit=200)
    exp_by_app: dict[str, Any] = {}
    for e in exps:
        exp_by_app.setdefault(e.app_id, e)

    app_ids: list[str] = []
    seen: set[str] = set()
    for app_id in [e.app_id for e in exps] + [s.app_id for s in latest_snaps]:
        if app_id and app_id not in seen:
            seen.add(app_id)
            app_ids.append(app_id)

    saved_snapshots: list[FinopsSnapshotDoc] = []
    anomalies: list[dict] = []

    for app_id in app_ids:
        try:
            ph_metrics = (
                await ph_client.fetch_app_metrics(app_id, window_days=14)
                if ph_client.configured
                else {}
            )
            if ph_client.configured:
                anom = await ph_client.fetch_15m_anomalies(
                    app_id,
                    user_threshold_usd=settings.finops_anomaly_user_usd_15m,
                    app_threshold_usd=settings.finops_anomaly_app_usd_1h,
                )
                anomalies.append(anom)

            sb_rev = (
                await sb_client.fetch_revenue_summary(app_id, window_days=14)
                if sb_client.configured
                else {}
            )

            exp = exp_by_app.get(app_id)
            days_live = 0
            if exp is not None:
                start = (
                    exp.started_at.replace(tzinfo=timezone.utc)
                    if exp.started_at.tzinfo is None
                    else exp.started_at.astimezone(timezone.utc)
                )
                days_live = max(0, (now - start).days)

            finops_in = AppFinopsInput(
                app_id=app_id,
                paid_orders_count=int(sb_rev.get("paid_orders_count", 0)),
                net_revenue_usd=float(sb_rev.get("net_usd", 0.0)),
                payment_fee_usd=float(sb_rev.get("payment_fee_usd", 0.0)),
                ai_cost_usd=float(ph_metrics.get("ai_cost_usd", 0.0)),
                unique_visitors=int(ph_metrics.get("unique_visitors", 0)),
                tool_starts=int(ph_metrics.get("tool_starts", 0)),
                tool_completions=int(ph_metrics.get("tool_completions", 0)),
                ai_accepted=int(ph_metrics.get("ai_accepted", 0)),
                ai_overridden=int(ph_metrics.get("ai_overridden", 0)),
                share_exports=int(ph_metrics.get("share_exports", 0)),
                tfvc_median_sec=float(ph_metrics.get("tfvc_median_sec", 0.0)),
            )
            decision = classify_app_health(
                finops_in, exp, days_live=days_live, config=settings
            )
            saved = await gov_repo.save_finops_snapshot(decision.to_snapshot_doc())
            saved_snapshots.append(saved)
        except Exception as exc:
            logger.warning(
                "Scheduled FinOps evaluation failed for app_id=%s (%s)",
                app_id,
                type(exc).__name__,
            )

    if saved_snapshots or anomalies:
        alerts = await evaluate_and_dispatch_finops_alerts(
            settings, db, saved_snapshots, anomalies, now=now
        )
        if alerts:
            logger.info("Scheduled FinOps check dispatched %d alerts", len(alerts))


async def _scheduled_weekly_studio_digest() -> None:
    """Sunday 08:00 Asia/Ho_Chi_Minh studio portfolio FinOps digest."""
    settings = get_settings()
    db = get_db(settings)
    await ensure_indexes(db)
    gov_repo = GovernanceRepository(db)
    snapshots = await gov_repo.list_latest_finops_snapshots(limit=50)
    if not snapshots:
        logger.info("Scheduled weekly studio digest skipped: no FinOps snapshots recorded")
        return

    alerts = await evaluate_and_dispatch_finops_alerts(
        settings, db, snapshots, include_weekly_digest=True
    )
    if alerts:
        logger.info("Scheduled weekly studio digest dispatched %d alert(s)", len(alerts))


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
    scheduler.add_job(
        _scheduled_finops_check,
        trigger=CronTrigger(minute=15, timezone=SCHEDULER_TIMEZONE),
        id="finops_hourly",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        _scheduled_weekly_studio_digest,
        trigger=CronTrigger(
            day_of_week="sun", hour=8, minute=0, timezone=SCHEDULER_TIMEZONE
        ),
        id="studio_weekly_digest",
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
