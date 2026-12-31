# Kiến trúc Kỹ thuật Chuyên sâu: Trụ cột 2 (`Design & Visual QA Harness`) + Trụ cột 7 (`Eval & GEPA Self-Optimization Loop`) — Tương thích Kép Claude Code & Antigravity CLI

- **Ngày thực hiện:** 2026-12-19
- **Phạm vi:** Thiết kế kiến trúc kỹ thuật chi tiết, hợp đồng giao tiếp (wire contracts), lược đồ dữ liệu (JSON schemas), và quy trình vận hành cho hai trụ cột cốt lõi đảm bảo chất lượng sản phẩm & tự tiến hóa hệ thống.
- **Tương thích mục tiêu:** Chạy mượt đồng thời trên **Claude Code** (`.claude/settings.json`, `CLAUDE.md`, `claude -p`) và **Antigravity CLI (`agy`)** (`.agents/hooks.json`, `AGENTS.md`, `.agents/skills/`, headless mode) thông qua **1 Core Engine duy nhất + 2 Thin Adapter Hooks**.
- **Trạng thái:** Nghiên cứu & thiết kế kiến trúc — chưa sinh mã triển khai.

---

## 1. Kiến trúc Tổng thể: 1 Core Engine — 2 Thin Adapters

Nguyên tắc sống còn để không phải duy trì 2 bộ code khác nhau cho Claude Code và Antigravity CLI là **tách biệt hoàn toàn nghiệp vụ QA/Eval khỏi giao thức Hook của từng agent**:

```mermaid
flowchart TD
    subgraph DesignPlane ["1. Design Control Plane (Static & Versioned)"]
        D1["DESIGN.md + design.tokens.json<br/>(OKLCH, Font VN/EN, Anti-Slop, Motion Tier)"]
        D2["Assets & Motion Layer<br/>(Framer/GSAP | dotLottie | Rive .riv | WebP)"]
        S1[".agents/skills/ui-craft/SKILL.md<br/>(Symlinked to .claude/skills/)"]
    end

    subgraph CodingLoop ["2. Inner Loop: Real-Time Coding & Visual QA"]
        A1["Coding Agent<br/>(Claude Code OR Antigravity CLI)"]
        H1["Thin Stop-Hook Adapter<br/>(claude-stop-vqa.mjs | agy-stop-vqa.mjs)"]
        VQA["Shared Visual QA Core CLI<br/>(visual-qa run --changed)"]
        T1["Tier 1: Deterministic<br/>Playwright 3 Viewports + DOM + Fonts + axe-core"]
        T2["Tier 2: Independent VLM Judge<br/>(Stateless Multimodal Call + Strict JSON Schema)"]
    end

    subgraph EvalGEPA ["3. Outer Loop: Offline Evals & GEPA Evolution"]
        TR["Trace Store<br/>(.qa-artifacts + transcript.jsonl + ASI)"]
        EV["Headless Eval Runner<br/>(Isolated Git Worktree: claude -p / agy -p)<br/>Capability + Regression + pass^k"]
        CAL["Human Calibration<br/>(15-20 Blind Samples -> Cohen Kappa >= 0.85)"]
        GEPA["gepa.optimize_anything<br/>(Reflective Mutation + Pareto Frontier)"]
        PR["Human Approval PR<br/>(Before/After Screenshots + Cost + Regression 100%)"]
    end

    D1 --> A1
    D2 --> A1
    S1 --> A1
    A1 -->|"Turn finishes on UI diff"| H1
    H1 --> VQA
    VQA --> T1
    T1 -->|"Pass deterministic"| T2
    T1 -->|"Fail deterministic (Fast fail)"| H1
    T2 -->|"Score < 85 or Critical Flaw (retries < 3)"| H1
    H1 -->|"Feedback + Cropped Screenshot Path"| A1
    T2 -->|"PASS + Full Trace"| TR
    TR --> EV
    EV --> CAL
    CAL -->|"Calibrated Judge"| GEPA
    EV -->|"Failure Traces (ASI)"| GEPA
    GEPA -->|"Mutated SKILL.md / Prompt"| PR
    PR -->|"Approved Merge"| S1
```

### Cấu trúc thư mục chuẩn dùng chung cho mọi repo trong Studio

