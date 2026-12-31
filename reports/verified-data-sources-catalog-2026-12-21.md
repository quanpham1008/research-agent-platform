# Danh mục Nguồn Dữ liệu, Thư viện Tính toán & Khung Tâm lý Đã Kiểm định (Bản quyền Sạch — Thương mại 2026)

- **Ngày thực hiện:** 2026-12-21
- **Mục tiêu:** Cung cấp **100% nguồn dữ liệu sơ cấp (primary sources), thư viện mã nguồn mở có kiểm định toán học/khoa học và bản quyền thương mại sạch** để xây dựng các sản phẩm Chữa lành, Tarot, Thần Số Học & Bản Đồ Sao — loại bỏ hoàn toàn 3 tử huyệt của đối thủ hiện tại: **(1) tính sai toán học/thiên văn, (2) dữ liệu chưa kiểm chứng/bịa đặt bởi AI, (3) rủi ro bản quyền (AGPL / U.S. Games / Pfizer / dữ liệu địa lý)**.

---

## 1. Bảng Tổng hợp Nhanh: Kiến trúc Dữ liệu Sạch & An toàn Thương mại

| Miền nghiệp vụ | Nguồn dữ liệu / Thư viện khuyến nghị | Bản quyền (License) | Dùng thương mại đóng mã nguồn? | Chạy Client-Side (Zero-PII)? |
|---|---|---|---|---|
| **Bản đồ sao (Hành tinh & Góc chiếu)** | **`astronomy-engine`** (Don Cross, VSOP87) + **`circular-natal-horoscope-js`** | **MIT** / **Unlicense** | ✅ **An toàn 100%** | ✅ Chạy thẳng trên Browser (JS/TS) |
| **Bản đồ sao (Chuẩn NASA JPL DE431)** | `pyswisseph` / Swiss Ephemeris *(cảnh báo!)* | **AGPL-3.0** (hoặc mua Commercial) | ⚠️ **KHÔNG** trừ khi mua license Astrodienst AG | ⚠️ Backend C/Python/WASM |
| **Địa điểm & Múi giờ lịch sử VN/Global** | **GeoNames `cities15000`** + **IANA `tzdata`** (`Asia/Ho_Chi_Minh`) | **CC-BY-4.0** / **Public Domain** | ✅ **An toàn** *(ghi credit GeoNames)* | ✅ Bundle JSON gọn (~200KB cho VN/Global top) |
| **Tarot — Văn bản ý nghĩa 78 lá** | **`dariusk/corpora`** (`tarot_interpretations.json`) + **A.E. Waite (1911)** *Pictorial Key to the Tarot* (Project Gutenberg `#43548` / Wikisource) | **CC0 1.0** / **Public Domain** | ✅ **An toàn 100%** | ✅ Static JSON tĩnh trong app |
| **Tarot — Hình ảnh 78 lá** | **1909 Rider-Waite-Smith** bản scan gốc trên **Wikimedia Commons** (*Pam-A / Roses & Lilies*) hoặc tự thiết kế tối giản riêng | **Public Domain (1909)** | ✅ **An toàn** *(TRÁNH bản tô màu lại của U.S. Games 1971+!)* | ✅ CDN / Static assets |
| **Thần số học Pythagoras** | **Tự cài đặt tất định (~200 dòng TS/Python)** theo sách gốc **David A. Phillips** (*The Complete Book of Numerology*) + kiểm thử Golden Vectors | **Thuật toán toán học thuần** (không thuộc bản quyền) | ✅ **An toàn 100%** | ✅ Chạy 100% trên trình duyệt |
| **Đo phúc lợi tinh thần & Cảm xúc** | **WHO-5 Well-Being Index** + **IPIP Big Five (50-item / IPIP-NEO)** + **PHQ-2/9 & GAD-2/7** | **Public Domain** (WHO / ORI / Pfizer 2010) | ✅ **An toàn** *(trích nguồn WHO / ORI; kèm disclaimer phi-y-khoa)* | ✅ Chạy 100% trên trình duyệt |
| **Âm lịch VN & Pha Trăng (mở rộng)** | **Thuật toán Âm lịch Việt Nam TS. Hồ Ngọc Đức** (dựa trên Jean Meeus *Astronomical Algorithms*, kinh tuyến UTC+7) | **Open-source / Public algorithm** | ✅ **An toàn** *(trích nguồn tác giả)* | ✅ Chạy 100% trên trình duyệt |
| **Đường dây nóng khẩn cấp VN** | **Ngày Mai (`096 306 1414`)**, **Tổng đài Quốc gia `111`**, **Viện SKTT Bạch Mai `(024) 3576 5344`**, **Cấp cứu `115`** | Nguồn công khai chính thống | ✅ Bắt buộc có cho Crisis Guardrail | ✅ Hardcoded JSON tĩnh |

