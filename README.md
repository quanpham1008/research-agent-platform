# Research Agent Platform

Multi-agent pipeline to ingest public signals (Hacker News, Reddit when configured), extract pain points, cluster insights, score opportunities, sketch competitors (GitHub + optional Brave search), and emit a markdown research report.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Optional: start MongoDB
docker compose up -d
```

Required: MongoDB reachable at `MONGODB_URI`. Optional: `AI_GATEWAY_API_KEY` (plus `AI_GATEWAY_BASE_URL`) for LLM steps (planner, extraction, report, verifier); all LLM calls go through the OpenAI-compatible AI gateway. Without it, the pipeline uses heuristics and fixture text so runs still complete.

If the gateway cannot answer (HTTP error, timeout, gateway closed) or the per-run LLM budget is used up, the run ends with status `rate_limited` instead of `failed`, and `GET /api/runs/{run_id}/report` returns HTTP 429. Start a new run when the gateway is open.

## Run API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- `POST /api/research` — body: `user_query`, optional `industry`, `audience`, `keywords`, `depth` (`fast` | `thorough`). Returns `run_id`.
- `GET /api/runs/{run_id}` — run status and parameters.
- `GET /api/runs/{run_id}/report` — markdown report when status is `completed`.

## Tests

```bash
pytest tests/ -q
```

## Layout

- `app/` — FastAPI app and routes
- `research_agents/` — OpenAI Agents SDK steps (planner, report, feasibility, verifier, etc.; name avoids clashing with the `agents` SDK package)
- `core/` — Scoring, clustering, embeddings (domain logic, not tied to the SDK)
- `persistence/` — MongoDB models and repositories (named to avoid clashing with `.gitignore` rule `data/`)
- `pipelines/` — `execute_research_run` orchestration
- `services/` — Reddit, HN, GitHub, web search clients
