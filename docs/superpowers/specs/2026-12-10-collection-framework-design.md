# Phần 1 — Khung thu thập (Collection framework) — Design

Ngày: 2026-12-10 · Trạng thái: chờ duyệt

## 1. Bối cảnh và mục tiêu

`research-agent-platform` đang là pipeline "mỗi câu hỏi một run" (HN + Reddit → LLM → báo cáo). Hướng mới: hệ thống **dùng riêng cho một người**, theo dõi các **watch** (chủ đề) liên tục trên nhiều nền tảng, **tích lũy dữ liệu qua nhiều tuần** để tìm pain point chung, rồi đánh giá cơ hội làm app (ưu tiên) hoặc web cho thị trường **Việt Nam, US, Trung Quốc**.

Dự án chia 4 phần, mỗi phần có spec → plan → triển khai riêng:

1. **Khung thu thập** (tài liệu này).
2. Phân tích tất định: lọc, trích xuất theo lô có trích dẫn, embedding, cụm bền qua các tuần, trend.
3. Đánh giá cơ hội: chấm điểm, review đối thủ, rubric app/web, MCP server chỉ đọc cho coding agent, deep-dive headless có kiểm trích dẫn.
4. Mở rộng: nguồn trả phí (Apify, X), cảnh báo.

Mục tiêu phần 1: có watch, có kho `items` chung tự đầy lên hằng ngày từ các nguồn miễn phí, an toàn về quota, pháp lý và dữ liệu cá nhân.

### Ràng buộc

- Ngân sách tổng $5/tháng. Phần 1 chỉ dùng gói miễn phí.
- `collect` không gọi LLM. AI gateway chỉ mở 05:45–17:30 (giờ VN), lỗi gọi gateway = 429.
- Key hiện có: GitHub, YouTube, Tavily, Firecrawl, Serper, SerpApi. V2EX dùng API công khai.
- Chỉ dữ liệu công khai, không đăng nhập, không vượt rào kỹ thuật. Không lưu username gốc.
- Giữ stack FastAPI + MongoDB (Motor) + Pydantic. Pipeline cũ (`POST /api/research`) giữ nguyên tới phần 3.

## 2. Kiến trúc

Job CLI có trạng thái trong Mongo, cộng một scheduler nhẹ chạy riêng:

- `python -m jobs collect [--watch <slug>]`: thu thập. Mặc định chạy hằng ngày 07:00.
- `python -m jobs analyze`: ở phần 1 chỉ là job rỗng, có lịch Chủ nhật 06:00 (trong giờ gateway mở).
- Process `scheduler` (APScheduler) là một service trong `docker-compose.yml`, gọi cùng các hàm job.
- FastAPI thêm endpoint quản lý watch, xem `job_runs` và kích hoạt job bằng tay.

Không dùng Redis hay hàng đợi (YAGNI với một người dùng và lịch chạy hằng ngày/tuần).

```
scheduler/CLI/API ──> jobs.collect ──> registry ──> connectors (song song)
                          │                             │
                          ├─ query planner (tất định)   └─ ConnectorResult
                          ├─ quota ledger                      │
                          └─ normalizer (PII, hash) ──> bulk upsert items
                                                        cursors, quota_usage, job_runs
```

## 3. Mô hình dữ liệu (MongoDB)

### `watches`

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `slug` | str, unique | |
| `name`, `description` | str | |
| `markets` | list[`vn`\|`us`\|`cn`] | |
| `keywords` | `{vi: [str], en: [str], zh: [str]}` | LLM mở rộng một lần lúc tạo, người dùng sửa được. Cố định để dữ liệu giữa các tuần so sánh được |
| `keywords_expanded` | bool | `false` nếu lúc tạo gateway trả 429; `analyze` sẽ mở rộng lại |
| `seed_apps` | list[`{store, app_id, country}`] | Tùy chọn |
| `sources` | list[str] | Connector bật cho watch. Mặc định là tất cả connector đợt 1 hợp thị trường |
| `rss_feeds` | list[str] | Tùy chọn |
| `active` | bool | |
| `created_at`, `updated_at` | datetime | |

