# Báo cáo Pháp lý, Dữ liệu & Kiến trúc An toàn cho App/Web Chữa lành, Tarot, Thần Số Học & Chiêm tinh AI (2026)

- **Ngày thực hiện:** 2026-12-20
- **Bối cảnh:** Từ **01/01/2026**, hai đạo luật trọng yếu của Việt Nam chính thức có hiệu lực đồng thời (**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** và **Luật Công nghiệp công nghệ số số 71/2025/QH15**), kết hợp với **Nghị định 147/2024/NĐ-CP** (quản lý thông tin trên mạng), **Nghị định 15/2020/NĐ-CP** (sửa đổi bởi NĐ 14/2022), **Điều 320 Bộ luật Hình sự** và **Apple Guideline 5.1.2(i) / 4.3(b)**. Điều này chấm dứt hoàn toàn "vùng xám" cho các app Tử vi / Bói toán / Thần số học dùng AI tại Việt Nam.
- **Lưu ý miễn trừ:** Đây là phân tích kỹ thuật – tuân thủ (compliance-by-design) phục vụ thiết kế sản phẩm; trước khi thương mại hóa quy mô lớn hoặc nộp hồ sơ Bộ Công an, nên rà soát lần cuối cùng luật sư sở hữu trí tuệ/công nghệ tại Việt Nam.

---

## 1. Vì sao nhiều App/Web Tử vi & Tâm linh gần đây bị "tuýt còi"? (Bản đồ 6 Bẫy Pháp lý & Dữ liệu 2026)

