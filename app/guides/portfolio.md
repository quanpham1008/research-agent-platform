---
id: portfolio
title: Portfolio FinOps
summary: Thí nghiệm kiểm chứng 14 ngày, đánh giá sức khoẻ FinOps (tự động hoặc nhập thủ công) và postmortem Scale/Kill/Pivot.
order: 4
---
## Màn này để làm gì

Giai đoạn 3 của Research Desk: theo dõi các sản phẩm thử nghiệm từ cơ hội — chấm thí nghiệm kiểm chứng 14 ngày, đánh giá sức khoẻ tài chính FinOps (qua PostHog/Supabase hoặc nhập số liệu thủ công), và ghi nhận postmortem `Scale` / `Kill` / `Pivot` để hồi tiếp vào trọng số chấm điểm.

## Quy trình

1. **+ Tạo thí nghiệm** (hoặc tạo nhanh từ ngăn kéo **Chi tiết & Xu hướng**): chọn **Watch** và **Cụm cơ hội** từ danh sách thả xuống động (có tuỳ chọn *Nhập thủ công...*), điền mã thí nghiệm, mã ứng dụng, phân khúc (`B2C`/`B2B`), thị trường (`VN`/`Global`), cửa sổ kiểm chứng và số liệu (visitors, CTA, ý định mua, đơn trả tiền, doanh thu). Dùng **Sửa số liệu** để cập nhật tiến độ.
2. Bấm **Đánh giá** trên dòng thí nghiệm để chấm trạng thái `VALIDATING` / `GO` / `KILL`; thanh tiến độ hiển thị mức đạt mốc mẫu tối thiểu 500 lượt truy cập duy nhất.
3. **Sức khoẻ tài chính (FinOps)**:
   - Khi đã kết nối PostHog/Supabase (chỉ đọc): bấm **Đánh giá FinOps** để kéo telemetry và cập nhật snapshot.
   - Khi chưa kết nối PostHog/Supabase: bấm **Nhập số liệu thủ công** để nhập số ngày đã chạy, đơn trả tiền, doanh thu ròng, phí cổng thanh toán, chi phí AI, hạ tầng cố định, lượt dùng công cụ, lượt chấp nhận/sửa kết quả AI, chia sẻ và TFVC trung vị rồi chấm ngay.
4. **Ghi bài học (Postmortem)**: bấm **+ Ghi bài học** (hoặc nút **Ghi bài học** trên dòng thí nghiệm để điền sẵn Watch/Cluster/App ID), chọn `Scale`, `Kill` hoặc `Pivot`, ghi lý do chính và bài học rút ra.

## Ý nghĩa số liệu

- **Thí nghiệm kiểm chứng (mặc định 14 ngày, tối thiểu 500 visitors)**:
  - Dưới 500 lượt truy cập duy nhất → **VALIDATING**.
  - `CTR ≥ 10%` nhưng `ý định < 1%` → **KILL** ngay (tò mò suông).
  - Đạt chuẩn → **GO**:
    - **B2C**: `CTR ≥ 15%`, `ý định ≥ 6%`, và (`presell ≥ 1%` hoặc `≥ 5 đơn trả tiền`).
    - **B2B**: `CTR ≥ 8%`, `ý định ≥ 3%`, và (`presell ≥ 1.5%` hoặc `≥ 3 đơn trả tiền`).
  - Hết cửa sổ kiểm chứng (mặc định 14 ngày) mà chưa đạt → **KILL**; còn trong cửa sổ thì giữ **VALIDATING**.
- **Phân loại FinOps (theo thứ tự ưu tiên)**:
  - **KILL**: thí nghiệm liên kết đã `kill`, HOẶC (`≥ 30 ngày` và `0 đơn trả tiền` khi có dữ liệu doanh thu), HOẶC (`≥ 30 ngày` và `tỷ lệ sửa AI (override) > 35%`).
  - **RE-ARCHITECT**: `≥ 30 lượt hoàn thành công cụ` VÀ một trong các điều kiện: (`biên lãi gộp < 60%` khi doanh thu ròng > 0), HOẶC `tỷ lệ sửa AI (override) > 25%`, HOẶC (`doanh thu ròng ≤ 0` mà `chi phí AI > $5`).
  - **SCALE**: có dữ liệu doanh thu, thí nghiệm đạt `go` (hoặc không có thí nghiệm đang chờ), `≥ 10 đơn trả tiền`, `biên lãi gộp ≥ 65%`, và `tỷ lệ sửa AI (override) < 20%`.
  - Còn lại → **VALIDATING**.
- **Chỉ số vận hành**: **TFVC** là thời gian trung vị đạt giá trị đầu tiên (giây); **CPAO** là chi phí AI trên mỗi kết quả AI được chấp nhận (USD); **Tỷ lệ chia sẻ** là lượt chia sẻ/xuất trên tổng lượt hoàn thành công cụ.
- **Postmortem**: `scale` và `kill` có trọng số gấp 2 (`2x`) khi hiệu chỉnh trọng số; `pivot` chỉ lưu để học.

## Chi phí & rủi ro

- Đánh giá FinOps trực tiếp gọi PostHog/Supabase ở chế độ chỉ đọc; nhập thủ công, cập nhật thí nghiệm và ghi postmortem chỉ ghi cơ sở dữ liệu cục bộ.
- Quyết định `GO`/`KILL` của thí nghiệm và vi phạm biên lãi gộp (< 60%) hoặc tỷ lệ sửa AI (> 35%) sẽ tự tạo cảnh báo ở màn **Cảnh báo & Quota**.

## Dành cho agent

- `GET /api/governance/experiments` — danh sách thí nghiệm (`?status=&app_id=&watch_slug=&limit=`)
- `POST /api/governance/experiments` — tạo/cập nhật thí nghiệm
- `POST /api/governance/experiments/{experiment_id}/evaluate` — chấm thí nghiệm (`?min_visitors=500`)
- `GET /api/governance/finops` — trạng thái kết nối và snapshot FinOps mới nhất (`?limit=20`)
- `POST /api/governance/finops/evaluate` — chấm FinOps trực tiếp hoặc qua payload `metrics` thủ công
- `GET /api/governance/postmortems` — danh sách postmortem (`?app_id=&outcome=&watch_slug=&limit=`)
- `POST /api/governance/postmortems` — ghi postmortem
