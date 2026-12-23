"""The Workbook check at the end of 8.x's convert: ticket 28 of toolbox-9-build deletes this
file with the shell. tests/test_workbook_check.py holds the check itself.
"""

from __future__ import annotations

import datetime
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module

import example_database
from sqlglot_composer import project, set_admin_log

ROOT = Path(__file__).resolve().parent.parent

FIXTURES = ROOT / "tests" / "fixtures" / "workbook_text"
NOW = datetime.datetime(2026, 11, 19, 9, 30, 0)
DEV = "mart_dev"
# A Copilot reply's Hive for fixture 05's PivotTable1, as Copilot file 20 has Copilot write it.
COPILOT_PIVOT = """\
SELECT
  job_id,
  SUM(duration_mins) AS sum_of_duration_mins
FROM ops.job_runs
WHERE
  -- Pivot filter: slicer status
  status IN ('FAILED', 'SUCCESS')
GROUP BY
  job_id;
"""


# --- At the end of a convert ---------------------------------------------------------------


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its DEV filled in, left off Python's path afterwards with its
    modules, which a convert puts there, so another test reads its own."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    monkeypatch.setattr(sys, "path", list(sys.path))
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', f'"{DEV}"'), encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


def batch_md(root: Path) -> str:
    return (root / "admin" / "workflows" / "convert" / "book" / "batch.md").read_text(
        encoding="utf-8")


def test_a_convert_of_a_workbook_ends_with_its_check_in_the_report_and_batch_md(
        started: Path) -> None:
    (started / "runs.xlsx").write_bytes((FIXTURES / "04_pivot_rows_columns.xlsx").read_bytes())
    report = repr(project.convert("book", files=["runs.xlsx"], query=example_database.query,
                                  database="ops"))
    lines = report.splitlines()
    first = lines.index(next(line for line in lines
                             if line.startswith("The Workbook check of runs.xlsx ran ")))
    assert "The workbook's rows are an old sample" in lines[first]
    assert "compares the Hive with the workbook alone, never with the warehouse" in lines[first]
    assert lines[first + 1] == ('mart_dev.pivot, from PivotTable "PivotTable1": every cell '
                                "matches the workbook, 6 cells compared.")
    # Its totals, left out of its table, are said not compared, in one line.
    assert lines[first + 2] == ('mart_dev.pivot, from PivotTable "PivotTable1": its totals, 6 '
                                "cells, not compared: its table holds the PivotTable's rows "
                                "alone, each total left out, as its checklist says.")
    assert lines[first + 3].startswith("Next: ")
    written = batch_md(started)
    assert "## The Workbook check of runs.xlsx" in written
    assert ('- mart_dev.pivot, from PivotTable "PivotTable1": every cell matches the '
            "workbook, 6 cells compared.") in written


