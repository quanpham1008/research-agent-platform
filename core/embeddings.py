"""Embedding helpers: AI gateway (if an embedding model is set) or deterministic fallback."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from openai import AsyncOpenAI

    from app.config.settings import Settings


def deterministic_embedding(text: str, dim: int = 256) -> list[float]:
    """Reproducible pseudo-embedding from SHA256 chunks (no network)."""
    h = hashlib.sha256(text.encode("utf-8")).digest()
    # repeat hash to fill dim floats
    raw = (h * ((dim * 4 // len(h)) + 1))[: dim * 4]
    floats = np.frombuffer(raw, dtype=np.uint32).astype(np.float64)
    floats = floats[:dim]
    # normalize
    n = np.linalg.norm(floats) or 1.0
    return (floats / n).tolist()


async def embed_texts(
    texts: list[str],
    settings: Settings,
    *,
    use_api: bool = True,
    client: AsyncOpenAI | None = None,
) -> list[list[float]]:
    if not texts:
        return []
    if use_api and settings.llm_enabled and settings.ai_gateway_embedding_model:
        import openai

        from pipelines.llm_utils import LLMRateLimited, build_gateway_client

        client = client or build_gateway_client(settings)
        size = max(1, settings.ai_gateway_embedding_batch_size)
        vectors: list[list[float]] = []
        for start in range(0, len(texts), size):
            try:
                resp = await client.embeddings.create(
                    model=settings.ai_gateway_embedding_model,
                    input=texts[start : start + size],
                    dimensions=settings.ai_gateway_embedding_dimensions,
                )
            except openai.APIError as e:
                raise LLMRateLimited(
                    f"gateway embedding call failed: {type(e).__name__}: {e}"
                ) from e
            vectors.extend(d.embedding for d in sorted(resp.data, key=lambda d: d.index))
        return vectors
    return [deterministic_embedding(t) for t in texts]
