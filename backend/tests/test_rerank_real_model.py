"""Isolated like test_embed.py: this is the one test that downloads real reranker weights."""

from backend.app.core.citations import CitationAnchor
from backend.app.retrieval.models import RetrievedChunk
from backend.app.retrieval.rerank import rerank


def test_real_reranker_scores_relevant_text_above_irrelevant() -> None:
    query = "is hyperbaric oxygen therapy covered for diabetic foot wounds"
    candidates = [
        RetrievedChunk(
            anchor=CitationAnchor("X", ("Unrelated",), 0),
            text="Ambulance services require documentation of medical necessity.",
            quantifier=None,
            score=0.0,
        ),
        RetrievedChunk(
            anchor=CitationAnchor("20.29", ("Hyperbaric Oxygen Therapy",), 0),
            text="Diabetic wounds of the lower extremities are covered for HBO therapy when "
            "the patient has failed standard wound therapy.",
            quantifier=None,
            score=0.0,
        ),
    ]

    result = rerank(query, candidates)

    assert result[0].anchor.document_id == "20.29"
