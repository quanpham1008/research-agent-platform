"""The discovery report API also returns safely rendered HTML so the dashboard shows formatted text, not raw markdown."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient


class _Reports:
    async def find_one(self, *_args, **_kwargs):
        return {
            "generated_at": datetime(2026, 12, 20, 23, 0, tzinfo=timezone.utc),
            "extraction_mode": "heuristic_lexicon",
            "total_items": 3,
            "pain_signal_count": 2,
            "opportunity_count": 1,
            "markdown": "# Báo cáo\n\n**đậm** <script>x</script>\n\n| a | b |\n|---|---|\n| 1 | 2 |\n",
        }


class _Repo:
    db = type("Db", (), {"discovery_reports": _Reports()})()

    async def get_watch_by_slug(self, slug):
        return {"slug": slug}


def test_report_includes_escaped_html_with_tables():
    from app.api.watches import get_corpus_repo
    from app.main import app

    app.dependency_overrides[get_corpus_repo] = lambda: _Repo()
    try:
        data = TestClient(app).get("/api/watches/demo/report").json()
    finally:
        app.dependency_overrides.pop(get_corpus_repo, None)
    assert data["markdown"].startswith("# Báo cáo")
    assert "<strong>đậm</strong>" in data["html"]
    assert "<table>" in data["html"]
    assert "<script>" not in data["html"]


def test_untrusted_report_markdown_drops_images_and_hardens_links():
    from app.guides import render_untrusted_html

    html = render_untrusted_html("trích dẫn ![](https://attacker.example/t.png) và [bấm](https://phish.example)")
    assert "<img" not in html
    assert 'rel="noopener noreferrer nofollow"' in html
