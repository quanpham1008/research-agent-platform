---
id: alerts
title: Cảnh báo & Quota
summary: Cảnh báo cơ hội BUILD, cụm đang tăng, và mức dùng quota của từng connector trong kỳ hiện tại.
order: 3
---
## Màn này để làm gì

Gom các tín hiệu cần chú ý: cơ hội BUILD mới, cụm nỗi đau tăng mạnh, connector sắp hoặc đã hết quota.

## Quy trình

1. Đọc cảnh báo chưa xác nhận ở đầu danh sách.
2. Mở watch tương ứng ở màn Cơ hội & Review để xem chi tiết.
3. Bấm **Ack** để đánh dấu đã xem.
4. Xem bảng quota: connector nào **EXHAUSTED** sẽ bị bỏ qua tới kỳ sau.

## Ý nghĩa số liệu

- Cảnh báo **opportunity_build** chỉ tạo khi cụm là BUILD và điểm ≥ `ALERT_MIN_SCORE` (mặc định 70).
- Cảnh báo quota bật khi dùng ≥ `ALERT_QUOTA_WARN_PCT` (mặc định 90%) quota kỳ.
- **Units Used / Calls**: đơn vị quota và số lời gọi connector trong kỳ.

## Chi phí & rủi ro

- Ack chỉ đổi trạng thái cảnh báo, không tốn phí và không xoá dữ liệu.

## Dành cho agent

- `GET /api/alerts` — danh sách cảnh báo (`?unacknowledged_only=true`, `?limit=`)
- `POST /api/alerts/{alert_id}/ack` — xác nhận đã xem
- `GET /api/quota` — mức dùng quota theo connector
