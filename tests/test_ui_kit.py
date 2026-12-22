"""ui-kit: served statically, accessible contrast, checksums recorded in DESIGN.md."""

import hashlib
import re
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "app" / "static" / "ui-kit"
FILES = ("tokens.css", "components.css", "guide-drawer.js")


def _vars(css: str) -> dict[str, str]:
    return {m.group(1): m.group(2).lower() for m in re.finditer(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", css)}


def _lum(hex_: str) -> float:
    rgb = [int(hex_[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _ratio(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


PAIRS = [
    ("--ink", "--bg"), ("--ink", "--surface"), ("--ink", "--surface-subtle"),
    ("--ink-muted", "--bg"), ("--ink-muted", "--surface"), ("--ink-muted", "--surface-subtle"),
    ("--accent-fg", "--accent"), ("--accent-ink", "--bg"), ("--accent-ink", "--surface"),
    ("--ok", "--ok-soft"), ("--warn", "--warn-soft"), ("--danger", "--danger-soft"), ("--info", "--info-soft"),
]


def test_kit_files_are_served():
    from app.main import app

    client = TestClient(app)
    for name in FILES:
        r = client.get(f"/static/ui-kit/{name}")
        assert r.status_code == 200, name
    assert "text/css" in client.get("/static/ui-kit/tokens.css").headers["content-type"]


def test_token_pairs_meet_wcag_aa():
    v = _vars((KIT / "tokens.css").read_text(encoding="utf-8"))
    failures = [f"{fg} on {bg}: {_ratio(v[fg], v[bg]):.2f}" for fg, bg in PAIRS if _ratio(v[fg], v[bg]) < 4.5]
    assert failures == []


def test_no_banned_purple_palette():
    css = (KIT / "tokens.css").read_text(encoding="utf-8").lower()
    for banned in ("#6366f1", "#8b5cf6", "#7c3aed", "#4f46e5", "indigo", "violet"):
        assert banned not in css


def test_design_md_checksums_match():
    recorded = dict(re.findall(r"- `([a-z.-]+)` sha256 `([0-9a-f]{64})`", (ROOT / "DESIGN.md").read_text(encoding="utf-8")))
    actual = {n: hashlib.sha256((KIT / n).read_bytes()).hexdigest() for n in FILES}
    assert recorded == actual, "ui-kit changed: edit it in research-agent-platform and run `python scripts/ui_kit_checksums.py --write` there; in other repos run scripts/sync-ui-kit.sh"


def test_dashboard_busts_cache_with_kit_checksum():
    html = (ROOT / "app" / "ui_templates" / "dashboard.html").read_text(encoding="utf-8")
    for name in FILES:
        digest = hashlib.sha256((KIT / name).read_bytes()).hexdigest()[:8]
        assert f"/static/ui-kit/{name}?v={digest}" in html, f"{name}: run `python scripts/ui_kit_checksums.py --cache-bust`"


def test_checksum_write_refuses_outside_source_of_truth(tmp_path):
    import shutil
    import subprocess
    import sys

    for rel in ("scripts/ui_kit_checksums.py", "DESIGN.md", *[f"app/static/ui-kit/{n}" for n in FILES]):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    (tmp_path / "app" / "ui_templates").mkdir(parents=True)
    r = subprocess.run([sys.executable, str(tmp_path / "scripts/ui_kit_checksums.py"), "--write"], capture_output=True, text=True)
    assert r.returncode != 0 and "sync-ui-kit" in r.stderr


def test_cache_busting_is_idempotent():
    html = (ROOT / "app" / "ui_templates" / "dashboard.html").read_text(encoding="utf-8")
    assert not re.search(r"\?v=[0-9a-f]+\?v=", html), "duplicated ?v= query on ui-kit links"
