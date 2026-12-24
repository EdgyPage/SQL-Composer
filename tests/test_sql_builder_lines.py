"""A drawing of several named lines in SQL Builder (toolbox-9-build ticket 68).

A line starts from a table or from another line, and a Join or a Stack takes either. In the SQL
a line is a CTE of its name, and in the workbook a query of its name. Each piece of work here
is done through the controls, as `builder_notebook.py`'s docstring names them: "Add a line"
adds one and chooses it, "Line" chooses one, "The line's name" and "Take this line out" are of
the one chosen, and "Save the line" says which one is saved. With one line, only "Add a line" is
shown of them. The rows expected are worked out by hand; those shown are the executor's, of the
SQL shown.
"""

from __future__ import annotations

import copy
import re
from html import unescape
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest
from builder_notebook import (
    LABELS, choose_shape, compared, control, fill, grouped, hive, keeping,
    keeping_first, names_of, new_builder, note_of, open_workbook, plain_words, press, set_to,
    shown_widgets, take_shape_out, with_value, words_of,
)

from excel_eval_tasks import runs_table, table
from formula_workbook import ExcelTable, FormulaWorkbook, saved

from sqlglot_composer import SQLBuilder
from sqlglot_composer.sql_builder.core.writing import read_hive
from sqlglot_composer.sql_builder.workbooks.hive import hive_texts, workbook_hive
from sqlglot_composer.sql_builder.workbooks.reader import read_workbook

RUNS = ("run_id,job_id,status,mins\n1,10,SUCCESS,12\n2,10,FAILED,3\n3,11,SUCCESS,40\n"
        "4,12,FAILED,7")
JOBS = "job_id,team\n10,data\n11,finance\n12,data"
TABLES = {"runs": RUNS, "jobs": JOBS}
Shape = tuple[str, dict[str, Any]]
Lines = list[tuple[str, str, list[Shape]]]  # each line's name, its start and its shapes

FAILED = keeping("all", with_value("status", "=", "FAILED"))


def join(other: str, *columns: str) -> Shape:
    return "join", {"other": other, "keys": ["job_id"], "other_keys": ["job_id"],
                    "kind": "LeftOuter", "columns": list(columns)}


def pick(*columns: str, **renames: str) -> Shape:
    return "pick", {"columns": list(columns), "renames": renames}


def new_column(name: str, formula: str) -> Shape:
    return "new_column", {"name": name, "formula": formula}


TWO_TOTALS: Lines = [
    ("all_runs", "runs", [grouped(["job_id"], ("mins", "List.Sum", "mins"))]),
    ("failed_runs", "runs", [FAILED, grouped(["job_id"], ("fails", "Count rows", ""))]),
    ("by_job", "all_runs", [join("failed_runs", "fails")])]
ONE_ON_ANOTHER: Lines = [
    ("job_totals", "runs", [grouped(["job_id"], ("mins", "List.Sum", "mins"))]),
    ("with_total", "runs", [grouped([], ("mins", "List.Sum", "mins")),
                            new_column("job_id", "0"), pick("job_id", "mins"),
                            ("stack", {"other": "job_totals"})])]
READ_TWICE: Lines = [
    ("long_runs", "runs", [keeping("all", with_value("mins", ">", "5"))]),
    ("per_job", "long_runs", [grouped(["job_id"], ("runs", "Count rows", ""))]),
    ("listed", "long_runs", [join("per_job", "runs"), pick("run_id", "job_id", "runs")])]
STACKED_SQL = """\
WITH job_totals AS (
  SELECT
    job_id,
    SUM(mins) AS mins
  FROM ops.runs
  GROUP BY
    job_id
), with_total_1 AS (
  SELECT
    t.mins,
    0 AS job_id
  FROM (
    SELECT
      SUM(mins) AS mins
    FROM ops.runs
  ) AS t
)
SELECT
  job_id,
  mins
FROM with_total_1
UNION ALL
SELECT
  job_id,
  mins
FROM job_totals"""
READ_TWICE_SQL = """\
WITH long_runs AS (
  SELECT
    run_id,
    job_id
  FROM ops.runs
  WHERE
    mins > 5
), per_job AS (
  SELECT
    job_id,
    COUNT(*) AS runs
  FROM long_runs
  GROUP BY
    job_id
)
SELECT
  r.run_id,
  r.job_id,
  j.runs
FROM long_runs AS r
LEFT JOIN per_job AS j
  ON r.job_id = j.job_id"""
