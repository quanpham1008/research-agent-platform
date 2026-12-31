# Kiến trúc Kỹ thuật Chuyên sâu: Trụ cột 3 (`Monorepo App Factory + Dual-Rail Billing`) + Trụ cột 6 (`PostHog AI FinOps Telemetry & Kill/Scale Engine`)

- **Ngày thực hiện:** 2026-12-19
- **Phạm vi:** Thiết kế chi tiết kiến trúc Monorepo đa sản phẩm, mô hình cô lập dữ liệu PostgreSQL, hệ thống thanh toán hai đường ray (**SePay/payOS VietQR** + **Stripe/Paddle** + **RevenueCat REST API v2** đồng bộ Web–Mobile), và hệ thống đo lường **PostHog LLM Analytics + FinOps + Signal-Based Kill/Scale Alerts**.
- **Mục tiêu chất lượng:** Dựng 1 MVP có sẵn Auth + Dual-Rail Payment + AI FinOps + CI/CD Gates trong **≤ 1 ngày kỹ thuật**, không mất tiền oan vì lỗi webhook/retry, và biết chính xác từng đồng lãi/lỗ trên từng sản phẩm theo thời gian thực.
- **Trạng thái:** Nghiên cứu & thiết kế kiến trúc — chưa sinh mã triển khai.

---

## 1. Kiến trúc Tổng thể: Monorepo App Factory + Dual-Rail Billing + Unified Telemetry

```mermaid
flowchart TD
    subgraph Factory ["1. Turborepo Multi-App Factory"]
        W1["apps/web-tarot<br/>(Next.js App Router)"]
        W2["apps/web-utility<br/>(Next.js App Router)"]
        M1["apps/mobile-expo<br/>(React Native / Expo)"]
        ADM["apps/studio-cockpit<br/>(Portfolio FinOps & Kill/Scale UI)"]
        PKG["packages/@studio/*<br/>(db | auth | billing | telemetry | ai-gateway | ui-core)"]
        W1 & W2 & M1 & ADM --> PKG
    end

    subgraph Billing ["2. Dual-Rail Billing & Unified Entitlements"]
        VN["Vietnam Web Rail<br/>SePay / payOS (VietQR NAPAS 247)"]
        GL["Global Web Rail<br/>Stripe (+ Stripe Tax/Managed Payments) or Paddle"]
        IAP["Mobile IAP Rail<br/>Apple App Store / Google Play"]
        WH["Idempotent Webhook Ingress<br/>(HMAC/Signature Verify + UNIQUE event_id)"]
        DB[("PostgreSQL<br/>studio_core (Ledger, Entitlements, Outbox)<br/>+ app_<slug> Isolated Schemas")]
        OUT["Transactional Outbox Worker"]
        RC["RevenueCat REST API v2<br/>(Single Entitlement Graph: Web + iOS + Android)"]
    end

    subgraph Telemetry ["3. Pillar 6: PostHog Product + AI FinOps & Governance"]
        PH["PostHog Cloud / Self-Host<br/>(Product Events + $ai_generation + Revenue)"]
        FIN["Nightly/Hourly FinOps & Kill/Scale Evaluator<br/>(TFVC, Override%, CPAO, Gross Margin, 14d Gate)"]
        TG["Telegram Governance Alerts<br/>(Revenue Ping + Margin Breach + Kill/Scale Trigger)"]
    end

    VN & GL --> WH
    IAP --> RC
    RC -->|"Webhook Sync"| WH
    WH -->|"1 Atomic TX: Ledger + Outbox"| DB
    DB --> OUT
    OUT -->|"POST /v2/.../actions/grant_entitlement"| RC
    OUT -->|"Server-side purchase_completed"| PH
    PKG -->|"@posthog/ai $ai_generation + Funnel Events"| PH
    PH -->|"HogQL / LLM Analytics API"| FIN
    DB -->|"Net Revenue & Refund Ledger"| FIN
    FIN --> ADM
    FIN --> TG
```

---

## 2. Trụ cột 3 — Thiết kế Chi tiết `Monorepo App Factory`

