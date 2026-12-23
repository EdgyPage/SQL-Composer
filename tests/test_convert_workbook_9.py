"""A Formula workbook becomes importable tables beside their Hive (Toolbox 9, ticket 15)."""

from __future__ import annotations

import ast
import csv
import json
from pathlib import Path

import pandas as pd
import pytest
import test_builder_page as builder
import test_convert_9 as hive_conversion
from conftest import project_on_the_path, tree_state

import example_database
from excel_eval_tasks import runs_table
from formula_workbook import ExcelTable, FormulaWorkbook, saved
from formula_workbook_examples import EXAMPLES, EXAMPLES_FOLDER
from pivot_tables import Pivot, Slicer, Top, Value
from sqlglot_composer import (
    UncheckedStatement,
    check_table_reference,
    converting,
    onboarding,
    project_9,
    run_query,
    to_hive,
)
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.onboarding.conversion import save_conversion
from sqlglot_composer.tables_9 import SavedTable, Table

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
        table = project_9.Project(root).table(f"mart_dev.{name}")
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
def test_the_projects_builder_step_becomes_a_saved_table(project: Path, kind: str) -> None:
    page = Path("builder.html").read_text(encoding="utf-8")
    step = builder.steps_of(page)[kind]
    Path("drawing.xlsx").write_bytes(saved(builder.workbook_of(kind, step)))

    onboarding.convert_workbook("drawing.xlsx", database="ops")

    _, _, _, final, hive = builder.STEPS[kind]
    table = load_and_check_export(project, PROPOSALS.get(final, final))
    check_preview(table, hive)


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

    opened = project_9.Project(project)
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
        drawing = json.loads((project / DEV / f"{name}.drawing.json").read_text("utf-8"))
        assert drawing["table"] == f"mart_dev.{name}" and drawing["arrows"]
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
    added = project_9.Project(project).table("ops.jobs")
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
    assert isinstance(project_9.Project(project).table("mart_dev.ok_by_job"), SavedTable)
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
    opened = project_9.Project(project)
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
    pending = project_9.Project(project).check().lines
    for name in ("pivot", "runs_by_day"):
        assert any(f"{name}.py" in line and "Decision line" in line
                   and "status" in line.lower() for line in pending)


def test_the_cells_of_a_plain_range_give_the_sources_columns_offline(project: Path) -> None:
    workbook = FIXTURES / "09_pivot_plain_range.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="sales")

    source = project_9.Project(project).table("sales.runs")
    expected = Table("sales.runs", columns={"run_id": "bigint", "job_id": "bigint",
                                           "status": "string", "duration_mins": "bigint",
                                           "avg_retry_secs": "bigint", "dt": "string"})
    assert check_table_reference(source, query=StandIn(expected)).ok
    table = load_and_check_export(project, "pivot")
    assert "FROM sales.runs" in table.hive()


def test_rename_gives_a_final_its_own_name_without_renaming_its_source(project: Path) -> None:
    file = "01_formulas.xlsx"
    Path(file).write_bytes((EXAMPLES_FOLDER / file).read_bytes())

    onboarding.convert_workbook(file, database="ops", rename={"job_runs": "run_costs"})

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
    assert not any("PIVOT_FILTER" in line for line in project_9.Project(project).check().lines)


def test_a_batch_writes_only_the_team_selected_by_its_script_tag(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workbook = ROOT / "example_projects/intermediate/admin/job_hours.xlsx"
    onboarding.convert_workbook(workbook, database="ops",
                                filters={"PivotTable1": {"team": "batch"}})
    opened = project_9.Project(project)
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
               f"{name}.drawing.json": "keep", f"{name}.original.hql": "overwrite"}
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

    decisions = project_9.Project(project).check().lines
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

    source = project_9.Project(project).table("ops.runs")
    expected = Table("ops.runs", columns={"run_id": "bigint", "job_id": "bigint",
                                          "status": "string", "duration_mins": "bigint",
                                          "avg_retry_secs": "bigint", "dt": "string"})
    assert check_table_reference(source, query=StandIn(expected)).ok
    assert "FROM ops.runs" in load_and_check_export(project, "pivot").hive()
    said = [line for line in capsys.readouterr().out.splitlines()
            if "ops.runs" in line and "warehouse" in line]
    assert any("sources=" in line for line in said)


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

    opened = project_9.Project(project)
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
                     for end in (".py", ".hql", ".original.hql", ".drawing.json")}
        onboarding.convert_workbook("runs.xlsx", database="ops", overwrite=overwrite,
                                    filters={"PivotTable1": {"status": "fold"}})

    printed = capsys.readouterr().out
    assert (project / DEV / "pivot.py").is_file()
    for name in per_value:
        assert f'project.table("mart_dev.{name}").remove()' in printed
    assert 'project.table("mart_dev.runs_by_day").remove()' not in printed


def check_lines_of(root: Path, decision: str) -> list[str]:
    return [line for line in project_9.Project(root).check().lines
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
    opened = project_9.Project(project)
    opened.write_decision("mart_dev.pivot", decision, "keep")
    assert not check_lines_of(project, decision)

    opened.write_decision("mart_dev.pivot", decision, answer)

    [line] = check_lines_of(project, decision)
    assert answer in line
    assert "convert_workbook(" in line and argument in line


def test_check_names_a_filter_changed_since_it_was_converted_with_another_choice(
        project: Path) -> None:
    workbook = FIXTURES / "05_pivot_slicer_two_pivots.xlsx"
    Path("runs.xlsx").write_bytes(workbook.read_bytes())
    onboarding.convert_workbook("runs.xlsx", database="ops",
                                filters={"PivotTable1": {"status": "fold"}})
    assert not check_lines_of(project, "PIVOT_FILTER_1")

    project_9.Project(project).write_decision("mart_dev.pivot", "PIVOT_FILTER_1", "keep")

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
    opened = project_9.Project(project)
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
    project_9.Project(project).write_decision("mart_dev.pivot", "NAME", "job_costs")
    [line] = check_lines_of(project, "NAME =")
    assert "overwrite" not in line
    assert 'project.table("mart_dev.pivot").remove()' in line

    with project_on_the_path(project, ("tables",)):
        run_the_call_in(line)
        project_9.Project(project).table("mart_dev.pivot").remove()

    assert (project / DEV / "job_costs.py").is_file()
    assert not check_lines_of(project, "NAME =")


def test_a_source_given_in_capitals_is_saved_in_small_letters(project: Path) -> None:
    Path("runs.xlsx").write_bytes((EXAMPLES_FOLDER / "01_formulas.xlsx").read_bytes())

    onboarding.convert_workbook("runs.xlsx", database="ops",
                                sources={"ops.job_runs": "RAW.Runs"})

    assert "FROM raw.runs" in load_and_check_export(project, "job_runs_report").hive()
