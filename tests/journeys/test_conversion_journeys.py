"""The end-to-end tests of a Conversion in 9: other people's scripts and workbooks converted,
created, written, compared and promoted on a warehouse that keeps each write's rows
(toolbox-9-build ticket 46).

Each journey runs the original as its owner's job does, on tools/workflow_warehouse.py's
Warehouse, then converts it and answers its Decision lines, as the user does. The rows each dev
table then holds are checked against pandas, which works them out from the Example database's
rows and never from the Hive; the compare with the original passes; and the prod copy, created
and written, holds the same rows. Later journeys take the turns a user meets on the way: a tag
answered wrong, a value only the original's program fills, and a table written again.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

import pandas as pd
import pytest
import test_convert_9 as hive_conversion
from conftest import example_rows, project_on_the_path

from formula_workbook_examples import EXAMPLES_FOLDER
from sqlglot_composer import onboarding, project_9
from workflow_warehouse import Warehouse

project = hive_conversion.project
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "workbook_text"
DYNAMIC = "SET hive.exec.dynamic.partition.mode=nonstrict;\n"
OF_THE_PROJECT = ("tables", "building_blocks")
OWNER_COLUMNS = ["job_id", "owner", "version_n", "dt"]


# --- The rows, by pandas --------------------------------------------------------------------


def runs(**column_values: object) -> pd.DataFrame:
    """ops.job_runs, only the rows whose columns hold the values given."""
    rows = example_rows("job_runs")
    for column, value in column_values.items():
        rows = rows[rows[column] == value]
    return rows


def with_teams(rows: pd.DataFrame) -> pd.DataFrame:
    """Each run beside its job's team that day."""
    return rows.merge(example_rows("job_owners")[["job_id", "team", "dt"]], on=["job_id", "dt"])


def counted(rows: pd.DataFrame, by: list[str], name: str) -> pd.DataFrame:
    """How many rows each group has, a Partition's day last, as a table keeps it."""
    found = rows.groupby(by, as_index=False).size().rename(columns={"size": name})
    if by[-1] != "dt" or by == ["dt"]:
        return found
    return found[[*by[:-1], name, "dt"]]


def fails_by_team() -> pd.DataFrame:
    return counted(with_teams(runs(status="FAILED")), ["team", "dt"], "fails")


def recent_runs() -> pd.DataFrame:
    """Each job's runs of the fortnight to the latest day, beside its team on that day."""
    owners = example_rows("job_owners")
    teams = owners[owners["dt"] == "2026-09-24"][["job_id", "team"]]
    return counted(runs().merge(teams, on="job_id"), ["job_id", "team", "dt"], "runs")


def job_teams() -> pd.DataFrame:
    owners = example_rows("job_owners")
    return owners[owners["dt"] == "2026-09-24"][["job_id", "team"]]


def team_log() -> pd.DataFrame:
    return runs().merge(job_teams(), on="job_id")[["run_id", "job_id", "dt", "team"]]


def runs_with_costs() -> pd.DataFrame:
    """Each run as the workbook of formulas shows it, its hours of run 103 typed over."""
    rows = runs()[["run_id", "job_id", "status", "duration_mins"]].copy()
    rows["hours"] = (rows["duration_mins"] / 60).where(rows["run_id"] != 103, 9)
    rows = rows.merge(example_rows("jobs")[["job_id", "job_name"]], on="job_id", how="left")
    rows["cost"] = rows["duration_mins"] * 0.5
    return rows


def successful_runs() -> pd.DataFrame:
    rows = runs(status="SUCCESS")[["run_id", "job_id", "duration_mins"]].copy()
    rows["hours"] = rows["duration_mins"] / 60
    return rows


def successful_minutes() -> pd.DataFrame:
    rows = runs(status="SUCCESS").groupby("job_id", as_index=False)["duration_mins"].sum()
    return rows.rename(columns={"duration_mins": "total_mins"})


def failed_or_successful() -> pd.DataFrame:
    return runs()[runs()["status"].isin(["FAILED", "SUCCESS"])]


def minutes_by_job() -> pd.DataFrame:
    rows = failed_or_successful().groupby("job_id", as_index=False)["duration_mins"].sum()
    return rows.rename(columns={"duration_mins": "sum_of_duration_mins"})


