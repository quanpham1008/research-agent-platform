# MVP Product & Technical Spec: **Gương Soi Tâm Lý** (Web-First VN — Tarot Phản Tư, Thần Số Học Chuẩn Pythagoras & Bản Đồ Sao Tương Hợp)

- **Ngày lập:** 2026-12-21
- **Experiment ID (đã đăng ký trong `research-agent-platform`):** `exp-guong-tam-ly-vn-2026-12` (`app_id: "guong-tam-ly-vn"`, `segment: "b2c"`, `market: "vn"`)
- **Nền tảng kiểm chứng dữ liệu:**
  - Phân tích thực địa `llm_batch` (`2.037` bản ghi, `336` pain signals, 19/19 batch `200 OK`): `reports/discovery-tarot-numerology-healing-llm-2026-12-21.md`
  - Báo cáo thị trường & Google Trends VN/US: `reports/healing-tarot-numerology-deep-research-2026-12-20.md`
  - Playbook Pháp lý & Dữ liệu 2026: `reports/legal-data-compliance-spiritual-ai-apps-2026-12-20.md`
  - Danh mục Nguồn Dữ liệu Sạch & Golden Test Vectors: `reports/verified-data-sources-catalog-2026-12-21.md`, `reports/exports/tarot_interpretations_cc0.json`, `reports/exports/golden-vectors-numerology-astrology-who5.json`

---

## 1. Định vị Sản phẩm & Lý do Thắng (Product Thesis)

**Một câu định vị (One-liner):**
> Công cụ **tự chiêm nghiệm & gỡ rối cảm xúc** không quảng cáo, tính toán **100% minh bạch ngay trên trình duyệt** (Thần số học chuẩn Pythagoras + Bản đồ sao thiên văn + Tarot phản tư 78 lá), chỉ trả tiền 1 lần qua **VietQR (29k–89k)** khi cần luận giải chuyên sâu hoặc báo cáo PDF.

**5 lợi thế tuyệt đối đánh thẳng vào điểm chết của đối thủ (chứng minh bởi 336 pain signals `HIGH 100/100`):**
1. **Minh bạch toán học 100%:** Tính đúng **Master Numbers `11/2`, `22/4`, `33/6`**, xử lý đúng **chữ `Y` tiếng Việt** & `Đ→D`, dùng **IANA `Asia/Ho_Chi_Minh`** (đúng múi giờ trước/sau 1975) — có nút **"Xem từng bước tính"** để user tự kiểm chứng.
2. **Sạch quảng cáo & không bẫy subscription:** 0 quảng cáo popup/xen giữa lá bài, 0 tự động gia hạn; mọi giao dịch VietQR ghi rõ **"Thanh toán 1 lần — Không tự động gia hạn"**.
3. **Zero-PII Privacy-by-Design:** Tính toán 100% client-side, lưu nhật ký cục bộ trên máy (kèm xuất JSON/PDF/Markdown 1 chạm — diệt nỗi đau top 1 điểm `78.8/100` *"mất dữ liệu lịch sử khi đổi máy/cập nhật"*), **không bao giờ gửi họ tên thật / SĐT / ngày sinh định danh sang LLM nước ngoài**.
4. **Anti-Barnum & Trauma-Informed:** Không dọa nạt (*Death = Kết thúc chu kỳ cũ để chuyển hóa*), không sáo rỗng (*"vũ trụ sắp đặt"*); mọi phiên sâu đều gắn **2 câu hỏi tự vấn CBT/Shadow Work + 1 hành động 24h**.
5. **Tương hợp 2 người kiểu `Consent-First`:** Vừa sửa sạch lỗi trừ tiền 2 lần của đối thủ, vừa tuân thủ tuyệt đối Luật BVDLCN 91/2025/QH15 (không lưu PII người thứ 3) và tạo vòng lặp **Viral K-factor** tự nhiên.

---

## 2. Phạm vi MVP 7 Ngày (Web-First PWA — Siêu gọn, Đủ để Chốt Đơn VietQR)

