from app.config.settings import Settings
from core.scoring_engine import false_demand_heuristic, score_opportunity_for_insight
from persistence.models.documents import InsightDoc


def test_false_demand_short_text():
    assert false_demand_heuristic("") is True
    assert false_demand_heuristic("x" * 20) is True


def test_score_opportunity_basic():
    s = Settings()
    ins = InsightDoc(
        run_id="run1",
        title="Freelancers struggle with invoicing and tax prep",
        summary="Representative pains about money and time",
        pain_ids=[],
        confidence=0.75,
        cluster_stats={"size": 4},
    )
    ins.id = "ins1"
    opp = score_opportunity_for_insight(
        ins,
        ["I spend hours on invoices", "tax software is confusing"],
        s,
    )
    assert opp.scores.total > 0
    assert opp.verdict in ("BUILD", "REVIEW", "SKIP")
