# Design Spec: Thiết kế lại dashboard và thêm Hướng dẫn (research-agent-platform)

- **Ngày:** 2026-12-22
- **Repo:** `/home/quanpv/project/research-agent-platform` (nhánh `feat/railway-deploy`)
- **Spec song song:** `/home/quanpv/project/seo-growth-engine/docs/superpowers/specs/2026-12-22-dashboard-redesign-design.md`. Dùng chung ui-kit và hệ thống hướng dẫn; repo này là bản gốc của ui-kit.
- **Trạng thái:** đã duyệt thiết kế qua hội thoại (brainstorm có trình duyệt phụ); chờ duyệt spec.

## 1. Mục tiêu và người dùng

- **Người dùng hiện tại:** chủ hệ thống. Quay lại dashboard mỗi 3–7 ngày để chạy batch, đọc kết quả, gắn nhãn HITL.
- **Người dùng tương lai:** một agent điều phối kiểu Hermes vận hành toàn bộ hệ thống qua API/MCP.
- **Thành công khi:**
  1. Dashboard đẹp và dễ đọc hơn, cùng phong cách với seo-growth-engine.
  2. Màn nào cũng có nút **"? Hướng dẫn"**, mở ra quy trình, ý nghĩa số liệu và cảnh báo chi phí của đúng màn đó.
  3. Agent đọc được cùng nội dung hướng dẫn qua `GET /api/guides/{id}` và tool MCP `get_operating_guide`.
  4. Không mất tính năng nào đang có. Mọi test hiện có vẫn đạt.

## 2. Quyết định đã chốt

| Chủ đề | Quyết định |
|---|---|
| Phong cách | **B, sáng và yên tĩnh**: nền giấy kem, xanh rêu, thẻ trắng bo tròn; chữ Be Vietnam Pro, số liệu JetBrains Mono |
| Bố cục | **A, điều hướng bên trái**: các màn xếp dọc bên trái; chọn watch bằng menu thả xuống trên thanh đầu; mỗi màn có tiêu đề + mô tả 1 dòng + nút Hướng dẫn cùng vị trí |
| Hướng dẫn | **Ngăn kéo bên phải**, khoảng 420px, vẫn thấy dữ liệu phía sau |
| Kiến trúc | Làm ngay trong repo (HTML/JS thuần do FastAPI phục vụ); ui-kit dùng chung được copy sang seo; không thêm build tool |
| Chất lượng | Dùng công cụ của landing-page-platform: `contrast-check.mjs`, luật chống AI slop, agent `design-reviewer` chấm trên ảnh thật |

## 3. Hệ thống thiết kế (ui-kit)

Đặt tại `app/static/ui-kit/`, do FastAPI phục vụ ở `/static/ui-kit/...` (vẫn nằm sau Cloudflare Access).

- **`tokens.css`:** biến CSS cho màu, chữ, bo góc, khoảng cách, đổ bóng.
  - Tên biến theo đúng quy ước của `contrast-check.mjs`.
  - Nền `--bg #f7f5f0`, bề mặt `--surface #ffffff`, bề mặt phụ `--surface-subtle #f1eee6`, viền `--border #e2ddd2`.
  - Chữ `--ink #1f2a2b`, chữ phụ `--ink-muted #5f6a68`.
  - Màu nhấn `--accent #1f6f5c`, chữ trên nền nhấn `--accent-fg #ffffff`, chữ màu nhấn `--accent-ink #1f6f5c`, nền nhấn nhạt `--accent-soft #e4efe9`.
  - Màu trạng thái, kèm nền nhạt:
    - BUILD/OK `--ok #1f6f5c` trên `#e4efe9`
    - REVIEW/cảnh báo `--warn #8a4f12` trên `#f6ead9`
    - SKIP/lỗi `--danger #a3352b` trên `#f8e3e0`
    - thông tin `--info #2b5f8a` trên `#e2edf6`
  - Đã đo trước bằng `contrastRatio` của landing-page-platform:
    - ink trên bg 13.53;
    - ink-muted trên bg 5.14, trên surface 5.60, trên surface-subtle 4.83;
    - accent trên bg 5.53;
    - accent-fg trên accent 6.02;
    - các cặp trạng thái 5.11–5.69.
  - Mọi cặp chữ/nền phải đạt ≥ 4.5:1 (chữ lớn ≥ 3:1). Không dùng `#6b7472` vì chỉ đạt 4.41 trên bg.
