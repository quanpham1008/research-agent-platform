# Collection Framework (Phần 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the continuous, multi-market (`vn`, `us`, `cn`) watch-based collection framework that gathers public signals daily from 8 free-tier connectors into a shared, deduplicated, PII-scrubbed MongoDB `items` corpus with quota tracking, cursors, FastAPI management endpoints, CLI jobs, and APScheduler.

**Architecture:** Deterministic Python collection jobs (`python -m jobs collect`) and an APScheduler service read active `watches` from MongoDB, expand deterministic per-market/language queries, allocate per-connector quota budgets, execute 8 connectors concurrently via a risk-gated registry (`connectors/`), scrub PII and HMAC-hash authors, bulk-upsert normalized documents into `items`, and advance `cursors` only after persistence succeeds. The legacy one-shot pipeline (`POST /api/research` and `services/`) remains completely untouched until Part 3.

**Tech Stack:** Python 3.12 (`>=3.10`), FastAPI, Motor (async MongoDB 7), Pydantic v2 + pydantic-settings, httpx, `google-play-scraper`, `feedparser`, `apscheduler` (`>=3.10,<4.0`), pytest + pytest-asyncio.

**Spec:** `docs/superpowers/specs/2026-12-10-collection-framework-design.md`

## Global Constraints

- Ngân sách tổng $5/tháng. Phần 1 chỉ dùng gói miễn phí (0 USD).
- `collect` không gọi LLM. AI gateway chỉ mở 05:45–17:30 (giờ VN); lỗi gọi gateway = `429` (`LLMRateLimited`).
- Key hiện có: GitHub, YouTube, Tavily, Firecrawl, Serper, SerpApi. V2EX dùng API công khai (`/api/topics/show.json`, `/api/replies/show.json`).
- Chỉ dữ liệu công khai, không đăng nhập, không vượt rào kỹ thuật. Không lưu username gốc (chỉ lưu `author_hash = HMAC-SHA256(AUTHOR_HASH_SALT, platform + ":" + username)`).
- Giữ stack FastAPI + MongoDB (Motor) + Pydantic. Không dùng Redis hay hàng đợi.
- Pipeline cũ (`POST /api/research`) và các client trong `services/` giữ nguyên tới Phần 3; connector mới **không** import từ `services/`.
- Không lỗi của một connector nào được làm toàn bộ job `collect` chuyển thành `failed` (chỉ lỗi cấu hình hoặc Mongo mới thành `failed`).
- Mọi lời gọi connector đều ghi nhận `quota_usage` ngay sau khi gọi (kể cả khi lỗi), và cursor chỉ được cập nhật sau khi `bulk_write` vào `items` thành công.
- Thư viện mới: `google-play-scraper`, `feedparser`, `apscheduler`. Bước triển khai đầu tiên phải chạy thử `google-play-scraper` thật vì đây là thư viện không chính thức.
- Không đọc toàn văn trang thuộc `reddit.com`, `facebook.com`, `linkedin.com`, `xiaohongshu.com` (chỉ giữ `kind="search_result"`), tôn trọng `robots.txt`, và giới hạn `WEB_MAX_PAGES_PER_WATCH` trang mỗi watch/lượt.

## Review Focus

- **Cross-watch / cross-post deduplication & `collected_at` immutability:** Re-upserting the same `(platform, platform_item_id)` for a second watch must preserve the original `collected_at`, update `engagement`/`updated_at`, and union `watch_ids` via `$addToSet`; cross-posted text at different URLs must produce the exact same `content_hash` (pinned in Task 2 and Task 4).
- **Cursor safety & quota accounting on failure:** If Mongo `bulk_upsert_items` fails, cursors must remain untouched so the next run re-fetches; if a connector returns an error after consuming quota, `quota_usage` must still increment and other connectors must still finish with `job_runs.status == "partial"` (pinned in Task 10).
- **200-OK block/CAPTCHA page masquerading:** HTTP 200 responses containing Cloudflare/CAPTCHA/login walls must be classified as `ConnectorError(kind="BLOCKED", retryable=False)` instead of returning empty `ok` and advancing cursors (pinned in Task 3 and Task 9).
- **Subdomain scrape-blocklist bypass & PII / missing salt safety:** Subdomains (`old.reddit.com`, `m.facebook.com`, `www.xiaohongshu.com`, `LINKEDIN.COM`) must never be full-page scraped; VN/international phones, emails, and `@handles` must be scrubbed; missing `AUTHOR_HASH_SALT` must fail fast with a configuration error rather than hashing with an empty key (pinned in Task 4, Task 9, and Task 10).
- **Watch creation during gateway 429 & `consecutive_failures >= 5` auto-pause:** `POST /api/watches` when the AI gateway returns 429 must still create the watch with original keywords and `keywords_expanded=False`; queries with 5 consecutive retryable failures get `paused_until = now + 7 days` and are skipped, while `BAD_QUERY` never increments `consecutive_failures` (pinned in Task 2, Task 10, and Task 11).

---

## File Structure

| Path | Action | Responsibility |
|---|---|---|
| `pyproject.toml`, `requirements.txt`, `.env.example` | Modify | Add `google-play-scraper`, `feedparser`, `apscheduler`; expose `connectors*`, `collection*`, `jobs*` packages; configure `live` pytest marker; document new env vars. |
| `app/config/settings.py` | Modify | Add `AUTHOR_HASH_SALT`, `MAX_TOS_RISK`, `MAX_ITEMS_PER_CONNECTOR_RUN`, `WEB_MAX_PAGES_PER_WATCH`, `COLLECT_CRON`, `ANALYZE_CRON`, and source API keys (`YOUTUBE_API_KEY`, `TAVILY_API_KEY`, `FIRECRAWL_API_KEY`, `SERPER_API_KEY`, `SERPAPI_API_KEY`, `JINA_API_KEY`, `WEB_SEARCH_PROVIDERS`, `RSS_FEEDS`, `APP_STORE_COUNTRIES`). |
| `persistence/models/corpus.py` | Create | Pydantic v2 models for `watches`, `items`, `cursors`, `quota_usage`, `job_runs` and supporting enums/submodels. |
| `persistence/corpus_repository.py` | Create | Async Motor CRUD, `bulk_upsert_items`, cursor success/failure tracking, quota `$inc`/exhaustion, `job_runs` lifecycle. |
| `persistence/mongo.py` | Modify | Ensure indexes for the 5 new corpus collections idempotently alongside existing collections. |
| `connectors/__init__.py`, `connectors/base.py` | Create | `Connector` ABC, `Query`, `ItemDraft`, `ConnectorResult`, `ConnectorError`, `QuotaSpec`, `ErrorKind`, `TosRisk`, `detect_block_page`. |
| `connectors/registry.py` | Create | `ConnectorRegistry` filtering by required API keys and `MAX_TOS_RISK`, plus default source selection per market. |
| `collection/__init__.py`, `collection/normalize.py` | Create | PII scrubbing (email/phone/`@mention`), HMAC `author_hash`, URL-free `content_hash`, `ItemDraft -> ItemDoc` normalizer. |
| `collection/quota.py` | Create | Period key calculation (`YYYY-MM-DD`, `YYYY-MM`), daily (80% cap) & monthly (remaining days) budget splitting, `QuotaLedger`. |
| `collection/planner.py` | Create | Deterministic watch -> `PlannedQuery` expansion by market/language, configured `site:` queries, `seed_apps`, `rss_feeds`, stable `query_key`. |
| `connectors/hackernews.py`, `connectors/github.py`, `connectors/rss.py` | Create | Wave-1 public/official connectors for HN (stories + comments), GitHub issues (`is:issue`), and RSS/Atom feeds. |
| `connectors/app_store.py`, `connectors/google_play.py` | Create | App Store (iTunes Search + Customer Reviews RSS) and Google Play (`google-play-scraper`) connectors. |
| `connectors/youtube.py` | Create | YouTube Data API v3 connector (`search.list` 100u + `commentThreads.list` 1u) with strict unit budget enforcement. |
| `connectors/web_providers.py`, `connectors/web.py`, `connectors/v2ex.py` | Create | Multi-provider web search fallback chain (Tavily -> Firecrawl -> Serper -> SerpApi), Firecrawl/Jina page reader with domain blocklist & `robots.txt`, `web` connector, and `v2ex` connector (search discovery + public v1 API). |
| `collection/collect.py` | Create | `run_collect` orchestrator: parallel connectors, sequential per-connector queries, retry/backoff, quota recording, normalization, bulk upsert, post-write cursor updates, job run summary. |
| `collection/watch_service.py` | Create | Watch creation with one-time AI gateway keyword expansion (graceful fallback to `keywords_expanded=False` on 429/offline). |
| `app/api/watches.py`, `app/api/jobs.py`, `app/main.py` | Create / Modify | FastAPI routes for `/api/watches`, `/api/jobs/collect`, `/api/jobs`, `/api/quota`, mounted on `app`. |
| `jobs/__init__.py`, `jobs/__main__.py`, `jobs/scheduler.py` | Create | CLI entrypoint (`python -m jobs collect [--watch <slug>]`, `python -m jobs analyze`) and APScheduler daemon. |
| `Dockerfile`, `docker-compose.yml` | Create / Modify | Containerize app and add `scheduler` service alongside `mongo`. |
| `tests/fixtures/<connector>/...`, `tests/test_*.py` | Create | Mock fixtures, unit tests, Mongo integration tests, and `@pytest.mark.live` smoke suite. |

---

### Task 1: Dependencies, Settings, and Live `google-play-scraper` Verification

**Files:**
- Modify: `pyproject.toml:1-38`
- Modify: `requirements.txt:1-14`
- Modify: `.env.example:109-117`
- Modify: `app/config/settings.py:1-86`
- Test: `tests/test_corpus_settings.py`

**Interfaces:**
- Consumes: Existing `Settings` in `app/config/settings.py`.
- Produces: Extended `Settings` fields:
  - `author_hash_salt: str | None` (`AUTHOR_HASH_SALT`)
  - `max_tos_risk: Literal["low", "medium", "high"]` (`MAX_TOS_RISK`, default `"medium"`)
  - `max_items_per_connector_run: int` (`MAX_ITEMS_PER_CONNECTOR_RUN`, default `500`)
  - `web_max_pages_per_watch: int` (`WEB_MAX_PAGES_PER_WATCH`, default `10`)
  - `collect_cron: str` (`COLLECT_CRON`, default `"0 7 * * *"`)
  - `analyze_cron: str` (`ANALYZE_CRON`, default `"0 6 * * 0"`)
  - `youtube_api_key: str | None` (`YOUTUBE_API_KEY`)
  - `v2ex_token: str | None` (`V2EX_TOKEN`)
  - `rss_feeds: str` (`RSS_FEEDS`, comma-separated)
  - `app_store_countries: str` (`APP_STORE_COUNTRIES`, default `"us,vn"`)
  - `web_search_providers: str` (`WEB_SEARCH_PROVIDERS`, default `"tavily,firecrawl,serper,serpapi"`)
  - `tavily_api_key: str | None` (`TAVILY_API_KEY`)
  - `firecrawl_api_key: str | None` (`FIRECRAWL_API_KEY`)
  - `serper_api_key: str | None` (`SERPER_API_KEY`)
  - `serpapi_api_key: str | None` (`SERPAPI_API_KEY`)
  - `jina_api_key: str | None` (`JINA_API_KEY`)
  - `brave_api_key: str | None` (`BRAVE_API_KEY`)
  - Helper methods: `settings.web_search_provider_list() -> list[str]`, `settings.rss_feed_list() -> list[str]`.

- [ ] **Step 1: Install new dependencies and verify `google-play-scraper` live (spec §4 prerequisite)**

Update `pyproject.toml`:
```toml
[project]
name = "research-agent-platform"
version = "0.1.0"
description = "Multi-agent research platform for pain mining and opportunity scoring"
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.32.0",
    "motor>=3.6.0",
    "pydantic>=2.10.0",
    "pydantic-settings>=2.6.0",
    "httpx>=0.28.0",
    "openai>=1.59.0",
    "openai-agents>=0.13.0",
    "numpy>=2.0.0",
    "scikit-learn>=1.5.0",
    "python-dotenv>=1.0.0",
    "google-play-scraper>=1.2.7",
    "feedparser>=6.0.11",
    "apscheduler>=3.10.4,<4.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
testpaths = ["tests"]
markers = [
    "live: live network smoke tests (skipped by default)",
]
addopts = "-m 'not live'"

[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["."]
include = [
    "app*",
    "research_agents*",
    "core*",
    "persistence*",
    "pipelines*",
    "services*",
    "connectors*",
    "collection*",
    "jobs*",
]
```

Update `requirements.txt` to append:
```text
google-play-scraper>=1.2.7
feedparser>=6.0.11
apscheduler>=3.10.4,<4.0.0
```

Run installation and live probe:
```bash
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -c "from google_play_scraper import search, reviews, Sort; apps = search('expense tracker', lang='en', country='us', n_hits=2); print('apps:', len(apps), apps[0]['appId']); revs, _ = reviews(apps[0]['appId'], lang='en', country='us', sort=Sort.NEWEST, count=2); print('reviews:', len(revs))"
```
Expected: Prints `apps: 2 <app_id>` and `reviews: 2`. If `google-play-scraper` fails due to upstream breaking changes, stop and report before proceeding with Task 7.

- [ ] **Step 2: Write the failing settings test**

Create `tests/test_corpus_settings.py`:
```python
from app.config.settings import Settings


def test_collection_settings_defaults():
    s = Settings(_env_file=None)
    assert s.author_hash_salt is None
    assert s.max_tos_risk == "medium"
    assert s.max_items_per_connector_run == 500
    assert s.web_max_pages_per_watch == 10
    assert s.collect_cron == "0 7 * * *"
    assert s.analyze_cron == "0 6 * * 0"
    assert s.web_search_provider_list() == ["tavily", "firecrawl", "serper", "serpapi"]
    assert s.rss_feed_list() == []


def test_collection_settings_env_override(monkeypatch):
    monkeypatch.setenv("AUTHOR_HASH_SALT", "secret-salt")
    monkeypatch.setenv("MAX_TOS_RISK", "low")
    monkeypatch.setenv("WEB_SEARCH_PROVIDERS", "serper, tavily")
    monkeypatch.setenv("RSS_FEEDS", "https://a.com/rss, https://b.com/atom")
    monkeypatch.setenv("YOUTUBE_API_KEY", "yt-key")
    s = Settings(_env_file=None)
    assert s.author_hash_salt == "secret-salt"
    assert s.max_tos_risk == "low"
    assert s.youtube_api_key == "yt-key"
    assert s.web_search_provider_list() == ["serper", "tavily"]
    assert s.rss_feed_list() == ["https://a.com/rss", "https://b.com/atom"]
```

- [ ] **Step 3: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_corpus_settings.py -v`
Expected: FAIL with `AttributeError: 'Settings' object has no attribute 'author_hash_salt'`.

- [ ] **Step 4: Implement settings fields and update `.env.example`**

In `app/config/settings.py`, add `from typing import Literal` at top and add these fields inside `Settings` (after `http_cache_ttl_seconds`):
```python
    # Collection framework (Part 1)
    author_hash_salt: str | None = Field(default=None, alias="AUTHOR_HASH_SALT")
    max_tos_risk: Literal["low", "medium", "high"] = Field(
        default="medium", alias="MAX_TOS_RISK"
    )
    max_items_per_connector_run: int = Field(
        default=500, alias="MAX_ITEMS_PER_CONNECTOR_RUN"
    )
    web_max_pages_per_watch: int = Field(
        default=10, alias="WEB_MAX_PAGES_PER_WATCH"
    )
    collect_cron: str = Field(default="0 7 * * *", alias="COLLECT_CRON")
    analyze_cron: str = Field(default="0 6 * * 0", alias="ANALYZE_CRON")

    # Source connector keys & config
    youtube_api_key: str | None = Field(default=None, alias="YOUTUBE_API_KEY")
    v2ex_token: str | None = Field(default=None, alias="V2EX_TOKEN")
    rss_feeds: str = Field(default="", alias="RSS_FEEDS")
    app_store_countries: str = Field(default="us,vn", alias="APP_STORE_COUNTRIES")

    web_search_providers: str = Field(
        default="tavily,firecrawl,serper,serpapi", alias="WEB_SEARCH_PROVIDERS"
    )
    tavily_api_key: str | None = Field(default=None, alias="TAVILY_API_KEY")
    firecrawl_api_key: str | None = Field(default=None, alias="FIRECRAWL_API_KEY")
    serper_api_key: str | None = Field(default=None, alias="SERPER_API_KEY")
    serpapi_api_key: str | None = Field(default=None, alias="SERPAPI_API_KEY")
    jina_api_key: str | None = Field(default=None, alias="JINA_API_KEY")
    brave_api_key: str | None = Field(default=None, alias="BRAVE_API_KEY")

    def web_search_provider_list(self) -> list[str]:
        return [p.strip().lower() for p in self.web_search_providers.split(",") if p.strip()]

    def rss_feed_list(self) -> list[str]:
        return [u.strip() for u in self.rss_feeds.split(",") if u.strip()]
```

Append to `.env.example`:
```dotenv
# =============================================================================
# Collection framework (Part 1)
# =============================================================================
# [required for collect] Random secret for HMAC-SHA256 author hashing. Never commit real salt.
AUTHOR_HASH_SALT=
# Allowed connector ToS risk ceiling: low | medium | high
MAX_TOS_RISK=medium
MAX_ITEMS_PER_CONNECTOR_RUN=500
WEB_MAX_PAGES_PER_WATCH=10
COLLECT_CRON=0 7 * * *
ANALYZE_CRON=0 6 * * 0
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/ -v`
Expected: All existing 21 tests + 2 new settings tests PASS.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml requirements.txt .env.example app/config/settings.py tests/test_corpus_settings.py
git commit -m "feat: add collection framework dependencies and settings"
```

---

### Task 2: Corpus Data Models, MongoDB Indexes, and `CorpusRepository`

**Files:**
- Create: `persistence/models/corpus.py`
- Create: `persistence/corpus_repository.py`
- Modify: `persistence/mongo.py:27-46`
- Test: `tests/test_corpus_repository.py`

**Interfaces:**
- Consumes: `persistence.models.documents.utcnow`, `persistence.mongo.get_client`, `app.config.settings.Settings`.
- Produces:
  - Types in `persistence/models/corpus.py`:
    - `Market = Literal["vn", "us", "cn"]`
    - `ItemKind = Literal["app_listing", "review", "video", "comment", "post", "issue", "page", "search_result"]`
    - `JobType = Literal["collect", "analyze"]`
    - `JobStatus = Literal["running", "done", "partial", "rate_limited", "failed"]`
    - `WatchKeywords(vi: list[str], en: list[str], zh: list[str])`
    - `SeedApp(store: Literal["app_store", "google_play"], app_id: str, country: str)`
    - `WatchDoc`, `ItemDoc`, `CursorDoc`, `QuotaUsageDoc`, `ConnectorRunStats`, `JobRunDoc`
  - Repository in `persistence/corpus_repository.py`:
    - `CorpusRepository(db: AsyncIOMotorDatabase)`
    - `create_watch(doc: WatchDoc) -> WatchDoc` (raises `DuplicateWatchError` on duplicate slug)
    - `get_watch_by_slug(slug: str) -> WatchDoc | None`
    - `list_watches(*, active_only: bool = False) -> list[WatchDoc]`
    - `update_watch(slug: str, updates: dict[str, Any]) -> WatchDoc | None`
    - `bulk_upsert_items(items: list[ItemDoc]) -> tuple[int, int]` (`(new_count, updated_count)`)
    - `get_cursor(watch_id: str, connector: str, query_key: str) -> CursorDoc | None`
    - `save_cursor_success(watch_id: str, connector: str, query_key: str, *, since: datetime | None, page_token: str | None, seen_ids: list[str], now: datetime | None = None) -> None`
    - `record_cursor_failure(watch_id: str, connector: str, query_key: str, *, increment_failures: bool, now: datetime | None = None) -> int`
    - `get_quota_usage(connector: str, period: str) -> QuotaUsageDoc | None`
    - `increment_quota_usage(connector: str, period: str, *, units: int, calls: int = 1) -> None`
    - `mark_quota_exhausted(connector: str, period: str, *, limit: int) -> None`
    - `list_quota_usage(periods: list[str]) -> list[QuotaUsageDoc]`
    - `create_job_run(doc: JobRunDoc) -> str`
    - `finish_job_run(job_run_id: str, *, status: JobStatus, stats: dict[str, ConnectorRunStats], error: str | None = None, finished_at: datetime | None = None) -> None`
    - `list_job_runs(limit: int = 20) -> list[JobRunDoc]`
  - `ensure_corpus_indexes(db: AsyncIOMotorDatabase) -> None` called from `ensure_indexes(db)`.

