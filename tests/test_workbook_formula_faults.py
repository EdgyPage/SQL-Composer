"""Formulas whose Hive was wrong, or couldn't be read, with nothing refused (Toolbox 9, ticket
61), each run on the check's executor over the rows its Table holds:

- a whole column compared with this row's cell inside SUMPRODUCT, a rank in a group, was
  compared with itself, `job_id = job_id`;
- a Table or a column named by a word Hive reserves, `select`, `group` or `from`, wasn't in
  backticks. conftest.py's `every_workbook_hive_reads_back` holds that of every Hive any test
  has the converter give;
- LEN and TRIM of a number gave LENGTH and TRIM of one, which Hive 3 refuses.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field

import pytest
from test_one_copy import HIVE, Held, Rows, held, ran, said
from test_workbook_hive import workbook

from excel_eval_tasks import runs_table
from formula_workbook import FormulaWorkbook, saved
from pivot_tables import Pivot, Value
from sqlglot_composer.sql_builder.core.writing import read_hive
from sqlglot_composer.sql_builder.workbooks.check import FinalHive, check_workbook
from sqlglot_composer.sql_builder.workbooks.formulas import MARK, REFUSED, Note
from sqlglot_composer.sql_builder.workbooks.hive import hive_texts, workbook_hive
from sqlglot_composer.sql_builder.workbooks.reader import read_workbook
from workbook_hive_read_back import why_not_read_back

Row = dict[str, object]


# --- A whole column beside this row's cell ---------------------------------------------------

RUNS: list[Row] = [
    {"run_id": 1, "job_id": 1, "mins": 10, "tries": 1},
    {"run_id": 2, "job_id": 1, "mins": 30, "tries": 3},
    {"run_id": 3, "job_id": 1, "mins": 20, "tries": 1},
    {"run_id": 4, "job_id": 2, "mins": 5, "tries": 2},
    {"run_id": 5, "job_id": 2, "mins": 5, "tries": 3},
    {"run_id": 6, "job_id": 2, "mins": 25, "tries": 1},
]
JOBS: list[Row] = [{"job": 1, "limit_mins": 15}, {"job": 2, "limit_mins": 5},
                   {"job": 3, "limit_mins": 99}]
# Whether a row of job_runs is one the formula counts for this row.
Counts = Callable[[Row, Row], bool]


def converted(name: str, rows: list[Row], formula: str, **others: list[Row]
              ) -> tuple[Rows, list[Note]]:
    """A formula column x of Table `name`, beside `others`, each run_id and job its Table's key:
    what its Hive gives, run on the executor, and the notes on it."""
    tables = {name: [[*rows[0], "x"], *([*row.values(), formula] for row in rows)],
              **{other: [list(held_rows[0]), *(list(row.values()) for row in held_rows)]
                 for other, held_rows in others.items()}}
    result = workbook_hive(workbook(tables, keys=((name, next(iter(rows[0]))),)),
                           database="ops")
    sources = {name: held(*rows), **{other: held(*held_rows)
                                     for other, held_rows in others.items()}}
    given = ran(hive_texts(result)[name], sources, HIVE)
    return given, [note for note in result.notes if note.where == f"{name}[x]"]


def assert_excels_or_refused(given: Rows, notes: list[Note], excel: list[object]) -> None:
    """The column is Excel's in every row, or it is NULL in every row and refused by name."""
    if any(note.kind == REFUSED for note in notes):
        excel = [None] * len(excel)
    assert sorted((row[0], row[-1]) for row in given) == list(enumerate(excel, 1))


def in_the_job(row: Row, this: Row) -> bool:
    return row["job_id"] == this["job_id"]


