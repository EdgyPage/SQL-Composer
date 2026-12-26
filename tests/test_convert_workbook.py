"""A Formula workbook becomes importable tables beside their Hive (Toolbox 9, ticket 15)."""

from __future__ import annotations

import ast
import csv
import re
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest
import test_sql_builder as builder
import test_convert as hive_conversion
import test_workbook_check as workbook_check
from builder_notebook import run_work
from conftest import add_byte_order_mark, project_on_the_path, tree_state

import example_database
from excel_eval_tasks import JOBS, RUNS, rows, runs_table
from formula_workbook import ExcelTable, FormulaWorkbook, saved
from formula_workbook_examples import EXAMPLES, EXAMPLES_FOLDER
from pivot_tables import Pivot, Slicer, Top, Value
from sqlglot_composer import (
    Project, UncheckedStatement, check_table_reference, onboarding, run_query, to_hive,
)
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.onboarding import converting
from sqlglot_composer.onboarding.conversion import save_conversion
from sqlglot_composer.saved_tables import SavedTable, Table
from workflow_warehouse import Warehouse

# Start the same Project as for Hive, in its onboarding notebook's folder.
project = hive_conversion.project
ROOT = Path(__file__).resolve().parent.parent
DEV = "tables/mart_dev"
FIXTURES = ROOT / "tests/fixtures/workbook_text"
# Finals whose proposed name differs from the one on the example's Hive sheet.
PROPOSALS = {"job_runs": "job_runs_report", "by_job (Total Row)": "by_job_total_row"}


def load_and_check_export(root: Path, name: str) -> SavedTable:
    """Import the file in a fresh session and check its export against the one written."""
    with project_on_the_path(root, ("tables",)):
        table = Project(root).table(f"mart_dev.{name}")
        assert isinstance(table, SavedTable)
        code = (root / DEV / f"{name}.py").read_text(encoding="utf-8")
        assert "onboarding" not in code
        path = root / DEV / f"{name}.hql"
        hive = path.read_bytes()
        assert f"INSERT OVERWRITE TABLE mart_dev.{name}" in hive.decode("utf-8")
        table.export()
        assert path.read_bytes() == hive
        return table


def rows_sorted_by_all_columns(rows: pd.DataFrame) -> pd.DataFrame:
    return rows.sort_values(list(rows.columns)).reset_index(drop=True)


def check_preview(table: SavedTable, hive: str) -> None:
    preview = run_query(table.logic.preview(), example_database.query)
    expected = example_database.query(hive)
    pd.testing.assert_frame_equal(rows_sorted_by_all_columns(preview),
                                  rows_sorted_by_all_columns(expected), check_dtype=False)


@pytest.mark.parametrize("file", list(EXAMPLES))
def test_each_copilot_final_gives_the_rows_on_its_hive_sheet_without_a_connection(
        project: Path, file: str) -> None:
    original = (EXAMPLES_FOLDER / file).read_bytes()
    Path(file).write_bytes(original)

    onboarding.convert_workbook(file, database="ops")

    assert Path(file).read_bytes() == original
    task, _ = EXAMPLES[file]
    names = {PROPOSALS.get(final, final) for final in task.finals}
    assert {path.stem for path in (project / DEV).glob("*.py")} == names
    for final, hive in task.finals.items():
        table = load_and_check_export(project, PROPOSALS.get(final, final))
        check_preview(table, hive)


@pytest.mark.parametrize("kind", list(builder.STEPS))
def test_each_shape_drawn_in_sql_builder_becomes_a_saved_table(
        project: Path, kind: str) -> None:
    Path("drawing.xlsx").write_bytes(run_work(builder.step_drawn(kind)).workbook)

    onboarding.convert_workbook("drawing.xlsx", database="ops")

    table = load_and_check_export(project, "result")
    check_preview(table, builder.STEPS[kind][1])


def test_a_final_with_no_decision_lines_still_names_its_workbook(project: Path) -> None:
    name = "mart_dev.groups"
    script = "groups of jobs.xlsx"
    statements = converting.batch_statements([(script, "SELECT 1 AS job_id")], "ops", name)
    save_conversion(project, statements, {name: name}, "ops", None, None,
                    'convert_workbook("jobs.xlsx")', workbook_decisions={name: ""})

    code = (project / DEV / "groups.py").read_text(encoding="utf-8")
    assert "converted from groups of jobs.xlsx" in code


def test_two_finals_share_a_source_and_are_logged_with_their_lineage(project: Path) -> None:
    file = "03_power_query.xlsx"
    Path(file).write_bytes((EXAMPLES_FOLDER / file).read_bytes())

    onboarding.convert_workbook(file, database="ops")

    opened = Project(project)
    source = opened.table("ops.job_runs")
    assert isinstance(source, Table) and not isinstance(source, SavedTable)
    with (project / "admin/log.csv").open(encoding="utf-8", newline="") as log:
        actions = [row for row in csv.DictReader(log) if row["kind"] == "action"]
    converted = [row["table"] for row in actions if "convert" in row["what"]]
    assert converted.count("ops.job_runs") == 1
    assert {"mart_dev.ok_runs", "mart_dev.ok_by_job"} <= set(converted)
    with (project / hive_conversion.STATE).open(encoding="utf-8", newline="") as state:
        columns = {(row["table"], row["column"]) for row in csv.DictReader(state)}
    assert columns >= {("ops.job_runs", "status"), ("mart_dev.ok_runs", "hours"),
                       ("mart_dev.ok_by_job", "total_mins")}
    for name in ("ok_runs", "ok_by_job"):
        original = (project / DEV / f"{name}.original.hql").read_text(encoding="utf-8")
        assert "FROM ops.job_runs" in original and "'SUCCESS'" in original
        assert not (project / DEV / f"{name}.drawing.json").exists()
    obsolete = {"workflows", "batches", "finished", "batch.md", "written.json",
                "run_values.json", "references", "conversion", "checklist.md"}
    assert obsolete.isdisjoint(path.name for path in project.rglob("*"))
    assert not list((project / "tables").rglob("*.ipynb"))