### `items` (kho chung, độc lập với run)

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `platform` | str | `app_store`, `google_play`, `youtube`, `web`, `v2ex`, `hackernews`, `github`, `rss` |
| `platform_item_id` | str | **Unique index** cùng `platform` |
| `kind` | str | `app_listing`, `review`, `video`, `comment`, `post`, `issue`, `page`, `search_result` |
| `parent_id` | str \| null | `platform_item_id` của thread/app/video cha |
| `url` | str | |
| `title`, `text` | str | `text` đã xóa PII |
| `lang` | str | Từ nguồn, nếu không có thì lấy theo ngôn ngữ truy vấn |
| `market` | str | `vn`/`us`/`cn` |
| `author_hash` | str \| null | HMAC-SHA256(`AUTHOR_HASH_SALT`, platform + ":" + username) |
| `published_at` | datetime \| null | |
| `collected_at` | datetime | Lần đầu thu thập, không ghi đè |
| `updated_at` | datetime | Lần cập nhật engagement gần nhất |
| `engagement` | `{likes, replies, rating, rating_count, ...}` | |
| `watch_ids` | list[str] | `$addToSet` |
| `content_hash` | str | Hash của text chuẩn hóa, **không gồm URL** |
| `meta` | dict | Nhỏ, theo từng nguồn (vd. `app_listing`: giá, ngày cập nhật, developer) |

Index: `(platform, platform_item_id)` unique, `watch_ids`, `content_hash`, `(platform, kind, published_at)`.

### `cursors`

Một document cho mỗi `(watch_id, connector, query_key)`. Trường: `since` (datetime \| null), `page_token`, `last_seen_ids` (tối đa 50, dùng để dừng khi gặp lại), `last_ok_at`, `consecutive_failures`, `paused_until`.

### `quota_usage`

Một document cho mỗi `(connector, period)`, trong đó `period` là `YYYY-MM-DD` (quota theo ngày) hoặc `YYYY-MM` (quota theo tháng). Trường: `units_used`, `calls`. Cập nhật bằng `$inc`.

### `job_runs`

`job` (`collect`/`analyze`), `watch_slug` (tùy chọn), `status` (`running`, `done`, `partial`, `rate_limited`, `failed`), `started_at`, `finished_at`, `stats` theo connector (`fetched`, `new`, `updated`, `errors[]`, `quota_used`), `error`.

## 4. Connector

### Interface

```python
class Connector(ABC):
    name: str
    markets: frozenset[Market]
    tos_risk: Literal["low", "medium", "high"]
    quota: QuotaSpec            # unit, limit, period ("day"|"month"|None), requires_key

    async def collect(self, query: Query, budget: int) -> ConnectorResult: ...

@dataclass
class Query:
    watch_id: str
    text: str
    lang: str
    market: Market
    since: datetime | None
    page_token: str | None
    last_seen_ids: list[str]
    limit: int                  # trần số item cho lần gọi

@dataclass
class ConnectorResult:
    items: list[ItemDraft]
    next_page_token: str | None
    newest_seen: datetime | None
    quota_used: int
    error: ConnectorError | None   # kind + retryable + message
```

- `collect` tự lo cả bước tìm và bước lấy comment/review của nguồn đó, không vượt `budget` đơn vị quota.
- Lỗi được **trả về**, không ném ra. Các loại: `RATE_LIMITED`, `QUOTA_EXHAUSTED`, `AUTH`, `BLOCKED`, `TRANSIENT`, `BAD_QUERY`, kèm cờ `retryable`.
- Connector phát hiện trang chặn/captcha trả 200 và báo `BLOCKED`, không trả `ok` giả.
- **Registry**: chỉ đăng ký connector khi đã có key (nếu cần) và `tos_risk` không vượt `MAX_TOS_RISK` (mặc định `medium`).

### Connector đợt 1

| Connector | Cách lấy | Thị trường | Quota | Rủi ro |
|---|---|---|---|---|
| `app_store` | iTunes Search API (tìm app theo `term`, `country`), RSS customer reviews `mostrecent` (tối đa 10 trang × 50) | vn, us, cn | không key; tự giới hạn tốc độ | low |
| `google_play` | `google-play-scraper` (search + reviews `Sort.NEWEST`, `lang`/`country`) | vn, us | không key; tự giới hạn tốc độ | medium |
| `youtube` | Data API v3: `search.list` (100 unit, `relevanceLanguage`, `regionCode`, `publishedAfter`) → `commentThreads.list` (1 unit/100 comment) | vn, us, cn (yếu) | 10.000 unit/ngày | low |
| `web` | Chuỗi tìm: Tavily → Firecrawl → Serper → SerpApi; đọc trang: Firecrawl scrape (thiếu credit thì Jina Reader). Có truy vấn `site:` cho diễn đàn bản địa theo thị trường (config: VN voz.vn, tinhte.vn; CN zhihu.com) | vn, us, cn | Tavily ~1k/tháng, Firecrawl 1k/tháng, SerpApi 250/tháng, Serper theo credit | low |
| `v2ex` | Tìm ID chủ đề bằng chuỗi search của `web_providers.py` với `site:v2ex.com` (tiêu quota search của web), rồi lấy chủ đề và trả lời qua API công khai (`/api/topics/show.json`, `/api/replies/show.json`) | cn | không key; giới hạn theo IP | low |
| `hackernews` | Algolia `search_by_date` với `tags=comment` và `story` | us | không key | low |
| `github` | `search/issues` (tự thêm `is:issue`). Chỉ bật khi watch có `github` trong `sources` | us | 5.000 req/giờ | low |
| `rss` | `feedparser` trên `watch.rss_feeds` | mọi | không | low |

