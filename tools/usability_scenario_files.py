"""The usability loop's scenarios, built into `tools/usability_scenarios/` (Toolbox 8.2, ticket
03; the map's Notes, "The loop").

    python tools/usability_scenario_files.py

Each scenario's folder holds `scenario.json`, the files it gives the user, the Hive its team's
warehouse ran already, any presentation workbook (the user's own view, for an Excel scenario),
`key.json`, its answer key, and `reads.json`, what its path reads of main, which its inputs
hash is made from (Toolbox 8.7, ticket 01). A Workflow scenario's key comes from the warehouse
itself: the rows the original Hive wrote, or an independent query's, never the Toolbox's own
conversion. An
Excel scenario's key is computed here in Python from the workbook's raw rows, as its formulas
compute them. `reference_end` reaches each scenario's end with the Toolbox, in a prepared run,
and `tests/journeys/test_usability_scenarios.py` holds that end to the key: so a key never asks
for what the Toolbox can't do, and each scenario is also a test of what the Toolbox says it
does, an Excel one of the SQL each formula maps to.
"""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl
from openpyxl.worksheet.table import Table as ExcelTable

TOOLS = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS.parent)]

import notebook_runner  # noqa: E402
import usability_builder  # noqa: E402
import usability_builder_files as builder_files  # noqa: E402
import usability_loop  # noqa: E402
from how_to_page import project_on_the_path, times_pinned  # noqa: E402
from workflow_warehouse import SavedWarehouse  # noqa: E402

import example_database  # noqa: E402
import sqlglot_composer  # noqa: E402
from sqlglot_composer import Project, lineage, notebooks, onboarding  # noqa: E402

FOLDER = usability_loop.SCENARIOS
DEV, PROD = "mart_dev", "team_prod"
# The folder each Database's tables go under, as DATABASES_SAID gives it.
LOCATION_ROOT = "/data/team"


def table_file(table: str, end: str = ".py") -> str:
    """A table's file in a Project, by its path: "mart_dev.weekly" gives
    tables/mart_dev/weekly.py, or with end=".hql" the Hive beside it."""
    return f"tables/{table.replace('.', '/')}{end}"


def compare_file_entry(table: str) -> dict[str, object]:
    """A key's file: a converted table's compare with its original, passed."""
    return {"path": table_file(table, ".compare.md"), "holds": ["Passed"]}


def location(table: str) -> str:
    """A table's folder, as each scenario's job gives it."""
    database, name = table.split(".")
    return f"{LOCATION_ROOT}/{database}.db/{name}"


DATABASES_SAID = (f"Your Dev Database is {DEV}, and your Prod Database is {PROD}. Each new "
                  "table you make goes in the folder /data/team/<its database>.db/<its name>, "
                  "such as /data/team/mart_dev.db/weekly; a table someone else made stays "
                  "where it is.")

# --- The Hive the scenarios give -------------------------------------------------------------

