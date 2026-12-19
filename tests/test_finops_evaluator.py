"""Unit tests for Pillar 6 FinOps Clients (PostHog + Supabase) & 4-State Kill/Scale Evaluator."""

from __future__ import annotations

import json
import logging

import httpx
import pytest

from governance.finops_evaluator import (
    AppFinopsInput,
    classify_app_health,
    estimate_rail_fee_usd,
)
from governance.posthog_client import PostHogFinopsClient
from governance.supabase_finops_client import SupabaseFinopsClient
from persistence.models.studio_governance import FinopsSnapshotDoc, ValidationExperimentDoc


def _make_experiment(status: str = "validating") -> ValidationExperimentDoc:
    return ValidationExperimentDoc(
        experiment_id="exp-tarot-vn-2026-12",
        app_id="tarot-calm",
        watch_slug="vn-healing-wellness",
        cluster_slug="tarot-overthinking",
        segment="b2c",
        market="vn",
        status=status,
    )


def test_rail_fee_estimates_match_spec():
    assert round(estimate_rail_fee_usd("payos", 100.0, 10), 2) == 0.50
    assert round(estimate_rail_fee_usd("sepay", 100.0, 10), 2) == 0.50
    assert round(estimate_rail_fee_usd("paypal", 100.0, 10), 2) == 7.40
    assert round(estimate_rail_fee_usd("app_store", 100.0, 10), 2) == 15.00
    assert round(estimate_rail_fee_usd("google_play", 100.0, 10), 2) == 15.00
    assert round(estimate_rail_fee_usd("unknown_rail", 100.0, 10), 2) == 0.00
    assert round(estimate_rail_fee_usd("paypal", 0.0, 0), 2) == 0.00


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
            ai_overridden=20,  # 10%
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
    assert rearch.gross_margin_pct == -100.0
    assert rearch.cpao_usd == 6.5

    # KILL: >= 30 days live with 0 paid orders
    killed = classify_app_health(
        AppFinopsInput(
            app_id="dead-app",
            paid_orders_count=0,
            net_revenue_usd=0.0,
            payment_fee_usd=0.0,
            ai_cost_usd=0.5,
            tool_completions=10,
            ai_accepted=5,
            ai_overridden=1,
            share_exports=0,
            tfvc_median_sec=30.0,
        ),
        experiment=None,
        days_live=31,
    )
    assert killed.status == "KILL"


def test_classify_app_health_kill_priority_over_scale_and_high_override_30d():
    # Linked experiment status == "kill" overrides even strong SCALE numbers
    killed_by_exp = classify_app_health(
        AppFinopsInput(
            app_id="tarot-calm",
            paid_orders_count=25,
            net_revenue_usd=250.0,
            payment_fee_usd=1.25,
            ai_cost_usd=12.0,
            tool_completions=300,
            ai_accepted=270,
            ai_overridden=10,
            share_exports=60,
            tfvc_median_sec=35.0,
        ),
        experiment=_make_experiment(status="kill"),
        days_live=14,
    )
    assert killed_by_exp.status == "KILL"
    assert "experiment_killed" in killed_by_exp.reasons

    # days_live >= 30 and override_rate > 35% -> KILL even with paid orders
    killed_by_override = classify_app_health(
        AppFinopsInput(
            app_id="broken-ai",
            paid_orders_count=12,
            net_revenue_usd=150.0,
            payment_fee_usd=1.0,
            ai_cost_usd=10.0,
            tool_completions=100,
            ai_accepted=60,
            ai_overridden=40,  # 40% > 35%
            share_exports=5,
            tfvc_median_sec=50.0,
        ),
        experiment=None,
        days_live=30,
    )
    assert killed_by_override.status == "KILL"
    assert "unresolved_high_override_rate_30d" in killed_by_override.reasons


