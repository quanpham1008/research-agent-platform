"""Deterministic 4-axis Viral Hook Bank & SEO Brief builders over verbatim-verified quotes."""

from __future__ import annotations

from typing import Any, Literal, Sequence

from analysis.extract_llm import verify_verbatim_quote

ViralAxis = Literal[
    "identity_mirror",
    "acute_pain_relief",
    "utility_shortcut",
    "social_bond",
]

VIRAL_AXES: tuple[ViralAxis, ...] = (
    "identity_mirror",
    "acute_pain_relief",
    "utility_shortcut",
    "social_bond",
)

_RECOMMENDED_CHANNELS_BY_MARKET: dict[str, list[str]] = {
    "vn": ["tiktok_vn", "threads_vn", "yt_shorts"],
    "cn": ["douyin", "xiaohongshu", "bilibili"],
    "us": ["tiktok", "reels", "yt_shorts"],
    "global": ["tiktok", "reels", "yt_shorts"],
}

_AXIS_CTA_BEHAVIOR: dict[ViralAxis, str] = {
    "identity_mirror": "share",
    "acute_pain_relief": "save",
    "utility_shortcut": "try_free_tool",
    "social_bond": "tag_friend",
}

_AXIS_KEYWORDS: dict[ViralAxis, tuple[str, ...]] = {
    "identity_mirror": (
        # Vietnamese
        "overthinking",
        "hiểu bản thân",
        "bản thân",
        "tarot",
        "tử vi",
        "cung hoàng đạo",
        "thần số học",
        "tính cách",
        "mbti",
        "nhân cách",
        "nội tâm",
        "hướng nội",
        "chiêm tinh",
        "chính mình",
        "bói",
        # English
        "understand myself",
        "self-discovery",
        "identity",
        "astrology",
        "zodiac",
        "numerology",
        "personality",
        "introvert",
        "who am i",
        "inner self",
        "horoscope",
        "self-reflection",
        # Chinese
        "塔罗",
        "星座",
        "八字",
        "紫微",
        "性格",
        "内耗",
        "了解自己",
        "自我",
        "内向",
        "玄学",
    ),
    "acute_pain_relief": (
        # Vietnamese
        "mất ngủ",
        "không ngủ được",
        "lo âu",
        "stress",
        "căng thẳng",
        "hoảng loạn",
        "đau đầu",
        "trầm cảm",
        "1 giờ sáng",
        "2 giờ sáng",
        "3 giờ sáng",
        "nửa đêm",
        "kiệt sức",
        "chữa lành",
        "tổn thương",
        "áp lực",
        "bế tắc",
        "cô đơn",
        "mệt mỏi",
        # English
        "insomnia",
        "can't sleep",
        "cannot sleep",
        "anxiety",
        "anxious",
        "panic",
        "stressed",
        "burnout",
        "depressed",
        "lonely",
        "crying",
        "1am",
        "2am",
        "3am",
        "midnight",
        "overwhelmed",
        "exhausted",
        "relief",
        "calm down",
        "healing",
        # Chinese
        "失眠",
        "焦虑",
        "压力",
        "崩溃",
        "抑郁",
        "睡不着",
        "凌晨",
        "半夜",
        "治愈",
        "难过",
        "孤独",
    ),
    "utility_shortcut": (
        # Vietnamese
        "thu phí",
        "ép mua",
        "trả phí",
        "đắt quá",
        "miễn phí",
        "nhanh hơn",
        "tự động",
        "tiết kiệm",
        "công cụ",
        "quảng cáo",
        "mất thời gian",
        "thủ công",
        "đồng bộ",
        "sao lưu",
        "gói vip",
        "triệu",
        "nạp tiền",
        # English
        "paywall",
        "expensive",
        "subscription",
        "free",
        "shortcut",
        "faster",
        "automate",
        "automation",
        "tool",
        "save time",
        "manual",
        "slow",
        "too many ads",
        "ads",
        "sync",
        "backup",
        "export",
        "template",
        "calculator",
        "tracker",
        "one-time",
        # Chinese
        "收费",
        "太贵",
        "免费",
        "广告",
        "自动",
        "快捷",
        "工具",
        "省时",
        "同步",
        "备份",
        "订阅",
    ),
    "social_bond": (
        # Vietnamese
        "bạn bè",
        "cùng nhau",
        "người yêu",
        "cặp đôi",
        "gia đình",
        "thú cưng",
        "nuôi thú",
        "nhắc bạn",
        "rủ bạn",
        "chia sẻ",
        "gắn kết",
        "vợ chồng",
        "bạn thân",
        "cộng đồng",
        # English
        "friends",
        "friend",
        "together",
        "partner",
        "couple",
        "family",
        "group",
        "pet",
        "buddy",
        "social",
        "bond",
        "accountability",
        "community",
        "share with",
        "team",
        # Chinese
        "朋友",
        "一起",
        "情侣",
        "家人",
        "宠物",
        "陪伴",
        "搭子",
        "社区",
        "分享",
    ),
}


