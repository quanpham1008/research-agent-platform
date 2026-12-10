from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RATE_LIMITED = "rate_limited"  # 429: LLM gateway unavailable/budget hit; retry later


class ResearchRunDoc(BaseModel):
    """research_runs collection."""

    id: str | None = Field(default=None, alias="_id")
    user_query: str
    industry: str | None = None
    audience: str | None = None
    geography: str | None = None
    keywords: list[str] = Field(default_factory=list)
    depth: str = "fast"  # fast | thorough
    status: RunStatus = RunStatus.PENDING
    error: str | None = None
    llm_calls: int = 0
    token_estimate: int = 0
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True, "ser_json_timedelta": "iso8601"}


class RawSourceDoc(BaseModel):
    """raw_sources collection."""

    id: str | None = Field(default=None, alias="_id")
    run_id: str
    source: str
    url: str
    title: str | None = None
    content: str
    author: str | None = None
    content_hash: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    fetched_at: datetime = Field(default_factory=utcnow)
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class PainPointDoc(BaseModel):
    """pain_points collection."""

    id: str | None = Field(default=None, alias="_id")
    run_id: str
    text: str
    normalized_text: str | None = None
    industry: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    embedding: list[float] | None = None
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class InsightDoc(BaseModel):
    """insights collection."""

    id: str | None = Field(default=None, alias="_id")
    run_id: str
    title: str
    summary: str
    pain_ids: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    cluster_stats: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class OpportunityScores(BaseModel):
    pain: float = 0.0
    frequency: float = 0.0
    monetization: float = 0.0
    market: float = 0.0
    competition_gap: float = 0.0
    growth: float = 0.0
    total: float = 0.0


class OpportunityDoc(BaseModel):
    """opportunities collection."""

    id: str | None = Field(default=None, alias="_id")
    run_id: str
    insight_id: str
    title: str
    scores: OpportunityScores = Field(default_factory=OpportunityScores)
    verdict: str = "REVIEW"  # BUILD | REVIEW | SKIP
    rationale: str | None = None
    evidence_source_count: int = 0
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class CompetitorDoc(BaseModel):
    """competitors collection."""

    id: str | None = Field(default=None, alias="_id")
    run_id: str
    opportunity_id: str
    name: str
    url: str | None = None
    positioning: str | None = None
    pricing_signal: str | None = None
    features: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    evidence_urls: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}


class ReportDoc(BaseModel):
    """reports collection."""

    id: str | None = Field(default=None, alias="_id")
    run_id: str
    markdown: str
    opportunity_ids: list[str] = Field(default_factory=list)
    version: int = 1
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}
