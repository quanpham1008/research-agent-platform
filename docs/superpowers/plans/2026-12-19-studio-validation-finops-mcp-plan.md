# `research-agent-platform` 14-Day Validation Gate, Downstream MCP & Pillar 6 FinOps Governance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade `research-agent-platform` with a 14-Day Validation Experiment Gate + Postmortem Calibration (`2.0x` weight), 3 read-only downstream MCP tools (`export_viral_hook_bank`, `export_seo_brief`, `list_portfolio_health`), a Pillar 6 PostHog + Supabase FinOps Governance Hub with 4-state Kill/Scale Telegram alerts + `/ui` Cockpit, and resilient multilingual split-on-truncation batch extraction in `analysis/extract_llm.py`.

**Architecture:** Additive Python modules inside the existing FastAPI + MongoDB + FastMCP + APScheduler stack. Pure deterministic evaluators (`analysis/validation_gate.py`, `analysis/hook_bank.py`, `governance/finops_evaluator.py`) stay cleanly separated from async HTTP/Mongo adapters (`governance/posthog_client.py`, `governance/supabase_finops_client.py`, `persistence/governance_repository.py`) so every rule is unit-tested offline without live API keys.

**Tech Stack:** Python 3.12, FastAPI, Motor (async MongoDB), Pydantic v2, FastMCP, httpx, APScheduler, scikit-learn (existing logistic calibration), pytest.

**Spec:** `docs/superpowers/specs/2026-12-19-studio-validation-finops-mcp-design.md`

## Global Constraints

- Zero regression on all 119 existing non-live pytest tests (`pytest -m "not live" -v` MUST pass 100%).
- Strictly read-only access to external Supabase (`studio_finops_daily`) and PostHog APIs; missing credentials MUST degrade gracefully (`status: "unconfigured"`) without crashing API, scheduler, or tests.
- Every quote exported in `export_viral_hook_bank` and `export_seo_brief` MUST pass `verify_verbatim_quote` against stored corpus items — zero fabricated quotes or metrics.
- Never log, return, or print secrets (`POSTHOG_PERSONAL_API_KEY`, `SUPABASE_SERVICE_READONLY_KEY`, `TELEGRAM_BOT_TOKEN`).
- Preserve existing `LLMRateLimited` (429) immediate backoff behavior in `analysis/extract_llm.py`.

## Review Focus

1. **Zero-denominator & partial-data math in FinOps:** Division by zero when `unique_visitors == 0`, `net_usd == 0`, or `ai_accepted == 0` with non-zero `ai_cost_usd` must never raise `ZeroDivisionError` and must still trigger `RE-ARCHITECT` if `ai_cost_usd > $5` with `$0` revenue. Pinned in Task 4.
2. **Vague Curiosity Trap false-GO bug:** A B2C experiment with `20%` CTR (`>= 15%`) but `0.4%` intent conversion (`< 1%`) must immediately classify as `KILL` (`vague_curiosity_trap`), never `VALIDATING` or `GO`. Pinned in Task 2.
3. **Unverified quote leakage into ViralHookBank:** If an LLM-extracted quote fails `verify_verbatim_quote` against the item's raw text, it must be dropped before export so downstream `ai-video-factory` / `landing-page-platform` never publish hallucinated testimonials. Pinned in Task 3.
4. **Multilingual batch split infinite recursion:** `_extract_batch_resilient` must stop splitting when `len(batch) <= 2` and fall back to heuristic only for that atomic sub-batch, never looping infinitely on permanently malformed LLM JSON. Pinned in Task 6.
5. **Alert spam on hourly FinOps cron:** Repeated hourly FinOps evaluations on the same breaching app must deduplicate via `alert_key` (`finops_margin_breach:{app_id}:{iso_day}`, `finops_anomaly:{app_id}:{bucket_15m}`) so Telegram never spams every hour. Pinned in Task 5.

---

### Task 1: Studio Governance Models, Settings & Async Mongo Repository

