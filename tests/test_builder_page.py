"""The builder page (Toolbox 9, tickets 20 and 21, planning 02, 05, 09 and 10, ADR 0019).

One generated HTML page, opened from disk, where the user pastes rows as CSV and draws their
logic as shapes; it saves a Formula workbook the Toolbox's Excel conversion turns into Hive, so
the Hive is the Toolbox's, never the page's. `sqlglot_composer/builder_page.py`'s
`builder_page()` writes it. Its steps, and the functions its formula field takes, are written
when the page is generated from the conversion's own tables, so the page can't offer what the
conversion can't convert (planning 09 Q1).

The first tests read the page as generated. Those after them run its script (Toolbox 9, ticket
37): tests/builder_browser.py's `run_page` pastes tables, draws shapes, clicks Save and opens
workbooks under node, and the Toolbox's conversion reads what the page saved. They skip where
node isn't installed, and fail in CI. The step list, a JSON <script id="builder">, gives each
step the template the page fills to write it into the workbook: an M step of a Power Query, or
a formula column's formula. Each step's test fills its template as the page does, saves the
workbook and converts it (planning 09 Q2's first test).
The offline policy and the code audit read the page as they read the repo.
"""

from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from types import ModuleType
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from builder_browser import EDITS, Shown, Work, hive, node_program, run_page
from conftest import toolbox_module

import code_audit
from excel_eval_tasks import jobs_table, runs_table, table
from formula_workbook import ExcelTable, FormulaWorkbook, saved
from offline_policy import external_references, findings_in

from sqlglot_composer.workbook_check import (
    CheckedFinal,
    FinalHive,
    check_workbook,
    report_lines,
)
from sqlglot_composer.workbook_hive import hive_texts, workbook_hive
from sqlglot_composer.workbook_reader import read_workbook

ROOT = Path(__file__).resolve().parent.parent
# Where each Project holds the page (the build map's B7).
PAGE_PATH = "admin/builder.html"
# The page's step list and the conversion's tables it was written from.
DATA = re.compile(r'<script type="application/json" id="builder">(.*?)</script>', re.DOTALL)
STYLE_ATTRIBUTE = re.compile(r"\sstyle\s*=", re.IGNORECASE)
QUERY = "query"
FORMULA_COLUMN = "formula column"

# Each step the page offers, by its kind: what the user sees it called, what it writes into
# the workbook, the value the test fills each of its template's slots with, the workbook's
# Table that holds the result, and the Hive the conversion gives for it. A query step's
# `{source}` is the job_runs Table read as `Source`, its `{other}` the second Table read as
# `Other`.
STEPS: dict[str, tuple[str, str, dict[str, str], str, str]] = {
    "pick": ("Pick and rename", QUERY, {
        "source": "Source", "columns": '{"run_id", "duration_mins"}',
        "renames": '{{"duration_mins", "mins"}}'}, "result",
        "SELECT\n  run_id,\n  duration_mins AS mins\nFROM ops.job_runs"),
    "new_column": ("New column", FORMULA_COLUMN, {
        "name": "hours", "formula": "ROUND([@duration_mins]/60, 1)"}, "job_runs",
        "SELECT\n  run_id,\n  duration_mins,\n  ROUND(duration_mins / 60, 1) AS hours\n"
        "FROM ops.job_runs"),
    "filter": ("Filter", QUERY, {
        "source": "Source", "column": "status", "comparison": "=", "value": '"SUCCESS"'},
        "result",
        "SELECT\n  run_id,\n  job_id,\n  status,\n  duration_mins,\n  avg_retry_secs,\n  dt\n"
        "FROM ops.job_runs\nWHERE\n  status = 'SUCCESS'"),
    "group": ("Group and total", QUERY, {
        "source": "Source", "keys": '{"job_id"}', "name": "mins", "aggregate": "List.Sum",
        "column": "duration_mins"}, "result",
        "SELECT\n  job_id,\n  SUM(duration_mins) AS mins\nFROM ops.job_runs\nGROUP BY\n"
        "  job_id"),
    "join": ("Join", QUERY, {
        "source": "Source", "other": "Other", "keys": '{"job_id"}', "other_keys": '{"job_id"}',
        "kind": "LeftOuter", "columns": '{"team"}'}, "result",
        "SELECT\n  r.run_id,\n  r.job_id,\n  r.status,\n  r.duration_mins,\n  r.avg_retry_secs,"
        "\n  r.dt,\n  j.team\nFROM ops.job_runs AS r\nLEFT JOIN ops.jobs AS j\n"
        "  ON r.job_id = j.job_id"),
    "stack": ("Stack", QUERY, {"source": "Source", "other": "Other"}, "result",
              "SELECT\n  run_id,\n  job_id,\n  status,\n  duration_mins,\n  avg_retry_secs,\n"
              "  dt\nFROM ops.job_runs\nUNION ALL\nSELECT\n  run_id,\n  job_id,\n  status,\n"
              "  duration_mins,\n  avg_retry_secs,\n  dt\nFROM ops.job_runs"),
}
# The columns of each query step's result, in order, as its Table holds them.
RESULT_COLUMNS = {
    "pick": ("run_id", "mins"),
    "filter": ("run_id", "job_id", "status", "duration_mins", "avg_retry_secs", "dt"),
    "group": ("job_id", "mins"),
    "join": ("run_id", "job_id", "status", "duration_mins", "avg_retry_secs", "dt", "team"),
    "stack": ("run_id", "job_id", "status", "duration_mins", "avg_retry_secs", "dt"),
}
# The second Table each query step reads as `Other`.
OTHER = {"join": "jobs", "stack": "job_runs"}


