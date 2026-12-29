# Design Spec: Nâng cấp toàn diện UX 3 Giai đoạn, Giao diện Modular, Hiệu năng & Sửa lỗi P0 (`research-agent-platform`)

- **Ngày:** 2026-12-29
- **Kho mã nguồn:** `/home/quanpv/project/research-agent-platform`
- **Trạng thái:** Chờ người dùng duyệt spec (sau đó chuyển sang `writing-plans`)
- **Ràng buộc đồng bộ liên kho:** `app/static/ui-kit/` tiếp tục là nguồn chân lý duy nhất cho Style B ("calm light") và đồng bộ SHA-256 trong `DESIGN.md` sang `seo-growth-engine`.

---

## 1. Mục tiêu, Phạm vi & Nguyên tắc Thiết kế

### 1.1 Vấn đề cần giải quyết
1. **Khó dùng (thiếu luồng dẫn dắt):** 6 màn hình xếp phẳng, 4 nút trên thanh đầu ngang cấp nhau, chưa thể hiện trình tự vận hành (`Tìm ngách → Tạo/Sửa Watch → Thu thập/Phân tích → Duyệt bằng chứng & chọn ý tưởng → Thí nghiệm 14 ngày → FinOps → Hiệu chỉnh trọng số`).
2. **Tính năng mờ & đứt đoạn:** Thiếu UI quản lý/sửa Watch (`PATCH /api/watches/{slug}` chưa có giao diện); Niche Scout không tạo Watch 1-click được; thẻ Cơ hội không có trích dẫn gốc của người dùng; Deep-Dive đổ Markdown thô vào `<pre>`; form Portfolio pha trộn Anh–Việt và bắt gõ tay slug/ID; thiếu form nhập FinOps thủ công; thiếu 6 loại cảnh báo trong ánh xạ màu; nút Hiệu chỉnh trọng số bị deadlock.
3. **Hiệu năng & độ mượt kém:** Mỗi lần tải/làm mới bắn đồng loạt 9–10 API (kể cả tab ẩn); `list_latest_finops_snapshots()` quét toàn bộ lịch sử MongoDB trong Python; `POST /api/jobs/scout` không truyền `db` (không cache, mất 10–20s và đốt quota SerpApi mỗi lần bấm); `POST /api/watches` block tới 120s cho LLM mở rộng từ khóa trong khi frontend timeout 15s; `dashboard.html` là 1 file đơn khối 1.205 dòng đọc lại từ đĩa ở mỗi request; thiếu nhiều MongoDB index/TTL; không có trạng thái tiến độ trực tiếp khi chạy job nền.
4. **Lỗi P0 ảnh hưởng trực tiếp tới dữ liệu & vận hành:** Deadlock nút Calibrate (P0-1), MCP `export_viral_hook_bank`/`export_seo_brief` không lọc theo `cluster_slug` (P0-2), `ApifyConnector` hỏng dedup `last_seen_ids` (P0-3), cursor chạy lùi cho Part-4 connectors (P0-4), lệch cửa sổ 14 ngày vs luật KILL 30 ngày ở FinOps (P0-5), circuit breaker 15 phút chỉ chạy mỗi giờ (P0-6), `watch_slug` sai trong Alerts quét toàn bộ watch (P0-7).

### 1.2 Ràng buộc cứng
- **Không thêm build tool frontend:** Thuần HTML/CSS/ES Modules được FastAPI phục vụ tại `/static/`.
- **Giữ nền Style B ("calm light") & WCAG AA ≥ 4.5:1:** Toàn bộ màu mới (nếu cần) phải dùng lại biến token đã kiểm chứng trong `app/static/ui-kit/tokens.css`. Không dùng tông tím/chàm, không dùng emoji làm icon.
- **Giữ nguyên 6 screen ID chuẩn** (`opportunities`, `report`, `alerts`, `scout`, `portfolio`, `weights`) để toàn bộ hợp đồng `app/guides/*.md`, `GET /api/guides/*`, MCP `get_operating_guide` và `tests/test_guides.py` / `tests/test_dashboard_shell.py` tương thích 100%.
- **Không hồi quy 195 test không-live hiện có:** Mọi test hiện hữu phải tiếp tục pass (`pytest -m "not live"`).
- **Khai báo tường minh `mcp`:** Bổ sung `mcp>=1.19.0,<2` vào `pyproject.toml` và `requirements.txt` thay vì phụ thuộc gián tiếp qua `openai-agents`.

### 1.3 Ngoài phạm vi đợt này
- Chế độ tối (dark mode), đa ngôn ngữ giao diện (chỉ giữ tiếng Việt chuẩn nhất quán).
- Gỡ bỏ tầng Legacy Tier A (`/api/research`, `research_agents/`, `services/`).
- Viết lại thuật toán clustering sang semantic embedding vector search.

