"""Live smoke tests for Wave-1 connectors (skipped by default; run with pytest -m live)."""

from __future__ import annotations

import pytest

from app.config.settings import get_settings
from connectors.base import Query
from connectors.registry import build_default_registry


@pytest.mark.live
@pytest.mark.parametrize(
    ("name", "market", "lang", "text"),
    [
        ("app_store", "vn", "vi", "quản lý chi tiêu"),
        ("google_play", "us", "en", "expense tracker"),
        ("hackernews", "us", "en", "invoicing"),
        ("github", "us", "en", "expense tracker"),
        ("youtube", "us", "en", "budget app"),
        ("web", "vn", "vi", "app quản lý chi tiêu"),
        ("v2ex", "cn", "zh", "记账"),
        ("rss", "us", "en", "https://hnrss.org/frontpage"),
    ],
)
async def test_live_connector_smoke(name: str, market: str, lang: str, text: str):
    settings = get_settings()
    reg = build_default_registry(settings)
    conn = reg.get(name)
    if conn is None:
        pytest.skip(f"Connector {name} not configured in .env")
    res = await conn.collect(
        Query(watch_id="live-smoke", text=text, lang=lang, market=market, limit=3),  # type: ignore[arg-type]
        budget=120,
    )
    assert res.error is None, f"{name} returned error: {res.error}"
    assert len(res.items) >= 1, f"{name} returned 0 items"