def builder_page() -> ModuleType:
    """The page's generator, sqlglot_composer/builder_page.py."""
    return toolbox_module("builder_page")


@pytest.fixture(scope="module")
def page() -> str:
    return builder_page().builder_page()


def embedded(page: str) -> dict[str, object]:
    """The step list and tables the page holds, read from its JSON <script>."""
    found = DATA.findall(page)
    assert len(found) == 1, "the page holds one step list"
    return json.loads(found[0])


def steps_of(page: str) -> dict[str, dict[str, object]]:
    """Each step the page offers, by its kind."""
    return {step["kind"]: step for step in embedded(page)["steps"]}


def filled(template: str, slots: list[str], values: dict[str, str]) -> str:
    """`template` with each `{slot}` written as its value, as the page fills it."""
    assert set(slots) == set(values), "the test fills each slot the step names"
    for slot in slots:
        template = template.replace("{" + slot + "}", values[slot])
    return template


def workbook_of(kind: str, step: dict[str, object]) -> FormulaWorkbook:
    """The Formula workbook the page saves for the one step `step` over job_runs' rows."""
    _, writes, values, _, hive = STEPS[kind]
    text = filled(str(step["template"]), list(step["slots"]), values)
    if writes == FORMULA_COLUMN:
        return FormulaWorkbook((runs_table(("run_id", "duration_mins"),
                                           formulas={values["name"]: text}),))
    query = (f"let\n    Source = {table('job_runs')},\n"
             f"    Other = {table(OTHER.get(kind, 'jobs'))},\n    Step = {text}\nin\n    Step")
    result = ExcelTable("result", RESULT_COLUMNS[kind], hive, loaded_by="result")
    return FormulaWorkbook((runs_table(), jobs_table(), result),
                           queries=(("result", query),), queries_on_sheet=True)


# --- The steps, through the conversion (planning 09 Q2) ---------------------------------------


def test_the_page_offers_each_step_and_no_other(page: str) -> None:
    offered = steps_of(page)
    assert {kind: step["label"] for kind, step in offered.items()} == {
        kind: label for kind, (label, *_) in STEPS.items()}
    assert {kind: step["writes"] for kind, step in offered.items()} == {
        kind: writes for kind, (_, writes, *_) in STEPS.items()}


@pytest.mark.parametrize("kind", list(STEPS))
def test_each_step_saves_a_workbook_the_conversion_turns_into_the_hive_expected(
        page: str, kind: str) -> None:
    step = steps_of(page)[kind]
    _, _, _, final, hive = STEPS[kind]
    workbook = read_workbook(saved(workbook_of(kind, step)))
    assert hive_texts(workbook_hive(workbook, database="ops")) == {final: hive}


# --- What the page offers is the conversion's own (planning 09 Q1) ---------------------------