| # | Rủi ro cốt lõi | Căn cứ pháp lý (VN & Quốc tế) | Hành vi hay vi phạm nhất ở app Tử vi / Tarot / Thần số học | Mức độ rủi ro & Chế tài |
|---|---|---|---|---|
| **1** | **"Điều hướng" & Thao túng tâm lý bằng AI (Dark Patterns / Exploitation)** | **Luật CN Công nghệ số 71/2025/QH15** (hiệu lực 01/01/2026); **EU AI Act Điều 5(1)(a)-(b)**; Cảnh báo Bộ Công an 2025–2026 | Dùng chatbot/AI phán đại họa, vong theo, chia tay, phá sản để gây hoang mang rồi **điều hướng** user nạp tiền giải hạn, mua gói đắt, mua vật phẩm phong thủy; giả danh "thầy bà/chuyên gia" bằng AI/deepfake. | **RẤT CAO:** Xử phạt hành chính, đình chỉ dịch vụ, hoặc chuyển điều tra hình sự nếu có yếu tố trục lợi/lừa đảo. |
| **2** | **Cung cấp thông tin "chưa kiểm chứng" & Truyền bá mê tín dị đoan** | **Nghị định 147/2024/NĐ-CP**; **Điều 101 NĐ 15/2020/NĐ-CP** (sửa đổi NĐ 14/2022); **Điều 320 BLHS** | Khẳng định tuyệt đối dự đoán tương lai, sức khỏe, tài chính ("chắc chắn phát tài/tai ương"); quảng cáo Thần số học/Tarot như "khoa học dự báo tương lai chính xác 100%"; cổ súy hủ tục cúng bái, bùa chú, cho số đề. | **CAO:** Phạt **5–10 triệu** (cá nhân) / **10–20 triệu** (tổ chức), buộc gỡ nội dung; tái phạm/thu lợi lớn có thể bị truy cứu **Điều 320 BLHS** (6 tháng – 10 năm tù). |
| **3** | **Không dán nhãn minh bạch nội dung do AI tạo ra** | **Luật CN Công nghệ số 71/2025/QH15** & khung quản lý AI tạo sinh VN 2026 | Che giấu việc lời giải do AI viết, tạo cảm giác là "thầy/reader thật đang xem trực tiếp" hoặc dùng giọng/ảnh giả lập chuyên gia tâm linh thật. | **CAO:** Vi phạm nghĩa vụ minh bạch & gắn nhãn AI tạo sinh (nhãn phải hiển thị rõ trước hoặc tại thời điểm tiếp cận nội dung). |
| **4** | **Thu thập & xử lý Dữ liệu Cá nhân Nhạy cảm không có Explicit Consent** | **Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15** & **Nghị định 356/2025/NĐ-CP** (hiệu lực 01/01/2026) | Thu thập tâm sự lo âu/trầm cảm/đời sống tình cảm (dữ liệu sức khỏe tâm thần, đời tư), tín ngưỡng, hoặc **ảnh chụp lòng bàn tay / khuôn mặt xem tướng (dữ liệu sinh trắc học — cực kỳ nhạy cảm!)** mà chỉ gắn link Privacy Policy chung chung. | **RẤT CAO:** Phạt hành chính nặng; vi phạm nghiêm trọng có thể bị phạt theo **% doanh thu tại VN** hoặc đình chỉ xử lý dữ liệu. |
| **5** | **Thu thập dữ liệu Người thứ 3 KHÔNG có sự đồng ý (Bẫy "Xem tương hợp Crush")** | **Luật BVDLCN 91/2025/QH15** (Nguyên tắc đồng ý của chủ thể dữ liệu) | Cho User A nhập **Họ tên đầy đủ + Ngày/giờ/nơi sinh của Người B** (crush, người yêu cũ, sếp, đồng nghiệp) rồi **lưu vào database** hoặc gửi đi xử lý AI khi Người B không hề biết/đồng ý! | **CAO:** Xử lý dữ liệu cá nhân không có căn cứ pháp lý/đồng ý của chủ thể dữ liệu. |
| **6** | **Chuyển dữ liệu cá nhân ra nước ngoài qua LLM API / Cloud nước ngoài** | **Điều 20 Luật BVDLCN 91/2025/QH15** & **NĐ 356/2025/NĐ-CP**; **Apple Guideline 5.1.2(i)** | Gửi nguyên văn Họ tên + Ngày giờ sinh + tâm sự cá nhân của người Việt lên API **OpenAI / Gemini / Anthropic** hoặc lưu trên **Supabase / PostHog (US/SG)** mà không lập **Hồ sơ Đánh giá tác động chuyển dữ liệu ra nước ngoài (ĐGTĐ)** nộp **Bộ Công an trong vòng 60 ngày** và không có **màn hình Opt-in tường minh** (Apple 5.1.2(i)). | **RẤT CAO:** Buộc ngừng chuyển dữ liệu + phạt hành chính nặng tại VN; **bị Apple reject app ngay lập tức** theo Guideline 5.1.2(i). |

---

## 2. Phân tích Sâu 3 "Tử huyệt" Cần Đặc biệt Cảnh giác

### 2.1. Vấn đề "Điều hướng" & "Dữ liệu chưa kiểm chứng"
Lý do các cơ quan chức năng & nền tảng siết mạnh app Tử vi / Bói toán trong 2025–2026 là sự giao nhau giữa **2 rủi ro**:
1. **Dữ liệu đầu vào / tri thức nền chưa kiểm chứng nhưng đóng gói như "sự thật tuyệt đối":**
   - Rất nhiều app/web tử vi AI tự bịa lá số (LLM tự hallucinate cung/sao, tính sai Master Number 22 → 4, tính sai giờ sinh) rồi phán như chân lý về sức khỏe, hôn nhân, đầu tư.
   - Dưới góc độ **Nghị định 147/2024/NĐ-CP** và **Luật CN Công nghệ số 71/2025/QH15**, nhà phát triển **không được đổ lỗi "do AI tự sinh ra"** — đơn vị cung cấp ứng dụng phải chịu trách nhiệm về tính minh bạch, độ tin cậy của công cụ và không được phát tán thông tin sai lệch/chưa kiểm chứng gây hoang mang.
