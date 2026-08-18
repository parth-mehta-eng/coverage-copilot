"""Builds tiny zip-of-zip fixtures matching the real CMS export structure exactly.

Column order and names confirmed against a live download of ncd.zip / current_lcd.zip on
2026-08-18. A wrong column name here fails silently (DictReader yields None), so this exists
to catch schema drift, not just exercise logic.
"""

import csv
import io
import zipfile
from pathlib import Path

NCD_COLUMNS = [
    "NCD_id",
    "NCD_vrsn_num",
    "natl_cvrg_type",
    "cvrg_lvl_cd",
    "NCD_mnl_sect",
    "NCD_mnl_sect_title",
    "NCD_efctv_dt",
    "NCD_impltn_dt",
    "NCD_trmntn_dt",
    "indctn_lmtn",
]

LCD_COLUMNS = ["lcd_id", "lcd_version", "display_id", "title", "status", "indication"]


def zip_of_zip(
    tmp_path: Path,
    outer_name: str,
    inner_name: str,
    csv_name: str,
    rows: list[dict[str, str]],
    columns: list[str],
) -> Path:
    csv_buf = io.StringIO()
    writer = csv.DictWriter(csv_buf, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

    inner_buf = io.BytesIO()
    with zipfile.ZipFile(inner_buf, "w") as inner:
        inner.writestr(csv_name, csv_buf.getvalue().encode("utf-8"))

    outer_path = tmp_path / outer_name
    with zipfile.ZipFile(outer_path, "w") as outer:
        outer.writestr(inner_name, inner_buf.getvalue())
    return outer_path


def ncd_row(**overrides: str) -> dict[str, str]:
    row = {c: "" for c in NCD_COLUMNS}
    row.update(
        {
            "NCD_id": "1",
            "NCD_vrsn_num": "1",
            "NCD_mnl_sect": "20.1",
            "NCD_mnl_sect_title": "Test NCD",
            "indctn_lmtn": "<p>Covered for X.</p>",
        }
    )
    row.update(overrides)
    return row


def lcd_row(**overrides: str) -> dict[str, str]:
    row = {c: "" for c in LCD_COLUMNS}
    row.update(
        {
            "lcd_id": "33252",
            "lcd_version": "1",
            "display_id": "",
            "title": "Test LCD",
            "status": "A",
            "indication": "<p>Covered for Y.</p>",
        }
    )
    row.update(overrides)
    return row


def write_ncd_zip(tmp_path: Path, rows: list[dict[str, str]]) -> Path:
    return zip_of_zip(tmp_path, "ncd.zip", "ncd_csv.zip", "ncd_trkg.csv", rows, NCD_COLUMNS)


def write_lcd_zip(tmp_path: Path, rows: list[dict[str, str]]) -> Path:
    return zip_of_zip(
        tmp_path, "current_lcd.zip", "current_lcd_csv.zip", "lcd.csv", rows, LCD_COLUMNS
    )