# Each drawing: its lines, the SQL of the last, and its rows.
DRAWN: dict[str, tuple[Lines, str, list[list[object]]]] = {
    "two totals joined": (TWO_TOTALS, """\
WITH all_runs AS (
  SELECT
    job_id,
    SUM(mins) AS mins
  FROM ops.runs
  GROUP BY
    job_id
), failed_runs AS (
  SELECT
    job_id,
    COUNT(*) AS fails
  FROM ops.runs
  WHERE
    status = 'FAILED'
  GROUP BY
    job_id
)
SELECT
  r.job_id,
  r.mins,
  j.fails
FROM all_runs AS r
LEFT JOIN failed_runs AS j
  ON r.job_id = j.job_id""", [[10, 15, 1], [11, 40, None], [12, 7, 1]]),
    "one line stacked on another": (ONE_ON_ANOTHER, STACKED_SQL, [
        [0, 62], [10, 15], [11, 40], [12, 7]]),
    "a line read twice": (READ_TWICE, READ_TWICE_SQL, [[1, 10, 1], [3, 11, 1], [4, 12, 1]]),
}


# --- Drawing lines ----------------------------------------------------------------------------


def add_shapes(builder: Any, shapes: list[Shape]) -> None:
    for kind, answers in shapes:
        press(builder, LABELS[kind])
        fill(builder, kind, answers)


def draw(lines: Lines, tables: dict[str, str] | None = None) -> Any:
    """SQL Builder with these lines drawn in its panels, one after another."""
    builder = new_builder(tables or TABLES)
    set_to(builder, "The database they are in", "ops")
    for number, (name, start, shapes) in enumerate(lines):
        if number:
            press(builder, "Add a line")
            set_to(builder, "The line's name", name)
        else:
            set_to(builder, "The table you save is called", name)
        set_to(builder, "Start from", start)
        add_shapes(builder, shapes)
    assert note_of(builder) == ""
    return builder


def lines_of(builder: Any) -> list[tuple[str, str, list[Shape]]]:
    """Each line drawn, without what no workbook holds, a column chosen for a count of rows or a
    rank, or what an opened one alone says, how a Filter's value was written there."""
    lines = []
    for line in builder.drawing.lines:
        shapes = []
        for shape in line.shapes:
            answers = copy.deepcopy(shape.answers)
            for item in answers.get("conditions", {}).get("items", []):
                item.pop("opened_text", None)
            for each in [answers, *answers.get("totals", [])]:
                if "Count rows" in each.values() or "rank" in each.values():
                    each["column"] = ""
            shapes.append((shape.kind, answers))
        lines.append((line.name, line.start, shapes))
    return lines


def sql_of(builder: Any) -> str:
    return control(builder, "The SQL").value


def rows_shown(builder: Any) -> list[list[object]]:
    """The rows of the table saved, in order."""
    [result] = builder.drawing.finals().values()
    return sorted(result["rows"], key=repr)


def opened_again(builder: Any) -> Any:
    again = SQLBuilder()
    open_workbook(again, builder.drawing.workbook())
    assert note_of(again).startswith("Done."), note_of(again)
    set_to(again, "The database they are in", "ops")
    return again


def offered(builder: Any, name: str) -> list[object]:
    return [value for _, value in control(builder, name).options]


def refused(builder: Any, *words: str) -> None:
    said = note_of(builder)
    assert said.startswith("Not done. ")
    assert [word for word in words if word not in said] == [], said


# --- The SQL and the rows ---------------------------------------------------------------------


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_several_lines_give_the_sql_and_the_rows_expected(drawn: str) -> None:
    lines, sql, rows = DRAWN[drawn]
    builder = draw(lines)
    assert sql_of(builder) == sql
    assert rows_shown(builder) == rows


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_the_workbook_converts_to_the_same_sql_with_a_query_for_each_line(drawn: str) -> None:
    lines, sql, _ = DRAWN[drawn]
    workbook = read_workbook(draw(lines).drawing.workbook())
    assert hive_texts(workbook_hive(workbook, database="ops")) == {lines[-1][0]: sql}
    assert {name for name, _, _ in lines} <= {query.name for query in workbook.queries}


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_the_excel_file_opens_again_as_the_same_lines(drawn: str) -> None:
    builder = draw(DRAWN[drawn][0])
    again = opened_again(builder)
    assert lines_of(again) == lines_of(builder)
    assert again.drawing.result == builder.drawing.result
    assert sql_of(again) == sql_of(builder)
    assert again.drawing.workbook() == builder.drawing.workbook()


def test_a_line_that_only_starts_another_stays_a_line_when_opened() -> None:
    builder = draw([("long_runs", "runs", [keeping("all", with_value("mins", ">", "5"))]),
                    ("by_job", "long_runs", [grouped(["job_id"], ("n", "Count rows", ""))])])
    assert rows_shown(builder) == [[10, 1], [11, 1], [12, 1]]
    assert lines_of(opened_again(builder)) == lines_of(builder)


# --- Formula columns, which a workbook puts on a Table ----------------------------------------