# --- The journey ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Original:
    """A script as its owner runs it, and each table 9 makes of it, in the order they're
    written."""

    hive: str
    # Each table's rows, worked out by pandas.
    rows: dict[str, Callable[[], pd.DataFrame]]
    # Each table's Decision lines, the answer as Python.
    answers: dict[str, dict[str, str]] = field(default_factory=dict)
    # What the owner's program puts in place of each Script tag.
    filled: dict[str, str] = field(default_factory=dict)


SCRIPTS = {
    "one table": Original(
        DYNAMIC + """CREATE TABLE mart.team_fails (team STRING, fails BIGINT)
PARTITIONED BY (dt STRING);
WITH f AS (SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED')
INSERT OVERWRITE TABLE mart.team_fails PARTITION (dt)
SELECT o.team AS team, COUNT(*) AS fails, f.dt
FROM f JOIN ops.job_owners o ON f.job_id = o.job_id AND f.dt = o.dt GROUP BY o.team, f.dt;
""", {"team_fails_mart": fails_by_team}),
    "a staging table, and one FROM with two INSERTs": Original(
        DYNAMIC + """CREATE TABLE mart.team_fails (team STRING, fails BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE mart.job_runs_counted (job_id BIGINT, runs BIGINT) PARTITIONED BY (dt STRING);
CREATE TABLE mart.job_fails_counted (job_id BIGINT, fails BIGINT) PARTITIONED BY (dt STRING);
CREATE TEMPORARY TABLE failed_runs AS
SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED';
WITH owned AS (SELECT o.job_id, o.team, o.dt FROM ops.job_owners o)
INSERT OVERWRITE TABLE mart.team_fails PARTITION (dt)
SELECT w.team AS team, COUNT(*) AS fails, f.dt
FROM failed_runs f JOIN owned w ON f.job_id = w.job_id AND f.dt = w.dt GROUP BY w.team, f.dt;
FROM ops.job_runs r
INSERT OVERWRITE TABLE mart.job_runs_counted PARTITION (dt)
SELECT r.job_id, COUNT(*) AS runs, r.dt GROUP BY r.job_id, r.dt
INSERT OVERWRITE TABLE mart.job_fails_counted PARTITION (dt)
SELECT r.job_id, COUNT(*) AS fails, r.dt WHERE r.status = 'FAILED' GROUP BY r.job_id, r.dt;
DROP TABLE IF EXISTS failed_runs;
""", {"team_fails_mart": fails_by_team,
      "job_runs_counted_mart": lambda: counted(runs(), ["job_id", "dt"], "runs"),
      "job_fails_counted_mart":
          lambda: counted(runs(status="FAILED"), ["job_id", "dt"], "fails")}),
    "a day's overwrite, and a table dropped and filled": Original(
        """CREATE TABLE mart.daily_runs (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.daily_runs PARTITION (dt = '2026-09-24')
SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r WHERE r.dt = '2026-09-24'
GROUP BY r.job_id;
DROP TABLE IF EXISTS mart.job_totals;
CREATE TABLE mart.job_totals (job_id BIGINT, runs BIGINT);
INSERT INTO TABLE mart.job_totals
SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r GROUP BY r.job_id;
""", {"daily_runs_mart":
          lambda: counted(runs(dt="2026-09-24"), ["job_id"], "runs").assign(dt="2026-09-24"),
      "job_totals_mart": lambda: counted(runs(), ["job_id"], "runs")}),
    "a day's append": Original(
        """CREATE TABLE mart.run_statuses (job_id BIGINT, status STRING)
PARTITIONED BY (dt STRING);
INSERT INTO TABLE mart.run_statuses PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.status FROM ops.job_runs r WHERE r.dt = '2026-09-24';
""", {"run_statuses_mart": lambda: runs(dt="2026-09-24")[["job_id", "status", "dt"]]}),
    "Script tags, one name with a value in each table": Original(
        DYNAMIC + """CREATE TABLE mart.daily_close (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE mart.long_runs (team STRING, runs BIGINT) PARTITIONED BY (dt STRING);
CREATE TEMPORARY TABLE lengthy AS
SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.duration_mins >= <PARM="MinMins"/>;
INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)
SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r
WHERE r.dt >= <PARM="CLOSE_DAY"/> AND r.dt <= <PARM="CLOSE_DAY"/> GROUP BY r.job_id, r.dt;
INSERT OVERWRITE TABLE mart.long_runs PARTITION (dt)
SELECT o.team AS team, COUNT(*) AS runs, l.dt
FROM lengthy l JOIN ops.job_owners o ON l.job_id = o.job_id AND l.dt = o.dt
WHERE o.team <> '<PARM="skip_team"/>' GROUP BY o.team, l.dt;
""", {"daily_close_mart": lambda: counted(runs(dt="2026-09-23"), ["job_id", "dt"], "runs"),
      "long_runs_mart": lambda: counted(
          with_teams(runs()[runs()["duration_mins"] >= 20]).query("team != 'data'"),
          ["team", "dt"], "runs")},
        answers={"daily_close_mart": {"CLOSE_DAY": '"\'2026-09-23\'"'},
                 "long_runs_mart": {"MINMINS": '"20"', "SKIP_TEAM": '"data"'}},
        filled={"CLOSE_DAY": "'2026-09-23'", "MinMins": "20", "skip_team": "data"}),
    "a tag answered with the Hivevar its script sets": Original(
        DYNAMIC + """SET hivevar:period_end=2026-09-23;
CREATE TABLE mart.daily_close (job_id BIGINT, runs BIGINT) PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)
SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r
WHERE r.dt = <PARM="PERIOD_END"/> GROUP BY r.job_id, r.dt;
""", {"daily_close_mart": lambda: counted(runs(dt="2026-09-23"), ["job_id", "dt"], "runs")},
        answers={"daily_close_mart": {"PERIOD_END": '"\'${hivevar:period_end}\'"'}},
        filled={"PERIOD_END": "'${hivevar:period_end}'"}),
    # The user's own batch (Toolbox 8.4): one Run value, read from the warehouse, fills three
    # tables, the last reading itself.
    "a Run value in three tables": Original(
        DYNAMIC + """CREATE TABLE mart.job_teams (job_id BIGINT, team STRING);
CREATE TABLE mart.recent_runs (job_id BIGINT, team STRING, runs BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE mart.team_log (run_id BIGINT, job_id BIGINT)
PARTITIONED BY (dt STRING, team STRING);
INSERT OVERWRITE TABLE mart.job_teams
SELECT o.job_id, MAX(o.team) AS team FROM ops.job_owners o WHERE o.dt = <PARM="PERIOD_END"/>
GROUP BY o.job_id;
INSERT OVERWRITE TABLE mart.recent_runs PARTITION (dt)
SELECT r.job_id, t.team, COUNT(*) AS runs, r.dt
FROM ops.job_runs r JOIN mart.job_teams t ON r.job_id = t.job_id
WHERE r.dt BETWEEN date_sub(<PARM="PERIOD_END"/>, 14) AND <PARM="PERIOD_END"/>
GROUP BY r.job_id, t.team, r.dt;
INSERT INTO TABLE mart.team_log PARTITION (dt, team)
SELECT r.run_id, r.job_id, r.dt, t.team
FROM ops.job_runs r JOIN mart.job_teams t ON r.job_id = t.job_id
WHERE r.dt >= date_sub(<PARM="PERIOD_END"/>, 7)
AND r.run_id NOT IN (SELECT l.run_id FROM mart.team_log l);
""", {"job_teams_mart": job_teams, "recent_runs_mart": recent_runs, "team_log_mart": team_log},
        answers=dict.fromkeys(("job_teams_mart", "recent_runs_mart", "team_log_mart"),
                              {"PERIOD_END": "run_value(period_end)"}),
        filled={"PERIOD_END": "'2026-09-24'"}),
    "a Partition named by a tag": Original(
        """CREATE TABLE mart.daily_counts (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.daily_counts PARTITION (dt=<PARM="RUN_DAY"/>)
SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r WHERE r.dt = <PARM="RUN_DAY"/>
GROUP BY r.job_id;
""", {"daily_counts_mart":
          lambda: counted(runs(dt="2026-09-24"), ["job_id", "dt"], "runs")},
        answers={"daily_counts_mart": {"RUN_DAY": "run_value(period_end)"}},
        filled={"RUN_DAY": "'2026-09-24'"}),
    "a query alone": Original(
        "SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r GROUP BY r.job_id;\n",
        {"report": lambda: counted(runs(), ["job_id"], "runs")}),
    "a query alone, its values from outside": Original(
        """SET hivevar:min_mins=15;
SELECT r.run_id, r.status FROM ops.job_runs r
WHERE r.dt = <PARM="RUN_DAY"/> AND r.status <> '<PARM="SKIP"/>'
AND r.duration_mins >= ${hivevar:min_mins} AND r.job_id <> <PARM="NO_JOB"/>;
""", {"report": lambda: runs(dt="2026-09-24").query(
          "status != 'FAILED' and duration_mins >= 15")[["run_id", "status"]]},
        answers={"report": {"RUN_DAY": "run_value(period_end)", "SKIP": '"FAILED"',
                            "NO_JOB": 'hivevar("NO_JOB", default="0")'}},
        filled={"RUN_DAY": "'2026-09-24'", "SKIP": "FAILED", "NO_JOB": "0"}),
    "a Final query after its staging table": Original(
        """CREATE TABLE rep.failed_runs AS
SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.status = 'FAILED';
SELECT f.job_id, COUNT(*) AS failures FROM rep.failed_runs f GROUP BY f.job_id;
DROP TABLE rep.failed_runs;
""", {"report": lambda: counted(runs(status="FAILED"), ["job_id"], "failures")}),
}

