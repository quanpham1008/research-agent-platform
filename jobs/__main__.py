"""CLI entrypoint: python -m jobs collect | analyze | deep-dive | scout | cleanup | alerts."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from analysis.deep_dive import run_deep_dive
from analysis.niche_scout import scout_best_niche, scout_underserved_niches
from analysis.pipeline import run_discovery_analysis
from analysis.retention import run_retention_cleanup
from app.config.settings import get_settings
from collection.alerts import evaluate_and_dispatch_alerts
from collection.collect import run_collect
from persistence.corpus_repository import CorpusRepository
from persistence.mongo import close_client, ensure_indexes, get_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m jobs")
    sub = parser.add_subparsers(dest="command", required=True)

    p_collect = sub.add_parser("collect", help="Run collection across active watches")
    p_collect.add_argument("--watch", default=None, help="Optional single watch slug")

    p_analyze = sub.add_parser(
        "analyze",
        help="Analyze collected items (LLM/heuristic), track weekly clusters, verify Trends, and emit report",
    )
    p_analyze.add_argument(
        "--watch", default=None, help="Optional single watch slug (default: all active)"
    )
    p_analyze.add_argument("--output", default=None, help="Optional Markdown output path")
    p_analyze.add_argument(
        "--no-trends", action="store_true", help="Skip external Google Trends calls"
    )
    p_analyze.add_argument(
        "--no-llm", action="store_true", help="Skip LLM batch extraction (heuristic only)"
    )
    p_analyze.add_argument(
        "--no-alerts", action="store_true", help="Skip post-analysis alert evaluation"
    )

    p_deep = sub.add_parser(
        "deep-dive",
        help="Run headless deep-dive opportunity memo with deterministic citation verifier",
    )
    p_deep.add_argument("--watch", required=True, help="Target watch slug")
    p_deep.add_argument(
        "--cluster", default=None, help="Target cluster slug (default: top scored cluster)"
    )
    p_deep.add_argument("--output", default=None, help="Optional Markdown output path")
    p_deep.add_argument("--no-llm", action="store_true", help="Deterministic mode only")
    p_deep.add_argument(
        "--with-trends", action="store_true", help="Also verify Google Trends for this cluster"
    )

    p_scout = sub.add_parser(
        "scout", help="Probe candidate app niches and rank by dissatisfaction + trends"
    )
    p_scout.add_argument(
        "--mode",
        choices=("broad", "blue-ocean"),
        default="blue-ocean",
        help="Scout mode: broad top-5 categories or blue-ocean underserved micro-niches",
    )

    p_cleanup = sub.add_parser(
        "cleanup", help="Scrub expired raw text from corpus items older than retention window"
    )
    p_cleanup.add_argument(
        "--retention-days",
        type=int,
        default=None,
        help="Override RAW_TEXT_RETENTION_DAYS (default 180)",
    )

    p_alerts = sub.add_parser(
        "alerts", help="Evaluate and dispatch opportunity / connector / quota alerts"
    )
    p_alerts.add_argument("--watch", default=None, help="Optional single watch slug")

    return parser


async def _dispatch(args: argparse.Namespace) -> int:
    settings = get_settings()
    try:
        if args.command == "collect":
            db = get_db(settings)
            await ensure_indexes(db)
            job = await run_collect(settings, db, watch_slug=args.watch)
            logger.info(
                "Collect finished: status=%s stats=%s error=%s",
                job.status,
                {k: v.model_dump() for k, v in job.stats.items()},
                job.error,
            )
            return 0 if job.status in ("done", "partial") else 1

        if args.command == "analyze":
            db = get_db(settings)
            await ensure_indexes(db)
            repo = CorpusRepository(db)
            if args.watch:
                slugs = [args.watch]
            else:
                slugs = [w.slug for w in await repo.list_watches(active_only=True)]
            if not slugs:
                logger.warning("No active watches found for analyze")
                return 0
            for slug in slugs:
                out_path = args.output or f"reports/discovery-{slug}.md"
                res = await run_discovery_analysis(
                    settings,
                    db,
                    watch_slug=slug,
                    run_trends=not args.no_trends,
                    use_llm=not args.no_llm,
                    output_path=out_path,
                )
                logger.info(
                    "Analyze finished for %s: items=%d pains=%d opps=%d report=%s",
                    slug,
                    res.total_items,
                    res.pain_signal_count,
                    len(res.opportunities),
                    res.output_path,
                )
            if not args.no_alerts:
                dispatched = await evaluate_and_dispatch_alerts(
                    settings, db, watch_slug=args.watch
                )
                logger.info("Post-analyze alerts dispatched: %d", len(dispatched))
            return 0

        if args.command == "deep-dive":
            db = get_db(settings)
            await ensure_indexes(db)
            out_path = args.output or (
                f"reports/deep-dive-{args.watch}-{args.cluster or 'top'}.md"
            )
            res = await run_deep_dive(
                settings,
                db,
                watch_slug=args.watch,
                cluster_slug=args.cluster,
                use_llm=not args.no_llm,
                run_trends=args.with_trends,
                output_path=out_path,
            )
            logger.info(
                "Deep-dive finished: watch=%s cluster=%s mode=%s citations=%d dropped=%d report=%s",
                res.watch_slug,
                res.cluster_slug,
                res.mode,
                len(res.citation_audit.verified_citations),
                res.citation_audit.dropped_count,
                res.output_path,
            )
            return 0

        if args.command == "scout":
            if args.mode == "broad":
                scores = await scout_best_niche(settings)
                for rank, s in enumerate(scores, start=1):
                    logger.info(
                        "#%d %s (%s) score=%.1f apps=%d dissat=%.1f%%",
                        rank,
                        s.niche.slug,
                        s.niche.name,
                        s.scout_score,
                        s.apps_found,
                        s.dissatisfaction_pct,
                    )
            else:
                scores = await scout_underserved_niches(settings)
                for rank, s in enumerate(scores, start=1):
                    logger.info(
                        "#%d %s (%s) blue_ocean=%.1f apps=%d max_ratings=%d dissat=%.1f%%",
                        rank,
                        s.niche.slug,
                        s.niche.name,
                        s.blue_ocean_score,
                        s.apps_found,
                        s.max_app_ratings,
                        s.dissatisfaction_pct,
                    )
            return 0

        if args.command == "cleanup":
            db = get_db(settings)
            await ensure_indexes(db)
            scrubbed, _ = await run_retention_cleanup(
                settings, db, older_than_days=args.retention_days
            )
            logger.info("Cleanup finished: scrubbed=%d", scrubbed)
            return 0

        if args.command == "alerts":
            db = get_db(settings)
            await ensure_indexes(db)
            alerts = await evaluate_and_dispatch_alerts(
                settings, db, watch_slug=args.watch
            )
            logger.info("Alert evaluation finished: created=%d", len(alerts))
            return 0

        return 2
    finally:
        await close_client()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return asyncio.run(_dispatch(args))


if __name__ == "__main__":
    sys.exit(main())