def test_the_formula_field_takes_each_function_the_conversion_reads(page: str) -> None:
    formulas = toolbox_module("workbook_formulas")
    assert set(embedded(page)["functions"]) == set(formulas.FUNCTIONS)


def test_a_function_the_conversion_learns_reaches_the_page_when_it_is_generated(
        monkeypatch: pytest.MonkeyPatch) -> None:
    formulas = toolbox_module("workbook_formulas")
    monkeypatch.setitem(formulas.FUNCTIONS, "NEWLY_LEARNT", formulas.FUNCTIONS["ABS"])
    assert "NEWLY_LEARNT" in embedded(builder_page().builder_page())["functions"]


def test_the_filter_offers_the_conversions_comparisons(page: str) -> None:
    formulas = toolbox_module("workbook_formulas")
    assert embedded(page)["comparisons"] == list(formulas.COMPARISONS)


def test_group_and_total_offers_the_conversions_aggregates(page: str) -> None:
    power_query = toolbox_module("workbook_power_query")
    assert embedded(page)["aggregates"] == list(power_query.LIST_AGGREGATES)


def test_the_join_offers_the_conversions_join_kinds(page: str) -> None:
    power_query = toolbox_module("workbook_power_query")
    assert embedded(page)["join_kinds"] == list(power_query.JOIN_KINDS)


def test_the_formula_field_takes_the_conversions_date_letters(page: str) -> None:
    formulas = toolbox_module("workbook_formulas")
    assert embedded(page)["date_letters"] == [excel for excel, _ in formulas.DATE_LETTERS]


# --- Files the page offers to open from disk (planning 09 Q4 and 10 Q1) ----------------------


class FileChoices(HTMLParser):
    """The file types a user can choose in the page's file pickers."""

    def __init__(self, page: str) -> None:
        super().__init__()
        self.accepted: set[str] = set()
        self.feed(page)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "input" and attributes.get("type") == "file" and "disabled" not in attributes:
            choices = attributes.get("accept") or ""
            self.accepted.update(choice.strip().lower() for choice in choices.split(",")
                                 if choice.strip())


def test_the_page_offers_to_open_a_formula_workbook(page: str) -> None:
    assert ".xlsx" in FileChoices(page).accepted


def test_a_pick_without_a_rename_uses_the_copilot_examples_step(page: str) -> None:
    workbook = read_workbook(ROOT / "copilot/examples/03_power_query.xlsx")
    queries = {query.name: query.m for query in workbook.queries}
    select_columns = str(embedded(page)["select_columns"])
    assert select_columns in steps_of(page)["pick"]["template"]
    values = {"source": "Ok", "columns": '{"run_id", "job_id", "duration_mins"}'}
    assert filled(select_columns, list(values), values) in queries["ok_runs"]


def test_the_page_includes_a_reader_for_excels_compressed_sheets(page: str) -> None:
    # The page saves uncompressed parts. A workbook from Excel needs raw Deflate too.
    example = saved(workbook_of("new_column", steps_of(page)["new_column"]))
    with ZipFile(BytesIO(example)) as workbook:
        assert workbook.getinfo("xl/worksheets/sheet1.xml").compress_type == ZIP_DEFLATED
    script = page.split("<script>", 1)[1].rsplit("</script>", 1)[0]
    assert "DecompressionStream" in script
    assert "deflate-raw" in script


# --- One page, offline from disk, drawn as the lineage pages are -----------------------------


def test_it_is_one_page_drawn_by_the_lineage_pages_module(page: str) -> None:
    module = toolbox_module("html_page")
    assert page.startswith('<!doctype html>\n<html><head><meta charset="utf-8">')
    for piece in (module.BASE_CSS, module.DRAWING_CSS, module.PANEL_CSS,
                  module.DRAWING_SCRIPT, module.PANEL_SCRIPT, module.COLUMN_NUMBERS_SCRIPT):
        assert piece in page
    assert STYLE_ATTRIBUTE.findall(page) == []


def test_it_loads_nothing_from_outside_itself(page: str) -> None:
    assert external_references(page) == []
    assert "<script src" not in page.lower()
    assert "wasm" not in page.lower() and "WebAssembly" not in page