def test_a_copilot_hql_beside_its_workbook_is_checked_the_same_way(started: Path) -> None:
    (started / "runs.xlsx").write_bytes(
        (FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())
    (started / "pivot.hql").write_text(COPILOT_PIVOT, encoding="utf-8")
    report = repr(project.convert("book", files=["pivot.hql", "runs.xlsx"],
                                  query=example_database.query, database="ops"))
    assert ("pivot.hql, Copilot's Hive of PivotTable \"PivotTable1\": every cell matches the "
            "workbook, 3 cells compared.") in report
    assert 'mart_dev.runs_by_day, from PivotTable "runs_by_day": every cell matches' in report


def test_a_copilot_hql_that_differs_lists_each_cell_and_blocks_nothing(started: Path) -> None:
    (started / "runs.xlsx").write_bytes(
        (FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())
    (started / "pivot.hql").write_text(COPILOT_PIVOT.replace("'FAILED', ", ""),
                                       encoding="utf-8")
    report = repr(project.convert("book", files=["pivot.hql", "runs.xlsx"],
                                  query=example_database.query, database="ops"))
    assert "pivot.hql, Copilot's Hive of PivotTable \"PivotTable1\": 1 of 3 cells" in report
    assert re.search(r"\n  job_id \d+: Excel [\d,]+, Hive [\d,]+\n", report)
    # It blocks nothing: the batch's tables are made, and the report says what is next.
    assert project.batch_tables("book") == [f"{DEV}.pivot", f"{DEV}.runs_by_day"]
    assert "- pivot.hql, Copilot's Hive of PivotTable \"PivotTable1\": " in batch_md(started)


def converted_again_after(root: Path, answer: str) -> str:
    """convert's report of fixture 05, converted, its PivotTable1's slicer on status answered
    `answer` in the decisions cell, then converted again."""
    (root / "runs.xlsx").write_bytes(
        (FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())

    def convert(**answers: object) -> str:
        return repr(project.convert("book", files=["runs.xlsx"], query=example_database.query,
                                    database="ops", **answers))

    convert()
    project.write_decisions({f"{DEV}.pivot": {"pivot_filters": {"status": answer}}},
                            tables=project.batch_tables("book"))
    # Since 8.12 convert asks before writing over a file the answers changed: each kept but
    # batch.md, which says what the Workbook check found this time.
    return convert(overwrite={"all_files": "keep",
                              "admin/workflows/convert/book/batch.md": "overwrite"})


def batch_md_written(root: Path) -> str:
    """The batch.md the last convert wrote, answered "overwrite"."""
    return batch_md(root)


@pytest.mark.parametrize(("answer", "table", "holds"), [
    ("fold", "pivot", "every status"),
    ("batch", "pivot", "every status, a Partition per status, each run writing one"),
    ("tables", "pivot_failed", "status FAILED alone"),
])
def test_a_pivot_filter_answered_otherwise_than_keep_is_checked_as_converted(
        started: Path, answer: str, table: str, holds: str) -> None:
    """The table's rows are no longer the PivotTable's selection, so the Hive checked is the
    one it was converted from, and the report says so."""
    report = converted_again_after(started, answer)
    in_dev = (started / "tables" / f"{DEV}__{table}" / "conversion" / "in_dev.hql").read_text(
        encoding="utf-8")
    assert "status IN ('FAILED', 'SUCCESS')" not in in_dev
    lines = report.splitlines()
    first = lines.index(f'{DEV}.{table}, from PivotTable "PivotTable1": every cell matches the '
                        "workbook, 3 cells compared.")
    said = (f"{DEV}.{table}: checked as converted, before its Pivot filter's answer "
            f'"{answer}"; the table now holds {holds}.')
    assert lines[first + 1].startswith(f'{DEV}.{table}, from PivotTable "PivotTable1": its '
                                       "totals, 1 cell, not compared")
    assert lines[first + 2] == said
    assert f"- {said}" in batch_md_written(started)


def test_each_table_per_value_beside_the_first_is_not_checked_and_the_report_says_why(
        started: Path) -> None:
    report = converted_again_after(started, "tables")
    said = (f"{DEV}.pivot_success, {DEV}.pivot_test and {DEV}.pivot_blank: not checked: each "
            f"is a table per value, made beside {DEV}.pivot_failed by its Pivot filter's "
            'answer "tables", and the workbook holds no PivotTable of one value\'s rows alone '
            "to compare it with.")
    lines = report.splitlines()
    assert lines[lines.index(said) - 1].startswith(f"{DEV}.pivot_failed: checked as converted")
    assert f"- {said}" in batch_md_written(started)


def test_a_pivot_filter_kept_is_checked_as_today(started: Path) -> None:
    report = converted_again_after(started, "keep")
    assert (f'{DEV}.pivot, from PivotTable "PivotTable1": every cell matches the workbook, 3 '
            "cells compared.") in report
    assert "checked as converted" not in report


def test_the_check_never_calls_query(started: Path) -> None:
    """Every Hive convert sends to query is a DESCRIBE, or, since 8.10, a read of a table whose
    Table reference it added, proposing its Key; the check reads no warehouse, and the offline
    trap every test runs under refuses any lookup off this computer."""
    sent = []

    def query(hive: str) -> object:
        sent.append(hive)
        return example_database.query(hive)

    (started / "runs.xlsx").write_bytes((FIXTURES / "04_pivot_rows_columns.xlsx").read_bytes())
    report = repr(project.convert("book", files=["runs.xlsx"], query=query, database="ops"))
    assert "The Workbook check of runs.xlsx ran " in report
    assert sent
    described = [hive.split()[-1] for hive in sent
                 if hive.lstrip().upper().startswith("DESCRIBE")]
    assert described
    assert all(any(table in hive for table in described) for hive in sent), sent