```text
studio-design-eval-harness/           # Có thể cài dạng package/submodule vào mọi dự án app
├── AGENTS.md                         # Quy tắc chung cho Antigravity CLI
├── CLAUDE.md                         # Nhúng ngắn trỏ sang AGENTS.md + DESIGN.md
├── DESIGN.md                         # Design Control Plane của từng sản phẩm
├── design.tokens.json                # Source of truth (OKLCH, spacing, fonts, radii, motion)
├── .agents/
│   ├── hooks.json                    # Antigravity CLI hooks (camelCase protojson stdout)
│   └── skills/
│       ├── ui-craft/SKILL.md         # <-- TARGET cho GEPA tối ưu
│       └── visual-qa-loop/SKILL.md
├── .claude/
│   ├── settings.json                 # Claude Code hooks (exit 2 + stderr)
│   └── skills/ -> ../.agents/skills  # Symlink dùng chung 1 nguồn skill duy nhất
├── packages/
│   ├── visual-qa/                    # Shared Node/TS CLI (Playwright + axe-core + VLM Judge)
│   │   ├── src/
│   │   │   ├── cli.ts                # Entrypoint: visual-qa run --urls ... --json
│   │   │   ├── dom-auditor.ts        # Overflow, WebFont VN check, broken img, touch target
│   │   │   ├── a11y-auditor.ts       # @axe-core/playwright WCAG 2.2 AA
│   │   │   ├── static-slop-lint.ts   # Chặn hex hardcoded, tím-xanh mặc định, token drift
│   │   │   ├── vlm-judge.ts          # Stateless multimodal call + AJV schema validator
│   │   │   └── crop-defects.ts       # Crop đúng vùng lỗi để không làm phình context agent
│   │   └── schemas/
│   │       └── vlm-rubric.schema.json
│   └── eval-gepa/                    # Shared Python Engine (Evals + DSPy/GEPA)
│       ├── runner.py                 # Chạy headless claude -p / agy -p trong git worktree
│       ├── metrics.py                # Tính pass@k, pass^k, chi phí, latency, VLM score
│       ├── calibration.py            # Đo độ đồng thuận Human vs VLM Judge (Cohen's Kappa)
│       ├── gepa_optimize.py          # gepa.optimize_anything + Pareto frontier + PR generator
│       └── suites/
│           ├── capability/           # Bài test khó để leo dốc năng lực mới
│           └── regression/           # Bài test chặn hồi quy (mục tiêu >= 98% pass^3)
└── scripts/harness/
    ├── claude-stop-vqa.mjs           # Adapter mỏng cho Claude Code (~35 dòng)
    └── agy-stop-vqa.mjs              # Adapter mỏng cho Antigravity CLI (~40 dòng)
```

---

## 2. Trụ cột 2 — Thiết kế Chi tiết `Design & Visual QA Harness`

### 2.1. `DESIGN.md` & `design.tokens.json` (Control Plane chống "AI Slop")

Thay vì viết văn xuôi chung chung (*"giao diện hiện đại, tối giản"*), `DESIGN.md` phải **ràng buộc được bằng máy (machine-checkable)**:

1. **Khóa bảng màu `OKLCH` trong `design.tokens.json`:**
   - Định nghĩa chính xác 5–7 biến ngữ nghĩa (`--bg-canvas`, `--bg-surface`, `--text-primary`, `--text-muted`, `--accent-primary`, `--border-subtle`, `--danger`).
   - **Static Slop Linter (`static-slop-lint.ts`)** quét file CSS/TSX mới sửa trước cả khi mở trình duyệt:
     - Cấm hardcoded `#hex` / `rgb()` ngoài `design.tokens.json`.
     - Cấm các lớp Tailwind mặc định kiểu slop (ví dụ `from-purple-500 to-blue-500`, `bg-indigo-600` nếu không nằm trong token sản phẩm).
     - Cấm lạm dụng quá 2 mức `shadow-*` hoặc lồng card trong card vô nghĩa.
2. **Khóa Typography tiếng Việt & EN:**
   - Ghi rõ font hiển thị (Display) + font nội dung (Body) có bộ dấu tiếng Việt đầy đủ (*Be Vietnam Pro*, *Plus Jakarta Sans*, *Lora*, *Newsreader*, *Playfair Display* — tránh các font Latin đẹp nhưng vỡ dấu tiếng Việt sang font hệ thống).
   - Quy định `line-height` tối thiểu cho tiếng Việt (`>= 1.55` cho body, `>= 1.25` cho heading) để dấu thanh (`ắ, ệ, ữ, ộ`) không chạm dòng trên.
3. **Khai báo Motion Tier rõ ràng (cấm agent tự bịa animation sai tầng):**
   - `tier_1_editorial`: Framer Motion / GSAP với spring presets khóa cứng (`stiffness: 260, damping: 24`) + Canvas/WebGL shaders.
   - `tier_2_micro`: Đường dẫn file `.lottie` / `.json` có sẵn.
   - `tier_3_character`: Đường dẫn file `.riv` (Rive State Machine) + bảng tên input (`isBreathing`, `moodLevel`) để coding agent **chỉ bind state, không vẽ tay SVG**.
