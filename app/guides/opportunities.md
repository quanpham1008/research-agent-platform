---
id: opportunities
title: Cơ hội & Review
summary: Duyệt từng cụm nỗi đau người dùng của watch đang chọn; nhãn của bạn dùng để hiệu chỉnh trọng số chấm điểm.
order: 1
---
## Màn này để làm gì

Mỗi thẻ là một cụm nỗi đau (pain cluster) gom từ review, bình luận và bài viết của watch đang chọn. Bạn đọc điểm, xu hướng và bằng chứng, rồi gắn nhãn Approve / Watch / Reject để hệ thống học khẩu vị của bạn.

## Quy trình

1. Chọn watch ở ô trên cùng.
2. Nếu chưa có thẻ nào: bấm **Chạy Collect**, chờ xong rồi bấm **Chạy Analyze** (trên thanh trên cùng; trên điện thoại nằm trong menu **Thao tác**).
3. Đọc từ trên xuống (đã xếp theo điểm): điểm, nhãn BUILD/REVIEW/SKIP, xu hướng, số tác giả, nền tảng.
4. Ghi chú lý do vào ô ghi chú, rồi bấm **Approve**, **Watch** hoặc **Reject**.
5. Cơ hội đáng làm: bấm **Deep-Dive** để có bản phân tích kèm trích dẫn đã kiểm.
6. Gắn đủ nhãn rồi sang màn **Trọng số chấm điểm** để hiệu chỉnh.

## Ý nghĩa số liệu

- **Điểm 0–100**: tổng hợp có trọng số của ODI, WTP (sẵn sàng trả tiền), tần suất, xu hướng, khả thi. Trọng số hiện hành xem ở màn Trọng số.
- **BUILD**: điểm ≥ 62 và độ tin cậy HIGH hoặc MEDIUM. **REVIEW**: điểm ≥ 45. **SKIP**: còn lại.
- **rising / steady / declining / emerging / persistent**: trạng thái xu hướng qua các tuần; `growth` là % thay đổi; `Nw` là số tuần cụm còn xuất hiện.
- **tác giả / mentions**: số người khác nhau đã nói về nỗi đau / tổng số lần nhắc.

## Chi phí & rủi ro

- **Deep-Dive** gọi LLM qua AI gateway (dùng quota key miễn phí) và có thể tốn vài chục giây; nút bị khoá trong lúc chạy.
- **Chạy Collect** có thể gọi các API thu thập trả phí đã cấu hình (Apify, Firecrawl, BrightData, …) trong giới hạn mỗi lần chạy.
- **Chạy Analyze** có bước trích xuất bằng LLM khi `LLM_EXTRACT_ENABLED` bật (tối đa `MAX_LLM_CALLS_PER_RUN`, mặc định 40).
- Gắn nhãn chỉ ghi vào cơ sở dữ liệu, không tốn phí.

## Dành cho agent

- `GET /api/watches` — liệt kê watch
- `GET /api/watches/{slug}/opportunities` — cụm cơ hội đã xếp hạng của một watch
- `GET /api/reviews` — các nhãn HITL đã gắn
- `POST /api/reviews` — gắn nhãn `{watch_slug, cluster_slug, label: approve|watch|reject, note}`
- `POST /api/watches/{slug}/deep-dive` — chạy deep-dive `{cluster_slug, use_llm, run_trends}` (tốn LLM)
- `POST /api/jobs/collect` — lên lịch thu thập (`?watch=slug`)
- `POST /api/jobs/analyze` — lên lịch phân tích (`?watch=slug`)