**Files:**
- Create: `persistence/models/studio_governance.py`
- Create: `persistence/governance_repository.py`
- Modify: `app/config/settings.py`
- Test: `tests/test_validation_gate.py` (repository CRUD smoke section)

**Interfaces:**
- Produces:
  - Pydantic models: `ValidationExperimentDoc`, `StudioPostmortemDoc`, `FinopsSnapshotDoc`
  - `GovernanceRepository(db)`: `ensure_indexes()`, `upsert_experiment()`, `get_experiment()`, `list_experiments()`, `insert_postmortem()`, `list_postmortems()`, `save_finops_snapshot()`, `list_latest_finops_snapshots()`
  - Settings fields: `posthog_host`, `posthog_project_id`, `posthog_personal_api_key`, `supabase_url`, `supabase_readonly_key`, `finops_anomaly_user_usd_15m: float = 0.50`, `finops_anomaly_app_usd_1h: float = 10.0`, `llm_extract_batch_size: int = 8`, `llm_extract_max_tokens: int = 3000`.

- [ ] **Step 1: Write failing test for Governance models & settings defaults**

Create initial test in `tests/test_validation_gate.py`:
```python
from app.config.settings import Settings
from persistence.models.studio_governance import (
    FinopsSnapshotDoc,
    StudioPostmortemDoc,
    ValidationExperimentDoc,
)


def test_settings_defaults_and_governance_models():
    s = Settings(_env_file=None)
    assert s.llm_extract_batch_size == 8
    assert s.llm_extract_max_tokens == 3000
    assert s.finops_anomaly_user_usd_15m == 0.50

    exp = ValidationExperimentDoc(
        experiment_id="exp-tarot-vn-1",
        app_id="tarot-calm",
        watch_slug="vn-healing-wellness",
        cluster_slug="tarot-overthinking",
        segment="b2c",
        market="vn",
    )
    assert exp.status == "validating"
    assert exp.window_days == 14
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_validation_gate.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `studio_governance.py`, `governance_repository.py`, and update `app/config/settings.py`**

Implement all three Pydantic v2 models matching Spec Sections 3.1 & 4.3, `GovernanceRepository` with unique indexes on `validation_experiments.experiment_id` and compound index `(app_id, evaluated_at)` on `finops_snapshots`, and add optional env fields in `Settings` (all external FinOps keys default to `None`).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_validation_gate.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add persistence/models/studio_governance.py persistence/governance_repository.py app/config/settings.py tests/test_validation_gate.py
git commit -m "feat(governance): add validation experiment, postmortem & finops models and repository"
```

---

### Task 2: 14-Day Validation Gate Evaluator & Postmortem `2.0x` Calibration Loop

**Files:**
- Create: `analysis/validation_gate.py`
- Modify: `analysis/calibration.py`
- Test: `tests/test_validation_gate.py`

**Interfaces:**
- Consumes: `ValidationExperimentDoc`, `StudioPostmortemDoc` from Task 1
- Produces:
  - `ValidationDecision(status, ctr, intent_rate, presell_rate, reasons)`
  - `evaluate_validation_experiment(exp: ValidationExperimentDoc, *, now: datetime, min_visitors: int = 500) -> ValidationDecision`
  - `fit_calibrated_weights(reviews, *, postmortems: list[StudioPostmortemDoc] | None = None)` weighting confirmed postmortems (`scale` -> `1`, `kill` -> `0`) at `sample_weight = 2.0` vs HITL reviews at `1.0`.

- [ ] **Step 1: Add failing unit tests for B2B GO, B2C GO, Vague Curiosity Trap KILL, Day-14 unmet KILL, `<500` visitors VALIDATING & `2.0x` postmortem weight**

