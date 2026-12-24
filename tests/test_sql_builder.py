"""SQL Builder, in a notebook (toolbox-9-build ticket 64, ADR 0019).

A person pastes a few rows of each table, draws their logic as shapes with a notebook's own
controls, and copies the Hive, or saves the drawing as a Formula workbook the Toolbox converts.
The Hive and the rows shown are the Toolbox's: nothing is worked out a second time.

`builder_notebook.py`'s `run_work` does each piece of work through the controls and their
handlers, and gives what is shown and the workbook saved; its docstring is the seam. The tests
of what follows from a drawing give it its shapes' answers whole. Those of `DRAWN` are drawn in
the panels as well, question by question. Rows the tests expect are worked out by hand, or by
`rows_after`, an evaluator of its own.

After them: the tie, the text in quotes and the other things a reader of the page stumbled on;
the calls sent with `query`; "Save as a table" in a Project; and a Python without ipywidgets.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from collections.abc import Callable, Iterator
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest
import test_convert as hive_conversion
from builder_notebook import (
    EDITS, LABELS, SAMPLES, Shown, Work, blank, compared, control, controls, fill, grouped,
    hive, inside, keeping, keeping_first, markup_of, new_builder, note_of, open_workbook, press,
    put_in, run_work, set_to, tick, with_column, with_value, words_of,
)
from conftest import toolbox_module

from excel_eval_tasks import runs_table, table
from formula_workbook import ExcelTable, FormulaWorkbook, saved

from sqlglot_composer.workbooks.check import (
    CheckedFinal,
    FinalHive,
    check_workbook,
    report_lines,
)
from sqlglot_composer.workbooks.hive import hive_texts, workbook_hive
from sqlglot_composer.workbooks.reader import read_workbook

ROOT = Path(__file__).resolve().parent.parent
# A Project started on disk, the test in its admin/, with the Dev Database mart_dev.
project = hive_conversion.project
# What names a Copilot file or a rule of one, which no message may.
RULE_CODES = re.compile(r"\bfiles? \d+|\([A-Z]\d+\)|\brule [A-Z]?\d+")

RUN_COLUMNS = ("run_id", "job_id", "status", "duration_mins", "avg_retry_secs", "dt")
# Rows of the Example database's ops.job_runs and ops.jobs, as a person pastes them.
EXAMPLE_TABLES = {
    "job_runs": ",".join(RUN_COLUMNS) + "\n1,10,SUCCESS,12,1.5,2026-09-24\n"
                "2,10,FAILED,3,,2026-09-25\n3,11,SUCCESS,40,2.5,2026-09-24",
    "jobs": "job_id,job_name,team\n10,nightly_load,data\n11,billing_rollup,finance",
}
EVERY_RUN = "SELECT\n  run_id,\n  job_id,\n  status,\n  duration_mins,\n  avg_retry_secs,\n  dt"
# Each shape SQL Builder offers, in the order of its buttons, over those tables: its answers,
# and the Hive of the table `result`.
STEPS: dict[str, tuple[dict[str, object], str]] = {
    "pick": ({"columns": ["run_id", "duration_mins"], "renames": {"duration_mins": "mins"}},
             "SELECT\n  run_id,\n  duration_mins AS mins\nFROM ops.job_runs"),
    "new_column": ({"name": "hours", "formula": "ROUND([@duration_mins]/60, 1)"},
                   EVERY_RUN + ",\n  ROUND(duration_mins / 60, 1) AS hours\nFROM ops.job_runs"),
    "filter": (keeping("all", with_value("status", "=", "SUCCESS"))[1],
               EVERY_RUN + "\nFROM ops.job_runs\nWHERE\n  status = 'SUCCESS'"),
    "group": (grouped(["job_id"], ("mins", "List.Sum", "duration_mins"))[1],
              "SELECT\n  job_id,\n  SUM(duration_mins) AS mins\nFROM ops.job_runs\nGROUP BY\n"
              "  job_id"),
    "join": ({"other": "jobs", "keys": ["job_id"], "other_keys": ["job_id"],
              "kind": "LeftOuter", "columns": ["team"]},
             "SELECT\n  r.run_id,\n  r.job_id,\n  r.status,\n  r.duration_mins,\n"
             "  r.avg_retry_secs,\n  r.dt,\n  j.team\nFROM ops.job_runs AS r\n"
             "LEFT JOIN ops.jobs AS j\n  ON r.job_id = j.job_id"),
    "stack": ({"other": "job_runs"},
              f"{EVERY_RUN}\nFROM ops.job_runs\nUNION ALL\n{EVERY_RUN}\nFROM ops.job_runs"),
    "keep": (keeping_first(1, ["job_id"], ("dt", "descending"))[1],
             EVERY_RUN + "\nFROM (\n  SELECT\n    job_id,\n    run_id,\n    status,\n"
             "    duration_mins,\n    avg_retry_secs,\n    dt,\n"
             "    ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY dt DESC) AS n\n"
             "  FROM ops.job_runs\n) AS r\nWHERE\n  n = 1"),
    "compare": (compared("so_far", "running total", [], ("run_id", "ascending"),
                         column="duration_mins")[1],
                EVERY_RUN + ",\n  SUM(duration_mins) OVER (ORDER BY run_id RANGE BETWEEN "
                "UNBOUNDED PRECEDING AND CURRENT ROW) AS so_far\nFROM ops.job_runs"),
}


def step_drawn(kind: str) -> Work:
    """The one shape of `STEPS`, drawn in its panel."""
    return Work(EXAMPLE_TABLES, [(kind, STEPS[kind][0])], by_hand=True)


def toolbox_answer(workbook: bytes) -> dict[str, object]:
    """What the Toolbox answers of a workbook saved, its tables in the database ops."""
    asked = json.dumps({"database": "ops", "names": {}})
    return json.loads(toolbox_module("builder_answers").answer(workbook, asked))


def drawn_in_panels(work: Work) -> Work:
    return Work(work.sources, work.shapes, by_hand=True)


# --- What it offers is the conversion's own (planning 09 Q1) ----------------------------------


def test_it_offers_each_shape_as_a_button_in_order() -> None:
    builder = new_builder(EXAMPLE_TABLES)
    found = [name for name in words_of(builder.whole).split("\n") if name in LABELS.values()]
    assert found == [LABELS[kind] for kind in STEPS]


@pytest.mark.parametrize("kind", list(STEPS))
def test_each_shape_drawn_in_its_panel_saves_a_workbook_of_the_hive_expected(kind: str) -> None:
    assert hive(run_work(step_drawn(kind)).workbook) == {"result": STEPS[kind][1]}


def values_offered(builder: object, name: str) -> list[object]:
    """Each value a list offers, without the words shown for it."""
    return [option[1] if isinstance(option, tuple) else option
            for option in control(builder, name).options]


def test_the_filter_offers_the_conversions_comparisons_and_the_blanks() -> None:
    builder = new_builder(EXAMPLE_TABLES)
    press(builder, "Filter")
    assert values_offered(builder, "Condition 1: comparison") == [
        *toolbox_module("formulas").COMPARISONS, "is blank", "is not blank"]


def test_the_totals_and_the_join_kinds_are_the_conversions_read_when_drawn(
        monkeypatch: pytest.MonkeyPatch) -> None:
    power_query = toolbox_module("power_query")
    monkeypatch.setitem(power_query.LIST_AGGREGATES, "List.NewlyLearnt", "SUM")
    builder = new_builder(EXAMPLE_TABLES)
    press(builder, "Group and total")
    assert values_offered(builder, "Total 1: kind") == [
        *power_query.LIST_AGGREGATES, "Count rows", "Count different values"]
    press(builder, "Join")
    assert values_offered(builder, "Keeping") == list(power_query.JOIN_KINDS)


def test_a_new_columns_panel_lists_the_functions_and_date_letters_the_conversion_reads(
        monkeypatch: pytest.MonkeyPatch) -> None:
    formulas = toolbox_module("formulas")
    monkeypatch.setitem(formulas.FUNCTIONS, "NEWLY_LEARNT", formulas.FUNCTIONS["ABS"])
    builder = new_builder(EXAMPLE_TABLES)
    press(builder, "New column")
    listed = set(re.findall(r"[\w.]+", words_of(builder.panel)))
    offered = {*formulas.FUNCTIONS, *(letters for letters, _ in formulas.DATE_LETTERS)}
    assert {name for name in offered if name not in listed} == set()


# --- What is drawn, saved and opened ----------------------------------------------------------

RUNS = "run_id,job_id,mins\n1,10,12\n2,10,3\n3,11,40"
TEAMS = "job_id,team\n10,data\n11,finance"
DAYS = "job_id,status,dt\n10,SUCCESS,2026-09-24\n10,FAILED,2026-09-25\n11,RETRY,2026-09-23"
Shape = tuple[str, dict[str, object]]


def pick(*columns: str, **renames: str) -> Shape:
    return "pick", {"columns": list(columns), "renames": renames}


def new_column(name: str, formula: str) -> Shape:
    return "new_column", {"name": name, "formula": formula}


def keep(column: str, comparison: str, value: str) -> Shape:
    return keeping("all", with_value(column, comparison, value))


def total(name: str, aggregate: str, column: str) -> Shape:
    """A total for each job_id."""
    return grouped(["job_id"], (name, aggregate, column))


def join(other: str, *columns: str) -> Shape:
    return "join", {"other": other, "keys": ["job_id"], "other_keys": ["job_id"],
                    "kind": "LeftOuter", "columns": list(columns)}


def stack(other: str) -> Shape:
    return "stack", {"other": other}


# What a user pastes and draws, and the Hive the conversion gives for the workbook saved.
DRAWN: dict[str, tuple[Work, dict[str, str]]] = {
    "pick": (Work({"runs": RUNS}, [pick("run_id", "mins", mins="minutes")]), {
        "result": "SELECT\n  run_id,\n  mins AS minutes\nFROM ops.runs"}),
    "a new column": (Work({"runs": RUNS}, [new_column("hours", "ROUND([@mins]/60, 1)")]), {
        "result": "SELECT\n  run_id,\n  job_id,\n  mins,\n  ROUND(mins / 60, 1) AS hours\n"
                  "FROM ops.runs"}),
    "a number": (Work({"runs": RUNS}, [keep("mins", ">", "10")]), {
        "result": "SELECT\n  run_id,\n  job_id,\n  mins\nFROM ops.runs\nWHERE\n  mins > 10"}),
    "group": (Work({"runs": RUNS}, [total("mins", "List.Sum", "mins")]), {
        "result": "SELECT\n  job_id,\n  SUM(mins) AS mins\nFROM ops.runs\nGROUP BY\n"
                  "  job_id"}),
    "true": (Work({"checks": "id,ok\n1,true\n2,false"}, [keep("ok", "=", "true")]), {
        "result": "SELECT\n  id,\n  ok\nFROM ops.checks\nWHERE\n  ok = TRUE"}),
    "false": (Work({"checks": "id,ok\n1,true\n2,false"}, [keep("ok", "=", "false")]), {
        "result": "SELECT\n  id,\n  ok\nFROM ops.checks\nWHERE\n  ok = FALSE"}),
    "true among other text": (
        Work({"checks": "id,ok\n1,true\n2,maybe"}, [keep("ok", "=", "true")]), {
            "result": "SELECT\n  id,\n  ok\nFROM ops.checks\nWHERE\n  ok = 'true'"}),
    "digits with a leading zero": (
        Work({"codes": "code\n001\n002"}, [keep("code", "=", "001")]), {
            "result": "SELECT\n  code\nFROM ops.codes\nWHERE\n  code = '001'"}),
    "digits in quotes": (
        Work({"codes": 'code\n"12"\n"13"'}, [keep("code", "=", "12")]), {
            "result": "SELECT\n  code\nFROM ops.codes\nWHERE\n  code = '12'"}),
    "digits beside a leading zero": (
        Work({"codes": "code\n001\n12"}, [keep("code", "=", "12")]), {
            "result": "SELECT\n  code\nFROM ops.codes\nWHERE\n  code = '12'"}),
    "digits too long for a number": (
        Work({"codes": "code\n12345678901234567890\n12345678901234567891"},
             [keep("code", "=", "12345678901234567890")]), {
            "result": "SELECT\n  code\nFROM ops.codes\nWHERE\n"
                      "  code = '12345678901234567890'"}),
    "zero and a decimal": (
        Work({"shares": "share\n0\n0.5"}, [keep("share", ">", "0.25")]), {
            "result": "SELECT\n  share\nFROM ops.shares\nWHERE\n  share > 0.25"}),
    "a join with a table named Source": (
        Work({"runs": RUNS, "Source": TEAMS}, [join("Source", "team")]), {
            "result": "SELECT\n  r.run_id,\n  r.job_id,\n  r.mins,\n  j.team\nFROM ops.runs AS "
                      "r\nLEFT JOIN ops.Source AS j\n  ON r.job_id = j.job_id"}),
    "a stack with a table named Source": (
        Work({"teams": TEAMS, "Source": TEAMS}, [stack("Source")]), {
            "result": "SELECT\n  job_id,\n  team\nFROM ops.teams\nUNION ALL\nSELECT\n"
                      "  job_id,\n  team\nFROM ops.Source"}),
    # The Table between the two queries is result_1, unless a table has that name.
    "a table named as SQL Builder names its own": (
        Work({"runs": RUNS, "Result_1": TEAMS},
             [keep("mins", ">", "10"), new_column("more", "[@mins]+1"),
              join("Result_1", "team")]), {
            "result": "WITH result_1_2 AS (\n  SELECT\n    r.run_id,\n    r.job_id,\n"
                      "    r.mins,\n    r.mins + 1 AS `more`\n  FROM (\n    SELECT\n"
                      "      run_id,\n      job_id,\n      mins\n    FROM ops.runs\n    WHERE\n"
                      "      mins > 10\n  ) AS r\n)\nSELECT\n  r.run_id,\n  r.job_id,\n"
                      "  r.mins,\n  r.`more`,\n  j.team\nFROM result_1_2 AS r\n"
                      "LEFT JOIN ops.Result_1 AS j\n  ON r.job_id = j.job_id"}),
    "a column named in other letters": (
        Work({"runs": RUNS}, [new_column("twice", "[@MINS]*2")]), {
            "result": "SELECT\n  run_id,\n  job_id,\n  mins,\n  mins * 2 AS twice\n"
                      "FROM ops.runs"}),
    "rows pasted from Excel": (
        Work({"people": "id\tname\n1\tSmith, Jo\n2\tLee"}, [keep("id", "=", "1")]), {
            "result": "SELECT\n  id,\n  name\nFROM ops.people\nWHERE\n  id = 1"}),
    "a tab inside a cell": (
        Work({"notes": 'id,note\n1,"a\tb"\n2,c'}, [keep("id", "=", "1")]), {
            "result": "SELECT\n  id,\n  note\nFROM ops.notes\nWHERE\n  id = 1"}),
}

# Rows for the Filter and the Group's fuller forms (ticket 55), a blank in most columns.
CELLS = "id,a,b,t\n1,5,5,x\n2,,,\n3,3,,y\n4,2,4,x"
ALL_OF_IT = "SELECT\n  id,\n  a,\n  b,\n  t\nFROM ops.cells\nWHERE\n"
EQUAL = "  (\n    a = b OR (\n      a IS NULL AND b IS NULL\n    )\n  )"
COUNTS = (("n", "Count rows", ""), ("kinds", "Count different values", "b"),
          ("total", "List.Sum", "a"))
COUNTED = "COUNT(*) AS n,\n  COUNT(DISTINCT b) AS kinds,\n  SUM(a) AS total\nFROM ops.cells"
# Each form: its shape, the M written for it after the rows before, the Hive, and the
# rows it keeps or makes, worked out by hand.
FORMS: dict[str, tuple[Shape, str, str, list[list[object]]]] = {
    "two columns": (
        keeping("all", with_column("a", "<", "b")), "each [a] < [b])",
        ALL_OF_IT + "  a < b", [[4, 2, 4, "x"]]),
    "two columns the same, blanks too": (
        keeping("all", with_column("a", "=", "b")), "each [a] = [b])",
        ALL_OF_IT + EQUAL, [[1, 5, 5, "x"], [2, None, None, None]]),
    "two columns that differ": (
        keeping("all", with_column("a", "<>", "b")), "each [a] <> [b])",
        ALL_OF_IT + "  (\n    a <> b OR (\n      a IS NULL\n    ) <> (\n      b IS NULL\n"
                    "    )\n  )", [[3, 3, None, "y"], [4, 2, 4, "x"]]),
    "a value that differs, blanks too": (
        keep("t", "<>", "x"), 'each [t] <> "x")',
        ALL_OF_IT + "  (\n    t <> 'x' OR t IS NULL\n  )",
        [[2, None, None, None], [3, 3, None, "y"]]),
    "is blank": (
        keeping("all", blank("b")), "each [b] = null)", ALL_OF_IT + "  b IS NULL",
        [[2, None, None, None], [3, 3, None, "y"]]),
    "is not blank": (
        keeping("all", blank("a", is_blank=False)), "each [a] <> null)",
        ALL_OF_IT + "  NOT a IS NULL",
        [[1, 5, 5, "x"], [3, 3, None, "y"], [4, 2, 4, "x"]]),
    "all of three": (
        keeping("all", with_value("a", ">", "1"), blank("b", is_blank=False),
                with_value("t", "=", "x")),
        'each [a] > 1 and [b] <> null and [t] = "x")',
        ALL_OF_IT + "  a > 1 AND NOT b IS NULL AND t = 'x'",
        [[1, 5, 5, "x"], [4, 2, 4, "x"]]),
    "any of two": (
        keeping("any", with_value("a", ">", "4"), with_value("t", "=", "y")),
        'each [a] > 4 or [t] = "y")', ALL_OF_IT + "  a > 4 OR t = 'y'",
        [[1, 5, 5, "x"], [3, 3, None, "y"]]),
    "all, with any of a group": (
        keeping("all", with_column("a", "=", "b"),
                inside(with_value("t", "=", "x"), blank("t"))),
        'each [a] = [b] and ([t] = "x" or [t] = null))',
        ALL_OF_IT + EQUAL + " AND (\n    t = 'x' OR t IS NULL\n  )",
        [[1, 5, 5, "x"], [2, None, None, None]]),
    "any, with all of a group": (
        keeping("any", with_column("a", "<", "b"),
                inside(with_value("t", "=", "y"), blank("b"))),
        'each [a] < [b] or ([t] = "y" and [b] = null))',
        ALL_OF_IT + "  a < b OR t = 'y' AND b IS NULL",
        [[3, 3, None, "y"], [4, 2, 4, "x"]]),
    "several totals": (
        grouped(["t"], *COUNTS),
        '{"t"}, {{"n", each Table.RowCount(_), type number}, '
        '{"kinds", each List.Count(List.Distinct([b])), type number}, '
        '{"total", each List.Sum([a]), type number}})',
        f"SELECT\n  t,\n  {COUNTED}\nGROUP BY\n  t",
        [["x", 2, 2, 7], [None, 1, 0, None], ["y", 1, 0, 3]]),
    "the whole table": (
        grouped([], *COUNTS, ("most", "List.Max", "a")),
        '{}, {{"n", each Table.RowCount(_), type number}, ',
        "SELECT\n  COUNT(*) AS n,\n  COUNT(DISTINCT b) AS kinds,\n  SUM(a) AS total,\n"
        "  MAX(a) AS most\nFROM ops.cells", [[4, 2, 10, 5]]),
}
DRAWN |= {f"form: {name}": (Work({"cells": CELLS}, [shape]), {"result": text})
          for name, (shape, _, text, _) in FORMS.items()}

# Rows for the shapes that read a row's group (ticket 56): two of job 10 tie on dt, two rows
# have no job, one of them no dt, and job 11's mins is blank.
RANKED = ("id,job,mins,dt\n1,10,5,2026-09-01\n2,10,7,2026-09-02\n3,10,1,2026-09-02\n4,,2,\n"
          "5,,3,2026-09-01\n6,11,,2026-09-03")
EVERY = "  id,\n  job,\n  mins,\n  dt"
NEWEST, OLDEST = ("dt", "descending"), ("dt", "ascending")


def numbered_hive(given: str, over: str, where: str) -> str:
    """The Hive of a Keep of RANKED's rows, numbered by the window `over`."""
    columns = ("job", "id") if "PARTITION" in over else ("id", "job")
    listed = "".join(f"    {column},\n" for column in (*columns, "mins", "dt"))
    return (f"SELECT\n{given}\nFROM (\n  SELECT\n{listed}    ROW_NUMBER() OVER ({over}) "
            f"AS n\n  FROM ops.ranked\n) AS r\nWHERE\n  n {where}")


