from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from backend.app.ingest.embed import EMBEDDING_DIM
from backend.app.ingest.load import load_all
from backend.app.retrieval.search import vector_search
from backend.tests.fixtures.cms_zips import lcd_row, ncd_row, write_lcd_zip, write_ncd_zip


def _seed(
    tmp_path: Path,
    ncd_rows: list[dict[str, str]],
    lcd_rows: list[dict[str, str]],
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
    vector: list[float] | None = None,
) -> None:
    """Loads fixture documents with a deterministic fake embedding, so vector_search's own
    fake query embedding can be made to match (or not) on purpose per test.
    """
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    write_ncd_zip(data_dir, ncd_rows)
    write_lcd_zip(data_dir, lcd_rows)

    fake_vector = vector or [0.1] * EMBEDDING_DIM
    monkeypatch.setattr(
        "backend.app.ingest.load.encode_passages",
        lambda texts: [fake_vector for _ in texts],
    )
    load_all(session, data_dir)
    session.commit()


class TestVectorSearch:
    """Runs against fixture-seeded data (see conftest.py's isolated test database), not the
    real ingested corpus - keeps this test independent of whether `make ingest` has run against
    the dev database. Semantic-quality checks against the real corpus belong in evals/.
    """

    def test_returns_matching_chunk_text(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _seed(
            tmp_path,
            [ncd_row(indctn_lmtn="<p>Covered for acute conditions.</p>")],
            [],
            db_session,
            monkeypatch,
        )
        monkeypatch.setattr(
            "backend.app.retrieval.search.encode_query", lambda q: [0.1] * EMBEDDING_DIM
        )

        results = vector_search(db_session, "acute conditions", top_k=5)

        assert len(results) == 1
        assert results[0].text == "Covered for acute conditions."

    def test_source_filter_restricts_results(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _seed(tmp_path, [ncd_row()], [lcd_row()], db_session, monkeypatch)
        monkeypatch.setattr(
            "backend.app.retrieval.search.encode_query", lambda q: [0.1] * EMBEDDING_DIM
        )

        results = vector_search(db_session, "anything", top_k=10, source="ncd")

        assert results
        assert all(r.anchor.document_id == "20.1" for r in results)

    def test_score_is_similarity_not_distance(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # A perfectly matching vector should score near 1.0 (cosine similarity), not near 0
        # (cosine distance) - this pins the 1.0 - distance conversion in search.py.
        unit_vector = [1.0] + [0.0] * (EMBEDDING_DIM - 1)
        _seed(tmp_path, [ncd_row()], [], db_session, monkeypatch, vector=unit_vector)
        monkeypatch.setattr("backend.app.retrieval.search.encode_query", lambda q: unit_vector)

        results = vector_search(db_session, "anything", top_k=1)

        assert results[0].score > 0.99
