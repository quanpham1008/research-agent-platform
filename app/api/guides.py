"""Operating guides API: the same content the dashboard drawer shows, for humans and agents."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.guides import get_guides

router = APIRouter(prefix="/api/guides", tags=["guides"])


@router.get("")
async def list_guides() -> list[dict[str, Any]]:
    return [g.summary_dict() for g in sorted(get_guides().values(), key=lambda g: g.order)]


@router.get("/{guide_id}")
async def get_guide(guide_id: str) -> dict[str, Any]:
    guide = get_guides().get(guide_id)
    if guide is None:
        raise HTTPException(status_code=404, detail=f"Unknown guide {guide_id!r}. Valid: {sorted(get_guides())}")
    return guide.detail_dict()
