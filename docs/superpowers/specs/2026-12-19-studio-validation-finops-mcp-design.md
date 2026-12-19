# Design Spec: `research-agent-platform` — 14-Day Validation Gate, Downstream MCP Contracts & Pillar 6 FinOps Governance Hub

- **Date:** 2026-12-19
- **Repository:** `/home/quanpv/project/research-agent-platform`
- **Status:** Draft for User Review (Approved conversational design; ready for spec approval → `writing-plans`)
- **Audience:** Independent coding agent session (Claude Code or Antigravity CLI) executing this repository end-to-end without hidden context.

---

## 1. Mission, Scope & Non-Goals

### 1.1 Mission
Upgrade `research-agent-platform` from an upstream discovery-only engine into the **Studio Intelligence & Governance Hub** covering **Pillar 1** (Research + 14-Day Validation Gate + Postmortem Calibration) and **Pillar 6** (PostHog + Supabase Billing FinOps Aggregator + Signal-Based Kill/Scale Telegram Alerts), while exposing clean read-only MCP contracts for `landing-page-platform`, `ai-video-factory`, and `seo-growth-engine`, and fixing the real-world multilingual LLM batch truncation defect in `analysis/extract_llm.py`.

### 1.2 Hard Constraints & Non-Goals
- **Zero regression on existing 119 non-live tests:** All existing collectors, discovery pipeline, quote verifier, HITL review UI, Docker Compose stack (`mongo`, `api`, `scheduler`), and Telegram alerts (`collection/alerts.py`) MUST continue passing `pytest -m "not live"`.
- **Strictly read-only external data access:** This repo NEVER writes to Supabase billing tables or PostHog — it only reads `public.studio_finops_daily` (from `app-vibe-platform`'s Supabase project) and queries PostHog HogQL/LLM Analytics API via read-only API keys configured in `.env`.
- **Zero fabricated quotes or metrics:** Every quote exported in `export_viral_hook_bank` and `export_seo_brief` MUST pass `verify_verbatim_quote` against stored corpus items. Missing external API keys (PostHog/Supabase) MUST degrade gracefully (`status: "unconfigured"`) without crashing the API, scheduler, or test suite.
- **No secret leakage:** Never log, print, or return `POSTHOG_PERSONAL_API_KEY`, `SUPABASE_SERVICE_READONLY_KEY`, or `TELEGRAM_BOT_TOKEN` in API responses, alerts, or MCP outputs.

---

## 2. Module & Data Architecture

### 2.1 New & Modified Files
```text
research-agent-platform/
├── persistence/models/
│   ├── corpus.py                        # Existing corpus/alert/watch models
│   └── studio_governance.py             # NEW: ValidationExperimentDoc, StudioPostmortemDoc, FinopsSnapshotDoc
├── persistence/
│   └── governance_repository.py         # NEW: Async Mongo CRUD + indexes for experiments, postmortems, finops snapshots
├── analysis/
│   ├── extract_llm.py                   # MODIFY: adaptive batch_size=8, max_tokens=3000, recursive split-on-JSON-error retry
│   ├── validation_gate.py               # NEW: 14-day GO/KILL evaluator (B2B/B2C benchmarks + vague-curiosity trap)
│   ├── calibration.py                   # MODIFY: incorporate confirmed GO/KILL postmortems with 2.0x ground-truth weight
│   └── hook_bank.py                     # NEW: deterministic 4-axis ViralHookBank + SEOBrief builder over verified quotes
├── governance/
│   ├── __init__.py
│   ├── posthog_client.py                # NEW: read-only PostHog HogQL & LLM Analytics HTTP client (with mockable httpx)
│   ├── supabase_finops_client.py        # NEW: read-only Supabase REST client querying `studio_finops_daily` view
│   └── finops_evaluator.py              # NEW: computes TFVC, Override%, Share%, CPAO, Gross Margin, 4-state Kill/Scale & 15m circuit breaker
├── collection/
│   └── alerts.py                        # MODIFY: add FinOps Anomaly, Margin Breach, Override Breach, 14d Gate & Sunday Digest alerts
├── mcp_server/
│   └── server.py                        # MODIFY: add 3 read-only MCP tools (`export_viral_hook_bank`, `export_seo_brief`, `list_portfolio_health`)
├── app/
│   ├── config/settings.py               # MODIFY: add PostHog, Supabase read-only & FinOps threshold settings + LLM_EXTRACT_MAX_TOKENS
│   ├── api/governance.py                # NEW: REST API for experiments, postmortems, finops snapshots & manual evaluation trigger
│   ├── main.py                          # MODIFY: mount governance router
│   └── ui_templates/                    # MODIFY: add Portfolio FinOps & 14-Day Experiments tab in `/ui`
├── jobs/
│   └── scheduler.py                     # MODIFY: schedule hourly FinOps anomaly check + Sunday 08:00 Asia/Ho_Chi_Minh digest
└── tests/
    ├── test_validation_gate.py          # NEW
    ├── test_hook_and_seo_exports.py     # NEW
    ├── test_finops_evaluator.py         # NEW
    ├── test_extract_llm_resilience.py   # NEW
    └── test_governance_api_and_mcp.py   # NEW
```

---

## 3. Pillar 1 — 14-Day Validation Gate & Postmortem Calibration

### 3.1 MongoDB Collections (`persistence/models/studio_governance.py`)
1. **`validation_experiments`:**
   - `experiment_id` (unique string, e.g., `exp-tarot-vn-2026-12`)
   - `app_id`, `watch_slug`, `cluster_slug`, `segment` (`"b2b" | "b2c"`), `market` (`"vn" | "global"`)
   - `started_at`, `window_days` (default `14`)
   - `unique_visitors` (int), `cta_clicks` (int), `intent_conversions` (int — email/waitlist/tool completion), `paid_orders` (int), `revenue_usd` (float)
   - `status`: `"validating" | "go" | "kill"`
   - `decision_reasons: list[str]`, `evaluated_at: datetime`
2. **`studio_postmortems`:**
   - `app_id`, `experiment_id`, `watch_slug`, `cluster_slug`
   - `outcome`: `"scale" | "kill" | "pivot"`
   - `primary_failure_or_win_reason: str`, `lessons: list[str]`
   - `features_snapshot: dict[str, float]` (original opportunity scoring axes captured at launch)
   - `created_at: datetime`

### 3.2 Deterministic 14-Day Evaluator (`analysis/validation_gate.py`)
Pure function `evaluate_validation_experiment(exp, *, now, min_visitors=500) -> ValidationDecision`:
- **Computed rates:** `ctr = cta_clicks / unique_visitors`, `intent_rate = intent_conversions / unique_visitors`, `presell_rate = paid_orders / unique_visitors`.
- **Hard Kill Trigger — Vague Curiosity Trap:** If `unique_visitors >= min_visitors` AND `ctr >= 0.10` AND `intent_rate < 0.01` → immediate `"kill"` with reason `"vague_curiosity_trap"`.
- **Benchmarks (`unique_visitors >= min_visitors`):**
  - **`b2b`:** `"go"` if `ctr >= 0.08` AND `intent_rate >= 0.03` AND (`presell_rate >= 0.015` OR `paid_orders >= 3`).
  - **`b2c`:** `"go"` if `ctr >= 0.15` AND `intent_rate >= 0.06` AND (`presell_rate >= 0.01` OR `paid_orders >= 5`).
- **Window Expiry Kill:** If `(now - started_at).days >= window_days` AND `unique_visitors >= min_visitors` AND benchmarks NOT met → `"kill"` with exact unmet metric reasons.
- **Still Collecting:** If `unique_visitors < min_visitors` AND `(now - started_at).days < window_days` → `"validating"`.
- **Calibration Loop (`analysis/calibration.py`):** Confirmed `studio_postmortems` (`outcome == "scale"` → label `1`, `outcome == "kill"` → label `0`) are included alongside HITL review labels with **`sample_weight = 2.0`** during logistic-regression weight recalibration, ensuring real revenue outcomes outweigh subjective pre-build reviews.

---

## 4. Downstream MCP Contracts (`mcp_server/server.py` — Strictly Read-Only)

Three new MCP tools registered on `FastMCP` (all backed by pure, testable methods on `ResearchMCPService`):

### 4.1 `export_viral_hook_bank(watch_slug: str, cluster_slug: str, *, market: str = "vn", limit_per_axis: int = 5)`
Consumed by **`ai-video-factory`** and **`landing-page-platform`**:
- Pulls verified verbatim pain quotes & explicit wishes for `(watch_slug, cluster_slug)`.
- Deterministically classifies quotes into the **4 Viral Consumer Positioning Axes** (`identity_mirror`, `acute_pain_relief`, `utility_shortcut`, `social_bond`) using multilingual keyword/intent rules + extracted persona/JTBD metadata.
- Returns strict JSON:
  ```json
  {
    "watch_slug": "vn-healing-wellness",
    "cluster_slug": "tarot-overthinking",
    "market": "vn",
    "recommended_channels": ["tiktok_vn", "threads_vn", "yt_shorts"],
    "axes": {
      "identity_mirror": [{ "quote": "...", "source_url": "...", "platform": "app_store", "hook_0_3s_seed": "...", "suggested_cta_behavior": "share" }],
      "acute_pain_relief": [...],
      "utility_shortcut": [...],
      "social_bond": [...]
    },
    "competitor_weaknesses": [{ "app_name": "...", "rating": 4.5, "top_complaint_quote": "..." }]
  }
  ```

### 4.2 `export_seo_brief(watch_slug: str, cluster_slug: str)`
Consumed by **`seo-growth-engine`**:
- Returns `{ watch_slug, cluster_slug, primary_problem, personas, keywords_with_trends: [{ keyword, avg_interest, trend_status, momentum_pct }], competitor_gaps, recommended_free_tools, verified_quotes }` — zero fabricated statistics.

### 4.3 `list_portfolio_health(limit: int = 20)`
Consumed by **`seo-growth-engine`** and coding agents:
- Returns latest `FinopsSnapshotDoc` per `app_id`: `{ app_id, status, gross_margin_pct, override_rate_pct, share_rate_pct, tfvc_median_sec, cpao_usd, net_revenue_usd, ai_cost_usd, paid_orders_count, evaluated_at }`.

---

## 5. Pillar 6 — FinOps Evaluator, Signal-Based Kill/Scale & Telegram Governance

### 5.1 External Read-Only Data Clients
- **`governance/posthog_client.py`:** Queries PostHog project HogQL API (`/api/projects/{project_id}/query/`) for a given `app_id` & `window_days` (default `14` or `30`) to aggregate:
  - `unique_visitors` (`studio_visit`), `tool_starts` (`tool_started`), `tool_completions` (`tool_completed`)
  - `tfvc_median_sec` (median `duration_ms / 1000` on `tool_completed`)
  - `ai_accepted` (`ai_output_accepted`), `ai_overridden` (`ai_output_overridden`) → `override_rate = ai_overridden / max(1, ai_accepted + ai_overridden)`
  - `share_exports` (`share_card_exported`) → `share_rate = share_exports / max(1, tool_completions)`
  - `ai_cost_usd` & `ai_generations_count` (`$ai_generation`) → `cpao_usd = ai_cost_usd / max(1, ai_accepted)`
  - **15-Minute Anomaly Check:** queries top `(distinct_id, ip_hash)` spend in the last 15 minutes from `$ai_generation`; flags breach if any single non-paid user exceeds `FINOPS_ANOMALY_USER_USD_15M` (default `$0.50`) or app hourly cost exceeds `FINOPS_ANOMALY_APP_USD_1H` (default `$10.00`).
- **`governance/supabase_finops_client.py`:** Queries `GET {SUPABASE_URL}/rest/v1/studio_finops_daily?app_id=eq.{app_id}&day=gte.{start_day}` using read-only header keys to aggregate `paid_orders_count`, `gross_usd`, `refund_usd`, `net_usd`.

### 5.2 Deterministic 4-State Classification (`governance/finops_evaluator.py`)
Pure function `classify_app_health(metrics, experiment, *, config) -> FinopsDecision`:
- **Rail Fee Estimation (when explicit fee column not supplied):** `sepay`/`payos` = `0.5%` of gross, `paypal` = `4.4%` of gross + `$0.30/order`, `app_store`/`google_play` = `15%` (Small Business tier).
- **Live Gross Margin:** `gross_margin = (net_usd - payment_fee_usd - ai_cost_usd - fixed_infra_usd) / net_usd` (if `net_usd > 0`, else `0.0` or negative when `ai_cost_usd > 0`).
- **4 Mutually Exclusive States (evaluated in strict priority order):**
  1. **`KILL`:** Linked 14-day experiment reached `"kill"`, OR `days_live >= 30` with `paid_orders_count == 0`, OR `days_live >= 30` with `override_rate > 0.35` unresolved.
  2. **`RE-ARCHITECT`:** `tool_completions >= 30` AND (`gross_margin < 0.60` [when `net_usd > 0`] OR `override_rate > 0.25` OR (`net_usd == 0` AND `ai_cost_usd > 5.0`)). *(Action: freeze ad/traffic spend; route failure traces to Pillar 7 GEPA.)*
  3. **`SCALE`:** Validation passed (`experiment.status == "go"` or no active gate) AND `paid_orders_count >= 10` AND `gross_margin >= 0.65` AND `override_rate < 0.20`.
  4. **`VALIDATING`:** Default while collecting initial 14-day sample or ramping first 10 paid orders.

### 5.3 Telegram Governance Alerts & `/ui` Cockpit
Extend `collection/alerts.py` (reusing existing Mongo deduplication `alert_key` and Telegram delivery):
- **Immediate Alerts (`severity="high"`):**
  - `finops_anomaly:{app_id}:{bucket_15m}` (AI token burn spike — Circuit Breaker alert)
  - `finops_margin_breach:{app_id}:{iso_day}` (Gross Margin `< 60%`)
  - `finops_override_breach:{app_id}:{iso_day}` (Override Rate `> 35%`)
  - `validation_decision:{experiment_id}:{status}` (14-day experiment flipped to `GO` or `KILL`)
- **Weekly Sunday 08:00 (`Asia/Ho_Chi_Minh`) Studio Digest:** `studio_weekly_digest:{iso_week}` listing every app's `status`, `paid_orders`, `net_usd`, `ai_cost_usd`, `gross_margin%`, `override%`, `share%`.
- **Web UI `/ui`:** Add a clean **Portfolio & Validation** section showing active 14-day experiments (with button to record postmortem `scale/kill/pivot`) and latest FinOps table per `app_id`.

---

## 6. Hardening `analysis/extract_llm.py` (Multilingual JSON Truncation Fix)

During live CN & VN runs (`cn-healing-wellness`, `vn-healing-wellness`), 15-item multilingual batches truncated at ~4.7k characters under `max_tokens=1500` and fell back to `heuristic_lexicon` for the entire batch.
Fix cleanly with zero behavioral regression:
1. Change default `llm_extract_batch_size` from `15` to `8` and add `llm_extract_max_tokens: int = 3000` in `app/config/settings.py`.
2. In `extract_pains_with_llm`, wrap each batch call in a deterministic **recursive split-on-parse-error helper** (`_extract_batch_resilient`):
   - If `chat_json` raises `json.JSONDecodeError` or `ValueError` (truncated output) AND `len(batch) > 2`: split batch in half (`mid = len(batch) // 2`) and recursively retry both halves.
   - Only fall back to `heuristic_lexicon` for an atomic sub-batch (`len <= 2`) that still fails, recording `split_retries` in `LLMExtractionStats`.
   - Preserve existing `LLMRateLimited` (429) immediate backoff behavior unchanged.

---

## 7. Verification & Deterministic Test-Pass Criteria ("Definition of Done")

| Gate | Command | Mandatory Pass Criterion |
|---|---|---|
| **1. Zero Regression on Existing Suite** | `pytest -m "not live" -v` | All **119 existing tests** + all new tests **PASS (0 failed)**. |
| **2. 14-Day Validation Gate & Calibration** | `pytest tests/test_validation_gate.py -v` | Verifies B2B `GO`, B2C `GO`, Vague Curiosity Trap immediate `KILL`, Day-14 unmet threshold `KILL`, `<500` visitors stays `VALIDATING`, and `calibration.py` applies `2.0x` weight to postmortem outcomes. |
| **3. MCP Downstream Exports** | `pytest tests/test_hook_and_seo_exports.py -v` | Verifies `export_viral_hook_bank` classifies quotes into 4 axes with 100% `verify_verbatim_quote` truth, `export_seo_brief` includes Trends momentum + competitor gaps, and `list_portfolio_health` returns sanitized FinOps snapshots (zero secrets). |
| **4. FinOps Evaluator & Telegram Alerts** | `pytest tests/test_finops_evaluator.py -v` | Verifies exact `TFVC`, `Override%`, `Share%`, `CPAO`, `Gross Margin`, all 4 state transitions (`SCALE`, `RE-ARCHITECT`, `VALIDATING`, `KILL`), 15-min Anomaly Circuit Breaker, graceful degradation when PostHog/Supabase env vars are unset, and Mongo alert deduplication. |
| **5. Multilingual Batch Split-Retry** | `pytest tests/test_extract_llm_resilience.py -v` | Simulates `JSONDecodeError` on 8-item VN/CN batch → verifies automatic split into 4+4 succeeding cleanly without falling back to heuristic, and verifies `429 LLMRateLimited` still triggers rate-limit fallback immediately. |
| **6. Governance API & UI Smoke** | `pytest tests/test_governance_api_and_mcp.py -v` | Verifies CRUD on `/api/governance/experiments`, `/api/governance/postmortems`, `/api/governance/finops/evaluate`, and `/ui` renders Portfolio & Validation section HTTP `200`. |
