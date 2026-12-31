# Phân tích 4 repo tham khảo cho pipeline social listening / tìm pain point (trạng thái 10/12/2026)

Phạm vi: Panniantong/Agent-Reach, brightdata/social-listening-agent, ScrapeCreators/social-media-research-skills, SamurAIGPT/open-ai-social-agent. Cách làm: clone cả 4 repo về máy và đọc mã nguồn trực tiếp, lấy metadata và issue qua `gh api`, kiểm giá trên trang của nhà cung cấp. Số liệu stars, forks và commit lấy qua GitHub API ngày 2026-12-10.

Viết tắt link nguồn:
- AR = https://github.com/Panniantong/Agent-Reach/blob/main
- BD = https://github.com/brightdata/social-listening-agent/blob/main
- SC = https://github.com/ScrapeCreators/social-media-research-skills/blob/main
- SG = https://github.com/SamurAIGPT/open-ai-social-agent/blob/main

---

## 1. Mỗi repo làm gì, hỗ trợ nền tảng nào và truy cập mỗi nền tảng ra sao?

### Takeaway
Chỉ Agent-Reach là thư viện thu thập dữ liệu thật sự. Nó truy cập miễn phí bằng yt-dlp, API công khai, Jina hoặc Exa, và phiên đăng nhập trình duyệt qua OpenCLI. Cái giá là mỗi nền tảng cần login đều phải dùng cookie tài khoản thật. Repo Bright Data chỉ dùng SERP Google (`site:` query) cho Reddit, X và LinkedIn. ScrapeCreators là skill markdown bọc một API scraping trả phí. SamurAIGPT là skill markdown bọc MuAPI, và phần lớn khả năng đọc dữ liệu của nó vẫn ở trạng thái "blueprint".

### Cited Findings