SO_FAR = "RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW"
# As sqlglot lays out a window too long for its line.
LAID_OUT = ("SUM(mins) OVER (\n    PARTITION BY job\n    ORDER BY dt DESC\n    RANGE BETWEEN "
            "UNBOUNDED PRECEDING AND CURRENT ROW\n  )")
# Each choice of the two shapes: its Hive, and the rows it gives, worked out by hand; of a
# Compare, its column's value for the rows 1 to 6.
GROUPS: dict[str, tuple[Shape, str, list[object]]] = {
    "the latest row": (
        keeping_first(1, ["job"], NEWEST, ("id", "descending")),
        numbered_hive(EVERY, "PARTITION BY job ORDER BY dt DESC, id DESC", "= 1"),
        [[3, 10, 1, "2026-09-02"], [5, None, 3, "2026-09-01"], [6, 11, None, "2026-09-03"]]),
    "the first two rows, numbered": (
        keeping_first(2, ["job"], OLDEST, ("id", "descending"), number="n"),
        numbered_hive(EVERY + ",\n  n", "PARTITION BY job ORDER BY dt, id DESC", "<= 2"),
        [[1, 10, 5, "2026-09-01", 1], [3, 10, 1, "2026-09-02", 2], [4, None, 2, None, 1],
         [5, None, 3, "2026-09-01", 2], [6, 11, None, "2026-09-03", 1]]),
    "the first rows of the whole table": (
        keeping_first(2, [], ("mins", "descending")),
        numbered_hive(EVERY, "ORDER BY mins DESC", "<= 2"),
        [[1, 10, 5, "2026-09-01"], [2, 10, 7, "2026-09-02"]]),
    "a running total": (
        compared("x", "running total", ["job"], OLDEST, column="mins"),
        f"SUM(mins) OVER (PARTITION BY job ORDER BY dt {SO_FAR})", [5, 13, 13, 2, 5, None]),
    "a running total, newest first": (
        compared("x", "running total", ["job"], NEWEST, column="mins"),
        LAID_OUT, [13, 8, 8, 5, 3, None]),
    "a running total of the whole table": (
        compared("x", "running total", [], OLDEST, column="mins"),
        f"SUM(mins) OVER (ORDER BY dt {SO_FAR})", [10, 18, 18, 2, 10, 18]),
    "a rank": (
        compared("x", "rank", ["job"], NEWEST),
        "RANK() OVER (PARTITION BY job ORDER BY dt DESC)", [3, 1, 1, 2, 1, 1]),
    "a rank, smallest first": (
        compared("x", "rank", [], ("mins", "ascending")),
        "RANK() OVER (ORDER BY mins)", [5, 6, 2, 3, 4, 1]),
    "a row number": (
        compared("x", "row number", ["job"], NEWEST, ("id", "ascending")),
        "ROW_NUMBER() OVER (PARTITION BY job ORDER BY dt DESC, id)", [3, 1, 2, 2, 1, 1]),
    "a group's total": (
        compared("x", "group's total", ["job"], column="mins"),
        "COALESCE(SUM(mins) OVER (PARTITION BY job), 0)", [13, 13, 13, 5, 5, 0]),
    "a group's total by two columns": (
        compared("x", "group's total", ["job", "dt"], column="mins"),
        "COALESCE(SUM(mins) OVER (PARTITION BY job, dt), 0)", [5, 8, 8, 2, 3, 0]),
    "the whole table's total": (
        compared("x", "group's total", [], column="mins"), "SUM(mins) OVER ()", [18] * 6),
}
DRAWN |= {f"group: {name}": (Work({"ranked": RANKED}, [shape]), {
    "result": text if shape[0] == "keep"
    else f"SELECT\n{EVERY},\n  {text} AS x\nFROM ops.ranked"})
    for name, (shape, text, _) in GROUPS.items()}
EXAMPLES = ROOT / "copilot" / "examples"


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_the_workbook_saved_converts_to_the_hive_drawn(drawn: str) -> None:
    work, expected = DRAWN[drawn]
    assert hive(run_work(work).workbook) == expected


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_each_drawing_drawn_in_its_panels_gives_the_same_hive_and_rows(drawn: str) -> None:
    work, expected = DRAWN[drawn]
    shown = run_work(drawn_in_panels(work))
    assert shown.kinds == [kind for kind, _ in work.shapes]
    assert hive(shown.workbook) == expected
    assert_shows_the_toolboxs_answer(shown)


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_a_workbook_saved_opens_and_saves_the_same_hive(
        drawn: str) -> None:
    work, expected = DRAWN[drawn]
    opened = run_work(Work(opened=run_work(work).workbook))
    assert hive(opened.workbook) == expected


@pytest.mark.parametrize("name", list(EDITS))
def test_a_copilot_example_opened_and_saved_keeps_its_hive(name: str) -> None:
    example = (EXAMPLES / name).read_bytes()
    assert hive(run_work(Work(opened=example)).workbook) == hive(example)


@pytest.mark.parametrize("name", list(EDITS))
def test_a_formula_changed_in_a_copilot_example_changes_its_hive_alone(
        name: str) -> None:
    column, old, new = EDITS[name]
    example = (EXAMPLES / name).read_bytes()
    edited = run_work(Work(opened=example, formulas=[(column, old, new)]))
    assert hive(edited.workbook) == {final: text.replace(old, new)
                                     for final, text in hive(example).items()}


# --- The Hive and the rows are the Toolbox's (toolbox-9-build ticket 58) ---------------------

# A formula of each function the conversion reads, over the table `runs`.
FUNCTION_ROWS = {
    "runs": "job_id,status,code,mins,dt\n10,SUCCESS,007,12,2026-09-24\n"
            "10,FAILED,012,3,2026-09-25\n11,RETRY,100,40,2026-09-23",
    "teams": TEAMS,
}
FORMULAS = {
    "ABS": "ABS(-[@mins])", "AND": "AND([@mins]>5,[@job_id]=10)",
    "AVERAGEIF": "AVERAGEIF(runs[job_id],[@job_id],runs[mins])",
    "AVERAGEIFS": "AVERAGEIFS(runs[mins],runs[job_id],[@job_id])",
    "CONCAT": 'CONCAT([@status],"!")', "CONCATENATE": 'CONCATENATE([@status],"-",[@job_id])',
    "COUNTIF": "COUNTIF(runs[job_id],[@job_id])",
    "COUNTIFS": "COUNTIFS(runs[job_id],[@job_id])", "DATE": "DATE(2026,9,24)",
    "DATEDIF": 'DATEDIF([@dt],TODAY(),"d")', "DAY": "DAY([@dt])", "EDATE": "EDATE([@dt],1)",
    "EOMONTH": "EOMONTH([@dt],0)", "FIND": 'FIND("E",[@status])',
    "IF": 'IF([@mins]>10,"long","short")', "IFERROR": "IFERROR(60/[@mins],0)",
    "IFNA": 'IFNA(XLOOKUP([@job_id],teams[job_id],teams[team]),"none")',
    "IFS": 'IFS([@mins]>10,"long",TRUE,"short")',
    "INDEX": "INDEX(teams[team],MATCH([@job_id],teams[job_id],0))", "INT": "INT([@mins]/5)",
    "ISBLANK": "ISBLANK([@status])", "ISNUMBER": 'ISNUMBER(SEARCH("e",[@status]))',
    "LEFT": "LEFT([@status],2)", "LEN": "LEN([@status])", "LOWER": "LOWER([@status])",
    "MAX": "MAX([@mins],[@job_id])", "MAXIFS": "MAXIFS(runs[mins],runs[job_id],[@job_id])",
    "MID": "MID([@status],2,3)", "MIN": "MIN([@mins],[@job_id])",
    "MINIFS": "MINIFS(runs[mins],runs[job_id],[@job_id])", "MOD": "MOD([@mins],5)",
    "MONTH": "MONTH([@dt])", "NOT": "NOT([@mins]>10)", "OR": "OR([@mins]>10,[@job_id]=11)",
    "POWER": "POWER([@mins],2)", "PROPER": "PROPER([@status])",
    "RANK": "RANK([@mins],runs[mins])", "RANK.EQ": "RANK.EQ([@mins],runs[mins])",
    "RIGHT": "RIGHT([@status],2)", "ROUND": "ROUND([@mins]/7,1)",
    "SEARCH": 'SEARCH("e",[@status])', "SQRT": "SQRT([@mins])",
    "SUBSTITUTE": 'SUBSTITUTE([@status],"E","_")',
    "SUMIF": "SUMIF(runs[job_id],[@job_id],runs[mins])",
    "SUMIFS": "SUMIFS(runs[mins],runs[job_id],[@job_id])",
    "SUMPRODUCT": "SUMPRODUCT((runs[job_id]=[@job_id])*runs[mins])",
    "SWITCH": 'SWITCH([@job_id],10,"ten","other")', "TEXT": 'TEXT([@dt],"yyyy-mm")',
    "TEXTJOIN": 'TEXTJOIN("-",TRUE,[@status],[@job_id])', "TODAY": "TODAY()-[@dt]",
    "TRIM": "TRIM([@status])", "UPPER": "UPPER([@status])", "VALUE": "VALUE([@code])",
    "VLOOKUP": "VLOOKUP([@job_id],teams,2,FALSE)", "WEEKDAY": "WEEKDAY([@dt])",
    "XLOOKUP": "XLOOKUP([@job_id],teams[job_id],teams[team])", "YEAR": "YEAR([@dt])",
}


