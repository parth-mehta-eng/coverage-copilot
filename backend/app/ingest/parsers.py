"""Parse CMS coverage exports into (document_id, title, html) tuples ready for chunk_document.

CMS CSVs are UTF-8. An earlier analysis pass used latin-1 by mistake and produced garbage on
multi-byte characters (en-dashes, registered-trademark symbols) - see ADR 0001's 2026-08-18
revision. Getting this wrong would embed corrupted text in what is supposed to be a verbatim,
citable source.
"""

import csv
import io
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

try:
    csv.field_size_limit(sys.maxsize)
except OverflowError:
    # sys.maxsize overflows the platform C long on 32-bit builds of the csv module (Windows).
    csv.field_size_limit(2**31 - 1)


class SourceDocument(NamedTuple):
    document_id: str
    title: str
    html: str


def _read_inner_csv(outer_zip_path: Path, inner_zip_name: str, csv_name: str) -> str:
    with zipfile.ZipFile(outer_zip_path) as outer:
        inner_bytes = outer.read(inner_zip_name)
    with zipfile.ZipFile(io.BytesIO(inner_bytes)) as inner:
        return inner.read(csv_name).decode("utf-8")


def iter_ncd_documents(ncd_zip_path: Path) -> Iterator[SourceDocument]:
    """Yield the latest, non-terminated version of every NCD.

    NCDs are versioned (NCD_vrsn_num); ncd_trkg.csv carries every version's row. Only the
    highest version number per NCD_id, and only rows with no NCD_trmntn_dt, are current policy.
    """
    raw = _read_inner_csv(ncd_zip_path, "ncd_csv.zip", "ncd_trkg.csv")
    rows = list(csv.DictReader(io.StringIO(raw)))

    latest: dict[str, dict[str, str]] = {}
    for row in rows:
        key = row["NCD_id"]
        current = latest.get(key)
        if current is None or int(row["NCD_vrsn_num"]) > int(current["NCD_vrsn_num"]):
            latest[key] = row

    for row in latest.values():
        if row["NCD_trmntn_dt"].strip():
            continue
        yield SourceDocument(
            document_id=row["NCD_mnl_sect"],
            title=row["NCD_mnl_sect_title"],
            html=row["indctn_lmtn"],
        )


def iter_lcd_documents(lcd_zip_path: Path) -> Iterator[SourceDocument]:
    """Yield active LCDs. See ADR 0002 for why only `indication` is used and how the id is built.

    `display_id` (CMS's public "L33797"-style id) is blank in this export; `lcd_id` is not, so
    the document id is reconstructed as "L{lcd_id}" per CMS's known public convention.
    """
    raw = _read_inner_csv(lcd_zip_path, "current_lcd_csv.zip", "lcd.csv")
    for row in csv.DictReader(io.StringIO(raw)):
        if row["status"] != "A":
            continue
        yield SourceDocument(
            document_id=f"L{row['lcd_id']}",
            title=row["title"],
            html=row["indication"],
        )