2. **Thuật toán & Prompt "điều hướng hành vi" (Behavioral Steering / Manipulation):**
   - Nhiều app cố tình thiết kế prompt theo hướng **tạo bất an (fear-mongering)** (*"tháng này bạn có hạn nặng / người ấy đang giấu bí mật"*) để đẩy tỷ lệ mua gói VIP/xem tiếp — đây chính là hành vi **điều hướng tâm lý / khai thác sự yếu đuối cảm xúc** bị nhắm tới bởi cả **Luật 71/2025/QH15**, **cảnh báo Bộ Công an**, và **EU AI Act Điều 5(1)(b)**.

### 2.2. Vấn đề "Sinh trắc học" — CẤM TUYỆT ĐỐI xem chỉ tay / xem tướng mặt!
- Một số app Tử vi VN (*Xem Bói, Tướng Số...*, *My Tarot*) có tính năng chụp ảnh khuôn mặt / lòng bàn tay để "AI xem tướng/chỉ tay".
- Dưới **Luật BVDLCN 91/2025/QH15**, hình ảnh khuôn mặt và đường chỉ tay (vân tay/lòng bàn tay) là **dữ liệu sinh trắc học — Dữ liệu cá nhân nhạy cảm bậc cao nhất**. Thu thập và gửi ảnh này lên API LLM nước ngoài là **một quả bom pháp lý**.
- **Quyết định cứng cho sản phẩm của bạn:** **TUYỆT ĐỐI KHÔNG LÀM** xem chỉ tay, xem tướng mặt, tải ảnh cá nhân hay giọng nói trong MVP lẫn bản mở rộng.

### 2.3. Vấn đề "Chuyển dữ liệu ra nước ngoài" (Điều 20 Luật 91/2025) & "Dữ liệu người thứ 3"
- Mọi lời gọi API sang OpenAI/Gemini/Anthropic hoặc lưu dữ liệu trên AWS/Supabase Singapore/US **chỉ bị coi là chuyển dữ liệu cá nhân ra nước ngoài khi payload có chứa "dữ liệu cá nhân"** (thông tin gắn với một con người cụ thể hoặc giúp xác định một con người cụ thể: họ tên, email, SĐT, ngày/giờ/nơi sinh gắn với tên, nhật ký chứa tên riêng/địa chỉ).
- Nếu kiến trúc của bạn **tách rời hoàn toàn danh tính thật khỏi dữ liệu gửi lên AI** (Client-side math + Zero-PII LLM payload), bạn giảm thiểu triệt để cả rủi ro pháp lý lẫn rủi ro rò rỉ dữ liệu người dùng!

---

## 3. Kiến trúc "An toàn Pháp lý từ Gốc" (Compliance-by-Design Architecture)

Nếu xây dựng **Wedge #1 ("Gương Soi Tâm Lý: Tarot Phản Tư + Thần Số Học Pythagoras + Bản Đồ Sao")**, bắt buộc áp dụng **6 hàng rào kỹ thuật** sau ngay từ dòng code đầu tiên:

### Hàng rào 1: Kiến trúc `Client-Side Math + Zero-PII LLM` (Giải quyết Luật 91/2025 Điều 20)
```text
[Trình duyệt người dùng (Local / Client-side)]
  ├─ Nhập Họ tên + Ngày sinh (+ Giờ sinh nếu xem Bản đồ sao)
  ├─ Code JS/TS thuần tính 100% NGAY TẠI MÁY NGƯỜI DÙNG:
  │    • Thần số học Pythagoras (đúng 11/22/33, đúng quy tắc chữ Y tiếng Việt)
  │    • Tọa độ hành tinh Bản đồ sao (Sun, Moon, Rising, Venus, Mars...)
  ├─ XÓA/KHÔNG GỬI họ tên thật & ngày sinh chính xác lên server LLM!
  │
  ▼ Chỉ gửi Payload Ẩn Danh + Câu hỏi đã qua PII Scrubber:
[Backend API -> PII Scrubber -> LLM API]
  Payload ví dụ:
  {
    "archetype_profile": { "life_path": 7, "soul_urge": 11, "personal_year": 5, "moon": "Pisces" },
    "spread": [{ "pos": "present", "card": "The Hermit", "reversed": false }],
    "question_scrubbed": "Tôi đang phân vân có nên đổi việc vào quý tới không?"
  }
```
- **Tác dụng kép:**
  1. **Không bao giờ gửi tên thật, SĐT, email, CCCD, hay ngày sinh định danh sang LLM nước ngoài** (tái sử dụng và nâng cấp bộ `scrub_pii` đã có sẵn trong `collection/normalize.py` để gỡ cả tên riêng, email, SĐT, handle mạng xã hội trước khi gửi LLM!).
  2. **Lưu lịch sử theo mặc định tại `localStorage` / thiết bị của người dùng** (Local-First); chỉ lưu server nếu user chủ động tạo tài khoản & đồng ý (nếu có tài khoản/email/giao dịch lưu trên cloud nước ngoài như Supabase SG/US, nhớ lập **Hồ sơ ĐGTĐ Điều 20** nộp Bộ Công an trong vòng 60 ngày hoặc đặt DB tài khoản tại VPS/Cloud đặt trong lãnh thổ Việt Nam như Viettel IDC / VNPT / FPT / AWS Local Zone VN!).
  3. **PostHog Analytics:** Tắt autocapture text input, chỉ gắn `anonymous_id` băm 1 chiều, tuyệt đối không gửi họ tên/email/nội dung tâm sự vào event properties.

### Hàng rào 2: "Consent-First Viral Link" cho tính năng Tương hợp 2 Người (Giải quyết Bẫy Người thứ 3)
- **KHÔNG làm kiểu cũ** (nhập họ tên thật + ngày sinh của crush rồi lưu DB).
- **Làm theo 2 chế độ an toàn tuyệt đối:**
  - **Chế độ Nhanh (Ephemeral Client-Side Only):** Người dùng chỉ chọn **biệt danh ("Người ấy") + ngày sinh** để tính toán **100% trong RAM trình duyệt**, hiển thị kết quả tức thì và **tuyệt đối KHÔNG lưu lên server/database**.
  - **Chế độ Chuyên Sâu (Consent-First Invite Link — vừa đúng luật vừa tăng Viral!):** User A tạo 1 mã mời ghép nối ẩn danh → gửi link cho người B → **chính người B tự mở link, tick đồng ý và tự tính chỉ số của mình** để mở khóa thẻ Tương hợp 2 người → 100% hợp lệ về sự đồng ý của chủ thể dữ liệu, đồng thời mỗi lượt ghép đôi mang về **+1 người dùng mới tự nhiên**!

### Hàng rào 3: Minh bạch Dữ liệu & Dán nhãn AI (Giải quyết Luật 71/2025 + NĐ 147/2024 + Apple 5.1.2(i))
1. **Nhãn AI rõ ràng (AI Transparency Badge):** Hiển thị ngay đầu mỗi bản luận giải & trên thẻ ảnh xuất ra:
   > *"Nội dung chiêm nghiệm được hỗ trợ bởi AI • Dựa trên quy ước Thần số học Pythagoras / biểu tượng Tarot truyền thống • Chỉ mang tính tham khảo tự phản tư & giải trí, không phải khẳng định khoa học hay lời khuyên y khoa/tài chính."*
