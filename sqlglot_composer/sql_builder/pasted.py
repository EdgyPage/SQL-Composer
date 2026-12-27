"""The rows you paste into SQL Builder, or it reads from a CSV, as a table of values
(toolbox-9-build tickets 58, 64 and 67).

`pasted_table` reads the text you paste, CSV or rows copied from Excel, its column names on the
first line; and `pasted_text` writes a table back as such text. A cell in double quotes is text,
and so are digits with a leading zero, or too many for a number to hold, such as an ID.
`with_plain_header` gives each column whose name SQL can't take as it is one it can.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal

from .core.shared import in_words
from .workbooks.formulas import PLAIN_NAME

# The largest whole number a cell of Excel holds exactly, as a float does.
LARGEST_WHOLE = 2 ** 53 - 1


@dataclass
class PastedTable:
    """A table's columns, in order, and its rows, each its value by its column."""

    columns: list[str]
    rows: list[dict[str, str | int | float | bool | None]]


@dataclass
class Rows:
    """The columns at one place of a drawing, and the pasted values each can hold; a column a
    step makes has none."""

    columns: list[str]
    values: dict[str, list[str | int | float | bool | None]] = field(default_factory=dict)


@dataclass
class _Cell:
    """One cell of pasted text, and whether it was in double quotes."""

    text: str
    is_quoted: bool = False


# --- Names, which Excel and Hive compare without case ----------------------------------------


def name_among(names: Iterable[str], name: str) -> str | None:
    """The one of `names` that is `name`, whatever its case, or None."""
    for each in names:
        if each.lower() == name.lower():
            return each
    return None


def unused_name(base: str, taken: Iterable[str]) -> str:
    """`base`, or, where one of `taken` is that name, `base` with a number, as base_2."""
    taken = list(taken)
    name, number = base, 2
    while name_among(taken, name) is not None:
        name = f"{base}_{number}"
        number += 1
    return name


def is_plain(name: str) -> bool:
    """Whether a name is letters, digits and _ alone."""
    return PLAIN_NAME.fullmatch(name) is not None


def repeated_name_problems(columns: list[str]) -> list[str]:
    """A line for each of a table's columns named as one before it."""
    problems = []
    for at, column in enumerate(columns):
        first = name_among(columns[:at], column)
        if first is not None:
            case = "" if first == column else " (upper and lower case count as the same)"
            problems.append(f"choose another name for {column}: there is a column {first} "
                            f"already{case}")
    return problems


def header_problems(columns: list[str]) -> list[str]:
    """What a table's first line still needs: each column its own name."""
    problems = []
    if "" in columns:
        problems.append(f"name each column: column {columns.index('') + 1} has no name")
    return problems + repeated_name_problems([column for column in columns if column])


def plain_name_for(name: str) -> str:
    """A plain name close to `name`, in small letters: order_id for Order ID, orders_1 for
    orders (1), and duree for its French spelling; "" where it holds no such letter or digit."""
    letters = [each for each in unicodedata.normalize("NFD", name)
               if not unicodedata.combining(each)]
    return re.sub(r"[^A-Za-z0-9_]+", "_", "".join(letters)).strip("_").lower()


def with_plain_header(text: str, opened: list[str]) -> tuple[str, dict[str, str]]:
    """Pasted text, or a CSV's, with a plain name in its first line for each column whose own
    SQL can't take as it is; and those names, each by the one it stands for. Two that would be
    the same are numbered. `opened` are the names the table had in a workbook opened, which
    stay, as its conversion names them to fill in."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    separator = separator_of(text)
    headers = [(line, end) for line, end in _lines_and_ends(text, separator)
               if not _is_blank(line)][:1]
    if not headers:
        return text, {}
    [(cells, end)] = headers
    columns = [cell.text.strip() for cell in cells]
    given = [column for column in columns
             if column and not is_plain(column) and column not in opened]
    if not given:
        return text, {}
    taken = [column for column in columns if column not in given]
    renamed: dict[str, str] = {}
    for number, column in enumerate(columns):
        if column in given:
            columns[number] = unused_name(plain_name_for(column) or f"column_{number + 1}",
                                          taken)
            taken.append(columns[number])
            renamed.setdefault(column, columns[number])
    header = separator.join(_csv_cell(column, separator) for column in columns)
    return header + text[end:], renamed


def renames_said(renamed: dict[str, str]) -> str:
    """What to tell the person of columns given a plain name, or "" where none was."""
    if not renamed:
        return ""
    listed = in_words([f"{column} is called {name}" for column, name in renamed.items()])
    return (f"{listed} here, and in the SQL: a column's name is letters, digits and _. If your "
            "database has another name for one, write that in the first line of Its rows.")


# --- Pasted text, read ------------------------------------------------------------------------


def pasted_table(text: str, original: PastedTable | None = None) -> PastedTable:
    """The table in the rows you paste. `original` is the workbook's table they came from, if
    any, whose unchanged cells keep their values. A column holds one type: one text ID, such as
    001, makes each cell pasted text."""
    lines = _pasted_cells(text)
    if not lines:
        return PastedTable([], [])
    columns = [cell.text.strip() for cell in lines[0]]
    rows: list[dict[str, str | int | float | bool | None]] = [{} for _ in lines[1:]]
    for number, column in enumerate(columns):
        cells = [line[number] if number < len(line) else _Cell("") for line in lines[1:]]
        before = _values_of(original, column, len(cells))
        values = [old if _is_unchanged(cell, old) else _pasted_value(cell)
                  for cell, old in zip(cells, before)]
        has_types = len({_kind_of(value) for value in values if value is not None}) > 1
        for row, cell, value, old in zip(rows, cells, values, before):
            if has_types and value is not None and not _is_unchanged(cell, old):
                value = cell.text.strip()
            row[column] = value
    return PastedTable(columns, rows)


def _values_of(original: PastedTable | None, column: str, count: int
               ) -> list[str | int | float | bool | None]:
    """The first `count` values the original table has in a column, None where it has none."""
    rows = original.rows[:count] if original is not None else []
    values = [row.get(column) for row in rows]
    return values + [None] * (count - len(values))


def _pasted_cells(text: str) -> list[list[_Cell]]:
    """The cells of the rows you paste, or of a CSV."""
    return _separated_cells(text, separator_of(text))


def separator_of(text: str) -> str:
    """What stands between the cells of pasted text, by its first line: a tab, as in rows
    copied from Excel, a comma, or a semicolon, as Excel saves a CSV where a comma is the
    decimal sign. A comma where none of them does."""
    for separator in ("\t", ",", ";"):
        lines = _separated_cells(text, separator)
        if lines and len(lines[0]) > 1:
            return separator
    return ","


def _separated_cells(text: str, separator: str) -> list[list[_Cell]]:
    """The cells of pasted text, a list for each line that isn't blank."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return [line for line, _ in _lines_and_ends(text, separator) if not _is_blank(line)]