- [ ] **Step 1: Write the failing repository integration test (pins Review Focus #1 and #5)**

Create `tests/test_corpus_repository.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_corpus_repository.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'persistence.corpus_repository'`.

- [ ] **Step 3: Implement `persistence/models/corpus.py`, `persistence/corpus_repository.py`, and index setup in `persistence/mongo.py`**

Create `persistence/models/corpus.py`:
```python
"""MongoDB document models for the continuous collection corpus."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from persistence.models.documents import utcnow

Market = Literal["vn", "us", "cn"]
ItemKind = Literal[
    "app_listing",
    "review",
    "video",
    "comment",
    "post",
    "issue",
    "page",
    "search_result",
]
JobType = Literal["collect", "analyze"]
JobStatus = Literal["running", "done", "partial", "rate_limited", "failed"]


class WatchKeywords(BaseModel):
    vi: list[str] = Field(default_factory=list)
    en: list[str] = Field(default_factory=list)
    zh: list[str] = Field(default_factory=list)


class SeedApp(BaseModel):
    store: Literal["app_store", "google_play"]
    app_id: str
    country: str = "us"


class WatchDoc(BaseModel):
    """watches collection."""

    id: str | None = Field(default=None, alias="_id")
    slug: str
    name: str
    description: str = ""
    markets: list[Market] = Field(default_factory=lambda: ["vn", "us"])
    keywords: WatchKeywords = Field(default_factory=WatchKeywords)
    keywords_expanded: bool = False
    seed_apps: list[SeedApp] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    rss_feeds: list[str] = Field(default_factory=list)
    active: bool = True
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class ItemDoc(BaseModel):
    """items collection — shared corpus independent of individual runs."""

    id: str | None = Field(default=None, alias="_id")
    platform: str
    platform_item_id: str
    kind: ItemKind
    parent_id: str | None = None
    url: str
    title: str = ""
    text: str = ""
    lang: str
    market: Market
    author_hash: str | None = None
    published_at: datetime | None = None
    collected_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    engagement: dict[str, Any] = Field(default_factory=dict)
    watch_ids: list[str] = Field(default_factory=list)
    content_hash: str
    meta: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class CursorDoc(BaseModel):
    """cursors collection — one per (watch_id, connector, query_key)."""

    id: str | None = Field(default=None, alias="_id")
    watch_id: str
    connector: str
    query_key: str
    since: datetime | None = None
    page_token: str | None = None
    last_seen_ids: list[str] = Field(default_factory=list)
    last_ok_at: datetime | None = None
    consecutive_failures: int = 0
    paused_until: datetime | None = None

    model_config = {"populate_by_name": True}


class QuotaUsageDoc(BaseModel):
    """quota_usage collection — one per (connector, period)."""

    id: str | None = Field(default=None, alias="_id")
    connector: str
    period: str  # YYYY-MM-DD or YYYY-MM
    units_used: int = 0
    calls: int = 0
    exhausted: bool = False
    updated_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class ConnectorRunStats(BaseModel):
    fetched: int = 0
    new: int = 0
    updated: int = 0
    errors: list[str] = Field(default_factory=list)
    quota_used: int = 0


class JobRunDoc(BaseModel):
    """job_runs collection."""

    id: str | None = Field(default=None, alias="_id")
    job: JobType
    watch_slug: str | None = None
    status: JobStatus = "running"
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    stats: dict[str, ConnectorRunStats] = Field(default_factory=dict)
    error: str | None = None

    model_config = {"populate_by_name": True}
```

Create `persistence/corpus_repository.py`:
```python
"""Async MongoDB repository for watches, items, cursors, quota_usage, and job_runs."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ReturnDocument, UpdateOne
from pymongo.errors import DuplicateKeyError

from persistence.models.corpus import (
    ConnectorRunStats,
    CursorDoc,
    ItemDoc,
    JobRunDoc,
    JobStatus,
    QuotaUsageDoc,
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
```

Modify `persistence/mongo.py` to add `ensure_corpus_indexes(db)` and invoke it inside `ensure_indexes(db)`:
```python
async def ensure_corpus_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create indexes for the collection framework collections idempotently."""
    await db.watches.create_index("slug", unique=True)
    await db.watches.create_index("active")

    await db.items.create_index(
        [("platform", 1), ("platform_item_id", 1)], unique=True
    )
    await db.items.create_index("watch_ids")
    await db.items.create_index("content_hash")
    await db.items.create_index([("platform", 1), ("kind", 1), ("published_at", -1)])

    await db.cursors.create_index(
        [("watch_id", 1), ("connector", 1), ("query_key", 1)], unique=True
    )
    await db.quota_usage.create_index(
        [("connector", 1), ("period", 1)], unique=True
    )
    await db.job_runs.create_index([("started_at", -1)])
```
And at the end of `ensure_indexes(db)`:
```python
    await ensure_corpus_indexes(db)
```

- [ ] **Step 4: Run tests to verify they pass**

Start MongoDB if not running (`docker compose up -d mongo`), then run:
`.venv/bin/pytest tests/test_corpus_repository.py -v`
Expected: 4 PASSED (with live MongoDB; skipped cleanly only if MongoDB is unreachable).

- [ ] **Step 5: Commit**

```bash
git add persistence/models/corpus.py persistence/corpus_repository.py persistence/mongo.py tests/test_corpus_repository.py
git commit -m "feat: add corpus models, indexes, and Mongo repository"
```

---

### Task 3: Connector Base Interface, Block-Page Detection, and Registry

**Files:**
- Create: `connectors/__init__.py`
- Create: `connectors/base.py`
- Create: `connectors/registry.py`
- Test: `tests/test_connector_registry.py`

**Interfaces:**
- Consumes: `app.config.settings.Settings`, `persistence.models.corpus.ItemKind`, `persistence.models.corpus.Market`.
- Produces:
  - In `connectors/base.py`:
    - `TosRisk = Literal["low", "medium", "high"]`
    - `TOS_RISK_ORDER: dict[TosRisk, int]` (`low: 0, medium: 1, high: 2`)
    - `ErrorKind = Literal["RATE_LIMITED", "QUOTA_EXHAUSTED", "AUTH", "BLOCKED", "TRANSIENT", "BAD_QUERY"]`
    - `QuotaPeriod = Literal["day", "month"] | None`
    - `QuotaSpec(unit: str, limit: int | None, period: QuotaPeriod, requires_key: bool = False)`
    - `Query(watch_id: str, text: str, lang: str, market: Market, since: datetime | None = None, page_token: str | None = None, last_seen_ids: list[str] = ..., limit: int = 100, extra: dict[str, Any] = ...)`
    - `ItemDraft(platform: str, platform_item_id: str, kind: ItemKind, url: str, title: str = "", text: str = "", parent_id: str | None = None, lang: str | None = None, author_raw: str | None = None, published_at: datetime | None = None, engagement: dict[str, Any] = ..., meta: dict[str, Any] = ...)`
    - `ConnectorError(kind: ErrorKind, retryable: bool, message: str)`
    - `ConnectorResult(items: list[ItemDraft] = ..., next_page_token: str | None = None, newest_seen: datetime | None = None, quota_used: int = 0, error: ConnectorError | None = None)`
    - `Connector(ABC)` with `name`, `markets: frozenset[Market]`, `tos_risk: TosRisk`, `quota: QuotaSpec`, `min_delay_seconds: float = 0.0`, `is_configured(settings: Settings) -> bool`, `async def collect(self, query: Query, budget: int) -> ConnectorResult`
    - `detect_block_page(status_code: int, body: str, content_type: str = "") -> bool`
  - In `connectors/registry.py`:
    - `ConnectorRegistry(settings: Settings)`
    - `register(connector: Connector) -> bool`
    - `get(name: str) -> Connector | None`
    - `list_names() -> list[str]`
    - `default_sources_for_markets(markets: list[Market]) -> list[str]` (excludes `"github"` by default per spec §4)
    - `build_default_registry(settings: Settings) -> ConnectorRegistry`

- [ ] **Step 1: Write the failing test (pins Review Focus #3)**

Create `tests/test_connector_registry.py`:
```python
from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorResult,
    Query,
    QuotaSpec,
    detect_block_page,
)
from connectors.registry import ConnectorRegistry


class _DummyConnector(Connector):
    def __init__(self, name: str, markets, tos_risk, requires_key: bool, configured: bool):
        self.name = name
        self.markets = frozenset(markets)
        self.tos_risk = tos_risk
        self.quota = QuotaSpec(
            unit="request", limit=100, period="day", requires_key=requires_key
        )
        self._configured = configured

    def is_configured(self, settings: Settings) -> bool:
        return self._configured

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        return ConnectorResult()


def test_registry_filters_by_tos_risk_and_keys():
    settings = Settings(_env_file=None, MAX_TOS_RISK="low")
    reg = ConnectorRegistry(settings)

    assert reg.register(_DummyConnector("app_store", ["vn", "us"], "low", False, True)) is True
    assert reg.register(_DummyConnector("google_play", ["vn", "us"], "medium", False, True)) is False
    assert reg.register(_DummyConnector("youtube", ["vn", "us"], "low", True, False)) is False
    assert reg.list_names() == ["app_store"]


def test_default_sources_for_markets_excludes_github_and_filters_by_market():
    settings = Settings(_env_file=None, MAX_TOS_RISK="medium")
    reg = ConnectorRegistry(settings)
    reg.register(_DummyConnector("app_store", ["vn", "us", "cn"], "low", False, True))
    reg.register(_DummyConnector("v2ex", ["cn"], "low", False, True))
    reg.register(_DummyConnector("github", ["us"], "low", False, True))

    assert reg.default_sources_for_markets(["vn"]) == ["app_store"]
    assert sorted(reg.default_sources_for_markets(["cn"])) == ["app_store", "v2ex"]
    assert "github" not in reg.default_sources_for_markets(["us"])


def test_detect_block_page_catches_200_captcha_and_cloudflare():
    assert detect_block_page(200, "<html><title>Just a moment...</title>cf-browser-verification</html>", "text/html") is True
    assert detect_block_page(200, "<html>Please complete the CAPTCHA to continue</html>", "text/html") is True
    assert detect_block_page(403, "Access denied", "text/html") is True
    assert detect_block_page(200, '{"hits": []}', "application/json") is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_connector_registry.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'connectors'`.

- [ ] **Step 3: Implement `connectors/__init__.py`, `connectors/base.py`, and `connectors/registry.py`**

Create `connectors/__init__.py` (empty file).

Create `connectors/base.py`:
```python
"""Base interfaces and result contracts for all collection connectors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
import re
from typing import Any, Literal

from app.config.settings import Settings
from persistence.models.corpus import ItemKind, Market

TosRisk = Literal["low", "medium", "high"]
TOS_RISK_ORDER: dict[TosRisk, int] = {"low": 0, "medium": 1, "high": 2}

ErrorKind = Literal[
    "RATE_LIMITED",
    "QUOTA_EXHAUSTED",
    "AUTH",
    "BLOCKED",
    "TRANSIENT",
    "BAD_QUERY",
]
QuotaPeriod = Literal["day", "month"] | None


@dataclass(frozen=True)
class QuotaSpec:
    unit: str
    limit: int | None
    period: QuotaPeriod
    requires_key: bool = False


@dataclass
class Query:
    watch_id: str
    text: str
    lang: str
    market: Market
    since: datetime | None = None
    page_token: str | None = None
    last_seen_ids: list[str] = field(default_factory=list)
    limit: int = 100
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class ItemDraft:
    platform: str
    platform_item_id: str
    kind: ItemKind
    url: str
    title: str = ""
    text: str = ""
    parent_id: str | None = None
    lang: str | None = None
    author_raw: str | None = None
    published_at: datetime | None = None
    engagement: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ConnectorError:
    kind: ErrorKind
    retryable: bool
    message: str


@dataclass
class ConnectorResult:
    items: list[ItemDraft] = field(default_factory=list)
    next_page_token: str | None = None
    newest_seen: datetime | None = None
    quota_used: int = 0
    error: ConnectorError | None = None


_BLOCK_PATTERNS = re.compile(
    r"(cf-browser-verification|attention required! \| cloudflare|"
    r"just a moment\.\.\.|verify you are human|complete the captcha|"
    r"g-recaptcha|hcaptcha|access denied|bot detection|unusual traffic)",
    re.IGNORECASE,
)


def detect_block_page(status_code: int, body: str, content_type: str = "") -> bool:
    """Detect HTTP 403/451 or 200-OK HTML block/CAPTCHA challenge pages."""
    if status_code in (403, 451):
        return True
    ct = content_type.lower()
    if "application/json" in ct and not body.lstrip().startswith("<"):
        return False
    return bool(_BLOCK_PATTERNS.search(body[:8000]))


class Connector(ABC):
    name: str
    markets: frozenset[Market]
    tos_risk: TosRisk
    quota: QuotaSpec
    min_delay_seconds: float = 0.0

    def is_configured(self, settings: Settings) -> bool:
        return not self.quota.requires_key

    @abstractmethod
    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        """Collect items without exceeding `budget` quota units. Never raise on API errors."""
```

Create `connectors/registry.py`:
```python
"""Risk-gated, key-checked connector registry."""

from __future__ import annotations

import logging

from app.config.settings import Settings
from connectors.base import Connector, TOS_RISK_ORDER
from persistence.models.corpus import Market

logger = logging.getLogger(__name__)

# Spec §4: github is opt-in per watch (`sources` must explicitly include "github").
OPT_IN_ONLY_CONNECTORS: frozenset[str] = frozenset({"github"})


class ConnectorRegistry:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._connectors: dict[str, Connector] = {}

    def register(self, connector: Connector) -> bool:
        max_rank = TOS_RISK_ORDER[self.settings.max_tos_risk]
        conn_rank = TOS_RISK_ORDER[connector.tos_risk]
        if conn_rank > max_rank:
            logger.info(
                "Skipping connector %s: tos_risk=%s exceeds MAX_TOS_RISK=%s",
                connector.name,
                connector.tos_risk,
                self.settings.max_tos_risk,
            )
            return False
        if not connector.is_configured(self.settings):
            logger.info("Skipping connector %s: required key missing", connector.name)
            return False
        self._connectors[connector.name] = connector
        return True

    def get(self, name: str) -> Connector | None:
        return self._connectors.get(name)

    def list_names(self) -> list[str]:
        return list(self._connectors.keys())

    def all(self) -> list[Connector]:
        return list(self._connectors.values())

    def default_sources_for_markets(self, markets: list[Market]) -> list[str]:
        market_set = set(markets)
        return [
            name
            for name, conn in self._connectors.items()
            if name not in OPT_IN_ONLY_CONNECTORS and bool(conn.markets & market_set)
        ]


def build_default_registry(settings: Settings) -> ConnectorRegistry:
    """Build registry populated with all Wave-1 connectors that pass key & risk checks."""
    return ConnectorRegistry(settings)
```
*(Note: Task 10 registers the 8 concrete Wave-1 connectors inside `build_default_registry` once all 8 connector modules exist.)*

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_connector_registry.py -v`
Expected: 3 PASSED.

- [ ] **Step 5: Commit**

```bash
git add connectors/__init__.py connectors/base.py connectors/registry.py tests/test_connector_registry.py
git commit -m "feat: add connector base contract, block detection, and registry"
```

---

### Task 4: Normalization (PII Scrubbing, HMAC `author_hash`, URL-Free `content_hash`)

**Files:**
- Create: `collection/__init__.py`
- Create: `collection/normalize.py`
- Test: `tests/test_normalize_corpus.py`

**Interfaces:**
- Consumes: `connectors.base.ItemDraft`, `persistence.models.corpus.ItemDoc`, `persistence.models.corpus.Market`.
- Produces:
  - `ConfigurationError(RuntimeError)`
  - `scrub_pii(text: str) -> str`
  - `compute_author_hash(platform: str, author_raw: str | None, salt: str | None) -> str | None`
  - `compute_content_hash(text: str) -> str`
  - `normalize_draft(draft: ItemDraft, *, watch_id: str, market: Market, query_lang: str, salt: str | None, now: datetime | None = None) -> ItemDoc`

- [ ] **Step 1: Write the failing test (pins Review Focus #1 and #4)**

Create `tests/test_normalize_corpus.py`:
```python
import pytest

from collection.normalize import (
    ConfigurationError,
    compute_author_hash,
    compute_content_hash,
    normalize_draft,
    scrub_pii,
)
from connectors.base import ItemDraft


def test_scrub_pii_removes_emails_phones_and_mentions():
    raw = (
        "Contact @john_doe at john.doe+test@example.com or call +84 912-345-678 "
        "or 0987654321 or (415) 555-0199 for help."
    )
    cleaned = scrub_pii(raw)
    assert "john.doe" not in cleaned
    assert "@john_doe" not in cleaned
    assert "912" not in cleaned
    assert "0987654321" not in cleaned
    assert "555-0199" not in cleaned
    assert "Contact" in cleaned


def test_author_hash_is_deterministic_and_platform_scoped():
    h1 = compute_author_hash("youtube", "alice", "my-salt")
    h2 = compute_author_hash("youtube", "alice", "my-salt")
    h3 = compute_author_hash("hackernews", "alice", "my-salt")
    assert h1 == h2
    assert h1 != h3
    assert compute_author_hash("youtube", None, "my-salt") is None
    assert compute_author_hash("youtube", "   ", "my-salt") is None


def test_missing_salt_raises_configuration_error():
    draft = ItemDraft(
        platform="hackernews",
        platform_item_id="1",
        kind="comment",
        url="https://news.ycombinator.com/item?id=1",
        text="hello",
        author_raw="bob",
    )
    with pytest.raises(ConfigurationError):
        normalize_draft(draft, watch_id="w1", market="us", query_lang="en", salt=None)
    with pytest.raises(ConfigurationError):
        normalize_draft(draft, watch_id="w1", market="us", query_lang="en", salt="   ")


def test_content_hash_ignores_urls_and_whitespace_to_catch_crossposts():
    t1 = "App crashes when exporting CSV!   See https://example.com/a?x=1"
    t2 = "app crashes when exporting csv! see https://other.org/b"
    assert compute_content_hash(t1) == compute_content_hash(t2)


def test_normalize_draft_populates_fields_and_falls_back_to_query_lang():
    draft = ItemDraft(
        platform="app_store",
        platform_item_id="r-99",
        kind="review",
        parent_id="app-1",
        url="https://apps.apple.com/us/app/id1",
        title="Buggy sync",
        text="Email me at a@b.com @devteam",
        author_raw="user42",
        engagement={"rating": 1},
    )
    item = normalize_draft(
        draft, watch_id="w1", market="vn", query_lang="vi", salt="salt-1"
    )
    assert item.lang == "vi"
    assert item.market == "vn"
    assert item.watch_ids == ["w1"]
    assert "a@b.com" not in item.text
    assert "@devteam" not in item.text
    assert item.author_hash == compute_author_hash("app_store", "user42", "salt-1")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_normalize_corpus.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'collection'`.

- [ ] **Step 3: Implement `collection/__init__.py` and `collection/normalize.py`**

Create `collection/__init__.py` (empty file).

Create `collection/normalize.py`:
```python
"""PII scrubbing, HMAC author hashing, URL-free content hashing, and ItemDraft normalization."""

from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
import re

from connectors.base import ItemDraft
from persistence.models.corpus import ItemDoc, Market
from persistence.models.documents import utcnow


class ConfigurationError(RuntimeError):
    """Raised when required runtime configuration (such as AUTHOR_HASH_SALT) is missing."""


_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_MENTION_RE = re.compile(r"(?<!\w)@[A-Za-z0-9_.-]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?|\d{2,4}[\s.-]?)\d{3,4}[\s.-]?\d{3,4}(?!\w)"
)
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")


def require_salt(salt: str | None) -> str:
    if not salt or not salt.strip():
        raise ConfigurationError(
            "AUTHOR_HASH_SALT must be configured before running collection"
        )
    return salt.strip()


def scrub_pii(text: str) -> str:
    if not text:
        return ""
    cleaned = _EMAIL_RE.sub("[email]", text)
    cleaned = _MENTION_RE.sub("[mention]", cleaned)
    cleaned = _PHONE_RE.sub("[phone]", cleaned)
    return cleaned


def compute_author_hash(
    platform: str, author_raw: str | None, salt: str | None
) -> str | None:
    secret = require_salt(salt)
    if not author_raw or not author_raw.strip():
        return None
    msg = f"{platform}:{author_raw.strip()}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def compute_content_hash(text: str) -> str:
    """Stable SHA-256 hash of lowercased, whitespace-collapsed, URL-stripped text."""
    stripped = _URL_RE.sub(" ", text or "")
    normalized = _WS_RE.sub(" ", stripped.lower()).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def normalize_draft(
    draft: ItemDraft,
    *,
    watch_id: str,
    market: Market,
    query_lang: str,
    salt: str | None,
    now: datetime | None = None,
) -> ItemDoc:
    require_salt(salt)
    ts = now or utcnow()
    clean_title = scrub_pii(draft.title)
    clean_text = scrub_pii(draft.text)
    hash_input = f"{clean_title} {clean_text}".strip() if not clean_text else clean_text
    return ItemDoc(
        platform=draft.platform,
        platform_item_id=draft.platform_item_id,
        kind=draft.kind,
        parent_id=draft.parent_id,
        url=draft.url,
        title=clean_title,
        text=clean_text,
        lang=(draft.lang or query_lang).lower(),
        market=market,
        author_hash=compute_author_hash(draft.platform, draft.author_raw, salt),
        published_at=draft.published_at,
        collected_at=ts,
        updated_at=ts,
        engagement=dict(draft.engagement),
        watch_ids=[watch_id],
        content_hash=compute_content_hash(hash_input),
        meta=dict(draft.meta),
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_normalize_corpus.py -v`
Expected: 5 PASSED.

- [ ] **Step 5: Commit**

```bash
git add collection/__init__.py collection/normalize.py tests/test_normalize_corpus.py
git commit -m "feat: add PII scrubbing, HMAC author hash, and item normalization"
```


---

### Task 5: Deterministic Query Planner & Quota Ledger

**Files:**
- Create: `collection/planner.py`
- Create: `collection/quota.py`
- Test: `tests/test_collection_planner.py`
- Test: `tests/test_collection_quota.py`

**Interfaces:**
- Consumes: `persistence.models.corpus.WatchDoc`, `persistence.models.corpus.Market`, `persistence.corpus_repository.CorpusRepository`, `connectors.base.Query`, `connectors.base.QuotaSpec`, `connectors.registry.ConnectorRegistry`, `app.config.settings.Settings`.
- Produces:
  - In `collection/planner.py`:
    - `MARKET_LANG: dict[Market, str]` (`{"vn": "vi", "us": "en", "cn": "zh"}`)
    - `MARKET_SITE_DOMAINS: dict[Market, tuple[str, ...]]` (`{"vn": ("voz.vn", "tinhte.vn"), "us": (), "cn": ("zhihu.com",)}`)
    - `PlannedQuery(connector: str, query_key: str, query: Query)`
    - `make_query_key(connector: str, market: Market, lang: str, text: str) -> str`
    - `plan_queries_for_watch(watch: WatchDoc, registry: ConnectorRegistry, settings: Settings) -> list[PlannedQuery]`
  - In `collection/quota.py`:
    - `period_key(period: Literal["day", "month"] | None, now: datetime) -> str | None`
    - `calculate_connector_budget(quota: QuotaSpec, *, used: int, exhausted: bool, active_watch_count: int, now: datetime, max_items_cap: int) -> int`
    - `QuotaLedger(repo: CorpusRepository, settings: Settings)`
      - `async def budget_for(connector: str, quota: QuotaSpec, *, active_watch_count: int, now: datetime | None = None) -> int`
      - `async def record(connector: str, quota: QuotaSpec, *, units: int, calls: int = 1, now: datetime | None = None) -> None`
      - `async def mark_exhausted(connector: str, quota: QuotaSpec, *, now: datetime | None = None) -> None`

- [ ] **Step 1: Write the failing planner and quota tests**

Create `tests/test_collection_planner.py`:
```python
from app.config.settings import Settings
from collection.planner import make_query_key, plan_queries_for_watch
from connectors.base import Connector, ConnectorResult, Query, QuotaSpec
from connectors.registry import ConnectorRegistry
from persistence.models.corpus import SeedApp, WatchDoc, WatchKeywords


class _StubConnector(Connector):
    def __init__(self, name: str, markets):
        self.name = name
        self.markets = frozenset(markets)
        self.tos_risk = "low"
        self.quota = QuotaSpec(unit="req", limit=None, period=None)

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        return ConnectorResult()


def test_query_key_is_stable_and_unique():
    k1 = make_query_key("web", "vn", "vi", "quản lý chi tiêu")
    k2 = make_query_key("web", "vn", "vi", "quản lý chi tiêu")
    k3 = make_query_key("web", "us", "en", "quản lý chi tiêu")
    assert k1 == k2
    assert k1 != k3


def test_plan_queries_maps_market_to_lang_adds_site_queries_and_rss_and_seeds():
    settings = Settings(_env_file=None, MAX_ITEMS_PER_CONNECTOR_RUN=250)
    reg = ConnectorRegistry(settings)
    for name, mkts in [
        ("web", ["vn", "us", "cn"]),
        ("app_store", ["vn", "us", "cn"]),
        ("v2ex", ["cn"]),
        ("rss", ["vn", "us", "cn"]),
        ("github", ["us"]),
    ]:
        reg.register(_StubConnector(name, mkts))

    watch = WatchDoc(
        id="w1",
        slug="finance",
        name="Finance",
        markets=["vn", "cn"],
        keywords=WatchKeywords(vi=["sổ thu chi"], en=["budget"], zh=["记账"]),
        seed_apps=[SeedApp(store="app_store", app_id="12345", country="vn")],
        sources=["web", "app_store", "v2ex", "rss", "github"],
        rss_feeds=["https://example.com/feed.xml"],
    )

    planned = plan_queries_for_watch(watch, reg, settings)
    by_conn: dict[str, list[str]] = {}
    for p in planned:
        by_conn.setdefault(p.connector, []).append(p.query.text)

    # github only supports "us", so it must produce 0 queries for vn/cn watch.
    assert "github" not in by_conn
    # web gets direct keywords + site:voz.vn + site:tinhte.vn (vn) + site:zhihu.com (cn)
    assert "sổ thu chi" in by_conn["web"]
    assert "site:voz.vn sổ thu chi" in by_conn["web"]
    assert "site:tinhte.vn sổ thu chi" in by_conn["web"]
    assert "site:zhihu.com 记账" in by_conn["web"]
    # v2ex gets cn/zh only
    assert by_conn["v2ex"] == ["记账"]
    # rss gets feed URL once
    assert by_conn["rss"] == ["https://example.com/feed.xml"]
    # app_store gets keywords plus seed app query
    seed_queries = [
        p for p in planned if p.connector == "app_store" and p.query.extra.get("seed_app_id") == "12345"
    ]
    assert len(seed_queries) == 1
```

Create `tests/test_collection_quota.py`:
```python
from datetime import datetime, timezone

from collection.quota import calculate_connector_budget, period_key
from connectors.base import QuotaSpec


def test_period_keys():
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    assert period_key("day", now) == "2026-12-10"
    assert period_key("month", now) == "2026-12"
    assert period_key(None, now) is None


def test_daily_quota_keeps_20_percent_reserve_and_divides_by_watches():
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    spec = QuotaSpec(unit="units", limit=10_000, period="day", requires_key=True)
    # 10_000 * 0.8 = 8_000; 8_000 - 2_000 = 6_000; / 3 watches = 2_000
    budget = calculate_connector_budget(
        spec, used=2_000, exhausted=False, active_watch_count=3, now=now, max_items_cap=500
    )
    assert budget == 2_000


def test_monthly_quota_splits_across_remaining_days_and_watches():
    # Dec has 31 days; on Dec 10 there are 22 days remaining (10..31 inclusive).
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    spec = QuotaSpec(unit="credits", limit=1_000, period="month", requires_key=True)
    # (1000 - 120) = 880 / 22 days = 40 / 2 watches = 20
    budget = calculate_connector_budget(
        spec, used=120, exhausted=False, active_watch_count=2, now=now, max_items_cap=500
    )
    assert budget == 20


def test_exhausted_quota_returns_zero_and_unlimited_returns_cap():
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    limited = QuotaSpec(unit="credits", limit=1000, period="month")
    assert (
        calculate_connector_budget(
            limited, used=0, exhausted=True, active_watch_count=1, now=now, max_items_cap=500
        )
        == 0
    )
    unlimited = QuotaSpec(unit="items", limit=None, period=None)
    assert (
        calculate_connector_budget(
            unlimited, used=999, exhausted=False, active_watch_count=4, now=now, max_items_cap=500
        )
        == 500
    )
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest tests/test_collection_planner.py tests/test_collection_quota.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `collection/planner.py` and `collection/quota.py`**

Create `collection/planner.py`:
```python
"""Deterministic watch -> connector query planner."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

from app.config.settings import Settings
from connectors.base import Query
from connectors.registry import ConnectorRegistry
from persistence.models.corpus import Market, WatchDoc

MARKET_LANG: dict[Market, str] = {
    "vn": "vi",
    "us": "en",
    "cn": "zh",
}

MARKET_SITE_DOMAINS: dict[Market, tuple[str, ...]] = {
    "vn": ("voz.vn", "tinhte.vn"),
    "us": (),
    "cn": ("zhihu.com",),
}


@dataclass(frozen=True)
class PlannedQuery:
    connector: str
    query_key: str
    query: Query


def make_query_key(connector: str, market: Market, lang: str, text: str) -> str:
    payload = json.dumps([connector, market, lang, text], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def _keywords_for_lang(watch: WatchDoc, lang: str) -> list[str]:
    raw = getattr(watch.keywords, lang, []) or []
    return list(dict.fromkeys(k.strip() for k in raw if k and k.strip()))


def plan_queries_for_watch(
    watch: WatchDoc,
    registry: ConnectorRegistry,
    settings: Settings,
) -> list[PlannedQuery]:
    watch_id = watch.id or watch.slug
    sources = watch.sources or registry.default_sources_for_markets(watch.markets)
    limit = settings.max_items_per_connector_run
    planned: list[PlannedQuery] = []
    seen_keys: set[tuple[str, str]] = set()

    def _add(connector_name: str, market: Market, lang: str, text: str, extra: dict | None = None) -> None:
        qk = make_query_key(connector_name, market, lang, text)
        if (connector_name, qk) in seen_keys:
            return
        seen_keys.add((connector_name, qk))
        planned.append(
            PlannedQuery(
                connector=connector_name,
                query_key=qk,
                query=Query(
                    watch_id=watch_id,
                    text=text,
                    lang=lang,
                    market=market,
                    limit=limit,
                    extra=extra or {},
                ),
            )
        )

    for source_name in sources:
        conn = registry.get(source_name)
        if conn is None:
            continue

        if source_name == "rss":
            feeds = list(dict.fromkeys(watch.rss_feeds or settings.rss_feed_list()))
            default_market: Market = watch.markets[0] if watch.markets else "us"
            default_lang = MARKET_LANG[default_market]
            for feed_url in feeds:
                _add("rss", default_market, default_lang, feed_url, extra={"feed_url": feed_url})
            continue

        for market in watch.markets:
            if market not in conn.markets:
                continue
            lang = MARKET_LANG[market]
            keywords = _keywords_for_lang(watch, lang)
            for kw in keywords:
                _add(source_name, market, lang, kw)
                if source_name == "web":
                    for domain in MARKET_SITE_DOMAINS.get(market, ()):
                        _add(source_name, market, lang, f"site:{domain} {kw}")

        if source_name in ("app_store", "google_play"):
            for seed in watch.seed_apps:
                if seed.store != source_name:
                    continue
                seed_market: Market = (
                    seed.country.lower() if seed.country.lower() in ("vn", "us", "cn") else "us"
                )  # type: ignore[assignment]
                if seed_market not in conn.markets:
                    continue
                _add(
                    source_name,
                    seed_market,
                    MARKET_LANG[seed_market],
                    f"seed:{seed.app_id}:{seed.country.lower()}",
                    extra={"seed_app_id": seed.app_id, "seed_country": seed.country.lower()},
                )

    return planned
```

Create `collection/quota.py`:
```python
"""Quota calculation and ledger backed by MongoDB quota_usage."""

from __future__ import annotations

import calendar
from datetime import datetime, timezone
from typing import Literal

from app.config.settings import Settings
from connectors.base import QuotaSpec
from persistence.corpus_repository import CorpusRepository
from persistence.models.documents import utcnow

DAILY_SAFETY_FACTOR = 0.8


def period_key(period: Literal["day", "month"] | None, now: datetime) -> str | None:
    if period is None:
        return None
    utc_now = now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)
    if period == "day":
        return utc_now.strftime("%Y-%m-%d")
    if period == "month":
        return utc_now.strftime("%Y-%m")
    raise ValueError(f"Unsupported quota period: {period}")


def calculate_connector_budget(
    quota: QuotaSpec,
    *,
    used: int,
    exhausted: bool,
    active_watch_count: int,
    now: datetime,
    max_items_cap: int,
) -> int:
    if exhausted:
        return 0
    if quota.period is None or quota.limit is None:
        return max(1, max_items_cap)

    watches = max(1, active_watch_count)
    if quota.period == "day":
        available = max(0.0, quota.limit * DAILY_SAFETY_FACTOR - used)
        return int(available // watches)

    if quota.period == "month":
        utc_now = now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)
        days_in_month = calendar.monthrange(utc_now.year, utc_now.month)[1]
        days_remaining = max(1, days_in_month - utc_now.day + 1)
        remaining = max(0.0, quota.limit - used)
        daily_share = remaining / days_remaining
        return int(daily_share // watches)

    return max(1, max_items_cap)


class QuotaLedger:
    def __init__(self, repo: CorpusRepository, settings: Settings) -> None:
        self.repo = repo
        self.settings = settings

    async def budget_for(
        self,
        connector: str,
        quota: QuotaSpec,
        *,
        active_watch_count: int,
        now: datetime | None = None,
    ) -> int:
        ts = now or utcnow()
        pk = period_key(quota.period, ts)
        used = 0
        exhausted = False
        if pk is not None:
            doc = await self.repo.get_quota_usage(connector, pk)
            if doc is not None:
                used = doc.units_used
                exhausted = doc.exhausted
        return calculate_connector_budget(
            quota,
            used=used,
            exhausted=exhausted,
            active_watch_count=active_watch_count,
            now=ts,
            max_items_cap=self.settings.max_items_per_connector_run,
        )

    async def record(
        self,
        connector: str,
        quota: QuotaSpec,
        *,
        units: int,
        calls: int = 1,
        now: datetime | None = None,
    ) -> None:
        ts = now or utcnow()
        pk = period_key(quota.period or "day", ts)
        assert pk is not None
        await self.repo.increment_quota_usage(connector, pk, units=units, calls=calls)

    async def mark_exhausted(
        self,
        connector: str,
        quota: QuotaSpec,
        *,
        now: datetime | None = None,
    ) -> None:
        ts = now or utcnow()
        pk = period_key(quota.period or "day", ts)
        assert pk is not None
        await self.repo.mark_quota_exhausted(connector, pk, limit=quota.limit)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_collection_planner.py tests/test_collection_quota.py -v`
Expected: 6 PASSED.

- [ ] **Step 5: Commit**

```bash
git add collection/planner.py collection/quota.py tests/test_collection_planner.py tests/test_collection_quota.py
git commit -m "feat: add deterministic query planner and quota ledger"
```

---

### Task 6: Wave-1 Public/Official Connectors (`hackernews`, `github`, `rss`)

**Files:**
- Create: `connectors/hackernews.py`
- Create: `connectors/github.py`
- Create: `connectors/rss.py`
- Create: `tests/fixtures/hackernews/comments.json`
- Create: `tests/fixtures/hackernews/stories.json`
- Create: `tests/fixtures/github/issues.json`
- Create: `tests/fixtures/rss/sample.xml`
- Test: `tests/test_connectors_public.py`

**Interfaces:**
- Consumes: `connectors.base.*`, `app.config.settings.Settings`.
- Produces:
  - `HackerNewsConnector(settings: Settings, *, http_client: httpx.AsyncClient | None = None)` (`name="hackernews"`, `markets={"us"}`, `tos_risk="low"`)
  - `GitHubIssuesConnector(settings: Settings, *, http_client: httpx.AsyncClient | None = None)` (`name="github"`, `markets={"us"}`, `tos_risk="low"`)
  - `RssConnector(settings: Settings, *, http_client: httpx.AsyncClient | None = None)` (`name="rss"`, `markets={"vn", "us", "cn"}`, `tos_risk="low"`)

- [ ] **Step 1: Create mock fixtures and write failing tests**

Create `tests/fixtures/hackernews/stories.json`:
```json
{
  "hits": [
    {
      "objectID": "41001",
      "title": "Why are invoice apps so bloated?",
      "story_text": "Every freelancer invoice tool charges $30/mo for basic PDFs.",
      "author": "pg_fan",
      "points": 88,
      "num_comments": 42,
      "created_at_i": 1765350000
    }
  ],
  "nbPages": 1
}
```

Create `tests/fixtures/hackernews/comments.json`:
```json
{
  "hits": [
    {
      "objectID": "41002",
      "story_id": 41001,
      "story_title": "Why are invoice apps so bloated?",
      "comment_text": "I just want offline mobile receipt scanning without a subscription.",
      "author": "solo_dev",
      "points": 12,
      "created_at_i": 1765353600
    },
    {
      "objectID": "40999",
      "story_id": 40900,
      "comment_text": "Older comment already seen",
      "author": "old_user",
      "created_at_i": 1765300000
    }
  ],
  "nbPages": 1
}
```

Create `tests/fixtures/github/issues.json`:
```json
{
  "total_count": 1,
  "items": [
    {
      "id": 9001,
      "number": 42,
      "title": "Mobile sync fails when offline",
      "body": "When opening the app on a flight, local entries disappear.",
      "html_url": "https://github.com/acme/tracker/issues/42",
      "user": {"login": "octocat"},
      "comments": 7,
      "reactions": {"total_count": 15},
      "created_at": "2026-12-09T10:00:00Z",
      "labels": [{"name": "bug"}]
    }
  ]
}
```

Create `tests/fixtures/rss/sample.xml`:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Indie Feed</title>
    <item>
      <guid>post-1</guid>
      <title>Struggling with VN e-invoice apps</title>
      <link>https://blog.example.com/posts/1</link>
      <description>Accounting apps lack mobile receipt OCR.</description>
      <author>minh@example.com</author>
      <pubDate>Wed, 09 Dec 2026 08:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>
```

Create `tests/test_connectors_public.py`:
```python
from pathlib import Path

import httpx

from app.config.settings import Settings
from connectors.base import Query
from connectors.github import GitHubIssuesConnector
from connectors.hackernews import HackerNewsConnector
from connectors.rss import RssConnector

FIXTURES = Path(__file__).parent / "fixtures"


async def test_hackernews_collects_stories_and_comments_and_stops_on_last_seen():
    stories = (FIXTURES / "hackernews/stories.json").read_text()
    comments = (FIXTURES / "hackernews/comments.json").read_text()

    def handler(req: httpx.Request) -> httpx.Response:
        assert "search_by_date" in str(req.url)
        tags = req.url.params.get("tags")
        if tags == "story":
            return httpx.Response(200, text=stories, headers={"content-type": "application/json"})
        return httpx.Response(200, text=comments, headers={"content-type": "application/json"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = HackerNewsConnector(Settings(_env_file=None), http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="invoice", lang="en", market="us", last_seen_ids=["40999"], limit=20),
        budget=20,
    )
    await client.aclose()

    assert res.error is None
    ids = [it.platform_item_id for it in res.items]
    assert "41001" in ids
    assert "41002" in ids
    assert "40999" not in ids
    comment = next(it for it in res.items if it.platform_item_id == "41002")
    assert comment.kind == "comment"
    assert comment.parent_id == "41001"
    assert res.newest_seen is not None


async def test_github_issues_adds_is_issue_qualifier_and_classifies_rate_limit():
    seen_q: list[str] = []
    payload = (FIXTURES / "github/issues.json").read_text()

    def handler(req: httpx.Request) -> httpx.Response:
        seen_q.append(req.url.params.get("q", ""))
        return httpx.Response(200, text=payload, headers={"content-type": "application/json"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = GitHubIssuesConnector(Settings(_env_file=None, GITHUB_TOKEN="ghp_test"), http_client=client)
    res = await conn.collect(Query(watch_id="w1", text="mobile sync", lang="en", market="us"), budget=50)
    await client.aclose()

    assert res.error is None
    assert seen_q[0] == "mobile sync is:issue"
    assert len(res.items) == 1
    assert res.items[0].kind == "issue"
    assert res.items[0].engagement == {"likes": 15, "replies": 7}
    assert res.quota_used == 1

    # 403 rate limit -> RATE_LIMITED
    rl_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(403, json={"message": "API rate limit exceeded"}, headers={"x-ratelimit-remaining": "0"})
        )
    )
    rl_conn = GitHubIssuesConnector(Settings(_env_file=None), http_client=rl_client)
    rl_res = await rl_conn.collect(Query(watch_id="w1", text="sync", lang="en", market="us"), budget=50)
    await rl_client.aclose()
    assert rl_res.error is not None
    assert rl_res.error.kind == "RATE_LIMITED"
    assert rl_res.error.retryable is True


async def test_rss_parses_feed_and_detects_block_page():
    xml = (FIXTURES / "rss/sample.xml").read_text()
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text=xml, headers={"content-type": "application/rss+xml"})
        )
    )
    conn = RssConnector(Settings(_env_file=None), http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="https://blog.example.com/rss", lang="vi", market="vn"),
        budget=50,
    )
    await client.aclose()
    assert res.error is None
    assert len(res.items) == 1
    assert res.items[0].platform_item_id == "post-1"
    assert res.items[0].kind == "post"

    # 200 CAPTCHA -> BLOCKED
    blk_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, text="<html>Just a moment... cf-browser-verification</html>", headers={"content-type": "text/html"})
        )
    )
    blk_conn = RssConnector(Settings(_env_file=None), http_client=blk_client)
    blk_res = await blk_conn.collect(
        Query(watch_id="w1", text="https://blocked.example.com/rss", lang="en", market="us"),
        budget=50,
    )
    await blk_client.aclose()
    assert blk_res.error is not None
    assert blk_res.error.kind == "BLOCKED"
    assert blk_res.error.retryable is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_connectors_public.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'connectors.github'`.

- [ ] **Step 3: Implement `connectors/hackernews.py`, `connectors/github.py`, and `connectors/rss.py`**

Create `connectors/hackernews.py`:
```python
"""Hacker News connector using Algolia search_by_date for both stories and comments."""