### 2.1. Tầng Miễn phí 100% (SEO Magnet + Trust Builder — Không cần đăng nhập)
1. **Tra cứu Thần Số Học Chuẩn Pythagoras (`/than-so-hoc`):**
   - Nhập Họ tên + Ngày sinh → tính **tức thì tại trình duyệt**: Số Chủ Đạo, Sứ Mệnh, Linh Hồn, Nhân Cách, Ngày Sinh, Năm Cá Nhân 2027, Biểu đồ 3×3 + Mũi tên.
   - Hiển thị thanh **"Cách tính minh bạch"** (tô màu từng chữ cái Nguyên âm / Phụ âm cho chữ `Y`, hiện rõ trường phái David Phillips vs. Hiện đại 11/22/33).
   - Nút **Tạo thẻ ảnh 9:16** (Canvas/SVG client-side) chia sẻ Story/Threads.
2. **Rút Tarot Phản Tư 1 Lá / 3 Lá (`/tarot-phan-tu`):**
   - Chọn chủ đề (*Tình yêu / Mập mờ*, *Công việc / Định hướng*, *Gỡ rối Overthinking 1h sáng*).
   - Rút bài mượt (0 quảng cáo), hiển thị **nghĩa biểu tượng gốc 1911 (CC0)** + **góc nhìn sáng/bóng dịu dàng** + **1 câu hỏi tự vấn** miễn phí.
   - Nhật ký lịch sử rút bài lưu Local (`localStorage` + Export Markdown/JSON).
3. **Bản Đồ Sao Big 3 (`/ban-do-sao`):**
   - Nhập Ngày/Giờ/Nơi sinh (autocomplete từ GeoNames VN `CC-BY-4.0`) → `astronomy-engine` (MIT) + `circular-natal-horoscope-js` (Unlicense) + `IANA Asia/Ho_Chi_Minh` tính ngay trên trình duyệt: **Sun, Moon, Ascendant (Cung Mọc) + Biểu đồ tròn SVG tương tác**.
4. **Check-in Phúc lợi Tinh thần 30 giây (`WHO-5`, Public Domain):**
   - Nút tùy chọn *"Đo mức năng lượng tinh thần 2 tuần qua (WHO-5)"* → trả điểm `0–100%`; nếu `< 52%` (`< 13/25`), tự động bật giọng văn cực kỳ dịu dàng & hiển thị hộp gợi ý chăm sóc sức khỏe tâm thần.

### 2.2. Tầng Trả phí 1 Lần qua VietQR / PayOS / SePay (Phí 0.5%, Không Subscription)

| Gói sản phẩm | Giá bán (VNĐ) | Quy đổi USD | Chi phí AI (CPAO) | Gross Margin ước tính | Giá trị cốt lõi người dùng nhận được |
|---|---:|---:|---:|---:|---|
| **Gói 1: Phiên Tarot Gỡ Rối Sâu (3–5 lá)** | **29.000₫** | ~$1.15 | ~$0.015 | **~98.2%** | Luận giải cá nhân hóa đúng câu hỏi (4 phần: Điểm chạm → Góc khuất → 2 câu hỏi CBT → 1 việc làm trong 24h) + 2 lượt hỏi đào sâu tiếp. |
| **Gói 2: Tương Hợp 2 Người (Consent-First)** | **49.000₫** | ~$1.95 | ~$0.025 | **~98.2%** | Kết hợp **Thần số học × Bản đồ sao (Sun/Moon/Venus)** giữa 2 người qua link mời đồng thuận → Điểm đồng điệu, Điểm dễ hiểu lầm, 3 quy tắc giao tiếp + Thẻ ảnh đôi 9:16. |
| **Gói 3: Bản Đồ Tâm Lý & Chu Kỳ 2027 (PDF)** | **89.000₫** | ~$3.50 | ~$0.045 | **~98.2%** | Báo cáo PDF 12–15 trang thiết kế tối giản (Thần số học đầy đủ + Big 3 Bản đồ sao + Lộ trình 12 tháng Năm Cá Nhân 2027 + Bộ câu hỏi Shadow Work theo quý), tải ngay không watermark. |

