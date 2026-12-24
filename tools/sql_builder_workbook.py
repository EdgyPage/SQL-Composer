"""Write sqlglot_composer/sql_builder/empty.xlsx, the workbook of one empty Table whose names
for its parts' formats SQL Builder writes its own workbooks with (toolbox-9-build ticket 64).

    .venv/Scripts/python tools/sql_builder_workbook.py

An Excel file's parts name their formats by the Office format's own URIs, which nothing fetches.
The Toolbox's code holds no URI, by the offline policy; a workbook's parts always do, which the
policy reads a workbook knowing. So `sql_builder/workbook_file.py` takes the names from this
workbook. openpyxl, which only dev installs, writes it.
"""

from __future__ import annotations

import io
import re
import sys
import zipfile
from pathlib import Path

import openpyxl
from openpyxl.worksheet.table import Table

ROOT = Path(__file__).resolve().parent.parent
WORKBOOK = ROOT / "sqlglot_composer" / "sql_builder" / "empty.xlsx"
# When each part says it was written, so the file is the same however often it is written.
WRITTEN = "2026-12-24T00:00:00Z"


def empty_workbook() -> bytes:
    """The workbook's file: one sheet, with one Table of one empty column."""
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["column_a"])
    sheet.append([None])
    sheet.add_table(Table(displayName="table_1", ref="A1:A2"))
    saved = io.BytesIO()
    workbook.save(saved)
    rewritten = io.BytesIO()
    with zipfile.ZipFile(saved) as parts, zipfile.ZipFile(rewritten, "w") as written:
        for name in sorted(parts.namelist()):
            text = parts.read(name).decode("utf-8").replace("\r\n", "\n")
            text = re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", WRITTEN, text)
            written.writestr(zipfile.ZipInfo(name), text, zipfile.ZIP_DEFLATED)
    return rewritten.getvalue()


def main() -> int:
    WORKBOOK.write_bytes(empty_workbook())
    print(f"Wrote {WORKBOOK.relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