# The user's own function, as a Building block: the latest day ops.job_runs holds.
PERIOD_END = '''"""The latest day ops.job_runs holds, found each time a table is written."""

import datetime

from sqlglot_composer import latest_partition
from tables.ops.job_runs import job_runs
from journey_connection import query


def period_end() -> datetime.date:
    return latest_partition(job_runs.dt, query)
'''


@pytest.fixture
def warehouse(monkeypatch: pytest.MonkeyPatch) -> Warehouse:
    """The warehouse, which the user's own function reads through a module of theirs."""
    ops_warehouse = Warehouse(database="ops")
    connection = ModuleType("journey_connection")
    connection.__dict__["query"] = ops_warehouse.query
    monkeypatch.setitem(sys.modules, "journey_connection", connection)
    return ops_warehouse


def answer(root: Path, name: str, answers: dict[str, str]) -> None:
    """Edit each Decision line by hand, as the table's file asks, its imports above it."""
    path = root / f"tables/mart_dev/{name}.py"
    lines = path.read_text(encoding="utf-8").splitlines()
    for decision, value in answers.items():
        [place] = [number for number, line in enumerate(lines)
                   if line.startswith(f"{decision} = ")]
        lines[place] = f"{decision} = {value}"
        if "period_end" in value:
            lines.insert(place, "from building_blocks.days import period_end")
        if "hivevar(" in value:
            lines.insert(place, "from sqlglot_composer import hivevar")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (root / "building_blocks/days.py").write_text(PERIOD_END, encoding="utf-8")


