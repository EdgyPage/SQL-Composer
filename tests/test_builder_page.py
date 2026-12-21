"""The builder page (Toolbox 9, tickets 20 and 21, planning 02, 05, 09 and 10, ADR 0019).

One generated HTML page, opened from disk, where the user pastes rows as CSV and draws their
logic as shapes; it saves a Formula workbook the Toolbox's Excel conversion turns into Hive, so
the Hive is the Toolbox's, never the page's. `sqlglot_composer/builder_page.py`'s
`builder_page()` writes it. Its steps, and the functions its formula field takes, are written
when the page is generated from the conversion's own tables, so the page can't offer what the
conversion can't convert (planning 09 Q1).

The page is read as generated here. tests/builder_browser.py runs the page's script on the
shipped Formula workbooks and checks each final's Hive after an edit. The step list, a JSON
<script id="builder">, gives each step the template the page fills to write it into the
workbook: an M step of a Power Query, or a formula column's formula. Each test fills a step's
template as the page does, saves the workbook and converts it (planning 09 Q2's first test).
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
from conftest import toolbox_module

import code_audit
from excel_eval_tasks import jobs_table, runs_table, table
from formula_workbook import ExcelTable, FormulaWorkbook, saved
from offline_policy import external_references, findings_in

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