Append to `tests/test_validation_gate.py`:
```python
from datetime import datetime, timedelta, timezone
from analysis.validation_gate import evaluate_validation_experiment
from analysis.calibration import build_calibration_training_samples


def test_b2c_vague_curiosity_trap_kills_immediately():
    now = datetime(2026, 12, 19, tzinfo=timezone.utc)
    exp = ValidationExperimentDoc(
        experiment_id="exp-trap",
        app_id="app-trap",
        watch_slug="w",
        cluster_slug="c",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=5),
        unique_visitors=600,
        cta_clicks=120,        # 20% CTR
        intent_conversions=3,  # 0.5% intent -> Vague Curiosity Trap!
        paid_orders=0,
    )
    decision = evaluate_validation_experiment(exp, now=now)
    assert decision.status == "kill"
    assert "vague_curiosity_trap" in decision.reasons


def test_b2b_and_b2c_go_and_day14_kill_rules():
    now = datetime(2026, 12, 19, tzinfo=timezone.utc)
    b2b_go = ValidationExperimentDoc(
        experiment_id="exp-b2b",
        app_id="util-1",
        watch_slug="w",
        cluster_slug="c",
        segment="b2b",
        market="global",
        started_at=now - timedelta(days=8),
        unique_visitors=500,
        cta_clicks=50,         # 10% >= 8%
        intent_conversions=20, # 4% >= 3%
        paid_orders=8,         # 1.6% >= 1.5%
    )
    assert evaluate_validation_experiment(b2b_go, now=now).status == "go"

    expired_fail = ValidationExperimentDoc(
        experiment_id="exp-fail",
        app_id="b2c-2",
        watch_slug="w",
        cluster_slug="c",
        segment="b2c",
        market="vn",
        started_at=now - timedelta(days=15),
        unique_visitors=800,
        cta_clicks=90,         # 11.25% < 15%
        intent_conversions=30, # 3.75% < 6%
        paid_orders=0,
    )
    dec = evaluate_validation_experiment(expired_fail, now=now)
    assert dec.status == "kill"
    assert any("window_expired" in r for r in dec.reasons)


def test_postmortems_receive_double_sample_weight_in_calibration():
    pm = StudioPostmortemDoc(
        app_id="tarot-calm",
        experiment_id="exp-1",
        watch_slug="w",
        cluster_slug="c",
        outcome="scale",
        primary_failure_or_win_reason="Strong VietQR conversion",
        features_snapshot={"pain": 80.0, "frequency": 75.0, "monetization": 85.0, "market": 70.0, "competition_gap": 80.0, "growth": 90.0},
    )
    samples = build_calibration_training_samples(reviews=[], postmortems=[pm])
    assert len(samples) == 1
    assert samples[0]["label"] == 1
    assert samples[0]["weight"] == 2.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_validation_gate.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `analysis/validation_gate.py` and extend `analysis/calibration.py`**

Implement `evaluate_validation_experiment` matching exact thresholds in Spec Section 3.2 and add `build_calibration_training_samples` + optional `postmortems` parameter to `calibration.py` preserving backwards compatibility with all existing calibration tests.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_validation_gate.py tests/test_calibration*.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add analysis/validation_gate.py analysis/calibration.py tests/test_validation_gate.py
git commit -m "feat(validation): add 14-day GO/KILL evaluator and 2.0x postmortem calibration weighting"
```

---

### Task 3: Downstream MCP Contracts (`export_viral_hook_bank`, `export_seo_brief`, `list_portfolio_health`)

**Files:**
- Create: `analysis/hook_bank.py`
- Modify: `mcp_server/server.py`
- Test: `tests/test_hook_and_seo_exports.py`

**Interfaces:**
- Consumes: `verify_verbatim_quote` from `analysis/extract_llm.py`, `CorpusRepository`, `GovernanceRepository`
- Produces:
  - `classify_viral_axis(text: str, *, persona: str = "", jtbd: str = "") -> Literal["identity_mirror", "acute_pain_relief", "utility_shortcut", "social_bond"]`
  - `build_viral_hook_bank(watch_slug, cluster_slug, *, market, quotes_with_sources, competitors, limit_per_axis=5) -> dict` (drops ANY quote failing `verify_verbatim_quote`!)
  - `build_seo_brief(watch_slug, cluster_slug, *, cluster, trends, competitors, quotes_with_sources) -> dict`
  - FastMCP read-only tools: `export_viral_hook_bank`, `export_seo_brief`, `list_portfolio_health`.