def drawn_with(function: str) -> Work:
    """A New column of `function`'s formula."""
    return Work(FUNCTION_ROWS, [new_column("x", FORMULAS[function])])


def assert_shows_the_toolboxs_answer(shown: Shown) -> None:
    """The Hive beside the drawing is the conversion's of the workbook saved, and the
    answer shown is the Toolbox's of that workbook."""
    expected = hive(shown.workbook)
    assert shown.answer is not None, "the Toolbox was asked nothing"
    finals = shown.answer["finals"]
    assert {name: each["hive_text"] for name, each in finals.items()} == expected
    for text in expected.values():
        assert text in shown.hive
    again = toolbox_answer(shown.workbook)
    assert shown.answer["finals"] == again["finals"]


def test_there_is_a_formula_here_for_each_function_the_conversion_reads() -> None:
    assert set(FORMULAS) == set(toolbox_module("formulas").FUNCTIONS)


@pytest.mark.parametrize("function", list(FORMULAS))
def test_each_functions_hive_and_rows_are_the_toolboxs(function: str) -> None:
    assert_shows_the_toolboxs_answer(run_work(drawn_with(function)))


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_each_drawings_hive_and_rows_are_the_toolboxs(drawn: str) -> None:
    assert_shows_the_toolboxs_answer(run_work(DRAWN[drawn][0]))


@pytest.mark.parametrize("name", list(EDITS))
def test_a_copilot_examples_hive_and_rows_are_the_toolboxs(name: str) -> None:
    assert_shows_the_toolboxs_answer(
        run_work(Work(opened=(EXAMPLES / name).read_bytes())))


# Each step over rows whose result, worked out, holds a text its questions don't.
WORKED_OUT: dict[str, tuple[Shape, str]] = {
    "new_column": (new_column("x", "[@mins]*7"), "84"),
    "filter": (keep("mins", ">", "10"), "40"),
    "group": (total("t", "List.Sum", "mins"), "15"),
    "join": (join("teams", "team"), "finance"),
    "stack": (stack("more"), "777"),
    "pick": (pick("run_id", "mins", mins="minutes"), "12"),
    "keep": (keeping_first(1, ["job_id"], ("mins", "descending")), "40"),
    "compare": (compared("x", "group's total", ["job_id"], column="mins"), "15"),
}
TABLES = {"runs": RUNS, "teams": TEAMS, "more": "run_id,job_id,mins\n9,10,777"}


@pytest.mark.parametrize("kind", list(WORKED_OUT))
def test_a_shapes_panel_shows_the_rows_the_toolbox_worked_out(kind: str) -> None:
    shape, value = WORKED_OUT[kind]
    shown = run_work(Work(TABLES, [shape]))
    assert shown.answer is not None, "the Toolbox was asked nothing"
    assert value in shown.panels[0]


def test_a_value_the_toolbox_cannot_work_out_shows_as_unknown_with_why() -> None:
    shown = run_work(Work({"days": DAYS}, [new_column("x", "PROPER([@status])")]))
    assert shown.answer is not None, "the Toolbox was asked nothing"
    after = shown.answer["shapes"][0]
    assert after["unknown"] and after["unknown"] in shown.panels[0]
    assert "?" in shown.panels[0]


def test_a_shapes_panel_holds_the_hive_up_to_there() -> None:
    shown = run_work(Work({"runs": RUNS}, [
        keep("mins", ">", "10"), pick("job_id", "mins"), total("t", "List.Sum", "mins")]))
    assert shown.answer is not None, "the Toolbox was asked nothing"
    assert len(shown.answer["shapes"]) == 3
    *earlier, last = zip(shown.answer["shapes"], shown.panels, strict=True)
    for after, panel in earlier:
        assert after["hive_text"] in panel
    # The last shape's is beside the drawing already, so its panel doesn't show it again.
    after, panel = last
    assert after["hive_text"] in shown.hive and "SELECT" not in panel


# --- Fuller filters and groups (toolbox-9-build ticket 55) -----------------------------------


def result_query(workbook: bytes) -> str:
    """The M of the query that gives the workbook's result."""
    return next(query.m for query in read_workbook(workbook).queries if query.name == "result")


@pytest.mark.parametrize("form", list(FORMS))
def test_each_form_writes_its_m_and_shows_the_rows_its_hive_gives(form: str) -> None:
    shape, m, _, rows = FORMS[form]
    shown = run_work(Work({"cells": CELLS}, [shape]))
    assert m in result_query(shown.workbook)
    assert shown.answer is not None, "the Toolbox was asked nothing"
    result = shown.answer["finals"]["result"]
    assert result["unknown"] == ""
    assert sorted(result["rows"], key=repr) == sorted(rows, key=repr)


@pytest.mark.parametrize("form", list(FORMS))
def test_each_form_opens_as_the_shape_drawn(form: str) -> None:
    shape = FORMS[form][0]
    opened = run_work(Work(opened=run_work(
        Work({"cells": CELLS}, [shape])).workbook))
    again = run_work(Work({"cells": CELLS}, [shape]))
    assert opened.kinds == [shape[0]]
    assert result_query(opened.workbook) == result_query(again.workbook)


def test_a_filter_after_a_group_reads_its_totals() -> None:
    shown = run_work(Work({"cells": CELLS}, [
        grouped(["t"], *COUNTS),
        keeping("any", with_column("n", "=", "kinds"), blank("total"))]))
    assert sorted(shown.answer["finals"]["result"]["rows"], key=repr) == [
        ["x", 2, 2, 7], [None, 1, 0, None]]


def opened_with(*steps: str) -> bytes:
    """A workbook of one query over job_runs: its Source, then `steps`, each with its name."""
    lines = [f"Source = {table('job_runs')}", *steps]
    last = steps[-1].partition(" = ")[0]
    query = "let\n    " + ",\n    ".join(lines) + f"\nin\n    {last}"
    result = ExcelTable("result", RUN_COLUMNS, STEPS["filter"][1],
                        loaded_by="result")
    return saved(FormulaWorkbook((runs_table(), result), queries=(("result", query),),
                                 queries_on_sheet=True))


# As Copilot drafts them from file 12's words: no type, or another, an only total with no list
# around it, a key with none, and _[c].
DRAFTED = {
    "a filter, a count, a filter of the count": (
        'Ok = Table.SelectRows(Source, each [status] <> null\n      and [status] <> "TEST")',
        'Grouped = Table.Group(Ok, {"job_id"}, {{"runs", each Table.RowCount(_)}})',
        "Busy = Table.SelectRows(Grouped, each [runs] > 1)"),
    "and binding before or": (
        'Ok = Table.SelectRows(Source, each [status] = "FAILED" or [duration_mins] > 5 '
        "and [duration_mins] < 60)",),
    "brackets that change nothing": (
        'Ok = Table.SelectRows(Source, each ([status] = "FAILED") or ([duration_mins] > 5 '
        'or [dt] = null))',),
    "types, and _[c]": (
        'Ok = Table.SelectRows(Source, each _[duration_mins] >= _[job_id])',
        'Grouped = Table.Group(Ok, "job_id", {{"runs", each Table.RowCount(_), Int64.Type}, '
        '{"kinds", each List.Count(List.Distinct(_[status])), Int64.Type}, '
        '{"longest", each List.Max([duration_mins]), type nullable number}})'),
    "one total alone": (
        'Grouped = Table.Group(Source, {}, {"runs", each Table.RowCount(_)})',),
    "a compare with empty text": ('Ok = Table.SelectRows(Source, each [status] <> "")',),
}


@pytest.mark.parametrize("draft", list(DRAFTED))
def test_a_workbook_drafted_in_file_12s_words_opens_as_shapes_that_save_its_hive(
        draft: str) -> None:
    steps = DRAFTED[draft]
    example = opened_with(*steps)
    opened = run_work(Work(opened=example))
    assert len(opened.kinds) == len(steps), opened.opened
    assert hive(opened.workbook) == hive(example)
    assert_shows_the_toolboxs_answer(opened)


@pytest.mark.parametrize("step", [
    'Ok = Table.SelectRows(Source, each [job_id] = 1 or ([job_id] = 2 and ([job_id] = 3 or '
    '[job_id] = 4)))',
    "Ok = Table.SelectRows(Source, each [job_id] < null)",
    'Grouped = Table.Group(Source, {"job_id"}, {{"runs", each List.Count([status])}})',
], ids=["a group in a group", "less than a blank", "a count of filled cells"])
def test_a_form_no_shape_draws_is_named_and_left_unopened(step: str) -> None:
    shown = run_work(Work(opened=opened_with(step)))
    assert f"at its step {step.partition(' = ')[0]}" in shown.opened
    assert shown.kinds == []


def test_a_drawing_saved_before_conditions_and_totals_opens_and_saves_the_same() -> None:
    # The M written before ticket 55, for one comparison and one total.
    steps = ('Filtered = Table.SelectRows(Source, each [status] = "SUCCESS")',
             'Grouped = Table.Group(Filtered, {"job_id"}, {{"mins", each '
             'List.Sum([duration_mins]), type number}})')
    example = opened_with(*steps)
    opened = run_work(Work(opened=example))
    assert result_query(opened.workbook) == result_query(example)
    assert hive(opened.workbook) == hive(example)


def test_the_last_condition_of_a_group_taken_out_takes_the_group() -> None:
    shape = keeping("all", inside(blank("a")), with_value("t", "=", "x"))
    shown = run_work(Work({"cells": CELLS}, [shape],
                                acts=[("press", 0, "Take condition 1.1 out")]))
    assert shown.shapes[0] == keep("t", "=", "x")[1]


def test_all_changed_to_any_changes_the_group_inside_it_to_all() -> None:
    shape = keeping("all", blank("a"), inside(with_value("t", "=", "x"), blank("b")))
    shown = run_work(Work({"cells": CELLS}, [shape], acts=[
        ("set", 0, "Which conditions", "any")]))
    assert 'each [a] = null or ([t] = "x" and [b] = null)' in result_query(shown.workbook)


@pytest.mark.parametrize(("shape", "words"), [
    (keeping("all", with_value("t", "=", "x"), with_value("a", ">", "")),
     ["condition 2", "compare a with"]),
    (keeping("any", blank("t"), inside(blank("b"), with_column("a", ">", ""))),
     ["condition 2.2", "compare a with"]),
    (grouped(["t"], ("n", "Count rows", ""), ("most", "List.Max", "")), ["total most"]),
    (grouped(["t"], ("n", "Count rows", ""), ("", "List.Max", "a")), ["name"]),
    (grouped(["t"], ("n", "Count rows", ""), ("N", "List.Max", "a")),
     ["another name for N"]),
    (grouped(["t"], ("T", "Count rows", "")), ["another name for T"]),
], ids=["no value", "no column inside", "no column", "no name", "a name twice", "a key's name"])
def test_an_unfinished_condition_or_total_is_named_by_its_place(
        shape: Shape, words: list[str]) -> None:
    assert_refused(run_work(Work({"cells": CELLS}, [shape])), *words)


@pytest.mark.parametrize("shape", [
    keeping("all", blank("a"), with_column("a", "<", "b")),
    keeping("any", blank("a"), inside(blank("b"), blank("a"))),
    grouped(["t"], ("n", "Count rows", ""), ("most", "List.Max", "b")),
], ids=["compared with", "in a group", "a second total"])
def test_each_column_a_filter_or_group_reads_is_missed_when_gone(
        shape: Shape) -> None:
    shown = run_work(Work({"cells": CELLS}, [pick("id", "a", "t"), shape]))
    assert_refused(shown, "the column b")
    assert "Shape 1, Pick and rename, leaves it out" in shown.panels[1]


def test_a_total_that_counts_rows_reads_no_column() -> None:
    # The column chosen before the kind was changed stays, in case it is changed back.
    shown = run_work(Work({"cells": CELLS}, [
        pick("id", "t"), grouped(["t"], ("n", "Count rows", "b"))]))
    assert "COUNT(*) AS n" in hive(shown.workbook)["result"]


# --- The first rows of a group, and a row compared with its group (ticket 56) ----------------


@pytest.mark.parametrize("choice", list(GROUPS))
def test_each_choice_shows_the_rows_worked_out_by_hand(choice: str) -> None:
    shape, _, expected = GROUPS[choice]
    shown = run_work(Work({"ranked": RANKED}, [shape]))
    result = shown.answer["finals"]["result"]
    assert (result["unknown"], result["refused"]) == ("", [])
    rows = sorted(result["rows"])
    assert (rows if shape[0] == "keep" else [row[-1] for row in rows]) == expected


@pytest.mark.parametrize("choice", list(GROUPS))
def test_each_choice_opens_as_the_shape_drawn(choice: str) -> None:
    shape = GROUPS[choice][0]
    drawn = run_work(Work({"ranked": RANKED}, [shape])).workbook
    opened = run_work(Work(opened=drawn))
    assert (opened.kinds, opened.shapes) == ([shape[0]], [shape[1]])
    assert opened.workbook == drawn


