"""CLI entrypoint: python -m jobs collect [--watch <slug>] | python -m jobs analyze."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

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

    sub.add_parser("analyze", help="Part 1 no-op stub (implemented in Part 2)")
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
            await run_analyze_stub()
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