def as_filled(original: Original) -> str:
    """The script as its owner's program sends it, each tag filled in."""
    hive = original.hive
    for name, value in original.filled.items():
        hive = hive.replace(f'<PARM="{name}"/>', value)
    return hive


def run_as_its_owner_does(warehouse: Warehouse, original: Original) -> None:
    for each in as_filled(original).split(";\n"):
        if each.strip() and not each.lstrip().startswith("SELECT"):  # a query's rows go nowhere
            warehouse.execute(each)


def in_order(rows: pd.DataFrame) -> list[list[object]]:
    """The rows in a fixed order, a number the same whatever its type and a gap as None."""
    def comparable_value(value: object) -> object:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return None
        return value if isinstance(value, str) else round(float(value), 9)
    return sorted(([comparable_value(value) for value in row]
                   for row in rows.to_numpy().tolist()), key=repr)


def check_rows(warehouse: Warehouse, table: str, expected: pd.DataFrame) -> None:
    rows_written = warehouse.rows_of(table)
    assert list(rows_written.columns) == list(expected.columns)
    assert len(expected) > 0
    assert in_order(rows_written) == in_order(expected)


def create_and_write(root: Path, warehouse: Warehouse, name: str) -> None:
    """Create and write one table, in a session of its own."""
    with project_on_the_path(root, OF_THE_PROJECT):
        table = project_9.Project(root).table(name)
        table.create(warehouse.execute)
        table.write(warehouse.execute)


def compare_table(root: Path, warehouse: Warehouse, name: str) -> str:
    """Compare a table with its original, and give the report written."""
    with project_on_the_path(root, OF_THE_PROJECT):
        onboarding.compare(project_9.Project(root).table(f"mart_dev.{name}"),
                           query=warehouse.query)
    return (root / f"tables/mart_dev/{name}.compare.md").read_text(encoding="utf-8")


