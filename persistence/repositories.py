"""CRUD helpers for Mongo collections."""

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from persistence.models.documents import (
    CompetitorDoc,
    InsightDoc,
    OpportunityDoc,
    PainPointDoc,
    RawSourceDoc,
    ReportDoc,
    ResearchRunDoc,
    RunStatus,
    utcnow,
)


class ResearchRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db

    async def create_run(self, doc: ResearchRunDoc) -> str:
        d = doc.model_dump(by_alias=True, exclude={"id"})
        d.pop("_id", None)
        res = await self.db.research_runs.insert_one(d)
        return str(res.inserted_id)

    async def update_run(
        self,
        run_id: str,
        *,
        status: RunStatus | None = None,
        error: str | None = None,
        llm_calls_delta: int = 0,
        token_delta: int = 0,
    ) -> None:
        set_doc: dict[str, Any] = {"updated_at": utcnow()}
        if status is not None:
            set_doc["status"] = status.value
        if error is not None:
            set_doc["error"] = error
        update: dict[str, Any] = {"$set": set_doc}
        if llm_calls_delta or token_delta:
            inc: dict[str, int] = {}
            if llm_calls_delta:
                inc["llm_calls"] = llm_calls_delta
            if token_delta:
                inc["token_estimate"] = token_delta
            update["$inc"] = inc
        await self.db.research_runs.update_one({"_id": ObjectId(run_id)}, update)

    async def get_run(self, run_id: str) -> ResearchRunDoc | None:
        if not ObjectId.is_valid(run_id):
            return None
        doc = await self.db.research_runs.find_one({"_id": ObjectId(run_id)})
        if not doc:
            return None
        doc["_id"] = str(doc["_id"])
        return ResearchRunDoc.model_validate(doc)

    async def insert_raw_sources(self, docs: list[RawSourceDoc]) -> list[str]:
        ids: list[str] = []
        for doc in docs:
            d = doc.model_dump(by_alias=True, exclude={"id"})
            d.pop("_id", None)
            res = await self.db.raw_sources.insert_one(d)
            ids.append(str(res.inserted_id))
        return ids

    async def list_raw_sources(self, run_id: str) -> list[RawSourceDoc]:
        cur = self.db.raw_sources.find({"run_id": run_id})
        out: list[RawSourceDoc] = []
        async for doc in cur:
            doc["_id"] = str(doc["_id"])
            out.append(RawSourceDoc.model_validate(doc))
        return out

    async def insert_pain_points(self, docs: list[PainPointDoc]) -> list[str]:
        ids: list[str] = []
        for doc in docs:
            d = doc.model_dump(by_alias=True, exclude={"id"})
            d.pop("_id", None)
            res = await self.db.pain_points.insert_one(d)
            ids.append(str(res.inserted_id))
        return ids

    async def list_pain_points(self, run_id: str) -> list[PainPointDoc]:
        out: list[PainPointDoc] = []
        async for doc in self.db.pain_points.find({"run_id": run_id}):
            doc["_id"] = str(doc["_id"])
            out.append(PainPointDoc.model_validate(doc))
        return out

    async def insert_insights(self, docs: list[InsightDoc]) -> list[str]:
        ids: list[str] = []
        for doc in docs:
            d = doc.model_dump(by_alias=True, exclude={"id"})
            d.pop("_id", None)
            res = await self.db.insights.insert_one(d)
            ids.append(str(res.inserted_id))
        return ids

    async def list_insights(self, run_id: str) -> list[InsightDoc]:
        out: list[InsightDoc] = []
        async for doc in self.db.insights.find({"run_id": run_id}):
            doc["_id"] = str(doc["_id"])
            out.append(InsightDoc.model_validate(doc))
        return out

    async def insert_opportunities(self, docs: list[OpportunityDoc]) -> list[str]:
        ids: list[str] = []
        for doc in docs:
            d = doc.model_dump(by_alias=True, exclude={"id"})
            d.pop("_id", None)
            res = await self.db.opportunities.insert_one(d)
            ids.append(str(res.inserted_id))
        return ids

    async def list_opportunities(self, run_id: str) -> list[OpportunityDoc]:
        out: list[OpportunityDoc] = []
        async for doc in self.db.opportunities.find({"run_id": run_id}):
            doc["_id"] = str(doc["_id"])
            out.append(OpportunityDoc.model_validate(doc))
        return out

    async def insert_competitors(self, docs: list[CompetitorDoc]) -> list[str]:
        ids: list[str] = []
        for doc in docs:
            d = doc.model_dump(by_alias=True, exclude={"id"})
            d.pop("_id", None)
            res = await self.db.competitors.insert_one(d)
            ids.append(str(res.inserted_id))
        return ids

    async def list_competitors(self, run_id: str) -> list[CompetitorDoc]:
        out: list[CompetitorDoc] = []
        async for doc in self.db.competitors.find({"run_id": run_id}):
            doc["_id"] = str(doc["_id"])
            out.append(CompetitorDoc.model_validate(doc))
        return out

    async def insert_report(self, doc: ReportDoc) -> str:
        d = doc.model_dump(by_alias=True, exclude={"id"})
        d.pop("_id", None)
        res = await self.db.reports.insert_one(d)
        return str(res.inserted_id)

    async def get_report(self, run_id: str) -> ReportDoc | None:
        doc = await self.db.reports.find_one({"run_id": run_id}, sort=[("version", -1)])
        if not doc:
            return None
        doc["_id"] = str(doc["_id"])
        return ReportDoc.model_validate(doc)
