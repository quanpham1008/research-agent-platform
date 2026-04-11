"""Embedding helpers: OpenAI API or deterministic fallback for tests."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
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
) -> list[list[float]]:
    if not texts:
        return []
    if use_api and settings.openai_api_key:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.openai_api_key)
        resp = await client.embeddings.create(
            model=settings.openai_embedding_model,
            input=texts,
        )
        return [d.embedding for d in resp.data]
    return [deterministic_embedding(t) for t in texts]
