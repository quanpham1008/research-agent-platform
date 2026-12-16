"""Human-in-the-loop scoring weight calibration via regularized logistic regression."""

from __future__ import annotations

from typing import Sequence

import numpy as np
from sklearn.linear_model import LogisticRegression

from persistence.models.corpus import OpportunityReviewDoc, ScoringCalibrationDoc
from persistence.models.documents import utcnow

FEATURE_KEYS: tuple[str, ...] = ("odi", "freq", "wtp", "trend", "feasibility")

DEFAULT_SCORING_WEIGHTS: dict[str, float] = {
    "odi": 0.35,
    "freq": 0.15,
    "wtp": 0.20,
    "trend": 0.10,
    "feasibility": 0.20,
}

MIN_DECISIVE_SAMPLES = 6
MIN_WEIGHT_FLOOR = 0.05


def normalize_weights(raw: dict[str, float]) -> dict[str, float]:
    clamped = {k: max(MIN_WEIGHT_FLOOR, float(raw.get(k, DEFAULT_SCORING_WEIGHTS[k]))) for k in FEATURE_KEYS}
    total = sum(clamped.values()) or 1.0
    norm = {k: round(v / total, 4) for k, v in clamped.items()}
    # Ensure exact sum = 1.0
    diff = round(1.0 - sum(norm.values()), 4)
    norm["odi"] = round(norm["odi"] + diff, 4)
    return norm


def calibrate_weights_from_reviews(
    reviews: Sequence[OpportunityReviewDoc],
) -> ScoringCalibrationDoc:
    """Learn calibrated opportunity scoring exponents from human approve/reject reviews."""
    rows: list[list[float]] = []
    labels: list[int] = []
    approved = 0
    rejected = 0

    for rev in reviews:
        if rev.label not in ("approve", "reject"):
            continue
        snap = rev.feature_snapshot or {}
        if not all(k in snap for k in FEATURE_KEYS):
            continue
        rows.append([float(snap[k]) for k in FEATURE_KEYS])
        if rev.label == "approve":
            labels.append(1)
            approved += 1
        else:
            labels.append(0)
            rejected += 1

    if len(rows) < MIN_DECISIVE_SAMPLES or approved == 0 or rejected == 0:
        return ScoringCalibrationDoc(
            weights=dict(DEFAULT_SCORING_WEIGHTS),
            sample_count=len(rows),
            approved_count=approved,
            rejected_count=rejected,
            method="default_prior",
            created_at=utcnow(),
        )

    X = np.array(rows, dtype=np.float64)
    y = np.array(labels, dtype=np.int32)
    clf = LogisticRegression(C=1.0, max_iter=500, random_state=42)
    clf.fit(X, y)
    coefs = clf.coef_[0]

    # Convert learned coefficients to positive importance weights and blend 60/40 with prior
    pos = np.maximum(coefs, 0.0)
    if float(pos.sum()) <= 1e-6:
        learned = dict(DEFAULT_SCORING_WEIGHTS)
    else:
        pos_norm = pos / pos.sum()
        learned = {
            k: 0.60 * float(pos_norm[idx]) + 0.40 * DEFAULT_SCORING_WEIGHTS[k]
            for idx, k in enumerate(FEATURE_KEYS)
        }

    return ScoringCalibrationDoc(
        weights=normalize_weights(learned),
        sample_count=len(rows),
        approved_count=approved,
        rejected_count=rejected,
        method="logistic_regression",
        created_at=utcnow(),
    )
