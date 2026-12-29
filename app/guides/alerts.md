---
id: alerts
title: Cảnh báo & Quota
summary: Theo dõi 10 loại cảnh báo nghiên cứu, kiểm chứng, FinOps và thanh tiến độ sử dụng quota theo từng connector.
order: 5
---
## Màn này để làm gì

Tập trung 10 loại cảnh báo quan trọng của nền tảng (cơ hội nghiên cứu, sức khoẻ connector/quota, quyết định kiểm chứng và giám sát FinOps) cùng bảng thanh tiến độ sử dụng quota trong kỳ hiện tại của từng connector.

## Quy trình

1. Xem bảng **Quota theo kỳ hiện tại** ở đầu màn: thanh tiến độ thể hiện phần trăm hạn mức đã dùng; connector báo **Hết quota** sẽ bị bỏ qua tới kỳ sau.
2. Chọn bộ lọc phạm vi (**Watch đang chọn** — gồm cả cảnh báo cấp *Hệ thống* — hoặc **Tất cả watch**) và trạng thái (**Chưa xem** hoặc **Tất cả**).
3. Đọc cảnh báo chưa xem (luôn xếp trên cùng), mở màn tương ứng để xử lý rồi bấm **Đánh dấu đã xem**.
4. Danh sách hiện mỗi lần 20 cảnh báo; bấm **Xem thêm** để tải tiếp các cảnh báo cũ hơn.

## Ý nghĩa số liệu

- **10 loại cảnh báo**:
  - **Cơ hội BUILD** (`opportunity_build`): cụm là `BUILD` và điểm ≥ `ALERT_MIN_SCORE` (mặc định 70).
  - **Cụm đang tăng** (`cluster_rising`): cụm có xu hướng `rising` và tăng trưởng ≥ 25%.
  - **Connector tạm dừng** (`connector_paused`): cursor lỗi liên tiếp và tạm dừng đến hết thời gian chờ.
  - **Sắp hết quota** (`quota_warning`): mức dùng chạm ≥ `ALERT_QUOTA_WARN_PCT` (mặc định 90%) hạn mức kỳ hoặc connector đã cạn quota.
  - **Hết quota** (`quota_exhausted`): trạng thái cảnh báo khi connector đã dùng hết 100% hạn mức kỳ hiện tại.
  - **Bất thường chi phí AI** (`finops_anomaly`): bộ ngắt mạch 15 phút / 1 giờ khi chi phí vượt ngưỡng (`FINOPS_ANOMALY_USER_USD_15M` mặc định `$0.50`, hoặc `FINOPS_ANOMALY_APP_USD_1H` mặc định `$10`).
  - **Vi phạm biên lãi** (`finops_margin_breach`): app có doanh thu ròng > 0 nhưng biên lãi gộp < 60%.
  - **Tỷ lệ sửa AI cao** (`finops_override_breach`): tỷ lệ người dùng sửa lại kết quả AI vượt quá 35%.
  - **Quyết định kiểm chứng** (`validation_decision`): thí nghiệm 14 ngày chuyển sang `GO` hoặc `KILL`.
  - **Tổng hợp tuần Studio** (`studio_weekly_digest`): bản tin tổng hợp hàng tuần về danh mục ứng dụng FinOps.
- **Thanh tiến độ Quota**: hiển thị đơn vị đã dùng / hạn mức (hoặc *không giới hạn cứng*), số lượt gọi và trạng thái **Ổn định** (< 80%), **Gần chạm trần** (≥ 80%), **Hết quota** (100% hoặc đã cạn).

## Chi phí & rủi ro

- Xem cảnh báo và bấm **Đánh dấu đã xem** chỉ cập nhật trạng thái trong cơ sở dữ liệu, không tốn phí và không xoá dữ liệu.
- Cảnh báo được chống trùng theo `alert_key` (theo tuần, ngày hoặc khung 15 phút) nên không gửi lặp; nếu cấu hình `ALERT_WEBHOOK_URL` hoặc Telegram, cảnh báo mới sẽ tự động chuyển tiếp.

## Dành cho agent

- `GET /api/alerts` — danh sách cảnh báo (`?watch=&unacknowledged_only=true&limit=50`)
- `POST /api/alerts/{alert_id}/ack` — xác nhận đã xem
- `GET /api/quota` — mức dùng quota kỳ hiện tại theo connector
