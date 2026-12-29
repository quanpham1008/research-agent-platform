---
id: report
title: Báo cáo Discovery
summary: "Báo cáo tổng hợp gần nhất của watch có mục lục tự động, nút tải file .md và 3 trạng thái tải rõ ràng."
order: 3
---
## Màn này để làm gì

Đọc báo cáo Markdown (được dựng sẵn thành HTML an toàn) mà bước **Phân tích** tạo cho Watch đang chọn: độ phủ dữ liệu, phân khúc người dùng, đối thủ, nỗi đau chính và bảng xếp hạng cơ hội.

## Quy trình

1. Chọn Watch trên thanh đầu; màn hình hiển thị rõ 3 trạng thái: **đang tải** (khung skeleton), **chưa có báo cáo** (kèm nút **Chạy Phân tích ngay**), hoặc **lỗi tải** (kèm nút **Thử lại**).
2. Đọc thanh thông tin đầu báo cáo: thời điểm tạo, chế độ trích xuất và số bản ghi / tín hiệu nỗi đau / cơ hội.
3. Dùng **mục lục tự động** (các nút chip nhảy nhanh sinh từ tiêu đề `h2`) để đi thẳng tới từng phần nội dung.
4. Bấm **Tải file .md** để lưu bản Markdown gốc (`discovery-<slug>.md`) về máy khi cần chia sẻ hoặc lưu trữ.
5. Nếu báo cáo đã cũ sau khi thu thêm dữ liệu: bấm **Phân tích** trên thanh đầu rồi quay lại màn này.

## Ý nghĩa số liệu

- **Chế độ trích xuất**: `heuristic_lexicon` (hoặc `deterministic`) là trích xuất tất định theo từ điển; chế độ có LLM chỉ xuất hiện khi bước trích xuất LLM chạy thành công.
- **bản ghi**: tổng bản ghi trong kho của Watch. **tín hiệu nỗi đau**: số tín hiệu giữ lại sau lọc. **cơ hội**: số cụm cơ hội đã xếp hạng.

## Chi phí & rủi ro

- Xem báo cáo và tải file `.md` là thao tác chỉ đọc, không tốn phí.
- HTML hiển thị được làm sạch từ máy chủ (thoát mã HTML thô, tắt tải ảnh từ xa và bảo vệ liên kết ngoài).
- Tạo mới hoặc làm mới báo cáo cần **Phân tích** (có thể gọi LLM khi `LLM_EXTRACT_ENABLED` bật; xem màn **Cơ hội & Review**).

## Dành cho agent

- `GET /api/watches/{slug}/report` — báo cáo Markdown và HTML mới nhất của watch
- `POST /api/jobs/analyze` — tạo lại báo cáo (`?watch=slug`)
