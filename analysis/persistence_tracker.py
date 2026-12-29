"""Part 2: Cross-week persistent cluster tracking, centroid computation, and weekly time-series trends."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Sequence

from motor.motor_asyncio import AsyncIOMotorDatabase
import numpy as np

from analysis.cluster import PainCluster
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import ClusterMetricDoc, PersistentClusterDoc, WatchDoc
from persistence.models.documents import utcnow


def iso_week_key(dt: datetime | None, fallback: datetime | None = None) -> str:
    ts = dt or fallback or utcnow()
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    iso = ts.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


@dataclass
class ClusterPersistenceSummary:
    cluster_slug: str
    weeks_active: int
    growth_pct: float | None
    trend_status: str  # emerging | rising | persistent | steady | declining | spike
    weekly_counts: dict[str, int]
    centroid: list[float] | None = None


def compute_centroid(cluster: PainCluster) -> list[float] | None:
    vecs = [s.embedding for s in cluster.signals if s.embedding]
    if not vecs:
        return None
    dim = len(vecs[0])
    compatible = [v for v in vecs if len(v) == dim]
    if not compatible:
        return None
    mat = np.array(compatible, dtype=np.float64)
    mean = mat.mean(axis=0)
    norm = float(np.linalg.norm(mean))
    if norm > 0:
        mean = mean / norm
    return [round(float(x), 6) for x in mean.tolist()]


def summarize_weekly_series(
    cluster_slug: str,
    weekly_counts: dict[str, int],
    *,
    centroid: list[float] | None = None,
) -> ClusterPersistenceSummary:
    """Classify multi-week trend status & growth from ordered ISO-week mention counts."""
    non_zero = {w: c for w, c in sorted(weekly_counts.items()) if c > 0}
    weeks_active = len(non_zero)
    if weeks_active == 0:
        return ClusterPersistenceSummary(
            cluster_slug=cluster_slug,
            weeks_active=0,
            growth_pct=None,
            trend_status="emerging",
            weekly_counts={},
            centroid=centroid,
        )

    total = sum(non_zero.values())
    max_week = max(non_zero.values())

    if weeks_active == 1:
        status = "spike" if total >= 10 else "emerging"
        return ClusterPersistenceSummary(
            cluster_slug=cluster_slug,
            weeks_active=1,
            growth_pct=None,
            trend_status=status,
            weekly_counts=non_zero,
            centroid=centroid,
        )

    ordered_counts = [c for _, c in sorted(non_zero.items())]
    # Compare recent half (up to 4 weeks) vs earlier half
    split = max(1, len(ordered_counts) - min(4, len(ordered_counts) // 2))
    earlier = ordered_counts[:split]
    recent = ordered_counts[split:]
    prev_avg = sum(earlier) / len(earlier)
    curr_avg = sum(recent) / len(recent)
    growth_pct = round(((curr_avg - prev_avg) / max(prev_avg, 1.0)) * 100.0, 1)

    if weeks_active <= 2 and (max_week / max(total, 1)) >= 0.80 and total >= 8:
        status = "spike"
    elif growth_pct >= 20.0:
        status = "rising"
    elif weeks_active >= 3 and growth_pct >= -10.0:
        status = "persistent"
    elif growth_pct < -10.0:
        status = "declining"
    else:
        status = "steady"

    return ClusterPersistenceSummary(
        cluster_slug=cluster_slug,
        weeks_active=weeks_active,
        growth_pct=growth_pct,
        trend_status=status,
        weekly_counts=non_zero,
        centroid=centroid,
    )


async def track_clusters_over_time(
    db: AsyncIOMotorDatabase | None,
    watch: WatchDoc,
    clusters: Sequence[PainCluster],
    *,
    now: datetime | None = None,
) -> dict[str, ClusterPersistenceSummary]:
    """Build weekly metrics from signals + historical Mongo snapshots, and return persistence summaries."""
    ts = now or utcnow()
    repo = CorpusRepository(db) if db is not None else None
    summaries: dict[str, ClusterPersistenceSummary] = {}

    for cl in clusters:
        by_week_signals: dict[str, list] = defaultdict(list)
        for sig in cl.signals:
            w = iso_week_key(sig.published_at, fallback=ts)
            by_week_signals[w].append(sig)

        weekly_counts: dict[str, int] = {}
        # Merge existing stored metrics so older scrubbed weeks stay in the time series
        if repo is not None:
            existing = await repo.list_cluster_metrics(watch.slug, cl.slug, limit=104)
            for m in existing:
                weekly_counts[m.week] = m.mentions

        for week, sigs in by_week_signals.items():
            weekly_counts[week] = max(weekly_counts.get(week, 0), len(sigs))
            if repo is not None:
                authors = {s.author_hash or s.item_id for s in sigs}
                plats = {s.platform for s in sigs}
                avg_sev = round(sum(s.severity for s in sigs) / len(sigs), 2)
                wtp_exp = sum(1 for s in sigs if s.wtp_signal == "explicit")
                await repo.upsert_cluster_metric(
                    ClusterMetricDoc(
                        watch_slug=watch.slug,
                        cluster_slug=cl.slug,
                        week=week,
                        mentions=weekly_counts[week],
                        unique_authors=len(authors),
                        platforms_count=len(plats),
                        avg_severity=avg_sev,
                        wtp_explicit_count=wtp_exp,
                        recorded_at=ts,
                    )
                )

        centroid = compute_centroid(cl)
        summaries[cl.slug] = summarize_weekly_series(
            cl.slug, weekly_counts, centroid=centroid
        )
    return summaries


async def persist_scored_clusters(
    db: AsyncIOMotorDatabase | None,
    watch: WatchDoc,
    opportunities: Sequence,
    summaries: dict[str, ClusterPersistenceSummary],
    *,
    now: datetime | None = None,
) -> list[PersistentClusterDoc]:
    """Persist scored clusters to `pain_clusters` and update latest score in current week metric."""
    if db is None:
        return []
    ts = now or utcnow()
    current_week = iso_week_key(ts)
    repo = CorpusRepository(db)
    persisted: list[PersistentClusterDoc] = []

    for opp in opportunities:
        cl: PainCluster = opp.cluster
        summary = summaries.get(cl.slug) or summarize_weekly_series(cl.slug, {})
        evidence_quotes = [
            {
                "quote": q.excerpt,
                "platform": q.platform,
                "market": q.market,
                "rating": q.rating,
                "url": q.url,
                "kind": q.kind,
            }
            for q in cl.top_quotes[:5]
        ]
        item_content_hashes = list(
            dict.fromkeys(
                s.content_hash for s in cl.signals if getattr(s, "content_hash", "")
            )
        )[:100]
        confidence = opp.reliability.confidence if opp.reliability else None
        reliability_score = opp.reliability.confidence_score if opp.reliability else None
        platform_verdict = opp.app_vs_web.recommendation if opp.app_vs_web else None
        doc = PersistentClusterDoc(
            watch_slug=watch.slug,
            watch_id=watch.id,
            cluster_slug=cl.slug,
            title=cl.title,
            description=cl.description,
            centroid=summary.centroid,
            first_seen_at=ts,
            last_seen_at=ts,
            weeks_active=max(1, summary.weeks_active),
            total_mentions=cl.capped_mentions,
            unique_authors=cl.unique_authors,
            platforms=list(cl.platforms),
            markets=list(cl.markets),
            latest_score=opp.total_score,
            latest_verdict=opp.verdict,
            feature_snapshot={
                "odi": round(max(0.05, min(1.0, opp.odi_score / 20.0)), 4),
                "freq": float(opp.freq_norm),
                "wtp": float(opp.wtp_norm),
                "trend": float(opp.trend_norm),
                "feasibility": float(opp.feasibility_norm),
            },
            growth_pct=summary.growth_pct,
            trend_status=summary.trend_status,  # type: ignore[arg-type]
            evidence_quotes=evidence_quotes,
            item_content_hashes=item_content_hashes,
            confidence=confidence,  # type: ignore[arg-type]
            reliability_score=reliability_score,
            platform_verdict=platform_verdict,
            wtp_explicit_count=cl.wtp_explicit_count,
            top_terms=list(cl.top_terms),
            updated_at=ts,
        )
        saved = await repo.upsert_persistent_cluster(doc)
        persisted.append(saved)

        # Stamp latest score onto current week metric if present
        await db.cluster_metrics.update_one(
            {
                "watch_slug": watch.slug,
                "cluster_slug": cl.slug,
                "week": current_week,
            },
            {"$set": {"score": opp.total_score}},
        )

    return persisted
