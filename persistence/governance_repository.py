"""Async MongoDB repository for studio governance collections."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument

from persistence.models.studio_governance import (
    FinopsSnapshotDoc,
    StudioPostmortemDoc,
    ValidationExperimentDoc,
)


class GovernanceRepository:
    """CRUD and index management for validation_experiments, studio_postmortems, and finops_snapshots."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db

    async def ensure_indexes(self) -> None:
        """Create governance collection indexes idempotently."""
        await self.db.validation_experiments.create_index("experiment_id", unique=True)
        await self.db.validation_experiments.create_index("app_id")
        await self.db.validation_experiments.create_index(
            [("status", 1), ("started_at", -1)]
        )

        await self.db.studio_postmortems.create_index("app_id")
        await self.db.studio_postmortems.create_index([("created_at", -1)])
        await self.db.studio_postmortems.create_index(
            [("watch_slug", 1), ("cluster_slug", 1)]
        )

        await self.db.finops_snapshots.create_index(
            [("app_id", 1), ("evaluated_at", -1)]
        )
        await self.db.finops_snapshots.create_index([("evaluated_at", -1)])

    # ------------------------------------------------------------------
    # validation_experiments
    # ------------------------------------------------------------------
    async def upsert_experiment(
        self, doc: ValidationExperimentDoc
    ) -> ValidationExperimentDoc:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        res = await self.db.validation_experiments.find_one_and_update(
            {"experiment_id": doc.experiment_id},
            {"$set": payload},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        res["_id"] = str(res["_id"])
        return ValidationExperimentDoc.model_validate(res)

    async def get_experiment(
        self, experiment_id: str
    ) -> ValidationExperimentDoc | None:
        raw = await self.db.validation_experiments.find_one(
            {"experiment_id": experiment_id}
        )
        if not raw:
            return None
        raw["_id"] = str(raw["_id"])
        return ValidationExperimentDoc.model_validate(raw)

    async def list_experiments(
        self,
        *,
        status: str | None = None,
        app_id: str | None = None,
        watch_slug: str | None = None,
        limit: int = 100,
    ) -> list[ValidationExperimentDoc]:
        flt: dict[str, Any] = {}
        if status is not None:
            flt["status"] = status
        if app_id is not None:
            flt["app_id"] = app_id
        if watch_slug is not None:
            flt["watch_slug"] = watch_slug

        out: list[ValidationExperimentDoc] = []
        cursor = (
            self.db.validation_experiments.find(flt)
            .sort("started_at", -1)
            .limit(limit)
        )
        async for raw in cursor:
            raw["_id"] = str(raw["_id"])
            out.append(ValidationExperimentDoc.model_validate(raw))
        return out

    # ------------------------------------------------------------------
    # studio_postmortems
    # ------------------------------------------------------------------
    async def insert_postmortem(
        self, doc: StudioPostmortemDoc
    ) -> StudioPostmortemDoc:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        res = await self.db.studio_postmortems.insert_one(payload)
        payload["_id"] = str(res.inserted_id)
        return StudioPostmortemDoc.model_validate(payload)

    async def list_postmortems(
        self,
        *,
        app_id: str | None = None,
        outcome: str | None = None,
        watch_slug: str | None = None,
        limit: int = 200,
    ) -> list[StudioPostmortemDoc]:
        flt: dict[str, Any] = {}
        if app_id is not None:
            flt["app_id"] = app_id
        if outcome is not None:
            flt["outcome"] = outcome
        if watch_slug is not None:
            flt["watch_slug"] = watch_slug

        out: list[StudioPostmortemDoc] = []
        cursor = (
            self.db.studio_postmortems.find(flt)
            .sort("created_at", -1)
            .limit(limit)
        )
        async for raw in cursor:
            raw["_id"] = str(raw["_id"])
            out.append(StudioPostmortemDoc.model_validate(raw))
        return out

    # ------------------------------------------------------------------
    # finops_snapshots
    # ------------------------------------------------------------------
    async def save_finops_snapshot(
        self, doc: FinopsSnapshotDoc
    ) -> FinopsSnapshotDoc:
        payload = doc.model_dump(by_alias=True, exclude={"id"})
        payload.pop("_id", None)
        res = await self.db.finops_snapshots.insert_one(payload)
        payload["_id"] = str(res.inserted_id)
        return FinopsSnapshotDoc.model_validate(payload)

    async def list_latest_finops_snapshots(
        self, *, limit: int = 20
    ) -> list[FinopsSnapshotDoc]:
        """Return strictly the latest FinOps snapshot per app_id, newest first."""
        coll = self.db.finops_snapshots
        if hasattr(coll, "aggregate"):
            pipeline: list[dict[str, Any]] = [
                {"$sort": {"evaluated_at": -1}},
                {"$group": {"_id": "$app_id", "doc": {"$first": "$$ROOT"}}},
                {"$replaceRoot": {"newRoot": "$doc"}},
                {"$sort": {"evaluated_at": -1}},
                {"$limit": limit},
            ]
            out: list[FinopsSnapshotDoc] = []
            async for raw in coll.aggregate(pipeline):
                if not raw.get("app_id"):
                    continue
                raw["_id"] = str(raw["_id"])
                out.append(FinopsSnapshotDoc.model_validate(raw))
            return out

        seen_apps: set[str] = set()
        out = []
        cursor = coll.find({}).sort("evaluated_at", -1)
        async for raw in cursor:
            app_id = raw.get("app_id")
            if not app_id or app_id in seen_apps:
                continue
            seen_apps.add(app_id)
            raw["_id"] = str(raw["_id"])
            out.append(FinopsSnapshotDoc.model_validate(raw))
            if len(out) >= limit:
                break
        return out