# Each: its lines, and the rows of the last. A line's New columns are its own: no other line
# that reads the same rows has them.
WITH_FORMULAS: dict[str, tuple[Lines, list[list[object]]]] = {
    "on a table another line starts from": (
        [("hours", "runs", [new_column("twice", "[@mins]*2")]),
         ("both", "runs", [pick("run_id", "job_id"), ("join", {
             "other": "hours", "keys": ["run_id"], "other_keys": ["run_id"],
             "kind": "LeftOuter", "columns": ["twice"]})])],
        [[1, 10, 24], [2, 10, 6], [3, 11, 80], [4, 12, 14]]),
    "on a table no other line reads": (
        [("hours", "runs", [new_column("twice", "[@mins]*2"), FAILED]),
         ("by_job", "jobs", [join("hours", "twice")])],
        [[10, "data", 6], [11, "finance", None], [12, "data", 14]]),
    "on a line": (
        [("job_totals", "runs", [grouped(["job_id"], ("mins", "List.Sum", "mins"))]),
         ("doubled", "job_totals", [new_column("twice", "[@mins]*2")]),
         ("listed", "job_totals", [join("doubled", "twice")])],
        [[10, 15, 30], [11, 40, 80], [12, 7, 14]]),
    "on a line, then a filter": (
        [("job_totals", "runs", [grouped(["job_id"], ("mins", "List.Sum", "mins"))]),
         ("doubled", "job_totals", [new_column("twice", "[@mins]*2"),
                                    keeping("all", with_value("twice", ">", "20"))])],
        [[10, 15, 30], [11, 40, 80]]),
    "at the end of a line read": (
        [("job_totals", "runs", [grouped(["job_id"], ("mins", "List.Sum", "mins")),
                                 new_column("twice", "[@mins]*2")]),
         ("big", "job_totals", [keeping("all", with_value("twice", ">", "20"))])],
        [[10, 15, 30], [11, 40, 80]]),
    "that compare rows of a line": (
        [("job_totals", "runs", [grouped(["job_id"], ("mins", "List.Sum", "mins"))]),
         ("ranked", "job_totals", [compared("place", "rank", [], ("mins", "descending"))]),
         ("top", "ranked", [keeping("all", with_value("place", "=", "1"))])],
        [[11, 40, 1]]),
    "that read a whole line": (
        [("failed", "runs", [FAILED]),
         ("shared", "jobs", [
             new_column("lost", "SUMIFS(failed[mins],failed[job_id],[@job_id])")])],
        [[10, "data", 3], [11, "finance", 0], [12, "data", 7]]),
}


@pytest.mark.parametrize("drawn", list(WITH_FORMULAS))
def test_new_columns_of_a_line_are_its_own(drawn: str) -> None:
    lines, rows = WITH_FORMULAS[drawn]
    builder = draw(lines)
    assert rows_shown(builder) == rows
    assert hive(builder.drawing.workbook())[lines[-1][0]] == sql_of(builder)
    again = opened_again(builder)
    assert lines_of(again) == lines_of(builder)
    assert sql_of(again) == sql_of(builder)
    assert again.drawing.workbook() == builder.drawing.workbook()


def test_a_line_given_as_it_is_is_read_with_no_query_around_it() -> None:
    builder = draw(WITH_FORMULAS["on a line"][0][:2])
    assert sql_of(builder).endswith(
        ")\nSELECT\n  job_id,\n  mins,\n  mins * 2 AS twice\nFROM job_totals")


# A line may be named as SQL Builder names a step of its queries, or as another line's table
# between two queries, or as a column, or as a word of the M that writes them.
@pytest.mark.parametrize("name", ["Grouped", "Joined", "Source", "last_1", "mins", "job_id",
                                  "Name", "Content", "number"])
def test_a_line_may_have_the_name_of_a_step(name: str) -> None:
    builder = draw([(name, "runs", [grouped(["job_id"], ("mins", "List.Sum", "mins"))]),
                    ("last", "jobs", [join(name, "mins"), new_column("more", "[@mins]+1"),
                                      grouped(["team"], ("most", "List.Max", "more"))])])
    assert rows_shown(builder) == [["data", 16], ["finance", 41]]
    assert f"WITH {name} AS (" in sql_of(builder) and "_query" not in sql_of(builder)
    assert lines_of(opened_again(builder)) == lines_of(builder)


# --- One line, as before ----------------------------------------------------------------------


def test_a_drawing_of_one_line_saves_the_workbook_it_did_before() -> None:
    """The Power Query sheet of one line of two queries, as ticket 67 saved it: no word of
    lines is in it."""
    builder = draw([("result", "runs", [FAILED, new_column("twice", "[@mins]*2"),
                                        pick("job_id", "twice")])])
    source = 'Source = Excel.CurrentWorkbook(){[Name="%s"]}[Content]'
    assert sheet_texts(builder.drawing.workbook()) == [
        "Query result_1:",
        f"let\n    {source % 'runs'},\n    Filtered = Table.SelectRows(Source, each [status] = "
        '"FAILED")\nin\n    Filtered',
        "Query result:",
        f"let\n    {source % 'result_1'},\n    Picked = Table.SelectColumns(Source, "
        '{"job_id", "twice"})\nin\n    Picked',
        "Rows worked out by SQL Builder, not by Excel (keep this line): result_1",
        "Rows worked out by SQL Builder, not by Excel (keep this line): result"]