4. **Reference Anchors:** Thư mục `docs/design-refs/` chứa 2–3 ảnh mẫu chụp màn hình chuẩn (Mobile + Desktop) để VLM Judge dùng làm mốc so sánh phong cách (style anchor).

---

### 2.2. Tầng 1 Visual QA — Deterministic Playwright Auditor (Chạy trước, Fail nhanh trong 5–10 giây)

Không bao giờ gọi VLM đắt tiền nếu trang còn lỗi kỹ thuật cơ bản. `visual-qa` chạy Playwright headless với các biện pháp **chống flaky snapshot**:
- **Tắt animation ngẫu nhiên khi chụp ảnh tĩnh:** Inject CSS giảm chuyển động (`prefers-reduced-motion: reduce`), đợi `document.fonts.ready` và `networkidle`, đóng băng đồng hồ (`page.clock`) nếu có timer.
- **Ma trận chụp chuẩn (tối thiểu 4–6 ảnh/route):**
  - `mobile-375` (`375 × 844`, `deviceScaleFactor: 2`, `isMobile: true`) — Light & Dark.
  - `tablet-768` (`768 × 1024`).
  - `desktop-1440` (`1440 × 900`).
- **6 kiểm tra tất định (Code-Based Graders — 0% ảo giác):**
  1. **Horizontal Overflow:** `document.documentElement.scrollWidth <= document.documentElement.clientWidth` + kiểm tra từng container bị tràn ngang bất thường.
  2. **Vietnamese WebFont Verification:** Kiểm tra `document.fonts` xác nhận font khai báo trong `design.tokens.json` có `status === 'loaded'`, đồng thời kiểm tra computed `fontFamily` của các phần tử chứa ký tự có dấu tiếng Việt (`/[àáạảãâầấậẩẫăằắặẳẵđèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹ]/i`) để phát hiện fallback font âm thầm.
  3. **Broken Media & Empty SVG:** Mọi `<img>` hiển thị phải có `complete === true && naturalWidth > 0`; mọi `<svg>` chính có bounding box `> 0`.
  4. **Mobile Touch Target Audit:** Trên viewport `375px`, mọi nút/link tương tác chính (`button, a, [role="button"]`) phải có vùng chạm tối thiểu `44×44px` (hoặc `>= 40px` có khoảng đệm xung quanh).
  5. **Element Overlap / Clipping Check:** Kiểm tra các nút CTA chính không bị thanh sticky/header/footer che khuất bằng `document.elementsFromPoint(cx, cy)`.
  6. **Accessibility (`@axe-core/playwright`):** Chạy `withTags(['wcag2a', 'wcag2aa', 'wcag22aa'])` — bắt buộc `0 critical` và `0 serious` violations (đặc biệt là `color-contrast`).

---

### 2.3. Tầng 2 Visual QA — Independent VLM Judge & Anti-Context-Bloat

Chỉ chạy khi Tầng 1 vượt qua 100% lỗi nghiêm trọng.

#### Nguyên tắc chống thiên vị (Anti-Bias Isolation)
- **KHÔNG** dùng chính hội thoại của Coding Agent để tự chấm ảnh mình vừa code (vì agent luôn có xu hướng biện hộ cho code của mình).
- Gọi một **VLM Judge stateless độc lập** (khác model hoặc tách session hoàn toàn, ví dụ Coder là Claude → Judge là Gemini Vision hoặc Claude Vision ở phiên độc lập sạch context) với đầu vào gồm:
  1. `DESIGN.md` (chỉ phần tiêu chí thẩm mỹ).
  2. Ảnh chụp tham chiếu (`docs/design-refs/` — nếu có).
  3. Ảnh chụp render thật (Mobile `375px` + Desktop `1440px`).
  4. Tóm tắt JSON của Tầng 1 (để Judge không tốn công đoán lại những gì code đã đo được).

