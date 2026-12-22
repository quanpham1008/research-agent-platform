---
id: report
title: Báo cáo Discovery
summary: "Báo cáo tổng hợp gần nhất của watch: độ phủ dữ liệu, phân khúc người dùng, nỗi đau và cơ hội."
order: 2
---
## Màn này để làm gì

Đọc báo cáo Markdown mà bước Analyze tạo cho watch đang chọn: nguồn dữ liệu đã thu, phân khúc người dùng, nỗi đau chính và danh sách cơ hội.

## Quy trình

1. Chọn watch ở ô trên cùng.
2. Đọc dòng đầu: thời điểm tạo, chế độ trích xuất, số item / pain / cơ hội.
3. Nếu báo cáo cũ hoặc chưa có: bấm **Chạy Analyze** rồi mở lại màn này.

## Ý nghĩa số liệu

- **Chế độ trích xuất**: `heuristic_lexicon` là trích xuất tất định theo từ điển; chế độ có LLM chỉ xuất hiện khi bước trích xuất LLM chạy thành công.
- **Items**: tổng bản ghi trong kho của watch. **Pains**: tín hiệu nỗi đau sau lọc. **Opps**: số cụm cơ hội.

## Chi phí & rủi ro

- Chỉ đọc, không tốn phí. Tạo lại báo cáo cần **Chạy Analyze** (xem màn Cơ hội & Review).

## Dành cho agent

- `GET /api/watches/{slug}/report` — báo cáo Markdown mới nhất của watch
- `POST /api/jobs/analyze` — tạo lại báo cáo (`?watch=slug`)