BY_DAY_AND_MINS = (NEWEST, ("mins", "descending"))
# The five choices, over rows whose dt and mins tell every row of a job apart.
CHOICES: dict[str, Shape] = {
    "keep": keeping_first(1, ["job"], *BY_DAY_AND_MINS),
    "running total": compared("x", "running total", ["job"], OLDEST, column="mins"),
    "rank": compared("x", "rank", ["job"], NEWEST),
    "row number": compared("x", "row number", ["job"], *BY_DAY_AND_MINS),
    "group's total": compared("x", "group's total", ["job"], column="mins"),
}
MORE = "id,job,mins,dt\n7,10,9,2026-09-04\n8,,4,2026-09-01"
OWNERS = "job,team\n10,data\n12,growth"
JOINED_ON_JOB: Shape = ("join", {"other": "owners", "keys": ["job"], "other_keys": ["job"],
                                 "kind": "LeftOuter", "columns": ["team"]})
NEIGHBOURS: dict[str, Shape] = {
    "pick": pick("id", "job", "mins", "dt"), "new column": new_column("more", "[@id]*2"),
    "filter": keep("mins", ">", "1"), "join": JOINED_ON_JOB, "stack": stack("more_runs"),
    "group": grouped(["job", "dt"], ("mins", "List.Max", "mins")),
}
AFTER: dict[str, Shape] = {
    "pick": pick("job", "mins", mins="minutes"), "new column": new_column("more", "[@mins]*2"),
    "filter": keep("mins", ">", "1"), "join": JOINED_ON_JOB,
    "group": grouped(["job"], ("rows_left", "Count rows", ""), ("most", "List.Max", "mins")),
}
# What each choice made, read by the shape after it.
READING_IT: dict[str, Shape] = {
    "a filter": keep("x", "<=", "2"), "a new column": new_column("more", "[@x]*2"),
    "a group": grouped(["job"], ("total", "List.Sum", "x")),
    "a rank": compared("y", "rank", [], ("x", "descending")),
    "a running total": compared("y", "running total", [], ("x", "ascending"), column="x"),
    "a keep": keeping_first(1, [], ("x", "descending"), ("dt", "descending"),
                            ("mins", "descending")),
}
Rows = list[dict[str, object]]


def pasted_rows(csv: str) -> Rows:
    """The rows of a table above: its numbers as numbers, and its blanks as None."""
    header, *lines = [line.split(",") for line in csv.split("\n")]
    return [{name: int(cell) if cell.isdigit() else cell or None
             for name, cell in zip(header, line, strict=True)} for line in lines]


def added_up(rows: Rows, column: str) -> object:
    values = [row[column] for row in rows if row[column] is not None]
    return sum(values) if values else None


def in_order(rows: Rows, order: list[dict[str, str]]) -> Rows:
    """The rows in order, a blank the smallest value of all."""
    found = list(rows)
    for each in reversed(order):
        def place(row: dict[str, object], column: str = each["column"]) -> tuple[object, ...]:
            return (True, row[column]) if row[column] is not None else (False,)
        found.sort(key=place, reverse=each["direction"] == "descending")
    return found


def compared_value(row: dict[str, object], members: Rows, answers: dict[str, object]) -> object:
    """What a Compare works out for a row, from its group's `members`."""
    if answers["comparison"] == "group's total":
        total = added_up(members, answers["column"])
        return 0 if total is None and answers["keys"] else total
    order = answers["order"]
    ranked = in_order(members, order)
    tied = [place for place, each in enumerate(ranked)
            if all(each[one["column"]] == row[one["column"]] for one in order)]
    if answers["comparison"] == "running total":
        return added_up(ranked[:tied[-1] + 1], answers["column"])
    return tied[0] + 1


def rows_after(shape: Shape, rows: Rows) -> Rows:
    """The rows after a shape, worked out here, apart from the Toolbox."""
    kind, answers = shape
    if kind in ("keep", "compare", "group"):
        return rows_of_groups(kind, answers, rows)
    found = [dict(row) for row in rows]
    if kind == "pick":
        found = [{answers["renames"].get(name, name): row[name] for name in answers["columns"]}
                 for row in rows]
    if kind == "new_column":
        # Excel reads a cell pasted blank as 0; a running total of blanks alone is NULL.
        read = answers["formula"][2:].partition("]")[0]
        blank_is = 0 if read in ("id", "mins") else None
        found = [{**row, answers["name"]: blank_is if row[read] is None else row[read] * 2}
                 for row in rows]
    if kind == "filter":
        [test] = answers["conditions"]["items"]
        limit, is_more = int(test["value"]), test["comparison"] == ">"
        found = [row for row in rows if row[test["column"]] is not None and (
            row[test["column"]] > limit if is_more else row[test["column"]] <= limit)]
    if kind == "join":
        teams = {row["job"]: row["team"] for row in pasted_rows(OWNERS)}
        found = [{**row, "team": teams.get(row["job"])} for row in rows]
    if kind == "stack":
        found += pasted_rows(MORE)
    return found


def rows_of_groups(kind: str, answers: dict[str, object], rows: Rows) -> Rows:
    """The rows after a Keep, a Compare, or a Group and total."""
    groups: dict[tuple[object, ...], Rows] = {}
    for row in rows:
        groups.setdefault(tuple(row[key] for key in answers["keys"]), []).append(row)
    if kind == "keep":
        number = answers["number"]
        return [{**row, number["name"]: place} if number["keeps"] else row
                for members in groups.values() for place, row in enumerate(
                    in_order(members, answers["order"])[:int(answers["count"])], start=1)]
    if kind == "compare":
        return [{**row, answers["name"]: compared_value(row, members, answers)}
                for members in groups.values() for row in members]
    return [dict(zip(answers["keys"], values)) | {
        total["name"]: total_of(members, total) for total in answers["totals"]}
        for values, members in groups.items()]


def total_of(rows: Rows, total: dict[str, str]) -> object:
    if total["kind"] == "Count rows":
        return len(rows)
    if total["kind"] == "List.Sum":
        return added_up(rows, total["column"])
    return max((row[total["column"]] for row in rows if row[total["column"]] is not None),
               default=None)


def assert_gives_the_rows_worked_out_here(shapes: list[Shape]) -> None:
    """The rows shown, after each shape too, are `rows_after`'s; and the workbook opens as the
    same shapes, and saves the same."""
    sources = {"ranked": RANKED, "more_runs": MORE, "owners": OWNERS}
    shown = run_work(Work(sources, shapes))
    rows = pasted_rows(RANKED)
    for shape, result in zip(shapes, shown.answer["shapes"], strict=True):
        rows = rows_after(shape, rows)
        assert (result["unknown"], result["refused"]) == ("", [])
        assert [name for name, _ in result["columns"]] == list(rows[0])
        assert sorted(result["rows"], key=repr) == sorted(
            (list(row.values()) for row in rows), key=repr), result["hive_text"]
    opened = run_work(Work(opened=shown.workbook))
    for answers in opened.shapes:
        if "number" in answers and not answers["number"]["keeps"]:
            answers["number"]["name"] = "n"  # any name no column has, as no row shows it
    assert opened.shapes == [answers for _, answers in shapes], opened.opened
    assert hive(opened.workbook) == hive(shown.workbook)


@pytest.mark.parametrize("neighbour", list(NEIGHBOURS))
@pytest.mark.parametrize("choice", list(CHOICES))
def test_each_choice_after_each_shape(choice: str, neighbour: str) -> None:
    assert_gives_the_rows_worked_out_here([NEIGHBOURS[neighbour], CHOICES[choice]])


@pytest.mark.parametrize("neighbour", list(AFTER))
@pytest.mark.parametrize("choice", list(CHOICES))
def test_each_choice_before_each_shape(choice: str, neighbour: str) -> None:
    assert_gives_the_rows_worked_out_here([CHOICES[choice], AFTER[neighbour]])


@pytest.mark.parametrize("reader", list(READING_IT))
@pytest.mark.parametrize("choice", [name for name in CHOICES if name != "keep"])
def test_a_shape_reads_the_column_each_choice_made(
        choice: str, reader: str) -> None:
    assert_gives_the_rows_worked_out_here([CHOICES[choice], READING_IT[reader]])


@pytest.mark.parametrize("choice", list(CHOICES))
def test_each_choice_after_a_keep_and_in_a_long_line(choice: str) -> None:
    kind, answers = CHOICES[choice]
    renamed = answers if kind == "keep" else {**answers, "name": "y"}
    assert_gives_the_rows_worked_out_here([
        CHOICES["row number"], keeping_first(2, ["job"], ("x", "ascending"), number="n"),
        (kind, renamed)])
    assert_gives_the_rows_worked_out_here([
        NEIGHBOURS["join"], NEIGHBOURS["filter"], CHOICES[choice], AFTER["pick"]])


def test_a_keep_takes_its_number_out_under_a_name_no_column_has() -> None:
    shown = run_work(Work({"runs": "rows,n,v\n1,2,3\n1,5,9"}, [
        keeping_first(1, ["rows"], ("v", "descending"))]))
    assert shown.answer["finals"]["result"]["rows"] == [[1, 5, 9]]
    assert "AS n_2" in hive(shown.workbook)["result"]


@pytest.mark.parametrize(("shape", "words"), [
    (keeping_first(1, ["job"], NEWEST), "Hive may keep either"),
    (keeping_first(2, ["job"], NEWEST), ""),  # both of the rows that tie are kept
    (keeping_first(2, ["job"], NEWEST, number="place"), "Hive may number either first"),
    (keeping_first(1, ["job"], OLDEST), ""),  # the rows that tie are both left out
    (keeping_first(1, ["job"], OLDEST, number="place"), ""),
    (keeping_first(1, ["job"], NEWEST, ("id", "ascending")), ""),
    (compared("x", "row number", ["job"], NEWEST), "Hive may number either first"),
    (compared("x", "row number", ["job"], NEWEST, ("id", "ascending")), ""),
])
def test_rows_that_tie_are_said_where_hive_may_choose(
        shape: Shape, words: str) -> None:
    for before in ([], [keep("id", ">", "0")], [new_column("more", "[@id]*2")]):
        shown = run_work(Work({"ranked": RANKED}, [*before, shape]))
        tied = shown.answer["shapes"][-1]["tied"]
        assert words in tied and tied in shown.panels[-1]
        assert bool(tied) == bool(words)
        assert ("add another column to order by" in shown.panels[-1]) == bool(words)


def test_the_panel_says_what_tied_rows_give_a_running_total_and_a_rank() -> None:
    shown = run_work(Work({"ranked": RANKED}, [
        CHOICES["running total"], compared("y", "rank", ["job"], NEWEST)]))
    assert "tie are added together" in shown.panels[0]
    assert "tie get the same rank" in shown.panels[1]


# As Copilot drafts it from file 12's S2: the group, its rows, the filter, each a step.
INDEXED = ('Grouped = Table.Group(Source, {"run_id"}, {{"rows", each '
           'Table.AddIndexColumn(Table.Sort(_, {{"dt", Order.Descending}}), "n", 1, 1), '
           "type table}})")
OF_A_RUN = '"job_id", "status", "duration_mins", "avg_retry_secs", "dt"'
EXPANDED = f'Expanded = Table.ExpandTableColumn(Grouped, "rows", {{{OF_A_RUN}, "n"}})'
LATEST = "Latest = Table.SelectRows(Expanded, each [n] = 1)"
FILE_12: dict[str, tuple[tuple[str, ...], list[str]]] = {
    "the number kept": ((INDEXED, EXPANDED, LATEST), ["keep"]),
    "the number taken out": (
        (INDEXED, EXPANDED, LATEST, 'Out = Table.RemoveColumns(Latest, {"n"})'), ["keep"]),
    "the columns picked": (
        (INDEXED, EXPANDED, LATEST,
         f'Out = Table.SelectColumns(Latest, {{"run_id", {OF_A_RUN}}})'), ["keep"]),
    "fewer columns picked": (
        (INDEXED, EXPANDED, LATEST, 'Out = Table.SelectColumns(Latest, {"dt", "run_id"})'),
        ["keep", "pick"]),
    "a group that isn't the first column": (
        (INDEXED.replace("run_id", "job_id"), EXPANDED.replace("job_id", "run_id"), LATEST),
        ["keep", "pick"]),
    "every row numbered": ((INDEXED, EXPANDED), ["compare"]),
    "a filter of another number": (
        (INDEXED, EXPANDED, "Latest = Table.SelectRows(Expanded, each [n] = 2)"),
        ["compare", "filter"]),
    "a step before, and two orders": (
        ('Long = Table.SelectRows(Source, each [duration_mins] > 5)',
         INDEXED.replace("Source", "Long").replace(
             "Order.Descending}}", 'Order.Descending}, "job_id"}'),
         EXPANDED, LATEST), ["filter", "keep"]),
    "a group after it": (
        (INDEXED, EXPANDED, LATEST, 'Total = Table.Group(Latest, {"job_id"}, {{"runs", each '
                                    'Table.RowCount(_)}})'), ["keep", "group"]),
}


@pytest.mark.parametrize("draft", list(FILE_12))
def test_file_12s_first_row_of_each_group_opens_as_a_keep(draft: str) -> None:
    steps, kinds = FILE_12[draft]
    example = opened_with(*steps)
    opened = run_work(Work(opened=example))
    assert opened.kinds == kinds, opened.opened
    before, after = (toolbox_answer(workbook)["finals"]["result"]
                     for workbook in (example, opened.workbook))
    assert (after["columns"], sorted(after["rows"], key=repr)) == (
        before["columns"], sorted(before["rows"], key=repr))
    if kinds in (["keep"], ["compare"]):
        assert after["hive_text"] == before["hive_text"]


@pytest.mark.parametrize("steps", [
    (INDEXED,), (INDEXED.replace('"n", 1, 1', '"n", 0, 1'), EXPANDED),
    (INDEXED, 'Expanded = Table.ExpandTableColumn(Grouped, "rows", {"dt"})'),
], ids=["not expanded", "counted from 0", "the number left out"])
def test_rows_numbered_another_way_are_named_and_left_unopened(
        steps: tuple[str, ...]) -> None:
    shown = run_work(Work(opened=opened_with(*steps)))
    assert "can't draw the Power Query result at its step" in shown.opened
    assert shown.kinds == []