def _get_field(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _normalize_quote_key(quote: str) -> str:
    return " ".join((quote or "").split()).strip().lower()


def _recommended_channels(market: str) -> list[str]:
    key = (market or "vn").strip().lower()
    return list(_RECOMMENDED_CHANNELS_BY_MARKET.get(key, _RECOMMENDED_CHANNELS_BY_MARKET["global"]))


def classify_viral_axis(
    text: str, *, persona: str = "", jtbd: str = ""
) -> ViralAxis:
    """Deterministically classify a quote/pain signal into one of the 4 viral positioning axes."""
    combined = " ".join(part for part in (text, persona, jtbd) if part).lower()
    if not combined:
        return "utility_shortcut"

    scores: dict[ViralAxis, int] = {axis: 0 for axis in VIRAL_AXES}
    for axis, keywords in _AXIS_KEYWORDS.items():
        for kw in keywords:
            if kw in combined:
                # Multi-word phrases carry slightly higher signal than single words
                scores[axis] += 2 if " " in kw else 1

    best_axis: ViralAxis = "utility_shortcut"
    best_score = 0
    for axis in VIRAL_AXES:
        if scores[axis] > best_score:
            best_score = scores[axis]
            best_axis = axis
    return best_axis


def _make_hook_seed(quote: str, axis: ViralAxis) -> str:
    """Build a concise 0-3s hook seed grounded strictly in the verified quote."""
    snippet = " ".join(quote.split()).strip()
    if len(snippet) > 120:
        snippet = snippet[:117].rstrip() + "..."
    prefixes: dict[ViralAxis, str] = {
        "identity_mirror": "POV:",
        "acute_pain_relief": "If this hits right now:",
        "utility_shortcut": "Stop overpaying —",
        "social_bond": "Send this to someone who needs:",
    }
    return f"{prefixes[axis]} \"{snippet}\""


def build_viral_hook_bank(
    watch_slug: str,
    cluster_slug: str,
    *,
    market: str = "vn",
    quotes_with_sources: Sequence[dict[str, Any]],
    competitors: Sequence[dict[str, Any]] | None = None,
    limit_per_axis: int = 5,
) -> dict[str, Any]:
    """Build a 4-axis ViralHookBank, strictly dropping any quote failing verbatim verification."""
    cap = max(1, int(limit_per_axis))
    axes: dict[str, list[dict[str, Any]]] = {axis: [] for axis in VIRAL_AXES}
    seen_quotes: set[str] = set()

    for entry in quotes_with_sources:
        quote = str(_get_field(entry, "quote", "") or "").strip()
        source_text = str(_get_field(entry, "source_text", "") or "").strip()
        if not quote or not source_text or not verify_verbatim_quote(quote, source_text):
            continue

        q_key = _normalize_quote_key(quote)
        if q_key in seen_quotes:
            continue
        seen_quotes.add(q_key)

        persona = str(_get_field(entry, "persona", "") or "")
        jtbd = str(_get_field(entry, "jtbd", "") or "")
        axis = classify_viral_axis(quote, persona=persona, jtbd=jtbd)
        if len(axes[axis]) >= cap:
            continue

        axes[axis].append(
            {
                "quote": quote,
                "source_url": str(_get_field(entry, "source_url", "") or ""),
                "platform": str(_get_field(entry, "platform", "") or ""),
                "hook_0_3s_seed": _make_hook_seed(quote, axis),
                "suggested_cta_behavior": _AXIS_CTA_BEHAVIOR[axis],
            }
        )

    competitor_weaknesses: list[dict[str, Any]] = []
    for comp in competitors or []:
        app_name = str(
            _get_field(comp, "app_name", "") or _get_field(comp, "name", "") or ""
        ).strip()
        if not app_name:
            continue
        rating = _get_field(comp, "rating", None)
        top_quote = str(_get_field(comp, "top_complaint_quote", "") or "").strip()
        if not top_quote:
            samples = _get_field(comp, "sample_complaints", None) or []
            if samples:
                top_quote = str(samples[0]).strip()
        comp_source = str(_get_field(comp, "source_text", "") or "").strip()
        if comp_source and top_quote and not verify_verbatim_quote(top_quote, comp_source):
            top_quote = ""
        competitor_weaknesses.append(
            {
                "app_name": app_name,
                "rating": rating,
                "top_complaint_quote": top_quote,
            }
        )

    return {
        "watch_slug": watch_slug,
        "cluster_slug": cluster_slug,
        "market": (market or "vn").strip().lower(),
        "recommended_channels": _recommended_channels(market),
        "axes": axes,
        "competitor_weaknesses": competitor_weaknesses,
    }


def build_seo_brief(
    watch_slug: str,
    cluster_slug: str,
    *,
    cluster: dict[str, Any] | Any,
    trends: Sequence[dict[str, Any] | Any] | None = None,
    competitors: Sequence[dict[str, Any] | Any] | None = None,
    quotes_with_sources: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a grounded SEO brief with verified quotes, real trend data, and competitor gaps."""
    title = str(_get_field(cluster, "title", "") or "").strip()
    description = str(_get_field(cluster, "description", "") or "").strip()
    primary_problem = str(_get_field(cluster, "primary_problem", "") or "").strip()
    if not primary_problem:
        primary_problem = f"{title}: {description}".strip(": ") if (title or description) else cluster_slug

    verified_quotes: list[dict[str, str]] = []
    personas: list[str] = []
    seen_quotes: set[str] = set()
    seen_personas: set[str] = set()

    for p in _get_field(cluster, "personas", None) or []:
        p_clean = str(p).strip()
        if p_clean and p_clean.lower() not in seen_personas:
            seen_personas.add(p_clean.lower())
            personas.append(p_clean)

    for entry in quotes_with_sources or []:
        quote = str(_get_field(entry, "quote", "") or "").strip()
        source_text = str(_get_field(entry, "source_text", "") or "").strip()
        if not quote or not source_text or not verify_verbatim_quote(quote, source_text):
            continue
        q_key = _normalize_quote_key(quote)
        if q_key in seen_quotes:
            continue
        seen_quotes.add(q_key)
        verified_quotes.append(
            {
                "quote": quote,
                "source_url": str(_get_field(entry, "source_url", "") or ""),
                "platform": str(_get_field(entry, "platform", "") or ""),
            }
        )
        persona = str(_get_field(entry, "persona", "") or "").strip()
        if persona and persona.lower() not in seen_personas:
            seen_personas.add(persona.lower())
            personas.append(persona)

    keywords_with_trends: list[dict[str, Any]] = []
    seen_keywords: set[str] = set()
    for t in trends or []:
        kw = str(_get_field(t, "keyword", "") or _get_field(t, "query", "") or "").strip()
        if not kw or kw.lower() in seen_keywords:
            continue
        seen_keywords.add(kw.lower())
        keywords_with_trends.append(
            {
                "keyword": kw,
                "avg_interest": _get_field(t, "avg_interest", None),
                "trend_status": str(
                    _get_field(t, "trend_status", "")
                    or _get_field(t, "direction", "")
                    or "unknown"
                ),
                "momentum_pct": _get_field(t, "momentum_pct", None),
            }
        )

    competitor_gaps: list[str] = []
    for comp in competitors or []:
        app_name = str(
            _get_field(comp, "app_name", "") or _get_field(comp, "name", "") or ""
        ).strip()
        gap = str(
            _get_field(comp, "gap", "")
            or _get_field(comp, "top_complaint_quote", "")
            or ""
        ).strip()
        if not gap:
            samples = _get_field(comp, "sample_complaints", None) or []
            if samples:
                gap = str(samples[0]).strip()
        if app_name and gap:
            competitor_gaps.append(f"{app_name}: {gap}")
        elif gap:
            competitor_gaps.append(gap)

    recommended_free_tools: list[str] = []
    topic_label = title or cluster_slug.replace("-", " ")
    if topic_label:
        recommended_free_tools.append(f"Free interactive {topic_label} quick-check tool (no login required)")
        if competitor_gaps:
            recommended_free_tools.append(
                f"Ad-free {topic_label} starter web utility addressing top competitor friction"
            )

    return {
        "watch_slug": watch_slug,
        "cluster_slug": cluster_slug,
        "primary_problem": primary_problem,
        "personas": personas,
        "keywords_with_trends": keywords_with_trends,
        "competitor_gaps": competitor_gaps,
        "recommended_free_tools": recommended_free_tools,
        "verified_quotes": verified_quotes,
    }