---

## 2. Kiến trúc Thông tin & Trải nghiệm 3 Giai đoạn (UX/UI)

### 2.1 Khung ứng dụng (Topbar & Sidenav)
- **Topbar:**
  - Thương hiệu `Research Desk` bên trái.
  - Bộ chọn Watch (`#watch-select`) hiển thị `<slug> · <MARKETS> · <N cụm>` (hoặc `tạm dừng`).
  - **Live Job Pill (`#job-status-pill`):** Ẩn khi không có job nào chạy; hiện chấm hoạt động + tên job/watch + thời gian đã chạy (`Thu thập: personal-finance · 14s`) khi có job `running`, bấm vào mở thẳng sub-tab Lịch sử Job.
  - Nhóm nút hành động có phân cấp rõ: `+ Watch` (viền), `Thu thập` (viền), **`Phân tích`** (`.primary` — 1 nút chính duy nhất trên topbar), `Làm mới` (viền). Trên màn hình ≤ 860px thu gọn vào `<details class="topbar-more">`.
- **Sidenav 3 Giai đoạn (giữ đúng 6 `data-screen` ID):**
  1. **Giai đoạn 1 · Khám phá**
     - `scout`: **Khám phá & Watch**
  2. **Giai đoạn 2 · Phân tích**
     - `opportunities`: **Cơ hội & Review** *(badge đếm cố định độ rộng hiện số `BUILD` của watch đang chọn)*
     - `report`: **Báo cáo Discovery**
  3. **Giai đoạn 3 · Kiểm chứng & Vận hành**
     - `portfolio`: **Portfolio FinOps**
     - `alerts`: **Cảnh báo & Quota** *(badge đếm số cảnh báo chưa xem)*
     - `weights`: **Trọng số & Hệ thống**

### 2.2 Chi tiết 6 Màn hình & Cầu nối 1-Click

#### Màn 1 — Khám phá & Watch (`data-screen="scout"`)
Tổ chức thành 3 tab con rõ ràng (`.subtabs`):
1. **Quản lý Watch (tab con mặc định):**
   - Bảng/card danh sách toàn bộ Watch: tên, slug, thị trường (`VN`/`US`/`CN`), số nguồn bật, trạng thái từ khóa (`Đã mở rộng` / `Chờ mở rộng`), số cụm cơ hội & số `BUILD`, trạng thái `Hoạt động`/`Tạm dừng`.
   - Hành động trên từng dòng: **Xem cơ hội** (chọn watch & chuyển sang `#opportunities`), **Sửa** (mở modal Watch điền sẵn dữ liệu, gọi `PATCH /api/watches/{slug}`), **Tạm dừng / Bật lại** (`PATCH {active}`).
   - Modal Tạo/Sửa Watch: tự sinh `slug` từ tên ngách khi tạo mới; checkbox chọn thị trường `VN / US / CN`; chọn nguồn thu thập từ danh sách connector hợp lệ; nhập từ khóa `VI / EN / ZH`, `seed_apps` (tùy chọn), `rss_feeds` (tùy chọn).
2. **Tìm ngách — Niche Scout:**
   - 2 nút: **Quét Blue-Ocean (8 ngách nhỏ)** và **Quét Broad Top-5**, kèm trạng thái cache (`Dữ liệu từ cache · cập nhật X giờ trước`) và nút **Quét lại trực tiếp** (`?refresh=true`).
   - Mỗi dòng kết quả có nút 1-click **+ Tạo Watch** mở modal Watch đã điền sẵn `slug`, `name`, `description` và từ khóa gợi ý của ngách.
3. **Lịch sử Job:**
   - Bộ lọc nhanh theo loại job (`Tất cả / collect / analyze / cleanup / deep_dive`).
   - Bảng 20 job gần nhất hiển thị loại, watch, trạng thái (`đang chạy`, `xong`, `một phần`, `lỗi`, `kẹt?` nếu `running > 120 phút`), thống kê số item, thời lượng chạy, và thông báo lỗi.

#### Màn 2 — Cơ hội & Review (`data-screen="opportunities"`)
- **Thanh tiến độ quy trình của Watch (`.stepper`):** 4 bước tính toán thuần từ dữ liệu Watch đang chọn:
  - Bước 1: **Tạo Watch** (hoàn thành khi có watch).
  - Bước 2: **Thu thập dữ liệu** (chưa xong nếu chưa có job `collect` xong và chưa có cơ hội → nút gợi ý *"Bắt đầu Thu thập"*).
  - Bước 3: **Phân tích & Chấm điểm** (chưa xong nếu chưa có cơ hội/báo cáo → nút gợi ý *"Chạy Phân tích"*).
  - Bước 4: **Duyệt nhãn & Kiểm chứng** (hiển thị tiến độ mẫu quyết định `X/6` và gợi ý mở Deep-Dive hoặc tạo Thí nghiệm 14 ngày khi có cụm `BUILD`).
