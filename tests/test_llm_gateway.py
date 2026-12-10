"""AI gateway wiring and the "any LLM call error becomes 429" contract."""

from __future__ import annotations

import json

import httpx
import pytest
from agents import Agent
from fastapi.testclient import TestClient

from app.api.routes import get_repo
from app.config.settings import Settings
from app.main import app
from persistence.models.documents import ResearchRunDoc, RunStatus
from pipelines.llm_utils import (
    LLMRateLimited,
    RunBudget,
    build_gateway_client,
    chat_json,
    gateway_model,
    run_agent,
)
from pipelines.research_pipeline import status_for_exception


def make_settings(**overrides) -> Settings:
    values = {
        "AI_GATEWAY_BASE_URL": "http://gateway.test/v1",
        "AI_GATEWAY_API_KEY": "sk-test",
        "AI_GATEWAY_MODEL": "enterprise-smart",
        "AI_GATEWAY_EXTRACT_MODEL": "gemini",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def mock_client(settings: Settings, handler) -> object:
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return build_gateway_client(settings, http_client=http_client, max_retries=0)


def completion_response(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-1",
            "object": "chat.completion",
            "created": 0,
            "model": "gemini",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        },
    )


def test_settings_read_gateway_env(monkeypatch):
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "sk-from-env")
    monkeypatch.setenv("AI_GATEWAY_BASE_URL", "http://localhost:4000/v1")
    s = Settings(_env_file=None)
    assert s.ai_gateway_api_key == "sk-from-env"
    assert s.ai_gateway_base_url == "http://localhost:4000/v1"
    assert s.llm_enabled is True


def test_llm_disabled_without_gateway_key(monkeypatch):
    monkeypatch.delenv("AI_GATEWAY_API_KEY", raising=False)
    assert Settings(_env_file=None).llm_enabled is False


async def test_chat_json_calls_gateway_with_extract_model():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return completion_response('{"pains": ["slow invoicing"]}')

    settings = make_settings()
    data = await chat_json(
        settings,
        [{"role": "user", "content": "hi"}],
        None,
        client=mock_client(settings, handler),
    )

    assert data == {"pains": ["slow invoicing"]}
    assert seen["url"] == "http://gateway.test/v1/chat/completions"
    assert seen["auth"] == "Bearer sk-test"
    assert seen["body"]["model"] == "gemini"


async def test_chat_json_server_error_becomes_429():
    settings = make_settings()
    client = mock_client(settings, lambda r: httpx.Response(503, json={"error": "down"}))

    with pytest.raises(LLMRateLimited) as exc:
        await chat_json(settings, [{"role": "user", "content": "hi"}], None, client=client)
    assert exc.value.status_code == 429


async def test_chat_json_connection_error_becomes_429():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("gateway offline", request=request)

    settings = make_settings()
    with pytest.raises(LLMRateLimited):
        await chat_json(
            settings,
            [{"role": "user", "content": "hi"}],
            None,
            client=mock_client(settings, handler),
        )


async def test_run_agent_error_becomes_429():
    settings = make_settings()
    client = mock_client(settings, lambda r: httpx.Response(500, json={"error": "boom"}))
    agent = Agent(
        name="T",
        instructions="x",
        model=gateway_model(settings, client=client),
    )

    with pytest.raises(LLMRateLimited):
        await run_agent(agent, "hello")


class _NoopRepo:
    async def update_run(self, run_id, **kwargs):
        return None


async def test_budget_exhaustion_becomes_429():
    settings = make_settings(MAX_LLM_CALLS_PER_RUN=1)
    budget = RunBudget(settings, _NoopRepo(), "run-1")
    await budget.track_call()

    with pytest.raises(LLMRateLimited):
        await budget.track_call()


def test_rate_limited_exception_marks_run_rate_limited():
    status, error = status_for_exception(LLMRateLimited("gateway closed"))
    assert status is RunStatus.RATE_LIMITED
    assert error.startswith("429")


def test_other_exception_marks_run_failed():
    status, _ = status_for_exception(ValueError("bad json"))
    assert status is RunStatus.FAILED


class _RateLimitedRunRepo:
    async def get_run(self, run_id):
        return ResearchRunDoc(
            user_query="abc",
            status=RunStatus.RATE_LIMITED,
            error="429: gateway closed",
        )

    async def get_report(self, run_id):
        return None


def test_report_endpoint_returns_429_for_rate_limited_run():
    app.dependency_overrides[get_repo] = lambda: _RateLimitedRunRepo()
    try:
        r = TestClient(app).get("/api/runs/abc/report")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 429
