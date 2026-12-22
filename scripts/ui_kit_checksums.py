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


if __name__ == "__main__":
    if "--write" in sys.argv:
        design = ROOT / "DESIGN.md"
        text = design.read_text(encoding="utf-8")
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), block(), text, flags=re.S)
        design.write_text(text, encoding="utf-8")
    print(block())
