"""Part 4: Opportunity & system health alert evaluator with Telegram/Webhook delivery and Mongo deduplication."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
import logging
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.persistence_tracker import iso_week_key
from analysis.validation_gate import ValidationDecision
from app.config.settings import Settings
from collection.quota import period_key
from connectors.registry import build_default_registry
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import AlertDoc
from persistence.models.documents import utcnow
from persistence.models.studio_governance import (
    FinopsSnapshotDoc,
    ValidationExperimentDoc,
)

logger = logging.getLogger(__name__)


async def _deliver_alert(
    alert: AlertDoc,
    settings: Settings,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> list[str]:
    delivered: list[str] = []
    own_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=10.0)
    try:
        if settings.alert_webhook_url:
            try:
                resp = await client.post(
                    settings.alert_webhook_url,
                    json={
                        "kind": alert.kind,
                        "severity": alert.severity,
                        "watch_slug": alert.watch_slug,
                        "title": alert.title,
                        "message": alert.message,
                        "payload": alert.payload,
                    },
                )
                if resp.status_code < 400:
                    delivered.append("webhook")
            except httpx.HTTPError as exc:
                logger.warning("Alert webhook delivery failed: %s", exc)

        if settings.telegram_bot_token and settings.telegram_chat_id:
            tg_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
            text = f"[{alert.severity.upper()}] {alert.title}\n\n{alert.message}"
            try:
                resp = await client.post(
                    tg_url,
                    json={
                        "chat_id": settings.telegram_chat_id,
                        "text": text[:4000],
                    },
                )
                if resp.status_code < 400:
                    delivered.append("telegram")
            except httpx.HTTPError as exc:
                logger.warning(
                    "Alert Telegram delivery failed (%s)", type(exc).__name__
                )
    finally:
        if own_client:
            await client.aclose()
    return delivered


async def evaluate_and_dispatch_alerts(
    settings: Settings,
    db: AsyncIOMotorDatabase,
    *,
    watch_slug: str | None = None,
    now: datetime | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> list[AlertDoc]:
    """Evaluate high-score opportunities, rising clusters, paused cursors, and near-exhausted quotas.

    Deduplicates alerts via `alert_key` in MongoDB so each condition only fires once per week/period.
    Returns newly created alerts.
    """
    ts = now or utcnow()
    week = iso_week_key(ts)
    repo = CorpusRepository(db)
    candidates: list[AlertDoc] = []

    # 1. Watch opportunities & rising clusters
    if watch_slug is not None:
        w = await repo.get_watch_by_slug(watch_slug)
        watches = [w] if w is not None else []
        if not watches:
            return []
    else:
        watches = await repo.list_watches(active_only=True)
    for watch in watches:
        clusters = await repo.list_persistent_clusters(watch.slug, limit=25)
        for cl in clusters:
            if cl.latest_verdict == "BUILD" and cl.latest_score >= settings.alert_min_score:
                candidates.append(
                    AlertDoc(
                        alert_key=f"opportunity_build:{watch.slug}:{cl.cluster_slug}:{week}",
                        kind="opportunity_build",
                        severity="high",
                        watch_slug=watch.slug,
                        title=f"BUILD opportunity ({cl.latest_score}/100): {cl.title}",
                        message=(
                            f"Watch `{watch.slug}` có cụm `{cl.cluster_slug}` đạt {cl.latest_score}/100 "
                            f"({cl.unique_authors} tác giả, {len(cl.platforms)} nền tảng, {cl.weeks_active} tuần)."
                        ),
                        payload={
                            "cluster_slug": cl.cluster_slug,
                            "score": cl.latest_score,
                            "weeks_active": cl.weeks_active,
                        },
                        created_at=ts,
                    )
                )
            if cl.trend_status == "rising" and (cl.growth_pct or 0.0) >= 25.0:
                candidates.append(
                    AlertDoc(
                        alert_key=f"cluster_rising:{watch.slug}:{cl.cluster_slug}:{week}",
                        kind="cluster_rising",
                        severity="info",
                        watch_slug=watch.slug,
                        title=f"Rising pain cluster (+{cl.growth_pct:.1f}%): {cl.title}",
                        message=(
                            f"Cụm `{cl.cluster_slug}` trong `{watch.slug}` tăng trưởng {cl.growth_pct:+.1f}% "
                            f"qua {cl.weeks_active} tuần ({cl.total_mentions} mentions)."
                        ),
                        payload={
                            "cluster_slug": cl.cluster_slug,
                            "growth_pct": cl.growth_pct,
                            "weeks_active": cl.weeks_active,
                        },
                        created_at=ts,
                    )
                )

    # 2. Paused cursors (connector health)
    paused = await repo.list_paused_cursors(now=ts)
    for cur in paused:
        candidates.append(
            AlertDoc(
                alert_key=f"connector_paused:{cur.connector}:{cur.query_key}:{week}",
                kind="connector_paused",
                severity="warning",
                title=f"Connector paused: {cur.connector}",
                message=(
                    f"Cursor `{cur.query_key}` của connector `{cur.connector}` đã lỗi "
                    f"{cur.consecutive_failures} lần liên tiếp và tạm dừng đến {cur.paused_until}."
                ),
                payload={
                    "connector": cur.connector,
                    "query_key": cur.query_key,
                    "consecutive_failures": cur.consecutive_failures,
                },
                created_at=ts,
            )
        )

    # 3. Quota near-exhaustion (>90%) or exhausted
    periods = [p for p in (period_key("day", ts), period_key("month", ts)) if p]
    usage_docs = await repo.list_quota_usage(periods)
    registry = build_default_registry(settings)
    for usage in usage_docs:
        conn = registry.get(usage.connector)
        limit = conn.quota.limit if conn and conn.quota.limit else None
        pct = (usage.units_used / limit) if limit else None
        if usage.exhausted or (pct is not None and pct >= settings.alert_quota_warn_pct):
            candidates.append(
                AlertDoc(
                    alert_key=f"quota_warning:{usage.connector}:{usage.period}",
                    kind="quota_warning",
                    severity="warning",
                    title=f"Quota warning: {usage.connector} ({usage.period})",
                    message=(
                        f"Connector `{usage.connector}` đã dùng {usage.units_used}"
                        + (f"/{limit} ({pct * 100:.0f}%)" if limit and pct is not None else "")
                        + f" trong kỳ {usage.period} (exhausted={usage.exhausted})."
                    ),
                    payload={
                        "connector": usage.connector,
                        "period": usage.period,
                        "units_used": usage.units_used,
                        "limit": limit,
                        "exhausted": usage.exhausted,
                    },
                    created_at=ts,
                )
            )

    created_alerts: list[AlertDoc] = []
    for cand in candidates:
        saved, is_new = await repo.create_alert_if_new(cand)
        if not is_new:
            continue
        channels = await _deliver_alert(saved, settings, http_client=http_client)
        if channels:
            await db.alerts.update_one(
                {"alert_key": saved.alert_key},
                {"$set": {"delivered_channels": channels}},
            )
            saved.delivered_channels = channels
        created_alerts.append(saved)

    return created_alerts


def _bucket_15m_key(ts: datetime) -> str:
    return f"{ts.strftime('%Y-%m-%dT%H')}:{ts.minute // 15 * 15:02d}"


async def _persist_and_deliver_candidates(
    candidates: Sequence[AlertDoc],
    settings: Settings,
    db: AsyncIOMotorDatabase,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> list[AlertDoc]:
    repo = CorpusRepository(db)
    created_alerts: list[AlertDoc] = []
    for cand in candidates:
        saved, is_new = await repo.create_alert_if_new(cand)
        if not is_new:
            continue
        channels = await _deliver_alert(saved, settings, http_client=http_client)
        if channels:
            await db.alerts.update_one(
                {"alert_key": saved.alert_key},
                {"$set": {"delivered_channels": channels}},
            )
            saved.delivered_channels = channels
        created_alerts.append(saved)
    return created_alerts


async def evaluate_and_dispatch_finops_alerts(
    settings: Settings,
    db: AsyncIOMotorDatabase,
    snapshots: Sequence[FinopsSnapshotDoc],
    anomalies: Sequence[dict[str, Any]] = (),
    *,
    now: datetime | None = None,
    http_client: httpx.AsyncClient | None = None,
    include_weekly_digest: bool = False,
) -> list[AlertDoc]:
    """Evaluate FinOps circuit-breaker anomalies, margin/override breaches & weekly studio digest.

    Deduplicates via MongoDB unique `alert_key`:
    - `finops_anomaly:{app_id}:{bucket_15m}` (severity="high")
    - `finops_margin_breach:{app_id}:{iso_day}` (severity="high")
    - `finops_override_breach:{app_id}:{iso_day}` (severity="high")
    - `studio_weekly_digest:{iso_week}` (severity="info")
    """
    ts = now or utcnow()
    bucket_15m = _bucket_15m_key(ts)
    iso_day = ts.strftime("%Y-%m-%d")
    iso_week = iso_week_key(ts)

    candidates: list[AlertDoc] = []

    # 1. 15-minute AI token burn circuit breaker anomalies
    for anom in anomalies:
        if not isinstance(anom, dict) or not anom.get("breached"):
            continue
        app_id = str(anom.get("app_id") or "").strip()
        if not app_id:
            continue
        raw_items = anom.get("anomalies") or []
        sanitized_items = [
            {
                "type": str(item.get("type", "")),
                "spend_usd": item.get("spend_usd"),
                "threshold_usd": item.get("threshold_usd"),
            }
            for item in raw_items
            if isinstance(item, dict)
        ]
        summary_parts = [
            f"{it['type']}=${it['spend_usd']} (limit ${it['threshold_usd']})"
            for it in sanitized_items
        ]
        detail = "; ".join(summary_parts) if summary_parts else "spend threshold breached"
        candidates.append(
            AlertDoc(
                alert_key=f"finops_anomaly:{app_id}:{bucket_15m}",
                kind="finops_anomaly",
                severity="high",
                title=f"FinOps AI burn anomaly: {app_id}",
                message=(
                    f"Circuit breaker triggered for `{app_id}` in window {bucket_15m}: "
                    f"{detail}."
                ),
                payload={
                    "app_id": app_id,
                    "bucket_15m": bucket_15m,
                    "app_hourly_cost_usd": anom.get("app_hourly_cost_usd"),
                    "anomalies": sanitized_items,
                },
                created_at=ts,
            )
        )

    # 2. Per-app margin & override rate breaches
    for snap in snapshots:
        margin_breach = (snap.net_revenue_usd > 0 and snap.gross_margin_pct < 60.0) or (
            snap.status == "RE-ARCHITECT"
            and "gross_margin_below_60pct" in (snap.reasons or [])
        )
        if margin_breach:
            candidates.append(
                AlertDoc(
                    alert_key=f"finops_margin_breach:{snap.app_id}:{iso_day}",
                    kind="finops_margin_breach",
                    severity="high",
                    title=f"FinOps margin breach ({snap.gross_margin_pct:.1f}%): {snap.app_id}",
                    message=(
                        f"App `{snap.app_id}` gross margin is {snap.gross_margin_pct:.1f}% (< 60%) "
                        f"with net revenue ${snap.net_revenue_usd:.2f}, AI cost ${snap.ai_cost_usd:.2f}, "
                        f"status={snap.status}."
                    ),
                    payload={
                        "app_id": snap.app_id,
                        "status": snap.status,
                        "gross_margin_pct": snap.gross_margin_pct,
                        "net_revenue_usd": snap.net_revenue_usd,
                        "ai_cost_usd": snap.ai_cost_usd,
                    },
                    created_at=ts,
                )
            )

        if snap.override_rate_pct > 35.0:
            candidates.append(
                AlertDoc(
                    alert_key=f"finops_override_breach:{snap.app_id}:{iso_day}",
                    kind="finops_override_breach",
                    severity="high",
                    title=f"FinOps override breach ({snap.override_rate_pct:.1f}%): {snap.app_id}",
                    message=(
                        f"App `{snap.app_id}` AI override rate reached {snap.override_rate_pct:.1f}% "
                        f"(> 35%, status={snap.status})."
                    ),
                    payload={
                        "app_id": snap.app_id,
                        "status": snap.status,
                        "override_rate_pct": snap.override_rate_pct,
                    },
                    created_at=ts,
                )
            )

    # 3. Weekly Sunday studio portfolio digest
    if include_weekly_digest and snapshots:
        lines = [
            (
                f"- {s.app_id} [{s.status}]: orders={s.paid_orders_count}, "
                f"net=${s.net_revenue_usd:.2f}, ai_cost=${s.ai_cost_usd:.2f}, "
                f"margin={s.gross_margin_pct:.1f}%, override={s.override_rate_pct:.1f}%, "
                f"share={s.share_rate_pct:.1f}%"
            )
            for s in snapshots
        ]
        candidates.append(
            AlertDoc(
                alert_key=f"studio_weekly_digest:{iso_week}",
                kind="studio_weekly_digest",
                severity="info",
                title=f"Studio Weekly FinOps Digest ({iso_week})",
                message="\n".join(lines),
                payload={
                    "iso_week": iso_week,
                    "app_count": len(snapshots),
                    "apps": [
                        {
                            "app_id": s.app_id,
                            "status": s.status,
                            "paid_orders_count": s.paid_orders_count,
                            "net_revenue_usd": s.net_revenue_usd,
                            "ai_cost_usd": s.ai_cost_usd,
                            "gross_margin_pct": s.gross_margin_pct,
                            "override_rate_pct": s.override_rate_pct,
                            "share_rate_pct": s.share_rate_pct,
                        }
                        for s in snapshots
                    ],
                },
                created_at=ts,
            )
        )

    return await _persist_and_deliver_candidates(
        candidates, settings, db, http_client=http_client
    )


async def dispatch_validation_decision_alert(
    settings: Settings,
    db: AsyncIOMotorDatabase,
    exp: ValidationExperimentDoc,
    decision: ValidationDecision,
    *,
    now: datetime | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> AlertDoc | None:
    """Dispatch a deduplicated Telegram/webhook alert when a 14-day experiment hits GO or KILL."""
    if decision.status not in ("go", "kill"):
        return None

    ts = now or utcnow()
    cand = AlertDoc(
        alert_key=f"validation_decision:{exp.experiment_id}:{decision.status}",
        kind="validation_decision",
        severity="high",
        watch_slug=exp.watch_slug,
        title=f"14-Day Validation Gate {decision.status.upper()}: {exp.app_id}",
        message=(
            f"Experiment `{exp.experiment_id}` ({exp.app_id}, {exp.segment.upper()}/{exp.market.upper()}) "
            f"flipped to {decision.status.upper()}: CTR={decision.ctr * 100:.1f}%, "
            f"Intent={decision.intent_rate * 100:.1f}%, Presell={decision.presell_rate * 100:.1f}%, "
            f"PaidOrders={exp.paid_orders}. Reasons: {', '.join(decision.reasons)}."
        ),
        payload={
            "experiment_id": exp.experiment_id,
            "app_id": exp.app_id,
            "status": decision.status,
            "ctr": round(decision.ctr, 4),
            "intent_rate": round(decision.intent_rate, 4),
            "presell_rate": round(decision.presell_rate, 4),
            "reasons": list(decision.reasons),
        },
        created_at=ts,
    )
    created = await _persist_and_deliver_candidates(
        [cand], settings, db, http_client=http_client
    )
    return created[0] if created else None
