"""Markdown discovery report generator with citations, Google Trends, and reliability audit."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Sequence

from analysis.cluster import CompetitorAppProfile
from analysis.scoring import ScoredOpportunity
from persistence.models.corpus import ItemDoc, WatchDoc


def _fmt_trend_cell(opp: ScoredOpportunity) -> str:
    if not opp.trends:
        return "Chưa kiểm (unknown)"
    parts: list[str] = []
    for t in opp.trends:
        if t.direction == "unknown":
            parts.append(f"{t.geo}: unknown")
        elif t.momentum_pct is not None:
            parts.append(f"{t.geo}: {t.direction} ({t.avg_interest:.0f}/100, {t.momentum_pct:+.0f}%)")
        else:
            parts.append(f"{t.geo}: {t.direction} ({t.avg_interest})")
    return " · ".join(parts)


def render_discovery_report(
    watch: WatchDoc,
    items: Sequence[ItemDoc],
    pain_signal_count: int,
    opportunities: Sequence[ScoredOpportunity],
    competitors: Sequence[CompetitorAppProfile],
    *,
    generated_at: datetime,
    extraction_mode: str,
) -> str:
    platform_counts = Counter(it.platform for it in items)
    market_counts = Counter(it.market for it in items)
    kind_counts = Counter(it.kind for it in items)
    unique_authors = len(
        {
            f"{it.platform}:{it.author_hash}"
            for it in items
            if it.author_hash
        }
    )

    lines: list[str] = [
        f"# Báo cáo Khám phá Pain Point & Đánh giá Cơ hội — {watch.name}",
        "",
        f"- **Watch slug:** `{watch.slug}`",
        f"- **Thời điểm tạo:** {generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Thị trường:** {', '.join(m.upper() for m in watch.markets)}",
        f"- **Chế độ trích xuất:** `{extraction_mode}`"
        + (
            " *(tất định theo lexicon đa ngôn ngữ + review 1–3★; có thể chạy lại với LLM trong giờ mở AI gateway 05:45–17:30 VN)*"
            if extraction_mode != "llm"
            else ""
        ),
        "",
        "---",
        "",
        "## 1. Tổng quan mẫu dữ liệu thu thập (Data Coverage)",
        "",
        f"- **Tổng số bản ghi trong kho `items`:** **{len(items)}**",
        f"- **Số tác giả duy nhất (đã băm HMAC):** **{unique_authors}**",
        f"- **Số tín hiệu pain point lọc được (sau loại nhiễu & dedup cross-post):** **{pain_signal_count}**",
        f"- **Số app đối thủ thu thập được từ App Store / Google Play:** **{len(competitors)}**",
        "",
        "| Nền tảng | Số bản ghi | Thị trường | Số bản ghi | Loại nội dung | Số bản ghi |",
        "|---|---:|---|---:|---|---:|",
    ]

    p_rows = platform_counts.most_common()
    m_rows = market_counts.most_common()
    k_rows = kind_counts.most_common()
    max_rows = max(len(p_rows), len(m_rows), len(k_rows), 1)
    for i in range(max_rows):
        p_col = f"`{p_rows[i][0]}` | {p_rows[i][1]}" if i < len(p_rows) else " | "
        m_col = f"`{m_rows[i][0].upper()}` | {m_rows[i][1]}" if i < len(m_rows) else " | "
        k_col = f"`{k_rows[i][0]}` | {k_rows[i][1]}" if i < len(k_rows) else " | "
        lines.append(f"| {p_col} | {m_col} | {k_col} |")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Bảng xếp hạng Cơ hội & Mức độ Tin cậy",
            "",
            "| # | Chủ đề Pain Point | Điểm (0–100) | Verdict | Độ tin cậy | Tác giả / Nền tảng | Google Trends (12 tháng) | Đề xuất |",
            "|---:|---|---:|---|---|---:|---|---|",
        ]
    )

    for idx, opp in enumerate(opportunities, start=1):
        c = opp.cluster
        conf = opp.reliability.confidence if opp.reliability else "LOW"
        conf_pts = opp.reliability.confidence_score if opp.reliability else 0
        rec = opp.app_vs_web.recommendation if opp.app_vs_web else "REVIEW"
        lines.append(
            f"| {idx} | **{c.title}** | **{opp.total_score:.1f}** | `{opp.verdict}` | "
            f"**{conf}** ({conf_pts}/100) | {c.unique_authors} tác giả / {len(c.platforms)} nguồn | "
            f"{_fmt_trend_cell(opp)} | `{rec}` |"
        )

    lines.extend(
        [
            "",
            "> **Lưu ý đọc điểm:** Công thức nhân `Score = 100 × ODI^0.35 × Freq^0.15 × WTP^0.20 × Trend^0.10 × Feasibility^0.20` "
            "(đề xuất lấy cảm hứng từ ODI của Ulwick; `unknown` không bao giờ bị gộp thành `0`).",
            "",
            "---",
            "",
            "## 3. Phân tích chi tiết từng cơ hội & Kiểm toán độ tin cậy",
            "",
        ]
    )

    for idx, opp in enumerate(opportunities[:5], start=1):
        c = opp.cluster
        sat_str = f"{opp.satisfaction:.2f}/10" if opp.satisfaction is not None else "unknown"
        lines.extend(
            [
                f"### 3.{idx}. {c.title} — `{opp.verdict}` ({opp.total_score:.1f}/100)",
                "",
                f"{c.description}",
                "",
                "**Chỉ số định lượng:**",
                f"- **Tần suất & Chống nhiễu:** {c.capped_mentions} đề cập hợp lệ (từ {c.total_raw_mentions} thô, trần ≤3/tác giả), **{c.unique_authors} tác giả duy nhất** trên **{len(c.platforms)} nền tảng** (`{', '.join(c.platforms)}`), thị trường `{', '.join(m.upper() for m in c.markets)}`.",
                f"- **Cơ cấu nguồn:** {c.review_1_3_count} review 1–3★ từ App Store/Google Play · {c.social_count} thảo luận mạng xã hội/web · {c.weeks_active} tuần có dữ liệu.",
                f"- **Thành phần điểm:** Importance `{opp.importance}/10` · Satisfaction `{sat_str}` · ODI `{opp.odi_score}/20` · WTP `{opp.wtp_norm}` (explicit={c.wtp_explicit_count}, implicit={c.wtp_implicit_count}) · Trend `{opp.trend_norm}` · Feasibility `{opp.feasibility_norm}`.",
                "",
            ]
        )

        if opp.app_vs_web:
            aw = opp.app_vs_web
            hints_str = ", ".join(aw.top_hints) if aw.top_hints else "chưa đủ tín hiệu đặc thù"
            lines.extend(
                [
                    f"**Khuyến nghị App vs Web:** `{aw.recommendation}` (Mobile hints={aw.mobile_score}, Web hints={aw.web_score}; tín hiệu nổi bật: `{hints_str}`).",
                    f"> {aw.rationale}",
                    "",
                ]
            )

        if opp.trends:
            lines.append("**Đối chiếu Google Trends (SerpApi — 12 tháng gần nhất):**")
            lines.append("")
            lines.append("| Thị trường | Từ khóa kiểm chứng | Trung bình (0–100) | Đỉnh | 3 tháng gần nhất vs trước đó | Hướng xu hướng | Ghi chú |")
            lines.append("|---|---|---:|---:|---:|---|---|")
            for t in opp.trends:
                avg_s = f"{t.avg_interest:.1f}" if t.avg_interest is not None else "unknown"
                peak_s = str(t.peak_interest) if t.peak_interest is not None else "unknown"
                mom_s = f"{t.momentum_pct:+.1f}%" if t.momentum_pct is not None else "unknown"
                note = "cache" if t.cached else (t.error or "live")
                lines.append(
                    f"| `{t.geo}` | `{t.query}` | {avg_s} | {peak_s} | {mom_s} | **`{t.direction}`** | {note} |"
                )
            lines.append("")

        if opp.reliability:
            rel = opp.reliability
            lines.append(f"**Kiểm toán độ tin cậy: `{rel.confidence}` ({rel.confidence_score}/100)**")
            if rel.passed_checks:
                lines.append("- **Điểm củng cố độ tin cậy:**")
                for ch in rel.passed_checks:
                    lines.append(f"  - ✅ {ch}")
            if rel.red_flags:
                lines.append("- **Cờ cảnh báo / Lý do chưa nên tin tuyệt đối:**")
                for fl in rel.red_flags:
                    lines.append(f"  - ⚠️ {fl}")
            lines.append("- **Bước kiểm chứng thực địa đề xuất trước khi code:**")
            for st in rel.next_validation_steps:
                lines.append(f"  - [ ] {st}")
            lines.append("")

        lines.append("**Trích dẫn nguyên văn (có thể kiểm chứng trực tiếp):**")
        for q in c.top_quotes:
            rating_tag = f" ⭐{q.rating}/5" if q.rating is not None else ""
            wtp_tag = f" · WTP:`{q.wtp_signal}`" if q.wtp_signal != "none" else ""
            safe_excerpt = " ".join(q.excerpt.replace("\r", " ").replace("\n", " ").split())
            lines.append(
                f"- `[{q.platform}/{q.market.upper()}{rating_tag}{wtp_tag}]` *(author `{q.author_prefix}`)*: "
                f"\"{safe_excerpt}\" — [nguồn]({q.url})"
            )
        lines.append("")

    if competitors:
        lines.extend(
            [
                "---",
                "",
                "## 4. Bức tranh App Đối thủ (App Store & Google Play)",
                "",
                "| App | Nền tảng | Thị trường | Rating | Lượt đánh giá | Giá | Review 1–3★ thu được | Cập nhật gần nhất |",
                "|---|---|---|---:|---:|---|---:|---|",
            ]
        )
        for comp in competitors[:12]:
            r_str = f"{comp.rating:.2f}" if comp.rating is not None else "unknown"
            rc_str = str(comp.rating_count) if comp.rating_count else "unknown"
            upd = (comp.updated_at or "unknown")[:10]
            lines.append(
                f"| [{comp.name}]({comp.url}) | `{comp.platform}` | `{comp.market.upper()}` | "
                f"{r_str} | {rc_str} | {comp.price or 'unknown'} | "
                f"{comp.low_star_reviews_collected}/{comp.total_reviews_collected} | {upd} |"
            )
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "## 5. Phương pháp đánh giá & Giới hạn của báo cáo",
            "",
            "1. **Chống nhiễu & PII:** Username gốc không bao giờ được lưu (băm một chiều HMAC-SHA256); email/SĐT/`@mention` bị xóa ngay khi thu thập; mỗi tác giả bị giới hạn tối đa **3 đề cập/cụm** để tránh thiểu số ồn ào.",
            "2. **Chống ảo giác:** Mọi chủ đề đều gắn trích dẫn nguyên văn và URL thật trong kho MongoDB `items`; số liệu thiếu được ghi rõ `unknown` thay vì điền `0`.",
            "3. **Cách dùng báo cáo này đúng cách:** Xem đây là **bảng xếp hạng giả thuyết có bằng chứng** (không phải quyết định đầu tư tự động). Chỉ đầu tư xây MVP cho các cơ hội đạt `Confidence: HIGH` hoặc đã vượt qua bước kiểm chứng Google Trends + 5–8 cuộc phỏng vấn người dùng thực.",
            "",
        ]
    )

    return "\n".join(lines)