def test_several_lines_and_the_one_saved_are_named_on_the_power_query_sheet() -> None:
    assert sheet_texts(draw(TWO_TOTALS).drawing.workbook())[-2:] == [
        "Lines drawn in SQL Builder, in order (keep this line): all_runs, failed_runs, by_job",
        "The line SQL Builder saves (keep this line): by_job"]


def sheet_texts(workbook: bytes) -> list[str]:
    """The cells of a workbook's last sheet, its Power Query sheet, in order."""
    with ZipFile(BytesIO(workbook)) as parts:
        last = max(name for name in parts.namelist() if name.startswith("xl/worksheets/sheet"))
        sheet = parts.read(last).decode("utf-8")
    return [unescape(text) for text in re.findall(r"<t [^>]*>(.*?)</t>", sheet, re.DOTALL)]


# --- Which line is saved ----------------------------------------------------------------------


def test_the_last_line_is_saved_unless_another_is_chosen(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    builder = draw(TWO_TOTALS)
    assert control(builder, "Save the line").value == "by_job"
    set_to(builder, "Save the line", "failed_runs")
    assert "WITH" not in sql_of(builder) and "COUNT(*) AS fails" in sql_of(builder)
    assert control(builder, "The table you save is called").value == "failed_runs"
    said = words_of(builder.hive)
    assert "by_job" in said and "all_runs" in said  # the lines this SQL leaves out
    press(builder, "Save all")
    assert "GROUP BY" in Path("outputs/failed_runs.hql").read_text("utf-8")
    again = opened_again(builder)
    assert again.drawing.result == "failed_runs"
    assert lines_of(again) == lines_of(builder)


def test_a_line_added_after_another_was_chosen_leaves_the_choice() -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "Save the line", "all_runs")
    press(builder, "Add a line")
    assert builder.drawing.result == "all_runs"


def test_an_unfinished_line_the_result_doesnt_read_stops_the_excel_file_alone(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    builder = draw(TWO_TOTALS)
    press(builder, "Add a line")
    assert "SELECT" not in sql_of(builder)
    set_to(builder, "Save the line", "by_job")
    assert sql_of(builder).startswith("WITH all_runs AS (")
    press(builder, "Save as Excel")
    refused(builder, "line_4", "no shape")
    press(builder, "Save SQL")
    assert note_of(builder).startswith("Done.")


# --- Lines added, renamed, taken out ----------------------------------------------------------


def test_one_line_shows_no_control_of_several_but_add_a_line() -> None:
    builder = new_builder(TABLES)
    names = [name for widget in shown_widgets(builder.whole) for name in names_of(widget)]
    assert "Add a line" in names
    of_several = {"Line", "The line's name", "Take this line out", "Save the line"}
    assert of_several & set(names) == set()


def test_a_line_starts_from_any_table_or_other_line_and_a_join_takes_either() -> None:
    builder = draw(TWO_TOTALS)
    assert offered(builder, "Line") == ["all_runs", "failed_runs", "by_job"]
    assert offered(builder, "Start from") == ["runs", "jobs", "all_runs", "failed_runs"]
    assert offered(builder, "Join the table") == ["runs", "jobs", "all_runs", "failed_runs"]
    set_to(builder, "Line", "all_runs")
    assert offered(builder, "Start from") == ["runs", "jobs", "failed_runs", "by_job"]


@pytest.mark.parametrize("change", ["start", "join", "formula"])
def test_lines_that_would_read_each_other_in_a_circle_are_refused_by_name(change: str) -> None:
    builder = draw(TWO_TOTALS)
    before = lines_of(builder)
    set_to(builder, "Line", "failed_runs")
    if change == "start":
        set_to(builder, "Start from", "by_job")
    elif change == "join":
        press(builder, "Join")
        before = copy.deepcopy(lines_of(builder))
        set_to(builder, "Join the table", "by_job")
    else:
        press(builder, "New column")
        before = copy.deepcopy(lines_of(builder))
        set_to(builder, "Its formula", "SUM(by_job[mins])")
    refused(builder, "failed_runs", "by_job", "circle")
    assert lines_of(builder) == before
    assert control(builder, "Start from").value == "runs"


def test_a_line_that_comes_to_read_a_later_one_stands_after_it() -> None:
    builder = draw([("one", "runs", [FAILED]), ("two", "runs", [pick("job_id", "mins")])])
    set_to(builder, "Line", "one")
    press(builder, "Join")
    fill(builder, "join", {**join("two")[1], "columns": []})
    assert [line.name for line in builder.drawing.lines] == ["two", "one"]
    assert builder.drawing.result == "one"
    assert "WITH two AS (" in sql_of(builder)


def test_a_line_renamed_is_renamed_where_it_is_read() -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "Line", "failed_runs")
    set_to(builder, "The line's name", "failures")
    assert control(builder, "Line").value == "failures"
    assert "LEFT JOIN failures AS j" in sql_of(builder) and "failed_runs" not in sql_of(builder)
    set_to(builder, "Line", "all_runs")
    set_to(builder, "The line's name", "totals")
    assert builder.drawing.lines[-1].start == "totals"