def test_classify_app_health_rearchitect_margin_and_override_triggers():
    # Margin < 60% with >= 30 completions -> RE-ARCHITECT
    low_margin = classify_app_health(
        AppFinopsInput(
            app_id="expensive-ai",
            paid_orders_count=12,
            net_revenue_usd=100.0,
            payment_fee_usd=7.40,
            ai_cost_usd=35.0,  # net margin = 57.6% < 60%
            tool_completions=80,
            ai_accepted=70,
            ai_overridden=5,
            share_exports=10,
            tfvc_median_sec=28.0,
        ),
        experiment=_make_experiment(status="go"),
        days_live=20,
    )
    assert low_margin.status == "RE-ARCHITECT"
    assert low_margin.gross_margin_pct == 57.6

    # Override > 25% with >= 30 completions -> RE-ARCHITECT
    high_override = classify_app_health(
        AppFinopsInput(
            app_id="noisy-prompt",
            paid_orders_count=15,
            net_revenue_usd=200.0,
            payment_fee_usd=1.0,
            ai_cost_usd=10.0,
            tool_completions=50,
            ai_accepted=70,
            ai_overridden=30,  # 30% > 25%
            share_exports=10,
            tfvc_median_sec=25.0,
        ),
        experiment=_make_experiment(status="go"),
        days_live=20,
    )
    assert high_override.status == "RE-ARCHITECT"
    assert high_override.override_rate_pct == 30.0

    # Zero revenue + > $5 AI cost, but < 30 completions -> VALIDATING (not enough completions)
    early_spend = classify_app_health(
        AppFinopsInput(
            app_id="early-beta",
            paid_orders_count=0,
            net_revenue_usd=0.0,
            payment_fee_usd=0.0,
            ai_cost_usd=6.0,
            tool_completions=20,
            ai_accepted=10,
            ai_overridden=1,
            share_exports=2,
            tfvc_median_sec=40.0,
        ),
        experiment=None,
        days_live=5,
    )
    assert early_spend.status == "VALIDATING"


def test_classify_app_health_validating_when_experiment_pending_and_scale_when_go():
    strong_metrics = AppFinopsInput(
        app_id="tarot-calm",
        paid_orders_count=14,
        net_revenue_usd=140.0,
        payment_fee_usd=0.70,
        ai_cost_usd=14.0,
        tool_completions=100,
        ai_accepted=90,
        ai_overridden=10,  # 10%
        share_exports=25,
        tfvc_median_sec=33.5,
    )

    pending = classify_app_health(
        strong_metrics,
        experiment=_make_experiment(status="validating"),
        days_live=10,
    )
    assert pending.status == "VALIDATING"

    promoted = classify_app_health(
        strong_metrics,
        experiment=_make_experiment(status="go"),
        days_live=10,
        config={"source": "spec_caller"},
    )
    assert promoted.status == "SCALE"


def test_exact_formulas_zero_denominators_and_to_snapshot_doc():
    # All-zero inputs must never raise ZeroDivisionError
    zeros = classify_app_health(
        AppFinopsInput(app_id="brand-new", unique_visitors=0),
        experiment=None,
        days_live=1,
    )
    assert zeros.status == "VALIDATING"
    assert zeros.gross_margin_pct == 0.0
    assert zeros.override_rate_pct == 0.0
    assert zeros.share_rate_pct == 0.0
    assert zeros.cpao_usd == 0.0
    assert zeros.tfvc_median_sec == 0.0

    # Exact math with fixed_infra_usd
    decision = classify_app_health(
        AppFinopsInput(
            app_id="exact-math",
            unique_visitors=1000,
            paid_orders_count=20,
            net_revenue_usd=200.0,
            payment_fee_usd=10.0,
            ai_cost_usd=20.0,
            fixed_infra_usd=10.0,  # (200 - 10 - 20 - 10) / 200 = 80.0%
            tool_completions=100,
            ai_accepted=80,
            ai_overridden=20,  # 20 / 100 = 20.0% (not < 20% -> VALIDATING)
            share_exports=15,  # 15 / 100 = 15.0%
            tfvc_median_sec=41.25,
        ),
        experiment=None,
        days_live=15,
    )
    assert decision.gross_margin_pct == 80.0
    assert decision.override_rate_pct == 20.0
    assert decision.share_rate_pct == 15.0
    assert decision.cpao_usd == 0.25  # 20 / 80
    assert decision.tfvc_median_sec == 41.25
    # override_rate == 0.20 is NOT strictly < 0.20 -> VALIDATING
    assert decision.status == "VALIDATING"

    snap = decision.to_snapshot_doc()
    assert isinstance(snap, FinopsSnapshotDoc)
    assert snap.app_id == "exact-math"
    assert snap.status == "VALIDATING"
    assert snap.gross_margin_pct == 80.0
    assert snap.override_rate_pct == 20.0
    assert snap.share_rate_pct == 15.0
    assert snap.cpao_usd == 0.25
    assert snap.tfvc_median_sec == 41.25
    assert snap.net_revenue_usd == 200.0
    assert snap.ai_cost_usd == 20.0
    assert snap.paid_orders_count == 20