- [ ] **Step 1: Write failing tests verifying 4-axis classification, strict verbatim quote filtering & MCP service outputs**

Create `tests/test_hook_and_seo_exports.py`:
```python
from analysis.hook_bank import build_viral_hook_bank, classify_viral_axis


def test_classifies_quotes_into_4_viral_axes_and_drops_unverified_quotes():
    assert classify_viral_axis("Mình hay overthinking muốn hiểu bản thân qua tarot") == "identity_mirror"
    assert classify_viral_axis("1 giờ sáng mất ngủ lo âu quá không ngủ được") == "acute_pain_relief"
    assert classify_viral_axis("App này thu phí 1 triệu đắt quá cần tool miễn phí nhanh hơn") == "utility_shortcut"
    assert classify_viral_axis("Muốn nuôi thú cưng nhắc bạn bè uống nước cùng nhau") == "social_bond"

    bank = build_viral_hook_bank(
        watch_slug="vn-healing-wellness",
        cluster_slug="tarot-overthinking",
        market="vn",
        quotes_with_sources=[
            {
                "quote": "Mới mở app lên là ép mua gói trả phí",
                "source_text": "Thật sự chán, Mới mở app lên là ép mua gói trả phí luôn rồi.",
                "source_url": "https://apps.apple.com/vn/1",
                "platform": "app_store",
            },
            {
                "quote": "Hallucinated fake quote not in source",
                "source_text": "Completely unrelated review text about battery drain.",
                "source_url": "https://apps.apple.com/vn/2",
                "platform": "app_store",
            },
        ],
        competitors=[{"app_name": "Tu Vi 2027", "rating": 4.5, "top_complaint_quote": "Quảng cáo quá nhiều"}],
    )
    all_exported = [q for axis_list in bank["axes"].values() for q in axis_list]
    assert len(all_exported) == 1
    assert all_exported[0]["quote"] == "Mới mở app lên là ép mua gói trả phí"
    assert "threads_vn" in bank["recommended_channels"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_hook_and_seo_exports.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `analysis/hook_bank.py` and register all 3 read-only tools in `mcp_server/server.py`**

Implement `classify_viral_axis`, `build_viral_hook_bank`, `build_seo_brief`, and wire `ResearchMCPService.export_viral_hook_bank`, `export_seo_brief`, and `list_portfolio_health` into `create_mcp_server` in `mcp_server/server.py` (ensuring zero secrets are ever serialized).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_hook_and_seo_exports.py tests/test_mcp*.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add analysis/hook_bank.py mcp_server/server.py tests/test_hook_and_seo_exports.py
git commit -m "feat(mcp): add export_viral_hook_bank, export_seo_brief & list_portfolio_health read-only tools"
```

---

### Task 4: Pillar 6 FinOps Clients (PostHog + Supabase Read-Only) & 4-State Kill/Scale Evaluator

**Files:**
- Create: `governance/__init__.py`
- Create: `governance/posthog_client.py`
- Create: `governance/supabase_finops_client.py`
- Create: `governance/finops_evaluator.py`
- Test: `tests/test_finops_evaluator.py`

**Interfaces:**
- Produces:
  - `PostHogFinopsClient(host, project_id, api_key, http_client=None)`: `fetch_app_metrics(app_id, window_days=14)`, `fetch_15m_anomalies(app_id, user_threshold_usd, app_threshold_usd)`
  - `SupabaseFinopsClient(url, readonly_key, http_client=None)`: `fetch_revenue_summary(app_id, window_days=14)` querying `/rest/v1/studio_finops_daily`
  - `estimate_rail_fee_usd(rail: str, gross_usd: float, paid_orders: int) -> float` (`sepay`/`payos`: `0.5%`, `paypal`: `4.4% + $0.30/order`, `app_store`/`google_play`: `15%`)
  - `classify_app_health(metrics: AppFinopsInput, experiment: ValidationExperimentDoc | None, *, days_live: int) -> FinopsDecision`