- **4 thẻ KPI** (giữ gọn thông số cốt lõi, dùng skeleton cố định chiều cao khi tải).
- **Thanh lọc & sắp xếp (`.filter-bar`):** Lọc Verdict (`Tất cả / BUILD / REVIEW / SKIP`), lọc trạng thái duyệt (`Tất cả / Chưa duyệt / Approve / Watch / Reject`), tìm theo tên/slug/từ khóa, sắp xếp (`Điểm cao nhất / Tăng trưởng / Số tác giả`).
- **Thẻ Cơ hội nâng cấp:**
  - Tiêu đề, điểm tổng (`tabular-nums`), pill Verdict (`BUILD`/`REVIEW`/`SKIP`), pill độ tin cậy (`HIGH`/`MEDIUM`/`LOW`), pill nền tảng (`Mobile App` / `Web PWA` / `Mobile + Web`), trạng thái xu hướng + số tuần + `% tăng trưởng`.
  - **Khối trích dẫn gốc (`.quote-preview`):** Hiện 1–2 trích dẫn nguyên văn đã xác thực từ `evidence_quotes` (kèm nền tảng, thị trường, số sao) ngay trên thẻ để người dùng hiểu ngay nỗi đau mà không phải đoán qua điểm số.
  - Thanh tác vụ: ghi chú (giữ nháp trong `state.noteDrafts`), nút `Approve / Watch / Reject`, nút **Chi tiết & Xu hướng** (mở Ngăn kéo Chi tiết Cụm) và nút **Deep-Dive**.
- **Ngăn kéo Chi tiết Cụm (`.detail-drawer`):**
  - Gọi `GET /api/watches/{slug}/clusters/{cluster_slug}` (cache trong phiên).
  - Hiển thị: **biểu đồ đường SVG xu hướng mentions theo tuần** (kèm bảng số liệu tuần dễ đọc & accessible), **5 thanh điểm thành phần** (`ODI`, `WTP`, `Tần suất`, `Xu hướng`, `Khả thi` từ `feature_snapshot`), toàn bộ trích dẫn `evidence_quotes`, danh sách `top_terms`, và 2 nút liền mạch: **Chạy Deep-Dive** & **Tạo thí nghiệm 14 ngày** (chuyển sang modal Experiment điền sẵn `watch_slug` & `cluster_slug`).
- **Modal Deep-Dive:**
  - Hiển thị nội dung **HTML sạch** (`res.html` render từ server bằng `render_untrusted_html`) trong vùng `.prose` dễ đọc, có công tắc chuyển **Xem Markdown gốc** và nút **Sao chép `.md`**, kèm khung tổng kết Citation Audit (`verified_count`, `dropped_count`, lý do loại nếu có).

#### Màn 3 — Báo cáo Discovery (`data-screen="report"`)
- Thanh thông tin báo cáo: thời điểm tạo, chế độ trích xuất (`llm_batch`, `heuristic_lexicon`...), tổng item/tín hiệu/cơ hội, nút **Tải file `.md`**.
- **Mục lục nhảy nhanh:** Tự động sinh từ các thẻ `h2` trong `.prose` (hiển thị dạng thanh chip gọn ở đầu báo cáo) giúp nhảy nhanh tới phần Đối thủ, Persona, Bảng xếp hạng hay Chi tiết Top 5.
- Tách bạch 3 trạng thái: **Đang tải (skeleton)**, **Chưa có báo cáo** (empty state kèm nút *Chạy Phân tích ngay*), và **Lỗi tải API** (thông báo lỗi thực kèm nút *Thử lại*).

#### Màn 4 — Portfolio FinOps (`data-screen="portfolio"`)
- Thuần tiếng Việt nhất quán trên mọi tiêu đề, nhãn form và nút bấm.
- **Thí nghiệm kiểm chứng 14 ngày:**
  - Bảng hiển thị thêm thanh tiến độ mẫu (`visitors / 500`) và bộ 3 tỷ lệ `CTR / Intent / Presell` đối chiếu trực quan với ngưỡng mục tiêu B2B/B2C.
  - Nút hành động từng dòng: **Sửa số liệu** (mở modal đã điền sẵn), **Đánh giá** (`POST /evaluate`), **Ghi bài học (Postmortem)**.
  - Modal Tạo/Sửa Thí nghiệm: chọn `Watch` và `Cluster` bằng **dropdown** nạp từ dữ liệu thật (vẫn cho phép nhập tự do nếu là giá trị tùy chỉnh), dùng `input type="number"` cho toàn bộ số liệu, bổ sung đủ `revenue_usd` và `window_days`.
