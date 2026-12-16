"""Tier-0 multilingual pain filtering, WTP detection, severity scoring, and platform hint extraction."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import re

from persistence.models.corpus import ItemDoc

_PAIN_LEXICON = re.compile(
    r"("
    # Vietnamese
    r"bực|khó chịu|lỗi|treo|văng|giật|lag|chậm|quảng cáo|mất dữ liệu|mất hết|"
    r"không đồng bộ|đồng bộ lỗi|đắt quá|quá đắt|bắt trả phí|hút máu|thu phí|"
    r"khó dùng|rườm rà|phiền|chán|tệ|kém|không hỗ trợ|chưa hỗ trợ|thiếu tính năng|"
    r"có app nào|app nào tốt|ước gì|mong app|cần app|nhập tay|thủ công|không đọc được|"
    r"không kết nối|lỗi đăng nhập|không đăng nhập|không xuất được|quên ghi|lười nhập|"
    # English
    r"\bcrash(?:es|ed|ing)?\b|\bbug(?:s|gy)?\b|\bbroken\b|\bfreez(?:e|es|ing)\b|"
    r"\bexpensive\b|\boverpriced\b|\bsubscription\b|\bpaywall\b|\btoo many ads\b|\bads?\b|"
    r"\bsync(?:ing)?\b|\blost (?:my )?data\b|\bdata loss\b|\bmissing\b|\bslow\b|"
    r"\bhate\b|\bannoying\b|\bfrustrat(?:ing|ed)\b|\bterrible\b|\bhorrible\b|\buseless\b|"
    r"\bcomplicated\b|\bclunky\b|\bbloated\b|\bconfusing\b|\bmanual(?:ly)?\b|"
    r"\bis there an? app\b|\blooking for an? app\b|\balternative(?:s)?\b|\bwish\b|"
    r"\bdoesn'?t work\b|\bwon'?t (?:sync|load|connect|export)\b|\bcan'?t (?:export|sync|import)\b|"
    # Chinese
    r"难用|太难用|不好用|广告|太多广告|收费|太贵|贵死了|会员|订阅|同步|丢失|数据丢失|"
    r"崩溃|闪退|卡顿|慢|麻烦|繁琐|复杂|有没有.*(?:app|软件)|求推荐|吐槽|不能导出|无法导出|"
    r"隐私|离线|手动|自动记账|不准确|识别不了|不支持"
    r")",
    re.IGNORECASE,
)

_WTP_EXPLICIT = re.compile(
    r"("
    r"sẵn sàng trả|chấp nhận trả|mua bản pro|đã mua|mua gói|trả tiền để|"
    r"\bwilling to pay\b|\bwould pay\b|\bhappily pay\b|\bpaid for\b|\bpay for\b|\bone[- ]time (?:purchase|fee)\b|"
    r"愿意付费|愿意花钱|买断|付费版|花钱买"
    r")",
    re.IGNORECASE,
)

_WTP_IMPLICIT = re.compile(
    r"("
    r"đắt quá|quá đắt|thu phí|bắt trả phí|gói pro|miễn phí|quảng cáo nhiều|bỏ quảng cáo|"
    r"\bexpensive\b|\boverpriced\b|\bsubscription\b|\bpaywall\b|\bpricing\b|\bprice\b|\bmonthly fee\b|\bremove ads\b|"
    r"太贵|收费|订阅|会员|去广告|免费替代"
    r")",
    re.IGNORECASE,
)

_HIGH_SEVERITY = re.compile(
    r"("
    r"mất dữ liệu|mất hết|không đăng nhập|văng|crash|treo|hút máu|lừa đảo|"
    r"\blost (?:all |my )?data\b|\bdata loss\b|\bunusable\b|\bcrash(?:es|ed|ing)?\b|\bwon'?t open\b|\bscam\b|\bcharged me\b|"
    r"数据丢失|崩溃|闪退|扣费|打不开"
    r")",
    re.IGNORECASE,
)

_PLATFORM_HINT_PATTERNS: dict[str, re.Pattern[str]] = {
    "mobile:offline": re.compile(r"\boffline\b|ngoại tuyến|không cần mạng|离线|本地", re.IGNORECASE),
    "mobile:camera_ocr": re.compile(r"\b(?:ocr|receipt|scan(?:ning)?|camera|photo)\b|chụp hóa đơn|quét hóa đơn|bill|拍照|识别|发票", re.IGNORECASE),
    "mobile:bank_sms_sync": re.compile(r"\b(?:bank|plaid|sms|auto[- ]?import|open banking)\b|ngân hàng|tin nhắn|biến động số dư|tự động nhập|银行|账单|微信|支付宝", re.IGNORECASE),
    "mobile:quick_entry": re.compile(r"\b(?:quick|fast|widget|voice|shortcut|tap)\b|nhập nhanh|ghi nhanh|giọng nói|tiện ích|快捷|语音|小组件|随手", re.IGNORECASE),
    "mobile:push_reminder": re.compile(r"\b(?:notification|reminder|alert|budget alert)\b|nhắc nhở|thông báo|cảnh báo|提醒|通知", re.IGNORECASE),
    "web:export_reporting": re.compile(r"\b(?:csv|excel|spreadsheet|export|report|tax|dashboard|desktop|web app)\b|xuất excel|báo cáo|máy tính|biểu đồ|导出|报表|电脑|网页", re.IGNORECASE),
    "web:multi_user_collab": re.compile(r"\b(?:shared|couple|family|team|partner|split)\b|gia đình|vợ chồng|nhóm|chia tiền|家庭|情侣|多人|共享", re.IGNORECASE),
}

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?\n。！？])\s+")


@dataclass
class PainSignal:
    item_id: str
    platform: str
    market: str
    lang: str
    kind: str
    parent_id: str | None
    url: str
    title: str
    excerpt: str
    full_text: str
    author_hash: str | None
    published_at: datetime | None
    rating: int | None
    likes: int
    severity: float
    wtp_signal: str  # explicit | implicit | none
    platform_hints: list[str] = field(default_factory=list)
    matched_lexicon: list[str] = field(default_factory=list)
    content_hash: str = ""
    problem_statement: str = ""
    job_to_be_done: str = ""
    workaround: str = ""
    frequency_signal: str = "unknown"
    embedding: list[float] | None = None


def _best_excerpt(title: str, text: str, max_chars: int = 320) -> str:
    combined = f"{title}. {text}".strip(". ").strip() if title and title not in text else text.strip()
    if len(combined) <= max_chars:
        return combined
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(combined) if len(s.strip()) >= 15]
    matching = [s for s in sentences if _PAIN_LEXICON.search(s)]
    if matching:
        chosen = " ".join(matching[:2])
        return chosen[:max_chars].rstrip() + ("…" if len(chosen) > max_chars else "")
    return combined[:max_chars].rstrip() + "…"


def detect_wtp(text: str) -> str:
    if _WTP_EXPLICIT.search(text):
        return "explicit"
    if _WTP_IMPLICIT.search(text):
        return "implicit"
    return "none"


def detect_platform_hints(text: str) -> list[str]:
    return [hint for hint, pat in _PLATFORM_HINT_PATTERNS.items() if pat.search(text)]


def extract_pain_signals(items: list[ItemDoc]) -> list[PainSignal]:
    """Deterministically filter raw corpus items into high-signal PainSignal records."""
    signals: list[PainSignal] = []
    seen_hashes: set[str] = set()

    for item in items:
        if item.kind == "app_listing":
            continue
        raw_text = (item.text or "").strip()
        title = (item.title or "").strip()
        combined = f"{title}\n{raw_text}".strip()
        if len(combined) < 20:
            continue

        # Cross-post dedup across URLs via URL-free content_hash
        if item.content_hash in seen_hashes:
            continue

        rating_val = item.engagement.get("rating")
        rating: int | None = int(rating_val) if isinstance(rating_val, (int, float)) else None
        # Skip positive 4-5 star store reviews so praise never pollutes pain clusters
        if item.kind == "review" and rating is not None and rating >= 4:
            continue
        is_low_star_review = item.kind == "review" and rating is not None and rating <= 3
        lex_matches = list(dict.fromkeys(m.group(0).lower() for m in _PAIN_LEXICON.finditer(combined)))

        # Keep 1-3 star reviews automatically, plus social/web items matching pain lexicon.
        if not is_low_star_review and not lex_matches:
            continue

        # Skip generic marketing blog pages that only mention "app" once without real pain density
        if item.kind == "page" and len(lex_matches) < 2:
            continue

        seen_hashes.add(item.content_hash)

        if rating == 1:
            severity = 5.0
        elif rating == 2:
            severity = 4.0
        elif rating == 3:
            severity = 3.0
        elif _HIGH_SEVERITY.search(combined):
            severity = 4.5
        elif len(lex_matches) >= 3:
            severity = 3.8
        else:
            severity = 3.0

        likes_raw = item.engagement.get("likes")
        likes = int(likes_raw) if isinstance(likes_raw, (int, float)) else 0

        signals.append(
            PainSignal(
                item_id=item.id or item.platform_item_id,
                platform=item.platform,
                market=item.market,
                lang=item.lang,
                kind=item.kind,
                parent_id=item.parent_id,
                url=item.url,
                title=title,
                excerpt=_best_excerpt(title, raw_text),
                full_text=combined[:2000],
                author_hash=item.author_hash,
                published_at=item.published_at,
                rating=rating,
                likes=likes,
                severity=severity,
                wtp_signal=detect_wtp(combined),
                platform_hints=detect_platform_hints(combined),
                matched_lexicon=lex_matches[:8],
                content_hash=item.content_hash,
            )
        )

    return signals
