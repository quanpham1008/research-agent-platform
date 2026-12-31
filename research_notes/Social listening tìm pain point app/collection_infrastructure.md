# Data-Collection Infrastructure for a Pain-Point Social Listening Agent (as of Dec 2026)

Context: Python backend (FastAPI + MongoDB + OpenAI Agents SDK). Research date: 2026-12-10. Many vendor prices were read from pages with no effective date. Treat every price as "seen Dec 2026" and check it again before you buy. Apify Store actor prices are set by third-party developers and change often.

## Which platforms each tool supports reliably (posts, comments, keyword search)

### Takeaway
No single vendor covers everything. Platform-specific social APIs (ScrapeCreators, SocialCrawl, EnsembleData, TikHub) and the Apify Store cover the most social platforms. Bright Data covers fewer platforms, but its scrapers are maintained by the vendor. Firecrawl, Crawl4AI and Jina are general web/page tools, not social-comment tools. The biggest platform-level change is Reddit's 2026 API and RSS shutdown, which any Reddit collection plan must allow for.

### Cited Findings
**Apify Store (marketplace of third-party "Actors")**
- Facebook comments: many competing actors at $0.50–$5.00 per 1k comments (Facebook Comments PPR and memo23 at ~$0.50/1k; chronometrica $1.20/1k; PowerAI $4.99/1k; crawlerbros $5/1k). At least one actor is marked Deprecated, which shows how often actors churn. — [Apify search: memo23](https://apify.com/memo23/facebook-comments-scraper/reviews); [chronometrica](https://apify.com/chronometrica/facebook-comments-scraper); [PowerAI](https://apify.com/powerai/facebook-post-comments-scraper/pricing); [scrapestorm (deprecated)](https://apify.com/scrapestorm/facebook-comments-scraper-all-in-one---pay-per-results/pricing)
- Facebook Groups (public groups, "no login/no cookies" actors): ~$1–$10 per 1k results. Examples: thescrapelab posts+comments for pages/groups/profiles from $1/1k; memo23 public group posts & comments ~$1.5; others $3/1k and $10/1k. — [thescrapelab](https://apify.com/thescrapelab/Apify-Facebook-Post-Scraper); [memo23 groups](https://apify.com/memo23/facebook-public-group-posts-scraper); [unseenuser fb-groups](https://apify.com/unseenuser/fb-groups)
- YouTube comments: a multi-platform "Social Media Comments Scraper" from $0.50 per 1k YouTube comments, charged per comment downloaded. It also covers LinkedIn comments, but no LinkedIn price was listed. — [scrapeforge/social-comments-scraper](https://apify.com/scrapeforge/social-comments-scraper)
- X/Twitter: apidojo Tweet Scraper V2 at $0.40 per 1k tweets. It requires at least 50 tweets per query, limits free users to 5 runs/month of 10 items, and does **not** support single-tweet fetching or conversation/reply scraping. For replies, the developer points users to a separate event-priced "Twitter Scraper Unlimited". Users have raised confusion about pricing changes on the issue tracker. — [apidojo/tweet-scraper](https://apify.com/apidojo/tweet-scraper); [pricing-change issue](https://apify.com/apidojo/tweet-scraper/issues/princing-change-from-nnE7mPnDDDHmvmq77)
- Reddit: many actors at ~$0.14–$5 per 1k (e.g. getanyapi $0.14/1k search, jacquemus $1.29/1k, harshmaur $1.5/1k keyword search, fatihtahta $1.8/1k). Comment-focused actors cost more (from $5/1k). — [getanyapi](https://apify.com/getanyapi/reddit-search-scraper); [jacquemus](https://apify.com/jacquemus/reddit-scraper); [harshmaur](https://apify.com/harshmaur/reddit-search-scraper?fpr=data); [kawsar comments](https://apify.com/kawsar/reddit-comment-scraper/pricing)
- Xiaohongshu (RedNote): zen-studio comments $5.99/1k (replies count as results); ethereal_wool $10/1k; habit.zhou Pro Scraper $3.99/1k results plus a compute fee. — [zen-studio](https://apify.com/zen-studio/rednote-comments-scraper); [ethereal_wool](https://apify.com/ethereal_wool/xiaohongshu-comments-scraper); [habit.zhou](https://apify.com/habit.zhou/xiaohongshu-pro-scraper)
- Bilibili: zinin $0.49 per 1k rows (video/comment/reply, "No Login"); dheerajitbhu $2/1k rows incl. danmaku; hgservices from $1.50/1k; bishi9 $10/1k; nexgendata is listed at both $5 and $20 per 1k (conflicting). — [zinin](https://apify.com/zinin/bilibili-scraper.md); [dheerajitbhu](https://apify.com/dheerajitbhu/bilibili-scraper); [hgservices](https://apify.com/hgservices/bilbili-comments-scraper); [nexgendata](https://apify.com/nexgendata/bilibili-video-comments)
- LinkedIn posts: I found no clear per-1k price for a dedicated LinkedIn posts actor (see Gaps).

**Bright Data Web Scraper API (vendor-maintained scrapers)**
- The scraper library includes Facebook (Pages posts by profile URL; Pages & Profiles), Reddit (posts, discovered by subreddit, keyword or author), X (posts, profiles), YouTube (videos, channels) and LinkedIn (posts by profile, company or article URL). The pricing page lists **no LinkedIn comments scraper**. — [Bright Data Web Scraper pricing](https://brightdata.com/pricing/web-scraper)
- The Bright Data MCP server exposes 60+ tools, including SERP search and page fetch. — [Bright Data MCP FAQ](https://docs.brightdata.com/ai/mcp-server/faqs)

**ScrapeCreators**
- Claims "20+ social platforms": TikTok, Instagram (~20 endpoints), YouTube, Facebook, X, Reddit, LinkedIn, Pinterest, Threads, Truth Social and others. Has comment endpoints (e.g. TikTok). The homepage does not show a general keyword post search for every platform; examples are Instagram user/hashtag/place search, TikTok Ad Library search and LinkedIn job search. — [scrapecreators.com](https://scrapecreators.com/)

**SocialCrawl (verified: it exists)**
- A real product at socialcrawl.dev: a "unified social media data API" for developers and AI agents. It currently claims "95 platforms, 837 endpoints", one API key and one response schema. The operator company is not named on the homepage. — [socialcrawl.dev](https://socialcrawl.dev/)
- Earlier listings gave much smaller figures (21 platforms/108 endpoints; 44/357; 48/381), which suggests fast growth. Coverage claims should be verified per endpoint. — [mcpservers.org](https://mcpservers.org/es/servers/socialcrawl/mcp); [socket.dev](https://socket.dev/npm/package/socialcrawl-mcp); [stork.ai](https://www.stork.ai/en/socialcrawl)
- Per-platform: Facebook 35 endpoints (page profiles, Ad Library search); Reddit 16 (subreddit posts, search); X 28 (profiles, replies with `since_id`, AI search); YouTube 32 (channel, search, transcripts); LinkedIn 78; Xiaohongshu 6 (incl. note search); **Bilibili not listed**. It has a cross-platform `/v1/prism/comments` (2–120 credits), `/v1/search/everywhere` (one search across up to 23 sources, flat 20 credits), and a "Listening" feature that monitors keywords or boolean topics on Reddit, YouTube, X, Naver, Google News, TikTok, Facebook, Threads and LinkedIn. — [socialcrawl.dev](https://socialcrawl.dev/)

**EnsembleData**
- Covers TikTok, Instagram, YouTube, Threads, Reddit, Twitch, Twitter and Snapchat on all plans. Has keyword-search endpoints (1 unit) and post/reply endpoints (2–10 units, some priced per post or reply). No Facebook, LinkedIn or Chinese platforms. — [EnsembleData pricing](https://ensembledata.com/pricing)

**TikHub**
- The homepage claims 16 platforms and 1,000+ endpoints. It names TikTok, Douyin, Instagram, X, Bilibili, YouTube, Reddit, LinkedIn and WeChat. **Xiaohongshu, Weibo and Kuaishou are not named on the homepage** (unverified). — [tikhub.io](https://tikhub.io/)

**Data365**
- Monthly credit subscription covering up to 7 networks. Credit costs per data type are documented in API docs that, per secondary sources, are shared after a sales call. — [twitterapi.io comparison](https://twitterapi.io/blog/data365-alternative); [Ayrshare vs Data365](https://www.ayrshare.com/compare/data365-api-alternative/)

**Reddit platform risk (critical)**
- On 2026-09-30 Reddit announced it would end RSS feeds and public API access. New public API access requests stopped being accepted after **31 Oct 2026**. RSS support ended **13 Nov 2026**. Unregistered apps start losing API access on **12 Jan 2027**, and all remaining public API access ends **March 2027**. Reddit cited large-scale scraping and AI bots as the reason. — [TechCrunch 2026-09-30](https://techcrunch.com/2026/09/30/reddit-is-killing-rss-feeds-ending-public-api-access-because-of-ai-bots/); [TechRepublic](https://www.techrepublic.com/article/news-reddit-rss-public-api-shutdown/); [The Next Web](https://thenextweb.com/news/reddit-rss-feeds-shut-down-old-reddit-ai-scraping); [PPC Land (March 2027)](https://ppc.land/reddit-to-halt-public-data-api-access-in-march-2027-as-14-000-apps-register/)
- One Apify Reddit actor relies on Atom feeds, and its page warns that method may be unreliable. — [santamaria-automations](https://apify.com/santamaria-automations/reddit-scraper?fpr=0khfbz)

### Inferences
- For pain-point mining (comment-heavy), the best coverage per dollar for Western platforms likely comes from Apify actors or unified APIs (SocialCrawl/ScrapeCreators). Bright Data is the safer choice for Facebook/Reddit/X/YouTube posts when reliability matters more than price.
- Reddit scrapers that depend on the official API or RSS will likely break or get pricier in Q1 2027. Scrapers that parse HTML or use residential proxies will probably face more anti-bot pressure. Plan Reddit as a risky source and use a vendor-maintained endpoint (Bright Data or a unified API) instead of a self-built one.
- X replies (where many complaints live) need a different actor from the cheap $0.40/1k Tweet Scraper V2.
- Chinese platforms: for Bilibili, Apify actors (zinin, dheerajitbhu) or TikHub; for Xiaohongshu, Apify actors or SocialCrawl's 6 endpoints. TikHub's Xiaohongshu coverage needs confirming.

### Gaps
- No verified price for a dedicated Apify LinkedIn posts/comments actor. LinkedIn comment coverage at Bright Data is not listed.
- TikHub per-endpoint list for Xiaohongshu/Weibo/Kuaishou could not be confirmed; the Apifox docs URL returned 404.
- No independent benchmark found of success rates or data completeness for these vendors.
- Not verified: the trudax Reddit actor, or the "official" Apify-maintained Facebook/YouTube actors (apify/facebook-posts-scraper, streamers/youtube-comments-scraper) or their current prices.

## Pricing model and realistic cost per research run (~10k posts + 50k comments), free tiers

### Takeaway
At ~60k records per run, expect roughly **$30–$150 on Apify** (depending on actor choice), **~$90 on Bright Data pay-as-you-go**, and a few tens of dollars on per-request unified APIs if comment pagination is efficient. Search-API costs for web discovery are small ($1–$25 per 1k queries). Free tiers are only big enough for prototyping.

### Cited Findings
**Apify platform**
- Plans: Free $0 (includes $5/month usage, $0.20/CU, no card needed, blocked when used up), Starter $19 ($19 usage), Scale $199 ($0.16/CU), Business $999 ($0.13/CU). There is also a "Creator" plan at $1/month with a one-time $500 usage for 6 months, limited to universal Actors. Residential proxy $7–$8/GB. — [Apify pricing](https://apify.com/pricing)
- Pay-per-result actor prices (above) are often "from" prices that drop on higher plans. Some actors add start fees or compute fees on top. — [memo23 FB comments](https://apify.com/memo23/facebook-comments-scraper/api); [habit.zhou](https://apify.com/habit.zhou/xiaohongshu-pro-scraper)

**Bright Data**
- Web Scraper API: free tier 5k records/month (no card); pay-as-you-go **$1.50 per 1k records**; Scale $499/month includes 384k records, then $1.30/1k; Enterprise custom. Billed per successful record. Promo API60 gives 60% off for 3 months. — [Bright Data Web Scraper pricing](https://brightdata.com/pricing/web-scraper)
- MCP/account free tier: 5,000 credits/month in one shared pool across SERP API, Web Unlocker, Web Scraper API, Scraper Studio and Browser API. SERP and Fetch requests cost 1 credit; the Browser API costs 5 credits/MB. Requests fail once the free limit is reached. — [Bright Data MCP FAQ](https://docs.brightdata.com/ai/mcp-server/faqs); [MCP pricing](https://brightdata.com/pricing/mcp-server)

**ScrapeCreators**
- Credit packs: 1 credit = 1 request for most endpoints (some cost more); cached results are free. Freelance $47 for 25k credits (~$1.88/1k requests); Business $497 for 500k (~$0.99/1k); Enterprise custom. Credits never expire. Free: 100 credits, plus up to 1,200 more claimable. — [scrapecreators.com](https://scrapecreators.com/)

**SocialCrawl**
- Credits: Standard endpoints 1 credit (509 endpoints), Advanced 5 (275), Premium 10 (53). Cache hits are free. One-time packs; credits never expire. 100 free credits with no card. Pack prices sit on /pricing and were not captured. — [socialcrawl.dev](https://socialcrawl.dev/)

**EnsembleData**
- Daily-unit subscriptions: Free 50 units/day; Wood $100 (1,500/day); Bronze $200 (5,000/day); Silver $400 (11,000/day); Gold $800 (25,000/day); Platinum $1,400 (50,000/day). Units reset daily at 00:00 UTC; failed requests are not charged. — [EnsembleData pricing](https://ensembledata.com/pricing)

**TikHub**
- A developer doc states a base price of $0.001/request, no charge for non-200 responses, and volume discounts from 1,000 requests/day. Third-party guides cite $0.0005–$0.01 per request depending on the endpoint and ~50 free requests. Datasets cost $2.00 per 1k records (falling to $0.40 at 20M). — [tikhub.io](https://tikhub.io/); [xpoz.ai TikTok API pricing 2026](https://www.xpoz.ai/blog/guides/tiktok-api-pricing-2026/); [apiserpent](https://apiserpent.com/blog/free-tiktok-api)

**Data365**
- Secondary sources (competitors): Basic €300/month for 1 network and 500k credits; Standard €850/month for 3 networks and 1M credits; Custom for up to 7. G2 says pricing is not provided. — [twitterapi.io](https://twitterapi.io/blog/data365-alternative); [G2](https://www.g2.com/products/data365-social-media-api/pricing)

**Oxylabs**
- Web Scraper API entry tier commonly reported at $49/month. Reported tiers conflict (e.g. Micro $49/98k results, Starter $99/220k, Advanced $249/622.5k vs a grid up to $999). One tracker says the pricing page changed three times in five weeks in mid-2026. Billing is per successful result. Free trial ~2k results. All figures are from aggregators. — [usagepricing.com](https://usagepricing.com/blueprint/activity/oxylabs-2026-07-06-scraper-api-four-tiers); [G2](https://www.g2.com/products/oxylabs/pricing); [TrustRadius](https://www.trustradius.com/products/oxylabs-e-commerce-scraper-api-tools/pricing)

**Firecrawl (cloud)**
- Free 1,000 credits/month (2 concurrent); Hobby $19 (5k); Standard $99 (100k); Growth $399 (500k); Scale $749 (1M). Scrape 1 credit/page (+4 for JSON extraction); Search 2 credits per 10 results. Credits roll over only on Scale/Enterprise. Pages that return 403/404 still cost 1 credit. — [Firecrawl pricing](https://www.firecrawl.dev/pricing)

**Jina Reader / Search (now Elastic)**
- 10M free tokens per new key. Reader is billed by output tokens; s.jina.ai costs a fixed ≥10,000 tokens per request. Reader: 20 RPM without a key, 500 RPM with one. Search needs a key (100 RPM). Average latency: Reader 7.9s, Search 2.5s. — [jina.ai/reader](https://jina.ai/reader/)

**Web search APIs (secondary 2026 comparisons; figures disagree)**
- Brave ≈ $5 per 1k requests, with $5/month of free credit (~1k queries) that needs a card. One source says Brave removed its free plan in Feb 2026. Tavily ≈ $5–$8 per 1k credits (basic 1 credit, advanced 2). Exa ≈ $4–$7 per 1k for search, $12–$15 for deep search. Serper ≈ $0.30–$1 per 1k (one-time free allowance). SerpApi Starter $25 for 1k searches/month, falling to ~$3.75/1k at volume. — [apicostcalc](https://apicostcalc.com/blog/exa-vs-tavily-vs-serper-vs-brave-web-search-api-cost.html); [Keirolabs Brave](https://keirolabs.cloud/blogs/comparisons/brave-search-api-pricing-2026); [websearchapi.space](https://websearchapi.space/blog/web-search-api-pricing); [dev.to](https://dev.to/nestdaddy/search-api-pricing-in-2026-what-1000-searches-really-cost-an-ai-agent-40no)
- 10k-query estimates: Serper ~$10, Brave ~$45–50, Tavily ~$80, SerpApi ~$100–150. — [apicostcalc](https://apicostcalc.com/blog/exa-vs-tavily-vs-serper-vs-brave-web-search-api-cost.html); [cloro.dev](https://cloro.dev/comparisons/brave-search-api-alternatives/)
- Apify SERP proxy: $1.70–$2.50 per 1k. — [Apify pricing](https://apify.com/pricing)

### Inferences (cost model for 10k posts + 50k comments = 60k records)
- **Apify, cheapest-actor mix**: 50k comments at ~$0.5–$1.5/1k = $25–$75; 10k posts at ~$0.4–$2/1k = $4–$20. Total **≈$30–$100 per run**, plus small compute/start fees. With premium or Chinese-platform actors ($4–$10/1k comments) it rises to **$200–$500**. A Starter ($19) or Scale ($199) plan would cover 1–5 runs per month.
- **Bright Data PAYG**: 60k × $1.50/1k ≈ **$90 per run**. Scale ($499) covers ~6 runs per month. The free 5k records cover a small pilot only.
- **ScrapeCreators/SocialCrawl**: these charge per request, not per record. If a comments request returns about 20–50 comments (assumed page size; not verified), 50k comments ≈ 1k–2.5k requests, plus a few hundred search/post requests. That is roughly **$3–$10 per run** at ScrapeCreators' $1.88/1k. Advanced/Premium SocialCrawl endpoints (5–10 credits) would multiply this. Verify page sizes before budgeting.
- **EnsembleData**: daily caps matter more than price. 60k records in one run may need a Silver or Gold plan, or a run spread over several days.
- **Free tiers combined** (Apify $5, Bright Data 5k records, Firecrawl 1k pages, Jina 10M tokens, ScrapeCreators ~1.3k credits, SocialCrawl 100 credits) are enough to prototype the pipeline, but not for one full 60k-record run.

### Gaps
- SocialCrawl pack prices (USD per credit) were not captured.
- ScrapeCreators/SocialCrawl comment page sizes per request are unverified, so the per-run estimates for these APIs are assumption-based.
- ZenRows and Decodo/Smartproxy pricing: the search returned no usable data in this session.
- The Exa free allowance is reported inconsistently ($10 credit vs 20k requests).

## Integration: REST API, Python SDK, MCP server; latency; output structure

### Takeaway
Every major option offers a REST API. Most now also offer a hosted MCP server, so they can be connected to the OpenAI Agents SDK directly. For batch collection into MongoDB, a direct REST/SDK call from FastAPI background jobs is more predictable than letting the agent call MCP tools.

### Cited Findings
- **Apify MCP**: hosted at `https://mcp.apify.com` (OAuth or `Authorization: Bearer <APIFY_TOKEN>`), or run locally with `npx -y @apify/actors-mcp-server`. Default tools are actors and docs plus `apify/web-search` and `apify/web-fetch`. `search-actors` and `fetch-actor-details` let the agent discover actors at runtime. `call-actor` waits at most 45s (default 30s) and **returns run status and storage IDs, not the output**; the agent must then call `get-dataset-items`, which supports limit/offset/fields. Individual actors can be loaded as tools named `{username}--{actor-name}`. Rate limit is 20 req/s per user. Agentic payments allow runs without an account using a prepaid, spend-capped token. — [Apify MCP docs](https://docs.apify.com/platform/integrations/mcp)
- **Bright Data MCP**: 60+ tools, drawing on the shared free credit pool. Sources disagree on whether browser tools are on by default. — [Bright Data MCP FAQ](https://docs.brightdata.com/ai/mcp-server/faqs); [MCP overview](https://docs.brightdata.com/ai/mcp-server/overview)
- **ScrapeCreators**: REST with an `x-api-key` header ("no OAuth dance, no SDK required"); Python/JS/cURL samples; MCP at `https://api.scrapecreators.com/mcp`; official CLI, Claude Code skill, n8n node, and Apify Actors. — [scrapecreators.com](https://scrapecreators.com/)
- **SocialCrawl**: REST at `https://www.socialcrawl.dev/v1` (x-api-key or Bearer) with one unified response schema across platforms; hosted MCP at `https://mcp.socialcrawl.dev/mcp` or local `npx -y socialcrawl-mcp`; OpenAPI specs and a machine-readable endpoint catalog; no SDK mentioned. — [socialcrawl.dev](https://socialcrawl.dev/)
- **TikHub**: Python SDK on GitHub; 16 platform-specific MCP servers at `mcp.tikhub.io/{platform}/mcp` (990+ MCP tools). — [tikhub.io](https://tikhub.io/)
- **Jina Reader**: returns clean Markdown or JSON (url, title, content, timestamp) and caches the same URL for 5 minutes. Latency: Reader ~7.9s, Search ~2.5s. — [jina.ai/reader](https://jina.ai/reader/)
- **Firecrawl**: scrape/crawl/map/search/extract endpoints. Rate limits range from 10/min (Free) to 10,000/min (Scale). — [Firecrawl pricing](https://www.firecrawl.dev/pricing)
- **Crawl4AI**: Python, built on Playwright + asyncio, with a Docker API server. The latest PyPI release is v0.9.6 (2026-11-20); ~87.6k GitHub stars as of 2026-11-21. — [PyPI crawl4ai](https://pypi.org/project/crawl4ai/); [Star History](https://www.star-history.com/unclecode/crawl4ai)

### Inferences
- With the OpenAI Agents SDK, MCP servers can be attached as hosted/streamable-HTTP tools. Apify's two-step "call, then fetch dataset" flow and its 45s wait cap make it a poor fit for synchronous agent turns at 60k records. Better: start actor runs from FastAPI workers using the `apify-client` Python package, store results in MongoDB, and let the agent query MongoDB.
- SocialCrawl's single schema reduces normalization work. Apify actor outputs differ per developer, so a normalization layer (e.g. a `platform, post_id, parent_id, author, text, created_at, metrics, url` document) is needed.

### Gaps
- No measured latency figures for Apify actor runs, Bright Data scrapers, ScrapeCreators or SocialCrawl.
- Did not verify whether Bright Data or Apify ship official Python SDKs in 2026 (both have historically done so; not re-checked).

## Reliability, anti-bot handling, login requirements, legality stance

### Takeaway
Managed vendors absorb anti-bot and proxy work, and they mostly advertise "public data, no login". The trade-off is lock-in and vendor churn. Apify's marketplace model means individual actors can break, be deprecated or change price without notice.

### Cited Findings
- Apify actors are third-party. Signs of churn include deprecated actors, pricing-change confusion, rate-limiting complaints and "unable to crawl" issues. — [scrapestorm deprecated](https://apify.com/scrapestorm/facebook-comments-scraper-all-in-one---pay-per-results/pricing); [apidojo issues](https://apify.com/apidojo/tweet-scraper/issues/open); [apidojo rate-limit issue](https://apify.com/apidojo/tweet-scraper/issues/get-data-error-pJxhPWAPdzZWGhwDa)
- Many Apify Facebook Groups and Bilibili actors advertise "No Login / No Cookies" and public data only. — [memo23 groups](https://apify.com/memo23/facebook-public-group-posts-scraper); [zinin Bilibili](https://apify.com/zinin/bilibili-scraper.md)
- ScrapeCreators needs no social-media login (API key only). — [scrapecreators.com](https://scrapecreators.com/)
- SocialCrawl describes pulling "public social media and web data". — [socialcrawl.dev](https://socialcrawl.dev/); [jentic](https://jentic.com/apis/socialcrawl.dev/socialcrawl.md)
- Bright Data, Oxylabs, EnsembleData and Firecrawl bill only for successful results. Firecrawl still charges for 403/404 pages. EnsembleData does not charge for failed requests caused by internal errors. — [Bright Data](https://brightdata.com/pricing/web-scraper); [usagepricing Oxylabs](https://usagepricing.com/blueprint/activity/oxylabs-2026-07-06-scraper-api-four-tiers); [EnsembleData](https://ensembledata.com/pricing); [Firecrawl](https://www.firecrawl.dev/pricing)
- Platform policy is moving against scraping: Reddit blamed AI scraping when it ended RSS and public API access. — [TechCrunch](https://techcrunch.com/2026/09/30/reddit-is-killing-rss-feeds-ending-public-api-access-because-of-ai-bots/)
- Jina Reader's underlying models are CC-BY-NC 4.0. Self-hosted commercial use needs an Elastic commercial license (On-Prem license sold since 2026-08-10). The hosted API is pay-per-token. — [jina.ai/reader](https://jina.ai/reader/)

### Inferences
- Collect only public, logged-out data. Avoid actors that need your own cookies or accounts, since those carry ban and ToS risk. Store only what pain-point analysis needs, and consider pseudonymizing author handles in MongoDB for GDPR-style data minimization.
- Build a provider-abstraction interface (e.g. a `Collector` protocol per platform) so a broken actor or vendor can be swapped. This is the main defence against Apify actor churn and Reddit-style policy shocks.

### Gaps
- I did not retrieve the vendors' formal legal and compliance pages (Bright Data's public-data stance and court cases, Apify's legality guidance), so legality claims here come from marketing copy only.
- No independent success-rate benchmarks.

## Self-hosted options: maintenance burden, proxy needs

### Takeaway
Self-hosting (Crawl4AI, Firecrawl OSS, Patchright) is cheap for general web pages, blogs and forums. It is a poor fit for logged-out social platforms (Facebook, X, LinkedIn, Xiaohongshu), where you would need residential proxies and constant upkeep of anti-detection patches.

### Cited Findings
- Crawl4AI is actively maintained and very popular (87.6k stars, v0.9.6 in Nov 2026). Recent releases focused on hardening Docker API security. It is Playwright-based. — [PyPI](https://pypi.org/project/crawl4ai/); [Star History](https://www.star-history.com/unclecode/crawl4ai); [ScrapingBee guide](https://www.scrapingbee.com/blog/crawl4ai/)
- Patchright is a drop-in Playwright replacement that patches the Chromium driver to avoid bot detection. It supports Chromium only (no Firefox/WebKit). It claims to be "considered undetectable" with the right setup. — [Patchright GitHub](https://github.com/Kaliiiiiiiiii-Vinyzu/patchright); [npm](https://www.npmjs.com/patchright)
- CloakBrowser (which uses the Patchright driver and has been tested with Crawl4AI) warns that config-level patches break with every Chrome update. That is a vendor claim. — [CloakBrowser PyPI](https://pypi.org/project/cloakbrowser/0.3.7/)
- Residential proxy reference cost: $7–$8/GB via Apify Proxy. — [Apify pricing](https://apify.com/pricing)

### Inferences
- Budget for self-hosting: a VPS ($10–$40/month), residential proxies (likely $50–$300/month depending on volume, at $7–$8/GB), and several engineer-days per month fixing selectors and detection breakage. For a solo developer, that time cost will likely be higher than the $30–$100 per run vendor cost.
- Firecrawl self-hosted: per common knowledge, the OSS version lacks the cloud's proprietary anti-bot "fire-engine". This was not verified in this session (see Gaps).
- Best self-hosted use cases: crawling linked articles, forums, review sites, G2/Trustpilot-type pages, and turning SERP results into Markdown for the LLM. Use Crawl4AI for this, or Jina Reader for zero-ops.

### Gaps
- Firecrawl self-host feature limits were not confirmed (the pricing page did not cover self-hosting).
- No measured block rates for Patchright on Facebook, X or LinkedIn.

## Recommended combination: budget/solo vs scaled

### Takeaway
**Budget/solo:** Apify (Starter $19 or the $1 Creator offer) for Facebook/Groups/YouTube/X/Chinese platforms, plus ScrapeCreators or SocialCrawl as a unified fallback, plus Serper or Brave for web discovery, plus Crawl4AI or Jina Reader for page-to-Markdown. Expect roughly $50–$150 per month at a few runs. **Scaled:** Bright Data Web Scraper API Scale ($499) as the reliable core for Facebook/Reddit/X/YouTube/LinkedIn posts, Apify Scale ($199) for long-tail and Chinese platforms, TikHub for Douyin/Bilibili depth, Tavily or Exa for agent-quality search, and a provider-abstraction layer with failover.

### Cited Findings
- Apify Creator plan: $1/month with a one-time $500 usage for 6 months, but limited to universal Actors, so specific social actors may be excluded. — [Apify pricing](https://apify.com/pricing)
- Bright Data Scale $499/month includes 384k records (~6 runs of 60k). — [Bright Data](https://brightdata.com/pricing/web-scraper)
- ScrapeCreators $47 for 25k non-expiring credits. — [scrapecreators.com](https://scrapecreators.com/)
- Serper is the cheapest SERP option (~$0.30–$1/1k); Brave ~$5/1k. — [apicostcalc](https://apicostcalc.com/blog/exa-vs-tavily-vs-serper-vs-brave-web-search-api-cost.html)
- Jina offers 10M free tokens per key; Crawl4AI is free and open source. — [jina.ai/reader](https://jina.ai/reader/); [PyPI](https://pypi.org/project/crawl4ai/)

### Inferences
- **Solo stack (suggested):**
  1. Discovery: Serper (cheap Google SERP), or Brave, to find relevant threads and URLs, including `site:reddit.com` queries as Reddit's API closes.
  2. Social: Apify actors called through `apify-client` from FastAPI background tasks (FB comments ~$0.5–1.5/1k, X $0.40/1k, YouTube comments $0.50/1k, Bilibili $0.49/1k, Xiaohongshu ~$4–6/1k). Use the Apify MCP only for agent-driven ad-hoc exploration.
  3. Unified fallback: SocialCrawl (keyword "Listening" and cross-platform comments) or ScrapeCreators. Non-expiring credits suit irregular research runs.
  4. Pages: Crawl4AI (self-hosted, no proxy for most blogs) or Jina Reader.
  5. MongoDB: one normalized `items` collection plus a `runs` collection that records vendor, actor version and cost per run.
- **Scaled stack:** Bright Data as primary (vendor-maintained, per-record SLA, one bill), Apify as secondary for the long tail, TikHub or EnsembleData for high-volume TikTok/Douyin/Bilibili, Exa or Tavily for semantic web search, plus cost dashboards and automatic failover between providers.
- Lock-in is lowest with a unified schema of your own. SocialCrawl's single schema helps short-term but ties you to one vendor. Apify actors are easy to swap but each needs its own mapper.

### Gaps
- No hands-on test data comparing output completeness (e.g. whether nested replies are included) across Apify, Bright Data and SocialCrawl for the same post.
- ZenRows and Decodo were not evaluated (no usable pricing found this session).
