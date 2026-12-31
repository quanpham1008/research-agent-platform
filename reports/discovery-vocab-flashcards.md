# Báo cáo Nghiên cứu Thị trường, Đối thủ & Mong muốn Người dùng — Language Vocabulary & Flashcard Learning Apps

- **Watch slug:** `vocab-flashcards`
- **Thời điểm tạo:** 2026-12-20 23:00 UTC
- **Thị trường:** VN, US, CN
- **Chế độ trích xuất:** `heuristic_lexicon` *(tất định theo lexicon đa ngôn ngữ + review 1–5★ + kiểm chứng Google Trends live; có thể chạy thêm tầng LLM trong giờ mở AI gateway 05:45–17:30 VN)*

---

## 1. Tổng quan mẫu dữ liệu thu thập (Data Coverage)

- **Tổng số bản ghi trong kho `items`:** **2199**
- **Số tác giả duy nhất (đã băm HMAC):** **1779**
- **Số tín hiệu pain point lọc được (sau loại review 4–5★ & dedup cross-post):** **353**
- **Số app đối thủ thu thập được từ App Store / Google Play:** **25**
- **Số mong muốn / yêu cầu tính năng cụ thể trích được từ lời người dùng:** **64** · **Số câu chuyện bỏ app / chuyển đổi:** **20**

| Nền tảng | Số bản ghi | Thị trường | Số bản ghi | Loại nội dung | Số bản ghi |
|---|---:|---|---:|---|---:|
| `v2ex` | 760 | `CN` | 1103 | `review` | 1176 |
| `app_store` | 633 | `US` | 606 | `comment` | 815 |
| `google_play` | 568 | `VN` | 490 | `search_result` | 76 |
| `hackernews` | 107 |  |  | `post` | 57 |
| `web` | 96 |  |  | `video` | 30 |
| `youtube` | 35 |  |  | `app_listing` | 25 |
|  |  |  |  | `page` | 20 |

---

## 2. Nghiên cứu Người dùng: Phân khúc (Personas), JTBD & Mong muốn cụ thể

### 2.1. Các phân khúc người dùng thực tế tìm thấy trong dữ liệu

