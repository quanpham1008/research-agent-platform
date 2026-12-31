# Recommended architecture for an agentic social-listening + opportunity-research platform (grounded in `research-agent-platform`)

Scope note: the codebase was read in full (about 2,080 lines of Python/TOML/MD: `app/`, `core/`, `persistence/`, `pipelines/`, `research_agents/`, `services/`, `tests/`, `pyproject.toml`, `README.md`, `.env.example`, `docker-compose.yml`). Local-code citations use repo-relative paths with line numbers. `research_notes/` and `reports/` were not read. No code was changed. Web sources were fetched on 2026-12-10.

---

## 1. Current codebase: architecture, data models, pipeline, strengths, weaknesses, bugs/gaps

### Takeaway
The repo is a clean, small FastAPI + Motor (MongoDB) + OpenAI/Agents-SDK monolith. It runs one linear, synchronous-per-step research pipeline as an in-process `BackgroundTask` (plan -> HN/Reddit ingest -> per-document LLM pain extraction -> embed -> KMeans -> heuristic scoring -> GitHub/Brave competitors -> feasibility/report/verifier agents). The layering (`services/` clients, `core/` pure logic, `persistence/` repos, `research_agents/` LLM steps) is a good base. But it has no source-connector abstraction, no durable job model, and no cross-run corpus. Budget accounting is wrong in ways that make runs fail. Several bugs would break or silently degrade real runs.

### Cited Findings

**Architecture and layout**
- Layout: `app/` (FastAPI and routes), `research_agents/` (OpenAI Agents SDK steps, named to avoid clashing with the `agents` package), `core/` (scoring, clustering, embeddings), `persistence/` (Mongo models and repositories), `pipelines/` (`execute_research_run`), `services/` (Reddit, HN, GitHub, web search clients). — [README.md L34-41](README.md)
- Dependencies: fastapi, uvicorn, motor, pydantic v2, pydantic-settings, httpx, openai>=1.59, openai-agents>=0.13, numpy, scikit-learn, python-dotenv. Dev: pytest and pytest-asyncio. Python >=3.10. — [pyproject.toml L6-25](pyproject.toml)
- Infra: a single `mongo:7` container in docker-compose. No Redis, worker, or search process. — [docker-compose.yml](docker-compose.yml)
- API: `POST /api/research` creates a `ResearchRunDoc` (status PENDING) and schedules `execute_research_run` with FastAPI `BackgroundTasks`. `GET /api/runs/{id}` and `GET /api/runs/{id}/report` read results. — [app/api/routes.py L42-86](app/api/routes.py)
- Startup: the lifespan calls `ensure_indexes`. Failure is only logged as a warning. — [app/main.py L21-30](app/main.py)

**Data models (Mongo collections)**
- `research_runs` (query, industry, audience, geography, keywords, depth, status, error, llm_calls, token_estimate). `raw_sources` (run_id, source, url, title, content, author, content_hash, metadata, fetched_at). `pain_points` (text, normalized_text, source_ids, tags, embedding). `insights` (title, summary, pain_ids, confidence, cluster_stats). `opportunities` (6 sub-scores + total, verdict BUILD/REVIEW/SKIP, rationale, evidence_source_count). `competitors`. `reports` (markdown, version). — [persistence/models/documents.py L19-142](persistence/models/documents.py)
- Every collection is keyed by `run_id`. There is no notion of a persistent cross-run corpus, platform-native post ID, `published_at`, language, engagement normalization, or thread/comment hierarchy. — [persistence/models/documents.py L39-54](persistence/models/documents.py); [persistence/mongo.py L27-45](persistence/mongo.py)
- `PainPointDoc.embedding` exists but the pipeline never sets it, so embeddings are computed and then discarded rather than persisted. — [persistence/models/documents.py L67](persistence/models/documents.py); [pipelines/research_pipeline.py L125-131](pipelines/research_pipeline.py)

**Pipeline steps (`pipelines/research_pipeline.py`)**
1. Set status RUNNING. Build the brief from query, industry, audience, and keywords. `geography` is accepted by the API but ignored in the brief. — [L60-67, L220-228](pipelines/research_pipeline.py)
2. Planner agent (Agents SDK `Runner.run`) returns JSON with search_queries, subreddits, and github_queries. — [research_agents/planner.py L28-49](research_agents/planner.py)
3. Ingest runs sequentially: HN Algolia for up to 6 queries, then Reddit for queries x up to 2 subreddits, capped at `max_sources_per_run` (80). — [L70-88](pipelines/research_pipeline.py)
4. In-run dedup by `content_hash or url`. If nothing is found, a hard-coded "fixture" text about invoicing and tax is used. — [L41-50, L88-90, L231-250](pipelines/research_pipeline.py)
5. One LLM call per raw source to extract 1-5 pains (sequential). — [L95-107](pipelines/research_pipeline.py); [research_agents/pain_agent.py](research_agents/pain_agent.py)
6. Embed all pains (OpenAI `text-embedding-3-small`, or a SHA256 pseudo-embedding offline), then KMeans with k = sqrt(n) capped at 8. — [core/embeddings.py](core/embeddings.py); [core/clustering.py L14-60](core/clustering.py)
7. One LLM call per cluster to polish the title. — [research_agents/insight_agent.py](research_agents/insight_agent.py)
8. Heuristic scoring: regex-based monetization, confidence-based pain and market, competition gap set to 8.0 if GitHub returns fewer than 4 repos (else 5.5), growth hard-coded 5.5, and a "hype" penalty. — [core/scoring_engine.py L44-132](core/scoring_engine.py); [pipelines/research_pipeline.py L143-163](pipelines/research_pipeline.py)
9. Competitors for the top 3 opportunities from GitHub repos plus Brave search, with an LLM pass for weaknesses and pricing signal. — [research_agents/competitor_agent.py](research_agents/competitor_agent.py)
10. GitHub issue search, of which only the count is used. — [L181-185](pipelines/research_pipeline.py)
11. Feasibility agent, then report writer agent, then verifier agent. The verifier output is appended and never used to revise the draft. — [L197-204](pipelines/research_pipeline.py)