- **Sức khỏe tài chính (FinOps):**
  - Hiện rõ trạng thái kết nối PostHog/Supabase.
  - Khi chưa cấu hình PostHog/Supabase (hoặc khi người dùng muốn nhập tay): cung cấp **Modal Nhập số liệu FinOps thủ công** gửi trực tiếp payload `metrics` lên `POST /api/governance/finops/evaluate` (Path A đã có sẵn ở backend).
  - Bảng FinOps hiển thị rõ 4 trạng thái (`SCALE`, `VALIDATING`, `RE-ARCHITECT`, `KILL`), đơn trả tiền, doanh thu ròng, chi phí AI, biên lãi gộp, tỷ lệ ghi đè AI, tỷ lệ chia sẻ, TFVC, CPAO.
- **Postmortem (Bài học ra mắt):**
  - Modal dùng dropdown `App ID / Watch / Cluster`, nhãn tiếng Việt rõ ràng (`Scale — tăng trưởng (trọng số 2x)`, `Kill — dừng hẳn (trọng số 2x)`, `Pivot — xoay hướng (lưu bài học)`).

#### Màn 5 — Cảnh báo & Quota (`data-screen="alerts"`)
- **Quota theo kỳ hiện tại:** Bổ sung thanh progress bar trực quan tỷ lệ `units_used / limit` và pill trạng thái (`Ổn định`, `Gần chạm trần`, `Hết quota`).
- **Cảnh báo:**
  - Bộ lọc phạm vi (`Watch đang chọn` / `Tất cả`) + bộ lọc trạng thái (`Chưa xem` / `Tất cả`).
  - Ánh xạ đầy đủ **10 loại `AlertDoc.kind`** kèm nhãn tiếng Việt và tone màu chính xác theo `severity` (`high` → `danger`, `warning` → `warn`, `info` → `info`):
    `opportunity_build`, `cluster_rising`, `connector_paused`, `quota_warning`, `finops_anomaly`, `finops_margin_breach`, `finops_override_breach`, `validation_decision`, `studio_weekly_digest`, và fallback an toàn cho loại lạ.

#### Màn 6 — Trọng số & Hệ thống (`data-screen="weights"`)
- **Trọng số chấm điểm:** Hiển thị 5 trục (`ODI`, `WTP`, `Tần suất`, `Xu hướng`, `Khả thi`) kèm thanh phần trăm trực quan và mô tả 1 dòng về ý nghĩa từng trục.
- **Sửa P0-1 (Deadlock nút Calibrate):** Trạng thái sẵn sàng của nút **Hiệu chỉnh trọng số** tính từ dữ liệu nhãn hiện tại (`live_approved_count + live_postmortem_scale >= 1`, `live_rejected_count + live_postmortem_kill >= 1`, và tổng mẫu quyết định `>= 6`), hiển thị rõ *"Đang có X mẫu tích cực (Y Approve + Z Scale), A mẫu tiêu cực (B Reject + C Kill)"*.
- **Bảo trì dữ liệu:** Hiển thị đúng số ngày lấy từ `bootstrap.retention_days` (`RAW_TEXT_RETENTION_DAYS`) thay vì hardcode `180 ngày`; nút bấm có `withBusy()` bảo vệ.

---

## 3. Kiến trúc Frontend Modular & Mở rộng `ui-kit`

