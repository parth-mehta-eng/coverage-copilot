from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ingest.embed import EMBEDDING_DIM
from backend.app.ingest.load import load_all
from backend.app.ingest.models import CoverageChunk
from backend.tests.fixtures.cms_zips import lcd_row, ncd_row, write_lcd_zip, write_ncd_zip


@pytest.fixture(autouse=True)
def _fake_embeddings(monkeypatch: pytest.MonkeyPatch) -> None:
    """DB orchestration tests shouldn't need real model weights - see test_embed.py for that."""

    def fake_encode(texts: list[str]) -> list[list[float]]:
        return [[0.0] * EMBEDDING_DIM for _ in texts]

    monkeypatch.setattr("backend.app.ingest.load.encode_passages", fake_encode)


def _seed(tmp_path: Path, ncd_rows: list[dict[str, str]], lcd_rows: list[dict[str, str]]) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True)
    write_ncd_zip(data_dir, ncd_rows)
    write_lcd_zip(data_dir, lcd_rows)
    return data_dir


class TestLoadAll:
    def test_loads_chunks_from_both_sources(self, db_session: Session, tmp_path: Path) -> None:
        data_dir = _seed(tmp_path, [ncd_row()], [lcd_row()])
        stats = load_all(db_session, data_dir)
        db_session.commit()

        assert stats.documents == 2
        rows = db_session.scalars(select(CoverageChunk)).all()
        assert {r.source for r in rows} == {"ncd", "lcd"}
        assert stats.chunks == len(rows)

    def test_embedding_has_declared_dimension(self, db_session: Session, tmp_path: Path) -> None:
        data_dir = _seed(tmp_path, [ncd_row()], [])
        load_all(db_session, data_dir)
        db_session.commit()

        row = db_session.scalars(select(CoverageChunk)).first()
        assert row is not None
        assert len(row.embedding) == EMBEDDING_DIM

    def test_anchor_fields_round_trip(self, db_session: Session, tmp_path: Path) -> None:
        data_dir = _seed(tmp_path, [ncd_row()], [])
        load_all(db_session, data_dir)
        db_session.commit()

        row = db_session.scalars(select(CoverageChunk)).first()
        assert row is not None
        assert row.document_id == "20.1"
        assert row.section_path == ["Test NCD"]
        assert row.ordinal == 0

    def test_rerun_is_idempotent_not_additive(self, db_session: Session, tmp_path: Path) -> None:
        data_dir = _seed(tmp_path, [ncd_row()], [lcd_row()])
        load_all(db_session, data_dir)
        db_session.commit()
        first_count = len(db_session.scalars(select(CoverageChunk)).all())

        load_all(db_session, data_dir)
        db_session.commit()
        second_count = len(db_session.scalars(select(CoverageChunk)).all())

        assert first_count == second_count
        assert first_count > 0

    def test_rerun_reflects_content_changes(self, db_session: Session, tmp_path: Path) -> None:
        # Guards against a loader that "idempotently" ignores real edits to the source document.
        data_dir = _seed(tmp_path, [ncd_row(indctn_lmtn="<p>Original text.</p>")], [])
        load_all(db_session, data_dir)
        db_session.commit()

        data_dir_v2 = _seed(tmp_path / "v2", [ncd_row(indctn_lmtn="<p>Updated text.</p>")], [])
        load_all(db_session, data_dir_v2)
        db_session.commit()

        rows = db_session.scalars(select(CoverageChunk)).all()
        assert len(rows) == 1
        assert rows[0].text == "Updated text."

    def test_sources_do_not_collide_on_document_id(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        # NCD "20.1" and a hypothetical LCD sharing a raw id are distinguished by `source`.
        data_dir = _seed(tmp_path, [ncd_row(NCD_mnl_sect="20.1")], [lcd_row()])
        load_all(db_session, data_dir)
        db_session.commit()

        rows = db_session.scalars(select(CoverageChunk)).all()
        assert len(rows) == len({(r.source, r.document_id, r.ordinal) for r in rows})