@pytest.mark.parametrize("name", ["runs", "Failed_Runs", "two words", ""])
def test_a_line_is_not_given_a_name_the_sql_cant_have(name: str) -> None:
    builder = draw(TWO_TOTALS)
    for control_name in ("The line's name", "The table you save is called"):
        set_to(builder, control_name, name)
        refused(builder, "letters, digits and _")
        assert control(builder, control_name).value == "by_job"


def test_a_table_is_not_given_a_lines_name() -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "Table", "jobs")
    set_to(builder, "Its name", "All_Runs")
    refused(builder, "line")


def test_a_table_renamed_or_taken_off_is_looked_for_in_every_line() -> None:
    builder = draw([("teams", "runs", [join("jobs", "team")]), ("last", "runs", [FAILED])])
    set_to(builder, "Table", "jobs")
    press(builder, "Take this table off")
    refused(builder, "Join", "teams", "jobs")
    set_to(builder, "Its name", "work")
    assert builder.drawing.lines[0].shapes[0].answers["other"] == "work"
    set_to(builder, "Table", "runs")
    set_to(builder, "Its name", "every_run")
    assert [line.start for line in builder.drawing.lines] == ["every_run", "every_run"]


def test_a_line_is_taken_out_when_nothing_reads_it() -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "Line", "failed_runs")
    press(builder, "Take this line out")
    refused(builder, "by_job", "failed_runs")
    set_to(builder, "Line", "by_job")
    press(builder, "Take this line out")
    assert [line.name for line in builder.drawing.lines] == ["all_runs", "failed_runs"]
    assert builder.drawing.result == "failed_runs"


# Each change: the control, and what is chosen or typed there, or None for a button.
UNDONE = {
    "added": ("Add a line", None),
    "renamed": ("The line's name", "other"),
    "taken out": ("Take this line out", None),
    "saved in place of the last": ("Save the line", "all_runs"),
    "started elsewhere": ("Start from", "failed_runs"),
}


@pytest.mark.parametrize("change", list(UNDONE))
def test_undo_covers_a_line(change: str) -> None:
    builder = draw(TWO_TOTALS)
    before = (copy.deepcopy(lines_of(builder)), builder.drawing.result)
    name, value = UNDONE[change]
    if value is None:
        press(builder, name)
    else:
        set_to(builder, name, value)
    after = (copy.deepcopy(lines_of(builder)), builder.drawing.result)
    assert after != before
    press(builder, "Undo")
    assert (lines_of(builder), builder.drawing.result) == before
    press(builder, "Redo")
    assert (lines_of(builder), builder.drawing.result) == after


def test_undo_shows_the_line_it_changes_and_choosing_a_line_is_no_change() -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "Line", "all_runs")
    choose_shape(builder, 0)
    set_to(builder, "Total 1: name", "minutes")
    set_to(builder, "Line", "failed_runs")
    press(builder, "Undo")
    assert control(builder, "Line").value == "all_runs"
    assert "minutes" not in sql_of(builder) and sql_of(builder) == DRAWN["two totals joined"][1]


# --- What is said -----------------------------------------------------------------------------


def test_a_line_that_reads_an_unfinished_one_says_which_to_finish() -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "Line", "failed_runs")
    choose_shape(builder, 0)
    set_to(builder, "Condition 1: value", "")
    assert "SELECT" not in sql_of(builder)
    said = words_of(builder.hive)
    assert "Shape 1, Filter" in said and "failed_runs" in said
    set_to(builder, "Line", "by_job")
    choose_shape(builder, 0)
    assert "a fix to the line failed_runs, first" in words_of(builder.panel)


def test_a_column_a_line_no_longer_gives_is_said_where_it_is_read() -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "Line", "failed_runs")
    choose_shape(builder, 1)
    set_to(builder, "Total 1: name", "lost")
    set_to(builder, "Line", "by_job")
    choose_shape(builder, 0)
    assert "another column in place of fails, which failed_runs doesn't have" in words_of(
        builder.panel)


