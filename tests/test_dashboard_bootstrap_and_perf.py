"""Tests for MongoDB performance indexes, aggregation, bootstrap API, Scout cache & job dedup."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from persistence.governance_repository import GovernanceRepository
from persistence.models.studio_governance import FinopsSnapshotDoc
from persistence.mongo import ensure_indexes


class _RecordingCollection:
    def __init__(self) -> None:
        self.indexes: list[tuple[Any, dict[str, Any]]] = []

    async def create_index(self, keys: Any, **kwargs: Any) -> str:
        self.indexes.append((keys, kwargs))
        return "idx"


class _RecordingDB:
    def __init__(self) -> None:
        self._colls: dict[str, _RecordingCollection] = {}

    def __getattr__(self, name: str) -> _RecordingCollection:
        return self._colls.setdefault(name, _RecordingCollection())


async def test_ensure_indexes_creates_missing_perf_and_ttl_indexes_without_duplicates():
    db = _RecordingDB()
    await ensure_indexes(db)  # type: ignore[arg-type]

    pain_point_runs = [k for k, _ in db.pain_points.indexes if k == "run_id"]
    assert len(pain_point_runs) == 1

    deep_dive_keys = [k for k, _ in db.deep_dives.indexes]
    assert [("watch_slug", 1), ("cluster_slug", 1), ("generated_at", -1)] in deep_dive_keys

    cache_indexes = db.validation_cache.indexes
    assert ("cache_key", {"unique": True}) in cache_indexes
    assert ("expires_at", {"expireAfterSeconds": 0}) in cache_indexes

    assert any(k == "paused_until" for k, _ in db.cursors.indexes)
    assert any(k == "period" for k, _ in db.quota_usage.indexes)


async def test_list_latest_finops_snapshots_uses_aggregation_pipeline():
    now = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
    captured_pipelines: list[list[dict[str, Any]]] = []

    class _AggCursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = rows

        def __aiter__(self):
            self._iter = iter(self._rows)
            return self

        async def __anext__(self) -> dict[str, Any]:
            try:
                return next(self._iter)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _AggColl:
        def aggregate(self, pipeline: list[dict[str, Any]]):
            captured_pipelines.append(pipeline)
            return _AggCursor(
                [
                    {
                        "_id": "snap-2",
                        "app_id": "so-chi",
                        "status": "SCALE",
                        "evaluated_at": now,
                    }
                ]
            )

        def find(self, *args: Any, **kwargs: Any):
            raise AssertionError("Must use aggregate(), not full-collection find()")

    fake_db = type("DB", (), {"finops_snapshots": _AggColl()})()
    repo = GovernanceRepository(fake_db)  # type: ignore[arg-type]
    snaps = await repo.list_latest_finops_snapshots(limit=15)

    assert len(snaps) == 1
    assert snaps[0].app_id == "so-chi"
    assert len(captured_pipelines) == 1
    stages = [next(iter(s.keys())) for s in captured_pipelines[0]]
    assert stages == ["$sort", "$group", "$replaceRoot", "$sort", "$limit"]
    assert captured_pipelines[0][-1]["$limit"] == 15


async def test_list_latest_finops_snapshots_falls_back_when_collection_has_no_aggregate():
    now = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
    docs = [
        {"_id": "s1", "app_id": "app-a", "status": "VALIDATING", "evaluated_at": now - timedelta(hours=2)},
        {"_id": "s2", "app_id": "app-a", "status": "SCALE", "evaluated_at": now},
        {"_id": "s3", "app_id": "app-b", "status": "KILL", "evaluated_at": now - timedelta(hours=1)},
    ]

    class _FindCursor:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = list(rows)

        def sort(self, key: str, direction: int):
            self._rows.sort(key=lambda r: r[key], reverse=(direction < 0))
            return self

        def __aiter__(self):
            self._iter = iter(self._rows)
            return self

        async def __anext__(self) -> dict[str, Any]:
            try:
                return next(self._iter)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    class _FindOnlyColl:
        def find(self, flt: dict[str, Any]):
            return _FindCursor(docs)

    fake_db = type("DB", (), {"finops_snapshots": _FindOnlyColl()})()
    repo = GovernanceRepository(fake_db)  # type: ignore[arg-type]
    snaps = await repo.list_latest_finops_snapshots(limit=10)
    assert [s.app_id for s in snaps] == ["app-a", "app-b"]
    assert snaps[0].status == "SCALE"
