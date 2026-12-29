---
id: weights
title: Trọng số & Hệ thống
summary: Xem 5 trọng số chấm điểm, hiệu chỉnh từ mẫu quyết định thực tế và chạy bảo trì dọn văn bản gốc cũ.
order: 6
---
## Màn này để làm gì

Xem 5 trọng số đang dùng để chấm điểm cơ hội, theo dõi độ sẵn sàng mẫu quyết định theo thời gian thực để hiệu chỉnh trọng số theo khẩu vị của bạn, và chạy bảo trì dọn văn bản gốc (raw text) đã quá hạn lưu trữ.

## Quy trình

1. Gắn nhãn **Approve** / **Reject** ở màn **Cơ hội & Review** và/hoặc ghi bài học **Scale** / **Kill** ở màn **Portfolio FinOps**.
2. Kiểm tra dòng gợi ý bên cạnh nút **Hiệu chỉnh trọng số**: hệ thống tự tổng hợp số mẫu quyết định theo thời gian thực (`Approve` + `Scale` là tích cực; `Reject` + `Kill` là tiêu cực). Nút chỉ bật khi có ≥ 6 mẫu quyết định và đủ cả hai phía.
3. Bấm **Hiệu chỉnh trọng số** để chạy hồi quy logistic; kiểm tra phương pháp và số mẫu đã học (nếu vẫn là `default_prior` thì cần thêm mẫu ở phía còn thiếu).
4. **Bảo trì dữ liệu**: kiểm tra ngưỡng ngày lưu trữ hiện hành (đọc động từ `RAW_TEXT_RETENTION_DAYS`) rồi bấm nút **Dọn raw text** và xác nhận để xoá văn bản gốc quá hạn (số liệu tổng hợp và trích dẫn cụm vẫn được giữ lại).

## Ý nghĩa số liệu

- **Trọng số mặc định (`default_prior`)**: `ODI 35%`, `WTP 20%`, `Tần suất 15%`, `Xu hướng 10%`, `Khả thi 20%`.
- **Mẫu quyết định**: gồm nhãn HITL **Approve** (tích cực, `1x`), **Reject** (tiêu cực, `1x`) và postmortem **Scale** (tích cực, `2x`), **Kill** (tiêu cực, `2x`). Nhãn `Watch` và postmortem `Pivot` không tính vào tập huấn luyện.
- **Điều kiện bật hiệu chỉnh**: cần tổng ≥ 6 mẫu quyết định và có ít nhất 1 mẫu tích cực lẫn 1 mẫu tiêu cực.
- **`logistic_regression`**: trọng số học từ dữ liệu thực tế (pha trộn 60/40 với mặc định), giữ sàn tối thiểu `5%` cho mỗi trục.
- **Thời gian lưu raw text**: đọc động từ biến cấu hình `RAW_TEXT_RETENTION_DAYS` (mặc định 180 ngày nếu không đặt khác); nhãn nút và mô tả bảo trì tự cập nhật theo giá trị này.

## Chi phí & rủi ro

- Hiệu chỉnh trọng số chạy cục bộ, không dùng LLM và không tốn phí; bộ trọng số mới áp dụng từ lần **Phân tích** kế tiếp.
- Dọn raw text **xoá vĩnh viễn** nội dung văn bản gốc quá hạn `RAW_TEXT_RETENTION_DAYS` (không thể hoàn tác), nhưng giữ nguyên số liệu tổng hợp và trích dẫn đã lưu trên cụm.

## Dành cho agent

- `GET /api/reviews/calibration` — trọng số hiệu chỉnh hiện hành
- `POST /api/reviews/calibrate` — chạy hiệu chỉnh trọng số từ nhãn HITL và postmortem
- `POST /api/jobs/cleanup` — lên lịch dọn raw text cũ (`?older_than_days=`)
