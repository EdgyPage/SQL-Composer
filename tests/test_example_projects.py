"""The Example projects in `example_projects/`, on Toolbox 9's layout: each table one file in
its Database's folder, `tables/ops/`, `tables/mart_dev/` and `tables/mart_prod/`, nothing left
for the user to do, and each Scheduled run a loop over its Run days.

Each project is written again by `tools/example_project.py` into a temporary folder and
compared with the committed one, file by file, line endings aside. The rest opens a copy of the
committed project, as a notebook in it does. The Example database keeps no write, so the
warehouse stand-in, which holds the same ops tables, takes what each Saved table and each
Scheduled run sends; the rows it then holds are the ones pandas gives for the same days.
"""

from __future__ import annotations

import ast
import csv
import datetime
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import example_database
import example_project
import generated_memo
import notebook_runner
import pandas as pd
import pytest
from conftest import ROOT, TODAY, example_rows, project_on_the_path
from workflow_warehouse import Warehouse

from sqlglot_composer import notebooks, project, set_admin_log
from sqlglot_composer.project import Project
from sqlglot_composer.saved_tables import SavedTable

DEV, PROD = "mart_dev", "mart_prod"
# Each project's Saved tables, in mart_dev, each after the ones it reads.
SAVED = {
    "starter": ["alerts_per_severity", "daily_job_runs", "alerts_per_job", "team_day"],
    "intermediate": ["job_day_costs", "job_day_facts", "team_days", "job_events_checks",
                     "budget_overruns", "job_notes", "team_failures", "job_hours"],
}
# The ops tables each project reads.
SOURCES = {
    "starter": ["job_runs", "jobs", "run_alerts"],
    "intermediate": ["job_events", "job_owners", "region_budgets", "region_costs",
                     "team_notes"],
}
SCHEDULED_RUNS = ["daily_team", "weekly_team"]
# The Example database's first day, and the Run day the tests' clock gives.
FIRST_DAY = datetime.date(2026, 9, 11)
RUN_DAY = TODAY
# What 9 dropped: nothing the project's own files say names it.
DROPPED = [r"project\.load\(", r"\bSTART_FROM\b", r"run_values\.json", r"(?m)^SEED\b",
           r"\b(?:from|import) references\b", r"\breferences/", r"\bmart\.", r"\bmart__",
           r"admin/workflows/", r"\bregistry\.csv", r"\bsent\.csv", r"\badmin_log\.md"]


def write_project(into: Path, name: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "tools" / "example_project.py"), "--project", name,
         "--into", str(into)], capture_output=True, text=True, check=False)


@pytest.fixture
def open_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch
           ) -> Iterator[Callable[[str], Project]]:
    """Open a copy of an Example project, working in its admin/ folder as its notebooks do, so
    nothing a test does is written in the repo."""
    set_admin_log()
    root = tmp_path / "project"
    with project_on_the_path(root, ("tables", "warehouse", "building_blocks")):
        def copy_and_open(name: str) -> Project:
            shutil.copytree(ROOT / "example_projects" / name, root)
            monkeypatch.chdir(root / "admin")
            return Project(root)

        yield copy_and_open


def kept_files(name: str) -> list[str]:
    """The project's files, leaving out admin/removed/, which keeps files as they once were."""
    return [path for path in example_project.project_files(ROOT / "example_projects" / name)
            if not path.startswith("admin/removed/")]


def saved_tables(project: Project, database: str) -> list[SavedTable]:
    return [table for table in project.tables
            if isinstance(table, SavedTable) and str(table._name).startswith(f"{database}.")]


# --- The committed projects -------------------------------------------------------------------


def test_every_example_project_has_a_folder() -> None:
    assert sorted(path.name for path in (ROOT / "example_projects").iterdir()) == sorted(
        example_project.PROJECTS)