Quy tắc đọc trang (`web`):
- Không đọc toàn văn trang thuộc reddit.com, facebook.com, linkedin.com, xiaohongshu.com. Chỉ giữ đoạn trích của kết quả tìm kiếm (`kind=search_result`).
- Tôn trọng robots.txt.
- Mỗi watch đọc tối đa `WEB_MAX_PAGES_PER_WATCH` trang mỗi lượt.

Thư viện mới: `google-play-scraper`, `feedparser`, `apscheduler`. Việc đầu tiên khi triển khai: chạy thử `google-play-scraper` thật vì đây là thư viện không chính thức.

## 5. Luồng `collect`

1. Nạp các watch `active` (hoặc một watch theo `--watch`). Tạo `job_runs` với trạng thái `running`.
2. **Lập truy vấn (tất định):** với mỗi watch × market × connector hợp lệ, ghép từ khóa theo ngôn ngữ của market (vn→vi, us→en, cn→zh), cộng truy vấn `site:` cấu hình sẵn. `query_key` = hash ổn định của (connector, market, lang, text).
3. **Chia quota:**
   - Quota ngày: `(limit × 0.8 − used_today) / số watch active`.
   - Quota tháng: `(limit − used_month) / số ngày còn lại trong tháng`, chia tiếp cho số watch.
   - Trần mỗi (watch, connector) mỗi lượt: `MAX_ITEMS_PER_CONNECTOR_RUN` (mặc định 500).
4. **Gọi connector:** các connector chạy song song (`asyncio.gather`). Các truy vấn trong cùng connector chạy tuần tự, có khoảng nghỉ tối thiểu theo connector. Bỏ qua truy vấn có `paused_until` trong tương lai.
5. **Chuẩn hóa `ItemDraft` → `Item`:**
   - Xóa email, số điện thoại, @mention trong text.
   - Tính `author_hash` (HMAC, salt `AUTHOR_HASH_SALT`; thiếu salt thì job dừng với lỗi cấu hình).
   - Tính `content_hash` (lowercase, gộp khoảng trắng, bỏ URL).
   - Gán `market`, `lang`, `watch_ids=[watch_id]`.
6. **Ghi:** `bulk_write` các `UpdateOne(upsert=True)` theo `(platform, platform_item_id)`:
   - `$setOnInsert`: các trường cố định, kể cả `collected_at`.
   - `$set`: `engagement`, `updated_at`.
   - `$addToSet`: `watch_ids`.
   - Đếm `new` và `updated` từ kết quả.
7. **Cập nhật cursor** chỉ sau khi ghi thành công. Cộng `quota_usage` ngay sau mỗi lời gọi, kể cả khi lỗi.
8. **Kết thúc `job_runs`:**
   - `done`: mọi connector OK.
   - `partial`: có connector lỗi.
   - `failed`: lỗi cấu hình hoặc Mongo.

## 6. Xử lý lỗi

| Tình huống | Hành vi |
|---|---|
| `TRANSIENT`, `RATE_LIMITED` | Thử lại 2 lần (backoff 2s, 8s). Vẫn lỗi thì bỏ truy vấn, giữ nguyên cursor, `consecutive_failures += 1` |
| `QUOTA_EXHAUSTED` | Đánh dấu hết quota kỳ hiện tại trong `quota_usage`, ngừng connector. `web` thì chuyển nhà cung cấp kế tiếp |
| `AUTH` | Ngừng connector trong lượt chạy, ghi lỗi rõ ràng vào `job_runs` |
| `BLOCKED` | Bỏ qua, không thử vượt rào |
| `BAD_QUERY` | Bỏ truy vấn, ghi lỗi, không tính vào `consecutive_failures` |
| `consecutive_failures ≥ 5` | `paused_until = now + 7 ngày` |
| Mongo lỗi hoặc job bị kill | Cursor chưa cập nhật nên lần sau lấy lại; upsert đảm bảo không trùng |
| Tạo watch, gateway trả 429 | Lưu watch với từ khóa gốc, `keywords_expanded=false` |

