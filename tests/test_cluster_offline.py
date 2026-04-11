from app.config.settings import Settings
from core.clustering import cluster_pains_to_insights
from core.embeddings import deterministic_embedding
from core.scoring_engine import score_opportunity_for_insight
from persistence.models.documents import PainPointDoc


def test_cluster_and_score_offline_chain():
    """No network, no MongoDB: embedding → cluster → score."""
    pains = [
        PainPointDoc(
            run_id="r1",
            text="Freelancers lose hours every week reconciling invoices and expenses for tax season.",
            normalized_text="freelancers lose hours every week reconciling invoices and expenses for tax season.",
            source_ids=[],
        ),
        PainPointDoc(
            run_id="r1",
            text="There is no affordable tool that combines time tracking and invoice generation cleanly.",
            normalized_text="there is no affordable tool that combines time tracking and invoice generation cleanly.",
            source_ids=[],
        ),
        PainPointDoc(
            run_id="r1",
            text="Chasing late payments ruins cash flow for small consultancies.",
            normalized_text="chasing late payments ruins cash flow for small consultancies.",
            source_ids=[],
        ),
    ]
    for i, p in enumerate(pains):
        p.id = f"p{i}"

    emb = [deterministic_embedding(p.normalized_text or p.text) for p in pains]
    insights = cluster_pains_to_insights("r1", pains, emb)
    assert insights, "expected at least one cluster"

    s = Settings()
    ins = insights[0]
    ins.id = "ins1"
    texts = [pains[0].text, pains[1].text]
    opp = score_opportunity_for_insight(ins, texts, s)
    assert opp.scores.total >= 0
