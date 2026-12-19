"""REST API for Studio Governance: 14-Day Validation Experiments, Postmortems & FinOps."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, Field, field_validator

from analysis.validation_gate import evaluate_validation_experiment
from app.config.settings import Settings, get_settings
from collection.alerts import (
    dispatch_validation_decision_alert,
    evaluate_and_dispatch_finops_alerts,
)
from governance.finops_evaluator import (
    AppFinopsInput,
    classify_app_health,
    validate_app_id,
)
from governance.posthog_client import PostHogFinopsClient
from governance.supabase_finops_client import SupabaseFinopsClient
from persistence.governance_repository import GovernanceRepository
from persistence.models.documents import utcnow
from persistence.models.studio_governance import (
    ExperimentMarket,
    ExperimentSegment,
    ExperimentStatus,
    FinopsSnapshotDoc,
    PostmortemOutcome,
    StudioPostmortemDoc,
    ValidationExperimentDoc,
)
from persistence.mongo import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/governance", tags=["governance"])


class ExperimentUpsertRequest(BaseModel):
    experiment_id: str = Field(..., min_length=1, max_length=128)
    app_id: str = Field(..., min_length=1, max_length=128)
    watch_slug: str = Field(..., min_length=1, max_length=128)
    cluster_slug: str = Field(..., min_length=1, max_length=128)
    segment: ExperimentSegment
    market: ExperimentMarket = "vn"
    started_at: datetime | None = None
    window_days: int = Field(default=14, ge=1, le=90)
    unique_visitors: int = Field(default=0, ge=0)
    cta_clicks: int = Field(default=0, ge=0)
    intent_conversions: int = Field(default=0, ge=0)
    paid_orders: int = Field(default=0, ge=0)
    revenue_usd: float = Field(default=0.0, ge=0.0)
    status: ExperimentStatus = "validating"
    decision_reasons: list[str] = Field(default_factory=list)

    @field_validator("app_id")
    @classmethod
    def _check_app_id(cls, value: str) -> str:
        return validate_app_id(value)


class PostmortemCreateRequest(BaseModel):
    app_id: str = Field(..., min_length=1, max_length=128)
    experiment_id: str | None = Field(default=None, max_length=128)
    watch_slug: str = Field(..., min_length=1, max_length=128)
    cluster_slug: str = Field(..., min_length=1, max_length=128)
    outcome: PostmortemOutcome
    primary_failure_or_win_reason: str = Field(..., min_length=1, max_length=2000)
    lessons: list[str] = Field(default_factory=list)
    features_snapshot: dict[str, float] = Field(default_factory=dict)

    @field_validator("app_id")
    @classmethod
    def _check_app_id(cls, value: str) -> str:
        return validate_app_id(value)


class FinopsEvaluateRequest(BaseModel):
    app_ids: list[str] | None = None
    window_days: int = Field(default=14, ge=1, le=90)
    days_live: int = Field(default=0, ge=0)
    metrics: AppFinopsInput | None = None
    experiment_id: str | None = None
    dispatch_alerts: bool = True


def get_governance_settings() -> Settings:
    return get_settings()


def get_governance_db(
    settings: Annotated[Settings, Depends(get_governance_settings)],
) -> AsyncIOMotorDatabase:
    return get_db(settings)


def get_governance_repo(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_governance_db)],
) -> GovernanceRepository:
    return GovernanceRepository(db)


def _build_clients(settings: Settings) -> tuple[PostHogFinopsClient, SupabaseFinopsClient]:
    ph = PostHogFinopsClient(
        host=settings.posthog_host,
        project_id=settings.posthog_project_id,
        api_key=settings.posthog_personal_api_key,
    )
    sb = SupabaseFinopsClient(
        url=settings.supabase_url,
        readonly_key=settings.supabase_readonly_key,
    )
    return ph, sb


def _elapsed_days(started_at: datetime, now: datetime) -> int:
    start = started_at.replace(tzinfo=timezone.utc) if started_at.tzinfo is None else started_at.astimezone(timezone.utc)
    cur = now.replace(tzinfo=timezone.utc) if now.tzinfo is None else now.astimezone(timezone.utc)
    return max(0, (cur - start).days)


# ---------------------------------------------------------------------------
# 14-Day Validation Experiments
# ---------------------------------------------------------------------------


@router.post("/experiments")
async def upsert_experiment(
    body: ExperimentUpsertRequest,
    repo: Annotated[GovernanceRepository, Depends(get_governance_repo)],
) -> dict[str, Any]:
    doc = ValidationExperimentDoc(
        experiment_id=body.experiment_id.strip(),
        app_id=body.app_id,
        watch_slug=body.watch_slug.strip(),
        cluster_slug=body.cluster_slug.strip(),
        segment=body.segment,
        market=body.market,
        started_at=body.started_at or utcnow(),
        window_days=body.window_days,
        unique_visitors=body.unique_visitors,
        cta_clicks=body.cta_clicks,
        intent_conversions=body.intent_conversions,
        paid_orders=body.paid_orders,
        revenue_usd=body.revenue_usd,
        status=body.status,
        decision_reasons=list(body.decision_reasons),
    )
    saved = await repo.upsert_experiment(doc)
    return saved.model_dump(by_alias=True, mode="json")


@router.get("/experiments")
async def list_experiments(
    repo: Annotated[GovernanceRepository, Depends(get_governance_repo)],
    status: ExperimentStatus | None = Query(default=None),
    app_id: str | None = Query(default=None),
    watch_slug: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict[str, Any]]:
    items = await repo.list_experiments(
        status=status,
        app_id=app_id,
        watch_slug=watch_slug,
        limit=limit,
    )
    return [e.model_dump(by_alias=True, mode="json") for e in items]


@router.post("/experiments/{experiment_id}/evaluate")
async def evaluate_experiment(
    experiment_id: str,
    repo: Annotated[GovernanceRepository, Depends(get_governance_repo)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_governance_db)],
    settings: Annotated[Settings, Depends(get_governance_settings)],
    min_visitors: int = Query(default=500, ge=1),
) -> dict[str, Any]:
    exp = await repo.get_experiment(experiment_id)
    if exp is None:
        raise HTTPException(
            status_code=404,
            detail=f"Experiment '{experiment_id}' not found",
        )

    now = utcnow()
    decision = evaluate_validation_experiment(exp, now=now, min_visitors=min_visitors)
    exp.status = decision.status
    exp.decision_reasons = list(decision.reasons)
    exp.evaluated_at = now
    saved = await repo.upsert_experiment(exp)

    if decision.status in ("go", "kill") and db is not None and hasattr(db, "alerts"):
        try:
            await dispatch_validation_decision_alert(
                settings, db, saved, decision, now=now
            )
        except Exception as exc:
            logger.warning(
                "Validation decision alert dispatch failed for %s (%s)",
                experiment_id,
                type(exc).__name__,
            )

    return {
        "experiment": saved.model_dump(by_alias=True, mode="json"),
        "decision": decision.model_dump(mode="json"),
    }


# ---------------------------------------------------------------------------
# Studio Postmortems
# ---------------------------------------------------------------------------


@router.post("/postmortems")
async def create_postmortem(
    body: PostmortemCreateRequest,
    repo: Annotated[GovernanceRepository, Depends(get_governance_repo)],
) -> dict[str, Any]:
    doc = StudioPostmortemDoc(
        app_id=body.app_id,
        experiment_id=body.experiment_id.strip() if body.experiment_id else None,
        watch_slug=body.watch_slug.strip(),
        cluster_slug=body.cluster_slug.strip(),
        outcome=body.outcome,
        primary_failure_or_win_reason=body.primary_failure_or_win_reason.strip(),
        lessons=[l.strip() for l in body.lessons if l.strip()],
        features_snapshot=dict(body.features_snapshot),
    )
    saved = await repo.insert_postmortem(doc)
    return saved.model_dump(by_alias=True, mode="json")


@router.get("/postmortems")
async def list_postmortems(
    repo: Annotated[GovernanceRepository, Depends(get_governance_repo)],
    app_id: str | None = Query(default=None),
    outcome: PostmortemOutcome | None = Query(default=None),
    watch_slug: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
) -> list[dict[str, Any]]:
    items = await repo.list_postmortems(
        app_id=app_id,
        outcome=outcome,
        watch_slug=watch_slug,
        limit=limit,
    )
    return [p.model_dump(by_alias=True, mode="json") for p in items]


# ---------------------------------------------------------------------------
# Portfolio FinOps Snapshots & Evaluation
# ---------------------------------------------------------------------------


@router.get("/finops")
async def get_finops_portfolio(
    repo: Annotated[GovernanceRepository, Depends(get_governance_repo)],
    settings: Annotated[Settings, Depends(get_governance_settings)],
    limit: int = Query(default=20, ge=1, le=200),
) -> dict[str, Any]:
    ph_client, sb_client = _build_clients(settings)
    snapshots = await repo.list_latest_finops_snapshots(limit=limit)
    return {
        "configured": bool(ph_client.configured or sb_client.configured),
        "posthog_configured": ph_client.configured,
        "supabase_configured": sb_client.configured,
        "snapshots": [s.model_dump(by_alias=True, mode="json") for s in snapshots],
    }


@router.post("/finops/evaluate")
async def evaluate_finops_portfolio(
    repo: Annotated[GovernanceRepository, Depends(get_governance_repo)],
    db: Annotated[AsyncIOMotorDatabase, Depends(get_governance_db)],
    settings: Annotated[Settings, Depends(get_governance_settings)],
    body: FinopsEvaluateRequest | None = Body(default=None),
) -> dict[str, Any]:
    req = body or FinopsEvaluateRequest()
    ph_client, sb_client = _build_clients(settings)
    now = utcnow()

    # Path A: Manual / offline metrics payload provided
    if req.metrics is not None:
        try:
            safe_app_id = validate_app_id(req.metrics.app_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        metrics = req.metrics.model_copy(update={"app_id": safe_app_id})
        exp: ValidationExperimentDoc | None = None
        if req.experiment_id:
            exp = await repo.get_experiment(req.experiment_id)
        else:
            exps = await repo.list_experiments(app_id=safe_app_id, limit=1)
            exp = exps[0] if exps else None

        days_live = req.days_live
        if days_live == 0 and exp is not None:
            days_live = _elapsed_days(exp.started_at, now)

        decision = classify_app_health(metrics, exp, days_live=days_live, config=settings)
        saved = await repo.save_finops_snapshot(decision.to_snapshot_doc())

        if req.dispatch_alerts and db is not None and hasattr(db, "alerts"):
            try:
                await evaluate_and_dispatch_finops_alerts(settings, db, [saved], now=now)
            except Exception as exc:
                logger.warning(
                    "FinOps alert dispatch failed for %s (%s)",
                    safe_app_id,
                    type(exc).__name__,
                )

        return {
            "status": "ok",
            "mode": "manual",
            "configured": True,
            "snapshot": saved.model_dump(by_alias=True, mode="json"),
            "decision": decision.model_dump(mode="json"),
            "snapshots": [saved.model_dump(by_alias=True, mode="json")],
        }

    # Path B: Neither PostHog nor Supabase configured -> graceful degradation
    if not ph_client.configured and not sb_client.configured:
        return {
            "status": "unconfigured",
            "configured": False,
            "posthog_configured": False,
            "supabase_configured": False,
            "snapshots": [],
        }

    # Path C: Live evaluation across target apps
    target_app_ids: list[str] = []
    if req.app_ids:
        for raw_id in req.app_ids:
            try:
                target_app_ids.append(validate_app_id(raw_id))
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
    else:
        exps_all = await repo.list_experiments(limit=200)
        snaps_all = await repo.list_latest_finops_snapshots(limit=200)
        seen_ids: set[str] = set()
        for item_id in [e.app_id for e in exps_all] + [s.app_id for s in snaps_all]:
            if item_id and item_id not in seen_ids:
                seen_ids.add(item_id)
                target_app_ids.append(item_id)

    saved_snapshots: list[FinopsSnapshotDoc] = []
    anomalies_list: list[dict[str, Any]] = []

    for app_id in target_app_ids:
        ph_metrics = (
            await ph_client.fetch_app_metrics(app_id, window_days=req.window_days)
            if ph_client.configured
            else {}
        )
        if ph_client.configured:
            anom = await ph_client.fetch_15m_anomalies(
                app_id,
                user_threshold_usd=settings.finops_anomaly_user_usd_15m,
                app_threshold_usd=settings.finops_anomaly_app_usd_1h,
            )
            anomalies_list.append(anom)

        sb_rev = (
            await sb_client.fetch_revenue_summary(app_id, window_days=req.window_days)
            if sb_client.configured
            else {}
        )

        finops_in = AppFinopsInput(
            app_id=app_id,
            paid_orders_count=int(sb_rev.get("paid_orders_count", 0)),
            net_revenue_usd=float(sb_rev.get("net_usd", 0.0)),
            payment_fee_usd=float(sb_rev.get("payment_fee_usd", 0.0)),
            ai_cost_usd=float(ph_metrics.get("ai_cost_usd", 0.0)),
            unique_visitors=int(ph_metrics.get("unique_visitors", 0)),
            tool_starts=int(ph_metrics.get("tool_starts", 0)),
            tool_completions=int(ph_metrics.get("tool_completions", 0)),
            ai_accepted=int(ph_metrics.get("ai_accepted", 0)),
            ai_overridden=int(ph_metrics.get("ai_overridden", 0)),
            share_exports=int(ph_metrics.get("share_exports", 0)),
            tfvc_median_sec=float(ph_metrics.get("tfvc_median_sec", 0.0)),
        )

        exps = await repo.list_experiments(app_id=app_id, limit=1)
        exp = exps[0] if exps else None
        days_live = req.days_live or (_elapsed_days(exp.started_at, now) if exp else 0)

        decision = classify_app_health(finops_in, exp, days_live=days_live, config=settings)
        saved = await repo.save_finops_snapshot(decision.to_snapshot_doc())
        saved_snapshots.append(saved)

    if req.dispatch_alerts and db is not None and hasattr(db, "alerts") and (saved_snapshots or anomalies_list):
        try:
            await evaluate_and_dispatch_finops_alerts(
                settings, db, saved_snapshots, anomalies_list, now=now
            )
        except Exception as exc:
            logger.warning(
                "FinOps live alert dispatch failed (%s)", type(exc).__name__
            )

    return {
        "status": "ok",
        "mode": "live",
        "configured": True,
        "posthog_configured": ph_client.configured,
        "supabase_configured": sb_client.configured,
        "snapshots": [s.model_dump(by_alias=True, mode="json") for s in saved_snapshots],
        "anomalies_breached": sum(1 for a in anomalies_list if a.get("breached")),
    }
