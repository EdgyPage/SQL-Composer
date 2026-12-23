"""How a Pivot filter is read from Hive, and what each answer to it can make (Toolbox 8.9,
ticket 08; CONTEXT.md's Pivot filter).

A condition of a PivotTable's Hive carries `-- Pivot filter: <kind> <field>`, which gives back
the filter, the same from a workbook's Hive as from a Copilot `.hql`. "fold" and "batch" are
refused where the filter sits in a step others read, and "tables" makes a table per value,
counted layer by layer. The user's words: "emphasize how many different tables it would create.
a filter with 100 conditions would make 100 tables, but the higher layer filter may have only
3, which is manageable." tests/test_convert_workbook_9.py holds each answer's rows.
"""

from __future__ import annotations

import dataclasses
import datetime
from pathlib import Path

import pytest

from excel_eval_tasks import runs_table
from formula_workbook import FormulaWorkbook, saved
from pivot_tables import Pivot, Top, Value
from sqlglot_composer.pivot_filters import (
    answer_problem, layer_counts, layers_in_words, pivot_filter_keys, pivot_filters_in,
    table_slices,
)
from sqlglot_composer.workbook_hive import hive_texts, workbook_hive
from sqlglot_composer.workbook_pivot_hive import (
    HIDDEN_ITEMS, REPORT_FILTER, SLICER, TIMELINE, TOP_FILTER, ConvertedPivotFilter,
    pivot_filters,
)
from sqlglot_composer.workbook_reader import read_workbook

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "workbook_text"
STATUSES = ("FAILED", "SUCCESS", "TEST", None)


# --- A filter in a step others read --------------------------------------------------------


def test_a_filter_in_a_step_others_read_refuses_fold_and_batch_saying_what_to_do() -> None:
    slicer = ConvertedPivotFilter("t", SLICER, "status", ("FAILED",), STATUSES)
    hive = ("WITH failed AS (SELECT job_id, status, duration_mins FROM ops.job_runs WHERE "
            "status = 'FAILED' /* Pivot filter: slicer status */) SELECT job_id, "
            "SUM(duration_mins) AS minutes FROM failed GROUP BY job_id")
    for answer in ("fold", "batch"):
        assert answer_problem(hive, slicer, answer) == (
            "this filter sits in a step, a CTE that other parts of the query read too, so "
            "making status part of what one row is there would change their rows as well: "
            'answer "keep" or "tables", or move the filter out of the step in the Hive and '
            "convert it again")
    assert answer_problem(hive, slicer, "tables") is None


# --- Two layers ---------------------------------------------------------------------------

TWO_LAYERS = [
    ConvertedPivotFilter("t", SLICER, "Region", ("East",), ("East", "West", "North")),
    ConvertedPivotFilter("t", HIDDEN_ITEMS, "Site", (),
                         tuple(f"site {number}" for number in range(100))),
]


def test_each_layer_counts_its_tables_and_the_layers_together() -> None:
    keyed = pivot_filter_keys(TWO_LAYERS)
    assert layer_counts(keyed) == [(["Region"], 3), (["Site"], 100), (["Region", "Site"], 300)]
    assert layers_in_words(keyed) == (
        "Region: at least 3 tables (East, West and North); Site: at least 100 tables (site 0, "
        "site 1, site 2, site 3, site 4 and 95 more); Region and Site together: at least 300 "
        "tables")
    slices = table_slices("mart_dev.t", keyed, {"Region": "tables", "Site": "tables"})
    assert len(slices) == 300
    assert slices["mart_dev.t_east_site_0"] == {"Region": "East", "Site": "site 0"}
    assert list(table_slices("mart_dev.t", keyed, {"Region": "tables"})) == [
        "mart_dev.t_east", "mart_dev.t_west", "mart_dev.t_north"]


def test_two_layers_keep_both_slices_when_their_names_coincide() -> None:
    keyed = pivot_filter_keys([
        ConvertedPivotFilter("t", SLICER, "Region", ("North",), ("North", "North East")),
        ConvertedPivotFilter("t", SLICER, "Team", ("Ops",), ("East Ops", "Ops")),
    ])
    slices = table_slices("mart_dev.t", keyed, {"Region": "tables", "Team": "tables"})

    assert slices == {
        "mart_dev.t_north_east_ops": {"Region": "North", "Team": "East Ops"},
        "mart_dev.t_north_ops": {"Region": "North", "Team": "Ops"},
        "mart_dev.t_north_east_east_ops": {"Region": "North East", "Team": "East Ops"},
        "mart_dev.t_north_east_ops_2": {"Region": "North East", "Team": "Ops"},
    }


