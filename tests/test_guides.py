"""Operating guides: strict format, safe rendering, API, and agent endpoints that really exist."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.guides import REQUIRED_SECTIONS, GuideError, agent_endpoints, load_guides, parse_guide, render_html

ROOT = Path(__file__).resolve().parent.parent

BODY = "\n\n".join(f"## {s}\n\nnội dung" for s in REQUIRED_SECTIONS[:-1]) + "\n\n## Dành cho agent\n\n- `GET /api/watches` — liệt kê watch\n"


def doc(front: str = "id: demo\ntitle: Demo\nsummary: Một câu.\norder: 1", body: str = BODY) -> str:
    return f"---\n{front}\n---\n{body}"


def test_parse_valid_guide():
    g = parse_guide(doc(), "demo.md")
    assert (g.id, g.title, g.summary, g.order) == ("demo", "Demo", "Một câu.", 1)
    assert "<h2>Quy trình</h2>" in g.html


@pytest.mark.parametrize(
    "text",
    [
        "## no front matter",
        doc(front="id: demo\ntitle: Demo\norder: 1"),
        doc(front="id: demo\ntitle: Demo\nsummary: " + "x" * 141 + "\norder: 1"),
        doc(body=BODY.replace("## Quy trình", "## Steps")),
        doc(body=BODY.replace("- `GET /api/watches` — liệt kê watch", "không có endpoint")),
    ],
    ids=["no-front-matter", "missing-summary", "summary-too-long", "wrong-section", "no-agent-endpoint"],
)
def test_rejects_malformed_guides(text):
    with pytest.raises(GuideError):
        parse_guide(text, "demo.md")


def test_invalid_yaml_names_the_file():
    with pytest.raises(GuideError, match="demo.md"):
        parse_guide(doc(front="id: demo\ntitle: Demo\nsummary: bad: colon\norder: 1"), "demo.md")


def test_id_must_match_file_name(tmp_path):
    (tmp_path / "other.md").write_text(doc(), encoding="utf-8")
    with pytest.raises(GuideError, match="other.md"):
        load_guides(tmp_path)


def test_render_escapes_raw_html():
    html = render_html("<script>alert(1)</script>\n\n**ok**")
    assert "<script>" not in html and "&lt;script&gt;" in html and "<strong>ok</strong>" in html


def test_agent_endpoints_parsing():
    md = "## Dành cho agent\n\n- `GET /api/watches` — a\n- `POST /api/watches/{slug}/deep-dive` — b\n"
    assert agent_endpoints(md) == [("GET", "/api/watches"), ("POST", "/api/watches/{slug}/deep-dive")]


def _client():
    from app.main import app

    return TestClient(app)


def test_list_guides_sorted_by_order():
    data = _client().get("/api/guides").json()
    assert [g["order"] for g in data] == sorted(g["order"] for g in data)
    assert {"id", "title", "summary", "order"} <= set(data[0])


def test_get_guide_detail():
    first = _client().get("/api/guides").json()[0]["id"]
    g = _client().get(f"/api/guides/{first}").json()
    assert g["id"] == first and g["markdown"] and g["html"].startswith("<")


def test_get_unknown_guide_404():
    r = _client().get("/api/guides/does-not-exist")
    assert r.status_code == 404
    assert "detail" in r.json()


def _norm(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path)


def test_agent_endpoints_exist_in_app():
    from app.main import app

    # openapi() lists every route regardless of how the FastAPI version nests included routers.
    routes = {(m.upper(), _norm(path)) for path, ops in app.openapi()["paths"].items() for m in ops}
    missing = [
        f"{gid}: {m} {p}" for gid, g in load_guides().items() for m, p in agent_endpoints(g.markdown) if (m, _norm(p)) not in routes
    ]
    assert missing == []


def test_all_research_screens_have_guides():
    assert set(load_guides()) == {"opportunities", "report", "alerts", "scout", "portfolio", "weights"}


def _mcp_call(name, args):
    import asyncio
    import json

    from mcp_server.server import build_mcp_server

    server = build_mcp_server(db=object(), settings=None)
    result = asyncio.run(server.call_tool(name, args))
    # FastMCP returns a dict, a content list, or (content, structured) depending on version.
    if isinstance(result, tuple):
        content, structured = result
        if isinstance(structured, dict):
            return structured.get("result", structured)
        result = content
    if isinstance(result, dict):
        return result.get("result", result)
    return json.loads(result[0].text)


def test_mcp_lists_guides():
    out = _mcp_call("get_operating_guide", {})
    assert {g["id"] for g in out["guides"]} == set(load_guides())


def test_mcp_returns_guide_markdown():
    out = _mcp_call("get_operating_guide", {"screen": "weights"})
    assert out["id"] == "weights" and "## Quy trình" in out["markdown"]


def test_mcp_unknown_screen_lists_valid():
    out = _mcp_call("get_operating_guide", {"screen": "nope"})
    assert "error" in out and "weights" in out["valid_screens"]


def test_guides_do_not_cite_source_file_paths():
    offenders = {gid: re.findall(r"\b[a-z_]+/[a-z_]+\.py\b", g.markdown) for gid, g in load_guides().items()}
    assert {k: v for k, v in offenders.items() if v} == {}