COUNTED: dict[str, tuple[str, Counts, int]] = {
    "a rank in a group": (
        "=SUMPRODUCT((job_runs[job_id]=[@job_id])*(job_runs[mins]>[@mins]))+1",
        lambda row, this: in_the_job(row, this) and row["mins"] > this["mins"], 1),
    "a rank in a group, smallest first": (
        "=SUMPRODUCT((job_runs[job_id]=[@job_id])*(job_runs[mins]<[@mins]))+1",
        lambda row, this: in_the_job(row, this) and row["mins"] < this["mins"], 1),
    "this row's cell written first": (
        "=SUMPRODUCT(([@job_id]=job_runs[job_id])*([@mins]<job_runs[mins]))+1",
        lambda row, this: in_the_job(row, this) and row["mins"] > this["mins"], 1),
    "a rank in the whole Table": (
        "=SUMPRODUCT((job_runs[mins]>[@mins])*1)+1",
        lambda row, this: row["mins"] > this["mins"], 1),
    "a count of the rows as long or longer": (
        "=SUMPRODUCT((job_runs[job_id]=[@job_id])*(job_runs[mins]>=[@mins]))",
        lambda row, this: in_the_job(row, this) and row["mins"] >= this["mins"], 0),
    "a count of the group": (
        "=SUMPRODUCT((job_runs[job_id]=[@job_id])*1)", in_the_job, 0),
    "a condition beside the group": (
        "=SUMPRODUCT((job_runs[job_id]=[@job_id])*(job_runs[tries]=1))",
        lambda row, this: in_the_job(row, this) and row["tries"] == 1, 0),
    "either of two conditions": (
        "=SUMPRODUCT(((job_runs[job_id]=[@job_id])+(job_runs[mins]>15)>0)*1)",
        lambda row, this: in_the_job(row, this) or row["mins"] > 15, 0),
    "another column of this row": (
        "=SUMPRODUCT((job_runs[mins]>[@tries]*10)*1)",
        lambda row, this: row["mins"] > this["tries"] * 10, 0),
}


@pytest.mark.parametrize(("formula", "counts", "more"), COUNTED.values(), ids=COUNTED)
def test_i3_a_sumproduct_counts_the_rows_that_compare_with_this_row_or_is_refused(
        formula: str, counts: Counts, more: int) -> None:
    given, notes = converted("job_runs", RUNS, formula)
    assert_excels_or_refused(given, notes, [
        sum(counts(row, this) for row in RUNS) + more for this in RUNS])


@pytest.mark.parametrize(("formula", "counts"), [
    ("=SUMPRODUCT((job_runs[job_id]=[@job_id])*job_runs[mins])", in_the_job),
    ("=SUMPRODUCT((job_runs[job_id]=[@job_id])*(job_runs[tries]<[@tries])*job_runs[mins])",
     lambda row, this: in_the_job(row, this) and row["tries"] < this["tries"]),
], ids=["of the group", "of the group's rows before this one"])
def test_i3_a_sumproduct_adds_up_the_rows_that_compare_with_this_row_or_is_refused(
        formula: str, counts: Counts) -> None:
    given, notes = converted("job_runs", RUNS, formula)
    assert_excels_or_refused(given, notes, [
        sum(row["mins"] for row in RUNS if counts(row, this)) for this in RUNS])


@pytest.mark.parametrize(("formula", "excel"), [
    ("=SUMPRODUCT((job_runs[job_id]=[@job])*1)", [3, 3, 0]),
    ("=SUMPRODUCT((job_runs[job_id]=[@job])*job_runs[mins])", [60, 35, 0]),
    ("=SUMPRODUCT((job_runs[mins]>[@limit_mins])*1)", [3, 4, 0]),
    ("=SUMPRODUCT((job_runs[job_id]=[@job])*(job_runs[mins]>[@limit_mins]))", [2, 1, 0]),
], ids=["a count matched", "a sum matched", "a count compared", "matched and compared"])
def test_i3_a_sumproduct_over_another_table_reads_this_rows_cell_or_is_refused(
        formula: str, excel: list[object]) -> None:
    given, notes = converted("jobs", JOBS, formula, job_runs=RUNS)
    assert_excels_or_refused(given, notes, excel)


def test_i3_a_sumproduct_reads_this_rows_cell_of_a_header_both_tables_have_or_is_refused(
        ) -> None:
    jobs = [{"job_id": 1}, {"job_id": 2}, {"job_id": 3}]
    given, notes = converted("jobs", jobs, "=SUMPRODUCT((job_runs[job_id]=[@job_id])*1)",
                             job_runs=RUNS)
    assert_excels_or_refused(given, notes, [3, 3, 0])


