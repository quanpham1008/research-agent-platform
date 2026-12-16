"""Async MongoDB repository for watches, items, cursors, quota_usage, and job_runs."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument, UpdateOne
from pymongo.errors import DuplicateKeyError

from persistence.models.corpus import (
    AlertDoc,
    ClusterMetricDoc,
    ConnectorRunStats,
    CursorDoc,
    ExtractedPainDoc,
    ItemDoc,
    JobRunDoc,
    JobStatus,
    OpportunityReviewDoc,
    PersistentClusterDoc,
    QuotaUsageDoc,
    ScoringCalibrationDoc,
    WatchDoc,
)
from persistence.models.documents import utcnow

MAX_LAST_SEEN_IDS = 50
FAILURE_PAUSE_THRESHOLD = 5
FAILURE_PAUSE_DAYS = 7


class DuplicateWatchError(ValueError):
    """Raised when attempting to create a watch with an existing slug."""


class CorpusRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # watches
    # ------------------------------------------------------------------
    async def create_watch(self, doc: WatchDoc) -> WatchDoc:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        try:
            res = await self.db.watches.insert_one(payload)
        except DuplicateKeyError as exc:
            raise DuplicateWatchError(f"Watch slug already exists: {doc.slug}") from exc
        payload["_id"] = str(res.inserted_id)
        return WatchDoc.model_validate(payload)

    async def get_watch_by_slug(self, slug: str) -> WatchDoc | None:
        raw = await self.db.watches.find_one({"slug": slug})
        if not raw:
            return None
        raw["_id"] = str(raw["_id"])
        return WatchDoc.model_validate(raw)

    async def list_watches(self, *, active_only: bool = False) -> list[WatchDoc]:
        flt: dict[str, Any] = {"active": True} if active_only else {}
        out: list[WatchDoc] = []
        async for raw in self.db.watches.find(flt).sort("created_at", 1):
            raw["_id"] = str(raw["_id"])
            out.append(WatchDoc.model_validate(raw))
        return out

    async def update_watch(self, slug: str, updates: dict[str, Any]) -> WatchDoc | None:
        set_doc = dict(updates)
        set_doc["updated_at"] = utcnow()
        res = await self.db.watches.find_one_and_update(
            {"slug": slug},
            {"$set": set_doc},
            return_document=ReturnDocument.AFTER,
        )
        if not res:
            return None
        res["_id"] = str(res["_id"])
        return WatchDoc.model_validate(res)

    # ------------------------------------------------------------------
    # items
    # ------------------------------------------------------------------
    async def bulk_upsert_items(self, items: list[ItemDoc]) -> tuple[int, int]:
        """Upsert items by (platform, platform_item_id). Returns (new_count, updated_count)."""
        if not items:
            return (0, 0)

        ops: list[UpdateOne] = []
        for item in items:
            d = item.model_dump(by_alias=True, exclude={"id"})
            d.pop("_id", None)
            watch_ids = list(dict.fromkeys(d.pop("watch_ids", [])))
            engagement = d.pop("engagement", {})
            updated_at = d.pop("updated_at", utcnow())

            update_doc: dict[str, Any] = {
                "$setOnInsert": d,
                "$set": {
                    "engagement": engagement,
                    "updated_at": updated_at,
                },
            }
            if watch_ids:
                update_doc["$addToSet"] = {"watch_ids": {"$each": watch_ids}}
            else:
                d["watch_ids"] = []

            ops.append(
                UpdateOne(
                    {
                        "platform": item.platform,
                        "platform_item_id": item.platform_item_id,
                    },
                    update_doc,
                    upsert=True,
                )
            )

        res = await self.db.items.bulk_write(ops, ordered=False)
        new_count = int(res.upserted_count)
        updated_count = int(res.matched_count)
        return (new_count, updated_count)

    # ------------------------------------------------------------------
    # cursors
    # ------------------------------------------------------------------
    async def get_cursor(
        self, watch_id: str, connector: str, query_key: str
    ) -> CursorDoc | None:
        raw = await self.db.cursors.find_one(
            {
                "watch_id": watch_id,
                "connector": connector,
                "query_key": query_key,
            }
        )
        if not raw:
            return None
        raw["_id"] = str(raw["_id"])
        return CursorDoc.model_validate(raw)

    async def save_cursor_success(
        self,
        watch_id: str,
        connector: str,
        query_key: str,
        *,
        since: datetime | None,
        page_token: str | None,
        seen_ids: list[str],
        now: datetime | None = None,
    ) -> None:
        ts = now or utcnow()
        deduped_seen = list(dict.fromkeys(seen_ids))[:MAX_LAST_SEEN_IDS]
        set_doc: dict[str, Any] = {
            "page_token": page_token,
            "last_seen_ids": deduped_seen,
            "last_ok_at": ts,
            "consecutive_failures": 0,
            "paused_until": None,
        }
        if since is not None:
            set_doc["since"] = since
        await self.db.cursors.update_one(
            {
                "watch_id": watch_id,
                "connector": connector,
                "query_key": query_key,
            },
            {"$set": set_doc},
            upsert=True,
        )

    async def record_cursor_failure(
        self,
        watch_id: str,
        connector: str,
        query_key: str,
        *,
        increment_failures: bool,
        now: datetime | None = None,
    ) -> int:
        if not increment_failures:
            existing = await self.get_cursor(watch_id, connector, query_key)
            return existing.consecutive_failures if existing else 0

        ts = now or utcnow()
        flt = {
            "watch_id": watch_id,
            "connector": connector,
            "query_key": query_key,
        }
        doc = await self.db.cursors.find_one_and_update(
            flt,
            {
                "$inc": {"consecutive_failures": 1},
                "$setOnInsert": {"last_seen_ids": []},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        failures = int(doc.get("consecutive_failures", 1))
        if failures >= FAILURE_PAUSE_THRESHOLD:
            await self.db.cursors.update_one(
                flt,
                {"$set": {"paused_until": ts + timedelta(days=FAILURE_PAUSE_DAYS)}},
            )
        return failures

    # ------------------------------------------------------------------
    # quota_usage
    # ------------------------------------------------------------------
    async def get_quota_usage(self, connector: str, period: str) -> QuotaUsageDoc | None:
        raw = await self.db.quota_usage.find_one(
            {"connector": connector, "period": period}
        )
        if not raw:
            return None
        raw["_id"] = str(raw["_id"])
        return QuotaUsageDoc.model_validate(raw)

    async def increment_quota_usage(
        self, connector: str, period: str, *, units: int, calls: int = 1
    ) -> None:
        await self.db.quota_usage.update_one(
            {"connector": connector, "period": period},
            {
                "$inc": {"units_used": int(units), "calls": int(calls)},
                "$set": {"updated_at": utcnow()},
                "$setOnInsert": {"exhausted": False},
            },
            upsert=True,
        )

    async def mark_quota_exhausted(
        self, connector: str, period: str, *, limit: int | None = None
    ) -> None:
        set_doc: dict[str, Any] = {"exhausted": True, "updated_at": utcnow()}
        update: dict[str, Any] = {"$set": set_doc}
        if limit is not None:
            update["$max"] = {"units_used": int(limit)}
        await self.db.quota_usage.update_one(
            {"connector": connector, "period": period},
            update,
            upsert=True,
        )

    async def list_quota_usage(self, periods: list[str]) -> list[QuotaUsageDoc]:
        flt: dict[str, Any] = {"period": {"$in": periods}} if periods else {}
        out: list[QuotaUsageDoc] = []
        async for raw in self.db.quota_usage.find(flt).sort("connector", 1):
            raw["_id"] = str(raw["_id"])
            out.append(QuotaUsageDoc.model_validate(raw))
        return out

    # ------------------------------------------------------------------
    # job_runs
    # ------------------------------------------------------------------
    async def create_job_run(self, doc: JobRunDoc) -> str:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        res = await self.db.job_runs.insert_one(payload)
        return str(res.inserted_id)

    async def finish_job_run(
        self,
        job_run_id: str,
        *,
        status: JobStatus,
        stats: dict[str, ConnectorRunStats],
        error: str | None = None,
        finished_at: datetime | None = None,
    ) -> None:
        await self.db.job_runs.update_one(
            {"_id": ObjectId(job_run_id)},
            {
                "$set": {
                    "status": status,
                    "stats": {k: v.model_dump() for k, v in stats.items()},
                    "error": error,
                    "finished_at": finished_at or utcnow(),
                }
            },
        )

    async def list_job_runs(self, limit: int = 20) -> list[JobRunDoc]:
        out: list[JobRunDoc] = []
        async for raw in (
            self.db.job_runs.find({}).sort("started_at", -1).limit(limit)
        ):
            raw["_id"] = str(raw["_id"])
            out.append(JobRunDoc.model_validate(raw))
        return out

    # ------------------------------------------------------------------
    # Part 2: extracted_pains (LLM extraction cache)
    # ------------------------------------------------------------------
    async def get_extracted_pains_by_hashes(
        self, content_hashes: list[str], *, extractor_version: str, model: str
    ) -> dict[str, ExtractedPainDoc]:
        if not content_hashes:
            return {}
        out: dict[str, ExtractedPainDoc] = {}
        cursor = self.db.extracted_pains.find(
            {
                "content_hash": {"$in": list(dict.fromkeys(content_hashes))},
                "extractor_version": extractor_version,
                "model": model,
            }
        )
        async for raw in cursor:
            raw["_id"] = str(raw["_id"])
            doc = ExtractedPainDoc.model_validate(raw)
            out[doc.content_hash] = doc
        return out

    async def upsert_extracted_pains(self, docs: list[ExtractedPainDoc]) -> int:
        if not docs:
            return 0
        ops: list[UpdateOne] = []
        for doc in docs:
            payload = doc.model_dump(by_alias=True, exclude={"id"})
            payload.pop("_id", None)
            ops.append(
                UpdateOne(
                    {
                        "content_hash": doc.content_hash,
                        "extractor_version": doc.extractor_version,
                        "model": doc.model,
                    },
                    {"$set": payload},
                    upsert=True,
                )
            )
        res = await self.db.extracted_pains.bulk_write(ops, ordered=False)
        return int(res.upserted_count + res.modified_count)

    # ------------------------------------------------------------------
    # Part 2: pain_clusters & cluster_metrics (cross-week persistence)
    # ------------------------------------------------------------------
    async def upsert_persistent_cluster(
        self, doc: PersistentClusterDoc
    ) -> PersistentClusterDoc:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        first_seen = payload.pop("first_seen_at", utcnow())
        res = await self.db.pain_clusters.find_one_and_update(
            {"watch_slug": doc.watch_slug, "cluster_slug": doc.cluster_slug},
            {
                "$set": payload,
                "$setOnInsert": {"first_seen_at": first_seen},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        res["_id"] = str(res["_id"])
        return PersistentClusterDoc.model_validate(res)

    async def get_persistent_cluster(
        self, watch_slug: str, cluster_slug: str
    ) -> PersistentClusterDoc | None:
        raw = await self.db.pain_clusters.find_one(
            {"watch_slug": watch_slug, "cluster_slug": cluster_slug}
        )
        if not raw:
            return None
        raw["_id"] = str(raw["_id"])
        return PersistentClusterDoc.model_validate(raw)

    async def list_persistent_clusters(
        self, watch_slug: str, *, min_score: float = 0.0, limit: int = 50
    ) -> list[PersistentClusterDoc]:
        flt: dict[str, Any] = {"watch_slug": watch_slug}
        if min_score > 0:
            flt["latest_score"] = {"$gte": float(min_score)}
        out: list[PersistentClusterDoc] = []
        async for raw in (
            self.db.pain_clusters.find(flt).sort("latest_score", -1).limit(limit)
        ):
            raw["_id"] = str(raw["_id"])
            out.append(PersistentClusterDoc.model_validate(raw))
        return out

    async def upsert_cluster_metric(self, doc: ClusterMetricDoc) -> None:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        await self.db.cluster_metrics.update_one(
            {
                "watch_slug": doc.watch_slug,
                "cluster_slug": doc.cluster_slug,
                "week": doc.week,
            },
            {"$set": payload},
            upsert=True,
        )

    async def list_cluster_metrics(
        self, watch_slug: str, cluster_slug: str | None = None, *, limit: int = 52
    ) -> list[ClusterMetricDoc]:
        flt: dict[str, Any] = {"watch_slug": watch_slug}
        if cluster_slug:
            flt["cluster_slug"] = cluster_slug
        out: list[ClusterMetricDoc] = []
        async for raw in (
            self.db.cluster_metrics.find(flt).sort("week", 1).limit(limit)
        ):
            raw["_id"] = str(raw["_id"])
            out.append(ClusterMetricDoc.model_validate(raw))
        return out

    # ------------------------------------------------------------------
    # Part 2: retention cleanup (180-day raw text scrub)
    # ------------------------------------------------------------------
    async def scrub_expired_raw_text(
        self, *, older_than_days: int = 180, now: datetime | None = None
    ) -> int:
        ts = now or utcnow()
        cutoff = ts - timedelta(days=max(1, older_than_days))
        res = await self.db.items.update_many(
            {
                "collected_at": {"$lt": cutoff},
                "raw_text_scrubbed_at": None,
                "text": {"$ne": ""},
            },
            {
                "$set": {
                    "text": "",
                    "raw_text_scrubbed_at": ts,
                    "updated_at": ts,
                }
            },
        )
        return int(res.modified_count)

    # ------------------------------------------------------------------
    # Part 3: corpus read-only search (MCP server & deep-dive)
    # ------------------------------------------------------------------
    async def search_items(
        self,
        *,
        watch_keys: list[str] | None = None,
        query: str | None = None,
        platform: str | None = None,
        market: str | None = None,
        kind: str | None = None,
        limit: int = 20,
    ) -> list[ItemDoc]:
        import re

        flt: dict[str, Any] = {}
        if watch_keys:
            flt["watch_ids"] = {"$in": watch_keys}
        if platform:
            flt["platform"] = platform
        if market:
            flt["market"] = market
        if kind:
            flt["kind"] = kind
        if query and query.strip():
            escaped = re.escape(query.strip())
            flt["$or"] = [
                {"text": {"$regex": escaped, "$options": "i"}},
                {"title": {"$regex": escaped, "$options": "i"}},
            ]
        out: list[ItemDoc] = []
        async for raw in (
            self.db.items.find(flt).sort("published_at", -1).limit(max(1, min(limit, 200)))
        ):
            raw["_id"] = str(raw["_id"])
            out.append(ItemDoc.model_validate(raw))
        return out

    # ------------------------------------------------------------------
    # Part 4: alerts & cursor health
    # ------------------------------------------------------------------
    async def list_paused_cursors(self, now: datetime | None = None) -> list[CursorDoc]:
        ts = now or utcnow()
        out: list[CursorDoc] = []
        async for raw in self.db.cursors.find({"paused_until": {"$gt": ts}}):
            raw["_id"] = str(raw["_id"])
            out.append(CursorDoc.model_validate(raw))
        return out

    async def create_alert_if_new(self, doc: AlertDoc) -> tuple[AlertDoc, bool]:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        try:
            res = await self.db.alerts.insert_one(payload)
            payload["_id"] = str(res.inserted_id)
            return AlertDoc.model_validate(payload), True
        except DuplicateKeyError:
            existing = await self.db.alerts.find_one({"alert_key": doc.alert_key})
            assert existing is not None
            existing["_id"] = str(existing["_id"])
            return AlertDoc.model_validate(existing), False

    async def list_alerts(
        self, *, watch_slug: str | None = None, unacknowledged_only: bool = False, limit: int = 50
    ) -> list[AlertDoc]:
        flt: dict[str, Any] = {}
        if watch_slug:
            flt["watch_slug"] = watch_slug
        if unacknowledged_only:
            flt["acknowledged"] = False
        out: list[AlertDoc] = []
        async for raw in (
            self.db.alerts.find(flt).sort("created_at", -1).limit(max(1, min(limit, 200)))
        ):
            raw["_id"] = str(raw["_id"])
            out.append(AlertDoc.model_validate(raw))
        return out

    async def acknowledge_alert(self, alert_id: str) -> AlertDoc | None:
        if not ObjectId.is_valid(alert_id):
            return None
        res = await self.db.alerts.find_one_and_update(
            {"_id": ObjectId(alert_id)},
            {"$set": {"acknowledged": True}},
            return_document=ReturnDocument.AFTER,
        )
        if not res:
            return None
        res["_id"] = str(res["_id"])
        return AlertDoc.model_validate(res)

    # ------------------------------------------------------------------
    # HITL Opportunity Reviews & Scoring Calibration
    # ------------------------------------------------------------------
    async def upsert_opportunity_review(
        self, doc: OpportunityReviewDoc
    ) -> OpportunityReviewDoc:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        res = await self.db.opportunity_reviews.find_one_and_update(
            {"watch_slug": doc.watch_slug, "cluster_slug": doc.cluster_slug},
            {"$set": payload},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        res["_id"] = str(res["_id"])
        return OpportunityReviewDoc.model_validate(res)

    async def list_opportunity_reviews(
        self, *, watch_slug: str | None = None, limit: int = 200
    ) -> list[OpportunityReviewDoc]:
        flt: dict[str, Any] = {"watch_slug": watch_slug} if watch_slug else {}
        out: list[OpportunityReviewDoc] = []
        async for raw in (
            self.db.opportunity_reviews.find(flt)
            .sort("reviewed_at", -1)
            .limit(max(1, min(limit, 500)))
        ):
            raw["_id"] = str(raw["_id"])
            out.append(OpportunityReviewDoc.model_validate(raw))
        return out

    async def save_scoring_calibration(
        self, doc: ScoringCalibrationDoc
    ) -> ScoringCalibrationDoc:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        res = await self.db.scoring_calibrations.insert_one(payload)
        payload["_id"] = str(res.inserted_id)
        return ScoringCalibrationDoc.model_validate(payload)

    async def get_latest_scoring_calibration(self) -> ScoringCalibrationDoc | None:
        raw = await self.db.scoring_calibrations.find_one(
            {}, sort=[("created_at", -1)]
        )
        if not raw:
            return None
        raw["_id"] = str(raw["_id"])
        return ScoringCalibrationDoc.model_validate(raw)
