"""Human-in-the-loop & Postmortem scoring weight calibration via regularized logistic regression."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression

from persistence.models.corpus import OpportunityReviewDoc, ScoringCalibrationDoc
from persistence.models.documents import utcnow
from persistence.models.studio_governance import StudioPostmortemDoc

FEATURE_KEYS: tuple[str, ...] = ("odi", "freq", "wtp", "trend", "feasibility")
SIX_AXIS_KEYS: tuple[str, ...] = (
    "pain",
    "frequency",
    "monetization",
    "market",
    "competition_gap",
    "growth",
)

DEFAULT_SCORING_WEIGHTS: dict[str, float] = {
    "odi": 0.35,
    "freq": 0.15,
    "wtp": 0.20,
    "trend": 0.10,
    "feasibility": 0.20,
}

MIN_DECISIVE_SAMPLES = 6
MIN_WEIGHT_FLOOR = 0.05
REVIEW_SAMPLE_WEIGHT = 1.0
POSTMORTEM_SAMPLE_WEIGHT = 2.0


def normalize_weights(raw: dict[str, float]) -> dict[str, float]:
    clamped = {k: max(MIN_WEIGHT_FLOOR, float(raw.get(k, DEFAULT_SCORING_WEIGHTS[k]))) for k in FEATURE_KEYS}
    total = sum(clamped.values()) or 1.0
    norm = {k: round(v / total, 4) for k, v in clamped.items()}
    # Ensure exact sum = 1.0
    diff = round(1.0 - sum(norm.values()), 4)
    norm["odi"] = round(norm["odi"] + diff, 4)
    return norm


def _scale_feature_value(value: float) -> float:
    fv = float(value)
    return fv / 100.0 if fv > 1.0 else fv


def _normalize_feature_snapshot(snap: Mapping[str, float] | None) -> dict[str, float] | None:
    """Normalize either 5-key or 6-key opportunity feature snapshots into FEATURE_KEYS."""
    if not snap:
        return None
    if all(k in snap for k in FEATURE_KEYS):
        return {k: _scale_feature_value(snap[k]) for k in FEATURE_KEYS}
    if all(k in snap for k in SIX_AXIS_KEYS):
        return {
            "odi": _scale_feature_value(snap["pain"]),
            "freq": _scale_feature_value(snap["frequency"]),
            "wtp": _scale_feature_value(snap["monetization"]),
            "trend": _scale_feature_value(snap["growth"]),
            "feasibility": (
                _scale_feature_value(snap["market"])
                + _scale_feature_value(snap["competition_gap"])
            )
            / 2.0,
        }
    return None


def build_calibration_training_samples(
    reviews: Sequence[OpportunityReviewDoc] = (),
    *,
    postmortems: Sequence[StudioPostmortemDoc] | None = None,
) -> list[dict[str, Any]]:
    """Build weighted training samples from HITL reviews (1.0x) and confirmed postmortems (2.0x)."""
    samples: list[dict[str, Any]] = []

    for rev in reviews:
        if rev.label not in ("approve", "reject"):
            continue
        features = _normalize_feature_snapshot(rev.feature_snapshot)
        if features is None:
            continue
        samples.append(
            {
                "features": features,
                "vector": [features[k] for k in FEATURE_KEYS],
                "label": 1 if rev.label == "approve" else 0,
                "weight": REVIEW_SAMPLE_WEIGHT,
                "source": "review",
            }
        )

    for pm in postmortems or ():
        if pm.outcome not in ("scale", "kill"):
            continue
        features = _normalize_feature_snapshot(pm.features_snapshot)
        if features is None:
            continue
        samples.append(
            {
                "features": features,
                "vector": [features[k] for k in FEATURE_KEYS],
                "label": 1 if pm.outcome == "scale" else 0,
                "weight": POSTMORTEM_SAMPLE_WEIGHT,
                "source": "postmortem",
            }
        )

    return samples


def calibrate_weights_from_reviews(
    reviews: Sequence[OpportunityReviewDoc],
    *,
    postmortems: Sequence[StudioPostmortemDoc] | None = None,
) -> ScoringCalibrationDoc:
    """Learn calibrated opportunity scoring exponents from HITL reviews and confirmed postmortems."""
    samples = build_calibration_training_samples(reviews, postmortems=postmortems)
    rows = [s["vector"] for s in samples]
    labels = [s["label"] for s in samples]
    weights = [s["weight"] for s in samples]
    approved = sum(1 for lbl in labels if lbl == 1)
    rejected = sum(1 for lbl in labels if lbl == 0)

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
    sample_weights = np.array(weights, dtype=np.float64)
    clf = LogisticRegression(C=1.0, max_iter=500, random_state=42)
    clf.fit(X, y, sample_weight=sample_weights)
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


fit_calibrated_weights = calibrate_weights_from_reviews