**Agent-Reach (Python CLI, v1.6.1)**
- Mô tả: "Internet access for AI agents: one CLI with JSON output to search and read the web, YouTube, GitHub, V2EX and more." Lệnh có dạng `agent-reach <channel> <action>`, và `agent-reach read <url>` tự chọn channel theo URL. — [pyproject.toml](https://github.com/Panniantong/Agent-Reach/blob/main/pyproject.toml), [README_en](https://github.com/Panniantong/Agent-Reach/blob/main/docs/README_en.md)
- Bảng channel của bản hiện hành: github, youtube, web, v2ex, bilibili là "default". reddit, linkedin, xiaohongshu, xueqiu, boss, xiaoyuzhou là "optional". twitter, facebook, instagram là "experimental" ("the platform fights automation harder and it can break at any time"). — [README_en](https://github.com/Panniantong/Agent-Reach/blob/main/docs/README_en.md)
- **GitHub:** dùng `gh` CLI, fallback sang REST `https://api.github.com` với `GH_TOKEN`/`GITHUB_TOKEN` tùy chọn. Không có token thì bị giới hạn "60/hour". Action có search repos và read repo/README/issue/PR kèm comments. — [channels/github.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/github.py)
- **YouTube:** dùng yt-dlp (pin `yt-dlp[default]==2026.8.19` trong dependencies) cho read, search và subtitle. Speech-to-text dùng Whisper qua Groq hoặc OpenAI key. — [channels/youtube.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/youtube.py), [pyproject.toml](https://github.com/Panniantong/Agent-Reach/blob/main/pyproject.toml)
- **Web search/read:** search gọi Exa qua MCP hosted miễn phí `https://mcp.exa.ai/mcp` (không cần key). Read dùng Jina Reader, fallback sang Exa. Có phát hiện trang chặn Cloudflare/captcha. Docstring tự nói channel này chỉ là "fallback: agents that already have working built-in web search / fetch should use those first". — [channels/web.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/web.py)
- **V2EX:** dùng JSON API công khai `https://www.v2ex.com/api/...` (hot topics, node, topic kèm replies, user), không cần login. — [channels/v2ex.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/v2ex.py)
- **Bilibili:** thứ tự backend là bili-cli rồi OpenCLI rồi search API công khai `api.bilibili.com`. yt-dlp đã bị gỡ khỏi channel này ("live-verified 2026-06"). Muốn lấy phụ đề phải login bằng QR, và cookie SESSDATA/bili_jct có thể được tái sử dụng từ trình duyệt. — [channels/bilibili.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/bilibili.py)
- **Reddit:** chỉ có backend OpenCLI, chạy trong trình duyệt riêng của Agent-Reach và cần login reddit.com. Có `public_web` fallback qua Web channel. Action: search, read (post + 20 comment), subreddit. — [channels/reddit.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/reddit.py), [CHANGELOG #880](https://github.com/Panniantong/Agent-Reach/blob/main/CHANGELOG.md)
- **X/Twitter:** OpenCLI, cần login x.com. Action: search, profile, tweets, thread. Comment trong code: "twitter-cli is not used here: even with explicit credentials it re-reads browser cookies whenever verification fails." — [channels/twitter.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/twitter.py)
- **Facebook:** OpenCLI, cần login, mức experimental. Chỉ có hai action là `search` và `profile`, không có comment hay group feed. — [channels/facebook.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/facebook.py)
- **LinkedIn:** chỉ hỗ trợ **jobs** (search job, đọc job detail) qua OpenCLI, có kiểm cookie `li_at`. Không đọc được post hay feed. — [channels/linkedin.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/linkedin.py)
- **Xiaohongshu:** OpenCLI, cần login. Action: search, read note, comments. — [channels/xiaohongshu.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/xiaohongshu.py)
- **RSS:** đã bị gỡ ("RSS channel (agents read feeds themselves)"), sau đó được gộp vào "web" theo changelog. Trong mã nguồn hiện tại không có channel RSS riêng. — [CHANGELOG](https://github.com/Panniantong/Agent-Reach/blob/main/CHANGELOG.md)
- Cơ chế trình duyệt: CloakBrowser (Chromium chống phát hiện) cùng một profile chung `~/.agent-reach/browser/profile`. OpenCLI điều khiển qua extension browser-bridge. Mặc định chạy headless. Cookie từ Chrome thật của user được "import" theo từng site. — [docs/cloakbrowser.md](https://github.com/Panniantong/Agent-Reach/blob/main/docs/cloakbrowser.md), [backends/opencli.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/backends/opencli.py)

**brightdata/social-listening-agent ("Eye Data")**
- Nhận một topic, chạy pipeline 8 bước (plan → search → collect → rank → analyze → synthesize → render → persist), ra khoảng 90 post đã phân tích, các narrative và một executive brief. — [README](https://github.com/brightdata/social-listening-agent/blob/main/README.md)
- Nền tảng: Reddit, X, LinkedIn và "open web" discovery. Cả bốn đều đi qua **Bright Data SERP API (Google)** bằng query kiểu `site:reddit.com inurl:/comments/ "<topic>"`, `(site:x.com OR site:twitter.com) ... inurl:/status/`, `(site:linkedin.com/posts OR site:linkedin.com/feed/update) ...`. Query discovery thêm `("review" OR "feedback" OR "complaint" OR "blog" OR "forum")` và loại trừ 3 site trên. — [graph/nodes/search.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/graph/nodes/search.py)
- README quảng cáo "Bright Data Web Unlocker → Post-level content extraction". Thực tế trong mã nguồn, `scrape_markdown()` và `dataset_trigger()` chỉ được định nghĩa trong `brightdata/scraper.py` và **không được node nào của graph gọi tới**. Collect node "build CollectedPost objects from SERP results", tức là phân tích chỉ dựa trên title và snippet của SERP. — [brightdata/scraper.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/brightdata/scraper.py), [graph/nodes/collect.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/graph/nodes/collect.py) (kiểm bằng grep trên clone ngày 2026-12-10)
- Không hỗ trợ Facebook, YouTube, GitHub, Bilibili, Xiaohongshu, V2EX hay RSS. — [README](https://github.com/brightdata/social-listening-agent/blob/main/README.md)

**ScrapeCreators/social-media-research-skills**
- 13 Agent Skills (SKILL.md), cài bằng `npx skills add ScrapeCreators/social-media-research-skills`. Cần biến môi trường `SCRAPECREATORS_API_KEY`. — [README](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/README.md)
- Mọi dữ liệu đi qua REST API trả phí `https://api.scrapecreators.com` (GET, header `x-api-key`). Skill tự giới thiệu "27+ platforms… 110 endpoints". — [skills/scrapecreators-api/SKILL.md](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/scrapecreators-api/SKILL.md)
- Độ phủ theo các nền tảng được hỏi:
  - Facebook: profile, posts, reels, group posts (3 post/trang), comments, transcript, Ad Library.
  - YouTube: channel, videos, shorts, search, comments, transcript.
  - Reddit: search, subreddit, subreddit search, post comments, ads.
  - X: profile, user tweets ("~100 most popular tweets, not chronological"), tweet, community.
  - LinkedIn: profile, company, company posts (tối đa 7 trang), post, ads.
  - Google search.
  - **Không** có GitHub, Bilibili, Xiaohongshu, V2EX hay RSS. Ngoài danh sách được hỏi còn có TikTok, Instagram, Threads, Bluesky, Pinterest, Truth Social, Twitch, Kick, Snapchat, TikTok Shop.
  - Nguồn: [scrapecreators-api/SKILL.md](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/scrapecreators-api/SKILL.md)
- "Public-data only — ScrapeCreators extracts public social data. Do not promise logged-in/private data." — [README](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/README.md)

**SamurAIGPT/open-ai-social-agent**
- Bộ 6 "sub-agent" dạng SKILL.md (social-project-setup, social-listening, creator-discovery, multi-platform-publishing, trend-discovery, platform-research). Tất cả dựa trên MuAPI (MCP hoặc REST). Repo không có code. — [README](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/README.md)
- Truy cập dữ liệu:
  - `social.search_posts` (keyword/hashtag) chỉ cho **TikTok, Instagram, YouTube**. Reddit và LinkedIn "have no routed search capability at all". X và Threads không có.
  - `social.read_posts` lấy post của account đã biết trên TikTok, IG, FB và Reddit (cấp subreddit).
  - Các task scraping theo username: `twitter-fetch-posts`, `facebook-fetch-reels`… dùng provider bên thứ ba (TOKAPI, TWITTER_SCRAPER…).
  - Nguồn: [references/muapi-social-tools.md](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/references/muapi-social-tools.md)
- Không có GitHub, Bilibili, Xiaohongshu, V2EX, RSS, và không có web search riêng ("host web/data required"). — [README](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/README.md)
- Mâu thuẫn nội bộ: README nói `social.read_posts` "coded server-side but **not yet deployed to production**" (ngày 2026-09-09). File reference lại nói "`social.read_posts` is live on Muapi". — [README](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/README.md) và [muapi-social-tools.md](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/references/muapi-social-tools.md)

### Inferences
- Ma trận nền tảng × cách truy cập. Ký hiệu: OSS = mã nguồn mở/miễn phí, OCLI = OpenCLI cùng cookie đăng nhập trong trình duyệt riêng, SERP = Google `site:` qua Bright Data, SCAPI = ScrapeCreators API trả phí, MU = MuAPI.

| Nền tảng | Agent-Reach | Bright Data | ScrapeCreators | SamurAIGPT |
|---|---|---|---|---|
| Facebook | OCLI, experimental, chỉ search/profile | — | SCAPI (posts, groups, comments, ads) | MU (reels theo username) |
| YouTube | yt-dlp + Whisper | — | SCAPI (search, comments, transcript) | MU (search_posts, shorts) |
| Reddit | OCLI (login) + public web fallback | SERP snippet | SCAPI (search, comments) | MU read_posts (subreddit), không có search |
| GitHub | gh / REST API | — | — | — |
| X/Twitter | OCLI (login), experimental | SERP snippet | SCAPI (profile, tweets, tweet) | MU (posts theo username) |
| Bilibili | bili-cli / API công khai | — | — | — |
| LinkedIn | OCLI, chỉ jobs | SERP snippet | SCAPI (profile, company posts, post, ads) | — |
| Xiaohongshu | OCLI (login) | — | — | — |
| V2EX | JSON API công khai | — | — | — |
| RSS | Đã gỡ | — | — | — |
| Web search/read | Exa MCP free + Jina Reader | SERP discovery | Google search endpoint | — |

- Cho bài toán tìm pain point app/web, các nguồn giá trị nhất là Reddit comments, YouTube comments, X replies và GitHub issues. Agent-Reach phủ GitHub và YouTube tốt nhưng lấy comment Reddit/X phải qua login. ScrapeCreators phủ comment Reddit, YouTube, FB không cần login nhưng tốn tiền.

### Gaps
- Chưa chạy thử thật bất kỳ backend nào (không có tài khoản hay API key), nên độ tin cậy runtime chỉ suy ra từ code và issue.
- Chưa xác định được MuAPI hiện tại thật sự đã bật `social.read_posts` hay chưa, vì hai tài liệu trong repo mâu thuẫn nhau.

---

## 2. Kiến trúc: ngôn ngữ, module chính, agent framework, cấu trúc output, logic phân tích insight

### Takeaway
Agent-Reach là một tầng truy cập dữ liệu, không có phân tích. Nó đáng học ở "channel → action → backend list có fallback" và JSON envelope có error code. Bright Data là pipeline LangGraph 8 node, có schema Pydantic cho classify, synthesize và brief, rất sát nhu cầu. Tuy vậy phần heuristic còn thô (regex tag, sentiment mặc định "neutral"). Hai repo skill chỉ có prompt và template output. Template `product-demand-research` của ScrapeCreators là thứ khớp nhất với bài toán pain point.

### Cited Findings

**Agent-Reach**
- Python ≥3.10, khoảng 10k dòng. Dependencies lõi chỉ gồm `requests`, `loguru`, `pyyaml`, `yt-dlp`. Entry point `agent-reach = agent_reach.cli:main`. — [pyproject.toml](https://github.com/Panniantong/Agent-Reach/blob/main/pyproject.toml)
- Module chính: `channels/*.py` (mỗi nền tảng một file), `backends/opencli.py`, `backends/cloak.py`, `runtime/dispatch.py`, `runtime/result.py`, `runtime/browser.py`, `runtime/cdp.py`, `runtime/manage.py`, `transcribe.py`. Skill cho agent nằm ở `agent_reach/skill/SKILL.md`. — [cây thư mục repo](https://github.com/Panniantong/Agent-Reach/tree/main/agent_reach)
- Mẫu thiết kế: `Channel` khai báo `can_handle(url)`, `level` và `actions`. Mỗi `Action` có `params` và một danh sách **backends có thứ tự** `(label, method)`: "the dispatcher tries them in order and falls back on retryable errors". Action còn có `live_test` để `agent-reach check` gọi thật và `public_web` để thử web công khai trước. — [channels/base.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/base.py)
- Output: mỗi lệnh in **đúng 1 JSON** `{schema_version, ok, channel, action, backend, items, meta, error}`. Mỗi item có `title, url, author, published_at, text, raw`. Error code gồm `NEED_SETUP, NEED_LOGIN, UPSTREAM_BROKEN, TIMEOUT, RATE_LIMITED, PLATFORM_BLOCKED, NOT_FOUND, BAD_INPUT`. `FINAL_CODES` (không thử backend khác) gồm NOT_FOUND, BAD_INPUT, PLATFORM_BLOCKED, RATE_LIMITED, NEED_LOGIN. — [runtime/result.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/runtime/result.py)
- Agent framework: không phụ thuộc framework nào. Agent gọi qua CLI cùng skill markdown. Entry MCP server cũ đã bị gỡ ("MCP server entry" trong mục Removed). Commit 2026-11-22 thêm hướng dẫn trong skill "short-circuit to Agent Reach MCP when mounted in session", nhưng không có MCP server nào được ship trong package. — [CHANGELOG](https://github.com/Panniantong/Agent-Reach/blob/main/CHANGELOG.md), git log
- Không có logic sentiment, pain point hay clustering. Đây đơn thuần là công cụ truy cập. — đọc toàn bộ `agent_reach/` (không có module phân tích)

**Bright Data Eye Data**
- Backend dùng Python 3.11, FastAPI, SSE, LangGraph (8 node), LangChain OpenAI/NVIDIA, **NVIDIA NeMo Agent Toolkit `nvidia-nat==1.5.0`** (bọc graph thành endpoint OpenAI-compatible `/v1/chat/completions` và WebSocket), NeMo Guardrails, SQLAlchemy async và asyncpg (Neon Postgres). Frontend dùng Next.js 16, React 19, Drizzle. — [pipeline/pyproject.toml](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pyproject.toml), [nat_config.yaml](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/nat_config.yaml)
- Module: `graph/nodes/{plan,search,collect,rank,analyze,synthesize,render,persist}.py`, `brightdata/{client,serp,scraper}.py`, `llm/{client,schemas}.py`, `prompts/*.md` (plan, categorize, synthesize, impact, artifacts, chat…), `db/*`, `guardrails/`. — [cây thư mục pipeline](https://github.com/brightdata/social-listening-agent/tree/main/eye-data/pipeline/pipeline)
- Plan: LLM (mặc định `moonshotai/kimi-k2.5` qua OpenRouter) sinh N keyword ngắn 1–4 từ, ưu tiên "user opinions, complaints, praise, comparisons, switching intent". Nếu LLM lỗi thì fallback sang keyword heuristic. — [prompts/plan.md](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/prompts/plan.md), [config.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/config.py)
- Search: SERP song song với Semaphore(10). Mục tiêu 30 kết quả/nền tảng, discovery 15. Chuẩn hóa URL X/LinkedIn, bỏ tham số tracking, gỡ redirect Google. `_pick_diverse` giới hạn tối đa 2 kết quả/domain. — [search.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/graph/nodes/search.py), [serp.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/brightdata/serp.py)
- Rank: `rank = 0.42·relevance + 0.32·recency + 0.14·engagement + 0.12·richness`. Relevance là mức trùng token với topic. Engagement **suy từ pattern URL** (`/r/`, `/comments/`, `/status/`), không phải số like thật. — [scoring.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/scoring.py)
- Analyze: chạy heuristic trước. Regex chia 11 tag risk/opp: pricing, performance, reliability, support, feature_gap, feature_request, integration, compliance, trust, community_love, switching_intent. Sentiment heuristic **luôn là "neutral" 0.5**. Sau đó LLM classify theo batch 16, tối đa 25 batch song song (temperature 0.1). Schema `PostCategorization{postId, category, summary, sentiment, relevance, relevanceReason, sentimentConfidence, importance, urgency, reason, tags[]}`. Kết quả LLM được merge đè lên heuristic. — [analysis.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/analysis.py), [graph/nodes/analyze.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/graph/nodes/analyze.py), [llm/schemas.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/llm/schemas.py)
- Synthesize: heuristic nhóm theo tag đầu tiên thành narrative (title cố định như "Pricing Friction", "Feature Gaps", "Switching Intent"), tính momentum rising/steady/fading theo số post trong 24h/72h. Brief có sentiment distribution, top risks/opportunities và 5 "recommended_actions" **hard-coded**. LLM synthesize (`SynthesizeOutput`) sau đó merge vào. — [synthesis.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/synthesis.py), [graph/nodes/synthesize.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/graph/nodes/synthesize.py)
- Prompt `impact.md` mở rộng evidence graph và bắt buộc "Every new edge must cite evidence IDs", "Keep confidence <= 0.45 for hypotheses". — [prompts/impact.md](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/prompts/impact.md)
- Persist: 6–7 bảng (sessions, session_events, session_posts, session_post_analysis, session_narratives, session_briefs). README nhấn mạnh "any session is fully replayable". — [README](https://github.com/brightdata/social-listening-agent/blob/main/README.md)
- Guardrails: input rail gọi `google/shieldgemma-9b` để chặn query doxxing/harassment nhưng vẫn cho phép "complaints about X". — [guardrails/config.yml](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/guardrails/config.yml)

**ScrapeCreators skills**
- Repo chỉ có Markdown cùng `scripts/validate-skills.py` (50 dòng). Plugin `.claude-plugin/plugin.json` v1.0.0. Hai lớp: `scrapecreators-api` (routing intent → endpoint, pagination cursor từng nền tảng, credit cost), và 12 workflow skill dùng lớp đó làm data layer. — [README](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/README.md), [plugin.json](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/.claude-plugin/plugin.json)
- `product-demand-research`:
  - Tín hiệu cần trích: repeated complaints, "I wish" / "is there a tool" / "how do I", workarounds/spreadsheets, alternatives, buying intent, objections, exact words.
  - Workflow: query/synonyms → search → pull comments/transcripts → cluster → "Score demand by frequency, intensity, recency, and willingness-to-pay hints".
  - Output: Verdict (Strong/Medium/Weak + Confidence), bảng `Pain | Evidence | Exact language | Source`, Alternatives, Objections, Messaging, Product Ideas.
  - Nguồn: [skills/product-demand-research/SKILL.md](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/product-demand-research/SKILL.md)
- `comment-mining`: phân 9 bucket (questions, objections, complaints/pain points, praise, confusion, requests/feature ideas, buying intent, controversy, jokes/memes). Theme được chấm theo frequency × intensity. Guardrail: "Separate one loud comment from a repeated pattern", "For Reddit, read both the original post and comments". — [skills/comment-mining/SKILL.md](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/comment-mining/SKILL.md)

**SamurAIGPT**
- Repo chỉ có Markdown (1.319 dòng). SKILL.md có frontmatter `status: blueprint`, `muapi_capabilities`, `permissions: read-only`. — [agents/social-listening/SKILL.md](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/agents/social-listening/SKILL.md)
- Các quy tắc quyết định đáng chú ý:
  - Chỉ gắn cờ theme "needs attention" khi theme đó chiếm ">15% of a complete, clearly scoped sample" và ">60% negative".
  - Sentiment do LLM suy ra phải gắn nhãn `assistant-derived`.
  - "Report zero only when the requested scope was supported and the response was complete"; nền tảng không được hỗ trợ thì ghi là "unknown".
  - Nguồn: [social-listening/SKILL.md](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/agents/social-listening/SKILL.md), [guides/compare-social-samples-without-overclaiming.md](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/guides/compare-social-samples-without-overclaiming.md)

### Inferences
- Không repo nào dùng OpenAI Agents SDK. Bright Data dùng LangGraph + NAT, nhưng phần lõi của nó (node là hàm async nhận state dict, gọi `chat_json(system, user, PydanticModel)`) dễ port sang OpenAI Agents SDK với `output_type=PydanticModel`.
- Phân tích của Bright Data chạy trên snippet SERP (khoảng 1–2 câu), nên chất lượng pain point sẽ thấp. Pipeline của mình cần bước "fetch full post + comments" mà repo này bỏ qua.

### Gaps
- Chưa đọc chi tiết `nat_adapter.py` (330 dòng) và `rendering.py`, tức phần render graph/timeline. Hai phần này không quan trọng cho backend.

---

## 3. Dependencies, chi phí, license, stars/hoạt động, độ trưởng thành, issue đã biết

### Takeaway
Agent-Reach rất phổ biến (khoảng 119k stars, 205 issue mở) và hoạt động mạnh (commit 2026-11-24, release v1.6.1 ngày 2026-11-01). Nó miễn phí, nhưng issue tracker đầy lỗi trình duyệt, Windows và chặn nền tảng. Bright Data là demo 8 commit, ngừng từ tháng 4/2026 và **không có LICENSE**. ScrapeCreators khoảng 9.2k stars, MIT, ngừng từ 2026-08-26, và có các issue về endpoint chết. SamurAIGPT gần như không có người dùng (4 stars).

### Cited Findings
- **Agent-Reach:**
  - Số liệu: 119.111 stars, 10.783 forks, 205 issue mở, MIT, tạo 2026-02-24, pushed 2026-12-04, commit cuối trên main 2026-11-24, 279 commit (theo depth clone), release v1.6.1 ngày 2026-11-01. — `gh api repos/Panniantong/Agent-Reach`, `gh release list` (2026-12-10)
  - Chi phí: miễn phí. Exa MCP và Jina dùng tier free. Groq/OpenAI key chỉ cần cho phần chuyển giọng nói. GitHub token tùy chọn. Có `configure proxy`. — [README_en](https://github.com/Panniantong/Agent-Reach/blob/main/docs/README_en.md), [runtime/cli.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/runtime/cli.py)
  - Dependency ngoài Python: Node, OpenCLI 2.0.3 (npm), Chrome/CloakBrowser, bili-cli. Binary CloakBrowser có license riêng: "Do not describe the binary as MIT/open-source". — [docs/cloakbrowser.md](https://github.com/Panniantong/Agent-Reach/blob/main/docs/cloakbrowser.md)
  - Cảnh báo: "The PyPI package named `agent-reach` is NOT this project". — [README_en](https://github.com/Panniantong/Agent-Reach/blob/main/docs/README_en.md)
  - Độ trưởng thành: "28 of 40 actions passed real acceptance before release; these shipped untested…: Reddit (test network blocked), Instagram (rate limited), Bilibili subtitles, LinkedIn…". Classifier PyPI ghi "Development Status :: 4 - Beta". — [CHANGELOG](https://github.com/Panniantong/Agent-Reach/blob/main/CHANGELOG.md), [pyproject.toml](https://github.com/Panniantong/Agent-Reach/blob/main/pyproject.toml)
  - Issue gần đây (tháng 11–12/2026):
    - [#1069](https://github.com/Panniantong/Agent-Reach/issues/1069): Reddit trả HTTP 403 "blocked by network security" ngay cả sau khi login.
    - [#1051](https://github.com/Panniantong/Agent-Reach/issues/1051): YouTube lỗi "The page needs to be reloaded" vì pin yt-dlp 2026.8.19.
    - [#1073](https://github.com/Panniantong/Agent-Reach/issues/1073): Instagram 404 dù đã login.
    - [#1057](https://github.com/Panniantong/Agent-Reach/issues/1057): path traversal ở GitHub channel, request đi tới route API ngoài repo bằng token của user.
    - [#1012](https://github.com/Panniantong/Agent-Reach/issues/1012): fallback Chrome hỏng trong Docker/non-root ("No usable sandbox").
    - [#1032](https://github.com/Panniantong/Agent-Reach/issues/1032): Twitter search không login luôn fail vì Exa bỏ qua `site:x.com`.
    - [#1025](https://github.com/Panniantong/Agent-Reach/issues/1025), [#964](https://github.com/Panniantong/Agent-Reach/issues/964): `ok: true` dù trang trả 404 hoặc là trang chặn.
    - [#962](https://github.com/Panniantong/Agent-Reach/issues/962), [#1047](https://github.com/Panniantong/Agent-Reach/issues/1047): CloakBrowser không tương thích Playwright mới hoặc macOS 26.
    - [#774](https://github.com/Panniantong/Agent-Reach/issues/774): trên VPS, yt-dlp bị "Sign in to confirm you're not a bot", và "every step of the current fallback chain… fails together".
  - Issue nhiều comment nhất từ trước tới nay: [#33](https://github.com/Panniantong/Agent-Reach/issues/33) (Twitter không dùng được), [#108](https://github.com/Panniantong/Agent-Reach/issues/108) (XHS mất login), [#498](https://github.com/Panniantong/Agent-Reach/issues/498) (XHS cảnh báo khóa tài khoản sau 2 ngày). — `gh search issues --sort comments`
- **Bright Data Eye Data:**
  - Số liệu: 18 stars, 4 forks, 1 issue (spam quảng cáo SerpBase), tạo 2026-04-23, commit cuối 2026-04-26 ("fix: bd logo"), tổng **8 commit**. GitHub API báo license `null`. README ghi "See [LICENSE]", nhưng **file LICENSE không tồn tại** trong repo. — `gh api`, clone ngày 2026-12-10; [README](https://github.com/brightdata/social-listening-agent/blob/main/README.md); [issue #1](https://github.com/brightdata/social-listening-agent/issues/1)
  - Chi phí Bright Data SERP API: Free Tier 5K request, pay-as-you-go **$1.5/1K request**, Scale $499/tháng gồm 380K request. — [brightdata.com/pricing/serp](https://brightdata.com/pricing/serp)
  - Web Unlocker: $1.5/1K, Scale $499/tháng gồm 383K. — [brightdata.com/pricing/web-unlocker](https://brightdata.com/pricing/web-unlocker)
  - Phải trả thêm LLM (OpenRouter mặc định), Neon Postgres, và tùy chọn NVIDIA NIM cho guardrails. — [config.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/config.py)
- **ScrapeCreators skills:**
  - Số liệu: 9.191 stars, 370 forks, 9 issue mở, MIT (license thêm qua PR #6), tạo 2026-06-06, commit cuối **2026-08-26**, 7 commit. — `gh api`, [LICENSE](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/LICENSE)
  - Giá: phần lớn endpoint 1 credit/request. `/v1/tiktok/user/audience` tốn 26 credit, Google company ads kèm chi tiết tốn 25. — [scrapecreators-api/SKILL.md](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/scrapecreators-api/SKILL.md)
  - Tài khoản mới được 100 credit free, credit mua rồi không hết hạn. — [scrapecreators.com/credits-never-expire](https://scrapecreators.com/credits-never-expire)
  - Gói giá được báo là $47/25K credit và $497/500K (khoảng $1.88 và $0.99/1K request). Con số này lấy từ blog marketing của ScrapeCreators qua kết quả tìm kiếm, tôi chưa xác minh được trên trang giá chính thức (URL /pricing trả 404). — [scrapecreators.com/blog/pay-as-you-go-social-media-scraping-api](https://scrapecreators.com/blog/pay-as-you-go-social-media-scraping-api)
  - Issue:
    - [#11](https://github.com/ScrapeCreators/social-media-research-skills/issues/11): skill trỏ tới 5 endpoint đã không còn tồn tại (404), ví dụ `/v1/twitter/user/tweets` nay là `/v1/twitter/user-tweets`, `/v1/youtube/channel/videos` nay là `/v1/youtube/channel-videos`.
    - [#12](https://github.com/ScrapeCreators/social-media-research-skills/issues/12): endpoint hashtags popular đã chết.
    - [#9](https://github.com/ScrapeCreators/social-media-research-skills/issues/9): sai path credit balance.
    - [#7](https://github.com/ScrapeCreators/social-media-research-skills/issues/7): báo cáo scan bảo mật skill.
- **SamurAIGPT:**
  - Số liệu: 4 stars, 3 forks, 0 issue, MIT, tạo 2026-08-26, commit cuối **2026-09-29**, 10 commit. Trạng thái các sub-agent research là "Blueprint". — `gh api`, [README](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/README.md)
  - Cần MuAPI. Repo không ghi giá. — [README](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/README.md)

### Inferences
- Lý do có 119k stars của Agent-Reach là "zero API fees" và cài bằng một câu lệnh. Số issue mở cho thấy duy trì ổn định trên server headless là khó. Hầu hết lỗi nằm ở tầng trình duyệt và login, và đó chính là tầng một backend FastAPI chạy trong container không nên phụ thuộc.
- Bản Bright Data không có LICENSE thì về mặt pháp lý không được copy code nguyên văn (mặc định là all rights reserved). Chỉ nên học ý tưởng và tự viết lại.
- Các endpoint chết trong skill ScrapeCreators chứng tỏ skill markdown tĩnh dễ lệch so với API. Nếu dùng ScrapeCreators thì nên gọi trực tiếp theo OpenAPI spec, không phụ thuộc bảng routing trong SKILL.md.

### Gaps
- Không tìm thấy bảng giá MuAPI cho các task social.
- Trang giá chính thức của ScrapeCreators không fetch được, nên giá gói chỉ có từ blog của chính họ.
- Không có số liệu tải về PyPI, vì Agent-Reach cố ý không publish lên PyPI.

---

## 4. Rủi ro: khóa tài khoản, ToS, độ mong manh

### Takeaway
Agent-Reach có rủi ro tài khoản cao nhất. Nó chủ động dùng cookie tài khoản thật (thường là tài khoản chính) trong trình duyệt anti-detect, và đã có báo cáo XHS cảnh báo khóa tài khoản chỉ sau 2 ngày. Bright Data và ScrapeCreators đẩy rủi ro ToS/ban sang nhà cung cấp, đổi lại phải trả tiền, và (với Bright Data) chất lượng dữ liệu nông. SamurAIGPT gặp rủi ro "không có dữ liệu" hơn là rủi ro bị ban.

### Cited Findings
- Agent-Reach tự cảnh báo: "The copied login is usually your main account, so switching to a secondary one is recommended" và "platforms may restrict accounts used for automation". — [README_en](https://github.com/Panniantong/Agent-Reach/blob/main/docs/README_en.md)
- XHS: "小红书的封号警告来得很快，才用了2天" (cảnh báo khóa tài khoản đến rất nhanh, mới dùng 2 ngày), sau "问了不到15次吧" (hỏi chưa đến 15 lần). — [issue #498](https://github.com/Panniantong/Agent-Reach/issues/498)
- Error code `PLATFORM_BLOCKED` kèm hint: "Stop automation. Keep this profile; the user must resolve the platform verification in the official page. Do not switch backends or retry." — [runtime/result.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/runtime/result.py)
- Sự mong manh thể hiện qua lịch sử: Instagram từng bị gỡ ("aggressive anti-scraping measures broke all available open-source tools"). Các backend xhs-cli, rdt-cli, twitter-cli bị gỡ vì "they read browser cookies by themselves". Các channel WeChat và RSS cũng đã bị gỡ. — [CHANGELOG](https://github.com/Panniantong/Agent-Reach/blob/main/CHANGELOG.md)
- Reddit bị chặn theo IP hoặc network ("blocked by network security", 403) kể cả khi đã login. — [issue #1069](https://github.com/Panniantong/Agent-Reach/issues/1069)
- YouTube trên VPS bị bot-check, cả chuỗi fallback hỏng cùng lúc. — [issue #774](https://github.com/Panniantong/Agent-Reach/issues/774)
- Rủi ro bảo mật: path traversal ở GitHub channel có thể dùng token của user cho route ngoài phạm vi. — [issue #1057](https://github.com/Panniantong/Agent-Reach/issues/1057)
- Bright Data quảng cáo Web Unlocker để "scrape the sites that block everyone else (Reddit, X, LinkedIn…)" và nêu "Full compliance posture (GDPR, CCPA, SOC2, ISO)". — [README](https://github.com/brightdata/social-listening-agent/blob/main/README.md)
- ScrapeCreators: chỉ dữ liệu public. Có giới hạn chất lượng, ví dụ Twitter chỉ "~100 most popular tweets", FB chỉ 3 post/trang, transcript chỉ cho video dưới 2 phút, tên subreddit phân biệt hoa thường. — [scrapecreators-api/SKILL.md](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/scrapecreators-api/SKILL.md)
- SamurAIGPT: cảnh báo không được gọi `social.sentiment_analysis` và không được trình bày mẫu keyword như "total brand mention volume". — [muapi-social-tools.md](https://github.com/SamurAIGPT/open-ai-social-agent/blob/main/references/muapi-social-tools.md)

### Inferences
- Với backend đa người dùng chạy theo lịch, mô hình "cookie của tài khoản cá nhân trong trình duyệt" của Agent-Reach không phù hợp. Không mở rộng được, vi phạm ToS của Reddit/X/FB/LinkedIn về automation, và một lần ban là mất tài khoản. Chỉ nên dùng các channel không cần login của nó: GitHub, YouTube, V2EX, Bilibili search, web.
- Dùng API bên thứ ba (ScrapeCreators, Bright Data) không loại bỏ hoàn toàn rủi ro ToS. Nó chuyển rủi ro kỹ thuật (ban, captcha) sang nhà cung cấp, còn rủi ro pháp lý khi lưu trữ dữ liệu người dùng vẫn thuộc về mình. Đây là suy luận, không có nguồn pháp lý cụ thể trong phạm vi research này.
- Reddit vẫn có official Data API, và với Reddit nên ưu tiên con đường chính thức đó. Ghi chú: tôi không kiểm điều khoản Reddit API trong phiên này.

### Gaps
- Không có số liệu định lượng về tỉ lệ bị ban của Reddit/X khi dùng OpenCLI.
- Chưa kiểm ToS cụ thể của từng nền tảng hay chính sách sử dụng hợp pháp của ScrapeCreators.

---

## 5. Phần nào tái sử dụng được (thư viện, subprocess, MCP) từ backend Python, và ý tưởng nào nên copy?

### Takeaway
Nên dùng lại Agent-Reach dưới dạng **subprocess CLI → JSON**, nhưng chỉ cho các channel không cần login (GitHub, YouTube, V2EX, Bilibili, web). Dùng ScrapeCreators API (gọi thẳng bằng httpx, không qua skill) cho comment Reddit, YouTube, FB, X. Copy kiến trúc pipeline và các Pydantic schema của Bright Data (viết lại, vì không có license), và copy template/rubric pain point của ScrapeCreators cùng quy tắc chống overclaim của SamurAIGPT vào prompt của OpenAI Agents SDK.

### Cited Findings
- Agent-Reach dùng làm subprocess được: "Every unified command prints exactly one JSON object", agent "branch on `ok` and `error.code`; they should never need to parse upstream output". — [runtime/result.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/runtime/result.py)
- Agent-Reach có `agent-reach channels`, `doctor`, `check` (live test từng backend), và mọi trạng thái nằm trong `~/.agent-reach/`. — [README_en](https://github.com/Panniantong/Agent-Reach/blob/main/docs/README_en.md), [channels/base.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/base.py)
- Có thể import trực tiếp vì là package Python MIT, dependencies nhẹ. Ví dụ hàm `_exa_call` gọi Exa MCP free, `_parse_jina`, V2EX API wrapper, GitHub REST fallback. — [channels/web.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/web.py), [channels/v2ex.py](https://github.com/Panniantong/Agent-Reach/blob/main/agent_reach/channels/v2ex.py), [LICENSE](https://github.com/Panniantong/Agent-Reach/blob/main/LICENSE)
- ScrapeCreators có OpenAPI spec cho từng endpoint (`https://docs.scrapecreators.com/{path}/openapi.json`) và tích hợp MCP chính thức (docs.scrapecreators.com/integrations/mcp). — [scrapecreators-api/SKILL.md](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/scrapecreators-api/SKILL.md), [README](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/README.md)
- Bảng cursor phân trang theo nền tảng (`after` cho Reddit, `continuationToken` cho YouTube, `cursor` cho FB…). — [scrapecreators-api/SKILL.md](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/scrapecreators-api/SKILL.md)
- Mẫu query SERP `site:` + `inurl:` và bộ từ khóa discovery "review/feedback/complaint/forum" của Bright Data. — [search.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/graph/nodes/search.py)
- Bright Data tách model rẻ cho classify (`qwen2.5-coder-32b`) với model mạnh cho plan (`kimi-k2.5`). — [config.py](https://github.com/brightdata/social-listening-agent/blob/main/eye-data/pipeline/pipeline/config.py)

### Inferences

**Tái sử dụng trực tiếp:**
1. **Agent-Reach qua subprocess.** `asyncio.create_subprocess_exec("agent-reach", ch, action, ...)`, parse JSON envelope, map `error.code` sang retry/skip. Chỉ bật github, youtube (search, subtitle), v2ex, bilibili (search/hot), web (Exa/Jina). **Không** bật reddit, twitter, facebook, xiaohongshu trên server. Cần pin version và tự nâng yt-dlp (xem #1051). Lưu ý YouTube trên VPS hay bị bot-check (#774), nên chuẩn bị fallback bằng ScrapeCreators transcript/comments.
   - Cách khác: import trực tiếp vài hàm nhỏ (Exa MCP call, Jina parse, V2EX, GitHub) vào module của mình. Nhẹ hơn và tránh kéo theo Node/Chrome.
2. **ScrapeCreators REST qua httpx** cho Reddit search/comments, YouTube comments, FB post comments, X tweets, LinkedIn posts. Sinh client từ OpenAPI spec, không tin bảng trong SKILL.md (issue #11). Có thể dùng MCP server chính thức của họ làm tool cho OpenAI Agents SDK (`MCPServerStreamableHttp`/SSE), nhưng gọi trực tiếp thì kiểm soát chi phí tốt hơn.
3. **Bright Data SERP** (tùy chọn) làm tầng discovery rẻ để tìm URL thread Reddit/X/LinkedIn theo topic ($1.5/1K), sau đó lấy full nội dung bằng ScrapeCreators hoặc Reddit API.

**Ý tưởng nên copy (tự viết lại):**
- *Từ Agent-Reach:* registry `Channel → Action → [backends có thứ tự]` + `live_test` + `doctor`. Envelope thống nhất `{ok, channel, action, backend, items[{title,url,author,published_at,text,raw}], meta, error{code,message,hint}}`. Phân loại lỗi FINAL và retryable. Phát hiện trang anti-bot để không trả `ok:true` giả (các issue #964 và #1025 cho thấy đây là lỗi thật cần tránh). Mỗi item nên lưu vào MongoDB đúng theo schema này cùng trường `raw`.
- *Từ Bright Data:* pipeline `plan → search → collect/dedup → rank → analyze (batch + concurrency) → synthesize → persist`. Lưu event log để replay session (rất hợp MongoDB: collection `sessions`, `session_events`, `posts`, `post_analyses`, `narratives`, `briefs`). Schema `PostCategorization` (thêm `importance`, `urgency`, `relevance` yes/no). Quy tắc "mỗi claim phải cite evidence ID". Fallback heuristic khi LLM lỗi. Giới hạn 2 kết quả/domain để đa dạng hóa. **Không copy:** engagement suy từ URL, sentiment mặc định neutral, recommended actions hard-code, và việc chỉ phân tích snippet.
- *Từ ScrapeCreators:* template `product-demand-research` (Verdict + bảng Pain/Evidence/Exact language/Source), 9 bucket của `comment-mining`, và rubric chấm "frequency, intensity, recency, willingness-to-pay". Đây là spec gần đúng cho `output_type` Pydantic của agent "PainPointExtractor" và "OpportunityScorer".
- *Từ SamurAIGPT:* ngưỡng "theme >15% mẫu + >60% negative" mới flag, nhãn `assistant-derived`, và phân biệt "zero" với "unknown" khi nền tảng không được hỗ trợ. Nên đưa vào guardrail hoặc system prompt của agent tổng hợp báo cáo.

### Gaps
- Chưa thử Agent-Reach trong Docker non-root. Issue #1012 cho thấy channel cần trình duyệt sẽ hỏng, còn các channel HTTP thuần nhiều khả năng chạy được (suy luận).
- Chưa xác minh MCP server của ScrapeCreators có tương thích với OpenAI Agents SDK hay không.

---

## 6. Bảng so sánh và khuyến nghị

### Takeaway
Chọn **Agent-Reach (channel không login) + ScrapeCreators API** làm tầng thu thập, và **tự viết pipeline phân tích theo khuôn Bright Data**, dùng rubric ScrapeCreators và guardrail SamurAIGPT. Không dùng SamurAIGPT làm nguồn dữ liệu. Không fork code Bright Data vì không có license.

### Cited Findings
- Số liệu trong bảng lấy từ các mục 1–4 ở trên. Nguồn: `gh api` ngày 2026-12-10 và các file đã dẫn.

| Tiêu chí | Agent-Reach | brightdata/social-listening-agent | ScrapeCreators skills | SamurAIGPT open-ai-social-agent |
|---|---|---|---|---|
| Loại | CLI/thư viện truy cập dữ liệu (Python) | App demo end-to-end (LangGraph + Next.js) | Skill Markdown + API trả phí | Skill Markdown + MuAPI |
| Stars / commit cuối | ~119k / 2026-11-24 (v1.6.1 ngày 2026-11-01) | 18 / 2026-04-26 (8 commit) | ~9.2k / 2026-08-26 | 4 / 2026-09-29 |
| License | MIT (binary CloakBrowser license riêng) | **Không có** | MIT | MIT |
| Facebook | OCLI login, search/profile | — | ✅ posts/groups/comments/ads | Reels theo username |
| YouTube | ✅ yt-dlp (search/sub/Whisper) | — | ✅ search/comments/transcript | search_posts/shorts |
| Reddit | OCLI login (hay bị 403) | SERP snippet | ✅ search/comments | subreddit (chưa chắc live) |
| GitHub | ✅ gh/REST | — | — | — |
| X/Twitter | OCLI login, experimental | SERP snippet | ✅ (~100 tweet phổ biến) | posts theo username |
| Bilibili / XHS / V2EX | ✅ / OCLI login / ✅ | — | — | — |
| LinkedIn | chỉ jobs | SERP snippet | ✅ profile/company posts | — |
| RSS | đã gỡ | — | — | — |
| Web search/read | Exa MCP free + Jina | SERP discovery | Google search | — |
| Phân tích insight | Không có | Có: classify, narrative, brief, graph | Prompt/template (pain points, VOC) | Prompt + quy tắc chống overclaim |
| Chi phí | Free (+ Groq/OpenAI cho STT) | SERP $1.5/1K + LLM + Postgres | ~1 credit/req (khoảng $1–1.9/1K theo blog SC) | MuAPI (không rõ giá) |
| Rủi ro ban/ToS | **Cao** (cookie tài khoản thật) | Thấp (SERP) | Thấp với mình (provider gánh) | Thấp, nhưng dữ liệu ít |
| Độ mong manh | Cao (trình duyệt, Windows, upstream) | Thấp nhưng dữ liệu nông | Trung bình (endpoint đổi path) | Cao (capability "blueprint") |
| Dùng lại từ Python | subprocess JSON / import hàm | Viết lại ý tưởng | httpx + OpenAPI / MCP | Chỉ copy prompt |

### Inferences
**Khuyến nghị:**
1. **Adopt (dùng ngay):**
   - Agent-Reach v1.6.x qua subprocess cho GitHub (issues/discussions là nguồn pain point dev-tool), YouTube search và subtitle, V2EX, Bilibili search, web search/read. Nên pin version và có health-check định kỳ bằng `agent-reach check`.
   - ScrapeCreators REST cho comment Reddit, YouTube, FB và tweet X/LinkedIn.
2. **Copy kiến trúc:**
   - Envelope và registry fallback backend của Agent-Reach, làm interface `SourceAdapter` trong code của mình.
   - Pipeline 8 bước, event-sourcing và Pydantic schema của Bright Data, port sang OpenAI Agents SDK: PlannerAgent → tool search/fetch → ClassifierAgent (batch) → SynthesizerAgent → OpportunityScorer.
   - Template output pain point, demand verdict và rubric của ScrapeCreators.
   - Quy tắc `assistant-derived`, "unknown ≠ zero" và ngưỡng 15%/60% của SamurAIGPT.
3. **Avoid (tránh):**
   - Các channel cần login của Agent-Reach (Reddit, X, FB, XHS, IG) trên server production.
   - Phân tích chỉ dựa trên snippet SERP như Bright Data.
   - Copy nguyên code Bright Data, vì không có LICENSE.
   - Phụ thuộc vào bảng routing tĩnh trong SKILL.md của ScrapeCreators (endpoint đã chết).
   - Dùng MuAPI/SamurAIGPT làm nguồn dữ liệu (phủ hẹp, trạng thái mâu thuẫn).
4. Lỗ hổng chưa repo nào lấp: (a) Reddit qua official API, (b) Facebook groups ổn định, (c) app store reviews (App Store, Google Play), dù là nguồn pain point quan trọng cho bài toán "đánh giá cơ hội app". Cần nghiên cứu riêng; trong 4 repo này không có nguồn nào.

### Gaps
- Chưa benchmark chi phí thực tế cho một lần quét, ví dụ 1 topic gồm khoảng 300 URL SERP + 90 lần fetch comment. Ước tính thô: khoảng $0.5 SERP + $0.1–0.2 ScrapeCreators + chi phí LLM. Đây là suy luận từ bảng giá, chưa đo thật.
