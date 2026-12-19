"""A column with no name is a Decision (Toolbox 8.12, ticket 02; map Q13 and Q24).

Each column convert would name `_cN` as Hive does, a calculation with no alias, in a Staging
table or a final, is a Decision of its table in the convert notebook, `"columns": {"_c1":
"sum_duration_mins"}`, its name proposed from its expression and unique in its table. Convert
stops on it as on any open Decision; answered, the name is used everywhere convert writes the
column, and the compare pairs it with the original's `_cN` and names both. The user's case, six
Staging tables with no aliases and a final write that was refused, converts.

The journeys run the convert Workflow on the stand-in warehouse that keeps what each write
gives it (tools/workflow_warehouse.py).
"""

from __future__ import annotations

import ast
import datetime
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module
from workflow_warehouse import Warehouse

import example_database
from sqlglot_composer import project, set_admin_log, to_hive

NOW = datetime.datetime(2026, 12, 19, 9, 30, 0)
notebooks = toolbox_module("notebooks")
DEV = "mart_dev"
SETTINGS = (f'DEV = {{"database": "{DEV}", "location_root": "/data/team/dev"}}\n'
            'PROD = {"database": "mart", "location_root": "/data/team/prod"}\n')
UNNAMED = re.compile(r"\b_c\d+\b")

# The user's case (map Q3), rebuilt on the Example database: six Staging tables, each
# calculation left with no name, read by the next as Hive names it, then the final write, its
# calculations unnamed too.
SIX_STAGING = """\
CREATE TABLE IF NOT EXISTS mart.job_day_health (job_id BIGINT, team STRING, runs BIGINT,
    fails BIGINT, total_mins BIGINT, alerts BIGINT, high_alerts BIGINT);

CREATE TEMPORARY TABLE day_runs AS
SELECT r.run_id, r.job_id, r.status, r.duration_mins
FROM ops.job_runs r
WHERE r.dt = '2026-09-24';

CREATE TEMPORARY TABLE run_counts AS
SELECT d.job_id, COUNT(d.run_id), SUM(d.duration_mins)
FROM day_runs d
GROUP BY d.job_id;

CREATE TEMPORARY TABLE fail_counts AS
SELECT d.job_id, COUNT(d.run_id)
FROM day_runs d
WHERE d.status = 'FAILED'
GROUP BY d.job_id;

CREATE TEMPORARY TABLE day_alerts AS
SELECT d.job_id, a.alert_id, a.severity
FROM ops.run_alerts a
JOIN day_runs d ON a.run_id = d.run_id
WHERE a.dt = '2026-09-24';

CREATE TEMPORARY TABLE alert_counts AS
SELECT a.job_id, COUNT(a.alert_id), SUM(CASE WHEN a.severity = 'HIGH' THEN 1 ELSE 0 END)
FROM day_alerts a
GROUP BY a.job_id;

CREATE TEMPORARY TABLE job_teams AS
SELECT j.job_id, j.team
FROM ops.jobs j;

INSERT OVERWRITE TABLE mart.job_day_health
SELECT c.job_id, t.team, c._c1, COALESCE(f._c1, 0), c._c2, COALESCE(a._c1, 0),
       COALESCE(a._c2, 0)
FROM run_counts c
JOIN job_teams t ON c.job_id = t.job_id
LEFT JOIN fail_counts f ON c.job_id = f.job_id
LEFT JOIN alert_counts a ON c.job_id = a.job_id;
"""
# The same rows, every column named, as the original table holds them once the user's Hive
# ran: Hive fills mart.job_day_health by position, so the names change nothing in it.
SIX_STAGING_RAN = """\
CREATE TABLE IF NOT EXISTS mart.job_day_health (job_id BIGINT, team STRING, runs BIGINT,
    fails BIGINT, total_mins BIGINT, alerts BIGINT, high_alerts BIGINT);
INSERT OVERWRITE TABLE mart.job_day_health
SELECT c.job_id AS job_id, t.team AS team, c.runs AS runs, COALESCE(f.fails, 0) AS fails,
       c.total_mins AS total_mins, COALESCE(a.alerts, 0) AS alerts,
       COALESCE(a.high_alerts, 0) AS high_alerts
FROM (SELECT r.job_id AS job_id, COUNT(r.run_id) AS runs, SUM(r.duration_mins) AS total_mins
      FROM ops.job_runs r WHERE r.dt = '2026-09-24' GROUP BY r.job_id) c
JOIN (SELECT j.job_id AS job_id, j.team AS team FROM ops.jobs j) t ON c.job_id = t.job_id
LEFT JOIN (SELECT r.job_id AS job_id, COUNT(r.run_id) AS fails FROM ops.job_runs r
           WHERE r.dt = '2026-09-24' AND r.status = 'FAILED' GROUP BY r.job_id) f
  ON c.job_id = f.job_id
LEFT JOIN (SELECT r.job_id AS job_id, COUNT(a.alert_id) AS alerts,
                  SUM(CASE WHEN a.severity = 'HIGH' THEN 1 ELSE 0 END) AS high_alerts
           FROM ops.run_alerts a JOIN ops.job_runs r ON a.run_id = r.run_id
           WHERE a.dt = '2026-09-24' AND r.dt = '2026-09-24' GROUP BY r.job_id) a
  ON c.job_id = a.job_id
"""
HEALTH = f"{DEV}.job_day_health_mart"

