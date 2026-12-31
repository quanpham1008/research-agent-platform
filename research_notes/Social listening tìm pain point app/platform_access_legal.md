# Per-platform data access and legal/ToS risk for collecting public discussions to find app pain points (as of Dec 10, 2026)

Context: the developer is in Vietnam; target users are global, Vietnamese and Chinese-speaking. The goal is mining complaints (pain points) to judge mobile-app opportunities. About 20 search/fetch calls were made. Several pricing numbers come from vendor blogs and are marked as such. Treat anything from training knowledge without a source as an inference.

## Q1. Official APIs, pricing and limits per platform (2026)

### Takeaway
Free official routes that work well in 2026: GitHub, YouTube Data API v3, V2EX API 2.0, Apple's reviews RSS feed and RSS/Atom feeds. Gated or paid: Reddit (free only for approved non-commercial use; commercial needs a contract) and X (pay-per-use, about $0.005 per post read). Effectively closed to a commercial solo developer: Facebook public groups (Meta Content Library is for academic/non-profit researchers only), LinkedIn, Xiaohongshu (no public API) and Bilibili (no official open comment API; unofficial endpoints use WBI signing).

### Cited Findings
**Reddit**
- The free Data API tier exists only for approved non-commercial use, at 100 queries/min per OAuth client. Commercial use needs a separate agreement, and Reddit publishes no rate card — [data365 summary](https://data365.co/blog/reddit-api-pricing); [Techloy](https://www.techloy.com/reddit-api-pricing-in-2026-complete-guide-for-developers-and-businesses/)
- Since Nov 11, 2025, every new Reddit Data API client needs Reddit's approval — [apiserpent](https://apiserpent.com/blog/free-reddit-api); [redditapis.com](https://www.redditapis.com/blogs/reddit-api-pricing-2026) (secondary sources; not checked against Reddit's own announcement)
- The widely quoted "$0.24 per 1,000 calls" and "~$12k/yr floor" are unverified secondary estimates. Reddit publishes no prices — [eseospace](https://eseospace.com/blog/reddit-api-pricing/); [octolens](https://octolens.com/blog/reddit-api-pricing)

**X/Twitter**
- The official docs describe the X API as pay-per-use with no subscriptions. Reading posts costs $0.005 per resource returned and user reads cost $0.010. Credits are bought upfront in the Developer Console — [docs.x.com pricing](https://docs.x.com/x-api/getting-started/pricing)
- New developers cannot sign up for Basic ($200/mo) or Pro ($5,000/mo). These remain only for legacy subscribers — [Postproxy](https://www.postproxy.dev/blog/x-api-pricing-2026/). One blog says legacy Basic moved to pay-per-use after June 1, 2026 and Pro was deprecated Aug 14, 2026 (migration after Sep 1, 2026) — [Blotato](https://www.blotato.com/blog/twitter-api-pricing) (single source, unverified)
- Pay-per-use was launched in Feb 2026 — [Gigazine](https://gigazine.net/gsc_news/en/20260209-x-api-pay-per-use). The reported monthly read cap conflicts between sources (2M vs 3M post reads/month) — [Postproxy](https://www.postproxy.dev/blog/x-api-pricing-2026/); [zernio](https://zernio.com/blog/twitter-api-pricing)

**YouTube Data API v3**
- The current official quota page says the default allocation is "100 search.list calls, 100 videos.insert calls, and 10,000 units per day combined for all other endpoints". search.list now has its own bucket: 100/day, 1 quota each. commentThreads.list, comments.list and videos.list cost 1 unit each from the 10,000-unit pool. Quotas reset at midnight Pacific Time — [Google: Quota calculator](https://developers.google.com/youtube/v3/determine_quota_cost) (fetched Dec 2026)
- NOTE, conflicts with older knowledge: historically search.list cost 100 units out of 10,000/day, which also allowed about 100 searches/day. The page shows no change date. Either way the practical limit is about 100 searches/day, while comment pulls (up to 100 comments per page; inference) are cheap.

**GitHub (issues, discussions)**
- REST limits: 60 req/h unauthenticated (per IP); 5,000 req/h authenticated user; GitHub App installations 5,000–12,500/h (15,000 on Enterprise Cloud). Secondary limits: 100 concurrent requests, 900 points/min per REST endpoint, 2,000 points/min for GraphQL. Search endpoints have "more restrictive limits" — [GitHub Docs: REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
- Discussions are reachable only through the GraphQL API (inference from training knowledge; not checked this session).

**Meta (Facebook Pages, public Groups)**
- Meta Content Library (MCL) and its API are limited to researchers at qualifying non-profit academic or research institutions. A business "whose sole purpose is to make a profit" does not qualify. Access is free — [Meta developer docs: get access](https://developers.facebook.com/docs/content-library-and-api/get-access); [Meta Transparency Center](https://transparency.meta.com/researchtools/meta-content-library)
- MCL covers public content, including a public-groups endpoint. That detail comes from a university guide — [Univ. of Glasgow guide](https://gla.ac.uk/media/Media_1145374_smxx.pdf)
- Application review has moved from ICPSR to CASD via Research Tools Manager (sources conflict on which is current) — [Meta FAQ](https://developers.facebook.com/docs/content-library-and-api/support/faqs)

**LinkedIn**
- No source found for an API that gives third parties general access to public posts/comments. LinkedIn instead enforces its User Agreement through lawsuits. Proxycurl was sued in Jan 2025 and a permanent injunction was entered — [LinkedIn newsroom](https://news.linkedin.com/2025/LinkedInWinsLegalBattleToProtectMemberData). Proxycurl reportedly shut down by July 2025 — [StartupHub](https://www.startuphub.ai/ai-news/startup-news/2025/the-1-linkedin-scraping-startup-proxycurl-shuts-down). ProAPIs was sued in Oct 2025 over millions of fake accounts — [Security Affairs](https://securityaffairs.com/183001/security/linkedin-sues-proapis-for-15k-month-linkedin-data-scraping-scheme.html); [Bloomberg Law](https://news.bloomberglaw.com/artificial-intelligence/linkedins-war-against-bot-scrapers-ramps-up-as-ai-gets-smarter)

**Bilibili**
- Unofficial web endpoints (community-documented): `x/v2/reply/wbi/main` (WBI-signed) and legacy unsigned `x/v2/reply/main`, plus `x/v2/reply/reply` (sub-replies). Error code -352 means risk control was triggered (needs v_voucher). An optional bili_ticket JWT lowers risk-control triggering. Most modern web APIs need a WBI signature (img/sub keys plus an MD5 of the parameters) — [bilibili-API-collect discussion](https://www.github.com/SocialSisterYi/bilibili-API-collect/discussions/1010); [DeepWiki summary of bilibili-API-collect](https://deepwiki.com/SocialSisterYi/bilibili-API-collect); [bpi-rs crate](https://docs.rs/crate/bpi-rs/0.1.3/source/src/comment/list.rs)
- Paid scrapers exist, e.g. an Apify actor that uses the WBI reply API — [Apify](https://apify.com/nexgendata/bilibili-video-comments/api)

**Xiaohongshu (RED/Rednote)**
- No public API. The web API needs per-request signed headers (x-s, x-t, x-s-common) generated by client-side JS, so replaying requests fails without them — [DEV: auth/signing problem](https://dev.to/sami_8858131362756585e4f4/how-to-scrape-rednote-xiaohongshu-with-python-in-2026-the-authsigning-problem-and-how-to-3f9e)
- Open-source tools: MediaCrawler (Playwright/CDP mode that reuses a logged-in Chrome session, plus signing and proxy pools) — [MediaCrawler guide](https://instagit.com/NanmiCoder/MediaCrawler/how-to-use-mediacrawler-for-xiaohongshu-data.md); Spider_XHS (reverse-engineered x-s/x-t) — [GitHub](https://github.com/cv-cat/Spider_XHS). Recommended concurrency is 1 to avoid rate limiting — [dashen-tech guide](https://dashen-tech.com/en/dev-tools/080-mediacrawler-guide/)

**V2EX**
- API 2.0 Beta uses a Personal Access Token (Bearer header), with at most 10 tokens per user. CDN-cacheable requests consume rate-limit quota only on the first request — [V2EX API help](https://www.v2ex.com/help/api) (via search snippet; direct fetch returned 403)
- A third-party page claims 600 req/h per IP and a `GET /topics/:id/replies` endpoint (unverified) — [remoteopenclaw](https://www.remoteopenclaw.com/skills/timqian/v2ex). The legacy v1 API (2014 post) was 120 req/h per IP, with limits in the response headers — [V2EX post](https://www.v2ex.com/p/7v9TEc53)

**App stores**
- Apple's public Customer Reviews RSS feed returns 50 reviews per page and at most 10 pages (about 500 reviews) per app per country. Page 11 returns HTTP 400. Aggregating across storefronts is the usual workaround. Apple publishes no quota doc — [Scrapfly](https://scrapfly.io/blog/posts/how-to-scrape-app-store); [DEV](https://dev.to/quantoracle/the-app-store-review-ceiling-nobody-mentions-and-how-to-get-8x-past-it-484h); [Apple Dev Forums](https://developer.apple.com/forums/thread/656089); [Apify actor note](https://apify.com/heenalr/appstore-reviews)

### Inferences
- Google Play has no official API for reading reviews of other developers' apps (the Play Developer API covers only your own app). Community libraries such as `google-play-scraper` (npm/Python) scrape the public Play web endpoints without login. This comes from training knowledge and was not verified this session.
- RSS/Atom feeds (blogs, Reddit `.rss`, GitHub release/issue Atom, V2EX node feeds) are a published, low-risk channel. They tend to be shallow (latest N items, often no comments).
- For "generic web search and page reading", a SERP API plus fetching pages that robots.txt allows is the norm. The Reddit v. SerpApi case (Q2) shows that the SERP-scraping layer itself can carry litigation risk, so prefer official search APIs (e.g. Brave or Bing successors) or vendors that hold licenses.

### Gaps
- Reddit official commercial pricing: no rate card exists, and the Nov 2025 approval rule was not checked on Reddit's own page.
- The current X pay-per-use monthly cap (2M vs 3M) is unconfirmed.
- No change date was found for YouTube search.list moving to its own bucket.
- No official LinkedIn API scope for posts/comments was retrieved (Community Management API docs not fetched).
- Rate limits for the Google Play scraper, Apple's `app-store-scraper` behavior, and the GitHub Search API numbers were not fetched this session.
- No official Bilibili Open Platform (open.bilibili.com) scope for comments was found.

## Q2. Legal landscape (US, EU, China, Vietnam)

### Takeaway
US case law since 2022–2024 favors scraping public, logged-off data (Meta v. Bright Data; X v. Bright Data). It punishes logged-in or fake-account scraping as breach of contract (hiQ v. LinkedIn) and increasingly lets platforms sue over bypassing anti-bot measures (Reddit v. Perplexity/SerpApi, DMCA anti-circumvention claims survived in July 2026). The bigger exposure for a Vietnamese developer is data protection: GDPR (legitimate interest with strict safeguards), China's AUCL/Criminal Law (scraping as unfair competition or illegal system access) and Vietnam's PDP Law, in force since Jan 1, 2026.

### Cited Findings
**United States**
- **hiQ v. LinkedIn (ended Dec 2022):** in Nov 2022 the court held that LinkedIn's User Agreement "unambiguously and enforceably prohibits unauthorized scraping and creation of fake accounts". hiQ stipulated to CFAA liability over its fake accounts. The consent judgment ordered $500k, a permanent injunction, and destruction of the scraped data and code. The settlement sets no binding precedent — [Proskauer](https://newmedialaw.proskauer.com/2022/12/08/hiq-and-linkedin-reach-proposed-settlement-in-landmark-scraping-case/); [ZwillGen](https://www.zwillgen.com/alternative-data/hiq-v-linkedin-wrapped-up-web-scraping-lessons-lea)
- **Meta v. Bright Data (N.D. Cal., Jan 23, 2024):** Judge Chen ruled that Meta's terms "do not apply to and prohibit Bright Data's scraping of publicly available data while logged off". Meta found no evidence of logged-in scraping and dropped the case in Feb 2024 — [TechCrunch](https://techcrunch.com/2024/01/24/court-rules-in-favor-of-a-web-scraper-bright-data-which-meta-had-used-and-then-sued); [Farella Braun](https://www.fbm.com/technology/publications/major-decision-affects-law-of-scraping-and-online-data-collection-meta-platforms-v-bright-data/); [TechCrunch on dismissal](https://techcrunch.com/2024/02/26/meta-drops-lawsuit-against-web-scraping-firm-bright-data-that-sold-millions-of-instagram-records/)
- **X Corp v. Bright Data (N.D. Cal., May 9, 2024, Judge Alsup):** X's contract claims were dismissed for lack of alleged damage, and its claims over publicly posted user data were preempted by copyright law — [CNBC](https://www.cnbc.com/2024/05/10/elon-musks-x-loses-lawsuit-against-bright-data-over-data-scraping.html); [Morrison Foerster](https://www.mofo.com/resources/insights/240604-california-federal-court-holds-x-s-claims); [Proskauer](https://newmedialaw.proskauer.com/2024/05/14/california-court-issues-another-noteworthy-decision-dismissing-breach-of-contract-and-tort-claims-in-web-scraping-dispute/)
- **Reddit v. Anthropic:** filed June 4, 2025 in SF Superior Court (claims: unjust enrichment, tortious interference, trespass to chattels, unfair competition). On Mar 30, 2026 Judge Thompson (N.D. Cal.) remanded it to state court, holding the claims are not preempted by copyright because each has "extra elements" — [Crowell](https://www.crowell.com/en/insights/client-alerts/northern-district-of-california-court-holds-state-tort-and-contract-claims-not-preempted-by-federal-copyright-act-remands-reddit-v-anthropic-to-state-court); [Loeb](https://www.loeb.com/en/insights/publications/2026/04/reddit-inc-v-anthropic-pbc). Status after April 2026 is unknown.
- **Reddit v. Perplexity, SerpApi, Oxylabs, AWMProxy:** filed Oct 22, 2025. Reddit alleges SerpApi bypassed Google's SearchGuard to scrape Reddit content from Google results. On Jul 31, 2026 Judge Engelmayer (S.D.N.Y.) denied most of the motions to dismiss and allowed the DMCA anti-circumvention claims to proceed. One DMCA claim against SerpApi and some state claims were cut — [Bloomberg Law](https://news.bloomberglaw.com/ip-law/reddit-advances-ai-scraping-suit-against-perplexity-serpapi); [MediaPost](https://www.mediapost.com/publications/article/416950/reddit-can-proceed-with-scraping-claims-against-perplexity.html); [Law360/MLex](https://www.law360.com/mlex/articles/2508237/us-judge-allows-reddit-anti-circumvention-claims-vs-perplexity-ai-serpapi). A separate Google v. SerpApi complaint was dismissed shortly before — [MediaPost](https://www.mediapost.com/publications/article/416950/reddit-can-proceed-with-scraping-claims-against-perplexity.html)
- **LinkedIn v. Proxycurl (2025):** ended in a permanent injunction, with fake accounts central to the case — [LinkedIn](https://news.linkedin.com/2025/LinkedInWinsLegalBattleToProtectMemberData)

**EU GDPR**
- CNIL (June 2025 recommendations; scraping focus sheet updated Jan 5, 2026): scraping personal data is generally based on legitimate interest, with mandatory extra safeguards. There is no total ban, but the compliance bar is high — [CNIL focus sheet](https://www.cnil.fr/en/legal-basis-legitimate-interests-focus-sheet-measures-implement-case-data-collection-web-scraping); [Clifford Chance](https://www.cliffordchance.com/insights/resources/blogs/talking-tech/en/articles/2025/06/web-scraping-for-ai-development--the-cnil-builds-on-edpb-guidanc.html)
- The EDPB draft Guidelines on web scraping (consultation ended Oct 30, 2026) treat legitimate interest as the main basis, applied through a three-part test. robots.txt, ai.txt, CAPTCHAs and login walls count in the balancing test, and consent is not viable at scale. No final version had been confirmed — [EDPB draft PDF](https://www.edpb.europa.eu/system/files/2026-07/edpb_guidelines_2020603_webscraping_v1_en_0.pdf); [Sidley](https://datamatters.sidley.com/2026/07/23/what-do-the-european-data-protection-boards-web-scraping-guidelines-mean-for-ai-training-datasets/); [EDPB at-a-glance](https://www.edpb.europa.eu/system/files/2026-10/edpb_guidelines-at-a-glance_ai-scraping_en.pdf)

**China**
- Courts usually treat improper scraping as unfair competition under the AUCL general clause (Art. 2), especially when it "substantially replaces" the platform's services. The Supreme People's Court has issued guiding cases on data rights — [CMS](https://cms.law/en/chn/legal-updates/china-s-supreme-court-releases-six-guiding-cases-on-data-rights-providing-insights-for-corporate-counsels); [Mondaq](https://www.mondaq.com/china/data-protection/1681800/a-new-breakthrough-china-releases-its-first-guiding-cases-on-data-rights-protection)
- A Rednote (Xiaohongshu) civil case found that technically extracting account and commercial-collaboration data was unfair competition (date and damages not given) — [EU IP Helpdesk](https://intellectual-property-helpdesk.ec.europa.eu/news-events/news/interpretation-data-clause-anti-unfair-competition-act-revised-2025-2026-08-04_en)
- Criminal exposure: a Shanghai court convicted a crawler operator who took Dewu's publicly available product data, for "providing programs to illegally access computer information systems". Public data does not protect against criminal liability when access controls are bypassed — [EU IP Helpdesk, eight typical cases](https://intellectual-property-helpdesk.ec.europa.eu/news-events/news/evolving-chinas-judicial-practice-anti-unfair-competition-eight-typical-cases-2025-09-29_en)
- The revised AUCL (2025) adds a data clause — [EU IP Helpdesk](https://intellectual-property-helpdesk.ec.europa.eu/news-events/news/interpretation-data-clause-anti-unfair-competition-act-revised-2025-2026-08-04_en)

**Vietnam**
- The Personal Data Protection Law (Law No. 91/2025/QH15), passed June 26, 2025, took effect Jan 1, 2026. Its implementing Decree 356/2025 took effect the same day and replaces the Decree 13/2023 framework. A cross-border transfer needs a transfer impact assessment filed with the Ministry of Public Security (MPS) within 60 days. Fines for cross-border violations reach the higher of 5% of prior-year revenue or VND 3bn; other violations are capped at VND 3bn — [CMS](https://cms.law/en/int/legal-updates/demystifying-vietnam-s-new-laws-regulating-data-and-navigating-key-compliance-for-businesses); [FPF issue brief Jan 2026](https://fpf.org/wp-content/uploads/2026/01/January-2026-FPF-Issue-Brief-Making-Sense-of-Vietnams-Latest-Data-Protection-and-Governance-Regime-1.pdf); [Tilleke](https://www.tilleke.com/insights/vietnams-new-personal-data-protection-law-a-closer-look/2/)
- The Law on Data took effect July 2025 and overlaps on cross-border rules — [CMS](https://cms.law/en/int/legal-updates/demystifying-vietnam-s-new-laws-regulating-data-and-navigating-key-compliance-for-businesses)

### Inferences
- **CFAA:** after Van Buren (2021) and hiQ (9th Cir. 2022), accessing public pages without logging in is unlikely to be "without authorization". Risk rises sharply with logins, fake accounts, IP-ban evasion after a cease-and-desist, or bypassing technical barriers (now also under DMCA §1201 per the Reddit/SerpApi ruling). This is from training knowledge plus the cited cases.
- Copying data from overseas platforms to servers in Vietnam, or storing Vietnamese users' handles on overseas cloud (e.g. US), may trigger PDP-Law cross-border transfer obligations if the data identifies individuals. Pseudonymizing or dropping usernames at ingestion is the cheapest mitigation (inference; check with Vietnamese counsel).
- China's PIPL treats publicly disclosed personal information as processable "within a reasonable scope" (Art. 13/27; training knowledge, not fetched). Commercial bulk collection from Chinese platforms by a foreign entity still carries AUCL and criminal risk if signatures or anti-bot measures are bypassed.

### Gaps
- No Xiaohongshu- or Bilibili-specific criminal scraping case was found. No PIPL-based scraping ruling was found.
- Whether Reddit v. Anthropic progressed after Apr 2026, and whether the EDPB guidelines were finalized, is unknown.
- Whether Vietnam's PDP Law has specific exemptions for "publicly available" personal data, or rules on scraping, was not confirmed.

## Q3. Practical risk: logged-in scraping vs public unauthenticated scraping vs paid providers, plus data quality for pain-point mining

### Takeaway
Ranked by risk: official API < public unauthenticated fetching of robots-allowed pages < paid data vendors (legal risk shifts to them, though upstream claims like Reddit v. SerpApi/Oxylabs show it does not vanish) < logged-in, cookie-based scraping (breach of contract, account bans, plus CFAA, DMCA and Chinese criminal exposure when signatures are reverse-engineered). App-store reviews and GitHub issues carry the densest, most explicit complaints. Reddit, V2EX and RED threads carry rich context and requests ("is there an app that…").

### Cited Findings
- Logged-off versus logged-in status was decisive in Meta v. Bright Data — [Farella Braun](https://www.fbm.com/technology/publications/major-decision-affects-law-of-scraping-and-online-data-collection-meta-platforms-v-bright-data/)
- Fake or logged-in accounts drove liability in hiQ and Proxycurl — [Proskauer](https://newmedialaw.proskauer.com/2022/12/08/hiq-and-linkedin-reach-proposed-settlement-in-landmark-scraping-case/); [LinkedIn](https://news.linkedin.com/2025/LinkedInWinsLegalBattleToProtectMemberData)
- Proxy and data vendors (Oxylabs, AWMProxy, SerpApi) are themselves defendants in Reddit's suit — [Yahoo/AP](https://www.yahoo.com/news/article/reddit-sues-perplexity-three-other-205136016.html)
- Xiaohongshu tooling relies on reusing a logged-in browser session and cookies that expire. Guidance is concurrency 1 — [MediaCrawler guide](https://instagit.com/NanmiCoder/MediaCrawler/how-to-use-mediacrawler-for-xiaohongshu-data.md); [Apify RED actor](https://apify.com/zhorex/rednote-xiaohongshu-scraper)
- Bilibili returns -352 risk-control errors to unsigned or suspicious clients — [DeepWiki/bilibili-API-collect](https://deepwiki.com/SocialSisterYi/bilibili-API-collect)

### Inferences (data quality for pain-point mining)
- **App store reviews (1–3 stars):** highest signal for "existing app X fails at Y". They are short and come with ratings and version. Apple RSS is capped at about 500 per country, so sample many storefronts (incl. VN, CN-excluded*, TW, HK). *The China App Store is reachable by RSS, but for Chinese Android apps, data sits in fragmented domestic stores.
- **Reddit:** threads and comments in niche subreddits ("I wish there was an app…", "alternatives to"). High value, but the API is gated and commercial use needs a contract.
- **YouTube:** comment threads on app review and tutorial videos. Medium signal, noisy, multilingual. The API is free and cheap per comment.
- **GitHub issues/discussions:** pain points of developer tools and open-source apps. Structured, with labels and reactions as demand signals.
- **X:** short, real-time complaints addressed to brands. Signal-to-noise is moderate, and per-read cost limits volume.
- **Facebook groups:** very relevant for Vietnam (much consumer discussion happens in FB groups), but with no legitimate commercial access path. Logged-in scraping risks bans and contract claims.
- **Xiaohongshu:** the strongest Chinese-language source for consumer lifestyle and app complaints (notes plus comments), but the hardest and riskiest to access.
- **Bilibili:** comments on app review videos; younger Chinese audience.
- **V2EX:** Chinese developer and tech community; good for tooling/productivity pain points; low volume.
- **LinkedIn:** B2B pain points only. Not worth the legal risk.

### Gaps
- No quantitative comparison of complaint density across platforms was found.
- No documented ban rates for logged-in scraping (RED, FB, LinkedIn) were found from primary sources.

## Q4. Recommended per-platform approach and compliance practices

### Takeaway
Start with the low-risk core: app-store reviews, YouTube API, GitHub API, V2EX API, RSS, plus Reddit via an approved non-commercial key or licensed vendor while validating ideas. Add X via pay-per-use for targeted queries. Treat Facebook groups, LinkedIn and Xiaohongshu as manual/qualitative research, or use a licensed vendor; avoid automated logged-in scraping. Store text plus aggregates and pseudonymize authors.

### Cited Findings
- Robots.txt, CAPTCHAs and login walls weigh in GDPR legitimate-interest balancing — [Sidley on EDPB](https://datamatters.sidley.com/2026/07/23/what-do-the-european-data-protection-boards-web-scraping-guidelines-mean-for-ai-training-datasets/)
- CNIL requires additional safeguards for scraping (e.g. minimization, exclusion of sensitive data, respecting opposition signals) — [CNIL](https://www.cnil.fr/en/legal-basis-legitimate-interests-focus-sheet-measures-implement-case-data-collection-web-scraping)
- Vietnam PDP Law: transfer impact assessment and MPS filing for cross-border transfers; large fines — [CMS](https://cms.law/en/int/legal-updates/demystifying-vietnam-s-new-laws-regulating-data-and-navigating-key-compliance-for-businesses)

### Per-platform table (recommended approach)

| Platform | Official access (2026) | Cost / limits | Unofficial options | Pain-point content | ToS/legal risk | Recommended approach |
|---|---|---|---|---|---|---|
| App Store (Apple) | Public Customer Reviews RSS (JSON/XML) | Free; ~500 reviews/app/country | app-store-scraper, Apify actors | 1–3 star reviews (very high) | Low | **Primary source.** RSS across many storefronts, polled daily to accumulate beyond the cap |
| Google Play | No API for others' apps (inference) | n/a | google-play-scraper (public, no login) | Reviews plus dev replies (very high) | Low–Med (ToS, unauthenticated) | **Primary source.** google-play-scraper, polite rates, store text plus rating only |
| Reddit | Data API, OAuth; approval required since Nov 2025 | Free 100 QPM non-commercial; commercial by contract | Public .json/.rss, vendors | Threads/comments (very high) | Med–High (active litigation vs scrapers/vendors) | Approved key for research/validation; contract or licensed vendor before commercial use; no scraping around blocks |
| YouTube | Data API v3 | 10k units/day; search 100 calls/day bucket; comments 1 unit | yt-dlp comment extraction | Comments on review/tutorial videos (med) | Low via API | Official API; can request a quota increase |
| GitHub | REST + GraphQL | 5,000 req/h auth; search stricter | gh archive dumps | Issues, discussions, reactions (high for dev tools) | Low | Official API |
| X/Twitter | Pay-per-use | $0.005/post read; monthly cap 2–3M (unconfirmed) | Scraper vendors (risky) | Short complaints at brands (med) | Low via API; High scraping | Pay-per-use, targeted search only, budget cap |
| Facebook Pages/Groups | Graph API (own Pages); MCL for academics only | MCL free but non-profit only | Logged-in scrapers, vendors | Groups posts/comments (high, esp. VN) | High logged-in; Med logged-off public Pages | Manual qualitative reading; no automated group scraping |
| LinkedIn | No general public-content API found | n/a | Scrapers (sued: hiQ, Proxycurl, ProAPIs) | B2B posts (low for mobile apps) | Very High | Skip |
| Bilibili | No official open comment API found | n/a | WBI-signed web endpoints, bilibili-API-collect | Video comments (med) | Med (AUCL; signature bypass) | Low-volume public unauthenticated reads only if needed; prefer manual sampling |
| Xiaohongshu | None | n/a | MediaCrawler, Spider_XHS (logged-in, signature RE) | Notes plus comments (very high, CN consumers) | High (ban, AUCL, possible criminal) | Manual research or licensed CN vendor; avoid self-built signed/logged-in scraping |
| V2EX | API 2.0 (PAT) + legacy v1 | Free; rate limit per IP (600/h unverified) | RSS per node | Topics/replies (med, dev/CN) | Low | Official API/RSS |
| RSS/Atom | Published feeds | Free | n/a | Varies; shallow | Low | Use widely as a low-cost monitor |
| Web search + page reading | Official search APIs/licensed SERP | Paid per query | SERP scrapers | Forums, blogs (varies) | Med (SerpApi litigation) | Licensed search API; fetch only robots-allowed pages; respect noindex/login walls |

### Inferences (compliance practices)
- **Data minimization:** store post text, timestamp, platform, URL/ID, rating and engagement counts. Drop or one-way-hash usernames (salted HMAC) at ingestion, and strip @mentions, emails and phone numbers from text.
- **Purpose limitation:** use the data for aggregated pain-point analysis only. Do not build profiles of individuals, and do not republish verbatim quotes with handles.
- **Retention:** keep raw text for a short window (e.g. 90–180 days), then keep only aggregates and clusters. Honor platform deletion where an API provides it (Reddit/X terms typically require deletion sync).
- **Technical politeness:** respect robots.txt, identify a User-Agent, stay well under rate limits, back off on 429 or -352, and never bypass CAPTCHAs or signatures or rotate residential proxies to evade blocks. Under Reddit v. SerpApi, circumvention is the riskiest act.
- **Accounts:** no fake accounts and no logged-in automated scraping (hiQ, Proxycurl).
- **Vietnam:** if pseudonymized data is still personal data, document a lawful basis, keep a processing record, and assess cross-border transfer if stored abroad. Consult Vietnamese counsel on Decree 356 thresholds.
- **EU:** prepare a short legitimate-interest assessment (LIA) and a privacy notice describing the collection, and exclude special-category data (health etc.), which is common in complaints, or aggregate it immediately.

### Gaps
- Exact Reddit/X content-deletion sync obligations were not fetched this session.
- No Vietnamese-language legal commentary was found on scraping public social media under the PDP Law.
