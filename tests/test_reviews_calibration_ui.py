"""Tests for HITL opportunity reviews, logistic-regression weight calibration, and Web UI."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from motor.motor_asyncio import AsyncIOMotorClient
import pytest

from analysis.calibration import (
    DEFAULT_SCORING_WEIGHTS,
    calibrate_weights_from_reviews,
)
from app.api.reviews import get_review_repo
from app.config.settings import Settings
from app.main import app
from persistence.corpus_repository import CorpusRepository
from persistence.models.corpus import OpportunityReviewDoc, PersistentClusterDoc
from persistence.mongo import ensure_indexes


def test_calibration_uses_prior_with_few_samples_and_learns_with_decisive_reviews():
    few = [
        OpportunityReviewDoc(
            watch_slug="w1",
            cluster_slug="c1",
            label="approve",
            feature_snapshot={"odi": 0.9, "freq": 0.8, "wtp": 1.0, "trend": 0.8, "feasibility": 0.85},
        )
    ]
    cal_few = calibrate_weights_from_reviews(few)
    assert cal_few.method == "default_prior"
    assert cal_few.weights == DEFAULT_SCORING_WEIGHTS

    # Construct 8 decisive reviews where WTP + ODI strongly predict approval
    reviews = []
    for i in range(4):
        reviews.append(
            OpportunityReviewDoc(
                watch_slug="w1",
                cluster_slug=f"good-{i}",
                label="approve",
                feature_snapshot={
                    "odi": 0.85 + 0.02 * i,
                    "freq": 0.65,
                    "wtp": 0.95,
                    "trend": 0.70,
                    "feasibility": 0.80,
                },
            )
        )
        reviews.append(
            OpportunityReviewDoc(
                watch_slug="w1",
                cluster_slug=f"bad-{i}",
                label="reject",
                feature_snapshot={
                    "odi": 0.35 + 0.02 * i,
                    "freq": 0.65,
                    "wtp": 0.20,
                    "trend": 0.70,
                    "feasibility": 0.80,
                },
            )
        )

    cal = calibrate_weights_from_reviews(reviews)
    assert cal.method == "logistic_regression"
    assert cal.sample_count == 8
    assert cal.approved_count == 4 and cal.rejected_count == 4
    assert abs(sum(cal.weights.values()) - 1.0) < 1e-3
    assert cal.weights["wtp"] > DEFAULT_SCORING_WEIGHTS["wtp"]


def test_ui_routes_serve_dashboard_html():
    client = TestClient(app)
    r_root = client.get("/", follow_redirects=False)
    assert r_root.status_code in (302, 307)
    assert r_root.headers["location"] == "/ui"

    r_ui = client.get("/ui")
    assert r_ui.status_code == 200
    assert "Research Agent Platform" in r_ui.text
    assert "Hiệu chỉnh trọng số" in r_ui.text
    assert "/static/dashboard/main.js" in r_ui.text

    r_opps = client.get("/static/dashboard/screens/opportunities.js")
    r_weights = client.get("/static/dashboard/screens/weights.js")
    assert r_opps.status_code == 200 and "/api/reviews" in r_opps.text
    assert r_weights.status_code == 200 and "/api/reviews/calibrate" in r_weights.text


async def test_reviews_api_and_calibration_roundtrip_with_real_mongo():
    settings = Settings(_env_file=None)
    client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=2000)
    try:
        await client.admin.command("ping")
    except Exception as exc:
        client.close()
        pytest.skip(f"MongoDB not reachable: {exc}")

    db_name = f"test_reviews_{uuid.uuid4().hex[:12]}"
    db = client[db_name]
    await ensure_indexes(db)
    repo = CorpusRepository(db)

    try:
        await repo.upsert_persistent_cluster(
            PersistentClusterDoc(
                watch_slug="finance",
                cluster_slug="paywall",
                title="Paywall fatigue",
                latest_score=74.0,
                latest_verdict="BUILD",
                feature_snapshot={
                    "odi": 0.85,
                    "freq": 0.72,
                    "wtp": 1.0,
                    "trend": 0.8,
                    "feasibility": 0.88,
                },
            )
        )

        # Verify repository upsert + calibration persistence
        rev = await repo.upsert_opportunity_review(
            OpportunityReviewDoc(
                watch_slug="finance",
                cluster_slug="paywall",
                label="approve",
                note="Strong WTP",
                score_at_review=74.0,
                feature_snapshot={
                    "odi": 0.85,
                    "freq": 0.72,
                    "wtp": 1.0,
                    "trend": 0.8,
                    "feasibility": 0.88,
                },
            )
        )
        assert rev.label == "approve"
        listed = await repo.list_opportunity_reviews(watch_slug="finance")
        assert len(listed) == 1 and listed[0].note == "Strong WTP"

        # Update existing label
        rev2 = await repo.upsert_opportunity_review(
            OpportunityReviewDoc(
                watch_slug="finance",
                cluster_slug="paywall",
                label="watch",
                note="Wait 1 more week",
                score_at_review=74.0,
                feature_snapshot=rev.feature_snapshot,
            )
        )
        assert rev2.label == "watch"
        assert len(await repo.list_opportunity_reviews(watch_slug="finance")) == 1

        # Verify FastAPI endpoints with fake repo override
        class _MemReviewRepo:
            def __init__(self):
                self.revs: dict[tuple[str, str], OpportunityReviewDoc] = {}
                self.cal = None

            async def get_persistent_cluster(self, w, c):
                return PersistentClusterDoc(
                    watch_slug=w,
                    cluster_slug=c,
                    title="T",
                    latest_score=72.0,
                    feature_snapshot={"odi": 0.8, "freq": 0.7, "wtp": 0.9, "trend": 0.7, "feasibility": 0.85},
                )

            async def upsert_opportunity_review(self, doc: OpportunityReviewDoc):
                doc.id = "rev1"
                self.revs[(doc.watch_slug, doc.cluster_slug)] = doc
                return doc

            async def list_opportunity_reviews(self, *, watch_slug=None, limit=200):
                return list(self.revs.values())

            async def save_scoring_calibration(self, doc):
                doc.id = "cal1"
                self.cal = doc
                return doc

            async def get_latest_scoring_calibration(self):
                return self.cal

        app.dependency_overrides[get_review_repo] = lambda: _MemReviewRepo()
        try:
            tc = TestClient(app)
            r_post = tc.post(
                "/api/reviews",
                json={"watch_slug": "finance", "cluster_slug": "paywall", "label": "approve", "note": "Great"},
            )
            assert r_post.status_code == 200
            assert r_post.json()["label"] == "approve"
            assert r_post.json()["feature_snapshot"]["wtp"] == 0.9

            r_cal = tc.post("/api/reviews/calibrate")
            assert r_cal.status_code == 200
            assert "weights" in r_cal.json()
        finally:
            app.dependency_overrides.clear()
    finally:
        await client.drop_database(db_name)
        client.close()