def test_a_tie_in_a_line_the_result_reads_is_said_with_its_line() -> None:
    tied = "id,job,day\n1,10,2026-09-01\n2,10,2026-09-01"
    builder = draw([("latest", "ranked", [keeping_first(1, ["job"], ("day", "descending"))]),
                    ("n", "latest", [grouped([], ("n", "Count rows", ""))])],
                   {"ranked": tied})
    first = sql_of(builder).split("\n")[0]
    assert first.startswith("-- Shape 1, Keep") and "latest" in first and "tie" in first


# --- Names, and what a formula reads by them --------------------------------------------------


def total_of(line: str) -> Shape:
    return new_column("q", f"SUM({line}[mins])")


def test_a_name_a_formula_waits_for_is_refused_where_it_makes_a_circle() -> None:
    builder = draw([("a", "runs", [total_of("totals")]),
                    ("line_2", "a", [grouped(["job_id"], ("mins", "List.Sum", "mins"))])])
    before = lines_of(builder)
    set_to(builder, "The line's name", "totals")
    refused(builder, "circle", "a would read totals", "totals would read a", "another name")
    assert lines_of(builder) == before
    assert control(builder, "The line's name").value == builder.drawing.result == "line_2"
    set_to(builder, "Line", "a")
    set_to(builder, "The table you save is called", "totals")  # the line that isn't shown
    refused(builder, "circle")
    assert lines_of(builder) == before


def test_a_line_added_with_a_name_a_formula_waits_for_stands_before_its_reader() -> None:
    builder = draw([("a", "runs", [total_of("line_2")])])
    press(builder, "Add a line")
    assert note_of(builder) == ""
    add_shapes(builder, [FAILED])
    assert [line.name for line in builder.drawing.lines] == ["line_2", "a"]
    set_to(builder, "Save the line", "a")
    assert rows_shown(builder)[0] == [1, 10, "SUCCESS", 12, 10]


def test_a_formula_that_reads_its_own_line_before_a_step_is_unfinished_and_says_so(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    builder = draw([("a", "runs", [FAILED]), ("b", "runs", [FAILED, total_of("b")])])
    assert rows_shown(builder) == [[2, 10, "FAILED", 3, 10], [4, 12, "FAILED", 7, 10]]
    assert rows_shown(opened_again(builder)) == rows_shown(builder)
    add_shapes(builder, [FAILED])
    assert "SELECT" not in sql_of(builder)
    assert "Shape 2, New column, of the line b" in words_of(builder.hive)
    for button in ("Save SQL", "Save as Excel"):
        press(builder, button)
        refused(builder, "take b out of its formula")
    choose_shape(builder, 1)
    assert "take b out of its formula" in words_of(builder.panel)


@pytest.mark.parametrize("shapes", [[total_of("result"), FAILED], [total_of("Result")]])
def test_one_line_alone_says_so_too(shapes: list[Shape]) -> None:
    builder = draw([("result", "runs", shapes)])
    assert "of its formula" in words_of(builder.hive)
    press(builder, "Save as Excel")
    refused(builder, "of its formula")


def test_the_rows_of_a_formula_on_its_own_line_stay_while_a_later_one_is_unfinished() -> None:
    builder = draw([("a", "runs", [FAILED]), ("b", "runs", [FAILED, total_of("b")])])
    press(builder, "New column")
    choose_shape(builder, 1)
    assert "There is no column" not in words_of(builder.panel)
    assert [row[-1] for row in builder.drawing.answered()["shapes"][1]["rows"]] == [10, 10]


def test_a_loop_the_lines_dont_show_is_said_and_never_saved() -> None:
    """A formula may name the Table between two queries of a line, which no control names."""
    builder = draw([("a", "runs", [FAILED, total_of("b_1")]),
                    ("b", "a", [FAILED, new_column("r", "1"), FAILED])])
    assert "loop" in words_of(builder.hive)
    for button in ("Save SQL", "Save as Excel"):
        press(builder, button)
        refused(builder, "loop")


@pytest.mark.parametrize("lines", [1, 2])
def test_a_line_its_own_formula_names_keeps_its_name(lines: int) -> None:
    builder = draw([("a", "runs", [FAILED]), ("b", "runs", [FAILED, total_of("B")])][-lines:])
    set_to(builder, "The table you save is called", "c")
    refused(builder, "Shape 2, New column", "names b", "Change that formula first")
    assert control(builder, "The table you save is called").value == "b"


def test_a_table_a_formula_names_keeps_its_name() -> None:
    builder = draw([("a", "jobs", [total_of("runs")])])
    set_to(builder, "Table", "runs")
    set_to(builder, "Its name", "job_runs")
    refused(builder, "Shape 1, New column", "names runs", "Change that formula first")
    assert control(builder, "Its name").value == "runs"
    assert rows_shown(builder)[0] == [10, "data", 62]


@pytest.mark.parametrize("name", ["1", "123", "1abc", "Keys", "parameters"])
def test_a_line_is_not_given_a_name_no_excel_table_can_have(name: str) -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "The line's name", name)
    refused(builder, "digit", "Keys", "Parameters")
    alone = draw([(name, "runs", [FAILED])])
    assert "digit" in words_of(alone.hive) and "SELECT" not in sql_of(alone)
    press(alone, "Save as Excel")
    refused(alone, "digit")
    press(alone, "Add a line")
    refused(alone, "digit")