from __future__ import annotations

from datetime import datetime, timezone
import html
import re

import httpx

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
    detect_block_page,
)

HN_SEARCH_BY_DATE = "https://hn.algolia.com/api/v1/search_by_date"
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    return _HTML_TAG_RE.sub(" ", html.unescape(raw)).strip()


class HackerNewsConnector(Connector):
    name = "hackernews"
    markets = frozenset({"us"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 0.25

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No budget remaining")
            )
        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest: datetime | None = query.since
        quota_used = 0
        per_tag = max(1, min(query.limit // 2 or 20, 50))

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            for tag, kind in (("comment", "comment"), ("story", "post")):
                params: dict[str, str | int] = {
                    "query": query.text,
                    "tags": tag,
                    "hitsPerPage": per_tag,
                }
                if query.since is not None:
                    params["numericFilters"] = f"created_at_i>{int(query.since.timestamp())}"

                quota_used += 1
                try:
                    resp = await client.get(HN_SEARCH_BY_DATE, params=params)
                except httpx.HTTPError as exc:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"HN HTTP error: {exc}"),
                    )

                if resp.status_code == 429:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("RATE_LIMITED", True, "HN Algolia 429"),
                    )
                if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, f"HN blocked ({resp.status_code})"),
                    )
                if resp.status_code >= 500:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"HN server error {resp.status_code}"),
                    )
                if resp.status_code >= 400:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("BAD_QUERY", False, f"HN HTTP {resp.status_code}"),
                    )

                data = resp.json()
                for hit in data.get("hits", []):
                    oid = str(hit.get("objectID") or "")
                    if not oid:
                        continue
                    if oid in seen:
                        break
                    ts_i = hit.get("created_at_i")
                    pub = (
                        datetime.fromtimestamp(int(ts_i), tz=timezone.utc)
                        if ts_i is not None
                        else None
                    )
                    if pub and (newest is None or pub > newest):
                        newest = pub

                    if tag == "comment":
                        title = str(hit.get("story_title") or "")
                        text = _strip_html(hit.get("comment_text"))
                        parent_id = str(hit["story_id"]) if hit.get("story_id") else None
                    else:
                        title = str(hit.get("title") or "")
                        text = _strip_html(hit.get("story_text")) or title
                        parent_id = None

                    url = (
                        hit.get("url")
                        or f"https://news.ycombinator.com/item?id={oid}"
                    )
                    items.append(
                        ItemDraft(
                            platform="hackernews",
                            platform_item_id=oid,
                            kind=kind,
                            parent_id=parent_id,
                            url=str(url),
                            title=title,
                            text=text[:8000],
                            lang="en",
                            author_raw=hit.get("author"),
                            published_at=pub,
                            engagement={
                                "likes": hit.get("points") or 0,
                                "replies": hit.get("num_comments") or 0,
                            },
                        )
                    )
                    if len(items) >= query.limit:
                        break
        finally:
            if close_after:
                await client.aclose()

        return ConnectorResult(items=items, newest_seen=newest, quota_used=quota_used)