def test_existing_source_is_kept_and_the_other_comes_from_the_warehouse(project: Path) -> None:
    file = "01_formulas.xlsx"
    Path(file).write_bytes((EXAMPLES_FOLDER / file).read_bytes())
    runs = Table("ops.job_runs", columns={"run_id": "bigint", "job_id": "int",
                                         "status": "string", "duration_mins": "int"})
    onboarding.add_table("ops.job_runs", StandIn(runs))
    source = project / "tables/ops/job_runs.py"
    before = source.read_bytes()
    jobs = Table("ops.jobs", columns={"job_id": "int", "job_name": "string",
                                     "team": "string", "active": "boolean"})
    warehouse = StandIn(jobs)

    onboarding.convert_workbook(file, database="ops", query=warehouse)

    assert source.read_bytes() == before
    assert "DESCRIBE ops.job_runs" not in warehouse.sent
    assert "DESCRIBE ops.jobs" in warehouse.sent
    added = Project(project).table("ops.jobs")
    assert check_table_reference(added, query=warehouse).ok
    table = load_and_check_export(project, "job_runs_report")
    check_preview(table, EXAMPLES[file][0].finals["job_runs"])


def test_a_conflict_on_the_second_final_stops_both_before_any_write(project: Path) -> None:
    file = "03_power_query.xlsx"
    Path(file).write_bytes((EXAMPLES_FOLDER / file).read_bytes())
    (project / DEV).mkdir()
    kept = f"{DEV}/ok_by_job.hql"
    replaced = f"{DEV}/ok_by_job.py"
    (project / kept).write_bytes(b"-- I want to keep this\r\n")
    (project / replaced).write_bytes(b"# My notes\r\n")
    before = tree_state(project)

    with pytest.raises(FileExistsError) as stopped:
        onboarding.convert_workbook(file, database="ops")

    assert tree_state(project) == before
    message = str(stopped.value)
    block = message[message.rindex("OVERWRITE = {"):]
    choices = ast.literal_eval(block.split("=", 1)[1].strip())
    assert choices == {kept: "overwrite", replaced: "overwrite"}
    choices[kept] = "keep"

    onboarding.convert_workbook(file, database="ops", overwrite=choices)

    assert (project / kept).read_bytes() == b"-- I want to keep this\r\n"
    removed = project / "admin/removed"
    assert not list(removed.rglob(kept))
    [archived] = removed.rglob(replaced)
    assert archived.read_bytes() == b"# My notes\r\n"
    assert isinstance(Project(project).table("mart_dev.ok_by_job"), SavedTable)
    check_preview(load_and_check_export(project, "ok_runs"),
                  EXAMPLES[file][0].finals["ok_runs"])


@pytest.mark.parametrize("workbook, reason", [
    (FIXTURES / "03_loop.xlsx", "loop"),
    (ROOT / "copilot/formula_workbook.xlsx", "nothing to convert"),
])
def test_an_unconvertible_workbook_leaves_the_project_untouched(
        project: Path, workbook: Path, reason: str) -> None:
    Path("input.xlsx").write_bytes(workbook.read_bytes())
    before = tree_state(project)

    with pytest.raises(ValueError, match=reason) as stopped:
        onboarding.convert_workbook("input.xlsx", database="ops")

    assert "input.xlsx" in str(stopped.value)
    assert tree_state(project) == before


def test_excel_formula_then_power_query_join_then_filtered_pivot(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    example = ROOT / "example_projects/intermediate/admin/job_hours.xlsx"
    Path("job_hours.xlsx").write_bytes(example.read_bytes())

    onboarding.convert_workbook("job_hours.xlsx", database="ops")

    output = capsys.readouterr().out
    opened = Project(project)
    pending = [line for line in opened.check().lines
               if "teams_pivot.py" in line and "Decision line" in line]
    assert all(line in output for line in pending)
    assert any("NAME" in line for line in pending)
    for source in ("ops.job_events", "ops.job_owners"):
        assert any(source in line for line in pending)
    [slicer] = [line for line in pending if "filter" in line.lower()]
    assert "team" in slicer.lower() and "data" in slicer
    assert {path.stem for path in (project / DEV).glob("*.py")} == {"teams_pivot"}
    table = load_and_check_export(project, "teams_pivot")
    expected = ("SELECT e.job_id, SUM(e.minutes / 60) AS sum_of_hours "
                "FROM ops.job_events e LEFT JOIN ops.job_owners o "
                "ON e.job_id = o.job_id AND e.dt = o.dt "
                "WHERE e.event_type = 'finish' AND o.team = 'data' GROUP BY e.job_id")
    check_preview(table, expected)

    decision = slicer.split("Decision line ")[1].split()[0]
    opened.write_decision("mart_dev.teams_pivot", decision, "keep")
    assert not any(f"Decision line {decision} " in line for line in opened.check().lines)
    check_preview(load_and_check_export(project, "teams_pivot"), expected)


def test_one_slicer_filters_both_pivots_and_leaves_their_grand_totals_out(
        project: Path) -> None:
    workbook = FIXTURES / "05_pivot_slicer_two_pivots.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops")

    assert {path.stem for path in (project / DEV).glob("*.py")} == {"pivot", "runs_by_day"}
    kept = "FROM ops.job_runs WHERE status IN ('FAILED', 'SUCCESS')"
    check_preview(load_and_check_export(project, "pivot"),
                  f"SELECT job_id, SUM(duration_mins) AS sum_of_duration_mins {kept} "
                  "GROUP BY job_id")
    check_preview(load_and_check_export(project, "runs_by_day"),
                  f"SELECT dt, COUNT(run_id) AS count_of_run_id {kept} GROUP BY dt")
    pending = Project(project).check().lines
    for name in ("pivot", "runs_by_day"):
        assert any(f"{name}.py" in line and "Decision line" in line
                   and "status" in line.lower() for line in pending)


def test_the_cells_of_a_plain_range_give_the_sources_columns_offline(project: Path) -> None:
    workbook = FIXTURES / "09_pivot_plain_range.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="sales")

    source = Project(project).table("sales.runs")
    expected = Table("sales.runs", columns={"run_id": "bigint", "job_id": "bigint",
                                           "status": "string", "duration_mins": "bigint",
                                           "avg_retry_secs": "bigint", "dt": "string"})
    assert check_table_reference(source, query=StandIn(expected)).ok
    table = load_and_check_export(project, "pivot")
    assert "FROM sales.runs" in table.hive()