- [ ] **Step 1: Write failing unit tests covering all 4 states (`SCALE`, `RE-ARCHITECT`, `VALIDATING`, `KILL`), zero-denominator safety, rail fees & graceful unconfigured mode**

Create `tests/test_finops_evaluator.py`:
```python
from governance.finops_evaluator import AppFinopsInput, classify_app_health, estimate_rail_fee_usd


def test_rail_fee_estimates_match_spec():
    assert round(estimate_rail_fee_usd("payos", 100.0, 10), 2) == 0.50
    assert round(estimate_rail_fee_usd("paypal", 100.0, 10), 2) == 7.40
    assert round(estimate_rail_fee_usd("app_store", 100.0, 10), 2) == 15.00


def test_classify_app_health_all_four_states_and_zero_division_safety():
    # SCALE: >= 10 paid orders, gross margin >= 65%, override < 20%
    scale = classify_app_health(
        AppFinopsInput(
            app_id="tarot-calm",
            paid_orders_count=15,
            net_revenue_usd=120.0,
            payment_fee_usd=0.60,
            ai_cost_usd=10.0,
            tool_completions=200,
            ai_accepted=180,
            ai_overridden=20,   # 10%
            share_exports=30,
            tfvc_median_sec=42.0,
        ),
        experiment=None,
        days_live=20,
    )
    assert scale.status == "SCALE"
    assert scale.gross_margin_pct >= 65.0

    # RE-ARCHITECT: zero revenue but AI cost > $5 and >= 30 completions (no ZeroDivisionError!)
    rearch = classify_app_health(
        AppFinopsInput(
            app_id="leaky-tool",
            paid_orders_count=0,
            net_revenue_usd=0.0,
            payment_fee_usd=0.0,
            ai_cost_usd=6.5,
            tool_completions=45,
            ai_accepted=0,
            ai_overridden=0,
            share_exports=0,
            tfvc_median_sec=0.0,
        ),
        experiment=None,
        days_live=10,
    )
    assert rearch.status == "RE-ARCHITECT"

    # KILL: >= 30 days live with 0 paid orders
    killed = classify_app_health(
        AppFinopsInput(app_id="dead-app", paid_orders_count=0, net_revenue_usd=0.0, payment_fee_usd=0.0, ai_cost_usd=0.5, tool_completions=10, ai_accepted=5, ai_overridden=1, share_exports=0, tfvc_median_sec=30.0),
        experiment=None,
        days_live=31,
    )
    assert killed.status == "KILL"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_finops_evaluator.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `posthog_client.py`, `supabase_finops_client.py`, and `finops_evaluator.py`**

Ensure `PostHogFinopsClient` and `SupabaseFinopsClient` accept injectable `httpx.AsyncClient` for offline testing and return structured `{"configured": False}` cleanly when env vars are unset.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_finops_evaluator.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add governance tests/test_finops_evaluator.py
git commit -m "feat(finops): add PostHog/Supabase read-only clients and 4-state Kill/Scale evaluator"
```

---

### Task 5: Telegram FinOps Alerts, Governance REST API, Scheduler & `/ui` Portfolio Cockpit

**Files:**
- Modify: `collection/alerts.py`
- Create: `app/api/governance.py`
- Modify: `app/main.py`, `jobs/scheduler.py`, `app/ui_templates/`
- Test: `tests/test_governance_api_and_mcp.py`

**Interfaces:**
- Consumes: `GovernanceRepository`, `evaluate_validation_experiment`, `classify_app_health`
- Produces:
  - `evaluate_and_dispatch_finops_alerts(settings, db, snapshots, anomalies, *, now, http_client)` with Mongo `alert_key` deduplication (`finops_anomaly:{app_id}:{bucket_15m}`, `finops_margin_breach:{app_id}:{iso_day}`, `finops_override_breach:{app_id}:{iso_day}`, `studio_weekly_digest:{iso_week}`)
  - REST endpoints: `POST/GET /api/governance/experiments`, `POST /api/governance/experiments/{id}/evaluate`, `POST/GET /api/governance/postmortems`, `GET /api/governance/finops`
  - `/ui` Portfolio FinOps & 14-Day Experiments dashboard tab.