```

Create `connectors/github.py`:
```python
"""GitHub Issues search connector (opt-in per watch)."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
    detect_block_page,
)

GITHUB_ISSUES_SEARCH = "https://api.github.com/search/issues"


def _build_issue_query(query: str) -> str:
    if "is:issue" in query or "is:pull-request" in query or "is:pr" in query:
        return query
    return f"{query} is:issue"


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


class GitHubIssuesConnector(Connector):
    name = "github"
    markets = frozenset({"us"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=5000, period="day", requires_key=False)
    min_delay_seconds = 1.0

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No GitHub budget remaining")
            )
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "research-agent-platform/0.1",
        }
        if self.settings.github_token:
            headers["Authorization"] = f"Bearer {self.settings.github_token}"

        q_str = _build_issue_query(query.text)
        if query.since is not None:
            q_str = f"{q_str} created:>={query.since.strftime('%Y-%m-%d')}"

        params = {
            "q": q_str,
            "sort": "created",
            "order": "desc",
            "per_page": min(query.limit, 50),
        }

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            try:
                resp = await client.get(GITHUB_ISSUES_SEARCH, params=params, headers=headers)
            except httpx.HTTPError as exc:
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("TRANSIENT", True, f"GitHub HTTP error: {exc}"),
                )
        finally:
            if close_after:
                await client.aclose()

        if resp.status_code == 401:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("AUTH", False, "GitHub token unauthorized (401)"),
            )
        if resp.status_code in (403, 429):
            rem = resp.headers.get("x-ratelimit-remaining")
            if resp.status_code == 429 or rem == "0" or "rate limit" in resp.text.lower():
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("RATE_LIMITED", True, f"GitHub rate limited ({resp.status_code})"),
                )
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("AUTH", False, f"GitHub forbidden ({resp.status_code})"),
            )
        if resp.status_code == 422:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BAD_QUERY", False, f"GitHub 422: {resp.text[:200]}"),
            )
        if resp.status_code >= 500:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"GitHub server error {resp.status_code}"),
            )
        if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BLOCKED", False, "GitHub block page"),
            )

        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        for raw in resp.json().get("items", []):
            iid = str(raw.get("id") or "")
            if not iid or iid in seen:
                continue
            pub = _parse_iso(raw.get("created_at"))
            if pub and (newest is None or pub > newest):
                newest = pub
            reactions = raw.get("reactions") or {}
            user = raw.get("user") or {}
            items.append(
                ItemDraft(
                    platform="github",
                    platform_item_id=iid,
                    kind="issue",
                    url=str(raw.get("html_url") or ""),
                    title=str(raw.get("title") or ""),
                    text=str(raw.get("body") or raw.get("title") or "")[:8000],
                    lang="en",
                    author_raw=user.get("login"),
                    published_at=pub,
                    engagement={
                        "likes": int(reactions.get("total_count") or 0),
                        "replies": int(raw.get("comments") or 0),
                    },
                    meta={"labels": [lb.get("name") for lb in raw.get("labels", []) if isinstance(lb, dict)]},
                )
            )
        return ConnectorResult(items=items, newest_seen=newest, quota_used=1)
```

Create `connectors/rss.py`:
```python
"""RSS/Atom feed connector using httpx + feedparser."""

from __future__ import annotations

from calendar import timegm
from datetime import datetime, timezone
import hashlib

import feedparser
import httpx

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
    detect_block_page,
)


def _entry_published(entry: dict) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime.fromtimestamp(timegm(parsed), tz=timezone.utc)


class RssConnector(Connector):
    name = "rss"
    markets = frozenset({"vn", "us", "cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 0.5

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        feed_url = str(query.extra.get("feed_url") or query.text)
        client = self._http_client or httpx.AsyncClient(timeout=30.0, follow_redirects=True)
        close_after = self._http_client is None
        try:
            try:
                resp = await client.get(
                    feed_url, headers={"User-Agent": "research-agent-platform/0.1"}
                )
            except httpx.HTTPError as exc:
                return ConnectorResult(
                    quota_used=1,
                    error=ConnectorError("TRANSIENT", True, f"RSS fetch failed: {exc}"),
                )
        finally:
            if close_after:
                await client.aclose()

        if resp.status_code == 429:
            return ConnectorResult(
                quota_used=1, error=ConnectorError("RATE_LIMITED", True, "RSS 429")
            )
        if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BLOCKED", False, f"RSS blocked ({resp.status_code})"),
            )
        if resp.status_code >= 500:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"RSS server error {resp.status_code}"),
            )
        if resp.status_code >= 400:
            return ConnectorResult(
                quota_used=1,
                error=ConnectorError("BAD_QUERY", False, f"RSS HTTP {resp.status_code}"),
            )

        parsed = feedparser.parse(resp.text)
        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        for entry in parsed.entries[: query.limit]:
            link = str(entry.get("link") or feed_url)
            raw_id = str(entry.get("id") or entry.get("guid") or "")
            pid = raw_id or hashlib.sha256(link.encode("utf-8")).hexdigest()[:24]
            if pid in seen:
                break
            pub = _entry_published(entry)
            if query.since and pub and pub <= query.since:
                continue
            if pub and (newest is None or pub > newest):
                newest = pub
            title = str(entry.get("title") or "")
            summary = str(entry.get("summary") or entry.get("description") or title)
            items.append(
                ItemDraft(
                    platform="rss",
                    platform_item_id=pid,
                    kind="post",
                    url=link,
                    title=title,
                    text=summary[:8000],
                    lang=query.lang,
                    author_raw=entry.get("author"),
                    published_at=pub,
                    meta={"feed_url": feed_url},
                )
            )
        return ConnectorResult(items=items, newest_seen=newest, quota_used=1)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_connectors_public.py -v`
Expected: 3 PASSED.

- [ ] **Step 5: Commit**

```bash
git add connectors/hackernews.py connectors/github.py connectors/rss.py tests/fixtures/hackernews/ tests/fixtures/github/ tests/fixtures/rss/ tests/test_connectors_public.py
git commit -m "feat: add hackernews, github issues, and rss connectors"
```

---

### Task 7: App Store & Google Play Connectors (`app_store`, `google_play`)

**Files:**
- Create: `connectors/app_store.py`
- Create: `connectors/google_play.py`
- Create: `tests/fixtures/app_store/search.json`
- Create: `tests/fixtures/app_store/reviews.json`
- Create: `tests/fixtures/google_play/search.json`
- Create: `tests/fixtures/google_play/reviews.json`
- Test: `tests/test_connectors_stores.py`

**Interfaces:**
- Consumes: `connectors.base.*`, `app.config.settings.Settings`, `google_play_scraper`.
- Produces:
  - `AppStoreConnector(settings: Settings, *, http_client: httpx.AsyncClient | None = None)` (`name="app_store"`, `markets={"vn", "us", "cn"}`, `tos_risk="low"`)
  - `GooglePlayConnector(settings: Settings, *, search_fn=None, reviews_fn=None)` (`name="google_play"`, `markets={"vn", "us"}`, `tos_risk="medium"`)

- [ ] **Step 1: Create store fixtures and write failing tests**

Create `tests/fixtures/app_store/search.json`:
```json
{
  "resultCount": 1,
  "results": [
    {
      "trackId": 555123,
      "trackName": "Pocket Budget",
      "trackViewUrl": "https://apps.apple.com/vn/app/pocket-budget/id555123",
      "description": "Simple expense tracker",
      "sellerName": "Acme Co",
      "price": 0.0,
      "currency": "VND",
      "averageUserRating": 3.4,
      "userRatingCount": 210,
      "currentVersionReleaseDate": "2025-02-01T00:00:00Z"
    }
  ]
}
```

Create `tests/fixtures/app_store/reviews.json`:
```json
{
  "feed": {
    "entry": [
      {
        "id": {"label": "rev-1"},
        "author": {"name": {"label": "nguyen_a"}},
        "im:rating": {"label": "2"},
        "title": {"label": "Hay bị mất dữ liệu"},
        "content": {"label": "Cứ cập nhật là mất hết giao dịch tháng trước."},
        "updated": {"label": "2026-12-09T09:00:00-07:00"},
        "link": {"attributes": {"href": "https://itunes.apple.com/vn/review?id=555123"}}
      }
    ]
  }
}
```

Create `tests/fixtures/google_play/search.json`:
```json
[
  {
    "appId": "com.acme.budget",
    "title": "Budget Mate",
    "description": "Track expenses daily",
    "developer": "Acme",
    "score": 3.8,
    "installs": "100,000+",
    "free": true,
    "price": 0
  }
]
```

Create `tests/fixtures/google_play/reviews.json`:
```json
[
  {
    "reviewId": "gp-rev-1",
    "userName": "Linh Tran",
    "content": "App crashes on bank CSV import every single time.",
    "score": 1,
    "thumbsUpCount": 9,
    "at": "2026-12-09T11:30:00+00:00"
  }
]
```

Create `tests/test_connectors_stores.py`:
```python
from datetime import datetime
import json
from pathlib import Path

import httpx

from app.config.settings import Settings
from connectors.app_store import AppStoreConnector
from connectors.base import Query
from connectors.google_play import GooglePlayConnector

FIXTURES = Path(__file__).parent / "fixtures"


async def test_app_store_collects_listing_and_reviews_with_parent_id():
    search_json = (FIXTURES / "app_store/search.json").read_text()
    reviews_json = (FIXTURES / "app_store/reviews.json").read_text()
    review_pages_hit: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "itunes.apple.com/search" in url:
            return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
        review_pages_hit.append(url)
        if "page=1/" in url:
            return httpx.Response(200, text=reviews_json, headers={"content-type": "application/json"})
        return httpx.Response(200, json={"feed": {}}, headers={"content-type": "application/json"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = AppStoreConnector(Settings(_env_file=None), http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="quản lý chi tiêu", lang="vi", market="vn", limit=50),
        budget=50,
    )
    await client.aclose()

    assert res.error is None
    listings = [i for i in res.items if i.kind == "app_listing"]
    reviews = [i for i in res.items if i.kind == "review"]
    assert len(listings) == 1
    assert listings[0].platform_item_id == "555123"
    assert listings[0].meta["developer"] == "Acme Co"
    assert len(reviews) == 1
    assert reviews[0].parent_id == "555123"
    assert reviews[0].engagement["rating"] == 2
    assert any("/vn/rss/customerreviews/" in u for u in review_pages_hit)


async def test_app_store_seed_app_skips_search_and_fetches_reviews():
    reviews_json = (FIXTURES / "app_store/reviews.json").read_text()
    urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        urls.append(str(req.url))
        if "page=1/" in str(req.url):
            return httpx.Response(200, text=reviews_json, headers={"content-type": "application/json"})
        return httpx.Response(200, json={"feed": {}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = AppStoreConnector(Settings(_env_file=None), http_client=client)
    res = await conn.collect(
        Query(
            watch_id="w1",
            text="seed:555123:vn",
            lang="vi",
            market="vn",
            extra={"seed_app_id": "555123", "seed_country": "vn"},
        ),
        budget=50,
    )
    await client.aclose()

    assert res.error is None
    assert not any("/search" in u for u in urls)
    assert len(res.items) == 1
    assert res.items[0].platform_item_id == "rev-1"


async def test_google_play_collects_listings_and_reviews():
    search_data = json.loads((FIXTURES / "google_play/search.json").read_text())
    rev_raw = json.loads((FIXTURES / "google_play/reviews.json").read_text())
    for r in rev_raw:
        r["at"] = datetime.fromisoformat(r["at"])

    conn = GooglePlayConnector(
        Settings(_env_file=None),
        search_fn=lambda q, **kw: search_data,
        reviews_fn=lambda app_id, **kw: (rev_raw, None),
    )
    res = await conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us", limit=50),
        budget=50,
    )

    assert res.error is None
    assert len(res.items) == 2
    listing = next(i for i in res.items if i.kind == "app_listing")
    review = next(i for i in res.items if i.kind == "review")
    assert listing.platform_item_id == "com.acme.budget"
    assert review.parent_id == "com.acme.budget"
    assert review.engagement == {"rating": 1, "likes": 9}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_connectors_stores.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'connectors.app_store'`.

- [ ] **Step 3: Implement `connectors/app_store.py` and `connectors/google_play.py`**

Create `connectors/app_store.py`:
```python
"""Apple App Store connector: iTunes Search API + Customer Reviews RSS (up to 10 pages x 50)."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
    detect_block_page,
)

ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
REVIEWS_URL_TEMPLATE = (
    "https://itunes.apple.com/{country}/rss/customerreviews/page={page}/id={app_id}/sortby=mostrecent/json"
)
MAX_REVIEW_PAGES = 10
MAX_APPS_PER_QUERY = 5


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