### 2.1. Cấu trúc Monorepo (Turborepo + pnpm)

```text
studio-factory/
├── apps/
│   ├── _template-web/             # Boilerplate chuẩn: copy trong 5 phút ra app web mới
│   ├── _template-expo/            # Boilerplate mobile có sẵn RevenueCat + PostHog
│   ├── web-<product-a>/           # App Consumer (ví dụ Tarot/Thần số học)
│   ├── web-<product-b>/           # App Utility/Micro-SaaS
│   └── studio-cockpit/            # Dashboard quản trị danh mục + Kill/Scale nội bộ
├── packages/
│   ├── db/                        # Drizzle ORM + Postgres migrations + Ledger & Outbox
│   ├── auth/                      # Unified Auth (Guest session -> Account linking)
│   ├── billing/                   # Adapters: sepay.ts, payos.ts, stripe.ts, revenuecat.ts
│   ├── ai-gateway/                # Model router + Prompt cache + @posthog/ai wrapper
│   ├── telemetry/                 # Strict Zod event taxonomy (client + server PostHog)
│   ├── ui-core/                   # Accessible primitives nhận token từ DESIGN.md từng app
│   └── validators/                # Shared Zod schemas giữa Web & Expo
├── turbo.json                     # Remote cache + dependency graph
└── .github/workflows/ci.yml       # Typecheck + Unit + Billing Idempotency + Visual QA + Lighthouse
```

### 2.2. Chiến lược Cô lập Cơ sở Dữ liệu PostgreSQL (Rẻ lúc khởi đầu — Dễ tách khi Scale)

Thay vì mở 10 database riêng gây tốn phí quản trị lúc test MVP, dùng **1 cụm PostgreSQL chia Schema Logic + RLS**:
- **Schema `studio_core` (Dùng chung toàn Studio):**
  - `users` (khóa `app_user_id` thống nhất toàn cầu dùng chung làm `customer_id` bên RevenueCat và `distinct_id` bên PostHog!).
  - `orders` (gắn `app_id`, `rail`, `currency`, `amount_minor`, `status`, `memo_code`).
  - `webhook_events` (bảng khóa chống xử lý trùng: `UNIQUE(provider, external_event_id)`).
  - `entitlement_ledger` (sổ cái bất biến chỉ ghi thêm — append-only: `grant`, `extend`, `revoke`, `consume_credit`).
  - `outbox_jobs` (hàng đợi tác vụ sau thanh toán: gọi RevenueCat v2, bắn PostHog server-side, gửi Telegram ping, gửi email hóa đơn).
- **Schema `app_<slug>` (Cô lập hoàn toàn dữ liệu nghiệp vụ từng sản phẩm):**
  - Ví dụ `app_tarot_vn.*`, `app_sleep_offline.*`.
  - Mỗi app chạy với DB role chỉ có quyền truy cập `app_<slug>` + các RPC/bảng giới hạn của `studio_core` (kèm Row-Level Security theo `app_id`).
  - **Lợi ích tách nóng (Breakout Path):** Nếu 1 sản phẩm bùng nổ 100.000 người dùng hoặc muốn bán/spin-out công ty riêng, chỉ cần `pg_dump --schema=app_<slug>` + lọc `app_id` ở `studio_core` là tách ra server riêng trong < 1 giờ!

### 2.3. Kiến trúc Thanh toán Hai Đường Ray + Sổ cái Bất biến

#### A. Đường ray Việt Nam: `SePay` vs. `payOS` (VietQR NAPAS 247)

