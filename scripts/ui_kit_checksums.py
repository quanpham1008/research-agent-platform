"""Print or rewrite the ui-kit checksum block in DESIGN.md (research-agent-platform is the source of truth)."""

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "app" / "static" / "ui-kit"
FILES = ("tokens.css", "components.css", "guide-drawer.js")
START, END = "<!-- ui-kit-checksums:start -->", "<!-- ui-kit-checksums:end -->"


def block() -> str:
    lines = [f"- `{n}` sha256 `{hashlib.sha256((KIT / n).read_bytes()).hexdigest()}`" for n in FILES]
    return "\n".join([START, *lines, END])


def cache_bust() -> None:
    # Cache-bust the dashboard's links to the kit so browsers fetch the new files after a deploy.
    for page in (ROOT / "app" / "ui_templates").glob("*.html"):
        html = page.read_text(encoding="utf-8")
        for n in FILES:
            digest = hashlib.sha256((KIT / n).read_bytes()).hexdigest()[:8]
            html = re.sub(rf"/static/ui-kit/{re.escape(n)}(?:\?v=[0-9a-f]+)*", f"/static/ui-kit/{n}?v={digest}", html)
        page.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    if "--cache-bust" in sys.argv:
        cache_bust()
    if "--write" in sys.argv:
        if not (ROOT / ".ui-kit-source").exists():
            sys.exit(
                "Refusing --write: this repo holds a synced copy of the ui-kit. Change the kit in "
                "research-agent-platform, then run scripts/sync-ui-kit.sh here."
            )
        design = ROOT / "DESIGN.md"
        text = design.read_text(encoding="utf-8")
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), block(), text, flags=re.S)
        design.write_text(text, encoding="utf-8")
        cache_bust()
    print(block())