def test_rename_gives_a_final_its_own_name_without_renaming_its_source(project: Path) -> None:
    file = "01_formulas.xlsx"
    Path(file).write_bytes((EXAMPLES_FOLDER / file).read_bytes())

    # The name alone, or with the Dev Database it is written to.
    onboarding.convert_workbook(file, database="ops", rename={"job_runs": "mart_dev.run_costs"})

    assert {path.stem for path in (project / DEV).glob("*.py")} == {"run_costs"}
    table = load_and_check_export(project, "run_costs")
    assert "FROM ops.job_runs" in table.hive()
    check_preview(table, EXAMPLES[file][0].finals["job_runs"])


def test_fold_adds_each_team_to_the_grouping(project: Path) -> None:
    workbook = ROOT / "example_projects/intermediate/admin/job_hours.xlsx"
    onboarding.convert_workbook(workbook, database="ops",
                                filters={"PivotTable1": {"team": "fold"}})

    table = load_and_check_export(project, "teams_pivot")
    expected = ("SELECT e.job_id, o.team, SUM(e.minutes / 60) AS sum_of_hours "
                "FROM ops.job_events e LEFT JOIN ops.job_owners o "
                "ON e.job_id = o.job_id AND e.dt = o.dt "
                "WHERE e.event_type = 'finish' GROUP BY e.job_id, o.team")
    check_preview(table, expected)
    assert not any("PIVOT_FILTER" in line for line in Project(project).check().lines)