class AppStoreConnector(Connector):
    name = "app_store"
    markets = frozenset({"vn", "us", "cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 0.5

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        country = str(query.extra.get("seed_country") or query.market).lower()
        seed_app_id = query.extra.get("seed_app_id")
        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        quota_used = 0
        app_ids: list[str] = []

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            if seed_app_id:
                app_ids = [str(seed_app_id)]
            else:
                quota_used += 1
                try:
                    resp = await client.get(
                        ITUNES_SEARCH_URL,
                        params={
                            "term": query.text,
                            "country": country,
                            "entity": "software",
                            "limit": MAX_APPS_PER_QUERY,
                        },
                    )
                except httpx.HTTPError as exc:
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"iTunes search error: {exc}"),
                    )
                if resp.status_code == 429:
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("RATE_LIMITED", True, "iTunes 429"),
                    )
                if detect_block_page(resp.status_code, resp.text, resp.headers.get("content-type", "")):
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, f"iTunes blocked ({resp.status_code})"),
                    )
                if resp.status_code >= 500:
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"iTunes {resp.status_code}"),
                    )
                if resp.status_code >= 400:
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("BAD_QUERY", False, f"iTunes {resp.status_code}"),
                    )

                for app in resp.json().get("results", [])[:MAX_APPS_PER_QUERY]:
                    aid = str(app.get("trackId") or "")
                    if not aid:
                        continue
                    app_ids.append(aid)
                    items.append(
                        ItemDraft(
                            platform="app_store",
                            platform_item_id=aid,
                            kind="app_listing",
                            url=str(app.get("trackViewUrl") or f"https://apps.apple.com/{country}/app/id{aid}"),
                            title=str(app.get("trackName") or ""),
                            text=str(app.get("description") or "")[:8000],
                            lang=query.lang,
                            engagement={
                                "rating": app.get("averageUserRating"),
                                "rating_count": app.get("userRatingCount") or 0,
                            },
                            meta={
                                "developer": app.get("sellerName"),
                                "price": app.get("price"),
                                "currency": app.get("currency"),
                                "updated_at": app.get("currentVersionReleaseDate"),
                                "country": country,
                            },
                        )
                    )

            for app_id in app_ids:
                if len(items) >= query.limit:
                    break
                for page in range(1, MAX_REVIEW_PAGES + 1):
                    if len(items) >= query.limit:
                        break
                    url = REVIEWS_URL_TEMPLATE.format(country=country, page=page, app_id=app_id)
                    quota_used += 1
                    try:
                        r = await client.get(url)
                    except httpx.HTTPError as exc:
                        return ConnectorResult(
                            items=items,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=ConnectorError("TRANSIENT", True, f"App Store RSS error: {exc}"),
                        )
                    if r.status_code == 404:
                        break
                    if r.status_code == 429:
                        return ConnectorResult(
                            items=items,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=ConnectorError("RATE_LIMITED", True, "App Store RSS 429"),
                        )
                    if detect_block_page(r.status_code, r.text, r.headers.get("content-type", "")):
                        return ConnectorResult(
                            items=items,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=ConnectorError("BLOCKED", False, f"App Store RSS blocked ({r.status_code})"),
                        )
                    if r.status_code >= 500:
                        return ConnectorResult(
                            items=items,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=ConnectorError("TRANSIENT", True, f"App Store RSS {r.status_code}"),
                        )

                    entries = r.json().get("feed", {}).get("entry", [])
                    if isinstance(entries, dict):
                        entries = [entries]
                    if not entries:
                        break

                    hit_seen = False
                    for entry in entries:
                        rid = str((entry.get("id") or {}).get("label") or "")
                        if not rid:
                            continue
                        if rid in seen:
                            hit_seen = True
                            break
                        pub = _parse_iso((entry.get("updated") or {}).get("label"))
                        if query.since and pub and pub <= query.since:
                            hit_seen = True
                            break
                        if pub and (newest is None or pub > newest):
                            newest = pub
                        rating_str = (entry.get("im:rating") or {}).get("label")
                        rating = int(rating_str) if rating_str and rating_str.isdigit() else None
                        author = ((entry.get("author") or {}).get("name") or {}).get("label")
                        link_href = ((entry.get("link") or {}).get("attributes") or {}).get("href")
                        items.append(
                            ItemDraft(
                                platform="app_store",
                                platform_item_id=rid,
                                kind="review",
                                parent_id=app_id,
                                url=str(link_href or f"https://apps.apple.com/{country}/app/id{app_id}"),
                                title=str((entry.get("title") or {}).get("label") or ""),
                                text=str((entry.get("content") or {}).get("label") or "")[:8000],
                                lang=query.lang,
                                author_raw=author,
                                published_at=pub,
                                engagement={"rating": rating},
                                meta={"country": country},
                            )
                        )
                        if len(items) >= query.limit:
                            break
                    if hit_seen:
                        break
        finally:
            if close_after:
                await client.aclose()

        return ConnectorResult(items=items, newest_seen=newest, quota_used=quota_used)
```

Create `connectors/google_play.py`:
```python
"""Google Play connector wrapping google-play-scraper (no login, polite rate)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Callable

from google_play_scraper import Sort, reviews as gp_reviews, search as gp_search

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
)

MAX_APPS_PER_QUERY = 5
REVIEWS_PER_APP = 50


def _as_utc(dt: Any) -> datetime | None:
    if not isinstance(dt, datetime):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class GooglePlayConnector(Connector):
    name = "google_play"
    markets = frozenset({"vn", "us"})
    tos_risk = "medium"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 1.0

    def __init__(
        self,
        settings: Settings,
        *,
        search_fn: Callable[..., list[dict[str, Any]]] | None = None,
        reviews_fn: Callable[..., tuple[list[dict[str, Any]], Any]] | None = None,
    ) -> None:
        self.settings = settings
        self._search_fn = search_fn or gp_search
        self._reviews_fn = reviews_fn or gp_reviews

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        country = str(query.extra.get("seed_country") or query.market).lower()
        lang = query.lang.lower()
        seed_app_id = query.extra.get("seed_app_id")
        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        quota_used = 0
        app_ids: list[str] = []

        if seed_app_id:
            app_ids = [str(seed_app_id)]
        else:
            quota_used += 1
            try:
                apps = await asyncio.to_thread(
                    self._search_fn,
                    query.text,
                    lang=lang,
                    country=country,
                    n_hits=MAX_APPS_PER_QUERY,
                )
            except Exception as exc:
                msg = str(exc)
                kind = "RATE_LIMITED" if "429" in msg else "TRANSIENT"
                return ConnectorResult(
                    quota_used=quota_used,
                    error=ConnectorError(kind, True, f"Google Play search error: {exc}"),
                )

            for app in apps[:MAX_APPS_PER_QUERY]:
                aid = str(app.get("appId") or "")
                if not aid:
                    continue
                app_ids.append(aid)
                items.append(
                    ItemDraft(
                        platform="google_play",
                        platform_item_id=aid,
                        kind="app_listing",
                        url=f"https://play.google.com/store/apps/details?id={aid}",
                        title=str(app.get("title") or ""),
                        text=str(app.get("description") or "")[:8000],
                        lang=lang,
                        engagement={"rating": app.get("score")},
                        meta={
                            "developer": app.get("developer"),
                            "installs": app.get("installs"),
                            "free": app.get("free"),
                            "price": app.get("price"),
                            "country": country,
                        },
                    )
                )

        for app_id in app_ids:
            if len(items) >= query.limit:
                break
            quota_used += 1
            try:
                revs, _ = await asyncio.to_thread(
                    self._reviews_fn,
                    app_id,
                    lang=lang,
                    country=country,
                    sort=Sort.NEWEST,
                    count=min(REVIEWS_PER_APP, max(1, query.limit - len(items))),
                )
            except Exception as exc:
                msg = str(exc)
                kind = "RATE_LIMITED" if "429" in msg else "TRANSIENT"
                return ConnectorResult(
                    items=items,
                    newest_seen=newest,
                    quota_used=quota_used,
                    error=ConnectorError(kind, True, f"Google Play reviews error: {exc}"),
                )

            for rev in revs:
                rid = str(rev.get("reviewId") or "")
                if not rid:
                    continue
                if rid in seen:
                    break
                pub = _as_utc(rev.get("at"))
                if query.since and pub and pub <= query.since:
                    break
                if pub and (newest is None or pub > newest):
                    newest = pub
                items.append(
                    ItemDraft(
                        platform="google_play",
                        platform_item_id=rid,
                        kind="review",
                        parent_id=app_id,
                        url=f"https://play.google.com/store/apps/details?id={app_id}",
                        title="",
                        text=str(rev.get("content") or "")[:8000],
                        lang=lang,
                        author_raw=rev.get("userName"),
                        published_at=pub,
                        engagement={
                            "rating": rev.get("score"),
                            "likes": rev.get("thumbsUpCount") or 0,
                        },
                        meta={"country": country},
                    )
                )
                if len(items) >= query.limit:
                    break

        return ConnectorResult(items=items, newest_seen=newest, quota_used=quota_used)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_connectors_stores.py -v`
Expected: 3 PASSED.

- [ ] **Step 5: Commit**

```bash
git add connectors/app_store.py connectors/google_play.py tests/fixtures/app_store/ tests/fixtures/google_play/ tests/test_connectors_stores.py
git commit -m "feat: add App Store and Google Play connectors"
```

---

### Task 8: YouTube Data API v3 Connector (`youtube`)

**Files:**
- Create: `connectors/youtube.py`
- Create: `tests/fixtures/youtube/search.json`
- Create: `tests/fixtures/youtube/comments.json`
- Test: `tests/test_connector_youtube.py`

**Interfaces:**
- Consumes: `connectors.base.*`, `app.config.settings.Settings`.
- Produces:
  - `YouTubeConnector(settings: Settings, *, http_client: httpx.AsyncClient | None = None)` (`name="youtube"`, `markets={"vn", "us", "cn"}`, `tos_risk="low"`, `quota=QuotaSpec(unit="unit", limit=10_000, period="day", requires_key=True)`).

- [ ] **Step 1: Create YouTube fixtures and write failing tests**

Create `tests/fixtures/youtube/search.json`:
```json
{
  "nextPageToken": "CAUQAA",
  "items": [
    {
      "id": {"videoId": "vid_001"},
      "snippet": {
        "title": "Top 5 app quản lý chi tiêu 2026",
        "description": "Review các app ghi chép chi tiêu phổ biến",
        "channelTitle": "TechVN",
        "publishedAt": "2026-12-08T10:00:00Z"
      }
    }
  ]
}
```

Create `tests/fixtures/youtube/comments.json`:
```json
{
  "items": [
    {
      "id": "yt_c1",
      "snippet": {
        "topLevelComment": {
          "id": "yt_c1",
          "snippet": {
            "textOriginal": "App nào tự đọc SMS ngân hàng Việt Nam không mọi người?",
            "authorDisplayName": "Tuan Anh",
            "likeCount": 14,
            "publishedAt": "2026-12-09T06:00:00Z"
          }
        },
        "totalReplyCount": 3
      }
    }
  ]
}
```

Create `tests/test_connector_youtube.py`:
```python
from pathlib import Path

import httpx

from app.config.settings import Settings
from connectors.base import Query
from connectors.youtube import YouTubeConnector

FIXTURES = Path(__file__).parent / "fixtures"


async def test_youtube_collects_videos_and_comments_within_budget():
    search_json = (FIXTURES / "youtube/search.json").read_text()
    comments_json = (FIXTURES / "youtube/comments.json").read_text()
    seen_params: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_params.append(dict(req.url.params))
        if "/search" in str(req.url):
            return httpx.Response(200, text=search_json, headers={"content-type": "application/json"})
        return httpx.Response(200, text=comments_json, headers={"content-type": "application/json"})

    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = YouTubeConnector(settings, http_client=client)
    res = await conn.collect(
        Query(watch_id="w1", text="app chi tiêu", lang="vi", market="vn", limit=50),
        budget=105,
    )
    await client.aclose()

    assert res.error is None
    # 100 units for search.list + 1 unit for commentThreads.list
    assert res.quota_used == 101
    assert seen_params[0]["relevanceLanguage"] == "vi"
    assert seen_params[0]["regionCode"] == "VN"
    assert res.next_page_token == "CAUQAA"
    assert len(res.items) == 2
    comment = next(i for i in res.items if i.kind == "comment")
    assert comment.parent_id == "vid_001"
    assert comment.engagement == {"likes": 14, "replies": 3}


async def test_youtube_stops_before_exceeding_budget_and_classifies_quota_exceeded():
    settings = Settings(_env_file=None, YOUTUBE_API_KEY="yt-secret")
    conn = YouTubeConnector(settings)
    # Budget < 100 cannot even pay for search.list
    res_low = await conn.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=50,
    )
    assert res_low.quota_used == 0
    assert res_low.error is not None
    assert res_low.error.kind == "QUOTA_EXHAUSTED"

    # 403 quotaExceeded from Google -> QUOTA_EXHAUSTED
    err_body = {"error": {"errors": [{"reason": "quotaExceeded"}], "message": "Quota exceeded"}}
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(403, json=err_body))
    )
    conn2 = YouTubeConnector(settings, http_client=client)
    res_err = await conn2.collect(
        Query(watch_id="w1", text="budget", lang="en", market="us"),
        budget=200,
    )
    await client.aclose()
    assert res_err.quota_used == 100
    assert res_err.error is not None
    assert res_err.error.kind == "QUOTA_EXHAUSTED"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_connector_youtube.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'connectors.youtube'`.

- [ ] **Step 3: Implement `connectors/youtube.py`**

Create `connectors/youtube.py`:
```python
"""YouTube Data API v3 connector (search.list = 100 units, commentThreads.list = 1 unit)."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
)

YT_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YT_COMMENTS_URL = "https://www.googleapis.com/youtube/v3/commentThreads"
SEARCH_UNIT_COST = 100
COMMENT_UNIT_COST = 1
MAX_VIDEOS_PER_QUERY = 5

_MARKET_REGION = {"vn": "VN", "us": "US", "cn": "TW"}


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


def _error_reason(resp: httpx.Response) -> str:
    try:
        errs = resp.json().get("error", {}).get("errors", [])
        if errs and isinstance(errs[0], dict):
            return str(errs[0].get("reason") or "")
    except Exception:
        pass
    return ""