def test_the_offline_policy_and_the_code_audit_find_nothing_in_it(page: str) -> None:
    assert findings_in(page, PAGE_PATH) == []
    assert code_audit.findings_in_text(ROOT, page.encode("utf-8"), PAGE_PATH, ".html") == []


def test_its_title_names_the_builder(page: str) -> None:
    title = re.search(r"<title>(.*?)</title>", page)
    assert title is not None and "builder" in html.unescape(title.group(1)).lower()


# --- The page's script, run under node (ticket 37) -------------------------------------------

RUNS = "run_id,job_id,mins\n1,10,12\n2,10,3\n3,11,40"
TEAMS = "job_id,team\n10,data\n11,finance"
DAYS = "job_id,status,dt\n10,SUCCESS,2026-09-24\n10,FAILED,2026-09-25\n11,RETRY,2026-09-23"
Shape = tuple[str, dict[str, object]]


def pick(*columns: str, **renames: str) -> Shape:
    return "pick", {"columns": list(columns), "renames": renames}


def new_column(name: str, formula: str) -> Shape:
    return "new_column", {"name": name, "formula": formula}


def keep(column: str, comparison: str, value: str) -> Shape:
    return "filter", {"column": column, "comparison": comparison, "value": value}


def total(name: str, aggregate: str, column: str) -> Shape:
    """A total for each job_id."""
    return "group", {"keys": ["job_id"], "name": name, "aggregate": aggregate,
                     "column": column}


def join(other: str, *columns: str) -> Shape:
    return "join", {"other": other, "keys": ["job_id"], "other_keys": ["job_id"],
                    "kind": "LeftOuter", "columns": list(columns)}


def stack(other: str) -> Shape:
    return "stack", {"other": other}