---

## 3. Kiến trúc Kỹ thuật & Luồng Dữ liệu Zero-PII (Compliance-by-Design)

### 3.1. Tech Stack đề xuất (Nhẹ, Rẻ, Chạy tốt cả Mobile Web & PWA)
- **Frontend + Edge/API:** Next.js 16 (App Router) + Tailwind CSS + shadcn/ui (tương thích thẳng hệ `landing-page-platform` / `app-vibe-platform`).
- **Core Calculation Package (`packages/core-engines/`, 100% TypeScript chạy client-side):**
  - `numerology.ts`: cài đặt chuẩn Golden Vectors (`reports/exports/golden-vectors-numerology-astrology-who5.json`).
  - `astrology.ts`: `astronomy-engine` (**MIT**) + `circular-natal-horoscope-js` (**Unlicense**) + `@astrodraw/astrochart` (**MIT**) + `vn-cities-geonames.json` (**CC-BY-4.0**).
  - `tarot.ts`: dữ liệu 78 lá biên tập từ `reports/exports/tarot_interpretations_cc0.json` (**CC0 1.0**).
  - `who5.ts` & `safety-guardrail.ts`: thang điểm WHO-5 (**Public Domain**) + bộ lọc từ khóa khủng hoảng & 5 vùng cấm.
- **Backend / Thanh toán / Lưu trữ:**
  - **Thanh toán:** PayOS / SePay Webhook VietQR (đối soát tự động bằng mã đơn hàng `GTM-<order_id>`, không lưu thông tin thẻ).
  - **Database Billing & Orders:** Postgres/Supabase (bảng `orders` + view `public.studio_finops_daily` để **Pillar 6 `research-agent-platform`** đọc FinOps tự động!) — **chỉ lưu `order_id`, `app_id`, `rail`, `gross_usd`, `paid_orders_count`, `anonymous_session_hash` — KHÔNG lưu họ tên thật / ngày giờ sinh / nội dung tâm sự!**
  - **AI Synthesis Gateway:** Route `/api/reflect` chạy **PII Scrubber** trước khi gọi Gemini Flash / GPT-4o-mini (kèm rate-limit per-IP & per-order để chặn triệt để token burn anomaly >`$0.50/15m`!).

### 3.2. Sơ đồ Luồng An toàn Pháp lý & Bảo mật (Luật 91/2025 + Luật 71/2025 + NĐ 147/2024 + Apple 5.1.2)

```text
[Trình duyệt User (Local-First)]
  1. User nhập Họ tên / Ngày-Giờ-Nơi sinh -> Tính 100% tại trình duyệt -> Ra các chỉ số trừu tượng.
  2. Trước khi gọi AI lần đầu: Hiện Modal Opt-In tường minh (không pre-tick):
     • Nêu rõ chỉ gửi "chỉ số ẩn danh + câu hỏi đã xóa thông tin định danh"
     • Nêu rõ nhà cung cấp AI xử lý & cam kết không dùng để train model
     • Có nút "Chỉ dùng tra cứu miễn phí offline (không gọi AI)"
  3. User gửi câu hỏi -> Client/Server chạy:
     ├─ (A) Crisis Circuit Breaker: Phát hiện từ khóa tự hại/tuyệt vọng?
     │       -> DỪNG NGAY luồng Tarot/AI -> Hiện lời trấn an + Hotline VN:
     │          Ngày Mai (096 306 1414) | Tổng đài 111 | BV Bạch Mai (024 3576 5344) | 115
     ├─ (B) Domain Boundary Filter (5 vùng cấm): Y khoa/bệnh tật, Số đề/chứng khoán/crypto,
     │       Kiện tụng, Giải hạn/bùa chú/duyên âm -> Từ chối lịch sự + giải thích phạm vi.
     └─ (C) PII Scrubber: Xóa email, SĐT, CCCD, link MXH, cảnh báo nếu user gõ họ tên thật.
  4. Gửi Payload Ẩn Danh sang LLM với Anti-Barnum System Prompt (4 phần có cấu trúc).
  5. Kết quả trả về gắn cố định AI Transparency Badge + Disclaimer phi-y-khoa.
```

