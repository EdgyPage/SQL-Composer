"""The Formula workbook SQL Builder saves, as an Excel file (toolbox-9-build ticket 64; ADR
0019): a sheet with a Table for each table of a drawing, its formula columns formulas, and a
Power Query sheet, which the conversion reads as Excel's own queries.

Only the standard library writes it, as a user has no openpyxl. An Excel file's parts name their
formats by URIs, names nothing fetches; `empty.xlsx` beside this file, a workbook of one empty
Table, holds them, and `_format_names` reads them there. `tools/sql_builder_workbook.py` writes
it.
"""

from __future__ import annotations

import functools
import html
import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree

from .workbooks.formulas import LINES_LABEL, SAVED_LINE_LABEL, WORKED_OUT_LABEL
from .workbooks.reader import READ_ME
from .pasted import value_text

XML_START = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
# What an Excel file calls each kind of part's content, before and after the kind.
OFFICE_CONTENT = "application/vnd.openxmlformats-officedocument.spreadsheetml."
# The characters XML has no way to hold.
NOT_IN_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


@dataclass
class FormulaColumn:
    """A formula column: its formula, as the file holds it, and each value typed over it, by its
    row, from 0."""

    formula: str
    typed_over: dict[int, str | int | float | bool | None] = field(default_factory=dict)


@dataclass
class WorkbookTable:
    """One Table: its name, its columns in order, its rows, each its value by its column, its
    formula columns by name, and its Total Row's cells by column, each as `builder_answers.py`
    gives one, or none."""

    name: str
    columns: list[str]
    rows: list[dict[str, str | int | float | bool | None]]
    formulas: dict[str, FormulaColumn] = field(default_factory=dict)
    totals: dict[str, dict[str, object]] = field(default_factory=dict)


class WorkbookQuery(NamedTuple):
    """One Power Query: its name, which its Table has too, and its M."""

    name: str
    m: str


class _FormatNames(NamedTuple):
    """The names the Office file format gives its parts' formats: a sheet's, a link's from one
    part to another, the parts holding links, and the list of parts."""

    sheet: str
    link: str
    part_links: str
    part_types: str


@functools.cache
def _format_names() -> _FormatNames:
    """The format's names, as the parts of `empty.xlsx` give them."""
    with zipfile.ZipFile(Path(__file__).with_name("empty.xlsx")) as parts:
        workbook, links, types = [
            ElementTree.fromstring(parts.read(name))
            for name in ("xl/workbook.xml", "_rels/.rels", "[Content_Types].xml")]
    [link] = [each.get("Type").rpartition("/")[0] for each in links
              if each.get("Type").endswith("/officeDocument")]
    return _FormatNames(_namespace(workbook), link, _namespace(links), _namespace(types))


def _namespace(element: ElementTree.Element) -> str:
    return element.tag.removeprefix("{").partition("}")[0]


def workbook_file(tables: list[WorkbookTable], queries: list[WorkbookQuery], lines: list[str],
                  saved: str, about: list[str] | None = None) -> bytes:
    """The workbook's file, the same bytes for the same drawing. A Power Query sheet holds each
    query's M below "Query <its name>:", and a line for each Table whose rows SQL Builder worked
    out, so the Workbook check never takes them for Excel's. Where the drawing has several
    `lines`, it holds their names too, in order, and the one `saved`. `about` is what the first
    sheet says of the file, a line each, for a file that is kept."""
    files = {}
    types = []
    sheets = []
    if about:
        sheets.append(READ_ME)
        files["xl/worksheets/sheet1.xml"] = _sheet_xml([[_Cell(line)] for line in about],
                                                       has_table=False)
    for number, table in enumerate(tables, start=1):
        cells = _table_cells(table)
        sheets.append(table.name)
        files[f"xl/worksheets/sheet{len(sheets)}.xml"] = _sheet_xml(cells, has_table=True)
        files[f"xl/worksheets/_rels/sheet{len(sheets)}.xml.rels"] = _links_xml(
            [("table", f"../tables/table{number}.xml")])
        files[f"xl/tables/table{number}.xml"] = _table_xml(table, number, len(cells) - 1)
        types.append((f"/xl/tables/table{number}.xml", "table"))
    if queries:
        sheets.append("Power Query")
        files[f"xl/worksheets/sheet{len(sheets)}.xml"] = _sheet_xml(
            _query_cells(tables, queries) + _line_cells(lines, saved), has_table=False)
    types += [(f"/xl/worksheets/sheet{number}.xml", "worksheet")
              for number in range(1, len(sheets) + 1)]
    files["xl/workbook.xml"] = _workbook_xml(sheets)
    files["xl/_rels/workbook.xml.rels"] = _links_xml([
        ("worksheet", f"worksheets/sheet{number}.xml")
        for number in range(1, len(sheets) + 1)])
    files["_rels/.rels"] = _links_xml([("officeDocument", "xl/workbook.xml")])
    files["[Content_Types].xml"] = _content_types_xml(types)
    return _zipped(files)


