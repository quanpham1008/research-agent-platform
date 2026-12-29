---
id: opportunities
title: Cơ hội & Review
summary: Duyệt cụm nỗi đau kèm trích dẫn nguyên văn, tiến độ 4 bước, ngăn kéo chi tiết xu hướng và gắn nhãn HITL hiệu chỉnh trọng số.
order: 2
---
## Màn này để làm gì

Giai đoạn 2 của Research Desk: mỗi thẻ là một cụm nỗi đau (pain cluster) gom từ đánh giá, bình luận và bài viết của Watch đang chọn. Bạn theo dõi tiến độ qua thanh 4 bước, lọc/sắp xếp nhanh, đọc trích dẫn nguyên văn, mở ngăn kéo **Chi tiết & Xu hướng**, chạy **Deep-Dive** kèm kiểm định trích dẫn và gắn nhãn `Approve` / `Watch` / `Reject` để hệ thống học khẩu vị của bạn.

## Quy trình

1. Chọn Watch trên thanh đầu; xem **thanh tiến độ 4 bước** (*1. Tạo Watch → 2. Thu thập dữ liệu → 3. Phân tích & Chấm điểm → 4. Duyệt nhãn & Kiểm chứng*) và 4 thẻ KPI tổng quan.
2. Nếu Watch chưa có dữ liệu hoặc chưa phân tích: bấm nút hành động ngay trên thanh tiến độ, hoặc bấm **Thu thập** rồi **Phân tích** trên thanh đầu (trên di động nằm trong menu **Thao tác ▾**).
3. Dùng thanh lọc & sắp xếp theo kết luận (`BUILD` / `REVIEW` / `SKIP`), trạng thái duyệt (`Chưa duyệt`, `Approve`, `Watch`, `Reject`), ô tìm kiếm (tên, slug, từ khóa, trích dẫn) và thứ tự sắp xếp (điểm, tăng trưởng, tác giả, mentions).
4. Đọc điểm, xu hướng, độ tin cậy và tối đa 2 trích dẫn nguyên văn trên thẻ; nhập ghi chú lý do rồi bấm **Approve**, **Watch** hoặc **Reject**.
5. Bấm **Chi tiết & Xu hướng** để mở ngăn kéo trượt ngang xem biểu đồ xu hướng theo tuần, bảng số liệu tuần, 5 thanh điểm thành phần, đầy đủ trích dẫn nguyên văn có liên kết nguồn và từ khóa nổi bật — từ ngăn kéo có thể mở thẳng **Chạy Deep-Dive** hoặc **Tạo thí nghiệm 14 ngày**.
6. Cơ hội đáng làm: bấm **Deep-Dive** để xem bản phân tích định dạng HTML kèm dải kiểm định trích dẫn (có thể chuyển xem Markdown gốc hoặc sao chép `.md`). Gắn đủ mẫu quyết định rồi sang màn **Trọng số & Hệ thống** để hiệu chỉnh.

## Ý nghĩa số liệu

- **Điểm 0–100**: điểm tổng hợp theo trọng số của 5 trục `ODI`, `WTP` (sẵn sàng trả tiền), `Tần suất`, `Xu hướng` và `Khả thi`. Trọng số hiện hành xem ở màn **Trọng số & Hệ thống**.
- **BUILD**: điểm ≥ 62 và độ tin cậy `HIGH` hoặc `MEDIUM`. **REVIEW**: điểm ≥ 45. **SKIP**: các cụm còn lại.
- **rising / steady / declining / emerging / persistent / spike**: trạng thái xu hướng qua các tuần; `tăng` là `%` thay đổi (`growth`); `Nw` là số tuần cụm xuất hiện.
- **tác giả / mentions**: số tác giả duy nhất nói về nỗi đau / tổng số lần nhắc; **Tin cậy (`HIGH` / `MEDIUM` / `LOW`)** phản ánh cỡ mẫu, độ phủ đa nền tảng và tính bền vững.
- **Kiểm định trích dẫn Deep-Dive**: hiển thị số trích dẫn đã xác thực và số trích dẫn bị loại bỏ để hạn chế suy diễn thiếu bằng chứng.

## Chi phí & rủi ro

- **Deep-Dive** gọi LLM qua AI gateway và có thể mất 1–3 phút; nút bị khoá trong lúc chạy.
- **Thu thập** gọi các connector đã bật cho Watch (nguồn mặc định theo thị trường như App Store, Google Play, YouTube, Web qua Tavily/Firecrawl/Serper/SerpApi, V2EX, Hacker News, RSS, cùng Bilibili cho thị trường `cn` khi bật cờ `ENABLE_BILIBILI=true` mà không cần API key; và các nguồn opt-in cần chọn thêm như GitHub, X API, Apify, Reddit khi đã cấu hình khóa) trong giới hạn `MAX_ITEMS_PER_CONNECTOR_RUN` và hạn mức quota kỳ.
- **Phân tích** chạy bước trích xuất LLM khi `LLM_EXTRACT_ENABLED` bật, giới hạn tối đa `LLM_EXTRACT_MAX_ITEMS` (mặc định 150 bản ghi chưa cache mỗi lần chạy) xử lý theo lô `LLM_EXTRACT_BATCH_SIZE` (mặc định 8 bản ghi/lô).
- Gắn nhãn HITL và mở ngăn kéo chi tiết cụm chỉ đọc/ghi cơ sở dữ liệu, không tốn phí LLM.

## Dành cho agent

- `GET /api/dashboard/bootstrap` — tải trạng thái tổng hợp màn hình chính trong một lượt gọi
- `GET /api/watches` — liệt kê watch
- `GET /api/watches/{slug}/opportunities` — cụm cơ hội đã xếp hạng của một watch (`?min_score=&limit=`)
- `GET /api/watches/{slug}/clusters/{cluster_slug}` — chi tiết cụm cơ hội, điểm thành phần, trích dẫn và số liệu theo tuần
- `GET /api/reviews` — các nhãn HITL đã gắn (`?watch=&limit=`)
- `POST /api/reviews` — gắn nhãn `{watch_slug, cluster_slug, label: approve|watch|reject, note}`
- `POST /api/watches/{slug}/deep-dive` — chạy deep-dive `{cluster_slug, use_llm, run_trends}` (trả HTML, Markdown và kiểm định trích dẫn; tốn LLM)
- `POST /api/jobs/collect` — lên lịch thu thập (`?watch=slug`)
- `POST /api/jobs/analyze` — lên lịch phân tích (`?watch=slug`)