@pytest.mark.parametrize("formula", [
    'SUMIFS(ranked[mins],ranked[job],[@job],ranked[dt],"<"&[@dt])',
    'SUMIFS(ranked[mins],ranked[job],10)', 'COUNTIFS(ranked[job],[@job])+1',
    'COUNTIFS(ranked[job],[@job],ranked[dt],">"&[@dt])',
    'SUMIFS(ranked[mins],ranked[job],[@id])',
])
def test_a_formula_the_shape_does_not_write_opens_as_a_new_column(
        formula: str) -> None:
    drawn = run_work(Work({"ranked": RANKED}, [new_column("x", formula)]))
    opened = run_work(Work(opened=drawn.workbook))
    assert opened.kinds == ["new_column"] and opened.shapes[0]["formula"] == formula
    assert hive(opened.workbook) == hive(drawn.workbook)


def test_a_formula_typed_by_hand_that_the_shape_writes_opens_as_one() -> None:
    drawn = run_work(Work({"ranked": RANKED}, [
        new_column("x", 'sumifs(RANKED[Mins], ranked[dt], "<="&[@dt], ranked[JOB], [@job])')]))
    opened = run_work(Work(opened=drawn.workbook))
    assert opened.shapes == [CHOICES["running total"][1]]
    assert hive(opened.workbook) == hive(drawn.workbook)


def test_a_total_of_a_column_made_after_it_stays_a_new_column() -> None:
    drawn = run_work(Work({"ranked": RANKED}, [
        new_column("x", "SUM(ranked[y])"), new_column("y", "[@mins]*2")]))
    assert run_work(Work(opened=drawn.workbook)).kinds == ["new_column", "new_column"]


@pytest.mark.parametrize("header", ["run id", "time #1", "it's", "a [b]"])
def test_a_column_excel_writes_with_marks_is_compared(header: str) -> None:
    shape = compared("x", "running total", ["job"], ("mins", "ascending"), column="mins")
    drawn = run_work(Work({"ranked": RANKED}, [shape])).workbook
    changed = BytesIO()
    escaped = re.sub(r"([\[\]#'])", r"'\1", header)
    with ZipFile(BytesIO(drawn)) as before, ZipFile(changed, "w") as after:
        for part in before.namelist():
            text = before.read(part).decode().replace("[mins]", f"[{escaped}]")
            after.writestr(part, text.replace("mins", header))
    shown = run_work(Work(opened=changed.getvalue()))
    assert shown.kinds == ["compare"], shown.opened
    assert shown.shapes[0]["column"] == header
    assert hive(shown.workbook) == hive(changed.getvalue())
    assert shown.answer["finals"]["result"]["rows"] == (
        toolbox_answer(drawn)["finals"]["result"]["rows"])


def test_the_latest_run_of_each_job_is_drawn_in_the_panel() -> None:
    shown = run_work(Work({"ranked": RANKED}, added=["keep"], acts=[
        ("set", 0, "Group by job", True), ("set", 0, "Order 1: column", "dt"),
        ("press", 0, "Add a column to order by"), ("set", 0, "Order 2: column", "id")]))
    assert shown.shapes == [GROUPS["the latest row"][0][1]]
    assert hive(shown.workbook) == {"result": GROUPS["the latest row"][1]}


def test_a_keep_of_three_rows_keeps_the_number_under_the_name_typed() -> None:
    shown = run_work(Work({"ranked": RANKED}, added=["keep"], acts=[
        ("set", 0, "Order 1: column", "id"), ("set", 0, "Add this column", True)]))
    assert shown.shapes[0]["number"] == {"name": "row_number", "keeps": True}
    assert "AS `row_number`" in hive(shown.workbook)["result"] or (
        "AS row_number" in hive(shown.workbook)["result"])


@pytest.mark.parametrize("comparison", ["rank", "row number", "group's total"])
def test_a_compare_changed_in_the_middle_of_the_line_gives_what_one_drawn_so_gives(
        comparison: str) -> None:
    line = [NEIGHBOURS["filter"], CHOICES["running total"], keep("id", ">", "0")]
    changed = ("compare", {**CHOICES["running total"][1], "comparison": comparison})
    shown = run_work(Work({"ranked": RANKED}, line, acts=[
        ("set", 1, "What it holds", comparison)]))
    again = run_work(Work({"ranked": RANKED}, [line[0], changed, line[2]]))
    assert hive(shown.workbook) == hive(again.workbook)
    undone = run_work(Work({"ranked": RANKED}, line, acts=[
        ("set", 1, "What it holds", comparison), ("undo",)]))
    assert undone.workbook == run_work(Work({"ranked": RANKED}, line)).workbook


def test_a_row_number_is_not_put_beside_the_line() -> None:
    example = beside_the_line()
    shown = run_work(Work(opened=example, acts=[
        ("put", 2, "Pick and rename"), ("undo",),
        ("answer", 1, {"name": "hours"})]))
    assert shown.workbook == run_work(Work(opened=example)).workbook
    changed = BytesIO()
    with ZipFile(BytesIO(example)) as before, ZipFile(changed, "w") as after:
        for part in before.namelist():
            text = before.read(part).decode()
            after.writestr(part, re.sub(r"[^>]*duration_mins\]\]?/60",
                                        "SUM(long_runs[duration_mins])", text))
    opened = run_work(Work(opened=changed.getvalue()))
    assert opened.kinds == ["filter", "compare", "pick"], opened.opened
    refused = run_work(Work(opened=changed.getvalue(), acts=[
        ("set", 1, "What it holds", "row number")]))
    assert "can't be drawn below the other shapes" in refused.said[0]
    assert refused.workbook == opened.workbook


@pytest.mark.parametrize(("shape", "words"), [
    (keeping_first(1, ["job"], ("", "descending")), "puts the rows in order"),
    (keeping_first(1, ["job"], NEWEST, ("", "descending")), "puts the rows in order"),
    (keeping_first(0, ["job"], NEWEST), "a whole number, 1 or more"),
    (keeping_first(1, ["job"], NEWEST, number="Job"), "another name for Job"),
    (keeping_first(1, ["job"], NEWEST, number="a b"), "row number a name of letters"),
    (keeping_first(1, ["team"], NEWEST), "the column team"),
    (compared("x", "rank", ["job"], ("", "ascending")), "puts the rows in order"),
    (compared("x", "running total", ["job"], NEWEST), "column to add up"),
    (compared("mins", "rank", ["job"], NEWEST), "another name for mins"),
    (compared("", "rank", ["job"], NEWEST), "a name of letters"),
    (compared("x", "group's total", ["job"], column="hours"), "the column hours"),
])
def test_an_unfinished_keep_or_compare_says_what_it_needs(
        shape: Shape, words: str) -> None:
    assert_refused(run_work(Work({"ranked": RANKED}, [shape])), words)


def test_a_compare_reads_only_the_columns_it_asks_for() -> None:
    # A column chosen before the comparison was changed stays, in case it is changed back.
    kind, answers = compared("x", "group's total", ["job"], ("gone", "ascending"),
                             column="mins")
    assert run_work(Work({"ranked": RANKED}, [(kind, answers)])).saved is not None
    rank = {**answers, "comparison": "rank", "order": [
        {"column": "dt", "direction": "ascending"}, {"column": "", "direction": "ascending"}],
        "column": "gone"}
    assert run_work(Work({"ranked": RANKED}, [(kind, rank)])).saved is not None


# --- Ready to run ----------------------------------------------------------------------------


def test_copy_gives_the_hive_shown_and_copy_with_limit_gives_100_rows_of_it() -> None:
    shown = run_work(Work({"runs": RUNS}, [keep("mins", ">", "10")], database="mart_dev"))
    copied, limited = shown.copied
    assert copied == ("SELECT\n  run_id,\n  job_id,\n  mins\nFROM mart_dev.runs\nWHERE\n"
                      "  mins > 10")
    assert limited == copied + "\nLIMIT 100"


def test_a_tables_real_database_and_name_go_into_the_hive_shown_and_copied() -> None:
    shown = run_work(Work({"runs": RUNS, "teams": TEAMS}, [join("teams", "team")],
                                names={"runs": {"database": "raw", "table": "job_runs"}}))
    for text in (shown.hive, shown.copied[0]):
        assert "FROM raw.job_runs AS r" in text
        assert "LEFT JOIN ops.teams AS " in text


def test_a_copy_with_no_database_typed_says_so_on_top() -> None:
    shown = run_work(Work({"runs": RUNS}, [keep("mins", ">", "10")], database=""))
    for text in shown.copied:
        assert text.startswith("--") and "database" in text.split("SELECT", 1)[0]


# --- The Hive shows only where Save would save -----------------------------------------------


@pytest.mark.parametrize("shape", [
    new_column("x", ""), keep("mins", ">", ""), pick(),
], ids=["no formula", "no value", "no column"])
def test_an_unfinished_shape_is_called_that_and_shows_no_hive(shape: Shape) -> None:
    shown = run_work(Work({"runs": RUNS}, [shape]))
    assert shown.saved is None
    assert "SELECT" not in shown.hive and shown.copied == ("", "")
    assert "unfinished" in shown.hive.lower()
    assert "refuse" not in shown.hive.lower()


@pytest.mark.parametrize("last", [
    new_column("x", ""), keep("mins", ">", ""), pick(),
], ids=["no formula", "no value", "no column"])
def test_a_finished_shape_keeps_its_rows_while_a_later_one_is_unfinished(
        last: Shape) -> None:
    shown = run_work(Work({"runs": RUNS}, [new_column("y", "[@mins]*7"), last]))
    assert shown.saved is None
    assert "84" in shown.panels[0] and "84" not in shown.panels[1]
    assert "SELECT" not in "".join([shown.hive, *shown.panels]) and shown.copied == ("", "")
    assert "unfinished" in shown.hive.lower()


def test_no_hive_shows_under_a_name_save_refuses() -> None:
    shown = run_work(Work({"runs": RUNS}, [keep("mins", ">", "10")], final="Runs"))
    assert shown.saved is None
    assert shown.hive and "SELECT" not in shown.hive
    assert "not a pasted table's name" in shown.hive
    assert "40" in shown.panels[0] and "SELECT" not in shown.panels[0]


def test_a_formula_the_conversion_refuses_is_said_in_plain_words() -> None:
    shown = run_work(Work({"runs": RUNS}, [new_column("x", "INDIRECT([@mins])")]))
    said = "\n".join([shown.hive, shown.message, *shown.panels])
    assert "INDIRECT" in said
    assert RULE_CODES.findall(said) == []


@pytest.mark.parametrize(("formula", "words"), [
    ("[@durration]*2", ["There is no column durration in runs", "Did you mean duration?"]),
    ("SUMIF(runs[ident],[@id],runs[duration])", ["There is no column ident in runs"]),
    ("VLOOKUP([@id],runs,9,FALSE)", ["can't convert the formula of x"]),
    ("duration*2", ["[@duration]"]),
])
def test_a_refusal_says_what_is_wrong_and_what_to_change(
        formula: str, words: list[str]) -> None:
    shown = run_work(Work({"runs": "id,duration\n1,12"}, [new_column("x", formula)]))
    for place in (shown.hive, shown.panels[0], shown.copied[0]):
        assert [word for word in [*words, "change the formula"] if word not in place] == []


# --- The table is saved under the name typed --------------------------------------------------


def test_new_columns_alone_are_saved_under_the_name_typed() -> None:
    shown = run_work(Work({"runs": RUNS}, [new_column("hours", "[@mins]/60")],
                                final="run_hours"))
    assert hive(shown.workbook) == {"run_hours": "SELECT\n  run_id,\n  job_id,\n  mins,\n"
                                                 "  mins / 60 AS hours\nFROM ops.runs"}
    opened = run_work(Work(opened=shown.workbook))
    assert opened.final == "run_hours"
    assert [shape["name"] for shape in opened.shapes] == ["hours"]


def test_a_workbook_of_formulas_alone_keeps_its_tables_name_until_a_step_is_added() -> None:
    example = (EXAMPLES / "01_formulas.xlsx").read_bytes()
    assert [run_work(Work(opened=example)).final] == list(hive(example))
    assert run_work(Work(opened=example, added=["pick"])).final == "result"


# --- Tables taken off, and what a new Group starts with ---------------------------------------


def test_a_table_no_shape_uses_is_taken_off() -> None:
    shown = run_work(Work({"runs": RUNS, "teams": TEAMS}, [keep("mins", ">", "10")],
                                taken_off=["teams"]))
    assert (shown.stays, shown.tables) == ({"teams": ""}, ["runs"])


@pytest.mark.parametrize(("name", "shape", "words"), [
    ("teams", join("teams", "team"), ["Shape 1, Join", "teams"]),
    ("teams", new_column("team", "VLOOKUP([@job_id],teams,2,FALSE)"),
     ["Shape 1, New column", "teams"]),
    ("runs", keep("mins", ">", "10"), ["Shape 1, Filter", "starts from runs"]),
], ids=["joined", "read in a formula", "the start"])
def test_a_table_a_shape_uses_stays_and_the_shape_is_named(
        name: str, shape: Shape, words: list[str]) -> None:
    shown = run_work(Work({"runs": RUNS, "teams": TEAMS}, [shape], taken_off=[name]))
    assert shown.tables == ["runs", "teams"]
    assert [word for word in words if word not in shown.stays[name]] == []


@pytest.mark.parametrize(("rows", "column"), [
    ("job_id,mins,dt\n10,12,2026-09-24", "mins"), ("job_id,dt\n10,2026-09-24", "job_id"),
    ("job,dt\na,2026-09-24", ""),
], ids=["a number before a date", "the only number", "no number"])
def test_a_new_group_totals_a_number_never_a_date(rows: str, column: str) -> None:
    shown = run_work(Work({"runs": rows}, added=["group"]))
    assert [total["column"] for total in shown.shapes[0]["totals"]] == [column]


# --- The drawing is seen whole ----------------------------------------------------------------


# --- Shapes put in, moved and taken out, and Undo (toolbox-9-build ticket 54) ----------------

