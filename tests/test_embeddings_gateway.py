"""Embeddings through the AI gateway: fixed dimensions, batching, 429 on errors."""

from __future__ import annotations

import json

import httpx
import pytest

from app.config.settings import Settings
from core.embeddings import embed_texts
from pipelines.llm_utils import LLMRateLimited, build_gateway_client


def make_settings(**overrides) -> Settings:
    values = {
        "AI_GATEWAY_BASE_URL": "http://gateway.test/v1",
        "AI_GATEWAY_API_KEY": "sk-test",
        "AI_GATEWAY_EMBEDDING_MODEL": "enterprise-embedding",
        "AI_GATEWAY_EMBEDDING_DIMENSIONS": 768,
        "AI_GATEWAY_EMBEDDING_BATCH_SIZE": 2,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def embedding_handler(requests: list[dict]):
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        requests.append(body)
        # Encode the input text length so tests can check order is preserved.
        data = [
            {"object": "embedding", "index": i, "embedding": [float(len(t)), 0.0]}
            for i, t in enumerate(body["input"])
        ]
        return httpx.Response(
            200,
            json={
                "object": "list",
                "model": body["model"],
                "data": data,
                "usage": {"prompt_tokens": 1, "total_tokens": 1},
            },
        )

    return handler


def mock_client(settings: Settings, handler):
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return build_gateway_client(settings, http_client=http_client, max_retries=0)


async def test_embeddings_send_model_and_fixed_dimensions():
    requests: list[dict] = []
    settings = make_settings()

    await embed_texts(["a"], settings, client=mock_client(settings, embedding_handler(requests)))

    assert requests[0]["model"] == "enterprise-embedding"
    assert requests[0]["dimensions"] == 768


async def test_embeddings_are_batched_and_keep_input_order():
    requests: list[dict] = []
    settings = make_settings()
    texts = ["a", "bb", "ccc", "dddd", "eeeee"]

    vectors = await embed_texts(
        texts, settings, client=mock_client(settings, embedding_handler(requests))
    )

    assert [len(r["input"]) for r in requests] == [2, 2, 1]
    assert [v[0] for v in vectors] == [1.0, 2.0, 3.0, 4.0, 5.0]


async def test_embedding_gateway_error_becomes_429():
    settings = make_settings()
    client = mock_client(settings, lambda r: httpx.Response(503, json={"error": "down"}))

    with pytest.raises(LLMRateLimited):
        await embed_texts(["a"], settings, client=client)