def test_a_batch_writes_only_the_team_selected_by_its_script_tag(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workbook = ROOT / "example_projects/intermediate/admin/job_hours.xlsx"
    onboarding.convert_workbook(workbook, database="ops",
                                filters={"PivotTable1": {"team": "batch"}})
    opened = Project(project)
    name = "mart_dev.teams_pivot"
    assert "Decision line TEAM " in capsys.readouterr().out
    assert any("Decision line TEAM " in line for line in opened.check().lines)

    for team in ("data", "finance"):
        opened.write_decision(name, "TEAM", team)
        with project_on_the_path(project, ("tables",)):
            pivot = opened.table(name)
            sent: list[str] = []
            pivot.write(sent.append)
            pivot.export()
        [write] = sent
        exported = (project / DEV / "teams_pivot.hql").read_text(encoding="utf-8")
        assert write in exported
        assert f"INSERT OVERWRITE TABLE {name} PARTITION(team = '{team}')" in write
        assert f"team = '{team}'" in write.rsplit("WHERE", 1)[1]
        assert "<PARM=" not in write


def test_batch_uses_the_same_team_for_the_partition_and_the_filter(project: Path) -> None:
    workbook = ROOT / "example_projects/intermediate/admin/job_hours.xlsx"
    onboarding.convert_workbook(workbook, database="ops")
    # Keep the existing logic and inspect the new original before answering its Script tag.
    name = f"{DEV}/teams_pivot"
    choices = {f"{name}.py": "keep", f"{name}.hql": "keep",
               f"{name}.original.hql": "overwrite"}
    onboarding.convert_workbook(workbook, database="ops", overwrite=choices,
                                filters={"PivotTable1": {"team": "batch"}})

    original = (project / f"{name}.original.hql").read_text(encoding="utf-8")
    write = " ".join(original.split())
    tag = '<PARM="TEAM"/>'
    assert f"INSERT OVERWRITE TABLE mart_dev.teams_pivot PARTITION(team = '{tag}')" in write
    assert f"WHERE team = '{tag}'" in write


def test_tables_makes_a_table_per_team_using_the_values_in_the_workbook(project: Path) -> None:
    workbook = ROOT / "example_projects/intermediate/admin/job_hours.xlsx"
    onboarding.convert_workbook(workbook, database="ops",
                                filters={"PivotTable1": {"team": "tables"}})

    assert {p.stem for p in (project / DEV).glob("*.py")} == {
        "teams_pivot_data", "teams_pivot_finance"}
    for team in ("data", "finance"):
        table = load_and_check_export(project, f"teams_pivot_{team}")
        expected = ("SELECT e.job_id, SUM(e.minutes / 60) AS sum_of_hours "
                    "FROM ops.job_events e LEFT JOIN ops.job_owners o "
                    "ON e.job_id = o.job_id AND e.dt = o.dt "
                    f"WHERE e.event_type = 'finish' AND o.team = '{team}' GROUP BY e.job_id")
        check_preview(table, expected)


def test_a_table_left_from_an_earlier_answer_is_named_whatever_its_files_encoding(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workbook = ROOT / "example_projects/intermediate/admin/job_hours.xlsx"
    onboarding.convert_workbook(workbook, database="ops",
                                filters={"PivotTable1": {"team": "tables"}})
    left = project / DEV / "teams_pivot_data.py"
    left.write_bytes(b"\xef\xbb\xbf" + left.read_bytes())
    capsys.readouterr()

    onboarding.convert_workbook(workbook, database="ops",
                                filters={"PivotTable1": {"team": "fold"}})

    assert "teams_pivot_data holds one value of" in capsys.readouterr().out


@pytest.mark.parametrize("bottom, answer, table, expected", [
    # The saved TEST selection would rank job 1 first either way.
    (False, "tables", "pivot_failed", "SELECT 3 AS job_id, 30 AS sum_of_duration_mins"),
    (True, "fold", "pivot", "SELECT job_id, status, SUM(duration_mins) AS sum_of_duration_mins "
                             "FROM ops.job_runs WHERE job_id = 2 GROUP BY job_id, status"),
])
def test_changing_a_slicer_changes_which_jobs_the_pivot_ranks(
        project: Path, bottom: bool, answer: str, table: str, expected: str) -> None:
    pivot = Pivot("job_runs", ("job_id",), (Value("duration_mins"),),
                  top=Top("job_id", 1, bottom=bottom))
    slicer = Slicer("status", ("PivotTable1",), ("TEST",))
    workbook = FormulaWorkbook((runs_table(),), pivots=(pivot,), slicers=(slicer,))
    Path("ranked.xlsx").write_bytes(saved(workbook))

    onboarding.convert_workbook("ranked.xlsx", database="ops",
                                filters={"PivotTable1": {"status": answer}})

    check_preview(load_and_check_export(project, table), expected)


def test_a_pivot_read_by_a_formula_offers_only_choices_each_filter_can_take(
        project: Path) -> None:
    formula = '=GETPIVOTDATA("Sum of duration_mins",Pivot!$A$3,"job_id",[@job_id])'
    jobs = ExcelTable("job_mins", ("job_id", "mins"),
                      "SELECT job_id FROM ops.jobs ORDER BY job_id", {"mins": formula})
    pivot = Pivot("job_runs", ("job_id",), (Value("duration_mins"),), top=Top("job_id", 2))
    slicer = Slicer("status", ("PivotTable1",), ("SUCCESS",))
    workbook = FormulaWorkbook((runs_table(), jobs), pivots=(pivot,), slicers=(slicer,))
    Path("shared.xlsx").write_bytes(saved(workbook))

    onboarding.convert_workbook("shared.xlsx", database="ops")

    decisions = Project(project).check().lines
    [status] = [line for line in decisions if "slicer on status" in line]
    assert '"tables"' in status and '"fold"' not in status and '"batch"' not in status
    [top] = [line for line in decisions if "value filter on job_id" in line]
    assert '"fold"' in top and '"tables"' not in top and '"batch"' not in top
    with pytest.raises(ValueError) as stopped:
        onboarding.convert_workbook("shared.xlsx", database="ops",
                                    filters={"job_mins": {"job_id": "all"}})
    assert '"keep" or "fold"' in str(stopped.value)
    assert '"batch"' not in str(stopped.value) and '"tables"' not in str(stopped.value)


def test_changing_a_source_keeps_the_local_query_of_the_same_name(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workbook = ROOT / "example_projects/intermediate/admin/job_hours.xlsx"
    onboarding.convert_workbook(workbook, database="ops",
                                sources={"ops.job_events": "raw.runs"})

    output = capsys.readouterr().out
    assert "Workbook check of job_hours.xlsx" in output
    assert "not checked:" not in output
    assert not (project / "tables/ops/job_events.py").exists()
    assert (project / "tables/raw/runs.py").is_file()
    original = (project / DEV / "teams_pivot.original.hql").read_text("utf-8")
    assert "FROM raw.runs" in original
    assert "FROM job_events AS e" in original
    assert "FROM raw.runs" in load_and_check_export(project, "teams_pivot").hive()


def test_an_unknown_filter_on_the_second_pivot_stops_both(project: Path) -> None:
    workbook = FIXTURES / "05_pivot_slicer_two_pivots.xlsx"
    before = tree_state(project)
    with pytest.raises(ValueError, match="region"):
        onboarding.convert_workbook(workbook, database="ops",
                                    filters={"runs_by_day": {"region": "tables"}})
    assert tree_state(project) == before


def test_renaming_a_table_also_names_its_total_row(project: Path) -> None:
    file = "02_summary_and_total_row.xlsx"
    onboarding.convert_workbook(EXAMPLES_FOLDER / file, database="ops",
                                rename={"by_job": "summary"})

    table = load_and_check_export(project, "summary_total_row")
    check_preview(table, EXAMPLES[file][0].finals["by_job (Total Row)"])
    assert {p.stem for p in (project / DEV).glob("*.py")} == {"summary", "summary_total_row"}


def test_a_refused_workbook_takes_out_only_the_source_it_wrote(project: Path) -> None:
    Path("runs.xlsx").write_bytes((EXAMPLES_FOLDER / "01_formulas.xlsx").read_bytes())
    busy = hive_conversion.BusyProject(project)
    busy.warehouse = example_database.query
    # The Lineage state can no longer be read as UTF-8, so its recording fails at the end.
    (project / hive_conversion.STATE).write_bytes(b"\xff")

    with pytest.raises(UnicodeDecodeError):
        onboarding.convert_workbook("runs.xlsx", database="ops", query=busy)

    busy.check_nothing_was_lost("convert_workbook")
    assert hive_conversion.table_files(project) == {"tables/ops/mine.py"}


def test_a_source_the_warehouse_lacks_takes_its_columns_from_the_workbook(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workbook = FIXTURES / "09_pivot_plain_range.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops", query=example_database.query)

    source = Project(project).table("ops.runs")
    expected = Table("ops.runs", columns={"run_id": "bigint", "job_id": "bigint",
                                          "status": "string", "duration_mins": "bigint",
                                          "avg_retry_secs": "bigint", "dt": "string"})
    assert check_table_reference(source, query=StandIn(expected)).ok
    assert "FROM ops.runs" in load_and_check_export(project, "pivot").hive()
    source_lines = [line for line in capsys.readouterr().out.splitlines()
            if "ops.runs" in line and "warehouse" in line]
    assert any("sources=" in line for line in source_lines)


# Headers Hive takes as they are: _c0 is what it calls a column with no name, as a result
# pasted into Excel has.
ODD_HEADERS = ExcelTable(
    "runs", ("_c0", "mins", "run__id", "twice"),
    "SELECT run_id AS `_c0`, duration_mins AS mins, job_id AS run__id FROM ops.job_runs",
    {"twice": "=[@mins]*2+[@[_c0]]"})


@pytest.mark.parametrize("query", [None, example_database.query],
                         ids=["no query", "a DESCRIBE that fails"])
def test_a_source_has_the_very_columns_the_workbooks_hive_reads(
        project: Path, query: Callable[[str], pd.DataFrame] | None) -> None:
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook((ODD_HEADERS,))))

    onboarding.convert_workbook("runs.xlsx", database="ops", query=query)

    source = Project(project).table("ops.runs")
    expected = Table("ops.runs", columns={"_c0": "bigint", "mins": "bigint",
                                          "run__id": "bigint"})
    assert check_table_reference(source, query=StandIn(expected)).ok
    hive = load_and_check_export(project, "runs_report").hive()
    assert "SELECT runs.`_c0`, runs.mins, runs.run__id, " in " ".join(hive.split())


@pytest.mark.parametrize("answer, name, held", [
    ("keep", "pivot", "WHERE _state__now IN ('FAILED', 'SUCCESS') GROUP BY run__id"),
    ("fold", "pivot", "GROUP BY run__id, _state__now"),
    ("batch", "pivot", "WHERE _state__now = '<PARM=\"_STATE__NOW\"/>' GROUP BY run__id"),
    ("tables", "pivot_failed", "WHERE _state__now = 'FAILED' GROUP BY run__id")])
def test_a_pivot_filter_on_such_a_header_is_answered_on_its_own_column(
        project: Path, capsys: pytest.CaptureFixture[str], answer: str, name: str, held: str
) -> None:
    runs = ExcelTable("runs", ("run__id", "mins", "_state__now"),
                      "SELECT job_id AS run__id, duration_mins AS mins, status AS "
                      "`_state__now` FROM ops.job_runs")
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook(
        (runs,), pivots=(Pivot("runs", ("run__id",), (Value("mins"),)),),
        slicers=(Slicer("_state__now", ("PivotTable1",), ("FAILED", "SUCCESS")),))))

    onboarding.convert_workbook("runs.xlsx", database="ops",
                                filters={"PivotTable1": {"_state__now": answer}})

    original = (project / DEV / f"{name}.original.hql").read_text(encoding="utf-8")
    code = " ".join(line for line in original.replace("`", "").splitlines()
                    if not line.startswith("--"))
    assert held in " ".join(re.sub(r"/\*.*?\*/", "", code).split())
    said = capsys.readouterr().out
    assert "state_now" not in said and "STATE_NOW" not in said
    assert ("the table now holds every _state__now" in said) == (answer in ("fold", "batch"))