---

## 2. Chi tiết Kiểm định từng Miền Dữ liệu & Lưu ý Kỹ thuật Sống còn

### 2.1. Bản Đồ Sao / Chiêm tinh Thiên văn (Astrology & Birth Chart)

> **Cảnh báo bản quyền cực quan trọng (bẫy AGPL-3.0):**
> Rất nhiều tutorial khuyên dùng `pyswisseph` / Swiss Ephemeris. Tuy nhiên Swiss Ephemeris phát hành theo **GNU AGPL-3.0**: nếu bạn chạy nó trên server web SaaS (kể cả qua API nội bộ), Điều 13 AGPL bắt buộc bạn phải **mở mã nguồn toàn bộ ứng dụng web**, trừ khi mua **Commercial License** từ Astrodienst AG.

- **Lựa chọn tối ưu cho MVP & SaaS thương mại (Bản quyền MIT/Unlicense — Miễn phí, chính xác cao, chạy Client-Side):**
  1. **`astronomy-engine`** (tác giả Don Cross — **MIT License**, có sẵn cả `npm install astronomy-engine` cho JS/TS/Browser lẫn `pip install astronomy-engine` cho Python):
     - Dựa trên mô hình thiên văn học giải tích **VSOP87** & **NOVAS/IAU**, sai số chỉ khoảng ~1 arcminute (~0.016 độ) — **quá dư chuẩn** cho tính vị trí 10 hành tinh (Mặt Trời, Mặt Trăng, Thủy, Kim, Hỏa, Mộc, Thổ, Thiên Vương, Hải Vương, Diêm Vương), Pha Trăng (Moon Phase), Nhật/Nguyệt thực và Góc chiếu (Aspects).
     - Chạy được **100% phía trình duyệt (Zero-PII)**, không tốn CPU server!
  2. **`circular-natal-horoscope-js`** (**Unlicense / Permissive**, pure ES6 JS):
     - Tính trực tiếp **Ascendant (Cung Mọc), Midheaven (MC), hệ thống 12 Nhà (Placidus / Whole Sign / Equal), góc chiếu (Aspects)** hoàn toàn bằng JS trên trình duyệt.
  3. **Render biểu đồ tròn Bản đồ sao:** **`@astrodraw/astrochart`** (MIT License, xuất SVG sắc nét hỗ trợ zoom/chạm từng hành tinh — đáp ứng tiêu chuẩn công cụ tương tác để vượt **Apple Guideline 4.3(b)**).
- **Dữ liệu Địa điểm & Múi giờ lịch sử (Lý do app đối thủ như *The Pattern* bị chửi "wrong houses"):**
  - **GeoNames `cities15000`** (**CC-BY-4.0**, miễn phí thương mại, chỉ cần ghi *"Location data © GeoNames (CC-BY 4.0)"* ở footer/about): cung cấp kinh độ/vĩ độ chính xác của toàn bộ tỉnh/thành phố Việt Nam và thế giới.
  - **IANA Time Zone Database (`tzdata`)** (Public Domain, có sẵn trong `Intl.DateTimeFormat` của trình duyệt và `zoneinfo` của Python 3.9+): **BẮT BUỘC** dùng `Asia/Ho_Chi_Minh` theo đúng ngày sinh lịch sử (ví dụ miền Nam VN trước 13/06/1975 dùng `UTC+8`, sau thống nhất dùng `UTC+7`) thay vì hardcode `+7` cho mọi năm!
