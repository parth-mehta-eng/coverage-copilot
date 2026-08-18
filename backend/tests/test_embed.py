"""One deliberately isolated test: it downloads real model weights from Hugging Face.

Kept separate from test_load.py's DB tests, which mock encode_passages to a fake - orchestration
correctness (insert/delete/idempotency) shouldn't depend on network access or a multi-hundred-MB
download. This is the one place that actually verifies the real model's output shape.
"""

from backend.app.ingest.embed import EMBEDDING_DIM, encode_passages, encode_query


def test_passage_embedding_matches_declared_dimension() -> None:
    vectors = encode_passages(["Covered for acute conditions."])
    assert len(vectors) == 1
    assert len(vectors[0]) == EMBEDDING_DIM


def test_query_embedding_matches_declared_dimension() -> None:
    vector = encode_query("is this procedure covered")
    assert len(vector) == EMBEDDING_DIM


def test_empty_input_returns_empty_list() -> None:
    assert encode_passages([]) == []