@pytest.mark.parametrize("name", example_project.PROJECTS)
def test_the_committed_project_is_what_the_generator_writes(tmp_path: Path, name: str) -> None:
    # Locally only when an input changed since it last passed; on CI, always.
    memo = generated_memo.Memo(f"example_project_{name}")
    if memo.is_unchanged():
        return
    done = write_project(tmp_path / name, name)
    assert done.returncode == 0, done.stderr
    committed = ROOT / "example_projects" / name
    assert example_project.project_files(tmp_path / name) == example_project.project_files(
        committed)
    for relative in example_project.project_files(committed):
        if relative.endswith(example_project.BINARY_SUFFIXES):
            # A workbook, its every time pinned: the same bytes.
            assert (tmp_path / name / relative).read_bytes() == (
                committed / relative).read_bytes(), relative
            continue
        written = (tmp_path / name / relative).read_text(encoding="utf-8")
        assert written == (committed / relative).read_text(encoding="utf-8"), relative
    memo.keep()


def test_the_generator_refuses_a_folder_that_holds_anything(tmp_path: Path) -> None:
    (tmp_path / "mine.txt").write_text("mine", encoding="utf-8")
    done = write_project(tmp_path, "starter")
    assert done.returncode == 2
    assert "isn't an empty folder" in done.stderr
    assert [path.name for path in tmp_path.iterdir()] == ["mine.txt"]


def test_filling_in_refuses_a_table_reference_without_its_todo_line() -> None:
    filling = example_project.FILLED_IN["starter"]["ops.jobs"]
    with pytest.raises(example_project.TodoMissing, match="0 lines starting"):
        example_project.filled_in('"""ops.jobs - mine."""\n', "ops.jobs", filling)


# --- 9's layout -------------------------------------------------------------------------------


@pytest.mark.parametrize("name", SAVED)
def test_each_table_is_one_file_in_its_databases_folder(name: str) -> None:
    files = {path for path in kept_files(name)
             if re.fullmatch(r"tables/\w+/\w+\.py", path) and not path.endswith("__init__.py")}
    in_prod = {path for path in files if path.startswith(f"tables/{PROD}/")}
    assert files - in_prod == {*(f"tables/ops/{table}.py" for table in SOURCES[name]),
                               *(f"tables/{DEV}/{table}.py" for table in SAVED[name])}
    # The Prod Database holds the tables promoted so far: some of the Dev ones.
    assert in_prod
    assert in_prod <= {f"tables/{PROD}/{table}.py" for table in SAVED[name]}


