---
id: weights
title: Trọng số chấm điểm
summary: Trọng số đang dùng để chấm cơ hội, và hiệu chỉnh lại chúng từ các nhãn Approve/Reject của bạn.
order: 6
---
## Màn này để làm gì

Xem 5 trọng số đang dùng và hiệu chỉnh chúng theo nhãn bạn đã gắn, để điểm phản ánh đúng khẩu vị của bạn hơn.

## Quy trình

1. Gắn nhãn Approve/Reject cho các cơ hội ở màn Cơ hội & Review (cần cả hai loại).
2. Bấm **Calibrate Weights**.
3. Xem phương pháp và số mẫu; nếu vẫn là `default_prior` thì cần thêm nhãn.
4. Bảo trì: **Dọn raw text > 180 ngày** để xoá văn bản gốc cũ (giữ số liệu tổng hợp).

## Ý nghĩa số liệu

- Mặc định (`analysis/calibration.py`): ODI 35%, WTP 20%, tần suất 15%, xu hướng 10%, khả thi 20%.
- **default_prior**: chưa đủ dữ liệu; cần ≥ 6 mẫu quyết định, có cả mẫu tích cực lẫn tiêu cực.
- **logistic_regression**: đã hiệu chỉnh từ dữ liệu; mỗi trọng số tối thiểu 5%.
- Mẫu gồm nhãn **Approve** (tích cực), **Reject** (tiêu cực) và postmortem **scale** / **kill**. Nhãn Watch và postmortem pivot không tính.

## Chi phí & rủi ro

- Calibrate chạy cục bộ, không tốn phí; trọng số mới áp dụng cho lần Analyze sau.
- Dọn raw text **xoá vĩnh viễn** văn bản gốc quá `RAW_TEXT_RETENTION_DAYS` (mặc định 180 ngày).

## Dành cho agent

- `GET /api/reviews/calibration` — trọng số hiện hành
- `POST /api/reviews/calibrate` — hiệu chỉnh lại
- `POST /api/jobs/cleanup` — dọn raw text cũ
