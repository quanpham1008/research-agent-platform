"""CLI entrypoint: python -m jobs collect [--watch <slug>] | python -m jobs analyze."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from analysis.pipeline import run_discovery_analysis
from app.config.settings import get_settings
from collection.collect import run_collect
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import JobRunDoc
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
        "analyze", help="Analyze collected items, verify Google Trends, and generate discovery report"
    )
    p_analyze.add_argument("--watch", default=None, help="Optional single watch slug (default: all active)")
    p_analyze.add_argument("--output", default=None, help="Optional Markdown output path")
    p_analyze.add_argument("--no-trends", action="store_true", help="Skip external Google Trends calls")
    return parser


async def run_analyze_stub() -> JobRunDoc:
    settings = get_settings()
    db = get_db(settings)
    await ensure_indexes(db)
    repo = CorpusRepository(db)
    doc = JobRunDoc(job="analyze", status="running")
    job_id = await repo.create_job_run(doc)
    await repo.finish_job_run(job_id, status="done", stats={})
    doc.id = job_id
    doc.status = "done"
    logger.info("Analyze job stub completed (Part 2 not yet implemented)")
    return doc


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