@pytest.mark.parametrize("name", SAVED)
def test_the_project_holds_each_file_start_makes(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.chdir(tmp_path)
    project.start()
    assert set(example_project.project_files(tmp_path)) <= set(kept_files(name))
    assert not [path for path in kept_files(name)
                if path.startswith("admin/builder") or path.endswith(".drawing.json")]


@pytest.mark.parametrize("name", SAVED)
def test_only_the_admin_notebooks_and_the_scheduled_runs_are_notebooks(name: str) -> None:
    runs = {f"scheduled_runs/{run}/{run}.ipynb" for run in SCHEDULED_RUNS
            if name == "intermediate"}
    assert {path for path in kept_files(name) if path.endswith(".ipynb")} == {
        "admin/onboarding.ipynb", "admin/run_logs.ipynb", "admin/workbench.ipynb", *runs}


@pytest.mark.parametrize("name", SAVED)
def test_nothing_the_project_wrote_names_what_9_dropped(name: str) -> None:
    """warehouse.py and the Templates aside, which are start()'s own text."""
    root = ROOT / "example_projects" / name
    found = []
    for path in kept_files(name):
        if path == "warehouse.py" or path.startswith("admin/templates/"):
            continue
        if path.endswith(".ipynb"):
            text = "\n".join(source for _, source in notebooks.read_cells(root / path))
        elif path.endswith((".py", "README.md", ".hql")):
            text = (root / path).read_text(encoding="utf-8")
        else:
            continue
        found += [f"{path}: {pattern}" for pattern in DROPPED if re.search(pattern, text)]
    assert not found


@pytest.mark.parametrize("name", SAVED)
def test_the_database_settings_name_mart_dev_and_mart_prod(
        open_copy: Callable[[str], Project], name: str) -> None:
    project = open_copy(name)
    assert project.dev["database"] == DEV
    assert project.prod["database"] == PROD
    assert project.dev["location_root"] != project.prod["location_root"]


@pytest.mark.parametrize("name", SAVED)
def test_the_check_finds_nothing_to_do_and_each_source_as_the_warehouse_has_it(
        open_copy: Callable[[str], Project], name: str) -> None:
    project = open_copy(name)
    verdict = project.check(example_database.query)
    assert verdict.ok, repr(verdict)
    # The ops tables, the mart_dev ones, and at least one in mart_prod.
    checked = len(project.tables)
    assert checked > len(SOURCES[name]) + len(SAVED[name])
    assert f"Nothing to do: {checked} tables checked." in repr(verdict)


# --- What the user's own calls left there -----------------------------------------------------


@pytest.mark.parametrize("name", SAVED)
def test_each_saved_tables_hive_beside_it_is_what_export_writes(
        open_copy: Callable[[str], Project], name: str) -> None:
    tables = saved_tables(open_copy(name), DEV)
    assert len(tables) == len(SAVED[name])
    for table in tables:
        path = table.logic.file_path().with_suffix(".hql")
        committed = path.read_text(encoding="utf-8")
        assert f"INSERT OVERWRITE TABLE {table._name}" in committed
        SavedTable.export(table)
        assert path.read_text(encoding="utf-8") == committed, path.name


def test_one_table_of_the_example_projects_is_stored_as_parquet() -> None:
    exports = [path for name in example_project.PROJECTS
               for path in (ROOT / "example_projects" / name / "tables").glob("*/*.hql")]
    parquet = [path for path in exports
               if "STORED AS PARQUET" in path.read_text(encoding="utf-8")]
    assert len({path.stem for path in parquet}) == 1  # a dev table, and its prod copy if any
    for path in parquet:
        assert 'stored_as="PARQUET",' in path.with_suffix(".py").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", SAVED)
def test_each_saved_table_has_its_lineage_page_beside_it(name: str) -> None:
    lineage = ROOT / "example_projects" / name / "tables" / DEV / "lineage"
    for table in SAVED[name]:
        for suffix in ("html", "md"):
            assert list(lineage.glob(f"*-{table}.{suffix}")), f"{table}.{suffix}"


@pytest.mark.parametrize("name", SAVED)
def test_each_prod_table_is_the_copy_promote_writes(
        open_copy: Callable[[str], Project], name: str) -> None:
    project = open_copy(name)
    files = [path for path in (project.root / "tables" / PROD).glob("*.py")
             if path.name != "__init__.py"]
    committed = {path.name: path.read_text(encoding="utf-8") for path in files}
    assert committed
    for path in files:
        path.unlink()
    for path in files:
        SavedTable.promote(project.table(f"{DEV}.{path.stem}"))
    assert {path.name: path.read_text(encoding="utf-8") for path in files} == committed


@pytest.mark.parametrize("name", SAVED)
def test_the_log_shows_each_promoted_table(name: str) -> None:
    root = ROOT / "example_projects" / name
    with open(root / "admin" / "log.csv", encoding="utf-8", newline="") as log:
        promoted = {row["table"] for row in csv.DictReader(log)
                    if row["kind"] == "action" and row["what"].startswith("promote")}
    in_prod = {f"{PROD}.{path.stem}" for path in (root / "tables" / PROD).glob("*.py")
               if path.name != "__init__.py"}
    assert in_prod and promoted == in_prod


@pytest.mark.parametrize("name", SAVED)
def test_the_reference_sheet_lists_every_table_of_the_project(name: str) -> None:
    path = ROOT / "example_projects" / name / "tables" / "reference_sheet.csv"
    with open(path, encoding="utf-8", newline="") as sheet:
        listed = {row["table"] for row in csv.DictReader(sheet)}
    files = [path for path in kept_files(name)
             if re.fullmatch(r"tables/\w+/\w+\.py", path) and not path.endswith("__init__.py")]
    assert listed == {path.removeprefix("tables/").removesuffix(".py").replace("/", ".")
                      for path in files}


def test_the_later_change_is_shown_in_a_lineage_difference() -> None:
    """Toolbox 8.8's example, kept: a Building block changed an hour later reaches
    mart_dev.job_day_facts."""
    folder = ROOT / "example_projects" / "intermediate" / "admin" / "lineage"
    pages = sorted(folder.glob("*-difference.md"))
    assert pages
    assert f"{DEV}.job_day_facts" in pages[-1].read_text(encoding="utf-8")


# --- The rows each Saved table writes, against pandas -----------------------------------------


@pytest.fixture
def write_and_read_rows(open_copy: Callable[[str], Project]) -> Callable[..., pd.DataFrame]:
    """The rows a mart_dev table holds once it, and the tables it reads, were created and
    written in the stand-in warehouse, as the workbench's calls do."""
    def rows_written(name: str, table: str, reads: tuple[str, ...] = ()) -> pd.DataFrame:
        project = open_copy(name)
        warehouse = Warehouse(database="ops")
        for each in (*reads, table):
            saved = project.table(f"{DEV}.{each}")
            SavedTable.create(saved, warehouse.execute)
            SavedTable.write(saved, warehouse.execute)
        rows = warehouse.rows_of(f"{DEV}.{table}")
        assert not rows.empty, f"{DEV}.{table} was written with no row"
        return rows

    return rows_written


def same(got: pd.DataFrame, expected: pd.DataFrame, key: list[str]) -> None:
    """The same rows whatever their order: each frame sorted by its key."""
    frames = [frame[list(expected.columns)].sort_values(key).reset_index(drop=True)
              .astype("int64", errors="ignore") for frame in (got, expected)]
    pd.testing.assert_frame_equal(*frames, check_dtype=False)


def same_each_day(rows: pd.DataFrame, on_day: Callable[[str], pd.DataFrame],
                  key: str) -> None:
    """Each day the table holds has the rows pandas gives for that day."""
    for day, of_the_day in rows.groupby("dt"):
        same(of_the_day.drop(columns="dt"), on_day(day), [key])


def runs_on(day: str) -> pd.DataFrame:
    """Each job's runs, failed runs and minutes on the day, in pandas."""
    runs = example_rows("job_runs")
    runs = runs[runs.dt == day].assign(failed=lambda rows: rows.status == "FAILED")
    return (runs.groupby("job_id")
            .agg(runs=("run_id", "size"), failed_runs=("failed", "sum"),
                 minutes=("duration_mins", "sum"))
            .reset_index())


def alerts_on(day: str) -> pd.DataFrame:
    """Each job's alerts and high alerts raised on the day, each alert joined to its run from
    the day before or the day, in pandas."""
    runs = example_rows("job_runs")
    alerts = example_rows("run_alerts")
    days = [(datetime.date.fromisoformat(day) - datetime.timedelta(days=1)).isoformat(), day]
    joined = alerts[alerts.dt == day].merge(runs[runs.dt.isin(days)][["run_id", "job_id"]],
                                            on="run_id")
    joined = joined.assign(high=lambda rows: rows.severity == "high")
    return (joined.groupby("job_id")
            .agg(alerts=("alert_id", "size"), high_alerts=("high", "sum"))
            .reset_index())


def severities_on(day: str) -> pd.DataFrame:
    """How many alerts of each severity were raised on the day, in pandas."""
    alerts = example_rows("run_alerts")
    return (alerts[alerts.dt == day].groupby("severity").agg(alerts=("alert_id", "size"))
            .reset_index())


def team_runs_on(day: str) -> pd.DataFrame:
    """Each team's runs, failed runs and minutes on the day, in pandas."""
    teams = example_rows("jobs")[["job_id", "team"]]
    return (runs_on(day).merge(teams, on="job_id")
            .groupby("team")[["runs", "failed_runs", "minutes"]].sum().reset_index())


def costs_on(day: str) -> pd.DataFrame:
    """Each job's cost on the day, every region added up, in pandas: NULL with no bill in."""
    costs = example_rows("region_costs")
    costs = costs[costs.dt == day.replace("-", "")]
    return (costs.groupby("job_id")
            .agg(cost_cents=("cost_cents", lambda cents: cents.sum(min_count=1)))
            .reset_index())


def facts_on(day: str) -> pd.DataFrame:
    """Each job's events, runs and minutes on the day, with its team that day, in pandas."""
    events = example_rows("job_events")
    events = events[events.dt == day]
    ends = events.event_type.isin(["finish", "fail"])
    per_job = (events.assign(start=events.event_type == "start",
                             ended=events.minutes.where(ends, 0))
               .groupby("job_id")
               .agg(events=("event_id", "size"), runs=("start", "sum"),
                    minutes=("ended", "sum"))
               .reset_index())
    owners = example_rows("job_owners")
    owners = owners[owners.dt == day][["job_id", "team"]]
    return per_job.merge(owners, on="job_id", how="left")[
        ["job_id", "team", "events", "runs", "minutes"]]


def team_day_on(day: str, with_costs: bool = True) -> pd.DataFrame:
    """Each team's events, runs, minutes and cost on the day, in pandas."""
    rows = facts_on(day)
    columns = ["events", "runs", "minutes"]
    if with_costs:
        rows = rows.merge(costs_on(day), on="job_id", how="left")
        columns.append("cost_cents")
    return (rows.groupby("team")[columns]
            .agg(lambda numbers: numbers.sum(min_count=1)).reset_index())


@pytest.mark.parametrize(("name", "table", "reads", "on_day", "key"), [
    ("starter", "daily_job_runs", (), runs_on, "job_id"),
    ("starter", "alerts_per_job", (), alerts_on, "job_id"),
    ("starter", "alerts_per_severity", (), severities_on, "severity"),
    ("starter", "team_day", ("daily_job_runs",), team_runs_on, "team"),
    ("intermediate", "job_day_costs", (), costs_on, "job_id"),
    ("intermediate", "job_day_facts", (), facts_on, "job_id"),
    ("intermediate", "team_days", ("job_day_costs", "job_day_facts"), team_day_on, "team"),
])
def test_each_day_a_table_writes_holds_the_rows_pandas_gives(
        write_and_read_rows: Callable[..., pd.DataFrame], name: str, table: str,
        reads: tuple[str, ...], on_day: Callable[[str], pd.DataFrame], key: str) -> None:
    same_each_day(write_and_read_rows(name, table, reads), on_day, key)


def test_the_quality_checks_save_each_days_row_count(
        write_and_read_rows: Callable[..., pd.DataFrame]) -> None:
    events = example_rows("job_events")
    rows = write_and_read_rows("intermediate", "job_events_checks")
    assert dict(zip(rows.dt, rows.row_count)) == {
        day: len(events[events.dt == day]) for day in rows.dt}


def test_budget_overruns_counts_each_jobs_days_over_budget_in_each_region(
        write_and_read_rows: Callable[..., pd.DataFrame]) -> None:
    # A NULL cost is never over.
    joined = example_rows("region_costs").merge(
        example_rows("region_budgets")[["job_id", "region", "budget_cents"]],
        on=["job_id", "region"])
    joined = joined.assign(over=joined.cost_cents > joined.budget_cents)
    expected = (joined.groupby(["job_id", "region", "budget_cents"])
                .agg(days=("dt", "size"), days_over=("over", "sum")).reset_index())
    same(write_and_read_rows("intermediate", "budget_overruns"), expected, ["job_id", "region"])


def test_job_notes_puts_each_note_beside_each_job_its_team_owned_that_day(
        write_and_read_rows: Callable[..., pd.DataFrame]) -> None:
    expected = example_rows("team_notes").merge(
        example_rows("job_owners"), left_on=["team", "written_on"], right_on=["team", "dt"])
    same(write_and_read_rows("intermediate", "job_notes"),
         expected[["job_id", "team", "note", "written_on"]], ["job_id", "written_on", "note"])


# --- The Scheduled runs, each a loop, run as a scheduler runs them ----------------------------


@pytest.fixture
def run_scheduled(open_copy: Callable[[str], Project], monkeypatch: pytest.MonkeyPatch
              ) -> Callable[..., tuple[dict[str, object], Warehouse, list[dict[str, str]]]]:
    """Run a Scheduled run of the intermediate project top to bottom from its own folder, its
    Saved tables created in the stand-in warehouse and none written: what its cells left, the
    warehouse, and its Run log."""
    def run(name: str, **parameters: str
            ) -> tuple[dict[str, object], Warehouse, list[dict[str, str]]]:
        project = open_copy("intermediate")
        warehouse = Warehouse(database="ops")
        for table in [*saved_tables(project, DEV), *saved_tables(project, PROD)]:
            SavedTable.create(table, warehouse.execute)
        warehouse.executed.clear()
        # The notebook connects to the Example database, which keeps no write.
        monkeypatch.setattr(example_database, "query", warehouse.query)
        monkeypatch.setattr(example_database, "execute", warehouse.execute)
        notebook = project.root / "scheduled_runs" / name / f"{name}.ipynb"
        monkeypatch.chdir(notebook.parent)
        tagged = notebook_runner.parameters_cell(notebook)
        cell_namespace: dict[str, object] = {"__name__": "__main__"}
        for number, cell in enumerate(notebook_runner.code_cells(notebook), start=1):
            notebook_runner.run_cell(cell, cell_namespace)
            if parameters and number == tagged:
                notebook_runner.run_cell(notebook_runner.parameters_text(parameters),
                                         cell_namespace)
        with open(notebook.parent / "run_log.csv", encoding="utf-8", newline="") as log:
            return cell_namespace, warehouse, list(csv.DictReader(log))

    return run


@pytest.mark.parametrize("run", SCHEDULED_RUNS)
def test_each_scheduled_run_loops_over_its_run_days(run: str) -> None:
    notebook = (ROOT / "example_projects" / "intermediate" / "scheduled_runs" / run
                / f"{run}.ipynb")
    trees = [ast.parse(cell) for cell in notebook_runner.code_cells(notebook)]
    loops = [ast.unparse(node) for tree in trees for node in tree.body
             if isinstance(node, ast.For)]
    assert len(loops) == 1
    assert loops[0].startswith("for day in days:")
    assert "log.day(day)" in loops[0] and "project.build_run(statements" in loops[0]
    imported = [node.module for tree in trees for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) and node.module]
    assert any(module.startswith("tables.") for module in imported)


