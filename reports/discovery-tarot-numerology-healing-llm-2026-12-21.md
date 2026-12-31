# Báo cáo Nghiên cứu Thị trường, Đối thủ & Mong muốn Người dùng — Tarot, Numerology, Astrology & Healing Self-Care Apps (VN + US)

- **Watch slug:** `tarot-numerology-healing`
- **Thời điểm tạo:** 2026-12-21 03:51 UTC
- **Thị trường:** VN, US
- **Chế độ trích xuất:** `llm_batch` *(đã trích xuất theo lô bằng LLM kèm kiểm chứng trích dẫn nguyên văn & embedding)*

---

## 1. Tổng quan mẫu dữ liệu thu thập (Data Coverage)

- **Tổng số bản ghi trong kho `items`:** **2037**
- **Số tác giả duy nhất (đã băm HMAC):** **1653**
- **Số tín hiệu pain point lọc được (sau loại review 4–5★ & dedup cross-post):** **336**
- **Số app đối thủ thu thập được từ App Store / Google Play:** **80**
- **Số mong muốn / yêu cầu tính năng cụ thể trích được từ lời người dùng:** **28** · **Số câu chuyện bỏ app / chuyển đổi:** **11**

| Nền tảng | Số bản ghi | Thị trường | Số bản ghi | Loại nội dung | Số bản ghi |
|---|---:|---|---:|---|---:|
| `app_store` | 766 | `VN` | 1410 | `review` | 1426 |
| `google_play` | 740 | `US` | 627 | `search_result` | 238 |
| `youtube` | 282 |  |  | `comment` | 203 |
| `web` | 249 |  |  | `app_listing` | 80 |
|  |  |  |  | `video` | 79 |
|  |  |  |  | `page` | 11 |

---

## 2. Nghiên cứu Người dùng: Phân khúc (Personas), JTBD & Mong muốn cụ thể

### 2.1. Các phân khúc người dùng thực tế tìm thấy trong dữ liệu

