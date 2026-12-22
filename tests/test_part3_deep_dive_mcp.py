"""Unit tests for Part 3: Headless deep-dive citation verifier and read-only MCP server."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from analysis.deep_dive import run_deep_dive, verify_citations
from analysis.filter import PainSignal
from app.config.settings import Settings
from mcp_server.server import ResearchMCPService, build_mcp_server
from persistence.models.corpus import (
    AlertDoc,
    ClusterMetricDoc,
    ItemDoc,
    PersistentClusterDoc,
    QuotaUsageDoc,
    WatchDoc,
    WatchKeywords,
)


def _sig(item_id: str, text: str) -> PainSignal:
    return PainSignal(
        item_id=item_id,
        platform="app_store",
        market="us",
        lang="en",
        kind="review",
        parent_id="app1",
        url=f"https://example.com/{item_id}",
        title="",
        excerpt=text,
        full_text=text,
        author_hash=f"a-{item_id}",
        published_at=datetime(2026, 12, 9, tzinfo=timezone.utc),
        rating=1,
        likes=2,
        severity=5.0,
        wtp_signal="explicit",
    )


def test_verify_citations_drops_unknown_ids_and_fabricated_quotes():
    evidence = {
        "it-1": _sig("it-1", "Too many ads and expensive subscription paywall, I would pay one-time."),
        "it-2": _sig("it-2", "Lost all my data after switching phones, sync is completely broken."),
    }
    raw = [
        {"item_id": "it-1", "quote": "expensive subscription paywall, I would pay one-time"},
        {"item_id": "it-2", "quote": "This quote was totally hallucinated by the LLM"},
        {"item_id": "non-existent", "quote": "expensive subscription paywall"},
    ]
    audit = verify_citations(raw, evidence)
    assert len(audit.verified_citations) == 1
    assert audit.verified_citations[0].item_id == "it-1"
    assert audit.dropped_count == 2
    assert audit.passed is False


class _FakeAsyncCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, field: str, direction: int = 1):
        self._docs.sort(key=lambda d: d.get(field) or "", reverse=(direction < 0))
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return dict(next(self._iter))
        except StopIteration as exc:
            raise StopAsyncIteration from exc


class _FakeCollection:
    def __init__(self, docs: list[dict[str, Any]] | None = None) -> None:
        self.docs: list[dict[str, Any]] = list(docs or [])
        self._seq = 0

    def _matches(self, doc: dict[str, Any], flt: dict[str, Any]) -> bool:
        for k, v in flt.items():
            if k == "$or":
                if not any(self._matches(doc, sub) for sub in v):
                    return False
                continue
            val = doc.get(k)
            if isinstance(v, dict):
                if "$in" in v:
                    if isinstance(val, list):
                        if not any(x in v["$in"] for x in val):
                            return False
                    elif val not in v["$in"]:
                        return False
                if "$gte" in v and (val is None or val < v["$gte"]):
                    return False
                if "$regex" in v:
                    import re
                    if not re.search(v["$regex"], str(val or ""), re.IGNORECASE):
                        return False
            elif val != v:
                return False
        return True

    async def find_one(self, flt: dict[str, Any], projection=None, sort=None):
        matches = [dict(d) for d in self.docs if self._matches(d, flt)]
        if not matches:
            return None
        if sort:
            field, direction = sort[0]
            matches.sort(key=lambda d: d.get(field) or "", reverse=(direction < 0))
        return matches[0]

    def find(self, flt: dict[str, Any]):
        return _FakeAsyncCursor([d for d in self.docs if self._matches(d, flt)])

    async def count_documents(self, flt: dict[str, Any]) -> int:
        return sum(1 for d in self.docs if self._matches(d, flt))

    def aggregate(self, pipeline: list[dict[str, Any]]):
        # Supports simple $match + $group by platform
        docs = list(self.docs)
        for stage in pipeline:
            if "$match" in stage:
                docs = [d for d in docs if self._matches(d, stage["$match"])]
            elif "$group" in stage:
                field = stage["$group"]["_id"].lstrip("$")
                counts: dict[str, int] = {}
                for d in docs:
                    k = str(d.get(field))
                    counts[k] = counts.get(k, 0) + 1
                docs = [{"_id": k, "count": v} for k, v in counts.items()]
        return _FakeAsyncCursor(docs)

    async def insert_one(self, doc: dict[str, Any]):
        self._seq += 1
        d = dict(doc)
        d.setdefault("_id", f"507f1f77bcf86cd7994390{self._seq:02d}")
        self.docs.append(d)
        return type("Res", (), {"inserted_id": d["_id"]})()

    async def update_one(self, flt: dict[str, Any], update: dict[str, Any], upsert: bool = False):
        for d in self.docs:
            if self._matches(d, flt):
                if "$set" in update:
                    d.update(update["$set"])
                return
        if upsert:
            new_doc = dict(flt)
            if "$set" in update:
                new_doc.update(update["$set"])
            await self.insert_one(new_doc)


class _FakeDB:
    def __init__(self) -> None:
        self.watches = _FakeCollection()
        self.items = _FakeCollection()
        self.job_runs = _FakeCollection()
        self.cluster_metrics = _FakeCollection()
        self.pain_clusters = _FakeCollection()
        self.deep_dives = _FakeCollection()
        self.discovery_reports = _FakeCollection()
        self.quota_usage = _FakeCollection()
        self.alerts = _FakeCollection()


async def test_run_deep_dive_llm_with_citation_verifier_and_deterministic_fallback(tmp_path):
    db = _FakeDB()
    watch = WatchDoc(
        id="w1",
        slug="finance",
        name="Personal Finance",
        markets=["us"],
        keywords=WatchKeywords(en=["expense tracker"]),
    )
    db.watches.docs.append(watch.model_dump(by_alias=True))
    db.items.docs.extend(
        [
            ItemDoc(
                id="rev1",
                platform="app_store",
                platform_item_id="rev1",
                kind="review",
                url="https://apps.apple.com/rev1",
                text="Too many ads and expensive subscription paywall, I would pay for a one-time purchase!",
                lang="en",
                market="us",
                author_hash="u1",
                published_at=datetime(2026, 12, 9, tzinfo=timezone.utc),
                engagement={"rating": 1},
                watch_ids=["w1"],
                content_hash="h1",
            ).model_dump(by_alias=True),
            ItemDoc(
                id="hn1",
                platform="hackernews",
                platform_item_id="hn1",
                kind="comment",
                url="https://news.ycombinator.com/item?id=1",
                text="Every tracker app puts basic export behind an overpriced monthly subscription.",
                lang="en",
                market="us",
                author_hash="u2",
                published_at=datetime(2026, 12, 9, tzinfo=timezone.utc),
                engagement={"likes": 12},
                watch_ids=["w1"],
                content_hash="h2",
            ).model_dump(by_alias=True),
        ]
    )

    async def fake_llm(settings, messages, budget, **kwargs):
        return {
            "executive_summary": "Users hate recurring paywalls for basic personal finance tools.",
            "mvp_scope": ["One-time payment unlock", "Zero ads", "Instant CSV export"],
            "citations": [
                {"item_id": "rev1", "quote": "expensive subscription paywall, I would pay for a one-time purchase"},
                {"item_id": "rev1", "quote": "FABRICATED QUOTE SHOULD BE DROPPED"},
            ],
        }

    out_file = tmp_path / "deep-dive.md"
    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test")
    res = await run_deep_dive(
        settings,
        db,  # type: ignore[arg-type]
        watch_slug="finance",
        cluster_slug="paywall-ads-pricing",
        use_llm=True,
        output_path=out_file,
        llm_fn=fake_llm,
    )
    assert res.mode == "llm_verified"
    assert len(res.citation_audit.verified_citations) == 1
    assert res.citation_audit.dropped_count == 1
    assert out_file.exists()
    assert "FABRICATED QUOTE" not in res.markdown
    assert "https://apps.apple.com/rev1" in res.markdown
    assert len(db.deep_dives.docs) == 1


async def test_mcp_server_read_only_service_and_tool_registration():
    db = _FakeDB()
    db.watches.docs.append(
        WatchDoc(
            id="w1",
            slug="warranty-vault",
            name="Warranty Vault",
            markets=["vn", "us"],
            sources=["app_store", "web"],
            active=True,
        ).model_dump(by_alias=True)
    )
    db.items.docs.append(
        ItemDoc(
            id="it1",
            platform="app_store",
            platform_item_id="it1",
            kind="review",
            url="https://apps.apple.com/it1",
            title="Lost receipts",
            text="Lost all my warranty receipts after phone upgrade!",
            lang="en",
            market="us",
            engagement={"rating": 1},
            watch_ids=["w1"],
            content_hash="h1",
            published_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
        ).model_dump(by_alias=True)
    )
    db.pain_clusters.docs.append(
        PersistentClusterDoc(
            id="c1",
            watch_slug="warranty-vault",
            cluster_slug="sync-backup-data-loss",
            title="Sync & Data Loss",
            latest_score=74.5,
            latest_verdict="BUILD",
            weeks_active=3,
            trend_status="rising",
            growth_pct=35.0,
            total_mentions=24,
            unique_authors=18,
            platforms=["app_store", "google_play"],
            markets=["vn", "us"],
        ).model_dump(by_alias=True)
    )
    db.cluster_metrics.docs.append(
        ClusterMetricDoc(
            id="m1",
            watch_slug="warranty-vault",
            cluster_slug="sync-backup-data-loss",
            week="2026-W50",
            mentions=10,
            unique_authors=8,
            platforms_count=2,
            avg_severity=4.5,
            wtp_explicit_count=2,
            score=74.5,
        ).model_dump(by_alias=True)
    )
    db.discovery_reports.docs.append(
        {
            "watch_slug": "warranty-vault",
            "generated_at": datetime(2026, 12, 10, tzinfo=timezone.utc),
            "extraction_mode": "llm_batch",
            "total_items": 100,
            "pain_signal_count": 40,
            "opportunity_count": 5,
            "markdown": "# Discovery Report",
        }
    )
    db.quota_usage.docs.append(
        QuotaUsageDoc(
            id="q1", connector="youtube", period="2026-12-16", units_used=500, calls=5
        ).model_dump(by_alias=True)
    )
    db.alerts.docs.append(
        AlertDoc(
            id="a1",
            alert_key="k1",
            kind="opportunity_build",
            severity="high",
            watch_slug="warranty-vault",
            title="BUILD opp",
            message="Score 74.5",
        ).model_dump(by_alias=True)
    )

    svc = ResearchMCPService(db, Settings(_env_file=None))  # type: ignore[arg-type]
    watches = await svc.list_watches()
    assert len(watches) == 1 and watches[0]["slug"] == "warranty-vault"

    summary = await svc.get_watch_summary("warranty-vault")
    assert summary["total_items"] == 1
    assert summary["items_by_platform"]["app_store"] == 1
    assert len(summary["top_clusters"]) == 1

    opps = await svc.list_opportunities("warranty-vault", min_score=70.0)
    assert len(opps) == 1 and opps[0]["verdict"] == "BUILD"

    detail = await svc.get_opportunity_detail("warranty-vault", "sync-backup-data-loss")
    assert detail["cluster"]["weeks_active"] == 3
    assert len(detail["weekly_metrics"]) == 1

    found = await svc.search_corpus_items("warranty-vault", query="warranty")
    assert len(found) == 1 and found[0]["item_id"] == "it1"

    rep = await svc.get_latest_report("warranty-vault")
    assert rep["markdown"] == "# Discovery Report"

    quota = await svc.get_quota_status()
    assert len(quota["active_alerts"]) == 1

    # Verify FastMCP registers all 10 read-only tools
    server = build_mcp_server(db=db, settings=Settings(_env_file=None))  # type: ignore[arg-type]
    tools = await server.list_tools()
    tool_names = {t.name for t in tools}
    assert tool_names == {
        "list_watches",
        "get_watch_summary",
        "list_opportunities",
        "get_opportunity_detail",
        "search_corpus_items",
        "get_latest_report",
        "get_quota_status",
        "export_viral_hook_bank",
        "export_seo_brief",
        "list_portfolio_health",
        "get_operating_guide",
    }