class YouTubeConnector(Connector):
    name = "youtube"
    markets = frozenset({"vn", "us", "cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="unit", limit=10_000, period="day", requires_key=True)
    min_delay_seconds = 0.2

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.youtube_api_key)

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        api_key = self.settings.youtube_api_key
        if not api_key:
            return ConnectorResult(
                error=ConnectorError("AUTH", False, "YOUTUBE_API_KEY not configured")
            )
        if budget < SEARCH_UNIT_COST:
            return ConnectorResult(
                error=ConnectorError(
                    "QUOTA_EXHAUSTED",
                    False,
                    f"Budget {budget} < {SEARCH_UNIT_COST} required for search.list",
                )
            )

        params: dict[str, str | int] = {
            "key": api_key,
            "part": "snippet",
            "type": "video",
            "order": "date",
            "q": query.text,
            "maxResults": MAX_VIDEOS_PER_QUERY,
            "relevanceLanguage": query.lang,
            "regionCode": _MARKET_REGION.get(query.market, "US"),
        }
        if query.since is not None:
            params["publishedAfter"] = query.since.astimezone(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
        if query.page_token:
            params["pageToken"] = query.page_token

        items: list[ItemDraft] = []
        newest = query.since
        seen = set(query.last_seen_ids)
        quota_used = 0

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            quota_used += SEARCH_UNIT_COST
            try:
                resp = await client.get(YT_SEARCH_URL, params=params)
            except httpx.HTTPError as exc:
                return ConnectorResult(
                    quota_used=quota_used,
                    error=ConnectorError("TRANSIENT", True, f"YouTube search error: {exc}"),
                )

            if resp.status_code != 200:
                reason = _error_reason(resp)
                if reason in ("quotaExceeded", "dailyLimitExceeded"):
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("QUOTA_EXHAUSTED", False, f"YouTube {reason}"),
                    )
                if resp.status_code in (401, 403):
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("AUTH", False, f"YouTube auth error ({reason or resp.status_code})"),
                    )
                if resp.status_code == 429:
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("RATE_LIMITED", True, "YouTube 429"),
                    )
                if resp.status_code >= 500:
                    return ConnectorResult(
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"YouTube {resp.status_code}"),
                    )
                return ConnectorResult(
                    quota_used=quota_used,
                    error=ConnectorError("BAD_QUERY", False, f"YouTube {resp.status_code}"),
                )

            data = resp.json()
            next_token = data.get("nextPageToken")
            video_ids: list[str] = []
            for raw in data.get("items", []):
                vid = str((raw.get("id") or {}).get("videoId") or "")
                if not vid:
                    continue
                snippet = raw.get("snippet") or {}
                pub = _parse_iso(snippet.get("publishedAt"))
                if pub and (newest is None or pub > newest):
                    newest = pub
                video_ids.append(vid)
                if vid not in seen:
                    items.append(
                        ItemDraft(
                            platform="youtube",
                            platform_item_id=vid,
                            kind="video",
                            url=f"https://www.youtube.com/watch?v={vid}",
                            title=str(snippet.get("title") or ""),
                            text=str(snippet.get("description") or snippet.get("title") or "")[:8000],
                            lang=query.lang,
                            author_raw=snippet.get("channelTitle"),
                            published_at=pub,
                        )
                    )

            for vid in video_ids:
                if len(items) >= query.limit:
                    break
                if quota_used + COMMENT_UNIT_COST > budget:
                    break
                quota_used += COMMENT_UNIT_COST
                try:
                    c_resp = await client.get(
                        YT_COMMENTS_URL,
                        params={
                            "key": api_key,
                            "part": "snippet",
                            "videoId": vid,
                            "order": "time",
                            "maxResults": min(100, max(1, query.limit - len(items))),
                        },
                    )
                except httpx.HTTPError as exc:
                    return ConnectorResult(
                        items=items,
                        next_page_token=next_token,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"YouTube comments error: {exc}"),
                    )
                if c_resp.status_code == 403:
                    reason = _error_reason(c_resp)
                    if reason == "commentsDisabled":
                        continue
                    if reason in ("quotaExceeded", "dailyLimitExceeded"):
                        return ConnectorResult(
                            items=items,
                            next_page_token=next_token,
                            newest_seen=newest,
                            quota_used=quota_used,
                            error=ConnectorError("QUOTA_EXHAUSTED", False, f"YouTube {reason}"),
                        )
                    continue
                if c_resp.status_code != 200:
                    continue

                for thread in c_resp.json().get("items", []):
                    top = (thread.get("snippet") or {}).get("topLevelComment") or {}
                    cid = str(top.get("id") or thread.get("id") or "")
                    if not cid or cid in seen:
                        continue
                    csnip = top.get("snippet") or {}
                    pub = _parse_iso(csnip.get("publishedAt"))
                    if query.since and pub and pub <= query.since:
                        continue
                    if pub and (newest is None or pub > newest):
                        newest = pub
                    items.append(
                        ItemDraft(
                            platform="youtube",
                            platform_item_id=cid,
                            kind="comment",
                            parent_id=vid,
                            url=f"https://www.youtube.com/watch?v={vid}&lc={cid}",
                            title="",
                            text=str(csnip.get("textOriginal") or "")[:8000],
                            lang=query.lang,
                            author_raw=csnip.get("authorDisplayName"),
                            published_at=pub,
                            engagement={
                                "likes": int(csnip.get("likeCount") or 0),
                                "replies": int((thread.get("snippet") or {}).get("totalReplyCount") or 0),
                            },
                        )
                    )
                    if len(items) >= query.limit:
                        break
        finally:
            if close_after:
                await client.aclose()

        return ConnectorResult(
            items=items,
            next_page_token=next_token,
            newest_seen=newest,
            quota_used=quota_used,
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_connector_youtube.py -v`
Expected: 2 PASSED.

- [ ] **Step 5: Commit**

```bash
git add connectors/youtube.py tests/fixtures/youtube/ tests/test_connector_youtube.py
git commit -m "feat: add YouTube Data API v3 connector with unit budget guard"
```


---

### Task 9: Web Search/Scrape Providers & Connectors (`web_providers`, `web`, `v2ex`)

**Files:**
- Create: `connectors/web_providers.py`
- Create: `connectors/web.py`
- Create: `connectors/v2ex.py`
- Create: `tests/fixtures/web/tavily.json`
- Create: `tests/fixtures/web/serper.json`
- Create: `tests/fixtures/v2ex/topic.json`
- Create: `tests/fixtures/v2ex/replies.json`
- Test: `tests/test_connectors_web_v2ex.py`

**Interfaces:**
- Consumes: `connectors.base.*`, `app.config.settings.Settings`.
- Produces:
  - In `connectors/web_providers.py`:
    - `BLOCKED_SCRAPE_DOMAINS: frozenset[str]` (`{"reddit.com", "facebook.com", "linkedin.com", "xiaohongshu.com"}`)
    - `is_blocked_scrape_domain(url: str) -> bool`
    - `SearchHit(url: str, title: str, snippet: str, published_at: datetime | None = None)`
    - `SearchResponse(hits: list[SearchHit], provider: str | None, quota_used: int, error: ConnectorError | None = None)`
    - `ScrapeResponse(markdown: str | None, provider: str | None, quota_used: int, error: ConnectorError | None = None)`
    - `WebProviderClient(settings: Settings, *, http_client: httpx.AsyncClient | None = None)`
      - `has_any_search_key() -> bool`
      - `async def search(self, query: str, *, max_results: int = 10) -> SearchResponse`
      - `async def is_allowed_by_robots(self, url: str) -> bool`
      - `async def scrape_page(self, url: str) -> ScrapeResponse`
  - In `connectors/web.py`:
    - `WebConnector(settings: Settings, *, providers: WebProviderClient | None = None)` (`name="web"`, `markets={"vn", "us", "cn"}`, `tos_risk="low"`, `quota=QuotaSpec(unit="credit", limit=1000, period="month", requires_key=True)`)
  - In `connectors/v2ex.py`:
    - `V2exConnector(settings: Settings, *, providers: WebProviderClient | None = None, http_client: httpx.AsyncClient | None = None, on_web_quota: Callable[[int], Awaitable[None]] | None = None)` (`name="v2ex"`, `markets={"cn"}`, `tos_risk="low"`, `quota=QuotaSpec(unit="request", limit=None, period=None, requires_key=False)`)

- [ ] **Step 1: Create web & V2EX fixtures and write failing tests (pins Review Focus #3 and #4)**

Create `tests/fixtures/web/tavily.json`:
```json
{
  "results": [
    {
      "title": "App chi tiêu tốt nhất trên VOZ",
      "url": "https://voz.vn/t/app-chi-tieu.123/",
      "content": "Anh em đang dùng app nào để ghi chi tiêu không quảng cáo?"
    },
    {
      "title": "Reddit budgeting thread",
      "url": "https://old.reddit.com/r/personalfinance/comments/abc/budget/",
      "content": "Looking for a simple offline budget app"
    }
  ]
}
```

Create `tests/fixtures/web/serper.json`:
```json
{
  "organic": [
    {
      "title": "V2EX topic on expense apps",
      "link": "https://www.v2ex.com/t/109001",
      "snippet": "有没有好用的离线记账 App 推荐？"
    }
  ]
}
```

Create `tests/fixtures/v2ex/topic.json`:
```json
[
  {
    "id": 109001,
    "title": "有没有好用的离线记账 App 推荐？",
    "content": "现在的记账软件广告太多而且强制云同步，求推荐本地优先的。",
    "url": "https://www.v2ex.com/t/109001",
    "replies": 2,
    "created": 1765350000,
    "member": {"username": "zhangsan"}
  }
]
```

Create `tests/fixtures/v2ex/replies.json`:
```json
[
  {
    "id": 88001,
    "content": "同求，最好支持导出 CSV 和自动识别账单。",
    "created": 1765353600,
    "member": {"username": "lisi"}
  }
]
```

Create `tests/test_connectors_web_v2ex.py`:
```python
from pathlib import Path

import httpx

from app.config.settings import Settings
from connectors.base import Query
from connectors.v2ex import V2exConnector
from connectors.web import WebConnector
from connectors.web_providers import WebProviderClient, is_blocked_scrape_domain

FIXTURES = Path(__file__).parent / "fixtures"


def test_blocked_scrape_domains_match_subdomains_and_uppercase():
    assert is_blocked_scrape_domain("https://old.reddit.com/r/saas/comments/1") is True
    assert is_blocked_scrape_domain("https://m.facebook.com/groups/123") is True
    assert is_blocked_scrape_domain("https://www.xiaohongshu.com/explore/1") is True
    assert is_blocked_scrape_domain("https://LINKEDIN.COM/posts/abc") is True
    assert is_blocked_scrape_domain("https://voz.vn/t/123/") is False


async def test_web_provider_falls_back_on_quota_and_respects_blocklist_and_robots():
    tavily_json = (FIXTURES / "web/tavily.json").read_text()
    scraped_urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "api.tavily.com" in url:
            return httpx.Response(200, text=tavily_json, headers={"content-type": "application/json"})
        if url == "https://voz.vn/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if "api.firecrawl.dev/v1/scrape" in url:
            # Simulate Firecrawl out of credit -> should fall back to Jina Reader
            return httpx.Response(402, json={"error": "Payment required"})
        if url.startswith("https://r.jina.ai/"):
            scraped_urls.append(url)
            return httpx.Response(200, text="# Full VOZ Thread\nDetailed pain points here.")
        return httpx.Response(404)

    settings = Settings(
        _env_file=None,
        WEB_SEARCH_PROVIDERS="tavily,serper",
        TAVILY_API_KEY="tvly-test",
        FIRECRAWL_API_KEY="fc-test",
        WEB_MAX_PAGES_PER_WATCH=5,
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    conn = WebConnector(settings, providers=providers)

    res = await conn.collect(
        Query(watch_id="w1", text="app chi tiêu", lang="vi", market="vn"),
        budget=10,
    )
    await client.aclose()

    assert res.error is None
    # old.reddit.com must NOT be scraped -> kept as search_result; voz.vn IS scraped -> page
    assert len(scraped_urls) == 1
    assert "voz.vn" in scraped_urls[0]
    by_url = {it.url: it for it in res.items}
    assert by_url["https://voz.vn/t/app-chi-tieu.123/"].kind == "page"
    assert by_url["https://old.reddit.com/r/personalfinance/comments/abc/budget/"].kind == "search_result"


async def test_web_search_falls_back_from_exhausted_tavily_to_serper():
    serper_json = (FIXTURES / "web/serper.json").read_text()

    def handler(req: httpx.Request) -> httpx.Response:
        if "api.tavily.com" in str(req.url):
            return httpx.Response(429, json={"error": "quota exceeded"})
        if "google.serper.dev" in str(req.url):
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        return httpx.Response(404)

    settings = Settings(
        _env_file=None,
        WEB_SEARCH_PROVIDERS="tavily,serper",
        TAVILY_API_KEY="tvly-test",
        SERPER_API_KEY="serper-test",
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    sr = await providers.search("site:v2ex.com 记账")
    await client.aclose()

    assert sr.error is None
    assert sr.provider == "serper"
    assert len(sr.hits) == 1


async def test_v2ex_discovers_via_web_search_and_fetches_public_v1_topic_and_replies():
    serper_json = (FIXTURES / "web/serper.json").read_text()
    topic_json = (FIXTURES / "v2ex/topic.json").read_text()
    replies_json = (FIXTURES / "v2ex/replies.json").read_text()
    web_quota_charged: list[int] = []

    async def record_web_quota(units: int) -> None:
        web_quota_charged.append(units)

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "google.serper.dev" in url:
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        if "v2ex.com/api/topics/show.json" in url:
            return httpx.Response(200, text=topic_json, headers={"content-type": "application/json"})
        if "v2ex.com/api/replies/show.json" in url:
            return httpx.Response(200, text=replies_json, headers={"content-type": "application/json"})
        return httpx.Response(404)

    settings = Settings(_env_file=None, WEB_SEARCH_PROVIDERS="serper", SERPER_API_KEY="serper-test")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    conn = V2exConnector(
        settings,
        providers=providers,
        http_client=client,
        on_web_quota=record_web_quota,
    )

    res = await conn.collect(
        Query(watch_id="w1", text="记账", lang="zh", market="cn"),
        budget=50,
    )
    await client.aclose()

    assert res.error is None
    assert sum(web_quota_charged) == 1
    assert len(res.items) == 2
    post = next(i for i in res.items if i.kind == "post")
    reply = next(i for i in res.items if i.kind == "comment")
    assert post.platform_item_id == "topic:109001"
    assert reply.parent_id == "topic:109001"


async def test_v2ex_detects_200_cloudflare_block_page():
    serper_json = (FIXTURES / "web/serper.json").read_text()

    def handler(req: httpx.Request) -> httpx.Response:
        if "google.serper.dev" in str(req.url):
            return httpx.Response(200, text=serper_json, headers={"content-type": "application/json"})
        return httpx.Response(
            200,
            text="<html><title>Just a moment...</title>cf-browser-verification</html>",
            headers={"content-type": "text/html"},
        )

    settings = Settings(_env_file=None, WEB_SEARCH_PROVIDERS="serper", SERPER_API_KEY="serper-test")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    providers = WebProviderClient(settings, http_client=client)
    conn = V2exConnector(settings, providers=providers, http_client=client)
    res = await conn.collect(Query(watch_id="w1", text="记账", lang="zh", market="cn"), budget=50)
    await client.aclose()

    assert res.error is not None
    assert res.error.kind == "BLOCKED"
    assert res.error.retryable is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_connectors_web_v2ex.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'connectors.web_providers'`.

- [ ] **Step 3: Implement `connectors/web_providers.py`, `connectors/web.py`, and `connectors/v2ex.py`**

Create `connectors/web_providers.py`:
```python
"""Multi-provider web search (Tavily -> Firecrawl -> Serper -> SerpApi) and page reader (Firecrawl -> Jina)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.config.settings import Settings
from connectors.base import ConnectorError, detect_block_page

BLOCKED_SCRAPE_DOMAINS: frozenset[str] = frozenset(
    {"reddit.com", "facebook.com", "linkedin.com", "xiaohongshu.com"}
)
USER_AGENT = "research-agent-platform/0.1"


def is_blocked_scrape_domain(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    if not host:
        return True
    for dom in BLOCKED_SCRAPE_DOMAINS:
        if host == dom or host.endswith(f".{dom}"):
            return True
    return False


@dataclass
class SearchHit:
    url: str
    title: str
    snippet: str
    published_at: datetime | None = None


@dataclass
class SearchResponse:
    hits: list[SearchHit] = field(default_factory=list)
    provider: str | None = None
    quota_used: int = 0
    error: ConnectorError | None = None


@dataclass
class ScrapeResponse:
    markdown: str | None = None
    provider: str | None = None
    quota_used: int = 0
    error: ConnectorError | None = None


class WebProviderClient:
    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client
        self._robots_cache: dict[str, RobotFileParser | None] = {}

    def _provider_key(self, name: str) -> str | None:
        return {
            "tavily": self.settings.tavily_api_key,
            "firecrawl": self.settings.firecrawl_api_key,
            "serper": self.settings.serper_api_key,
            "serpapi": self.settings.serpapi_api_key,
        }.get(name)

    def has_any_search_key(self) -> bool:
        return any(
            bool(self._provider_key(p)) for p in self.settings.web_search_provider_list()
        )

    async def search(self, query: str, *, max_results: int = 10) -> SearchResponse:
        providers = self.settings.web_search_provider_list()
        last_error: ConnectorError | None = None
        total_quota = 0

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            for name in providers:
                key = self._provider_key(name)
                if not key:
                    continue
                res = await self._search_single(client, name, key, query, max_results)
                total_quota += res.quota_used
                if res.error is None:
                    res.quota_used = total_quota
                    return res
                last_error = res.error
                # Fall through to next provider on quota/rate-limit/auth errors.
                if res.error.kind in ("QUOTA_EXHAUSTED", "RATE_LIMITED", "AUTH", "TRANSIENT"):
                    continue
                return SearchResponse(quota_used=total_quota, error=res.error)
        finally:
            if close_after:
                await client.aclose()

        return SearchResponse(
            quota_used=total_quota,
            error=last_error
            or ConnectorError("AUTH", False, "No configured web search providers"),
        )

    async def _search_single(
        self,
        client: httpx.AsyncClient,
        name: str,
        key: str,
        query: str,
        max_results: int,
    ) -> SearchResponse:
        try:
            if name == "tavily":
                resp = await client.post(
                    "https://api.tavily.com/search",
                    json={"api_key": key, "query": query, "max_results": max_results},
                )
                unit_cost = 1
            elif name == "firecrawl":
                resp = await client.post(
                    "https://api.firecrawl.dev/v1/search",
                    headers={"Authorization": f"Bearer {key}"},
                    json={"query": query, "limit": max_results},
                )
                unit_cost = 2
            elif name == "serper":
                resp = await client.post(
                    "https://google.serper.dev/search",
                    headers={"X-API-KEY": key},
                    json={"q": query, "num": max_results},
                )
                unit_cost = 1
            elif name == "serpapi":
                resp = await client.get(
                    "https://serpapi.com/search.json",
                    params={"q": query, "api_key": key, "num": max_results},
                )
                unit_cost = 1
            else:
                return SearchResponse(
                    error=ConnectorError("BAD_QUERY", False, f"Unknown search provider: {name}")
                )
        except httpx.HTTPError as exc:
            return SearchResponse(
                quota_used=1,
                error=ConnectorError("TRANSIENT", True, f"{name} HTTP error: {exc}"),
            )

        if resp.status_code in (402, 429):
            kind = "QUOTA_EXHAUSTED" if (resp.status_code == 402 or "quota" in resp.text.lower() or "credit" in resp.text.lower()) else "RATE_LIMITED"
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError(kind, kind == "RATE_LIMITED", f"{name} HTTP {resp.status_code}"),
            )
        if resp.status_code in (401, 403):
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError("AUTH", False, f"{name} auth error ({resp.status_code})"),
            )
        if resp.status_code >= 500:
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError("TRANSIENT", True, f"{name} {resp.status_code}"),
            )
        if resp.status_code >= 400:
            return SearchResponse(
                quota_used=unit_cost,
                error=ConnectorError("BAD_QUERY", False, f"{name} {resp.status_code}"),
            )

        data = resp.json()
        hits: list[SearchHit] = []
        if name == "tavily":
            for r in data.get("results", []):
                if r.get("url"):
                    hits.append(SearchHit(url=r["url"], title=r.get("title") or "", snippet=r.get("content") or ""))
        elif name == "firecrawl":
            for r in data.get("data", []):
                if r.get("url"):
                    hits.append(SearchHit(url=r["url"], title=r.get("title") or "", snippet=r.get("description") or r.get("markdown") or ""))
        elif name == "serper":
            for r in data.get("organic", []):
                if r.get("link"):
                    hits.append(SearchHit(url=r["link"], title=r.get("title") or "", snippet=r.get("snippet") or ""))
        elif name == "serpapi":
            for r in data.get("organic_results", []):
                if r.get("link"):
                    hits.append(SearchHit(url=r["link"], title=r.get("title") or "", snippet=r.get("snippet") or ""))

        return SearchResponse(hits=hits[:max_results], provider=name, quota_used=unit_cost)

    async def is_allowed_by_robots(self, url: str) -> bool:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return False
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots_cache:
            client = self._http_client or httpx.AsyncClient(timeout=10.0)
            close_after = self._http_client is None
            rp: RobotFileParser | None = None
            try:
                r = await client.get(f"{origin}/robots.txt", headers={"User-Agent": USER_AGENT})
                if r.status_code == 200:
                    rp = RobotFileParser()
                    rp.parse(r.text.splitlines())
            except httpx.HTTPError:
                rp = None
            finally:
                if close_after:
                    await client.aclose()
            self._robots_cache[origin] = rp

        cached = self._robots_cache[origin]
        if cached is None:
            return True
        return cached.can_fetch(USER_AGENT, url)

    async def scrape_page(self, url: str) -> ScrapeResponse:
        if is_blocked_scrape_domain(url):
            return ScrapeResponse(
                error=ConnectorError("BLOCKED", False, f"Domain in scrape blocklist: {url}")
            )
        if not await self.is_allowed_by_robots(url):
            return ScrapeResponse(
                error=ConnectorError("BLOCKED", False, f"Disallowed by robots.txt: {url}")
            )

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        quota_used = 0
        try:
            if self.settings.firecrawl_api_key:
                quota_used += 1
                try:
                    resp = await client.post(
                        "https://api.firecrawl.dev/v1/scrape",
                        headers={"Authorization": f"Bearer {self.settings.firecrawl_api_key}"},
                        json={"url": url, "formats": ["markdown"]},
                    )
                    if resp.status_code == 200:
                        md = (resp.json().get("data") or {}).get("markdown") or ""
                        if detect_block_page(200, md):
                            return ScrapeResponse(
                                quota_used=quota_used,
                                error=ConnectorError("BLOCKED", False, "Block page in scraped content"),
                            )
                        return ScrapeResponse(markdown=md[:12000], provider="firecrawl", quota_used=quota_used)
                except httpx.HTTPError:
                    pass

            # Fallback: Jina Reader
            headers = {"User-Agent": USER_AGENT}
            if self.settings.jina_api_key:
                headers["Authorization"] = f"Bearer {self.settings.jina_api_key}"
            try:
                j_resp = await client.get(f"https://r.jina.ai/{url}", headers=headers)
            except httpx.HTTPError as exc:
                return ScrapeResponse(
                    quota_used=quota_used,
                    error=ConnectorError("TRANSIENT", True, f"Jina HTTP error: {exc}"),
                )
            if j_resp.status_code == 200:
                if detect_block_page(200, j_resp.text):
                    return ScrapeResponse(
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, "Block page from Jina Reader"),
                    )
                return ScrapeResponse(markdown=j_resp.text[:12000], provider="jina", quota_used=quota_used)
            if j_resp.status_code == 429:
                return ScrapeResponse(
                    quota_used=quota_used,
                    error=ConnectorError("RATE_LIMITED", True, "Jina Reader 429"),
                )
            return ScrapeResponse(
                quota_used=quota_used,
                error=ConnectorError("BLOCKED", False, f"Jina Reader HTTP {j_resp.status_code}"),
            )
        finally:
            if close_after:
                await client.aclose()
```

Create `connectors/web.py`:
```python
"""Web search + selective page reading connector."""

from __future__ import annotations

import hashlib

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
)
from connectors.web_providers import WebProviderClient, is_blocked_scrape_domain


class WebConnector(Connector):
    name = "web"
    markets = frozenset({"vn", "us", "cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="credit", limit=1000, period="month", requires_key=True)
    min_delay_seconds = 0.5

    def __init__(
        self,
        settings: Settings,
        *,
        providers: WebProviderClient | None = None,
    ) -> None:
        self.settings = settings
        self._providers = providers or WebProviderClient(settings)
        self._pages_scraped_by_watch: dict[str, int] = {}

    def is_configured(self, settings: Settings) -> bool:
        return self._providers.has_any_search_key()

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        if budget <= 0:
            return ConnectorResult(
                error=ConnectorError("QUOTA_EXHAUSTED", False, "No web quota budget remaining")
            )

        sr = await self._providers.search(query.text, max_results=min(query.limit, 10))
        quota_used = sr.quota_used
        if sr.error is not None:
            return ConnectorResult(quota_used=quota_used, error=sr.error)

        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        pages_used = self._pages_scraped_by_watch.get(query.watch_id, 0)
        max_pages = self.settings.web_max_pages_per_watch

        for hit in sr.hits:
            pid = hashlib.sha256(hit.url.encode("utf-8")).hexdigest()[:24]
            if pid in seen:
                continue

            kind = "search_result"
            text = hit.snippet
            meta = {"search_provider": sr.provider}

            if (
                not is_blocked_scrape_domain(hit.url)
                and pages_used < max_pages
                and quota_used + 1 <= budget
            ):
                scraped = await self._providers.scrape_page(hit.url)
                quota_used += scraped.quota_used
                if scraped.error is None and scraped.markdown:
                    kind = "page"
                    text = scraped.markdown[:8000]
                    meta["scrape_provider"] = scraped.provider
                    pages_used += 1

            items.append(
                ItemDraft(
                    platform="web",
                    platform_item_id=pid,
                    kind=kind,  # type: ignore[arg-type]
                    url=hit.url,
                    title=hit.title,
                    text=text[:8000],
                    lang=query.lang,
                    published_at=hit.published_at,
                    meta=meta,
                )
            )
            if len(items) >= query.limit:
                break

        self._pages_scraped_by_watch[query.watch_id] = pages_used
        return ConnectorResult(items=items, quota_used=quota_used)
```

Create `connectors/v2ex.py`:
```python
"""V2EX connector: topic discovery via web_providers (site:v2ex.com) + public v1 JSON API."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Awaitable, Callable

import httpx

from app.config.settings import Settings
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
    detect_block_page,
)
from connectors.web_providers import WebProviderClient

V2EX_TOPIC_API = "https://www.v2ex.com/api/topics/show.json"
V2EX_REPLIES_API = "https://www.v2ex.com/api/replies/show.json"
_TOPIC_ID_RE = re.compile(r"v2ex\.com/t/(\d+)")


class V2exConnector(Connector):
    name = "v2ex"
    markets = frozenset({"cn"})
    tos_risk = "low"
    quota = QuotaSpec(unit="request", limit=None, period=None, requires_key=False)
    min_delay_seconds = 1.0

    def __init__(
        self,
        settings: Settings,
        *,
        providers: WebProviderClient | None = None,
        http_client: httpx.AsyncClient | None = None,
        on_web_quota: Callable[[int], Awaitable[None]] | None = None,
    ) -> None:
        self.settings = settings
        self._providers = providers or WebProviderClient(settings, http_client=http_client)
        self._http_client = http_client
        self._on_web_quota = on_web_quota

    def is_configured(self, settings: Settings) -> bool:
        return self._providers.has_any_search_key()

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        sr = await self._providers.search(f"site:v2ex.com/t {query.text}", max_results=5)
        if self._on_web_quota and sr.quota_used:
            await self._on_web_quota(sr.quota_used)
        if sr.error is not None:
            return ConnectorResult(quota_used=0, error=sr.error)

        topic_ids: list[str] = []
        for hit in sr.hits:
            m = _TOPIC_ID_RE.search(hit.url)
            if m and m.group(1) not in topic_ids:
                topic_ids.append(m.group(1))

        seen = set(query.last_seen_ids)
        items: list[ItemDraft] = []
        newest = query.since
        quota_used = 0

        client = self._http_client or httpx.AsyncClient(timeout=30.0)
        close_after = self._http_client is None
        try:
            for tid in topic_ids:
                if len(items) >= query.limit:
                    break
                quota_used += 1
                try:
                    t_resp = await client.get(V2EX_TOPIC_API, params={"id": tid})
                except httpx.HTTPError as exc:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"V2EX topic error: {exc}"),
                    )
                if t_resp.status_code == 429:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("RATE_LIMITED", True, "V2EX 429"),
                    )
                if detect_block_page(t_resp.status_code, t_resp.text, t_resp.headers.get("content-type", "")):
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, f"V2EX blocked ({t_resp.status_code})"),
                    )
                if t_resp.status_code >= 500:
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("TRANSIENT", True, f"V2EX {t_resp.status_code}"),
                    )
                if t_resp.status_code != 200:
                    continue

                topics = t_resp.json()
                if not isinstance(topics, list) or not topics:
                    continue
                t = topics[0]
                topic_pid = f"topic:{tid}"
                t_pub = (
                    datetime.fromtimestamp(int(t["created"]), tz=timezone.utc)
                    if t.get("created") is not None
                    else None
                )
                if t_pub and (newest is None or t_pub > newest):
                    newest = t_pub
                if topic_pid not in seen:
                    items.append(
                        ItemDraft(
                            platform="v2ex",
                            platform_item_id=topic_pid,
                            kind="post",
                            url=str(t.get("url") or f"https://www.v2ex.com/t/{tid}"),
                            title=str(t.get("title") or ""),
                            text=str(t.get("content") or t.get("title") or "")[:8000],
                            lang="zh",
                            author_raw=(t.get("member") or {}).get("username"),
                            published_at=t_pub,
                            engagement={"replies": int(t.get("replies") or 0)},
                        )
                    )

                quota_used += 1
                try:
                    r_resp = await client.get(V2EX_REPLIES_API, params={"topic_id": tid})
                except httpx.HTTPError:
                    continue
                if detect_block_page(r_resp.status_code, r_resp.text, r_resp.headers.get("content-type", "")):
                    return ConnectorResult(
                        items=items,
                        newest_seen=newest,
                        quota_used=quota_used,
                        error=ConnectorError("BLOCKED", False, "V2EX replies blocked"),
                    )
                if r_resp.status_code != 200:
                    continue
                for rep in r_resp.json():
                    if not isinstance(rep, dict):
                        continue
                    rid = f"reply:{rep.get('id')}"
                    if rid in seen:
                        continue
                    r_pub = (
                        datetime.fromtimestamp(int(rep["created"]), tz=timezone.utc)
                        if rep.get("created") is not None
                        else None
                    )
                    if r_pub and (newest is None or r_pub > newest):
                        newest = r_pub
                    items.append(
                        ItemDraft(
                            platform="v2ex",
                            platform_item_id=rid,
                            kind="comment",
                            parent_id=topic_pid,
                            url=f"https://www.v2ex.com/t/{tid}#r_{rep.get('id')}",
                            title="",
                            text=str(rep.get("content") or "")[:8000],
                            lang="zh",
                            author_raw=(rep.get("member") or {}).get("username"),
                            published_at=r_pub,
                        )
                    )
                    if len(items) >= query.limit:
                        break
        finally:
            if close_after:
                await client.aclose()

        return ConnectorResult(items=items, newest_seen=newest, quota_used=quota_used)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_connectors_web_v2ex.py -v`
Expected: 5 PASSED.

- [ ] **Step 5: Commit**

```bash
git add connectors/web_providers.py connectors/web.py connectors/v2ex.py tests/fixtures/web/ tests/fixtures/v2ex/ tests/test_connectors_web_v2ex.py
git commit -m "feat: add web search/scrape providers, web connector, and v2ex connector"
```

---

### Task 10: Collection Orchestrator (`collection/collect.py`) and Full Registry Wiring

**Files:**
- Create: `collection/collect.py`
- Modify: `connectors/registry.py:48-55`
- Test: `tests/test_collect_orchestrator.py`

**Interfaces:**
- Consumes: `app.config.settings.Settings`, `persistence.corpus_repository.CorpusRepository`, `persistence.models.corpus.*`, `connectors.registry.ConnectorRegistry`, `connectors.registry.build_default_registry`, `collection.planner.plan_queries_for_watch`, `collection.quota.QuotaLedger`, `collection.normalize.normalize_draft`, `collection.normalize.require_salt`.
- Produces:
  - `async def run_collect(settings: Settings, db: AsyncIOMotorDatabase, *, watch_slug: str | None = None, registry: ConnectorRegistry | None = None, sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep, now_fn: Callable[[], datetime] = utcnow) -> JobRunDoc`
  - Updated `build_default_registry(settings: Settings, *, quota_ledger: QuotaLedger | None = None) -> ConnectorRegistry` registering all 8 Wave-1 connectors (`app_store`, `google_play`, `youtube`, `web`, `v2ex`, `hackernews`, `github`, `rss`).

- [ ] **Step 1: Write the failing orchestrator tests (pins Review Focus #2, #4, #5)**

Create `tests/test_collect_orchestrator.py`:
```python
from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

