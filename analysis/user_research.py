"""Domain-agnostic user research: explicit feature wishes, switching stories, and data-backed personas."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re
from typing import Sequence

from analysis.competitor_intel import CAPABILITIES
from persistence.models.corpus import ItemDoc

_WISH_PATTERNS = re.compile(
    r"("
    r"ước gì|giá như|mong app|mong nhà phát triển|mong ad|cần thêm|thêm tính năng|nên có|"
    r"sẽ tốt hơn nếu|góp ý|đề xuất|nhờ app|làm ơn thêm|tốt hơn nếu có|hy vọng app|có thể thêm|"
    r"\bplease add\b|\bwish (?:it|they|this app|there)\b|\bwould (?:love|be great|be nice)\b|"
    r"\bshould have\b|\bneed(?:s)? (?:a |to )?(?:feature|option|way|support)\b|\bi just want\b|"
    r"\bcan you add\b|\bfeature request\b|\bif only\b|\bmissing (?:a |the )?\w+\b|"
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
        slug="minimalist-daily-user",
        name="Người dùng hằng ngày cần tối giản, thao tác nhanh, sạch quảng cáo",
        jtbd="Khi tôi mở app mỗi ngày để giải quyết việc lõi, tôi muốn thao tác xong trong vài giây mà không bị popup quảng cáo, paywall dày đặc hay giao diện rườm rà cản trở.",
        pricing_preference="Ghét subscription đắt đỏ & quảng cáo che màn hình; ưa bản Free sạch hoặc mua đứt một lần giá hợp lý.",
        pattern=re.compile(
            r"nhằng nhằng|rườm rà|nhanh chóng|đơn giản|quảng cáo|khó dùng|rối mắt|"
            r"\btoo many taps\b|\blengthy\b|\bbloated\b|\bsimple\b|\bminimal\b|\bads?\b|\bquick\b|\bclunky\b|"
            r"极简|简洁|广告|繁琐|难用|花里胡哨",
            re.IGNORECASE,
        ),
    ),
    PersonaSpec(
        slug="automation-smart-seeker",
        name="Người bận rộn cần tự động hóa, nhận diện thông minh & nhắc nhở chuẩn",
        jtbd="Khi tôi lặp lại tác vụ thủ công mỗi ngày, tôi muốn app tự động nhận diện (scan/OCR/AI/đồng bộ) hoặc nhắc đúng lúc, để tiết kiệm thời gian và không bỏ sót.",
        pricing_preference="Sẵn sàng trả gói Pro vừa phải nếu tính năng tự động/nhận diện thực sự chính xác và tiết kiệm công sức.",
        pattern=re.compile(
            r"tự động|quét|chụp|nhận diện|nhắc nhở|thông báo|giọng nói|mã vạch|ngân hàng|widget|"
            r"\bauto[- ]?(?:import|track|sync|scan|detect)\w*\b|\bocr\b|\bscan\w*\b|\bbarcode\b|\breminder\w*\b|\bnotification\w*\b|\bwidget\b|\bhealthkit\b|\bapple health\b|"
            r"自动|扫描|识别|提醒|通知|拍照|语音|小组件",
            re.IGNORECASE,
        ),
    ),
    PersonaSpec(
        slug="paid-vip-betrayed",
        name="Người dùng đã trả phí (VIP/Pro) nhưng gặp lỗi sync, đổi máy hoặc cập nhật hỏng",
        jtbd="Khi tôi tin tưởng mua bản trả phí và gắn bó lâu dài, tôi muốn dữ liệu đồng bộ ổn định giữa các thiết bị (kể cả iOS ↔ Android) và không bị cập nhật phá vỡ luồng làm việc.",
        pricing_preference="Sẵn sàng trả tiền rõ ràng (đã có lịch sử mua Pro/Lifetime), nhưng mất niềm tin rất nhanh nếu trừ tiền oan hoặc mất dữ liệu.",
        pattern=re.compile(
            r"mua vip|mua premium|mua bản quyền|đã trả tiền|đổi máy|chuyển sang android|đồng bộ|icloud|server is busy|tự trừ tiền|"
            r"\blife ?time\b|\bpaid (?:for|version|account)\b|\bpremium\b|\bpro\b|\bcharged\b|\bcancel\b|\brestore\b|\bsync\b|"
            r"付费|买断|会员|换手机|迁移|扣费|续费|服务器",
            re.IGNORECASE,
        ),
    ),
    PersonaSpec(
        slug="privacy-local-power-user",
        name="Power user coi trọng Offline / Local-first, quyền riêng tư & xuất dữ liệu mở",
        jtbd="Khi tôi tích lũy dữ liệu cá nhân quan trọng, tôi muốn dùng được offline không ép tài khoản cloud độc quyền và xuất được file chuẩn (CSV/PDF/Excel/Markdown) bất cứ lúc nào.",
        pricing_preference="Rất chuộng mua đứt (one-time purchase), lưu local/BYO-cloud (Google Drive, iCloud, OneDrive) và không vendor lock-in.",
        pattern=re.compile(
            r"xuất|excel|csv|pdf|bảo mật|riêng tư|offline|ngoại tuyến|sao lưu|backup|"
            r"\bexport\b|\bcsv\b|\bexcel\b|\bpdf\b|\bmarkdown\b|\boffline\b|\blocal[- ]?first\b|\bprivacy\b|\bself[- ]?host\b|\bbackup\b|"
            r"本地|离线|导出|隐私|备份|自建|pdf|excel",
            re.IGNORECASE,
        ),
    ),
    PersonaSpec(
        slug="shared-localized-user",
        name="Người dùng bản địa hóa (Tiếng Việt/dữ liệu địa phương) & Chia sẻ gia đình/nhóm",
        jtbd="Khi tôi dùng app trong bối cảnh địa phương hoặc cùng gia đình/đồng đội, tôi muốn ngôn ngữ/dữ liệu bản địa đầy đủ và chia sẻ dễ dàng giữa nhiều thiết bị.",
        pricing_preference="Chấp nhận gói gia đình/nhóm hợp lý nếu hỗ trợ bản địa tốt hơn hẳn các app quốc tế.",
        pattern=re.compile(
            r"gia đình|vợ chồng|chia sẻ|nhóm|tiếng việt|việt nam|đa nền tảng|ipad|web|"
            r"\bshared?\b|\bfamily\b|\bcouple\b|\bgroup\b|\bteam\b|\bvietnamese\b|\blanguage\b|\bipad\b|\bdesktop\b|\bapple watch\b|"
            r"家庭|情侣|共享|多人|中文|汉化|网页版|桌面版",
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
        if it.kind == "page":
            continue
        blob = f"{it.title}\n{it.text}".strip()
        if len(blob) < 20:
            continue
        rating_raw = it.engagement.get("rating")
        rating = int(rating_raw) if isinstance(rating_raw, (int, float)) else None
        author_key = f"{it.platform}:{it.author_hash}" if it.author_hash else f"anon:{it.platform_item_id}"
        author_prefix = it.author_hash[:8] if it.author_hash else "anon"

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

    wishes_by_cap: list[tuple[str, str, int, list[UserWish]]] = []
    for key, group in wishes_grouped.items():
        label = cap_by_key[key].label if key in cap_by_key else "Yêu cầu tính năng cụ thể khác"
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
