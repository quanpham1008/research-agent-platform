from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Research Agent Platform"
    debug: bool = False

    # Cloudflare Access guard (app/security/cf_access.py). Empty team domain = disabled (local dev).
    cf_access_team_domain: str = Field(default="", alias="CF_ACCESS_TEAM_DOMAIN")
    cf_access_aud: str = Field(default="", alias="CF_ACCESS_AUD")

    mongodb_uri: str = Field(default="mongodb://localhost:27017", alias="MONGODB_URI")
    mongodb_db: str = Field(default="research_agent", alias="MONGODB_DB")

    # OpenAI-compatible AI gateway (LiteLLM). All LLM calls go through it.
    ai_gateway_base_url: str = Field(
        default="https://ai-gateway.noxalpha.com/v1", alias="AI_GATEWAY_BASE_URL"
    )
    ai_gateway_api_key: str | None = Field(default=None, alias="AI_GATEWAY_API_KEY")
    # Agents (planner, feasibility, report, verifier): failover tier is fine here.
    ai_gateway_model: str = Field(default="enterprise-smart", alias="AI_GATEWAY_MODEL")
    # Extraction calls: pin one backend so outputs stay comparable across runs.
    ai_gateway_extract_model: str = Field(default="gemini", alias="AI_GATEWAY_EXTRACT_MODEL")
    # Unset -> deterministic offline embeddings.
    ai_gateway_embedding_model: str | None = Field(
        default=None, alias="AI_GATEWAY_EMBEDDING_MODEL"
    )
    # Pick once: vectors of different dimensions must never be mixed in storage.
    ai_gateway_embedding_dimensions: int = Field(
        default=768, alias="AI_GATEWAY_EMBEDDING_DIMENSIONS"
    )
    ai_gateway_embedding_batch_size: int = Field(
        default=100, alias="AI_GATEWAY_EMBEDDING_BATCH_SIZE"
    )
    ai_gateway_timeout_seconds: float = Field(default=120.0, alias="AI_GATEWAY_TIMEOUT_SECONDS")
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

    # Collection framework (Part 1)
    author_hash_salt: str | None = Field(default=None, alias="AUTHOR_HASH_SALT")
    max_tos_risk: Literal["low", "medium", "high"] = Field(
        default="medium", alias="MAX_TOS_RISK"
    )
    max_items_per_connector_run: int = Field(
        default=500, alias="MAX_ITEMS_PER_CONNECTOR_RUN"
    )
    web_max_pages_per_watch: int = Field(
        default=10, alias="WEB_MAX_PAGES_PER_WATCH"
    )
    collect_cron: str = Field(default="0 7 * * *", alias="COLLECT_CRON")
    analyze_cron: str = Field(default="0 6 * * 0", alias="ANALYZE_CRON")

    # Part 2: LLM batch extraction & data retention
    llm_extract_enabled: bool = Field(default=True, alias="LLM_EXTRACT_ENABLED")
    llm_extract_batch_size: int = Field(default=8, alias="LLM_EXTRACT_BATCH_SIZE")
    llm_extract_max_tokens: int = Field(default=3000, alias="LLM_EXTRACT_MAX_TOKENS")
    llm_extract_max_items: int = Field(default=150, alias="LLM_EXTRACT_MAX_ITEMS")
    llm_extractor_version: str = Field(default="v1", alias="LLM_EXTRACTOR_VERSION")
    raw_text_retention_days: int = Field(default=180, alias="RAW_TEXT_RETENTION_DAYS")

    # Part 4: Expansion connectors, budget cap & alerting
    x_bearer_token: str | None = Field(default=None, alias="X_BEARER_TOKEN")
    apify_token: str | None = Field(default=None, alias="APIFY_TOKEN")
    apify_actors: str = Field(default="", alias="APIFY_ACTORS")
    enable_bilibili: bool = Field(default=False, alias="ENABLE_BILIBILI")
    monthly_budget_usd: float = Field(default=5.0, alias="MONTHLY_BUDGET_USD")
    alert_webhook_url: str | None = Field(default=None, alias="ALERT_WEBHOOK_URL")
    telegram_bot_token: str | None = Field(default=None, alias="TELEGRAM_BOT_TOKEN")
    telegram_chat_id: str | None = Field(default=None, alias="TELEGRAM_CHAT_ID")
    alert_min_score: float = Field(default=70.0, alias="ALERT_MIN_SCORE")
    alert_quota_warn_pct: float = Field(default=0.90, alias="ALERT_QUOTA_WARN_PCT")

    # Source connector keys & config
    youtube_api_key: str | None = Field(default=None, alias="YOUTUBE_API_KEY")
    v2ex_token: str | None = Field(default=None, alias="V2EX_TOKEN")
    rss_feeds: str = Field(default="", alias="RSS_FEEDS")
    app_store_countries: str = Field(default="us,vn", alias="APP_STORE_COUNTRIES")

    web_search_providers: str = Field(
        default="tavily,firecrawl,serper,serpapi", alias="WEB_SEARCH_PROVIDERS"
    )
    tavily_api_key: str | None = Field(default=None, alias="TAVILY_API_KEY")
    firecrawl_api_key: str | None = Field(default=None, alias="FIRECRAWL_API_KEY")
    serper_api_key: str | None = Field(default=None, alias="SERPER_API_KEY")
    serpapi_api_key: str | None = Field(default=None, alias="SERPAPI_API_KEY")
    jina_api_key: str | None = Field(default=None, alias="JINA_API_KEY")
    brave_api_key: str | None = Field(default=None, alias="BRAVE_API_KEY")

    # Studio Governance & Pillar 6 FinOps (strictly read-only external keys)
    posthog_host: str | None = Field(default=None, alias="POSTHOG_HOST")
    posthog_project_id: str | None = Field(default=None, alias="POSTHOG_PROJECT_ID")
    posthog_personal_api_key: str | None = Field(
        default=None, alias="POSTHOG_PERSONAL_API_KEY"
    )
    supabase_url: str | None = Field(default=None, alias="SUPABASE_URL")
    supabase_readonly_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "SUPABASE_SERVICE_READONLY_KEY", "SUPABASE_READONLY_KEY"
        ),
    )
    finops_anomaly_user_usd_15m: float = Field(
        default=0.50, alias="FINOPS_ANOMALY_USER_USD_15M"
    )
    finops_anomaly_app_usd_1h: float = Field(
        default=10.0, alias="FINOPS_ANOMALY_APP_USD_1H"
    )

    def web_search_provider_list(self) -> list[str]:
        return [p.strip().lower() for p in self.web_search_providers.split(",") if p.strip()]

    def rss_feed_list(self) -> list[str]:
        return [u.strip() for u in self.rss_feeds.split(",") if u.strip()]

    def apify_actor_list(self) -> list[str]:
        return [a.strip() for a in self.apify_actors.split(",") if a.strip()]

    @property
    def llm_enabled(self) -> bool:
        return bool(self.ai_gateway_api_key)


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