import pytest
from motor.motor_asyncio import AsyncIOMotorClient

from app.config.settings import Settings
from collection.collect import run_collect
from connectors.base import (
    Connector,
    ConnectorError,
    ConnectorResult,
    ItemDraft,
    Query,
    QuotaSpec,
)
from connectors.registry import ConnectorRegistry
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import WatchDoc, WatchKeywords
from persistence.mongo import ensure_corpus_indexes


class _ScriptedConnector(Connector):
    def __init__(self, name: str, script: list[ConnectorResult], period="day", limit=1000):
        self.name = name
        self.markets = frozenset({"vn", "us", "cn"})
        self.tos_risk = "low"
        self.quota = QuotaSpec(unit="unit", limit=limit, period=period, requires_key=False)
        self.min_delay_seconds = 0.0
        self._script = list(script)
        self.calls: list[Query] = []

    async def collect(self, query: Query, budget: int) -> ConnectorResult:
        self.calls.append(query)
        if not self._script:
            return ConnectorResult()
        return self._script.pop(0)


@pytest.fixture
async def mongo_db():
    settings = Settings(_env_file=None)
    client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=2000)
    try:
        await client.admin.command("ping")
    except Exception as exc:
        client.close()
        pytest.skip(f"MongoDB not reachable: {exc}")
    db_name = f"test_collect_{uuid.uuid4().hex[:12]}"
    db = client[db_name]
    await ensure_corpus_indexes(db)
    yield db
    await client.drop_database(db_name)
    client.close()


async def _noop_sleep(_: float) -> None:
    return None


async def test_collect_fails_fast_when_salt_missing(mongo_db):
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT=None)
    job = await run_collect(settings, mongo_db, sleep_fn=_noop_sleep)
    assert job.status == "failed"
    assert job.error and "AUTHOR_HASH_SALT" in job.error


async def test_collect_isolates_connector_errors_retries_transient_and_records_quota(mongo_db):
    repo = CorpusRepository(mongo_db)
    await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["invoicing"]),
            sources=["good_conn", "flaky_conn", "auth_conn", "badq_conn"],
        )
    )
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    reg = ConnectorRegistry(settings)

    good = _ScriptedConnector(
        "good_conn",
        [
            ConnectorResult(
                items=[
                    ItemDraft(
                        platform="good_conn",
                        platform_item_id="i1",
                        kind="post",
                        url="https://example.com/1",
                        title="Pain",
                        text="Invoicing takes too long",
                        author_raw="alice",
                    )
                ],
                quota_used=3,
            )
        ],
    )
    # Fails twice transiently, succeeds on 3rd try (2 retries)
    flaky = _ScriptedConnector(
        "flaky_conn",
        [
            ConnectorResult(quota_used=1, error=ConnectorError("TRANSIENT", True, "timeout 1")),
            ConnectorResult(quota_used=1, error=ConnectorError("RATE_LIMITED", True, "429")),
            ConnectorResult(quota_used=1, items=[]),
        ],
    )
    auth_bad = _ScriptedConnector(
        "auth_conn",
        [ConnectorResult(quota_used=2, error=ConnectorError("AUTH", False, "bad key"))],
    )
    badq = _ScriptedConnector(
        "badq_conn",
        [ConnectorResult(quota_used=1, error=ConnectorError("BAD_QUERY", False, "syntax"))],
    )
    for c in (good, flaky, auth_bad, badq):
        reg.register(c)

    sleeps: list[float] = []

    async def capture_sleep(sec: float) -> None:
        sleeps.append(sec)

    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    job = await run_collect(
        settings, mongo_db, registry=reg, sleep_fn=capture_sleep, now_fn=lambda: now
    )

    # One connector failed -> partial (never failed)
    assert job.status == "partial"
    assert job.stats["good_conn"].new == 1
    assert len(flaky.calls) == 3
    assert sleeps == [2.0, 8.0]
    # Quota recorded even on AUTH error
    q_auth = await repo.get_quota_usage("auth_conn", "2026-12-10")
    assert q_auth is not None and q_auth.units_used == 2
    # BAD_QUERY must NOT increment consecutive_failures
    cur_badq = await mongo_db.cursors.find_one({"connector": "badq_conn"})
    assert cur_badq is None or cur_badq.get("consecutive_failures", 0) == 0


async def test_collect_does_not_advance_cursor_when_bulk_upsert_fails(mongo_db, monkeypatch):
    repo = CorpusRepository(mongo_db)
    await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["invoicing"]),
            sources=["good_conn"],
        )
    )
    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    reg = ConnectorRegistry(settings)
    reg.register(
        _ScriptedConnector(
            "good_conn",
            [
                ConnectorResult(
                    items=[
                        ItemDraft(
                            platform="good_conn",
                            platform_item_id="i1",
                            kind="post",
                            url="https://example.com/1",
                            text="hello",
                        )
                    ],
                    quota_used=1,
                )
            ],
        )
    )

    async def boom(self, items: Any):
        raise RuntimeError("mongo write error")

    monkeypatch.setattr(CorpusRepository, "bulk_upsert_items", boom)
    job = await run_collect(settings, mongo_db, registry=reg, sleep_fn=_noop_sleep)
    assert job.status == "partial"
    assert await mongo_db.cursors.count_documents({"connector": "good_conn"}) == 0


async def test_collect_skips_paused_cursor_queries(mongo_db):
    repo = CorpusRepository(mongo_db)
    watch = await repo.create_watch(
        WatchDoc(
            slug="w1",
            name="Watch 1",
            markets=["us"],
            keywords=WatchKeywords(en=["invoicing"]),
            sources=["c1"],
        )
    )
    now = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)
    from collection.planner import make_query_key

    qk = make_query_key("c1", "us", "en", "invoicing")
    await mongo_db.cursors.insert_one(
        {
            "watch_id": watch.id,
            "connector": "c1",
            "query_key": qk,
            "consecutive_failures": 5,
            "paused_until": now + timedelta(days=3),
            "last_seen_ids": [],
        }
    )

    settings = Settings(_env_file=None, AUTHOR_HASH_SALT="salt-abc")
    reg = ConnectorRegistry(settings)
    conn = _ScriptedConnector("c1", [ConnectorResult(quota_used=1)])
    reg.register(conn)

    job = await run_collect(
        settings, mongo_db, registry=reg, sleep_fn=_noop_sleep, now_fn=lambda: now
    )
    assert job.status == "done"
    assert len(conn.calls) == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_collect_orchestrator.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'collection.collect'`.

- [ ] **Step 3: Implement `collection/collect.py` and wire all 8 connectors in `connectors/registry.py`**

Create `collection/collect.py`:
```python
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
    stats = ConnectorRunStats()
    remaining_budget = budget
    remaining_items = max_items

    for idx, pq in enumerate(planned_queries):
        if remaining_budget <= 0 or remaining_items <= 0:
            break

        now = _as_utc(now_fn())
        assert now is not None
        cursor = await repo.get_cursor(pq.query.watch_id, connector.name, pq.query_key)
        if cursor and cursor.paused_until:
            paused_until = _as_utc(cursor.paused_until)
            if paused_until and paused_until > now:
                continue

        if idx > 0 and connector.min_delay_seconds > 0:
            await sleep_fn(connector.min_delay_seconds)

        query = pq.query
        query.since = _as_utc(cursor.since) if cursor else None
        query.page_token = cursor.page_token if cursor else None
        query.last_seen_ids = list(cursor.last_seen_ids) if cursor else []
        query.limit = min(query.limit, remaining_items)

        res: ConnectorResult | None = None
        for attempt in range(len(RETRY_BACKOFF_SECONDS) + 1):
            res = await connector.collect(query, remaining_budget)
            if res.quota_used > 0:
                await ledger.record(
                    connector.name,
                    connector.quota,
                    units=res.quota_used,
                    calls=1,
                    now=now_fn(),
                )
                stats.quota_used += res.quota_used
                remaining_budget = max(0, remaining_budget - res.quota_used)

            if res.error is None:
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
        remaining_items = max(0, remaining_items - len(normalized))

        try:
            new_cnt, upd_cnt = await repo.bulk_upsert_items(normalized)
        except Exception as exc:
            logger.exception("bulk_upsert_items failed for %s", connector.name)
            stats.errors.append(f"PERSIST_ERROR: {exc}")
            # Spec §5/§6: do NOT advance cursor if persistence failed.
            continue

        stats.new += new_cnt
        stats.updated += upd_cnt

        new_seen = [it.platform_item_id for it in normalized] + query.last_seen_ids
        await repo.save_cursor_success(
            query.watch_id,
            connector.name,
            pq.query_key,
            since=res.newest_seen or query.since,
            page_token=res.next_page_token,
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
        if watch_slug:
            w = await repo.get_watch_by_slug(watch_slug)
            watches = [w] if w else []
        else:
            watches = await repo.list_watches(active_only=True)
    except ConfigurationError as exc:
        await repo.finish_job_run(
            job_id, status="failed", stats={}, error=str(exc), finished_at=now_fn()
        )
        job_doc.status = "failed"
        job_doc.error = str(exc)
        return job_doc
    except Exception as exc:
        logger.exception("Collect setup failed")
        await repo.finish_job_run(
            job_id, status="failed", stats={}, error=str(exc), finished_at=now_fn()
        )
        job_doc.status = "failed"
        job_doc.error = str(exc)
        return job_doc

    ledger = QuotaLedger(repo, settings)
    reg = registry or build_default_registry(settings, quota_ledger=ledger)
    active_count = max(1, len(watches))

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
                logger.exception("Connector %s raised unexpectedly", conn_name)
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
```

Update `build_default_registry` in `connectors/registry.py`:
```python
def build_default_registry(
    settings: Settings,
    *,
    quota_ledger: object | None = None,
) -> ConnectorRegistry:
    """Build registry populated with all Wave-1 connectors that pass key & risk checks."""
    from connectors.app_store import AppStoreConnector
    from connectors.github import GitHubIssuesConnector
    from connectors.google_play import GooglePlayConnector
    from connectors.hackernews import HackerNewsConnector
    from connectors.rss import RssConnector
    from connectors.v2ex import V2exConnector
    from connectors.web import WebConnector
    from connectors.web_providers import WebProviderClient
    from connectors.youtube import YouTubeConnector

    reg = ConnectorRegistry(settings)
    providers = WebProviderClient(settings)
    web_conn = WebConnector(settings, providers=providers)

    async def _charge_web_quota(units: int) -> None:
        if quota_ledger is not None:
            await quota_ledger.record("web", web_conn.quota, units=units, calls=1)  # type: ignore[attr-defined]

    for conn in (
        AppStoreConnector(settings),
        GooglePlayConnector(settings),
        YouTubeConnector(settings),
        web_conn,
        V2exConnector(settings, providers=providers, on_web_quota=_charge_web_quota),
        HackerNewsConnector(settings),
        GitHubIssuesConnector(settings),
        RssConnector(settings),
    ):
        reg.register(conn)
    return reg
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_collect_orchestrator.py -v`
Expected: 4 PASSED.

- [ ] **Step 5: Commit**

```bash
git add collection/collect.py connectors/registry.py tests/test_collect_orchestrator.py
git commit -m "feat: add collection orchestrator and register all Wave-1 connectors"
```

---

### Task 11: Watch Service & FastAPI Endpoints (`/api/watches`, `/api/jobs`, `/api/quota`)

**Files:**
- Create: `collection/watch_service.py`
- Create: `app/api/watches.py`
- Create: `app/api/jobs.py`
- Modify: `app/main.py:10-35`
- Test: `tests/test_watches_jobs_api.py`

**Interfaces:**
- Consumes: `app.config.settings.Settings`, `persistence.corpus_repository.CorpusRepository`, `persistence.models.corpus.*`, `pipelines.llm_utils.chat_json`, `pipelines.llm_utils.LLMRateLimited`, `connectors.registry.build_default_registry`, `collection.collect.run_collect`, `collection.quota.period_key`.
- Produces:
  - In `collection/watch_service.py`:
    - `async def expand_watch_keywords(name: str, description: str, markets: list[Market], base_keywords: WatchKeywords, settings: Settings, *, llm_fn=chat_json) -> tuple[WatchKeywords, bool]`
  - In `app/api/watches.py`:
    - `router` (`prefix="/api/watches"`): `POST ""` (201), `GET ""`, `GET "/{slug}"`, `PATCH "/{slug}"`.
    - `get_corpus_repo` dependency.
  - In `app/api/jobs.py`:
    - `router` (`prefix="/api"`): `POST "/jobs/collect"` (optional query `?watch=<slug>`, 202), `GET "/jobs"`, `GET "/quota"`.

- [ ] **Step 1: Write the failing API & watch expansion tests (pins Review Focus #5)**

Create `tests/test_watches_jobs_api.py`:
```python
from fastapi.testclient import TestClient

from app.api.jobs import get_jobs_repo, get_jobs_db
from app.api.watches import get_corpus_repo, get_watch_settings
from app.config.settings import Settings
from app.main import app
from collection.watch_service import expand_watch_keywords
from persistence.corpus_repository import DuplicateWatchError
from persistence.models.corpus import JobRunDoc, QuotaUsageDoc, WatchDoc, WatchKeywords
from pipelines.llm_utils import LLMRateLimited


class _FakeCorpusRepo:
    def __init__(self) -> None:
        self.watches: dict[str, WatchDoc] = {}
        self.jobs: list[JobRunDoc] = [JobRunDoc(id="j1", job="collect", status="done")]
        self.quotas: list[QuotaUsageDoc] = [
            QuotaUsageDoc(id="q1", connector="youtube", period="2026-12-10", units_used=201, calls=3)
        ]

    async def create_watch(self, doc: WatchDoc) -> WatchDoc:
        if doc.slug in self.watches:
            raise DuplicateWatchError(doc.slug)
        doc.id = f"id-{doc.slug}"
        self.watches[doc.slug] = doc
        return doc

    async def get_watch_by_slug(self, slug: str) -> WatchDoc | None:
        return self.watches.get(slug)

    async def list_watches(self, *, active_only: bool = False) -> list[WatchDoc]:
        return [w for w in self.watches.values() if not active_only or w.active]

    async def update_watch(self, slug: str, updates: dict) -> WatchDoc | None:
        w = self.watches.get(slug)
        if not w:
            return None
        updated = w.model_copy(update=updates)
        self.watches[slug] = updated
        return updated

    async def list_job_runs(self, limit: int = 20) -> list[JobRunDoc]:
        return self.jobs[:limit]

    async def list_quota_usage(self, periods: list[str]) -> list[QuotaUsageDoc]:
        return self.quotas


async def test_expand_watch_keywords_falls_back_on_gateway_429():
    async def raising_llm(*args, **kwargs):
        raise LLMRateLimited("gateway closed")

    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test")
    base = WatchKeywords(vi=["quản lý chi tiêu"], en=["expense tracker"])
    kw, expanded = await expand_watch_keywords(
        "Expense", "Track spending", ["vn", "us"], base, settings, llm_fn=raising_llm
    )
    assert expanded is False
    assert kw.vi == ["quản lý chi tiêu"]
    assert kw.en == ["expense tracker"]


def test_watches_and_jobs_endpoints(monkeypatch):
    import app.api.jobs as jobs_api

    triggered: list[str | None] = []

    async def _fake_run_collect(settings, db, *, watch_slug=None):
        triggered.append(watch_slug)

    monkeypatch.setattr(jobs_api, "run_collect", _fake_run_collect)

    repo = _FakeCorpusRepo()
    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY=None)

    app.dependency_overrides[get_corpus_repo] = lambda: repo
    app.dependency_overrides[get_jobs_repo] = lambda: repo
    app.dependency_overrides[get_jobs_db] = lambda: None
    app.dependency_overrides[get_watch_settings] = lambda: settings
    try:
        client = TestClient(app)

        r = client.post(
            "/api/watches",
            json={
                "slug": "budget-apps",
                "name": "Budget Apps",
                "description": "Personal finance pain points",
                "markets": ["vn", "us"],
                "keywords": {"vi": ["quản lý chi tiêu"], "en": ["budget app"]},
            },
        )
        assert r.status_code == 201
        body = r.json()
        assert body["slug"] == "budget-apps"
        assert body["keywords_expanded"] is False
        assert "app_store" in body["sources"]
        assert "github" not in body["sources"]

        # Duplicate slug -> 409
        dup = client.post(
            "/api/watches",
            json={"slug": "budget-apps", "name": "Dup", "markets": ["us"]},
        )
        assert dup.status_code == 409

        # GET list & detail
        assert len(client.get("/api/watches").json()) == 1
        assert client.get("/api/watches/budget-apps").status_code == 200
        assert client.get("/api/watches/missing").status_code == 404

        # PATCH
        p = client.patch("/api/watches/budget-apps", json={"active": False})
        assert p.status_code == 200
        assert p.json()["active"] is False

        # Trigger collect, list jobs, inspect quota
        trig = client.post("/api/jobs/collect?watch=budget-apps")
        assert trig.status_code == 202
        assert triggered == ["budget-apps"]
        assert len(client.get("/api/jobs").json()) == 1
        q_resp = client.get("/api/quota")
        assert q_resp.status_code == 200
        assert q_resp.json()[0]["connector"] == "youtube"
    finally:
        app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_watches_jobs_api.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.api.jobs'`.