### 3.1 Cấu trúc File
```text
app/
├── ui_templates/
│   └── dashboard.html                  # Shell HTML gọn (~220 dòng), 0 inline onclick, load ui-kit + dashboard/main.js (type="module")
└── static/
    ├── ui-kit/                         # Nguồn chân lý (SHA-256 ghi trong DESIGN.md)
    │   ├── tokens.css                  # Giữ nguyên hệ màu WCAG AA
    │   ├── components.css              # Thêm: .stepper, .subtabs, .filter-bar, .progress-bar, .skeleton, .detail-drawer, .nav-badge, .sparkline, .quote-box
    │   └── guide-drawer.js             # Giữ nguyên API; đóng detail-drawer nếu đang mở khi mở guide-drawer (tránh đè 2 drawer)
    └── dashboard/                      # Riêng cho Research Desk (app/api/ui.py tự gắn ?v=<sha8>)
        ├── dashboard.css               # Style đặc thù của Research Desk
        ├── api.js                      # Fetch wrapper + timeout theo loại + AbortController theo key
        ├── state.js                    # Store tập trung + cache theo tab/watch (TTL 30s) + sequence guard
        ├── logic.js                    # Pure functions (ESM): scopedAlerts, computeCalibrateReadiness, computeWatchStage, filterOpportunities, buildSparklineData, alertMeta
        ├── ui.js                       # esc(), codeSpans(), withBusy(), renderSkeleton(), accessible modal (focus-trap, role="dialog", aria-modal, Esc), toast()
        ├── jobs-poller.js              # Poll GET /api/jobs?limit=10 mỗi 3s khi có job running; dừng khi xong hoặc document.hidden; tự invalidate cache & reload màn hiện tại
        ├── modals.js                   # 5 modal (Watch tạo/sửa, Deep-Dive HTML/MD, Experiment tạo/sửa, Postmortem, FinOps thủ công)
        ├── detail-drawer.js            # Ngăn kéo Chi tiết Cụm (SVG sparkline + 5 trục + trích dẫn + 1-click Deep-Dive/Experiment)
        ├── screens/
        │   ├── scout.js
        │   ├── opportunities.js
        │   ├── report.js
        │   ├── portfolio.js
        │   ├── alerts.js
        │   └── weights.js
        └── main.js                     # Entrypoint: bootstrap -> router hash -> lazy-load màn hiện tại -> 1 event delegation duy nhất
```

### 3.2 Chiến lược Tải Dữ liệu & Hiệu năng Frontend
- **Khởi tạo 2 request thay vì 10:**
  1. `GET /api/dashboard/bootstrap` (trả watches + summary từng watch, calibration + live review/postmortem counts, unack alert counts, active/running jobs, finops_configured, retention_days, available_connectors).
  2. Chỉ gọi API cho **màn hiện tại**:
     - `opportunities`: `GET /api/watches/{slug}/opportunities?limit=50` + `GET /api/reviews?watch={slug}&limit=200`.
     - `report`: `GET /api/watches/{slug}/report`.
     - `alerts`: `GET /api/alerts?limit=100` + `GET /api/quota`.
     - `scout`: dùng ngay `watches` từ bootstrap; chỉ gọi `GET /api/jobs?limit=20` khi mở sub-tab Job (hoặc khi có job đang chạy).
     - `portfolio`: `GET /api/governance/experiments`, `GET /api/governance/finops`, `GET /api/governance/postmortems`.
     - `weights`: dùng ngay dữ liệu `calibration` & `live_counts` từ bootstrap (0 request thêm!).
- **Caching & Chống race condition:** Mỗi tab và mỗi watch có dấu thời gian `loadedAt` (TTL 30s; tự invalidate khi có thao tác ghi hoặc khi job nền chạy xong). `api.js` hỗ trợ `abortKey` để hủy ngay request cũ khi người dùng chuyển Watch liên tục.
- **Bảo vệ tương tác & Timeout hợp lý:** Mọi hành động ghi (`createWatch`, `patchWatch`, `submitExperiment`, `submitPostmortem`, `submitManualFinops`, `triggerCleanup`, `triggerCalibrate`, `triggerJob`, `runScout`, `runDeepDive`) đều đi qua `withBusy()` chống double-click. Timeout phân tầng: đọc thường `15s`, tạo Watch `30s`, đánh giá FinOps `60s`, Niche Scout `120s`, Deep-Dive `180s`.
- **Zero inline handlers & Accessible Modals:** Loại bỏ 100% `onclick="..."` khỏi `dashboard.html`; mọi modal dùng `role="dialog"`, `aria-modal="true"`, `aria-labelledby`, giữ focus bằng `Tab` và trả focus về nút mở khi đóng.
- **Đồng bộ `ui-kit`:** Mọi thay đổi trong `app/static/ui-kit/components.css` được chạy qua `python scripts/ui_kit_checksums.py --write` để cập nhật `DESIGN.md` và cache-bust trong `dashboard.html`. `app/api/ui.py` đọc `dashboard.html` một lần lúc nạp module (cache trong RAM) và tự động gắn `?v=<sha8>` cho các asset `/static/dashboard/*`.