@pytest.mark.parametrize("name", ["true", "null", "error", "type", "in", "shared"])
@pytest.mark.parametrize("is_line", [True, False])
def test_a_line_or_a_table_may_have_the_name_of_a_word_of_m(name: str, is_line: bool) -> None:
    lines = [(name, "runs", [FAILED])] if is_line else []
    tables = TABLES if is_line else {**TABLES, name: RUNS}
    builder = draw([*lines, ("last", "jobs", [join(name, "mins")])], tables)
    assert [row[1] for row in rows_shown(builder)][-2:] == ["finance", "data"]
    assert builder.drawing.answered()["refused"] == []
    again = opened_again(builder)
    assert lines_of(again) == lines_of(builder) and sql_of(again) == sql_of(builder)


def test_a_table_whose_name_starts_with_a_digit_can_be_joined() -> None:
    builder = draw([("last", "jobs", [join("2026_runs", "mins")])],
                   {"jobs": JOBS, "2026_runs": RUNS})
    assert rows_shown(builder)[-1] == [12, "data", 7]
    assert sql_of(opened_again(builder)) == sql_of(builder)


def test_a_table_is_not_named_as_a_sheet_of_settings(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    Path("inputs").mkdir()
    Path("inputs/ops.keys.csv").write_text(JOBS, "utf-8")
    builder = new_builder(TABLES)
    set_to(builder, "Its name", "Keys")
    refused(builder, "Keys", "Parameters")
    press(builder, "Read the folder again")
    set_to(builder, "ops.keys.csv", True)
    assert list(builder.drawing.sources)[-1] == "keys_2"
    assert builder.drawing.names["keys_2"] == {"database": "ops", "table": "keys"}


def test_a_table_added_takes_a_name_no_line_has() -> None:
    builder = draw([("table_3", "runs", [FAILED]), ("last", "table_3", [FAILED])])
    press(builder, "Add a table")
    assert note_of(builder) == ""
    assert control(builder, "Its name").value == "table_3_2"


# --- The shape chosen, where its line is renamed ----------------------------------------------


def test_a_shape_put_on_a_workbook_of_formulas_alone_is_chosen() -> None:
    builder = SQLBuilder()
    open_workbook(builder, Path("copilot/examples/01_formulas.xlsx").read_bytes())
    count = len(builder.drawing.shapes)
    press(builder, "Filter")
    assert control(builder, "Shape").value == count
    assert control(builder, "Condition 1: column")


@pytest.mark.parametrize("name", ["The line's name", "The table you save is called"])
def test_a_line_renamed_keeps_the_shape_chosen(name: str) -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, name, "both")
    assert control(builder, "Shape").value == 0


# --- What the Excel file is converted to ------------------------------------------------------