| Chi tiết kỹ thuật | **payOS (`@payos/node`)** — *Khuyến nghị cho Web Checkout chuẩn* | **SePay** — *Khuyến nghị cho Test nhanh / Tài khoản cá nhân & HKD* |
|---|---|---|
| **Xác thực Webhook** | Dùng SDK chính thức `payos.webhooks.verify(req.body)`. Dưới nắp: tách object `data`, **sắp xếp key theo bảng chữ cái A→Z**, nối thành `k1=v1&k2=v2`, băm **HMAC-SHA256** với `checksumKey`. | Hỗ trợ **HMAC-SHA256** (`X-SePay-Signature: sha256=<hex>` + `X-SePay-Timestamp`, ký chuỗi `{timestamp}.{rawBody}` — bắt buộc đọc raw bytes trước khi parse JSON + kiểm tra lệch thời gian `±5 phút`) hoặc `Authorization: Apikey <key>`. Luôn so sánh bằng `crypto.timingSafeEqual`. |
| **Kiểm tra bắt buộc trước khi ghi nhận tiền** | Kiểm tra `webhookData.code === "00"` và `orderCode` khớp bảng `orders`. | **BẮT BUỘC kiểm tra `transferType === "in"`** (tuyệt đối không cộng tiền khi `transferType === "out"`!), kiểm tra `transferAmount` (số nguyên VND), bóc mã đơn từ `code` hoặc Regex trên `content`. |
| **Khóa Idempotency** | `("payos", data.reference)` hoặc `orderCode` + `transactionDateTime`. | `("sepay", String(payload.id))` kết hợp `referenceCode` (mã FT ngân hàng). |

#### Xử lý 4 ca biên thực tế hay gây mất tiền / khiếu nại với VietQR:
1. **Khách chuyển thiếu tiền (`transferAmount < order.amount_minor`):** KHÔNG mở khóa `pro`; đánh dấu `orders.status = 'PARTIAL_PAID'`, ghi số tiền thực nhận vào sổ cái, gửi cảnh báo Telegram cho admin kèm mã giao dịch để hỗ trợ/hoàn tiền.
2. **Khách chuyển dư hoặc gõ sai mã đơn (`memo_code` không khớp Regex):** Lưu vào bảng `unmatched_transfers` + bắn Telegram alert kèm `content`, `transferAmount`, `referenceCode` để bạn khớp lệnh thủ công bằng 1 nút trong `studio-cockpit`.
3. **Đơn hết hạn rồi khách mới quét QR cũ (Late Payment):** Nếu tiền thật đã vào (`transferType === 'in'` & đủ số tiền), hệ thống vẫn **tự động mở khóa quyền lợi** (trạng thái `PAID_LATE`) thay vì nuốt tiền của khách!
4. **Hỗ trợ Guest-to-Account không ma sát:** Ở VN khách rất ngại tạo tài khoản trước khi xem báo cáo. Sinh `guest_session_id` (cookie/localStorage) → tạo đơn VietQR gắn với `guest_session_id` → khách thanh toán xong thấy kết quả ngay lập tức + gợi ý *"Nhập email / Đăng nhập Google để lưu vĩnh viễn & mở trên App"* (gọi hàm merge `guest_session_id` → `app_user_id`).

#### B. Đường ray Global: Stripe (+ Stripe Tax / Managed Payments) hoặc Paddle
- **Cập nhật 2026:** Vì *Lemon Squeezy* đang thu hẹp nền tảng độc lập về hệ sinh thái Stripe, `@studio/billing` chỉ triển khai 2 adapter Global: **Stripe** (ưu tiên hàng đầu — kết hợp *Stripe Managed Payments* nếu muốn Stripe đứng ra làm Merchant of Record lo VAT/GST toàn cầu, tích hợp sẵn RevenueCat Web Billing) hoặc **Paddle** (MoR thay thế nếu pháp nhân VN chưa tiện mở Stripe).
- **Xác thực Webhook:** Bắt buộc dùng `stripe.webhooks.constructEvent(rawBody, sig, secret)` và khóa idempotency bằng `event.id` (`evt_...`).

#### C. Cầu nối Quyền lợi Thống nhất (Unified Entitlements) qua **RevenueCat REST API v2**

Đây là mảnh ghép giúp khách mua qua **VietQR (VN)** hay **Stripe (Web)** đều tự động mở khóa trên **iOS/Android App** mà không phải viết 2 hệ thống kiểm tra quyền:

1. **Khi khách mua qua Apple IAP / Google Play / Stripe Web Billing:** RevenueCat tự động xử lý và bắn webhook về `POST /api/webhooks/revenuecat` → Backend kiểm tra header Auth → gọi ngược `GET https://api.revenuecat.com/v2/projects/{project_id}/customers/{app_user_id}` làm nguồn sự thật tuyệt đối để đồng bộ về `studio_core.entitlement_ledger`.
2. **Khi khách mua qua VietQR (SePay / payOS) trên Web:**
   - Trong cùng 1 giao dịch DB ghi nhận tiền thành công, Outbox Worker gọi **RevenueCat REST API v2**:
     ```http
     POST https://api.revenuecat.com/v2/projects/{project_id}/customers/{app_user_id}/actions/grant_entitlement
     Authorization: Bearer sk_...
     Content-Type: application/json

     {
       "entitlement_id": "pro_access",
       "expires_at": 1830000000000
     }
     ```
   - **Lưu ý quy tắc API v2 của RevenueCat (rất quan trọng):**
     - `expires_at` là **Unix timestamp tính bằng mili-giây** (với gói Lifetime, đặt xa ví dụ `+100 năm` hoặc mốc chuẩn `2099-12-31`).
     - Gia hạn mới chỉ hợp lệ khi `expires_at` cách mốc hết hạn hiện tại **ít nhất 2 giờ**.
     - Khi cần **rút ngắn / hoàn tiền (Refund)**, không ghi đè trực tiếp được — phải gọi `POST .../actions/revoke_granted_entitlement` trước rồi mới cấp lại mốc mới nếu cần.
3. **Trong toàn bộ code App (Web + Mobile):** Mọi tính năng trả phí chỉ gọi đúng 1 interface:
   - `hasEntitlement(app_user_id, "pro_access")` (cho subscription/lifetime) hoặc `consumeCredits(app_user_id, "tarot_deep_reading", 1)` (cho gói trả theo lượt 29k–49k tại VN — xử lý bằng `UPDATE ... SET balance = balance - 1 WHERE balance >= 1 RETURNING balance` để chống race condition khi bấm đúp!).

#### D. Sơ đồ CSDL lõi cho Thanh toán & Outbox (SQL cốt lõi)

```sql
-- 1. Chống xử lý trùng webhook (idempotency tuyệt đối ở tầng DB)
CREATE TABLE studio_core.webhook_events (
  provider          TEXT NOT NULL,              -- 'sepay' | 'payos' | 'stripe' | 'revenuecat'
  external_event_id TEXT NOT NULL,              -- id/referenceCode/evt_.../rc_event_id
  received_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  payload_json      JSONB NOT NULL,
  PRIMARY KEY (provider, external_event_id)
);

-- 2. Đơn hàng đa đường ray
CREATE TABLE studio_core.orders (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  app_id            TEXT NOT NULL,
  app_user_id       TEXT NOT NULL,
  rail              TEXT NOT NULL,              -- 'sepay_vietqr' | 'payos_vietqr' | 'stripe' | 'iap'
  memo_code         TEXT UNIQUE,                -- ví dụ 'TR8K29M' (chỉ chữ hoa+số, tránh 0/O/1/I)
  sku               TEXT NOT NULL,              -- 'tarot_pdf_2026' | 'pro_lifetime' | 'credit_3'
  currency          TEXT NOT NULL,              -- 'VND' | 'USD'
  amount_minor      BIGINT NOT NULL,            -- VND: 79000; USD cents: 1999
  amount_usd_equiv  NUMERIC(10,4) NOT NULL,     -- Quy đổi USD tại thời điểm tạo để tính FinOps
  status            TEXT NOT NULL DEFAULT 'PENDING',
  paid_at           TIMESTAMPTZ,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Hàng đợi Outbox đảm bảo không bao giờ mất đồng bộ RevenueCat / PostHog
CREATE TABLE studio_core.outbox_jobs (
  id                BIGSERIAL PRIMARY KEY,
  job_type          TEXT NOT NULL,              -- 'RC_GRANT' | 'POSTHOG_REVENUE' | 'TG_NOTIFY'
  dedupe_key        TEXT UNIQUE NOT NULL,
  payload           JSONB NOT NULL,
  attempts          INT NOT NULL DEFAULT 0,
  next_run_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at      TIMESTAMPTZ
);
```