### 3.3 Cập nhật 6 Operating Guides (`app/guides/*.md`)
Giữ nguyên 6 file, đúng 6 ID và cấu trúc 5 mục `##`:
- `scout.md`: Cập nhật tên & quy trình 3 tab con (Quản lý Watch, Niche Scout có cache 24h & nút tạo Watch 1-click, Lịch sử Job), bổ sung `PATCH /api/watches/{slug}` vào `## Dành cho agent`.
- `opportunities.md`: Cập nhật thanh tiến độ quy trình, trích dẫn trên thẻ, ngăn kéo Chi tiết Cụm (`GET /api/watches/{slug}/clusters/{cluster_slug}`), xóa nhắc tên `BrightData` chưa triển khai.
- `portfolio.md`: Bổ sung rõ điều kiện `>= 30 ngày` cho luật `override > 35%` và hướng dẫn nhập FinOps thủ công khi chưa cấu hình PostHog/Supabase.
- `alerts.md`: Liệt kê đầy đủ nhóm cảnh báo cơ hội, hệ thống và FinOps/Validation.
- `weights.md`: Bỏ hardcode `180 ngày`, bổ sung giải thích cách tính đủ 6 mẫu quyết định (Approve/Reject + Postmortem Scale/Kill).
- `report.md`: Bổ sung hướng dẫn Mục lục nhảy nhanh và tải file `.md`; thêm `GET /api/dashboard/bootstrap` vào danh sách API agent ở `opportunities.md` (hoặc `weights.md`) để `tests/test_guides.py` kiểm chứng tự động qua OpenAPI.

---

## 4. Kiến trúc Hiệu năng Backend, Mở rộng Schema & Sửa Lỗi P0

### 4.1 Endpoint `GET /api/dashboard/bootstrap`
Đặt tại `app/api/ui.py` (hoặc `app/api/dashboard.py` mount trên `app/main.py`):
- Trả JSON gọn cho 1 lần khởi động UI:
  ```json
  {
    "watches": [
      {
        "slug": "personal-finance",
        "name": "...",
        "markets": ["vn", "us"],
        "sources": ["app_store", "google_play", "..."],
        "keywords": {"vi": [], "en": [], "zh": []},
        "keywords_expanded": true,
        "active": true,
        "opportunity_count": 7,
        "build_count": 2,
        "has_report": true,
        "last_report_at": "2026-12-21T06:00:00Z"
      }
    ],
    "available_sources": ["app_store", "google_play", "youtube", "web", "v2ex", "hackernews", "github", "rss"],
    "calibration": { "...": "ScoringCalibrationDoc hoặc default_prior" },
    "calibration_readiness": {
      "review_approve": 4,
      "review_reject": 3,
      "postmortem_scale": 1,
      "postmortem_kill": 0,
      "positive_count": 5,
      "negative_count": 3,
      "total_decisive": 8,
      "min_required": 6,
      "ready": true
    },
    "alerts_summary": {
      "unacknowledged_total": 3,
      "unacknowledged_by_watch": {"personal-finance": 1},
      "unacknowledged_global": 2
    },
    "running_jobs": [
      {"_id": "...", "job": "collect", "watch_slug": "personal-finance", "status": "running", "started_at": "..."}
    ],
    "finops_status": {
      "configured": false,
      "posthog_configured": false,
      "supabase_configured": false
    },
    "retention_days": 180
  }
  ```
- Truy vấn summary theo watch dùng MongoDB `$group` gọn trên `pain_clusters` và `discovery_reports` (có fallback an toàn nếu DB là test double không hỗ trợ `aggregate`), chạy song song bằng `asyncio.gather`.

### 4.2 Mở rộng `PersistentClusterDoc` & Sửa P0-2 (MCP Cluster Isolation)
Thêm các trường tùy chọn (có giá trị mặc định, tương thích ngược hoàn toàn với dữ liệu cũ trong MongoDB) vào `persistence/models/corpus.py:PersistentClusterDoc`:
- `evidence_quotes: list[dict[str, Any]] = Field(default_factory=list)` — tối đa 5 trích dẫn nguyên văn đã xác thực: `{quote, platform, market, rating, url, kind}`.
- `item_content_hashes: list[str] = Field(default_factory=list)` — tối đa 100 `content_hash` thuộc cụm.
- `confidence: Literal["HIGH", "MEDIUM", "LOW"] | None = None`
- `reliability_score: int | None = None`
- `platform_verdict: str | None = None`
- `wtp_explicit_count: int = 0`
- `top_terms: list[str] = Field(default_factory=list)`

Cập nhật `analysis/persistence_tracker.py:persist_scored_clusters()`:
- Điền đầy đủ các trường trên từ `OpportunityScore` & `PainCluster` (trích dẫn lấy từ `cl.top_quotes` đã đa dạng nền tảng; `item_content_hashes` lấy duy nhất từ `cl.signals[:100]`).

Cập nhật `mcp_server/server.py:_gather_cluster_evidence()` (**Sửa P0-2**):
- Nếu `cluster.item_content_hashes` không rỗng: chỉ truy vấn `db.items` và `db.extracted_pains` có `content_hash` nằm trong `cluster.item_content_hashes` (giữ `comp_profiles` từ `app_listing` của watch để biết đối thủ, nhưng lọc `quotes_with_sources` và khiếu nại chính xác theo cụm).
- Nếu cụm là dữ liệu cũ chưa có `item_content_hashes`: ưu tiên dùng `cluster.evidence_quotes` nếu có, cuối cùng mới fallback về `watch` như cũ để không làm vỡ dữ liệu lịch sử trước khi chạy lại `analyze`.

