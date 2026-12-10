"""Deep competitor feature matrix, per-app teardown (praise vs complaints), and competitive gap analysis."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re
from typing import Sequence

from persistence.models.corpus import ItemDoc


@dataclass(frozen=True)
class CapabilitySpec:
    key: str
    label: str
    short_label: str
    listing_pattern: re.Pattern[str]
    complaint_pattern: re.Pattern[str]
    praise_pattern: re.Pattern[str]
    wedge_angle: str


CAPABILITIES: tuple[CapabilitySpec, ...] = (
    CapabilitySpec(
        key="quick_entry",
        label="Nhập nhanh & giao diện tối giản",
        short_label="Nhập nhanh / UX",
        listing_pattern=re.compile(
            r"đơn giản|nhanh chóng|dễ dùng|trực quan|\bsimple\b|\bfast\b|\beasy\b|\bclean\b|\bintuitive\b|简洁|极简|快速|一键",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"rườm rà|nhằng nhằng|phức tạp|khó dùng|rối mắt|nhiều bước|chậm|lag|treo|văng|"
            r"\bcomplicated\b|\bclunky\b|\bbloated\b|\bconfusing\b|\btoo many taps\b|\blengthy\b|\bslow\b|\blag\w*\b|\bcrash\w*\b|"
            r"繁琐|复杂|难用|太乱|卡顿|闪退|崩溃",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"dễ dùng|đơn giản|tiện lợi|gọn|mượt|nhanh|dễ thương|đẹp|"
            r"\bsimple\b|\beasy to use\b|\bclean\b|\bfast\b|\bsmooth\b|\bgreat ui\b|\blove\b|"
            r"简洁|好用|方便|流畅|干净",
            re.IGNORECASE,
        ),
        wedge_angle="Ghi 1 giao dịch ≤ 3 giây (1 chạm mở bàn phím số + danh mục gợi ý thông minh), không nhồi nhét tab vay vốn/xã hội.",
    ),
    CapabilitySpec(
        key="auto_import",
        label="Tự động nhập (Ngân hàng / SMS / Apple Pay / OCR hóa đơn)",
        short_label="Tự động / OCR",
        listing_pattern=re.compile(
            r"ngân hàng|tự động|quét hóa đơn|chụp hóa đơn|\bbank\b|\bauto[- ]?sync\b|\breceipt\b|\bocr\b|\bscan\b|自动记账|银行|发票|识别|扫描",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"không kết nối|ngân hàng|tin nhắn|nhập tay|thủ công|không đọc được|quét lỗi|nhận diện sai|"
            r"\bbank\b|\bplaid\b|\bdisconnect\w*\b|\bmanual\b|\breceipt\b|\bocr\b|\bscan\b|\badd more banks\b|"
            r"自动记账|银行|微信|支付宝|手动|识别不了|不准确",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"tự động|quét hóa đơn|liên kết ngân hàng|\bauto\b|\breceipt\b|\bbank sync\b|自动记账|识别准",
            re.IGNORECASE,
        ),
        wedge_angle="Tự động ghi qua chụp hóa đơn AI/OCR hoặc shortcut thông báo biến động số dư (không đòi mật khẩu ngân hàng).",
    ),
    CapabilitySpec(
        key="cross_sync",
        label="Đồng bộ đa thiết bị & chuyển đổi iOS ↔ Android",
        short_label="Sync đa thiết bị",
        listing_pattern=re.compile(
            r"đồng bộ|đa thiết bị|icloud|google drive|\bsync\b|\bcloud\b|\bmulti[- ]?device\b|同步|多设备|云同步",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"không đồng bộ|đồng bộ|đổi thiết bị|đổi máy|chuyển sang android|chuyển dữ liệu|server is busy|mất dữ liệu|mất hết|"
            r"\bsync\b|\blost (?:all |my )?data\b|\bdata loss\b|\bswitch(?:ing)? phone\b|\bandroid\b|\bios\b|\btransfer\b|"
            r"同步|换手机|跨平台|服务器挂|数据丢失|丢失",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"đồng bộ tốt|đồng bộ nhanh|\bsyncs? well\b|\bseamless sync\b|同步快|多端同步",
            re.IGNORECASE,
        ),
        wedge_angle="Đồng bộ hai chiều iOS ↔ Android ổn định + công cụ di chuyển dữ liệu 1 chạm không lệ thuộc độc quyền iCloud.",
    ),
    CapabilitySpec(
        key="offline_backup",
        label="Offline / Local-first & Sao lưu chủ động (BYO Cloud)",
        short_label="Offline / Backup",
        listing_pattern=re.compile(
            r"sao lưu|backup|ngoại tuyến|offline|bảo mật|riêng tư|\bbackup\b|\boffline\b|\bprivacy\b|\bsecurity\b|备份|离线|本地|隐私",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"sao lưu|backup|mất dữ liệu|mất hết|server is busy|ngoại tuyến|offline|không có mạng|bắt đăng nhập|"
            r"\bbackup\b|\bauto[- ]?backup\b|\boffline\b|\blost data\b|\bprivacy\b|\baccount required\b|"
            r"备份|离线|本地|纯本地|云服务|隐私|跑路",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"offline|không cần mạng|sao lưu|\boffline\b|\bbackup\b|\bprivate\b|本地|离线|安全",
            re.IGNORECASE,
        ),
        wedge_angle="Kiến trúc Local-first (SQLite trên máy chạy 100% offline) + auto-backup thẳng vào Google Drive/OneDrive/iCloud của chính người dùng.",
    ),
    CapabilitySpec(
        key="export_import",
        label="Xuất / Nhập dữ liệu chuẩn (CSV / Excel Export & Restore)",
        short_label="Xuất CSV/Excel",
        listing_pattern=re.compile(
            r"xuất|excel|csv|pdf|\bexport\b|\bcsv\b|\bexcel\b|\bpdf\b|导出|excel|csv",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"xuất|export|restore|nhập file|excel|csv|không mở được file|lỗi font|"
            r"\bexport\b|\bimport\b|\bcsv\b|\bexcel\b|\brestore\b|\bspreadsheet\b|"
            r"导出|导入|恢复|excel|csv",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"xuất excel|xuất file|\bexport\b|\bcsv\b|\bexcel\b|导出方便",
            re.IGNORECASE,
        ),
        wedge_angle="Xuất/nhập CSV/Excel chuẩn UTF-8 miễn phí (kèm restore trọn vẹn không mất danh mục/đính kèm) để người dùng không bị khóa chặt (no vendor lock-in).",
    ),
    CapabilitySpec(
        key="budget_report",
        label="Ngân sách, danh mục linh hoạt & báo cáo trực quan",
        short_label="Ngân sách / Báo cáo",
        listing_pattern=re.compile(
            r"ngân sách|báo cáo|biểu đồ|thống kê|danh mục|\bbudget\b|\breport\b|\bchart\b|\banalytics\b|\bcategor\w*\b|预算|报表|图表|统计|分类",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"biểu đồ|báo cáo|thống kê|danh mục|phân loại|ngân sách|hạn mức|số dư sai|loạn|tính sai|"
            r"\bchart\b|\breport\b|\bcategor\w*\b|\bbudget\b|\bbalance\b|\bwrong total\b|\bdisappear\w*\b|"
            r"报表|图表|分类|预算|统计|余额错",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"biểu đồ đẹp|rõ ràng|trực quan|kiểm soát chi tiêu|\bcharts?\b|\breports?\b|\bbudget\w*\b|图表清晰|统计好用",
            re.IGNORECASE,
        ),
        wedge_angle="Báo cáo dòng tiền ròng rõ ràng, hỗ trợ danh mục con không giới hạn, kỳ lương tùy chỉnh (không ép ngày 1 dương lịch) và cảnh báo vượt ngân sách.",
    ),
    CapabilitySpec(
        key="shared_multi",
        label="Chi tiêu chung (gia đình/cặp đôi) & đa tiền tệ",
        short_label="Chung / Đa tiền tệ",
        listing_pattern=re.compile(
            r"gia đình|nhóm|đa tiền tệ|ngoại tệ|nhiều ví|\bshared?\b|\bfamily\b|\bcouple\b|\bmulti[- ]?currenc\w*\b|\bcurrenc\w*\b|家庭|多人|共享|多币种|汇率",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"gia đình|vợ chồng|chia tiền|nhóm|đa tiền tệ|tỷ giá|ngoại tệ|"
            r"\bshared?\b|\bgroup\b|\bfamily\b|\bcouple\b|\bcurrenc\w*\b|\bexchange rate\b|\bother country\b|"
            r"家庭|情侣|共享|多人|多币种|汇率",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"nhiều ví|đa tiền tệ|chia sẻ|\bmulti[- ]?currency\b|\bshared\b|多币种|共享账本",
            re.IGNORECASE,
        ),
        wedge_angle="Sổ chung gia đình/cặp đôi phân quyền rõ ràng (xem được hóa đơn đính kèm của nhau, không trộn lẫn số dư ví cá nhân) + đa tiền tệ tự động tỷ giá.",
    ),
    CapabilitySpec(
        key="fair_pricing",
        label="Giá minh bạch / Không quảng cáo khó chịu / Có gói mua đứt",
        short_label="Giá / Quảng cáo",
        listing_pattern=re.compile(
            r"miễn phí|không quảng cáo|\bfree\b|\bno ads\b|\blifetime\b|免费|无广告|买断",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"quảng cáo|thu phí|bắt trả phí|hút máu|đắt quá|quá đắt|lừa đảo|mua vip|mua bản quyền|gói pro|"
            r"\bads?\b|\bpaywall\b|\bsubscription\b|\bexpensive\b|\boverpriced\b|\bcharged\b|\bpremium\b|\bmonthly\b|"
            r"广告|收费|太贵|会员|订阅|扣费|骗",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"miễn phí|ít quảng cáo|không quảng cáo|giá hợp lý|\bno ads\b|\bminimal ads\b|\bworth (?:it|paying)\b|\bone[- ]time\b|无广告|免费|买断",
            re.IGNORECASE,
        ),
        wedge_angle="Bản Free không quảng cáo popup che màn hình + gói Pro **mua đứt (lifetime)** hoặc subscription siêu nhẹ rõ ràng thay vì khóa tính năng cơ bản sau paywall đắt đỏ.",
    ),
)


@dataclass
class CapabilityCell:
    status: str  # "good" | "broken" | "missing"
    listed: bool
    complaint_count: int
    praise_count: int


@dataclass
class CompetitorTeardown:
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
    total_reviews: int
    low_star_reviews: int
    high_star_reviews: int
    capabilities: dict[str, CapabilityCell] = field(default_factory=dict)
    top_praises: list[str] = field(default_factory=list)
    top_complaints: list[str] = field(default_factory=list)
    exploitable_weaknesses: list[str] = field(default_factory=list)
    social_mentions: int = 0


@dataclass
class CapabilityGapRow:
    key: str
    label: str
    short_label: str
    apps_offering: int
    apps_broken: int
    total_complaints: int
    total_praises: int
    classification: str  # "BROKEN_PROMISE" | "WHITE_SPACE" | "TABLE_STAKES"
    wedge_angle: str


@dataclass
class CompetitiveLandscape:
    teardowns: list[CompetitorTeardown]
    gap_rows: list[CapabilityGapRow]
    social_mentioned_competitors: list[tuple[str, int]]


_KNOWN_SOCIAL_COMPETITORS: dict[str, re.Pattern[str]] = {
    "Money Lover": re.compile(r"\bmoney\s*lover\b", re.IGNORECASE),
    "MISA Sổ Thu Chi": re.compile(r"\bmisa\b|sổ thu chi misa", re.IGNORECASE),
    "Money Note": re.compile(r"\bmoney\s*note\b", re.IGNORECASE),
    "Money Manager (Realbyte)": re.compile(r"\bmoney\s*manager\b", re.IGNORECASE),
    "Spendee": re.compile(r"\bspendee\b", re.IGNORECASE),
    "Wallet (BudgetBakers)": re.compile(r"\bbudgetbakers\b|\bwallet by budgetbakers\b", re.IGNORECASE),
    "YNAB": re.compile(r"\bynab\b", re.IGNORECASE),
    "Monarch Money": re.compile(r"\bmonarch\b", re.IGNORECASE),
    "Actual Budget": re.compile(r"\bactual\s*budget\b", re.IGNORECASE),
    "Bluecoins": re.compile(r"\bbluecoins\b", re.IGNORECASE),
    "钱迹 (Qianji)": re.compile(r"钱迹", re.IGNORECASE),
    "一木记账 (Yimu)": re.compile(r"一木记账", re.IGNORECASE),
    "随手记 (Suishouji)": re.compile(r"随手记", re.IGNORECASE),
    "Beancount / Firefly III": re.compile(r"\bbeancount\b|\bfirefly\s*iii\b", re.IGNORECASE),
}


def _clean_quote(text: str, max_len: int = 190) -> str:
    flat = " ".join((text or "").replace("\r", " ").replace("\n", " ").split())
    return flat[:max_len].rstrip() + ("…" if len(flat) > max_len else "")


def analyze_competitors(items: Sequence[ItemDoc]) -> CompetitiveLandscape:
    """Build per-competitor teardowns, capability matrix, and competitive gap map."""
    listings = [it for it in items if it.kind == "app_listing"]
    reviews_by_app: dict[tuple[str, str], list[ItemDoc]] = defaultdict(list)
    non_listings = [it for it in items if it.kind != "app_listing"]

    for it in items:
        if it.kind == "review" and it.parent_id:
            reviews_by_app[(it.platform, it.parent_id)].append(it)

    # Count competitor mentions across social discussions (HN, V2EX, Web, YouTube)
    social_mentions: Counter[str] = Counter()
    for it in non_listings:
        if it.kind == "review":
            continue
        blob = f"{it.title} {it.text}"
        for cname, pat in _KNOWN_SOCIAL_COMPETITORS.items():
            if pat.search(blob):
                social_mentions[cname] += 1

    teardowns: list[CompetitorTeardown] = []
    seen_apps: set[tuple[str, str]] = set()

    for app in listings:
        key = (app.platform, app.platform_item_id)
        if key in seen_apps:
            continue
        seen_apps.add(key)

        app_revs = reviews_by_app.get(key, [])
        low_revs = [
            r
            for r in app_revs
            if isinstance(r.engagement.get("rating"), (int, float))
            and r.engagement["rating"] <= 3
        ]
        high_revs = [
            r
            for r in app_revs
            if isinstance(r.engagement.get("rating"), (int, float))
            and r.engagement["rating"] >= 4
        ]

        desc_blob = f"{app.title}\n{app.text}"
        cap_cells: dict[str, CapabilityCell] = {}
        weaknesses: list[str] = []

        for cap in CAPABILITIES:
            listed = bool(cap.listing_pattern.search(desc_blob))
            c_cnt = sum(
                1 for r in low_revs if cap.complaint_pattern.search(f"{r.title} {r.text}")
            )
            p_cnt = sum(
                1 for r in high_revs if cap.praise_pattern.search(f"{r.title} {r.text}")
            )
            if c_cnt >= 2 or (c_cnt >= 1 and len(low_revs) <= 5):
                status = "broken"
                weaknesses.append(f"{cap.short_label} ({c_cnt} review 1–3★)")
            elif listed or p_cnt >= 1:
                status = "good"
            else:
                status = "missing"
            cap_cells[cap.key] = CapabilityCell(
                status=status,
                listed=listed,
                complaint_count=c_cnt,
                praise_count=p_cnt,
            )

        top_praises = [
            _clean_quote(f"{r.title}. {r.text}" if r.title and r.title not in r.text else r.text)
            for r in sorted(high_revs, key=lambda x: len(x.text or ""), reverse=True)[:3]
            if len((r.text or "").strip()) >= 20
        ]
        top_complaints = [
            _clean_quote(
                f"[⭐{int(r.engagement.get('rating', 1))}] "
                + (f"{r.title}: {r.text}" if r.title and r.title not in r.text else r.text)
            )
            for r in sorted(
                low_revs,
                key=lambda x: (
                    -(x.engagement.get("rating") or 3),
                    len(x.text or ""),
                ),
                reverse=True,
            )[:4]
            if len((r.text or "").strip()) >= 15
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
            price = "Free (IAP)"
        else:
            price = f"{price_val} {currency}".strip()

        teardowns.append(
            CompetitorTeardown(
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
                total_reviews=len(app_revs),
                low_star_reviews=len(low_revs),
                high_star_reviews=len(high_revs),
                capabilities=cap_cells,
                top_praises=top_praises,
                top_complaints=top_complaints,
                exploitable_weaknesses=weaknesses[:4],
            )
        )

    teardowns.sort(
        key=lambda t: (t.low_star_reviews, t.total_reviews, t.rating_count), reverse=True
    )

    # Aggregate capability gap map across all teardowns + social complaints
    gap_rows: list[CapabilityGapRow] = []
    for cap in CAPABILITIES:
        apps_offering = sum(
            1 for td in teardowns if td.capabilities[cap.key].listed
        )
        apps_broken = sum(
            1 for td in teardowns if td.capabilities[cap.key].status == "broken"
        )
        store_complaints = sum(
            td.capabilities[cap.key].complaint_count for td in teardowns
        )
        social_complaints = sum(
            1
            for it in non_listings
            if it.kind != "review"
            and cap.complaint_pattern.search(f"{it.title} {it.text}")
        )
        total_complaints = store_complaints + social_complaints
        total_praises = sum(
            td.capabilities[cap.key].praise_count for td in teardowns
        )

        if apps_broken >= 3 or (apps_offering >= 4 and total_complaints >= 25):
            classification = "BROKEN_PROMISE"
        elif apps_offering <= max(2, len(teardowns) // 3) and total_complaints >= 10:
            classification = "WHITE_SPACE"
        else:
            classification = "TABLE_STAKES"

        gap_rows.append(
            CapabilityGapRow(
                key=cap.key,
                label=cap.label,
                short_label=cap.short_label,
                apps_offering=apps_offering,
                apps_broken=apps_broken,
                total_complaints=total_complaints,
                total_praises=total_praises,
                classification=classification,
                wedge_angle=cap.wedge_angle,
            )
        )

    gap_rows.sort(
        key=lambda g: (
            g.classification == "BROKEN_PROMISE",
            g.classification == "WHITE_SPACE",
            g.total_complaints,
        ),
        reverse=True,
    )

    return CompetitiveLandscape(
        teardowns=teardowns,
        gap_rows=gap_rows,
        social_mentioned_competitors=social_mentions.most_common(12),
    )