# What a user pastes and draws, and the Hive the conversion gives for the workbook the page
# saves.
DRAWN: dict[str, tuple[Work, dict[str, str]]] = {
    "pick": (Work({"runs": RUNS}, [pick("run_id", "mins", mins="minutes")]), {
        "result": "SELECT\n  run_id,\n  mins AS minutes\nFROM ops.runs"}),
    "a new column": (Work({"runs": RUNS}, [new_column("hours", "ROUND([@mins]/60, 1)")]), {
        "runs": "SELECT\n  run_id,\n  job_id,\n  mins,\n  ROUND(mins / 60, 1) AS hours\n"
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
    # The page names the Table between the two queries result_1, unless a table has that name.
    "a table named as the page names its own": (
        Work({"runs": RUNS, "Result_1": TEAMS},
             [keep("mins", ">", "10"), new_column("more", "[@mins]+1"),
              join("Result_1", "team")]), {
            "result": "WITH result_1_2 AS (\n  SELECT\n    r.run_id,\n    r.job_id,\n"
                      "    r.mins,\n    r.mins + 1 AS more\n  FROM (\n    SELECT\n"
                      "      run_id,\n      job_id,\n      mins\n    FROM ops.runs\n    WHERE\n"
                      "      mins > 10\n  ) AS r\n)\nSELECT\n  r.run_id,\n  r.job_id,\n"
                      "  r.mins,\n  r.more,\n  j.team\nFROM result_1_2 AS r\n"
                      "LEFT JOIN ops.Result_1 AS j\n  ON r.job_id = j.job_id"}),
    "a column named in other letters": (
        Work({"runs": RUNS}, [new_column("twice", "[@MINS]*2")]), {
            "runs": "SELECT\n  run_id,\n  job_id,\n  mins,\n  mins * 2 AS twice\n"
                    "FROM ops.runs"}),
    "rows pasted from Excel": (
        Work({"people": "id\tname\n1\tSmith, Jo\n2\tLee"}, [keep("id", "=", "1")]), {
            "result": "SELECT\n  id,\n  name\nFROM ops.people\nWHERE\n  id = 1"}),
    "a tab inside a cell": (
        Work({"notes": 'id,note\n1,"a\tb"\n2,c'}, [keep("id", "=", "1")]), {
            "result": "SELECT\n  id,\n  note\nFROM ops.notes\nWHERE\n  id = 1"}),
}
EXAMPLES = ROOT / "copilot" / "examples"


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_the_workbook_the_page_saves_converts_to_the_hive_drawn(page: str, drawn: str) -> None:
    work, expected = DRAWN[drawn]
    assert hive(run_page(page, work).workbook) == expected


@pytest.mark.parametrize("drawn", list(DRAWN))
def test_the_page_opens_the_workbook_it_saved_and_saves_the_same_hive(
        page: str, drawn: str) -> None:
    work, expected = DRAWN[drawn]
    opened = run_page(page, Work(opened=run_page(page, work).workbook))
    assert hive(opened.workbook) == expected


@pytest.mark.parametrize("name", list(EDITS))
def test_a_copilot_example_opened_and_saved_keeps_its_hive(page: str, name: str) -> None:
    example = (EXAMPLES / name).read_bytes()
    assert hive(run_page(page, Work(opened=example)).workbook) == hive(example)


@pytest.mark.parametrize("name", list(EDITS))
def test_a_formula_changed_in_a_copilot_example_changes_its_hive_alone(
        page: str, name: str) -> None:
    column, old, new = EDITS[name]
    example = (EXAMPLES / name).read_bytes()
    edited = run_page(page, Work(opened=example, formulas=[(column, old, new)]))
    assert hive(edited.workbook) == {final: text.replace(old, new)
                                     for final, text in hive(example).items()}


def test_without_node_the_script_s_tests_skip_here_and_fail_in_ci(
        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _: None)
    monkeypatch.delenv("CI", raising=False)
    with pytest.raises(pytest.skip.Exception):
        node_program()
    monkeypatch.setenv("CI", "true")
    with pytest.raises(pytest.fail.Exception):
        node_program()


# --- The preview shows what Excel would, or ? (B21-1, B21-6) ---------------------------------


def last_column(shown: Shown) -> list[str]:
    return [row[-1] for row in shown.rows]


@pytest.mark.parametrize(("formula", "values"), [
    ("2*[@mins]^2", ["288", "18", "3200"]),
    ("[@mins]/2^2", ["3", "0.75", "10"]),
    ("[@mins]*50%^2", ["3", "0.75", "10"]),
    ("2^3^2", ["64", "64", "64"]),  # Excel works from the left
    ("-[@mins]^2", ["144", "9", "1600"]),  # and takes the minus before the power
    ("2^-1", ["0.5", "0.5", "0.5"]),
])
def test_a_power_is_worked_out_as_excel_does(
        page: str, formula: str, values: list[str]) -> None:
    shown = run_page(page, Work({"runs": RUNS}, [new_column("x", formula)]))
    assert last_column(shown) == values


def test_round_takes_a_negative_half_away_from_zero_as_excel_does(page: str) -> None:
    shown = run_page(page, Work({"runs": RUNS}, [new_column("x", "ROUND(-[@mins]/8,0)")]))
    assert last_column(shown) == ["-2", "0", "-5"]  # of -1.5, -0.375 and -5


@pytest.mark.parametrize("formula", [
    "[@dt]+1", "[@dt]-1", "[@status]*2", "-[@status]", "[@status]%", "[@status]^2",
    '([@dt]+1)&"!"', 'IF([@status]*2>1,"high","low")', "1/0", "SQRT(-1)", "MOD(1,0)", "10^999",
])
def test_arithmetic_the_page_cannot_do_shows_as_unknown(page: str, formula: str) -> None:
    shown = run_page(page, Work({"days": DAYS}, [new_column("x", formula)]))
    assert last_column(shown) == ["?", "?", "?"]


@pytest.mark.parametrize("formula", ["[@next]*2", '[@next]&"!"', 'IF([@next]="a",1,2)'])
def test_a_formula_reading_an_unknown_value_is_unknown(page: str, formula: str) -> None:
    shown = run_page(page, Work({"days": DAYS}, [new_column("next", "[@dt]+1"),
                                                 new_column("x", formula)]))
    assert last_column(shown) == ["?", "?", "?"]


@pytest.mark.parametrize("aggregate", ["List.Sum", "List.Max", "List.Min", "List.Average"])
def test_a_total_over_an_unknown_value_is_unknown(page: str, aggregate: str) -> None:
    # Only run 2, of job 10, divides by zero, so job 11's total is known.
    shown = run_page(page, Work({"runs": RUNS}, [new_column("rate", "60/([@mins]-3)"),
                                                 total("x", aggregate, "rate")]))
    assert shown.rows == [["10", "?"], ["11", "1.62162162162"]]


@pytest.mark.parametrize("column", ["dt", "status"])
def test_a_sum_of_dates_or_text_is_unknown(page: str, column: str) -> None:
    shown = run_page(page, Work({"days": DAYS}, [total("x", "List.Sum", column)]))
    assert last_column(shown) == ["?", "?"]


@pytest.mark.parametrize(("aggregate", "column", "values"), [
    ("List.Max", "dt", ["2026-09-25", "2026-09-23"]),
    ("List.Min", "dt", ["2026-09-24", "2026-09-23"]),
    ("List.Max", "status", ["SUCCESS", "RETRY"]),
    ("List.Min", "status", ["FAILED", "RETRY"]),
])
def test_max_and_min_read_dates_and_text(page: str, aggregate: str, column: str,
                                         values: list[str]) -> None:
    assert last_column(run_page(page, Work({"days": DAYS},
                                           [total("x", aggregate, column)]))) == values


def test_a_filter_on_an_unknown_value_does_not_show_that_no_row_is_kept(page: str) -> None:
    shown = run_page(page, Work({"days": DAYS}, [new_column("next", "[@dt]+1"),
                                                 keep("next", ">", "2026-09-01")]))
    assert any("?" in row for row in shown.rows)


@pytest.mark.parametrize("formula", ["60/[@mins]", "0/[@mins]", "MOD(5,[@mins])"])
def test_a_division_by_zero_saves_a_workbook_the_toolbox_reads(page: str, formula: str) -> None:
    shown = run_page(page, Work({"runs": "run_id,mins\n1,0\n2,5"},
                                [new_column("x", formula), keep("run_id", ">", "0")]))
    result = next(table for sheet in read_workbook(shown.workbook).sheets
                  for table in sheet.tables if table.name == "result")
    first_row = {column.header: column.stored[0] for column in result.columns}
    assert first_row["run_id"] == 1
    assert first_row["x"] in (None, "?")


# --- The page's own results are never compared as Excel's (B21-1) ----------------------------


def check_of_result(workbook: bytes) -> tuple[CheckedFinal, str]:
    """What the Workbook check finds of the final `result`, and its report."""
    book = read_workbook(workbook)
    finals = [FinalHive("result", "mart_dev.result",
                        hive_texts(workbook_hive(book, database="ops"))["result"])]
    found = check_workbook(book, "result.xlsx", finals, "ops")
    return found.finals[0], "\n".join(report_lines(found, for_batch=False))


@pytest.mark.parametrize("shapes", [
    [keep("mins", ">", "10")],
    [new_column("x", "IFERROR([@mins]/60,0)"), total("hours", "List.Sum", "x")],
    [keep("mins", ">", "10"), new_column("hours", "[@mins]/60")],
], ids=["a filter", "an unknown value", "a formula on a query's Table"])
def test_the_workbook_check_says_it_did_not_check_the_page_s_own_result(
        page: str, shapes: list[Shape]) -> None:
    final, report = check_of_result(run_page(page, Work({"runs": RUNS}, shapes)).workbook)
    assert "builder" in final.not_checked
    assert (final.compared, final.differences) == (0, [])
    assert "mart_dev.result" in report and "not checked" in report


# --- Names compared without case, and none repeated (B21-3) ----------------------------------


def assert_refused(shown: Shown, *words: str) -> None:
    """The page saved nothing, and a line under a box says what it still needs."""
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
        page: str, shape: Shape, name: str) -> None:
    shown = run_page(page, Work({"runs": RUNS, "jobs": "job_id,MINS\n10,1"}, [shape]))
    assert_refused(shown, name)


def test_a_pick_may_swap_two_columns_names(page: str) -> None:
    shown = run_page(page, Work({"runs": RUNS},
                                [pick("run_id", "job_id", run_id="job_id", job_id="run_id")]))
    assert hive(shown.workbook) == {
        "result": "SELECT\n  run_id AS job_id,\n  job_id AS run_id\nFROM ops.runs"}


@pytest.mark.parametrize("header", ["id,id,v", "id,ID,v"])
def test_a_pasted_header_that_repeats_a_name_is_refused(page: str, header: str) -> None:
    shown = run_page(page, Work({"runs": f"{header}\n1,2,3"}, [keep("v", "=", "3")]))
    assert_refused(shown, header.split(",")[1])


def test_a_table_is_not_renamed_to_another_s_name_in_other_letters(page: str) -> None:
    shown = run_page(page, Work({"runs": RUNS, "teams": TEAMS}, [keep("mins", ">", "10")],
                                renames={"teams": "Runs"}))
    assert shown.tables == ["runs", "teams"]
    assert "not another table's name" in shown.renamed


def test_a_table_may_change_the_case_of_its_own_name(page: str) -> None:
    shown = run_page(page, Work({"runs": RUNS}, [keep("mins", ">", "10")],
                                renames={"runs": "Runs"}))
    assert shown.tables == ["Runs"]


def test_the_table_to_save_is_not_named_as_a_pasted_one_in_other_letters(page: str) -> None:
    shown = run_page(page, Work({"runs": RUNS}, [keep("mins", ">", "10")], final="Runs"))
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
        page: str, pasted: str, codes: list[str]) -> None:
    shown = run_page(page, Work({"codes": f"code\n{pasted}"}, [keep("code", "<>", "x")]))
    assert shown.steps[0] == (["code"], [[code] for code in codes])
    pasted_table = next(table for sheet in read_workbook(shown.workbook).sheets
                        for table in sheet.tables if table.name == "codes")
    assert pasted_table.columns[0].stored == codes