#### Persona 1: Người dùng bản địa hóa (Tiếng Việt/dữ liệu địa phương) & Chia sẻ gia đình/nhóm
- **Quy mô tín hiệu:** **107 tác giả duy nhất** (110 đề cập) · Thị trường `US, VN` · Nền tảng `app_store, google_play, web, youtube`.
- **Jobs-to-be-Done:** Khi tôi dùng app trong bối cảnh địa phương hoặc cùng gia đình/đồng đội, tôi muốn ngôn ngữ/dữ liệu bản địa đầy đủ và chia sẻ dễ dàng giữa nhiều thiết bị.
- **Khẩu vị trả tiền (Pricing / WTP):** Chấp nhận gói gia đình/nhóm hợp lý nếu hỗ trợ bản địa tốt hơn hẳn các app quốc tế.
- **Tiếng nói thực của phân khúc này:**
  - `[google_play/VN ⭐1/5]` *(author `c2182458`)*: "kh có tiếng việt à , upd lẹ hoặc t xóa appp" — [nguồn](https://play.google.com/store/apps/details?id=com.webelinx.tarot)
  - `[youtube/VN]` *(author `c7f67d52`)*: "CÓ NGƯỜI ĐANG MUỐN CHINH PHỤC BẠN...NGƯỜI BỊ SỨC HÚT CỦA BẠN LÀM CHO ĐỨNG NGỒI KHÔNG YÊN #thiêntuệ. THIÊN TUỆ | TAROT • CHỮA LÀNH • THỨC TỈNH Chào mừng bạn đến với không gian của *Thiên Tuệ* Đây là nơi Tuệ chia sẻ" — [nguồn](https://www.youtube.com/watch?v=6miBXdsKAco)
  - `[web/VN]` *(author `anon`)*: "NHẬT KÝ CẢM XÚC (web) | PDF. Nhật ký cảm xúc là một công cụ giúp con người lắng nghe và chữa lành bản thân thông qua việc ghi lại cảm xúc hàng ngày. Việc viết nhật ký không chỉ giúp" — [nguồn](https://www.scribd.com/document/852200698/NH%E1%BA%ACT-K%C3%9D-C%E1%BA%A2M-XUC-web)

#### Persona 2: Người dùng hằng ngày cần tối giản, thao tác nhanh, sạch quảng cáo
- **Quy mô tín hiệu:** **103 tác giả duy nhất** (103 đề cập) · Thị trường `US, VN` · Nền tảng `app_store, google_play, web, youtube`.
- **Jobs-to-be-Done:** Khi tôi mở app mỗi ngày để giải quyết việc lõi, tôi muốn thao tác xong trong vài giây mà không bị popup quảng cáo, paywall dày đặc hay giao diện rườm rà cản trở.
- **Khẩu vị trả tiền (Pricing / WTP):** Ghét subscription đắt đỏ & quảng cáo che màn hình; ưa bản Free sạch hoặc mua đứt một lần giá hợp lý.
- **Tiếng nói thực của phân khúc này:**
  - `[google_play/VN ⭐1/5]` *(author `4b72fb1b`)*: "Bị chèn quảng cáo vào màn hình không bấm tắt được,rất bực mình" — [nguồn](https://play.google.com/store/apps/details?id=boibai.tarot.cunghoangdao)
  - `[app_store/VN ⭐1/5]` *(author `e7a71693`)*: "Không đúng. Quá nhiều quảng cáo" — [nguồn](https://itunes.apple.com/vn/review?id=491892796&type=Purple%20Software)
  - `[web/VN]` *(author `anon`)*: "khoe Feelbits - app nhật ký cảm xúc mình tự làm cho iPhone, xin góp ý. Feelbits - app nhật ký cảm xúc. Cách dùng rất đơn giản: xoay bánh xe, chạm vào một trong 32 cảm xúc. vào ngôi làng của bạn. một dòng nhật ký nế" — [nguồn](https://voz.vn/t/feelbits-app-nhat-ky-cam-xuc-minh-tu-lam-cho-iphone-xin-gop-y.1310205)

#### Persona 3: Người dùng đã trả phí (VIP/Pro) nhưng gặp lỗi sync, đổi máy hoặc cập nhật hỏng
- **Quy mô tín hiệu:** **36 tác giả duy nhất** (36 đề cập) · Thị trường `US, VN` · Nền tảng `app_store, google_play, web, youtube`.
- **Jobs-to-be-Done:** Khi tôi tin tưởng mua bản trả phí và gắn bó lâu dài, tôi muốn dữ liệu đồng bộ ổn định giữa các thiết bị (kể cả iOS ↔ Android) và không bị cập nhật phá vỡ luồng làm việc.
- **Khẩu vị trả tiền (Pricing / WTP):** Sẵn sàng trả tiền rõ ràng (đã có lịch sử mua Pro/Lifetime), nhưng mất niềm tin rất nhanh nếu trừ tiền oan hoặc mất dữ liệu.
- **Tiếng nói thực của phân khúc này:**
  - `[web/US]` *(author `anon`)*: "• Six spreads: Single Card, Flow of Time, Hexagram, Voice of the Heart, Celtic Cross and Zodiac • Upright and reversed [...] keywords and in-depth meanings for all 78 cards • Daily card, widgets and local reminders at a time you choose • Se…" — [nguồn](https://apps.apple.com/us/app/mystic-tarot-ai-tarot-reading/id6813108599)
  - `[google_play/VN ⭐3/5]` *(author `298a6dd7`)*: "Mỗi ngày chỉ được rút 1 lá thôi, giải thích ý nghĩa lá bài thì tôi muốn nó tóm tắt lại chứ dài quá, càng đọc phần giải thích ý nghĩa của lá bài thì tôi thấy nó càng rối và khó hiểu, muốn trải bài phải mua pro mới trải bài được." — [nguồn](https://play.google.com/store/apps/details?id=boibai.tarot.cunghoangdao)
  - `[web/VN]` *(author `anon`)*: "##### Senior Member * #2 Nhiều lúc quy hoạch k đồng bộ đu, cả bản đồ mỗi ngành 1 khác nữa. ##### Senior Member * #4 > yourdalink đã nói: > > Nhiều lúc quy hoạch k đồng bộ đu, cả bản đồ mỗi ngành 1 khác nữa." — [nguồn](https://voz.vn/t/bac-nao-ranh-ve-quy-hoach-dat-cho-em-hoi-nho.964811)

#### Persona 4: Power user coi trọng Offline / Local-first, quyền riêng tư & xuất dữ liệu mở
- **Quy mô tín hiệu:** **34 tác giả duy nhất** (34 đề cập) · Thị trường `US, VN` · Nền tảng `app_store, web, youtube`.
- **Jobs-to-be-Done:** Khi tôi tích lũy dữ liệu cá nhân quan trọng, tôi muốn dùng được offline không ép tài khoản cloud độc quyền và xuất được file chuẩn (CSV/PDF/Excel/Markdown) bất cứ lúc nào.
- **Khẩu vị trả tiền (Pricing / WTP):** Rất chuộng mua đứt (one-time purchase), lưu local/BYO-cloud (Google Drive, iCloud, OneDrive) và không vendor lock-in.
- **Tiếng nói thực của phân khúc này:**
  - `[app_store/VN ⭐1/5]` *(author `e5ecb80a`)*: "App giật lag vuốt kéo xem thông tin mà đơ. Không nên xuất hiện trên appstore" — [nguồn](https://itunes.apple.com/vn/review?id=1590124311&type=Purple%20Software)
  - `[web/VN]` *(author `anon`)*: "Ngoài ra, thực hành tm lý cũng cần một không gian đủ an toàn, cần có sự đồng thuận về việc chia sẻ hay bảo mật thông tin cùng nhiều điều kiện ngặt nghèo khác, liệu các khóa học gắn với hai từ "chữa lành" có nhìn nhận được hết những tác động…" — [nguồn](https://voz.vn/t/vang-thau-lan-lon-dich-vu-chua-lanh.848071)
  - `[youtube/VN]` *(author `4622aa3f`)*: "Lúc nào tôi cũng xuất hiện với vẻ ngoài chỉn chu, hoàn hảo. Con trân trọng đón chào những cơ hội mới, những tình bạn mới, và mong chờ sự xuất hiện của một người bạn đời thực sự tuyệt vời trong cuộc đời mình." — [nguồn](https://www.youtube.com/watch?v=kuuOyNmDY6I&lc=UgxjsylDaS03-i8FjRt4AaABAg)

#### Persona 5: Người bận rộn cần tự động hóa, nhận diện thông minh & nhắc nhở chuẩn
- **Quy mô tín hiệu:** **32 tác giả duy nhất** (32 đề cập) · Thị trường `US, VN` · Nền tảng `app_store, google_play, web, youtube`.
- **Jobs-to-be-Done:** Khi tôi lặp lại tác vụ thủ công mỗi ngày, tôi muốn app tự động nhận diện (scan/OCR/AI/đồng bộ) hoặc nhắc đúng lúc, để tiết kiệm thời gian và không bỏ sót.
- **Khẩu vị trả tiền (Pricing / WTP):** Sẵn sàng trả gói Pro vừa phải nếu tính năng tự động/nhận diện thực sự chính xác và tiết kiệm công sức.
- **Tiếng nói thực của phân khúc này:**
  - `[youtube/VN]` *(author `40611e07`)*: "Ngày Sinh Dễ Có Quý Nhân Phù Trợ Cả Đời#thansohoc #ngaysinh #phongthuy #phattrienbanthan #vuphuc@. Thần số học ngày sinh giúp bạn nhận diện những cá nhân mang lại vận may và sự hỗ trợ tích cực trong cuộc sống của mình" — [nguồn](https://www.youtube.com/watch?v=5PRb1BoefeE)
  - `[web/VN]` *(author `anon`)*: "Nó giống như một “tấm ảnh chụp bầu trời” vào khoảnh khắc bạn đến với thế giới và từ đó, phản ánh những đặc điểm, xu hướng tm lý, tiềm năng phát triển, và những thách thức lớn trong cuộc đời bạn." — [nguồn](https://xem.tracuubandosao.com)
  - `[google_play/VN ⭐3/5]` *(author `170cc24a`)*: "Horoscope Reminders/Lời nhắc tử vi là sao không hiểu mong được giải đáp và, cho hỏi giờ sinh là sao niếu không biết thì làm sao theo như tôi xem mấy cái đánh giá kia có nói đến" — [nguồn](https://play.google.com/store/apps/details?id=com.webelinx.tarot)

### 2.2. Mong muốn & Yêu cầu tính năng cụ thể từ lời người dùng (Explicit Feature Wishes)

*(Trích trực tiếp từ các review 1–4★ và bình luận có cấu trúc 'ước gì / mong app / thêm tính năng / please add / wish it had / 希望 / 最好支持')*

| Nhóm mong muốn | Số yêu cầu tìm thấy | Mong muốn tiêu biểu nguyên văn từ người dùng |
|---|---:|---|
| **Yêu cầu tính năng cụ thể khác** | 13 | "Mong nhà phát triển cập nhật thêm nhiều vật phẩm và tính năng mới trong thời gian tới." |
| **Tự động hóa, nhận diện thông minh & nhắc nhở (Scan / OCR / AI / Reminder)** | 7 | "If I just want my daily reading for Numerology, that loads fine." |
| **Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)** | 3 | "App lý giải hay và hợp ý mình nhất, mong ad sửa lỗi phông chữ, thêm các tính năng thú vị để giữ chân và thu hút người dùng." |
| **Chia sẻ nhóm/gia đình & Bản địa hóa (Tiếng Việt / Dữ liệu địa phương)** | 3 | "app rất tuyệt nhưng cần thêm tiếng việt nam" |
| **Thao tác nhanh, widget & giao diện tối giản** | 2 | "khoe Feelbits - app nhật ký cảm xúc mình tự làm cho iPhone, xin góp ý. Feelbits - app nhật ký cảm xúc. Cách dùng rất đơn giản: xoay bánh xe, chạm vào một trong 32 cảm xúc. vào ngôi làng của bạn. một dòng nhật ký nế" |

**Chi tiết các mong muốn nổi bật kèm nguồn kiểm chứng:**
- **Yêu cầu tính năng cụ thể khác** (13 yêu cầu):
  - `[app_store/VN ⭐5/5]`: "Mong nhà phát triển cập nhật thêm nhiều vật phẩm và tính năng mới trong thời gian tới." — [nguồn](https://itunes.apple.com/vn/review?id=6827137736&type=Purple%20Software)
  - `[google_play/VN ⭐5/5]`: "app dễ thương t thấy ok giúp tạo thói quen viết nhưng bn phải có mong muốn viết tại app cho viết bù nên có khi quên nhưng vô thấy hqua chx viết t còn ngồi nhớ lại khá vui kk" — [nguồn](https://play.google.com/store/apps/details?id=com.selfcare.diary.mood.tracker.moodpress)
  - `[google_play/VN ⭐5/5]`: "app siêu dễ thương, trc đó mình ko có thói quen viết nhật kí nhma từ khi dùng app lại thấy thik viết nhật kí. Mong app thêm khóa" — [nguồn](https://play.google.com/store/apps/details?id=com.selfcare.diary.mood.tracker.moodpress)
- **Tự động hóa, nhận diện thông minh & nhắc nhở (Scan / OCR / AI / Reminder)** (7 yêu cầu):
  - `[app_store/US ⭐3/5]`: "If I just want my daily reading for Numerology, that loads fine." — [nguồn](https://itunes.apple.com/us/review?id=1243994894&type=Purple%20Software)
  - `[app_store/US ⭐1/5]`: "I just want to pull a tarot card, you don’t need to know where I am." — [nguồn](https://itunes.apple.com/us/review?id=1233064572&type=Purple%20Software)
  - `[app_store/VN ⭐3/5]`: "Ohala. App tính sai các chỉ số về tên nhé, vì chữ Y là trường hợp đặc biệt khi xét là nguyên âm hay phụ âm Ngoài ra cách tính chỉ số gia tăng và biểu đồ sức mạnh cũng hướng dẫn cách tính hơi sơ sài, nên có ví dụ để dễ hiểu" — [nguồn](https://itunes.apple.com/vn/review?id=1590124311&type=Purple%20Software)
- **Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)** (3 yêu cầu):
  - `[google_play/VN ⭐5/5]`: "App lý giải hay và hợp ý mình nhất, mong ad sửa lỗi phông chữ, thêm các tính năng thú vị để giữ chân và thu hút người dùng." — [nguồn](https://play.google.com/store/apps/details?id=com.holo.numerology.zodiac)
  - `[web/VN]`: "Bạn có thể thêm một vài lát chanh tươi vào ly nước ấm để tăng cường vitamin C, hỗ trợ hệ miễn dịch và mang lại cảm giác sảng khoái hơn." — [nguồn](https://tinhte.vn/thread/7-thoi-quen-buoi-sang-giup-ban-khoe-manh-tran-day-nang-luong-ca-ngay.4188106)
  - `[google_play/VN ⭐5/5]`: "app hay, nhờ app này mà tôi có thể học thiên văn học miễn phí! tuy là phải mua gói để được các tính năng nhưng dù sao cũng tạm ổn!" — [nguồn](https://play.google.com/store/apps/details?id=com.vitotechnology.StarWalk2Free)
- **Chia sẻ nhóm/gia đình & Bản địa hóa (Tiếng Việt / Dữ liệu địa phương)** (3 yêu cầu):
  - `[google_play/VN ⭐5/5]`: "app rất tuyệt nhưng cần thêm tiếng việt nam" — [nguồn](https://play.google.com/store/apps/details?id=com.vitotechnology.StarWalk2Free)
  - `[google_play/VN ⭐5/5]`: "Mình đã mua bản Plus và chỉ mong app mau mau có tiếng Việt." — [nguồn](https://play.google.com/store/apps/details?id=com.vitotechnology.StarWalk2Free)
  - `[app_store/US ⭐5/5]`: "Every time I feel like I’m missing a key component to how I’m feeling or what I’m dealing with, this app sheds light on how the solar system deeply affects my life." — [nguồn](https://itunes.apple.com/us/review?id=1532791252&type=Purple%20Software)
- **Thao tác nhanh, widget & giao diện tối giản** (2 yêu cầu):
  - `[web/VN]`: "khoe Feelbits - app nhật ký cảm xúc mình tự làm cho iPhone, xin góp ý. Feelbits - app nhật ký cảm xúc. Cách dùng rất đơn giản: xoay bánh xe, chạm vào một trong 32 cảm xúc. vào ngôi làng của bạn. một dòng nhật ký nế" — [nguồn](https://voz.vn/t/feelbits-app-nhat-ky-cam-xuc-minh-tu-lam-cho-iphone-xin-gop-y.1310205)
  - `[web/VN]`: "Top ứng dụng xem lịch âm tốt nhất cho điện thoại | Viết bởi dinhgiapit. # Top ứng dụng xem lịch m tốt nhất cho điện thoại ## Trong bài viết này, mình sẽ giới thiệu cho các bạn những ứng dụng xem lịch Việt, xem lịch m tốt nhất trên điện thoạ…" — [nguồn](https://tinhte.vn/thread/top-ung-dung-xem-lich-am-tot-nhat-cho-dien-thoai.3968232)

### 2.3. Lý do bỏ app cũ, chuyển đổi đối thủ & Cách xoay xở hiện tại (Switching Triggers & Workarounds)

- `[app_store/US ⭐3/5]` *(author `cbdf5b3a`)*: "Too many ads constantly. I just went into two screens and didn’t really click anything and had to watch like five or six at it’s horrible. I deleted the app" — [nguồn](https://itunes.apple.com/us/review?id=1444277220&type=Purple%20Software)
- `[app_store/US ⭐1/5]` *(author `9650ddc6`)*: "I used to truly love this app but I’m finally uninstalling." — [nguồn](https://itunes.apple.com/us/review?id=1233064572&type=Purple%20Software)
- `[app_store/US ⭐1/5]` *(author `f6263494`)*: "So I uninstalled/redownloaded only to find a bunch of popups and premium offers." — [nguồn](https://itunes.apple.com/us/review?id=1233064572&type=Purple%20Software)
- `[app_store/US ⭐2/5]` *(author `b8a5d10e`)*: "I am not going to deal with all these app issues, so I deleted the app completely." — [nguồn](https://itunes.apple.com/us/review?id=1233064572&type=Purple%20Software)
- `[app_store/US ⭐1/5]` *(author `6bd7414e`)*: "Spammy AF. Cannot use the app due to the insane amount of pop ups it has bullying you into buying the premium version. Deleted the app before I finished clicking past at least 15" — [nguồn](https://itunes.apple.com/us/review?id=6464039288&type=Purple%20Software)
- `[app_store/US ⭐1/5]` *(author `095e942d`)*: "Ads. Saw some Fox News ads. So I deleted the app" — [nguồn](https://itunes.apple.com/us/review?id=1444277220&type=Purple%20Software)

---

## 3. Nghiên cứu Đối thủ: Họ đang có gì & Đang làm tệ ở đâu?

### 3.1. Ma trận tính năng Đối thủ (Có tốt vs. Có nhưng lỗi bị chê vs. Thiếu)

*(Đọc từ mô tả store + đối chiếu trực tiếp với review 1–3★ và 4–5★ của chính app đó)*

| App đối thủ | Store/TT | Rating | 1–3★/Tổng | UX / Nhanh | Tự động / Smart | Sync đa thiết bị | Offline / Backup | Xuất dữ liệu | Thống kê / Tùy biến | Chia sẻ / Bản địa | Giá / Quảng cáo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| [Daily Tarot Card Reading Aur](https://apps.apple.com/us/app/daily-tarot-card-reading-aura/id1444277220?uo=4) | `ap/US` | 4.62 | 26/30 | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (2) | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (16) |
| [Numerology - Cosmic Frequenc](https://apps.apple.com/vn/app/numerology-cosmic-frequency/id1590124311?uo=4) | `ap/VN` | 2.64 | 24/30 | ⚠️ Lỗi/Chê (16) | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ |
| [Mystic Mondays](https://apps.apple.com/us/app/mystic-mondays/id1233064572?uo=4) | `ap/US` | 4.19 | 23/30 | ✅ Có | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (2) | ⚠️ Lỗi/Chê (13) |
| [MintPull - Rip TCG Pocket](https://apps.apple.com/us/app/mintpull-rip-tcg-pocket/id6762112073?uo=4) | `ap/US` | 4.77 | 22/30 | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có |
| [My Tarot: Tarot Reading](https://apps.apple.com/vn/app/my-tarot-tarot-reading/id1449538589?uo=4) | `ap/VN` | 4.36 | 18/30 | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ✅ Có |
| [Astro Future - Daily Horosco](https://apps.apple.com/us/app/astro-future-daily-horoscope/id1119123378?uo=4) | `ap/US` | 4.77 | 15/30 | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ✅ Có | ⚠️ Lỗi/Chê (4) | ✅ Có | ⚠️ Lỗi/Chê (5) |
| [Zenfulnote: Journal & Heal](https://apps.apple.com/us/app/zenfulnote-journal-heal/id6464039288?uo=4) | `ap/US` | 4.82 | 15/30 | ✅ Có | ⚠️ Lỗi/Chê (2) | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (7) |
| [Numerology-Digital energy](https://apps.apple.com/vn/app/numerology-digital-energy/id1536515586?uo=4) | `ap/VN` | 4.47 | 12/30 | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ⚠️ Lỗi/Chê (3) |
| [Shadow Work - Mindberg](https://apps.apple.com/us/app/shadow-work-mindberg/id6446803413?uo=4) | `ap/US` | 4.68 | 12/30 | ⚠️ Lỗi/Chê (2) | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ⚠️ Lỗi/Chê (5) |
| [Đọc bài tarot](https://play.google.com/store/apps/details?id=com.tarottum.tarot) | `go/VN` | 4.65 | 11/50 | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ✅ Có | ✅ Có |
| [Boi Bai Tarot](https://apps.apple.com/vn/app/boi-bai-tarot/id1298371239?uo=4) | `ap/VN` | 4.56 | 11/30 | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ | ✅ Có | ❌ Thiếu/Chưa rõ |
| [Thần số học Pitago](https://play.google.com/store/apps/details?id=com.hintdesk.numerology) | `go/VN` | 3.70 | 11/24 | ✅ Có | ✅ Có | ✅ Có | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ❌ Thiếu/Chưa rõ | ✅ Có | ⚠️ Lỗi/Chê (4) |

**Đối thủ được người dùng tự nhắc nhiều nhất trên diễn đàn/web (V2EX, HN, Web, YouTube):** **Tarot** (93), **Thần Số Học** (59), **Thần số học** (59), **Chữa Lành** (35), **Numerology** (34), **Bói bài Tarot** (19), **Nhật ký** (15), **Bản Đồ Sao** (15), **Shadow Work** (13), **Bói tarot** (13)

### 3.2. Phân tích sâu từng đối thủ lớn (Competitor Teardown)

#### [Daily Tarot Card Reading Aura](https://apps.apple.com/us/app/daily-tarot-card-reading-aura/id1444277220?uo=4) (`app_store` · `US` · 4.62★, 15,071 đánh giá)
- **Nhà phát triển:** IVAN ANTIC · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-12-08` · **Mẫu review thu được:** 30 (26 review 1–3★ / 4 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** Thống kê / Tùy biến (2 review 1–3★), Giá / Quảng cáo (16 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Fun & Supportive App. This app is fun to interact with and the tarot readings have a supportive quality that can lead to healthy introspection. It is also well designed. The colors and cards…"
  - 👍 "Really a great app. It’s a really great app and taught me about tarot solitaire (which I do as my main type of reading now!) I like it a lot"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] Steaks your money: Reported app for fraud and I'm reporting the purchase to my credit card as well. Definitely encouraging everyone else to do so as well. Still gives you pop up ads eve…"
  - 👎 "[⭐1] Do NOT get: I have had this app for years and loved it until I got bombarded with constant ads so I literally pay the fee for no ads and it’s a scam because for some reason I still have…"
  - 👎 "[⭐1] Nonstop Ads: I’m sure the app is fine if you don’t mind constant ads that you can’t get out of. I was willing to pay for this app, but I never got to that point. Lost patience with it w…"

#### [Numerology - Cosmic Frequency](https://apps.apple.com/vn/app/numerology-cosmic-frequency/id1590124311?uo=4) (`app_store` · `VN` · 2.64★, 116 đánh giá)
- **Nhà phát triển:** Duc Hung Le · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2025-02-24` · **Mẫu review thu được:** 30 (24 review 1–3★ / 6 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** UX / Nhanh (16 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Muốn hồi phục bản đã mua. Mình đổi máy điện thoại giờ làm sao để đổi sang máy mới hả bạn"
  - 👍 "App cải thiện tốc độ và không mất phí sử dụng. App tốt👍🏻 cần phát huy"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] Chán: App lag với giật chả xem nổi cái gì trừ khi nạp VIP :))"
  - 👎 "[⭐1] Huỷ đăng ký: Mình ấn nhầm vào mua gói 149k, giờ huỷ kiểu gì nhỉ?"
  - 👎 "[⭐1] Vào là treo táo rồi thoát ra. Không dùng được"

#### [Mystic Mondays](https://apps.apple.com/us/app/mystic-mondays/id1233064572?uo=4) (`app_store` · `US` · 4.19★, 1,253 đánh giá)
- **Nhà phát triển:** Mystic Mondays LLC · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-11-28` · **Mẫu review thu được:** 30 (23 review 1–3★ / 7 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** Chia sẻ / Bản địa (2 review 1–3★), Giá / Quảng cáo (13 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Still loving the deck & app. The Mystic Mondays app is part of my daily morning routine—I love kicking off my morning with a little daily message & guidance, & love grabbing the crystal I ge…"
  - 👍 "Changing lives Gracefully! 🧿🙏🏼. This is more than just another zodiac sign app for your phone. I have been utilizing this app for almost a week, it gives and so much more! 🙏🏼First thing, I a…"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] A big change for the worse: I loved this app as recently as 2023/24, however since then it has been restructured so that instead of being able to see the whole reading for any one speci…"
  - 👎 "[⭐1] Lost its charm: I used to use this app a lot more before 2023 and it used to be so much more usable and fun. But like every other company they got greedy and locked all of the features…"
  - 👎 "[⭐1] I Can Live Without It: In a world where every streaming platform/subscription service is raising their price every 3-5 business days, or including ad tiers to squeeze out every single p…"

#### [MintPull - Rip TCG Pocket](https://apps.apple.com/us/app/mintpull-rip-tcg-pocket/id6762112073?uo=4) (`app_store` · `US` · 4.77★, 6,955 đánh giá)
- **Nhà phát triển:** Arcane Answers Studio Limited · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-12-14` · **Mẫu review thu được:** 30 (22 review 1–3★ / 8 review 4–5★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Not horrible lol :). Decent odds, easy to use when it comes to withdrawing and putting money in. Haven’t hit anything huge but hopefully my time comes soon lol. Overall, it’s a good app. Onl…"
  - 👍 "Banjor. I got a free bonus 30.$ and i had .97 so now i had enough to rip a pack 1$ ans won a 8.37$ card thats nuts"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] STAY AWAY! SCAM: UPDATE: they have officially stolen my money and deleted my account. They stole $100 from me. This is a warning, there are much better apps out there. Stay away from th…"
  - 👎 "[⭐1] It’s real, but scammy too: They have a promo where your first pack is risk free up to $50. I just did that. Got a terrible card worth 19 sold it back trying to cash out my $.50 this app…"
  - 👎 "[⭐1] Worse than video poker: Atleast when you win on video poker you can withdraw for free. If these apps would use the money they drain from you to have free shipping they might be better.…"

#### [My Tarot: Tarot Reading](https://apps.apple.com/vn/app/my-tarot-tarot-reading/id1449538589?uo=4) (`app_store` · `VN` · 4.36★, 25 đánh giá)
- **Nhà phát triển:** Hoang Viet Tran · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-11-29` · **Mẫu review thu được:** 30 (18 review 1–3★ / 12 review 4–5★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Tạm. Nên hạn chế cho đổi tên account liên tục vì một số người hay lợi dụng việc dễ thay đổi thông tin để spam khá nhiều khiến môi trường bị loãng, nhàm chán."
  - 👍 "Tốt. Mình đã sử dụng app được hơn 1 năm rồi, mình thấy xem tình duyên rất chuẩn. Hi vọng app ra thêm chức năng giải trải bài tự chọn ạ"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] Cứ hiện AI không coi được ?: Mình nạp tiền vào để xem tử vi cả năm mà lúc nạp xong thì lại kêu là AI không thể được là sao? Rồi nạp vào đó bây giờ đê rlamf gì ? Coi chỉ tay cũng không đ…"
  - 👎 "[⭐1] Tệ: Mình xem tarot các bạn reader mới vào đọc ngẫu nhiêu xong trả lời k theo thứ tự. Lúc nào bào cũng bị trôi hết. Phí tiền"
  - 👎 "[⭐1] Không bói được.: Phần cập nhật thông tin cá nhân bị lỗi, nó cứ đơ ở đó, không thể chọn các mục xem bói được."

#### [Astro Future - Daily Horoscope](https://apps.apple.com/us/app/astro-future-daily-horoscope/id1119123378?uo=4) (`app_store` · `US` · 4.77★, 20,272 đánh giá)
- **Nhà phát triển:** Scaldis Pte Ltd · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-11-21` · **Mẫu review thu được:** 30 (15 review 1–3★ / 15 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** Thống kê / Tùy biến (4 review 1–3★), Giá / Quảng cáo (5 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "Favorite Astro App By a Landslide. This is, hands down, my favorite astrology app. I’ve been using Astro Future for more than 5 years. I especially appreciate the language Astro Future uses.…"
  - 👍 "I love it but wish aspects in chart comparisons were clickable!. This is by far my favorite astrology app, but it’s lacking the ability to click aspects of compared charts! It would be utter…"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] Not well built: I downloaded this app, I saw a recondition on tiktok and thought it would be really interesting. 1.) it did not EVEN have my hometown. Why finish an app and make your ho…"
  - 👎 "[⭐1] WAS the best Astrology app: I saw was because just about everything is paywalled. I understand the need to make money but I’ve used the app for many years now and it’s frustrating to se…"
  - 👎 "[⭐1] Not good, scammers !: They got all the data for all the people I put info into this app. This app was free and now it requires payment. So, basically if I do not pay now to them they do…"

#### [Zenfulnote: Journal & Heal](https://apps.apple.com/us/app/zenfulnote-journal-heal/id6464039288?uo=4) (`app_store` · `US` · 4.82★, 2,834 đánh giá)
- **Nhà phát triển:** Zenfulnote LLC · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2026-09-21` · **Mẫu review thu được:** 30 (15 review 1–3★ / 15 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** Tự động / Smart (2 review 1–3★), Giá / Quảng cáo (7 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "This app may save my life. The ability to quickly jot down thoughts and assign characters to them. It’s so streamlined compared to anything else I’ve ever seen/just doing traditional journal…"
  - 👍 "Best Inner work app. In love with this app and already recọmmended it to my parents and siblings so we can all to the much needed inner work together. Best features I recọmmend you use are t…"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] Trash: So I bought the book and the journal and love it. And all through the book is the QR code for this app so I decided to check it out. They grant me a “free” year which is awesome!…"
  - 👎 "[⭐1] can’t access my own journal entries anymore: all my journal prompts are unreadable… the AI analysis is still there but everything i wrote is in < code > therefore the app has become poi…"
  - 👎 "[⭐1] There are multiple issues: It’s oddly put together and no clear directions. Tried to do the app lock bit, but it didn’t unlock after the meditation, had to do manually. Tells me to jour…"

#### [Numerology-Digital energy](https://apps.apple.com/vn/app/numerology-digital-energy/id1536515586?uo=4) (`app_store` · `VN` · 4.47★, 730 đánh giá)
- **Nhà phát triển:** VIET START UP JOINT STOCK COMPANY · **Giá:** Free (IAP) · **Cập nhật gần nhất:** `2025-10-22` · **Mẫu review thu được:** 30 (12 review 1–3★ / 18 review 4–5★).
- **Lỗ hổng khai thác được (bị chê nhiều nhất):** Giá / Quảng cáo (3 review 1–3★).
- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**
  - 👍 "App hữu ích. mã giới thiệu TA00486. Giúp bản thân khám phá thêm nhiều điều còn chưa biết. Nhập mã giới thiệu TA00486 để mình và bạn đều nhận 30 xu nha"
  - 👍 "App hay. Cơ bản là nhiều thông tin. Các bạn nhập mã giới thiệu nhận xu nhé 1A19805"
- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**
  - 👎 "[⭐1] Trải nghiệm rất tệ: Tất cả các mục đều phải nộp tiền nâng cấp, ko có cái nào là miễn phí, lấy thông tin cá nhân người dùng và ko cho lại được lợi ích gì."
  - 👎 "[⭐1] App lừa đảo: Mình mua gói hồ sơ để xem 2 người, đã trừ tiền trong ví mà không thể tạo được hồ sơ, không những trừ 1 lần mà tận 2 lần, quá lừa đảo"
  - 👎 "[⭐1] Tệ: Mình nghĩ mn ng k nên tải. Phí time.app cứ nâng cấp quài. Mua gói vẫn k xem dc những thứ như qc.mua gói như k mua z"

---

## 4. Khoảng trống Cạnh tranh & Góc Khai thác để Đánh chiếm (Competitive Gap & MVP Strategy)

| Phân loại | Năng lực / Tính năng | Đối thủ có / Bị lỗi | Tổng phàn nàn | Góc khai thác cụ thể để thắng đối thủ |
|---|---|---:|---:|---|
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)** | 38 có / 18 bị chê | 111 | Không quảng cáo popup/lắc máy làm phiền; gói Pro minh bạch có lựa chọn **mua đứt (one-time)** và dùng thử rõ ràng không bẫy trừ tiền. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Thống kê, báo cáo tiến độ & tùy biến linh hoạt** | 46 có / 6 bị chê | 92 | Thống kê tiến độ trực quan theo tuần/tháng/năm + tùy biến danh mục, chu kỳ và mục tiêu cá nhân không rập khuôn. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Chia sẻ nhóm/gia đình & Bản địa hóa (Tiếng Việt / Dữ liệu địa phương)** | 36 có / 1 bị chê | 71 | Làm tốt bản địa hóa (tiếng Việt tự nhiên, dữ liệu/thói quen địa phương chuẩn) và chia sẻ nhóm/gia đình rõ ràng. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Thao tác nhanh, widget & giao diện tối giản** | 36 có / 5 bị chê | 36 | Tối giản luồng lõi (thao tác xong ≤ 3 giây + widget màn hình chính), cắt bỏ tính năng râu ria làm chậm app. |
| 🎯 **Lỗ hổng lớn (Đối thủ làm tệ)** | **Xuất / Nhập dữ liệu mở (CSV / PDF / Excel / Markdown)** | 13 có / 1 bị chê | 28 | Cho phép xuất/nhập dữ liệu chuẩn (CSV/PDF/JSON sạch, không đóng watermark khó chịu) để người dùng yên tâm không bị khóa chặt. |
| 🚀 **Khoảng trống (Ít đối thủ làm)** | **Đồng bộ đa thiết bị & chuyển đổi iOS ↔ Android / Web** | 12 có / 0 bị chê | 22 | Đồng bộ hai chiều iOS ↔ Android ổn định và khôi phục 1 chạm khi đổi máy, không khóa chặt vào 1 hệ sinh thái. |
| 🧱 **Chuẩn nền (Bắt buộc phải có)** | **Tự động hóa, nhận diện thông minh & nhắc nhở (Scan / OCR / AI / Reminder)** | 72 có / 1 bị chê | 15 | Tự động hóa bước nhập liệu tốn công nhất (chụp/scan/share nhanh, nhắc nhở đúng ngữ cảnh, dữ liệu bản địa chính xác). |
| 🧱 **Chuẩn nền (Bắt buộc phải có)** | **Offline / Local-first & Sao lưu chủ động (BYO Cloud)** | 41 có / 0 bị chê | 14 | Kiến trúc Local-first (dùng 100% offline không bắt buộc tài khoản) + auto-backup thẳng vào Google Drive/iCloud của chính người dùng. |

### Đề xuất định vị MVP cụ thể từ dữ liệu đối thủ:
- **Mũi nhọn khác biệt (Wedge — tập trung làm xuất sắc ngay v1 để kéo người dùng từ đối thủ):**
  1. **Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)** (*18 đối thủ bị chê, 111 phàn nàn*): Không quảng cáo popup/lắc máy làm phiền; gói Pro minh bạch có lựa chọn **mua đứt (one-time)** và dùng thử rõ ràng không bẫy trừ tiền.
  1. **Thống kê, báo cáo tiến độ & tùy biến linh hoạt** (*6 đối thủ bị chê, 92 phàn nàn*): Thống kê tiến độ trực quan theo tuần/tháng/năm + tùy biến danh mục, chu kỳ và mục tiêu cá nhân không rập khuôn.
  1. **Chia sẻ nhóm/gia đình & Bản địa hóa (Tiếng Việt / Dữ liệu địa phương)** (*1 đối thủ bị chê, 71 phàn nàn*): Làm tốt bản địa hóa (tiếng Việt tự nhiên, dữ liệu/thói quen địa phương chuẩn) và chia sẻ nhóm/gia đình rõ ràng.
- **Chuẩn nền phải đạt (Table Stakes — làm gọn, sạch, không để mất điểm):**
  - Tự động hóa, nhận diện thông minh & nhắc nhở (Scan / OCR / AI / Reminder)
  - Offline / Local-first & Sao lưu chủ động (BYO Cloud)
- **Thứ NÊN BỎ QUA ở MVP để tránh vết xe đổ của đối thủ lớn:** không nhồi tính năng phụ râu ria làm chậm app; không buộc tạo tài khoản cloud độc quyền để bắt đầu sử dụng; không chèn quảng cáo toàn màn hình / quảng cáo lắc máy.

---

## 5. Bảng xếp hạng Cơ hội, Google Trends & Mức độ Tin cậy

| # | Chủ đề Pain Point | Điểm (0–100) | Verdict | Độ tin cậy | Tác giả / Nền tảng | Google Trends (12 tháng) | Đề xuất |
|---:|---|---:|---|---|---:|---|---|
| 1 | **Vấn đề đặc thù ngách #2: bị xoá dữ liệu năm 2023, 2024?** | **78.8** | `BUILD` | **HIGH** (100/100) | 65 tác giả / 4 nguồn | VN: rising (52/100, +14%) · US: declining (31/100, -43%) | `MOBILE_APP` |
| 2 | **Quảng cáo dày đặc, paywall & subscription quá đắt** | **77.1** | `BUILD` | **HIGH** (100/100) | 94 tác giả / 4 nguồn | VN: rising (52/100, +14%) · US: declining (31/100, -43%) | `MOBILE_APP` |
| 3 | **App hay crash, lag, lỗi cập nhật & thiếu ổn định** | **76.8** | `BUILD` | **HIGH** (100/100) | 83 tác giả / 3 nguồn | VN: rising (52/100, +14%) · US: declining (31/100, -43%) | `MOBILE_FIRST_WITH_WEB` |
| 4 | **Vấn đề đặc thù ngách #1: Lừa người chơi bai thu tiền trước khi hỏi?** | **74.9** | `BUILD` | **HIGH** (100/100) | 55 tác giả / 4 nguồn | VN: rising (52/100, +14%) · US: declining (31/100, -43%) | `MOBILE_APP` |
| 5 | **Thiếu thống kê/báo cáo trực quan, tùy biến & xuất dữ liệu mở (CSV/PDF/Excel)** | **73.1** | `BUILD` | **HIGH** (100/100) | 42 tác giả / 3 nguồn | VN: rising (52/100, +14%) · US: declining (31/100, -43%) | `MOBILE_FIRST_WITH_WEB` |
| 6 | **Thiếu tự động hóa, nhận diện thông minh (OCR / Scan / AI / Nhắc nhở / Tích hợp)** | **70.4** | `BUILD` | **HIGH** (95/100) | 38 tác giả / 4 nguồn | Chưa kiểm (unknown) | `MOBILE_APP` |
| 7 | **Thiếu chia sẻ nhóm/gia đình, đa ngôn ngữ/dữ liệu bản địa & đa nền tảng** | **69.6** | `BUILD` | **HIGH** (95/100) | 40 tác giả / 3 nguồn | Chưa kiểm (unknown) | `MOBILE_FIRST_WITH_WEB` |
| 8 | **Lỗi đồng bộ đa thiết bị, mất dữ liệu & thiếu sao lưu / chế độ offline** | **66.9** | `BUILD` | **HIGH** (95/100) | 20 tác giả / 3 nguồn | Chưa kiểm (unknown) | `MOBILE_APP` |
| 9 | **Vấn đề đặc thù ngách #3: bói chớt quớt không đúng** | **64.4** | `BUILD` | **MEDIUM** (60/100) | 10 tác giả / 2 nguồn | Chưa kiểm (unknown) | `MOBILE_APP` |
| 10 | **Giao diện rườm rà, nhiều tính năng thừa & khó thao tác nhanh** | **57.0** | `REVIEW` | **MEDIUM** (68/100) | 11 tác giả / 2 nguồn | Chưa kiểm (unknown) | `MOBILE_APP` |

> **Lưu ý đọc điểm:** Công thức nhân `Score = 100 × ODI^0.35 × Freq^0.15 × WTP^0.20 × Trend^0.10 × Feasibility^0.20` (đề xuất lấy cảm hứng từ ODI của Ulwick; `unknown` không bao giờ bị gộp thành `0`).

---

## 6. Phân tích chi tiết Top 5 Cơ hội & Kiểm toán độ tin cậy

### 6.1. Vấn đề đặc thù ngách #2: bị xoá dữ liệu năm 2023, 2024? — `BUILD` (78.8/100)

Nhóm phàn nàn đặc thù của ngách tự động gom cụm bằng TF-IDF ngoài các nhóm phổ quát.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 65 đề cập hợp lệ (từ 65 thô, trần ≤3/tác giả), **65 tác giả duy nhất** trên **4 nền tảng** (`app_store, google_play, web, youtube`), thị trường `US, VN`.
- **Cơ cấu nguồn:** 62 review 1–3★ từ App Store/Google Play · 3 thảo luận mạng xã hội/web · 41 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+411.7%).
- **Thành phần điểm:** Importance `9.2/10` · Satisfaction `7.36/10` · ODI `11.04/20` · WTP `1.0` (explicit=6, implicit=1) · Trend `0.95` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `card`, `don`, `pay`, `cards`, `use`, `money`

**Khuyến nghị App vs Web:** `MOBILE_APP` (Mobile hints=6, Web hints=1; tín hiệu nổi bật: `mobile:quick_entry, web:multi_user_collab`).
> Người dùng yêu cầu mạnh các tính năng gắn với thiết bị di động (nhập nhanh, offline, OCR/SMS, review chủ yếu từ App Store/Google Play).

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `bói bài tarot` | 51.9 | 100 | +14.5% | **`rising`** | cache |
| `US` | `tarot reading app` | 31.4 | 100 | -42.8% | **`declining`** | cache |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 65 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 4 nền tảng: app_store, google_play, web, youtube
  - ✅ Khớp chéo giữa review 1–3★ (62) và thảo luận mạng xã hội (3)
  - ✅ Google Trends xác nhận có cầu thực (VN: rising (avg 51.9/100, +14.5%))
  - ✅ Có 6 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 41 tuần liên tiếp (tăng trưởng +411.7%)
  - ✅ Đã trích xuất & xác minh trích dẫn bằng LLM (llm_batch)
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'Vấn đề đặc thù ngách #2: bị xoá dữ liệu năm 2023, 2024?' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'Vấn đề đặc thù ngách #2: bị xoá dữ liệu năm 2023, 2024?'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `f6fc168d`)*: "when I am trying to restore the purchase on my new phone, it keeps telling me that I never purchased it before." — [nguồn](https://itunes.apple.com/us/review?id=898545043&type=Purple%20Software)
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `4c2979cd`)*: "So after all these years (and actually purchasing a physical deck), I have to pay for a daily card?" — [nguồn](https://itunes.apple.com/us/review?id=1233064572&type=Purple%20Software)
- `[google_play/VN ⭐1/5]` *(author `40c82d55`)*: "bị xoá dữ liệu năm 2023, 2024?" — [nguồn](https://play.google.com/store/apps/details?id=com.selfcare.diary.mood.tracker.moodpress)
- `[youtube/US]` *(author `164b18fb`)*: "Which Tarot Card Vanished? 🔮 Two Rounds, No Pausing #Shorts. Memorize the cards before they turn over. One goes missing in each round, and the second round gives you less time. Did you" — [nguồn](https://www.youtube.com/watch?v=5mhDMkpiFIU)
- `[web/VN]` *(author `anon`)*: "##### Junior Member * #10 > vstevenphan đã nói: > > Xem tệp đính kèm 2827727 > > Nhấp để mở rộng..." — [nguồn](https://voz.vn/t/ru-re-anh-em-choi-game-dark-war-survival-game-chien-thuat-ban-do-mo-thoi-gian-thuc-nhu-rok.1045229)

### 6.2. Quảng cáo dày đặc, paywall & subscription quá đắt — `BUILD` (77.1/100)

Người dùng phàn nàn app chèn quảng cáo gây khó chịu, khóa tính năng cơ bản sau paywall hoặc phí thuê bao định kỳ quá cao.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 94 đề cập hợp lệ (từ 94 thô, trần ≤3/tác giả), **94 tác giả duy nhất** trên **4 nền tảng** (`app_store, google_play, web, youtube`), thị trường `US, VN`.
- **Cơ cấu nguồn:** 69 review 1–3★ từ App Store/Google Play · 25 thảo luận mạng xã hội/web · 56 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+870.1%).
- **Thành phần điểm:** Importance `8.87/10` · Satisfaction `7.36/10` · ODI `10.38/20` · WTP `1.0` (explicit=20, implicit=21) · Trend `0.95` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `ads`, `subscription`, `quảng`, `cáo`, `free`, `watch`

**Khuyến nghị App vs Web:** `MOBILE_APP` (Mobile hints=17, Web hints=10; tín hiệu nổi bật: `web:export_reporting, web:multi_user_collab, mobile:camera_ocr, mobile:quick_entry`).
> Người dùng yêu cầu mạnh các tính năng gắn với thiết bị di động (nhập nhanh, offline, OCR/SMS, review chủ yếu từ App Store/Google Play).

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `bói bài tarot` | 51.9 | 100 | +14.5% | **`rising`** | cache |
| `US` | `tarot reading app` | 31.4 | 100 | -42.8% | **`declining`** | cache |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 94 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 4 nền tảng: app_store, google_play, web, youtube
  - ✅ Khớp chéo giữa review 1–3★ (69) và thảo luận mạng xã hội (25)
  - ✅ Google Trends xác nhận có cầu thực (VN: rising (avg 51.9/100, +14.5%))
  - ✅ Có 20 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 56 tuần liên tiếp (tăng trưởng +870.1%)
  - ✅ Đã trích xuất & xác minh trích dẫn bằng LLM (llm_batch)
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'Quảng cáo dày đặc, paywall & subscription quá đắt' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'Quảng cáo dày đặc, paywall & subscription quá đắt'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `fefd9b49`)*: "Nonstop Ads. I’m sure the app is fine if you don’t mind constant ads that you can’t get out of. I was willing to pay for this app, but I never got to that point. Lost patience with it within the first 2 minutes" — [nguồn](https://itunes.apple.com/us/review?id=1444277220&type=Purple%20Software)
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `87b214eb`)*: "we now see one to two sentences, then have to swipe to read the next one to two sentences, and so on- the worst part being that nothing in its entirety is free" — [nguồn](https://itunes.apple.com/us/review?id=1233064572&type=Purple%20Software)
- `[google_play/VN ⭐2/5 · WTP:`explicit`]` *(author `42c0402b`)*: "toàn bắt mua gói... ko xem đc nhiều" — [nguồn](https://play.google.com/store/apps/details?id=com.vitotechnology.StarWalk2Free)
- `[google_play/VN ⭐1/5]` *(author `2365758c`)*: "full of ads even for most basic functions." — [nguồn](https://play.google.com/store/apps/details?id=com.webelinx.tarot)
- `[web/VN]` *(author `anon`)*: "xin lỗi đã lãng phí tài nguyên" — [nguồn](https://voz.vn/t/nho-xem-que-kinh-dich.334692)

### 6.3. App hay crash, lag, lỗi cập nhật & thiếu ổn định — `BUILD` (76.8/100)

Người dùng gặp tình trạng văng app, treo màn hình, mở chậm hoặc tính năng quen thuộc bị hỏng ngay sau bản cập nhật mới.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 83 đề cập hợp lệ (từ 83 thô, trần ≤3/tác giả), **83 tác giả duy nhất** trên **3 nền tảng** (`app_store, google_play, web`), thị trường `US, VN`.
- **Cơ cấu nguồn:** 73 review 1–3★ từ App Store/Google Play · 10 thảo luận mạng xã hội/web · 48 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+398.4%).
- **Thành phần điểm:** Importance `8.82/10` · Satisfaction `7.36/10` · ODI `10.28/20` · WTP `1.0` (explicit=7, implicit=5) · Trend `0.95` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `lag`, `lỗi`, `xem`, `update`, `vào`, `hay`

**Khuyến nghị App vs Web:** `MOBILE_FIRST_WITH_WEB` (Mobile hints=7, Web hints=5; tín hiệu nổi bật: `web:multi_user_collab, web:export_reporting, mobile:push_reminder, mobile:quick_entry`).
> Có đồng thời nhu cầu thao tác nhanh trên di động và xuất/xem báo cáo trên máy tính — nên làm Mobile App làm lõi kèm web export nhẹ.

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `bói bài tarot` | 51.9 | 100 | +14.5% | **`rising`** | cache |
| `US` | `tarot reading app` | 31.4 | 100 | -42.8% | **`declining`** | cache |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 83 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 3 nền tảng: app_store, google_play, web
  - ✅ Khớp chéo giữa review 1–3★ (73) và thảo luận mạng xã hội (10)
  - ✅ Google Trends xác nhận có cầu thực (VN: rising (avg 51.9/100, +14.5%))
  - ✅ Có 7 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 48 tuần liên tiếp (tăng trưởng +398.4%)
  - ✅ Đã trích xuất & xác minh trích dẫn bằng LLM (llm_batch)
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'App hay crash, lag, lỗi cập nhật & thiếu ổn định' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'App hay crash, lag, lỗi cập nhật & thiếu ổn định'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `2475f563`)*: "went to subscribe to the yearly subscription where it says you get one month free and was instantly charged 120$… which i am not happy about." — [nguồn](https://itunes.apple.com/us/review?id=1233064572&type=Purple%20Software)
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `33ddc133`)*: "Features I’ve already USED POINTS to unlock (like my birth cards) are now hidden behind a pay wall. Im deleting the app after this update." — [nguồn](https://itunes.apple.com/us/review?id=1233064572&type=Purple%20Software)
- `[google_play/VN ⭐1/5]` *(author `af378b57`)*: "Game vào hay bị lag Và ko có tiếng việt" — [nguồn](https://play.google.com/store/apps/details?id=com.escapistgames.starchart)
- `[google_play/VN ⭐1/5]` *(author `f9cd8c1e`)*: "chọn một hành tinh mà nó bị văng ra bực vãi" — [nguồn](https://play.google.com/store/apps/details?id=com.noctuasoftware.stellarium_free)
- `[web/VN]` *(author `anon`)*: "Bộ bài Tarot gồm 22 lá bài thuộc nhóm Ẩn Chính (Major Arcana) – tượng trưng cho các yếu tố lớn, mang tính định hướng trong cuộc đời (như Lá Thế Giới – The World, Lá Tử Thần – Death, Lá Người Treo Ngược – The Hanged Man…) và 56 lá bài thuộc nhóm Ẩn Phụ (Minor Arcana) – phản ánh các khía cạnh thường nhật, chi tiết hơn." — [nguồn](https://thuvienphapluat.vn/phap-luat-doanh-nghiep/cau-hoi-thuong-gap/boi-bai-tarot-la-gi-boi-tarot-co-dang-tin-khong-8975.html)

### 6.4. Vấn đề đặc thù ngách #1: Lừa người chơi bai thu tiền trước khi hỏi? — `BUILD` (74.9/100)

Nhóm phàn nàn đặc thù của ngách tự động gom cụm bằng TF-IDF ngoài các nhóm phổ quát.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 55 đề cập hợp lệ (từ 55 thô, trần ≤3/tác giả), **55 tác giả duy nhất** trên **4 nền tảng** (`app_store, google_play, web, youtube`), thị trường `VN`.
- **Cơ cấu nguồn:** 46 review 1–3★ từ App Store/Google Play · 9 thảo luận mạng xã hội/web · 46 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+315.6%).
- **Thành phần điểm:** Importance `8.49/10` · Satisfaction `7.36/10` · ODI `9.62/20` · WTP `1.0` (explicit=5, implicit=2) · Trend `0.95` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `sao`, `quá`, `cái`, `tiền`, `sai`, `vào`

**Khuyến nghị App vs Web:** `MOBILE_APP` (Mobile hints=3, Web hints=0; tín hiệu nổi bật: `chưa đủ tín hiệu đặc thù`).
> Người dùng yêu cầu mạnh các tính năng gắn với thiết bị di động (nhập nhanh, offline, OCR/SMS, review chủ yếu từ App Store/Google Play).

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `bói bài tarot` | 51.9 | 100 | +14.5% | **`rising`** | cache |
| `US` | `tarot reading app` | 31.4 | 100 | -42.8% | **`declining`** | cache |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 55 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 4 nền tảng: app_store, google_play, web, youtube
  - ✅ Khớp chéo giữa review 1–3★ (46) và thảo luận mạng xã hội (9)
  - ✅ Google Trends xác nhận có cầu thực (VN: rising (avg 51.9/100, +14.5%))
  - ✅ Có 5 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 46 tuần liên tiếp (tăng trưởng +315.6%)
  - ✅ Đã trích xuất & xác minh trích dẫn bằng LLM (llm_batch)
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'Vấn đề đặc thù ngách #1: Lừa người chơi bai thu tiền trước khi hỏi?' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'Vấn đề đặc thù ngách #1: Lừa người chơi bai thu tiền trước khi hỏi?'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[google_play/VN ⭐1/5 · WTP:`explicit`]` *(author `d72aa21b`)*: "không biết cách dùng nên xoá, xong bị trừ tiền cho dù mình không dùng app, mà đâu có rẻ 378k :)))" — [nguồn](https://play.google.com/store/apps/details?id=com.tarottum.tarot)
- `[google_play/VN ⭐1/5 · WTP:`explicit`]` *(author `f26ecf5b`)*: "Tính toán các chỉ số sai. Phần đỉnh cao cuộc đời thì chân đế sắp xếp thứ tự cộng đỉnh sai dẫn đến sai đỉnh cao về cuộc đời. Sai cái cơ bản nhất luôn. Chưa cần mở gói vip mà Cộng cái chỉ số tên riêng đã sai lòi." — [nguồn](https://play.google.com/store/apps/details?id=com.thansohoc.pita)
- `[app_store/VN ⭐1/5 · WTP:`explicit`]` *(author `07b50e15`)*: "Đã thanh toán để mở khoá chức năng mối quan hệ 2 số nhưng ko sử dụng được." — [nguồn](https://itunes.apple.com/vn/review?id=1536515586&type=Purple%20Software)
- `[app_store/VN ⭐1/5 · WTP:`explicit`]` *(author `a0d2504d`)*: "Mất tiền chả xem đc gì" — [nguồn](https://itunes.apple.com/vn/review?id=1536515586&type=Purple%20Software)
- `[youtube/VN]` *(author `f7693f29`)*: "ước gì mình cũng được sống ở thế giởi thú nhân như này nhỉ" — [nguồn](https://www.youtube.com/watch?v=beX1z2JdQAA&lc=UgxPkQYex4KlRKJ6lXx4AaABAg)

### 6.5. Thiếu thống kê/báo cáo trực quan, tùy biến & xuất dữ liệu mở (CSV/PDF/Excel) — `BUILD` (73.1/100)

Người dùng cần thống kê rõ ràng theo nhiều khung thời gian, tùy biến linh hoạt và xuất dữ liệu chuẩn sang CSV/PDF/Excel mà không bị khóa chặt.

**Chỉ số định lượng:**
- **Tần suất & Chống nhiễu:** 42 đề cập hợp lệ (từ 42 thô, trần ≤3/tác giả), **42 tác giả duy nhất** trên **3 nền tảng** (`app_store, web, youtube`), thị trường `US, VN`.
- **Cơ cấu nguồn:** 17 review 1–3★ từ App Store/Google Play · 25 thảo luận mạng xã hội/web · 15 tuần có dữ liệu · Trạng thái chuỗi thời gian: `rising` (+1175.0%).
- **Thành phần điểm:** Importance `8.24/10` · Satisfaction `7.36/10` · ODI `9.12/20` · WTP `1.0` (explicit=2, implicit=7) · Trend `0.95` · Feasibility `0.88`.
- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `pay`, `chart`, `report`, `subscription`, `birth`, `money`

**Khuyến nghị App vs Web:** `MOBILE_FIRST_WITH_WEB` (Mobile hints=13, Web hints=12; tín hiệu nổi bật: `web:export_reporting, mobile:quick_entry, web:multi_user_collab, mobile:push_reminder`).
> Có đồng thời nhu cầu thao tác nhanh trên di động và xuất/xem báo cáo trên máy tính — nên làm Mobile App làm lõi kèm web export nhẹ.

**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**

| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |
|---|---|---:|---:|---:|---|---|
| `VN` | `bói bài tarot` | 51.9 | 100 | +14.5% | **`rising`** | cache |
| `US` | `tarot reading app` | 31.4 | 100 | -42.8% | **`declining`** | cache |

**Kiểm toán độ tin cậy: `HIGH` (100/100)**
- **Điểm củng cố độ tin cậy:**
  - ✅ Mẫu lớn: 42 tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)
  - ✅ Xác nhận chéo trên 3 nền tảng: app_store, web, youtube
  - ✅ Khớp chéo giữa review 1–3★ (17) và thảo luận mạng xã hội (25)
  - ✅ Google Trends xác nhận có cầu thực (VN: rising (avg 51.9/100, +14.5%))
  - ✅ Có 2 bằng chứng sẵn sàng trả tiền (WTP) rõ ràng
  - ✅ Cụm bền vững qua 15 tuần liên tiếp (tăng trưởng +1175.0%)
  - ✅ Đã trích xuất & xác minh trích dẫn bằng LLM (llm_batch)
- **Bước kiểm chứng thực địa đề xuất trước khi code:**
  - [ ] Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề 'Thiếu thống kê/báo cáo trực quan, tùy biến & xuất dữ liệu mở (CSV/PDF/Excel)' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).
  - [ ] Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào 'Thiếu thống kê/báo cáo trực quan, tùy biến & xuất dữ liệu mở (CSV/PDF/Excel)'.
  - [ ] Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.

**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**
- `[app_store/US ⭐1/5 · WTP:`explicit`]` *(author `4ae445ae`)*: "Still gives you pop up ads even after you spend money for credits to eliminate them." — [nguồn](https://itunes.apple.com/us/review?id=1444277220&type=Purple%20Software)
- `[app_store/US ⭐3/5 · WTP:`explicit`]` *(author `dfb2b01c`)*: "Eh. I cant seem to revisit a compatibility report I made without paying for it again. So I won’t pay for it and I’ll move :/" — [nguồn](https://itunes.apple.com/us/review?id=6499107303&type=Purple%20Software)
- `[web/VN]` *(author `anon`)*: "xin lỗi đã lãng phí tài nguyên" — [nguồn](https://voz.vn/t/nho-xem-que-kinh-dich.334692)
- `[web/US · WTP:`implicit`]` *(author `anon`)*: "# Nebula alternatives: six astrology apps compared for 2026 ## Apps like Nebula without psychics ### CHANI Choose it if you want a human voice and a calm tone. Beyond that there is a Pro-Star subscription and a set of one-time reports." — [nguồn](https://sona.cards/blog/nebula-alternatives)
- `[youtube/VN]` *(author `4622aa3f`)*: "Xin giúp con không ngừng mở rộng trái tim, đong đầy tình yêu thương, và lòng trắc ẩn dành cho tất cả mọi người; nguyện cho con luôn giữ được tấm lòng nhân ái, biết thấu cảm và trân trọng, luôn sẵn sàng dang tay giúp đỡ những người kém may mắn hơn mình. 🌿 Bài thực hành kết nối với bản thể sâu thẳm của chính mình🌿 Bước…" — [nguồn](https://www.youtube.com/watch?v=kuuOyNmDY6I&lc=UgxjsylDaS03-i8FjRt4AaABAg)

---

## 7. Phương pháp đánh giá & Giới hạn của báo cáo

1. **Chống nhiễu & PII:** Username gốc không bao giờ được lưu (băm một chiều HMAC-SHA256); email/SĐT/`@mention` bị xóa ngay khi thu thập; mỗi tác giả bị giới hạn tối đa **3 đề cập/cụm** để tránh thiểu số ồn ào.
2. **Chống ảo giác:** Mọi nhận định về đối thủ và mong muốn người dùng đều trích trực tiếp từ dữ liệu `items` (mô tả store + review 1–5★ + thảo luận cộng đồng) kèm URL gốc; số liệu thiếu được ghi rõ `unknown` thay vì điền `0`.
3. **Cách dùng báo cáo này đúng cách:** Chọn 1 **Wedge** ở Mục 4 kết hợp 1 **Persona** ở Mục 2, chạy phỏng vấn nhanh 5–8 người dùng thực + landing page/waitlist để xác nhận tỷ lệ chuyển đổi trước khi viết code MVP.
