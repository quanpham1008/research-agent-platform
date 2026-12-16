"""Part 3: Read-only MCP server for coding agents to query watches, opportunities, quotes, and reports."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config.settings import Settings, get_settings
from collection.quota import period_key
from persistence.corpus_repository import CorpusRepository
from persistence.models.documents import utcnow
from persistence.mongo import get_db


class ResearchMCPService:
    """Strictly read-only service layer backing the MCP tools."""

    def __init__(self, db: AsyncIOMotorDatabase, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.repo = CorpusRepository(db)

    async def list_watches(self, *, active_only: bool = True) -> list[dict[str, Any]]:
        watches = await self.repo.list_watches(active_only=active_only)
        return [
            {
                "slug": w.slug,
                "name": w.name,
                "description": w.description,
                "markets": list(w.markets),
                "sources": list(w.sources),
                "active": w.active,
                "keywords_expanded": w.keywords_expanded,
            }
            for w in watches
        ]

    async def get_watch_summary(self, slug: str) -> dict[str, Any]:
        watch = await self.repo.get_watch_by_slug(slug)
        if watch is None:
            return {"error": f"Watch not found: {slug}"}
        watch_keys = [k for k in (watch.id, watch.slug) if k]
        total_items = await self.db.items.count_documents({"watch_ids": {"$in": watch_keys}})
        platform_counts: dict[str, int] = {}
        async for row in self.db.items.aggregate(
            [
                {"$match": {"watch_ids": {"$in": watch_keys}}},
                {"$group": {"_id": "$platform", "count": {"$sum": 1}}},
            ]
        ):
            platform_counts[str(row["_id"])] = int(row["count"])

        clusters = await self.repo.list_persistent_clusters(slug, limit=5)
        latest_report = await self.db.discovery_reports.find_one(
            {"watch_slug": slug},
            projection={"markdown": 0},
            sort=[("generated_at", -1)],
        )
        return {
            "slug": watch.slug,
            "name": watch.name,
            "description": watch.description,
            "markets": list(watch.markets),
            "total_items": total_items,
            "items_by_platform": platform_counts,
            "top_clusters": [
                {
                    "cluster_slug": c.cluster_slug,
                    "title": c.title,
                    "score": c.latest_score,
                    "verdict": c.latest_verdict,
                    "weeks_active": c.weeks_active,
                    "trend_status": c.trend_status,
                }
                for c in clusters
            ],
            "latest_report_at": (
                latest_report["generated_at"].isoformat()
                if latest_report and latest_report.get("generated_at")
                else None
            ),
        }

    async def list_opportunities(
        self, watch_slug: str, *, min_score: float = 0.0, limit: int = 10
    ) -> list[dict[str, Any]]:
        clusters = await self.repo.list_persistent_clusters(
            watch_slug, min_score=min_score, limit=max(1, min(limit, 50))
        )
        return [
            {
                "cluster_slug": c.cluster_slug,
                "title": c.title,
                "description": c.description,
                "score": c.latest_score,
                "verdict": c.latest_verdict,
                "total_mentions": c.total_mentions,
                "unique_authors": c.unique_authors,
                "platforms": list(c.platforms),
                "markets": list(c.markets),
                "weeks_active": c.weeks_active,
                "growth_pct": c.growth_pct,
                "trend_status": c.trend_status,
            }
            for c in clusters
        ]

    async def get_opportunity_detail(
        self, watch_slug: str, cluster_slug: str
    ) -> dict[str, Any]:
        cluster = await self.repo.get_persistent_cluster(watch_slug, cluster_slug)
        if cluster is None:
            return {"error": f"Cluster '{cluster_slug}' not found for watch '{watch_slug}'"}
        metrics = await self.repo.list_cluster_metrics(watch_slug, cluster_slug, limit=26)
        latest_deep_dive = await self.db.deep_dives.find_one(
            {"watch_slug": watch_slug, "cluster_slug": cluster_slug},
            sort=[("generated_at", -1)],
        )
        return {
            "watch_slug": watch_slug,
            "cluster": {
                "cluster_slug": cluster.cluster_slug,
                "title": cluster.title,
                "description": cluster.description,
                "score": cluster.latest_score,
                "verdict": cluster.latest_verdict,
                "weeks_active": cluster.weeks_active,
                "growth_pct": cluster.growth_pct,
                "trend_status": cluster.trend_status,
                "platforms": list(cluster.platforms),
                "markets": list(cluster.markets),
                "unique_authors": cluster.unique_authors,
                "total_mentions": cluster.total_mentions,
            },
            "weekly_metrics": [
                {
                    "week": m.week,
                    "mentions": m.mentions,
                    "unique_authors": m.unique_authors,
                    "platforms_count": m.platforms_count,
                    "avg_severity": m.avg_severity,
                    "wtp_explicit_count": m.wtp_explicit_count,
                    "score": m.score,
                }
                for m in metrics
            ],
            "latest_deep_dive_markdown": (
                latest_deep_dive.get("markdown") if latest_deep_dive else None
            ),
        }

    async def search_corpus_items(
        self,
        watch_slug: str,
        *,
        query: str = "",
        platform: str | None = None,
        market: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        watch = await self.repo.get_watch_by_slug(watch_slug)
        watch_keys = [k for k in (watch.id, watch.slug) if k] if watch else [watch_slug]
        items = await self.repo.search_items(
            watch_keys=watch_keys,
            query=query or None,
            platform=platform,
            market=market,
            limit=max(1, min(limit, 50)),
        )
        return [
            {
                "item_id": it.id or it.platform_item_id,
                "platform": it.platform,
                "market": it.market,
                "lang": it.lang,
                "kind": it.kind,
                "title": it.title,
                "text": it.text[:500],
                "url": it.url,
                "rating": it.engagement.get("rating"),
                "published_at": it.published_at.isoformat() if it.published_at else None,
            }
            for it in items
        ]

    async def get_latest_report(self, watch_slug: str) -> dict[str, Any]:
        doc = await self.db.discovery_reports.find_one(
            {"watch_slug": watch_slug}, sort=[("generated_at", -1)]
        )
        if not doc:
            return {"error": f"No discovery report found for watch '{watch_slug}'"}
        return {
            "watch_slug": watch_slug,
            "generated_at": (
                doc["generated_at"].isoformat() if doc.get("generated_at") else None
            ),
            "extraction_mode": doc.get("extraction_mode"),
            "total_items": doc.get("total_items", 0),
            "pain_signal_count": doc.get("pain_signal_count", 0),
            "opportunity_count": doc.get("opportunity_count", 0),
            "markdown": doc.get("markdown", ""),
        }

    async def get_quota_status(self) -> dict[str, Any]:
        now = utcnow()
        periods = [p for p in (period_key("day", now), period_key("month", now)) if p]
        quotas = await self.repo.list_quota_usage(periods)
        alerts = await self.repo.list_alerts(unacknowledged_only=True, limit=10)
        return {
            "periods": periods,
            "quota_usage": [
                {
                    "connector": q.connector,
                    "period": q.period,
                    "units_used": q.units_used,
                    "calls": q.calls,
                    "exhausted": q.exhausted,
                }
                for q in quotas
            ],
            "active_alerts": [
                {
                    "kind": a.kind,
                    "severity": a.severity,
                    "watch_slug": a.watch_slug,
                    "title": a.title,
                    "message": a.message,
                }
                for a in alerts
            ],
        }


def build_mcp_server(
    db: AsyncIOMotorDatabase | None = None,
    settings: Settings | None = None,
) -> FastMCP:
    """Create the read-only FastMCP server wired to ResearchMCPService."""
    mcp = FastMCP("research-agent-platform")

    def _service() -> ResearchMCPService:
        s = settings or get_settings()
        target_db = db if db is not None else get_db(s)
        return ResearchMCPService(target_db, s)

    @mcp.tool()
    async def list_watches(active_only: bool = True) -> list[dict[str, Any]]:
        """List configured social-listening watches (read-only)."""
        return await _service().list_watches(active_only=active_only)

    @mcp.tool()
    async def get_watch_summary(slug: str) -> dict[str, Any]:
        """Get corpus stats, platform breakdown, and top opportunities for a watch."""
        return await _service().get_watch_summary(slug)

    @mcp.tool()
    async def list_opportunities(
        watch_slug: str, min_score: float = 0.0, limit: int = 10
    ) -> list[dict[str, Any]]:
        """List ranked persistent pain-point opportunities for a watch."""
        return await _service().list_opportunities(
            watch_slug, min_score=min_score, limit=limit
        )

    @mcp.tool()
    async def get_opportunity_detail(watch_slug: str, cluster_slug: str) -> dict[str, Any]:
        """Get detailed cluster metrics over weeks and latest deep-dive memo."""
        return await _service().get_opportunity_detail(watch_slug, cluster_slug)

    @mcp.tool()
    async def search_corpus_items(
        watch_slug: str,
        query: str = "",
        platform: str | None = None,
        market: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Search anonymized corpus items (reviews, comments, posts) with source URLs."""
        return await _service().search_corpus_items(
            watch_slug, query=query, platform=platform, market=market, limit=limit
        )

    @mcp.tool()
    async def get_latest_report(watch_slug: str) -> dict[str, Any]:
        """Fetch the latest Markdown discovery report for a watch."""
        return await _service().get_latest_report(watch_slug)

    @mcp.tool()
    async def get_quota_status() -> dict[str, Any]:
        """Inspect current day/month connector quota usage and active alerts."""
        return await _service().get_quota_status()

    return mcp
