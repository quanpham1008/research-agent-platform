# Kiến trúc Chuyên sâu Trụ cột 5: Viral Consumer Distribution, Định vị Người dùng & Công nghệ Sản xuất Video 15–30s (TikTok / YouTube Shorts / Shareable Cards)

- **Ngày thực hiện:** 2026-12-19
- **Phạm vi:** Giải mã toàn bộ bí quyết kỹ thuật phía sau các video TikTok / YouTube Shorts 15–30s cực đẹp, mượt và chuyển đổi cao (2025–2026); khung **Định vị Người dùng (User Positioning)** cho phân phối viral; kiến trúc tự động hóa **Shareable Identity Cards (9:16 & 4:5)**, **TikTok Slideshow**, **Remotion Programmatic Video**, và quy trình **Hybrid UGC + Attribution** nối thẳng vào hệ sinh thái 7 Trụ cột.
- **Trạng thái:** Nghiên cứu & thiết kế kiến trúc — chưa sinh mã triển khai.

---

## 1. Giải mã bí mật: Họ làm các video 15–30s TikTok / YT Shorts "rất hay và đẹp" bằng cách nào?

Sai lầm lớn nhất của người mới là tưởng các video 15–30s cực đẹp trên TikTok/Shorts được làm bằng *"1 công cụ AI tạo video từ text"*. Thực tế năm 2025–2026, **video AI sinh toàn phần rất dễ bị nhìn ra giả (uncanny valley) và bị thuật toán TikTok/YouTube phạt "Unoriginal Content"**.

Các indie dev và consumer app tăng trưởng hàng trăm nghìn đến triệu USD/tháng thực chất dùng **4 dây chuyền sản xuất riêng biệt** tùy mục tiêu:

| Dây chuyền | Trông như thế nào? | Bộ công cụ chuẩn 2025–2026 | Mức độ tự động bằng AI Agent | Phù hợp nhất với |
|---|---|---|---|---|
| **1. Programmatic UI Motion Video (15–30s)** | Giao diện sắc nét như quảng cáo Apple/Linear, typography nhảy theo nhịp, con trỏ bấm mượt, phụ đề nổi từng chữ | **Remotion (React→MP4)** + **`npx remotion skills add`** + **`remocn`** + Claude Code/Antigravity + **ElevenLabs TTS** + **SFX clicks/whooshes** | 🟢 **90% tự động** (viết 1 template React, đổi props ra 20 biến thể hook/ngôn ngữ trong vài phút!) | Utility/SaaS, công cụ web, demo tính năng AI, ra mắt sản phẩm, kênh **YouTube Shorts / X / Threads** |
| **2. Craft Screen-Demo Stack (15–30s)** | Quay màn hình thật nhưng zoom mượt theo chuột, khung iPhone/Mac đẹp, text callout bật nảy, âm thanh giòn tai | **Screen Studio** (quay + auto-zoom) + **Jitter** ("Figma cho motion") + **Rive** (logo/hook động) + **CapCut** (cắt 1.5–2.5s/cảnh + beat-sync + SFX) | 🟡 **Bán tự động** (làm 1 video hero chất lượng đỉnh trong 1–2 giờ) | Hero video ghim đầu kênh, trang chủ, Product Hunt, App Store Preview |
| **3. TikTok Photo Slideshow / Carousel (6–8 ảnh 9:16)** | Chuỗi ảnh vuốt ngang cực đẹp (Hook chữ lớn → Nỗi đau → Lật mở App → CTA), tỷ lệ Save & Comment cao hơn video | **Playwright / Satori (`next/og`)** render từ `DESIGN.md` tokens → xuất **JPEG/WebP** *(TikTok API từ chối PNG!)* → **Postiz / TikTok Content Posting API** | 🟢 **95% tự động** (tự sinh hàng chục góc hook mỗi tuần từ pain point của Trụ cột 1) | Consumer/Healing VN & Global (Tarot, Thần số học, Lo âu, Học tập, Tài chính cá nhân) |
| **4. Hybrid UGC 15–30s (Cỗ máy chốt đơn mạnh nhất)** | 3 giây đầu người thật cầm điện thoại nói 1 câu cực thấm → cắt sang màn hình app thao tác 5–10s → kết quả bất ngờ | **Arcads / HeyGen** *(chỉ để test góc hook nhanh qua đêm)* → thắng góc nào thuê **Micro-Creator người thật** (**SideShift** cho Global / KOC nhỏ **100k–300k/clip + bonus view** tại VN) + **Spark Ads** | 🟡 **AI viết brief & test hook, Người thật quay bản chốt chuyển đổi** | Scale mạnh trên **TikTok VN / TikTok US / IG Reels** (mô hình *Cal AI, Quizard, Finch*) |