### 4.3 API Fast-Paths & Job Concurrency Control
1. **`POST /api/watches` (`app/api/watches.py`):**
   - Lưu watch ngay lập tức với `keywords_expanded=False` và phản hồi `201 Created` trong `< 200ms`.
   - Nếu `settings.llm_enabled`: đẩy tác vụ `_expand_watch_keywords_bg(slug, name, description, markets, keywords, settings, db)` vào `BackgroundTasks` để mở rộng từ khóa bất đồng bộ và `update_watch(slug, {"keywords": ..., "keywords_expanded": True})` khi hoàn tất (lỗi/429 tự bỏ qua an toàn, lần `analyze` kế tiếp sẽ tự thử lại).
   - Giữ nguyên hành vi trả `409` khi trùng slug mà không gọi LLM.
2. **`POST /api/jobs/scout` (`app/api/jobs.py`):**
   - Bổ sung tham số `refresh: bool = Query(default=False)` và truyền `db` thật vào `scout_best_niche(settings, db=db)` / `scout_underserved_niches(settings, db=db)`.
   - Mỗi phần tử trong `niches` bổ sung thêm `description` và `keywords: {vi: [vi_keyword], en: [en_keyword], zh: [zh_keyword]}` từ `CandidateNiche` (tương thích ngược hoàn toàn) để nút 1-click **+ Tạo Watch** điền sẵn toàn bộ form một cách tất định.
   - Lưu kết quả JSON vào `db.validation_cache` với khóa `niche_scout:{mode}` và `expires_at = now + 24h`. Khi `refresh=False` và cache còn hạn, trả ngay kèm `cached: true, cached_at: ...`. Nếu `db is None` (unit test offline), chạy trực tiếp không lỗi.
3. **`POST /api/jobs/{collect,analyze,cleanup}` (`app/api/jobs.py`):**
   - Duy trì bộ theo dõi in-process `_INFLIGHT_JOBS: dict[tuple[str, str | None], dict]` kết hợp kiểm tra `repo.list_job_runs(limit=20)` tìm job `status == "running"` trong 2 giờ gần nhất: nếu trùng `(job, watch_slug)` trả `409 Conflict` kèm `{"detail": "Job đang chạy", "job": ..., "watch": ...}`.
   - Khi schedule hợp lệ, ghi vào `_INFLIGHT_JOBS` trước khi trả `202` và giải phóng trong `finally` của wrapper; giữ nguyên chữ ký gọi `run_collect(settings, db, watch_slug=watch)` để không phá vỡ test monkeypatch hiện tại.
   - `_run_analyze_job` bọc `try/except` cho từng `watch` khi chạy nhiều watch để 1 watch lỗi không làm hủy các watch còn lại và vẫn chạy `evaluate_and_dispatch_alerts()`.
4. **`POST /api/watches/{slug}/deep-dive` & `GET /api/watches/{slug}/report` (`app/api/watches.py`):**
   - Deep-dive trả thêm `"html": render_untrusted_html(res.markdown)`.
   - Report ép kiểu `int(...)` an toàn cho `total_items`, `pain_signal_count`, `opportunity_count`.
5. **Template caching (`app/api/ui.py`):**
   - Nạp và cache HTML đã chèn `?v=<sha8>` cho `/static/dashboard/*` trong bộ nhớ (đọc lại đĩa chỉ khi `settings.debug=True`).

### 4.4 Tối ưu MongoDB & Sửa nốt các Lỗi P0 Backend
1. **MongoDB Aggregation (`persistence/governance_repository.py`):**
   - Viết lại `list_latest_finops_snapshots(limit)` bằng pipeline `$sort -> $group($first) -> $replaceRoot -> $sort -> $limit` (fallback vòng lặp Python chỉ khi collection giả trong unit test không có `.aggregate`).
2. **MongoDB Indexes & TTL (`persistence/mongo.py`):**
   - `db.deep_dives.create_index([("watch_slug", 1), ("cluster_slug", 1), ("generated_at", -1)])`
   - `db.validation_cache.create_index("cache_key", unique=True)` và `db.validation_cache.create_index("expires_at", expireAfterSeconds=0)` (TTL tự dọn cache hết hạn).
   - `db.cursors.create_index("paused_until")` và `db.quota_usage.create_index("period")`.
   - Gỡ dòng lặp `db.pain_points.create_index("run_id")`.