# A query alone, two calculations with no name: _c1 and _c2, as Hive names them.
MINS = """\
SELECT r.job_id, SUM(r.duration_mins), COUNT(r.run_id)
FROM ops.job_runs r
WHERE r.dt = '2026-09-24'
GROUP BY r.job_id;
"""
MINS_TABLE = f"{DEV}.mins"


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, DEV and PROD filled in, the time pinned, the Admin log unmoved, left
    off Python's path afterwards with its modules."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    monkeypatch.setattr(sys, "path", list(sys.path))
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    (tmp_path / "admin" / "databases.py").write_text(SETTINGS, encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


@pytest.fixture
def warehouse() -> Warehouse:
    return Warehouse(database="ops")


def type_into(root: Path, line: str, value: object) -> None:
    """Type a value into the convert notebook's names or decisions cell, in place of `line`,
    and save it, as the user does."""
    path = root / "admin" / "workflows" / "convert" / "convert.ipynb"
    for number, (_, text) in enumerate(notebooks.read_cells(path), 1):
        if line in text:
            notebooks.write_cell_text(path, number, text.replace(
                line, f"{line.split(' = ')[0]} = {value!r}", 1))
            return
    raise AssertionError(f"no cell of {path.name} holds {line}")


def decisions_cell(root: Path) -> str:
    path = root / "admin" / "workflows" / "convert" / "convert.ipynb"
    return next(line for _, text in notebooks.read_cells(path)
                for line in text.splitlines() if line.startswith("DECISIONS = "))


def run_convert(warehouse: Warehouse) -> str:
    return repr(project.run_workflow("convert", query=warehouse.query,
                                     execute=warehouse.execute))


def pasted(report: str) -> dict[str, dict[str, object]]:
    """The DECISIONS = {...} a report gives to paste, as Python."""
    found = re.search(r"^DECISIONS = (\{.*?^\})", report, re.MULTILINE | re.DOTALL)
    assert found, report
    return ast.literal_eval(found.group(1))


def convert(root: Path, name: str, hive: str) -> str:
    (root / f"{name}.hql").write_text(hive, encoding="utf-8")
    return repr(project.convert(name, files=[f"{name}.hql"], query=example_database.query,
                                database="ops"))


def written_text(root: Path) -> dict[str, str]:
    """Every file convert wrote of a table, by its path: its Table folder and Table
    reference."""
    paths = [*(root / "tables").rglob("*"), *(root / "references").glob("*.py")]
    return {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
            for path in paths if path.is_file() and path.suffix in (".ipynb", ".py", ".md")}


# --- The user's case -------------------------------------------------------------------------


def test_the_users_six_staging_tables_stop_on_their_columns_and_convert_once_answered(
        started: Path, warehouse: Warehouse) -> None:
    warehouse.execute(SIX_STAGING_RAN)
    type_into(started, "NAME = ''", "health")
    type_into(started, "HIVE = None", SIX_STAGING)
    # Its Key and kind answered first: the stop is on its columns alone.
    type_into(started, "DECISIONS = {}", {HEALTH: {"key": None, "kind": "proposed"}})
    stopped = run_convert(warehouse)
    assert "2. Answer each table's open Decisions in the decisions cell. It is a decision" \
        in stopped
    assert "4. Create each table in dev" not in stopped
    proposed = pasted(stopped)[HEALTH]["columns"]
    assert isinstance(proposed, dict) and proposed
    # Each _cN has a name proposed, none of them _cN.
    assert all(isinstance(name, str) and name and not UNNAMED.fullmatch(name)
               for name in proposed.values()), proposed
    # The final's, as Hive fills mart.job_day_health by position, are its columns.
    assert {"runs", "fails", "total_mins", "alerts", "high_alerts"} <= set(proposed.values())
    assert not (started / "admin" / "workflows" / "convert" / "finished" / "health").exists()

    # Answered with the proposals, as pasted.
    type_into(started, decisions_cell(started),
              {HEALTH: {"key": None, "kind": "proposed", "columns": proposed}})
    done = run_convert(warehouse)
    assert "convert, health: every step is done." in done
    assert f"{HEALTH}: passed" in done
    assert HEALTH in warehouse.tables
    # The name is used everywhere convert wrote the column.
    left = {path: sorted(set(UNNAMED.findall(text)))
            for path, text in written_text(started).items()
            if UNNAMED.search(text) and "compare" not in path}
    assert not left, "\n".join(left.values())


# --- The Decision ----------------------------------------------------------------------------


def test_each_unnamed_column_is_proposed_a_name_from_its_function_and_column(
        started: Path) -> None:
    report = convert(started, "mins", MINS)
    assert pasted(report)[MINS_TABLE]["columns"] == {"_c1": "sum_duration_mins",
                                                    "_c2": "count_run_id"}


def test_an_unnamed_column_is_an_open_decision_check_names(started: Path) -> None:
    convert(started, "mins", MINS)
    checked = repr(project.check())
    assert f"{MINS_TABLE}: columns" in checked
    assert "_c1" in checked and "sum_duration_mins" in checked


def test_a_proposal_is_unique_in_its_table(started: Path) -> None:
    report = convert(started, "taken", "SELECT r.job_id, SUM(r.duration_mins) AS "
                     "sum_duration_mins, SUM(r.duration_mins)\nFROM ops.job_runs r\n"
                     "WHERE r.dt = '2026-09-24'\nGROUP BY r.job_id;\n")
    proposed = pasted(report)[f"{DEV}.taken"]["columns"]
    assert set(proposed) == {"_c2"}
    assert proposed["_c2"] not in ("job_id", "sum_duration_mins")
    assert not UNNAMED.fullmatch(proposed["_c2"])


def test_a_table_whose_columns_are_all_named_has_no_columns_decision(started: Path) -> None:
    report = convert(started, "named", "SELECT r.job_id, SUM(r.duration_mins) AS total_mins\n"
                     "FROM ops.job_runs r\nWHERE r.dt = '2026-09-24'\nGROUP BY r.job_id;\n")
    assert "columns" not in pasted(report).get(f"{DEV}.named", {})
    assert f"{DEV}.named: columns" not in repr(project.check())


def test_an_answered_name_is_written_in_its_statement_and_table_reference(
        started: Path) -> None:
    convert(started, "mins", MINS)
    report = repr(project.write_decisions(
        {MINS_TABLE: {"columns": {"_c1": "total_mins", "_c2": "runs"}}},
        tables=project.batch_tables("mins"), query=example_database.query))
    assert f"{MINS_TABLE}: columns" not in repr(project.check()), report
    hive = to_hive(project.load(MINS_TABLE).preview())
    assert "total_mins" in hive and "runs" in hive and not UNNAMED.search(hive)
    reference = (started / "references" / "mart_dev__mins.py").read_text(encoding="utf-8")
    assert '"total_mins"' in reference and '"runs"' in reference
    left = {path for path, text in written_text(started).items() if UNNAMED.search(text)}
    assert left == set()


def test_an_answered_name_that_another_column_has_is_refused(started: Path) -> None:
    convert(started, "mins", MINS)
    with pytest.raises(ValueError, match=r"job_id"):
        project.write_decisions({MINS_TABLE: {"columns": {"_c1": "job_id"}}},
                                tables=project.batch_tables("mins"),
                                query=example_database.query)


def test_an_answer_naming_a_column_that_isnt_unnamed_is_refused(started: Path) -> None:
    convert(started, "mins", MINS)
    with pytest.raises(ValueError, match=r"_c7"):
        project.write_decisions({MINS_TABLE: {"columns": {"_c7": "total_mins"}}},
                                tables=project.batch_tables("mins"),
                                query=example_database.query)


# --- The compare -----------------------------------------------------------------------------


def test_a_renamed_columns_compare_pairs_it_with_the_originals_and_names_both(
        started: Path, warehouse: Warehouse) -> None:
    type_into(started, "NAME = ''", "mins")
    type_into(started, "HIVE = None", MINS)
    type_into(started, "DECISIONS = {}", {MINS_TABLE: {
        "key": None, "kind": "proposed", "columns": {"_c1": "total_mins", "_c2": "runs"}}})
    done = run_convert(warehouse)
    assert f"{MINS_TABLE}: passed" in done, done
    compare = next((started / "tables").rglob("compare.md")).read_text(encoding="utf-8")
    for renamed, original in (("total_mins", "_c1"), ("runs", "_c2")):
        assert re.search(rf"\b{renamed}\b.*\b{original}\b|\b{original}\b.*\b{renamed}\b",
                         compare), compare


# --- A reader in another table ---------------------------------------------------------------

# A Saved table with a calculation left with no name, and a second table of the same batch
# reading it as Hive names it, _c1.
READ_BY_ANOTHER = """\
CREATE TABLE mart.run_counts AS
SELECT r.job_id, COUNT(r.run_id)
FROM ops.job_runs r
WHERE r.dt = '2026-09-24'
GROUP BY r.job_id;

CREATE TABLE mart.busy_jobs AS
SELECT c.job_id, c._c1
FROM mart.run_counts c
WHERE c._c1 > 1;
"""


def test_an_answered_name_is_written_into_each_table_of_its_batch_reading_it(
        started: Path) -> None:
    report = convert(started, "busy", READ_BY_ANOTHER)
    assert pasted(report)[f"{DEV}.run_counts_mart"]["columns"] == {"_c1": "count_run_id"}
    project.write_decisions({f"{DEV}.run_counts_mart": {"columns": {"_c1": "runs"}}},
                            tables=project.batch_tables("busy"), query=example_database.query)
    hive = to_hive(project.load(f"{DEV}.busy_jobs_mart").preview())
    assert "runs" in hive and not UNNAMED.search(hive), hive
    left = {path: text for path, text in written_text(started).items() if UNNAMED.search(text)}
    assert not left, "\n".join(left.values())