def _zipped(files: dict[str, str]) -> bytes:
    """A zip of each path's text, every part at one date, so the same text gives the same
    bytes."""
    written = io.BytesIO()
    with zipfile.ZipFile(written, "w") as parts:
        for path, text in files.items():
            parts.writestr(zipfile.ZipInfo(path), text.encode("utf-8"), zipfile.ZIP_DEFLATED)
    return written.getvalue()


# --- Cells ------------------------------------------------------------------------------------


@dataclass
class _Cell:
    """One cell: its value, and its formula, or ""."""

    value: str | int | float | bool | None = None
    formula: str = ""


def _table_cells(table: WorkbookTable) -> list[list[_Cell]]:
    """A Table's cells: its headers, each row, and its Total Row, if it has one. A Table with no
    row keeps one blank."""
    cells = [[_Cell(column) for column in table.columns]]
    for at, row in enumerate(table.rows or [{}]):
        cells.append([_row_cell(table, column, at, row) for column in table.columns])
    if table.totals:
        totals = [table.totals.get(column, {}) for column in table.columns]
        cells.append([_Cell(total.get("value"), str(total.get("formula", "")))
                      for total in totals])
    return cells


def _row_cell(table: WorkbookTable, column: str, at: int,
              row: dict[str, str | int | float | bool | None]) -> _Cell:
    """A Table's cell in row `at`: a formula column's holds its formula, or the value typed over
    it."""
    formula = table.formulas.get(column)
    if formula is None:
        return _Cell(row.get(column))
    if at in formula.typed_over:
        return _Cell(formula.typed_over[at])
    return _Cell(formula=formula.formula)


def _query_cells(tables: list[WorkbookTable], queries: list[WorkbookQuery]
                 ) -> list[list[_Cell]]:
    cells = []
    for each in queries:
        cells += [[_Cell(f"Query {each.name}:")], [_Cell(each.m)], []]
    loaded = {each.name for each in queries}
    return cells + [[_Cell(WORKED_OUT_LABEL + table.name)] for table in tables
                    if table.name in loaded]


def _line_cells(lines: list[str], saved: str) -> list[list[_Cell]]:
    """What the Power Query sheet says of a drawing's lines: nothing of one alone."""
    if len(lines) < 2:
        return []
    return [[_Cell(LINES_LABEL + ", ".join(lines))], [_Cell(SAVED_LINE_LABEL + saved)]]


# --- Each part's XML --------------------------------------------------------------------------


def _xml_text(value: object) -> str:
    """Text made safe inside the workbook's XML."""
    return html.escape(NOT_IN_XML.sub("", str(value)))


def _column_letters(number: int) -> str:
    """A sheet's column letters for column `number`, counting from 1: A, B, ... Z, AA."""
    letters = ""
    while number > 0:
        number, left = divmod(number - 1, 26)
        letters = chr(ord("A") + left) + letters
    return letters


def _cell_xml(where: str, cell: _Cell) -> str:
    """One cell's XML: a formula, a number, true or false, text, or nothing."""
    if cell.formula:
        return f'<c r="{where}"><f>{_xml_text(cell.formula)}</f></c>'
    if cell.value is None:
        return ""
    if isinstance(cell.value, bool):
        return f'<c r="{where}" t="b"><v>{int(cell.value)}</v></c>'
    if isinstance(cell.value, (int, float)):
        return f'<c r="{where}"><v>{value_text(cell.value)}</v></c>'
    return (f'<c r="{where}" t="inlineStr"><is><t xml:space="preserve">{_xml_text(cell.value)}'
            "</t></is></c>")