### 2.4. CI/CD Hard Gates cho Monorepo Factory
Trên mọi Pull Request (`GitHub Actions + Turborepo Remote Cache`):
1. `turbo run lint check-types` (chỉ build app/package bị chạm nhờ content hash).
2. **Billing Chaos & Idempotency Tests (bắt buộc 100% pass):** bắn cùng 1 webhook SePay/payOS/Stripe **3 lần liên tiếp** → xác nhận chỉ ghi nhận 1 đơn, cộng đúng 1 lần credit; bắn `transferType: "out"` → xác nhận bị từ chối; bắn chữ ký sai → `401`.
3. **Visual QA Gate (nối từ Trụ cột 2):** chạy `visual-qa` trên các route UI bị thay đổi.
4. **Lighthouse CI Gate:** `Performance >= 90`, `SEO >= 95`, `Accessibility >= 95` cho mọi trang Marketing/Tool công khai.

---

## 3. Trụ cột 6 — Thiết kế Chi tiết `PostHog AI FinOps Telemetry & Kill/Scale Engine`

### 3.1. Bộ Từ điển Sự kiện Chuẩn toàn Studio (`@studio/telemetry`)

Không để mỗi app tự đặt tên event lộn xộn. Mọi sản phẩm đều dùng chung **10 sự kiện chuẩn** gắn thuộc tính bắt buộc (`app_id`, `market`: `'vn'|'global'`, `session_id`, `utm_source`, `variant`):

| Giai đoạn phễu | Tên sự kiện (PostHog) | Nơi bắn | Ý nghĩa đo lường |
|---|---|---|---|
| **1. Acquisition** | `studio_visit` | Client | Lượt vào landing/tool kèm UTM & SEO landing path |
| **2. Activation** | `tool_started` | Client | Bắt đầu tương tác (chọn bài Tarot, nhập ngày sinh, bật âm thanh) |
| **3. AI Inference** | `$ai_generation` | **Server** (`@posthog/ai`) | Model, input/output/cached tokens, **USD cost**, TTFT, latency, `trace_id`, `feature_key` |
| **4. Completion** | `tool_completed` | Server | Sinh kết quả hoàn chỉnh (tính ra **TFVC** = `tool_completed - tool_started`) |
| **5. True AI Quality** | `ai_output_accepted` / `ai_output_overridden` | Client/Server | Người dùng lưu/tải/dùng kết quả vs. bấm tạo lại/sửa >40%/thoát ngay → tính **Override Rate** |
| **6. Viral Loop** | `share_card_exported` | Client | Tải hoặc chia sẻ thẻ kết quả 9:16 / 4:5 (đo **Share Rate**) |
| **7. Intent** | `paywall_viewed` / `checkout_started` | Client | Mở modal mua hàng / tạo mã VietQR hoặc Stripe Checkout |
| **8. Revenue (Ground Truth)** | `purchase_completed` / `refund_issued` | **Server (Outbox)** | **CHỈ bắn từ Server sau webhook xác thực!** Kèm `amount_usd_equiv`, `fee_usd`, `rail`, `sku` → 0% mất sự kiện do ad-blocker! |

> **Tại sao `purchase_completed` & `$ai_generation` BẮT BUỘC bắn từ Server?**
> Trình duyệt chặn quảng cáo (AdBlock/Brave/iOS Safari ITP) làm mất 20–40% sự kiện client-side. Bắn từ Server (Outbox + `@posthog/ai`) đảm bảo **số liệu doanh thu và chi phí token chính xác 100% từng xu**.

### 3.2. Các Công thức AI FinOps & Unit Economics (Chạy tự động qua HogQL / Cron)

Mỗi ngày lúc 07:30 sáng (giờ VN), job `studio-finops-evaluator` truy vấn PostHog API + `studio_core` Postgres để tính **Bảng sức khỏe 6 chỉ số** cho từng `app_id`:

1. **TFVC (Time-to-First-Valuable-Completion):**
   `median(ts(ai_output_accepted) - ts(tool_started))`
   - *Chuẩn tốt:* `< 90 giây` cho web tool/consumer, `< 3 phút` cho workflow utility.
2. **Override / Rejection Rate (Độ tin cậy AI thật):**
   `count(ai_output_overridden) / count(tool_completed)`
   - *Ngưỡng cảnh báo:* `> 25%` (vàng) · **Ngưỡng Kill/Re-architect: `> 35%`** kéo dài 7 ngày.
3. **CPAO (Cost Per Accepted Output):**
   `SUM($ai_cost_usd) / count(ai_output_accepted)`
   - *Kiểm soát:* Tách rõ `cached_read_tokens` vs `uncached_input_tokens` để biết prompt caching đang tiết kiệm được bao nhiêu %.
4. **Live Gross Margin (Biên lợi nhuận gộp thực tế):**
   `(Net Revenue USD - Payment Fees USD - Total AI Inference USD - Fixed Infra Pro-rata) / Net Revenue USD`
   - *Sàn bắt buộc:* **`>= 65%`**. Nếu tụt dưới `60%` → tự động cảnh báo cần chuyển model nhẹ hơn (ví dụ tối ưu prompt bằng GEPA từ Trụ cột 7 để hạ từ Opus/Pro xuống Sonnet/Flash).
5. **14-Day Validation Gate Score (cho sản phẩm đang thử nghiệm):**
   Tự động đối chiếu mẫu hiện tại (`unique_visitors >= 500`) với ngưỡng Go/Kill của Trụ cột 1 (`CTR`, `Intent`, `Paid Orders`).
6. **Anomaly Circuit Breaker (Ngắt mạch chống cháy ví API):**
   Kiểm tra theo cửa sổ 15 phút: nếu 1 `app_user_id` hoặc 1 IP tiêu quá ngưỡng token bất thường (ví dụ `> $0.50/giờ` trên gói miễn phí) → tự động hạ rate-limit + báo Telegram ngay lập tức!

### 3.3. Cơ chế Quản trị Danh mục (Signal-Based Kill / Scale Engine) & Thông báo Telegram

Tận dụng trực tiếp hạ tầng Telegram Bot bạn đã cấu hình thành công trong `research-agent-platform`, `studio-finops-evaluator` phân loại mọi sản phẩm vào đúng 1 trong 4 trạng thái (không có vùng xám cảm tính):

| Trạng thái | Điều kiện kích hoạt tự động | Hành động hệ thống đề xuất |
|---|---|---|
| 🚀 **SCALE** | Vượt Gate 14 ngày **VÀ** có ≥ 10 đơn trả tiền thật **VÀ** `Gross Margin >= 65%` **VÀ** `Override Rate < 20%` | Mở khóa pha tiếp theo: đẩy Programmatic SEO quy mô lớn, build Mobile Expo App đồng bộ RevenueCat, triển khai UGC Creator. |
| 🔧 **RE-ARCHITECT** | Dùng nhiều (`Completion >= 30%`) **NHƯNG** `Gross Margin < 60%` **HOẶC** `Override Rate > 25%` | **Cấm đẩy thêm traffic/ads.** Đẩy toàn bộ trace thất bại sang **Trụ cột 7 (Eval & GEPA)** để tối ưu prompt/model routing hoặc sửa UX. |
| 🧪 **VALIDATING** | Đang trong cửa sổ ngày 1–14 hoặc chưa đủ 500 lượt truy cập ICP | Tiếp tục kéo mẫu thử sạch; chưa code thêm tính năng mới. |
| 🛑 **KILL / ARCHIVE** | Quá 14 ngày (đủ mẫu) mà **0 đơn trả tiền / không đạt ngưỡng Intent**, HOẶC quá 30 ngày không khắc phục được `Override > 35%` / biên lợi nhuận âm | Đóng băng phát triển, xuất `postmortem.json` đẩy ngược vào `research-agent-platform` (giúp hệ thống hiệu chuẩn trọng số tránh chọn lại ngách tương tự!), giữ lại UI/module tốt cho sản phẩm sau. |