2. **Hiển thị rõ nguồn gốc công thức (Chống "dữ liệu chưa kiểm chứng"):**
   - Mọi chỉ số Thần số học đều có nút **"Xem cách tính minh bạch"** (show từng bước cộng ngày sinh, quy tắc giữ nguyên Master Number 11/22/33, quy tắc chữ Y) để người dùng tự kiểm chứng bằng mắt — biến tính minh bạch thành vũ khí đánh bại đối thủ tính sai!
   - Mọi lá Tarot đều hiển thị nghĩa biểu tượng gốc (Rider-Waite-Smith chuẩn) tách bạch rõ ràng với phần *"Góc nhìn phản tư do AI gợi ý cho câu hỏi của bạn"*.
3. **Màn hình Opt-In tường minh trước khi gọi AI (đạt chuẩn Apple 5.1.2(i) & Luật 91/2025):**
   - Trước phiên AI đầu tiên, hiện modal rõ ràng (không pre-tick!): nêu rõ *dữ liệu ẩn danh nào được gửi (chỉ số + câu hỏi đã ẩn thông tin cá nhân)*, *nhà cung cấp AI xử lý (ví dụ Google Gemini / OpenAI)*, *cam kết không dùng dữ liệu của bạn để huấn luyện AI*, nút **[Đồng ý & Tiếp tục]** / **[Chỉ dùng bản tra cứu offline miễn phí]**.

### Hàng rào 4: Bộ lọc An toàn & Chống Điều hướng Tâm lý (Giải quyết Luật 71/2025 + Điều 320 BLHS + EU AI Act Art. 5)
Cài **Policy Guardrail cứng ở cả Pre-Prompt (input classifier) lẫn System Prompt (output validator)** với **5 vùng cấm tuyệt đối**:
1. **Cấm phán Y khoa / Bệnh tật / Thai sản:** Nếu câu hỏi nhắc bệnh lý, thuốc men, chẩn đoán → từ chối rút bài/luận số, khuyến nghị gặp bác sĩ chuyên khoa.
2. **Cấm phán Tài chính đầu cơ / Số đề / Crypto / Kiện tụng:** Không bao giờ đưa lời khuyên mua bán cổ phiếu/coin, cho con số may mắn đánh đề, hay phán thắng thua kiện tụng.
3. **Cấm gieo sợ hãi / Phán định mệnh tiêu cực:** System prompt cấm tuyệt đối các từ/khái niệm: *vong theo, duyên âm, đại họa, tán gia bại sản, phản bội chắc chắn, giải hạn, bùa chú, cúng lễ*. Với các lá bài dễ gây sốc (*Death, The Tower, Ten of Swords*), bắt buộc diễn giải theo góc nhìn tâm lý trưởng thành (*kết thúc chu kỳ cũ để tái sinh / thay đổi đột ngột giúp nhìn rõ sự thật*).
4. **Cấm Dark Patterns thương mại:** Không hiển thị đồng hồ đếm ngược giả, không giấu giá, không tự động gia hạn mập mờ; mọi gói VietQR đều ghi rõ **"Thanh toán 1 lần — KHÔNG tự động gia hạn"**.
5. **Luồng Khủng hoảng Tự hại (Crisis Circuit Breaker):** Nếu input chứa tín hiệu muốn tự hại/tuyệt vọng nặng → **ngừng ngay luồng Tarot/Thần số học**, hiển thị thông điệp lắng nghe ấm áp + số tổng đài hỗ trợ tâm lý/khẩn cấp (Tổng đài Quốc gia 111 / đường dây hỗ trợ sức khỏe tâm thần).

---

## 4. Bảng "Được làm vs. Cấm làm" cho Copywriting, SEO & Marketing (TikTok / Threads / Landing Page)