def write_compare_and_promote(root: Path, warehouse: Warehouse,
                              rows: dict[str, Callable[[], pd.DataFrame]]) -> None:
    """Take each table from its file to rows in prod, checking them at each step."""
    for name, expected in rows.items():
        create_and_write(root, warehouse, f"mart_dev.{name}")
        check_rows(warehouse, f"mart_dev.{name}", expected())
        report = compare_table(root, warehouse, name)
        assert "Passed:" in report and "Failed" not in report, report
    for name, expected in rows.items():
        with project_on_the_path(root, OF_THE_PROJECT):
            project_9.Project(root).table(f"mart_dev.{name}").promote()
        create_and_write(root, warehouse, f"mart_prod.{name}")
        check_rows(warehouse, f"mart_prod.{name}", expected())


def convert(root: Path, warehouse: Warehouse, original: Original) -> None:
    Path("report.hql").write_text(original.hive, encoding="utf-8")
    onboarding.convert("report", file="report.hql", query=warehouse.query, database="ops")
    for name, answers in original.answers.items():
        answer(root, name, answers)


@pytest.mark.parametrize("script", list(SCRIPTS))
def test_a_script_converted_written_compared_and_promoted_holds_the_rows_pandas_gives(
        project: Path, warehouse: Warehouse, script: str) -> None:
    original = SCRIPTS[script]
    run_as_its_owner_does(warehouse, original)

    convert(project, warehouse, original)

    made = {path.stem for path in (project / "tables/mart_dev").glob("*.py")} - {"__init__"}
    assert made == set(original.rows)
    write_compare_and_promote(project, warehouse, original.rows)


@dataclass(frozen=True)
class Workbook:
    """A Formula workbook, how it is converted, and the rows of each table made of it."""

    path: Path
    rows: dict[str, Callable[[], pd.DataFrame]]
    filters: dict[str, dict[str, str]] | None = None


WORKBOOKS = {
    "formulas": Workbook(EXAMPLES_FOLDER / "01_formulas.xlsx",
                         {"job_runs_report": runs_with_costs}),
    "Power Query": Workbook(EXAMPLES_FOLDER / "03_power_query.xlsx",
                            {"ok_runs": successful_runs, "ok_by_job": successful_minutes}),
    "two PivotTables on one slicer, as saved": Workbook(
        FIXTURES / "05_pivot_slicer_two_pivots.xlsx",
        {"pivot": minutes_by_job,
         "runs_by_day": lambda: counted(failed_or_successful(), ["dt"], "count_of_run_id")}),
    "a slicer folded into the rows": Workbook(
        FIXTURES / "05_pivot_slicer_two_pivots.xlsx",
        {"pivot": lambda: runs().groupby(["job_id", "status"], as_index=False, dropna=False)
             ["duration_mins"].sum().rename(columns={"duration_mins": "sum_of_duration_mins"})},
        filters={"PivotTable1": {"status": "fold"}}),
}


@pytest.mark.parametrize("workbook", list(WORKBOOKS))
def test_a_workbook_converted_written_compared_and_promoted_holds_the_rows_pandas_gives(
        project: Path, warehouse: Warehouse, workbook: str) -> None:
    given = WORKBOOKS[workbook]
    Path("report.xlsx").write_bytes(given.path.read_bytes())

    onboarding.convert_workbook("report.xlsx", database="ops", query=warehouse.query,
                                filters=given.filters)

    write_compare_and_promote(project, warehouse, given.rows)


# --- The turns a user meets on the way -------------------------------------------------------


def test_a_tag_answered_wrong_fails_its_compare_and_passes_once_answered_again(
        project: Path, warehouse: Warehouse) -> None:
    original = SCRIPTS["Script tags, one name with a value in each table"]
    run_as_its_owner_does(warehouse, original)
    convert(project, warehouse, original)
    answer(project, "daily_close_mart", {"CLOSE_DAY": '"\'2026-09-24\'"'})
    create_and_write(project, warehouse, "mart_dev.daily_close_mart")

    report = compare_table(project, warehouse, "daily_close_mart")

    assert "Failed" in report and "Passed:" not in report
    # The original's latest day isn't the one written: the user answers its day, and writes.
    answer(project, "daily_close_mart", original.answers["daily_close_mart"])
    create_and_write(project, warehouse, "mart_dev.daily_close_mart")
    warehouse.execute("ALTER TABLE mart_dev.daily_close_mart DROP PARTITION (dt='2026-09-24')")
    assert "Passed:" in compare_table(project, warehouse, "daily_close_mart")