#### Mẫu bản tin Telegram tự động mỗi tuần (hoặc cảnh báo tức thì)
- **Tức thì (Real-time):** `💰 [+79,000₫ | VietQR payOS] app-tarot-vn | SKU: pdf_nam_ca_nhan_2026 | RevenueCat: synced | Margin: 94.2%`
- **Cảnh báo khẩn (Anomaly):** `🚨 [FINOPS BREACH] app-utility-x | AI cost spike $12.40 in 1h (user_id=...) | Rate limit auto-tightened.`
- **Bản tin Chủ nhật 08:00:** Bảng xếp hạng toàn bộ sản phẩm trong Studio (Visits · TFVC · Override% · Revenue · AI Cost · Margin% · Trạng thái `SCALE / RE-ARCHITECT / KILL`).

---

## 4. Phân tích Trade-offs & 4 Cái bẫy Kỹ thuật cần tránh

1. **Bẫy "Over-engineering Monorepo trước khi có App số 1":**
   - *Sai lầm:* Dành 3 tuần thiết lập Expo + Next.js + Microservices + Kubernetes trước khi bán được đơn VietQR đầu tiên.
   - *Cách làm đúng:* **Web-first Monorepo tối giản** trước (`apps/web-app-1` + `packages/db` + `packages/billing` [SePay/payOS + Stripe] + `packages/telemetry` [PostHog]). Chỉ thêm `apps/mobile-expo` và bật RevenueCat đồng bộ Mobile khi Web App vượt ngưỡng **SCALE** (có doanh thu thật)!
2. **Bẫy "Tin vào Client-side Payment Confirmation":**
   - Tuyệt đối không mở khóa tính năng khi frontend nhận callback thành công từ trình duyệt (rất dễ bị giả mạo). Frontend chỉ poll hoặc nghe SSE/WebSocket chờ trạng thái `orders.status === 'PAID'` do **Webhook đã xác thực chữ ký** cập nhật.
3. **Bẫy "Quên mã hóa tiền tệ & chênh lệch tỷ giá trong FinOps":**
   - Doanh thu VN bằng VND nhưng chi phí LLM/Cloud bằng USD. Mọi bản ghi `orders` phải đóng băng `amount_usd_equiv` ngay lúc tạo đơn để báo cáo Gross Margin không bị méo khi gom VN + Global chung 1 bảng.
4. **Bẫy "Vô tình tạo vòng lặp đốt token ở tính năng AI miễn phí":**
   - Mọi tính năng miễn phí có gọi LLM (kéo SEO/Viral) bắt buộc phải có **3 lớp bảo vệ**: (1) **Prompt Caching / Response Caching** theo đầu vào phổ biến (ví dụ 78 lá Tarot cơ bản hay 12 con số chủ đạo Thần số học là **nội dung tĩnh/bán tĩnh — $0 LLM**, chỉ gọi LLM ở gói cá nhân hóa trả tiền!), (2) Rate-limit theo IP + fingerprint, (3) Circuit breaker theo ngân sách giờ.

---

## 5. Khép kín Bức tranh Tổng thể 7 Trụ cột (Bạn đã đủ toàn bộ bản thiết kế!)

Hiện tại bạn đã có đầy đủ bản nghiên cứu & kiến trúc kỹ thuật cho toàn bộ Studio:
- **Bản đồ tổng thể 7 Trụ cột:** `reports/autonomous-product-studio-7-pillars-research-2026-12-19.md`
- **Bản thiết kế Kỹ thuật Trụ cột 2 + Trụ cột 7 (Design/Visual QA + Eval/GEPA):** `reports/pillar2-pillar7-technical-architecture-2026-12-19.md`
- **Bản thiết kế Kỹ thuật Trụ cột 3 + Trụ cột 6 (Monorepo Factory + Dual-Rail Billing + PostHog FinOps):** `reports/pillar3-pillar6-technical-architecture-2026-12-19.md`
- **Đã vận hành sẵn trên máy:** Trụ cột 1 (`research-agent-platform` + Telegram bot) & Trụ cột 4 (`seo-growth-engine`).