UP, DOWN = "Move up", "Move down"
LONG = keep("mins", ">", "10")
HOURS = new_column("hours", "[@mins]/60")
FEW = keep("hours", "<", "1")
SUMS = total("total", "List.Sum", "mins")
THREE = [LONG, HOURS, SUMS]


def same_result(shown: Shown, shapes: list[Shape],
                sources: dict[str, str] | None = None) -> None:
    """The drawing is that of `shapes`, drawn from the start in that order: what it
    saves converts to the same Hive, which is the Hive it shows."""
    again = run_work(Work(sources or {"runs": RUNS, "teams": TEAMS}, shapes))
    assert shown.kinds == [kind for kind, _ in shapes]
    assert hive(shown.workbook) == hive(again.workbook)
    assert_shows_the_toolboxs_answer(shown)


def drawn_then(shapes: list[Shape], *acts: tuple[object, ...]) -> Work:
    return Work({"runs": RUNS, "teams": TEAMS}, shapes, acts=list(acts))


@pytest.mark.parametrize(("at", "new"), [
    (at, new) for at in range(3) for new in (keep("run_id", "<", "9"), new_column("b", "1+1"),
                                             join("teams", "team"))],
    ids=[f"{kind} at {at}" for at in range(3) for kind in ("filter", "new column", "join")])
def test_a_shape_is_put_in_at_each_arrow(at: int, new: Shape) -> None:
    kind, answers = new
    label = LABELS[kind]
    shown = run_work(drawn_then(THREE, ("put", at, label), ("answer", at, answers)))
    same_result(shown, [*THREE[:at], new, *THREE[at:]])


@pytest.mark.parametrize(("number", "words", "order"), [
    (0, DOWN, (1, 0, 2)), (1, UP, (1, 0, 2)), (1, DOWN, (0, 2, 1)), (2, UP, (0, 2, 1))])
def test_a_shape_moves_up_and_down_first_and_last_too(
        number: int, words: str, order: tuple[int, ...]) -> None:
    shapes = [LONG, HOURS, keep("run_id", "<", "9")]
    moved = run_work(drawn_then(shapes, ("press", number, words)))
    same_result(moved, [shapes[at] for at in order])
    back = (order.index(number), DOWN if words == UP else UP)
    returned = run_work(drawn_then(shapes, ("press", number, words), ("press", *back)))
    assert returned.workbook == run_work(drawn_then(shapes)).workbook


def test_a_filter_moved_before_the_column_it_reads_keeps_its_answer_and_says_why() -> None:
    shown = run_work(drawn_then([LONG, HOURS, FEW], ("press", 2, UP)))
    assert shown.kinds == ["filter", "filter", "new_column"]
    assert shown.shapes[1] == FEW[1]
    assert_refused(shown, "hours")
    assert re.search(r'class="n [^"]*unfinished"', shown.picture)
    for words in ("hours", "Shape 3, New column"):
        assert words in shown.panels[1]
        assert words in shown.message
    assert "Shape 2, Filter" in shown.message
    # The shape that waits for it says which shape to put right.
    assert "Shape 2, Filter" in shown.panels[2]
    back = run_work(drawn_then([LONG, HOURS, FEW], ("press", 2, UP), ("press", 1, DOWN)))
    same_result(back, [LONG, HOURS, FEW])


@pytest.mark.parametrize(("dropped", "words"), [
    (pick("run_id"), "leaves it out"), (pick("run_id", "hours", hours="h"), "calls it h"),
], ids=["left out", "renamed"])
def test_a_column_a_pick_drops_is_said_with_the_shape_that_last_had_it(
        dropped: Shape, words: str) -> None:
    shown = run_work(drawn_then([HOURS, FEW], ("put", 1, "Pick and rename"),
                                      ("answer", 1, dropped[1])))
    assert shown.saved is None and shown.shapes[2] == FEW[1]
    for part in ("hours", "Shape 1, New column", "Shape 2, Pick and rename", words):
        assert part in shown.panels[2]


def test_a_formula_reading_a_column_made_later_is_refused_until_moved_back() -> None:
    double = new_column("double", "[@total]*2")
    shown = run_work(drawn_then([SUMS, double], ("press", 1, UP)))
    assert shown.saved is None and shown.shapes[0] == double[1]
    assert "total" in shown.message and "Shape 2, Group and total" in shown.message


def test_two_new_columns_on_the_same_rows_convert_in_either_order() -> None:
    double = new_column("double", "[@hours]*2")
    shown = run_work(drawn_then([HOURS, double], ("press", 1, UP)))
    assert "mins / 60 * 2 AS `double`" in hive(shown.workbook)["result"]
    assert "Shape 2, New column, makes hours" in shown.panels[0]


def test_a_shape_taken_out_leaves_the_others_answers() -> None:
    shown = run_work(drawn_then([LONG, HOURS, FEW], ("out", 1)))
    assert shown.shapes == [LONG[1], FEW[1]]
    assert_refused(shown, "hours")
    assert "Undo" in shown.panels[1]


ACTS: dict[str, list[tuple[object, ...]]] = {
    "put in": [("put", 1, "Filter"), ("answer", 1, keep("run_id", "<", "9")[1])],
    "moved": [("press", 1, UP), ("press", 0, DOWN), ("press", 1, UP)],
    "taken out": [("out", 1)],
    "typed": [("type", 0, "Condition 1: value", "7")],
    "pasted": [("paste", "runs", "run_id,job_id,mins\n7,8,99")],
    "a table taken off": [("off", "teams")],
    "a condition added": [("press", 0, "Add a condition"),
                          ("type", 0, "Condition 2: value", "9")],
    "a group of conditions added": [("press", 0, "Add a group of conditions"),
                                    ("type", 0, "Condition 2.1: value", "9"),
                                    ("type", 0, "Condition 2.2: value", "3")],
    "a total added": [("press", 2, "Add a total")],
    "a keep put in": [("put", 1, "Keep the first rows of each group"),
                      ("set", 1, "Group by job_id", True),
                      ("set", 1, "Order 1: column", "mins")],
    "a compare put in": [("put", 1, "Compare with its group"),
                         ("set", 1, "Order 1: column", "run_id"),
                         ("set", 1, "What it holds", "row number")],
}


@pytest.mark.parametrize("name", list(ACTS))
def test_undo_and_redo_give_back_the_same_workbook(name: str) -> None:
    acts = ACTS[name]
    before = run_work(drawn_then(THREE))
    after = run_work(drawn_then(THREE, *acts))
    assert (after.workbook, after.tables) != (before.workbook, before.tables)
    undo, redo = [("undo",)] * len(acts), [("redo",)] * len(acts)
    for shown, expected in (
            (run_work(drawn_then(THREE, *acts, *undo)), before),
            (run_work(drawn_then(THREE, *acts, *undo, *redo)), after)):
        assert shown.workbook == expected.workbook
        assert (shown.tables, shown.shapes) == (expected.tables, expected.shapes)


def test_text_typed_in_one_field_is_undone_at_once() -> None:
    typed = ("type", 1, "Its formula", "[@mins]*3")
    shown = run_work(drawn_then(THREE, typed, ("undo",)))
    assert shown.shapes[1] == HOURS[1]


def test_a_new_change_ends_what_redo_can_bring_back() -> None:
    shown = run_work(drawn_then(THREE, ("out", 2), ("undo",), ("out", 0), ("redo",)))
    assert shown.kinds == ["new_column", "group"]


# An opened workbook, whose queries have names, and New columns that stand beside the line.


@pytest.mark.parametrize("name", list(EDITS))
def test_an_opened_workbook_undoes_every_change(name: str) -> None:
    example = (EXAMPLES / name).read_bytes()
    opened = run_work(Work(opened=example))
    acts: list[tuple[object, ...]] = [
        ("put", 0, "Filter"), ("type", 0, "Condition 1: value", "1"),
        ("press", 0, DOWN), ("out", 0)]
    shown = run_work(Work(opened=example, acts=[*acts, *[("undo",)] * len(acts)]))
    assert shown.workbook == opened.workbook


def beside_the_line() -> bytes:
    """Two queries, the second reading the first itself, so without the formula on its Table."""
    first = f"let\n    Source = {table('job_runs')},\n    Long = " + (
        "Table.SelectRows(Source, each [duration_mins] > 5)\nin\n    Long")
    second = ("let\n    Kept = Table.SelectColumns(long_runs, "
              '{"run_id", "job_id"})\nin\n    Kept')
    columns = (*RUN_COLUMNS, "hours")
    return saved(FormulaWorkbook((
        runs_table(),
        ExcelTable("long_runs", columns, STEPS["filter"][1], loaded_by="long_runs",
                   formulas={"hours": "=[@duration_mins]/60"}),
        ExcelTable("kept", ("run_id", "job_id"), "SELECT run_id, job_id FROM ops.job_runs",
                   loaded_by="kept")),
        queries=(("long_runs", first), ("kept", second)), queries_on_sheet=True))


def test_a_column_beside_the_line_stays_there_when_shapes_move_and_come_in() -> None:
    example = beside_the_line()
    opened = run_work(Work(opened=example))
    assert opened.kinds == ["filter", "new_column", "pick"], opened.opened
    assert hive(opened.workbook) == hive(example)
    put_in = run_work(Work(opened=example, acts=[
        ("put", 2, "Filter"), ("answer", 2, keep("job_id", "=", "10")[1])]))
    results = hive(put_in.workbook)
    assert results["long_runs"] == hive(example)["long_runs"]
    assert "job_id = 10" in results["kept"] and "hours" not in results["kept"]
    moved = run_work(Work(opened=example, acts=[("press", 2, UP)]))
    assert moved.kinds == ["pick", "new_column", "filter"]
    back = run_work(Work(opened=example, acts=[("press", 2, UP), ("press", 0, DOWN)]))
    assert back.workbook == opened.workbook


def test_a_new_column_is_not_put_where_another_stands_beside_the_line() -> None:
    example = beside_the_line()
    shown = run_work(Work(opened=example, acts=[("put", 2, "New column")]))
    assert "hours" in shown.said[0]
    assert shown.workbook == run_work(Work(opened=example)).workbook
    # The way round that it says works.
    round_it = run_work(Work(opened=example, acts=[
        ("put", 2, "Pick and rename"), ("put", 3, "New column"),
        ("answer", 3, {"name": "twice", "formula": "[@run_id]*2"})]))
    assert round_it.kinds == ["filter", "new_column", "pick", "new_column", "pick"]
    assert set(hive(round_it.workbook)) == set(hive(example))


def test_a_shape_with_a_column_below_it_stays_and_the_one_after_it_goes() -> None:
    example = beside_the_line()
    stays = run_work(Work(opened=example, acts=[("out", 0)]))
    assert "hours" in stays.said[0]
    assert stays.kinds == ["filter", "new_column", "pick"]
    gone = run_work(Work(opened=example, acts=[("out", 2)]))
    [result] = hive(gone.workbook).values()
    assert gone.kinds == ["filter", "new_column"] and "AS hours" in result
    assert_shows_the_toolboxs_answer(gone)


def test_a_query_keeps_its_name_when_its_last_shape_goes() -> None:
    example = (EXAMPLES / "03_power_query.xlsx").read_bytes()
    opened = run_work(Work(opened=example))
    names = {query.name for query in read_workbook(opened.workbook).queries}
    for number, kind in enumerate(opened.kinds):
        if kind == "new_column":
            continue
        shown = run_work(Work(opened=example, acts=[
            ("put", number, "Filter"), ("type", number, "Condition 1: value", "1"),
            ("out", number)]))
        assert {query.name for query in read_workbook(shown.workbook).queries} == names




# --- What is saved after a step that can't be worked out ----------------------------------


@pytest.mark.parametrize("formula", ["60/[@mins]", "0/[@mins]", "MOD(5,[@mins])"])
def test_a_division_by_zero_saves_a_workbook_the_toolbox_reads(formula: str) -> None:
    shown = run_work(Work({"runs": "run_id,mins\n1,0\n2,5"},
                                [new_column("x", formula), keep("run_id", ">", "0")]))
    result = next(table for sheet in read_workbook(shown.workbook).sheets
                  for table in sheet.tables if table.name == "result")
    first_row = {column.header: column.stored[0] for column in result.columns}
    assert first_row["run_id"] == 1
    assert first_row["x"] in (None, "?")


# --- Its own results are never compared as Excel's (B21-1) ----------------------------


def check_of_result(workbook: bytes) -> tuple[CheckedFinal, str]:
    """What the Workbook check finds of the final `result`, and its report."""
    book = read_workbook(workbook)
    finals = [FinalHive("result", "mart_dev.result",
                        hive_texts(workbook_hive(book, database="ops"))["result"])]
    found = check_workbook(book, "result.xlsx", finals, "ops")
    return found.finals[0], "\n".join(report_lines(found))


@pytest.mark.parametrize("shapes", [
    [keep("mins", ">", "10")],
    [new_column("x", "IFERROR([@mins]/60,0)"), total("hours", "List.Sum", "x")],
    [keep("mins", ">", "10"), new_column("hours", "[@mins]/60")],
], ids=["a filter", "an unknown value", "a formula on a query's Table"])
def test_the_workbook_check_says_it_did_not_check_the_builders_own_result(
        shapes: list[Shape]) -> None:
    final, report = check_of_result(run_work(Work({"runs": RUNS}, shapes)).workbook)
    assert "SQL Builder" in final.not_checked
    assert (final.compared, final.differences) == (0, [])
    assert "mart_dev.result" in report and "not checked" in report


# --- Names compared without case, and none repeated (B21-3) ----------------------------------


def assert_refused(shown: Shown, *words: str) -> None:
    """Nothing was saved, and a line under a box says what it still needs."""
    assert shown.saved is None, shown.message
    assert any(all(word in need for word in words) for need in shown.needs), shown.needs


@pytest.mark.parametrize(("shape", "name"), [
    (pick("run_id", "job_id", run_id="job_id"), "job_id"),
    (pick("run_id", "job_id", run_id="Job_ID"), "Job_ID"),
    (pick("run_id", "job_id", run_id="key", job_id="KEY"), "KEY"),
    (total("job_id", "List.Sum", "mins"), "job_id"),
    (total("Job_ID", "List.Sum", "mins"), "Job_ID"),
    (new_column("Mins", "[@mins]*2"), "Mins"),
    (join("jobs", "MINS"), "MINS"),
], ids=["pick", "pick, other case", "pick, two new names", "group", "group, other case",
        "new column", "join"])