#### Rubric 6 trục & Lược đồ JSON bắt buộc (`vlm-rubric.schema.json`)

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "StudioVisualQARubric",
  "type": "object",
  "required": ["verdict", "total_score", "axes", "defects", "summary_for_coder"],
  "additionalProperties": false,
  "properties": {
    "verdict": { "type": "string", "enum": ["PASS", "FAIL"] },
    "total_score": { "type": "number", "minimum": 0, "maximum": 100 },
    "axes": {
      "type": "object",
      "required": [
        "visual_hierarchy",
        "typography_and_vi_diacritics",
        "spacing_and_whitespace",
        "color_and_anti_slop",
        "reference_fidelity",
        "mobile_ergonomics"
      ],
      "properties": {
        "visual_hierarchy": { "type": "number", "minimum": 0, "maximum": 100 },
        "typography_and_vi_diacritics": { "type": "number", "minimum": 0, "maximum": 100 },
        "spacing_and_whitespace": { "type": "number", "minimum": 0, "maximum": 100 },
        "color_and_anti_slop": { "type": "number", "minimum": 0, "maximum": 100 },
        "reference_fidelity": { "type": "number", "minimum": 0, "maximum": 100 },
        "mobile_ergonomics": { "type": "number", "minimum": 0, "maximum": 100 }
      }
    },
    "defects": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["severity", "viewport", "category", "selector_hint", "fix_instruction"],
        "properties": {
          "severity": { "type": "string", "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW"] },
          "viewport": { "type": "string", "enum": ["mobile-375", "tablet-768", "desktop-1440"] },
          "category": {
            "type": "string",
            "enum": [
              "AI_SLOP_AESTHETIC",
              "TYPOGRAPHY_VI_BROKEN",
              "SPACING_CRAMPED",
              "HIERARCHY_FLAT",
              "CONTRAST_WEAK",
              "ALIGNMENT_DRIFT",
              "OVERFLOW_CLIP",
              "ASSET_LOW_QUALITY"
            ]
          },
          "selector_hint": { "type": "string" },
          "fix_instruction": { "type": "string", "maxLength": 240 }
        }
      }
    },
    "summary_for_coder": { "type": "string", "maxLength": 500 }
  }
}
```

- **Quy tắc chốt `PASS` (ép bằng code sau khi parse JSON qua AJV, không để VLM tự nới lỏng):**
  - `total_score >= 85`
  - **Không có** trục nào `< 75`
  - **0 lỗi** `CRITICAL` và **0 lỗi** `HIGH`
- **Cơ chế chống phình Context Window:**
  - Nếu `FAIL`, `visual-qa` lưu toàn bộ ảnh lịch sử vào `.qa-artifacts/<run-id>/iter-<n>/` (cho Trụ cột 7 phân tích offline), đồng thời **ghi đè** tối đa 1–2 ảnh crop vùng lỗi vào `.qa-artifacts/latest/` và chỉ trả về **danh sách tối đa 5 lỗi ưu tiên nhất** (`CRITICAL`/`HIGH`) cho Coding Agent sửa.

---

### 2.4. Hợp đồng Dual-Agent Stop-Hook (Chính xác từng giao thức cho Claude Code vs. Antigravity CLI)

Đây là điểm kỹ thuật **rất dễ làm sai** nếu không nắm rõ khác biệt giữa hai CLI:

| Tiêu chí | Claude Code (`.claude/settings.json`) | Antigravity CLI (`.agents/hooks.json`) |
|---|---|---|
| **Sự kiện Hook** | `Stop` (matcher `""`) | `Stop` (flat array trong named hook) |
| **Cách CHẶN dừng (ép Agent tự sửa tiếp)** | **`exit 2`** + ghi nội dung lỗi vào **`stderr`** | **`exit 0`** + in JSON nghiêm ngặt (camelCase protojson) ra **`stdout`**: `{"decision": "continue", "reason": "..."}` |
| **Lưu ý nếu thoát mã lỗi khác 0** | `exit 2` = chặn; mã lỗi khác = báo lỗi hook | Mọi exit code ≠ 0 hoặc JSON sai key đều **FAIL OPEN** (bỏ qua hook, không chặn!) |
| **Điều kiện thoát vòng lặp vô hạn** | Kiểm tra `stop_hook_active` + đọc file đếm retry theo `session_id` (`retries < 3`) | Kiểm tra **`terminationReason === "NO_TOOL_CALL"`** (không chặn khi `USER_CANCELED`, `ERROR`, `MAX_INVOCATIONS`, `MAX_TOKEN_BUDGET_EXCEEDED`) + đọc đếm retry theo `conversationId` (`retries < 3`) |
| **Điều kiện kích hoạt thông minh (tránh chạy vô ích)** | Chỉ chạy `visual-qa` nếu `git diff --name-only` có chạm file UI (`*.tsx, *.jsx, *.css, *.scss, *.html, *.svelte, *.vue`) kể từ lần PASS gần nhất (so sánh hash diff) | Giống hệt — dùng chung logic trong `visual-qa check-dirty` |

#### Ví dụ cấu hình thực tế của 2 Adapter mỏng

**1. Antigravity CLI (`.agents/hooks.json`):**
```json
{
  "studio-visual-qa": {
    "Stop": [
      {
        "type": "command",
        "command": "node ./scripts/harness/agy-stop-vqa.mjs",
        "timeout": 90
      }
    ]
  }
}
```
Logic trong `agy-stop-vqa.mjs`:
1. Đọc JSON từ `stdin` (`conversationId`, `terminationReason`, `cwd`, `artifactDirectoryPath`).
2. Nếu `terminationReason !== "NO_TOOL_CALL"` → in `{}` và `exit 0`.
3. Kiểm tra `visual-qa check-dirty` — nếu không có thay đổi UI mới → in `{}` và `exit 0`.
4. Kiểm tra `scratch/.vqa_state.json` theo `conversationId`: nếu `retries >= 3` → ghi cảnh báo vào file report, in `{}` và `exit 0` (trả quyền quyết định về cho con người thay vì đốt token mãi).
5. Chạy `visual-qa run --json`. Nếu `PASS` → reset bộ đếm, in `{}` và `exit 0`.
6. Nếu `FAIL` → tăng `retries`, in `{"decision": "continue", "reason": "[Visual QA FAIL 68/100 — iter 1/3] ...danh sách lỗi & đường dẫn ảnh crop..."}` ra `stdout` và **`exit 0`**.

**2. Claude Code (`.claude/settings.json`):**
- Gọi `claude-stop-vqa.mjs` dùng chung đúng bước 3–5 ở trên.
- Khi `FAIL` và `retries < 3`: ghi cùng chuỗi thông báo lỗi ra `stderr` và **`process.exit(2)`**.

---

## 3. Trụ cột 7 — Thiết kế Chi tiết `Eval Engine & GEPA Self-Optimization Loop`

Trụ cột 2 giúp **mỗi màn hình đẹp hơn trong lúc code (Inner Loop)**. Trụ cột 7 giúp **toàn bộ Studio ngày càng thông minh hơn, ít lỗi hơn và rẻ token hơn theo thời gian (Outer Loop)** — mà không bao giờ làm hỏng những gì đã chạy tốt.

### 3.1. Kiến trúc Golden Dataset (Capability vs. Regression Evals)

Mỗi bài test là 1 thư mục độc lập trong `packages/eval-gepa/suites/{capability|regression}/<task-id>/`:

```yaml
# suites/regression/vn-tarot-mobile-card/task.yaml
id: vn-tarot-mobile-card
tier: regression            # regression (target >= 98% pass^3) | capability (target climb)
category: consumer-ui-vn
prompt: |
  Xây trang rút 1 lá Tarot chữa lành theo đúng DESIGN.md và design.tokens.json.
  Hỗ trợ tiếng Việt đầy đủ, hiệu ứng lật thẻ 3D mượt bằng Framer Motion,
  có nút tạo Shareable Card 9:16 và nút mở khóa giải sâu qua VietQR.