---

### Giải phẫu kỹ thuật: Điều gì khiến 1 video 15–30s trông "đắt tiền" và giữ chân người xem?

Đằng sau cảm giác *"sao video của họ đẹp và cuốn thế"* là **5 kỹ thuật cơ học cụ thể** (tất cả đều có thể mã hóa thành chuẩn trong Studio):

1. **Nhịp cắt thị giác 1.5–2.5 giây (Visual Pacing):** Không bao giờ để 1 khung hình đứng yên quá 2.5 giây. Cứ 1.5–2.5s phải có 1 thay đổi: đổi góc zoom, hiện thẻ mới, nhảy từ khóa, hoặc chuyển cảnh.
2. **Sound Design chiếm 50% cảm giác "mượt" (SFX Layer):** Các video demo UI đắt tiền KHÔNG chỉ có nhạc nền — họ lồng tiếng *pop nhẹ khi nút bật*, *click cơ học khi chọn thẻ*, *whoosh mờ khi chuyển cảnh*, và *chime êm khi hiện kết quả*. Bộ não tự động cảm nhận UI đó "xịn và phản hồi tức thì".
3. **Typography & Safe Zones chuẩn 9:16 (`1080 × 1920`):**
   - Toàn bộ chữ và UI quan trọng phải nằm trong **Vùng an toàn (Safe Zone)**: cách mép trên `≥ 220px`, cách mép dưới `≥ 420px` (tránh bị caption + tên kênh TikTok/Shorts che), cách mép phải `≥ 160px` (tránh bị cột nút Tim/Comment/Share che).
   - Phụ đề chạy nổi từng từ (**word-level karaoke highlight**) đồng bộ chính xác theo timestamp âm thanh (Whisper / ElevenLabs timestamps), chọn font tiếng Việt đậm rõ (như *Be Vietnam Pro ExtraBold*) có viền/bóng mềm dễ đọc trên mọi nền.
4. **Quy tắc "1 Video = Đúng 1 Tính năng Wow" (Không giảng bài):**
   - Người xem TikTok/Shorts không muốn xem tour giới thiệu 5 tính năng. Chỉ show **1 tương tác thỏa mãn nhất** (ví dụ: *chạm lật lá Tarot 3D phát sáng + hiện câu chữa lành trúng tim đen*, hoặc *kéo thanh mưa đêm + nhịp thở phồng xẹp êm ru*).
5. **Vòng lặp liền mạch (Seamless Loop):** Câu cuối giây 28 nối ngữ pháp thẳng về giây 0 (*"...và đó là lý do mà..."* → giây 0: *"...tôi xóa hết 3 app cũ để dùng đúng trang này"*) giúp đẩy **Average Watch Time vượt 100%**.

---

## 2. Định vị Người dùng trong Viral Consumer Distribution (User Positioning)

Sản xuất video đẹp nhưng **sai định vị người dùng** vẫn chỉ ra 500 views hoặc hàng trăm nghìn views mà **0 đơn hàng**. Trước khi tạo bất kỳ video hay thẻ chia sẻ nào, mọi sản phẩm trong Studio phải được định vị vào **Ma trận 4 Trục Tâm lý Viral**:

| Trục định vị tâm lý | Người dùng thực sự mua/xem vì điều gì? | Hành động tự nhiên của họ trên MXH | Góc Hook mạnh nhất (0–3s) | Format thắng cuộc | Ví dụ áp dụng cho Studio của bạn |
|---|---|---|---|---|---|
| **1. Identity & Ego Mirror (Bản sắc & Cái tôi)** | Muốn hiểu bản thân & **thể hiện cá tính** với bạn bè (*Co-Star, Spotify Wrapped, MBTI*) | **SHARE** lên Story/Threads/Zalo để khoe & hỏi *"mọi người ra gì?"* | *"Số chủ đạo của bạn nói lên lý do bạn hay overthinking lúc 2h sáng..."* | **Shareable Card 9:16** + **TikTok Slideshow** | **Tarot Tâm Lý & Thần Số Học Chữa Lành (GO #1)** |
| **2. Acute Pain Relief (Giải tỏa nỗi đau tức thì)** | Đang khó chịu ngay lúc đó (mất ngủ, lo âu, rối công việc) và cần cứu ngay | **SAVE** lại để tối dùng + bấm tìm công cụ ngay | *"Nếu 1 giờ sáng bạn vẫn chưa ngủ được, thử đúng 60 giây nhịp thở này..."* | **Slideshow hướng dẫn** + **Screen/Remotion Demo êm dịu** | **Ngủ sâu & Gỡ rối Lo âu Offline (GO #2)** |
| **3. Utility Shortcut / "Illegal Trick" (Đường tắt thông minh)** | Muốn tiết kiệm thời gian/tiền bạc hơn người khác (*Cal AI, Micro-SaaS*) | **SAVE** + **COMMENT** hỏi *"tên app/web là gì?"* | *"Tôi từng trả 200k/tháng cho [App X] cho đến khi tìm ra công cụ này..."* | **Remotion 15–20s UI Demo** + **Hybrid UGC 3s Hook** | **Hướng B (Utility / Micro-SaaS / Calculator / AI Tool)** |
| **4. Habit & Social Bond (Gắn kết & Thói quen)** | Không muốn cô đơn, muốn nuôi/chăm sóc hoặc đồng hành (*Finch, Duolingo*) | **TAG bạn bè** hoặc rủ người yêu dùng chung | *"Gửi ngay cho đứa bạn hay quên uống nước / hay thức khuya..."* | **Rive Character Hook** + **UGC kể chuyện** | Chỉ làm khi đã có asset Rive mạnh (giai đoạn Scale) |

### Bản đồ Định vị Kênh: Thị trường Việt Nam vs. US/Global

| Kênh | Hành vi người dùng đặc trưng | Định vị nội dung tối ưu | Lưu ý chuyển đổi |
|---|---|---|---|
| **TikTok VN** | Rất chuộng nội dung **gần gũi, POV đời thường, đồng cảm cảm xúc, Slideshow đọc nhanh**; ghét quảng cáo bóng bẩy kiểu TVC | Slideshow 6–8 ảnh + Hybrid UGC giọng tự nhiên (Bắc/Nam tự nhiên, tránh giọng AI cứng) | Gắn tên miền dễ nhớ cực ngắn trên màn hình (vì người Việt rất hay thoát ra mở Chrome gõ tên web thay vì bấm link bio!) |
| **Threads VN** *(Cực mạnh cho Gen Z VN 2025–2026!)* | Thích bàn luận tâm lý, chữa lành, tarot, overthinking, khoe ảnh kết quả **4:5** sắc nét | **Shareable Identity Card 4:5** + 1 câu hỏi mở kích thích bình luận | Chuyển đổi sang Web-first + VietQR **cực cao** vì bấm link trực tiếp mượt ngay trên điện thoại |
| **YouTube Shorts (VN & Global)** | Ưu tiên **giá trị hướng dẫn/utility** và **thời lượng 25–45s** để vượt ngưỡng tổng thời gian xem | **Remotion Programmatic UI Demo (25–35s)** có voiceover rõ ràng, sạch đẹp | Đuôi traffic dài (evergreen) tốt hơn TikTok — video vẫn kéo view đều sau 3–6 tháng |
| **TikTok US & IG Reels (Global)** | Cạnh tranh hook cực gắt; quen bấm App Store tìm tên app ngay sau khi xem UGC | Test 10 hook bằng Slideshow/Arcads → thuê creator **SideShift** quay bản thắng + **Spark Ads** | Phễu Web2App hoặc App Store + Onboarding câu hỏi *"Where did you hear about us?"* |

---

## 3. Kiến trúc Kỹ thuật của `Trụ cột 5 (Viral Distribution Engine)`

Nối liền mạch với `research-agent-platform` (Trụ cột 1), `DESIGN.md` + `visual-qa` (Trụ cột 2), và `PostHog` (Trụ cột 6):

```mermaid
flowchart LR
    R1["Trụ cột 1: Research<br/>(Verbatim Pain Quotes +<br/>Winning Hooks)"] --> HB["Hook & Script Bank<br/>(4 Positioning Angles)"]
    D2["Trụ cột 2: DESIGN.md<br/>(OKLCH + Vi Fonts +<br/>Safe Zones)"] --> SC["Engine A: Shareable Cards<br/>(next/og Satori / Playwright<br/>9:16 & 4:5 + Web Share API)"]
    D2 --> SL["Engine B: Slideshow Gen<br/>(6-8 Slides 1080x1920 JPEG/WebP<br/>-> Postiz / TikTok API Draft)"]
    D2 --> RM["Engine C: Remotion Video<br/>(React 15-30s + remocn +<br/>ElevenLabs + SFX -> MP4)"]
    HB --> SL & RM
    HB --> UGC["Engine D: Hybrid UGC Briefs<br/>(Arcads Fast Test -> Human Creator<br/>-> Spark Ads)"]

    SC & SL & RM & UGC --> DIST["Multi-Channel Distribution<br/>(TikTok | YT Shorts | Threads | IG)"]
    DIST --> ATTR["3-Layer Attribution<br/>1. ?ref= / UTM<br/>2. Onboarding Survey<br/>3. GSC Brand Search Lift"]
    ATTR --> PH["Trụ cột 6: PostHog<br/>(Hold Rate, Share Rate, CPI/CAC)"]
    PH -->|"Winning vs Losing Hooks"| R1
```

### 3.1. Engine A — Built-in Shareable Identity Cards (`9:16` & `4:5` + Web Share API 1 chạm)
- **Định dạng chuẩn:**
  - `1080 × 1920` (9:16) cho TikTok / Instagram Story / Facebook Story / Zalo.
  - `1080 × 1350` (4:5) cho Threads / Instagram Feed / Facebook Post.
- **Kỹ thuật render:**
  - Dùng **Next.js `next/og` (Satori)** cho các thẻ tối giản nhanh ở Edge (< 300ms, load file `.ttf/.otf` tiếng Việt trực tiếp như `BeVietnamPro-Bold.ttf` / `Lora-SemiBold.ttf` để 100% không vỡ dấu!).
  - Dùng **Playwright Server Render** nếu thẻ cần hiệu ứng CSS phức tạp (`backdrop-filter`, mesh gradient phức tạp, chữ dọc, noise texture).
- **Trải nghiệm chia sẻ 1 chạm (`navigator.share`):**
  - Fetch blob ảnh PNG/JPEG → bọc `new File([blob], "ket-qua.png", { type: "image/png" })` → kiểm tra `navigator.canShare({ files: [file] })` → gọi `navigator.share({ files, title, text, url: "https://domain.vn/r?ref=<user_code>&utm_source=share_card" })`.
  - Fallback tự động tải ảnh + copy link trên Desktop/trình duyệt chưa hỗ trợ.
  - **Kiểm soát chất lượng bằng Trụ cột 2:** Mọi template thẻ share bắt buộc chạy qua Playwright Visual QA test (chống cắt chữ tiếng Việt khi tên người dùng dài 30 ký tự!).

### 3.2. Engine B — TikTok Photo Slideshow Automation (`JPEG/WebP` + Draft-First Safety)
- **Cấu trúc 6–7 slide chuẩn chuyển đổi:**
  - *Slide 1 (Hook):* 1 câu chạm đúng định vị tâm lý, chữ cực lớn nằm gọn trong Safe Zone, ảnh nền có gu (`DESIGN.md`).
  - *Slide 2–4 (Agitation / Insight):* Đào sâu nỗi đau/tâm lý trích từ câu chữ thật của người dùng (từ Trụ cột 1) — tạo cảm giác *"sao nó hiểu mình thế?"*.
  - *Slide 5–6 (Soft Product Reveal):* Ảnh chụp giao diện sản phẩm thật (đã pass Visual QA Trụ cột 2), chỉ rõ đúng 1 giá trị nổi bật.
  - *Slide 7 (CTA + Comment Bait):* Kêu gọi lưu bài / bình luận từ khóa / tìm tên web ngắn gọn.
- **Chi tiết kỹ thuật bắt buộc (tránh lỗi API & khóa kênh):**
  - **Bắt buộc xuất `JPEG` hoặc `WebP`** (TikTok Content Posting API từ chối `PNG` ở Photo Mode!).
  - **Cơ chế Draft-First cho tài khoản mới:** Với kênh mới chưa qua kiểm duyệt API hoặc muốn ghép nhạc trend thủ công để tăng reach, đẩy bài qua **Postiz / TikTok API ở chế độ Draft (`INBOX`)** → mất đúng 15 giây bấm ghép nhạc trend + đăng trên điện thoại thật, vừa giữ độ tự nhiên 100% vừa không bị gắn cờ bot!

### 3.3. Engine C — Programmatic Video 15–30s bằng **Remotion + Coding Agent**
Đây là vũ khí lợi hại nhất dành riêng cho developer dùng **Claude Code / Antigravity CLI**:
- Khởi tạo package `@studio/video-engine` dùng **Remotion** + cài sẵn **`npx remotion skills add`** (tương thích thẳng vào `.agents/skills/` & `.claude/skills/`) + thư viện component **`remocn`**.
- **Tham số hóa để A/B Test hàng loạt:** Tách toàn bộ video thành `props` JSON (`hookText`, `painQuote`, `appScreenClip`, `voiceoverMp3`, `wordTimestamps`, `accentColor`, `locale: "vi" | "en"`).
  → Chỉ cần chạy 1 lệnh CLI để render **5 biến thể Hook khác nhau** của cùng 1 sản phẩm trong 2 phút, giữ nguyên chất lượng 1080×1920 30/60fps sắc nét tuyệt đối!
- **Lớp âm thanh bắt buộc:** Voiceover (ElevenLabs / giọng thật thu 20 giây) + bản nhạc nền nhẹ (-18dB đến -22dB) + **3–5 hiệu ứng SFX** (`pop.mp3`, `click.mp3`, `whoosh.mp3`, `chime.mp3`) gắn đúng frame chuyển cảnh trong Remotion `<Audio>`.

### 3.4. Engine D — Quy trình Hybrid UGC 2 Giai đoạn (Không đốt tiền oan)
1. **Giai đoạn Test Góc Hook (Ngày 1–7, chi phí gần $0):** Chạy 10–15 biến thể Slideshow + Remotion (hoặc vài clip AI hook test) để tìm ra **1–2 góc Hook có 3s Hold Rate > 65% và Save/Comment cao nhất**.
2. **Giai đoạn Nhân bản bằng Người thật (Khi đã thấy góc thắng):**
   - Viết brief đúng 1 trang (Hook 3s nguyên văn + 10s quay màn hình app bằng tay thật + CTA mềm) gửi cho 3–5 micro-creator thật (**VN:** sinh viên/KOC 5k–30k followers với mức **100k–300k/clip + thưởng 50k–100k mỗi 10k views**; **Global:** nền tảng **SideShift** nhắm organic CPM < $3).
   - Clip nào nổ organic → xin mã **Spark Ads** đẩy ngân sách trực tiếp từ chính tài khoản creator đó.

---

## 4. Thuật toán 2025–2026, Benchmarks Đánh giá & Chống Bóp Reach

### 4.1. Ngưỡng chỉ số "Đủ Tốt" cho Video 15–30s (Cổng đánh giá Trụ cột 5)

| Chỉ số | Ngưỡng Cảnh báo (Sửa Hook/Pacing) | Ngưỡng Đạt chuẩn (Ổn định) | Ngưỡng Viral / Scale |
|---|---:|---:|---:|
| **3-Second Hold Rate** *(Chose to View)* | < 50% | 55–68% | **≥ 70%** |
| **Avg Watch Time (Video 15–30s)** | < 40% | 50–64% | **≥ 65%** (hoặc > 100% nhờ loop) |
| **Save + Share Rate / Views** | < 1% | 1.5–3% | **≥ 4–5%** |
| **Product Share Card Rate** *(Trụ cột 5 nội sinh)* | < 5% | 10–14% | **≥ 15%** người hoàn thành tool tải/share |
| **FYP / Shorts Feed Traffic %** | < 30% *(dấu hiệu bóp reach!)* | 65–80% | **≥ 85%** |

### 4.2. Luật sống còn chống "Unoriginal AI Penalty" & Bóp Reach (2025–2026)
1. **Tuyệt đối không dùng "Faceless AI Slop":** Video ghép stock miễn phí + giọng TTS robot + không có giao diện sản phẩm thật/câu chuyện gốc rất dễ bị TikTok & YouTube lọc khỏi FYP/Shorts Feed hoặc mất đề xuất hoàn toàn.
2. **KHÔNG xóa video ít view:** Xóa liên tục và đăng lại file trùng hash là nguyên nhân hàng đầu khiến tài khoản bị giảm phân phối. Nếu muốn ẩn, chỉ chuyển sang *Private/Only me* và đổi hẳn góc hook + cấu trúc khung hình cho video sau.
3. **Minh bạch nhãn AI khi cần:** Bật công tắc *"AI-generated content"* nếu video có nhân vật/cảnh người thật tổng hợp photorealistic; còn video **Remotion UI Motion Graphics** quay/dựng giao diện sản phẩm thật là đồ họa chuyển động (motion graphics), không bị xếp vào deepfake.

### 4.3. Hệ thống Đo lường 3 Tầng Attribution (Bí quyết tránh "mù nguồn đơn")
Phần lớn người xem TikTok/Shorts **không bấm link ở bio** — họ nhớ tên app/web rồi tự mở Google/App Store gõ tìm. Vì vậy Trụ cột 5 kết hợp với Trụ cột 6 & 4 dùng **3 tầng đo song song**:
1. **Tầng 1 — Deterministic Link (`?ref=` / UTM):** Đo trực tiếp traffic từ Shareable Card (`utm_source=share_card`), Threads, link bio và QR code.
2. **Tầng 2 — Onboarding Self-Reported Attribution (1 câu hỏi 2 giây):** Hỏi ngay khi user tạo tài khoản hoặc trước màn hình thanh toán: *"Bạn biết đến [Tên App] từ đâu?"* (`TikTok` / `Threads` / `YouTube Shorts` / `Google` / `Bạn bè gửi thẻ`). Đây là nguồn dữ liệu chuẩn xác nhất mà *Cal AI* và các app triệu đô dùng.
3. **Tầng 3 — Brand Search Lift (Nối thẳng với `seo-growth-engine`):** Đo độ vọt lượt tìm kiếm tên thương hiệu trên Google Search Console trong vòng 24–48 giờ sau khi 1 video/slideshow chạm > 20.000 views.

---

## 5. Tổng kết: Hoàn tất 100% Bản Thiết kế Kiến trúc cho Cả 7 Trụ cột

Đến thời điểm này, toàn bộ **Autonomous Product Studio 7 Trụ cột** đã được nghiên cứu sâu, kiểm chứng số liệu 2025–2026 và khóa chặt thành 4 tài liệu kiến trúc liên thông:

| Trụ cột | Trạng thái hiện tại | Tài liệu tham chiếu / Hệ thống |
|---|---|---|
| **1. Research & 14-Day Validation** | ✅ Đã chạy live (`research-agent-platform`) + có chuẩn 14-day Gate | `reports/autonomous-product-studio-7-pillars-research-2026-12-19.md` |
| **2. Brand, UI/UX Craft, Motion & Visual QA** | 📐 Đã xong Spec kỹ thuật Dual-Agent (Playwright + axe-core + VLM Judge + Stop Hooks) | `reports/pillar2-pillar7-technical-architecture-2026-12-19.md` |
| **3. Monorepo Factory & Dual-Rail Billing** | 📐 Đã xong Spec kỹ thuật (Turborepo + Postgres Schema + SePay/payOS + Stripe + RevenueCat v2) | `reports/pillar3-pillar6-technical-architecture-2026-12-19.md` |
| **4. Organic SEO Growth** | ✅ Đã xây xong (`seo-growth-engine`) | `/home/quanpv/project/seo-growth-engine` |
| **5. Viral Consumer Distribution (15–30s & Cards)** | 📐 Đã xong Spec kỹ thuật (Remotion + Slideshow + Shareable Cards 9:16/4:5 + Hybrid UGC + 3-Layer Attribution) | `reports/pillar5-viral-distribution-architecture-2026-12-19.md` |
| **6. PostHog AI FinOps & Kill/Scale Governance** | 📐 Đã xong Spec kỹ thuật (`$ai_generation` + Server Revenue + TFVC/Override/CPAO/Margin + Telegram Alerts) | `reports/pillar3-pillar6-technical-architecture-2026-12-19.md` |
| **7. Agent Evals & GEPA Self-Optimization** | 📐 Đã xong Spec kỹ thuật (Capability/Regression `pass^3` + Human Calibration + `gepa.optimize_anything` PR loop) | `reports/pillar2-pillar7-technical-architecture-2026-12-19.md` |
