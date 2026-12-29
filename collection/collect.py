"""Collection job orchestrator: watches -> planned queries -> parallel connectors -> normalize -> bulk upsert."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
from typing import Awaitable, Callable

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config.settings import Settings
from collection.normalize import ConfigurationError, normalize_draft, require_salt
from collection.planner import PlannedQuery, plan_queries_for_watch
from collection.quota import QuotaLedger
from connectors.base import Connector, ConnectorResult
from connectors.registry import ConnectorRegistry, build_default_registry
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import (
    ConnectorRunStats,
    JobRunDoc,
    JobStatus,
)
from persistence.models.documents import utcnow

logger = logging.getLogger(__name__)

RETRY_BACKOFF_SECONDS: tuple[float, ...] = (2.0, 8.0)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


async def _run_connector_queries(
    connector: Connector,
    planned_queries: list[PlannedQuery],
    *,
    budget: int,
    repo: CorpusRepository,
    ledger: QuotaLedger,
    salt: str,
    max_items: int,
    sleep_fn: Callable[[float], Awaitable[None]],
    now_fn: Callable[[], datetime],
) -> ConnectorRunStats:
    """Execute planned queries sequentially for one connector with retries, quota, and cursor persistence."""
    stats = ConnectorRunStats()
    if budget <= 0 or max_items <= 0:
        return stats
    remaining_budget_by_watch: dict[str, int] = {}
    remaining_items_by_watch: dict[str, int] = {}
    executed_queries = 0

    for pq in planned_queries:
        watch_id = pq.query.watch_id
        remaining_budget = remaining_budget_by_watch.setdefault(watch_id, budget)
        remaining_items = remaining_items_by_watch.setdefault(watch_id, max_items)
        if remaining_budget <= 0 or remaining_items <= 0:
            continue

        now = _as_utc(now_fn())
        assert now is not None
        cursor = await repo.get_cursor(watch_id, connector.name, pq.query_key)
        if cursor and cursor.paused_until:
            paused_until = _as_utc(cursor.paused_until)
            if paused_until and paused_until > now:
                continue

        if executed_queries > 0 and connector.min_delay_seconds > 0:
            await sleep_fn(connector.min_delay_seconds)
        executed_queries += 1

        query = pq.query
        query.since = _as_utc(cursor.since) if cursor else None
        query.page_token = cursor.page_token if cursor else None
        query.last_seen_ids = list(cursor.last_seen_ids) if cursor else []
        query.limit = min(query.limit, remaining_items)

        res: ConnectorResult | None = None
        for attempt in range(len(RETRY_BACKOFF_SECONDS) + 1):
            res = await connector.collect(query, remaining_budget_by_watch[watch_id])
            if res.quota_used > 0:
                await ledger.record(
                    connector.name,
                    connector.quota,
                    units=res.quota_used,
                    calls=1,
                    now=now_fn(),
                )
                stats.quota_used += res.quota_used
                remaining_budget_by_watch[watch_id] = max(
                    0, remaining_budget_by_watch[watch_id] - res.quota_used
                )

            if res.error is None or remaining_budget_by_watch[watch_id] <= 0:
                break
            if (
                res.error.kind in ("TRANSIENT", "RATE_LIMITED")
                and res.error.retryable
                and attempt < len(RETRY_BACKOFF_SECONDS)
            ):
                await sleep_fn(RETRY_BACKOFF_SECONDS[attempt])
                continue
            break

        assert res is not None
        if res.error is not None:
            err = res.error
            stats.errors.append(f"{err.kind}: {err.message}")
            if err.kind == "QUOTA_EXHAUSTED":
                if connector.quota.limit is None:
                    # Unbounded connector (e.g. v2ex delegating to web): stop remaining queries without locking out itself.
                    break
                if res.quota_used <= 0:
                    # Local per-watch budget was insufficient; skip this watch without marking period exhausted.
                    remaining_budget_by_watch[watch_id] = 0
                    continue
                await ledger.mark_exhausted(connector.name, connector.quota, now=now_fn())
                break
            if err.kind == "AUTH":
                break
            if err.kind == "BAD_QUERY":
                await repo.record_cursor_failure(
                    query.watch_id,
                    connector.name,
                    pq.query_key,
                    increment_failures=False,
                    now=now_fn(),
                )
                continue
            await repo.record_cursor_failure(
                query.watch_id,
                connector.name,
                pq.query_key,
                increment_failures=True,
                now=now_fn(),
            )
            continue

        normalized = [
            normalize_draft(
                draft,
                watch_id=query.watch_id,
                market=query.market,
                query_lang=query.lang,
                salt=salt,
                now=now_fn(),
            )
            for draft in res.items
        ]
        stats.fetched += len(normalized)
        remaining_items_by_watch[watch_id] = max(
            0, remaining_items_by_watch[watch_id] - len(normalized)
        )

        try:
            new_cnt, upd_cnt = await repo.bulk_upsert_items(normalized)
        except Exception as exc:
            logger.exception("bulk_upsert_items failed for %s", connector.name)
            stats.errors.append(f"PERSIST_ERROR: {exc}")
            # Do not advance cursor when persistence fails so items can be retried next run.
            continue

        stats.new += new_cnt
        stats.updated += upd_cnt

        new_seen = [it.platform_item_id for it in normalized] + query.last_seen_ids
        await repo.save_cursor_success(
            query.watch_id,
            connector.name,
            pq.query_key,
            since=res.newest_seen or query.since,
            page_token=(
                res.next_page_token
                if getattr(connector, "persist_page_token", False)
                else None
            ),
            seen_ids=new_seen,
            now=now_fn(),
        )

    return stats


async def run_collect(
    settings: Settings,
    db: AsyncIOMotorDatabase,
    *,
    watch_slug: str | None = None,
    registry: ConnectorRegistry | None = None,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
    now_fn: Callable[[], datetime] = utcnow,
) -> JobRunDoc:
    """Run one collection cycle across matching active watches and registered connectors."""
    repo = CorpusRepository(db)
    job_doc = JobRunDoc(
        job="collect",
        watch_slug=watch_slug,
        status="running",
        started_at=now_fn(),
    )
    job_id = await repo.create_job_run(job_doc)
    job_doc.id = job_id

    try:
        salt = require_salt(settings.author_hash_salt)
        if watch_slug is not None:
            w = await repo.get_watch_by_slug(watch_slug)
            if w is None:
                raise LookupError(f"Watch not found: {watch_slug}")
            watches = [w]
        else:
            watches = await repo.list_watches(active_only=True)
    except (ConfigurationError, LookupError) as exc:
        finished_at = now_fn()
        await repo.finish_job_run(
            job_id, status="failed", stats={}, error=str(exc), finished_at=finished_at
        )
        job_doc.status = "failed"
        job_doc.error = str(exc)
        job_doc.finished_at = finished_at
        return job_doc
    except Exception as exc:
        logger.exception("Collect setup failed")
        finished_at = now_fn()
        await repo.finish_job_run(
            job_id, status="failed", stats={}, error=str(exc), finished_at=finished_at
        )
        job_doc.status = "failed"
        job_doc.error = str(exc)
        job_doc.finished_at = finished_at
        return job_doc

    ledger = QuotaLedger(repo, settings)
    active_count = max(1, len(watches))
    reg = registry or build_default_registry(
        settings, quota_ledger=ledger, active_watch_count=active_count
    )

    by_connector: dict[str, list[PlannedQuery]] = {}
    for watch in watches:
        for pq in plan_queries_for_watch(watch, reg, settings):
            by_connector.setdefault(pq.connector, []).append(pq)

    tasks: list[tuple[str, Awaitable[ConnectorRunStats]]] = []
    for conn_name, queries in by_connector.items():
        conn = reg.get(conn_name)
        if conn is None:
            continue
        budget = await ledger.budget_for(
            conn_name, conn.quota, active_watch_count=active_count, now=now_fn()
        )
        tasks.append(
            (
                conn_name,
                _run_connector_queries(
                    conn,
                    queries,
                    budget=budget,
                    repo=repo,
                    ledger=ledger,
                    salt=salt,
                    max_items=settings.max_items_per_connector_run,
                    sleep_fn=sleep_fn,
                    now_fn=now_fn,
                ),
            )
        )

    stats_by_conn: dict[str, ConnectorRunStats] = {}
    if tasks:
        results = await asyncio.gather(
            *(t for _, t in tasks), return_exceptions=True
        )
        for (conn_name, _), outcome in zip(tasks, results):
            if isinstance(outcome, Exception):
                logger.error("Connector %s raised unexpectedly", conn_name, exc_info=outcome)
                stats_by_conn[conn_name] = ConnectorRunStats(
                    errors=[f"UNEXPECTED: {outcome}"]
                )
            else:
                stats_by_conn[conn_name] = outcome

    any_errors = any(bool(s.errors) for s in stats_by_conn.values())
    status: JobStatus = "partial" if any_errors else "done"
    finished_at = now_fn()
    await repo.finish_job_run(
        job_id, status=status, stats=stats_by_conn, finished_at=finished_at
    )
    job_doc.status = status
    job_doc.stats = stats_by_conn
    job_doc.finished_at = finished_at
    return job_doc
