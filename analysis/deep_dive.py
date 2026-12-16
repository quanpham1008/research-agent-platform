"""Part 3: Headless opportunity deep-dive with deterministic citation verification."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import logging
from pathlib import Path
from typing import Any, Callable

from motor.motor_asyncio import AsyncIOMotorDatabase

from analysis.cluster import build_competitor_profiles, cluster_pain_signals
from analysis.competitor_intel import analyze_competitors
from analysis.extract_llm import verify_verbatim_quote
from analysis.filter import PainSignal, extract_pain_signals
from analysis.google_trends import TrendCheck, fetch_google_trend
from analysis.persistence_tracker import track_clusters_over_time
from analysis.scoring import ScoredOpportunity, score_cluster
from analysis.user_research import analyze_user_research
from app.config.settings import Settings
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import ConnectorRunStats, ItemDoc, JobRunDoc, WatchDoc
from persistence.models.documents import utcnow
from pipelines.llm_utils import LLMRateLimited, chat_json

logger = logging.getLogger(__name__)

_DEEP_DIVE_SYSTEM_PROMPT = (
    "You are a senior product strategist producing a deep-dive opportunity memo for a solo app builder. "
    "Use ONLY the provided evidence items and competitor data. NEVER invent URLs, app names, or quotes. "
    "Return ONLY valid JSON with keys:\n"
    "- executive_summary (str)\n"
    "- target_persona (str)\n"
    "- core_jtbd (str)\n"
    "- mvp_scope (list[str]): 3-5 concrete features for a 4-week solo MVP\n"
    "- non_goals (list[str]): 2-4 things explicitly excluded from v1\n"
    "- wedge_positioning (str): how to beat incumbents\n"
    "- monetization_plan (str)\n"
    "- risks_and_mitigations (list[str])\n"
    "- validation_experiments (list[str]): concrete 7-day validation steps\n"
    "- citations (list[{item_id: str, quote: str}]): 3-8 EXACT verbatim quotes copied from the provided items."
)


@dataclass
class VerifiedCitation:
    item_id: str
    platform: str
    market: str
    url: str
    quote: str
    rating: int | None = None
    verified: bool = True


@dataclass
class CitationAuditResult:
    verified_citations: list[VerifiedCitation] = field(default_factory=list)
    dropped_count: int = 0
    dropped_reasons: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return len(self.verified_citations) > 0 and self.dropped_count == 0


@dataclass
class DeepDiveResult:
    watch_slug: str
    cluster_slug: str
    cluster_title: str
    mode: str  # llm_verified | deterministic
    opportunity: ScoredOpportunity
    markdown: str
    citation_audit: CitationAuditResult
    output_path: str | None = None
    generated_at: datetime = field(default_factory=utcnow)


def verify_citations(
    raw_citations: list[dict[str, Any]],
    evidence_by_id: dict[str, PainSignal],
) -> CitationAuditResult:
    """Deterministically verify every citation against real corpus items (ID + verbatim quote)."""
    audit = CitationAuditResult()
    seen: set[tuple[str, str]] = set()
    for entry in raw_citations:
        if not isinstance(entry, dict):
            audit.dropped_count += 1
            audit.dropped_reasons.append("Malformed citation entry")
            continue
        item_id = str(entry.get("item_id") or "").strip()
        quote = str(entry.get("quote") or "").strip()
        sig = evidence_by_id.get(item_id)
        if sig is None:
            audit.dropped_count += 1
            audit.dropped_reasons.append(f"Unknown item_id: {item_id}")
            continue
        if not verify_verbatim_quote(quote, sig.full_text):
            audit.dropped_count += 1
            audit.dropped_reasons.append(f"Non-verbatim quote for item_id={item_id}")
            continue
        key = (item_id, quote.lower())
        if key in seen:
            continue
        seen.add(key)
        audit.verified_citations.append(
            VerifiedCitation(
                item_id=sig.item_id,
                platform=sig.platform,
                market=sig.market,
                url=sig.url,
                quote=quote,
                rating=sig.rating,
                verified=True,
            )
        )
    return audit


def _deterministic_citations(signals: list[PainSignal], limit: int = 8) -> CitationAuditResult:
    audit = CitationAuditResult()
    ranked = sorted(
        signals,
        key=lambda s: (
            1 if s.wtp_signal == "explicit" else 0,
            s.severity,
            s.likes,
        ),
        reverse=True,
    )
    seen_authors: set[str] = set()
    for sig in ranked:
        author_key = sig.author_hash or sig.item_id
        if author_key in seen_authors:
            continue
        seen_authors.add(author_key)
        audit.verified_citations.append(
            VerifiedCitation(
                item_id=sig.item_id,
                platform=sig.platform,
                market=sig.market,
                url=sig.url,
                quote=sig.excerpt,
                rating=sig.rating,
                verified=True,
            )
        )
        if len(audit.verified_citations) >= limit:
            break
    return audit


def _render_deep_dive_markdown(
    watch: WatchDoc,
    opp: ScoredOpportunity,
    memo: dict[str, Any],
    audit: CitationAuditResult,
    *,
    mode: str,
    generated_at: datetime,
) -> str:
    cl = opp.cluster
    lines = [
        f"# Deep-Dive Opportunity Memo: {cl.title}",
        "",
        f"- **Watch:** `{watch.slug}` ({watch.name})",
        f"- **Cluster:** `{cl.slug}`",
        f"- **Generated at:** {generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Mode:** `{mode}`",
        f"- **Score:** **{opp.total_score}/100** (`{opp.verdict}`) · ODI={opp.odi_score}/20 · Confidence={opp.reliability.confidence if opp.reliability else 'N/A'}",
    ]
    if opp.app_vs_web:
        lines.append(
            f"- **App vs Web:** `{opp.app_vs_web.recommendation}` (mobile={opp.app_vs_web.mobile_score}, web={opp.app_vs_web.web_score})"
        )
    if opp.persistence:
        lines.append(
            f"- **Persistence:** {opp.persistence.weeks_active} tuần · status=`{opp.persistence.trend_status}`"
            + (
                f" · growth={opp.persistence.growth_pct:+.1f}%"
                if opp.persistence.growth_pct is not None
                else ""
            )
        )
    lines.extend(
        [
            "",
            "## 1. Tóm tắt chiến lược",
            memo.get("executive_summary", cl.description),
            "",
            "## 2. Chân dung mục tiêu & JTBD",
            f"- **Persona:** {memo.get('target_persona', 'Người dùng gặp vấn đề thường xuyên trong ngách')}",
            f"- **Core JTBD:** {memo.get('core_jtbd', cl.description)}",
            "",
            "## 3. Phạm vi MVP 4 tuần (Solo-builder)",
        ]
    )
    for item in memo.get("mvp_scope", []):
        lines.append(f"- {item}")
    lines.extend(["", "### Không làm ở v1 (Non-goals)"])
    for item in memo.get("non_goals", []):
        lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "## 4. Góc tấn công đối thủ & Kiếm tiền",
            f"- **Wedge Positioning:** {memo.get('wedge_positioning', '')}",
            f"- **Monetization:** {memo.get('monetization_plan', '')}",
            "",
            "## 5. Rủi ro & Kế hoạch kiểm chứng 7 ngày",
            "### Rủi ro chính",
        ]
    )
    for item in memo.get("risks_and_mitigations", []):
        lines.append(f"- {item}")
    lines.extend(["", "### Thí nghiệm kiểm chứng"])
    for item in memo.get("validation_experiments", []):
        lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "## 6. Bằng chứng nguyên văn đã kiểm chứng trích dẫn",
            f"- **Trích dẫn hợp lệ:** {len(audit.verified_citations)} · **Đã loại bỏ (không khớp nguyên văn/ID):** {audit.dropped_count}",
            "",
        ]
    )
    for c in audit.verified_citations:
        stars = f" · {c.rating}★" if c.rating is not None else ""
        lines.append(
            f"- `[{c.platform}/{c.market}{stars}]` (`{c.item_id}`): \"{c.quote}\" — [nguồn]({c.url})"
        )

    if audit.dropped_reasons:
        lines.extend(["", "### Nhật ký kiểm trích dẫn (Citation Verifier)"])
        for r in audit.dropped_reasons:
            lines.append(f"- Đã chặn: {r}")

    return "\n".join(lines) + "\n"


async def run_deep_dive(
    settings: Settings,
    db: AsyncIOMotorDatabase,
    *,
    watch_slug: str,
    cluster_slug: str | None = None,
    use_llm: bool = True,
    run_trends: bool = False,
    output_path: str | Path | None = None,
    llm_fn: Callable[..., Any] = chat_json,
) -> DeepDiveResult:
    """Run headless deep-dive analysis on one opportunity cluster with deterministic citation checking."""
    repo = CorpusRepository(db)
    job = JobRunDoc(job="deep_dive", watch_slug=watch_slug, status="running")
    job_id = await repo.create_job_run(job)

    try:
        watch = await repo.get_watch_by_slug(watch_slug)
        if watch is None:
            raise LookupError(f"Watch not found: {watch_slug}")

        watch_keys = [k for k in (watch.id, watch.slug) if k]
        items: list[ItemDoc] = []
        async for raw in db.items.find({"watch_ids": {"$in": watch_keys}}):
            raw["_id"] = str(raw["_id"])
            items.append(ItemDoc.model_validate(raw))

        signals = extract_pain_signals(items)
        competitors = build_competitor_profiles(items)
        landscape = analyze_competitors(items)
        user_res = analyze_user_research(items)

        default_en = (watch.keywords.en or [watch.name])[0]
        default_vi = (watch.keywords.vi or [watch.name])[0]
        clusters = cluster_pain_signals(
            signals, default_trend_en=default_en, default_trend_vi=default_vi
        )
        if not clusters:
            raise LookupError(f"No pain clusters found for watch: {watch_slug}")

        persistence_map = await track_clusters_over_time(db, watch, clusters)

        target_cluster = None
        if cluster_slug:
            target_cluster = next((c for c in clusters if c.slug == cluster_slug), None)
            if target_cluster is None:
                raise LookupError(
                    f"Cluster '{cluster_slug}' not found in watch '{watch_slug}'"
                )
        else:
            # Pick highest-scoring cluster
            scored_all = [
                score_cluster(c, competitors, [], persistence=persistence_map.get(c.slug))
                for c in clusters
            ]
            scored_all.sort(key=lambda o: o.total_score, reverse=True)
            target_cluster = scored_all[0].cluster

        trends: list[TrendCheck] = []
        if run_trends:
            for m in watch.markets:
                if m == "vn":
                    trends.append(
                        await fetch_google_trend(
                            target_cluster.trend_query_vi, "VN", settings, db=db
                        )
                    )
                elif m == "us":
                    trends.append(
                        await fetch_google_trend(
                            target_cluster.trend_query_en, "US", settings, db=db
                        )
                    )

        opp = score_cluster(
            target_cluster,
            competitors,
            trends,
            persistence=persistence_map.get(target_cluster.slug),
        )

        evidence_by_id = {s.item_id: s for s in target_cluster.signals}
        top_signals = sorted(
            target_cluster.signals,
            key=lambda s: (1 if s.wtp_signal == "explicit" else 0, s.severity, s.likes),
            reverse=True,
        )[:25]

        top_gaps = [g.label for g in landscape.gap_rows[:3]]
        top_persona = (
            user_res.personas[0].name
            if user_res.personas
            else "Người dùng thường xuyên phàn nàn app hiện tại"
        )
        top_jtbd = (
            user_res.personas[0].jtbd
            if user_res.personas
            else target_cluster.description
        )

        fallback_memo: dict[str, Any] = {
            "executive_summary": (
                f"Cụm '{target_cluster.title}' ghi nhận {target_cluster.capped_mentions} lượt nhắc từ "
                f"{target_cluster.unique_authors} tác giả duy nhất trên {len(target_cluster.platforms)} nền tảng "
                f"({', '.join(target_cluster.platforms)}), đạt {opp.total_score}/100 ({opp.verdict})."
            ),
            "target_persona": top_persona,
            "core_jtbd": top_jtbd,
            "mvp_scope": [
                f"Giải quyết trực diện nỗi đau lõi: {target_cluster.title}",
                *(
                    [f"Tập trung khoảng trống đối thủ: {g}" for g in top_gaps]
                    or ["Tối ưu tốc độ thao tác dưới 3 giây, không quảng cáo làm phiền"]
                ),
                "Sao lưu/xuất dữ liệu minh bạch (CSV/JSON) để tạo niềm tin ngay từ ngày đầu",
            ],
            "non_goals": [
                "Không xây mạng xã hội, gamification nặng hay tính năng râu ria ở bản v1",
                "Không phụ thuộc tích hợp bên thứ ba dễ gãy hoặc chi phí server cao",
            ],
            "wedge_positioning": (
                f"Định vị gọn nhẹ, sửa đúng điểm hỏng lớn nhất của đối thủ hiện tại "
                f"({', '.join(c.name for c in competitors[:3]) or 'các app top store'})."
            ),
            "monetization_plan": (
                "Freemium sạch quảng cáo + gói mua đứt (lifetime) hoặc thuê bao rẻ minh bạch, "
                f"tận dụng {target_cluster.wtp_explicit_count} tín hiệu WTP rõ ràng."
            ),
            "risks_and_mitigations": [
                *(opp.reliability.red_flags if opp.reliability else []),
                "Rủi ro phân phối: kiểm chứng kênh ASO + cộng đồng trước khi code đầy đủ.",
            ],
            "validation_experiments": (
                opp.reliability.next_validation_steps
                if opp.reliability
                else [
                    "Phỏng vấn 5-8 người dùng đang đánh giá 1-2★ app đối thủ.",
                    "Chạy landing page + waitlist 7 ngày đo tỷ lệ chuyển đổi.",
                ]
            ),
        }

        mode = "deterministic"
        memo = fallback_memo
        audit = _deterministic_citations(top_signals)

        if use_llm and settings.llm_enabled:
            evidence_payload = [
                {
                    "item_id": s.item_id,
                    "platform": s.platform,
                    "market": s.market,
                    "rating": s.rating,
                    "wtp": s.wtp_signal,
                    "text": s.full_text[:400],
                }
                for s in top_signals
            ]
            messages = [
                {"role": "system", "content": _DEEP_DIVE_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Watch: {watch.name} ({watch.description})\n"
                        f"Cluster: {target_cluster.title} ({target_cluster.description})\n"
                        f"Score: {opp.total_score}/100 ({opp.verdict}), App vs Web: "
                        f"{opp.app_vs_web.recommendation if opp.app_vs_web else 'N/A'}\n"
                        f"Top competitor gaps: {top_gaps}\n"
                        f"Evidence items:\n{evidence_payload}"
                    ),
                },
            ]
            try:
                llm_memo = await llm_fn(
                    settings,
                    messages,
                    None,
                    max_tokens=min(settings.openai_max_tokens_report, 2048),
                )
                if isinstance(llm_memo, dict):
                    raw_cites = llm_memo.get("citations") or []
                    llm_audit = verify_citations(raw_cites, evidence_by_id)
                    if not llm_audit.verified_citations:
                        # Keep deterministic verified citations if LLM failed citation check
                        fallback_cites = _deterministic_citations(top_signals)
                        llm_audit.verified_citations = fallback_cites.verified_citations
                    merged_memo = dict(fallback_memo)
                    for k in fallback_memo:
                        val = llm_memo.get(k)
                        if val:
                            merged_memo[k] = val
                    memo = merged_memo
                    audit = llm_audit
                    mode = "llm_verified"
            except LLMRateLimited as exc:
                logger.warning("Deep-dive LLM rate limited, using deterministic mode: %s", exc)
            except Exception as exc:
                logger.warning("Deep-dive LLM failed, using deterministic mode: %s", exc)

        now = utcnow()
        md = _render_deep_dive_markdown(
            watch, opp, memo, audit, mode=mode, generated_at=now
        )

        await db.deep_dives.insert_one(
            {
                "watch_slug": watch.slug,
                "cluster_slug": target_cluster.slug,
                "cluster_title": target_cluster.title,
                "mode": mode,
                "score": opp.total_score,
                "verdict": opp.verdict,
                "verified_citations": len(audit.verified_citations),
                "dropped_citations": audit.dropped_count,
                "markdown": md,
                "generated_at": now,
            }
        )

        saved_path: str | None = None
        if output_path is not None:
            p = Path(output_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(md, encoding="utf-8")
            saved_path = str(p)

        await repo.finish_job_run(
            job_id,
            status="done",
            stats={
                "deep_dive": ConnectorRunStats(
                    fetched=len(target_cluster.signals),
                    new=len(audit.verified_citations),
                    updated=audit.dropped_count,
                )
            },
        )
        return DeepDiveResult(
            watch_slug=watch.slug,
            cluster_slug=target_cluster.slug,
            cluster_title=target_cluster.title,
            mode=mode,
            opportunity=opp,
            markdown=md,
            citation_audit=audit,
            output_path=saved_path,
            generated_at=now,
        )
    except Exception as exc:
        await repo.finish_job_run(job_id, status="failed", stats={}, error=str(exc))
        raise