#### Persona 1: Người dùng bản địa hóa (Tiếng Việt/dữ liệu địa phương) & Chia sẻ gia đình/nhóm
- **Quy mô tín hiệu:** **122 tác giả duy nhất** (127 đề cập) · Thị trường `CN, US, VN` · Nền tảng `app_store, google_play, hackernews, v2ex, web, youtube`.
- **Jobs-to-be-Done:** Khi tôi dùng app trong bối cảnh địa phương hoặc cùng gia đình/đồng đội, tôi muốn ngôn ngữ/dữ liệu bản địa đầy đủ và chia sẻ dễ dàng giữa nhiều thiết bị.
- **Khẩu vị trả tiền (Pricing / WTP):** Chấp nhận gói gia đình/nhóm hợp lý nếu hỗ trợ bản địa tốt hơn hẳn các app quốc tế.
- **Tiếng nói thực của phân khúc này:**
  - `[app_store/VN ⭐1/5]` *(author `9aadfaf1`)*: "conflict in pricing. when you try to gift duolingo super to someone, doulingo will charge you $119/year which way more expensive than purchase duolingo for the whole family" — [nguồn](https://itunes.apple.com/vn/review?id=570060128&type=Purple%20Software)
  - `[hackernews/US]` *(author `0b592ec7`)*: "It has a Next.js web app for venue owners, a React Native app for players, a Node.js and PostgreSQL API, and payments that split at source and settle to each venue's bank account. Live: https://vantarsports.com How it is built: https://gith…" — [nguồn](https://news.ycombinator.com/item?id=50751192)

#### Persona 2: Người dùng hằng ngày cần tối giản, thao tác nhanh, sạch quảng cáo
- **Quy mô tín hiệu:** **81 tác giả duy nhất** (82 đề cập) · Thị trường `CN, US, VN` · Nền tảng `app_store, google_play, hackernews, v2ex, web, youtube`.
- **Jobs-to-be-Done:** Khi tôi mở app mỗi ngày để giải quyết việc lõi, tôi muốn thao tác xong trong vài giây mà không bị popup quảng cáo, paywall dày đặc hay giao diện rườm rà cản trở.
- **Khẩu vị trả tiền (Pricing / WTP):** Ghét subscription đắt đỏ & quảng cáo che màn hình; ưa bản Free sạch hoặc mua đứt một lần giá hợp lý.
- **Tiếng nói thực của phân khúc này:**
  - `[app_store/VN ⭐1/5]` *(author `8116b7cc`)*: "Trả lại chương trình học từ offline. Trả lại giao diện cũ điiiii mà nhà phát hành ơi đang cần học offline mọi lúc mọi nơi mà giờ đổi hết vậy sao được Quảng cáo thì tràn lan học được 2 từ qc gần chục lần" — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
  - `[hackernews/US]` *(author `af9e59cd`)*: "A simple app like this ought to have only one point of tracking: data linked to you, other data (the in-app learning tracking). I feel for those whose only option for revenue is to leverage ads, but that well was permanently poisoned for me…" — [nguồn](https://news.ycombinator.com/item?id=50387886)

#### Persona 3: Người dùng đã trả phí (VIP/Pro) nhưng gặp lỗi sync, đổi máy hoặc cập nhật hỏng
- **Quy mô tín hiệu:** **69 tác giả duy nhất** (74 đề cập) · Thị trường `CN, US, VN` · Nền tảng `app_store, google_play, hackernews, v2ex, web`.
- **Jobs-to-be-Done:** Khi tôi tin tưởng mua bản trả phí và gắn bó lâu dài, tôi muốn dữ liệu đồng bộ ổn định giữa các thiết bị (kể cả iOS ↔ Android) và không bị cập nhật phá vỡ luồng làm việc.
- **Khẩu vị trả tiền (Pricing / WTP):** Sẵn sàng trả tiền rõ ràng (đã có lịch sử mua Pro/Lifetime), nhưng mất niềm tin rất nhanh nếu trừ tiền oan hoặc mất dữ liệu.
- **Tiếng nói thực của phân khúc này:**
  - `[app_store/VN ⭐1/5]` *(author `e3a763e1`)*: "Lifetime subscription. Tôi từng trả tiền gói lifetime tại sao bây giờ quay lại thì mất subcription ? Tôi dùng từ version cũ của app rồi" — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
  - `[hackernews/US]` *(author `2cb9f601`)*: "I lost the ability to: * Listen to music while watching a video (iPadOS does not allow multiple audio sources at once; playing a YouTube video while playing a song on Apple Music wasn't allowed) * Quickly edit photos (I had 400 GB+ photos t…" — [nguồn](https://news.ycombinator.com/item?id=50167091)

#### Persona 4: Power user coi trọng Offline / Local-first, quyền riêng tư & xuất dữ liệu mở
- **Quy mô tín hiệu:** **65 tác giả duy nhất** (69 đề cập) · Thị trường `CN, US, VN` · Nền tảng `app_store, google_play, hackernews, v2ex, web, youtube`.
- **Jobs-to-be-Done:** Khi tôi tích lũy dữ liệu cá nhân quan trọng, tôi muốn dùng được offline không ép tài khoản cloud độc quyền và xuất được file chuẩn (CSV/PDF/Excel/Markdown) bất cứ lúc nào.
- **Khẩu vị trả tiền (Pricing / WTP):** Rất chuộng mua đứt (one-time purchase), lưu local/BYO-cloud (Google Drive, iCloud, OneDrive) và không vendor lock-in.
- **Tiếng nói thực của phân khúc này:**
  - `[app_store/VN ⭐1/5]` *(author `8116b7cc`)*: "Trả lại chương trình học từ offline. Trả lại giao diện cũ điiiii mà nhà phát hành ơi đang cần học offline mọi lúc mọi nơi mà giờ đổi hết vậy sao được Quảng cáo thì tràn lan học được 2 từ qc gần chục lần" — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
  - `[hackernews/US]` *(author `2cb9f601`)*: "I lost the ability to: * Listen to music while watching a video (iPadOS does not allow multiple audio sources at once; playing a YouTube video while playing a song on Apple Music wasn't allowed) * Quickly edit photos (I had 400 GB+ photos t…" — [nguồn](https://news.ycombinator.com/item?id=50167091)

#### Persona 5: Người bận rộn cần tự động hóa, nhận diện thông minh & nhắc nhở chuẩn
- **Quy mô tín hiệu:** **48 tác giả duy nhất** (56 đề cập) · Thị trường `CN, US, VN` · Nền tảng `app_store, hackernews, v2ex, web`.
- **Jobs-to-be-Done:** Khi tôi lặp lại tác vụ thủ công mỗi ngày, tôi muốn app tự động nhận diện (scan/OCR/AI/đồng bộ) hoặc nhắc đúng lúc, để tiết kiệm thời gian và không bỏ sót.
- **Khẩu vị trả tiền (Pricing / WTP):** Sẵn sàng trả gói Pro vừa phải nếu tính năng tự động/nhận diện thực sự chính xác và tiết kiệm công sức.
- **Tiếng nói thực của phân khúc này:**
  - `[app_store/VN ⭐1/5]` *(author `70529ef9`)*: "mình có mua tài khoản học 1 năm nhưng không thấy bên app gửi mã xác nhận bên gmail hoặc kích hoạt tài khoản hoc cho mình chẳng hạn trong khi đã chuyển tiền đủ rồi.Nhắn tin gửi gmail xin giải quyết từ FB thì chỉ toàn tin nhắn tự động rep lại…" — [nguồn](https://itunes.apple.com/vn/review?id=1484058499&type=Purple%20Software)
  - `[app_store/US ⭐1/5]` *(author `dc1be934`)*: "Not good. Not a very good program at all I have to type most things in because it won’t scan it right or copy it right" — [nguồn](https://itunes.apple.com/us/review?id=669486043&type=Purple%20Software)
  - `[hackernews/US]` *(author `71aa91ae`)*: "along with really nice ui/ux - like custom elements for email drafts, flashcards, instructions and checklists that not only stand out from all the paragraphs of text we are familiar with AI but these "cards" or "widgets" are also interactiv…" — [nguồn](https://tryhello.app)

### 2.2. Mong muốn & Yêu cầu tính năng cụ thể từ lời người dùng (Explicit Feature Wishes)

*(Trích trực tiếp từ các review 1–4★ và bình luận có cấu trúc 'ước gì / mong app / thêm tính năng / please add / wish it had / 希望 / 最好支持')*

| Nhóm mong muốn | Số yêu cầu tìm thấy | Mong muốn tiêu biểu nguyên văn từ người dùng |
|---|---:|---|
| **Yêu cầu tính năng cụ thể khác** | 26 | "please add a feature that allows us to reduce text size." |
| **Thao tác nhanh, widget & giao diện tối giản** | 11 | "I wish there were more languages cuz the online version is confusing and dosent work for me" |
| **Tự động hóa, nhận diện thông minh & nhắc nhở (Scan / OCR / AI / Reminder)** | 11 | "Would be nice if it were less gamified and if they quit pushing so many irrelevant flashcard sets on me." |
| **Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)** | 9 | "Quảng cáo. Quá nhiều quảng cáo, bấm vô 1 cái gì đó là quảng cáo. Mong app khắc phục" |
| **Xuất / Nhập dữ liệu mở (CSV / PDF / Excel / Markdown)** | 3 | "(The only thing missing is handwriting input :) [0] https://en.wikipedia.org/wiki/Precision_teaching" |
| **Thống kê, báo cáo tiến độ & tùy biến linh hoạt** | 3 | "Would be nice." |
| **Chia sẻ nhóm/gia đình & Bản địa hóa (Tiếng Việt / Dữ liệu địa phương)** | 1 | "使用体验. 可以手写单词这点我觉得很不错，就是如果能出看英文写中文的功能就更好了，然后就是单词上限会有点阻碍背单词，签到老是图标不同😭" |

**Chi tiết các mong muốn nổi bật kèm nguồn kiểm chứng:**
- **Yêu cầu tính năng cụ thể khác** (26 yêu cầu):
  - `[app_store/US ⭐2/5]`: "please add a feature that allows us to reduce text size." — [nguồn](https://itunes.apple.com/us/review?id=546473125&type=Purple%20Software)
  - `[app_store/US ⭐3/5]`: "Please add the retention rate after every study session to see how many words were learned and how many mistakes were made" — [nguồn](https://itunes.apple.com/us/review?id=1573585542&type=Purple%20Software)
  - `[app_store/VN ⭐5/5]`: "Mình đã dùng app rất lâu từ trước, app rất bổ ích và giúp mình tăng vốn từ vựng, rất vui khi nhìn thấy sự phát triển từ nhà phát hành, lúc trước mình cũng có góp ý về mở rộng thêm collocations và idioms thì tuyệt." — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
- **Thao tác nhanh, widget & giao diện tối giản** (11 yêu cầu):
  - `[google_play/US ⭐2/5]`: "I wish there were more languages cuz the online version is confusing and dosent work for me" — [nguồn](https://play.google.com/store/apps/details?id=com.quizlet.quizletandroid)
  - `[app_store/VN ⭐5/5]`: "Ước gì Quizlet có chức năng “gợi ý đáp án” thay vì chỉ hiện thị mỗi đáp án đúng khi chưa biết câu trả lời." — [nguồn](https://itunes.apple.com/vn/review?id=546473125&type=Purple%20Software)
  - `[app_store/US ⭐5/5]`: "If only apps like this were more commonplace and not crushed by the algorithm, the world would be a better place. Only note is that I wish there was a way to import from a file, such as CSV format." — [nguồn](https://itunes.apple.com/us/review?id=6761742005&type=Purple%20Software)
- **Tự động hóa, nhận diện thông minh & nhắc nhở (Scan / OCR / AI / Reminder)** (11 yêu cầu):
  - `[google_play/US ⭐1/5]`: "Would be nice if it were less gamified and if they quit pushing so many irrelevant flashcard sets on me." — [nguồn](https://play.google.com/store/apps/details?id=com.quizlet.quizletandroid)
  - `[hackernews/US]`: "Would love to get some feedback, especially on the AI conversation, as that's the most challenging part of the app I've found so far" — [nguồn](https://news.ycombinator.com/item?id=49693814)
  - `[hackernews/US]`: "- Find gaps and contradictions: Surface missing pieces and conflicting claims." — [nguồn](https://news.ycombinator.com/item?id=49625193)
- **Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)** (9 yêu cầu):
  - `[app_store/VN ⭐3/5]`: "Quảng cáo. Quá nhiều quảng cáo, bấm vô 1 cái gì đó là quảng cáo. Mong app khắc phục" — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
  - `[app_store/VN ⭐2/5]`: "Hello. Em đăng ký pro rồi nhưng app hay lỗi quá ạ, mong ad khắc phục" — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
  - `[google_play/US ⭐3/5]`: "it's really good for studying but I wish it would be free for everyone." — [nguồn](https://play.google.com/store/apps/details?id=com.quizlet.quizletandroid)
- **Xuất / Nhập dữ liệu mở (CSV / PDF / Excel / Markdown)** (3 yêu cầu):
  - `[hackernews/US]`: "(The only thing missing is handwriting input :) [0] https://en.wikipedia.org/wiki/Precision_teaching" — [nguồn](https://news.ycombinator.com/item?id=50669856)
  - `[v2ex/CN]`: "100124 感谢 op 我记得之前有人总结过看懂经济学人的单词，要是能自己导入词库就好了。" — [nguồn](https://www.v2ex.com/t/863238#r_11830733)
  - `[app_store/VN ⭐5/5]`: "Cảm nhận và đề xuất của mình. Đề xuất: Mình mong các các bạn sản xuất thêm nhiều app nữa để tạo nên một hệ sinh thái app học tiếng anh từ học thuộc đến nhận xét giọng đọc thậm chí có bài test ban riêng.App ơi mong app giữ như thế này dày dà…" — [nguồn](https://itunes.apple.com/vn/review?id=6798151507&type=Purple%20Software)

### 2.3. Lý do bỏ app cũ, chuyển đổi đối thủ & Cách xoay xở hiện tại (Switching Triggers & Workarounds)

- `[app_store/VN ⭐1/5]` *(author `e3a763e1`)*: "Lifetime subscription. Tôi từng trả tiền gói lifetime tại sao bây giờ quay lại thì mất subcription ? Tôi dùng từ version cũ của app rồi" — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
- `[app_store/US ⭐2/5]` *(author `dc7b3969`)*: "Been using this app for about two years now but looking for an alternative now." — [nguồn](https://itunes.apple.com/us/review?id=1573585542&type=Purple%20Software)
- `[app_store/US ⭐1/5]` *(author `97fd719d`)*: "This is a hint that I should switch to the paid version." — [nguồn](https://itunes.apple.com/us/review?id=1573585542&type=Purple%20Software)
- `[app_store/US ⭐3/5]` *(author `10dc7490`)*: "I generally really like the app but there's one very annoying bug where it closes out of the app when switching to a different app." — [nguồn](https://itunes.apple.com/us/review?id=1573585542&type=Purple%20Software)
- `[hackernews/US]` *(author `6fe9e564`)*: "Built my own app, currently focused on having it generate stories for me at my level, and also doing FSRS flashcards, using words that i lookup." — [nguồn](https://news.ycombinator.com/item?id=49657412)
- `[hackernews/US]` *(author `366a9af1`)*: "Show HN: I moved to Barcelona and outgrew Duolingo, so I built this. Last September I moved to Barcelona for a university exchange and thought it was the perfect moment to finally learn Spanish." — [nguồn](https://noentiendo.app)

---

## 3. Nghiên cứu Đối thủ: Họ đang có gì & Đang làm tệ ở đâu?

### 3.1. Ma trận tính năng Đối thủ (Có tốt vs. Có nhưng lỗi bị chê vs. Thiếu)

*(Đọc từ mô tả store + đối chiếu trực tiếp với review 1–3★ và 4–5★ của chính app đó)*

| App đối thủ | Store/TT | Rating | 1–3★/Tổng | UX / Nhanh | Tự động / Smart | Sync đa thiết bị | Offline / Backup | Xuất dữ liệu | Thống kê / Tùy biến | Chia sẻ / Bản địa | Giá / Quảng cáo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| [Quizlet: AI-powered flashcar](https://apps.apple.com/vn/app/quizlet-ai-powered-flashcards/id546473125?uo=4) | `ap/VN` | 4.78 | 44/92 | ⚠️ Lỗi/Chê (2) | ⚠️ Lỗi/Chê (2) | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (2) | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (7) |
| [百词斩-背单词、学英语日语韩语法语](https://apps.apple.com/cn/app/%E7%99%BE%E8%AF%8D%E6%96%A9-%E8%83%8C%E5%8D%95%E8%AF%8D-%E5%AD%A6%E8%8B%B1%E8%AF%AD%E6%97%A5%E8%AF%AD%E9%9F%A9%E8%AF%AD%E6%B3%95%E8%AF%AD/id557545298?uo=4) | `ap/CN` | 4.81 | 43/60 | ⚠️ Lỗi/Chê (8) | ✅ Có | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có |
| [Duolingo: Language & Chess](https://apps.apple.com/vn/app/duolingo-language-chess/id570060128?uo=4) | `ap/VN` | 4.77 | 28/60 | ✅ Có | ⚠️ Lỗi/Chê (2) | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ⚠️ Lỗi/Chê (2) | ⚠️ Lỗi/Chê (9) |
| [Quizlet: More than Flashcard](https://play.google.com/store/apps/details?id=com.quizlet.quizletandroid) | `go/US` | 4.67 | 23/86 | ⚠️ Lỗi/Chê (2) | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ⚠️ Lỗi/Chê (4) |
| [Flash Cards Flashcards Maker](https://apps.apple.com/us/app/flash-cards-flashcards-maker/id669486043?uo=4) | `ap/US` | 4.45 | 20/30 | ✅ Có | ✅ Có | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ⚠️ Lỗi/Chê (8) |
| [Learn English Vocabulary App](https://apps.apple.com/vn/app/learn-english-vocabulary-app/id1269475271?uo=4) | `ap/VN` | 4.61 | 14/30 | ⚠️ Lỗi/Chê (2) | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (5) |
| [MochiVocab - Học tiếng Anh](https://play.google.com/store/apps/details?id=com.mochimochi.android.en) | `go/VN` | 4.66 | 11/51 | ✅ Có | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có |
| [Flashcards World](https://play.google.com/store/apps/details?id=flashcards.words.words) | `go/US` | 4.63 | 10/40 | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ |
| [MochiVocab - Learn English](https://apps.apple.com/vn/app/mochivocab-learn-english/id1484058499?uo=4) | `ap/VN` | 4.72 | 10/31 | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có |
| [Noji (formerly Anki Pro)](https://apps.apple.com/us/app/noji-formerly-anki-pro/id1573585542?uo=4) | `ap/US` | 4.58 | 10/30 | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ✅ Có | ⚠️ Lỗi/Chê (2) |
| [Brainscape: Study Flashcards](https://play.google.com/store/apps/details?id=com.brainscape.mobile.portal) | `go/US` | 4.70 | 8/51 | ✅ Có | ✅ Có | ✅ Có | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (3) |
| [Flashcard maker](https://play.google.com/store/apps/details?id=com.alpaca.flashcardsmaker) | `go/US` | 4.54 | 7/56 | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ✅ Có | ✅ Có | ✅ Có | ✅ Có |

**Đối thủ được người dùng tự nhắc nhiều nhất trên diễn đàn/web (V2EX, HN, Web, YouTube):** **不背单词** (35), **百词斩** (27), **墨墨背单词** (26), **Học tiếng Anh** (24), **Quizlet** (17), **Duolingo** (12), **Brainscape** (6), **Flash Cards Flashcards Maker** (1), **Flashcard maker** (1), **AnkiDroid Flashcards** (1)

### 3.2. Phân tích sâu từng đối thủ lớn (Competitor Teardown)

#### [Quizlet: AI-powered flashcards](https://apps.apple.com/vn/app/quizlet-ai-powered-flashcards/id546473125?uo=4) (`app_store` · `VN` · 4.78★, 1,154,348 đánh giá)
- **Nhà phát triển:** Quizlet Inc · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-12-10` · **Mẫu review thu được:** 92 (44 review 1–3★ / 48 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** UX / Nhanh (2 review 1–3★), Tự động / Smart (2 review 1–3★), Thống kê / Tùy biến (2 review 1–3★), Giá / Quảng cáo (7 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "PLEASE TAKE MY SUGGESTIONS INTO CONSIDERATION !. Ước gì Quizlet có chức năng “gợi ý đáp án” thay vì chỉ hiện thị mỗi đáp án đúng khi chưa biết câu trả lời. Đặc biệt, người sáng lập nên thay…"
  - 👍 "Highlighted words in flashcards. This app has helped me get through so many tests but the reason it only gets 4 stars is because the highlight option for the flashcards are hit or miss. I ha…"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] Take AI out of our Study’s: I am a long time quizlet user. I’m talking I used it in high school, undergrad, and started to for my grad program. Not anymore. Ever since the introduction…"
  - 👎 "[⭐1] Glitchy and bugging out all the time: I really loved Quizlet, so much so that I bought and renewed my subscription. In the last several months, I have been constantly battling new glitc…"
  - 👎 "[⭐1] Love Letter from a Student: What I love so much about quizlet as a student working part time is how all methods to studying are paywalled. Another thing I admire is the blast of Ads eve…"

#### [百词斩-背单词、学英语日语韩语法语](https://apps.apple.com/cn/app/%E7%99%BE%E8%AF%8D%E6%96%A9-%E8%83%8C%E5%8D%95%E8%AF%8D-%E5%AD%A6%E8%8B%B1%E8%AF%AD%E6%97%A5%E8%AF%AD%E9%9F%A9%E8%AF%AD%E6%B3%95%E8%AF%AD/id557545298?uo=4) (`app_store` · `CN` · 4.81★, 1,744,708 đánh giá)
- **Nhà phát triển:** Chengdu Chaoaixuexi Technology Co, Ltd · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-12-01` · **Mẫu review thu được:** 60 (43 review 1–3★ / 17 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** UX / Nhanh (8 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "望改进. 之前的建议:蓝色背景和黑色字体看着很费眼，还是没优化，另外，单词大多不止一个词义，希望在四选一词义里面不要只注明一个词义，而是注明多个词义。"
  - 👍 "嘿嘿. 这个很可以啊 就像玩游戏一样 感觉知识以一种不一样的方式进入我的大脑 就是希望能设置更多的功能 就比如可以把自己的衣服转赠给同桌或好友"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] 非常差: 恶意使用艺人黑称玩梗博流量 不仅完全漠视不尊重粉丝群体 也展现了贵司职员低下的素质和恶俗的价值观 如此高傲低俗的公司所运营的软件也绝无信誉可言 一路走坏"
  - 👎 "[⭐1] 什么土豆服务器: 我单词PK到一半一个闪退默认我输了，连续8把都这样，要不要我给你们寄两斤土豆改良一下，什么垃圾玩意"
  - 👎 "[⭐1] 没有理由的毫无原因的移除前几名 这种管理方式很垃圾: 很影响者个软件的使用心情 即使不是技术问题 管理方式很大问题 各种平台垃圾软件还知道给个理由选项"

#### [Duolingo: Language & Chess](https://apps.apple.com/vn/app/duolingo-language-chess/id570060128?uo=4) (`app_store` · `VN` · 4.77★, 1,743,565 đánh giá)
- **Nhà phát triển:** Duolingo, Inc · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-12-09` · **Mẫu review thu được:** 60 (28 review 1–3★ / 32 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** Tự động / Smart (2 review 1–3★), Chia sẻ / Bản địa (2 review 1–3★), Giá / Quảng cáo (9 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Học rất vui lắm. Học rất ok nhưng đang học giữa chừng bị thoát ra Cho quảng cáo 10 giây là được. Cho dùng super Duolingo 1 tuần được không. Hãy cho thêm môn mỹ thuật vào.Nó giúp tôi mở rộng…"
  - 👍 "Chào duolingo. Tôi rất tích học duolingo nhưng tôi ko quen nói mà tôi cứ học xon là hết năng lượng.Tôi mong duolingo giúp mọi người có năng lượng vô tận luôn ko cần phải đăng kí"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] ⚠️ WARNING ABOUT SUPER DUOLINGO!: Mình bị tự động gia hạn gói Super Duolingo dù không có nhu cầu tiếp tục. I requested a refund on the same day the payment was charged, but Apple reject…"
  - 👎 "[⭐1] 没法用了: 我不开通会员就给我不断投广告，想下国际象棋开心开心？没门儿！奥斯卡天天挑衅恶心人，输完棋还要受广告的连环打击，广告里还说什么开通会员能免广告，你自己就在天天打广告！每次赢棋得的分还没要饭的多，一输棋就掉一大堆，连和棋都要掉分，你这分想给就给，不给拉到！ 我不喜欢瞎打差评，但这个软件真的太差劲了👎🏼。"
  - 👎 "[⭐1] conflict in pricing: when you try to gift duolingo super to someone, doulingo will charge you $119/year which way more expensive than purchase duolingo for the whole family"

#### [Quizlet: More than Flashcards](https://play.google.com/store/apps/details?id=com.quizlet.quizletandroid) (`google_play` · `US` · 4.67★, không rõ tổng lượt)
- **Nhà phát triển:** Quizlet Inc. · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `unknown` · **Mẫu review thu được:** 86 (23 review 1–3★ / 63 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** UX / Nhanh (2 review 1–3★), Giá / Quảng cáo (4 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "This app is the far best app I've ever used for my academics and it generally helped me a lot. Though, before I could freely use this app even when offline and I just have to make sure I dow…"
  - 👍 "Quizlet is a very helpful study application, especially when preparing for quizzes and examinations. I like using flashcards because they make memorizing important terms and definitions easi…"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] It's a flashcard app. Seems to work OK, nothing about makes me want to give them money. Would be nice if it were less gamified and if they quit pushing so many irrelevant flashcard sets…"
  - 👎 "[⭐1] Quizlet once was an amazing app, it has since reduced itself to a downloaded ad. Most valuable features are now locked behind a pay wall and the few features they do leave behind for th…"
  - 👎 "[⭐1] THIS APP IS PATHETIC FOR NOT REFUNDING MY MONEY BACK!!!! I've been contacting both google and Quizlet n they kept me running around in circles! this app sucks!"

#### [Flash Cards Flashcards Maker](https://apps.apple.com/us/app/flash-cards-flashcards-maker/id669486043?uo=4) (`app_store` · `US` · 4.45★, 18,304 đánh giá)
- **Nhà phát triển:** Infinite Wave Media, LLC · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-08-26` · **Mẫu review thu được:** 30 (20 review 1–3★ / 10 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** Giá / Quảng cáo (8 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Digital Flashcards. It’s legitimately just digital flashcards. A lot of the other apps are trying to create a whole learning ecosystem and force you into using their notes system. That appro…"
  - 👍 "wowowooww. i think this app is very simple and straightforward to use and extremely helpful. even if you don’t have the pro version, imo you still get a pretty good deal for free. you can st…"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] No option to try before buying: Lets you download the app then has you press a button to create your first deck and immediately prompts you to pay. I saw no way to get out of the pay sc…"
  - 👎 "[⭐1] Pay wall on everything: Works for a bit the you hit pay walls. I get limiting things but this is not laid out that you have limits on things you just run into it so you can’t work withi…"
  - 👎 "[⭐1] Subscription only + short free trial: It’s absurd that it doesn’t let you try ANYTHING before committing to a subscription, and the free trial is only for 3 days if you do go ahead and…"

#### [Learn English Vocabulary App](https://apps.apple.com/vn/app/learn-english-vocabulary-app/id1269475271?uo=4) (`app_store` · `VN` · 4.61★, 39,556 đánh giá)
- **Nhà phát triển:** CAT VIET SOFTWARE DEVELOPMENT & MEDIA JSC · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-08-28` · **Mẫu review thu được:** 30 (14 review 1–3★ / 16 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** UX / Nhanh (2 review 1–3★), Giá / Quảng cáo (5 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Đánh giá của học viên. Mình đã dùng app rất lâu từ trước, app rất bổ ích và giúp mình tăng vốn từ vựng, rất vui khi nhìn thấy sự phát triển từ nhà phát hành, lúc trước mình cũng có góp ý về…"
  - 👍 "Feedback when use app. Tôi sử dụng mua gói 3 tháng app rất oke mọi thứ chỉ có lúc học từ vựng những câu có voice nó cứ lặp đi lặp lại câu trước 5 lần liên tiếp thực sự khó chịu vì lỗi này"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] rất tệ: app rất lag học rất dễ bị mất kiên nhẫn. cứ học 5 từ là hình 1 đường chữ 1 nẻo. mình mới học đc 320/608 toeic thì bị đúng hoài ko học tiếp đc. mặc dù mình đã trả tiền để mua gói…"
  - 👎 "[⭐1] Bị xoá tài khoản Vip?: Cập nhật app kiểu mới xong xoá luôn tài khoản Vip của tôi? Bỏ tiền mua xong giờ thành tk miễn phí? Làm ăn mất uy tín. Mọi người không nên trả tiền cho app gian dố…"
  - 👎 "[⭐1] Trả lại chương trình học từ offline: Trả lại giao diện cũ điiiii mà nhà phát hành ơi đang cần học offline mọi lúc mọi nơi mà giờ đổi hết vậy sao được Quảng cáo thì tràn lan học được 2 t…"

#### [MochiVocab - Học tiếng Anh](https://play.google.com/store/apps/details?id=com.mochimochi.android.en) (`google_play` · `VN` · 4.66★, không rõ tổng lượt)
- **Nhà phát triển:** Mochi Tech · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `unknown` · **Mẫu review thu được:** 51 (11 review 1–3★ / 40 review 4–5★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Ê tui hay tìm mấy cái app hoặc mấy trang học từ vựng để học mà hay nản lắm , vô tình vào app mà thấy hay quá trời , app chia ra làm nhiều chủ đề , mỗi chủ đề có nhiều bài và mỗi bài có 5-10…"
  - 👍 "Cho 4 sao tại mới mua gói thì hôm sau có mã giảm nhiều tiền hơn chứ các từ vụng trong các bài học có sẵn của app rất hay, có cung cấp các ví dụ và cụm từ khi tra từ vựng"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] vì mình sai đầu thì ko nói nhưng minh đúng thì aqq bảo sai cho minh 1 giải quyết đi"
  - 👎 "[⭐1] tệ, mới học có tí mà phải đóng tiền để mở khóa học tiếp"
  - 👎 "[⭐1] duolingo nhưng hút máu hơn"

#### [Flashcards World](https://play.google.com/store/apps/details?id=flashcards.words.words) (`google_play` · `US` · 4.63★, không rõ tổng lượt)
- **Nhà phát triển:** Andev · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `unknown` · **Mẫu review thu được:** 40 (10 review 1–3★ / 30 review 4–5★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "The app is fantastic, it fulfills the purpose for which it was made. And what makes me quite happy is that they are frequently rolling out new updates and new features. I would just like to…"
  - 👍 ""Google Play Store's Downloadable Android 5GHz Mobile Device's Software Contents Application Labelled/Named 'Flashcards World' Is Extremely 🤬okken Useful, Download It Off Of Google Play Stor…"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] the normal review lost the ability to reverse the cards back to showing the first side when you repeat cards - i have had this app for many years and it worked ok and now suddenly there…"
  - 👎 "[⭐1] Không đăng nhập được trên Android và không và không chỉnh ngôn ngữ định nghĩa và thuật ngữ được, trước dùng app rất thích nhưng giờ tệ thế không biết 😠😠"
  - 👎 "[⭐1] La sincronizacion no funciona por lo tanto la copia de seguridad tampoco y no me deja añadir categorías"

---

## 4. Khoảng trống Cạnh tranh & Góc Khai thác để Đánh chiếm (Competitive Gap & MVP Strategy)

| Phân loại | Năng lực / Tính năng | Đối thủ có / Bị lỗi | Tổng phàn nàn | Góc khai thác cụ thể để thắng đối thủ |
|---|---|---:|---:|---|
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)** | 14 có / 9 bị chê | 104 | Không quảng cáo popup/lắc máy làm phiền; gói Pro minh bạch có lựa chọn **mua đứt (one-time)** và dùng thử rõ ràng không bẫy trừ tiền. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Chia sẻ nhóm/gia đình & Bản địa hóa (Tiếng Việt / Dữ liệu địa phương)** | 10 có / 1 bị chê | 100 | Làm tốt bản địa hóa (tiếng Việt tự nhiên, dữ liệu/thói quen địa phương chuẩn) và chia sẻ nhóm/gia đình rõ ràng. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Đồng bộ đa thiết bị & chuyển đổi iOS ↔ Android / Web** | 12 có / 1 bị chê | 65 | Đồng bộ hai chiều iOS ↔ Android ổn định và khôi phục 1 chạm khi đổi máy, không khóa chặt vào 1 hệ sinh thái. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Thống kê, báo cáo tiến độ & tùy biến linh hoạt** | 14 có / 2 bị chê | 55 | Thống kê tiến độ trực quan theo tuần/tháng/năm + tùy biến danh mục, chu kỳ và mục tiêu cá nhân không rập khuôn. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Thao tác nhanh, widget & giao diện tối giản** | 16 có / 4 bị chê | 49 | Tối giản luồng lõi (thao tác xong ≤ 3 giây + widget màn hình chính), cắt bỏ tính năng râu ria làm chậm app. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Tự động hóa, nhận diện thông minh & nhắc nhở (Scan / OCR / AI / Reminder)** | 22 có / 2 bị chê | 48 | Tự động hóa bước nhập liệu tốn công nhất (chụp/scan/share nhanh, nhắc nhở đúng ngữ cảnh, dữ liệu bản địa chính xác). |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Xuất / Nhập dữ liệu mở (CSV / PDF / Excel / Markdown)** | 6 có / 0 bị chê | 48 | Cho phép xuất/nhập dữ liệu chuẩn (CSV/PDF/JSON sạch, không đóng watermark khó chịu) để người dùng yên tâm không bị khóa chặt. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Offline / Local-first & Sao lưu chủ động (BYO Cloud)** | 16 có / 1 bị chê | 35 | Kiến trúc Local-first (dùng 100% offline không bắt buộc tài khoản) + auto-backup thẳng vào Google Drive/iCloud của chính người dùng. |

### Đề xuất định vị MVP cụ thể từ dữ liệu đối thủ:
- **Mũi nhọn khác biệt (Wedge — tập trung làm xuất sắc ngay v1 để kéo người dùng từ đối thủ):**
  1. **Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)** (*9 đối thủ bị chê, 104 phàn nàn*): Không quảng cáo popup/lắc máy làm phiền; gói Pro minh bạch có lựa chọn **mua đứt (one-time)** và dùng thử rõ ràng không bẫy trừ tiền.
  1. **Chia sẻ nhóm/gia đình & Bản địa hóa (Tiếng Việt / Dữ liệu địa phương)** (*1 đối thủ bị chê, 100 phàn nàn*): Làm tốt bản địa hóa (tiếng Việt tự nhiên, dữ liệu/thói quen địa phương chuẩn) và chia sẻ nhóm/gia đình rõ ràng.
  1. **Đồng bộ đa thiết bị & chuyển đổi iOS ↔ Android / Web** (*1 đối thủ bị chê, 65 phàn nàn*): Đồng bộ hai chiều iOS ↔ Android ổn định và khôi phục 1 chạm khi đổi máy, không khóa chặt vào 1 hệ sinh thái.
- **Thứ NÊN BỎ QUA ở MVP để tránh vết xe đổ của đối thủ lớn:** không nhồi tính năng phụ râu ria làm chậm app; không buộc tạo tài khoản cloud độc quyền để bắt đầu sử dụng; không chèn quảng cáo toàn màn hình / quảng cáo lắc máy.

---

## 5. Bảng xếp hạng Cơ hội, Google Trends & Mức độ Tin cậy

| # | Chủ đề Pain Point | Điểm (0–100) | Verdict | Độ tin cậy | Tác giả / Nền tảng | Google Trends (12 tháng) | Đề xuất |
|---:|---|---:|---|---|---:|---|---|
| 1 | **Quảng cáo dày đặc, paywall & subscription quá đắt** | **73.0** | `BUILD` | **HIGH** (100/100) | 91 tác giả / 6 nguồn | VN: steady (74/100, -10%) · US: declining (28/100, -41%) | `MOBILE_APP` |
| 2 | **Vấn đề đặc thù ngách #3: ummm. Because i don’t have blast except for match** | **72.9** | `BUILD` | **HIGH** (100/100) | 82 tác giả / 4 nguồn | VN: steady (74/100, -10%) · US: declining (61/100, -16%) | `MOBILE_APP` |
| 3 | **App hay crash, lag, lỗi cập nhật & thiếu ổn định** | **72.3** | `BUILD` | **HIGH** (90/100) | 54 tác giả / 5 nguồn | Chưa kiểm (unknown) | `MOBILE_FIRST_WITH_WEB` |
| 4 | **Giao diện rườm rà, nhiều tính năng thừa & khó thao tác nhanh** | **71.8** | `BUILD` | **HIGH** (100/100) | 58 tác giả / 5 nguồn | VN: steady (74/100, -10%) · US: unknown | `MOBILE_APP` |
| 5 | **Thiếu chia sẻ nhóm/gia đình, đa ngôn ngữ/dữ liệu bản địa & đa nền tảng** | **71.3** | `BUILD` | **HIGH** (100/100) | 64 tác giả / 6 nguồn | VN: steady (74/100, -10%) · US: declining (61/100, -16%) | `MOBILE_FIRST_WITH_WEB` |
| 6 | **Thiếu tự động hóa, nhận diện thông minh (OCR / Scan / AI / Nhắc nhở / Tích hợp)** | **69.4** | `BUILD` | **HIGH** (100/100) | 72 tác giả / 5 nguồn | VN: steady (74/100, -10%) · US: declining (61/100, -16%) | `MOBILE_APP` |
| 7 | **Thiếu thống kê/báo cáo trực quan, tùy biến & xuất dữ liệu mở (CSV/PDF/Excel)** | **69.0** | `BUILD` | **HIGH** (90/100) | 36 tác giả / 6 nguồn | Chưa kiểm (unknown) | `MOBILE_FIRST_WITH_WEB` |
| 8 | **Lỗi đồng bộ đa thiết bị, mất dữ liệu & thiếu sao lưu / chế độ offline** | **68.2** | `BUILD` | **HIGH** (90/100) | 43 tác giả / 5 nguồn | Chưa kiểm (unknown) | `MOBILE_APP` |
| 9 | **Vấn đề đặc thù ngách #2: Phát âm. Mình thấy phần mềm này có một thiếu xót chí mạng đó là phát âm. Hâu như** | **50.8** | `REVIEW` | **MEDIUM** (50/100) | 28 tác giả / 2 nguồn | Chưa kiểm (unknown) | `MOBILE_APP` |
| 10 | **Vấn đề đặc thù ngách #1: 如果语法弱的话，单词量上去了也会慢慢全都淡忘了，音标-语法-听-说-背单词** | **50.5** | `REVIEW` | **HIGH** (75/100) | 20 tác giả / 3 nguồn | Chưa kiểm (unknown) | `MOBILE_APP` |

> **Lưu ý đọc điểm:** Công thức nhân `Score = 100 × ODI^0.35 × Freq^0.15 × WTP^0.20 × Trend^0.10 × Feasibility^0.20` (đề xuất lấy cảm hứng từ ODI của Ulwick; `unknown` không bao giờ bị gộp thành `0`).

---

## 6. Phân tích chi tiết Top 5 Cơ hội & Kiểm toán độ tin cậy

### 6.1. Quảng cáo dày đặc, paywall & subscription quá đắt — `BUILD` (73.0/100)

Người dùng phàn nàn app chèn quảng cáo gây khó chịu, khóa tính năng cơ bản sau paywall hoặc phí thuê bao định kỳ quá cao.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 94 đề cập hợp lệ (từ 96 thô, trần ≤3/tác giả), **91 tác giả duy nhất** trên **6 nền tảng** (`app_store, google_play, hackernews, v2ex, web, youtube`), thị trường `CN, US, VN`.
- **Cơ cấu nguồn:** 45 review 1–3★ từ App Store/Google Play · 49 thảo luận mạng xã hội/web · 28 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+428.0%).
- **Thành phần điểm:** Importance `8.95/10` · Satisfaction `8.67/10` · ODI `9.23/20` · WTP `1.0` (explicit=9, implicit=52) · Trend `0.83` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `mention`, `subscription`, `ads`, `free`, `expensive`, `pay`

**Khuyến nghị App vs Web:** `MOBILE_APP` (Mobile hints=33, Web hints=21; tín hiệu nổi bật: `web:export_reporting, mobile:offline, mobile:quick_entry, web:multi_user_collab`).
> Người dùng yêu cầu mạnh các tính năng gắn với thiết bị di động (nhập nhanh, offline, OCR/SMS, review chủ yếu từ App Store/Google Play).

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `học từ vựng tiếng anh` | 73.7 | 100 | -9.7% | **`steady`** | live |
| `US` | `free flashcards app` | 27.6 | 100 | -41.3% | **`declining`** | live |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 91 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 6 nền tảng: app_store, google_play, hackernews, v2ex, web, youtube
  - ✅ Khớp chéo giữa review 1–3★ (45) và thảo luận mạng xã hội (49)
  - ✅ Google Trends xác nhận có cầu thực (VN: steady (avg 73.7/100, -9.7%))
  - ✅ Có 9 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 28 tuần liên tiếp (tăng trưởng +428.0%)
- **Cờ cảnh báo / Lý do chưa nên tin tuyệt đối:**
  - ⚠️ Chế độ trích xuất hiện tại là heuristic/lexicon (AI gateway ngoài giờ mở) — nên chạy lại phân tích LLM trong giờ 05:45–17:30 VN để tinh lọc câu pain
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'Quảng cáo dày đặc, paywall & subscription quá đắt' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'Quảng cáo dày đặc, paywall & subscription quá đắt'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `b338f958`)*: "Quit working. I paid for the yearly subscription and the app quit working on my phone" — [nguồn](https://itunes.apple.com/us/review?id=546473125&type=Purple%20Software)
- `[app_store/VN ⭐1/5 · WTP:`explicit`]` *(author `b9512b01`)*: "app rất lag học rất dễ bị mất kiên nhẫn." — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
- `[google_play/VN ⭐2/5 · WTP:`explicit`]` *(author `9207b1d0`)*: "chán kinh, chỉ có đúng 3 bài học tương tác lặp đi lặp lại, chả có tí cải tiến gì cả, khó áp từ vào trường hợp thực tiễn nên rất dễ quên, thà mở các web miễn phí khác ra hok còn tốt hơn là mua gói hok trg này" — [nguồn](https://play.google.com/store/apps/details?id=com.mochimochi.android.en)
- `[google_play/US ⭐1/5]` *(author `7b8cd549`)*: "Upgrade to premium - no thanks" — [nguồn](https://play.google.com/store/apps/details?id=flashcards.words.words)
- `[web/CN · WTP:`explicit`]` *(author `anon`)*: "整体除了广告都还挺符合我的需求，比较适合自制力不太好的朋友。 有个小亮点就是可以选择词汇、词组分别一个复习计划，同步进行，忽略词组重要性而导致英语很不地道的朋友可以尝试一下。可以添加到消息中心实现锁屏背单词，聊胜于无的心理安慰背词法。" — [nguồn](https://www.bilibili.com/read/cv4910584)

### 6.2. Vấn đề đặc thù ngách #3: ummm. Because i don’t have blast except for match — `BUILD` (72.9/100)

Nhóm phàn nàn đặc thù của ngách tự động gom cụm bằng TF-IDF ngoài các nhóm phổ quát.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 82 đề cập hợp lệ (từ 82 thô, trần ≤3/tác giả), **82 tác giả duy nhất** trên **4 nền tảng** (`app_store, google_play, hackernews, v2ex`), thị trường `CN, US, VN`.
- **Cơ cấu nguồn:** 79 review 1–3★ từ App Store/Google Play · 3 thảo luận mạng xã hội/web · 22 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+1054.3%).
- **Thành phần điểm:** Importance `9.39/10` · Satisfaction `8.67/10` · ODI `10.11/20` · WTP `0.85` (explicit=1, implicit=2) · Trend `0.83` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `pay`, `cards`, `use`, `flash`, `money`, `free`

**Khuyến nghị App vs Web:** `MOBILE_APP` (Mobile hints=3, Web hints=0; tín hiệu nổi bật: `chưa đủ tín hiệu đặc thù`).
> Người dùng yêu cầu mạnh các tính năng gắn với thiết bị di động (nhập nhanh, offline, OCR/SMS, review chủ yếu từ App Store/Google Play).

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `học từ vựng tiếng anh` | 73.7 | 100 | -9.7% | **`steady`** | cache |
| `US` | `flashcards app` | 60.7 | 100 | -16.3% | **`declining`** | live |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 82 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 4 nền tảng: app_store, google_play, hackernews, v2ex
  - ✅ Khớp chéo giữa review 1–3★ (79) và thảo luận mạng xã hội (3)
  - ✅ Google Trends xác nhận có cầu thực (VN: steady (avg 73.7/100, -9.7%))
  - ✅ Có 1 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 22 tuần liên tiếp (tăng trưởng +1054.3%)
- **Cờ cảnh báo / Lý do chưa nên tin tuyệt đối:**
  - ⚠️ Chế độ trích xuất hiện tại là heuristic/lexicon (AI gateway ngoài giờ mở) — nên chạy lại phân tích LLM trong giờ 05:45–17:30 VN để tinh lọc câu pain
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'Vấn đề đặc thù ngách #3: ummm. Because i don’t have blast except for match' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'Vấn đề đặc thù ngách #3: ummm. Because i don’t have blast except for match'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `6706893f`)*: "Cash grab. You literally have to pay for EVERYTHING" — [nguồn](https://itunes.apple.com/us/review?id=669486043&type=Purple%20Software)
- `[google_play/US ⭐1/5]` *(author `c331b936`)*: "It's a flashcard app. Seems to work OK, nothing about makes me want to give them money. Would be nice if it were less gamified and if they quit pushing so many irrelevant flashcard sets on me. Came back later and edited down to one star because the reset password process has been a nightmare and tech support has been l…" — [nguồn](https://play.google.com/store/apps/details?id=com.quizlet.quizletandroid)
- `[google_play/US ⭐1/5]` *(author `9d5846bb`)*: "THIS APP IS PATHETIC FOR NOT REFUNDING MY MONEY BACK!!!! I've been contacting both google and Quizlet n they kept me running around in circles! this app sucks!" — [nguồn](https://play.google.com/store/apps/details?id=com.quizlet.quizletandroid)
- `[app_store/US ⭐1/5]` *(author `1496f2e3`)*: "Updated or something. For some reason this app updated and erased 2 years of flash cards I had built up. The new look is just completely awful. So many random pop ups. I’d give it a Zero if I could" — [nguồn](https://itunes.apple.com/us/review?id=669486043&type=Purple%20Software)
- `[hackernews/US]` *(author `a6560b45`)*: "(The only thing missing is handwriting input :) [0] https://en.wikipedia.org/wiki/Precision_teaching" — [nguồn](https://news.ycombinator.com/item?id=50669856)

### 6.3. App hay crash, lag, lỗi cập nhật & thiếu ổn định — `BUILD` (72.3/100)

Người dùng gặp tình trạng văng app, treo màn hình, mở chậm hoặc tính năng quen thuộc bị hỏng ngay sau bản cập nhật mới.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 54 đề cập hợp lệ (từ 54 thô, trần ≤3/tác giả), **54 tác giả duy nhất** trên **5 nền tảng** (`app_store, google_play, hackernews, v2ex, web`), thị trường `CN, US, VN`.
- **Cơ cấu nguồn:** 38 review 1–3★ từ App Store/Google Play · 16 thảo luận mạng xã hội/web · 21 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+294.6%).
- **Thành phần điểm:** Importance `9.07/10` · Satisfaction `8.67/10` · ODI `9.47/20` · WTP `1.0` (explicit=3, implicit=5) · Trend `0.7` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `lỗi`, `bug`, `subscription`, `học`, `update`, `really`

**Khuyến nghị App vs Web:** `MOBILE_FIRST_WITH_WEB` (Mobile hints=9, Web hints=8; tín hiệu nổi bật: `web:multi_user_collab, web:export_reporting, mobile:quick_entry, mobile:camera_ocr`).
> Có đồng thời nhu cầu thao tác nhanh trên di động và xuất/xem báo cáo trên máy tính — nên làm Mobile App làm lõi kèm web export nhẹ.

**Kiểm toán độ tin cậy: `HIGH` (90/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 54 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 5 nền tảng: app_store, google_play, hackernews, v2ex, web
  - ✅ Khớp chéo giữa review 1–3★ (38) và thảo luận mạng xã hội (16)
  - ✅ Có 3 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 21 tuần liên tiếp (tăng trưởng +294.6%)
- **Cờ cảnh báo / Lý do chưa nên tin tuyệt đối:**
  - ⚠️ Chưa đối chiếu được Google Trends (unknown ≠ 0)
  - ⚠️ Chế độ trích xuất hiện tại là heuristic/lexicon (AI gateway ngoài giờ mở) — nên chạy lại phân tích LLM trong giờ 05:45–17:30 VN để tinh lọc câu pain
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'App hay crash, lag, lỗi cập nhật & thiếu ổn định' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'App hay crash, lag, lỗi cập nhật & thiếu ổn định'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[app_store/VN ⭐1/5 · WTP:`explicit`]` *(author `b9512b01`)*: "app rất lag học rất dễ bị mất kiên nhẫn." — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
- `[app_store/US ⭐3/5 · WTP:`explicit`]` *(author `9ca0c5de`)*: "I usually love Quizlet and pay for the subscription once a year. You need to fix this glitch because it’s really frustrating to have to go back and check every single question and fix them." — [nguồn](https://itunes.apple.com/us/review?id=546473125&type=Purple%20Software)
- `[google_play/US ⭐1/5]` *(author `d22b978c`)*: "the normal review lost the ability to reverse the cards back to showing the first side when you repeat cards - i have had this app for many years and it worked ok and now suddenly there's a million new functions but the basic one doesn't work properly" — [nguồn](https://play.google.com/store/apps/details?id=flashcards.words.words)
- `[google_play/US ⭐1/5]` *(author `21ab4fc6`)*: "It's impressive how they manage to make this app worse with every update." — [nguồn](https://play.google.com/store/apps/details?id=com.quizlet.quizletandroid)
- `[hackernews/US · WTP:`explicit`]` *(author `f0f81e62`)*: "Eventually, most of the people that need most apps have bought it and sales don't "keep going" more than a trickle, except for apps that are such mainstream hits that your new users are just "everyone who became old enough this month to get their first phone." And because the App Store has ruined organic discovery, pai…" — [nguồn](https://news.ycombinator.com/item?id=49266416)

### 6.4. Giao diện rườm rà, nhiều tính năng thừa & khó thao tác nhanh — `BUILD` (71.8/100)

Người dùng muốn trải nghiệm gọn, mở lên thao tác xong trong vài giây thay vì giao diện rối mắt, nhiều bước hoặc đổi UI làm khó dùng.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 60 đề cập hợp lệ (từ 60 thô, trần ≤3/tác giả), **58 tác giả duy nhất** trên **5 nền tảng** (`app_store, google_play, hackernews, v2ex, web`), thị trường `CN, US, VN`.
- **Cơ cấu nguồn:** 16 review 1–3★ từ App Store/Google Play · 44 thảo luận mạng xã hội/web · 21 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+455.8%).
- **Thành phần điểm:** Importance `8.74/10` · Satisfaction `8.67/10` · ODI `8.81/20` · WTP `1.0` (explicit=4, implicit=10) · Trend `0.83` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `mention`, `anki`, `học`, `interface`, `confusing`, `use`

**Khuyến nghị App vs Web:** `MOBILE_APP` (Mobile hints=25, Web hints=12; tín hiệu nổi bật: `mobile:quick_entry, mobile:offline, web:export_reporting, web:multi_user_collab`).
> Người dùng yêu cầu mạnh các tính năng gắn với thiết bị di động (nhập nhanh, offline, OCR/SMS, review chủ yếu từ App Store/Google Play).

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `học từ vựng tiếng anh` | 73.7 | 100 | -9.7% | **`steady`** | cache |
| `US` | `simple flashcards app` | unknown | unknown | unknown | **`unknown`** | Google Trends hasn't returned any results for this query. |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 58 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 5 nền tảng: app_store, google_play, hackernews, v2ex, web
  - ✅ Khớp chéo giữa review 1–3★ (16) và thảo luận mạng xã hội (44)
  - ✅ Google Trends xác nhận có cầu thực (VN: steady (avg 73.7/100, -9.7%))
  - ✅ Có 4 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 21 tuần liên tiếp (tăng trưởng +455.8%)
- **Cờ cảnh báo / Lý do chưa nên tin tuyệt đối:**
  - ⚠️ Chế độ trích xuất hiện tại là heuristic/lexicon (AI gateway ngoài giờ mở) — nên chạy lại phân tích LLM trong giờ 05:45–17:30 VN để tinh lọc câu pain
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'Giao diện rườm rà, nhiều tính năng thừa & khó thao tác nhanh' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'Giao diện rườm rà, nhiều tính năng thừa & khó thao tác nhanh'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[google_play/US ⭐1/5]` *(author `08a94793`)*: "the interface is terrible." — [nguồn](https://play.google.com/store/apps/details?id=com.ichi2.anki)
- `[google_play/US ⭐1/5]` *(author `e1b327a4`)*: "the worst app u can ever stumble on what is the limit why do u restrict me from using my own data and it is so complicated ,u can use other flashcards holder apps just trust me ,don't toich that install button" — [nguồn](https://play.google.com/store/apps/details?id=com.ichi2.anki)
- `[app_store/VN ⭐1/5]` *(author `8116b7cc`)*: "Trả lại chương trình học từ offline. Trả lại giao diện cũ điiiii mà nhà phát hành ơi đang cần học offline mọi lúc mọi nơi mà giờ đổi hết vậy sao được Quảng cáo thì tràn lan học được 2 từ qc gần chục lần" — [nguồn](https://itunes.apple.com/vn/review?id=1269475271&type=Purple%20Software)
- `[app_store/US ⭐1/5]` *(author `3f308383`)*: "Aweful. Too many, too much distraction, and the constant AI suggestions even on the flash cards is just too much. Additionally Quizlet like all these other scams does subscriptions vs a simple purchase" — [nguồn](https://itunes.apple.com/us/review?id=546473125&type=Purple%20Software)
- `[web/CN · WTP:`explicit`]` *(author `anon`)*: "整体除了广告都还挺符合我的需求，比较适合自制力不太好的朋友。 有个小亮点就是可以选择词汇、词组分别一个复习计划，同步进行，忽略词组重要性而导致英语很不地道的朋友可以尝试一下。可以添加到消息中心实现锁屏背单词，聊胜于无的心理安慰背词法。" — [nguồn](https://www.bilibili.com/read/cv4910584)

### 6.5. Thiếu chia sẻ nhóm/gia đình, đa ngôn ngữ/dữ liệu bản địa & đa nền tảng — `BUILD` (71.3/100)

Người dùng cần dùng chung trong gia đình/nhóm, dữ liệu phù hợp bản địa (tiếng Việt/chế độ bản địa) hoặc hỗ trợ đồng đều iOS/Android/Web/Watch.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 65 đề cập hợp lệ (từ 65 thô, trần ≤3/tác giả), **64 tác giả duy nhất** trên **6 nền tảng** (`app_store, google_play, hackernews, v2ex, web, youtube`), thị trường `CN, US, VN`.
- **Cơ cấu nguồn:** 14 review 1–3★ từ App Store/Google Play · 51 thảo luận mạng xã hội/web · 25 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+512.5%).
- **Thành phần điểm:** Importance `8.64/10` · Satisfaction `8.67/10` · ODI `8.64/20` · WTP `1.0` (explicit=6, implicit=14) · Trend `0.83` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `ads`, `anki`, `sync`, `website`, `mention`, `use`

**Khuyến nghị App vs Web:** `MOBILE_FIRST_WITH_WEB` (Mobile hints=37, Web hints=32; tín hiệu nổi bật: `web:multi_user_collab, web:export_reporting, mobile:quick_entry, mobile:offline`).
> Có đồng thời nhu cầu thao tác nhanh trên di động và xuất/xem báo cáo trên máy tính — nên làm Mobile App làm lõi kèm web export nhẹ.

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `học từ vựng tiếng anh` | 73.7 | 100 | -9.7% | **`steady`** | cache |
| `US` | `flashcards app` | 60.7 | 100 | -16.3% | **`declining`** | cache |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 64 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 6 nền tảng: app_store, google_play, hackernews, v2ex, web, youtube
  - ✅ Khớp chéo giữa review 1–3★ (14) và thảo luận mạng xã hội (51)
  - ✅ Google Trends xác nhận có cầu thực (VN: steady (avg 73.7/100, -9.7%))
  - ✅ Có 6 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 25 tuần liên tiếp (tăng trưởng +512.5%)
- **Cờ cảnh báo / Lý do chưa nên tin tuyệt đối:**
  - ⚠️ Chế độ trích xuất hiện tại là heuristic/lexicon (AI gateway ngoài giờ mở) — nên chạy lại phân tích LLM trong giờ 05:45–17:30 VN để tinh lọc câu pain
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'Thiếu chia sẻ nhóm/gia đình, đa ngôn ngữ/dữ liệu bản địa & đa nền tảng' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'Thiếu chia sẻ nhóm/gia đình, đa ngôn ngữ/dữ liệu bản địa & đa nền tảng'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[google_play/VN ⭐2/5 · WTP:`explicit`]` *(author `9207b1d0`)*: "chán kinh, chỉ có đúng 3 bài học tương tác lặp đi lặp lại, chả có tí cải tiến gì cả, khó áp từ vào trường hợp thực tiễn nên rất dễ quên, thà mở các web miễn phí khác ra hok còn tốt hơn là mua gói hok trg này" — [nguồn](https://play.google.com/store/apps/details?id=com.mochimochi.android.en)
- `[app_store/US ⭐1/5]` *(author `643d1b48`)*: "Suspicious. Just got a your account has been restricted because it has been hacked due to watching adult websites blah blah blah. Removing this app from my phone. It doesn’t feel safe" — [nguồn](https://itunes.apple.com/us/review?id=669486043&type=Purple%20Software)
- `[app_store/VN ⭐1/5 · WTP:`implicit`]` *(author `9aadfaf1`)*: "conflict in pricing. when you try to gift duolingo super to someone, doulingo will charge you $119/year which way more expensive than purchase duolingo for the whole family" — [nguồn](https://itunes.apple.com/vn/review?id=570060128&type=Purple%20Software)
- `[google_play/VN ⭐1/5]` *(author `a2ad32dd`)*: "chỉ ôn từ vựng từ tiếng Anh sang tiếng Việt thôi" — [nguồn](https://play.google.com/store/apps/details?id=com.lexilize.fc)
- `[web/CN · WTP:`explicit`]` *(author `anon`)*: "整体除了广告都还挺符合我的需求，比较适合自制力不太好的朋友。 有个小亮点就是可以选择词汇、词组分别一个复习计划，同步进行，忽略词组重要性而导致英语很不地道的朋友可以尝试一下。可以添加到消息中心实现锁屏背单词，聊胜于无的心理安慰背词法。" — [nguồn](https://www.bilibili.com/read/cv4910584)

---

## 7. Phương pháp đánh giá & Giới hạn của báo cáo

1. **Chống nhiễu & PII:** Username gốc không bao giờ được lưu (băm một chiều HMAC-SHA256); email/SĐT/`@mention` bị xóa ngay khi thu thập; mỗi tác giả bị giới hạn tối đa **3 đề cập/cụm** để tránh thiểu số ồn ào.
2. **Chống ảo giác:** Mọi nhận định về đối thủ và mong muốn người dùng đều trích trực tiếp từ dữ liệu `items` (mô tả store + review 1–5★ + thảo luận cộng đồng) kèm URL gốc; số liệu thiếu được ghi rõ `unknown` thay vì điền `0`.
3. **Cách dùng báo cáo này đúng cách:** Chọn 1 **Wedge** ở Mục 4 kết hợp 1 **Persona** ở Mục 2, chạy phỏng vấn nhanh 5–8 người dùng thực + landing page/waitlist để xác nhận tỷ lệ chuyển đổi trước khi viết code MVP.
