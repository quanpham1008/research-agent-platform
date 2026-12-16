"""Part 4: Opportunity & system health alert evaluator with Telegram/Webhook delivery and Mongo deduplication."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.persistence_tracker import iso_week_key
from app.config.settings import Settings
from collection.quota import period_key
from connectors.registry import build_default_registry
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import AlertDoc
from persistence.models.documents import utcnow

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
                logger.warning("Alert Telegram delivery failed: %s", exc)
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
    watches = (
        [w] if watch_slug and (w := await repo.get_watch_by_slug(watch_slug)) else await repo.list_watches(active_only=True)
    )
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