# job_runs with no minutes in its first row.
BLANK_RUNS: list[Row] = [{**RUNS[0], "mins": None}, *RUNS[1:]]


@pytest.mark.parametrize("condition", [
    "job_runs[mins]<15", "job_runs[mins]=0", "job_runs[mins]<>0", "0<=job_runs[mins]",
    'job_runs[mins]<"x"', "job_runs[mins]>[@mins]"])
def test_i3_a_sumproduct_is_refused_where_excel_reads_a_blank_as_0(condition: str) -> None:
    formula = f"=SUMPRODUCT((job_runs[job_id]=[@job_id])*({condition}))"
    given, notes = converted("job_runs", BLANK_RUNS, formula)
    assert [note.rule for note in notes if note.kind == REFUSED] == ["I3"]
    assert [row[-1] for row in given] == [None] * len(BLANK_RUNS)
    _, notes = converted("job_runs", RUNS, formula)
    assert not [note for note in notes if note.kind == REFUSED]


@pytest.mark.parametrize(("condition", "holds"), [
    ("job_runs[mins]>15", lambda mins: mins > 15), ("job_runs[mins]=5", lambda mins: mins == 5),
    ("job_runs[mins]<>5", lambda mins: mins != 5)])
def test_i3_a_sumproduct_is_written_where_a_blank_counts_the_same_in_hive(
        condition: str, holds: Callable[[int], bool]) -> None:
    given, notes = converted("job_runs", BLANK_RUNS,
                             f"=SUMPRODUCT((job_runs[job_id]=[@job_id])*({condition}))")
    assert not [note for note in notes if note.kind == REFUSED]
    assert_excels_or_refused(given, notes, [
        sum(in_the_job(row, this) and holds(row["mins"] or 0) for row in BLANK_RUNS)
        for this in BLANK_RUNS])


def test_a_total_named_like_the_column_it_matches_is_still_the_total() -> None:
    # `SELECT total, SUM(v) AS total` once gave two columns of one name, and 0 in every row.
    book = workbook({"runs": [["id", "total"], [1, "=SUMIFS(t[v],t[total],[@id])"]],
                     "t": [["total", "v"], [1, 5], [1, 6]]})
    hive = hive_texts(workbook_hive(book, database="ops"))["runs"]
    sources = {"runs": held({"id": 1}), "t": held({"total": 1, "v": 5}, {"total": 1, "v": 6})}
    assert ran(hive, sources, HIVE) == [(1, 11)]


# --- Names Hive reserves ---------------------------------------------------------------------


@dataclass
class Named:
    """A workbook with a reserved word W for a name: its Tables, its queries, the final to run
    and the rows Excel shows in it."""

    tables: dict[str, list[list[object]]]
    final: str
    excel: list[tuple[object, ...]]
    keys: tuple[tuple[str, str], ...] = ()
    queries: tuple[tuple[str, str], ...] = ()
    totals: dict[str, dict[str, str]] = field(default_factory=dict)


def with_word(part: object, word: str) -> object:
    """`part` with each name W in it written `word`."""
    if isinstance(part, str):
        return re.sub(r"\bW\b", word, part)
    if isinstance(part, dict):
        return {with_word(key, word): with_word(value, word) for key, value in part.items()}
    if isinstance(part, (list, tuple)):
        return type(part)(with_word(each, word) for each in part)
    return part


GROUPED = ('let\n    Source = Excel.CurrentWorkbook(){[Name="W"]}[Content],\n    Made = '
           'Table.Group(Source, {"W"}, {{"total", each List.Sum([v]), type number}})\nin\n'
           '    Made')
