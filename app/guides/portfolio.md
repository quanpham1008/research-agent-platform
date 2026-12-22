---
id: portfolio
title: Portfolio FinOps
summary: Thí nghiệm kiểm chứng 14 ngày, sức khoẻ tài chính của từng app và postmortem Scale/Kill/Pivot.
order: 5
---
## Màn này để làm gì

Theo dõi các app đã dựng từ cơ hội: thí nghiệm 14 ngày có đạt chuẩn không, app nào nên Scale, Re-architect hay Kill, và ghi lại bài học.

## Quy trình

1. **+ New Experiment**: nhập ID, app, segment (B2C/B2B), market và số liệu (visitors, CTA clicks, intent, paid orders).
2. Bấm **Evaluate** trên dòng thí nghiệm để nhận quyết định.
3. **Evaluate FinOps** để chấm sức khoẻ tài chính các app (cần PostHog/Supabase; chưa cấu hình thì ở chế độ thủ công).
4. Khi chốt số phận app: **Postmortem**, chọn scale / kill / pivot, ghi lý do và bài học.

## Ý nghĩa số liệu

- Thí nghiệm (`analysis/validation_gate.py`):
  - Dưới 500 visitors → **validating**.
  - CTR ≥ 10% nhưng intent < 1% → **kill** ngay (tò mò suông).
  - Đạt chuẩn → **go**:
    - B2C: CTR ≥ 15%, intent ≥ 6%, presell ≥ 1% hoặc ≥ 5 đơn trả tiền.
    - B2B: CTR ≥ 8%, intent ≥ 3%, presell ≥ 1.5% hoặc ≥ 3 đơn trả tiền.
  - Hết cửa sổ (mặc định 14 ngày) mà chưa đạt → **kill**.
- FinOps (`governance/finops_evaluator.py`):
  - **KILL**: thí nghiệm kill, hoặc ≥ 30 ngày mà 0 đơn, hoặc override > 35%.
  - **RE-ARCHITECT**: ≥ 30 lần dùng tool, kèm biên lãi < 60%, hoặc override > 25%, hoặc lỗ mà chi phí AI > $5.
  - **SCALE**: ≥ 10 đơn, biên lãi ≥ 65%, override < 20%.
  - Còn lại **VALIDATING**.
- Postmortem scale/kill có trọng số gấp 2 khi hiệu chỉnh trọng số; pivot chỉ để học.

## Chi phí & rủi ro

- Evaluate FinOps gọi PostHog/Supabase (chỉ đọc). Các thao tác khác chỉ ghi cơ sở dữ liệu.
- Quyết định go/kill tạo cảnh báo ở màn Cảnh báo.

## Dành cho agent

- `GET /api/governance/experiments` — danh sách thí nghiệm
- `POST /api/governance/experiments` — tạo/cập nhật thí nghiệm
- `POST /api/governance/experiments/{experiment_id}/evaluate` — chấm thí nghiệm
- `GET /api/governance/finops` — snapshot FinOps mới nhất
- `POST /api/governance/finops/evaluate` — chấm FinOps
- `GET /api/governance/postmortems` — danh sách postmortem
- `POST /api/governance/postmortems` — ghi postmortem
