"""Cluster pain points into insights using embeddings + KMeans."""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np
from sklearn.cluster import KMeans

from persistence.models.documents import InsightDoc, PainPointDoc


def _optimal_k(n: int, max_k: int = 8) -> int:
    if n <= 1:
        return 1
    return max(1, min(max_k, int(math.sqrt(n)) or 1))


def cluster_pains_to_insights(
    run_id: str,
    pains: Sequence[PainPointDoc],
    embeddings: Sequence[Sequence[float]],
) -> list[InsightDoc]:
    """
    Cluster pains into draft insights (IDs assigned after persistence).
    """
    if not pains:
        return []

    n = len(pains)
    k = _optimal_k(n)
    X = np.array(embeddings, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError("embeddings must be 2D")

    km = KMeans(n_clusters=k, random_state=42, n_init="auto")
    labels = km.fit_predict(X)

    insights: list[InsightDoc] = []

    for cluster_id in range(k):
        idxs = [i for i in range(n) if labels[i] == cluster_id]
        if not idxs:
            continue
        cluster_pains = [pains[i] for i in idxs]
        pid_list = [p.id for p in cluster_pains if p.id]
        title = _title_from_cluster(cluster_pains)
        summary = _summary_stub(cluster_pains)
        ins = InsightDoc(
            run_id=run_id,
            title=title,
            summary=summary,
            pain_ids=pid_list,
            confidence=min(1.0, len(idxs) / max(3, n / k)),
            cluster_stats={"size": len(idxs), "cluster_id": cluster_id},
        )
        insights.append(ins)

    return insights


def _title_from_cluster(pains: Sequence[PainPointDoc]) -> str:
    first = pains[0].text.strip()
    if len(first) > 80:
        return first[:77] + "..."
    return first or "Cluster"


def _summary_stub(pains: Sequence[PainPointDoc]) -> str:
    lines = [f"- {p.text.strip()[:200]}" for p in pains[:5]]
    return "Representative pains:\n" + "\n".join(lines)
