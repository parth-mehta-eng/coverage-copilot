from pathlib import Path

from backend.app.ingest.parsers import iter_lcd_documents, iter_ncd_documents
from backend.tests.fixtures.cms_zips import lcd_row, ncd_row, write_lcd_zip, write_ncd_zip


class TestIterNcdDocuments:
    def test_yields_active_ncd(self, tmp_path: Path) -> None:
        path = write_ncd_zip(tmp_path, [ncd_row()])
        docs = list(iter_ncd_documents(path))
        assert docs == [("20.1", "Test NCD", "<p>Covered for X.</p>")]

    def test_excludes_terminated_ncd(self, tmp_path: Path) -> None:
        row = ncd_row(NCD_trmntn_dt="2020-01-01 00:00:00")
        path = write_ncd_zip(tmp_path, [row])
        assert list(iter_ncd_documents(path)) == []

    def test_keeps_only_latest_version(self, tmp_path: Path) -> None:
        v1 = ncd_row(NCD_vrsn_num="1", indctn_lmtn="<p>Old text.</p>")
        v2 = ncd_row(NCD_vrsn_num="2", indctn_lmtn="<p>New text.</p>")
        path = write_ncd_zip(tmp_path, [v1, v2])
        docs = list(iter_ncd_documents(path))
        assert len(docs) == 1
        assert docs[0].html == "<p>New text.</p>"

    def test_decodes_utf8_multibyte_characters(self, tmp_path: Path) -> None:
        # The real corpus contains en-dashes and (R) marks as UTF-8 multi-byte sequences.
        # latin-1 would split these into garbage code points - see ADR 0001's 2026-08-18 note.
        registered_mark = chr(0xAE)  # (R)
        en_dash = chr(0x2013)
        row = ncd_row(indctn_lmtn=f"<p>Drug{registered_mark} {en_dash} dosing.</p>")
        path = write_ncd_zip(tmp_path, [row])
        docs = list(iter_ncd_documents(path))
        assert registered_mark in docs[0].html
        assert en_dash in docs[0].html


class TestIterLcdDocuments:
    def test_yields_active_lcd_with_reconstructed_id(self, tmp_path: Path) -> None:
        path = write_lcd_zip(tmp_path, [lcd_row()])
        docs = list(iter_lcd_documents(path))
        assert docs == [("L33252", "Test LCD", "<p>Covered for Y.</p>")]

    def test_excludes_proposed_status(self, tmp_path: Path) -> None:
        row = lcd_row(status="P")
        path = write_lcd_zip(tmp_path, [row])
        assert list(iter_lcd_documents(path)) == []
