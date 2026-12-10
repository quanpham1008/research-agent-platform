"""External demand cross-verification via SerpApi Google Trends (with MongoDB caching)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import logging
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config.settings import Settings
from collection.quota import period_key
from persistence.corpus_repository import CorpusRepository
from persistence.models.documents import utcnow

logger = logging.getLogger(__name__)

SERPAPI_URL = "https://serpapi.com/search.json"
CACHE_TTL_DAYS = 7


@dataclass
class TrendCheck:
    query: str
    geo: str  # VN | US | ""
    avg_interest: float | None = None
    peak_interest: int | None = None
    recent_3m_avg: float | None = None
    prev_3m_avg: float | None = None
    momentum_pct: float | None = None
    direction: str = "unknown"  # rising | steady | declining | low_volume | unknown
    rising_queries: list[str] = field(default_factory=list)
    source: str = "serpapi:google_trends"
    cached: bool = False
    error: str | None = None


def parse_trends_timeseries(
    query: str, geo: str, payload: dict[str, Any]
) -> TrendCheck:
    """Compute 12-month interest stats & momentum from SerpApi google_trends TIMESERIES JSON."""
    iot = payload.get("interest_over_time") or {}
    timeline = iot.get("timeline_data") or []
    values: list[int] = []
    for point in timeline:
        if not isinstance(point, dict):
            continue
        vals = point.get("values") or []
        if vals and isinstance(vals[0], dict):
            raw = vals[0].get("extracted_value")
            if isinstance(raw, (int, float)):
                values.append(int(raw))

    if not values:
        return TrendCheck(
            query=query,
            geo=geo,
            avg_interest=0.0,
            peak_interest=0,
            direction="low_volume",
        )

    avg_val = round(sum(values) / len(values), 1)
    peak_val = max(values)

    # Compare most recent ~13 weeks (~3 months) vs prior ~13 weeks (or halves for shorter series)
    window = min(13, max(1, len(values) // 2))
    recent = values[-window:]
    prev = values[-2 * window : -window] if len(values) >= 2 * window else values[:window]
    recent_avg = round(sum(recent) / len(recent), 1)
    prev_avg = round(sum(prev) / len(prev), 1)

    if prev_avg > 0:
        momentum = round(((recent_avg - prev_avg) / prev_avg) * 100.0, 1)
    else:
        momentum = 100.0 if recent_avg > 0 else 0.0

    if avg_val < 15.0:
        direction = "low_volume"
    elif momentum >= 10.0:
        direction = "rising"
    elif momentum <= -10.0:
        direction = "declining"
    else:
        direction = "steady"

    return TrendCheck(
        query=query,
        geo=geo,
        avg_interest=avg_val,
        peak_interest=peak_val,
        recent_3m_avg=recent_avg,
        prev_3m_avg=prev_avg,
        momentum_pct=momentum,
        direction=direction,
    )


async def fetch_google_trend(
    query: str,
    geo: str,
    settings: Settings,
    *,
    db: AsyncIOMotorDatabase | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> TrendCheck:
    """Fetch 12-month Google Trends via SerpApi, cached in Mongo `validation_cache`."""
    cache_key = f"gtrends:{geo.upper()}:{query.strip().lower()}"
    now = utcnow()

    if db is not None:
        cached_doc = await db.validation_cache.find_one({"cache_key": cache_key})
        if cached_doc:
            exp = cached_doc.get("expires_at")
            if isinstance(exp, datetime):
                exp_utc = exp.replace(tzinfo=timezone.utc) if exp.tzinfo is None else exp.astimezone(timezone.utc)
                if exp_utc > now:
                    data = cached_doc.get("result") or {}
                    return TrendCheck(
                        query=query,
                        geo=geo,
                        avg_interest=data.get("avg_interest"),
                        peak_interest=data.get("peak_interest"),
                        recent_3m_avg=data.get("recent_3m_avg"),
                        prev_3m_avg=data.get("prev_3m_avg"),
                        momentum_pct=data.get("momentum_pct"),
                        direction=data.get("direction", "unknown"),
                        rising_queries=list(data.get("rising_queries") or []),
                        cached=True,
                    )

    api_key = settings.serpapi_api_key
    if not api_key:
        return TrendCheck(
            query=query,
            geo=geo,
            direction="unknown",
            error="SERPAPI_API_KEY not configured",
        )

    client = http_client or httpx.AsyncClient(timeout=30.0)
    close_after = http_client is None
    try:
        try:
            resp = await client.get(
                SERPAPI_URL,
                params={
                    "engine": "google_trends",
                    "q": query,
                    "geo": geo.upper(),
                    "date": "today 12-m",
                    "data_type": "TIMESERIES",
                    "api_key": api_key,
                },
            )
        except httpx.HTTPError as exc:
            return TrendCheck(
                query=query, geo=geo, direction="unknown", error=f"SerpApi HTTP error: {exc}"
            )
    finally:
        if close_after:
            await client.aclose()

    if db is not None:
        repo = CorpusRepository(db)
        pk = period_key("month", now)
        if pk:
            await repo.increment_quota_usage("google_trends", pk, units=1, calls=1)

    if resp.status_code != 200:
        return TrendCheck(
            query=query,
            geo=geo,
            direction="unknown",
            error=f"SerpApi HTTP {resp.status_code}: {resp.text[:160]}",
        )

    try:
        payload = resp.json()
    except ValueError as exc:
        return TrendCheck(
            query=query, geo=geo, direction="unknown", error=f"Invalid JSON: {exc}"
        )

    if not isinstance(payload, dict):
        return TrendCheck(query=query, geo=geo, direction="unknown", error="Unexpected payload")

    if payload.get("error"):
        return TrendCheck(
            query=query, geo=geo, direction="unknown", error=str(payload["error"])
        )

    result = parse_trends_timeseries(query, geo, payload)

    if db is not None:
        await db.validation_cache.update_one(
            {"cache_key": cache_key},
            {
                "$set": {
                    "cache_key": cache_key,
                    "result": {
                        "avg_interest": result.avg_interest,
                        "peak_interest": result.peak_interest,
                        "recent_3m_avg": result.recent_3m_avg,
                        "prev_3m_avg": result.prev_3m_avg,
                        "momentum_pct": result.momentum_pct,
                        "direction": result.direction,
                        "rising_queries": result.rising_queries,
                    },
                    "updated_at": now,
                    "expires_at": now + timedelta(days=CACHE_TTL_DAYS),
                }
            },
            upsert=True,
        )

    return result