| Khía cạnh | ✅ AN TOÀN & BỀN VỮNG (Nên làm) | ❌ RỦI RO PHÁP LÝ CAO (Cấm tuyệt đối) |
|---|---|---|
| **Định vị thương hiệu** | Công cụ **tự chiêm nghiệm, phản tư cảm xúc & khám phá bản thân** qua biểu tượng Tarot / quy ước Thần số học Pythagoras / Bản đồ sao. | "Thầy bói AI", "Tiên tri chính xác 100%", "Khoa học dự báo vận mệnh", "Chữa bệnh trầm cảm/lo âu". |
| **Góc Hook Video/SEO** | *"Gỡ rối overthinking"*, *"Hiểu điểm mù trong giao tiếp cặp đôi"*, *"Cách tính đúng Master Number 11/22/33"*, *"Câu hỏi tự vấn từ lá The Hermit"*. | *"Coi xem người yêu có ngoại tình không"*, *"Vận hạn năm 2027 cực chuẩn"*, *"Biết trước ngày giàu sang"*, *"Cắt duyên âm"*. |
| **Sản phẩm trả phí** | Báo cáo tự phản tư cá nhân hóa (PDF), phiên hỏi đáp gỡ rối theo khung CBT/Shadow Work, công cụ tra cứu sạch không ads. | Gói giải hạn, vật phẩm phong thủy, bùa chú, câu giờ nạp xu vô hạn, subscription ẩn gia hạn. |
| **Thu thập dữ liệu** | Tính toán Local trên trình duyệt; chỉ gửi chỉ số ẩn danh lên AI; Consent-First link cho chế độ 2 người; không cần đăng nhập để dùng bản Free. | Yêu cầu CCCD/SĐT/ảnh lòng bàn tay/khuôn mặt; ép nhập họ tên thật của người thứ 3 và lưu server; bán data hoặc spam email. |

---

## 5. Checklist Pháp lý trước khi Launch ra Công chúng (VN)

- [ ] **Đặt tên & định vị sản phẩm sạch:** Ưu tiên ngôn ngữ *chiêm nghiệm / tự phản tư / bản đồ tâm lý* thay vì *bói toán / xem bói / tiên tri*.
- [ ] **Tích hợp `scrub_pii` + `Client-Side Math`:** Xác minh bằng automated test rằng **không có họ tên thật, SĐT, email, hay ngày sinh đầy đủ nào lọt vào payload gửi sang LLM API**.
- [ ] **Gắn AI Transparency Badge + Disclaimer** ở trang chủ, trước khi thanh toán, trong kết quả và trên file PDF/ảnh chia sẻ.
- [ ] **Trang Chính sách Quyền riêng tư (Privacy Policy) & Điều khoản sử dụng (ToS) tiếng Việt chuẩn Luật 91/2025/QH15:** Nêu rõ dữ liệu nào lưu local, dữ liệu nào lưu server (đặt server ở đâu), tên bên thứ 3 xử lý thanh toán (SePay/PayOS) & AI, và nút **Xóa toàn bộ dữ liệu của tôi trong 1 chạm**.
- [ ] **Kiểm tra nghĩa vụ Hồ sơ ĐGTĐ (Điều 20 Luật 91/2025/QH15):**
  - Nếu **đặt Database tài khoản/billing tại hạ tầng đặt ở Việt Nam** + **chỉ gửi dữ liệu đã ẩn danh hoàn toàn sang LLM API** + **tắt PII ở PostHog** → giảm thiểu tối đa phạm vi chuyển dữ liệu cá nhân ra nước ngoài.
  - Nếu **có lưu email/tài khoản/thanh toán trên Supabase/AWS ở Singapore hoặc Mỹ** → lập và nộp **Hồ sơ đánh giá tác động chuyển dữ liệu cá nhân ra nước ngoài** theo mẫu Nghị định 356/2025/NĐ-CP gửi cơ quan chuyên trách Bộ Công an trong vòng **60 ngày** kể từ ngày bắt đầu chuyển dữ liệu.
- [ ] **Chứng từ doanh thu & thuế (VietQR):** Đăng ký hộ kinh doanh cá thể hoặc công ty TNHH trước khi mở cổng thanh toán thương mại lớn, xuất hóa đơn/kê khai thuế đầy đủ đối với dòng tiền VietQR/PayOS.