@pytest.mark.parametrize(("pasted", "number"), [
    ("0.3333333333333333", 0.3333333333333333), ("0.0000001", 1e-7), ("-12.50", -12.5),
    ("12345678.123456789", 12345678.123456789),
    ("0.100000000000000000", 0.1), ("-0.0", 0),
])
def test_a_decimal_a_number_holds_is_saved_as_a_number(
        page: str, pasted: str, number: float) -> None:
    shown = run_page(page, Work({"shares": f"share\n{pasted}"}, [keep("share", "<>", "7")]))
    shares = next(table for sheet in read_workbook(shown.workbook).sheets
                  for table in sheet.tables if table.name == "shares")
    assert shares.columns[0].stored == [number]


def test_an_id_stays_text_when_another_cell_of_an_opened_workbook_changes(page: str) -> None:
    saved_before = run_page(page, Work({"codes": 'code,mins\n001,12\n"13",7'},
                                       [keep("mins", ">", "0")])).workbook
    shown = run_page(page, Work(opened=saved_before, cells=[("codes", ",7", ",8")]))
    codes = next(table for sheet in read_workbook(shown.workbook).sheets
                 for table in sheet.tables if table.name == "codes")
    assert [column.stored for column in codes.columns] == [["001", "13"], [12, 8]]


