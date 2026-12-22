---
id: scout
title: Niche Scout & Jobs
summary: Quét nhanh độ bất mãn trên App Store kết hợp Google Trends để tìm ngách mới, và xem lịch sử các job đã chạy.
order: 4
---
## Màn này để làm gì

Tìm ngách mới trước khi tạo watch, và theo dõi các job Collect/Analyze/Cleanup đã chạy (thành công hay lỗi).

## Quy trình

1. Bấm **Chạy Blue-Ocean Micro-Niche Scout** (ngách nhỏ, ít cạnh tranh) hoặc **Chạy Broad Top-5 Scout**.
2. Chờ khoảng 10–20 giây; bảng xếp hạng ngách hiện ra với điểm, số app và % bất mãn.
3. Ngách đáng theo dõi: tạo watch mới bằng nút **+ Watch** trên thanh đầu.
4. Xem bảng **Lịch sử job**: job lỗi hiện cột Lỗi; job chạy quá 2 giờ được đánh dấu **kẹt?**.

## Ý nghĩa số liệu

- **% bất mãn**: tỉ lệ review không hài lòng trong các app tìm được của ngách.
- **Số app**: số app khớp ngách. **Điểm**: điểm xếp hạng ngách của scout.
- **Trạng thái** job: xong, lỗi, đang chạy, hoặc **kẹt?** khi chạy quá 2 giờ.

## Chi phí & rủi ro

- Scout gọi App Store và Google Trends; không dùng LLM. Bị khoá trong lúc chạy để tránh gọi trùng.

## Dành cho agent

- `POST /api/jobs/scout` — chạy scout (`?mode=blue-ocean|broad`)
- `GET /api/jobs` — lịch sử job (`?limit=`)
- `POST /api/watches` — tạo watch mới