def _sheet_xml(cells: list[list[_Cell]], has_table: bool) -> str:
    """A sheet's XML: its rows, and the Table on it, if any."""
    names = _format_names()
    rows = []
    for number, row in enumerate(cells, start=1):
        written = "".join(_cell_xml(f"{_column_letters(column)}{number}", cell)
                          for column, cell in enumerate(row, start=1))
        rows.append(f'<row r="{number}">{written}</row>')
    table = '<tableParts count="1"><tablePart r:id="rId1"/></tableParts>' if has_table else ""
    return (f'{XML_START}<worksheet xmlns="{names.sheet}" xmlns:r="{names.link}"><sheetData>'
            f'{"".join(rows)}</sheetData>{table}</worksheet>')


def _table_xml(table: WorkbookTable, number: int, rows: int) -> str:
    """A Table's own part: its name, where it is on its sheet, its `rows` under its headers, and
    its columns."""
    last = _column_letters(len(table.columns))
    count, filtered = "", rows + 1
    if table.totals:
        count, filtered = ' totalsRowCount="1"', rows
    columns = "".join(_table_column_xml(table, column, at)
                      for at, column in enumerate(table.columns, start=1))
    name = _xml_text(table.name)
    return (f'{XML_START}<table xmlns="{_format_names().sheet}" id="{number}" name="{name}" '
            f'displayName="{name}" ref="A1:{last}{rows + 1}"{count}>'
            f'<autoFilter ref="A1:{last}{filtered}"/>'
            f'<tableColumns count="{len(table.columns)}">{columns}</tableColumns>'
            '<tableStyleInfo name="TableStyleMedium2" showFirstColumn="0" showLastColumn="0" '
            'showRowStripes="1" showColumnStripes="0"/></table>')


def _table_column_xml(table: WorkbookTable, column: str, at: int) -> str:
    """One column of a Table: its name, its formula, and what its Total Row holds."""
    total = table.totals.get(column, {})
    attributes, inside = "", ""
    if column in table.formulas:
        formula = _xml_text(table.formulas[column].formula)
        inside += f"<calculatedColumnFormula>{formula}</calculatedColumnFormula>"
    if total.get("label"):
        attributes += f' totalsRowLabel="{_xml_text(total["label"])}"'
    if total.get("function"):
        attributes += f' totalsRowFunction="{_xml_text(total["function"])}"'
    if total.get("function") == "custom":
        inside += f'<totalsRowFormula>{_xml_text(total["formula"])}</totalsRowFormula>'
    return (f'<tableColumn id="{at}" name="{_xml_text(column)}"{attributes}>'
            f"{inside}</tableColumn>")


def _workbook_xml(sheets: list[str]) -> str:
    names = _format_names()
    listed = "".join(f'<sheet name="{_xml_text(name)}" sheetId="{number}" r:id="rId{number}"/>'
                     for number, name in enumerate(sheets, start=1))
    return (f'{XML_START}<workbook xmlns="{names.sheet}" xmlns:r="{names.link}"><sheets>'
            f"{listed}</sheets></workbook>")


def _links_xml(links: list[tuple[str, str]]) -> str:
    """A part linking to others: each its kind and where it is."""
    names = _format_names()
    listed = "".join(
        f'<Relationship Id="rId{number}" Type="{names.link}/{kind}" Target="{target}"/>'
        for number, (kind, target) in enumerate(links, start=1))
    return f'{XML_START}<Relationships xmlns="{names.part_links}">{listed}</Relationships>'


def _content_types_xml(types: list[tuple[str, str]]) -> str:
    """The workbook's list of what kind of content each part holds."""
    listed = "".join(f'<Override PartName="{part}" ContentType="{OFFICE_CONTENT}{kind}+xml"/>'
                     for part, kind in [("/xl/workbook.xml", "sheet.main"), *types])
    return (f'{XML_START}<Types xmlns="{_format_names().part_types}"><Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Default Extension="xml" ContentType="application/xml"/>{listed}</Types>')
