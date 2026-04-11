from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Research Agent Platform"
    debug: bool = False

    mongodb_uri: str = Field(default="mongodb://localhost:27017", alias="MONGODB_URI")
    mongodb_db: str = Field(default="research_agent", alias="MONGODB_DB")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    openai_embedding_model: str = Field(
        default="text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL"
    )
    openai_max_tokens_report: int = Field(default=4096, alias="OPENAI_MAX_TOKENS_REPORT")
    openai_max_tokens_extract: int = Field(default=1024, alias="OPENAI_MAX_TOKENS_EXTRACT")

    reddit_client_id: str | None = Field(default=None, alias="REDDIT_CLIENT_ID")
    reddit_client_secret: str | None = Field(default=None, alias="REDDIT_CLIENT_SECRET")
    reddit_user_agent: str = Field(
        default="research-agent-platform/0.1 (by /u/localdev)",
        alias="REDDIT_USER_AGENT",
    )

    github_token: str | None = Field(default=None, alias="GITHUB_TOKEN")

    # Cost / safety caps
    max_llm_calls_per_run: int = Field(default=40, alias="MAX_LLM_CALLS_PER_RUN")
    max_sources_per_run: int = Field(default=80, alias="MAX_SOURCES_PER_RUN")
    min_evidence_sources: int = Field(default=2, alias="MIN_EVIDENCE_SOURCES")

    scoring_pain: float = Field(default=0.25, alias="SCORING_PAIN")
    scoring_frequency: float = Field(default=0.15, alias="SCORING_FREQUENCY")
    scoring_monetization: float = Field(default=0.20, alias="SCORING_MONETIZATION")
    scoring_market: float = Field(default=0.15, alias="SCORING_MARKET")
    scoring_competition_gap: float = Field(default=0.15, alias="SCORING_COMPETITION_GAP")
    scoring_growth: float = Field(default=0.10, alias="SCORING_GROWTH")

    # Simple in-process cache TTL for HTTP responses (seconds)
    http_cache_ttl_seconds: int = Field(default=3600, alias="HTTP_CACHE_TTL_SECONDS")


@lru_cache
def get_settings() -> Settings:
    return Settings()


def scoring_weights_from_settings(s: Settings) -> dict[str, float]:
    return {
        "pain": s.scoring_pain,
        "frequency": s.scoring_frequency,
        "monetization": s.scoring_monetization,
        "market": s.scoring_market,
        "competition_gap": s.scoring_competition_gap,
        "growth": s.scoring_growth,
    }