NAMED = {
    "a column": Named({"runs": [["id", "W", "x"], [1, 2, "=[@W]+1"]]}, "runs", [(1, 2, 3)]),
    "a Table": Named({"W": [["id", "n", "x"], [1, 2, "=[@n]+1"]]}, "W", [(1, 2, 3)]),
    "a formula column": Named({"runs": [["id", "n", "W"], [1, 2, "=[@n]+1"]]}, "runs",
                              [(1, 2, 3)]),
    "a window": Named({"runs": [["W", "n", "x"], [1, 2, "=SUMIFS(runs[n],runs[W],[@W])"],
                                [1, 3, "=SUMIFS(runs[n],runs[W],[@W])"]]}, "runs",
                      [(1, 2, 5), (1, 3, 5)]),
    "a lookup": Named({"runs": [["id", "n", "x"], [1, 2, "=XLOOKUP([@id],W[W],W[v])"]],
                       "W": [["W", "v"], [1, 5]]}, "runs", [(1, 2, 5)]),
    "another Table's total": Named(
        {"runs": [["id", "n", "x"], [1, 2, "=SUMIFS(W[v],W[W],[@id])"]],
         "W": [["W", "v"], [1, 5], [1, 6]]}, "runs", [(1, 2, 11)]),
    "a key": Named({"runs": [["W", "n", "x"], [1, 2, '=COUNTIFS(runs[n],">"&[@n])'],
                             [2, 3, '=COUNTIFS(runs[n],">"&[@n])']]}, "runs",
                   [(1, 2, 1), (2, 3, 0)], keys=(("runs", "W"),)),
    "a step": Named({"W": [["id", "v", "W"], [1, 5, "=[@v]*2"]],
                     "runs": [["id", "x"], [1, "=XLOOKUP([@id],W[id],W[W])"]]}, "runs",
                    [(1, 10)]),
    "a query": Named({"W": [["W", "v"], [1, 5], [1, 6]], "made": [["W", "total"], [1, 11]]},
                     "made", [(1, 11)], queries=(("made", GROUPED),)),
    "a Total Row": Named({"W": [["id", "v", "W"], [1, 5, "=[@v]*2"], [2, 6, "=[@v]*2"]]},
                         "W (Total Row)", [(22,)],
                         totals={"W": {"W": "=SUBTOTAL(109,W[W])"}}),
}


@pytest.mark.parametrize("word", ["select", "group", "from"])
@pytest.mark.parametrize("named", NAMED.values(), ids=NAMED)
def test_a_name_hive_reserves_reads_back_and_runs(named: Named, word: str) -> None:
    tables = with_word(named.tables, word)
    book = workbook(tables, keys=with_word(named.keys, word),
                    queries=with_word(named.queries, word),
                    totals=with_word(named.totals, word))
    hive = hive_texts(workbook_hive(book, database="ops"))[with_word(named.final, word)]
    assert why_not_read_back(hive) == ""
    # A source holds its typed columns; a formula's text is no column of it.
    sources = {name: typed(rows) for name, rows in tables.items()}
    assert sorted(ran(hive, sources, HIVE)) == named.excel


def typed(rows: list[list[object]]) -> Held:
    """A Table's typed columns, as its warehouse table holds them."""
    headers, *values = rows
    columns = [number for number, value in enumerate(values[0])
               if not str(value).startswith("=")]
    return held(*({headers[number]: row[number] for number in columns} for row in values))


def renamed(workbook_file: bytes, names: dict[str, str]) -> bytes:
    """A workbook's file with each of `names` written as another, in every part of it."""
    written = io.BytesIO()
    with (zipfile.ZipFile(io.BytesIO(workbook_file)) as before,
          zipfile.ZipFile(written, "w") as after):
        for part in before.namelist():
            text = before.read(part)
            for name, other in names.items():
                text = text.replace(name.encode(), other.encode())
            after.writestr(part, text)
    return written.getvalue()


def test_a_pivottable_on_names_hive_reserves_reads_back() -> None:
    # The tool that saves a PivotTable works its cells out in Hive of its own, so the
    # workbook is saved with plain names, then renamed.
    pivot = Pivot("job_runs", ("job_id",), (Value("duration_mins"),), columns=("status",))
    book = read_workbook(renamed(saved(FormulaWorkbook((runs_table(),), pivots=(pivot,))), {
        "job_runs": "group", "job_id": "select", "status": "order", "duration_mins": "from"}))
    hive = hive_texts(workbook_hive(book, database="ops"))["PivotTable1"]
    assert why_not_read_back(hive) == ""
    (tree,) = read_hive(hive)
    assert {"group", "select", "order", "from"} <= {
        node.this for node in tree.walk() if node.key == "identifier"}