fixture_repo: ./fixture     # Minimal Next.js/Vite starter đã cài design.tokens.json
routes_to_audit:
  - /
  - /result?card=the-star
reference_images:
  - ./refs/mobile-anchor.png
deterministic_checks:
  require_zero_overflow: true
  require_vi_fonts_loaded: true
  max_axe_critical: 0
  max_axe_serious: 0
  require_static_slop_zero: true
vlm_thresholds:
  min_total_score: 85
  min_axis_score: 75
budget_limits:
  max_usd_per_trial: 1.50
  max_duration_sec: 300
```

#### Quy tắc Vòng đời Eval (Chống bão hòa & tích lũy kinh nghiệm)
1. **Production Bug → Regression Case (bắt buộc):** Mỗi khi bạn hoặc người dùng thật phát hiện lỗi (ví dụ: *dấu chữ "ệ" bị cắt ở nút mobile*, *agent lỡ dùng màu tím Tailwind*, *webhook SePay bị trừ trùng*), chạy lệnh tạo nhanh 1 folder test case mới kèm đúng prompt/ngữ cảnh gây lỗi vào `suites/regression/`.
2. **Promotion Rule:** Một bài trong `suites/capability/` khi đạt **`pass^3 = 100%`** trên 2 lần chạy liên tiếp sẽ được **thăng hạng sang `suites/regression/`**, và bạn viết bài mới khó hơn vào `capability/`.

---

### 3.2. Headless Dual-Runner (`claude -p` & `agy -p`) + Đo `pass@k` và `pass^k`

Để đánh giá công bằng và an toàn (không làm bẩn repo làm việc):
1. **Cách ly tuyệt đối bằng Git Worktree / Docker Sandbox:** Mỗi trial (`k = 1..3`) tạo 1 worktree sạch từ `fixture_repo`, tiêm đúng phiên bản `SKILL.md` / `AGENTS.md` / `DESIGN.md` ứng viên đang cần test.
2. **Adapter chạy Headless cho cả 2 CLI:**
   - **Claude Code Runner:**
     ```bash
     claude -p "<task.prompt>" \
       --output-format json \
       --permission-mode dontAsk \
       --max-budget-usd 1.50
     ```
     → Parse JSON lấy `is_error`, `total_cost_usd`, `duration_ms`, `num_turns`, đường dẫn transcript.
   - **Antigravity CLI Runner:**
     ```bash
     agy -p "<task.prompt>"
     ```
     → Đọc exit code + `transcript.jsonl` + thống kê token/bước từ thư mục log của phiên chạy.
3. **Chấm điểm ngoài vòng chạy (External Ground-Truth Grading):**
   - Sau khi agent kết thúc, Eval Runner khởi động dev server sạch, chạy `visual-qa run --json` + `pytest`/`vitest` + kiểm tra diff để tính:
     - **`pass@3`** (đậu ≥ 1/3 lần — đo trần năng lực).
     - **`pass^3`** (đậu cả **3/3 lần** — đo độ tin cậy sản xuất, **bắt buộc cho Regression Suite**).
     - **Score đa mục tiêu (Vector cho Pareto):** `(quality_score, reliability_pass_pow_k, cost_efficiency)`.
4. **Đóng gói ASI (Actionable Side Information):** Gom toàn bộ `transcript.jsonl` (tối giản các tool call lỗi), `static-slop-lint` violations, `axe-core` JSON, `vlm-rubric` defects và đường dẫn ảnh lỗi thành 1 bản ghi **ASI** duy nhất cho GEPA đọc.

---

### 3.3. Human Calibration Loop (Chống lỗi "VLM Judge tự khen mình")

Một sai lầm rất phổ biến khi dùng VLM-as-a-Judge là tin mù quáng vào điểm 90/100 của máy trong khi mắt người nhìn vẫn thấy "quê" hoặc "giống AI".

**Giao thức hiệu chuẩn 20 phút mỗi 2 tuần (hoặc trước mỗi đợt GEPA lớn):**
1. Lấy ngẫu nhiên **15–20 ảnh chụp sản phẩm** từ `.qa-artifacts/` (gồm cả ca đạt điểm cao, mấp mé 80–85, và ca trượt).
2. `calibration.py` mở giao diện CLI/HTML đơn giản hiển thị ảnh **ẩn điểm VLM** (blind rating) — bạn chỉ bấm `PASS / FAIL` và chọn nhanh 1–2 nhãn lý do (*vỡ chữ VN, bố cục chật, nhìn giống AI slop, nút CTA chìm*).
3. Script tính **Agreement Rate** & **Cohen's Kappa ($\kappa$)** giữa bạn và VLM Judge:
   - Nếu **Agreement ≥ 85% ($\kappa \ge 0.70$)** → VLM Judge đủ tin cậy để làm hàm chấm điểm cho GEPA tối ưu Coder Skill.
   - Nếu **Agreement < 85%** → **KHÔNG chạy GEPA cho Coder Skill vội!** Chạy GEPA để tối ưu **chính file `vlm-judge-prompt.md`** trên 15–20 nhãn chấm tay của bạn trước, cho đến khi Judge suy nghĩ trùng khớp với gu thẩm mỹ của bạn!

---

### 3.4. Vòng lặp Tiến hóa `gepa.optimize_anything` (An toàn, Chống gian lận, Tối ưu Pareto)

#### Nguyên tắc tách bất biến (Anti-Reward-Hacking Boundary)
Tuyệt đối **KHÔNG** cho phép GEPA sửa mọi file trong repo. Phân định ranh giới cứng:
- ✅ **Mutable Artifacts (GEPA ĐƯỢC phép tiến hóa):**
  - `.agents/skills/ui-craft/SKILL.md` (hướng dẫn thiết kế & chống slop cho coder agent).
  - `packages/visual-qa/prompts/vlm-judge.md` (chỉ khi tối ưu theo nhãn Human Calibration).
  - Prompt của các agent nội dung/nghiên cứu trong `research-agent-platform` và `seo-growth-engine`.
- 🔒 **Immutable Hard Guards (GEPA BỊ CẤM chạm vào):**
  - Mọi bài test tất định (`dom-auditor.ts`, `a11y-auditor.ts`, `static-slop-lint.ts`).
  - Ngưỡng chấm đậu (`total_score >= 85`, `0 critical`).
  - Quy tắc an toàn (`PreToolUse` security guards, approval gates).

#### Cấu trúc Runner `gepa_optimize.py` (Python chuẩn `gepa-ai/gepa`)

```python
import gepa.optimize_anything as oa
from gepa.optimize_anything import GEPAConfig, EngineConfig