def test_an_original_of_another_day_fails_its_compare_and_still_promotes(
        project: Path, warehouse: Warehouse) -> None:
    original = Original("""CREATE TABLE mart.team_runs (team STRING, runs BIGINT);
INSERT OVERWRITE TABLE mart.team_runs SELECT o.team AS team, COUNT(*) AS runs
FROM ops.job_runs r JOIN ops.job_owners o ON r.job_id = o.job_id AND r.dt = o.dt
WHERE r.dt = <PARM="RUN_DAY"/> GROUP BY o.team;
""", {}, answers={"team_runs_mart": {"RUN_DAY": "run_value(period_end)"}},
        filled={"RUN_DAY": "'2026-09-23'"})
    run_as_its_owner_does(warehouse, original)
    convert(project, warehouse, original)
    create_and_write(project, warehouse, "mart_dev.team_runs_mart")

    report = compare_table(project, warehouse, "team_runs_mart")

    assert "Failed" in report and "RUN_DAY" in report
    with project_on_the_path(project, OF_THE_PROJECT):
        project_9.Project(project).table("mart_dev.team_runs_mart").promote()
    create_and_write(project, warehouse, "mart_prod.team_runs_mart")
    check_rows(warehouse, "mart_prod.team_runs_mart",
               counted(with_teams(runs(dt="2026-09-24")), ["team"], "runs"))


def test_a_hivevar_only_the_owners_program_sets_stops_the_write_and_the_compare(
        project: Path, warehouse: Warehouse) -> None:
    convert(project, warehouse, Original("""SELECT r.run_id, r.status FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status <> '${hivevar:skip}';
""", {}))
    with project_on_the_path(project, OF_THE_PROJECT):
        table = project_9.Project(project).table("mart_dev.report")
        table.create(warehouse.execute)

        with pytest.raises(ValueError, match=r"Nothing sets \$\{hivevar:skip\}"):
            table.write(warehouse.execute)

    assert warehouse.rows_of("mart_dev.report").empty
    report = compare_table(project, warehouse, "report")
    assert "Not compared: no SET line gives ${hivevar:skip}" in report
    assert "Passed:" not in report and "Failed" not in report


def test_a_days_append_answered_as_new_rows_adds_none_written_twice(
        project: Path, warehouse: Warehouse) -> None:
    original = SCRIPTS["a day's append"]
    run_as_its_owner_does(warehouse, original)
    convert(project, warehouse, original)
    # WRITE says what write() does: the user edits both, and gives the Key new rows go by.
    path = project / "tables/mart_dev/run_statuses_mart.py"
    code = path.read_text(encoding="utf-8")
    assert "INSERT_INTO(run_statuses_mart, partition=" in code
    code = code.replace("INSERT_INTO(run_statuses_mart, ",
                        "INSERT_INTO(run_statuses_mart, only_new_rows=True, ")
    code = code.replace('    partitioned_by=["dt"],',
                        '    partitioned_by=["dt"],\n    key=["job_id", "status", "dt"],')
    path.write_text(code, encoding="utf-8")
    answer(project, "run_statuses_mart", {"WRITE": '"new_rows"'})
    create_and_write(project, warehouse, "mart_dev.run_statuses_mart")
    written = len(warehouse.rows_of("mart_dev.run_statuses_mart"))

    create_and_write(project, warehouse, "mart_dev.run_statuses_mart")

    assert len(warehouse.rows_of("mart_dev.run_statuses_mart")) == written > 0


# The user's state-based script (map Q13): the new rows staged, the newest of the new and the
# held rows of each job in a view, main written from it, and both filled again from main.
NEW_AND_HELD = """(
  SELECT s.job_id, s.owner, s.version_n FROM rep.owner_staging s
  UNION ALL
  SELECT h.job_id, h.owner, h.version_n FROM rep.owner_history h WHERE h.dt = '2026-09-24') u"""
