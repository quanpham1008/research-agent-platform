from fastapi.testclient import TestClient

from app.api.jobs import get_jobs_db, get_jobs_repo
from app.api.watches import get_corpus_repo, get_watch_settings
from app.config.settings import Settings
from app.main import app
from collection.quota import period_key
from collection.watch_service import expand_watch_keywords
from persistence.corpus_repository import DuplicateWatchError
from persistence.models.corpus import JobRunDoc, QuotaUsageDoc, WatchDoc, WatchKeywords
from persistence.models.documents import utcnow
from pipelines.llm_utils import LLMRateLimited


class _FakeCorpusRepo:
    def __init__(self) -> None:
        self.watches: dict[str, WatchDoc] = {}
        self.jobs: list[JobRunDoc] = [
            JobRunDoc(id="j1", job="collect", status="done"),
            JobRunDoc(id="j2", job="collect", status="partial"),
        ]
        self.quotas: list[QuotaUsageDoc] = [
            QuotaUsageDoc(id="q1", connector="youtube", period="2026-12-10", units_used=201, calls=3)
        ]
        self.last_quota_periods: list[str] | None = None

    async def create_watch(self, doc: WatchDoc) -> WatchDoc:
        if doc.slug in self.watches:
            raise DuplicateWatchError(doc.slug)
        doc.id = f"id-{doc.slug}"
        self.watches[doc.slug] = doc
        return doc

    async def get_watch_by_slug(self, slug: str) -> WatchDoc | None:
        return self.watches.get(slug)

    async def list_watches(self, *, active_only: bool = False) -> list[WatchDoc]:
        return [w for w in self.watches.values() if not active_only or w.active]

    async def update_watch(self, slug: str, updates: dict) -> WatchDoc | None:
        w = self.watches.get(slug)
        if not w:
            return None
        merged = w.model_dump(by_alias=True)
        merged.update(updates)
        updated = WatchDoc.model_validate(merged)
        self.watches[slug] = updated
        return updated

    async def list_job_runs(self, limit: int = 20) -> list[JobRunDoc]:
        return self.jobs[:limit]

    async def list_quota_usage(self, periods: list[str]) -> list[QuotaUsageDoc]:
        self.last_quota_periods = periods
        return self.quotas


async def test_expand_watch_keywords_falls_back_on_gateway_429():
    async def raising_llm(*args, **kwargs):
        raise LLMRateLimited("gateway closed")

    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test")
    base = WatchKeywords(vi=["quản lý chi tiêu"], en=["expense tracker"])
    kw, expanded = await expand_watch_keywords(
        "Expense", "Track spending", ["vn", "us"], base, settings, llm_fn=raising_llm
    )
    assert expanded is False
    assert kw.vi == ["quản lý chi tiêu"]
    assert kw.en == ["expense tracker"]


async def test_expand_watch_keywords_merges_dedupes_and_caps_at_15():
    async def fake_llm(*args, **kwargs):
        return {
            "vi": ["quản lý chi tiêu", " sổ thu chi ", ""],
            "en": [f"kw-{i}" for i in range(20)],
            "zh": ["记账软件"],
        }

    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test")
    base = WatchKeywords(vi=["quản lý chi tiêu"], en=["expense tracker"])
    kw, expanded = await expand_watch_keywords(
        "Expense", "Track spending", ["vn", "us", "cn"], base, settings, llm_fn=fake_llm
    )
    assert expanded is True
    assert kw.vi == ["quản lý chi tiêu", "sổ thu chi"]
    assert len(kw.en) == 15
    assert kw.en[0] == "expense tracker"
    assert kw.zh == ["记账软件"]


async def test_expand_watch_keywords_empty_llm_dict_returns_expanded_false():
    async def empty_llm(*args, **kwargs):
        return {}

    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY="sk-test")
    base = WatchKeywords(vi=["quản lý chi tiêu"], en=["expense tracker"])
    kw, expanded = await expand_watch_keywords(
        "Expense", "Track spending", ["vn", "us"], base, settings, llm_fn=empty_llm
    )
    assert expanded is False
    assert kw.vi == ["quản lý chi tiêu"]
    assert kw.en == ["expense tracker"]

    async def blank_lists_llm(*args, **kwargs):
        return {"vi": ["", "   "], "en": [], "zh": None}

    kw2, expanded2 = await expand_watch_keywords(
        "Expense", "Track spending", ["vn", "us"], base, settings, llm_fn=blank_lists_llm
    )
    assert expanded2 is False
    assert kw2 == base