def test_a_step_that_repeats_a_name_is_refused_under_its_box(
        shape: Shape, name: str) -> None:
    shown = run_work(Work({"runs": RUNS, "jobs": "job_id,MINS\n10,1"}, [shape]))
    assert_refused(shown, name)


def test_a_pick_may_swap_two_columns_names() -> None:
    shown = run_work(Work({"runs": RUNS},
                                [pick("run_id", "job_id", run_id="job_id", job_id="run_id")]))
    assert hive(shown.workbook) == {
        "result": "SELECT\n  run_id AS job_id,\n  job_id AS run_id\nFROM ops.runs"}


@pytest.mark.parametrize("header", ["id,id,v", "id,ID,v"])
def test_a_pasted_header_that_repeats_a_name_is_refused(header: str) -> None:
    shown = run_work(Work({"runs": f"{header}\n1,2,3"}, [keep("v", "=", "3")]))
    assert_refused(shown, header.split(",")[1])


def test_a_table_is_not_renamed_to_another_s_name_in_other_letters() -> None:
    shown = run_work(Work({"runs": RUNS, "teams": TEAMS}, [keep("mins", ">", "10")],
                                renames={"teams": "Runs"}))
    assert shown.tables == ["runs", "teams"]
    assert "not another table's name" in shown.renamed


def test_a_table_may_change_the_case_of_its_own_name() -> None:
    shown = run_work(Work({"runs": RUNS}, [keep("mins", ">", "10")],
                                renames={"runs": "Runs"}))
    assert shown.tables == ["Runs"]


def test_the_table_to_save_is_not_named_as_a_pasted_one_in_other_letters() -> None:
    shown = run_work(Work({"runs": RUNS}, [keep("mins", ">", "10")], final="Runs"))
    assert shown.saved is None
    assert "not a pasted table's name" in shown.message


# --- What a pasted cell or header is read as (B21-5, B21-7) ----------------------------------


@pytest.mark.parametrize(("pasted", "codes"), [
    ("001\n002", ["001", "002"]),
    ('"001"\n"002"', ["001", "002"]),
    ('"12"\n"13"', ["12", "13"]),
    ("001\n12", ["001", "12"]),
    ("12345678901234567890\n7", ["12345678901234567890", "7"]),
    ("12345678.12345678901\n7", ["12345678.12345678901", "7"]),
    ("1.00000000000000000001\n7", ["1.00000000000000000001", "7"]),
], ids=["a leading zero", "a leading zero in quotes", "in quotes", "one leading zero",
        "too long", "a decimal too long", "a decimal a number rounds to 1"])
def test_digits_that_are_text_are_saved_as_the_text_pasted(
        pasted: str, codes: list[str]) -> None:
    shown = run_work(Work({"codes": f"code\n{pasted}"}, [keep("code", "<>", "x")]))
    pasted_table = next(table for sheet in read_workbook(shown.workbook).sheets
                        for table in sheet.tables if table.name == "codes")
    assert pasted_table.columns[0].stored == codes


@pytest.mark.parametrize(("pasted", "number"), [
    ("0.3333333333333333", 0.3333333333333333), ("0.0000001", 1e-7), ("-12.50", -12.5),
    ("12345678.123456789", 12345678.123456789),
    ("0.100000000000000000", 0.1), ("-0.0", 0),
])
def test_a_decimal_a_number_holds_is_saved_as_a_number(
        pasted: str, number: float) -> None:
    shown = run_work(Work({"shares": f"share\n{pasted}"}, [keep("share", "<>", "7")]))
    shares = next(table for sheet in read_workbook(shown.workbook).sheets
                  for table in sheet.tables if table.name == "shares")
    assert shares.columns[0].stored == [number]


def test_an_id_stays_text_when_another_cell_of_an_opened_workbook_changes() -> None:
    saved_before = run_work(Work({"codes": 'code,mins\n001,12\n"13",7'},
                                       [keep("mins", ">", "0")])).workbook
    shown = run_work(Work(opened=saved_before, cells=[("codes", ",7", ",8")]))
    codes = next(table for sheet in read_workbook(shown.workbook).sheets
                 for table in sheet.tables if table.name == "codes")
    assert [column.stored for column in codes.columns] == [["001", "13"], [12, 8]]


@pytest.mark.parametrize("drawn", ["rows pasted from Excel", "a tab inside a cell"])
def test_rows_pasted_with_tabs_or_commas_are_columns(drawn: str) -> None:
    work, _ = DRAWN[drawn]
    [name] = work.sources
    book = read_workbook(run_work(work).workbook)
    pasted = next(each for sheet in book.sheets for each in sheet.tables if each.name == name)
    assert {column.header: column.stored for column in pasted.columns} == {
        "people": {"id": [1, 2], "name": ["Smith, Jo", "Lee"]},
        "notes": {"id": [1, 2], "note": ["a\tb", "c"]}}[name]


@pytest.mark.parametrize("header", ["run-id", "run id", "durée"])
def test_a_header_hive_has_no_plain_name_for_is_named_with_what_to_rename(
        header: str) -> None:
    shown = run_work(Work({"runs": f"{header},mins\n1,12"}, [keep("mins", ">", "10")]))
    assert_refused(shown, header, "rename")


@pytest.mark.parametrize("header", ["run-id", "run id"])
def test_an_opened_workbook_keeps_such_a_header_as_a_name_to_fill_in(
        header: str) -> None:
    drawn = run_work(Work({"runs": RUNS}, [keep("mins", ">", "10")])).workbook
    changed = BytesIO()
    with ZipFile(BytesIO(drawn)) as before, ZipFile(changed, "w") as after:
        for part in before.namelist():
            after.writestr(part, before.read(part).replace(b"run_id", header.encode()))
    shown = run_work(Work(opened=changed.getvalue()))
    assert shown.needs == []
    assert hive(shown.workbook) == hive(changed.getvalue())
    assert "<run_id>" in hive(shown.workbook)["result"]


# --- A panel's questions, answered and changed ------------------------------------------------


def test_conditions_and_totals_are_added_and_taken_out_in_the_panel() -> None:
    shown = run_work(Work({"cells": CELLS}, added=["filter", "group"], acts=[
        ("set", 0, "Condition 1: column", "a"), ("set", 0, "Condition 1: value", "1"),
        ("press", 0, "Add a group of conditions"),
        ("set", 0, "Condition 2.1: column", "t"), ("set", 0, "Condition 2.1: value", "x"),
        ("set", 0, "Condition 2.2: column", "b"),
        ("set", 0, "Condition 2.2: comparison", "is blank"),
        ("press", 0, "Add a condition"), ("press", 0, "Take condition 1 out"),
        ("press", 1, "Add a total"), ("press", 1, "Add a total"),
        ("set", 1, "Total 2: kind", "List.Max"), ("set", 1, "Total 2: column", "a"),
        ("press", 1, "Take total 1 out")]))
    where, totals = shown.shapes[0]["conditions"], shown.shapes[1]["totals"]
    assert where["match"] == "all"
    # The first condition went, and the one added last, still without a value, stays.
    assert where["items"][0] == inside(with_value("t", "=", "x"), blank("b"))
    assert len(where["items"]) == 2
    assert [(total["kind"], total["column"]) for total in totals] == [
        ("List.Max", "a"), ("Count rows", "")]
    assert len({total["name"] for total in totals}) == 2


def test_what_a_compare_works_out_is_changed_in_the_panel() -> None:
    acts = [("set", 0, "Order 1: column", "dt"), ("set", 0, "Group by job", True)]
    first = run_work(Work({"ranked": RANKED}, added=["compare"], acts=acts))
    assert first.shapes[0] == {**CHOICES["running total"][1], "name": "running_total"}
    for comparison, name in (("rank", "rank_in_group"), ("row number", "number_in_group"),
                             ("group's total", "group_total")):
        changed = ("set", 0, "What it holds", comparison)
        shown = run_work(Work({"ranked": RANKED}, added=["compare"], acts=[*acts, changed]))
        assert (shown.shapes[0]["comparison"], shown.shapes[0]["name"]) == (comparison, name)
        back = run_work(Work({"ranked": RANKED}, added=["compare"], acts=[
            *acts, changed, ("set", 0, "What it holds", "running total")]))
        assert back.workbook == first.workbook


def test_the_columns_of_a_pick_come_in_the_order_ticked() -> None:
    builder = new_builder({"runs": RUNS})
    press(builder, "Pick and rename")
    tick(builder, "Keep", ["mins", "run_id"])
    assert builder.drawing.shapes[0].answers["columns"] == ["mins", "run_id"]


TWO_KEYS = {"runs": "job_id,dt,mins\n10,2026-09-24,5\n10,2026-09-25,7",
            "owners": "job_id,day,team\n10,2026-09-24,data\n10,2026-09-25,growth"}


def matches_shown(builder: object) -> list[tuple[str, str]]:
    """The two columns of each pair a Join shows, top to bottom."""
    shown = []
    for number in range(1, 1 + len(builder.drawing.shapes[0].answers["keys"])):
        shown.append((control(builder, f"Match {number}: column before").value,
                      control(builder, f"Match {number}: other table's column").value))
    return shown


def test_a_joins_columns_are_shown_as_pairs_whose_order_can_be_changed() -> None:
    builder = new_builder(TWO_KEYS)
    press(builder, "Join")
    fill(builder, "join", {"other": "owners", "keys": ["dt", "job_id"],
                           "other_keys": ["day", "job_id"], "kind": "Inner",
                           "columns": ["team"]})
    assert matches_shown(builder) == [("dt", "day"), ("job_id", "job_id")]
    assert "dt = day, then job_id = job_id" in builder.picture.value

    press(builder, "Move match 2 up")
    assert matches_shown(builder) == [("job_id", "job_id"), ("dt", "day")]
    assert "job_id = job_id, then dt = day" in builder.picture.value
    hive_shown = control(builder, "The Hive").value
    assert "r.job_id = j.job_id AND r.dt = j.day" in " ".join(hive_shown.split())
    press(builder, "Undo")
    assert matches_shown(builder) == [("dt", "day"), ("job_id", "job_id")]

    press(builder, "Take match 1 out")
    assert matches_shown(builder) == [("job_id", "job_id")]
    assert controls(builder, "Take match 1 out") == []


def test_a_pair_with_a_side_still_to_choose_is_named_by_its_place() -> None:
    builder = new_builder(TWO_KEYS)
    press(builder, "Join")
    set_to(builder, "Join the table", "owners")
    assert "Still needs: match 1: choose both of its columns" in words_of(builder.panel)
    set_to(builder, "Match 1: column before", "job_id")
    set_to(builder, "Match 1: other table's column", "job_id")
    assert "Still needs" not in words_of(builder.panel)
    press(builder, "Add a pair to match")
    set_to(builder, "Match 2: column before", "dt")
    assert "Still needs: match 2: choose both of its columns" in words_of(builder.panel)
    assert "is unfinished" in words_of(builder.hive)


@pytest.mark.parametrize(("label", "asked"), [
    ("Join", "Join the table"), ("Stack", "Stack the rows of the table")])
def test_a_new_join_or_stack_starts_with_no_table_and_says_so(label: str, asked: str) -> None:
    builder = new_builder(TWO_KEYS)
    press(builder, label)
    assert builder.drawing.shapes[0].answers["other"] == ""
    chosen = control(builder, asked)
    assert dict(chosen.options)["no table chosen yet"] == chosen.value
    assert f"choose the table to {label.lower()}" in words_of(builder.panel)
    assert "no table chosen yet" in builder.picture.value
    assert "is unfinished" in words_of(builder.hive)
    assert control(builder, "The Hive").value == ""
    # What the table answers isn't asked before there is one.
    assert controls(builder, "Match 1: column before") == []

    set_to(builder, asked, "owners")
    assert values_offered(builder, asked) == ["runs", "owners"]