### 3.3. Cơ chế Tương Hợp 2 Người `Consent-First` (Không bao giờ lưu PII người thứ 3)
1. **Chế độ Nhanh (Ephemeral):** Nhập biệt danh + ngày sinh người kia → tính 100% trong RAM trình duyệt → đóng tab là xóa sạch, không gọi DB.
2. **Chế độ Chuyên sâu (Invite Token Link):**
   - User A bấm *"Mời người ấy ghép bản đồ"* → trình duyệt chỉ gửi **mã chỉ số trừu tượng đã tính của A** (`{life_path: 7, sun: "Scorpio", moon: "Pisces"}`) tạo 1 `invite_token` sống 7 ngày (không có tên thật, không có ngày sinh!).
   - Người B mở link `/tuong-hop/{invite_token}` → thấy màn hình giải thích rõ ràng & tự bấm đồng ý nhập ngày sinh trên máy của chính B → máy B tính chỉ số của B → ghép đôi & hiện kết quả + nút mở khóa phân tích sâu 49k VietQR!

---

## 4. Hợp đồng Prompt Chống "AI Slop" & Hiệu ứng Barnum

**Quy tắc bắt buộc trong System Prompt của `/api/reflect`:**
- **CẤM TUYỆT ĐỐI các cụm từ sáo rỗng / mê tín:** *"vũ trụ đang sắp đặt"*, *"bạn là người bên ngoài mạnh mẽ bên trong nhạy cảm"*, *"vong theo"*, *"duyên âm"*, *"đại họa"*, *"chắc chắn 100%"*, *"cúng giải hạn"*.
- **BẮT BUỘC trả về JSON cấu trúc 4 phần ngắn gọn (tổng 350–500 từ tiếng Việt tự nhiên, ấm áp, sắc nét):**
  1. `context_mirror` (**Điểm chạm đúng tình huống**): Liên kết cụ thể biểu tượng lá bài/chỉ số với đúng tình huống user đang hỏi.
  2. `blind_spot` (**Góc khuất / Mâu thuẫn nội tâm**): Chỉ ra 1 giả định hoặc bẫy nhận thức (CBT Cognitive Distortion) có thể đang khiến user overthinking.
  3. `reflection_questions` (**2 câu hỏi tự vấn sâu**): Câu hỏi mở giúp user tự ra quyết định (không quyết định hộ user!).
  4. `action_24h` (**1 bước nhỏ thực tế trong 24 giờ tới**): Hành động cụ thể, nhẹ nhàng, đo được ngay hôm nay.

---

## 5. Chiến lược Kéo Traffic Kép: Programmatic SEO + Viral Social Hooks

### 5.1. Programmatic SEO (kết nối `seo-growth-engine`)
Triển khai theo 3 đợt từ nguồn `reports/exports/seo-brief-tarot-numerology-vn.json`:
- **Đợt 1 (20 trang lõi cho thí nghiệm 14 ngày):**
  - 3 trang công cụ: `/than-so-hoc`, `/tarot-phan-tu`, `/ban-do-sao`
  - 12 trang Số Chủ Đạo: `/than-so-hoc/so-chu-dao-{1..9,11,22,33}` (nhấn mạnh cách tính chuẩn chữ Y & Master Number!)
  - 5 trang Tarot tình yêu high-intent: `/tarot/tinh-yeu`, `/tarot/the-lovers`, `/tarot/death-tinh-yeu`, `/tarot/the-tower-tinh-yeu`, `/tarot/two-of-cups`