- **`components.css`:** khung ứng dụng (thanh đầu, điều hướng trái, vùng nội dung), tiêu đề màn, thẻ KPI, thẻ nội dung, nút (chính / viền / nhỏ / đang bận), pill trạng thái, bảng, form, toast, modal, thanh báo lỗi, ngăn kéo hướng dẫn; responsive tới 390px (điều hướng trái thu thành thanh cuộn ngang ở màn hẹp).
- **`guide-drawer.js`:** component JS thuần, không phụ thuộc thư viện.
  - API: `GuideDrawer.open(id)`, `GuideDrawer.close()`, `GuideDrawer.attach({ getCurrentScreen })`.
  - Lấy nội dung từ `GET /api/guides/{id}` và cache theo id trong phiên.
  - Đóng bằng Esc hoặc bấm ra ngoài. Phím `?` mở hướng dẫn của màn hiện tại, trừ khi đang gõ trong input hoặc textarea.
  - Giữ focus trong ngăn kéo khi đang mở, trả focus về nút đã mở khi đóng.
  - Có `role="dialog"` và `aria-labelledby`.
  - Cuối ngăn kéo có liên kết "Tất cả hướng dẫn", hiện danh sách từ `GET /api/guides`.
  - Lỗi tải thì hiện thông báo ngay trong ngăn kéo, không làm vỡ trang.
- **Font:** Be Vietnam Pro và JetBrains Mono nạp từ Google Fonts, có font hệ thống dự phòng. Trang vẫn dùng được nếu không tải được font.
- **`DESIGN.md`** ở gốc repo: bảng màu và kết quả tương phản, thang chữ, khoảng cách, quy tắc pill trạng thái, luật chống AI slop áp dụng, và **checksum SHA-256** của 3 file ui-kit. Test so checksum này với file thật; seo dùng cùng checksum để phát hiện lệch.

## 4. Bố cục dashboard

- **Thanh đầu:** tên "Research Desk"; menu thả xuống chọn watch (thay danh sách watch ở thanh bên cũ); nút `+ Watch`, `Chạy Collect`, `Chạy Analyze` (nút chính), `Làm mới`.
- **Điều hướng trái**, nhóm "Màn hình":
  1. Cơ hội & Review: `opportunities`
  2. Báo cáo Discovery: `report`
  3. Cảnh báo & Quota: `alerts`
  4. Niche Scout & Jobs: `scout`
  5. Portfolio FinOps: `portfolio`
- **Điều hướng trái**, nhóm "Hệ thống":
  6. Trọng số chấm điểm: `weights`. Tách hộp trọng số và nút Calibrate khỏi thanh bên cũ; chứa thêm nút "Dọn raw text > 180 ngày".
- **Đầu mỗi màn:** tiêu đề; mô tả 1 dòng lấy từ `summary` của file hướng dẫn tương ứng (một nguồn); nút **"? Hướng dẫn"** bên phải.
- **Hàng KPI** (4 thẻ) giữ nguyên nội dung hiện tại, chỉ hiện ở màn Cơ hội & Review.
- **Màn hình được ghi trên URL** (`#opportunities`...), nên tải lại vẫn ở đúng màn.
- **Giữ nguyên hành vi đã có:**
  - `Promise.allSettled` theo từng nguồn, thanh báo lỗi, `fetch` có timeout;
  - khoá nút trong lúc chạy (`withBusy`);
  - xử lý click tập trung qua `data-action`, không có `onclick` chèn giá trị động;
  - giữ ghi chú đang gõ dở; bỏ qua kết quả cũ khi đổi watch nhanh;
  - Esc đóng modal.
  - Giữ nguyên mọi lời gọi API hiện có.

## 5. Hướng dẫn: nội dung, API, MCP

### 5.1 File nội dung

- `app/guides/<id>.md`, với `id` ∈ {`opportunities`, `report`, `alerts`, `scout`, `portfolio`, `weights`}.
- Phần đầu file (front matter YAML): `id`, `title`, `summary` (1 câu, ≤ 140 ký tự), `order` (số).
- Thân file có đúng 5 mục `##` theo thứ tự:
  1. `## Màn này để làm gì`
  2. `## Quy trình`: danh sách có số thứ tự.
  3. `## Ý nghĩa số liệu`
  4. `## Chi phí & rủi ro`
  5. `## Dành cho agent`: mỗi dòng có dạng `` - `METHOD /path` — tác dụng ``.