def test_good_news_and_a_refusal_start_with_their_word_and_look_apart(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    builder = new_builder({"runs": RUNS})
    press(builder, "Save the Formula workbook")
    refused = builder.note.value
    assert note_of(builder).startswith("Not done. ") and 'class="refused"' in refused
    press(builder, "Filter")
    fill(builder, *keep("mins", ">", "10"))
    press(builder, "Save the Formula workbook")
    assert note_of(builder).startswith("Done. Saved result.xlsx")
    assert 'class="done"' in builder.note.value and "refused" not in builder.note.value
    saved = (tmp_path / "result.xlsx").read_bytes()
    open_workbook(builder, b"not a workbook")
    assert note_of(builder).startswith("Not done. Could not open opened.xlsx")
    open_workbook(builder, saved)
    assert note_of(builder).startswith("Done. Opened opened.xlsx")


def test_where_a_shape_goes_names_each_place_and_goes_back_to_the_end() -> None:
    builder = new_builder({"runs": RUNS})
    for label in ("Filter", "Pick and rename"):
        press(builder, label)
    assert values_offered(builder, "Where it goes") == [0, 1, 2]
    put_in(builder, 0, "New column")
    assert [shape.kind for shape in builder.drawing.shapes] == ["new_column", "filter", "pick"]
    assert control(builder, "Where it goes").value == 3
    assert control(builder, "Shape").value == 0
    offered = [words for words, _ in control(builder, "Where it goes").options]
    assert "Shape 2, Filter" in offered[1]


# --- The steps, drawn -------------------------------------------------------------------------


def test_the_picture_holds_a_box_for_each_step_and_table_and_no_script() -> None:
    shapes = [keep("mins", ">", "0"), new_column("a", "[@mins]+1"), join("teams", "team"),
              new_column("b", "[@a]+1"), keep("b", ">", "0"), pick("job_id", "b")]
    shown = run_work(Work({"runs": RUNS, "teams": TEAMS}, shapes))
    # The start, six shapes, and the table joined.
    assert len(re.findall(r'<g class="n ', shown.picture)) == 8
    words = re.sub(r"<[^>]+>", " ", shown.picture)
    for name in ("runs", "teams", "Filter", "New column", "Join", "Pick and rename"):
        assert name in words


def test_nothing_shown_holds_a_script_or_what_a_cell_says_as_markup() -> None:
    builder = new_builder({"notes": 'id,note\n1,"<script>x</script>"\n2,<img src=x onerror=y>'})
    press(builder, "New column")
    fill(builder, "new_column", {"name": "x", "formula": '"<b>"&[@note]'})
    markup = markup_of(builder)
    assert "<svg" in markup and "&lt;script&gt;" in markup
    assert re.findall(r"<script|<img|<b>|<[^>]*\son\w+\s*=|javascript:", markup) == []


# --- What a reader of the page stumbled on (the reviews of 54 to 58) --------------------------


def test_a_tie_is_said_beside_the_hive_and_on_top_of_the_copy() -> None:
    tied = keeping_first(1, ["job"], NEWEST)
    shown = run_work(Work({"ranked": RANKED}, [tied, new_column("more", "[@id]*2")]))
    place = "Shape 1, Keep the first rows of each group"
    for text in (shown.hive, *shown.copied):
        assert place in text and "Hive may keep either" in text
    for text in shown.copied:
        comments, _, _ = text.partition("SELECT")
        assert place in comments
        assert [line for line in comments.splitlines() if not line.startswith("--")] == []


def test_no_tie_puts_no_line_on_top_of_the_copy() -> None:
    chosen = keeping_first(1, ["job"], NEWEST, ("id", "ascending"))
    shown = run_work(Work({"ranked": RANKED}, [chosen]))
    assert shown.copied[0] == hive(shown.workbook)["result"]


@pytest.mark.parametrize("typed", ["'FAILED'", '"FAILED"'])
def test_quotes_typed_around_a_text_are_said(typed: str) -> None:
    shown = run_work(Work({"days": DAYS}, [keep("status", "=", typed)]))
    assert "condition 1" in shown.panels[0]
    assert "without the quotes" in shown.panels[0]
    plain = run_work(Work({"days": DAYS}, [keep("status", "=", "FAILED")]))
    assert "status = 'FAILED'" in plain.hive and "without the quotes" not in plain.panels[0]


@pytest.mark.parametrize("formula", ["NOW()", "FOO([@mins])", "INDIRECT([@mins])"])
def test_no_message_names_a_copilot_file_or_a_rule(formula: str) -> None:
    shown = run_work(Work({"runs": RUNS}, [new_column("x", formula)]))
    said = "\n".join([shown.hive, shown.message, *shown.panels, *shown.copied])
    assert formula.partition("(")[0] in said
    assert RULE_CODES.findall(said) == []


def test_a_filter_after_a_group_of_the_whole_table_is_a_query_around_it() -> None:
    counted = grouped([], ("n", "Count rows", ""))
    shown = run_work(Work({"runs": RUNS}, [counted, keep("n", ">", "1")]))
    text = hive(shown.workbook)["result"]
    assert "HAVING" not in text
    assert re.search(r"FROM \(\s+SELECT\s+COUNT\(\*\) AS n\s+FROM ops\.runs\s+\)", text), text
    assert "n > 1" in text.rpartition(")")[2]
    assert shown.answer["finals"]["result"]["rows"] == [[3]]
    none_left = run_work(Work({"runs": RUNS}, [counted, keep("n", ">", "9")]))
    assert none_left.answer["finals"]["result"]["rows"] == []


# --- The workbook, saved beside the notebook and opened again ---------------------------------


def test_a_save_leaves_a_file_it_did_not_write_as_it_is(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    mine = tmp_path / "result.xlsx"
    mine.write_bytes(b"My own workbook")
    builder = new_builder({"runs": RUNS})
    press(builder, "Filter")
    fill(builder, *keep("mins", ">", "10"))
    press(builder, "Save the Formula workbook")
    assert mine.read_bytes() == b"My own workbook"
    assert "result.xlsx" in note_of(builder)

    set_to(builder, "The table you save is called", "long_runs")
    press(builder, "Save the Formula workbook")
    first = (tmp_path / "long_runs.xlsx").read_bytes()
    set_to(builder, "Condition 1: value", "20")
    press(builder, "Save the Formula workbook")
    again = (tmp_path / "long_runs.xlsx").read_bytes()
    assert again != first and "mins > 20" in hive(again)["long_runs"]


def test_a_file_that_is_no_workbook_is_said_and_the_drawing_stays() -> None:
    builder = new_builder({"runs": RUNS})
    press(builder, "Filter")
    open_workbook(builder, b"not a workbook")
    assert "opened.xlsx" in note_of(builder)
    assert [shape.kind for shape in builder.drawing.shapes] == ["filter"]
    assert list(builder.drawing.sources) == ["runs"]


# --- With `query`: a table read, and the result run -------------------------------------------

READS_ONLY = re.compile(r"(?:--[^\n]*\n)*(?:SELECT|WITH|DESCRIBE|SHOW)\s", re.IGNORECASE)
ASKS_THE_WAREHOUSE = ("Table to read", "Read this table", "Run the Hive")


def recorded(rows: dict[str, list[object]], types: dict[str, str]
             ) -> tuple[Callable[[str], pd.DataFrame], list[str]]:
    """A `query` that answers DESCRIBE with `types` and all else with `rows`, and what it was
    sent."""
    sent: list[str] = []

    def query(sql: str) -> pd.DataFrame:
        sent.append(sql)
        if sql.lstrip().upper().startswith("DESCRIBE"):
            return pd.DataFrame({"col_name": list(types), "data_type": list(types.values()),
                                 "comment": [""] * len(types)})
        return pd.DataFrame(rows)

    return query, sent


CODES = {"code": ["12", "007"], "mins": [12.0, float("nan")], "note": ["a, b", None]}
CODE_TYPES = {"code": "string", "mins": "bigint", "note": "string"}


def test_without_query_nothing_offers_to_ask_the_warehouse() -> None:
    builder = new_builder({"runs": RUNS})
    assert [name for name in ASKS_THE_WAREHOUSE if controls(builder, name)] == []


def test_query_is_called_only_when_a_button_is_pressed() -> None:
    query, sent = recorded(CODES, CODE_TYPES)
    builder = new_builder({"runs": RUNS}, query)
    press(builder, "Filter")
    fill(builder, *keep("mins", ">", "10"))
    set_to(builder, "The database they are in", "ops")
    set_to(builder, "Table to read", "raw.codes")
    assert sent == []


def test_a_table_is_read_with_its_columns_types_and_a_few_rows() -> None:
    query, sent = recorded(CODES, CODE_TYPES)
    builder = new_builder({"runs": RUNS}, query)
    set_to(builder, "Table to read", "raw.codes")
    press(builder, "Read this table")

    assert sent and [sql for sql in sent if not READS_ONLY.match(sql)] == []
    for sql in sent:
        assert "raw.codes" in sql
        assert sql.lstrip().upper().startswith("DESCRIBE") or re.search(r"LIMIT \d+\s*$", sql)
    assert list(builder.drawing.sources) == ["runs", "codes"]

    set_to(builder, "Start from", "codes")
    press(builder, "Filter")
    fill(builder, *keep("code", "=", "12"))
    # Its text stays text, and its real database is known.
    assert "FROM raw.codes" in control(builder, "The Hive").value
    assert "code = '12'" in control(builder, "The Hive").value
    book = read_workbook(builder.drawing.workbook())
    codes = next(each for sheet in book.sheets for each in sheet.tables
                 if each.name == "codes")
    assert {column.header: column.stored for column in codes.columns} == {
        "code": ["12", "007"], "mins": [12, None], "note": ["a, b", None]}


@pytest.mark.parametrize("typed", [
    "", "codes", "raw.codes; DROP TABLE raw.codes", "raw.codes WHERE 1 = 1", "raw.codes -- x",
    "a.b.c",
])
def test_what_is_no_tables_name_is_never_sent(typed: str) -> None:
    query, sent = recorded(CODES, CODE_TYPES)
    builder = new_builder({"runs": RUNS}, query)
    set_to(builder, "Table to read", typed)
    press(builder, "Read this table")
    assert sent == [] and list(builder.drawing.sources) == ["runs"]
    assert "database.table" in note_of(builder)


def test_the_result_is_run_with_a_limit_and_its_rows_shown() -> None:
    query, sent = recorded({"run_id": [987654]}, {})
    builder = new_builder({"runs": RUNS}, query)
    set_to(builder, "The database they are in", "ops")
    press(builder, "Filter")
    fill(builder, *keep("mins", ">", "10"))
    press(builder, "Run the Hive")
    [sql] = sent
    assert READS_ONLY.match(sql) and sql.endswith("\nLIMIT 100")
    assert "mins > 10" in sql
    assert "987654" in words_of(builder.hive)


@pytest.mark.parametrize(("database", "value"), [("ops", ""), ("", "10")],
                         ids=["an unfinished shape", "no database"])
def test_what_is_not_ready_is_not_run_and_says_why(database: str, value: str) -> None:
    query, sent = recorded(CODES, CODE_TYPES)
    builder = new_builder({"runs": RUNS}, query)
    set_to(builder, "The database they are in", database)
    press(builder, "Filter")
    if value:
        fill(builder, *keep("mins", ">", value))
    for button in controls(builder, "Run the Hive"):
        if not button.disabled:
            button.click()
    assert sent == []
    assert ("unfinished" if database else "database") in (
        words_of(builder.hive) + note_of(builder)).lower()


@pytest.mark.parametrize("button", ["Read this table", "Run the Hive"])
def test_what_the_warehouse_refuses_is_shown_and_the_drawing_stays(button: str) -> None:
    def query(sql: str) -> pd.DataFrame:
        raise RuntimeError("Table not found: raw.gone")

    builder = new_builder({"runs": RUNS}, query)
    set_to(builder, "The database they are in", "ops")
    set_to(builder, "Table to read", "raw.gone")
    press(builder, "Filter")
    fill(builder, *keep("mins", ">", "10"))
    press(builder, button)
    assert "Table not found: raw.gone" in note_of(builder)
    assert [shape.kind for shape in builder.drawing.shapes] == ["filter"]


# --- In a Project: Save as a table ------------------------------------------------------------


def test_outside_a_project_nothing_offers_to_save_a_table(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert controls(new_builder({"runs": RUNS}), "Save as a table") == []


def ready_to_save(tables: dict[str, str]) -> object:
    builder = new_builder(tables)
    set_to(builder, "The database they are in", "ops")
    set_to(builder, "The table you save is called", "good_runs")
    press(builder, "Filter")
    fill(builder, "filter", STEPS["filter"][0])
    return builder


def test_save_as_a_table_writes_the_files_convert_workbook_writes(project: Path) -> None:
    builder = ready_to_save(EXAMPLE_TABLES)
    press(builder, "Save as a table")
    hql = (project / "tables/mart_dev/good_runs.hql").read_text(encoding="utf-8")
    assert "INSERT OVERWRITE TABLE mart_dev.good_runs" in hql
    assert "status = 'SUCCESS'" in hql and "FROM ops.job_runs" in hql
    assert "SavedTable(" in (project / "tables/mart_dev/good_runs.py").read_text("utf-8")
    assert (project / "tables/ops/job_runs.py").is_file()
    assert "tables/mart_dev/good_runs.py" in note_of(builder)


def test_save_as_a_table_reads_a_tables_real_name(project: Path) -> None:
    builder = ready_to_save(EXAMPLE_TABLES)
    set_to(builder, "Table", "job_runs")
    set_to(builder, "Its database, if another", "raw")
    set_to(builder, "Its name there, if another", "runs")
    press(builder, "Save as a table")
    hql = (project / "tables/mart_dev/good_runs.hql").read_text(encoding="utf-8")
    assert "FROM raw.runs" in hql and "ops.job_runs" not in hql


def test_save_as_a_table_leaves_a_file_that_is_there(project: Path) -> None:
    mine = project / "tables/mart_dev/good_runs.py"
    mine.parent.mkdir(parents=True, exist_ok=True)
    mine.write_text("# My own logic\n", encoding="utf-8")
    builder = ready_to_save(EXAMPLE_TABLES)
    press(builder, "Save as a table")
    assert mine.read_text(encoding="utf-8") == "# My own logic\n"
    assert "tables/mart_dev/good_runs.py" in note_of(builder)


# --- A Python without ipywidgets, and a notebook that shows no controls -----------------------

LIVE_CONTROLS = "application/vnd.jupyter.widget-view+json"


def assert_says_what_to_ask_for(text: str) -> None:
    assert "\n" not in text.strip()
    assert "ipywidgets" in text and "ask" in text.lower() and "workspace" in text


def test_a_cell_shows_the_controls_and_one_line_where_a_notebook_cannot() -> None:
    from sqlglot_composer import SQLBuilder

    shown = SQLBuilder()._repr_mimebundle_()
    assert LIVE_CONTROLS in shown
    assert_says_what_to_ask_for(shown["text/plain"])


def test_it_starts_with_the_samples() -> None:
    from sqlglot_composer import SQLBuilder

    assert list(SQLBuilder().drawing.sources) == list(SAMPLES)


@pytest.fixture
def without_ipywidgets(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The Toolbox imported again in a Python that has no ipywidgets."""
    for name in toolbox_modules():
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "ipywidgets", None)
    yield
    # Every module of that import goes, before the ones the other tests hold come back.
    for name in toolbox_modules():
        del sys.modules[name]


def toolbox_modules() -> list[str]:
    return [name for name in sys.modules if name.partition(".")[0] == "sqlglot_composer"]


def test_without_ipywidgets_the_toolbox_imports_and_one_line_says_what_to_ask_for(
        without_ipywidgets: None) -> None:
    toolbox = importlib.import_module("sqlglot_composer")
    shown = toolbox.SQLBuilder()._repr_mimebundle_()
    assert LIVE_CONTROLS not in shown
    assert_says_what_to_ask_for(shown["text/plain"])


def test_a_drawing_works_without_any_controls(without_ipywidgets: None) -> None:
    drawing = importlib.import_module("sqlglot_composer.sql_builder.drawing").Drawing()
    drawing.add_table("runs", RUNS)
    drawing.database = "ops"
    drawing.put_in("filter")
    drawing.answer(0, keep("mins", ">", "10")[1])
    assert drawing.result()["finals"]["result"]["rows"] == [[1, 10, 12], [3, 11, 40]]
    assert "mins > 10" in hive(drawing.workbook())["result"]


def test_ipywidgets_is_pinned_for_dev_and_not_asked_of_a_user() -> None:
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert re.search(r"^ipywidgets==\d", dev, re.MULTILINE)
    assert "ipywidgets" not in (ROOT / "requirements.txt").read_text(encoding="utf-8")
