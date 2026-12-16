# Research Agent Platform

Multi-platform, multilingual (VN / US / CN) social-listening and product opportunity discovery platform built with FastAPI, MongoDB (Motor), Pydantic, APScheduler, and a read-only MCP server for coding agents.

## Capabilities (Parts 1–4 Complete)

1. **Part 1 — Collection Framework (`connectors/`, `collection/`, `persistence/`)**
   - 8 Wave-1 connectors: `app_store`, `google_play`, `youtube`, `web` (Tavily / Firecrawl / Serper / SerpApi / Jina), `v2ex`, `hackernews`, `github` (opt-in), `rss`.
   - Deterministic query planner, daily/monthly quota ledger, PII scrubbing, HMAC-SHA256 `author_hash`, URL-free `content_hash` deduplication, idempotent MongoDB upserts, and per-query cursors with automatic failure backoff/pause.
2. **Part 2 — Analysis, Batched LLM Extraction & Cross-Week Persistence (`analysis/`)**
   - Tier-0 multilingual (VI/EN/ZH) heuristic pain filter + WTP + severity + platform hints (`analysis/filter.py`).
   - Cached batched LLM extraction with deterministic verbatim quote verification and graceful 429 fallback (`analysis/extract_llm.py`).
   - Embeddings + persistent cross-week clusters (`pain_clusters`) & weekly time-series metrics (`cluster_metrics`) tracking `emerging / rising / persistent / steady / declining / spike` (`analysis/persistence_tracker.py`).
   - 180-day raw text retention cleanup (`analysis/retention.py`).
3. **Part 3 — Opportunity Scoring, Competitor Intel, Headless Deep-Dive & Read-Only MCP (`analysis/`, `mcp_server/`)**
   - ODI-inspired multiplicative scoring, App-vs-Web rubric, 3-layer confidence audit, Google Trends verification (`analysis/scoring.py`, `analysis/google_trends.py`).
   - Competitor feature matrix, praise/complaint teardowns, user personas & wish mining (`analysis/competitor_intel.py`, `analysis/user_research.py`).
   - Automatic & blue-ocean micro-niche scout (`analysis/niche_scout.py`).
   - Headless deep-dive memos with deterministic citation verification (`analysis/deep_dive.py`).
   - Read-only FastMCP server (`python -m mcp_server`) exposing 7 safe tools for coding agents (`list_watches`, `get_watch_summary`, `list_opportunities`, `get_opportunity_detail`, `search_corpus_items`, `get_latest_report`, `get_quota_status`).
4. **Part 4 — Expansion Connectors & Alerting (`connectors/`, `collection/alerts.py`)**
   - Expansion connectors gated by `MAX_TOS_RISK`, keys, and `MONTHLY_BUDGET_USD`: `x_api` (official X API v2), `apify` (public logged-off actors), `reddit` (OAuth2 with token caching), `bilibili` (CN public search).
   - Deduplicated alert engine for high-score `BUILD` opportunities, rising clusters, paused connectors, and quota warnings with Webhook & Telegram delivery.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
docker compose up -d   # starts MongoDB + APScheduler daemon
```

## CLI Jobs

```bash
python -m jobs collect [--watch <slug>]
python -m jobs analyze [--watch <slug>] [--output <path>] [--no-trends] [--no-llm] [--no-alerts]
python -m jobs deep-dive --watch <slug> [--cluster <cluster_slug>] [--no-llm] [--with-trends]
python -m jobs scout [--mode blue-ocean|broad]
python -m jobs cleanup [--retention-days 180]
python -m jobs alerts [--watch <slug>]
```

## Read-Only MCP Server (for Coding Agents)

```bash
python -m mcp_server
```

## Web UI & REST API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- **Web UI Dashboard:** `http://localhost:8080/ui` (via `docker compose up -d`, configurable via `API_PORT`) or `http://localhost:8000/ui` (local `uvicorn`) — watch switcher, HITL Approve/Watch/Reject opportunity queue, weight calibration, one-click deep-dive with citation audit, discovery report viewer, alerts/quota, niche scout
- **HITL Reviews & Calibration:** `POST/GET /api/reviews`, `POST /api/reviews/calibrate`, `GET /api/reviews/calibration`
- **Watches & Discovery:** `POST/GET /api/watches`, `GET/PATCH /api/watches/{slug}`, `GET /api/watches/{slug}/report`, `GET /api/watches/{slug}/opportunities`, `GET /api/watches/{slug}/clusters/{cluster_slug}`, `POST /api/watches/{slug}/deep-dive`
- **Jobs, Quota & Alerts:** `POST /api/jobs/collect`, `POST /api/jobs/analyze`, `POST /api/jobs/cleanup`, `POST /api/jobs/scout`, `GET /api/jobs`, `GET /api/quota`, `GET /api/alerts`, `POST /api/alerts/{alert_id}/ack`
- **Legacy single-run pipeline:** `POST /api/research`, `GET /api/runs/{run_id}`, `GET /api/runs/{run_id}/report`

## Tests

```bash
pytest tests/ -q
```
