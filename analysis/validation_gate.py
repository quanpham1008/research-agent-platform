"""Deterministic 14-day Validation Gate evaluator (B2B/B2C benchmarks & Vague Curiosity Trap)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from persistence.models.studio_governance import ValidationExperimentDoc

DecisionStatus = Literal["validating", "go", "kill"]

# Spec Section 3.2 exact benchmark thresholds
VAGUE_CURIOSITY_MIN_CTR = 0.10
VAGUE_CURIOSITY_MAX_INTENT = 0.01

B2B_MIN_CTR = 0.08
B2B_MIN_INTENT = 0.03
B2B_MIN_PRESELL_RATE = 0.015
B2B_MIN_PAID_ORDERS = 3

B2C_MIN_CTR = 0.15
B2C_MIN_INTENT = 0.06
B2C_MIN_PRESELL_RATE = 0.01
B2C_MIN_PAID_ORDERS = 5


class ValidationDecision(BaseModel):
    """Structured output of a 14-day validation gate evaluation."""

    status: DecisionStatus
    ctr: float
    intent_rate: float
    presell_rate: float
    reasons: list[str] = Field(default_factory=list)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def evaluate_validation_experiment(
    exp: ValidationExperimentDoc,
    *,
    now: datetime,
    min_visitors: int = 500,
) -> ValidationDecision:
    """Evaluate a 14-day validation experiment against B2B/B2C benchmarks.

    Priority order (Spec Section 3.2):
    1. Insufficient sample (< min_visitors) -> validating
    2. Vague Curiosity Trap (CTR >= 10% and intent < 1%) -> immediate kill
    3. Segment GO benchmarks met -> go
    4. Window expired (elapsed_days >= window_days) -> kill with unmet metric reasons
    5. Otherwise (still inside window) -> validating
    """
    if exp.unique_visitors <= 0:
        ctr = 0.0
        intent_rate = 0.0
        presell_rate = 0.0
    else:
        ctr = exp.cta_clicks / exp.unique_visitors
        intent_rate = exp.intent_conversions / exp.unique_visitors
        presell_rate = exp.paid_orders / exp.unique_visitors

    elapsed_days = (_ensure_utc(now) - _ensure_utc(exp.started_at)).days

    # 1. Insufficient sample size
    if exp.unique_visitors < min_visitors:
        reason = (
            "insufficient_sample"
            if elapsed_days < exp.window_days
            else "insufficient_sample_after_window"
        )
        return ValidationDecision(
            status="validating",
            ctr=ctr,
            intent_rate=intent_rate,
            presell_rate=presell_rate,
            reasons=[reason],
        )

    # 2. Hard Kill — Vague Curiosity Trap
    if ctr >= VAGUE_CURIOSITY_MIN_CTR and intent_rate < VAGUE_CURIOSITY_MAX_INTENT:
        return ValidationDecision(
            status="kill",
            ctr=ctr,
            intent_rate=intent_rate,
            presell_rate=presell_rate,
            reasons=["vague_curiosity_trap"],
        )

    # 3. Segment GO benchmarks
    if exp.segment == "b2b":
        ctr_ok = ctr >= B2B_MIN_CTR
        intent_ok = intent_rate >= B2B_MIN_INTENT
        presell_ok = (
            presell_rate >= B2B_MIN_PRESELL_RATE
            or exp.paid_orders >= B2B_MIN_PAID_ORDERS
        )
    elif exp.segment == "b2c":
        ctr_ok = ctr >= B2C_MIN_CTR
        intent_ok = intent_rate >= B2C_MIN_INTENT
        presell_ok = (
            presell_rate >= B2C_MIN_PRESELL_RATE
            or exp.paid_orders >= B2C_MIN_PAID_ORDERS
        )
    else:
        raise ValueError(f"Unsupported experiment segment: {exp.segment!r}")

    if ctr_ok and intent_ok and presell_ok:
        return ValidationDecision(
            status="go",
            ctr=ctr,
            intent_rate=intent_rate,
            presell_rate=presell_rate,
            reasons=[f"{exp.segment}_benchmarks_met"],
        )

    unmet_reasons: list[str] = []
    if not ctr_ok:
        unmet_reasons.append("ctr_below_threshold")
    if not intent_ok:
        unmet_reasons.append("intent_rate_below_threshold")
    if not presell_ok:
        unmet_reasons.append("presell_below_threshold")

    # 4. Window expiry kill
    if elapsed_days >= exp.window_days:
        return ValidationDecision(
            status="kill",
            ctr=ctr,
            intent_rate=intent_rate,
            presell_rate=presell_rate,
            reasons=["window_expired", *unmet_reasons],
        )

    # 5. Still within validation window
    return ValidationDecision(
        status="validating",
        ctr=ctr,
        intent_rate=intent_rate,
        presell_rate=presell_rate,
        reasons=["in_window_pending_benchmarks", *unmet_reasons],
    )