def test_the_check_compares_a_table_of_names_hive_reserves() -> None:
    book = workbook({"group": [["select", "from", "order"], [1, 5, "=[@from]*2"],
                               [2, 6, "=[@from]*2"]]})
    (table,) = [table for sheet in book.sheets for table in sheet.tables
                if table.name == "group"]
    table.columns[-1].stored = [10, 12]
    final = FinalHive("group", "group",
                      hive_texts(workbook_hive(book, database="ops"))["group"])
    (checked,) = check_workbook(book, "book.xlsx", [final], "ops").finals
    assert said(checked) == (6, [], "")


# --- LEN and TRIM of a number ----------------------------------------------------------------


def of_text_alone(name: str) -> Callable[..., object]:
    """Hive 3.1.3's LENGTH or TRIM, as `HIVE` works it out, refusing a number as Hive does:
    GenericUDFLength takes the string and binary groups alone (S10 of 8.10's
    hive-3-implicit-conversions.md), and GenericUDFBaseTrim text alone."""
    def work(value: object, *rest: object) -> object:
        if isinstance(value, (int, float)):
            raise TypeError(f"{name} only takes text, and Hive 3 refuses {value!r}")
        return HIVE[name](value, *rest)
    return work


STRICT_HIVE = {**HIVE, **{name: of_text_alone(name) for name in ("LENGTH", "TRIM")}}


def of_numbers(formula: str, *numbers: float | None) -> tuple[list[object], list[Note]]:
    """A formula of n, beside a Table whose n holds `numbers`: what its Hive gives where LENGTH
    and TRIM refuse a number, and the notes on it."""
    book = workbook({"runs": [["id", "n", "x"], *([number, n, formula]
                                                  for number, n in enumerate(numbers))]})
    result = workbook_hive(book, database="ops")
    source = held(*({"id": number, "n": n} for number, n in enumerate(numbers)))
    given = ran(hive_texts(result)["runs"], {"runs": source}, STRICT_HIVE)
    return ([row[-1] for row in sorted(given, key=lambda row: row[0])],
            [note for note in result.notes if note.where == "runs[x]"])


@pytest.mark.parametrize(("formula", "excel"), [
    ("=LEN([@n])", [5, 2, 1]), ("=TRIM([@n])", ["12345", "-7", "0"]),
    ("=LEN([@n]*10)", [6, 3, 1]), ("=TRIM([@n]+1)", ["12346", "-6", "1"])])
def test_f5_len_and_trim_of_a_number_read_it_as_text(formula: str, excel: list[object]) -> None:
    given, _ = of_numbers(formula, 12345, -7, 0)
    assert given == excel


@pytest.mark.parametrize(("formula", "excel"), [("=LEN([@n])", [5, 0]),
                                                ("=TRIM([@n])", ["12345", ""])])
def test_f5_len_and_trim_of_a_blank_among_numbers_read_no_text(
        formula: str, excel: list[object]) -> None:
    given, _ = of_numbers(formula, 12345, None)
    assert given == excel


@pytest.mark.parametrize(("formula", "excel"), [("=LEN([@n])", [3, 1]),
                                                ("=TRIM([@n])", ["2.5", "2"])])
def test_f5_len_and_trim_of_decimals_are_as_excel_shows_them_or_marked(
        formula: str, excel: list[object]) -> None:
    # Hive writes 2 in a column of decimals as 2.0, and Excel shows 2.
    given, notes = of_numbers(formula, 2.5, 2.0)
    marked = [note for note in notes if note.kind == MARK and "number" in note.text]
    assert given == excel or marked


@pytest.mark.parametrize(("formula", "excel"), [("=LEN([@n])", [4, 1]),
                                                ("=TRIM([@n])", ["data", "x"])])
def test_f5_len_and_trim_of_a_text_write_no_cast(formula: str, excel: list[object]) -> None:
    book = workbook({"runs": [["n", "x"], ["data", formula], ["x", formula]]})
    hive = hive_texts(workbook_hive(book, database="ops"))["runs"]
    assert "CAST" not in hive
    assert [row[-1] for row in ran(hive, {"runs": held({"n": "data"}, {"n": "x"})},
                                   STRICT_HIVE)] == excel