- **Đợt 2 (sau khi đạt `GO`):** Mở rộng đủ 78 trang lá Tarot (xuôi/ngược × tình yêu/công việc) + **144 trang Tương hợp cặp đôi Thần số học (`1×1` .. `11×22`)** + 12 Cung Mọc / 12 Mặt Trăng Bản đồ sao.

### 5.2. Kênh Viral Social (`ai-video-factory` + Threads VN / TikTok VN)
Sản xuất 10 video/bài viết ngắn trong 14 ngày bám 4 trục chuẩn:
1. **`identity_mirror`:** *"Bạn có bị app khác tính nhầm Số 22 thành Số 4 hay sai chữ Y không? Kiểm tra lại trong 10 giây."*
2. **`acute_pain_relief`:** *"1h sáng overthinking về crush rút phải lá Death — đừng hoảng, ý nghĩa tâm lý thật sự là gì?"*
3. **`utility_shortcut`:** *"Review thẳng: tại sao mình làm web Tarot + Thần số học 0 quảng cáo, không ép đăng nhập, không giam PDF 300k."*
4. **`social_bond`:** *"Gửi link này cho người yêu/bạn thân tự ghép Bản đồ sao × Thần số học xem 2 đứa hay hiểu lầm nhau ở đâu."*

---

## 6. Đo lường Pillar 6 FinOps & Cổng Kiểm chứng 14 Ngày (`exp-guong-tam-ly-vn-2026-12`)

### 6.1. Sự kiện PostHog bắt buộc (khớp 100% `governance/posthog_client.py`)
| Event Name | Khi nào bắn | Properties bắt buộc (KHÔNG PII!) |
|---|---|---|
| `studio_visit` | User vào landing/tool | `app_id="guong-tam-ly-vn"`, `utm_source`, `entry_tool` |
| `tool_started` | User bấm "Tra cứu / Rút bài" | `app_id`, `tool_type` (`numerology`/`tarot`/`birth_chart`/`who5`) |
| `tool_completed` | Hiện kết quả đầu tiên | `app_id`, `tool_type`, `duration_ms` (đo **TFVC** mục tiêu `< 45.000ms`) |
| `share_card_exported` | User bấm tải ảnh 9:16 hoặc copy link mời | `app_id`, `card_type` (đo **Share%**, mục tiêu `>= 15%`) |
| `ai_output_accepted` | User đánh dấu hữu ích / tiếp tục đọc hết / tải PDF | `app_id`, `tier` (`29k`/`49k`/`89k`) |
| `ai_output_overridden` | User bấm "Chưa sát lắm / Muốn góc nhìn khác" | `app_id`, `tier` (đo **Override%**, cảnh báo nếu `> 25%`) |
| `$ai_generation` | Mỗi lần gọi LLM API | `app_id`, `$ai_total_cost_usd`, `is_paid_user` (kích hoạt **15m Circuit Breaker** nếu non-paid >`$0.50/15m`!) |

### 6.2. Tiêu chí Quyết định GO / KILL sau 14 Ngày (tự động chấm qua `POST /api/governance/experiments/exp-guong-tam-ly-vn-2026-12/evaluate`)
- **`GO` (được phép mở rộng sang Programmatic SEO 250+ trang & đóng gói Mobile App):**
  - `unique_visitors >= 500`
  - `CTR (studio_visit → tool_started) >= 15%`
  - `Intent Conversion (studio_visit → tool_completed) >= 6%`
  - **`paid_orders >= 5` đơn VietQR thật** (hoặc `presell_rate >= 1.0%`)
  - FinOps khỏe: `Gross Margin >= 65%`, `Override Rate < 20%`.
- **`KILL` ngay lập tức (không cố sửa tốn thời gian):**
  - Dính **Vague Curiosity Trap** (`CTR >= 10%` nhưng `Intent Conversion < 1%`), HOẶC
  - Hết ngày 14 (`unique_visitors >= 500`) nhưng không đạt ngưỡng `GO` → ghi Postmortem `kill` vào `/api/governance/postmortems` để hệ thống tự hiệu chỉnh trọng số calibration `2.0x`.