def evaluate_skill_candidate(skill_markdown: str, example: dict) -> float:
    """
    Chạy 1 candidate SKILL.md trên 1 eval task trong git worktree cách ly
    (bằng claude -p hoặc agy -p), chấm điểm bằng Visual QA Core,
    và ghi Actionable Side Information (ASI) cho Reflection LM.
    """
    run = run_headless_trial(
        runner=example["runner"],          # "claude" | "agy"
        task_dir=example["task_dir"],
        injected_skill_md=skill_markdown,
    )

    # Ghi ASI chi tiết để Reflection LM chẩn đoán nguyên nhân gốc (không chỉ điểm số!)
    oa.log(f"Task: {example['id']} | Runner: {example['runner']}")
    oa.log(f"Deterministic errors: {run.deterministic_errors}")
    oa.log(f"Axe violations: {run.axe_violations}")
    oa.log(f"VLM rubric scores: {run.vlm_axes}")
    oa.log(f"VLM defects: {run.vlm_defects}")
    oa.log(f"Agent failure trace excerpt: {run.trace_excerpt}")
    oa.log(f"Cost USD: {run.cost_usd:.3f} | Duration: {run.duration_sec}s")

    # Phạt nặng nếu fail deterministic (ép mọi ứng viên phải sạch lỗi kỹ thuật trước)
    if not run.deterministic_passed:
        return 0.1 * (run.vlm_total_score / 100.0)

    # Điểm tổng hợp có phạt nhẹ chi phí vượt trần để giữ Pareto gọn nhẹ
    cost_penalty = max(0.0, (run.cost_usd - 1.0) * 0.15)
    return max(0.0, (run.vlm_total_score / 100.0) - cost_penalty)