@pytest.mark.asyncio
async def test_posthog_client_metrics_and_15m_anomalies_offline():
    requests_seen: list[tuple[str, str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        requests_seen.append((request.method, str(request.url), body))
        hogql = body["query"]["query"]
        if "INTERVAL 15 MINUTE" in hogql:
            return httpx.Response(
                200,
                json={
                    "columns": ["distinct_id", "ip_hash", "spend_usd"],
                    "results": [
                        ["anon-abuser-1", "ip_abc123", 0.78],
                        ["anon-normal-2", "ip_def456", 0.12],
                    ],
                },
            )
        if "INTERVAL 1 HOUR" in hogql:
            return httpx.Response(
                200,
                json={
                    "columns": ["app_hourly_cost_usd"],
                    "results": [[12.45]],
                },
            )
        return httpx.Response(
            200,
            json={
                "columns": [
                    "unique_visitors",
                    "tool_starts",
                    "tool_completions",
                    "tfvc_median_sec",
                    "ai_accepted",
                    "ai_overridden",
                    "share_exports",
                    "ai_cost_usd",
                    "ai_generations_count",
                ],
                "results": [[850, 320, 210, 38.4, 175, 25, 42, 11.25, 240]],
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http_client:
        client = PostHogFinopsClient(
            host="https://us.posthog.com",
            project_id="proj-42",
            api_key="phx_secret_token_do_not_leak",
            http_client=http_client,
        )
        metrics = await client.fetch_app_metrics("tarot-calm", window_days=14)
        anomalies = await client.fetch_15m_anomalies(
            "tarot-calm", user_threshold_usd=0.50, app_threshold_usd=10.0
        )

    assert metrics["status"] == "ok"
    assert metrics["configured"] is True
    assert metrics["unique_visitors"] == 850
    assert metrics["tool_completions"] == 210
    assert metrics["tfvc_median_sec"] == 38.4
    assert metrics["ai_accepted"] == 175
    assert metrics["ai_overridden"] == 25
    assert metrics["share_exports"] == 42
    assert metrics["ai_cost_usd"] == 11.25
    assert metrics["ai_generations_count"] == 240

    assert anomalies["status"] == "ok"
    assert anomalies["breached"] is True
    assert anomalies["app_hourly_cost_usd"] == 12.45
    assert len(anomalies["anomalies"]) == 2
    assert anomalies["anomalies"][0]["type"] == "user_15m_spend"
    assert anomalies["anomalies"][0]["distinct_id"] == "anon-abuser-1"
    assert anomalies["anomalies"][1]["type"] == "app_1h_spend"

    assert len(requests_seen) == 3
    for method, url, _ in requests_seen:
        assert method == "POST"
        assert url == "https://us.posthog.com/api/projects/proj-42/query/"


@pytest.mark.asyncio
async def test_posthog_client_unconfigured_injection_guard_and_no_secret_leak(caplog):
    # Unconfigured mode: zero network calls
    def fail_transport(request: httpx.Request) -> httpx.Response:
        raise AssertionError("No network call should be made when unconfigured")

    async with httpx.AsyncClient(transport=httpx.MockTransport(fail_transport)) as http_client:
        unconf = PostHogFinopsClient(
            host=None, project_id=None, api_key=None, http_client=http_client
        )
        assert unconf.configured is False
        res = await unconf.fetch_app_metrics("tarot-calm")
        anom = await unconf.fetch_15m_anomalies("tarot-calm")
        assert res == {"status": "unconfigured", "configured": False, "app_id": "tarot-calm"}
        assert anom["status"] == "unconfigured"
        assert anom["configured"] is False
        assert anom["breached"] is False

    # HogQL injection guard
    with pytest.raises(ValueError):
        await unconf.fetch_app_metrics("tarot'; DROP TABLE events; --")

    # HTTP error: no secret leakage in logs, return dict, or repr
    secret = "phx_super_secret_key_99999"

    def err_transport(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text=f"Upstream error with {secret}")

    async with httpx.AsyncClient(transport=httpx.MockTransport(err_transport)) as http_client:
        client = PostHogFinopsClient(
            host="https://app.posthog.com",
            project_id="123",
            api_key=secret,
            http_client=http_client,
        )
        assert secret not in repr(client)
        with caplog.at_level(logging.WARNING):
            err_res = await client.fetch_app_metrics("tarot-calm")

    assert err_res["status"] == "error"
    assert err_res["configured"] is True
    assert secret not in json.dumps(err_res)
    assert secret not in caplog.text


@pytest.mark.asyncio
async def test_supabase_client_revenue_aggregation_and_fee_fallback():
    seen_requests: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((request.method, str(request.url)))
        assert request.headers["apikey"] == "sb_readonly_test_key"
        assert request.headers["Authorization"] == "Bearer sb_readonly_test_key"
        return httpx.Response(
            200,
            json=[
                {
                    "day": "2026-12-10",
                    "app_id": "tarot-calm",
                    "rail": "payos",
                    "paid_orders_count": 10,
                    "gross_usd": 100.0,
                    "refund_usd": 0.0,
                    "net_usd": 100.0,
                    # No explicit payment_fee_usd -> fallback to payos 0.5% = 0.50
                },
                {
                    "day": "2026-12-11",
                    "app_id": "tarot-calm",
                    "rail": "paypal",
                    "paid_orders_count": 5,
                    "gross_usd": 50.0,
                    "refund_usd": 5.0,
                    "net_usd": 45.0,
                    "payment_fee_usd": 3.50,  # Explicit fee respected verbatim
                },
            ],
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http_client:
        client = SupabaseFinopsClient(
            url="https://demo.supabase.co/",
            readonly_key="sb_readonly_test_key",
            http_client=http_client,
        )
        summary = await client.fetch_revenue_summary("tarot-calm", window_days=14)

    assert len(seen_requests) == 1
    method, url = seen_requests[0]
    assert method == "GET"
    assert "/rest/v1/studio_finops_daily" in url
    assert "app_id=eq.tarot-calm" in url
    assert "day=gte." in url

    assert summary["status"] == "ok"
    assert summary["configured"] is True
    assert summary["paid_orders_count"] == 15
    assert summary["gross_usd"] == 150.0
    assert summary["refund_usd"] == 5.0
    assert summary["net_usd"] == 145.0
    assert summary["payment_fee_usd"] == 4.0  # 0.50 fallback + 3.50 explicit


@pytest.mark.asyncio
async def test_supabase_client_unconfigured_and_no_secret_leak(caplog):
    def fail_transport(request: httpx.Request) -> httpx.Response:
        raise AssertionError("No network call should be made when unconfigured")

    async with httpx.AsyncClient(transport=httpx.MockTransport(fail_transport)) as http_client:
        unconf = SupabaseFinopsClient(url=None, readonly_key=None, http_client=http_client)
        assert unconf.configured is False
        res = await unconf.fetch_revenue_summary("tarot-calm")
        assert res == {"status": "unconfigured", "configured": False, "app_id": "tarot-calm"}

    secret = "sb_secret_readonly_token_99999"

    def err_transport(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text=f"DB unavailable {secret}")

    async with httpx.AsyncClient(transport=httpx.MockTransport(err_transport)) as http_client:
        client = SupabaseFinopsClient(
            url="https://demo.supabase.co",
            readonly_key=secret,
            http_client=http_client,
        )
        assert secret not in repr(client)
        with caplog.at_level(logging.WARNING):
            err_res = await client.fetch_revenue_summary("tarot-calm")

    assert err_res["status"] == "error"
    assert err_res["configured"] is True
    assert secret not in json.dumps(err_res)
    assert secret not in caplog.text


def test_classify_app_health_revenue_unavailable_does_not_false_kill_or_rearchitect():
    # PostHog-only mode (revenue_available=False): 35-day app with $0 revenue & $12 AI cost
    # must NOT be falsely KILLed or RE-ARCHITECTed due to missing billing telemetry.
    posthog_only = classify_app_health(
        AppFinopsInput(
            app_id="posthog-only-app",
            paid_orders_count=0,
            net_revenue_usd=0.0,
            ai_cost_usd=12.0,
            tool_completions=80,
            ai_accepted=72,
            ai_overridden=8,  # 10% override
            share_exports=12,
            tfvc_median_sec=24.0,
        ),
        experiment=None,
        days_live=35,
        revenue_available=False,
    )
    assert posthog_only.status == "VALIDATING"
    assert "no_paid_orders_after_30d" not in posthog_only.reasons
    assert "zero_revenue_high_ai_cost" not in posthog_only.reasons

    # Non-revenue rules STILL fire cleanly when revenue_available=False:
    # 1) Linked experiment kill -> KILL
    exp_killed = classify_app_health(
        AppFinopsInput(app_id="posthog-only-app", tool_completions=50),
        experiment=_make_experiment(status="kill"),
        days_live=10,
        revenue_available=False,
    )
    assert exp_killed.status == "KILL"
    assert "experiment_killed" in exp_killed.reasons

    # 2) PostHog override_rate > 35% after 30d -> KILL
    high_override_kill = classify_app_health(
        AppFinopsInput(
            app_id="posthog-only-app",
            tool_completions=60,
            ai_accepted=60,
            ai_overridden=40,  # 40% > 35%
        ),
        experiment=None,
        days_live=35,
        revenue_available=False,
    )
    assert high_override_kill.status == "KILL"
    assert "unresolved_high_override_rate_30d" in high_override_kill.reasons

    # 3) PostHog override_rate > 25% with >= 30 completions -> RE-ARCHITECT
    high_override_rearch = classify_app_health(
        AppFinopsInput(
            app_id="posthog-only-app",
            tool_completions=50,
            ai_accepted=70,
            ai_overridden=30,  # 30% > 25%
        ),
        experiment=None,
        days_live=15,
        revenue_available=False,
    )
    assert high_override_rearch.status == "RE-ARCHITECT"
    assert "override_rate_above_25pct" in high_override_rearch.reasons

