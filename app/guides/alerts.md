---
id: alerts
title: Cảnh báo & Quota
summary: Cảnh báo cơ hội BUILD, cụm đang tăng, và mức dùng quota của từng connector trong kỳ hiện tại.
order: 3
---
## Màn này để làm gì

Gom các tín hiệu cần chú ý: cơ hội BUILD mới, cụm nỗi đau tăng mạnh, connector sắp hoặc đã hết quota.

## Quy trình

1. Xem bảng quota ở đầu màn: connector nào **Hết quota** sẽ bị bỏ qua tới kỳ sau.
2. Đọc cảnh báo của watch đang chọn (chuyển sang **Tất cả watch** để xem mọi watch); cảnh báo chưa xem nằm trên cùng.
3. Mở màn Cơ hội & Review để xem chi tiết cụm, rồi bấm **Đánh dấu đã xem**.
4. Danh sách hiện 10 cảnh báo mỗi lần; bấm **Xem thêm** để tải tiếp.

## Ý nghĩa số liệu

- Cảnh báo **Cơ hội BUILD** chỉ tạo khi cụm là BUILD và điểm ≥ `ALERT_MIN_SCORE` (mặc định 70).
- Cảnh báo quota bật khi dùng ≥ `ALERT_QUOTA_WARN_PCT` (mặc định 90%) quota kỳ.
- **Đơn vị đã dùng / Lượt gọi**: đơn vị quota và số lời gọi connector trong kỳ.

## Chi phí & rủi ro

- Đánh dấu đã xem chỉ đổi trạng thái cảnh báo, không tốn phí và không xoá dữ liệu.

## Dành cho agent

- `GET /api/alerts` — danh sách cảnh báo (`?unacknowledged_only=true`, `?limit=`)
- `POST /api/alerts/{alert_id}/ack` — xác nhận đã xem
- `GET /api/quota` — mức dùng quota theo connector
