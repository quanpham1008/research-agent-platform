# Methodology: extracting and clustering pain points from social text with LLMs, and scoring app opportunities

Research date: 2026-12-10. Labels used below: **Cited Findings** are sourced. **Inferences** are design proposals made from those findings; they are not established standards. Many pricing figures come from third-party or competitor pages, and the notes say where sources conflict.

## 1. LLM-based pain point extraction: schema, multilingual handling, noise filtering, cost control, prompts

### Takeaway
LLMs can classify and extract requirements from user feedback with usable accuracy. Zero-shot ChatGPT reached F1 0.842 on functional/non-functional classification of app reviews. A model fine-tuned on analyst-labeled needs matched or beat professional analysts, but base models without fine-tuning were not specific enough. Filtering out low-value text first is a recommended step. A cheap-to-strong model cascade is a proven way to cut cost.

### Cited Findings
- Zero-shot ChatGPT classifying app reviews as functional, non-functional, both, or neither reached F1 = 0.842. The paper also studies how review length and readability affect accuracy, and compares against traditional ML. — [Chaudhary, Jain, Anish 2025, arXiv 2505.04759](https://arxiv.org/html/2505.04759v1)
- Consensus labels from several LLMs reach high accuracy when annotating app feedback. The authors propose using LLM consensus to build training datasets. — [Abedini & Heydarnoori 2025, arXiv 2507.08250](https://arxiv.org/html/2507.08250v1)
- Requirements elicitation from Google Play and App Store reviews with LLMs. The authors argue that unhelpful or false reviews must be filtered out before elicitation, and they treat reviews as a source of user preferences, expectations and pain points. — [Ghosh et al. 2024, arXiv 2409.15473](https://arxiv.org/html/2409.15473v1)
- Extracting customer needs: an LLM fine-tuned (SFT) on professionally identified needs performed as well as or better than professional analysts. The base LLM without fine-tuning was not accurate or specific enough. — [arXiv 2503.01870 (2025)](https://arxiv.org/abs/2503.01870v1)
- Five lightweight open-source LLMs were evaluated on user-request classification, NFR classification and spec generation from feedback. The authors call LLM analysis of user feedback for RE underexplored, and note that manual analysis is hard because feedback is large in volume and noisy. — [Mallya et al. 2025, arXiv 2510.23055](https://arxiv.org/html/2510.23055v1)
- A proposed two-level, fine-grained multilabel taxonomy for app reviews. The authors argue that traditional ML struggles with informal, context-rich review text. — [AACL 2026 long paper 230](https://aclanthology.org/2026.aacl-long.230.pdf)
- RITA (2026) is a tool that classifies online feedback, identifies non-functional concerns and generates requirement specs. — [arXiv 2601.11362](https://arxiv.org/html/2601.11362v1)
- A GESSI-group report on app review mining with LLMs names the lack of open datasets as a persistent challenge. — [Motger et al., NLP4RE 2025 (CEUR Vol-3959)](https://ceur-ws.org/Vol-3959/NLP4RE-short1.pdf)
- A mapping study of automated and semi-automated tools for crowdsourcing requirements from app reviews. — [PMC11623114](https://pmc.ncbi.nlm.nih.gov/articles/PMC11623114)
- FrugalGPT names three cost strategies: prompt adaptation, LLM approximation and LLM cascade. Its learned cascade matched GPT-4 with up to 98% cost reduction, or beat it by 4% at equal cost. — [Chen, Zaharia, Zou 2023, arXiv 2305.05176](https://arxiv.org/abs/2305.05176). A later paper notes that 98% is the best case across the suite; one case study matched GPT-4 at about 1/5 of its cost. — [arXiv 2611.15911](https://arxiv.org/pdf/2611.15911)
- How a commercial tool runs its pre-LLM filter: PainOnSocial scans for "pain signals", which are 42 phrases in 8 families (frustration, cost complaints, requests for alternatives, and so on). 12 are on by default and at least 3 must stay selected. It then gives each pain point an undisclosed "AI score out of 100". — [PainOnSocial](https://painonsocial.com/gummysearch-alternative)

### Inferences
Proposed pipeline design, synthesized from the above:

- **Stage 0, heuristic pre-filter (no LLM).** Drop by language ID (fastText/lingua), minimum length, deduplicate exact and near-exact copies (MinHash), and remove obvious bots. Bot signals: account age, karma, posting rate, links per post, repeated templates. Then keep posts that match a multilingual pain-signal lexicon, modeled on PainOnSocial's 42-phrase approach. Example phrases: EN "I hate", "is there an app", "I'd pay", "alternative to"; VI "có app nào", "bực mình", "sẵn sàng trả tiền"; ZH "有没有app", "太难用", "求推荐", "愿意付费". This step removes most volume for free.
- **Stage 1, cheap-model triage.** Use a small model (e.g. a Haiku- or mini-class model) with a binary or ternary classifier: `is_pain_point` (yes/no/unsure), `is_spam_or_promo`, `language`. Use structured JSON output, batch 20–50 posts per call, and add prompt caching for the fixed instructions. Escalate only "yes" and "unsure" posts. This is the FrugalGPT cascade idea.
- **Stage 2, strong-model extraction.** One post can yield several pain points. Suggested JSON schema:
  `{problem_statement (normalized, English), problem_statement_original, job_to_be_done ("When I…, I want to…, so I can…"), context/trigger, persona {role, segment, b2b|b2c}, severity 1–5 + evidence quote, frequency_signal {one-off|recurring|daily}, current_workaround, existing_tools_mentioned [{name, complaint}], wtp_signal {none|implicit|explicit, quote, amount_if_stated}, emotion {frustration|anger|resignation|anxiety…, intensity 1–5}, platform_need_hints [camera, offline, location, notifications, desktop-heavy], confidence 0–1, source_span}`
  Require verbatim evidence quotes. This makes every field auditable and reduces hallucination.
- **Multilingual handling.** Extract directly from the original text. Have the model produce both an English canonical problem statement (used for clustering and labels) and the original-language quote (used as evidence). Embed with a multilingual model so clusters form across languages.
- **Calibration.** The 2503.01870 result suggests base models are not specific enough. Hand-label about 200–500 posts per language as a gold set, measure precision and recall per field, and use multi-LLM consensus (2507.08250) to scale labeling.

### Gaps
- I found no published benchmark of LLM pain-point extraction on Vietnamese or Chinese social text.
- Field-level accuracy for severity, frequency and WTP extraction is not reported in the papers found.
- I found no Reddit-specific peer-reviewed LLM study. A UVic dissertation (Ze Shi Li) covers Reddit and app-store feedback for RE ([UVic](https://dspace.library.uvic.ca/bitstreams/e82e4cfc-1551-4055-b55a-debbdfa100e2/download)), but the summary of its LLM use was not verified.

## 2. Clustering: embeddings, HDBSCAN/BERTopic, LLM labeling, cross-platform dedup, trends

### Takeaway
BERTopic, run as embeddings → UMAP → HDBSCAN → c-TF-IDF plus LLM labels, is the standard stack, and its docs give concrete best practices. Embed the normalized problem statements, not the raw posts. bge-m3 is a common multilingual option covering 100+ languages, but I found no verified Vietnamese or Chinese clustering scores for it.

### Cited Findings
- BERTopic best practices:
  - Pre-compute embeddings once and reuse them.
  - UMAP example settings: `n_neighbors=15, n_components=5, min_dist=0.0, metric='cosine'`, with `random_state` fixed for reproducibility.
  - Control topic count with HDBSCAN `min_cluster_size` rather than `nr_topics`, which merges topics after the fact.
  - Use `reduce_outliers` (e.g. `strategy="embeddings"`) and then `update_topics`; this can conflict with later merging.
  - Tune the c-TF-IDF vectorizer and combine representations (KeyBERTInspired, MMR, PartOfSpeech, OpenAI).
  - Generate LLM labels (example uses gpt-4o-mini) and apply them with `set_topic_labels`.
  — [BERTopic best practices](https://maartengr.github.io/BERTopic/getting_started/best_practices/best_practices.html)
- BGE-M3 supports 100+ languages and unifies dense, sparse and multi-vector retrieval in one encoder. — [BGE-M3 paper arXiv 2402.03216](https://arxiv.org/abs/2402.03216v1); [benchmarklist](https://benchmarklist.com/models/bge-m3/)
- MMTEB covers 500+ tasks in 250+ languages and is the place to compare embedding models per language. — [MMTEB arXiv 2502.13595](https://arxiv.org/pdf/2502.13595)
- Multilingual-E5 is another open multilingual embedding family. — [arXiv 2402.05672](https://arxiv.org/pdf/2402.05672)

### Inferences
- **Two-level clustering.** (a) Near-duplicate collapse: cosine > ~0.92 on problem-statement embeddings, plus URL and quote matching, catches cross-posts and the same user posting on several platforms. Keep a `mentions` list per item so the evidence is counted but not double-counted. (b) Topic clustering with BERTopic/HDBSCAN on the deduplicated set. Use `min_cluster_size` around 5–15 for discovery and larger values for "major themes".
- **Embedding choice.** bge-m3 self-hosted (free, handles VI/ZH) or OpenAI text-embedding-3-small/large (managed). Pick by running a small in-house check: label about 100 pairs of the same problem in EN/VI/ZH and measure whether they land in the same cluster. The public benchmarks found give no per-language clustering scores to rely on.
- **LLM labeling and merge pass.** For each cluster, send the top-k most central statements to a strong model. Ask for a label, a canonical JTBD and the persona, and ask whether the cluster is coherent (split/merge suggestions). Then run an LLM pass over the cluster labels to merge clusters that are semantically the same.
- **Trends over time.** BERTopic `topics_over_time`, or weekly counts per cluster. Compute growth (e.g. last 4 weeks vs the previous 12, or the slope of a log-count regression) and flag clusters with persistent recurrence versus single spikes. A spike from one viral thread should be discounted (see §6).
- **Incremental updates.** Assign new items to existing clusters by centroid similarity above a threshold. Recluster in full on a schedule, e.g. weekly.

### Gaps
- Verified bge-m3 vs text-embedding-3 clustering quality for Vietnamese and Chinese social text was not found.
- The BERTopic page fetched does not cover the multilingual or topics-over-time pages in detail; those are separate docs pages.

## 3. Opportunity scoring frameworks and how to proxy their inputs from social signals

### Takeaway
Ulwick's ODI formula, Opportunity = Importance + max(Importance − Satisfaction, 0), is the anchor. It weights importance about twice as heavily as satisfaction. It was designed for surveys (Ulwick reportedly recommends n ≥ 180), so social data can only proxy its inputs. A practical pipeline score combines an ODI-style proxy with frequency, WTP, trend, competition and feasibility. Weights must be calibrated by human review.

### Cited Findings
- Opportunity Score = Importance + max(Importance − Satisfaction, 0). It gives importance roughly double weight compared with plain gap analysis. Inputs are typically the percentage of respondents rating 4–5 (top-2-box), rescaled to 0–10. A high score means an important, underserved outcome. — [Wikipedia: Outcome-Driven Innovation](https://en.wikipedia.org/wiki/Outcome-Driven_Innovation); [ProductPlan glossary](https://www.productplan.com/glossary/opportunity-scoring); [Productboard](https://www.productboard.com/skills/opportunity-scoring-framework); [Umbrex](https://umbrex.com/resources/frameworks/product-management-frameworks/opportunity-scoring/)
- Ulwick reportedly recommends at least 180 survey respondents. — [notesforgrowth](https://notesforgrowth.github.io/Opportunity-Score) (secondary; check against *What Customers Want*, 2005)
- Commercial idea tools publish scores but not formulas. PainOnSocial says only "AI score out of 100". — [PainOnSocial](https://painonsocial.com/gummysearch-alternative)

### Inferences
Proxy mapping and a proposed formula. These are a design proposal, not a published standard.

- **Importance proxy (0–10)**, from:
  - mean extracted severity
  - emotion intensity
  - log-scaled number of unique authors (not posts)
  - number of distinct platforms and communities
  - engagement (upvotes and comments, normalized by subreddit or channel size)
  - recurrence over time (number of weeks active)
- **Satisfaction proxy (0–10, high means well served)**, from:
  - existence and quality of existing solutions, as average app-store rating of the top competitors
  - share of mentions that cite a workaround the user is happy with
  - inverse of the share of mentions complaining about existing tools
  - "is there an app for X" posts that receive a satisfying answer in the replies, which raises satisfaction
- **ODI proxy** = I + max(I − S, 0), range 0–20.
- **Composite (0–100):**
  `Score = 100 × ODI_norm^0.35 × Freq_norm^0.15 × WTP_norm^0.20 × Trend_norm^0.10 × Feasibility_norm^0.20`
  A geometric form means a near-zero factor (no WTP, infeasible) drags the score down. That is preferable to an additive form, where a loud but unmonetizable pain can still rank high.
  - Freq: daily or weekly recurrence of the problem in the user's life, from `frequency_signal`. This matters most for apps because it drives retention.
  - WTP: explicit "I'd pay" or quoted amount = 1.0, implicit (already pays for a tool, B2B context) = 0.6, none = 0.2.
- **Related frameworks** to show alongside:
  - RICE (Reach × Impact × Confidence / Effort): Reach = unique authors scaled to an estimated market, Confidence = extraction confidence × evidence count, Effort = build-complexity estimate (§4).
  - Kano tagging by the LLM: must-be, performance or delighter, based on whether complaints are about a missing basic or a desired extra.
  - Lean Canvas / JTBD fields auto-filled per cluster for human review.
- **Market size.** Rough top-down estimate: subreddit and community sizes, search volume (Exploding Topics or Google Trends), and app-store downloads of the category leaders (§5). Show this as a band, not a point estimate.

### Gaps
- I found no published validation that social-signal proxies correlate with survey-based ODI importance and satisfaction.
- Ulwick's primary text was not retrieved; the formula comes from secondary sources, which agree with each other.

## 4. App vs web feasibility criteria

### Takeaway
Choose mobile when the job needs device features, frequent short sessions, reliable push, or app-store discovery and payments. iOS PWAs can receive push in 2026, but only after Home Screen install and a user gesture, and developers report reliability problems, so they are a weak substitute when notifications are core.

### Cited Findings
- iOS web push works only for web apps added to the Home Screen. — [MagicBell](https://www.magicbell.com/blog/pwa-ios-limitations-safari-support-complete-guide)
- Apple (WWDC22, as quoted) requires an explicit user gesture before a push subscription. — [Webscraft 2026](https://webscraft.org/en/blog/pwa-pushspovischennya-na-ios-u-2026-scho-realno-pratsyuye)
- Developers report iOS PWA push subscriptions lapsing, including on iOS 18. One Apple Developer Forums poster sees no viable path to reliable PWA notifications on Safari; this is one opinion, not a consensus. — [Webscraft](https://webscraft.org/en/blog/pwa-pushspovischennya-na-ios-u-2026-scho-realno-pratsyuye); [Apple Dev Forums 786360](https://developer.apple.com/forums/thread/786360)
- EU status of iOS standalone PWAs under the DMA is reported inconsistently: one vendor says support was removed in iOS 17.4, and a Habr article suggests otherwise. — [MagicBell](https://www.magicbell.com/blog/pwa-ios-limitations-safari-support-complete-guide); [Habr](https://habr.com/en/articles/989862)
- Android has supported web push since 2015. — [MagicBell](https://www.magicbell.com/blog/pwa-ios-limitations-safari-support-complete-guide)

### Inferences
Proposed feasibility rubric. The LLM fills each field from cluster evidence and a human confirms. Each field is scored 0–2 toward mobile.

- **Device features needed:**
  - camera/scan
  - GPS or background location
  - offline use
  - sensors or health data (HealthKit)
  - push as the core loop
  - widgets or watch
  - Bluetooth
- **Usage pattern:** daily or several times a day, short sessions, on the go → mobile. Long sessions with heavy data entry, multi-tab work or desktop at a desk (common in B2B) → web.
- **Monetization:** consumer subscription or IAP fits app stores. Store commission applies. B2B seat pricing fits web plus Stripe.
- **Distribution:** app-store search demand versus SEO, communities and outbound. A web MVP is fastest to validate.
- **Solo-dev complexity, estimated as an effort score** (S/M/L):
  - backend needs
  - integrations
  - real-time features
  - ML
  - regulated data (health, finance)
  - content moderation
  - cross-platform needs (React Native, Flutter or Expo reduce this)
- **Decision rule:** if the mobile score is high and complexity is S/M, build mobile, which matches the user's preference. If the mobile score is low, build a web or PWA MVP first and port later. If complexity is L, deprioritize the idea regardless of other scores.

### Gaps
- Verified Apple documentation on current iOS PWA storage and background limits and the EU situation was not retrieved.
- I found no authoritative dataset on solo-dev build-time benchmarks.

## 5. Evaluating existing solutions: app-store data, Product Hunt, G2/Capterra, GitHub; gaps from negative reviews

### Takeaway
Mine 1–3 star reviews of the top competitor apps with the same extraction schema. They are the most direct "satisfaction" signal, and research shows LLMs handle app-review classification well. Download and revenue estimates from intelligence vendors are rough, especially for small apps. Sensor Tower is enterprise-priced; Appfigures and AppTweak are more indie-friendly.

### Cited Findings
- AppMagic estimates downloads and revenue from chart positions (Top Free, Top Grossing) across countries. Public accuracy figures are scarce and mostly self-reported by vendors. — [Appalize](https://www.appalize.com/blog/mobile-trends/app-download-and-revenue-estimation-tools-methods-and-accuracy); [AppTweak](https://www.apptweak.com/en/aso-blog/tools-for-app-downloads-and-revenue-estimates)
- G2 reviewers find AppMagic inaccurate for smaller games. — [G2 AppMagic reviews](https://www.g2.com/products/appmagic/reviews)
- Sensor Tower is quote-based and much more expensive than alternatives. One guide puts full access at $5,000+/month (unverified) and cites ±30–50% revenue variance for individual apps (unsourced). It advises indie developers to skip it. — [Indie Hackers guide](https://www.indiehackers.com/post/best-sensor-tower-alternatives-in-2026-the-complete-guide-ecfd0565ec); [G2 compare](https://www.g2.com/compare/appmagic-vs-sensor-tower)
- BigIdeasDB mines negative reviews (Reddit, G2, Upwork, app stores). It reports processing 150k+ negative software reviews across 350+ categories, a figure from SourceForge. — [SourceForge](https://www.sourceforge.net/software/product/BigIdeasDB); [preuve.ai review](https://preuve.ai/blog/bigideasdb-review)
- LLM requirements elicitation from app reviews is feasible, but filter low-value reviews first. — [arXiv 2409.15473](https://arxiv.org/html/2409.15473v1)

### Inferences
Competitor evaluation step per cluster:
1. **Find candidates.** Use the LLM to generate search queries, then search the App Store and Google Play (e.g. `google-play-scraper` and `app-store-scraper` libraries, or iTunes Search API), Product Hunt, G2/Capterra, and GitHub (repos with stars as an open-source-alternative signal). Add the tools users name in the `existing_tools_mentioned` field.
2. **Collect metrics per competitor:**
   - rating
   - rating count, as a demand proxy
   - install band (Google Play shows ranges)
   - last update date, since a stale app is a gap
   - price model
   - number of reviews in the last 90 days
3. **Mine reviews.** Run the same extraction schema on 1–3 star reviews. Cluster the complaints, then match them to the social pain cluster. Overlap means validated demand plus an unmet gap. A "Gap score" is the share of negative reviews about the problem dimension the new app would solve.
4. **Saturation.** Count strong competitors (rating ≥ 4.5 with large rating counts and active updates). Many strong competitors raise the satisfaction proxy and lower the opportunity score. Zero competitors with high pain is either a gap or a sign that no market exists, so require WTP evidence.
5. Treat vendor download estimates as order-of-magnitude only.

### Gaps
- No verified current pricing was found for AppMagic, 42matters or AppFollow.
- Terms of service for store scraping were not reviewed; check them before production use.

## 6. How existing products do this (GummySearch and its shutdown, PainOnSocial, BigIdeasDB, IdeaBrowser, Exploding Topics, Syften, F5Bot, SparkToro, Brand24)

### Takeaway
GummySearch, the best-known Reddit audience-research tool, stopped selling on November 30, 2025, after failing to get a commercial license for Reddit's Data API. It shuts down and deletes user data on December 1, 2026. The lesson is that relying on one platform's data is the biggest business risk. Current tools are mostly Reddit-only (PainOnSocial), use static databases (BigIdeasDB), or are keyword alerts (F5Bot, Syften) or trend tools (Exploding Topics, SparkToro). None found combines multi-platform and multilingual (VI/ZH) extraction with transparent opportunity scoring and app-vs-web feasibility.

### Cited Findings
- **GummySearch:**
  - Closed to new customers on November 30, 2025.
  - Full shutdown and data deletion on December 1, 2026.
  - Cause: no agreement with Reddit on commercial Data API access; Reddit's policies bar unlicensed commercial apps.
  - Prices were Free / $29 / $59 / $199 per month.
  - Sources: [PainOnSocial](https://painonsocial.com/gummysearch-alternative) (competitor marketing, affiliate-linked); [GummySearch closing notice](https://gummysearch.com/closing-time/); [Failory](https://newsletter.failory.com/p/when-reddit-pulls-over)
  - I could not retrieve GummySearch's own "final chapter" page (DNS error), so I have no founder revenue or user numbers.
- **Reddit API:** free tier under 100 QPM with OAuth, non-commercial only. Commercial use needs a separate agreement; the rate has been $0.24 per 1,000 calls since 2023. Sources conflict on whether a $12k/month bundle exists. — [TechTarget](https://www.techtarget.com/whatis/feature/Reddit-pricing-API-charge-explained); [businesscloud](https://businesscloud.co.uk/news/reddit-api-cost-breakdown-what-you-actually-pay-in-2026/)
- **PainOnSocial:**
  - Reddit only.
  - Scans 2 subreddits (Starter, 20 scans/month) or 5 (Pro, 300/month) over 7, 30 or 90-day windows, using 42 pain-signal phrases.
  - Scores each pain point out of 100 with an undisclosed formula.
  - Links quoted posts and offers weekly watch alerts, AI solution ideas and PDF idea reports (Pro).
  - — [PainOnSocial](https://painonsocial.com/gummysearch-alternative)
- **BigIdeasDB:**
  - Database of problems from Reddit, G2, Upwork and app stores.
  - Pricing sources conflict: $49 Pro monthly or $99 lifetime (self-reported), versus $45/month or $99/$199/$349 lifetime (third party).
  - Very few independent reviews.
  - — [preuve.ai](https://preuve.ai/blog/bigideasdb-review); [BigIdeasDB](https://bigideasdb.com/bigideasdb-review)
- **IdeaBrowser:** $499–$2,999 per year according to a competitor (BigIdeasDB), as of July 2026. — [BigIdeasDB comparison](https://bigideasdb.com/ideabrowser-alternative)
- **Exploding Topics:** Entrepreneur $39, Investor $99, Business $249 (100 / 500 / 2,000 tracked trends), 7-day trial, as of December 2026 per a third party. — [BigIdeasDB SparkToro page](https://bigideasdb.com/sparktoro-alternative); [MaxAEO](https://maxaeo.ai/ai-tools/tool/exploding-topics/)
- **SparkToro:** from $112/month billed yearly. TrustRadius shows an older $50 figure. — [Spotsaas](https://www.spotsaas.com/product/sparktoro/pricing); [TrustRadius](https://www.trustradius.com/products/sparktoro/pricing)
- **F5Bot:** free keyword alerts for Reddit, HN and Lobsters, delivered within minutes. Free-tier limits and paid tiers are reported inconsistently. — [F5Bot](https://f5bot.com/)
- **Syften:**
  - Keyword monitoring since 2019.
  - Covers Reddit, HN, Indie Hackers, GitHub, Stack Exchange, Slack, podcasts, Bluesky, Mastodon, YouTube, the web, and X (X as an add-on).
  - Entry price is reported as $15–30/month and Pro as $99.95–119.95, depending on source.
  - — [Syften on G2](https://www.g2.com/products/syften/pricing); [twitterapi.io](https://twitterapi.io/blog/syften-alternative)
- **Brand24:** not researched in this pass (gap).

### Inferences
- **Gaps in the market a new pipeline could fill:**
  - multi-platform coverage beyond Reddit, so not dependent on one API
  - VI and ZH language coverage, including Vietnamese Facebook groups and Chinese platforms (Zhihu, Xiaohongshu, Weibo)
  - a transparent, evidence-linked score
  - pairing negative competitor reviews with social pain
  - a mobile-vs-web feasibility recommendation
- **Platform risk for a Python pipeline:**
  - Use official APIs within their terms. Reddit's free tier is non-commercial only.
  - Store raw text minimally.
  - Design source adapters so any single platform can be dropped.

### Gaps
- Brand24 features and pricing were not checked.
- Official pricing pages for Syften, F5Bot, IdeaBrowser and PainOnSocial were not retrieved; the figures above are third-party.
- No founder-reported GummySearch metrics were retrieved.

## 7. Validating scores: avoiding false positives (loud minorities, hype) and human-in-the-loop

### Takeaway
The literature found mainly supports human-labeled gold sets, multi-LLM consensus labeling and filtering low-value feedback. The guards specific to social data (unique-author counting, community normalization, recurrence over time, WTP gating) are proposals inferred here, not validated methods.

### Cited Findings
- Filter unhelpful or false reviews before elicitation. — [arXiv 2409.15473](https://arxiv.org/html/2409.15473v1)
- Multi-LLM consensus labels are highly accurate for app feedback. — [arXiv 2507.08250](https://arxiv.org/html/2507.08250v1)
- Base LLMs are not specific enough for needs extraction; fine-tuning on expert labels reaches analyst level. — [arXiv 2503.01870](https://arxiv.org/abs/2503.01870v1)
- ODI is built on survey samples (reportedly n ≥ 180), so social proxies should be followed by survey or interview validation. — [notesforgrowth](https://notesforgrowth.github.io/Opportunity-Score)

### Inferences
- **Loud-minority guards:**
  - Count unique authors rather than posts.
  - Cap the contribution of any single thread or author (e.g. at most 3 mentions per author per cluster).
  - Require at least 2 platforms or communities and at least 3 distinct weeks before a cluster ranks highly.
  - Normalize engagement by community size.
- **Hype guards:**
  - Separate spike from sustained recurrence.
  - Discount clusters driven by one news event or launch.
  - Compare with search-trend data.
- **Bot and astroturf guards:**
  - account-age and karma thresholds
  - duplicate-template detection
  - excluding posts that promote a product
- **Human-in-the-loop:**
  - A reviewer UI shows each top cluster with its evidence quotes, competitor gap and score breakdown. The reviewer accepts or rejects it, and the decisions feed weight tuning (e.g. logistic regression of human "worth pursuing" labels on the score components).
  - Re-check extraction accuracy on the gold set monthly.
- **External validation ladder** for the top 3–5 ideas: landing page or waitlist with ad spend, a short ODI-style survey (importance and satisfaction for 5–10 outcomes) in the source communities, 5–10 interviews, then a pre-sale.

### Gaps
- I found no empirical study quantifying false-positive rates of social-listening-based idea scoring.