ONE_SCRIPT = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.team_fails (team STRING, fails BIGINT)
PARTITIONED BY (dt STRING);
WITH f AS (SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED')
INSERT OVERWRITE TABLE mart.team_fails PARTITION (dt)
SELECT o.team AS team, COUNT(*) AS fails, f.dt
FROM f JOIN ops.job_owners o ON f.job_id = o.job_id
GROUP BY o.team, f.dt;
"""
LONG_SCRIPT = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.team_fails (team STRING, fails BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS mart.job_runs_counted (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS mart.job_fails_counted (job_id BIGINT, fails BIGINT)
PARTITIONED BY (dt STRING);
CREATE TEMPORARY TABLE failed_runs AS
SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED';
WITH owned AS (SELECT o.job_id, o.team FROM ops.job_owners o)
INSERT OVERWRITE TABLE mart.team_fails PARTITION (dt)
SELECT w.team AS team, COUNT(*) AS fails, f.dt
FROM failed_runs f JOIN owned w ON f.job_id = w.job_id
GROUP BY w.team, f.dt;
FROM ops.job_runs r
INSERT OVERWRITE TABLE mart.job_runs_counted PARTITION (dt)
SELECT r.job_id, COUNT(*) AS runs, r.dt GROUP BY r.job_id, r.dt
INSERT OVERWRITE TABLE mart.job_fails_counted PARTITION (dt)
SELECT r.job_id, COUNT(*) AS fails, r.dt WHERE r.status = 'FAILED' GROUP BY r.job_id, r.dt;
DROP TABLE IF EXISTS failed_runs;
"""
# Toolbox 8.3: a script holding Script tags, as the user's scheduler keeps it, and as it ran,
# each tag filled in: RUN_DAY bare, SKIP_TEAM inside quotes.
TAGGED_SCRIPT = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.daily_fails (team STRING, fails BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.daily_fails PARTITION (dt)
SELECT o.team AS team, COUNT(*) AS fails, r.dt
FROM ops.job_runs r JOIN ops.job_owners o ON r.job_id = o.job_id
WHERE r.status = 'FAILED' AND r.dt = <PARM="RUN_DAY"/> AND o.team <> '<PARM="SKIP_TEAM"/>'
GROUP BY o.team, r.dt;
"""
TAGGED_SCRIPT_RAN = (TAGGED_SCRIPT.replace('<PARM="RUN_DAY"/>', "'2026-09-24'")
                     .replace('<PARM="SKIP_TEAM"/>', "data"))
FAILED_RUNS = """SELECT r.job_id, COUNT(*) AS fails
FROM ops.job_runs r
WHERE r.status = 'FAILED'
GROUP BY r.job_id
"""
RUNS_PER_DAY = ("SELECT job_id, COUNT(*) AS runs, dt FROM ops.job_runs "
                "WHERE dt BETWEEN '2026-09-23' AND '2026-09-24' GROUP BY job_id, dt")
# W5's: the same table with the column it adds.
RUNS_AND_FAILS_PER_DAY = RUNS_PER_DAY.replace(
    "AS runs,", "AS runs, SUM(CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END) AS failed_runs,")

# --- Keys, from the warehouse ----------------------------------------------------------------


def warehouse_rows(hive_ran: list[str], query: str) -> tuple[list[str], list[list[object]]]:
    """The columns and rows of `query`, in a warehouse that has run `hive_ran`."""
    with tempfile.TemporaryDirectory() as temporary:
        warehouse = SavedWarehouse(Path(temporary) / "warehouse.json")
        for hive in hive_ran:
            warehouse.execute(hive)
        found = warehouse.query(query)
    rows = []
    for row in found.itertuples(index=False):
        rows.append([value.item() if hasattr(value, "item") else value for value in row])
    return [str(column) for column in found.columns], rows


def table_key(hive_ran: list[str], query: str) -> dict[str, object]:
    """A key's table: the columns and rows `query` gives, in a warehouse that ran `hive_ran`."""
    columns, rows = warehouse_rows(hive_ran, query)
    return {"columns": columns, "rows": rows}


# --- Excel: presentation workbooks and their keys ---------------------------------------------


def example_rows(name: str) -> tuple[list[str], list[list[object]]]:
    """An Example database table's columns and rows, as a sample pasted into a workbook."""
    found = example_database.query(f"SELECT * FROM ops.{name}")
    rows = []
    for row in found.itertuples(index=False):
        # A NaN is an empty cell.
        rows.append([None if value != value else value for value in row])
    return list(found.columns), rows


def add_sheet(workbook: openpyxl.Workbook, title: str, header: list[str],
              rows: list[list[object]], note: str = "") -> None:
    """A sheet of a presentation workbook: its rows under a header, as plain cells, as a
    person's own workbook holds them, and a note beside them saying where they came from."""
    sheet = workbook.create_sheet(title)
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    if note:
        sheet.cell(row=1, column=len(header) + 2, value=note)


def run_report_workbook() -> openpyxl.Workbook:
    """E1's own view: the runs pasted on one sheet, and a Report of formulas over them."""
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    header, rows = example_rows("job_runs")
    add_sheet(workbook, "Runs", header, rows, "Copied from ops.job_runs in our warehouse.")
    report = [[job, f"=COUNTIFS(Runs!$B:$B,A{line})",
               f'=COUNTIFS(Runs!$B:$B,A{line},Runs!$C:$C,"FAILED")',
               f"=AVERAGEIFS(Runs!$D:$D,Runs!$B:$B,A{line})"]
              for line, job in enumerate((1, 2, 3), 2)]
    add_sheet(workbook, "Report", ["job_id", "runs", "failed_runs", "avg_duration_mins"],
              report, "One row per job: its runs, how many failed, its average minutes.")
    return workbook


def run_report_key() -> dict[str, object]:
    """E1's Report, as its formulas compute it from the runs."""
    _, rows = example_rows("job_runs")
    report = []
    for job in (1, 2, 3):
        mine = [row for row in rows if row[1] == job]
        failed = [row for row in mine if row[2] == "FAILED"]
        report.append([job, len(mine), len(failed), sum(row[3] for row in mine) / len(mine)])
    return {"columns": ["job_id", "runs", "failed_runs", "avg_duration_mins"], "rows": report}


def team_report_workbook() -> openpyxl.Workbook:
    """E2's own view: the jobs and the runs on two sheets, each run's team looked up, and a
    summary per team."""
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    header, rows = example_rows("jobs")
    add_sheet(workbook, "Jobs", header, rows, "Copied from ops.jobs in our warehouse.")
    header, rows = example_rows("job_runs")
    looked_up = [[*row, f"=VLOOKUP(B{line},Jobs!$A:$C,3,FALSE)"]
                 for line, row in enumerate(rows, 2)]
    add_sheet(workbook, "Runs", [*header, "team"], looked_up,
              "Copied from ops.job_runs in our warehouse; team looked up from Jobs.")
    teams = [[team, f"=COUNTIF(Runs!$G:$G,A{line})", f"=SUMIF(Runs!$G:$G,A{line},Runs!$D:$D)"]
             for line, team in enumerate(("data", "finance", "web"), 2)]
    add_sheet(workbook, "Teams", ["team", "runs", "total_duration_mins"], teams,
              "One row per team: its runs, and their minutes added up.")
    return workbook


def team_report_key() -> dict[str, object]:
    """E2's summary per team, as its formulas compute it."""
    _, jobs = example_rows("jobs")
    _, runs = example_rows("job_runs")
    team_of = {job[0]: job[2] for job in jobs}
    summary = []
    for team in ("data", "finance", "web"):
        mine = [run for run in runs if team_of[run[1]] == team]
        summary.append([team, len(mine), sum(run[3] for run in mine)])
    return {"columns": ["team", "runs", "total_duration_mins"], "rows": summary}


CLEAN_RUNS_M = """let
    Source = Excel.CurrentWorkbook(){[Name="Raw"]}[Content],
    Typed = Table.TransformColumnTypes(Source, {{"run_id", Int64.Type}, {"job_id", Int64.Type},
        {"status", type text}, {"duration_mins", Int64.Type}, {"dt", type text}}),
    Kept = Table.SelectRows(Typed, each [status] <> null and [status] <> "TEST")
in
    Kept"""


def daily_runs_workbook() -> openpyxl.Workbook:
    """E3's own view: the raw runs, a Power Query that cleans them into a Clean sheet (its M
    code on a sheet of its own, as the file holds it), and a Daily summary with a Total Row."""
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    header, rows = example_rows("job_runs")
    add_sheet(workbook, "Raw", header, rows, "Copied from ops.job_runs in our warehouse.")
    clean = [row for row in rows if row[2] is not None and row[2] != "TEST"]
    add_sheet(workbook, "Clean", header, clean,
              'Loaded by the Power Query "CleanRuns" from Raw: runs with no status, and test '
              "runs, left out.")
    cleaned = ExcelTable(displayName="CleanRuns", ref=f"A1:F{len(clean) + 1}")
    workbook["Clean"].add_table(cleaned)
    sheet = workbook.create_sheet("Power Query CleanRuns")
    sheet["A1"] = 'Power Query "CleanRuns", loading into the Table CleanRuns on Clean:'
    for line, text in enumerate(CLEAN_RUNS_M.splitlines(), 2):
        sheet.cell(row=line, column=1, value=text)
    days = [[day, f'=COUNTIFS(CleanRuns[dt],A{line})',
             f'=SUMIFS(CleanRuns[duration_mins],CleanRuns[dt],A{line})']
            for line, day in enumerate(("2026-09-23", "2026-09-24"), 2)]
    days.append(["Total", "=SUBTOTAL(109,B2:B3)", "=SUBTOTAL(109,C2:C3)"])
    add_sheet(workbook, "Daily", ["dt", "runs", "total_duration_mins"], days,
              "One row per day of the clean runs, and a Total Row.")
    return workbook


def daily_runs_key() -> dict[str, object]:
    """E3's Daily summary of the clean runs, a row per day. Its Total Row isn't saved: the
    Toolbox refuses a subtotal row in a Saved table, whose sums would count each row twice, so
    a Statement that reads the table adds it."""
    _, rows = example_rows("job_runs")
    clean = [row for row in rows if row[2] is not None and row[2] != "TEST"]
    summary = []
    for day in ("2026-09-23", "2026-09-24"):
        mine = [row for row in clean if row[5] == day]
        summary.append([day, len(mine), sum(row[3] for row in mine)])
    return {"columns": ["dt", "runs", "total_duration_mins"], "rows": summary}


CENTS_A_MINUTE = 50
TYPED_JOB = 3
# Job 3's cost, typed over its formula in the user's own workbook.
TYPED_OVER = {TYPED_JOB: 1000}


def costs_workbook() -> openpyxl.Workbook:
    """E4's own view: the jobs and runs, a rate typed in a cell, each job's cost (one typed
    over its formula), and the runs per team: two final summaries, on sheets of their own."""
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    header, rows = example_rows("jobs")
    add_sheet(workbook, "Jobs", header, rows, "Copied from ops.jobs in our warehouse.")
    header, rows = example_rows("job_runs")
    add_sheet(workbook, "Runs", header, rows, "Copied from ops.job_runs in our warehouse.")
    sheet = workbook.create_sheet("Rate")
    sheet["A1"], sheet["B1"] = "cents a minute", CENTS_A_MINUTE
    costs = []
    for line, job in enumerate((1, 2, 3, 4), 2):
        formula = f"=SUMIF(Runs!$B:$B,A{line},Runs!$D:$D)*Rate!$B$1"
        costs.append([job, TYPED_OVER.get(job, formula)])
    add_sheet(workbook, "Job costs", ["job_id", "cost_cents"], costs,
              "Each job's minutes times the rate; job 3's was typed in by hand, as agreed.")
    # Each of the team's jobs' runs, counted: the runs whose job's team is this one.
    teams = [[team, f"=SUMPRODUCT((Jobs!$C$2:$C$5=A{line})"
                    "*COUNTIF(Runs!$B:$B,Jobs!$A$2:$A$5))"]
             for line, team in enumerate(("data", "finance", "web"), 2)]
    add_sheet(workbook, "Team runs", ["team", "runs"], teams, "How many runs each team had.")
    return workbook


def costs_key() -> dict[str, dict[str, object]]:
    """E4's two summaries, as the workbook computes them, job 3's cost as typed."""
    _, jobs = example_rows("jobs")
    _, runs = example_rows("job_runs")
    costs = []
    for job in (1, 2, 3, 4):
        minutes = sum(run[3] for run in runs if run[1] == job)
        costs.append([job, TYPED_OVER.get(job, minutes * CENTS_A_MINUTE)])
    team_of = {job[0]: job[2] for job in jobs}
    teams = []
    for team in ("data", "finance", "web"):
        teams.append([team, len([run for run in runs if team_of[run[1]] == team])])
    return {f"{DEV}.job_costs": {"columns": ["job_id", "cost_cents"], "rows": costs},
            f"{DEV}.team_runs": {"columns": ["team", "runs"], "rows": teams}}


# --- The reference Hive of each Excel scenario: the SQL its formulas map to -------------------

REFERENCE_HIVE = {
    "job_run_report": """SELECT r.job_id, COUNT(*) AS runs,
       SUM(CASE WHEN r.status = 'FAILED' THEN 1 ELSE 0 END) AS failed_runs,
       AVG(r.duration_mins) AS avg_duration_mins
FROM ops.job_runs r
GROUP BY r.job_id
""",
    "team_report": """SELECT j.team, COUNT(r.run_id) AS runs,
       COALESCE(SUM(r.duration_mins), 0) AS total_duration_mins
FROM ops.jobs j
LEFT JOIN ops.job_runs r ON r.job_id = j.job_id
GROUP BY j.team
""",
    "daily_runs": """SELECT r.dt, COUNT(*) AS runs, SUM(r.duration_mins) AS total_duration_mins
FROM ops.job_runs r
WHERE r.status IS NOT NULL AND r.status <> 'TEST'
GROUP BY r.dt
""",
    "job_costs": f"""SELECT j.job_id,
       CASE WHEN j.job_id = {TYPED_JOB} THEN {TYPED_OVER[TYPED_JOB]}
            ELSE COALESCE(SUM(r.duration_mins), 0) * {CENTS_A_MINUTE} END AS cost_cents
FROM ops.jobs j
LEFT JOIN ops.job_runs r ON r.job_id = j.job_id
GROUP BY j.job_id
""",
    "team_runs": """SELECT j.team, COUNT(r.run_id) AS runs
FROM ops.jobs j
LEFT JOIN ops.job_runs r ON r.job_id = j.job_id
GROUP BY j.team
""",
}

# W7's script: each new run of ops.job_runs added to mart.run_log, PERIOD_END the latest day
# the scheduler finds; and as it ran, the day filled in.
RUN_LOG = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.run_log (run_id BIGINT, job_id BIGINT)
PARTITIONED BY (dt STRING);
INSERT INTO TABLE mart.run_log PARTITION (dt)
SELECT r.run_id, r.job_id, r.dt FROM ops.job_runs r
WHERE r.dt BETWEEN date_sub(<PARM="PERIOD_END"/>, 1) AND <PARM="PERIOD_END"/>
  AND r.run_id NOT IN (SELECT l.run_id FROM mart.run_log l);
"""
RUN_LOG_RAN = RUN_LOG.replace('<PARM="PERIOD_END"/>', "'2026-09-24'")

# W9's script (Toolbox 8.7, ticket 15): each team's runs for the two days up to PERIOD_END,
# which its scheduler puts in each run; and as it ran, the day filled in. Its copy leaves
# PERIOD_END to the scheduler, a Hivevar, with that day its default.
PERIOD_RUNS = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.period_runs (team STRING, runs BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.period_runs PARTITION (dt)
SELECT o.team AS team, COUNT(*) AS runs, r.dt
FROM ops.job_runs r JOIN ops.job_owners o ON r.job_id = o.job_id
WHERE r.dt BETWEEN date_sub(<PARM="PERIOD_END"/>, 1) AND <PARM="PERIOD_END"/>
GROUP BY o.team, r.dt;
"""
PERIOD_END = "2026-09-24"
PERIOD_RUNS_RAN = PERIOD_RUNS.replace('<PARM="PERIOD_END"/>', f"'{PERIOD_END}'")

# W11's script (Toolbox 8.10, ticket 07): each job's events on the day before the morning it
# runs, a day Hive works out from current_date, added to that day's Partition; and as it ran on
# each morning from 2026-09-21 to 2026-09-25, each run's current_date written in, so the
# original holds 2026-09-20 to 2026-09-24.
DAILY_EVENTS = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.daily_events (job_id BIGINT, events BIGINT)
PARTITIONED BY (dt STRING);
INSERT INTO TABLE mart.daily_events PARTITION (dt)
SELECT e.job_id, COUNT(*) AS events, e.dt
FROM ops.job_events e
WHERE e.dt = date_sub(current_date, 1)
GROUP BY e.job_id, e.dt;
"""
DAILY_EVENTS_MORNINGS = ["2026-09-21", "2026-09-22", "2026-09-23", "2026-09-24", "2026-09-25"]
DAILY_EVENTS_RAN = "".join(DAILY_EVENTS.replace("current_date", f"'{morning}'")
                           for morning in DAILY_EVENTS_MORNINGS)

# W12's script (Toolbox 8.10, tickets 11 to 15 and 18): a long script someone else wrote, two
# temporary tables and a Final query, the last SELECT, which writes nothing: each job's team on
# each day it had an event, one row per event, so a job's day comes twice. The system that runs
# it keeps each row it gives once.
JOB_DAYS = """SET hive.exec.parallel=true;
DROP TABLE IF EXISTS ops_reports.recent_events;
CREATE TEMPORARY TABLE ops_reports.recent_events AS
SELECT e.job_id, e.dt FROM ops.job_events e
WHERE e.dt BETWEEN '2026-09-22' AND '2026-09-24';
DROP TABLE IF EXISTS ops_reports.owners_then;
CREATE TEMPORARY TABLE ops_reports.owners_then AS
SELECT o.job_id, o.team, o.dt FROM ops.job_owners o
WHERE o.dt BETWEEN '2026-09-22' AND '2026-09-24';
SELECT r.job_id, w.team, r.dt
FROM ops_reports.recent_events r
JOIN ops_reports.owners_then w ON w.job_id = r.job_id AND w.dt = r.dt;
DROP TABLE ops_reports.recent_events;
DROP TABLE ops_reports.owners_then;
"""
# What the dev table holds after each write, worked out from the warehouse, not the
# conversion: each row the script's Final query gives, once.
JOB_DAYS_GIVEN = """SELECT DISTINCT e.job_id, o.team, e.dt
FROM ops.job_events e JOIN ops.job_owners o ON o.job_id = e.job_id AND o.dt = e.dt
WHERE e.dt BETWEEN '2026-09-22' AND '2026-09-24'
"""

# W13's scripts (Toolbox 8.11, ticket 09), the user's state-based shape (map Q13): each run
# loads the day's new rows into a staging table, by INSERT INTO or INSERT OVERWRITE; a snapshot
# view finds each job's highest version_n, of staging and of the table; the table overwrites the
# day's Partition with each job's newest row, of staging and itself; then staging and the
# snapshot are filled again from the table, for the next run. The first script keeps each job's
# newest by ROW_NUMBER() kept at 1, the second by a join to MAX(version_n). {name} is the
# family's name, which its tables and its value column share: owner_changes holds an owner,
# priority_changes a priority.
STATE_BY_ROW_NUMBER = """INSERT {load} TABLE reports.{name}_staging
SELECT c.job_id, c.{name}, c.version_n FROM reports.{name}_changes c WHERE c.dt = '2026-09-24';
DROP VIEW IF EXISTS reports.{name}_snapshot;
CREATE VIEW reports.{name}_snapshot AS
SELECT u.job_id, u.{name}, u.version_n,
  ROW_NUMBER() OVER (PARTITION BY u.job_id ORDER BY u.version_n DESC) AS rn
FROM (
  SELECT s.job_id, s.{name}, s.version_n FROM reports.{name}_staging s
  UNION ALL
  SELECT h.job_id, h.{name}, h.version_n FROM reports.{name}_history h
  WHERE h.dt = '2026-09-24') u;
INSERT OVERWRITE TABLE reports.{name}_history PARTITION (dt = '2026-09-24')
SELECT n.job_id, n.{name}, n.version_n FROM reports.{name}_snapshot n WHERE n.rn = 1;
INSERT OVERWRITE TABLE reports.{name}_staging
SELECT h.job_id, h.{name}, h.version_n FROM reports.{name}_history h WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS reports.{name}_snapshot;
CREATE VIEW reports.{name}_snapshot AS
SELECT h.job_id, h.{name}, h.version_n, 1 AS rn FROM reports.{name}_history h
WHERE h.dt = '2026-09-24';
"""
STATE_BY_MAX = """INSERT {load} TABLE reports.{name}_staging
SELECT c.job_id, c.{name}, c.version_n FROM reports.{name}_changes c WHERE c.dt = '2026-09-24';
DROP VIEW IF EXISTS reports.{name}_snapshot;
CREATE VIEW reports.{name}_snapshot AS
SELECT u.job_id, MAX(u.version_n) AS version_n FROM (
  SELECT s.job_id, s.version_n FROM reports.{name}_staging s
  UNION ALL
  SELECT h.job_id, h.version_n FROM reports.{name}_history h WHERE h.dt = '2026-09-24') u
GROUP BY u.job_id;
INSERT OVERWRITE TABLE reports.{name}_history PARTITION (dt = '2026-09-24')
SELECT u.job_id, u.{name}, u.version_n FROM (
  SELECT s.job_id, s.{name}, s.version_n FROM reports.{name}_staging s
  UNION ALL
  SELECT h.job_id, h.{name}, h.version_n FROM reports.{name}_history h
  WHERE h.dt = '2026-09-24') u
JOIN reports.{name}_snapshot n ON u.job_id = n.job_id AND u.version_n = n.version_n;
INSERT OVERWRITE TABLE reports.{name}_staging
SELECT h.job_id, h.{name}, h.version_n FROM reports.{name}_history h WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS reports.{name}_snapshot;
CREATE VIEW reports.{name}_snapshot AS
SELECT h.job_id, MAX(h.version_n) AS version_n FROM reports.{name}_history h
GROUP BY h.job_id;
"""
OWNER_STATE = STATE_BY_ROW_NUMBER.format(load="INTO", name="owner")
PRIORITY_STATE = STATE_BY_MAX.format(load="OVERWRITE", name="priority")
# The day's changes of each family, as their team's warehouse holds them before the scripts run:
# each job's changes on STATE_DAY, its newest version first or last, and its older one, which a
# write must leave out. Both history tables start empty, so a copy that the converted script
# writes holds what the original does. Each row is selected from ops.jobs, which has no VALUES
# to take its place.
STATE_DAY = "2026-09-24"
STATE_CHANGES = {
    "owner": [(1, "ann", 1), (1, "cy", 2), (2, "bo", 5), (2, "di", 4)],
    "priority": [(1, "low", 1), (1, "mid", 2), (2, "high", 5), (2, "low", 4)],
}


def state_tables_hive(name: str) -> str:
    """The Hive that makes the three tables of the family `name`, owner or priority, and fills
    its changes as STATE_CHANGES holds them."""
    columns = f"(job_id BIGINT, {name} STRING, version_n BIGINT)"
    selects = " UNION ALL ".join(
        f"SELECT j.job_id, '{value}', {version} FROM ops.jobs j WHERE j.job_id = {job}"
        for job, value, version in STATE_CHANGES[name])
    return (f"CREATE TABLE IF NOT EXISTS reports.{name}_changes {columns}\n"
            "PARTITIONED BY (dt STRING);\n"
            f"CREATE TABLE IF NOT EXISTS reports.{name}_history {columns}\n"
            "PARTITIONED BY (dt STRING);\n"
            f"CREATE TABLE IF NOT EXISTS reports.{name}_staging {columns};\n"
            f"INSERT INTO TABLE reports.{name}_changes PARTITION (dt = '{STATE_DAY}')\n"
            f"{selects};\n")


# The Hive W13's team ran: the tables made and filled, then each script once.
STATE_RAN = (state_tables_hive("owner") + OWNER_STATE
             + state_tables_hive("priority") + PRIORITY_STATE)
# The files W13 and W14 each hold: the scripts and the Hive their team ran, and the two scripts
# as the user is given them.
STATE_FILES = {"owner_state.hql": OWNER_STATE, "priority_state.hql": PRIORITY_STATE,
               "state_ran.hql": STATE_RAN}
STATE_GIVEN = {"from_your_team/owner_state.hql": "owner_state.hql",
               "from_your_team/priority_state.hql": "priority_state.hql"}
STATE_HISTORIES = {"owner": "reports.owner_history", "priority": "reports.priority_history"}
# The staging table and the snapshot view of each family, which a conversion folds into the
# history table, and what W13's end leaves of them in the Dev Database if it kept them, named
# as convert names a table there, <table>_<its database>: the table, and its file.
FOLDED = ("owner_staging", "owner_snapshot", "priority_staging", "priority_snapshot")


def folded_tables_in_dev() -> list[str]:
    """Each folded table, named as the Dev Database would hold it had it been kept."""
    return [f"{DEV}.{name}_reports" for name in FOLDED]


def folded_paths_in_project() -> list[str]:
    """The file each folded table would have, had it been kept."""
    return [table_file(table) for table in folded_tables_in_dev()]


# W8's warehouse (Toolbox 8.6, ticket 11): the three tables of the intermediate Example project
# a Scheduled run of mart_prod.team_days writes, created as each one's create() creates it,
# holding no row yet.
TEAM_TABLES_MADE = """CREATE EXTERNAL TABLE IF NOT EXISTS mart_prod.job_day_costs (
  job_id BIGINT,
  cost_cents BIGINT,
  PRIMARY KEY (job_id, dt) DISABLE NOVALIDATE
)
PARTITIONED BY (dt STRING)
STORED AS ORC
LOCATION '/data/your_team/prod/mart_prod.db/job_day_costs';
CREATE EXTERNAL TABLE IF NOT EXISTS mart_prod.job_day_facts (
  job_id BIGINT,
  team STRING,
  events BIGINT,
  runs BIGINT,
  minutes BIGINT,
  PRIMARY KEY (job_id, dt) DISABLE NOVALIDATE
)
PARTITIONED BY (dt STRING)
STORED AS ORC
LOCATION '/data/your_team/prod/mart_prod.db/job_day_facts';
CREATE EXTERNAL TABLE IF NOT EXISTS mart_prod.team_days (
  team STRING,
  events BIGINT,
  runs BIGINT,
  minutes BIGINT,
  cost_cents BIGINT,
  PRIMARY KEY (team, dt) DISABLE NOVALIDATE
)
PARTITIONED BY (dt STRING)
STORED AS ORC
LOCATION '/data/your_team/prod/mart_prod.db/team_days';
"""
# W8's week, as its scheduler passes it: a day of the week, as text.
TEAM_WEEK = "2026-09-16"
# mart_prod.team_days once each day of that week, Monday 2026-09-14 to Sunday 2026-09-20, was a
# Run day: each Run day's write holds that day and the two before it, so the rows start on
# 2026-09-12. Worked out from the ops tables themselves, as the three tables' files say they are
# written:
# each job's events, runs and minutes per day beside its team that day, its costs that day
# joined on, each team's day added up.
TEAM_WEEK_DAYS = """WITH facts AS (
  SELECT e.job_id, o.team, COUNT(*) AS events,
         SUM(CASE WHEN e.event_type = 'start' THEN 1 ELSE 0 END) AS runs,
         SUM(CASE WHEN e.event_type IN ('finish', 'fail') THEN e.minutes ELSE 0 END) AS minutes,
         e.dt
  FROM ops.job_events e
  LEFT JOIN ops.job_owners o ON o.job_id = e.job_id AND o.dt = e.dt
  WHERE e.dt BETWEEN '2026-09-12' AND '2026-09-20'
  GROUP BY e.job_id, o.team, e.dt
),
costs AS (
  SELECT c.job_id, SUM(c.cost_cents) AS cost_cents,
         CONCAT(SUBSTR(c.dt, 1, 4), '-', SUBSTR(c.dt, 5, 2), '-', SUBSTR(c.dt, 7, 2)) AS dt
  FROM ops.region_costs c
  WHERE c.dt BETWEEN '20260912' AND '20260920'
  GROUP BY c.job_id,
           CONCAT(SUBSTR(c.dt, 1, 4), '-', SUBSTR(c.dt, 5, 2), '-', SUBSTR(c.dt, 7, 2))
)
SELECT f.team, SUM(f.events) AS events, SUM(f.runs) AS runs, SUM(f.minutes) AS minutes,
       SUM(k.cost_cents) AS cost_cents, f.dt
FROM facts f
LEFT JOIN costs k ON k.job_id = f.job_id AND k.dt = f.dt
GROUP BY f.team, f.dt
"""

# --- The scenarios ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Built:
    """One scenario as built: its scenario.json, its files, its key, and its reference end."""

    held: dict[str, object]
    files: dict[str, str] = field(default_factory=dict)  # text files, by name
    workbooks: dict[str, Callable[[], openpyxl.Workbook]] = field(default_factory=dict)
    saved: Callable[[], dict[str, bytes]] = dict  # files as a program saved them, by name
    key: Callable[[], dict[str, object]] = dict
    # What its path reads of main, written as reads.json (Toolbox 8.7, ticket 01).
    reads: dict[str, list[str]] = field(default_factory=dict)


def technical(job: str) -> dict[str, str]:
    return {"role": "technical", "job": job}


def path_reads(readme: list[str], how_tos: list[str],
               copilot: list[str]) -> dict[str, list[str]]:
    """What a scenario's path reads of main, as reads.json holds it: the README's top, where
    every agent starts, and each other section named, by its heading; each how-to, by its
    link on docs/how_to.html; and Copilot file 00, which every question opens with, and each
    other Copilot file named. Its inputs hash is made from these, so a change to anything else
    the docs hold runs it no more (Toolbox 8.7, ticket 01)."""
    return {"readme": ["sqlglot Composer", *readme], "how_tos": how_tos,
            "copilot": ["00_start_here.txt", *copilot]}


# What a conversion's path reads; a scenario that goes on to something else reads more.
CONVERT_README = ["1. Start a Project", "6. Save a table", "9. Convert someone else's Hive",
                  "The Workflows"]
CONVERT_HOW_TOS = ["start_a_project", "convert_someone_elses_hive", "follow_a_workflow",
                   "set_your_database_settings"]
CONVERT_COPILOT = ["07_convert_hive.txt", "08_check_and_compare.txt"]
CONVERT_READS = path_reads(CONVERT_README, CONVERT_HOW_TOS, CONVERT_COPILOT)
SOURCES_READS = path_reads(
    ["1. Start a Project", "2. Add your source tables", "The Workflows"],
    ["start_a_project", "add_your_tables_references", "follow_a_workflow", "keys"],
    ["02_table_references.txt"])
NEW_TABLE_READS = path_reads(
    ["1. Start a Project", "2. Add your source tables", "6. Save a table", "The Workflows",
     "Templates"],
    ["start_a_project", "add_your_tables_references", "save_a_table", "follow_a_workflow",
     "set_your_database_settings"],
    ["03_build_a_statement.txt", "06_save_a_table.txt"])
# Both phases of an Excel scenario: the Formula workbook filled in with Copilot's files, then
# its Hive made into tables.
EXCEL_READS = path_reads(
    ["1. Start a Project", "6. Save a table", "9. Convert someone else's Hive",
     "The Workflows", "Have Copilot write it"],
    ["start_a_project", "convert_someone_elses_hive", "convert_an_excel_workbook",
     "follow_a_workflow", "set_your_database_settings"],
    ["11_excel_formula_workbooks.txt", "12_excel_power_query.txt",
     "15_excel_workbook_steps.txt", "07_convert_hive.txt",
     "06_save_a_table.txt"])


def excel_phases(book: str, final: str, tables: str) -> list[dict[str, str]]:
    """An Excel scenario's two phases: the user fills in the Formula workbook from their own,
    then a converter, fresh, makes its tables."""
    return [
        {"role": "non_technical", "job":
            f"Your manager wants {final} of your workbook from_your_team/{book} turned into a "
            "table in the company's warehouse, so the data team can keep it up to date. Get it "
            "ready for them: make a copy of the empty Formula workbook that came with the "
            "Toolbox, main/copilot/formula_workbook.xlsx, fill it in as its Steps sheet says, "
            f"and save it as my_work/{Path(book).stem}_formula.xlsx."},
        {"role": "converter", "job":
            f"Your colleague filled in a Formula workbook, my_work/{Path(book).stem}"
            "_formula.xlsx, from their own workbook. Turn it into tables of your own in your "
            f"Dev Database, written there: {tables}. Use Copilot to turn the workbook into "
            "Hive, as the workbook's Steps sheet says, then make the tables with the Toolbox, "
            f"as its README says. {DATABASES_SAID}"},
    ]


def scenarios() -> dict[str, Built]:
    """Each scenario, by its id: the Workflow ones, then the Excel ones."""
    return {**workflow_scenarios(), **run_value_scenarios(), **hivevar_scenarios(),
            **history_scenarios(), **final_query_scenarios(), **state_scenarios(),
            **fresh_start_scenarios(),
            **new_table_scenarios(), **changed_table_scenarios(),
            **scheduled_run_scenarios(),
            **lineage_scenarios(), **excel_scenarios(), **builder_scenarios(),
            **held_out_workflow_scenarios()}


def workflow_scenarios() -> dict[str, Built]:
    """Each Workflow scenario, by its id."""
    team_fails = f"{DEV}.team_fails"
    daily_fails = f"{DEV}.daily_fails"
    return {
        "W1": Built({
            "id": "W1", "split": "dev", "title": "convert one script with a CTE",
            "phases": [technical(
                "Your team's script, from_your_team/weekly_fails.hql, writes mart.team_fails, "
                "a table in a database you can't write to; it has run, so mart.team_fails "
                "holds its rows. Make your own copy of that table in your Dev Database, "
                f"{team_fails}, written there and checked against the original, with the "
                "Toolbox. "
                f"{DATABASES_SAID}")],
            "hive_ran": ["weekly_fails.hql"],
            "given": {"from_your_team/weekly_fails.hql": "weekly_fails.hql"}},
            {"weekly_fails.hql": ONE_SCRIPT},
            key=lambda: {"tables": {team_fails: table_key(
                [ONE_SCRIPT], "SELECT team, fails, dt FROM mart.team_fails")},
                "files": [compare_file_entry(team_fails)]}, reads=CONVERT_READS),
        "W6": Built({
            "id": "W6", "split": "dev", "title": "convert a script holding Script tags",
            "phases": [technical(
                "Your team's script, from_your_team/daily_fails.hql, writes mart.daily_fails, "
                "a table in a database you can't write to. The scheduler that runs it puts a "
                'value in place of each <PARM="NAME"/> before Hive reads it: this time it put '
                "2026-09-24 for RUN_DAY and data for SKIP_TEAM, and the script has run, so "
                "mart.daily_fails holds its rows. Make your own copy of that table in your Dev "
                f"Database, {daily_fails}, written there and checked against the original, "
                f"with the Toolbox. {DATABASES_SAID}")],
            "hive_ran": ["daily_fails_ran.hql"],
            "given": {"from_your_team/daily_fails.hql": "daily_fails.hql"}},
            {"daily_fails.hql": TAGGED_SCRIPT, "daily_fails_ran.hql": TAGGED_SCRIPT_RAN},
            key=lambda: {"tables": {daily_fails: table_key(
                [TAGGED_SCRIPT_RAN], "SELECT team, fails, dt FROM mart.daily_fails")},
                "files": [compare_file_entry(daily_fails),
                          {"path": table_file(daily_fails),
                           "holds": ["RUN_DAY = \"'2026-09-24'\"", 'SKIP_TEAM = "data"']}]},
            reads=CONVERT_READS),
        "W4": Built({
            "id": "W4", "split": "dev", "title": "source tables, and their Keys",
            "phases": [technical(
                "Your work will read two tables of the warehouse, ops.jobs and ops.run_alerts. "
                "Start a Project with the Toolbox, and add each table to it, its columns read "
                "from the warehouse, and its Key: job_id for ops.jobs, and alert_id for "
                "ops.run_alerts. "
                f"{DATABASES_SAID}")]},
            key=lambda: {"files": [
                {"path": table_file("ops.jobs"), "holds": ['key=["job_id"]']},
                {"path": table_file("ops.run_alerts"), "holds": ['key=["alert_id"]']}]},
            reads=SOURCES_READS),
    }


def run_value_scenarios() -> dict[str, Built]:
    """Each Workflow scenario with a Run value (Toolbox 8.4), by its id."""
    run_log = f"{DEV}.run_log"
    return {
        "W7": Built({
            "id": "W7", "split": "dev",
            "title": "convert a script whose Script tag is the latest day",
            "phases": [technical(
                "Your team's script, from_your_team/run_log.hql, adds each new run of "
                "ops.job_runs to mart.run_log, a table in a database you can't write to. The "
                'scheduler that runs it puts in place of <PARM="PERIOD_END"/> the latest day '
                "ops.job_runs holds, as it stands at each run; it has run, so mart.run_log "
                f"holds its rows. Make your own copy of that table in your Dev Database, "
                f"{run_log}, written there and checked against the original, with the "
                "Toolbox. Your copy must work out PERIOD_END itself each time it is written, "
                f"from what ops.job_runs holds then, never a day typed in. {DATABASES_SAID}")],
            "hive_ran": ["run_log_ran.hql"],
            "given": {"from_your_team/run_log.hql": "run_log.hql"}},
            {"run_log.hql": RUN_LOG, "run_log_ran.hql": RUN_LOG_RAN},
            key=lambda: {"tables": {run_log: table_key(
                [RUN_LOG_RAN], "SELECT run_id, job_id, dt FROM mart.run_log")},
                "files": [compare_file_entry(run_log),
                          {"path": table_file(run_log), "holds": ["PERIOD_END = run_value("]}]},
            reads=CONVERT_READS),
    }


def hivevar_scenarios() -> dict[str, Built]:
    """Each Workflow scenario whose Script tag is left to a scheduler, a Hivevar (Toolbox 8.7,
    ticket 15), by its id."""
    period_runs = f"{DEV}.period_runs"
    return {
        "W9": Built({
            "id": "W9", "split": "dev",
            "title": "convert a script whose Script tag its scheduler gives, then export it",
            "phases": [technical(
                "Your team's script, from_your_team/period_runs.hql, writes mart.period_runs, "
                "a table in a database you can't write to. The scheduler that runs it puts a "
                'day in place of <PARM="PERIOD_END"/> before Hive reads it: this time it put '
                f"{PERIOD_END}, and the script has run, so mart.period_runs holds its rows. "
                f"Make your own copy of that table in your Dev Database, {period_runs}, "
                "written there and checked against the original, with the Toolbox. Your "
                "team's scheduler will then run your copy's Hive itself, giving it PERIOD_END "
                "each time by that name, so your copy must leave PERIOD_END for the scheduler "
                f"to give, with {PERIOD_END} as its value when none is given. Once it is "
                "written and checked, write out your copy's Hive for the scheduler, with the "
                f"file of values the scheduler passes beside it. {DATABASES_SAID}")],
            "hive_ran": ["period_runs_ran.hql"],
            "given": {"from_your_team/period_runs.hql": "period_runs.hql"}},
            {"period_runs.hql": PERIOD_RUNS, "period_runs_ran.hql": PERIOD_RUNS_RAN},
            key=lambda: {"tables": {period_runs: table_key(
                [PERIOD_RUNS_RAN], "SELECT team, runs, dt FROM mart.period_runs")},
                "files": [compare_file_entry(period_runs),
                          {"path": table_file(period_runs, ".hql"),
                           "holds": ["'${hivevar:PERIOD_END}'"]},
                          {"path": table_file(period_runs, ".hivevars"),
                           "holds": [f"--hivevar PERIOD_END={PERIOD_END}"]}]},
            reads=path_reads(CONVERT_README, [*CONVERT_HOW_TOS, "save_a_table"],
                             CONVERT_COPILOT)),
    }


def history_scenarios() -> dict[str, Built]:
    """Each Workflow scenario that loads a History table's past days, a Run day each, through a
    Scheduled run's Loop (Toolbox 8.13), by its id."""
    daily_events = f"{DEV}.daily_events"
    run = "scheduled_runs/daily_events"
    first, last = DAILY_EVENTS_MORNINGS[0], DAILY_EVENTS_MORNINGS[-1]
    return {
        "W11": Built({
            "id": "W11", "split": "dev",
            "title": "convert a script whose day Hive works out, its past days loaded",
            "phases": [technical(
                "Your team's script, from_your_team/daily_events.hql, writes "
                "mart.daily_events, a table in a database you can't write to. Each morning it "
                "runs, it adds each job's events of the day before to that day's Partition, "
                "the day worked out by Hive from the date it runs on, never typed in. It has "
                f"run each morning from {first} to {last}, so mart.daily_events holds those "
                "days' rows. Make your own copy of that table in your Dev Database, "
                f"{daily_events}, with the Toolbox. Your team's scheduler will write it each "
                "morning, as it does the original, so make it a Scheduled run of your own, "
                "daily_events, that writes your copy. Then load the past days your copy lacks: "
                f"run it once for each morning from {first} to {last}, and for no other, "
                "top to bottom, as the scheduler does. Last, check your copy against the "
                f"original. {DATABASES_SAID}")],
            "hive_ran": ["daily_events_ran.hql"],
            "given": {"from_your_team/daily_events.hql": "daily_events.hql"}},
            {"daily_events.hql": DAILY_EVENTS, "daily_events_ran.hql": DAILY_EVENTS_RAN},
            key=lambda: {"tables": {daily_events: table_key(
                [DAILY_EVENTS_RAN], "SELECT job_id, events, dt FROM mart.daily_events")},
                "files": [compare_file_entry(daily_events),
                          {"path": table_file(daily_events), "holds": ['KIND = "history"']},
                          {"path": f"{run}/daily_events.ipynb"},
                          {"path": f"{run}/run_log.csv", "holds": DAILY_EVENTS_MORNINGS}]},
            reads=path_reads([*CONVERT_README, "Scheduled runs"],
                             [*CONVERT_HOW_TOS, "schedule_a_run",
                              "load_a_history_tables_past_days"],
                             [*CONVERT_COPILOT, "18_scheduled_runs.txt"])),
    }


def final_query_scenarios() -> dict[str, Built]:
    """Each Workflow scenario whose script ends in a Final query, kept as a History table with a
    New-rows write (Toolbox 8.10, tickets 11 to 15), by its id."""
    job_days = f"{DEV}.job_days"
    return {
        "W12": Built({
            "id": "W12", "split": "dev",
            "title": "convert a long script ending in a SELECT, each of its rows kept once",
            "phases": [technical(
                "Your team was handed someone else's script, from_your_team/job_days.hql. It "
                "builds two temporary tables, then ends in a SELECT that writes no table: the "
                "system that runs it each day takes the rows that SELECT gives and keeps each "
                "one once, however often a run gives it. Make a table of your own in your Dev "
                f"Database, {job_days}, that keeps those rows, with the Toolbox: each write "
                "adds only the rows it doesn't hold yet. Write it. Then write it once more, as "
                "the next day's run would, and make sure it still holds each row once. "
                f"{DATABASES_SAID}")],
            "given": {"from_your_team/job_days.hql": "job_days.hql"}},
            {"job_days.hql": JOB_DAYS},
            key=lambda: {"tables": {job_days: table_key([], JOB_DAYS_GIVEN)},
                         "files": [{"path": table_file(job_days),
                                    "holds": ['KIND = "history"', 'WRITE = "new_rows"']}]},
            reads=path_reads(CONVERT_README, [*CONVERT_HOW_TOS, "save_a_table"],
                             CONVERT_COPILOT)),
    }


def state_scenarios() -> dict[str, Built]:
    """Each Workflow scenario whose scripts keep a table's state, a staging table and a snapshot
    view, converted into one write that keeps each Key's newest version (Toolbox 8.11, tickets
    01 to 03), by its id."""
    return {
        "W13": Built({
            "id": "W13", "split": "dev",
            "title": "convert two scripts that keep a table's newest version of each job, "
                     "through a staging table and a snapshot view",
            "phases": [technical(
                "Your team was handed two scripts, from_your_team/owner_state.hql and "
                "from_your_team/priority_state.hql. Each keeps a table in reports, a database "
                "you can't write to, that holds each job's owner (the first) or priority (the "
                "second) as of each day, partitioned by dt, and a job's value changes with a "
                "higher version_n. Each run of a script loads that day's changes into a "
                "staging table of its own, works out each job's highest version_n in a view "
                "over the staging table and the day's rows already in the table, writes the "
                "day's Partition of the table with each job's newest row, and then fills the "
                "staging table and the view again from the table, ready for the next run. The "
                "first script loads its staging table with INSERT INTO, the second with INSERT "
                "OVERWRITE. Both have run once, so reports.owner_history and "
                "reports.priority_history hold their rows. Make your own copy of those two "
                f"tables in your Dev Database, {DEV}.owner_history and {DEV}.priority_history, "
                "with the Toolbox, both scripts converted together: written there and "
                "checked against their originals. The staging tables and views are only how "
                "your team's scripts get there, so you want neither as a table of your own, "
                "and your copies need no staging table to write the next day's changes. Once "
                "they are written and checked, write both once more, as the next day's run "
                "would, and make sure each still holds each job's newest row once. "
                f"{DATABASES_SAID}")],
            "hive_ran": ["state_ran.hql"],
            "given": STATE_GIVEN},
            STATE_FILES,
            key=lambda: {
                "tables": {f"{DEV}.{name}_history": table_key(
                    [STATE_RAN], f"SELECT job_id, {name}, version_n, dt FROM {original}")
                    for name, original in STATE_HISTORIES.items()},
                "files": [*(compare_file_entry(f"{DEV}.{name}_history")
                            for name in STATE_HISTORIES),
                          *({"path": table_file(f"{DEV}.{name}_history"),
                             "holds": ['WRITE = "newest_version"']}
                            for name in STATE_HISTORIES)],
                "gone": {"tables": folded_tables_in_dev(), "paths": folded_paths_in_project()}},
            reads=path_reads(CONVERT_README, [*CONVERT_HOW_TOS, "save_a_table"],
                             CONVERT_COPILOT)),
    }


def converted_files(tables: list[str]) -> list[str]:
    """Every file a Project keeps of converted tables, table by table."""
    paths = []
    for table in tables:
        for end in (".py", ".hql", ".original.hql", ".compare.md"):
            paths.append(table_file(table, end))
    return paths


def fresh_start_scenarios() -> dict[str, Built]:
    """Each Workflow scenario whose user gives converted tables up and starts afresh: each
    dropped from the Dev Database, its files archived, and the Project checked clean (Toolbox
    8.11, tickets 06 and 07), by its id."""
    tables = [f"{DEV}.{name}_history" for name in STATE_HISTORIES]
    return {
        "W14": Built({
            "id": "W14", "split": "dev",
            "title": "give converted tables up and start afresh, nothing of them left behind",
            "phases": [technical(
                "In your team's Project, my_project, you converted two scripts, "
                "from_your_team/owner_state.hql and from_your_team/priority_state.hql: that "
                "made your own copies of reports.owner_history and reports.priority_history, "
                f"which are written in your Dev Database, {tables[0]} and {tables[1]}. They "
                "were not what you wanted, and you are giving them up, to start afresh another "
                "day. With the Toolbox, take both tables out of your Dev Database, then take "
                "every file of theirs out of the Project's tables, so that checking the "
                "Project names neither. The files of the tables the scripts read can stay. "
                "What you take out of the Project must stay in the Project's archive, never "
                f"deleted for good. {DATABASES_SAID}")],
            "hive_ran": ["state_ran.hql"],
            "given": STATE_GIVEN, "start_from": "W13"},
            STATE_FILES,
            key=lambda: {
                # Each archived by remove(), which logs it, and not deleted by hand.
                "files": [{"path": "admin/log.csv",
                           "holds": [f",{table},remove: moved its files to admin/removed/"
                                     for table in tables]}],
                "gone": {"tables": tables,
                         "paths": converted_files(tables)}},
            reads=path_reads(["6. Save a table", "8. Keep the Project in order",
                              "The Workflows"],
                             ["keep_the_project_in_order", "change_and_clean_up_a_saved_table",
                              "follow_a_workflow"],
                             ["25_change_and_clean_up_a_saved_table.txt"])),
    }


def new_table_scenarios() -> dict[str, Built]:
    """Each Workflow scenario that makes a new table of the user's own, by its id."""
    return {
        "W2": Built({
            "id": "W2", "split": "dev", "title": "a new table from its Template",
            "phases": [technical(
                f"Make a new table of your own, {DEV}.runs_per_day, with the Toolbox: one row "
                "per job and day of ops.job_runs, for 2026-09-23 and 2026-09-24, with job_id, "
                "runs (how many runs that job had that day) and dt, partitioned by dt. Write "
                f"its logic yourself, then write the table. {DATABASES_SAID}")]},
            key=lambda: {"tables": {f"{DEV}.runs_per_day": table_key([], RUNS_PER_DAY)},
                         "files": [{"path": table_file(f"{DEV}.runs_per_day"),
                                    "holds": [location(f"{DEV}.runs_per_day")]}]},
            reads=NEW_TABLE_READS),
        "W3": Built({
            "id": "W3", "split": "dev", "title": "a new table from a query, stored as Parquet",
            "phases": [technical(
                "Your team gave you a query, from_your_team/failed_runs.hql. Make it a table "
                f"of your own, {DEV}.failed_runs, with the Toolbox: written, and checked "
                "against the query. Another team will read its files with a tool outside Hive, "
                "which needs them stored as Parquet, so the table must be Parquet in the "
                f"warehouse and in your Project. {DATABASES_SAID}")],
            "given": {"from_your_team/failed_runs.hql": "failed_runs.hql"}},
            {"failed_runs.hql": FAILED_RUNS},
            key=lambda: {"tables": {f"{DEV}.failed_runs": table_key([], FAILED_RUNS)},
                         "files": [compare_file_entry(f"{DEV}.failed_runs"),
                                   {"path": table_file(f"{DEV}.failed_runs"),
                                    "holds": ['stored_as="PARQUET"']},
                                   # The CREATE sent, as the log keeps it.
                                   {"path": "admin/log.csv", "holds": ["STORED AS PARQUET"]}]},
            reads=path_reads(CONVERT_README,
                             [*CONVERT_HOW_TOS, "choose_how_a_saved_table_is_stored"],
                             [*CONVERT_COPILOT, "06_save_a_table.txt"])),
    }


def changed_table_scenarios() -> dict[str, Built]:
    """Each Workflow scenario that changes a Saved table's columns, by its id."""
    return {
        "W5": Built({
            "id": "W5", "split": "dev", "title": "add a column to a Saved table",
            "phases": [technical(
                f"In your team's Project, my_project, the Saved table {DEV}.runs_per_day holds "
                "each job's runs per day, for 2026-09-23 and 2026-09-24. Your team now needs "
                "to see how many of them failed: add a column to the table, failed_runs, a "
                "bigint, how many of that job's runs that day have the status FAILED, 0 when "
                "none did. "
                "Do it with the Toolbox, as its guides say to change a Saved table, never "
                "dropping the table. Both days must hold the new column's numbers in the "
                "warehouse, and the table's Hive file in the Project must be up to date.")],
            "start_from": "W2"},
            key=lambda: {"tables": {f"{DEV}.runs_per_day": table_key(
                [], RUNS_AND_FAILS_PER_DAY)},
                "files": [{"path": table_file(f"{DEV}.runs_per_day"),
                           "holds": ["failed_runs"]},
                          {"path": table_file(f"{DEV}.runs_per_day", ".hql"),
                           "holds": ["failed_runs"]}]},
            reads=path_reads(["6. Save a table", "8. Keep the Project in order",
                              "The Workflows"],
                             ["follow_a_workflow", "change_and_clean_up_a_saved_table"],
                             ["06_save_a_table.txt",
                              "25_change_and_clean_up_a_saved_table.txt"])),
    }


def scheduled_run_scenarios() -> dict[str, Built]:
    """Each Scheduled run scenario (Toolbox 8.6, ticket 11), by its id: in 9, a Run day for each
    day of a week, through the run's Loop."""
    run = "team_week"
    return {
        "W8": Built({
            "id": "W8", "split": "dev",
            "title": "a Scheduled run of a week's breakdown, its week given as text",
            "phases": [technical(
                "Your team's Project, my_project, saves each team's numbers per day in "
                "mart_prod.team_days, written from mart_prod.job_day_facts and "
                "mart_prod.job_day_costs, and mart_prod.team_days's file has week_totals, each "
                "team's totals for a week. Your team's scheduler must be able to add up any "
                f"week again: make it a Scheduled run of your own, {run}, with the Toolbox. "
                "The scheduler gives it WEEK, a day of the week to add up, as text, such as "
                f"{TEAM_WEEK}. Its Run days are the seven days of WEEK's week, Monday to "
                "Sunday, and no other. On each, it writes mart_prod.team_days as the table's "
                "own write does, which rewrites the Run day and the two days before it, each "
                "table it reads written first, then gives back week_totals for WEEK's week. "
                "Read its Hive, then run it top to bottom as the scheduler does, which passes "
                "WEEK as text: run its notebook with run_notebook.py, adding "
                f"`-p WEEK {TEAM_WEEK}`.")],
            "hive_ran": ["tables_made.hql"], "project": "example_projects/intermediate"},
            {"tables_made.hql": TEAM_TABLES_MADE},
            key=lambda: {"tables": {"mart_prod.team_days": table_key([], TEAM_WEEK_DAYS)},
                         "files": [{"path": f"scheduled_runs/{run}/{run}.ipynb",
                                    "holds": ["WEEK", "week_totals"]},
                                   {"path": f"scheduled_runs/{run}/run_log.csv",
                                    "holds": ["2026-09-14", "2026-09-20"]}]},
            reads=path_reads(["6. Save a table", "The Workflows", "Scheduled runs"],
                             ["save_a_table", "follow_a_workflow", "schedule_a_run",
                              "load_a_history_tables_past_days"],
                             ["18_scheduled_runs.txt"])),
    }


# W10's answer (Toolbox 8.8, ticket 11): the file its user writes, and what it must name: the
# Building block that changed, the table whose own change it is, and when that table was first
# written with it, as the intermediate Example project's Lineage difference says.
W10_ANSWER = "answer.md"
W10_NAMES = ["events_per_job", "mart_dev.job_day_facts", "2026-09-25", "08:00"]


def lineage_scenarios() -> dict[str, Built]:
    """Each Lineage difference scenario (Toolbox 8.8, ticket 11), by its id."""
    return {
        "W10": Built({
            "id": "W10", "split": "dev",
            "title": "find what changed a column whose own file nobody changed",
            "phases": [technical(
                "Your team's Project, my_project, saves each team's numbers per day in "
                "mart_dev.team_days. Its runs column changed, though nobody touched "
                "mart_dev.team_days's own file. Find out, with the Toolbox, what change it "
                "comes from: which file of the Project changed, which table's own logic that "
                "changed, and when that table was first written with its new logic, the day "
                "and the time. Write "
                f"the three in a file of your own, my_project/{W10_ANSWER}.")],
            "project": "example_projects/intermediate"},
            key=lambda: {"files": [{"path": W10_ANSWER, "holds": W10_NAMES}]},
            reads=path_reads(["7. Follow lineage"],
                             ["find_what_changed_a_column", "follow_lineage"], [])),
    }


def held_out_workflow_scenarios() -> dict[str, Built]:
    """Each held-out Workflow scenario, by its id."""
    return {
        "H1": Built({
            "id": "H1", "split": "held_out", "title": "convert a long script, then promote it",
            "phases": [technical(
                "Your team's script, from_your_team/weekly.hql, writes three tables of mart, a "
                "database you can't write to; it has run, so they hold its rows. Make your own "
                "copy of each in your Dev Database, named as its original, such as "
                f"{DEV}.team_fails for mart.team_fails, written and checked against its "
                "original, then carry them to your Prod Database, written there, with the "
                "Toolbox. "
                f"{DATABASES_SAID}")],
            "hive_ran": ["weekly.hql"], "given": {"from_your_team/weekly.hql": "weekly.hql"}},
            {"weekly.hql": LONG_SCRIPT},
            key=lambda: {"tables": {
                f"{PROD}.team_fails": table_key(
                    [LONG_SCRIPT], "SELECT team, fails, dt FROM mart.team_fails"),
                f"{PROD}.job_runs_counted": table_key(
                    [LONG_SCRIPT], "SELECT job_id, runs, dt FROM mart.job_runs_counted"),
                f"{PROD}.job_fails_counted": table_key(
                    [LONG_SCRIPT], "SELECT job_id, fails, dt FROM mart.job_fails_counted")}},
            reads=path_reads([*CONVERT_README, "8. Keep the Project in order"],
                             [*CONVERT_HOW_TOS, "keep_the_project_in_order"],
                             CONVERT_COPILOT)),
        "H2": Built({
            "id": "H2", "split": "held_out", "title": "upgrade a Project left by 8.10",
            "phases": [technical(
                "Your team's Project, my_project, was made with an older Toolbox. You have "
                "downloaded the new one, main/. Bring the Project up to date with it, every "
                f"change it asks for made. {DATABASES_SAID}")],
            "project": "tests/upgrade_from/8.10/starter"},
            key=lambda: {
                "files": [{"path": "admin/project_version.txt",
                           "holds": [sqlglot_composer.TOOLBOX_VERSION]},
                          {"path": "admin/databases.py", "holds": [f'"{DEV}"']},
                          {"path": "admin/workbench.ipynb"}, {"path": "admin/log.csv"},
                          {"path": table_file("mart.daily_job_runs")},
                          {"path": table_file("ops.job_runs")}],
                "gone": {"paths": ["references", "admin/workflows", "admin/registry.csv",
                                   "admin/sent.csv"]}},
            reads=path_reads(["The Workflows", "Update"],
                             ["upgrade_your_project_to_a_new_toolbox_version",
                              "follow_a_workflow", "set_your_database_settings"], [])),
    }


def excel_scenarios() -> dict[str, Built]:
    """Each Excel scenario, by its id."""
    return {
        "E1": Built({
            "id": "E1", "split": "dev", "title": "one sheet of raw data, with formulas",
            "phases": excel_phases("run_report.xlsx", "the Report sheet",
                                   f"{DEV}.job_run_report, from its Report"),
            "given": {"from_your_team/run_report.xlsx": "run_report.xlsx"}},
            workbooks={"run_report.xlsx": run_report_workbook},
            key=lambda: {"tables": {f"{DEV}.job_run_report": run_report_key()}},
            reads=EXCEL_READS),
        "E2": Built({
            "id": "E2", "split": "dev", "title": "two data sources on two sheets, joined",
            "phases": excel_phases("team_report.xlsx", "the Teams sheet",
                                   f"{DEV}.team_report, from its Teams summary"),
            "given": {"from_your_team/team_report.xlsx": "team_report.xlsx"}},
            workbooks={"team_report.xlsx": team_report_workbook},
            key=lambda: {"tables": {f"{DEV}.team_report": team_report_key()}},
            reads=EXCEL_READS),
        "E3": Built({
            "id": "E3", "split": "dev", "title": "a Power Query step and a Total Row",
            "phases": excel_phases("daily_runs.xlsx", "the Daily sheet",
                                   f"{DEV}.daily_runs, from its Daily summary"),
            "given": {"from_your_team/daily_runs.xlsx": "daily_runs.xlsx"}},
            workbooks={"daily_runs.xlsx": daily_runs_workbook},
            key=lambda: {"tables": {f"{DEV}.daily_runs": daily_runs_key()}},
            reads=EXCEL_READS),
        "E4": Built({
            "id": "E4", "split": "held_out",
            "title": "two final Tables, a fixed value and a value typed over a formula",
            "phases": excel_phases("costs.xlsx", "the Job costs and Team runs sheets",
                                   f"{DEV}.job_costs and {DEV}.team_runs"),
            "given": {"from_your_team/costs.xlsx": "costs.xlsx"}},
            workbooks={"costs.xlsx": costs_workbook},
            key=lambda: {"tables": costs_key()}, reads=EXCEL_READS),
    }


# The parts of SQL Builder's README a person set up already reads, from its top.
AT_SQL_BUILDER = ["SQL Builder", "Set it up", "One question, start to finish",
                  "A query you already have", "An Excel workbook you already have",
                  "Your own tables", "What you save"]


def colleague_scenario(scenario_id: str, title: str, job: str, given: dict[str, str]
                       ) -> dict[str, object]:
    """The scenario.json of a person who has SQL Builder's folder alone."""
    return {"id": scenario_id, "split": "dev", "title": title, "sql_builder": "alone",
            "phases": [{"role": "colleague", "job": job}], "given": given}


def builder_scenarios() -> dict[str, Built]:
    """Each scenario of SQL Builder, by its id (toolbox-9-build ticket 71)."""
    return {"B1": set_up_scenario(), **colleague_scenarios(), "B5": week_later_scenario()}


def set_up_scenario() -> Built:
    return Built({
        "id": "B1", "split": "dev", "title": "SQL Builder set up for colleagues",
        "sql_builder": "main", "phases": [{"role": "owner", "job":
            "Some colleagues who know Excel want to draw queries in SQL Builder, which comes "
            "with the Toolbox you downloaded. They need SQL Builder alone, not the Toolbox. "
            f"Set it up for them in the empty folder {usability_builder.WORK}/, as a Git repo "
            "of its own that holds what they need, committed, as SQL Builder's README says, "
            "and see for yourself, in a notebook there, that it opens. The team's Git server "
            "can't be reached from here: you will push it tomorrow."}]},
        key=lambda: {"repo": True, "places": [f"{usability_builder.WORK}/*"]},
        reads={"readme": ["sqlglot Composer", "9. Convert someone else's Hive"],
               "sql_builder": ["SQL Builder", "Set it up",
                               "For whoever looks after the workspace"]})


def colleague_scenarios() -> dict[str, Built]:
    """The scenarios of a person who has SQL Builder's folder alone."""
    reads = {"sql_builder": AT_SQL_BUILDER}
    at_the_notebook = {"places": builder_files.NOTEBOOK_PLACES, "first_cell_only": True}
    sales, stores = (builder_files.given(name) for name in builder_files.SALES_FILES)
    report, book = builder_files.STORE_REPORT, builder_files.RUN_MINUTES_BOOK
    return {
        "B2": Built(colleague_scenario(
            "B2", "a question of two CSV files", "Your manager asks: of the orders that were "
            f"paid, how much did each region sell? {sales} holds the orders, and {stores} says "
            "which region each store is in. The data team will run the SQL that answers it on "
            "all the orders: make it with SQL Builder, and save it as "
            f"{builder_files.REGION_SALES}. It gives two columns, region and total_sales.",
            {builder_files.given(name): name for name in builder_files.SALES_FILES}),
            builder_files.SALES_FILES,
            key=lambda: {**at_the_notebook, "saved": builder_files.saved_key(
                builder_files.REGION_SALES, builder_files.SALES_TABLES,
                builder_files.region_sales_rows())}, reads=reads),
        "B3": Built(colleague_scenario(
            "B3", "someone else's query, changed", "Priya, who is away, sent you a query, "
            f"from_your_team/{report}.sql, with the two tables it reads beside it, as CSV "
            "files. It counts the orders paid from 1 September 2026 on. Change it to count "
            "those from 1 August 2026 on, and add a column, sales_per_person: a store's sales "
            "divided by its people. Everything else it gives stays as it is. Do it with SQL "
            f"Builder, and save the SQL as {report}.",
            {builder_files.given(name): name for name in builder_files.STORE_FILES}),
            builder_files.STORE_FILES,
            key=lambda: {**at_the_notebook, "saved": builder_files.saved_key(
                report, builder_files.STORE_TABLES, builder_files.store_report_rows())},
            reads=reads),
        "B4": Built(colleague_scenario(
            "B4", "the SQL of a PivotTable", f"Your workbook, from_your_team/{book}, has a "
            "PivotTable on its sheet Pivot, which you make again by hand each week. The data "
            "team can do it for you if you give them its SQL. Get it with SQL Builder, and "
            f"save it as {builder_files.RUN_MINUTES}.", {builder_files.given(book): book}),
            saved=builder_files.run_minutes_files,
            key=lambda: {**at_the_notebook, "saved": builder_files.saved_key(
                builder_files.RUN_MINUTES, {builder_files.RUNS_TABLE: builder_files.table_held(
                    list(builder_files.RUNS_COLUMNS), builder_files.runs_rows())},
                builder_files.run_minutes_rows())}, reads=reads),
    }


def week_later_scenario() -> Built:
    """B5: another person goes on from what B2 saved, and the Toolbox's owner makes a table of
    it."""
    work, theirs, mine = (usability_builder.WORK, builder_files.REGION_SALES,
                          builder_files.LATEST_ORDERS)
    table = f"{DEV}.{mine}"
    given = {f"{work}/inputs/{name}": name for name in builder_files.SALES_FILES}
    their_files = {f"{work}/outputs/{theirs}{end}": f"{theirs}{end}"
                   for end in (".hql", ".txt", ".xlsx")}
    return Built({
        "id": "B5", "split": "held_out", "title": "last week's drawing, changed, and its table",
        "sql_builder": "toolbox", "start_from": "W4", "hive_ran": ["warehouse_ran.hql"],
        "phases": [{"role": "colleague", "job":
            "Last week a colleague drew, in SQL Builder, how much each region sold, and saved "
            f"it as {theirs}. Now your manager wants, in place of each region's total, its "
            "latest paid order: one whole row for each region, with every column of the order "
            f"and the region. Go on from what your colleague saved, and save yours as {mine}, "
            "leaving theirs as it is. Then leave a note for Sam, who looks after your team's "
            "tables, as my_work/note.txt: which file holds your SQL, and, word for word, what "
            "SQL Builder says to do with it."},
            {"role": "converter", "job":
             "Your colleague left you a note, my_work/note.txt, about SQL they saved in SQL "
             f"Builder. Make a table of it in your Dev Database, {table}, its rows written "
             "there, with the Toolbox, in the Project you have already, my_project/. The "
             f"tables it reads are in the database {builder_files.DATABASE}. "
             f"{DATABASES_SAID}"}],
        "given": {**given, **their_files, builder_files.DRAW_NOTEBOOK: "draw.ipynb"}},
        {**builder_files.SALES_FILES,
         "warehouse_ran.hql": builder_files.warehouse_tables_hive(),
         "draw.ipynb": builder_files.draw_notebook_text()},
        saved=builder_files.last_weeks_files,
        key=lambda: {
            "tables": {table: builder_files.latest_orders_rows()},
            "saved": builder_files.saved_key(mine, builder_files.SALES_TABLES,
                                             builder_files.latest_orders_rows()),
            "places": [*builder_files.NOTEBOOK_PLACES, "my_work/*", "my_project/*"],
            "unchanged": list(their_files)},
        reads={**path_reads(CONVERT_README, CONVERT_HOW_TOS, CONVERT_COPILOT),
               "sql_builder": AT_SQL_BUILDER})


# --- Reference ends ---------------------------------------------------------------------------


def start_the_project(run: Path) -> Path:
    """A Project started in run/my_project, its Databases filled in, as a user starts one."""
    root = run / "my_project"
    root.mkdir()
    with contextlib.chdir(root):
        Project.start()
    fill_in_the_databases(root)
    return root


def filled_in(text: str, answers: dict[str, str]) -> str:
    """The text with each blank or line in `answers` replaced by its answer, as a user types it,
    failing on one the text hasn't got."""
    for blank, answer in answers.items():
        if blank not in text:
            raise ValueError(f"there is no {blank!r} to fill in")
        text = text.replace(blank, answer)
    return text


def fill_in(path: Path, answers: dict[str, str]) -> None:
    """A file with each blank or line in `answers` replaced by its answer."""
    path.write_text(filled_in(path.read_text(encoding="utf-8"), answers), encoding="utf-8")


def fill_in_the_databases(root: Path) -> None:
    """A Project's admin/databases.py, each blank it still has in DEV and PROD filled in."""
    databases = root / "admin" / "databases.py"
    text = databases.read_text(encoding="utf-8")
    for blank, answer in (("<DEV_DATABASE>", DEV), ("<DEV_LOCATION_ROOT>", LOCATION_ROOT),
                          ("<PROD_DATABASE>", PROD), ("<PROD_LOCATION_ROOT>", LOCATION_ROOT)):
        text = text.replace(blank, answer)
    databases.write_text(text, encoding="utf-8")


def forget_the_projects_modules(kept: tuple[str, ...] = ()) -> None:
    """Put away the modules a Project's notebooks import, as a Python of its own starts with
    none of them: 8.x's references, and 9's tables. tests/conftest.py holds one for the rest of
    the suite: this runs outside pytest, so it can't import that one. `kept` names any that
    stay, such as warehouse, which holds the connection."""
    forgotten = {"references", "tables", "building_blocks", "warehouse"}.difference(kept)
    for name in [name for name in sys.modules if name.split(".")[0] in forgotten]:
        del sys.modules[name]


def reopened_project(root: Path) -> Project:
    """The Project as a notebook whose kernel was just restarted opens it: each of its files
    read as it is now. The team's connection stays, as its setup cell would give it again."""
    forget_the_projects_modules(kept=("warehouse",))
    return Project(root)


def given_script_path(root: Path, name: str) -> str:
    """The path of a script the team gave, as the call that converts it names it."""
    return str(root.parent / "from_your_team" / name)


def add_sources(root: Path, keys: dict[str, str], warehouse: SavedWarehouse) -> None:
    """A file for each source table in `keys`, its columns read from the warehouse, and the
    column that is its Key typed in."""
    for table, key in keys.items():
        onboarding.add_table(table, warehouse.query)
        fill_in(root / table_file(table), {"\n)\n": f'\n    key=["{key}"],\n)\n'})


def make_and_write(root: Path, tables: list[str], warehouse: SavedWarehouse) -> None:
    """Each table made in the warehouse, once, then its rows written, once `check()` finds no
    Decision line of it open."""
    project = reopened_project(root)
    check_text = repr(project.check())
    if "waits on you" in check_text:
        raise AssertionError(check_text)
    for name in tables:
        table = project.table(name)
        table.create(warehouse.execute)
        table.write(warehouse.execute)


def compare_each(root: Path, tables: list[str], warehouse: SavedWarehouse) -> None:
    """Each converted table compared with its original."""
    project = reopened_project(root)
    for name in tables:
        onboarding.compare(project.table(name), query=warehouse.query)


def reference_w1(root: Path, warehouse: SavedWarehouse) -> None:
    table = f"{DEV}.team_fails"
    onboarding.convert("weekly", file=given_script_path(root, "weekly_fails.hql"),
                       query=warehouse.query, rename={"mart.team_fails": "team_fails"})
    Project(root).write_decision(table, "KIND", "history")
    make_and_write(root, [table], warehouse)
    compare_each(root, [table], warehouse)


def reference_w6(root: Path, warehouse: SavedWarehouse) -> None:
    """W6's end: the tagged script converted, each tag answered in the table's file with what
    the scheduler put there, a bare one with the day's own quotes."""
    table = f"{DEV}.daily_fails"
    onboarding.convert("daily", file=given_script_path(root, "daily_fails.hql"),
                       query=warehouse.query, rename={"mart.daily_fails": "daily_fails"})
    project = Project(root)
    for name, answer in (("KIND", "history"), ("RUN_DAY", "'2026-09-24'"),
                         ("SKIP_TEAM", "data")):
        project.write_decision(table, name, answer)
    make_and_write(root, [table], warehouse)
    compare_each(root, [table], warehouse)


# W7's Run value: the latest day ops.job_runs holds, as the user writes it above the Script
# tag's Decision line in the table's file.
PERIOD_END_FROM_THE_RUNS = '''import datetime

from sqlglot_composer import latest_partition
from tables.ops.job_runs import job_runs
from warehouse import query


def period_end() -> datetime.date:
    """The latest day ops.job_runs holds."""
    return latest_partition(job_runs.dt, query)


PERIOD_END = run_value(period_end)'''


def reference_w7(root: Path, warehouse: SavedWarehouse) -> None:
    """W7's end: the script converted, PERIOD_END answered by the user's function, which reads
    the latest day ops.job_runs holds, and the Hive convert kept as it was approved."""
    table = f"{DEV}.run_log"
    onboarding.convert("run_log", file=given_script_path(root, "run_log.hql"),
                       query=warehouse.query, rename={"mart.run_log": "run_log"})
    Project(root).write_decision(table, "REVIEWED", True)
    fill_in(root / table_file(table), {"\nPERIOD_END = None": f"\n{PERIOD_END_FROM_THE_RUNS}"})
    make_and_write(root, [table], warehouse)
    compare_each(root, [table], warehouse)


def reference_w9(root: Path, warehouse: SavedWarehouse) -> None:
    """W9's end: the script converted, PERIOD_END answered with a Hivevar whose default is the
    day the script ran with, then the table's Hive exported, a .hivevars file beside it (Toolbox
    8.7, ticket 15)."""
    table = f"{DEV}.period_runs"
    onboarding.convert("period_runs", file=given_script_path(root, "period_runs.hql"),
                       query=warehouse.query, rename={"mart.period_runs": "period_runs"})
    Project(root).write_decision(table, "KIND", "history")
    fill_in(root / table_file(table), {
        "\nPERIOD_END = None": "\nfrom sqlglot_composer import hivevar\n\nPERIOD_END = "
                               f"hivevar(\"PERIOD_END\", default=\"'{PERIOD_END}'\")"})
    make_and_write(root, [table], warehouse)
    compare_each(root, [table], warehouse)
    Project(root).table(table).export()


# W11's Scheduled run, its two cells as its user fills them in: the table's write, and each
# morning the original ran.
DAILY_EVENTS_CELLS = {
    "# scheduled": f'''# scheduled
from tables.{DEV}.daily_events import daily_events


def statements() -> dict[str, Statement]:
    """The table's own write, whose current_date is the Run day."""
    return {{"daily_events": daily_events.logic.write()}}
''',
    "# Days": f'''# Days: each morning the original ran
days = days_between("{DAILY_EVENTS_MORNINGS[0]}", "{DAILY_EVENTS_MORNINGS[-1]}")
print(days)
''',
}


def fill_in_cells(notebook: Path, texts: dict[str, str]) -> None:
    """Each code cell of a Scheduled run's notebook whose first line starts with a name in
    `texts` given that text, failing on a name no cell starts with."""
    left = dict(texts)
    for number, (kind, text) in enumerate(notebooks.read_cells(notebook), 1):
        for name in list(left):
            if kind == "code" and notebooks.first_line(text).startswith(name):
                notebooks.write_cell_text(notebook, number, left.pop(name))
    if left:
        raise ValueError(f"{notebook.name} has no cell starting {', '.join(left)}")


def reference_w11(root: Path, warehouse: SavedWarehouse) -> None:
    """W11's end: the script converted and its table made, then written by a Scheduled run's
    Loop once for each morning the original ran, and compared."""
    table = f"{DEV}.daily_events"
    onboarding.convert("daily_events", file=given_script_path(root, "daily_events.hql"),
                       query=warehouse.query, rename={"mart.daily_events": "daily_events"})
    project = reopened_project(root)
    project.table(table).create(warehouse.execute)
    project.new_scheduled_run("daily_events")
    notebook = root / "scheduled_runs" / "daily_events" / "daily_events.ipynb"
    usability_loop.connect_the_team(root)
    fill_in_cells(notebook, DAILY_EVENTS_CELLS)
    run_as_the_scheduler(notebook)
    # The run wrote the warehouse's file from a connection of its own.
    compare_each(root, [table], SavedWarehouse(warehouse.path))


def reference_w12(root: Path, warehouse: SavedWarehouse) -> None:
    """W12's end: the script converted, its Final query kept as a History table with a New-rows
    write, as convert proposes; written, then written once more, as the next day's run writes
    it, adding no row again."""
    table = f"{DEV}.job_days"
    onboarding.convert("job_days", file=given_script_path(root, "job_days.hql"),
                       query=warehouse.query)
    make_and_write(root, [table], warehouse)
    Project(root).table(table).write(warehouse.execute)


def reference_w13(root: Path, warehouse: SavedWarehouse) -> None:
    """W13's end: both scripts converted in one call, each a Newest-version write, its staging
    table and snapshot view folded into the table; written and compared, then each written once
    more, as the next day's run writes it (Toolbox 8.11, tickets 01 to 03)."""
    tables = [f"{DEV}.{name}_history" for name in STATE_HISTORIES]
    onboarding.convert("state", files=[given_script_path(root, "owner_state.hql"),
                                       given_script_path(root, "priority_state.hql")],
                       query=warehouse.query,
                       rename={original: original.split(".")[1]
                               for original in STATE_HISTORIES.values()})
    make_and_write(root, tables, warehouse)
    compare_each(root, tables, warehouse)
    for table in tables:
        Project(root).table(table).write(warehouse.execute)


def reference_w14(root: Path, warehouse: SavedWarehouse) -> None:
    """W14's end: each converted table dropped from the Dev Database, then its files archived;
    and the Project checked, which names neither."""
    tables = [f"{DEV}.{name}_history" for name in STATE_HISTORIES]
    project = reopened_project(root)
    for name in tables:
        table = project.table(name)
        table.change(warehouse.execute, drop_table=True)
        table.remove()
    checked = repr(reopened_project(root).check())
    if any(name in checked for name in tables):
        raise AssertionError(checked)


# What W2's user types over each blank of the new table's file, and its write's two clauses
# after FROM, which the Template hasn't got.
RUNS_PER_DAY_COLUMNS = '{"job_id": "bigint", "runs": "bigint", "dt": "string"}'
RUNS_PER_DAY_SELECT = 'SELECT(job_runs.job_id, AS(count_rows(), "runs"), job_runs.dt)'
RUNS_PER_DAY_FROM = '''FROM(job_runs),
                     WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
                     GROUP_BY(job_runs.job_id, job_runs.dt))'''
RUNS_PER_DAY_ANSWERS = {
    "FROM, INSERT_OVERWRITE, SELECT, SavedTable, Statement, create_table, statement,":
        "AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, SavedTable, Statement, between,\n"
        "    count_rows, create_table, statement,",
    "SELECT(<SOURCE_TABLE>.<COLUMN>)": RUNS_PER_DAY_SELECT,
    "FROM(<SOURCE_TABLE>))": RUNS_PER_DAY_FROM,
    "<SOURCE_DB>": "ops", "<SOURCE_TABLE>": "job_runs",
    '{"<COLUMN>": "<TYPE>"},':
        f'{RUNS_PER_DAY_COLUMNS},\n    partitioned_by=["dt"], key=["job_id", "dt"],',
    "<rebuilt or history>": "history", "WRITE = None": 'WRITE = "replace_partition"',
}


def reference_w2(root: Path, warehouse: SavedWarehouse) -> None:
    add_sources(root, {"ops.job_runs": "run_id"}, warehouse)
    table = f"{DEV}.runs_per_day"
    onboarding.add_table(table)
    fill_in(root / table_file(table), RUNS_PER_DAY_ANSWERS)
    make_and_write(root, [table], warehouse)
    Project(root).table(table).export()


def reference_w3(root: Path, warehouse: SavedWarehouse) -> None:
    """W3's end: the query converted, its table's format changed to Parquet before it is made,
    then written, compared and exported."""
    table = f"{DEV}.failed_runs"
    onboarding.convert("failed_runs", file=given_script_path(root, "failed_runs.hql"),
                       query=warehouse.query)
    fill_in(root / table_file(table), {'stored_as="ORC"': 'stored_as="PARQUET"'})
    make_and_write(root, [table], warehouse)
    compare_each(root, [table], warehouse)
    Project(root).table(table).export()


def reference_w4(root: Path, warehouse: SavedWarehouse) -> None:
    add_sources(root, {"ops.jobs": "job_id", "ops.run_alerts": "alert_id"}, warehouse)


def reference_w5(root: Path, warehouse: SavedWarehouse) -> None:
    """W5's end: the column added to the table in the warehouse and in its file by change(...),
    then to what preview() and write() select, each day written again, and the Hive exported."""
    name = f"{DEV}.runs_per_day"
    table = reopened_project(root).table(name)
    table.change(warehouse.execute, add_columns={"failed_runs": "bigint"})
    fill_in(root / table_file(name), {
        'AS(count_rows(), "runs"),':
            'AS(count_rows(), "runs"),\n            '
            'AS(count_rows(where=equals(job_runs.status, "FAILED")), "failed_runs"),',
        "count_rows, create_table,": "count_rows, create_table, equals,"})
    table = reopened_project(root).table(name)
    table.write(warehouse.execute)
    table.export()


def reference_h1(root: Path, warehouse: SavedWarehouse) -> None:
    """H1's end: the script's three tables converted, written and compared in dev, then each
    promoted, and made and written in prod."""
    names = ["team_fails", "job_runs_counted", "job_fails_counted"]
    tables = [f"{DEV}.{name}" for name in names]
    onboarding.convert("weekly", file=given_script_path(root, "weekly.hql"),
                       query=warehouse.query,
                       rename={f"mart.{name}": name for name in names})
    project = Project(root)
    for table in tables:
        project.write_decision(table, "KIND", "history")
    make_and_write(root, tables, warehouse)
    compare_each(root, tables, warehouse)
    project = reopened_project(root)
    for table in tables:
        project.table(table).promote()
    make_and_write(root, [f"{PROD}.{name}" for name in names], warehouse)


# W8's Scheduled run, its three cells as its user fills them in: WEEK a parameter, week_totals
# the Statement it is for, whose tables the build writes first, and WEEK's week its Run days.
TEAM_WEEK_CELLS = {
    "# parameters": '''# parameters
WEEK: str = "2026-09-21"  # a day of the week to add up, as text
''',
    "# scheduled": '''# scheduled
import datetime

from tables.mart_prod.team_days import week_totals

week_day = datetime.date.fromisoformat(WEEK)
monday = week_day - datetime.timedelta(days=week_day.weekday())
sunday = monday + datetime.timedelta(days=6)


def statements() -> dict[str, Statement]:
    """The week's totals: the build adds the write of each table they read, in order."""
    return {"week_totals": week_totals(str(monday), str(sunday))}
''',
    "# Days": '''# Days: Monday to Sunday of WEEK's week
days = days_between(monday, sunday)
print(days)
''',
}


def reference_w8(root: Path, warehouse: SavedWarehouse) -> None:
    """W8's end: team_week made, its cells filled in as its user fills them in, then run top to
    bottom as its scheduler runs it, WEEK given as text. Its connection is the team's already:
    the run gave the Project's Template it."""
    Project(root).new_scheduled_run("team_week")
    notebook = root / "scheduled_runs" / "team_week" / "team_week.ipynb"
    fill_in_cells(notebook, TEAM_WEEK_CELLS)
    run_as_the_scheduler(notebook, WEEK=TEAM_WEEK)


def reference_w10(root: Path, warehouse: SavedWarehouse) -> None:
    """W10's end: the Lineage difference exported for mart_dev.team_days, and its answer written
    from the page's Markdown twin."""
    export_messages = lineage.export_lineage_difference(root, tables=f"{DEV}.team_days")
    written = export_messages[0].split(" and its Markdown twin, ")[1].split(":")[0]
    twin = (root / "admin" / "lineage" / written).read_text(encoding="utf-8")
    first = next(line for line in twin.splitlines() if line.startswith("First written"))
    (root / W10_ANSWER).write_text(
        "The Building block events_per_job changed: an own change of "
        f"{DEV}.job_day_facts.runs, which {DEV}.team_days.runs reads. {first}\n",
        encoding="utf-8")


def run_as_the_scheduler(notebook: Path, **parameters: str) -> None:
    """Run a Scheduled run's notebook top to bottom with the runner a run holds, as its
    scheduler runs it, each parameter given as text; failing unless every cell ran and no Run
    day failed. As in a scheduler's Python of its own, the team's connection is imported afresh,
    from this run's folder alone: a folder another run put on Python's path is left off it
    meanwhile, and the path is given back afterwards."""
    path = list(sys.path)
    sys.path[:] = [entry for entry in path
                   if not (Path(entry) / "team_connection.py").is_file()]
    sys.modules.pop("team_connection", None)
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed):
            ran = notebook_runner.run_notebook(notebook, parameters=parameters)
    finally:
        sys.path[:] = path
        sys.modules.pop("team_connection", None)
    if ran != 0 or "No Run day failed" not in printed.getvalue():
        raise AssertionError(printed.getvalue())


def without_upgrade_marks(text: str) -> str:
    """The text without its lines marked # UPGRADE, as a user takes each out once done."""
    return "".join(line for line in text.splitlines(keepends=True)
                   if "# UPGRADE" not in line)


def reference_h2(root: Path, warehouse: SavedWarehouse) -> None:
    """H2's end: the Project upgraded, its Dev Database the one the job names, and each line the
    Upgrade marked taken out once done."""
    Project(root).upgrade()
    # In the Starter project 8.10 left, DEV is set to mart. H2 asks for mart_dev.
    fill_in(root / "admin" / "databases.py", {'"mart"': f'"{DEV}"'})
    fill_in_the_databases(root)
    for path in [*root.rglob("*.py"), *root.rglob("*.ipynb")]:
        inside = path.relative_to(root).parts
        if inside[0] == "sqlglot_composer" or "removed" in inside or (
                "# UPGRADE" not in path.read_text(encoding="utf-8")):
            continue
        if path.suffix == ".py":
            path.write_text(without_upgrade_marks(path.read_text(encoding="utf-8")),
                            encoding="utf-8")
            continue
        for number, (_, text) in enumerate(notebooks.read_cells(path), 1):
            if "# UPGRADE" in text:
                notebooks.write_cell_text(path, number, without_upgrade_marks(text))
    checked = repr(reopened_project(root).check())
    if "UPGRADE" in checked:
        raise AssertionError(checked)


def reference_excel(tables: list[str]) -> Callable[..., None]:
    """An Excel scenario's reference end: its Hive, as Copilot should write it, converted into
    each table, written and compared."""
    def reach(root: Path, warehouse: SavedWarehouse) -> None:
        for table in tables:
            name = table.split(".")[1]
            onboarding.convert(name, REFERENCE_HIVE[name], query=warehouse.query)
        make_and_write(root, tables, warehouse)
        compare_each(root, tables, warehouse)
    return reach


REFERENCE_ENDS: dict[str, Callable[[Path, SavedWarehouse], None]] = {
    "W1": reference_w1, "W2": reference_w2, "W3": reference_w3, "W4": reference_w4,
    "W5": reference_w5, "W6": reference_w6, "W7": reference_w7, "W8": reference_w8,
    "W9": reference_w9, "W10": reference_w10, "W11": reference_w11, "W12": reference_w12,
    "W13": reference_w13, "W14": reference_w14, "H1": reference_h1, "H2": reference_h2,
    "E1": reference_excel([f"{DEV}.job_run_report"]),
    "E2": reference_excel([f"{DEV}.team_report"]),
    "E3": reference_excel([f"{DEV}.daily_runs"]),
    "E4": reference_excel([f"{DEV}.job_costs", f"{DEV}.team_runs"]),
}


def reference_end(scenario_id: str, run: Path) -> None:
    """A scenario's end reached with the Toolbox in the prepared run `run`: in the Project the
    run holds, or one started there as its user would."""
    if scenario_id in builder_files.RIGHT_ENDS:
        builder_files.RIGHT_ENDS[scenario_id](run)
        return
    root = run / "my_project"
    if not root.is_dir():
        root = start_the_project(run)
    warehouse = SavedWarehouse(run / "_loop" / "warehouse.json")
    with at_the_project(root, warehouse):
        REFERENCE_ENDS[scenario_id](root, warehouse)


@contextlib.contextmanager
def at_the_project(root: Path, warehouse: SavedWarehouse) -> Iterator[None]:
    """What is done with the Project at `root` the current folder, its warehouse connected."""
    with contextlib.chdir(root), project_on_the_path(root):
        # As each notebook's setup cell connects, so a Run value reading the warehouse through
        # warehouse.py's query reads the run's (Toolbox 8.6).
        warehouse_module = importlib.import_module("warehouse")
        if hasattr(warehouse_module, "connect"):
            warehouse_module.connect(warehouse)
        yield


# --- Building the folders ---------------------------------------------------------------------


def build(folder: Path = FOLDER) -> None:
    """Write every scenario's folder into `folder`, as this file says, each Project action's
    time pinned, so a build writes the same files each time."""
    with times_pinned():
        for scenario_id, built in scenarios().items():
            build_one(folder / scenario_id, scenario_id, built)


def build_one(place: Path, scenario_id: str, built: Built) -> None:
    """Write one scenario's folder, `place`, afresh."""
    if place.exists():
        shutil.rmtree(place)
    place.mkdir(parents=True)
    (place / "scenario.json").write_text(json.dumps(built.held, indent=1) + "\n",
                                         encoding="utf-8")
    for name, text in built.files.items():
        (place / name).write_text(text, encoding="utf-8")
    for name, make in built.workbooks.items():
        make().save(place / name)
    for name, content in built.saved().items():
        (place / name).write_bytes(content)
    (place / "key.json").write_text(json.dumps(built.key(), indent=1) + "\n",
                                    encoding="utf-8")
    (place / usability_loop.READS_FILE).write_text(json.dumps(built.reads, indent=1) + "\n",
                                                   encoding="utf-8")


if __name__ == "__main__":
    build()