- **Kiểm chứng độ chính xác (Golden Test):** Đối chiếu kết quả Sun / Moon / Ascendant của `astronomy-engine` + `circular-natal-horoscope-js` trên 10 ngày sinh mẫu với **NASA JPL Horizons** và **Astro.com** (sai số vị trí hành tinh `< 0.1°`, trùng khớp 100% cung hoàng đạo & nhà trừ các ca sinh sát ranh giới 0.05° thì hiển thị nhãn *"Cusp / Ranh giới cung"* minh bạch!).

---

### 2.2. Tarot 78 Lá (Văn bản & Hình ảnh Bản quyền Sạch 100%)

- **Nguồn Văn bản Ý nghĩa Chuẩn (Public Domain / CC0):**
  1. **A.E. Waite — *The Pictorial Key to the Tarot* (1911):** Sách gốc kinh điển định nghĩa hệ Rider-Waite-Smith 78 lá — **Public Domain 100%**, tải sạch từ **Project Gutenberg (eBook #43548)** hoặc **Wikisource**.
  2. **`dariusk/corpora` — `data/divination/tarot_interpretations.json` (GitHub):** Bản JSON cấu trúc sẵn 78 lá gồm `name`, `rank`, `suit`, `keywords`, `meanings.light` (xuôi/sáng), `meanings.shadow` (ngược/bóng tối — cực hợp **Shadow Work & Chữa lành**!), `fortune_telling`. Bản quyền **CC0 1.0 Universal (Public Domain)** — dùng thương mại không cần xin phép.
  3. **`ekelen/tarot-api` & `metabismuth/tarot-json` (GitHub):** Tham khảo cấu trúc JSON chuẩn hóa cho 78 lá từ văn bản 1911 của Waite.
  - **Chiến lược bản địa hóa Tiếng Việt (Anti-Barnum & Trauma-Informed):** Dịch và biên tập lại 1 lần duy nhất bộ JSON 78 lá sang tiếng Việt tự nhiên, chia 4 lớp rõ ràng cho từng lá:
    1. `traditional_symbolism` (biểu tượng gốc 1911 — minh bạch nguồn)
    2. `light_reflection` (góc nhìn sáng / nguồn lực)
    3. `shadow_reflection` (góc nhìn ngược / điểm mù tâm lý — **loại bỏ hoàn toàn ngôn từ dọa nạt ở các lá *Death, The Tower, The Devil, Ten of Swords***!)
    4. `journal_questions` (2 câu hỏi tự vấn sâu theo tinh thần CBT/Shadow Work).
- **Nguồn Hình ảnh 78 Lá (Tránh bẫy bản quyền U.S. Games!):**
  - **An toàn 100%:** Bản scan lịch sử **1909 Rider-Waite-Smith** gốc (Pamela Colman Smith — các bộ *Pam-A / Roses & Lilies* trên **Wikimedia Commons**, thuộc Public Domain vì xuất bản trước 1923).
  - **CẤM DÙNG:** Ảnh scan các bộ tái bản tô màu lại từ năm 1971 trở về sau của **U.S. Games Systems** (như *Radiant Rider-Waite*, *Universal Waite*) vì họ giữ bản quyền phái sinh & nhãn hiệu thương mại.
  - **Khuyến nghị thẩm mỹ vượt trội (tránh Apple 4.3(b)):** Hoặc dùng bộ scan gốc 1909 phối nền giấy kem editorial tối giản, hoặc tự thiết kế bộ **78 SVG vector tối giản/pastel độc quyền** của riêng thương hiệu (dung lượng nhẹ vài trăm KB, load tức thì, chụp màn hình lên Threads/TikTok cực sang!).

---

### 2.3. Thần Số Học Pythagoras (Công thức Tất định Chuẩn — Sửa sạch lỗi đối thủ VN)

> **Tại sao người Việt chấm 1★ cho đối thủ?**
> 1. *"của t là số 22 mà cứ ghi 4 v bay"* (không bảo tồn Master Number).
> 2. *"App tính sai các chỉ số về tên nhé, vì chữ Y là trường hợp đặc biệt"*.
> 3. Không giải thích cách tính nên người dùng đối chiếu sách thấy lệch và nghi lừa đảo.

- **Tài liệu chuẩn mực đối chiếu:**
  - **Dr. David A. Phillips — *The Complete Book of Numerology* (1992):** Đây là nguồn gốc trực tiếp của sách *Thay Đổi Cuộc Sống Với Nhân Số Học* (Lê Đỗ Quỳnh Hương) — **trường phái phổ biến số 1 tại Việt Nam**.
  - **Matthew Oliver Goodwin — *Numerology: The Complete Guide* (Vol. 1 & 2):** Chuẩn mực phương Tây phổ biến nhất toàn cầu (bảo tồn đầy đủ `11`, `22`, `33`).
- **Bộ Quy tắc Toán học Tất định Bắt buộc (viết bằng code thuần + Unit Test 100%):**
  1. **Chuẩn hóa chữ Tiếng Việt:** Chuyển Unicode NFD, loại bỏ dấu thanh/mũ, **map tường minh `Đ/đ → D`** (lỗi kinh điển nếu chỉ dùng `normalize('NFD')` vì `Đ` không tách thành `D` trong Unicode NFD!).
  2. **Bảng quy đổi chữ cái Pythagoras chuẩn (1–9):**
     - `1: A, J, S` | `2: B, K, T` | `3: C, L, U` | `4: D, M, V` | `5: E, N, W` | `6: F, O, X` | `7: G, P, Y` | `8: H, Q, Z` | `9: I, R`.
  3. **Quy tắc chữ `Y` chuẩn cho Tên Tiếng Việt (Giải quyết 100% review 1★!):**
     - Nguyên âm cơ bản: `A, E, I, O, U`.
     - Trong từng âm tiết (từng từ trong họ tên Việt): `Y` là **Nguyên âm** nếu trong âm tiết đó **KHÔNG có nguyên âm `A/E/I/O/U` nào đứng liền kề tạo thành bán âm đầu** (ví dụ: *Lý, Mỹ, Vy, Kỳ, Thy, Huyền/Thúy/Nguyễn* → trong tiếng Việt chuẩn âm học: *Lý, Mỹ, Vy, Kỳ, Thy* `Y` đứng một mình làm hạt nhân âm tiết chắc chắn là **Nguyên âm**; trong *Yến, Yêu* `Y` mở đầu nguyên âm đôi `Yê` — tùy trường phái Pythagoras có thể tính là nguyên âm hoặc phụ âm!).
     - **Giải pháp minh bạch tuyệt đối:** Mặc định theo **quy tắc chuẩn David Phillips** (`Y` là nguyên âm khi âm tiết không có `A/E/I/O/U` khác, như *Mỹ, Lý, Vy, Kỳ, Thy*, và là phụ âm khi đi cùng nguyên âm khác), **ĐỒNG THỜI** hiển thị rõ từng chữ cái được tô màu *(Nguyên âm / Phụ âm)* ngay dưới tên người dùng trong mục **"Xem cách tính minh bạch"** để người dùng kiểm chứng trực quan!
  4. **Quy tắc Master Numbers (`11`, `22`, `33`):**
     - **Mặc định chế độ "Pythagoras Chuẩn VN + Quốc tế":** Giữ nguyên `11` (`11/2`), `22` (`22/4`), và đánh dấu rõ `33/6` (ghi chú minh bạch: *theo trường phái David Phillips là số 6 bậc cao 33/6; theo trường phái phương Tây hiện đại là Master Number 33* — **không bao giờ bị chửi tính sai!**).
     - Lưu ý phương pháp cộng: **Cộng rút gọn từng thành phần `(rút gọn Ngày) + (rút gọn Tháng) + (rút gọn Năm)`** vs **cộng ngang toàn bộ các chữ số** có thể khác nhau ở một số ca Master Number (ví dụ sinh ngày `29/02/...` giữ `11` của ngày `29` trước khi cộng) → công khai rõ phương pháp cộng trong bước giải thích và cho người dùng so sánh!
  5. **Bộ chỉ số đầy đủ nhất (bắt kịp chuẩn 5★ của *Tần số học - Tần số vũ trụ*):**
     - Số Chủ Đạo (Life Path), Chỉ số Sứ mệnh (Expression/Destiny), Linh hồn (Soul Urge), Nhân cách (Personality), Ngày sinh (Birthday), Thái độ (Attitude), Trưởng thành (Maturity), Biểu đồ ngày sinh 3×3 + 8 Mũi tên cá tính/trống, 4 Đỉnh cao cuộc đời (Pinnacles) & 4 Thử thách (Challenges), Năm / Tháng / Ngày cá nhân.

---

### 2.4. Khung Tâm lý học, Tự phản tư & An toàn Khủng hoảng (100% Có Kiểm chứng Khoa học — Public Domain)

Đưa các thang đo **được kiểm chứng lâm sàng & thuộc Public Domain** vào tầng **Self-Reflection / Emotional Check-in** giúp sản phẩm:
- **Vượt trội về chiều sâu tâm lý** (khác hoàn toàn "AI slop" sáo rỗng).
- **Miễn nhiễm rủi ro "dữ liệu chưa kiểm chứng" (NĐ 147/2024)** vì phân tách rạch ròi giữa *biểu tượng chiêm nghiệm (Tarot/Số học)* và *thang đo tâm lý học chuẩn hóa*.
- **Dễ vượt Apple App Store Guideline 4.3(b)** nhờ định vị cốt lõi là *Mindful Self-Reflection & Well-Being Companion*.

| Công cụ / Khung chuẩn | Tổ chức phát triển | Trạng thái Bản quyền | Ứng dụng cụ thể trong sản phẩm |
|---|---|---|---|
| **WHO-5 Well-Being Index** | Tổ chức Y tế Thế giới (WHO) | **Public Domain** *(trích nguồn WHO)* | Bài check-in 30 giây (5 câu, thang 0–25 → 0–100%). Nếu `< 50%` (`< 13/25`), tự động chuyển sang giọng điệu dịu dàng + gợi ý nghỉ ngơi/tìm hỗ trợ chuyên môn. |
| **IPIP Big Five (50-item / IPIP-NEO)** | Oregon Research Institute (Dr. Lewis Goldberg) | **Public Domain 100%** (tự do thương mại, không cần xin phép) | Tùy chọn làm bài **Bản đồ Tính cách Khoa học Big Five** song song với Thần số học/Bản đồ sao — tạo điểm khác biệt độc nhất trên thị trường VN! |
| **GAD-2 / GAD-7 & PHQ-2 / PHQ-9** | Drs. Spitzer, Williams, Kroenke (Pfizer release 21/07/2010) | **Public Domain** (miễn phí, không cần xin phép) | Tự đánh giá nhanh mức độ căng thẳng/lo âu (**bắt buộc gắn nhãn "chỉ mang tính tự tham khảo, không phải chẩn đoán y khoa"**). |
| **CBT Cognitive Distortions & Plutchik Emotion Wheel** | Aaron Beck / Robert Plutchik (kiến thức tâm lý học phổ quát) | Tri thức khoa học mở | Check-in cảm xúc 3 giây (chọn bánh xe cảm xúc) + gợi ý nhận diện bẫy suy nghĩ (vd: *Suy diễn cảm xúc*, *Thảm họa hóa*) ngay trong phần phản tư Tarot! |
| **Danh bạ Khủng hoảng Tâm lý VN (Crisis Guardrail)** | Dự án cộng đồng & Cơ quan Nhà nước VN | Thông tin công ích chính thống | Hiển thị ngay khi phát hiện tín hiệu tự hại/tuyệt vọng nặng:<br>• **Đường dây nóng Ngày Mai:** `096 306 1414` *(T4, T6, T7, CN — lắng nghe miễn phí & bảo mật)*<br>• **Tổng đài Quốc gia Bảo vệ Trẻ em:** `111` *(24/7, miễn phí)*<br>• **Viện Sức khỏe Tâm thần Quốc gia (BV Bạch Mai):** `(024) 3576 5344`<br>• **Cấp cứu khẩn cấp:** `115` |

---

### 2.5. Âm Lịch Việt Nam & Chu kỳ Trăng (Dành cho giai đoạn mở rộng Lịch/Pha Trăng)

- **Thuật toán Âm lịch Việt Nam của TS. Hồ Ngọc Đức:** Chuẩn thuật toán thiên văn uy tín nhất tại Việt Nam (tính chính xác Sóc/Trung khí theo kinh tuyến `UTC+7`, tham chiếu công trình *Astronomical Algorithms* của Jean Meeus và lịch sử học giả Hoàng Xuân Hản). Có sẵn bản cài đặt mã nguồn mở cho cả JavaScript và Python, chạy 100% offline/client-side.
- **Lưu ý triển khai:** Dùng cho tính **Pha Trăng (New Moon / Full Moon reflection ritual — giống *Moonly*)** hoặc đổi ngày sinh Âm → Dương khi người dùng lớn tuổi chỉ nhớ ngày sinh Âm lịch (đặc biệt hữu ích cho thị trường VN!).

---

## 3. Khuyến nghị Bộ "Golden Dataset" Cần Tải & Kiểm thử Ngay Khi Dựng MVP

Để đảm bảo **0% sai sót toán học và 0% lỗi bản quyền** ngay từ ngày đầu code Wedge #1:

1. **Tạo thư mục `packages/core-engines/` (100% TypeScript thuần chạy được cả Browser lẫn Node — Zero-PII):**
   - `numerology/`: Cài đặt công thức Pythagoras (David Phillips + chế độ Modern 11/22/33), xử lý chuẩn Unicode NFD + `Đ→D` + quy tắc chữ `Y`, kèm **30 Golden Test Cases** (gồm tên Việt có chữ `Y` như *Nguyễn Thị Mỹ Linh, Trần Khánh Vy, Phạm Hoàng Yến*, Master Number `11`, `22/4`, `33/6`).
   - `astrology/`: Tích hợp `astronomy-engine` (MIT) + `circular-natal-horoscope-js` (Unlicense) + bảng tỉnh/thành VN trích từ GeoNames (`CC-BY-4.0`) + `IANA tzdata`, kèm **10 Golden Test Cases** đối chiếu với NASA JPL / Astro.com (bao gồm cả ca sinh ở Sài Gòn trước 1975 `UTC+8` và sau 1975 `UTC+7`).
   - `tarot/`: Nạp bộ dữ liệu gốc từ `dariusk/corpora` (`CC0`) + A.E. Waite 1911 (`Public Domain`), biên tập bộ 78 lá tiếng Việt theo khung *Biểu tượng gốc + Góc sáng + Góc bóng (không dọa nạt) + 2 câu hỏi tự vấn CBT*.
   - `wellbeing/`: Nạp **WHO-5** (`Public Domain`) + bánh xe cảm xúc 3 giây + bộ lọc từ khóa khủng hoảng kèm danh bạ hotline VN (`096 306 1414`, `111`, `(024) 3576 5344`, `115`).
2. **Tạo file `DATA_SOURCES_AND_LICENSES.md` ngay trong repo sản phẩm:** Ghi rõ nguồn, giấy phép (`MIT`, `CC0`, `CC-BY-4.0`, `Public Domain`) và công thức tính — vừa minh bạch với người dùng, vừa là bằng chứng tuân thủ khi nộp App Store Review (Apple 4.3 / 5.1.2) hoặc kiểm tra pháp lý tại Việt Nam.
