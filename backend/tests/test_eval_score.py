from backend.app.core.citations import CitationAnchor
from backend.app.retrieval.models import RetrievedChunk
from evals.models import Scenario
from evals.score import first_hit_rank, is_hit

SCENARIO = Scenario(
    id="test",
    query="is X covered",
    expected_document_id="20.29",
    expected_text_contains="Wagner grade III",
    notes="",
)


def _chunk(doc_id: str, text: str) -> RetrievedChunk:
    return RetrievedChunk(
        anchor=CitationAnchor(doc_id, ("Section",), 0), text=text, quantifier=None, score=0.0
    )


class TestIsHit:
    def test_right_document_and_right_passage_is_a_hit(self) -> None:
        chunk = _chunk("20.29", "Patient has a wound classified as Wagner grade III or higher")
        assert is_hit(chunk, SCENARIO) is True

    def test_right_document_wrong_passage_is_not_a_hit(self) -> None:
        # Document-only matching would pass this - the whole point of scoring citations, not
        # documents, is that a 33-chunk NCD returning the wrong chunk should not count as a hit.
        chunk = _chunk("20.29", "Acute carbon monoxide intoxication")
        assert is_hit(chunk, SCENARIO) is False

    def test_right_passage_wrong_document_is_not_a_hit(self) -> None:
        chunk = _chunk("L99999", "Patient has a wound classified as Wagner grade III or higher")
        assert is_hit(chunk, SCENARIO) is False

    def test_match_is_case_insensitive(self) -> None:
        chunk = _chunk("20.29", "wagner GRADE iii or higher")
        assert is_hit(chunk, SCENARIO) is True


class TestFirstHitRank:
    def test_returns_one_indexed_rank_of_first_hit(self) -> None:
        results = [
            _chunk("L1", "irrelevant"),
            _chunk("20.29", "Wagner grade III or higher"),
            _chunk("L2", "also irrelevant"),
        ]
        assert first_hit_rank(results, SCENARIO) == 2

    def test_returns_none_when_no_hit_present(self) -> None:
        results = [_chunk("L1", "irrelevant"), _chunk("L2", "also irrelevant")]
        assert first_hit_rank(results, SCENARIO) is None

    def test_empty_results_returns_none(self) -> None:
        assert first_hit_rank([], SCENARIO) is None
