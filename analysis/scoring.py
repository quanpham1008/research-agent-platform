"""ODI-inspired opportunity scoring, App-vs-Web rubric, and 3-layer reliability audit."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Sequence

from analysis.calibration import DEFAULT_SCORING_WEIGHTS, normalize_weights
from analysis.cluster import CompetitorAppProfile, PainCluster
from analysis.google_trends import TrendCheck
from analysis.persistence_tracker import ClusterPersistenceSummary


@dataclass
class ReliabilityAudit:
    confidence: str  # HIGH | MEDIUM | LOW
    confidence_score: int  # 0..100
    passed_checks: list[str] = field(default_factory=list)
    red_flags: list[str] = field(default_factory=list)
    next_validation_steps: list[str] = field(default_factory=list)


@dataclass
class AppVsWebVerdict:
    recommendation: str  # MOBILE_APP | MOBILE_FIRST_WITH_WEB | WEB_PWA
    mobile_score: int
    web_score: int
    top_hints: list[str]
    rationale: str


@dataclass
class ScoredOpportunity:
    cluster: PainCluster
    importance: float  # 0..10
    satisfaction: float | None  # 0..10 (None = unknown)
    odi_score: float  # 0..20
    freq_norm: float  # 0..1
    wtp_norm: float  # 0..1
    trend_norm: float  # 0..1
    feasibility_norm: float  # 0..1
    total_score: float  # 0..100
    verdict: str  # BUILD | REVIEW | SKIP
    trends: list[TrendCheck] = field(default_factory=list)
    app_vs_web: AppVsWebVerdict | None = None
    reliability: ReliabilityAudit | None = None
    persistence: ClusterPersistenceSummary | None = None


def evaluate_app_vs_web(cluster: PainCluster) -> AppVsWebVerdict:
    hints = cluster.platform_hint_counts
    mobile_score = sum(v for k, v in hints.items() if k.startswith("mobile:"))
    web_score = sum(v for k, v in hints.items() if k.startswith("web:"))
    # Store reviews themselves imply mobile app usage context
    if cluster.review_1_3_count >= 5:
        mobile_score += 3
    top_hints = [k for k, _ in sorted(hints.items(), key=lambda kv: kv[1], reverse=True)[:4]]

    if mobile_score >= web_score * 1.5 and mobile_score >= 3:
        rec = "MOBILE_APP"
        rationale = "Người dùng yêu cầu mạnh các tính năng gắn với thiết bị di động (nhập nhanh, offline, OCR/SMS, review chủ yếu từ App Store/Google Play)."
    elif web_score > mobile_score and web_score >= 3:
        rec = "WEB_PWA"
        rationale = "Tín hiệu nghiêng về xuất báo cáo CSV/Excel, nhập liệu dài hoặc cộng tác đa thiết bị — làm Web/PWA MVP trước sẽ nhanh và rẻ hơn."
    else:
        rec = "MOBILE_FIRST_WITH_WEB"
        rationale = "Có đồng thời nhu cầu thao tác nhanh trên di động và xuất/xem báo cáo trên máy tính — nên làm Mobile App làm lõi kèm web export nhẹ."

    return AppVsWebVerdict(
        recommendation=rec,
        mobile_score=mobile_score,
        web_score=web_score,
        top_hints=top_hints,
        rationale=rationale,
    )


def _trend_norm_from_checks(trends: Sequence[TrendCheck]) -> float:
    directions = [t.direction for t in trends if t.direction != "unknown"]
    if not directions:
        return 0.60  # Neutral when unverified (never conflated with 0)
    mapping = {
        "rising": 0.95,
        "steady": 0.78,
        "declining": 0.45,
        "low_volume": 0.35,
    }
    return round(max(mapping.get(d, 0.60) for d in directions), 2)


def _audit_reliability(
    cluster: PainCluster,
    trends: Sequence[TrendCheck],
    *,
    extraction_mode: str,
    persistence: ClusterPersistenceSummary | None = None,
) -> ReliabilityAudit:
    passed: list[str] = []
    flags: list[str] = []
    points = 0

    # 1. Sample size & unique authors
    if cluster.unique_authors >= 15:
        passed.append(f"Mẫu lớn: {cluster.unique_authors} tác giả duy nhất (đã giới hạn ≤3 bài/tác giả)")
        points += 25
    elif cluster.unique_authors >= 5:
        passed.append(f"Mẫu trung bình: {cluster.unique_authors} tác giả duy nhất")
        points += 15
    else:
        flags.append(f"Mẫu còn mỏng ({cluster.unique_authors} tác giả duy nhất < 5) — dễ bị thiên lệch")

    # 2. Cross-platform corroboration
    if len(cluster.platforms) >= 3:
        passed.append(f"Xác nhận chéo trên {len(cluster.platforms)} nền tảng: {', '.join(cluster.platforms)}")
        points += 25
    elif len(cluster.platforms) == 2:
        passed.append(f"Xác nhận chéo trên 2 nền tảng: {', '.join(cluster.platforms)}")
        points += 15
    else:
        flags.append(f"Chỉ xuất hiện trên 1 nền tảng ({', '.join(cluster.platforms)}) — cần đối chiếu thêm nguồn khác")

    # 3. Store 1-3★ + Social match
    if cluster.review_1_3_count >= 3 and cluster.social_count >= 2:
        passed.append(
            f"Khớp chéo giữa review 1–3★ ({cluster.review_1_3_count}) và thảo luận mạng xã hội ({cluster.social_count})"
        )
        points += 15
    elif cluster.review_1_3_count >= 3:
        flags.append("Chủ yếu từ review store; chưa thấy nhiều thảo luận mở trên diễn đàn/YouTube")
    else:
        flags.append("Chưa có nhiều review 1–3★ trực tiếp từ App Store/Google Play cho cụm này")

    # 4. External Google Trends verification
    verified_trends = [t for t in trends if t.direction != "unknown"]
    strong_trends = [t for t in verified_trends if t.direction in ("rising", "steady")]
    if strong_trends:
        summary = ", ".join(
            f"{t.geo}: {t.direction} (avg {t.avg_interest}/100, {t.momentum_pct:+.1f}%)"
            for t in strong_trends
            if t.momentum_pct is not None
        )
        passed.append(f"Google Trends xác nhận có cầu thực ({summary})")
        points += 20
    elif verified_trends:
        summary = ", ".join(f"{t.geo}: {t.direction} (avg {t.avg_interest})" for t in verified_trends)
        flags.append(f"Google Trends yếu hoặc đang giảm ({summary}) — cần kiểm lại từ khóa tìm kiếm thực tế")
        points += 5
    else:
        flags.append("Chưa đối chiếu được Google Trends (unknown ≠ 0)")

    # 5. Willingness-to-pay evidence
    if cluster.wtp_explicit_count >= 1:
        passed.append(f"Có {cluster.wtp_explicit_count} bằng chứng sẵn sàng trả tiền (WTP) rõ ràng")
        points += 15
    elif cluster.wtp_implicit_count >= 3:
        passed.append(f"Có {cluster.wtp_implicit_count} tín hiệu WTP gián tiếp (phàn nàn giá/paywall/quảng cáo)")
        points += 8
    else:
        flags.append("Chưa có bằng chứng sẵn sàng trả tiền (WTP) rõ ràng")

    # 6. Multi-week persistence & extraction transparency
    weeks_active = (
        max(cluster.weeks_active, persistence.weeks_active)
        if persistence is not None
        else cluster.weeks_active
    )
    if persistence is not None and persistence.trend_status == "spike":
        flags.append(
            "Tín hiệu tập trung bất thường trong 1 tuần (spike) — có nguy cơ hiệu ứng viral nhất thời"
        )
    elif weeks_active >= 3:
        passed.append(
            f"Cụm bền vững qua {weeks_active} tuần liên tiếp"
            + (
                f" (tăng trưởng {persistence.growth_pct:+.1f}%)"
                if persistence and persistence.growth_pct is not None
                else ""
            )
        )
        points += 10
    else:
        flags.append(
            f"Mới tích lũy qua {weeks_active} tuần (chụp cắt ngang ban đầu) — cần chạy cron 3–4 tuần để xác nhận xu hướng bền vững"
        )

    if extraction_mode.startswith("llm"):
        passed.append(f"Đã trích xuất & xác minh trích dẫn bằng LLM ({extraction_mode})")
        points += 5
    else:
        flags.append(
            "Chế độ trích xuất hiện tại là heuristic/lexicon (AI gateway ngoài giờ mở) — nên chạy lại phân tích LLM trong giờ 05:45–17:30 VN để tinh lọc câu pain"
        )

    if points >= 70:
        conf = "HIGH"
    elif points >= 45:
        conf = "MEDIUM"
    else:
        conf = "LOW"

    next_steps = [
        f"Phỏng vấn nhanh 5–8 người đang dùng app đối thủ về vấn đề '{cluster.title}' (hỏi cách họ đang xử lý thủ công và mức giá sẵn sàng trả).",
        f"Dựng 1 landing page + waitlist kiểm tra tỷ lệ đăng ký cho giải pháp tập trung vào '{cluster.title}'.",
        "Chạy `python -m jobs collect` liên tục 3 tuần để kiểm tra số tác giả mới mỗi tuần không phải hiệu ứng nhất thời.",
    ]

    return ReliabilityAudit(
        confidence=conf,
        confidence_score=min(100, points),
        passed_checks=passed,
        red_flags=flags,
        next_validation_steps=next_steps,
    )


def score_cluster(
    cluster: PainCluster,
    competitors: Sequence[CompetitorAppProfile],
    trends: Sequence[TrendCheck],
    *,
    extraction_mode: str = "heuristic_lexicon",
    persistence: ClusterPersistenceSummary | None = None,
    weights: dict[str, float] | None = None,
) -> ScoredOpportunity:
    """Compute ODI-inspired multiplicative opportunity score + App/Web + Confidence Audit."""
    # Importance (0..10): severity + log unique authors + platform diversity + multi-market
    sev_part = (cluster.avg_severity / 5.0) * 4.5
    author_part = min(3.0, math.log1p(cluster.unique_authors) * 0.9)
    platform_part = min(1.5, len(cluster.platforms) * 0.45)
    market_part = min(1.0, len(cluster.markets) * 0.35)
    importance = round(min(10.0, sev_part + author_part + platform_part + market_part), 2)

    # Satisfaction (0..10) from competitor avg rating + low-star ratio
    rated_apps = [c.rating for c in competitors if c.rating is not None]
    total_revs = sum(c.total_reviews_collected for c in competitors)
    low_revs = sum(c.low_star_reviews_collected for c in competitors)
    if rated_apps:
        avg_app_rating = sum(rated_apps) / len(rated_apps)  # 0..5
        rating_sat = (avg_app_rating / 5.0) * 10.0
        if total_revs > 0:
            low_ratio = low_revs / total_revs
            sat = round(max(1.0, min(9.5, rating_sat * (1.0 - 0.35 * low_ratio))), 2)
        else:
            sat = round(rating_sat, 2)
    else:
        sat = None

    sat_for_odi = sat if sat is not None else 5.0
    odi_score = round(importance + max(importance - sat_for_odi, 0.0), 2)
    odi_norm = max(0.05, min(1.0, odi_score / 20.0))

    # Frequency proxy (mentions + store review prevalence)
    freq_norm = round(max(0.2, min(1.0, 0.35 + math.log1p(cluster.capped_mentions) * 0.16)), 2)

    # Willingness to pay
    if cluster.wtp_explicit_count >= 2:
        wtp_norm = 1.0
    elif cluster.wtp_explicit_count == 1:
        wtp_norm = 0.85
    elif cluster.wtp_implicit_count >= 3:
        wtp_norm = 0.65
    elif cluster.wtp_implicit_count >= 1:
        wtp_norm = 0.50
    else:
        wtp_norm = 0.25

    trend_norm = _trend_norm_from_checks(trends)
    if persistence is not None:
        if persistence.trend_status == "rising":
            trend_norm = round(min(1.0, trend_norm * 0.7 + 0.95 * 0.3), 2)
        elif persistence.trend_status == "persistent":
            trend_norm = round(min(1.0, trend_norm * 0.75 + 0.85 * 0.25), 2)
        elif persistence.trend_status == "spike":
            trend_norm = round(max(0.25, trend_norm * 0.75), 2)
        elif persistence.trend_status == "declining":
            trend_norm = round(max(0.30, trend_norm * 0.82), 2)

    # Solo-builder feasibility proxy (penalize heavy automation/external integrations slightly)
    if cluster.slug in ("bank-sms-auto-import", "automation-smart-features"):
        feasibility_norm = 0.72
    elif cluster.slug == "sync-backup-data-loss":
        feasibility_norm = 0.78
    else:
        feasibility_norm = 0.88

    # Multiplicative formula (supports human-calibrated weights or default prior):
    # Score = 100 * ODI^w_odi * Freq^w_freq * WTP^w_wtp * Trend^w_trend * Feasibility^w_feas
    w = normalize_weights(weights) if weights else DEFAULT_SCORING_WEIGHTS
    total = round(
        100.0
        * (odi_norm ** w["odi"])
        * (freq_norm ** w["freq"])
        * (wtp_norm ** w["wtp"])
        * (trend_norm ** w["trend"])
        * (feasibility_norm ** w["feasibility"]),
        1,
    )

    audit = _audit_reliability(
        cluster, trends, extraction_mode=extraction_mode, persistence=persistence
    )
    app_vs_web = evaluate_app_vs_web(cluster)

    if total >= 62.0 and audit.confidence in ("HIGH", "MEDIUM"):
        verdict = "BUILD"
    elif total >= 45.0:
        verdict = "REVIEW"
    else:
        verdict = "SKIP"

    return ScoredOpportunity(
        cluster=cluster,
        importance=importance,
        satisfaction=sat,
        odi_score=odi_score,
        freq_norm=freq_norm,
        wtp_norm=wtp_norm,
        trend_norm=trend_norm,
        feasibility_norm=feasibility_norm,
        total_score=total,
        verdict=verdict,
        trends=list(trends),
        app_vs_web=app_vs_web,
        reliability=audit,
        persistence=persistence,
    )
