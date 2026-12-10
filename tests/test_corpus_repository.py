from datetime import datetime, timedelta, timezone
import uuid

import pytest
from motor.motor_asyncio import AsyncIOMotorClient

from app.config.settings import Settings
from persistence.corpus_repository import CorpusRepository, DuplicateWatchError
from persistence.models.corpus import (
    ConnectorRunStats,
    ItemDoc,
    JobRunDoc,
    WatchDoc,
    WatchKeywords,
)
from persistence.mongo import ensure_corpus_indexes


@pytest.fixture
async def corpus_repo():
    settings = Settings(_env_file=None)
    client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=2000)
    try:
        await client.admin.command("ping")
    except Exception as exc:
        client.close()
        pytest.skip(f"MongoDB not reachable at {settings.mongodb_uri}: {exc}")

    db_name = f"test_corpus_{uuid.uuid4().hex[:12]}"
    db = client[db_name]
    await ensure_corpus_indexes(db)
    yield CorpusRepository(db)
    await client.drop_database(db_name)
    client.close()


async def test_watch_crud_and_unique_slug(corpus_repo: CorpusRepository):
    w = WatchDoc(
        slug="expense-apps",
        name="Expense Apps",
        description="Track pain points in personal finance apps",
        markets=["vn", "us"],
        keywords=WatchKeywords(vi=["quản lý chi tiêu"], en=["expense tracker"]),
        sources=["app_store", "google_play"],
    )
    created = await corpus_repo.create_watch(w)
    assert created.id is not None
    assert created.slug == "expense-apps"

    with pytest.raises(DuplicateWatchError):
        await corpus_repo.create_watch(w)

    updated = await corpus_repo.update_watch("expense-apps", {"active": False})
    assert updated is not None
    assert updated.active is False
    assert await corpus_repo.list_watches(active_only=True) == []


async def test_bulk_upsert_preserves_collected_at_and_unions_watch_ids(
    corpus_repo: CorpusRepository,
):
    t1 = datetime(2026, 12, 1, 7, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 2, 7, 0, tzinfo=timezone.utc)

    item1 = ItemDoc(
        platform="hackernews",
        platform_item_id="12345",
        kind="comment",
        url="https://news.ycombinator.com/item?id=12345",
        title="",
        text="Invoicing tools are too complex",
        lang="en",
        market="us",
        author_hash="abc123",
        collected_at=t1,
        updated_at=t1,
        engagement={"likes": 3},
        watch_ids=["w1"],
        content_hash="h1",
    )
    new1, upd1 = await corpus_repo.bulk_upsert_items([item1])
    assert (new1, upd1) == (1, 0)

    item2 = item1.model_copy(
        update={
            "collected_at": t2,
            "updated_at": t2,
            "engagement": {"likes": 12},
            "watch_ids": ["w2"],
        }
    )
    new2, upd2 = await corpus_repo.bulk_upsert_items([item2])
    assert (new2, upd2) == (0, 1)

    raw = await corpus_repo.db.items.find_one(
        {"platform": "hackernews", "platform_item_id": "12345"}
    )
    assert raw is not None
    assert raw["collected_at"].replace(tzinfo=timezone.utc) == t1
    assert raw["updated_at"].replace(tzinfo=timezone.utc) == t2
    assert raw["engagement"] == {"likes": 12}
    assert sorted(raw["watch_ids"]) == ["w1", "w2"]


async def test_cursor_auto_pauses_after_five_consecutive_failures_and_caps_last_seen_ids(
    corpus_repo: CorpusRepository,
):
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    for i in range(4):
        count = await corpus_repo.record_cursor_failure(
            "w1", "youtube", "q1", increment_failures=True, now=now
        )
        assert count == i + 1
    cur = await corpus_repo.get_cursor("w1", "youtube", "q1")
    assert cur is not None and cur.paused_until is None

    count = await corpus_repo.record_cursor_failure(
        "w1", "youtube", "q1", increment_failures=True, now=now
    )
    assert count == 5
    cur = await corpus_repo.get_cursor("w1", "youtube", "q1")
    assert cur is not None
    assert cur.paused_until is not None
    assert cur.paused_until.replace(tzinfo=timezone.utc) == now + timedelta(days=7)

    # Success resets consecutive_failures, clears paused_until, caps last_seen_ids at 50.
    seen = [f"id-{i}" for i in range(70)]
    await corpus_repo.save_cursor_success(
        "w1", "youtube", "q1", since=now, page_token="p2", seen_ids=seen, now=now
    )
    cur = await corpus_repo.get_cursor("w1", "youtube", "q1")
    assert cur is not None
    assert cur.consecutive_failures == 0
    assert cur.paused_until is None
    assert len(cur.last_seen_ids) == 50


async def test_quota_usage_and_job_runs(corpus_repo: CorpusRepository):
    await corpus_repo.increment_quota_usage("youtube", "2026-12-10", units=101, calls=2)
    await corpus_repo.increment_quota_usage("youtube", "2026-12-10", units=5, calls=1)
    q = await corpus_repo.get_quota_usage("youtube", "2026-12-10")
    assert q is not None
    assert q.units_used == 106
    assert q.calls == 3

    job_id = await corpus_repo.create_job_run(JobRunDoc(job="collect", watch_slug="w1"))
    await corpus_repo.finish_job_run(
        job_id,
        status="partial",
        stats={"youtube": ConnectorRunStats(fetched=10, new=8, updated=2, quota_used=106)},
    )
    runs = await corpus_repo.list_job_runs(limit=5)
    assert len(runs) == 1
    assert runs[0].status == "partial"
    assert runs[0].stats["youtube"].new == 8
