"""Pillar 6 FinOps evaluator — rail fee estimation, unit-economics & 4-state Kill/Scale classifier."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from persistence.models.documents import utcnow
from persistence.models.studio_governance import (
    FinopsSnapshotDoc,
    FinopsStatus,
    ValidationExperimentDoc,
)

# Spec Section 5.2 exact thresholds
KILL_MIN_DAYS_LIVE = 30
KILL_MAX_OVERRIDE_RATE = 0.35

REARCHITECT_MIN_COMPLETIONS = 30
REARCHITECT_MIN_GROSS_MARGIN = 0.60
REARCHITECT_MAX_OVERRIDE_RATE = 0.25
REARCHITECT_ZERO_REV_MAX_AI_COST_USD = 5.0

SCALE_MIN_PAID_ORDERS = 10
SCALE_MIN_GROSS_MARGIN = 0.65
SCALE_MAX_OVERRIDE_RATE = 0.20

_APP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


def validate_app_id(app_id: str) -> str:
    """Validate an app_id against a strict allowlist to prevent query/param injection."""
    if not isinstance(app_id, str):
        raise ValueError("app_id must be a string")
    cleaned = app_id.strip()
    if not cleaned or not _APP_ID_RE.match(cleaned):
        raise ValueError(f"Invalid app_id: {app_id!r}")
    return cleaned


def estimate_rail_fee_usd(rail: str, gross_usd: float, paid_orders: int) -> float:
    """Estimate payment rail fee in USD when an explicit fee column is not provided.

    Spec Section 5.2 rates:
    - sepay / payos: 0.5% of gross
    - paypal: 4.4% of gross + $0.30 per paid order
    - app_store / google_play: 15% (Small Business tier)
    """
    gross = max(0.0, float(gross_usd))
    orders = max(0, int(paid_orders))
    normalized = (rail or "").strip().lower()

    if normalized in {"sepay", "payos"}:
        return 0.005 * gross
    if normalized == "paypal":
        return 0.044 * gross + 0.30 * orders
    if normalized in {"app_store", "google_play"}:
        return 0.15 * gross
    return 0.0


class AppFinopsInput(BaseModel):
    """Combined PostHog + Supabase FinOps input for a single app window."""

    app_id: str
    paid_orders_count: int = 0
    net_revenue_usd: float = 0.0
    payment_fee_usd: float = 0.0
    ai_cost_usd: float = 0.0
    fixed_infra_usd: float = 0.0
    unique_visitors: int = 0
    tool_starts: int = 0
    tool_completions: int = 0
    ai_accepted: int = 0
    ai_overridden: int = 0
    share_exports: int = 0
    tfvc_median_sec: float = 0.0


class FinopsDecision(BaseModel):
    """Deterministic 4-state Kill/Scale evaluation result."""

    app_id: str
    status: FinopsStatus
    gross_margin_pct: float
    override_rate_pct: float
    share_rate_pct: float
    tfvc_median_sec: float
    cpao_usd: float
    net_revenue_usd: float
    ai_cost_usd: float
    paid_orders_count: int
    reasons: list[str] = Field(default_factory=list)
    evaluated_at: datetime = Field(default_factory=utcnow)

    def to_snapshot_doc(self) -> FinopsSnapshotDoc:
        """Convert this decision into a persistence-ready FinopsSnapshotDoc."""
        return FinopsSnapshotDoc(
            app_id=self.app_id,
            status=self.status,
            gross_margin_pct=self.gross_margin_pct,
            override_rate_pct=self.override_rate_pct,
            share_rate_pct=self.share_rate_pct,
            tfvc_median_sec=self.tfvc_median_sec,
            cpao_usd=self.cpao_usd,
            net_revenue_usd=self.net_revenue_usd,
            ai_cost_usd=self.ai_cost_usd,
            paid_orders_count=self.paid_orders_count,
            reasons=list(self.reasons),
            evaluated_at=self.evaluated_at,
        )


def classify_app_health(
    metrics: AppFinopsInput,
    experiment: ValidationExperimentDoc | None = None,
    *,
    days_live: int = 0,
    config: Any | None = None,
    revenue_available: bool = True,
) -> FinopsDecision:
    """Classify an app into KILL, RE-ARCHITECT, SCALE, or VALIDATING.

    Strict priority order (Spec Section 5.2):
    1. KILL: linked experiment status == "kill", OR (revenue_available and days_live >= 30 and paid_orders == 0),
       OR (days_live >= 30 and override_rate > 0.35).
    2. RE-ARCHITECT: tool_completions >= 30 AND ((revenue_available and net_revenue > 0 and gross_margin < 0.60)
       OR override_rate > 0.25 OR (revenue_available and net_revenue <= 0 and ai_cost_usd > 5.0)).
    3. SCALE: revenue_available AND (experiment is None or experiment.status == "go") AND paid_orders >= 10
       AND gross_margin >= 0.65 AND override_rate < 0.20.
    4. VALIDATING: default.
    """
    _ = config  # Accepted for Spec signature compatibility.

    override_rate = metrics.ai_overridden / max(1, metrics.ai_accepted + metrics.ai_overridden)
    override_rate_pct = round(override_rate * 100.0, 2)

    share_rate = metrics.share_exports / max(1, metrics.tool_completions)
    share_rate_pct = round(share_rate * 100.0, 2)

    cpao_usd = (
        round(metrics.ai_cost_usd / max(1, metrics.ai_accepted), 4)
        if metrics.ai_cost_usd > 0
        else 0.0
    )

    if not revenue_available:
        gross_margin = 0.0
    elif metrics.net_revenue_usd > 0:
        gross_margin = (
            metrics.net_revenue_usd
            - metrics.payment_fee_usd
            - metrics.ai_cost_usd
            - metrics.fixed_infra_usd
        ) / metrics.net_revenue_usd
    else:
        gross_margin = -1.0 if metrics.ai_cost_usd > 0 else 0.0
    gross_margin_pct = round(gross_margin * 100.0, 2)

    def _build(status: FinopsStatus, reasons: list[str]) -> FinopsDecision:
        return FinopsDecision(
            app_id=metrics.app_id,
            status=status,
            gross_margin_pct=gross_margin_pct,
            override_rate_pct=override_rate_pct,
            share_rate_pct=share_rate_pct,
            tfvc_median_sec=round(float(metrics.tfvc_median_sec), 2),
            cpao_usd=cpao_usd,
            net_revenue_usd=round(float(metrics.net_revenue_usd), 4),
            ai_cost_usd=round(float(metrics.ai_cost_usd), 4),
            paid_orders_count=int(metrics.paid_orders_count),
            reasons=reasons,
        )

    # 1. KILL (highest priority)
    kill_reasons: list[str] = []
    if experiment is not None and experiment.status == "kill":
        kill_reasons.append("experiment_killed")
    if revenue_available and days_live >= KILL_MIN_DAYS_LIVE and metrics.paid_orders_count == 0:
        kill_reasons.append("no_paid_orders_after_30d")
    if days_live >= KILL_MIN_DAYS_LIVE and override_rate > KILL_MAX_OVERRIDE_RATE:
        kill_reasons.append("unresolved_high_override_rate_30d")
    if kill_reasons:
        return _build("KILL", kill_reasons)

    # 2. RE-ARCHITECT
    if metrics.tool_completions >= REARCHITECT_MIN_COMPLETIONS:
        rearch_reasons: list[str] = []
        if revenue_available and metrics.net_revenue_usd > 0 and gross_margin < REARCHITECT_MIN_GROSS_MARGIN:
            rearch_reasons.append("gross_margin_below_60pct")
        if override_rate > REARCHITECT_MAX_OVERRIDE_RATE:
            rearch_reasons.append("override_rate_above_25pct")
        if (
            revenue_available
            and metrics.net_revenue_usd <= 0
            and metrics.ai_cost_usd > REARCHITECT_ZERO_REV_MAX_AI_COST_USD
        ):
            rearch_reasons.append("zero_revenue_high_ai_cost")
        if rearch_reasons:
            return _build("RE-ARCHITECT", rearch_reasons)

    # 3. SCALE
    experiment_cleared = experiment is None or experiment.status == "go"
    if (
        revenue_available
        and experiment_cleared
        and metrics.paid_orders_count >= SCALE_MIN_PAID_ORDERS
        and gross_margin >= SCALE_MIN_GROSS_MARGIN
        and override_rate < SCALE_MAX_OVERRIDE_RATE
    ):
        return _build("SCALE", ["scale_thresholds_met"])

    # 4. VALIDATING (default)
    val_reasons: list[str] = []
    if not experiment_cleared:
        val_reasons.append("experiment_still_validating")
    if not revenue_available:
        val_reasons.append("revenue_telemetry_unconfigured")
    else:
        if metrics.paid_orders_count < SCALE_MIN_PAID_ORDERS:
            val_reasons.append("paid_orders_below_10")
        if gross_margin < SCALE_MIN_GROSS_MARGIN:
            val_reasons.append("gross_margin_below_65pct")
    if override_rate >= SCALE_MAX_OVERRIDE_RATE:
        val_reasons.append("override_rate_not_below_20pct")
    return _build("VALIDATING", val_reasons or ["collecting_initial_signal"])