- [ ] **Step 3: Implement `collection/watch_service.py`, `app/api/watches.py`, `app/api/jobs.py`, and mount routers in `app/main.py`**

Create `collection/watch_service.py`:
```python
"""Watch creation helpers, including one-time LLM keyword expansion with 429 fallback."""

from __future__ import annotations

import logging
from typing import Any, Callable

from app.config.settings import Settings
from persistence.models.corpus import Market, WatchKeywords
from pipelines.llm_utils import LLMRateLimited, chat_json

logger = logging.getLogger(__name__)


def _merge_list(base: list[str], extra: Any) -> list[str]:
    merged = [x.strip() for x in base if isinstance(x, str) and x.strip()]
    if isinstance(extra, list):
        for item in extra:
            if isinstance(item, str) and item.strip() and item.strip() not in merged:
                merged.append(item.strip())
    return merged[:15]


async def expand_watch_keywords(
    name: str,
    description: str,
    markets: list[Market],
    base_keywords: WatchKeywords,
    settings: Settings,
    *,
    llm_fn: Callable[..., Any] = chat_json,
) -> tuple[WatchKeywords, bool]:
    """Expand keywords once via AI gateway. On 429/offline, keep originals and return expanded=False."""
    if not settings.llm_enabled:
        return base_keywords, False

    messages = [
        {
            "role": "system",
            "content": (
                "You expand search keywords for social listening pain-point discovery. "
                'Return ONLY JSON: {"vi": [...], "en": [...], "zh": [...]} with 3-8 short '
                "search phrases per requested language (vn->vi, us->en, cn->zh)."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Watch: {name}\nDescription: {description}\nMarkets: {markets}\n"
                f"Seed keywords: {base_keywords.model_dump()}"
            ),
        },
    ]
    try:
        data = await llm_fn(settings, messages, None, max_tokens=512)
    except LLMRateLimited as exc:
        logger.warning("Gateway 429 during watch keyword expansion: %s", exc)
        return base_keywords, False
    except Exception as exc:
        logger.warning("Watch keyword expansion failed: %s", exc)
        return base_keywords, False

    expanded = WatchKeywords(
        vi=_merge_list(base_keywords.vi, data.get("vi")),
        en=_merge_list(base_keywords.en, data.get("en")),
        zh=_merge_list(base_keywords.zh, data.get("zh")),
    )
    return expanded, True
```

Create `app/api/watches.py`:
```python
"""REST API for managing continuous collection watches."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.config.settings import Settings, get_settings
from collection.watch_service import expand_watch_keywords
from connectors.registry import build_default_registry
from persistence.corpus_repository import CorpusRepository, DuplicateWatchError
from persistence.models.corpus import Market, SeedApp, WatchDoc, WatchKeywords
from persistence.mongo import get_db

router = APIRouter(prefix="/api/watches", tags=["watches"])


class WatchCreate(BaseModel):
    slug: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    markets: list[Market] = Field(default_factory=lambda: ["vn", "us"], min_length=1)
    keywords: WatchKeywords = Field(default_factory=WatchKeywords)
    seed_apps: list[SeedApp] = Field(default_factory=list)
    sources: list[str] | None = None
    rss_feeds: list[str] = Field(default_factory=list)
    active: bool = True


class WatchPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    markets: list[Market] | None = None
    keywords: WatchKeywords | None = None
    seed_apps: list[SeedApp] | None = None
    sources: list[str] | None = None
    rss_feeds: list[str] | None = None
    active: bool | None = None


def get_watch_settings() -> Settings:
    return get_settings()


def get_corpus_repo(
    settings: Annotated[Settings, Depends(get_watch_settings)],
) -> CorpusRepository:
    return CorpusRepository(get_db(settings))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_watch(
    body: WatchCreate,
    settings: Annotated[Settings, Depends(get_watch_settings)],
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    keywords, expanded = await expand_watch_keywords(
        body.name, body.description, body.markets, body.keywords, settings
    )
    sources = (
        body.sources
        if body.sources is not None
        else build_default_registry(settings).default_sources_for_markets(body.markets)
    )
    doc = WatchDoc(
        slug=body.slug,
        name=body.name,
        description=body.description,
        markets=body.markets,
        keywords=keywords,
        keywords_expanded=expanded,
        seed_apps=body.seed_apps,
        sources=sources,
        rss_feeds=body.rss_feeds,
        active=body.active,
    )
    try:
        created = await repo.create_watch(doc)
    except DuplicateWatchError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return created.model_dump(by_alias=True, mode="json")


@router.get("")
async def list_watches(
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
    active_only: bool = False,
) -> list[dict]:
    watches = await repo.list_watches(active_only=active_only)
    return [w.model_dump(by_alias=True, mode="json") for w in watches]


@router.get("/{slug}")
async def get_watch(
    slug: str,
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    watch = await repo.get_watch_by_slug(slug)
    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found")
    return watch.model_dump(by_alias=True, mode="json")


@router.patch("/{slug}")
async def patch_watch(
    slug: str,
    body: WatchPatch,
    repo: Annotated[CorpusRepository, Depends(get_corpus_repo)],
) -> dict:
    updates = body.model_dump(exclude_none=True)
    if "keywords" in updates:
        updates["keywords_expanded"] = True
    updated = await repo.update_watch(slug, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Watch not found")
    return updated.model_dump(by_alias=True, mode="json")
```

Create `app/api/jobs.py`:
```python
"""REST API for triggering collection jobs, inspecting job_runs, and viewing current quota."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config.settings import Settings, get_settings
from collection.collect import run_collect
from collection.quota import period_key
from persistence.corpus_repository import CorpusRepository
from persistence.models.documents import utcnow
from persistence.mongo import get_db

router = APIRouter(prefix="/api", tags=["jobs"])


def get_jobs_settings() -> Settings:
    return get_settings()


def get_jobs_db(
    settings: Annotated[Settings, Depends(get_jobs_settings)],
) -> AsyncIOMotorDatabase:
    return get_db(settings)


def get_jobs_repo(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_jobs_db)],
) -> CorpusRepository:
    return CorpusRepository(db)


@router.post("/jobs/collect", status_code=status.HTTP_202_ACCEPTED)
async def trigger_collect(
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_jobs_settings)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_jobs_db)],
    watch: str | None = Query(default=None),
) -> dict:
    background_tasks.add_task(run_collect, settings, db, watch_slug=watch)
    return {"status": "scheduled", "job": "collect", "watch": watch}


@router.get("/jobs")
async def list_jobs(
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict]:
    runs = await repo.list_job_runs(limit=limit)
    return [r.model_dump(by_alias=True, mode="json") for r in runs]


@router.get("/quota")
async def get_quota(
    repo: Annotated[CorpusRepository, Depends(get_jobs_repo)],
) -> list[dict]:
    now = utcnow()
    periods = [p for p in (period_key("day", now), period_key("month", now)) if p]
    docs = await repo.list_quota_usage(periods)
    return [d.model_dump(by_alias=True, mode="json") for d in docs]
```

Modify `app/main.py` to include the new routers while keeping `router` (`app/api/routes.py`) unchanged:
```python
from app.api.jobs import router as jobs_router
from app.api.routes import router
from app.api.watches import router as watches_router
...
app = FastAPI(title="Research Agent Platform", lifespan=lifespan)
app.include_router(router)
app.include_router(watches_router)
app.include_router(jobs_router)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest tests/test_watches_jobs_api.py -v`
Expected: 2 PASSED.

- [ ] **Step 5: Commit**

```bash
git add collection/watch_service.py app/api/watches.py app/api/jobs.py app/main.py tests/test_watches_jobs_api.py
git commit -m "feat: add watches, jobs, and quota FastAPI endpoints with 429 keyword fallback"
```

---

### Task 12: Jobs CLI, APScheduler Service, Docker Compose, and Live Smoke Tests

**Files:**
- Create: `jobs/__init__.py`
- Create: `jobs/__main__.py`
- Create: `jobs/scheduler.py`
- Create: `Dockerfile`
- Modify: `docker-compose.yml:1-10`
- Test: `tests/test_jobs_cli.py`
- Test: `tests/test_connectors_live.py`

**Interfaces:**
- Consumes: `app.config.settings.Settings`, `app.config.settings.get_settings`, `persistence.mongo.get_db`, `persistence.mongo.ensure_indexes`, `persistence.mongo.close_client`, `persistence.corpus_repository.CorpusRepository`, `collection.collect.run_collect`, `connectors.registry.build_default_registry`.
- Produces:
  - CLI: `python -m jobs collect [--watch <slug>]` and `python -m jobs analyze`
  - Scheduler daemon: `python -m jobs.scheduler` (`build_scheduler(settings: Settings) -> AsyncIOScheduler`)
  - Docker Compose `scheduler` service.
  - `@pytest.mark.live` smoke test suite (skipped by default via `pyproject.toml`).

- [ ] **Step 1: Write the failing CLI & scheduler tests**

Create `tests/test_jobs_cli.py`:
```python
from app.config.settings import Settings
from jobs.__main__ import build_parser
from jobs.scheduler import build_scheduler


def test_cli_parser_accepts_collect_and_analyze():
    parser = build_parser()
    args_all = parser.parse_args(["collect"])
    assert args_all.command == "collect"
    assert args_all.watch is None

    args_one = parser.parse_args(["collect", "--watch", "budget-apps"])
    assert args_one.command == "collect"
    assert args_one.watch == "budget-apps"

    args_analyze = parser.parse_args(["analyze"])
    assert args_analyze.command == "analyze"


def test_scheduler_registers_collect_and_analyze_cron_jobs():
    settings = Settings(
        _env_file=None, COLLECT_CRON="0 7 * * *", ANALYZE_CRON="0 6 * * 0"
    )
    sched = build_scheduler(settings)
    job_ids = {j.id for j in sched.get_jobs()}
    assert job_ids == {"collect", "analyze"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_jobs_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'jobs'`.

- [ ] **Step 3: Implement `jobs/__init__.py`, `jobs/__main__.py`, `jobs/scheduler.py`, `Dockerfile`, `docker-compose.yml`, and `tests/test_connectors_live.py`**

Create `jobs/__init__.py` (empty file).

Create `jobs/__main__.py`:
```python
"""CLI entrypoint: python -m jobs collect [--watch <slug>] | python -m jobs analyze."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from app.config.settings import get_settings
from collection.collect import run_collect
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import JobRunDoc
from persistence.mongo import close_client, ensure_indexes, get_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m jobs")
    sub = parser.add_subparsers(dest="command", required=True)

    p_collect = sub.add_parser("collect", help="Run collection across active watches")
    p_collect.add_argument("--watch", default=None, help="Optional single watch slug")

    sub.add_parser("analyze", help="Part 1 no-op stub (implemented in Part 2)")
    return parser


async def run_analyze_stub() -> JobRunDoc:
    settings = get_settings()
    db = get_db(settings)
    await ensure_indexes(db)
    repo = CorpusRepository(db)
    doc = JobRunDoc(job="analyze", status="running")
    job_id = await repo.create_job_run(doc)
    await repo.finish_job_run(job_id, status="done", stats={})
    doc.id = job_id
    doc.status = "done"
    logger.info("Analyze job stub completed (Part 2 not yet implemented)")
    return doc


async def _dispatch(args: argparse.Namespace) -> int:
    settings = get_settings()
    try:
        if args.command == "collect":
            db = get_db(settings)
            await ensure_indexes(db)
            job = await run_collect(settings, db, watch_slug=args.watch)
            logger.info(
                "Collect finished: status=%s stats=%s error=%s",
                job.status,
                {k: v.model_dump() for k, v in job.stats.items()},
                job.error,
            )
            return 0 if job.status in ("done", "partial") else 1
        if args.command == "analyze":
            await run_analyze_stub()
            return 0
        return 2
    finally:
        await close_client()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return asyncio.run(_dispatch(args))


if __name__ == "__main__":
    sys.exit(main())
```

Create `jobs/scheduler.py`:
```python
"""Lightweight APScheduler daemon invoking the same collect/analyze job functions."""

from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config.settings import Settings, get_settings
from collection.collect import run_collect
from jobs.__main__ import run_analyze_stub
from persistence.mongo import close_client, ensure_indexes, get_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


async def _scheduled_collect() -> None:
    settings = get_settings()
    db = get_db(settings)
    await ensure_indexes(db)
    job = await run_collect(settings, db)
    logger.info("Scheduled collect finished: status=%s", job.status)


async def _scheduled_analyze() -> None:
    await run_analyze_stub()


def build_scheduler(settings: Settings) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _scheduled_collect,
        trigger=CronTrigger.from_crontab(settings.collect_cron),
        id="collect",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        _scheduled_analyze,
        trigger=CronTrigger.from_crontab(settings.analyze_cron),
        id="analyze",
        replace_existing=True,
        max_instances=1,
    )
    return scheduler


async def run_forever() -> None:
    settings = get_settings()
    scheduler = build_scheduler(settings)
    scheduler.start()
    logger.info(
        "Scheduler started (collect='%s', analyze='%s')",
        settings.collect_cron,
        settings.analyze_cron,
    )
    try:
        await asyncio.Event().wait()
    finally:
        scheduler.shutdown(wait=False)
        await close_client()


if __name__ == "__main__":
    asyncio.run(run_forever())
```

Create `Dockerfile`:
```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY app ./app
COPY core ./core
COPY persistence ./persistence
COPY pipelines ./pipelines
COPY research_agents ./research_agents
COPY services ./services
COPY connectors ./connectors
COPY collection ./collection
COPY jobs ./jobs

RUN pip install --no-cache-dir -e .

CMD ["python", "-m", "jobs.scheduler"]
```

Update `docker-compose.yml`:
```yaml
services:
  mongo:
    image: mongo:7
    ports:
      - "27017:27017"
    volumes:
      - research_mongo_data:/data/db

  scheduler:
    build: .
    command: ["python", "-m", "jobs.scheduler"]
    env_file:
      - .env
    environment:
      - MONGODB_URI=mongodb://mongo:27017
    depends_on:
      - mongo
    restart: unless-stopped

volumes:
  research_mongo_data:
```

Create `tests/test_connectors_live.py`:
```python
"""Live smoke tests for Wave-1 connectors (skipped by default; run with pytest -m live)."""

from __future__ import annotations

import pytest

from app.config.settings import get_settings
from connectors.base import Query
from connectors.registry import build_default_registry


@pytest.mark.live
@pytest.mark.parametrize(
    ("name", "market", "lang", "text"),
    [
        ("app_store", "vn", "vi", "quản lý chi tiêu"),
        ("google_play", "us", "en", "expense tracker"),
        ("hackernews", "us", "en", "invoicing"),
        ("github", "us", "en", "expense tracker"),
        ("youtube", "us", "en", "budget app"),
        ("web", "vn", "vi", "app quản lý chi tiêu"),
        ("v2ex", "cn", "zh", "记账"),
        ("rss", "us", "en", "https://hnrss.org/frontpage"),
    ],
)
async def test_live_connector_smoke(name: str, market: str, lang: str, text: str):
    settings = get_settings()
    reg = build_default_registry(settings)
    conn = reg.get(name)
    if conn is None:
        pytest.skip(f"Connector {name} not configured in .env")
    res = await conn.collect(
        Query(watch_id="live-smoke", text=text, lang=lang, market=market, limit=3),  # type: ignore[arg-type]
        budget=120,
    )
    assert res.error is None, f"{name} returned error: {res.error}"
    assert len(res.items) >= 1, f"{name} returned 0 items"
```

- [ ] **Step 4: Run full test suite (all non-live tests)**

Run: `.venv/bin/pytest tests/ -v`
Expected: All existing 21 tests + all new Part-1 unit & Mongo integration tests PASS, and `tests/test_connectors_live.py` is deselected automatically by `addopts = "-m 'not live'"`.

- [ ] **Step 5: Run acceptance verification against spec §10**

With MongoDB running and `.env` containing `AUTHOR_HASH_SALT` and available source keys:
1. Run live smoke tests: `.venv/bin/pytest -m live tests/test_connectors_live.py -v`
2. Create a watch covering `vn`, `us`, `cn` via `POST /api/watches`, run `.venv/bin/python -m jobs collect --watch <slug>` twice back-to-back, and verify:
   - First run collects items from at least 5 connectors and writes per-connector stats to `job_runs`.
   - Second run produces `new == 0` for already-fetched items (updates engagement only, zero duplicates in `items`).
   - All consumed units are recorded in `quota_usage`.

- [ ] **Step 6: Commit**

```bash
git add jobs/__init__.py jobs/__main__.py jobs/scheduler.py Dockerfile docker-compose.yml tests/test_jobs_cli.py tests/test_connectors_live.py
git commit -m "feat: add jobs CLI, APScheduler daemon, docker-compose service, and live smoke tests"
```
