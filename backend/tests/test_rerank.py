import pytest

from backend.app.core.citations import CitationAnchor
from backend.app.retrieval.models import RetrievedChunk
from backend.app.retrieval.rerank import rerank


def _chunk(doc_id: str, text: str, score: float = 0.0) -> RetrievedChunk:
    return RetrievedChunk(
        anchor=CitationAnchor(doc_id, ("Section",), 0), text=text, quantifier=None, score=score
    )


class TestRerankOrchestration:
    """Mocks the cross-encoder model - reranking's ordering/truncation logic doesn't need real
    model weights to verify. test_rerank_real_model.py covers the actual model separately."""

    def test_empty_candidates_returns_empty(self) -> None:
        assert rerank("query", []) == []

    def test_reorders_by_model_score_not_input_order(self, monkeypatch: pytest.MonkeyPatch) -> None:
        candidates = [_chunk("A", "low relevance"), _chunk("B", "high relevance")]

        class FakeModel:
            def predict(self, pairs: list[tuple[str, str]]) -> list[float]:
                return [0.1, 0.9]

        monkeypatch.setattr("backend.app.retrieval.rerank._model", lambda: FakeModel())
        result = rerank("query", candidates)

        assert [c.anchor.document_id for c in result] == ["B", "A"]

    def test_truncates_to_top_k(self, monkeypatch: pytest.MonkeyPatch) -> None:
        candidates = [_chunk(str(i), f"text {i}") for i in range(10)]

        class FakeModel:
            def predict(self, pairs: list[tuple[str, str]]) -> list[float]:
                return list(range(len(pairs)))

        monkeypatch.setattr("backend.app.retrieval.rerank._model", lambda: FakeModel())
        result = rerank("query", candidates, top_k=3)

        assert len(result) == 3

    def test_score_field_is_replaced_with_rerank_score(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        candidates = [_chunk("A", "text", score=0.999)]

        class FakeModel:
            def predict(self, pairs: list[tuple[str, str]]) -> list[float]:
                return [0.42]

        monkeypatch.setattr("backend.app.retrieval.rerank._model", lambda: FakeModel())
        result = rerank("query", candidates)

        assert result[0].score == pytest.approx(0.42)

    def test_preserves_anchor_and_text_untouched(self, monkeypatch: pytest.MonkeyPatch) -> None:
        original = _chunk("A", "original text")

        class FakeModel:
            def predict(self, pairs: list[tuple[str, str]]) -> list[float]:
                return [0.5]

        monkeypatch.setattr("backend.app.retrieval.rerank._model", lambda: FakeModel())
        result = rerank("query", [original])

        assert result[0].anchor == original.anchor
        assert result[0].text == original.text
