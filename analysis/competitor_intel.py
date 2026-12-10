"""Domain-agnostic competitor feature matrix, per-app teardown (praise vs complaints), and competitive gap analysis."""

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
        label="Thao tác nhanh, widget & giao diện tối giản",
        short_label="UX / Nhanh",
        listing_pattern=re.compile(
            r"đơn giản|nhanh chóng|dễ dùng|trực quan|widget|\bsimple\b|\bfast\b|\beasy\b|\bclean\b|\bintuitive\b|\bwidget\b|简洁|极简|快速|一键|小组件",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"rườm rà|nhằng nhằng|phức tạp|khó dùng|rối mắt|nhiều bước|chậm|lag|treo|văng|"
            r"\bcomplicated\b|\bclunky\b|\bbloated\b|\bconfusing\b|\btoo many taps\b|\blengthy\b|\bslow\b|\blag\w*\b|\bcrash\w*\b|"
            r"繁琐|复杂|难用|太乱|卡顿|闪退|崩溃",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"dễ dùng|đơn giản|tiện lợi|gọn|mượt|nhanh|đẹp|"
            r"\bsimple\b|\beasy to use\b|\bclean\b|\bfast\b|\bsmooth\b|\bgreat ui\b|\blove\b|"
            r"简洁|好用|方便|流畅|干净",
            re.IGNORECASE,
        ),
        wedge_angle="Tối giản luồng lõi (thao tác xong ≤ 3 giây + widget màn hình chính), cắt bỏ tính năng râu ria làm chậm app.",
    ),
    CapabilitySpec(
        key="auto_import",
        label="Tự động hóa, nhận diện thông minh & nhắc nhở (Scan / OCR / AI / Reminder)",
        short_label="Tự động / Smart",
        listing_pattern=re.compile(
            r"tự động|quét|chụp|nhận diện|nhắc nhở|thông minh|ai|ngân hàng|mã vạch|"
            r"\bauto\b|\bscan\w*\b|\bocr\b|\bbarcode\b|\breminder\w*\b|\bsmart\b|\bai\b|\bbank\b|\bhealthkit\b|\bapple health\b|"
            r"自动|扫描|识别|提醒|智能|拍照|语音",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"không kết nối|nhập tay|thủ công|không đọc được|quét lỗi|nhận diện sai|không nhắc|không báo|thiếu dữ liệu|"
            r"\bmanual\b|\bscan\w*\b|\bocr\b|\bbarcode\b|\breminder\w*\b|\bnotification\w*\b|\bnot accurate\b|\bbank\b|\bdisconnect\w*\b|"
            r"自动|手动|识别不了|不准确|不提醒|扫描|银行",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"tự động|quét nhanh|chính xác|nhắc nhở tốt|\bauto\b|\baccurate\b|\bscan\b|\breminder\b|自动|识别准|提醒好用",
            re.IGNORECASE,
        ),
        wedge_angle="Tự động hóa bước nhập liệu tốn công nhất (chụp/scan/share nhanh, nhắc nhở đúng ngữ cảnh, dữ liệu bản địa chính xác).",
    ),
    CapabilitySpec(
        key="cross_sync",
        label="Đồng bộ đa thiết bị & chuyển đổi iOS ↔ Android / Web",
        short_label="Sync đa thiết bị",
        listing_pattern=re.compile(
            r"đồng bộ|đa thiết bị|icloud|google drive|web|\bsync\b|\bcloud\b|\bmulti[- ]?device\b|\bcross[- ]?platform\b|同步|多设备|云同步|跨平台",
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
        wedge_angle="Đồng bộ hai chiều iOS ↔ Android ổn định và khôi phục 1 chạm khi đổi máy, không khóa chặt vào 1 hệ sinh thái.",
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
            r"\bbackup\b|\bauto[- ]?backup\b|\boffline\b|\blost data\b|\bprivacy\b|\baccount required\b|\bsign[- ]?in\b|"
            r"备份|离线|本地|纯本地|云服务|隐私|跑路|强制登录",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"offline|không cần mạng|sao lưu|\boffline\b|\bbackup\b|\bprivate\b|本地|离线|安全",
            re.IGNORECASE,
        ),
        wedge_angle="Kiến trúc Local-first (dùng 100% offline không bắt buộc tài khoản) + auto-backup thẳng vào Google Drive/iCloud của chính người dùng.",
    ),
    CapabilitySpec(
        key="export_import",
        label="Xuất / Nhập dữ liệu mở (CSV / PDF / Excel / Markdown)",
        short_label="Xuất dữ liệu",
        listing_pattern=re.compile(
            r"xuất|excel|csv|pdf|markdown|\bexport\b|\bcsv\b|\bexcel\b|\bpdf\b|\bmarkdown\b|导出|excel|csv|pdf",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"xuất|export|restore|nhập file|excel|csv|pdf|không mở được file|lỗi font|watermark|"
            r"\bexport\b|\bimport\b|\bcsv\b|\bexcel\b|\bpdf\b|\brestore\b|\bwatermark\b|"
            r"导出|导入|恢复|水印|excel|csv|pdf",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"xuất file|xuất pdf|xuất excel|\bexport\b|\bpdf\b|\bcsv\b|导出方便",
            re.IGNORECASE,
        ),
        wedge_angle="Cho phép xuất/nhập dữ liệu chuẩn (CSV/PDF/JSON sạch, không đóng watermark khó chịu) để người dùng yên tâm không bị khóa chặt.",
    ),
    CapabilitySpec(
        key="budget_report",
        label="Thống kê, báo cáo tiến độ & tùy biến linh hoạt",
        short_label="Thống kê / Tùy biến",
        listing_pattern=re.compile(
            r"báo cáo|biểu đồ|thống kê|danh mục|tùy chỉnh|mục tiêu|ngân sách|lịch sử|"
            r"\bchart\b|\breport\b|\banalytics\b|\bstat(?:s|istics)?\b|\bcustomiz\w*\b|\bgoal\w*\b|\bbudget\b|\bstreak\b|"
            r"报表|图表|统计|分类|自定义|目标|打卡|趋势",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"biểu đồ|báo cáo|thống kê|danh mục|phân loại|tùy chỉnh|tính sai|loạn|thiếu thống kê|"
            r"\bchart\b|\breport\b|\bcategor\w*\b|\bstat(?:s|istics)?\b|\bcustomiz\w*\b|\bwrong\b|\bdisappear\w*\b|\bbudget\b|"
            r"报表|图表|分类|统计|自定义|不准|消失",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"biểu đồ đẹp|rõ ràng|trực quan|thống kê hay|\bcharts?\b|\breports?\b|\bstats?\b|\bvisual\b|图表清晰|统计好用",
            re.IGNORECASE,
        ),
        wedge_angle="Thống kê tiến độ trực quan theo tuần/tháng/năm + tùy biến danh mục, chu kỳ và mục tiêu cá nhân không rập khuôn.",
    ),
    CapabilitySpec(
        key="shared_multi",
        label="Chia sẻ nhóm/gia đình & Bản địa hóa (Tiếng Việt / Dữ liệu địa phương)",
        short_label="Chia sẻ / Bản địa",
        listing_pattern=re.compile(
            r"gia đình|nhóm|chia sẻ|tiếng việt|đa ngôn ngữ|cộng đồng|\bshared?\b|\bfamily\b|\bgroup\b|\bteam\b|\blanguage\b|\bmulti[- ]?currenc\w*\b|家庭|多人|共享|社区|多语言",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"gia đình|vợ chồng|chia sẻ|nhóm|không có tiếng việt|dịch tệ|thiếu món việt|thiếu ngân hàng việt|"
            r"\bshared?\b|\bgroup\b|\bfamily\b|\blanguage\b|\btranslation\b|\blocal\b|\bcountry\b|"
            r"家庭|共享|多人|中文|汉化|本地化",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"chia sẻ|tiếng việt|hỗ trợ tốt|\bshared\b|\bfamily\b|\blocal\b|共享|中文",
            re.IGNORECASE,
        ),
        wedge_angle="Làm tốt bản địa hóa (tiếng Việt tự nhiên, dữ liệu/thói quen địa phương chuẩn) và chia sẻ nhóm/gia đình rõ ràng.",
    ),
    CapabilitySpec(
        key="fair_pricing",
        label="Giá minh bạch / Sạch quảng cáo / Có gói mua đứt (Lifetime)",
        short_label="Giá / Quảng cáo",
        listing_pattern=re.compile(
            r"miễn phí|không quảng cáo|\bfree\b|\bno ads\b|\blifetime\b|免费|无广告|买断",
            re.IGNORECASE,
        ),
        complaint_pattern=re.compile(
            r"quảng cáo|thu phí|bắt trả phí|hút máu|đắt quá|quá đắt|lừa đảo|mua vip|mua bản quyền|gói pro|tự trừ tiền|"
            r"\bads?\b|\bpaywall\b|\bsubscription\b|\bexpensive\b|\boverpriced\b|\bcharged\b|\bpremium\b|\bmonthly\b|\bcancel\b|"
            r"广告|收费|太贵|会员|订阅|扣费|骗|自动续费",
            re.IGNORECASE,
        ),
        praise_pattern=re.compile(
            r"miễn phí|ít quảng cáo|không quảng cáo|giá hợp lý|\bno ads\b|\bminimal ads\b|\bworth (?:it|paying)\b|\bone[- ]time\b|无广告|免费|买断",
            re.IGNORECASE,
        ),
        wedge_angle="Không quảng cáo popup/lắc máy làm phiền; gói Pro minh bạch có lựa chọn **mua đứt (one-time)** và dùng thử rõ ràng không bẫy trừ tiền.",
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


def _clean_quote(text: str, max_len: int = 190) -> str:
    flat = " ".join((text or "").replace("\r", " ").replace("\n", " ").split())
    return flat[:max_len].rstrip() + ("…" if len(flat) > max_len else "")


def _brand_token_from_title(title: str) -> str | None:
    """Extract concise brand name before ':' / '-' / '—' for social mention counting."""
    raw = re.split(r"[:\-–—|（(]", title.strip())[0].strip()
    if len(raw) < 3 or len(raw) > 32:
        return None
    generic = {
        "expense tracker", "budget app", "habit tracker", "pdf scanner",
        "document scanner", "calorie counter", "quản lý chi tiêu", "sổ thu chi",
        "quản lý chi tiêu cá nhân", "scan pdf", "scanner", "tracker",
    }
    if raw.lower() in generic:
        return None
    return raw


def analyze_competitors(items: Sequence[ItemDoc]) -> CompetitiveLandscape:
    """Build domain-agnostic competitor teardowns, capability matrix, and competitive gap map."""
    listings = [it for it in items if it.kind == "app_listing"]
    reviews_by_app: dict[tuple[str, str], list[ItemDoc]] = defaultdict(list)
    non_listings = [it for it in items if it.kind != "app_listing"]

    for it in items:
        if it.kind == "review" and it.parent_id:
            reviews_by_app[(it.platform, it.parent_id)].append(it)

    # Dynamically derive competitor brand patterns from collected app_listings
    brand_patterns: dict[str, re.Pattern[str]] = {}
    for app in listings:
        brand = _brand_token_from_title(app.title or "")
        if brand and brand not in brand_patterns:
            escaped = re.escape(brand)
            # Word boundaries for ASCII brands, substring for CJK
            pat_str = rf"\b{escaped}\b" if brand.isascii() else escaped
            brand_patterns[brand] = re.compile(pat_str, re.IGNORECASE)

    social_mentions: Counter[str] = Counter()
    for it in non_listings:
        if it.kind == "review":
            continue
        blob = f"{it.title} {it.text}"
        for brand, pat in brand_patterns.items():
            if pat.search(blob):
                social_mentions[brand] += 1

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
                key=lambda x: (-(x.engagement.get("rating") or 3), len(x.text or "")),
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

    gap_rows: list[CapabilityGapRow] = []
    for cap in CAPABILITIES:
        apps_offering = sum(1 for td in teardowns if td.capabilities[cap.key].listed)
        apps_broken = sum(1 for td in teardowns if td.capabilities[cap.key].status == "broken")
        store_complaints = sum(td.capabilities[cap.key].complaint_count for td in teardowns)
        social_complaints = sum(
            1
            for it in non_listings
            if it.kind != "review" and cap.complaint_pattern.search(f"{it.title} {it.text}")
        )
        total_complaints = store_complaints + social_complaints
        total_praises = sum(td.capabilities[cap.key].praise_count for td in teardowns)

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