3. **Sửa P0-3 (`connectors/apify.py`):**
   - Kiểm tra `item_id = f"{actor_id}:{raw_id}"` trước khi so với `seen_set` (`if item_id in seen_set or raw_id in seen_set: continue`) để khớp đúng định dạng lưu trong `cursor.last_seen_ids`.
4. **Sửa P0-4 (`collection/collect.py`):**
   - Thêm thuộc tính lớp `persist_page_token: bool = False` trên `Connector` (`connectors/base.py`). `collect.py` chỉ lưu `res.next_page_token` vào `cursors.page_token` khi `connector.persist_page_token` là `True`. Nhờ vậy các connector chạy theo thời gian mới nhất (`x_api`, `reddit`, `bilibili`, `youtube`, `app_store`, ...) không bị kẹt/lùi trang qua các lần chạy định kỳ trong khi unit test riêng lẻ của `XApiConnector` và `RedditOAuthConnector` vẫn kiểm tra được `res.next_page_token`.
5. **Sửa P0-5 & P0-6 (`governance/live_evaluator.py`, `jobs/scheduler.py`):**
   - Trong `evaluate_live_apps_finops`: khi `days_live >= 30` và `window_days < 30`, nếu doanh thu cửa sổ `window_days` có `paid_orders_count == 0`, gọi thêm kiểm tra doanh thu cửa sổ `30` ngày (`sb_client.fetch_revenue_summary(app_id, window_days=30)`) trước khi kết luận `no_paid_orders_after_30d`, tránh giết nhầm app có đơn trong ngày 1–15.
   - Trong `jobs/scheduler.py`: tách hàm `_scheduled_finops_anomaly_check()` chạy riêng theo lịch **15 phút/lần** (`CronTrigger(minute="*/15")`, chỉ quét `fetch_15m_anomalies` + gửi alert `finops_anomaly` khi PostHog được cấu hình), giữ nguyên `finops_hourly` chạy lúc `:15` cho đánh giá đầy đủ. Cập nhật tập job ID kỳ vọng trong `tests/test_jobs_cli.py` và `tests/test_governance_api_and_mcp.py` để bao gồm `"finops_anomaly_15m"`.
6. **Sửa P0-7 (`collection/alerts.py`):**
   - Khi `watch_slug` được truyền vào nhưng `await repo.get_watch_by_slug(watch_slug)` trả `None`, đặt `watches = []` (không fallback sang `list_watches(active_only=True)`).

---

## 5. Tiêu chí Xác minh (Definition of Done)

| Hạng mục kiểm thử | Lệnh / Cách kiểm | Tiêu chí đạt |
|---|---|---|
| **1. Không hồi quy toàn bộ suite** | `pytest tests/ -m "not live" -q` | 100% test cũ + test mới PASS (0 failed). |
| **2. Backend Fast-Path & P0 Fixes** | `pytest tests/test_dashboard_bootstrap_and_perf.py tests/test_part4_connectors_alerts_api.py tests/test_governance_api_and_mcp.py tests/test_hook_and_seo_exports.py -v` | Xác nhận bootstrap 1-call, Scout 24h cache, job dedup 409, Watch tạo async không block, Deep-Dive trả `html` an toàn, MCP lọc quote đúng theo `cluster_slug`, `Apify` dedup đúng, `collect.py` không lưu `page_token` lùi, FinOps 30d window & lịch 15m, Alerts không quét nhầm watch lạ, `list_latest_finops_snapshots` dùng `$group`. |
| **3. Frontend Logic (Node ESM)** | `pytest tests/test_dashboard_js.py -v` | Kiểm chứng trực tiếp `logic.js`: `scopedAlerts`, `computeCalibrateReadiness` (mở khóa đúng khi đủ 6 mẫu live), `computeWatchStage`, `filterOpportunities`, `buildSparklineData`, đủ 10 `ALERT_KIND`. |
| **4. UI-Kit, Shell & Guides Contract** | `pytest tests/test_ui_kit.py tests/test_dashboard_shell.py tests/test_guides.py -v` | WCAG AA ≥ 4.5:1, không màu tím/chàm, checksum `DESIGN.md` khớp 3 file `ui-kit`, 0 inline `onclick`, đủ 6 màn & 6 guide, mọi endpoint trong guide khớp OpenAPI. |
| **5. Visual & UX QA (Playwright)** | Chụp kiểm tra trên local server (`1440px`, `1024px`, `390px`) | Cả 6 màn hình, Ngăn kéo Chi tiết Cụm, Modal Deep-Dive HTML, Modal Watch/Experiment và Ngăn kéo Hướng dẫn hiển thị sạch: 0 lỗi JS console, 0 overflow ngang, phân cấp 3 giai đoạn rõ ràng. |