def test_a_header_that_starts_with_two_underscores_is_read_as_any_other(project: Path) -> None:
    """Hive takes the name in backticks, and convert stopped at `AttributeError: __mins`."""
    runs = ExcelTable("runs", ("run_id", "__mins", "twice"),
                      "SELECT run_id, duration_mins AS `__mins` FROM ops.job_runs",
                      {"twice": "=[@[__mins]]*2"})
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook((runs,))))

    onboarding.convert_workbook("runs.xlsx", database="ops")

    assert list(Project(project).table("ops.runs")._columns) == ["run_id", "__mins"]
    hive = " ".join(load_and_check_export(project, "runs_report").hive().split())
    assert "SELECT runs.run_id, runs.`__mins`, " in hive


def test_a_query_that_fails_for_another_reason_guesses_no_types(project: Path) -> None:
    workbook = FIXTURES / "09_pivot_plain_range.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())
    before = tree_state(project)

    def query(hive: str) -> pd.DataFrame:
        raise ConnectionError("The connection to the warehouse was lost.")

    with pytest.raises(ConnectionError, match="was lost"):
        onboarding.convert_workbook("runs.xlsx", database="ops", query=query)

    assert not (project / "tables/ops/runs.py").exists()
    assert not list((project / DEV).glob("*.py"))
    assert before.keys() <= tree_state(project).keys()


@pytest.mark.parametrize("fixture", ["08_pivot_timeline_filters.xlsx",
                                     "10_pivot_calculated_item_rank.xlsx"])