def test_the_daily_run_catches_up_from_the_oldest_partition(
        run_scheduled: Callable[..., tuple]) -> None:
    cell_namespace, _, log = run_scheduled("daily_team")
    days = [FIRST_DAY + datetime.timedelta(days=n)
            for n in range((RUN_DAY - FIRST_DAY).days + 1)]
    assert [(row["run_day"], row["result"]) for row in log] == [
        (day.isoformat(), "ok") for day in days]
    # The Example database holds nothing for the Run day itself, 2026-09-25.
    for day in days[:-1]:
        same(cell_namespace["results"][day]["team_day"],
             team_day_on(day.isoformat(), with_costs=False), ["team"])


def test_the_weekly_run_writes_what_it_reads_and_totals_the_week(
        run_scheduled: Callable[..., tuple]) -> None:
    cell_namespace, warehouse, log = run_scheduled("weekly_team", WEEK="2026-09-23")
    # The last 7 Run days, up to the Run day, as the week isn't over.
    assert [(row["run_day"], row["result"]) for row in log] == [
        (f"2026-09-{day}", "ok") for day in range(19, 26)]
    writes = re.findall(r"INSERT OVERWRITE TABLE (mart_\w+)\.(\w+)",
                        "\n".join(warehouse.executed))
    assert sorted({table for _, table in writes}) == [
        "job_day_costs", "job_day_facts", "team_days"]
    assert writes[-1][1] == "team_days"
    saved = warehouse.rows_of(".".join(writes[-1]))
    same_each_day(saved, team_day_on, "team")
    week = saved[saved.dt.between("2026-09-21", "2026-09-27")]
    expected = (week.groupby("team")[["events", "runs", "minutes", "cost_cents"]]
                .agg(lambda numbers: numbers.sum(min_count=1)).reset_index())
    assert not expected.empty
    totals = cell_namespace["results"][RUN_DAY]["week_totals"]
    assert set(totals["week"]) == {"2026-09-21"}
    same(totals, expected, ["team"])