- **Nội dung phải khớp code**, không bịa số. Ví dụ:
  - BUILD khi điểm ≥ 62 và độ tin cậy HIGH/MEDIUM; REVIEW khi ≥ 45; còn lại SKIP (`analysis/scoring.py`).
  - Trọng số mặc định đọc từ `DEFAULT_SCORING_WEIGHTS`.
  - Ghi rõ nút nào gọi LLM (Deep-Dive, Analyze có LLM extract) và nút nào có thể gọi API cào dữ liệu trả phí (Collect, Scout).

### 5.2 Module và API

- `app/guides.py`:
  - `load_guides(dir) -> dict[str, Guide]`: đọc mọi file `.md`, tách front matter, kiểm cấu trúc (đủ 5 mục đúng thứ tự, đủ trường), lỗi thì báo rõ tên file.
  - `render_html(markdown) -> str` dùng `markdown-it-py` preset `commonmark` với `html=False`, nên HTML thô trong file bị escape.
  - `agent_endpoints(guide) -> list[tuple[method, path]]` tách các dòng trong mục "Dành cho agent".
- `app/api/guides.py`:
  - `GET /api/guides` trả `[{id, title, summary, order}]`, sắp theo `order`.
  - `GET /api/guides/{id}` trả `{id, title, summary, order, markdown, html}`; trả 404 với id không tồn tại.
  - Đọc file một lần lúc khởi động.
- **Dependency mới:** `markdown-it-py>=3.0`; `pyyaml` khai báo rõ (hiện đã được cài gián tiếp).

### 5.3 MCP

Thêm tool chỉ-đọc `get_operating_guide(screen: str | None = None)` vào `mcp_server/server.py`:
- không có tham số: trả danh sách hướng dẫn;
- có tham số: trả markdown của màn đó;
- màn không tồn tại: trả lỗi, kèm danh sách id hợp lệ.

## 6. Kiểm tra

- **pytest (mới):**
  1. `load_guides` từ chối file thiếu mục, sai thứ tự hoặc thiếu trường.
  2. `render_html` escape thẻ `<script>`.
  3. API danh sách / chi tiết / 404.
  4. Đủ hướng dẫn: tập id trùng khít tập `data-screen` trong `dashboard.html`.
  5. Mọi `METHOD /path` trong mục "Dành cho agent" khớp một route có thật (so theo template đường dẫn của FastAPI).
  6. Checksum ui-kit trong `DESIGN.md` khớp file.
  7. Tool MCP trả đúng hướng dẫn.
- **pytest (hiện có):** toàn bộ phải đạt.
- **Độ tương phản:** chạy `node ~/project/landing-page-platform/scripts/harness/contrast-check.mjs` (hoặc script tương đương nếu nó yêu cầu cấu trúc site Astro) trên các cặp màu khai báo trong `DESIGN.md`. Phải đạt hết.
- **Chống AI slop:** đối chiếu thủ công theo Tier 0–2 của landing-page-platform. Không tông tím/xanh tím, không gradient tím-xanh, không icon emoji, không chữ nút chung chung (Submit / Click here / Learn more), không bịa số.
- **Chấm điểm độc lập:**
  - Playwright chụp từng màn (6 màn + ngăn kéo đang mở) ở 1440, 1024 và 390px, dùng dữ liệu thật trên máy (MongoDB local).
  - Agent `design-reviewer` (từ `~/project/landing-page-platform/.claude/agents/design-reviewer.md`, chỉ đọc) chấm từng trục.
  - Yêu cầu ≥ 8/10 ở mọi trục, không có lỗi nặng. Chưa đạt thì sửa và chụp lại.

## 7. Triển khai

1. Làm xong và qua kiểm tra trên máy.
2. Gửi ảnh chụp để chủ hệ thống duyệt.
3. `railway up -s research-agent-platform`.
4. Kiểm tra qua `https://research.noxalpha.com/ui` (Access) và gọi thẳng origin vẫn bị 403.

## 8. Ngoài phạm vi

Chế độ tối, đa ngôn ngữ, viết lại bằng framework, thay đổi API nghiệp vụ, scheduler.