def _lines_and_ends(text: str, separator: str) -> list[tuple[list[_Cell], int]]:
    """The cells of each line of a text whose lines end in \\n, and where the line ends in it. A
    cell in double quotes may hold the separator, a line break or a doubled quote."""
    lines, line, cell = [], [], _Cell("")
    is_inside, at = False, 0
    while at < len(text):
        character = text[at]
        if is_inside and character == '"' and text[at + 1:at + 2] == '"':
            cell.text += '"'
            at += 1
        elif is_inside and character == '"':
            is_inside = False
        elif character == '"' and not cell.is_quoted and not cell.text.strip():
            cell, is_inside = _Cell("", is_quoted=True), True
        elif not is_inside and character in (separator, "\n"):
            line.append(cell)
            cell = _Cell("")
            if character == "\n":
                lines.append((line, at))
                line = []
        else:
            cell.text += character
        at += 1
    lines.append(([*line, cell], len(text)))
    return lines


def _is_blank(line: list[_Cell]) -> bool:
    return not any(cell.text.strip() for cell in line)


def cell_value(text: str) -> str | int | float | bool | None:
    """A cell's value: None for an empty cell, a number, true or false, or text."""
    trimmed = text.strip()
    if not trimmed:
        return None
    if re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", trimmed) and _is_held_by_a_number(trimmed):
        return float(trimmed) if "." in trimmed else int(trimmed)
    if trimmed.lower() in ("true", "false"):
        return trimmed.lower() == "true"
    return trimmed


def _is_held_by_a_number(digits: str) -> bool:
    """Whether a number of Excel's holds every digit of `digits`, such as 0.25: it rounds one
    that is too long."""
    whole, _, decimals = digits.removeprefix("-").partition(".")
    decimals = decimals.rstrip("0")
    written = f"{whole}.{decimals}" if decimals else whole
    return int(whole) <= LARGEST_WHOLE and f"{abs(float(digits)):.{len(decimals)}f}" == written


def _pasted_value(cell: _Cell) -> str | int | float | bool | None:
    """A pasted cell's value: text in quotes stays text."""
    return (cell.text.strip() or None) if cell.is_quoted else cell_value(cell.text)


def _is_unchanged(cell: _Cell, value: str | int | float | bool | None) -> bool:
    """Whether a pasted cell still holds `value`, from the workbook opened. `pasted_text` puts
    text that looks like a number in quotes, so taking them off changes the cell."""
    if cell.text != value_text(value):
        return False
    if not isinstance(value, str):
        return not cell.is_quoted
    return value == "" or isinstance(_pasted_value(cell), str)


def _kind_of(value: str | int | float | bool | None) -> str:
    """What a value is: "text", "number" or "true or false"."""
    if isinstance(value, bool):
        return "true or false"
    return "text" if isinstance(value, str) else "number"


def is_same_type(value: str | int | float | bool, other: str | int | float | bool) -> bool:
    """Whether two values are both text, both numbers, or both true or false."""
    return _kind_of(value) == _kind_of(other)


# --- A table, written as pasted text ----------------------------------------------------------


def value_text(value: str | int | float | bool | None) -> str:
    """A value as a pasted cell shows it: nothing for None, and true for True."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        return format(Decimal(repr(whole_if_whole(value))), "f")
    return str(value)


def whole_if_whole(value: object) -> object:
    """A float that is a whole number, as 12.0, as that number, 12; any other value as it is."""
    if isinstance(value, float) and value.is_integer() and abs(value) <= LARGEST_WHOLE:
        return int(value)
    return value


def pasted_text(table: PastedTable) -> str:
    """A table as CSV to edit. Text that looks like a number, or like true or false, goes in
    quotes, to be read back as text."""
    lines = [_csv_line(table.columns)]
    for row in table.rows:
        lines.append(_csv_line([row[column] for column in table.columns]))
    return "\n".join(lines)


def _csv_line(values: list[str | int | float | bool | None]) -> str:
    return ",".join(_csv_cell(value) for value in values)


def _csv_cell(value: str | int | float | bool | None, separator: str = ",") -> str:
    text = value_text(value)
    looks_like_another = isinstance(value, str) and value != "" and not isinstance(
        cell_value(value), str)
    if looks_like_another or separator in text or re.search(r'[",\t\r\n]', text):
        return '"' + text.replace('"', '""') + '"'
    return text