@pytest.mark.parametrize("week", [None, "2026-09-23", "2026-09-14", "2026-09-20"])
def test_the_weekly_run_leaves_no_day_of_its_total_unwritten(
        run_scheduled: Callable[..., tuple], week: str | None) -> None:
    cell_namespace, warehouse, _ = run_scheduled(
        "weekly_team", **({} if week is None else {"WEEK": week}))
    first_day = cell_namespace["week_first_day"]()
    days = [(first_day + datetime.timedelta(days=n)).isoformat() for n in range(7)]
    held = {day for day in days if not team_day_on(day).empty}
    assert held and held <= set(warehouse.rows_of(f"{PROD}.team_days").dt)
    same_week = sum(team_day_on(day)["events"].sum() for day in held)
    totals = cell_namespace["results"][cell_namespace["days"][-1]]["week_totals"]
    assert totals["events"].sum() == same_week


def test_the_weekly_runs_tables_catch_up_over_a_range_of_run_days(
        run_scheduled: Callable[..., tuple]) -> None:
    cell_namespace, warehouse, _ = run_scheduled("weekly_team")
    # The Run days are 2026-09-19 to 25, and the Example database's last day is 2026-09-24.
    newest = {f"2026-09-{day}" for day in range(17, 25)}
    assert set(warehouse.rows_of(f"{PROD}.team_days").dt) == newest
    notebook = (ROOT / "example_projects" / "intermediate" / "scheduled_runs" / "weekly_team"
                / "weekly_team.ipynb")
    [loop] = [cell for cell in notebook_runner.code_cells(notebook)
              if "for day in days:" in cell]
    cell_namespace["days"] = [datetime.date(2026, 9, 13), datetime.date(2026, 9, 16)]
    notebook_runner.run_cell(loop, cell_namespace)
    saved = warehouse.rows_of(f"{PROD}.team_days")
    # Each Run day writes its own day and the 2 before it.
    assert set(saved.dt) == newest | {f"2026-09-{day}" for day in range(11, 17)}
    same_each_day(saved, team_day_on, "team")


# --- Each README, read beside its project -----------------------------------------------------


@pytest.mark.parametrize("name", SAVED)
def test_each_path_the_readme_names_is_in_the_project(name: str) -> None:
    root = ROOT / "example_projects" / name
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert f"tables/{DEV}/" in readme and f"tables/{PROD}/" in readme
    named = set(re.findall(
        r"`((?:admin|tables|building_blocks|scheduled_runs)/[\w./]*)`", readme))
    # Made as the project is used: the files a removal moves out, and each Run log.
    missing = [path for path in sorted(named) if not (root / path).exists()
               and path != "admin/removed/" and not path.endswith("run_log.csv")]
    assert named and not missing
