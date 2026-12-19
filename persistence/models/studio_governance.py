"""MongoDB document models for Studio Governance (14-Day Validation Gate, Postmortems & FinOps)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from persistence.models.documents import utcnow

ExperimentSegment = Literal["b2b", "b2c"]
ExperimentMarket = Literal["vn", "global"]
ExperimentStatus = Literal["validating", "go", "kill"]
PostmortemOutcome = Literal["scale", "kill", "pivot"]
FinopsStatus = Literal["VALIDATING", "SCALE", "RE-ARCHITECT", "KILL"]


class ValidationExperimentDoc(BaseModel):
    """validation_experiments collection — 14-day pre-build / launch validation gate."""

    id: str | None = Field(default=None, alias="_id")
    experiment_id: str
    app_id: str
    watch_slug: str
    cluster_slug: str
    segment: ExperimentSegment
    market: ExperimentMarket
    started_at: datetime = Field(default_factory=utcnow)
    window_days: int = 14
    unique_visitors: int = 0
    cta_clicks: int = 0
    intent_conversions: int = 0
    paid_orders: int = 0
    revenue_usd: float = 0.0
    status: ExperimentStatus = "validating"
    decision_reasons: list[str] = Field(default_factory=list)
    evaluated_at: datetime | None = None

    model_config = {"populate_by_name": True}


class StudioPostmortemDoc(BaseModel):
    """studio_postmortems collection — ground-truth launch outcomes for weight calibration."""

    id: str | None = Field(default=None, alias="_id")
    app_id: str
    experiment_id: str | None = None
    watch_slug: str
    cluster_slug: str
    outcome: PostmortemOutcome
    primary_failure_or_win_reason: str
    lessons: list[str] = Field(default_factory=list)
    features_snapshot: dict[str, float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class FinopsSnapshotDoc(BaseModel):
    """finops_snapshots collection — periodic per-app FinOps health evaluations."""

    id: str | None = Field(default=None, alias="_id")
    app_id: str
    status: FinopsStatus = "VALIDATING"
    gross_margin_pct: float = 0.0
    override_rate_pct: float = 0.0
    share_rate_pct: float = 0.0
    tfvc_median_sec: float = 0.0
    cpao_usd: float = 0.0
    net_revenue_usd: float = 0.0
    ai_cost_usd: float = 0.0
    paid_orders_count: int = 0
    reasons: list[str] = Field(default_factory=list)
    evaluated_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}
