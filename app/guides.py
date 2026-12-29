"""Operating guides: one Markdown file per dashboard screen, read by humans (drawer) and agents (API/MCP)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from markdown_it import MarkdownIt

GUIDES_DIR = Path(__file__).resolve().parent / "guides"
REQUIRED_FIELDS = ("id", "title", "summary", "order")
REQUIRED_SECTIONS = ("Màn này để làm gì", "Quy trình", "Ý nghĩa số liệu", "Chi phí & rủi ro", "Dành cho agent")
MAX_SUMMARY = 140

_FRONT = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.S)
_HEADING = re.compile(r"^## (.+?)\s*$", re.M)
_AGENT_LINE = re.compile(r"^- `(GET|POST|PUT|PATCH|DELETE) (/[^`\s]*)`", re.M)
# html=False: any raw HTML in a guide is escaped, so guides can never inject markup into the dashboard.
_MD = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
# Reports embed scraped third-party text: no images (no remote loads from the operator's browser) and hardened links.
_MD_UNTRUSTED = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"]).disable("image")


def _hardened_link_open(self, tokens, idx, options, env):
    tokens[idx].attrSet("rel", "noopener noreferrer nofollow")
    tokens[idx].attrSet("target", "_blank")
    return self.renderToken(tokens, idx, options, env)


_MD_UNTRUSTED.add_render_rule("link_open", _hardened_link_open)


class GuideError(ValueError):
    pass


@dataclass(frozen=True)
class Guide:
    id: str
    title: str
    summary: str
    order: int
    markdown: str

    @property
    def html(self) -> str:
        return render_html(self.markdown)

    def summary_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "summary": self.summary, "order": self.order}

    def detail_dict(self) -> dict[str, Any]:
        return {**self.summary_dict(), "markdown": self.markdown, "html": self.html}


def render_html(markdown: str) -> str:
    return _MD.render(markdown)


@lru_cache(maxsize=32)
def render_untrusted_html(markdown: str) -> str:
    """Render markdown that contains scraped/third-party text (e.g. discovery reports)."""
    return _MD_UNTRUSTED.render(markdown)


def agent_endpoints(markdown: str) -> list[tuple[str, str]]:
    _, _, section = markdown.partition("## Dành cho agent")
    return _AGENT_LINE.findall(section)


def parse_guide(text: str, source: str) -> Guide:
    m = _FRONT.match(text.replace("\r\n", "\n"))
    if not m:
        raise GuideError(f"{source}: missing YAML front matter (--- ... ---)")
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise GuideError(f"{source}: invalid YAML front matter (quote values that contain ': '): {e}") from e
    if not isinstance(meta, dict):
        raise GuideError(f"{source}: front matter must be a mapping")
    missing = [f for f in REQUIRED_FIELDS if f not in meta]
    if missing:
        raise GuideError(f"{source}: missing front matter fields {missing}")
    summary = str(meta["summary"]).strip()
    if len(summary) > MAX_SUMMARY:
        raise GuideError(f"{source}: summary is {len(summary)} chars (max {MAX_SUMMARY})")
    body = m.group(2).strip() + "\n"
    headings = tuple(_HEADING.findall(body))
    if headings != REQUIRED_SECTIONS:
        raise GuideError(f"{source}: sections must be exactly {list(REQUIRED_SECTIONS)}, got {list(headings)}")
    if not agent_endpoints(body):
        raise GuideError(f"{source}: 'Dành cho agent' needs at least one line like - `GET /api/...` — purpose")
    return Guide(id=str(meta["id"]), title=str(meta["title"]), summary=summary, order=int(meta["order"]), markdown=body)


def load_guides(directory: Path = GUIDES_DIR) -> dict[str, Guide]:
    guides: dict[str, Guide] = {}
    for path in sorted(directory.glob("*.md")):
        guide = parse_guide(path.read_text(encoding="utf-8"), path.name)
        if guide.id != path.stem:
            raise GuideError(f"{path.name}: front matter id {guide.id!r} must equal file name {path.stem!r}")
        guides[guide.id] = guide
    return guides


@lru_cache
def get_guides() -> dict[str, Guide]:
    return load_guides()