def test_the_note_says_which_tables_the_excel_file_makes(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    builder = draw(TWO_TOTALS)
    press(builder, "Save as Excel")
    assert "convert_workbook" not in note_of(builder)  # it makes the line saved
    set_to(builder, "Save the line", "all_runs")
    press(builder, "Save as Excel")
    said = note_of(builder)
    assert "convert_workbook makes by_job from the .xlsx file" in said
    assert "It doesn't make all_runs" in said and "Save SQL" in said
    made = workbook_hive(read_workbook(Path("outputs/all_runs.xlsx").read_bytes())).finals
    assert list(made) == ["by_job"]


def test_the_note_names_each_line_nothing_reads(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    builder = draw([(name, "runs", [FAILED]) for name in ("alpha", "beta", "gamma")])
    press(builder, "Save as Excel")
    said = note_of(builder)
    assert "convert_workbook makes alpha, beta and gamma from the .xlsx file" in said
    assert "It doesn't make" not in said


# --- Lean lines -------------------------------------------------------------------------------


def test_a_line_carries_no_column_of_the_same_name_as_one_read_elsewhere() -> None:
    builder = draw([
        ("per", "runs", [new_column("dbl", "[@mins]*2"),
                         grouped(["status"], ("most", "List.Max", "dbl"))]),
        ("last", "jobs", [join("runs", "status", "mins"),
                          ("join", {"other": "per", "keys": ["status"],
                                    "other_keys": ["status"], "kind": "LeftOuter",
                                    "columns": ["most"]})])])
    query = read_hive(sql_of(builder))[0]
    assert {cte.alias: cte.this.named_selects for cte in query.ctes}["per_1"] == [
        "status", "dbl"]
    assert rows_shown(builder)[0] == [10, "data", "FAILED", 3, 14]


def test_a_line_only_counted_carries_one_column() -> None:
    builder = draw([("base", "jobs", [keeping("all", with_value("team", "=", "data"))]),
                    ("n", "base", [grouped([], ("n", "Count rows", ""))])])
    query = read_hive(sql_of(builder))[0]
    assert [cte.this.named_selects for cte in query.ctes] == [["job_id"]]
    assert rows_shown(builder) == [[2]]


# --- The picture ------------------------------------------------------------------------------


def test_the_picture_names_each_line_and_draws_an_arrow_where_one_feeds_another() -> None:
    builder = draw(TWO_TOTALS)
    picture = builder.picture.value
    names = re.findall(r'<text class="line-name([^"]*)"[^>]*>(.*?)</text>', picture)
    assert names == [("", "all_runs"), ("", "failed_runs"), (" shown", "by_job")]
    # by_job starts from all_runs and joins failed_runs.
    assert len(re.findall(r'<path class="e between"', picture)) == 2
    words = plain_words(picture)
    assert "the line you start from" in words and "joined in" in words
    # The last step of the line saved, alone, is the table saved.
    assert len(re.findall(r'<g class="n output', picture)) == 1


def test_a_drawing_of_one_line_is_drawn_with_no_line_name() -> None:
    builder = draw(TWO_TOTALS[:1])
    assert "line-name" not in builder.picture.value


def test_the_box_of_the_chosen_shape_is_the_chosen_lines() -> None:
    builder = draw(TWO_TOTALS)
    set_to(builder, "Line", "failed_runs")
    assert control(builder, "Shape").value is None
    choose_shape(builder, 1)
    [chosen] = re.findall(r'<g class="n [^"]*chosen".*?</g>', builder.picture.value)
    assert "2. Group and total" in plain_words(chosen)
    take_shape_out(builder)
    assert [len(line.shapes) for line in builder.drawing.lines] == [1, 1, 1]


# --- Workbooks drawn elsewhere ----------------------------------------------------------------


SOURCE = f"Source = {table('job_runs')}"


SUM_OF = ('Grouped = Table.Group(%s, {"job_id"}, {{"%s", each List.Sum([duration_mins]), type '
          "number}})")
ELSEWHERE = (
    ("every", f"let\n {SOURCE},\n {SUM_OF % ('Source', 'mins')}\nin\n Grouped"),
    ("failed", f'let\n {SOURCE},\n Filtered = Table.SelectRows(Source, each [status] = '
               f'"FAILED"),' f"\n {SUM_OF % ('Filtered', 'lost')}\nin\n Grouped"),
    ("both", 'let\n Joined = Table.ExpandTableColumn(Table.NestedJoin(every, {"job_id"}, '
             'failed, {"job_id"}, "j", JoinKind.LeftOuter), "j", {"lost"})\nin\n Joined'))


def drawn_elsewhere(*queries: tuple[str, str], loaded: dict[str, str]) -> bytes:
    """A workbook of these queries over job_runs, and the Tables `loaded` fill, each with the
    SELECT of its rows."""
    tables = [ExcelTable(name, tuple(re.findall(r"AS (\w+)", select)), select, loaded_by=name)
              for name, select in loaded.items()]
    return saved(FormulaWorkbook((runs_table(), *tables), queries=queries,
                                 queries_on_sheet=True))


def test_queries_that_read_each_other_by_name_open_as_lines() -> None:
    """As a person writes them in Excel: one query reads another by its name, and no Table
    holds the rows of the ones in between."""
    workbook = drawn_elsewhere(*ELSEWHERE, loaded={
        "both": "SELECT job_id AS job_id, 1 AS mins, 1 AS lost FROM ops.job_runs"})
    builder = SQLBuilder()
    open_workbook(builder, workbook)
    assert note_of(builder).startswith("Done."), note_of(builder)
    set_to(builder, "The database they are in", "ops")
    assert [(name, start) for name, start, _ in lines_of(builder)] == [
        ("failed", "job_runs"), ("both", "job_runs")]
    assert hive(builder.drawing.workbook()) == hive(workbook) == {"both": sql_of(builder)}


def test_a_workbook_of_two_tables_opens_with_the_last_saved_and_says_so() -> None:
    grouped_mins = "SELECT job_id AS job_id, 1 AS %s FROM ops.job_runs"
    workbook = drawn_elsewhere(*ELSEWHERE[:2], loaded={
        "every": grouped_mins % "mins", "failed": grouped_mins % "lost"})
    builder = SQLBuilder()
    open_workbook(builder, workbook)
    assert "It makes every and failed. The SQL shown is that of failed" in note_of(builder)
    assert builder.drawing.result == "failed"
