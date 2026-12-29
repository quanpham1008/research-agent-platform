"""Shared live FinOps evaluation helper used by REST API and APScheduler jobs."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from typing import Any

from app.config.settings import Settings
from governance.finops_evaluator import AppFinopsInput, classify_app_health
from governance.posthog_client import PostHogFinopsClient
from governance.supabase_finops_client import SupabaseFinopsClient
from persistence.governance_repository import GovernanceRepository
from persistence.models.documents import utcnow
from persistence.models.studio_governance import (
    FinopsSnapshotDoc,
    ValidationExperimentDoc,
)

logger = logging.getLogger(__name__)


def elapsed_days_utc(started_at: datetime, now: datetime) -> int:
    """Compute non-negative elapsed whole days between `started_at` and `now` in UTC."""
    start = (
        started_at.replace(tzinfo=timezone.utc)
        if started_at.tzinfo is None
        else started_at.astimezone(timezone.utc)
    )
    cur = (
        now.replace(tzinfo=timezone.utc)
        if now.tzinfo is None
        else now.astimezone(timezone.utc)
    )
    return max(0, (cur - start).days)


@dataclass
class LiveFinopsEvaluationResult:
    """Outcome of a live multi-app FinOps evaluation pass."""

    snapshots: list[FinopsSnapshotDoc] = field(default_factory=list)
    anomalies: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, str]] = field(default_factory=list)


async def evaluate_live_apps_finops(
    *,
    repo: GovernanceRepository,
    ph_client: PostHogFinopsClient,
    sb_client: SupabaseFinopsClient,
    settings: Settings,
    app_ids: Sequence[str] | None = None,
    window_days: int = 14,
    days_live_override: int = 0,
    now: datetime | None = None,
) -> LiveFinopsEvaluationResult:
    """Fetch live PostHog/Supabase telemetry, guard against upstream errors, classify & persist.

    - If any configured provider returns `status == "error"`, the affected `app_id` is recorded
      in `result.errors` and skipped so transient outages NEVER overwrite healthy snapshots
      with false `KILL` or `RE-ARCHITECT` verdicts.
    - When `sb_client.configured` is False (PostHog-only mode), passes `revenue_available=False`
      into `classify_app_health` so zero-revenue KILL / RE-ARCHITECT rules do not fire on
      missing billing telemetry.
    """
    ts = now or utcnow()
    exp_by_app: dict[str, ValidationExperimentDoc] = {}
    target_app_ids: list[str] = []

    if app_ids:
        seen_ids: set[str] = set()
        for app_id in app_ids:
            if app_id and app_id not in seen_ids:
                seen_ids.add(app_id)
                target_app_ids.append(app_id)
    else:
        exps_all = await repo.list_experiments(limit=200)
        snaps_all = await repo.list_latest_finops_snapshots(limit=200)
        for e in exps_all:
            exp_by_app.setdefault(e.app_id, e)
        seen_ids = set()
        for item_id in [e.app_id for e in exps_all] + [s.app_id for s in snaps_all]:
            if item_id and item_id not in seen_ids:
                seen_ids.add(item_id)
                target_app_ids.append(item_id)

    result = LiveFinopsEvaluationResult()

    for app_id in target_app_ids:
        try:
            ph_metrics: dict[str, Any] = (
                await ph_client.fetch_app_metrics(app_id, window_days=window_days)
                if ph_client.configured
                else {}
            )
            if ph_client.configured:
                anom = await ph_client.fetch_15m_anomalies(
                    app_id,
                    user_threshold_usd=settings.finops_anomaly_user_usd_15m,
                    app_threshold_usd=settings.finops_anomaly_app_usd_1h,
                )
                if anom.get("status") != "error":
                    result.anomalies.append(anom)

            sb_rev: dict[str, Any] = (
                await sb_client.fetch_revenue_summary(app_id, window_days=window_days)
                if sb_client.configured
                else {}
            )

            upstream_errors: list[str] = []
            if ph_client.configured and ph_metrics.get("status") == "error":
                upstream_errors.append(
                    f"posthog:{ph_metrics.get('error', 'unknown_error')}"
                )
            if sb_client.configured and sb_rev.get("status") == "error":
                upstream_errors.append(
                    f"supabase:{sb_rev.get('error', 'unknown_error')}"
                )

            if upstream_errors:
                err_msg = "; ".join(upstream_errors)
                logger.warning(
                    "Skipping FinOps classification for app_id=%s due to upstream telemetry error (%s)",
                    app_id,
                    err_msg,
                )
                result.errors.append({"app_id": app_id, "error": err_msg})
                continue

            if app_id in exp_by_app:
                exp = exp_by_app[app_id]
            else:
                exps = await repo.list_experiments(app_id=app_id, limit=1)
                exp = exps[0] if exps else None

            days_live = days_live_override or (
                elapsed_days_utc(exp.started_at, ts) if exp else 0
            )

            if (
                sb_client.configured
                and days_live >= 30
                and window_days < 30
                and int(sb_rev.get("paid_orders_count", 0)) == 0
            ):
                sb_30d = await sb_client.fetch_revenue_summary(app_id, window_days=30)
                if sb_30d.get("status") == "error":
                    err_msg = f"supabase_30d:{sb_30d.get('error', 'unknown_error')}"
                    logger.warning(
                        "Skipping FinOps classification for app_id=%s due to 30d Supabase telemetry error (%s)",
                        app_id,
                        err_msg,
                    )
                    result.errors.append({"app_id": app_id, "error": err_msg})
                    continue
                if int(sb_30d.get("paid_orders_count", 0)) > 0:
                    sb_rev = sb_30d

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
                finops_in,
                exp,
                days_live=days_live,
                config=settings,
                revenue_available=sb_client.configured,
            )
            saved = await repo.save_finops_snapshot(decision.to_snapshot_doc())
            result.snapshots.append(saved)
        except Exception as exc:
            err_name = type(exc).__name__
            logger.warning(
                "Live FinOps evaluation failed for app_id=%s (%s)",
                app_id,
                err_name,
            )
            result.errors.append({"app_id": app_id, "error": err_name})

    return result
