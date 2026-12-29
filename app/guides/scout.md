---
id: scout
title: Khám phá & Watch
summary: Quản lý Watch theo dõi ngách, quét cơ hội mới qua Niche Scout (cache 24h) và theo dõi lịch sử các job đã chạy.
order: 1
---
## Màn này để làm gì

Giai đoạn 1 của Research Desk gồm 3 phân mục để quản lý toàn bộ Watch đang theo dõi (tạo, sửa, tạm dừng/bật lại), quét nhanh ngách tiềm năng bằng Niche Scout trên App Store kết hợp Google Trends, và theo dõi lịch sử các job `collect` / `analyze` / `cleanup` / `deep_dive`.

## Quy trình

1. **Quản lý Watch**: xem danh sách Watch, thị trường, số nguồn bật, trạng thái mở rộng từ khóa và số cụm cơ hội/BUILD; bấm **+ Tạo Watch mới** để cấu hình ngách mới, hoặc bấm **Xem cơ hội**, **Sửa**, **Tạm dừng / Bật lại** ngay trên từng dòng.
2. **Tìm ngách (Niche Scout)**: chọn **Quét Blue-Ocean (8 ngách nhỏ)** (ngách ít cạnh tranh) hoặc **Quét Broad Top-5**. Kết quả được lưu cache 24 giờ và có nút **Quét lại trực tiếp** khi cần làm mới; bấm **+ Tạo Watch** 1-click trên một ngách để mở biểu mẫu đã điền sẵn tên, slug, mô tả và từ khóa.
3. **Lịch sử Job**: lọc theo loại job (`Tất cả`, `collect`, `analyze`, `cleanup`, `deep_dive`), xem trạng thái, số bản ghi lấy được / bản ghi mới, thời lượng và cột lỗi (nếu có). Khi có job đang chạy, thanh đầu hiển thị trạng thái trực tiếp và tự làm mới bảng khi hoàn tất.

## Ý nghĩa số liệu

- **Từ khóa (`Đã mở rộng` / `Chờ mở rộng`)**: khi tạo Watch và bật LLM, hệ thống tự mở rộng từ khóa chạy nền; khi sửa từ khóa thủ công, trạng thái được đánh dấu đã mở rộng.
- **% bất mãn**: tỉ lệ đánh giá sao thấp trong các app tìm được của ngách. **Số app**: số app khớp ngách. **Điểm**: điểm xếp hạng ngách của Niche Scout.
- **Dữ liệu từ cache 24h / Vừa quét trực tiếp**: cho biết bảng kết quả Niche Scout được đọc từ bộ đệm 24 giờ hay vừa quét trực tiếp.
- **Trạng thái job**: `xong`, `một phần`, `giới hạn`, `lỗi`, `đang chạy`, hoặc **kẹt?** khi chạy quá 2 giờ (120 phút).

## Chi phí & rủi ro

- Niche Scout gọi App Store và Google Trends, không dùng LLM; bộ đệm 24 giờ giúp tránh gọi lặp và nút bị khoá trong lúc đang quét.
- Tạo Watch mới chỉ gọi tối đa 1 lượt LLM chạy nền để mở rộng từ khóa (nếu đã cấu hình `AI_GATEWAY_API_KEY`); sửa hoặc tạm dừng/bật lại Watch chỉ ghi cơ sở dữ liệu, không tốn phí.
- Hệ thống chặn chạy trùng cùng một job trên cùng một Watch (trả mã `409`) khi tác vụ trước đó đang chạy.

## Dành cho agent

- `GET /api/watches` — liệt kê watch (`?active_only=true`)
- `POST /api/watches` — tạo watch mới (mở rộng từ khóa chạy nền nếu bật LLM)
- `PATCH /api/watches/{slug}` — cập nhật cấu hình hoặc tạm dừng/bật lại watch
- `POST /api/jobs/scout` — chạy Niche Scout (`?mode=blue-ocean|broad&refresh=false`, cache 24h)
- `GET /api/jobs` — lịch sử job (`?limit=20`)