NEWEST = {
    "by ROW_NUMBER, staged by INSERT INTO": ("INTO", f"""CREATE VIEW rep.owner_snapshot AS
SELECT u.job_id, u.owner, u.version_n,
  ROW_NUMBER() OVER (PARTITION BY u.job_id ORDER BY u.version_n DESC) AS rn
FROM {NEW_AND_HELD};
INSERT OVERWRITE TABLE rep.owner_history PARTITION (dt = '2026-09-24')
SELECT n.job_id, n.owner, n.version_n FROM rep.owner_snapshot n WHERE n.rn = 1;
"""),
    "by MAX, staged by INSERT OVERWRITE": ("OVERWRITE", f"""CREATE VIEW rep.owner_snapshot AS
SELECT u.job_id, MAX(u.version_n) AS version_n FROM {NEW_AND_HELD} GROUP BY u.job_id;
INSERT OVERWRITE TABLE rep.owner_history PARTITION (dt = '2026-09-24')
SELECT u.job_id, u.owner, u.version_n FROM {NEW_AND_HELD}
JOIN rep.owner_snapshot n ON u.job_id = n.job_id AND u.version_n = n.version_n;
"""),
}
HELD = [(1, "ann", 1, "2026-09-23"), (2, "bo", 5, "2026-09-24")]
CHANGES = [(1, "cy", 2, "2026-09-24"), (2, "di", 4, "2026-09-24")]
# The next run's: job 1's newer still, job 2's a tie with the 5 held, job 3's its first.
LATER = [(1, "dee", 3, "2026-09-24"), (2, "eve", 5, "2026-09-24"), (3, "fay", 1, "2026-09-24")]


def newest_of(rows_before: list[tuple[object, ...]],
              new_rows: list[tuple[object, ...]]) -> pd.DataFrame:
    """The rows held once the day's are replaced by each job's newest of the new and the held,
    a new row before a held one of its version."""
    rows = pd.DataFrame(new_rows + rows_before, columns=OWNER_COLUMNS)
    day = rows["dt"] == "2026-09-24"
    newest = rows[day].sort_values("version_n", ascending=False, kind="stable")
    return pd.concat([rows[~day], newest.drop_duplicates("job_id")])


@pytest.mark.parametrize("shape", list(NEWEST))
def test_a_state_based_script_keeps_each_jobs_newest_row_written_once_or_twice(
        project: Path, warehouse: Warehouse, shape: str) -> None:
    load, script = NEWEST[shape]
    owners = "(job_id BIGINT, owner STRING, version_n BIGINT)"
    warehouse.execute(f"CREATE TABLE rep.owner_changes {owners} PARTITIONED BY (dt STRING);\n"
                      f"CREATE TABLE rep.owner_history {owners} PARTITIONED BY (dt STRING);\n"
                      f"CREATE TABLE rep.owner_staging {owners};\n")
    warehouse.tables["rep.owner_changes"].rows = list(CHANGES)
    warehouse.tables["rep.owner_history"].rows = list(HELD)
    original = Original(f"INSERT {load} TABLE rep.owner_staging SELECT c.job_id, c.owner, "
                        "c.version_n FROM rep.owner_changes c WHERE c.dt = '2026-09-24';\n"
                        f"{script}INSERT OVERWRITE TABLE rep.owner_staging SELECT h.job_id, "
                        "h.owner, h.version_n FROM rep.owner_history h "
                        "WHERE h.dt = '2026-09-24';\nDROP VIEW IF EXISTS rep.owner_snapshot;\n",
                        {})
    run_as_its_owner_does(warehouse, original)
    convert(project, warehouse, original)
    dev = "mart_dev.owner_history_rep"
    with project_on_the_path(project, OF_THE_PROJECT):
        project_9.Project(project).table(dev).create(warehouse.execute)
    # The user copies the rows the original held before its run, as 9 has no Seed.
    warehouse.tables[dev].rows = list(HELD)

    create_and_write(project, warehouse, dev)

    check_rows(warehouse, dev, newest_of(HELD, CHANGES))
    assert "Passed:" in compare_table(project, warehouse, "owner_history_rep")
    warehouse.tables["rep.owner_changes"].rows += LATER
    for _ in range(2):  # written twice: the second keeps what the first wrote
        create_and_write(project, warehouse, dev)
        check_rows(warehouse, dev, newest_of(HELD, LATER + CHANGES))
