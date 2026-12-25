"""The functions the Copilot Excel files list are the Excel conversion's own (Toolbox 9, ticket
32; planning 09 Q1 and Q2).

Each Excel file's source, in `tools/copilot_sources/`, holds a `{functions}` placeholder, on a
line of its own, as `{functions}` or `{functions: ...}`. What `copilot_files.rendered` writes in
its place is read from the conversion's tables when the file is written, as SQL Builder's
lists are (tests/test_sql_builder.py): a function the conversion learns reaches the file the
next time it is written, and one it drops leaves it. The tables are found by name,
wherever their module is.
"""

from __future__ import annotations

import re

import copilot_files
import pytest

from conftest import toolbox_module

# The Copilot files that write or read an Excel workbook's calculations (planning 09 Q1).
EXCEL_FILES = ("11", "12", "15", "20", "21", "22", "23", "24")
PLACEHOLDER = re.compile(r"^\{functions[^}\n]*\}$", re.MULTILINE)
# The conversion's tables, each a dict by what Excel or Power Query calls the thing, by module.
TABLES = {
    "formulas": ("FUNCTIONS", "SAME_IN_HIVE", "IFS_FORMS", "EXCEL_AGGREGATES"),
    "totals": ("WHOLE_COLUMN_FUNCTIONS",),
    "power_query": ("TABLE_STEPS", "M_TWINS", "LIKE_PATTERNS", "LIST_AGGREGATES"),
    "pivot_hive": ("AGGREGATES", "SQUARED", "OVER_THE_ROWS", "DATE_GROUPS",
                            "FILTER_RULES", "PIVOT_FUNCTIONS"),
}
# The tables whose every name a file lists, for the four files that give each function's Hive.
LISTED = {
    "11": (("formulas", "FUNCTIONS"),),
    "12": (("power_query", "TABLE_STEPS"), ("power_query", "M_TWINS"),
           ("power_query", "LIKE_PATTERNS"),
           ("power_query", "LIST_AGGREGATES"), ("power_query", "JOIN_KINDS")),
    "20": (("pivot_hive", "AGGREGATES"), ("pivot_hive", "SQUARED")),
    "23": (("totals", "WHOLE_COLUMN_FUNCTIONS"),),
}
# A function each of those files lists, which the conversion has now.
DROPPED = {"11": "PROPER", "12": "Text.Proper", "20": "StdDevp", "23": "STDEV.S"}
NEW = "NEWLY.LEARNT"
# A step SQL Builder alone writes, which Excel hasn't got and no Copilot may write.
SQL_BUILDERS_OWN = {"12": ["SQLBuilder.AsWritten"]}


def source_of(number: str) -> str:
    [path] = copilot_files.SOURCES.glob(f"{number}_*.txt")
    return path.read_text(encoding="utf-8")


def functions_of(number: str) -> str:
    """What the file's {functions} placeholders become, and nothing else of the file."""
    placeholders = PLACEHOLDER.findall(source_of(number))
    assert placeholders, f"file {number}'s source holds no {{functions}} placeholder"
    return copilot_files.rendered("\n".join(placeholders))


def names(text: str, name: str) -> bool:
    """Whether a text names a function, whole. M's may go without what is before their dot, as
    `RemoveColumns` does for `Table.RemoveColumns`, where that isn't an Excel name's part."""
    short = name.split(".")[-1] if re.match(r"[A-Z][a-z]+\.", name) else name
    return any(re.search(rf"(?<![\w.]){re.escape(one)}(?![\w.]*\w)", text)
               for one in (name, short))


def each_table() -> list[dict[str, object]]:
    return [getattr(toolbox_module(module), table) for module, tables in TABLES.items()
            for table in tables]


@pytest.mark.parametrize("number", EXCEL_FILES)
def test_each_excel_file_has_its_functions_filled_in(number: str) -> None:
    written = functions_of(number)
    assert written.strip() and "{functions" not in written
    [copilot_file] = copilot_files.COPILOT.glob(f"{number}_*.txt")
    assert written.strip() in copilot_file.read_text(encoding="utf-8")


@pytest.mark.parametrize("number", LISTED)
def test_a_file_lists_every_function_of_the_conversion_it_teaches(number: str) -> None:
    written = functions_of(number)
    every = [name for module, table in LISTED[number]
             for name in getattr(toolbox_module(module), table)]
    not_listed = [name for name in every if not names(written, name)]
    assert not_listed == SQL_BUILDERS_OWN.get(number, [])


@pytest.mark.parametrize("number", EXCEL_FILES)
def test_a_function_the_conversion_learns_changes_each_file_when_it_is_written(
        monkeypatch: pytest.MonkeyPatch, number: str) -> None:
    before = functions_of(number)
    for table in each_table():
        monkeypatch.setitem(table, NEW, next(iter(table.values())))
    after = functions_of(number)
    assert NEW not in before and NEW in after


@pytest.mark.parametrize(("number", "name"), DROPPED.items())
def test_a_function_the_conversion_drops_leaves_the_file(
        monkeypatch: pytest.MonkeyPatch, number: str, name: str) -> None:
    assert names(functions_of(number), name)
    for table in each_table():
        monkeypatch.delitem(table, name, raising=False)
    assert not names(functions_of(number), name)