- [ ] **Step 1: Write failing tests for FinOps alert deduplication, Governance API CRUD & `/ui` HTTP 200**

Create `tests/test_governance_api_and_mcp.py` verifying:
1. Dispatching a margin breach alert twice on the same ISO day sends Telegram **only once** (second call deduplicated by `alert_key`).
2. `POST /api/governance/experiments` → `POST /api/governance/experiments/{id}/evaluate` returns deterministic `GO`/`KILL`/`VALIDATING` JSON.
3. `POST /api/governance/postmortems` persists postmortem linked to `app_id`.
4. `GET /ui` returns HTTP `200` containing the Portfolio FinOps & 14-Day Experiments panel.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_governance_api_and_mcp.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement alert helpers in `collection/alerts.py`, `app/api/governance.py`, scheduler jobs & `/ui` tab**

Schedule hourly FinOps check (`minute=15`) and Sunday `08:00` `Asia/Ho_Chi_Minh` weekly studio digest in `jobs/scheduler.py` (skipping cleanly if PostHog/Supabase are unconfigured).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_governance_api_and_mcp.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add collection/alerts.py app/api/governance.py app/main.py jobs/scheduler.py app/ui_templates tests/test_governance_api_and_mcp.py
git commit -m "feat(governance-ui): wire Telegram FinOps alerts, governance REST API, scheduler & /ui cockpit"
```

---

### Task 6: Hardening `analysis/extract_llm.py` Multilingual Split-Retry & Full Suite Verification

**Files:**
- Modify: `analysis/extract_llm.py`
- Test: `tests/test_extract_llm_resilience.py`

**Interfaces:**
- Produces:
  - `_extract_batch_resilient(...)` recursively splitting a batch on `json.JSONDecodeError`/`ValueError` while `len(batch) > 2`, using `settings.llm_extract_max_tokens` (`3000`), incrementing `stats.split_retries`, and preserving immediate `LLMRateLimited` (429) backoff.

- [ ] **Step 1: Write failing test simulating truncated JSON on an 8-item CN/VN batch & verifying clean 4+4 recovery**

Create `tests/test_extract_llm_resilience.py`:
```python
import json
import pytest
from analysis.extract_llm import _call_batch_with_split_retry
from pipelines.llm_utils import LLMRateLimited


@pytest.mark.asyncio
async def test_splits_truncated_8_item_multilingual_batch_into_4_and_4():
    calls = []

    async def fake_llm(batch):
        calls.append(len(batch))
        if len(batch) > 4:
            raise json.JSONDecodeError("Unterminated string", "{", 4700)
        return [{"idx": i, "is_pain_point": True} for i in range(len(batch))]

    items = list(range(8))
    results, split_count, failed_items = await _call_batch_with_split_retry(items, fake_llm)
    assert calls == [8, 4, 4]
    assert len(results) == 8
    assert split_count == 1
    assert failed_items == []


@pytest.mark.asyncio
async def test_429_rate_limit_propagates_immediately_without_splitting():
    async def fake_429(batch):
        raise LLMRateLimited("429")

    with pytest.raises(LLMRateLimited):
        await _call_batch_with_split_retry(list(range(8)), fake_429)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_extract_llm_resilience.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `_call_batch_with_split_retry` in `analysis/extract_llm.py` and pass `max_tokens=settings.llm_extract_max_tokens`**

Ensure base case `len(batch) <= 2` returns `([], split_count, list(batch))` cleanly without recursing further so only those 1–2 failed items fall back to heuristic instead of the whole batch.

- [ ] **Step 4: Run FULL test suite across the entire repository**

Run: `pytest -m "not live" -v`
Expected: **ALL 119 existing tests + ALL new tests PASS (`0 failed`)**.

- [ ] **Step 5: Commit**

```bash
git add analysis/extract_llm.py tests/test_extract_llm_resilience.py
git commit -m "fix(extract-llm): add recursive split-on-truncation retry and 3000 max_tokens for multilingual batches"
```
