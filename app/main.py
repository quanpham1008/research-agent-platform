"""FastAPI entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.governance import router as governance_router
from app.api.guides import router as guides_router
from app.api.jobs import router as jobs_router
from app.api.reviews import router as reviews_router
from app.api.routes import router
from app.api.ui import router as ui_router
from app.api.watches import router as watches_router
from app.config.settings import get_settings
from app.security.cf_access import CloudflareAccessMiddleware
from persistence.mongo import close_client, ensure_indexes, get_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    try:
        await ensure_indexes(get_db(settings))
        logger.info("MongoDB indexes ensured")
    except Exception as e:
        logger.warning("Could not ensure indexes (is MongoDB up?): %s", e)
    yield
    await close_client()


app = FastAPI(title="Research Agent Platform", lifespan=lifespan)
app.add_middleware(
    CloudflareAccessMiddleware,
    team_domain=get_settings().cf_access_team_domain,
    audience=get_settings().cf_access_aud,
)
app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "static"), name="static")
app.include_router(ui_router)
app.include_router(router)
app.include_router(watches_router)
app.include_router(jobs_router)
app.include_router(reviews_router)
app.include_router(governance_router)
app.include_router(guides_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
