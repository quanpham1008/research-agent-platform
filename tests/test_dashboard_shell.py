"""Dashboard shell contract: ui-kit loaded, one screen + guide button per guide, no unsafe inline handlers."""

import re
from pathlib import Path

from app.guides import load_guides

HTML = (Path(__file__).resolve().parent.parent / "app" / "ui_templates" / "dashboard.html").read_text(encoding="utf-8")


def test_loads_ui_kit():
    for asset in ("/static/ui-kit/tokens.css", "/static/ui-kit/components.css", "/static/ui-kit/guide-drawer.js"):
        assert asset in HTML


def test_every_screen_has_nav_section_and_guide_button():
    ids = set(load_guides())
    assert set(re.findall(r'data-screen="([a-z-]+)"', HTML)) == ids
    assert set(re.findall(r'id="screen-([a-z-]+)"', HTML)) == ids
    assert set(re.findall(r'data-action="open-guide" data-guide="([a-z-]+)"', HTML)) == ids
    assert set(re.findall(r'data-guide-summary="([a-z-]+)"', HTML)) == ids


def test_single_watch_selector_and_no_legacy_sidebar():
    assert HTML.count('id="watch-select"') == 1
    assert 'id="watch-list"' not in HTML


def test_no_inline_handlers_with_interpolation():
    assert not re.search(r'onclick="[^"]*\$\{', HTML)


def test_no_inline_onclick_anywhere():
    assert not re.search(r"\bonclick\s*=", HTML, re.IGNORECASE)


def test_three_stage_nav_and_accessible_modals():
    assert "Khám phá" in HTML and "Phân tích" in HTML and "Kiểm chứng" in HTML
    assert 'type="module"' in HTML and "/static/dashboard/main.js" in HTML
    assert HTML.count('role="dialog"') >= 5
    assert HTML.count('aria-modal="true"') >= 5