def test_rows_pasted_with_tabs_show_as_columns(page: str) -> None:
    work, _ = DRAWN["rows pasted from Excel"]
    assert run_page(page, work).steps[0] == (["id", "name"], [["1", "Smith, Jo"], ["2", "Lee"]])


@pytest.mark.parametrize("header", ["run-id", "run id", "durée"])
def test_a_header_hive_has_no_plain_name_for_is_named_with_what_to_rename(
        page: str, header: str) -> None:
    shown = run_page(page, Work({"runs": f"{header},mins\n1,12"}, [keep("mins", ">", "10")]))
    assert_refused(shown, header, "rename")


@pytest.mark.parametrize("header", ["run-id", "run id"])
def test_an_opened_workbook_keeps_such_a_header_as_a_name_to_fill_in(
        page: str, header: str) -> None:
    drawn = run_page(page, Work({"runs": RUNS}, [keep("mins", ">", "10")])).workbook
    changed = BytesIO()
    with ZipFile(BytesIO(drawn)) as before, ZipFile(changed, "w") as after:
        for part in before.namelist():
            after.writestr(part, before.read(part).replace(b"run_id", header.encode()))
    shown = run_page(page, Work(opened=changed.getvalue()))
    assert shown.needs == []
    assert hive(shown.workbook) == hive(changed.getvalue())
    assert "<run_id>" in hive(shown.workbook)["result"]
