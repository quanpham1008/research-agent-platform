"""Markdown discovery dossier generator: user research, competitor matrix & teardown, gaps, Google Trends, and reliability audit."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Sequence

from analysis.cluster import CompetitorAppProfile
from analysis.competitor_intel import CAPABILITIES, CompetitiveLandscape
from analysis.scoring import ScoredOpportunity
from analysis.user_research import UserResearchSummary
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


def _fmt_cap_cell(status: str, complaints: int) -> str:
    if status == "broken":
        return f"⚠️ Lỗi/Chê ({complaints})"
    if status == "good":
        return "✅ Có"
    return "❌ Thiếu/Chưa rõ"


def render_discovery_report(
    watch: WatchDoc,
    items: Sequence[ItemDoc],
    pain_signal_count: int,
    opportunities: Sequence[ScoredOpportunity],
    competitors: Sequence[CompetitorAppProfile],
    *,
    generated_at: datetime,
    extraction_mode: str,
    competitive_landscape: CompetitiveLandscape | None = None,
    user_research: UserResearchSummary | None = None,
) -> str:
    platform_counts = Counter(it.platform for it in items)
    market_counts = Counter(it.market for it in items)
    kind_counts = Counter(it.kind for it in items)
    unique_authors = len(
        {f"{it.platform}:{it.author_hash}" for it in items if it.author_hash}
    )

    lines: list[str] = [
        f"# Báo cáo Nghiên cứu Thị trường, Đối thủ & Mong muốn Người dùng — {watch.name}",
        "",
        f"- **Watch slug:** `{watch.slug}`",
        f"- **Thời điểm tạo:** {generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Thị trường:** {', '.join(m.upper() for m in watch.markets)}",
        f"- **Chế độ trích xuất:** `{extraction_mode}`"
        + (
            " *(tất định theo lexicon đa ngôn ngữ + review 1–5★ + kiểm chứng Google Trends live; có thể chạy thêm tầng LLM trong giờ mở AI gateway 05:45–17:30 VN)*"
            if not extraction_mode.startswith("llm")
            else " *(đã trích xuất theo lô bằng LLM kèm kiểm chứng trích dẫn nguyên văn & embedding)*"
        ),
        "",
        "---",
        "",
        "## 1. Tổng quan mẫu dữ liệu thu thập (Data Coverage)",
        "",
        f"- **Tổng số bản ghi trong kho `items`:** **{len(items)}**",
        f"- **Số tác giả duy nhất (đã băm HMAC):** **{unique_authors}**",
        f"- **Số tín hiệu pain point lọc được (sau loại review 4–5★ & dedup cross-post):** **{pain_signal_count}**",
        f"- **Số app đối thủ thu thập được từ App Store / Google Play:** **{len(competitors)}**",
    ]
    if user_research:
        lines.append(
            f"- **Số mong muốn / yêu cầu tính năng cụ thể trích được từ lời người dùng:** **{user_research.total_wishes_found}** "
            f"· **Số câu chuyện bỏ app / chuyển đổi:** **{user_research.total_switch_stories}**"
        )

    lines.extend(
        [
            "",
            "| Nền tảng | Số bản ghi | Thị trường | Số bản ghi | Loại nội dung | Số bản ghi |",
            "|---|---:|---|---:|---|---:|",
        ]
    )

    p_rows = platform_counts.most_common()
    m_rows = market_counts.most_common()
    k_rows = kind_counts.most_common()
    max_rows = max(len(p_rows), len(m_rows), len(k_rows), 1)
    for i in range(max_rows):
        p_col = f"`{p_rows[i][0]}` | {p_rows[i][1]}" if i < len(p_rows) else " | "
        m_col = f"`{m_rows[i][0].upper()}` | {m_rows[i][1]}" if i < len(m_rows) else " | "
        k_col = f"`{k_rows[i][0]}` | {k_rows[i][1]}" if i < len(k_rows) else " | "
        lines.append(f"| {p_col} | {m_col} | {k_col} |")

    # ------------------------------------------------------------------
    # Section 2: Deep User Research (Personas, JTBD, Explicit Wishes, Churn)
    # ------------------------------------------------------------------
    if user_research:
        lines.extend(
            [
                "",
                "---",
                "",
                "## 2. Nghiên cứu Người dùng: Phân khúc (Personas), JTBD & Mong muốn cụ thể",
                "",
                "### 2.1. Các phân khúc người dùng thực tế tìm thấy trong dữ liệu",
                "",
            ]
        )
        for p_idx, persona in enumerate(user_research.personas, start=1):
            lines.extend(
                [
                    f"#### Persona {p_idx}: {persona.name}",
                    f"- **Quy mô tín hiệu:** **{persona.unique_authors} tác giả duy nhất** ({persona.mention_count} đề cập) · Thị trường `{', '.join(m.upper() for m in persona.markets)}` · Nền tảng `{', '.join(persona.platforms)}`.",
                    f"- **Jobs-to-be-Done:** {persona.jtbd}",
                    f"- **Khẩu vị trả tiền (Pricing / WTP):** {persona.pricing_preference}",
                ]
            )
            if persona.sample_quotes:
                lines.append("- **Tiếng nói thực của phân khúc này:**")
                for sq in persona.sample_quotes[:3]:
                    r_tag = f" ⭐{sq.rating}/5" if sq.rating is not None else ""
                    lines.append(
                        f"  - `[{sq.platform}/{sq.market.upper()}{r_tag}]` *(author `{sq.author_prefix}`)*: \"{sq.quote}\" — [nguồn]({sq.url})"
                    )
            lines.append("")

        if user_research.wishes_by_capability:
            lines.extend(
                [
                    "### 2.2. Mong muốn & Yêu cầu tính năng cụ thể từ lời người dùng (Explicit Feature Wishes)",
                    "",
                    "*(Trích trực tiếp từ các review 1–4★ và bình luận có cấu trúc 'ước gì / mong app / thêm tính năng / please add / wish it had / 希望 / 最好支持')*",
                    "",
                    "| Nhóm mong muốn | Số yêu cầu tìm thấy | Mong muốn tiêu biểu nguyên văn từ người dùng |",
                    "|---|---:|---|",
                ]
            )
            for _, cap_label, cnt, top_wishes in user_research.wishes_by_capability[:7]:
                sample = top_wishes[0].quote if top_wishes else ""
                lines.append(f"| **{cap_label}** | {cnt} | \"{sample}\" |")
            lines.append("")

            lines.append("**Chi tiết các mong muốn nổi bật kèm nguồn kiểm chứng:**")
            for _, cap_label, cnt, top_wishes in user_research.wishes_by_capability[:5]:
                lines.append(f"- **{cap_label}** ({cnt} yêu cầu):")
                for w in top_wishes[:3]:
                    r_tag = f" ⭐{w.rating}/5" if w.rating is not None else ""
                    lines.append(
                        f"  - `[{w.platform}/{w.market.upper()}{r_tag}]`: \"{w.quote}\" — [nguồn]({w.url})"
                    )
            lines.append("")

        if user_research.switch_stories:
            lines.extend(
                [
                    "### 2.3. Lý do bỏ app cũ, chuyển đổi đối thủ & Cách xoay xở hiện tại (Switching Triggers & Workarounds)",
                    "",
                ]
            )
            for sw in user_research.switch_stories[:6]:
                r_tag = f" ⭐{sw.rating}/5" if sw.rating is not None else ""
                lines.append(
                    f"- `[{sw.platform}/{sw.market.upper()}{r_tag}]` *(author `{sw.author_prefix}`)*: \"{sw.quote}\" — [nguồn]({sw.url})"
                )
            lines.append("")

    # ------------------------------------------------------------------
    # Section 3: Deep Competitor Research (Feature Matrix + Teardowns)
    # ------------------------------------------------------------------
    if competitive_landscape and competitive_landscape.teardowns:
        lines.extend(
            [
                "---",
                "",
                "## 3. Nghiên cứu Đối thủ: Họ đang có gì & Đang làm tệ ở đâu?",
                "",
                "### 3.1. Ma trận tính năng Đối thủ (Có tốt vs. Có nhưng lỗi bị chê vs. Thiếu)",
                "",
                "*(Đọc từ mô tả store + đối chiếu trực tiếp với review 1–3★ và 4–5★ của chính app đó)*",
                "",
            ]
        )
        header_cols = ["App đối thủ", "Store/TT", "Rating", "1–3★/Tổng"] + [
            c.short_label for c in CAPABILITIES
        ]
        lines.append("| " + " | ".join(header_cols) + " |")
        lines.append("|" + "|".join(["---"] * len(header_cols)) + "|")

        for td in competitive_landscape.teardowns[:12]:
            r_str = f"{td.rating:.2f}" if td.rating is not None else "n/a"
            row = [
                f"[{td.name[:28]}]({td.url})",
                f"`{td.platform[:2]}/{td.market.upper()}`",
                r_str,
                f"{td.low_star_reviews}/{td.total_reviews}",
            ]
            for cap in CAPABILITIES:
                cell = td.capabilities[cap.key]
                row.append(_fmt_cap_cell(cell.status, cell.complaint_count))
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")

        if competitive_landscape.social_mentioned_competitors:
            mentioned = ", ".join(
                f"**{name}** ({cnt})"
                for name, cnt in competitive_landscape.social_mentioned_competitors[:10]
            )
            lines.append(
                f"**Đối thủ được người dùng tự nhắc nhiều nhất trên diễn đàn/web (V2EX, HN, Web, YouTube):** {mentioned}"
            )
            lines.append("")

        lines.extend(
            [
                "### 3.2. Phân tích sâu từng đối thủ lớn (Competitor Teardown)",
                "",
            ]
        )
        for td in competitive_landscape.teardowns[:8]:
            if td.total_reviews == 0:
                continue
            r_str = f"{td.rating:.2f}★" if td.rating is not None else "unknown"
            rc_str = f"{td.rating_count:,} đánh giá" if td.rating_count else "không rõ tổng lượt"
            upd = (td.updated_at or "unknown")[:10]
            lines.extend(
                [
                    f"#### [{td.name}]({td.url}) (`{td.platform}` · `{td.market.upper()}` · {r_str}, {rc_str})",
                    f"- **Nhà phát triển:** {td.developer or 'unknown'} · **Giá:** {td.price or 'unknown'} · **Cập nhật gần nhất:** `{upd}` · **Mẫu review thu được:** {td.total_reviews} ({td.low_star_reviews} review 1–3★ / {td.high_star_reviews} review 4–5★).",
                ]
            )
            if td.exploitable_weaknesses:
                lines.append(
                    f"- **Lỗ hổng khai thác được (bị chê nhiều nhất):** {', '.join(td.exploitable_weaknesses)}."
                )
            if td.top_praises:
                lines.append("- **Điểm mạnh người dùng đang khen (4–5★ — chuẩn bắt buộc phải giữ nếu cạnh tranh):**")
                for pr in td.top_praises[:2]:
                    lines.append(f"  - 👍 \"{pr}\"")
            if td.top_complaints:
                lines.append("- **Điểm đau người dùng đang chửi (1–3★ — chỗ để cướp khách):**")
                for cp in td.top_complaints[:3]:
                    lines.append(f"  - 👎 \"{cp}\"")
            lines.append("")

        # ------------------------------------------------------------------
        # Section 4: Competitive Gap Map & Concrete MVP Wedge
        # ------------------------------------------------------------------
        lines.extend(
            [
                "---",
                "",
                "## 4. Khoảng trống Cạnh tranh & Góc Khai thác để Đánh chiếm (Competitive Gap & MVP Strategy)",
                "",
                "| Phân loại | Năng lực / Tính năng | Đối thủ có / Bị lỗi | Tổng phàn nàn | Góc khai thác cụ thể để thắng đối thủ |",
                "|---|---|---:|---:|---|",
            ]
        )
        tag_map = {
            "BROKEN_PROMISE": "🎯 **Lỗ hổng lớn (Đối thủ làm tệ)**",
            "WHITE_SPACE": "🚀 **Khoảng trống (Ít đối thủ làm)**",
            "TABLE_STAKES": "🧱 **Chuẩn nền (Bắt buộc phải có)**",
        }
        for g in competitive_landscape.gap_rows:
            lines.append(
                f"| {tag_map.get(g.classification, g.classification)} | **{g.label}** | "
                f"{g.apps_offering} có / {g.apps_broken} bị chê | {g.total_complaints} | {g.wedge_angle} |"
            )
        lines.append("")

        wedges = [
            g for g in competitive_landscape.gap_rows if g.classification in ("BROKEN_PROMISE", "WHITE_SPACE")
        ][:3]
        table_stakes = [
            g for g in competitive_landscape.gap_rows if g.classification == "TABLE_STAKES"
        ][:3]
        lines.extend(
            [
                "### Đề xuất định vị MVP cụ thể từ dữ liệu đối thủ:",
                "- **Mũi nhọn khác biệt (Wedge — tập trung làm xuất sắc ngay v1 để kéo người dùng từ đối thủ):**",
            ]
        )
        for w in wedges:
            lines.append(f"  1. **{w.label}** (*{w.apps_broken} đối thủ bị chê, {w.total_complaints} phàn nàn*): {w.wedge_angle}")
        if table_stakes:
            lines.append("- **Chuẩn nền phải đạt (Table Stakes — làm gọn, sạch, không để mất điểm):**")
            for ts in table_stakes:
                lines.append(f"  - {ts.label}")
        lines.extend(
            [
                "- **Thứ NÊN BỎ QUA ở MVP để tránh vết xe đổ của đối thủ lớn:** không nhồi tính năng phụ râu ria làm chậm app; không buộc tạo tài khoản cloud độc quyền để bắt đầu sử dụng; không chèn quảng cáo toàn màn hình / quảng cáo lắc máy.",
                "",
            ]
        )

    # ------------------------------------------------------------------
    # Section 5: Opportunity Ranking & External Validation (Google Trends)
    # ------------------------------------------------------------------
    lines.extend(
        [
            "---",
            "",
            "## 5. Bảng xếp hạng Cơ hội, Google Trends & Mức độ Tin cậy",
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
            "## 6. Phân tích chi tiết Top 5 Cơ hội & Kiểm toán độ tin cậy",
            "",
        ]
    )

    for idx, opp in enumerate(opportunities[:5], start=1):
        c = opp.cluster
        sat_str = f"{opp.satisfaction:.2f}/10" if opp.satisfaction is not None else "unknown"
        weeks_disp = (
            max(c.weeks_active, opp.persistence.weeks_active)
            if opp.persistence is not None
            else c.weeks_active
        )
        persist_str = (
            f" · Trạng thái chuỗi thời gian: `{opp.persistence.trend_status}`"
            + (
                f" ({opp.persistence.growth_pct:+.1f}%)"
                if opp.persistence.growth_pct is not None
                else ""
            )
            if opp.persistence is not None
            else ""
        )
        lines.extend(
            [
                f"### 6.{idx}. {c.title} — `{opp.verdict}` ({opp.total_score:.1f}/100)",
                "",
                f"{c.description}",
                "",
                "**Chỉ số định lượng:**",
                f"- **Tần suất & Chống nhiễu:** {c.capped_mentions} đề cập hợp lệ (từ {c.total_raw_mentions} thô, trần ≤3/tác giả), **{c.unique_authors} tác giả duy nhất** trên **{len(c.platforms)} nền tảng** (`{', '.join(c.platforms)}`), thị trường `{', '.join(m.upper() for m in c.markets)}`.",
                f"- **Cơ cấu nguồn:** {c.review_1_3_count} review 1–3★ từ App Store/Google Play · {c.social_count} thảo luận mạng xã hội/web · {weeks_disp} tuần có dữ liệu{persist_str}.",
                f"- **Thành phần điểm:** Importance `{opp.importance}/10` · Satisfaction `{sat_str}` · ODI `{opp.odi_score}/20` · WTP `{opp.wtp_norm}` (explicit={c.wtp_explicit_count}, implicit={c.wtp_implicit_count}) · Trend `{opp.trend_norm}` · Feasibility `{opp.feasibility_norm}`.",
                (
                    f"- **Từ khóa đặc thù nổi bật trong cụm (TF-IDF):** `{'`, `'.join(c.top_terms)}`"
                    if c.top_terms
                    else ""
                ),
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

    lines.extend(
        [
            "---",
            "",
            "## 7. Phương pháp đánh giá & Giới hạn của báo cáo",
            "",
            "1. **Chống nhiễu & PII:** Username gốc không bao giờ được lưu (băm một chiều HMAC-SHA256); email/SĐT/`@mention` bị xóa ngay khi thu thập; mỗi tác giả bị giới hạn tối đa **3 đề cập/cụm** để tránh thiểu số ồn ào.",
            "2. **Chống ảo giác:** Mọi nhận định về đối thủ và mong muốn người dùng đều trích trực tiếp từ dữ liệu `items` (mô tả store + review 1–5★ + thảo luận cộng đồng) kèm URL gốc; số liệu thiếu được ghi rõ `unknown` thay vì điền `0`.",
            "3. **Cách dùng báo cáo này đúng cách:** Chọn 1 **Wedge** ở Mục 4 kết hợp 1 **Persona** ở Mục 2, chạy phỏng vấn nhanh 5–8 người dùng thực + landing page/waitlist để xác nhận tỷ lệ chuyển đổi trước khi viết code MVP.",
            "",
        ]
    )

    return "\n".join(lines)