def test_a_pivot_with_show_values_as_is_kept_unchecked_for_you_to_review(
        project: Path, fixture: str) -> None:
    Path("runs.xlsx").write_bytes((FIXTURES / fixture).read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops")

    opened = Project(project)
    kept = []
    for path in (project / DEV).glob("*.py"):
        preview = load_and_check_export(project, path.stem).logic.preview()
        if isinstance(preview, UncheckedStatement):
            kept.append(path.name)
            assert " OVER (" in to_hive(preview)
    assert kept
    for name in kept:
        [waiting] = [line for line in opened.check().lines
                     if f"/{name}:" in line and "Decision line REVIEWED" in line]
        assert "runs.xlsx" in waiting
        # What the engine refused: a rank with no GROUP_BY of its own, or a sum of a sum.
        refused = "GROUP_BY" if name == "ranked_pivot.py" else "has SUM("
        assert refused in waiting, waiting


def test_folding_after_a_table_per_value_says_how_to_take_out_each_one_left(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workbook = FIXTURES / "05_pivot_slicer_two_pivots.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())
    onboarding.convert_workbook("runs.xlsx", database="ops",
                                filters={"PivotTable1": {"status": "tables"}})
    per_value = {path.stem for path in (project / DEV).glob("pivot_*.py")}
    assert per_value == {"pivot_blank", "pivot_failed", "pivot_success", "pivot_test"}
    capsys.readouterr()

    with project_on_the_path(project, ("tables",)):
        overwrite = {f"{DEV}/runs_by_day{end}": "overwrite"
                     for end in (".py", ".hql", ".original.hql")}
        onboarding.convert_workbook("runs.xlsx", database="ops", overwrite=overwrite,
                                    filters={"PivotTable1": {"status": "fold"}})

    printed = capsys.readouterr().out
    assert (project / DEV / "pivot.py").is_file()
    for name in per_value:
        assert f'project.table("mart_dev.{name}").remove()' in printed
    assert 'project.table("mart_dev.runs_by_day").remove()' not in printed


def check_lines_of(root: Path, decision: str) -> list[str]:
    return [line for line in Project(root).check().lines
            if "pivot.py" in line and decision in line]


@pytest.mark.parametrize("decision, answer, argument", [
    ("NAME", "job_costs", "rename="),
    ("SOURCE_1", "raw.runs", "sources="),
    ("PIVOT_FILTER_1", "fold", "filters="),
])
def test_check_names_a_workbook_decision_that_isnt_what_was_converted(
        project: Path, decision: str, answer: str, argument: str) -> None:
    workbook = FIXTURES / "05_pivot_slicer_two_pivots.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())
    onboarding.convert_workbook("runs.xlsx", database="ops")
    opened = Project(project)
    opened.write_decision("mart_dev.pivot", decision, "keep")
    assert not check_lines_of(project, decision)

    opened.write_decision("mart_dev.pivot", decision, answer)

    [line] = check_lines_of(project, decision)
    assert answer in line
    assert "convert_workbook(" in line and argument in line


def test_check_names_a_changed_workbook_decision_in_a_file_with_a_byte_order_mark(
        project: Path) -> None:
    Path("runs.xlsx").write_bytes(
        (FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())
    onboarding.convert_workbook("runs.xlsx", database="ops")
    Project(project).write_decision("mart_dev.pivot", "SOURCE_1", "raw.runs")
    add_byte_order_mark(project / DEV / "pivot.py")

    [line] = check_lines_of(project, "SOURCE_1")

    assert "raw.runs" in line and "convert_workbook(" in line


def test_check_names_a_filter_changed_since_it_was_converted_with_another_choice(
        project: Path) -> None:
    workbook = FIXTURES / "05_pivot_slicer_two_pivots.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())
    onboarding.convert_workbook("runs.xlsx", database="ops",
                                filters={"PivotTable1": {"status": "fold"}})
    assert not check_lines_of(project, "PIVOT_FILTER_1")

    Project(project).write_decision("mart_dev.pivot", "PIVOT_FILTER_1", "keep")

    [line] = check_lines_of(project, "PIVOT_FILTER_1")
    assert "convert_workbook(" in line and "filters=" in line


def run_the_call_in(line: str) -> None:
    """Run the convert_workbook call check() shows, overwriting each file it stops at."""
    start = line.index("onboarding.convert_workbook(")
    call = ast.parse(line[start:line.index(")", start) + 1], mode="eval").body
    assert isinstance(call, ast.Call)
    given = [ast.literal_eval(value) for value in call.args]
    named = {str(each.arg): ast.literal_eval(each.value) for each in call.keywords}
    with pytest.raises(FileExistsError) as stopped:
        onboarding.convert_workbook(*given, **named)
    overwrite = ast.literal_eval(str(stopped.value).partition("OVERWRITE = ")[2].strip())
    onboarding.convert_workbook(*given, **named, overwrite=overwrite)


def test_the_call_check_shows_makes_every_change_to_the_workbook(project: Path) -> None:
    Path("runs.xlsx").write_bytes(
        (FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())
    onboarding.convert_workbook("runs.xlsx", database="ops")
    opened = Project(project)
    opened.write_decision("mart_dev.pivot", "SOURCE_1", "raw.runs")
    opened.write_decision("mart_dev.pivot", "PIVOT_FILTER_1", "fold")
    opened.write_decision("mart_dev.runs_by_day", "SOURCE_1", "raw.runs")
    [source_line] = check_lines_of(project, "SOURCE_1 =")
    [filter_line] = check_lines_of(project, "PIVOT_FILTER_1 =")
    assert source_line.partition(" run ")[2] == filter_line.partition(" run ")[2]

    run_the_call_in(source_line)

    code = (project / DEV / "pivot.py").read_text(encoding="utf-8")
    assert 'SOURCE_1 = "raw.runs"' in code and 'PIVOT_FILTER_1 = "fold"' in code
    assert not [line for line in opened.check().lines if "isn't what" in line]


def test_a_changed_name_says_to_take_out_the_old_table(project: Path) -> None:
    Path("runs.xlsx").write_bytes(
        (FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())
    onboarding.convert_workbook("runs.xlsx", database="ops")
    Project(project).write_decision("mart_dev.pivot", "NAME", "job_costs")
    [line] = check_lines_of(project, "NAME =")
    assert "overwrite" not in line
    assert 'project.table("mart_dev.pivot").remove()' in line

    with project_on_the_path(project, ("tables",)):
        run_the_call_in(line)
        Project(project).table("mart_dev.pivot").remove()

    assert (project / DEV / "job_costs.py").is_file()
    assert not check_lines_of(project, "NAME =")


def test_a_source_given_in_capitals_is_saved_in_small_letters(project: Path) -> None:
    Path("runs.xlsx").write_bytes((EXAMPLES_FOLDER / "01_formulas.xlsx").read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops",
                                sources={"ops.job_runs": "RAW.Runs"})

    assert "FROM raw.runs" in load_and_check_export(project, "job_runs_report").hive()


# --- Refused with nothing written (P2, P6) ---------------------------------------------------

FORMULAS = (EXAMPLES_FOLDER / "01_formulas.xlsx").read_bytes()
POWER_QUERY = (EXAMPLES_FOLDER / "03_power_query.xlsx").read_bytes()
# A column named as no database names one: its Hive holds <hours_run>, to fill in.
UNNAMED = ExcelTable("run_hours", (*RUNS, "Hours Run"), rows("job_runs", RUNS),
                     {"Hours Run": "=[@duration_mins]/60"})

REFUSED = {
    "a name with capitals and spaces": (
        "runs.xlsx", FORMULAS, {"rename": {"job_runs": "Runs By Job"}}, "Runs By Job"),
    "a name with a hyphen": (
        "runs.xlsx", FORMULAS, {"rename": {"job_runs": "runs-by-job"}}, "runs-by-job"),
    "another final's name": (
        "runs.xlsx", POWER_QUERY, {"rename": {"ok_runs": "ok_by_job"}}, "mart_dev.ok_by_job"),
    "a source with no Database": (
        "runs.xlsx", FORMULAS, {"sources": {"ops.job_runs": "x"}}, "names no Database"),
    "an .xls": ("runs.xls", b"old", {}, "Excel's older kind of workbook"),
    "text named .xlsx": ("runs.xlsx", b"SELECT 1", {}, "isn't a workbook Excel saved"),
    "every final holding a name to fill in": (
        "runs.xlsx", saved(FormulaWorkbook((UNNAMED,))), {}, "<hours_run>"),
}


@pytest.mark.parametrize("case", list(REFUSED))
def test_a_workbook_or_an_answer_convert_cant_use_is_refused_with_nothing_written(
        project: Path, case: str) -> None:
    file, workbook, given, expected_message = REFUSED[case]
    Path(file).write_bytes(workbook)
    before = tree_state(project)

    with pytest.raises(ValueError) as refused:
        onboarding.convert_workbook(file, database="ops", **given)

    assert expected_message in str(refused.value)
    assert tree_state(project) == before


def test_a_workbook_that_isnt_there_is_refused_naming_it(project: Path) -> None:
    # By its place in the Project, written alike on every computer.
    with pytest.raises(FileNotFoundError, match=r"couldn't find admin/nope\.xlsx\."):
        onboarding.convert_workbook("nope.xlsx", database="ops")


@pytest.mark.parametrize("given", ["runs.xlsx", "admin/runs.xlsx"])
def test_a_workbook_in_admin_is_found_from_the_notebook_there_by_either_path(
        project: Path, monkeypatch: pytest.MonkeyPatch, given: str) -> None:
    monkeypatch.chdir(project / "admin")
    hours = runs_table(formulas={"hours": "=[@duration_mins]/60"})
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook((hours,))))

    onboarding.convert_workbook(given, database="ops")

    assert (project / DEV / "job_runs_report.py").is_file()


def test_a_final_holding_a_name_to_fill_in_is_named_and_the_one_beside_it_converts(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    hours = runs_table(formulas={"hours": "=[@duration_mins]/60"})
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook((hours, UNNAMED))))

    onboarding.convert_workbook("runs.xlsx", database="ops")

    assert {path.stem for path in (project / DEV).glob("*.py")} == {"job_runs_report"}
    assert any("run_hours" in line and "<hours_run>" in line
               for line in capsys.readouterr().out.splitlines())


# --- What convert_workbook says it left out, changed or refused (P1) -------------------------


def lines_with(text: str, *words: str) -> list[str]:
    return [line for line in text.splitlines() if all(word in line for word in words)]


def test_each_total_a_pivot_shows_is_named_with_the_query_that_gives_it(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    Path("runs.xlsx").write_bytes((FIXTURES / "04_pivot_rows_columns.xlsx").read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops", rename={"PivotTable1": "minutes"})

    left_out_lines = lines_with(capsys.readouterr().out, "left alone", "left out of its table")
    for total, query in (("grand total", "SELECT SUM(sum_of_duration_mins)"),
                         ("total by job_id", "SELECT job_id, "),
                         ("total by dt", "SELECT dt, ")):
        [line] = [line for line in left_out_lines if total in line]
        # The query reads the table by the name it was given.
        assert query in line and "FROM mart_dev.minutes" in line


def test_each_mark_refused_formula_and_chart_is_said_with_what_to_do(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = runs_table(formulas={"hours": "=[@duration_mins]/60",
                                 "next_month": "=EDATE([@dt],1)", "found": '=INDIRECT("A1")'})
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook((table,), chart=True)))

    onboarding.convert_workbook("runs.xlsx", database="ops")

    printed = capsys.readouterr().out
    for words in (("marked", "job_runs[next_month]", "EDATE"),
                  ("refused", "job_runs[found]", "NULL in its place"),
                  ("left alone", "a bar chart")):
        [line] = lines_with(printed, *words)
        assert "Next: " in line
    assert "NULL" in (project / DEV / "job_runs_report.hql").read_text(encoding="utf-8")


def test_a_partitioned_source_is_read_whole_and_the_opt_out_marked(project: Path) -> None:
    Path("runs.xlsx").write_bytes((FIXTURES / "04_pivot_rows_columns.xlsx").read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops", query=example_database.query)

    lines = [line.strip() for line in
             (project / DEV / "pivot.py").read_text(encoding="utf-8").splitlines()]
    [place] = [place for place, line in enumerate(lines)
               if line.startswith("FROM(") and "reads_all_partitions=True" in line]
    assert lines[place - 1].startswith("# CONVERSION:")


# --- Two sources in two Databases (P3) -------------------------------------------------------


def test_two_sources_pointed_at_two_databases_give_the_workbooks_rows(project: Path) -> None:
    # Tables named as Excel names them, Table1 and Table2, not as the warehouse names them.
    runs = ExcelTable("Table1", (*RUNS, "hours", "team"), rows("job_runs", RUNS),
                      {"hours": "=[@duration_mins]/60",
                       "team": "=XLOOKUP([@job_id],Table2[job_id],Table2[team])"})
    jobs = ExcelTable("Table2", JOBS, rows("jobs", JOBS))
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook((runs, jobs))))

    def query(hive: str) -> pd.DataFrame:
        """The warehouse, its jobs in crm."""
        return example_database.query(hive.replace("crm.", "ops."))

    onboarding.convert_workbook("runs.xlsx", database="ops", query=query, sources={
        "ops.table1": "ops.job_runs", "ops.table2": "crm.jobs"})

    [name] = [path.stem for path in (project / DEV).glob("*.py")]
    table = load_and_check_export(project, name)
    preview = to_hive(table.logic.preview())
    assert "FROM ops.job_runs" in preview and "crm.jobs" in preview
    found = query(preview)[["run_id", "hours", "team"]]
    expected = example_database.query(
        "SELECT r.run_id, r.duration_mins / 60 AS hours, j.team FROM ops.job_runs r "
        "LEFT JOIN ops.jobs j ON r.job_id = j.job_id")
    pd.testing.assert_frame_equal(rows_sorted_by_all_columns(found),
                                  rows_sorted_by_all_columns(expected), check_dtype=False)


# --- Each answer to a Pivot filter (P7, P8) --------------------------------------------------

MINUTES = "SUM(duration_mins) AS sum_of_duration_mins FROM ops.job_runs"


def two_layers() -> bytes:
    """A PivotTable filtered by a slicer on status and one on dt."""
    return saved(FormulaWorkbook(
        (runs_table(),), pivots=(Pivot("job_runs", ("job_id",), (Value("duration_mins"),)),),
        slicers=(Slicer("status", ("PivotTable1",), ("SUCCESS",)),
                 Slicer("dt", ("PivotTable1",), ("2026-09-24",)))))


def test_convert_says_how_many_tables_each_layer_of_filters_would_make(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The user: "emphasize how many different tables it would create. a filter with 100
    conditions would make 100 tables, but the higher layer filter may have only 3"."""
    Path("runs.xlsx").write_bytes(two_layers())

    onboarding.convert_workbook("runs.xlsx", database="ops")

    counts = ("status: at least 4 tables", "dt: at least 2 tables",
              "status and dt together: at least 8 tables")
    code = (project / DEV / "pivot.py").read_text(encoding="utf-8")
    assert all(count in code for count in counts)
    printed = capsys.readouterr().out
    assert all(count in printed for count in counts)


def test_tables_gives_each_value_and_the_blank_its_rows_key_and_location(
        project: Path) -> None:
    Path("runs.xlsx").write_bytes((FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops", rename={"PivotTable1": "minutes"},
                                filters={"PivotTable1": {"status": "tables"}})

    values = {"failed": "= 'FAILED'", "success": "= 'SUCCESS'", "test": "= 'TEST'",
              "blank": "IS NULL"}
    made = {path.stem for path in (project / DEV).glob("minutes*.py")}
    assert made == {f"minutes_{value}" for value in values}
    for value, condition in values.items():
        table = load_and_check_export(project, f"minutes_{value}")
        check_preview(table, f"SELECT job_id, {MINUTES} WHERE status {condition} "
                             "GROUP BY job_id")
        assert table._location == f"/data/team/dev/mart_dev.db/minutes_{value}"
        assert list(table._key) == ["job_id"]


def test_batch_writes_each_status_into_its_own_partition(project: Path) -> None:
    Path("runs.xlsx").write_bytes((FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())
    onboarding.convert_workbook("runs.xlsx", database="ops", rename={"PivotTable1": "minutes"},
                                filters={"PivotTable1": {"status": "batch"}})
    opened = Project(project)
    warehouse = Warehouse()

    for status in ("FAILED", "SUCCESS"):
        opened.write_decision("mart_dev.minutes", "STATUS", status)
        with project_on_the_path(project, ("tables",)):
            table = opened.table("mart_dev.minutes")
            assert list(table._key) == ["job_id", "status"]
            table.create(warehouse.execute)
            table.write(warehouse.execute)

    expected = example_database.query(
        "SELECT job_id, SUM(duration_mins) AS sum_of_duration_mins, status FROM ops.job_runs "
        "WHERE status IN ('FAILED', 'SUCCESS') GROUP BY job_id, status")
    rows_written = warehouse.rows_of("mart_dev.minutes")
    pd.testing.assert_frame_equal(
        rows_sorted_by_all_columns(rows_written[list(expected.columns)]),
        rows_sorted_by_all_columns(expected), check_dtype=False)


def test_two_filters_are_each_answered_their_own_way(project: Path) -> None:
    Path("runs.xlsx").write_bytes(two_layers())

    onboarding.convert_workbook("runs.xlsx", database="ops", filters={
        "PivotTable1": {"status": "fold", "dt": "tables"}})

    assert {path.stem for path in (project / DEV).glob("*.py")} == {
        "pivot_2026_09_23", "pivot_2026_09_24"}
    for day in ("2026-09-23", "2026-09-24"):
        check_preview(load_and_check_export(project, f"pivot_{day.replace('-', '_')}"),
                      f"SELECT job_id, status, {MINUTES} WHERE dt = '{day}' "
                      "GROUP BY job_id, status")


@pytest.mark.parametrize("answer, where", [("keep", " WHERE job_id IN (1, 3)"), ("fold", "")])
def test_a_value_filter_keeps_its_top_jobs_or_folds_to_every_job(
        project: Path, answer: str, where: str) -> None:
    pivot = Pivot("job_runs", ("job_id",), (Value("duration_mins"),), top=Top("job_id", 2))
    Path("runs.xlsx").write_bytes(saved(FormulaWorkbook((runs_table(),), pivots=(pivot,))))

    onboarding.convert_workbook("runs.xlsx", database="ops",
                                filters={"PivotTable1": {"job_id": answer}})

    # Job 1's runs take 67 minutes in all, job 3's 60 and job 2's 53.
    check_preview(load_and_check_export(project, "pivot"),
                  f"SELECT job_id, {MINUTES}{where} GROUP BY job_id")


# --- The Workbook check, as convert_workbook prints it (P12) ---------------------------------


@pytest.mark.parametrize("answer, now_holds", [
    ("keep", None), ("fold", "every status"), ("batch", "a Partition per status"),
    ("tables", "status FAILED alone")])
def test_the_workbook_check_compares_a_pivot_as_converted_whatever_its_filters_answer(
        project: Path, capsys: pytest.CaptureFixture[str], answer: str, now_holds: str | None
) -> None:
    Path("runs.xlsx").write_bytes((FIXTURES / "05_pivot_slicer_two_pivots.xlsx").read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops",
                                filters={"PivotTable1": {"status": answer}})

    printed = capsys.readouterr().out
    [matches] = lines_with(printed, '"PivotTable1"', "every cell matches the workbook")
    assert "3 cells compared" in matches
    assert lines_with(printed, '"PivotTable1"', "its totals, 1 cell, not compared")
    filter_lines = lines_with(printed, "checked as converted")
    if now_holds is None:
        assert filter_lines == []
    else:
        [line] = filter_lines
        assert f'"{answer}"' in line and now_holds in line
    # The workbook shows no PivotTable of one value's rows to check each other table with.
    beside = lines_with(printed, "not checked", "a table per value")
    assert len(beside) == (answer == "tables")
    assert all(f"mart_dev.pivot_{value}" in line for line in beside
               for value in ("success", "test", "blank"))


def test_a_cell_that_differs_is_listed_and_the_table_is_still_written(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    hours = saved(FormulaWorkbook((runs_table(formulas={"hours": "=[@duration_mins]/60"}),)))
    Path("runs.xlsx").write_bytes(workbook_check.with_results(hours, {"G2": "99"}))

    onboarding.convert_workbook("runs.xlsx", database="ops")

    [line] = lines_with(capsys.readouterr().out, "Excel 99")
    assert "hours" in line and "Hive" in line
    load_and_check_export(project, "job_runs_report")


def test_converting_a_workbook_asks_the_warehouse_only_for_its_columns_and_partitions(
        project: Path) -> None:
    Path("runs.xlsx").write_bytes(FORMULAS)
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return example_database.query(hive)

    onboarding.convert_workbook("runs.xlsx", database="ops", query=query)

    assert sent
    assert all(hive.startswith(("DESCRIBE ", "SHOW PARTITIONS ")) for hive in sent)