Không lỗi của một connector nào làm job thành `failed`.

## 7. API và cấu hình

Endpoint mới:
- `POST /api/watches`, `GET /api/watches`, `GET /api/watches/{slug}`, `PATCH /api/watches/{slug}` (sửa keywords, sources, seed_apps, active).
- `POST /api/jobs/collect?watch=<slug>` (chạy nền), `GET /api/jobs` (các `job_runs` gần nhất), `GET /api/quota` (`quota_usage` kỳ hiện tại).

Key `.env` mới:
- `AUTHOR_HASH_SALT` (bắt buộc cho `collect`).
- `MAX_TOS_RISK=medium`.
- `MAX_ITEMS_PER_CONNECTOR_RUN=500`.
- `WEB_MAX_PAGES_PER_WATCH=10`.
- `COLLECT_CRON=0 7 * * *`.
- `ANALYZE_CRON=0 6 * * 0`.

Các key nguồn đã có trong `.env.example`.

## 8. Cấu trúc thư mục

```
connectors/
  base.py            # Connector, Query, ConnectorResult, ConnectorError, QuotaSpec, ItemDraft
  registry.py
  app_store.py  google_play.py  youtube.py  web.py  v2ex.py  hackernews.py  github.py  rss.py
  web_providers.py   # Tavily, Firecrawl, Serper, SerpApi, Jina
collection/
  planner.py         # watch → truy vấn
  quota.py           # chia và ghi quota
  normalize.py       # PII scrub, author_hash, content_hash
  collect.py         # điều phối job collect
jobs/
  __main__.py        # CLI: collect | analyze
  scheduler.py       # APScheduler
persistence/models/corpus.py   # Watch, Item, Cursor, QuotaUsage, JobRun
persistence/corpus_repository.py
app/api/watches.py, app/api/jobs.py
```

Các client cũ trong `services/` giữ nguyên cho pipeline cũ. Connector mới không import chúng, để tới phần 3 xóa pipeline cũ dễ dàng.

## 9. Test

- **Connector:** `httpx.MockTransport` với JSON mẫu trong `tests/fixtures/<connector>/`, chụp từ response thật một lần. Kiểm tra parse ra `ItemDraft`, phân loại lỗi, `next_page_token`/`newest_seen`, `quota_used`, phát hiện trang chặn.
- **Logic thuần:** planner (truy vấn đúng theo market/lang, `query_key` ổn định), chia quota (ngày/tháng, dự phòng 20%), normalize (xóa email/điện thoại/@mention, cùng username → cùng hash, khác platform → khác hash, `content_hash` bắt cross-post).
- **Tích hợp với Mongo thật:** dùng DB test riêng, drop sau mỗi test. Kiểm tra upsert hai lần không trùng, `$addToSet` watch_ids, `collected_at` giữ nguyên, cursor không đổi khi ghi lỗi, một connector lỗi thì job `partial`.
- **Smoke `live`:** marker `@pytest.mark.live`, mặc định bỏ qua. Gọi thật mỗi connector một lần với `limit` tối thiểu.

## 10. Tiêu chí hoàn thành

1. Tạo được một watch cho cả `vn`, `us`, `cn`. Một lượt `collect` thu được item từ ít nhất 5 connector, và `job_runs` có thống kê theo connector.
2. Chạy lại ngay sau đó không sinh bản trùng, chỉ thêm item mới hoặc cập nhật engagement.
3. Mọi quota tiêu đều được ghi trong `quota_usage` và nằm trong gói miễn phí.
4. Toàn bộ test (trừ `live`) qua.

## 11. Ngoài phạm vi

- Lọc pain point, trích xuất, embedding, cụm, trend, xóa text thô sau 180 ngày: phần 2.
- Chấm điểm, đối thủ, rubric app/web, báo cáo mới, MCP server, deep-dive headless: phần 3.
- Apify, X, Reddit, Bilibili, Xiaohongshu, LinkedIn, cảnh báo: phần 4.
