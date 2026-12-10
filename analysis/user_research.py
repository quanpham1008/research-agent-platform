"""Deep user research: explicit feature wishes, switching/churn stories, and data-backed user personas."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re
from typing import Sequence

from analysis.competitor_intel import CAPABILITIES
from persistence.models.corpus import ItemDoc

_WISH_PATTERNS = re.compile(
    r"("
    # Vietnamese
    r"ước gì|giá như|mong app|mong nhà phát triển|mong ad|cần thêm|thêm tính năng|nên có|"
    r"sẽ tốt hơn nếu|góp ý|đề xuất|nhờ app|làm ơn thêm|tốt hơn nếu có|hy vọng app|có thể thêm|"
    # English
    r"\bplease add\b|\bwish (?:it|they|this app|there)\b|\bwould (?:love|be great|be nice)\b|"
    r"\bshould have\b|\bneed(?:s)? (?:a |to )?(?:feature|option|way|support)\b|\bi just want\b|"
    r"\bcan you add\b|\bfeature request\b|\bif only\b|\bmissing (?:a |the )?\w+\b|"
    # Chinese
    r"希望|能不能加|能否增加|如果能|最好支持|建议增加|求推荐|想要一个|有没有.*(?:支持|好用)|要是能"
    r")",
    re.IGNORECASE,
)

_SWITCH_PATTERNS = re.compile(
    r"("
    r"chuyển sang|chuyển từ|đã xóa|gỡ app|bỏ app|quay lại|dùng excel|tự tạo bảng|"
    r"\bswitch(?:ed|ing)? (?:from|to)\b|\bmoved (?:from|to)\b|\buninstall(?:ed|ing)?\b|"
    r"\bdeleted (?:the )?app\b|\bwent back to\b|\bspreadsheet\b|\bbuilt my own\b|\blooking for an? alternative\b|"
    r"迁移|卸载|换了|转到|放弃了|替代|自己写|自建"
    r")",
    re.IGNORECASE,
)

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?\n。！？])\s+")


@dataclass
class UserWish:
    capability_key: str
    capability_label: str
    platform: str
    market: str
    lang: str
    rating: int | None
    url: str
    author_prefix: str
    quote: str


@dataclass
class SwitchStory:
    platform: str
    market: str
    url: str
    rating: int | None
    author_prefix: str
    quote: str


@dataclass(frozen=True)
class PersonaSpec:
    slug: str
    name: str
    jtbd: str
    pricing_preference: str
    pattern: re.Pattern[str]


_PERSONA_SPECS: tuple[PersonaSpec, ...] = (
    PersonaSpec(
        slug="paid-vip-betrayed",
        name="Người dùng đã trả phí (VIP/Premium) nhưng gặp lỗi sync / chuyển máy",
        jtbd="Khi tôi đổi điện thoại (đặc biệt iOS ↔ Android) hoặc dùng 2 máy song song, tôi muốn toàn bộ dữ liệu nhiều năm được đồng bộ & khôi phục trọn vẹn, để không mất công ghi chép hàng năm trời.",
        pricing_preference="Sẵn sàng trả tiền rõ ràng (đã từng mua VIP/Premium), ưu tiên mua đứt (lifetime) hoặc gói Pro có cam kết backup bền vững.",
        pattern=re.compile(
            r"mua vip|mua premium|mua bản quyền|đã trả tiền|đổi máy|chuyển sang android|đồng bộ|icloud|server is busy|"
            r"\blife ?time paid\b|\bpaid (?:for|version|account)\b|\bpremium\b|\bswitch(?:ing)? phone\b|\bbackup\b|\brestore\b|"
            r"付费|买断|换手机|迁移|云服务|服务器挂",
            re.IGNORECASE,
        ),
    ),
    PersonaSpec(
        slug="minimalist-daily-tracker",
        name="Người ghi chi tiêu hằng ngày cần tối giản, nhập 3 giây, ghét quảng cáo",
        jtbd="Khi tôi vừa mua ly cà phê hay thanh toán ngoài đường, tôi muốn mở app ghi xong trong 3 giây mà không bị popup quảng cáo hay form rườm rà cản trở, để duy trì thói quen ghi chép đều đặn.",
        pricing_preference="Ghét subscription đắt đỏ & quảng cáo che màn hình; chấp nhận bản Free sạch hoặc trả một lần giá nhỏ để bỏ quảng cáo.",
        pattern=re.compile(
            r"nhằng nhằng|rườm rà|nhanh chóng|đơn giản|quảng cáo|lười nhập|quên ghi|"
            r"\btoo many taps\b|\blengthy\b|\bbloated\b|\bsimple\b|\bminimal\b|\bads?\b|\bquick\b|"
            r"极简|简洁|广告|繁琐|随手|补账|崩溃",
            re.IGNORECASE,
        ),
    ),
    PersonaSpec(
        slug="auto-bank-ocr-seeker",
        name="Người bận rộn muốn tự động hóa ghi chi tiêu (Bank / SMS / OCR hóa đơn)",
        jtbd="Khi tôi phát sinh nhiều giao dịch chuyển khoản/quét QR mỗi ngày, tôi muốn app tự đọc biến động số dư hoặc chụp hóa đơn để điền sẵn số tiền & danh mục, để không bỏ sót khoản chi nào.",
        pricing_preference="Sẵn sàng trả phí định kỳ vừa phải nếu tính năng tự động nhận diện/kết nối chạy chính xác và tiết kiệm thời gian thực sự.",
        pattern=re.compile(
            r"ngân hàng|tin nhắn|biến động số dư|tự động|quét hóa đơn|chụp hóa đơn|giọng nói|"
            r"\bbank\b|\bauto[- ]?import\b|\breceipt\b|\bocr\b|\bscan\b|\bplaid\b|\bapple pay\b|"
            r"自动记账|截图|悬浮球|银行|微信|支付宝|发票|语音",
            re.IGNORECASE,
        ),
    ),
    PersonaSpec(
        slug="privacy-local-owner",
        name="Người dùng coi trọng quyền riêng tư, Local-first & toàn quyền xuất Excel/CSV",
        jtbd="Khi tôi lưu toàn bộ lịch sử tài chính cá nhân, tôi muốn dữ liệu nằm trên máy/cloud cá nhân của tôi và xuất được ra CSV/Excel bất cứ lúc nào, để không bị phụ thuộc vào server của nhà phát triển.",
        pricing_preference="Rất chuộng mô hình mua đứt (one-time purchase) hoặc mã nguồn mở / BYO-cloud (Google Drive, OneDrive, SQLite).",
        pattern=re.compile(
            r"xuất excel|xuất file|csv|bảo mật|riêng tư|offline|ngoại tuyến|"
            r"\bexport\b|\bcsv\b|\bexcel\b|\bspreadsheet\b|\boffline\b|\blocal[- ]?first\b|\bprivacy\b|\bself[- ]?host\b|"
            r"本地|离线|纯本地|导出|隐私|SQLite|Dropbox|OneDrive|自建",
            re.IGNORECASE,
        ),
    ),
    PersonaSpec(
        slug="family-couple-traveler",
        name="Gia đình / Cặp đôi ghi sổ chung & Người dùng đa tiền tệ",
        jtbd="Khi vợ chồng hoặc nhóm bạn chi tiêu chung (hoặc đi du lịch/làm việc nước ngoài), tôi muốn dùng chung một sổ minh bạch thấy được ảnh hóa đơn mà không trộn lẫn ví cá nhân, để đỡ mất công đối soát cuối tháng.",
        pricing_preference="Sẵn sàng chia nhau gói Pro gia đình nếu đồng bộ tức thời và không bị lẫn dữ liệu giữa các ví.",
        pattern=re.compile(
            r"gia đình|vợ chồng|chia tiền|nhóm|đa tiền tệ|ngoại tệ|tỷ giá|"
            r"\bshared?\b|\bfamily\b|\bcouple\b|\bgroup\b|\bsplit\b|\bmulti[- ]?currenc\w*\b|\bother country\b|"
            r"家庭|情侣|共享|多人|多币种|汇率|AA",
            re.IGNORECASE,
        ),
    ),
)


@dataclass
class UserPersonaReport:
    slug: str
    name: str
    unique_authors: int
    mention_count: int
    markets: list[str]
    platforms: list[str]
    jtbd: str
    pricing_preference: str
    top_wishes: list[str] = field(default_factory=list)
    sample_quotes: list[UserWish] = field(default_factory=list)


@dataclass
class UserResearchSummary:
    wishes_by_capability: list[tuple[str, str, int, list[UserWish]]]
    switch_stories: list[SwitchStory]
    personas: list[UserPersonaReport]
    total_wishes_found: int
    total_switch_stories: int


def _extract_matching_sentence(title: str, text: str, pat: re.Pattern[str], max_len: int = 240) -> str:
    combined = f"{title}. {text}".strip(". ").strip() if title and title not in text else text.strip()
    flat_all = " ".join(combined.replace("\r", " ").replace("\n", " ").split())
    if len(flat_all) <= max_len:
        return flat_all
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(combined) if len(s.strip()) >= 12]
    hits = [s for s in sentences if pat.search(s)]
    if hits:
        chosen = " ".join(" ".join(hits[:2]).replace("\r", " ").replace("\n", " ").split())
        return chosen[:max_len].rstrip() + ("…" if len(chosen) > max_len else "")
    return flat_all[:max_len].rstrip() + "…"


def analyze_user_research(items: Sequence[ItemDoc]) -> UserResearchSummary:
    """Mine explicit feature wishes, switching triggers, and data-backed personas from corpus items."""
    non_listings = [it for it in items if it.kind != "app_listing"]
    cap_by_key = {c.key: c for c in CAPABILITIES}

    wishes_grouped: dict[str, list[UserWish]] = defaultdict(list)
    seen_wish_hashes: set[str] = set()
    switch_stories: list[SwitchStory] = []
    seen_switch_hashes: set[str] = set()

    persona_authors: dict[str, set[str]] = defaultdict(set)
    persona_counts: Counter[str] = Counter()
    persona_markets: dict[str, set[str]] = defaultdict(set)
    persona_platforms: dict[str, set[str]] = defaultdict(set)
    persona_quotes: dict[str, list[UserWish]] = defaultdict(list)

    for it in non_listings:
        # Exclude marketing blog pages from direct user voice quotes
        if it.kind == "page":
            continue
        blob = f"{it.title}\n{it.text}".strip()
        if len(blob) < 20:
            continue
        rating_raw = it.engagement.get("rating")
        rating = int(rating_raw) if isinstance(rating_raw, (int, float)) else None
        author_key = f"{it.platform}:{it.author_hash}" if it.author_hash else f"anon:{it.platform_item_id}"
        author_prefix = it.author_hash[:8] if it.author_hash else "anon"

        # 1. Explicit Feature Wishes (include 1-4★ reviews & social comments — 3-4★ reviews have rich feature wishes!)
        if it.content_hash not in seen_wish_hashes and _WISH_PATTERNS.search(blob):
            seen_wish_hashes.add(it.content_hash)
            matched_caps = [
                c.key
                for c in CAPABILITIES
                if c.complaint_pattern.search(blob) or c.listing_pattern.search(blob)
            ]
            target_key = matched_caps[0] if matched_caps else "other_feature"
            target_label = (
                cap_by_key[target_key].label
                if target_key in cap_by_key
                else "Yêu cầu tính năng cụ thể khác"
            )
            wishes_grouped[target_key].append(
                UserWish(
                    capability_key=target_key,
                    capability_label=target_label,
                    platform=it.platform,
                    market=it.market,
                    lang=it.lang,
                    rating=rating,
                    url=it.url,
                    author_prefix=author_prefix,
                    quote=_extract_matching_sentence(it.title, it.text, _WISH_PATTERNS),
                )
            )

        # 2. Switching / Churn / Workaround stories
        if it.content_hash not in seen_switch_hashes and _SWITCH_PATTERNS.search(blob):
            seen_switch_hashes.add(it.content_hash)
            switch_stories.append(
                SwitchStory(
                    platform=it.platform,
                    market=it.market,
                    url=it.url,
                    rating=rating,
                    author_prefix=author_prefix,
                    quote=_extract_matching_sentence(it.title, it.text, _SWITCH_PATTERNS),
                )
            )

        # 3. Persona attribution (skip 5★ praise-only reviews so personas reflect real needs/frictions)
        if it.kind == "review" and rating is not None and rating >= 5:
            continue
        for pspec in _PERSONA_SPECS:
            if pspec.pattern.search(blob):
                persona_authors[pspec.slug].add(author_key)
                persona_counts[pspec.slug] += 1
                persona_markets[pspec.slug].add(it.market)
                persona_platforms[pspec.slug].add(it.platform)
                if len(persona_quotes[pspec.slug]) < 12:
                    persona_quotes[pspec.slug].append(
                        UserWish(
                            capability_key=pspec.slug,
                            capability_label=pspec.name,
                            platform=it.platform,
                            market=it.market,
                            lang=it.lang,
                            rating=rating,
                            url=it.url,
                            author_prefix=author_prefix,
                            quote=_extract_matching_sentence(it.title, it.text, pspec.pattern),
                        )
                    )

    # Sort wish groups by volume
    wishes_by_cap: list[tuple[str, str, int, list[UserWish]]] = []
    for key, group in wishes_grouped.items():
        label = cap_by_key[key].label if key in cap_by_key else "Yêu cầu tính năng cụ thể khác"
        # Prefer diverse platforms/markets and concise clear quotes
        ranked = sorted(
            group,
            key=lambda w: (
                w.rating is not None and w.rating <= 3,
                1 if 35 <= len(w.quote) <= 220 else 0,
                w.market == "vn",
            ),
            reverse=True,
        )
        wishes_by_cap.append((key, label, len(group), ranked[:5]))
    wishes_by_cap.sort(key=lambda x: x[2], reverse=True)

    # Prioritize switching stories with clear explanation & store/forum diversity
    switch_stories.sort(
        key=lambda s: (
            s.rating is not None and s.rating <= 3,
            1 if 50 <= len(s.quote) <= 240 else 0,
        ),
        reverse=True,
    )

    personas: list[UserPersonaReport] = []
    for pspec in _PERSONA_SPECS:
        if not persona_authors[pspec.slug]:
            continue
        # Pick up to 3 diverse quotes (different platforms/markets if available)
        chosen: list[UserWish] = []
        used_pm: set[tuple[str, str]] = set()
        candidates = sorted(
            persona_quotes[pspec.slug],
            key=lambda q: (q.rating is not None and q.rating <= 2, len(q.quote)),
            reverse=True,
        )
        for q in candidates:
            if len(chosen) >= 3:
                break
            pm = (q.platform, q.market)
            if pm in used_pm and len(candidates) > 3:
                continue
            used_pm.add(pm)
            chosen.append(q)

        # Link top wishes relevant to this persona
        top_wishes_text = [
            w.quote
            for w in (
                wishes_grouped.get("cross_sync", [])
                if pspec.slug == "paid-vip-betrayed"
                else wishes_grouped.get("quick_entry", [])
                if pspec.slug == "minimalist-daily-tracker"
                else wishes_grouped.get("auto_import", [])
                if pspec.slug == "auto-bank-ocr-seeker"
                else wishes_grouped.get("export_import", []) + wishes_grouped.get("offline_backup", [])
                if pspec.slug == "privacy-local-owner"
                else wishes_grouped.get("shared_multi", [])
            )[:2]
        ]

        personas.append(
            UserPersonaReport(
                slug=pspec.slug,
                name=pspec.name,
                unique_authors=len(persona_authors[pspec.slug]),
                mention_count=persona_counts[pspec.slug],
                markets=sorted(persona_markets[pspec.slug]),
                platforms=sorted(persona_platforms[pspec.slug]),
                jtbd=pspec.jtbd,
                pricing_preference=pspec.pricing_preference,
                top_wishes=top_wishes_text,
                sample_quotes=chosen,
            )
        )

    personas.sort(key=lambda p: p.unique_authors, reverse=True)

    return UserResearchSummary(
        wishes_by_capability=wishes_by_cap,
        switch_stories=switch_stories[:8],
        personas=personas,
        total_wishes_found=sum(x[2] for x in wishes_by_cap),
        total_switch_stories=len(switch_stories),
    )