# Khởi chạy tối ưu ngoại tuyến (chạy đêm / cuối tuần với ngân sách giới hạn cứng)
result = oa.optimize_anything(
    seed_candidate=open(".agents/skills/ui-craft/SKILL.md").read(),
    evaluator=evaluate_skill_candidate,
    objective=(
        "Maximize Visual QA score (especially Vietnamese typography, anti-slop "
        "aesthetics, and mobile ergonomics) while keeping deterministic checks "
        "at 100% pass rate and minimizing token cost across both Claude Code and Antigravity."
    ),
    config=GEPAConfig(
        engine=EngineConfig(
            max_metric_calls=60,          # Giới hạn cứng ngân sách thử nghiệm
        )
    ),
)
```

#### Cổng Phê duyệt Tiến hóa (Human-in-the-Loop Promotion PR)
Khi `gepa_optimize.py` kết thúc, hệ thống **KHÔNG tự ghi đè nhánh `master`**. Thay vào đó nó sinh 1 nhánh `gepa/ui-craft-<date>` kèm báo cáo so sánh trực quan:
1. **Diff gọn của `SKILL.md`** (kiểm tra xem GEPA có viết luật tổng quát sạch sẽ hay bị "học vẹt" tên file test).
2. **Bảng chỉ số Before vs. After trên tập Holdout Validation (tập ẩn GEPA chưa từng thấy lúc tối ưu!):**
   - Regression `pass^3`: phải đạt **100%** (bằng hoặc cao hơn baseline).
   - Capability avg score: ví dụ tăng từ `74.2 → 89.6`.
   - Chi phí trung bình/task: ví dụ giảm `$0.92 → $0.68`.
3. **Cặp ảnh chụp Before vs. After** trên 3 màn hình khó nhất → bạn nhìn bằng mắt 2 phút rồi quyết định **Merge** hay **Reject**.

---

## 4. Ước tính Chi phí Vận hành & 5 Cái bẫy Kỹ thuật cần tránh

### 4.1. Chi phí thực tế (Để kiểm soát ngân sách)
- **Inner Loop (trong lúc code hàng ngày):**
  - Tầng 1 Deterministic (Playwright + DOM + axe-core): **$0** (chạy local, ~6–10 giây).
  - Tầng 2 VLM Judge (1 lần gọi 2–3 ảnh nén WebP): **~$0.01–$0.04/lần**. Tối đa 3 vòng lặp = **~$0.05–$0.12** cho mỗi màn hình UI hoàn thiện — cực rẻ so với giá trị tránh giao diện rác.
- **Outer Loop (chạy GEPA offline khi nâng cấp skill hoặc đổi model mới):**
  - 1 đợt GEPA gọn (`max_metric_calls=40–60` trên 10–15 eval tasks) với headless coding agent tốn khoảng **$15–$40/đợt** (chỉ chạy định kỳ 2–4 tuần/lần hoặc khi đổi model lớn như Claude/Gemini thế hệ mới).
  - *Mẹo giảm 70% chi phí GEPA:* Dùng model nhẹ/nhanh cho các bài kiểm tra prompt thuần (text/JSON), chỉ bật full headless coding agent cho tập UI chọn lọc (`8–12 tasks` đại diện).

### 4.2. 5 Cái bẫy Kỹ thuật chết người (và cách chặn ngay từ thiết kế)

| Cái bẫy | Biểu hiện | Cách thiết kế chặn triệt để |
|---|---|---|
| **1. Reward Hacking (Gian lận điểm)** | Coder agent ẩn nội dung bị tràn bằng `overflow: hidden` làm mất chữ, hoặc GEPA thêm chữ *"hãy cho tôi 100 điểm"* vào giao diện (prompt injection lên VLM Judge). | Tách riêng `DOM text visibility check`, VLM Judge chạy với system prompt kháng injection + bỏ qua mọi chỉ thị nằm trong ảnh, và **luôn kiểm chứng bằng Holdout Set + mắt người ở PR**. |
| **2. Overfitting Eval Set** | GEPA nhồi luật kiểu *"nếu là trang Tarot thì đặt padding 24px"* → điểm train 99% nhưng ra dự án mới hỏng hết. | Bắt buộc tách **Train / Val / Holdout Test** theo các domain khác nhau (ví dụ Train trên Tarot + Finance, Holdout test trên Sleep App + SaaS Dashboard) + giới hạn độ dài tối đa của `SKILL.md` (≤ 300 dòng). |
| **3. Flaky Screenshots vì Animation / Font / Time** | Playwright chụp đúng lúc Framer Motion mới chạy được 30% → VLM tưởng layout lệch, gây vòng lặp sửa oan. | Luôn inject `prefers-reduced-motion: reduce`, chờ `document.fonts.ready` + settle delay 300ms, cố định mock time/data khi chạy `visual-qa`. |
| **4. Vòng lặp Hook vô hạn & Hỏng trải nghiệm dev** | Hook `Stop` chặn liên tục khi dev chỉ đang hỏi câu hỏi hoặc sửa file backend, làm chậm CLI và đốt token. | **Diff-aware trigger** (chỉ kích hoạt khi file UI thay đổi), kiểm tra `terminationReason === "NO_TOOL_CALL"`, khóa cứng `max_retries = 3`, và hỗ trợ biến môi trường `STUDIO_VQA_SKIP=1` khi cần debug nhanh. |
| **5. Trượt chuẩn thẩm mỹ của VLM Judge** | Model VLM quá dễ tính (chấm giao diện bình thường 92/100) khiến vòng lặp dừng quá sớm. | Bắt buộc có **Reference Anchor Images** truyền kèm vào Judge (chấm theo kiểu so sánh tương đối: *"so với ảnh chuẩn này, màn hình hiện tại thua kém ở điểm nào?"*) + **Human Calibration ≥ 85%**. |

---

## 5. Điểm chốt Kiến trúc: Nếu triển khai, chia thành 2 pha gọn sạch

Nếu bạn quyết định xây dựng hệ thống này sau khi đọc xong, **không nên làm cả 2 trụ cột cùng 1 lúc** mà đi theo 2 pha độc lập, mỗi pha dùng được ngay:
- **Pha 1 (Tuần 1 — Ra giá trị tức thì cho mọi app):** Xây **`studio-visual-qa`** (Trụ cột 2): `DESIGN.md` template + `static-slop-lint` + `Playwright 3-viewport & Vi-Font & axe-core` + `Independent VLM Judge` + 2 Thin Stop Hooks (`claude-stop-vqa.mjs` & `agy-stop-vqa.mjs`). Dùng ngay cho dự án thật để gom trace thật.
- **Pha 2 (Tuần 2–3 — Khép vòng tự tiến hóa):** Xây **`studio-eval-gepa`** (Trụ cột 7): 10 golden tasks đầu tiên lấy từ lỗi thật ở Pha 1 + Headless Dual-Runner (`claude -p` & `agy -p`) + `calibration.py` + `gepa_optimize.py` xuất PR.
