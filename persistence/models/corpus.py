"""MongoDB document models for the continuous collection corpus."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from persistence.models.documents import utcnow

Market = Literal["vn", "us", "cn"]
ItemKind = Literal[
    "app_listing",
    "review",
    "video",
    "comment",
    "post",
    "issue",
    "page",
    "search_result",
]
JobType = Literal["collect", "analyze", "cleanup", "scout", "deep_dive"]
JobStatus = Literal["running", "done", "partial", "rate_limited", "failed"]


class WatchKeywords(BaseModel):
    vi: list[str] = Field(default_factory=list)
    en: list[str] = Field(default_factory=list)
    zh: list[str] = Field(default_factory=list)


class SeedApp(BaseModel):
    store: Literal["app_store", "google_play"]
    app_id: str
    country: str = "us"


class WatchDoc(BaseModel):
    """watches collection."""

    id: str | None = Field(default=None, alias="_id")
    slug: str
    name: str
    description: str = ""
    markets: list[Market] = Field(default_factory=lambda: ["vn", "us"])
    keywords: WatchKeywords = Field(default_factory=WatchKeywords)
    keywords_expanded: bool = False
    seed_apps: list[SeedApp] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    rss_feeds: list[str] = Field(default_factory=list)
    active: bool = True
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class ItemDoc(BaseModel):
    """items collection — shared corpus independent of individual runs."""

    id: str | None = Field(default=None, alias="_id")
    platform: str
    platform_item_id: str
    kind: ItemKind
    parent_id: str | None = None
    url: str
    title: str = ""
    text: str = ""
    lang: str
    market: Market
    author_hash: str | None = None
    published_at: datetime | None = None
    collected_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    engagement: dict[str, Any] = Field(default_factory=dict)
    watch_ids: list[str] = Field(default_factory=list)
    content_hash: str
    meta: dict[str, Any] = Field(default_factory=dict)
    raw_text_scrubbed_at: datetime | None = None

    model_config = {"populate_by_name": True}


class CursorDoc(BaseModel):
    """cursors collection — one per (watch_id, connector, query_key)."""

    id: str | None = Field(default=None, alias="_id")
    watch_id: str
    connector: str
    query_key: str
    since: datetime | None = None
    page_token: str | None = None
    last_seen_ids: list[str] = Field(default_factory=list)
    last_ok_at: datetime | None = None
    consecutive_failures: int = 0
    paused_until: datetime | None = None

    model_config = {"populate_by_name": True}


class QuotaUsageDoc(BaseModel):
    """quota_usage collection — one per (connector, period)."""

    id: str | None = Field(default=None, alias="_id")
    connector: str
    period: str  # YYYY-MM-DD or YYYY-MM
    units_used: int = 0
    calls: int = 0
    exhausted: bool = False
    updated_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class ConnectorRunStats(BaseModel):
    fetched: int = 0
    new: int = 0
    updated: int = 0
    errors: list[str] = Field(default_factory=list)
    quota_used: int = 0


class JobRunDoc(BaseModel):
    """job_runs collection."""

    id: str | None = Field(default=None, alias="_id")
    job: JobType
    watch_slug: str | None = None
    status: JobStatus = "running"
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    stats: dict[str, ConnectorRunStats] = Field(default_factory=dict)
    error: str | None = None

    model_config = {"populate_by_name": True}


class ExtractedPainDoc(BaseModel):
    """extracted_pains collection — cached LLM extraction keyed by (content_hash, extractor_version, model)."""

    id: str | None = Field(default=None, alias="_id")
    content_hash: str
    extractor_version: str = "v1"
    model: str
    item_id: str
    platform: str
    market: Market
    lang: str
    is_pain_point: bool = True
    problem_statement: str = ""
    problem_statement_original: str = ""
    job_to_be_done: str = ""
    persona: str = ""
    severity: int = 3
    frequency_signal: Literal["one-off", "recurring", "daily", "unknown"] = "unknown"
    current_workaround: str = ""
    existing_tools_mentioned: list[str] = Field(default_factory=list)
    wtp_level: Literal["none", "implicit", "explicit"] = "none"
    wtp_quote: str = ""
    evidence_quote: str = ""
    platform_need_hints: list[str] = Field(default_factory=list)
    confidence: float = 0.7
    embedding: list[float] | None = None
    extracted_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class PersistentClusterDoc(BaseModel):
    """pain_clusters collection — cross-week persistent pain clusters per watch."""

    id: str | None = Field(default=None, alias="_id")
    watch_slug: str
    watch_id: str | None = None
    cluster_slug: str
    title: str
    description: str = ""
    centroid: list[float] | None = None
    first_seen_at: datetime = Field(default_factory=utcnow)
    last_seen_at: datetime = Field(default_factory=utcnow)
    weeks_active: int = 1
    total_mentions: int = 0
    unique_authors: int = 0
    platforms: list[str] = Field(default_factory=list)
    markets: list[str] = Field(default_factory=list)
    latest_score: float = 0.0
    latest_verdict: str = "REVIEW"
    feature_snapshot: dict[str, float] = Field(default_factory=dict)
    growth_pct: float | None = None
    trend_status: Literal[
        "emerging", "rising", "persistent", "steady", "declining", "spike"
    ] = "emerging"
    evidence_quotes: list[dict[str, Any]] = Field(default_factory=list)
    item_content_hashes: list[str] = Field(default_factory=list)
    confidence: Literal["HIGH", "MEDIUM", "LOW"] | None = None
    reliability_score: int | None = None
    platform_verdict: str | None = None
    wtp_explicit_count: int = 0
    top_terms: list[str] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class ClusterMetricDoc(BaseModel):
    """cluster_metrics collection — weekly metrics per (watch_slug, cluster_slug, week)."""

    id: str | None = Field(default=None, alias="_id")
    watch_slug: str
    cluster_slug: str
    week: str  # ISO YYYY-Www
    mentions: int = 0
    unique_authors: int = 0
    platforms_count: int = 0
    avg_severity: float = 0.0
    wtp_explicit_count: int = 0
    score: float = 0.0
    recorded_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class AlertDoc(BaseModel):
    """alerts collection — deduplicated system & opportunity alerts."""

    id: str | None = Field(default=None, alias="_id")
    alert_key: str
    kind: Literal[
        "opportunity_build",
        "cluster_rising",
        "connector_paused",
        "quota_warning",
        "finops_anomaly",
        "finops_margin_breach",
        "finops_override_breach",
        "validation_decision",
        "studio_weekly_digest",
    ]
    severity: Literal["info", "warning", "high"] = "info"
    watch_slug: str | None = None
    title: str
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)
    delivered_channels: list[str] = Field(default_factory=list)
    acknowledged: bool = False
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


ReviewLabel = Literal["approve", "watch", "reject"]


class OpportunityReviewDoc(BaseModel):
    """opportunity_reviews collection — human-in-the-loop labels for weight calibration."""

    id: str | None = Field(default=None, alias="_id")
    watch_slug: str
    cluster_slug: str
    label: ReviewLabel
    note: str = ""
    score_at_review: float = 0.0
    feature_snapshot: dict[str, float] = Field(default_factory=dict)
    reviewed_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class ScoringCalibrationDoc(BaseModel):
    """scoring_calibrations collection — learned opportunity scoring weights."""

    id: str | None = Field(default=None, alias="_id")
    weights: dict[str, float] = Field(default_factory=dict)
    sample_count: int = 0
    approved_count: int = 0
    rejected_count: int = 0
    method: str = "default_prior"
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}
