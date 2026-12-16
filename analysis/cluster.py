"""Domain-agnostic cross-lingual pain clustering (universal app themes + TF-IDF emerging clusters)."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
from typing import Sequence

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

from analysis.filter import PainSignal
from persistence.models.corpus import ItemDoc

MAX_MENTIONS_PER_AUTHOR = 3


@dataclass(frozen=True)
class ThemeRule:
    slug: str
    title: str
    description: str
    trend_suffix_en: str
    trend_suffix_vi: str
    pattern: re.Pattern[str]


# Universal cross-lingual (EN / VI / ZH) pain themes applicable to any mobile/web app niche.
THEME_RULES: tuple[ThemeRule, ...] = (
    ThemeRule(
        slug="paywall-ads-pricing",
        title="Quảng cáo dày đặc, paywall & subscription quá đắt",
        description="Người dùng phàn nàn app chèn quảng cáo gây khó chịu, khóa tính năng cơ bản sau paywall hoặc phí thuê bao định kỳ quá cao.",
        trend_suffix_en="free",
        trend_suffix_vi="miễn phí",
        pattern=re.compile(
            r"quảng cáo|thu phí|bắt trả phí|hút máu|đắt quá|quá đắt|gói pro|mua gói|trả tiền|"
            r"\bads?\b|\bpaywall\b|\bsubscription\b|\bexpensive\b|\boverpriced\b|\bmonthly fee\b|\bpremium\b|\bfree tier\b|\bpricing\b|\bcharged\b|"
            r"广告|收费|太贵|会员|订阅|买断|付费|扣费",
            re.IGNORECASE,
        ),
    ),
    ThemeRule(
        slug="automation-smart-features",
        title="Thiếu tự động hóa, nhận diện thông minh (OCR / Scan / AI / Nhắc nhở / Tích hợp)",
        description="Người dùng mất nhiều công nhập liệu thủ công hoặc thiếu tính năng tự động nhận diện, quét, nhắc nhở đúng lúc và tích hợp hệ sinh thái.",
        trend_suffix_en="",
        trend_suffix_vi="",
        pattern=re.compile(
            r"tự động|nhập tay|thủ công|nhắc nhở|thông báo|quét|chụp|nhận diện|giọng nói|tích hợp|widget|kết nối|ngân hàng|mã vạch|calo|hóa đơn|"
            r"\bauto[- ]?(?:import|track|sync|detect|scan|categoriz)\w*\b|\bmanual(?:ly)?\b|\bscan(?:ner|ning)?\b|\bocr\b|\bbarcode\b|\breminder\w*\b|\bnotification\w*\b|\bwidget\w*\b|\bintegrat\w*\b|\bbank\b|\bai\b|"
            r"自动|手动|提醒|通知|扫描|拍照|识别|语音|小组件|同步|集成|打卡",
            re.IGNORECASE,
        ),
    ),
    ThemeRule(
        slug="sync-backup-data-loss",
        title="Lỗi đồng bộ đa thiết bị, mất dữ liệu & thiếu sao lưu / chế độ offline",
        description="Người dùng bị mất dữ liệu khi cập nhật hoặc đổi máy (iOS ↔ Android), lỗi đồng bộ cloud, hoặc muốn dùng offline bảo mật không lệ thuộc server.",
        trend_suffix_en="offline",
        trend_suffix_vi="",
        pattern=re.compile(
            r"mất dữ liệu|mất hết|đồng bộ|sao lưu|backup|đăng nhập|tài khoản|offline|ngoại tuyến|bảo mật|riêng tư|đổi máy|"
            r"\bsync\w*\b|\blost (?:all |my )?data\b|\bdata loss\b|\bbackup\b|\boffline\b|\bprivacy\b|\blocal[- ]?first\b|\bcloud\b|\blogin\b|\bsign[- ]?in\b|\bicloud\b|"
            r"同步|数据丢失|丢失|备份|离线|本地|隐私|云端|登录|换手机",
            re.IGNORECASE,
        ),
    ),
    ThemeRule(
        slug="crash-bugs-performance",
        title="App hay crash, lag, lỗi cập nhật & thiếu ổn định",
        description="Người dùng gặp tình trạng văng app, treo màn hình, mở chậm hoặc tính năng quen thuộc bị hỏng ngay sau bản cập nhật mới.",
        trend_suffix_en="alternative",
        trend_suffix_vi="",
        pattern=re.compile(
            r"văng|treo|giật|lag|chậm|lỗi|không mở được|cập nhật xong|đứng máy|"
            r"\bcrash\w*\b|\bbug\w*\b|\bfreez\w*\b|\bslow\b|\bbroken\b|\bglitch\w*\b|\bloading\b|\bupdate\b|\bunusable\b|\bdoesn'?t work\b|"
            r"崩溃|闪退|卡顿|打不开|更新后|bug|闪退",
            re.IGNORECASE,
        ),
    ),
    ThemeRule(
        slug="export-reporting-analytics",
        title="Thiếu thống kê/báo cáo trực quan, tùy biến & xuất dữ liệu mở (CSV/PDF/Excel)",
        description="Người dùng cần thống kê rõ ràng theo nhiều khung thời gian, tùy biến linh hoạt và xuất dữ liệu chuẩn sang CSV/PDF/Excel mà không bị khóa chặt.",
        trend_suffix_en="app",
        trend_suffix_vi="",
        pattern=re.compile(
            r"xuất|excel|csv|pdf|báo cáo|biểu đồ|thống kê|danh mục|phân loại|tùy chỉnh|tùy biến|bộ lọc|tìm kiếm|"
            r"\bexport\b|\bcsv\b|\bexcel\b|\bpdf\b|\bspreadsheet\b|\breport\w*\b|\bchart\w*\b|\bstat(?:s|istics)?\b|\bcustomiz\w*\b|\bcategor\w*\b|\bfilter\w*\b|\bsearch\b|"
            r"导出|报表|图表|统计|分类|自定义|筛选|搜索|excel|csv|pdf",
            re.IGNORECASE,
        ),
    ),
    ThemeRule(
        slug="ux-complexity-bloated",
        title="Giao diện rườm rà, nhiều tính năng thừa & khó thao tác nhanh",
        description="Người dùng muốn trải nghiệm gọn, mở lên thao tác xong trong vài giây thay vì giao diện rối mắt, nhiều bước hoặc đổi UI làm khó dùng.",
        trend_suffix_en="simple",
        trend_suffix_vi="",
        pattern=re.compile(
            r"rườm rà|nhằng nhằng|khó dùng|rối mắt|phức tạp|đơn giản|nhập nhanh|ghi nhanh|giao diện|tối giản|"
            r"\bcomplicated\b|\bclunky\b|\bbloated\b|\bconfusing\b|\bsimple\b|\bminimal\w*\b|\bui\b|\bux\b|\binterface\b|\bclean\b|\bdark mode\b|"
            r"复杂|繁琐|难用|界面|简洁|极简|干净|太乱|多余|夜间模式",
            re.IGNORECASE,
        ),
    ),
    ThemeRule(
        slug="sharing-localization-ecosystem",
        title="Thiếu chia sẻ nhóm/gia đình, đa ngôn ngữ/dữ liệu bản địa & đa nền tảng",
        description="Người dùng cần dùng chung trong gia đình/nhóm, dữ liệu phù hợp bản địa (tiếng Việt/chế độ bản địa) hoặc hỗ trợ đồng đều iOS/Android/Web/Watch.",
        trend_suffix_en="",
        trend_suffix_vi="tiếng việt",
        pattern=re.compile(
            r"gia đình|vợ chồng|chia sẻ|nhóm|tiếng việt|việt nam|đa nền tảng|ipad|mac|web|apple watch|"
            r"\bshared?\b|\bcouple\w*\b|\bfamily\b|\bgroup\b|\bteam\b|\bvietnamese\b|\blanguage\b|\bipad\b|\bdesktop\b|\bweb app\b|\bapple watch\b|\bmulti[- ]?currenc\w*\b|"
            r"家庭|情侣|多人|共享|中文|汉化|网页版|桌面版|ipad|手表",
            re.IGNORECASE,
        ),
    ),
)


@dataclass
class EvidenceQuote:
    item_id: str
    platform: str
    market: str
    lang: str
    kind: str
    url: str
    excerpt: str
    rating: int | None
    likes: int
    wtp_signal: str
    author_prefix: str
    published_at: datetime | None


@dataclass
class PainCluster:
    slug: str
    title: str
    description: str
    trend_query_en: str
    trend_query_vi: str
    total_raw_mentions: int
    capped_mentions: int
    unique_authors: int
    platforms: list[str]
    markets: list[str]
    weeks_active: int
    review_1_3_count: int
    social_count: int
    avg_severity: float
    wtp_explicit_count: int
    wtp_implicit_count: int
    platform_hint_counts: dict[str, int]
    top_terms: list[str] = field(default_factory=list)
    top_quotes: list[EvidenceQuote] = field(default_factory=list)
    signals: list[PainSignal] = field(default_factory=list, repr=False)


@dataclass
class CompetitorAppProfile:
    platform: str
    app_id: str
    name: str
    url: str
    market: str
    developer: str | None
    rating: float | None
    rating_count: int
    price: str | None
    updated_at: str | None
    low_star_reviews_collected: int
    total_reviews_collected: int
    sample_complaints: list[str] = field(default_factory=list)


def _cap_by_author(signals: Sequence[PainSignal]) -> list[PainSignal]:
    """Enforce max 3 mentions per author_hash per cluster to suppress noisy individuals."""
    counts: Counter[str] = Counter()
    kept: list[PainSignal] = []
    ordered = sorted(
        signals,
        key=lambda s: (s.severity, s.wtp_signal == "explicit", s.likes, len(s.excerpt)),
        reverse=True,
    )
    for sig in ordered:
        key = f"{sig.platform}:{sig.author_hash}" if sig.author_hash else f"anon:{sig.item_id}"
        if counts[key] >= MAX_MENTIONS_PER_AUTHOR:
            continue
        counts[key] += 1
        kept.append(sig)
    return kept


def _weeks_active(signals: Sequence[PainSignal]) -> int:
    weeks: set[tuple[int, int]] = set()
    for s in signals:
        if s.published_at is not None:
            dt = (
                s.published_at.replace(tzinfo=timezone.utc)
                if s.published_at.tzinfo is None
                else s.published_at.astimezone(timezone.utc)
            )
            iso = dt.isocalendar()
            weeks.add((iso.year, iso.week))
    return len(weeks)


def _extract_top_terms(signals: Sequence[PainSignal], limit: int = 6) -> list[str]:
    texts = [s.excerpt for s in signals if len(s.excerpt) >= 15]
    if len(texts) < 3:
        return []
    try:
        vec = TfidfVectorizer(
            token_pattern=r"(?u)\b[a-zA-ZÀ-ỹ\u4e00-\u9fff]{3,}\b",
            max_features=300,
            stop_words="english",
            min_df=2,
        )
        X = vec.fit_transform(texts)
        scores = np.asarray(X.sum(axis=0)).ravel()
        names = vec.get_feature_names_out()
        stop_vi = {
            "không", "được", "của", "cho", "nhưng", "nhiều", "người", "dùng",
            "này", "mình", "app", "ứng", "dụng", "rất", "với", "các", "cũng",
            "tôi", "khi", "còn", "như", "phải", "nên", "mới", "bạn", "đang",
        }
        order = np.argsort(scores)[::-1]
        out: list[str] = []
        for idx in order:
            term = str(names[idx])
            if term.lower() in stop_vi:
                continue
            out.append(term)
            if len(out) >= limit:
                break
        return out
    except ValueError:
        return []


def _compose_trend_query(base: str, suffix: str) -> str:
    base_clean = base.strip()
    suf_clean = suffix.strip()
    if not suf_clean or suf_clean.lower() in base_clean.lower():
        return base_clean
    # Keep Google Trends queries concise (2-4 words) so Trends returns signal instead of empty
    if len(base_clean.split()) >= 3:
        return base_clean
    return f"{suf_clean} {base_clean}" if suf_clean in ("free", "offline", "simple") else f"{base_clean} {suf_clean}"


def _build_cluster(
    slug: str,
    title: str,
    description: str,
    trend_query_en: str,
    trend_query_vi: str,
    raw_signals: Sequence[PainSignal],
) -> PainCluster:
    capped = _cap_by_author(raw_signals)
    author_keys = {
        f"{s.platform}:{s.author_hash}" if s.author_hash else f"anon:{s.item_id}"
        for s in capped
    }
    platforms = sorted({s.platform for s in capped})
    markets = sorted({s.market for s in capped})
    review_1_3 = sum(
        1 for s in capped if s.kind == "review" and s.rating is not None and s.rating <= 3
    )
    social_cnt = len(capped) - review_1_3
    avg_sev = round(sum(s.severity for s in capped) / max(1, len(capped)), 2)
    wtp_exp = sum(1 for s in capped if s.wtp_signal == "explicit")
    wtp_imp = sum(1 for s in capped if s.wtp_signal == "implicit")

    hint_counts: Counter[str] = Counter()
    for s in capped:
        hint_counts.update(s.platform_hints)

    quotes: list[EvidenceQuote] = []
    used_platforms: Counter[str] = Counter()
    ranked = sorted(
        capped,
        key=lambda s: (
            s.kind == "review",
            s.wtp_signal == "explicit",
            s.severity,
            s.likes,
            1 if 40 <= len(s.excerpt) <= 280 else 0,
        ),
        reverse=True,
    )
    for s in ranked:
        if len(quotes) >= 5:
            break
        if used_platforms[s.platform] >= 2 and len(platforms) > 1:
            continue
        used_platforms[s.platform] += 1
        quotes.append(
            EvidenceQuote(
                item_id=s.item_id,
                platform=s.platform,
                market=s.market,
                lang=s.lang,
                kind=s.kind,
                url=s.url,
                excerpt=s.excerpt,
                rating=s.rating,
                likes=s.likes,
                wtp_signal=s.wtp_signal,
                author_prefix=(s.author_hash[:8] if s.author_hash else "anon"),
                published_at=s.published_at,
            )
        )

    return PainCluster(
        slug=slug,
        title=title,
        description=description,
        trend_query_en=trend_query_en,
        trend_query_vi=trend_query_vi,
        total_raw_mentions=len(raw_signals),
        capped_mentions=len(capped),
        unique_authors=len(author_keys),
        platforms=platforms,
        markets=markets,
        weeks_active=_weeks_active(capped),
        review_1_3_count=review_1_3,
        social_count=social_cnt,
        avg_severity=avg_sev,
        wtp_explicit_count=wtp_exp,
        wtp_implicit_count=wtp_imp,
        platform_hint_counts=dict(hint_counts),
        top_terms=_extract_top_terms(capped),
        top_quotes=quotes,
        signals=capped,
    )


def cluster_pain_signals(
    signals: Sequence[PainSignal],
    *,
    default_trend_en: str = "productivity app",
    default_trend_vi: str = "ứng dụng",
) -> list[PainCluster]:
    """Group pain signals into universal cross-lingual themes + TF-IDF emerging niche clusters."""
    if not signals:
        return []

    buckets: dict[str, list[PainSignal]] = defaultdict(list)
    unmatched: list[PainSignal] = []

    for sig in signals:
        matched_any = False
        for rule in THEME_RULES:
            if rule.pattern.search(sig.full_text):
                buckets[rule.slug].append(sig)
                matched_any = True
        if not matched_any:
            unmatched.append(sig)

    clusters: list[PainCluster] = []
    rules_by_slug = {r.slug: r for r in THEME_RULES}
    for slug, group in buckets.items():
        if not group:
            continue
        r = rules_by_slug[slug]
        clusters.append(
            _build_cluster(
                slug=r.slug,
                title=r.title,
                description=r.description,
                trend_query_en=_compose_trend_query(default_trend_en, r.trend_suffix_en),
                trend_query_vi=_compose_trend_query(default_trend_vi, r.trend_suffix_vi),
                raw_signals=group,
            )
        )

    if len(unmatched) >= 4:
        texts = [s.excerpt for s in unmatched]
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=2000)
        X = vec.fit_transform(texts).toarray()
        n_clusters = min(3, max(1, len(unmatched) // 8))
        if n_clusters > 1 and np.linalg.norm(X) > 0:
            labels = AgglomerativeClustering(
                n_clusters=n_clusters, metric="euclidean", linkage="ward"
            ).fit_predict(X)
        else:
            labels = np.zeros(len(unmatched), dtype=int)

        res_groups: dict[int, list[PainSignal]] = defaultdict(list)
        for idx, lbl in enumerate(labels):
            res_groups[int(lbl)].append(unmatched[idx])

        for cid, grp in res_groups.items():
            if len(grp) < 3:
                continue
            lead = grp[0].excerpt[:80]
            clusters.append(
                _build_cluster(
                    slug=f"emerging-cluster-{cid + 1}",
                    title=f"Vấn đề đặc thù ngách #{cid + 1}: {lead}",
                    description="Nhóm phàn nàn đặc thù của ngách tự động gom cụm bằng TF-IDF ngoài các nhóm phổ quát.",
                    trend_query_en=default_trend_en,
                    trend_query_vi=default_trend_vi,
                    raw_signals=grp,
                )
            )

    clusters.sort(key=lambda c: (c.unique_authors, len(c.platforms), c.avg_severity), reverse=True)
    return clusters


def build_competitor_profiles(items: Sequence[ItemDoc]) -> list[CompetitorAppProfile]:
    """Summarize collected app_listing items + attach 1-3 star review stats by parent_id."""
    listings = [it for it in items if it.kind == "app_listing"]
    reviews_by_app: dict[tuple[str, str], list[ItemDoc]] = defaultdict(list)
    for it in items:
        if it.kind == "review" and it.parent_id:
            reviews_by_app[(it.platform, it.parent_id)].append(it)

    profiles: list[CompetitorAppProfile] = []
    seen_keys: set[tuple[str, str]] = set()
    for app in listings:
        key = (app.platform, app.platform_item_id)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        app_revs = reviews_by_app.get(key, [])
        low_revs = [
            r
            for r in app_revs
            if isinstance(r.engagement.get("rating"), (int, float))
            and r.engagement["rating"] <= 3
        ]
        rating_raw = app.engagement.get("rating")
        rating = round(float(rating_raw), 2) if isinstance(rating_raw, (int, float)) else None
        rc_raw = app.engagement.get("rating_count")
        rating_count = int(rc_raw) if isinstance(rc_raw, (int, float)) else 0
        price_val = app.meta.get("price")
        currency = app.meta.get("currency") or ""
        if price_val is None:
            price = None
        elif price_val in (0, 0.0):
            price = "Free"
        else:
            price = f"{price_val} {currency}".strip()

        samples = [
            (r.text or r.title or "").strip()[:160]
            for r in sorted(
                low_revs,
                key=lambda x: (x.engagement.get("rating") or 3, -len(x.text or "")),
            )[:3]
            if (r.text or r.title)
        ]

        profiles.append(
            CompetitorAppProfile(
                platform=app.platform,
                app_id=app.platform_item_id,
                name=app.title or app.platform_item_id,
                url=app.url,
                market=app.market,
                developer=app.meta.get("developer"),
                rating=rating,
                rating_count=rating_count,
                price=price,
                updated_at=app.meta.get("updated_at"),
                low_star_reviews_collected=len(low_revs),
                total_reviews_collected=len(app_revs),
                sample_complaints=samples,
            )
        )

    profiles.sort(
        key=lambda p: (p.low_star_reviews_collected, p.rating_count), reverse=True
    )
    return profiles
