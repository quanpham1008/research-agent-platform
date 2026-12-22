"""Run small pieces of the dashboard's own JS under node to pin behaviour that browser checks found."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parent.parent / "app" / "ui_templates" / "dashboard.html").read_text(encoding="utf-8")
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _fn(name: str) -> str:
    m = re.search(rf"\n    function {name}\(.*?\n    }}\n", HTML, re.S)
    assert m, name
    return m.group(0)


def test_alerts_without_a_watch_are_always_in_scope():
    script = _fn("scopedAlerts") + """
const state = { alertScope: 'watch', selectedSlug: 'personal-finance', alerts: [
  { kind: 'quota_warning', watch_slug: null }, { kind: 'connector_paused' },
  { kind: 'opportunity_build', watch_slug: 'personal-finance' }, { kind: 'opportunity_build', watch_slug: 'other' } ] };
console.log(JSON.stringify(scopedAlerts().map(a => a.kind)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["quota_warning", "connector_paused", "opportunity_build"]
