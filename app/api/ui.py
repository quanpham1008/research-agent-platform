"""Web UI routes serving the human-in-the-loop review and discovery dashboard."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, RedirectResponse

router = APIRouter(tags=["ui"])

_TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "ui_templates" / "dashboard.html"


@router.get("/", include_in_schema=False)
async def root_redirect() -> RedirectResponse:
    return RedirectResponse(url="/ui")


@router.get("/ui", response_class=HTMLResponse)
async def review_dashboard() -> HTMLResponse:
    html = _TEMPLATE_PATH.read_text(encoding="utf-8")
    return HTMLResponse(content=html)