**Strengths**
- Clear separation of pure domain logic (`core/`) from IO, which makes scoring and clustering unit-testable offline. — [core/__init__.py](core/__init__.py); [tests/test_cluster_offline.py](tests/test_cluster_offline.py)
- Offline/no-key fallbacks for every LLM step, so the pipeline completes without API keys. — [README.md L16](README.md); [research_agents/planner.py L33-39](research_agents/planner.py)
- Configurable scoring weights and cost caps via env. — [app/config/settings.py L37-50](app/config/settings.py)
- Explicit anti-hallucination instructions for competitor URLs ("Only use provided URLs", "never invent competitor URLs"). — [research_agents/competitor_agent.py L73-77](research_agents/competitor_agent.py); [research_agents/report_agent.py L19](research_agents/report_agent.py)

**Bugs (concrete, likely to bite)**
1. **Committed `NameError` in repositories.** In HEAD, `insert_insights` and `insert_opportunities` end with `return out` where `out` is undefined. Every non-trivial run would fail at the insight step. The uncommitted working-tree diff changes these to `return ids`. — `git diff persistence/repositories.py` (HEAD 3ee061e vs working tree); [persistence/repositories.py L95-118](persistence/repositories.py)
2. **The LLM call budget is smaller than the per-source extraction fan-out, so runs fail when the key is set.** `max_llm_calls_per_run=40` but `max_sources_per_run=80`, and pain extraction makes one call per source. `RunBudget.track_call` raises `RuntimeError` once calls exceed 40. That exception propagates to the run-level `except` and marks the whole run FAILED, losing all work done so far. — [app/config/settings.py L38-39](app/config/settings.py); [pipelines/llm_utils.py L39-48](pipelines/llm_utils.py); [pipelines/research_pipeline.py L96-97, L215-217](pipelines/research_pipeline.py)
3. **Agents SDK steps likely ignore the `.env` key.** `Settings` loads `OPENAI_API_KEY` from `.env` via pydantic-settings, which does not export to `os.environ`, and `load_dotenv` is never called. The Agents SDK reads `OPENAI_API_KEY` from the environment lazily unless `set_default_openai_key`/`set_default_openai_client` is called. Neither is called anywhere. So with the key only in `.env`, `chat_json` steps work (explicit key) while planner, feasibility, report, and verifier `Runner.run` calls fail. Planner failure fails the run. — [app/config/settings.py L7-20](app/config/settings.py); [pipelines/llm_utils.py L60](pipelines/llm_utils.py); [OpenAI Agents SDK config docs](https://openai.github.io/openai-agents-python/config/)
4. **Same issue for Brave.** `web_search` reads `os.environ.get("BRAVE_API_KEY")` instead of Settings, so the key in `.env` is silently ignored. Settings has no `brave_api_key` field. — [services/web_search_client.py L33-36](services/web_search_client.py); [.env.example L11](.env.example)
5. **Budget accounting is fictional.** Tokens are "estimated" as `max_tokens` (or constants like 800/600/500), not taken from the response `usage`. Embedding calls are not tracked at all. The check fires after the call is already made. There is no USD cost. Each tracked call also issues a Mongo `$inc` write. — [pipelines/llm_utils.py L39-48, L68-69](pipelines/llm_utils.py); [research_agents/planner.py L46-47](research_agents/planner.py)
6. **Job execution is not durable.** `BackgroundTasks` runs in the API process. A restart or crash leaves runs stuck in RUNNING forever. There is no retry, resume, cancel, timeout, or concurrency limit. — [app/api/routes.py L60](app/api/routes.py). FastAPI's own docs recommend bigger tools like Celery for heavy background work that need not share the process ("they allow you to run background tasks in multiple processes, and especially, in multiple servers"). — [FastAPI Background Tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
7. **Invalid `run_id` returns HTTP 500, not 404.** `ObjectId(run_id)` raises `bson.errors.InvalidId`. — [persistence/repositories.py L53-56](persistence/repositories.py)
8. **Ordering bug.** `update_run(RUNNING)` executes before the run-exists check. — [pipelines/research_pipeline.py L60-64](pipelines/research_pipeline.py)
9. **HN ingestion mostly yields titles only.** `story_text` is empty for link posts, so `content` falls back to the title. Comments, where most pain lives, are never fetched. — [services/hn_client.py L49](services/hn_client.py)
10. **Reddit fetches a new OAuth token on every search call.** No token caching, retries, or 429/`Retry-After` handling. Only self-posts are read, never comments. — [services/reddit_client.py L22-35, L48](services/reddit_client.py)
11. **The cache is per-run and in-process.** `TTLCache` is created per run. Competitor and web search calls do not pass the cache, so they create a fresh one each call and never hit. — [pipelines/research_pipeline.py L58](pipelines/research_pipeline.py); [research_agents/competitor_agent.py L22-23](research_agents/competitor_agent.py)
12. **Dedup is weak.** The hash includes the URL, so the same text cross-posted at different URLs is not deduped. Dedup is per run only, with no near-duplicate (MinHash/embedding) detection. — [core/normalization.py L11-16](core/normalization.py)
13. **Scoring semantics are off.** `evidence_sources` uses cluster size (number of pains), not distinct sources or authors, so one long post yielding 5 pains counts as 5 evidence sources. The hype regex penalizes the token "ai", which would systematically down-rank AI-related pains in 2026. — [core/scoring_engine.py L12-15, L58](core/scoring_engine.py)
14. **The fixture fallback can contaminate reports.** A canned "invoicing/tax" text silently becomes evidence when ingestion returns nothing. — [pipelines/research_pipeline.py L231-250](pipelines/research_pipeline.py)
15. **Swallowed errors.** `except Exception: pass` in insight and competitor LLM steps hides failures. — [research_agents/insight_agent.py L39-40](research_agents/insight_agent.py); [research_agents/competitor_agent.py L97-98](research_agents/competitor_agent.py)
16. **Inefficiencies.** A new `AsyncOpenAI` client is created per call, inserts are one-by-one instead of `insert_many`, and no network call runs concurrently (no `asyncio.gather` or semaphore). — [pipelines/llm_utils.py L60](pipelines/llm_utils.py); [persistence/repositories.py L62-69](persistence/repositories.py)
17. **Agents SDK tracing is on by default and unconfigured.** Traces, including inputs and outputs, go to OpenAI unless disabled or redirected. — [OpenAI Agents SDK tracing](https://openai.github.io/openai-agents-python/tracing/)
18. **Tests are thin.** Five trivial tests: health, normalization, two scoring tests, and an offline cluster chain. Nothing covers the pipeline, repositories, API create/get, connectors (no HTTP mocking), or budget behavior. The health test uses `TestClient(app)` without a context manager, so the lifespan and Mongo are never exercised. — [tests/](tests/)
19. **Structured output is brittle.** It relies on `response_format=json_object` plus regex `\{[\s\S]*\}`, not JSON-schema/Pydantic structured outputs. The planner uses a free-text agent and parses JSON from the output. — [pipelines/llm_utils.py L18-23, L62-71](pipelines/llm_utils.py)
20. **The default model is dated.** `gpt-4o-mini` is the default. The 2026 price list has cheaper and stronger small models (see section 5). — [.env.example L4](.env.example)

### Inferences
- The "agentic" part today is really a fixed DAG with LLM calls at nodes. The Agents SDK is only used as a thin wrapper for 4 single-turn prompts (no tools, handoffs, guardrails, or structured `output_type`). That is fine, and arguably correct for cost control. The evolution should keep a deterministic pipeline for bulk work and reserve tool-using agents for open-ended steps (query planning, competitor deep-dives, verification).
- The biggest structural gap for the target product (continuous multi-platform listening) is that everything is run-scoped. A social-listening system needs a persistent, deduplicated corpus (`posts`/`signals`) that runs and schedules *query*, plus time series of pain clusters.

### Gaps
- I did not execute the test suite or a live run, so bugs 2-4 are deduced from code plus SDK docs, not reproduced.

---

## 2. Connector/plugin pattern for many sources (+ MCP / Agent-Reach channels)

### Takeaway
Replace the ad-hoc `services/*_client.py` functions with a `SourceConnector` protocol that yields a unified `RawItem` schema. Each connector declares capability flags and rate-limit/auth metadata, and sits behind a shared HTTP layer (retry/backoff, token bucket, persistent cache). Use native official APIs where they are cheap and reliable (GitHub, YouTube Data API, Reddit, RSS, V2EX, HN). For hard platforms (X, Xiaohongshu, Bilibili, LinkedIn, Facebook), wrap Agent-Reach CLI channels or MCP servers behind the *same* connector interface, invoked deterministically from Python rather than letting an LLM decide.

### Cited Findings
- The OpenAI Agents SDK supports four MCP integration types:
  - `HostedMCPTool`: the Responses API connects to a public server.
  - `MCPServerStreamableHttp`: params `url`, `headers`, `timeout`, plus `cache_tools_list`.
  - `MCPServerSse`: deprecated transport, legacy servers only.
  - `MCPServerStdio`: launches a local subprocess. Params `command`, `args`, `client_session_timeout_seconds`.
  - Local servers are opened with `async with` and passed via `mcp_servers=[...]`. `MCPServerManager` handles multiple servers.

  — [OpenAI Agents SDK MCP docs](https://openai.github.io/openai-agents-python/mcp/)
- Tool exposure can be restricted with `tool_filter` / `create_static_tool_filter(allowed_tool_names=..., blocked_tool_names=...)` or a dynamic callable. `cache_tools_list=True` avoids `list_tools()` on every run. `require_approval` supports `"always"`/`"never"`, per-tool dicts, or a callable (useful for human-in-the-loop). — [OpenAI Agents SDK MCP docs](https://openai.github.io/openai-agents-python/mcp/)
- Agent-Reach (Panniantong/Agent-Reach, MIT) is a read-only CLI: `agent-reach channels`, `agent-reach <channel> <action> [args]`, `agent-reach read <url>`. Channels by tier:
  - Default (no login): github, youtube (speech-to-text needs a Groq/OpenAI key), web (Jina Reader, then Exa fallback), v2ex, bilibili (bili-cli, then the public API; subtitles need a QR login).
  - Optional (login): reddit, linkedin (public job search without login; in-site search needs login), xiaohongshu, xueqiu, boss, xiaoyuzhou.
  - Experimental: twitter, facebook, instagram, which "can break at any time".
  - It recommends a secondary account because platforms may restrict automated accounts. Login channels reuse cookies copied from Chrome into a background browser.

  — [Agent-Reach README (EN)](https://cdn.jsdelivr.net/gh/Panniantong/Agent-Reach@main/docs/README_en.md)
- MCP is not mentioned in the Agent-Reach README. Integration is CLI- and skill-driven. — [Agent-Reach README (EN)](https://cdn.jsdelivr.net/gh/Panniantong/Agent-Reach@main/docs/README_en.md)
- Secondary sources describe per-channel backends that changed over time: Twitter via cookie-based `xreach`, and a Xiaohongshu routing order of OpenCLI (desktop session), then `xiaohongshu-mcp` (server), then `xhs-cli`. Sources disagree on channel counts (13+ vs 16). — [WebSearch summary of Agent-Reach coverage incl. dev.to / sitepoint](https://dev.to/andrew-ooo/agent-reach-review-free-internet-access-for-ai-agents-1nem); [sitepoint](https://www.sitepoint.com/agent-reach-giving-your-ai-eyes-on-the-web/)
- Several unrelated GitHub repos share the "agent-reach" name, and the PyPI package `agent-reach` is *not* this project. — [Agent-Reach README (EN)](https://cdn.jsdelivr.net/gh/Panniantong/Agent-Reach@main/docs/README_en.md)
- Temporal's Agents SDK integration notes that durability does not extend to MCP servers, which run independently. Each MCP operation is run as an Activity. — [Temporal OpenAI Agents SDK integration docs](https://docs.temporal.io/develop/python/integrations/openai-agents-sdk)

### Inferences (recommended design for this repo)
- **Unified schema.** Proposed new `persistence/models/signals.py` with `RawItem`, keyed by `(platform, platform_item_id)` and independent of runs:
  - Identity and links: `platform`, `platform_item_id`, `url`, `canonical_url`, `parent_id`/`thread_id` (comments), `item_type` (post/comment/video/issue/review/article).
  - Content: `title`, `text`, `lang`, `author_hash` (hashed for privacy), `published_at`, `fetched_at`.
  - Engagement: `engagement` {likes, replies, shares, views, score} plus `engagement_norm` (a 0-1 percentile within platform).
  - Provenance: `query_ids`, `connector_version`, `raw_ref` (pointer to raw payload in object storage/GridFS), `content_hash` (text-only, URL excluded), `simhash`/`minhash` for near-dup detection.
  - Runs reference items via a `run_items` link collection, not by copying.
- **Connector protocol.** Proposed `connectors/base.py`:
  - Class attributes: `name`, `capabilities: set[Capability]` (SEARCH, FETCH_THREAD, COMMENTS, TRANSCRIPT, TIME_FILTER, AUTH_REQUIRED, COOKIE_AUTH, EXPERIMENTAL), `rate_limit: RateLimit(rps, burst, daily_quota)`, `cost_per_call`, `tos_risk: low|medium|high`.
  - Methods: `async def search(query: SourceQuery) -> AsyncIterator[RawItem]`, `async def fetch(url_or_id) -> RawItem | None`, `async def health() -> ConnectorHealth`.
  - A `registry.py` discovers connectors (entry points or a dict) and the planner picks platforms by capability.
- **Shared HTTP layer.** `connectors/http.py`: one shared `httpx.AsyncClient` per connector, tenacity-style exponential backoff with jitter honoring `Retry-After`, per-connector `aiolimiter`/token bucket, a circuit breaker after N consecutive failures, and a persistent response cache (Mongo TTL collection or Redis) keyed by `(connector, normalized_query, page)`. That cache replaces the per-run `core/cache.py`.
- **Adapter types.**
  1. *Native API adapters*: github (search/issues/discussions), reddit (OAuth, with token cached until expiry), hackernews (Algolia + item comments), youtube (Data API v3 search + commentThreads; transcripts optional), rss/atom (feedparser), v2ex (public API), generic web (Brave/Exa search + Jina-style reader).
  2. *CLI-wrapped adapters* (`connectors/agent_reach.py`): call `agent-reach <channel> <action> --json` via `asyncio.create_subprocess_exec` with a timeout. Parse to `RawItem` and mark `capabilities |= {COOKIE_AUTH, EXPERIMENTAL}` for twitter, facebook, xiaohongshu, linkedin, and bilibili subtitles.
  3. *MCP-backed adapters* (`connectors/mcp_adapter.py`): open an `MCPServerStdio` (e.g. a Xiaohongshu MCP server) or `MCPServerStreamableHttp` once per worker. Call tools *directly* (session `call_tool`) from the connector so ingestion stays deterministic and cheap. Also expose the same servers to an exploratory agent with `tool_filter` allow-lists when open-ended browsing is wanted.
- **Determinism.** Keep the LLM out of the bulk ingestion loop. Use agents only to (a) plan queries/subreddits/hashtags per platform and (b) do targeted follow-up reads. This bounds cost and makes ingestion reproducible and idempotent.
- **Risk containment.** Isolate cookie-auth connectors in a separate worker queue with low concurrency, dedicated sub-accounts, and a kill switch per connector. Their health should not block other sources.

### Gaps
- I did not verify per-platform official API pricing and quotas for 2026 (X API tiers, Reddit commercial terms, YouTube quota units, LinkedIn/Xiaohongshu/Facebook official access), or the legal/ToS position of cookie-based scraping. These are presumably covered by another researcher and should be checked before committing to connectors.
- I found no Agent-Reach JSON output-schema documentation in the README. The exact flags (`--json`) are an assumption to verify in the repo.

---

## 3. Orchestration: Agents SDK vs LangGraph vs plain async + task queue; scheduling; idempotency; long-running jobs

### Takeaway
For a solo or small team: keep the pipeline as plain async Python steps, but move execution off FastAPI's `BackgroundTasks` into a real worker. The lightest option is ARQ or Dramatiq on Redis with a Mongo-persisted step state machine. Temporal is the robust upgrade, and it now has a GA OpenAI Agents SDK integration. Keep the OpenAI Agents SDK for the agentic sub-steps. LangGraph is only worth adopting if you want graph-native HITL interrupts and checkpointing. Its MongoDB checkpointer exists, but checkpointing is not full durable execution.

### Cited Findings
- FastAPI recommends bigger tools (Celery with RabbitMQ/Redis) for heavy background computation that doesn't need to share process memory, because they run tasks "in multiple processes, and especially, in multiple servers". `BackgroundTasks` is for small tasks. — [FastAPI Background Tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- Temporal's Python SDK integration with the OpenAI Agents SDK runs the agent loop inside a Workflow and each model call as an Activity. It went public preview on July 30, 2025 and **GA on March 23, 2026**. It is enabled by registering `OpenAIAgentsPlugin` on the client, which redirects `Runner.run`. `activity_as_tool` turns Activities into agent tools. A sandbox integration entered public preview April 16, 2026. — [Temporal docs](https://docs.temporal.io/develop/python/integrations/openai-agents-sdk); [Temporal blog](https://temporal.io/blog/announcing-openai-agents-sdk-integration)
- Install path conflict: the docs say `temporalio[openai-agents]`, while another Temporal page names `temporalio-openai-agents`. The required Python version (3.10+ vs 3.11+) also differs between pages. — [Temporal docs](https://docs.temporal.io/develop/python/integrations/openai-agents-sdk); [Temporal cookbook](https://docs.temporal.io/ai/cookbook/openai-agents-sdk-python)
- LangGraph persists each step's state through a checkpointer, so runs can resume after failure or a human-in-the-loop interrupt (resumption keyed on `thread_id`). Without a checkpointer it cannot resume after an interrupt. — [LangGraph durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution)
- MongoDB ships `MongoDBSaver` (`langgraph-checkpoint-mongodb`) for HITL, time travel, and fault tolerance. It writes one doc per step to `checkpoints` plus `checkpoint_writes`. — [MongoDB LangGraph integration](https://www.mongodb.com/docs/atlas/ai-integrations/langgraph/); [Azure DocumentDB docs](https://learn.microsoft.com/et-ee/azure/documentdb/persist-agent-state)
- Counterpoint (vendor view): Temporal argues "checkpoints are not durable execution" because a LangGraph run lives in one process. — [Temporal blog on LangGraph plugin](https://temporal.io/blog/temporal-langgraph-plugin-durable-execution)
- `MemorySaver` is in-process and loses pending approvals on deploy. Long pauses need a durable checkpointer. — [dev.to HITL with LangGraph.js](https://dev.to/gabrielanhaia/human-in-the-loop-with-langgraphjs-pausing-a-graph-for-approval-2eee)

### Inferences (recommendation)
- **MVP (lowest ops).** Use ARQ (asyncio-native, Redis) or Dramatiq workers. Add Redis to `docker-compose.yml`. `POST /api/research` enqueues `run_research(run_id)` and returns 202. Workers update a per-step state in Mongo (`run.steps[i] = {name, status, started_at, finished_at, attempts, error, output_ref}`). Each step is idempotent: it is skipped if its output already exists, and retried with backoff on transient errors. Recurring scans use ARQ `cron_jobs` (or APScheduler) reading a `watch_topics` collection (topic, platforms, cadence, last_cursor per platform).
- **Idempotency keys.**
  - Ingest: upsert on `(platform, platform_item_id)`.
  - Extraction: key on `(item_id, extractor_version, model)` so re-runs reuse extractions. This is also the main LLM cost saver.
  - Clustering and report: key on `(run_id, step, input_fingerprint)`.
  - API: accept an `Idempotency-Key` header on POST.
- **Long-running from FastAPI.** Use 202 + status polling (already partly there). Add SSE `GET /api/runs/{id}/events` streaming step progress from Mongo change streams or Redis pub/sub, plus `POST /api/runs/{id}/cancel` setting a flag that workers check between steps.
- **v1/v2 (if runs get long or HITL pauses span days).** Migrate the orchestrator to Temporal: Workflow = run, Activities = connector fetch / extract batch / cluster / report. Use the GA `OpenAIAgentsPlugin` for agent steps and Temporal Schedules for recurring scans. This replaces both the queue and the custom step state machine. Prefect is a reasonable alternative if the team prefers a Python-native flow UI. I did not research Prefect specifics this session.
- **LangGraph.** Not recommended as the primary orchestrator here, since the repo already uses the Agents SDK and the pipeline is mostly a fixed DAG. Consider it only if the review UI requires interrupt/resume at arbitrary graph nodes, and then with `MongoDBSaver` to reuse existing Mongo.

### Gaps
- No fresh sources were fetched for ARQ/Dramatiq/Celery/Prefect 2026 maintenance status or feature comparisons. The recommendation rests on general fit (asyncio-native, Redis) and should be verified.

---

## 4. Storage: MongoDB docs + vector search; dedup; time series of pain signals

### Takeaway
Stay on MongoDB. As of June 30, 2026, MongoDB Search and Vector Search are **GA for self-managed Community Edition** (the `mongot` process), so `$vectorSearch` works locally and self-hosted without Atlas or a separate Qdrant/pgvector. Use `mongodb/mongodb-atlas-local` for dev/CI. Use Community + mongot or an Atlas cluster in production. Add a Mongo time-series collection for daily pain-cluster metrics.

### Cited Findings
- On June 30, 2026, MongoDB announced GA of Search and Vector Search for Community Edition. It runs on `mongot`, a dedicated process alongside `mongod` that keeps indexes synced, licensed under the SSPL. — [MongoDB product update](https://www.mongodb.com/products/updates/now-ga-mongodb-search-and-vector-search-for-community-edition/)
- Version requirement conflict: a MongoDB blog says 8.2+, while the current install docs say 8.3+. On Community you deploy and operate mongot yourself (standalone or the Kubernetes operator). Self-managed mongot doesn't support `nestedRoot` syntax, has automatic fallback to exact search when ANN returns too few results, and exposes Prometheus metrics. — [About mongot](https://www.mongodb.com/docs/search/self-managed/current/); [release notes](https://www.mongodb.com/docs/search/self-managed/current/release-notes/); [limitations](https://www.mongodb.com/docs/search/self-managed/current/limitations/)
- `mongodb/mongodb-atlas-local` bundles mongod plus mongot as a single-node replica set (`docker run -p 27017:27017 mongodb/mongodb-atlas-local`). It is licensed for dev/test/CI, not production. A forum report says vector indexes were lost on restart unless `/data/mongot` is volume-mounted. — [Docker Hub](https://hub.docker.com/r/mongodb/mongodb-atlas-local); [Atlas CLI docker docs](https://www.mongodb.com/docs/atlas/cli/current/atlas-cli-docker-compose/); [forum thread](https://mongodb.com/community/forums/t/mongodb-atlas-local-vector-search-index-goes-missing/299534)
- `text-embedding-3-small` is $0.02 per 1M tokens and `-large` is $0.13. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)

### Inferences (recommended collections)
- `items` (unified `RawItem`):
  - Unique index `(platform, platform_item_id)`, plus indexes on `content_hash` and `published_at`.
  - Raw payloads go to GridFS/S3, referenced by `raw_ref`.
- `pain_signals`: one per extracted pain.
  - Fields: `item_id`, `text`, `jtbd`/`persona`/`severity`/`willingness_to_pay_signal`/`workaround`, `embedding` (1536-dim), `extractor_version`, `model`, `lang`, `published_at`.
  - Mongo vector index on `embedding` with filter fields `platform`, `lang`, `published_at`, `topic_id`.
- `pain_clusters`: persistent clusters across runs.
  - Fields: centroid embedding, label, `member_count`, `first_seen`, `last_seen`, status.
  - New signals are assigned incrementally via `$vectorSearch` nearest-centroid with a similarity threshold. A new cluster is created otherwise, with periodic HDBSCAN/agglomerative re-clustering offline. This replaces per-run KMeans with a fixed k.
- `cluster_metrics` as a Mongo **time-series collection** (`timeField: day`, `metaField: {cluster_id, platform}`).
  - Measures: `mentions`, `unique_authors`, `engagement_sum`, `neg_sentiment_share`.
  - Feeds "growth" and "frequency" sub-scores with real data instead of the constant 5.5.
- `opportunities`, `competitors`, `reports`, `reviews` (human labels): keep these, but key opportunities to `cluster_id` plus a snapshot date rather than only `run_id`.
- **Dedup layers.**
  1. Exact: `(platform, id)` upsert.
  2. Content: SHA-256 of normalized text *without* URL (fixes bug 12).
  3. Near-dup: SimHash/MinHash LSH on text, or cosine > 0.95 via `$vectorSearch` before extraction, to drop reposts and crossposts.
  4. Author-level: count unique `author_hash` per cluster for evidence strength (fixes bug 13).
- **When to pick Qdrant/pgvector instead.** Only if you outgrow mongot ops or need features it lacks. For a solo team, one datastore is the cheaper choice.

### Gaps
- No benchmark data was gathered comparing self-managed mongot vs Qdrant/pgvector latency or memory at 1-10M vectors.
- Atlas pricing tiers for vector search were not fetched.

---

## 5. LLM cost control: tiering, batching, caching, budgets; 2026 model prices

### Takeaway
The cost driver is per-item pain extraction. Use a cheap small model for triage and extraction, and run it through the Batch API (50% off at OpenAI, Anthropic, and Gemini) for scheduled scans. Cache extractions by `(item_hash, extractor_version)`. Reserve mid and flagship models for cluster labeling, opportunity reasoning, and the report. Real budget enforcement should use response `usage`, priced per model, with a pre-flight check.

### Cited Findings (official pricing pages, fetched 2026-12-10; USD per 1M tokens)

**OpenAI** ([pricing](https://developers.openai.com/api/docs/pricing)), standard tier, ≤272K context:

| Model | Input | Cached input | Output |
|---|---|---|---|
| gpt-6.2-astra | $8 | $0.40 | $40 |
| gpt-6.2-sol | $2 | $0.10 | $10 |
| gpt-6.1-terra | $1 | $0.05 | $5 |
| gpt-6-luna | $0.10 | $0.01 | $0.50 |
| gpt-5.6-luna | $0.20 | — | $1.20 |
| gpt-5.4-mini | $0.75 | — | $4.50 |
| gpt-5.4-nano | $0.20 | — | $1.25 |
| gpt-5-mini | $0.25 | — | $2.00 |
| gpt-5-nano | $0.05 | — | $0.40 |

- Batch is 50% of standard. Flex is also 50%, but "in beta wind-down and won't be added to new models".
- Embeddings: 3-small $0.02, 3-large $0.13.
- One third-party source claims gpt-5-nano is deprecated (unverified). — [aggregator search results](https://www.cloudzero.com/blog/openai-pricing/)

**Anthropic** ([pricing](https://platform.claude.com/docs/en/about-claude/pricing)):

| Model | Input | Output | Cache hit |
|---|---|---|---|
| Claude Haiku 5.5 (prompts ≤100K) | $0.10 | $0.50 | $0.01 |
| Claude Haiku 5.5 (prompts >100K) | $0.50 | $2.50 | — |
| Claude Sonnet 5.5 | $2 | $10 | $0.10 |
| Claude Sonnet 5 | $2 | $10 | — |
| Claude Opus 5.5 | $4 | $20 | $0.20 |
| Claude Fable 5.2 | $8 | $40 | — |

- Batch API is 50% off (e.g. Haiku 5.5 batch $0.05/$0.25).
- Prompt-cache writes cost 1.25x (5-minute) or 2x (1-hour). Caching and batch discounts stack.
- Claude 4.7+ uses a tokenizer producing about 30% more tokens for the same text.

**Google Gemini** ([pricing](https://aistudio.google.com/docs/pricing)):

| Model | Input | Output | Note |
|---|---|---|---|
| gemini-3.1-pro-preview | $2 | $12 | ≤200K prompt |
| gemini-3.8-flash | $0.75 | $3.75 | Until Dec 31, 2026; rises to $1.50/$7.50 from Jan 1, 2027 |
| gemini-3.5-flash-lite | $0.30 | $2.50 | |
| gemini-3.1-flash-lite | $0.25 | $1.50 | |
| gemini-2.5-flash-lite | $0.10 | $0.40 | |

- Batch is 50% of standard.
- Gemini embedding pricing was not captured (page truncated).

**Other**
- The current repo default is `gpt-4o-mini`, with `max_tokens` used as the token "estimate". — [.env.example](.env.example); [pipelines/llm_utils.py](pipelines/llm_utils.py)

### Inferences
- **Tiering for this pipeline.**
  - **T0 (no LLM).** Language detection, length/spam/engagement filters, keyword pre-filter, near-dup drop. This should remove most items.
  - **T1 triage + extraction.** Cheapest structured-output model: gpt-6-luna ($0.10/$0.50), Claude Haiku 5.5 ($0.10/$0.50), or gemini-2.5-flash-lite ($0.10/$0.40). Batch several items per request (e.g. 10-20 short posts per call with item IDs) and use the Batch API for scheduled scans, which effectively halves cost again.
  - **T2 cluster labeling / JTBD synthesis / scoring rationale.** Mid tier: gpt-6.1-terra ($1/$5), Sonnet 5.5 ($2/$10), or gemini-3.8-flash.
  - **T3 final report + verifier.** Flagship only for the final report and critique (gpt-6.2-sol, Opus 5.5), with prompt caching of the shared context blob across report/verify/revise.
- **Rough per-scan math (illustrative, not measured).** 2,000 items x ~600 input tokens + ~150 output tokens, on a $0.10/$0.50 model:
  - Input: 1.2M tokens, about $0.12.
  - Output: 0.3M tokens, about $0.15.
  - Total about $0.27 standard, or about $0.14 with batch.
  - The flagship report is a few cents to tens of cents.

  So the LLM budget is dominated by unnecessary per-item calls and agent loops, not by the report.
- **Provider abstraction.** Add `llm/router.py` with `ModelTier` -> `(provider, model)` mapping from settings, a single client per provider, structured outputs via Pydantic schemas, and a `PRICES` table to compute USD from `usage`. The Agents SDK supports non-OpenAI models through LiteLLM/any-llm adapters, as listed in the docs sidebar. — [Agents SDK config](https://openai.github.io/openai-agents-python/config/)
- **Budget enforcement.**
  - `RunBudget` should track `usage.input_tokens`, `output_tokens`, and `cached` per call and compute USD.
  - Check *before* the call, using a max-cost estimate.
  - Degrade gracefully instead of failing the run: skip remaining items, mark them `extraction_skipped_budget`, and continue with what exists (fixes bug 2).
  - Add monthly and org-level caps in a `budgets` collection.
- **Caching.**
  1. Extraction cache keyed by `(content_hash, extractor_version, model)`. It is permanent, since posts don't change.
  2. Embedding cache keyed by `(text_hash, embedding_model)`.
  3. Provider prompt caching: put static system prompts and few-shot examples first.
  4. HTTP response cache in Redis/Mongo with per-connector TTL.

### Gaps
- OpenAI cached-input prices for some small models were not shown on the fetched summary. Gemini embedding price was not captured. Prices should be re-checked at implementation time, especially the Gemini 3.8 Flash increase on 2027-01-01.
- No measured token counts per post type were available, so the cost estimate above is illustrative.

---

## 6. Observability, evaluation of agent output, human-in-the-loop review UI

### Takeaway
Wire Agents SDK tracing to a self-hostable backend (Langfuse or Arize Phoenix are listed integrations) with sensitive-data controls. Log every LLM call with model, tokens, cost, and step. Build a small eval set of labeled posts (is-pain? pain text, severity) and labeled clusters. Add a review queue UI where a human approves, merges, or rejects pain clusters and opportunities before they feed scores and reports.

### Cited Findings
- Agents SDK tracing is on by default. It can be disabled via `OPENAI_AGENTS_DISABLE_TRACING=1`, `set_tracing_disabled(True)`, or `RunConfig.tracing_disabled`. Spans cover agent, generation, function tool, guardrail, handoff, and custom spans. — [Agents SDK tracing](https://openai.github.io/openai-agents-python/tracing/)
- `add_trace_processor()` adds an exporter alongside OpenAI's. `set_trace_processors()` replaces it, and is recommended with a redacting `BatchTraceProcessor` when export must depend on redaction. `trace_include_sensitive_data` defaults to True (env `OPENAI_AGENTS_TRACE_INCLUDE_SENSITIVE_DATA`). — [Agents SDK tracing](https://openai.github.io/openai-agents-python/tracing/)
- Listed external processors include Langfuse, Pydantic Logfire, W&B, Arize Phoenix, LangSmith, MLflow, Braintrust, AgentOps, Datadog, and Galileo (about 30 others). Listing does not imply endorsement. — [Agents SDK tracing](https://openai.github.io/openai-agents-python/tracing/)
- MCP local servers support `require_approval` callables, a hook for human approval of tool calls. — [Agents SDK MCP](https://openai.github.io/openai-agents-python/mcp/)
- LangGraph and `MongoDBSaver` support HITL interrupts and resume. — [MongoDB LangGraph](https://www.mongodb.com/docs/atlas/ai-integrations/langgraph/)

### Inferences
- **Observability stack.**
  - Structured JSON logs carrying `run_id`, `step`, `connector`, and `item_id`.
  - A `llm_calls` Mongo collection (model, tier, tokens, usd, latency, step, cache_hit) as the source of truth for cost dashboards.
  - Agents SDK traces sent to self-hosted Langfuse via `set_trace_processors` (to stop sending raw social content to a third party by default).
  - Connector health metrics (success rate, 429s, latency).
  - Prometheus from mongot if used.
- **Evaluation.**
  - Create `evals/` with `datasets/pain_extraction.jsonl` (~200 multilingual posts across platforms with gold pains) and `datasets/clusters.jsonl`.
  - Metrics:
    - Extraction precision/recall, with an LLM-as-judge plus a human spot-check.
    - Cluster purity, via a human merge/split rate.
    - Citation faithfulness: every report claim maps to item URLs that exist in `items`, checked deterministically by regex-extracting URLs and set-checking them against the DB.
    - Score calibration against human verdicts.
  - Run evals in CI on extractor-prompt or model changes and gate merges on regression.
- **Verifier upgrade.** Make the verifier return structured findings (claim, issue, severity). Then run a revise pass and a deterministic citation check instead of just appending notes.
- **Review UI (solo-friendly).**
  - Phase 1: minimal server-rendered pages (FastAPI + Jinja/HTMX) or a Streamlit/NiceGUI admin listing clusters (label, member count, trend sparkline, top quotes with links) with actions approve / merge / rename / reject / mark-as-opportunity, writing to a `reviews` collection.
  - Phase 2: a Next.js dashboard.
  - Human labels flow back into the eval datasets (active-learning loop).

### Gaps
- I did not fetch Langfuse/Phoenix self-hosting docs or Agents SDK guardrails docs this session. Guardrail usage (e.g. an input guardrail rejecting PII-heavy items) is a suggestion, not a sourced capability description.
- No published engineering blog on a social-listening pipeline was retrieved, so industry comparison patterns are absent.

---

## 7. Phased roadmap (MVP -> v1 -> v2) with concrete modules/files

### Takeaway
- **MVP (2-3 weeks solo):** fix the bugs, introduce the connector abstraction plus unified items, put a worker queue under the existing pipeline, and do real cost accounting.
- **v1:** a persistent cross-run corpus with vector search, incremental clustering and time series, more connectors (including Agent-Reach/MCP), scheduled watches, evals, and a review UI.
- **v2:** durable orchestration (Temporal), multi-tenant budgets, and agentic deep-dives.

### Cited Findings
- Building blocks referenced: Agents SDK MCP classes ([docs](https://openai.github.io/openai-agents-python/mcp/)), Temporal + Agents SDK GA ([docs](https://docs.temporal.io/develop/python/integrations/openai-agents-sdk)), Mongo Community vector search GA ([update](https://www.mongodb.com/products/updates/now-ga-mongodb-search-and-vector-search-for-community-edition/)), Batch API 50% discounts ([OpenAI](https://developers.openai.com/api/docs/pricing), [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing), [Gemini](https://aistudio.google.com/docs/pricing)), Agent-Reach channels ([README](https://cdn.jsdelivr.net/gh/Panniantong/Agent-Reach@main/docs/README_en.md)).

### Inferences (concrete plan for this repo)

**MVP: harden plus abstraction**
- Fix:
  - Commit the `return ids` fix in `persistence/repositories.py`.
  - Call `agents.set_default_openai_key(settings.openai_api_key)` (or `set_default_openai_client`) at startup in `app/main.py` and the worker entrypoint.
  - Add `brave_api_key` to `app/config/settings.py` and use it in `services/web_search_client.py`.
  - Validate `ObjectId` and return 404 in `persistence/repositories.py`/`app/api/routes.py`.
  - Make budget exhaustion non-fatal in `pipelines/llm_utils.py` and `pipelines/research_pipeline.py`.
  - Remove or flag the fixture fallback in production.
  - Drop "ai" from `HYPE_PATTERNS` in `core/scoring_engine.py` and count distinct sources/authors for evidence.
  - Replace `except: pass` with logged warnings.
- Add `connectors/`: `base.py` (Protocol, `Capability`, `RateLimit`, `SourceQuery`), `http.py` (shared client, retry/backoff, limiter, cache), `registry.py`, and ports of `hackernews.py` (with comments), `reddit.py` (token cache, comments), `github.py` (repos, issues, discussions), `web.py` (Brave/Exa + reader), and `rss.py`. Deprecate `services/`.
- Add `persistence/models/items.py` (`RawItem`, `RunItem`) and upsert repositories using `insert_many`/`bulk_write`.
- Add `llm/`: `router.py` (tier -> model), `pricing.py`, `structured.py` (Pydantic-schema structured outputs), and `budget.py` (usage-based USD, pre-flight).
- Add `worker/`: `arq_worker.py` (or Dramatiq) running `execute_research_run` step-wise. Track `steps` in `ResearchRunDoc`. Add `docker-compose.yml` services `redis` and `worker`, and switch the mongo image to `mongodb/mongodb-atlas-local` (with a mongot volume) for dev vector search.
- Concurrency: use `asyncio.gather` with per-connector semaphores, and batch extraction (N items per call).
- Tests:
  - `respx`/httpx-mock fixtures per connector.
  - `mongomock-motor` or a testcontainers Mongo for repositories.
  - A pipeline test with fake LLM/router.
  - Budget-degrade test, API create/get/404 tests.

**v1: continuous listening corpus**
- More connectors: `connectors/youtube.py` (Data API + comments + optional transcripts), `connectors/v2ex.py`, `connectors/bilibili.py`, and `connectors/agent_reach.py` (subprocess wrapper for twitter / xiaohongshu / linkedin / facebook / bilibili, isolated queue). Add `connectors/mcp_adapter.py` (MCPServerStdio / StreamableHttp with `tool_filter`).
- Watches: `persistence/models/watch.py` plus a `watches` API (`app/api/watches.py`) and cron in the worker for recurring scans with per-platform cursors and idempotent upserts.
- Signals: `pain_signals` with embeddings and a vector index (`persistence/indexes.py` creating search indexes). Replace `core/clustering.py` KMeans with `core/cluster_incremental.py` (nearest-centroid via `$vectorSearch` plus a periodic offline HDBSCAN job).
- Trends: the `cluster_metrics` time-series collection, and `core/trends.py` computing growth/frequency (WoW, z-score), wired into `core/scoring_engine.py`, replacing the constants.
- Extraction schema v2 (structured): pain, persona, JTBD, severity, workaround, WTP signal, quote span, lang. Multilingual handling for zh/vi/en; translate only the quote for reports.
- Evals and observability: `evals/` (datasets, runners, judge prompts, CI job), `observability/tracing.py` (Langfuse via `set_trace_processors`, sensitive-data off), and the `llm_calls` collection plus cost endpoint `GET /api/costs`.
- Review UI: `app/ui/` (HTMX/Jinja or Streamlit) with a cluster/opportunity review queue and a `reviews` collection. Reports only include approved clusters, or flag unreviewed ones.

**v2: durability and depth**
- Migrate orchestration to Temporal (`orchestration/workflows.py`, `activities.py`) with `OpenAIAgentsPlugin`, Temporal Schedules for watches, and HITL via signals (approve cluster -> continue to competitor deep-dive).
- Agentic deep-dive: a tool-using `research_agents/deep_dive_agent.py` with function tools over the connector registry plus MCP servers, `require_approval` for costly tools, and per-opportunity budgets.
- Competitor intelligence: app-store / Product Hunt / pricing-page connectors, and a structured competitor matrix.
- Multi-tenant auth and per-workspace budgets. Export (Notion/Docs/CSV) and alerting (Slack/Telegram) on rising clusters.
- Optionally move vectors to Atlas or a dedicated store if self-managed mongot ops become a burden.

### Gaps
- Effort estimates (weeks) are judgment calls, not sourced.
- Legal/ToS review for cookie-based connectors, and data-retention/PII policy for stored social content, are prerequisites not researched here.