# --- A Pivot filter read from the mark above its condition ----------------------------------


@pytest.mark.parametrize("fixture", ["05_pivot_slicer_two_pivots", "08_pivot_timeline_filters",
                                     "10_pivot_calculated_item_rank"])
def test_the_code_paths_hive_gives_back_each_pivot_filter_of_its_workbook(fixture: str) -> None:
    book = read_workbook(FIXTURES / f"{fixture}.xlsx")
    texts = hive_texts(workbook_hive(book, database="ops"))
    for pivot_filter in pivot_filters(book):
        read = pivot_filters_in(texts[pivot_filter.final], pivot_filter.final)
        assert dataclasses.replace(pivot_filter, field_values=()) in read


def test_a_value_filters_record_from_the_code_paths_hive() -> None:
    book = read_workbook(saved(FormulaWorkbook((runs_table(),), pivots=(
        Pivot("job_runs", ("job_id",), (Value("duration_mins"),), top=Top("job_id", 2)),))))
    (top,) = pivot_filters(book)
    text = hive_texts(workbook_hive(book, database="ops"))["PivotTable1"]
    assert pivot_filters_in(text, "PivotTable1") == [dataclasses.replace(top, field_values=())]
    assert top.kind == TOP_FILTER and top.ranked_by == "Sum of duration_mins"


@pytest.mark.parametrize(("where", "expected"), [
    ("-- Pivot filter: Report filter status\nstatus = 'SUCCESS'",
     ConvertedPivotFilter("t", REPORT_FILTER, "status", ("SUCCESS",), ())),
    ("-- Pivot filter: hidden items status\n(status IS NULL OR status <> 'TEST')",
     ConvertedPivotFilter("t", HIDDEN_ITEMS, "status", ("TEST",), ())),
    ("-- Pivot filter: hidden items job_id\nNOT job_id IN (3, 4)",
     ConvertedPivotFilter("t", HIDDEN_ITEMS, "job_id", (3, 4), ())),
    ("-- Pivot filter: Timeline dt\ndt BETWEEN '2026-09-23' AND '2026-09-24'",
     ConvertedPivotFilter("t", TIMELINE, "dt", (datetime.datetime(2026, 9, 23),
                                               datetime.datetime(2026, 9, 24)), ())),
    ("-- Pivot filter: value filter job_id\njob_id IN (SELECT job_id FROM (SELECT job_id, "
     "RANK() OVER (ORDER BY SUM(duration_mins) ASC) AS item_rank FROM ops.job_runs GROUP BY "
     "job_id) AS ranked WHERE item_rank <= 1)",
     ConvertedPivotFilter("t", TOP_FILTER, "job_id", (1,), (), "Sum of duration_mins", True)),
])
def test_a_mark_above_a_condition_is_read_as_its_kind_of_pivot_filter(
        where: str, expected: ConvertedPivotFilter) -> None:
    text = f"SELECT job_id, COUNT(*) AS runs FROM ops.job_runs\nWHERE\n{where}\nGROUP BY job_id"
    assert pivot_filters_in(text, "t") == [expected]


def test_each_mark_above_a_condition_joined_by_and_is_read_for_its_own() -> None:
    text = ("SELECT job_id FROM ops.job_runs\nWHERE\n"
            "  -- Pivot filter: slicer status\n  status IN ('FAILED', 'SUCCESS')\n"
            "  -- Pivot filter: Report filter dt\n  AND dt = '2026-09-24'\n"
            "  AND\n  -- Pivot filter: hidden items job_id\n  job_id <> 3")
    assert pivot_filters_in(text, "t") == [
        ConvertedPivotFilter("t", SLICER, "status", ("FAILED", "SUCCESS"), ()),
        ConvertedPivotFilter("t", REPORT_FILTER, "dt", ("2026-09-24",), ()),
        ConvertedPivotFilter("t", HIDDEN_ITEMS, "job_id", (3,), ())]


def test_hive_with_no_mark_has_no_pivot_filter() -> None:
    assert pivot_filters_in("SELECT 1 AS x FROM ops.jobs WHERE job_id = 1", "t") == []