def test_watches_and_jobs_endpoints(monkeypatch):
    import app.api.jobs as jobs_api

    triggered: list[str | None] = []

    async def _fake_run_collect(settings, db, *, watch_slug=None):
        triggered.append(watch_slug)

    monkeypatch.setattr(jobs_api, "run_collect", _fake_run_collect)

    repo = _FakeCorpusRepo()
    settings = Settings(_env_file=None, AI_GATEWAY_API_KEY=None)

    app.dependency_overrides[get_corpus_repo] = lambda: repo
    app.dependency_overrides[get_jobs_repo] = lambda: repo
    app.dependency_overrides[get_jobs_db] = lambda: None
    app.dependency_overrides[get_watch_settings] = lambda: settings
    try:
        client = TestClient(app)

        r = client.post(
            "/api/watches",
            json={
                "slug": "budget-apps",
                "name": "Budget Apps",
                "description": "Personal finance pain points",
                "markets": ["vn", "us"],
                "keywords": {"vi": ["quản lý chi tiêu"], "en": ["budget app"]},
            },
        )
        assert r.status_code == 201
        body = r.json()
        assert body["slug"] == "budget-apps"
        assert body["keywords_expanded"] is False
        assert "app_store" in body["sources"]
        assert "github" not in body["sources"]

        # Duplicate slug -> 409 without calling LLM expansion
        import app.api.watches as watches_api

        llm_calls = 0

        async def _unexpected_expand(*args, **kwargs):
            nonlocal llm_calls
            llm_calls += 1
            return WatchKeywords(), True

        monkeypatch.setattr(watches_api, "expand_watch_keywords", _unexpected_expand)
        dup = client.post(
            "/api/watches",
            json={"slug": "budget-apps", "name": "Dup", "markets": ["us"]},
        )
        assert dup.status_code == 409
        assert llm_calls == 0

        # GET list & detail
        assert len(client.get("/api/watches").json()) == 1
        assert client.get("/api/watches/budget-apps").status_code == 200
        assert client.get("/api/watches/missing").status_code == 404

        # PATCH validation bounds
        assert client.patch("/api/watches/budget-apps", json={"name": ""}).status_code == 422
        assert client.patch("/api/watches/budget-apps", json={"markets": []}).status_code == 422

        # PATCH
        p = client.patch("/api/watches/budget-apps", json={"active": False})
        assert p.status_code == 200
        assert p.json()["active"] is False
        assert client.get("/api/watches?active_only=true").json() == []
        assert client.patch("/api/watches/missing", json={"active": False}).status_code == 404

        # PATCH keywords marks keywords_expanded=True
        pk = client.patch(
            "/api/watches/budget-apps",
            json={"keywords": {"vi": ["sổ thu chi"], "en": ["budgeting"], "zh": []}},
        )
        assert pk.status_code == 200
        assert pk.json()["keywords_expanded"] is True

        # Trigger collect: unknown watch -> 404; known watch or all -> 202
        missing_trig = client.post("/api/jobs/collect?watch=missing")
        assert missing_trig.status_code == 404
        assert triggered == []

        trig = client.post("/api/jobs/collect?watch=budget-apps")
        assert trig.status_code == 202
        assert triggered == ["budget-apps"]
        trig_all = client.post("/api/jobs/collect")
        assert trig_all.status_code == 202
        assert triggered == ["budget-apps", None]

        assert len(client.get("/api/jobs").json()) == 2
        assert len(client.get("/api/jobs?limit=1").json()) == 1
        q_resp = client.get("/api/quota")
        assert q_resp.status_code == 200
        assert q_resp.json()[0]["connector"] == "youtube"
        now = utcnow()
        assert repo.last_quota_periods == [period_key("day", now), period_key("month", now)]
    finally:
        app.dependency_overrides.clear()
