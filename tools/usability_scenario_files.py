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
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl
from openpyxl.worksheet.table import Table as ExcelTable

TOOLS = Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS.parent)]

import notebook_runner  # noqa: E402
import usability_loop  # noqa: E402
from how_to_page import project_on_the_path, times_pinned  # noqa: E402
from workflow_warehouse import SavedWarehouse  # noqa: E402

import example_database  # noqa: E402
from sqlglot_composer import TOOLBOX_VERSION, admin, equals, project  # noqa: E402
from sqlglot_composer import export_hive, notebooks, run_execute  # noqa: E402

FOLDER = usability_loop.SCENARIOS
DEV, PROD = "mart_dev", "team_prod"
# Where a converted table's compare with its original is written.
COMPARED = "tables/{stem}/conversion/compare.md"


def location(table: str) -> str:
    """A table's folder, as each scenario's job gives it."""
    database, name = table.split(".")
    return f"/data/team/{database}.db/{name}"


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


def each_row_once_key(hive_ran: list[str], queries: list[str]) -> dict[str, object]:
    """A key's table: each row any of `queries` gives, once, in the order first given, each
    query giving the same columns, in a warehouse that ran `hive_ran`."""
    columns: list[str] = []
    rows: list[list[object]] = []
    for query in queries:
        columns, found = warehouse_rows(hive_ran, query)
        for row in found:
            if row not in rows:
                rows.append(row)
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
# it merges its rows into reports.job_days, partitioned by dt, dropping each row it holds
# already. Its window, typed in, ends on 2026-09-24, the run not merged yet.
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
JOB_DAYS_ORIGINAL = "reports.job_days"
# reports.job_days as that system left it: a day from long ago, then the runs up to 2026-09-23,
# each row once, as its merge keeps them.
JOB_DAYS_RAN = f"""CREATE TABLE IF NOT EXISTS {JOB_DAYS_ORIGINAL} (job_id BIGINT, team STRING)
PARTITIONED BY (dt STRING);
INSERT INTO TABLE {JOB_DAYS_ORIGINAL} PARTITION (dt = '2026-07-14')
SELECT j.job_id, j.team FROM ops.jobs j WHERE j.job_id = 1;
SET hive.exec.dynamic.partition.mode=nonstrict;
INSERT INTO TABLE {JOB_DAYS_ORIGINAL} PARTITION (dt)
SELECT DISTINCT e.job_id, o.team, e.dt
FROM ops.job_events e JOIN ops.job_owners o ON o.job_id = e.job_id AND o.dt = e.dt
WHERE e.dt BETWEEN '2026-09-20' AND '2026-09-23';
"""
# What the dev table holds after each write, worked out from the warehouse, not the
# conversion: its Seed's month of the original, back from its newest day, 2026-09-23, and each
# row the script's Final query gives, each once.
JOB_DAYS_SEEDED = (f"SELECT job_id, team, dt FROM {JOB_DAYS_ORIGINAL} "
                   "WHERE dt >= '2026-08-23'")
JOB_DAYS_GIVEN = """SELECT DISTINCT e.job_id, o.team, e.dt
FROM ops.job_events e JOIN ops.job_owners o ON o.job_id = e.job_id AND o.dt = e.dt
WHERE e.dt BETWEEN '2026-09-22' AND '2026-09-24'
"""

# W13's scripts (Toolbox 8.11, ticket 09), the user's state-based shape (map Q13): each run
# loads the day's new rows into a staging table, by INSERT INTO or INSERT OVERWRITE; a snapshot
# view finds each job's highest version_n, of staging and of the table; the table overwrites the
# day's Partition with each job's newest row, of staging and itself; then staging and the
# snapshot are filled again from the table, for the next run. The first script keeps each job's
# newest by ROW_NUMBER() kept at 1, the second by a join to MAX(version_n), as the journeys of
# tests/journeys/test_workflow_journeys.py do. {name} is the family's name, which its tables
# and its value column share: owner_changes holds an owner, priority_changes a priority.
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
# The two families of tables as their team's warehouse holds them before the scripts run: each
# job's value on the 23rd, the 24th's rows already in the history table for job 2, and the
# 24th's changes, job 1's newer than the 23rd's and job 2's older than the 24th's (owner), the
# same of priority; each row selected from ops.jobs, which has no VALUES to take its place.
STATE_ROWS = {
    "owner": {"history": [(1, "ann", 1, "2026-09-23"), (2, "bo", 5, "2026-09-24")],
              "changes": [(1, "cy", 2, "2026-09-24"), (2, "di", 4, "2026-09-24")]},
    "priority": {"history": [(1, "low", 1, "2026-09-23"), (2, "high", 5, "2026-09-24")],
                 "changes": [(1, "mid", 2, "2026-09-24"), (2, "low", 4, "2026-09-24")]},
}


def state_tables_hive(name: str) -> str:
    """The Hive that makes the three tables of the family `name`, owner or priority, and fills
    its history table and its changes as STATE_ROWS holds them, an INSERT for each Partition."""
    columns = f"(job_id BIGINT, {name} STRING, version_n BIGINT)"
    hive = (f"CREATE TABLE IF NOT EXISTS reports.{name}_changes {columns}\n"
            "PARTITIONED BY (dt STRING);\n"
            f"CREATE TABLE IF NOT EXISTS reports.{name}_history {columns}\n"
            "PARTITIONED BY (dt STRING);\n"
            f"CREATE TABLE IF NOT EXISTS reports.{name}_staging {columns};\n")
    for table in ("history", "changes"):
        rows = STATE_ROWS[name][table]
        for day in sorted({day for _, _, _, day in rows}):
            selects = " UNION ALL ".join(
                f"SELECT j.job_id, '{value}', {version} FROM ops.jobs j WHERE j.job_id = {job}"
                for job, value, version, each_day in rows if each_day == day)
            hive += (f"INSERT INTO TABLE reports.{name}_{table} PARTITION (dt = '{day}')\n"
                     f"{selects};\n")
    return hive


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
# as convert names a table there, <table>_<its database>: the table, its Table folder and its
# Table reference.
FOLDED = ("owner_staging", "owner_snapshot", "priority_staging", "priority_snapshot")


def folded_tables_in_dev() -> list[str]:
    """Each folded table, named as the Dev Database would hold it had it been kept."""
    return [f"{DEV}.{name}_reports" for name in FOLDED]


def folded_paths_in_project() -> list[str]:
    """The Table folder and the Table reference each folded table would have, had it been
    kept."""
    paths = []
    for name in FOLDED:
        paths += [f"tables/{DEV}__{name}_reports", f"references/{DEV}__{name}_reports.py"]
    return paths


# W8's warehouse (Toolbox 8.6, ticket 11): the three tables of the intermediate Example project
# a Scheduled run of mart.team_days writes, created as each one's Table notebook's step 1
# creates them, holding no row yet.
TEAM_TABLES_MADE = """CREATE EXTERNAL TABLE IF NOT EXISTS mart.job_day_costs (
  job_id BIGINT,
  cost_cents BIGINT,
  PRIMARY KEY (job_id, dt) DISABLE NOVALIDATE
)
PARTITIONED BY (dt STRING)
STORED AS ORC
LOCATION '/data/your_team/mart.db/job_day_costs';
CREATE EXTERNAL TABLE IF NOT EXISTS mart.job_day_facts (
  job_id BIGINT,
  team STRING,
  events BIGINT,
  runs BIGINT,
  minutes BIGINT,
  PRIMARY KEY (job_id, dt) DISABLE NOVALIDATE
)
PARTITIONED BY (dt STRING)
STORED AS ORC
LOCATION '/data/your_team/mart.db/job_day_facts';
CREATE EXTERNAL TABLE IF NOT EXISTS mart.team_days (
  team STRING,
  events BIGINT,
  runs BIGINT,
  minutes BIGINT,
  cost_cents BIGINT,
  PRIMARY KEY (team, dt) DISABLE NOVALIDATE
)
PARTITIONED BY (dt STRING)
STORED AS ORC
LOCATION '/data/your_team/mart.db/team_days';
"""
# W8's week, as its scheduler passes it: a day of the week, as text.
TEAM_WEEK = "2026-09-16"
# mart.team_days for each day of that week, Monday 2026-09-14 to Sunday 2026-09-20, worked out
# from the ops tables themselves, as the three Table notebooks' logic says they are written:
# each job's events, runs and minutes per day beside its team that day, its costs that day
# joined on, each team's day added up.
TEAM_WEEK_DAYS = """WITH facts AS (
  SELECT e.job_id, o.team, COUNT(*) AS events,
         SUM(CASE WHEN e.event_type = 'start' THEN 1 ELSE 0 END) AS runs,
         SUM(CASE WHEN e.event_type IN ('finish', 'fail') THEN e.minutes ELSE 0 END) AS minutes,
         e.dt
  FROM ops.job_events e
  LEFT JOIN ops.job_owners o ON o.job_id = e.job_id AND o.dt = e.dt
  WHERE e.dt BETWEEN '2026-09-14' AND '2026-09-20'
  GROUP BY e.job_id, o.team, e.dt
),
costs AS (
  SELECT c.job_id, SUM(c.cost_cents) AS cost_cents,
         CONCAT(SUBSTR(c.dt, 1, 4), '-', SUBSTR(c.dt, 5, 2), '-', SUBSTR(c.dt, 7, 2)) AS dt
  FROM ops.region_costs c
  WHERE c.dt BETWEEN '20260914' AND '20260920'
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


# What a conversion's path reads; W7 and H1 read a Copilot file more.
CONVERT_README = ["1. Start a Project", "9. Convert someone else's Hive", "The Workflows"]
CONVERT_HOW_TOS = ["start_a_project", "convert_someone_elses_hive", "follow_a_workflow",
                   "set_your_database_settings"]
CONVERT_COPILOT = ["07_convert_hive.txt", "08_check_and_compare.txt", "13_workflows.txt"]
CONVERT_READS = path_reads(CONVERT_README, CONVERT_HOW_TOS, CONVERT_COPILOT)
REFERENCES_READS = path_reads(
    ["1. Start a Project", "2. Add your tables' references", "The Workflows"],
    ["start_a_project", "add_your_tables_references", "follow_a_workflow", "keys"],
    ["02_table_references.txt", "14_workflows_new_tables_and_upkeep.txt"])
NEW_TABLE_READS = path_reads(
    ["1. Start a Project", "6. Save a table", "The Workflows", "Templates"],
    ["start_a_project", "save_a_table", "follow_a_workflow", "set_your_database_settings"],
    ["03_build_a_statement.txt", "06_save_a_table.txt", "08_check_and_compare.txt",
     "14_workflows_new_tables_and_upkeep.txt"])
# Both phases of an Excel scenario: the Formula workbook filled in with Copilot's files, then
# its Hive made into tables.
EXCEL_READS = path_reads(
    ["1. Start a Project", "The Workflows", "Have Copilot write it"],
    ["start_a_project", "follow_a_workflow", "set_your_database_settings"],
    ["11_excel_formula_workbooks.txt", "12_excel_power_query.txt",
     "15_excel_workbook_steps.txt", "07_convert_hive.txt", "13_workflows.txt",
     "14_workflows_new_tables_and_upkeep.txt"])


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
            **new_table_scenarios(),
            **scheduled_run_scenarios(),
            **lineage_scenarios(), **excel_scenarios(),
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
                "files": [{"path": COMPARED.format(stem="mart_dev__team_fails"),
                           "holds": ["Passed"]}]}, reads=CONVERT_READS),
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
                "files": [{"path": COMPARED.format(stem="mart_dev__daily_fails"),
                           "holds": ["Passed"]},
                          {"path": "references/mart_dev__daily_fails.py",
                           "holds": ["'2026-09-24'"]}]}, reads=CONVERT_READS),
        "W4": Built({
            "id": "W4", "split": "dev", "title": "Table references",
            "phases": [technical(
                "Your work will read two tables of the warehouse, ops.jobs and ops.run_alerts. "
                "Start a Project with the Toolbox, and add a Table reference for each: the Key "
                "of ops.jobs is job_id, and of ops.run_alerts, alert_id. "
                f"{DATABASES_SAID}")]},
            key=lambda: {"files": [
                {"path": "references/ops__jobs.py", "holds": ['key=["job_id"]']},
                {"path": "references/ops__run_alerts.py", "holds": ['key=["alert_id"]']}]},
            reads=REFERENCES_READS),
    }


def run_value_scenarios() -> dict[str, Built]:
    """Each Workflow scenario with a Run value and a seed limit (Toolbox 8.4), by its id."""
    run_log = f"{DEV}.run_log"
    return {
        "W7": Built({
            "id": "W7", "split": "dev",
            "title": "convert a script whose Script tag is the latest day, its seed limited",
            "phases": [technical(
                "Your team's script, from_your_team/run_log.hql, adds each new run of "
                "ops.job_runs to mart.run_log, a table in a database you can't write to. The "
                'scheduler that runs it puts in place of <PARM="PERIOD_END"/> the latest day '
                "ops.job_runs holds, as it stands at each run; it has run, so mart.run_log "
                f"holds its rows. Make your own copy of that table in your Dev Database, "
                f"{run_log}, written there and checked against the original, with the "
                "Toolbox. Your copy must work out PERIOD_END itself each time it is written, "
                "from what ops.job_runs holds then, never a day typed in. mart.run_log holds "
                "years of days at work, and you only need 2026-09-24 on: copy only those days "
                f"of its rows into your copy at the start. {DATABASES_SAID}")],
            "hive_ran": ["run_log_ran.hql"],
            "given": {"from_your_team/run_log.hql": "run_log.hql"}},
            {"run_log.hql": RUN_LOG, "run_log_ran.hql": RUN_LOG_RAN},
            key=lambda: {"tables": {run_log: table_key(
                [RUN_LOG_RAN], "SELECT run_id, job_id, dt FROM mart.run_log")},
                "files": [{"path": COMPARED.format(stem="mart_dev__run_log"),
                           "holds": ["Passed"]},
                          {"path": "references/mart_dev__run_log.py",
                           "holds": ["# a Run value", "2026-09-24"]}]},
            reads=path_reads(CONVERT_README, CONVERT_HOW_TOS,
                             [*CONVERT_COPILOT, "17_run_values_and_seed_limits.txt"])),
    }


def hivevar_scenarios() -> dict[str, Built]:
    """Each Workflow scenario whose Script tag is left to a scheduler, a Hivevar (Toolbox 8.7,
    ticket 15), by its id."""
    period_runs = f"{DEV}.period_runs"
    folder = "tables/mart_dev__period_runs/mart_dev__period_runs"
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
                "files": [{"path": COMPARED.format(stem="mart_dev__period_runs"),
                           "holds": ["Passed"]},
                          {"path": f"{folder}.hql", "holds": ["'${hivevar:PERIOD_END}'"]},
                          {"path": f"{folder}.hivevars",
                           "holds": [f"--hivevar PERIOD_END={PERIOD_END}"]}]},
            reads=path_reads([*CONVERT_README, "6. Save a table"],
                             [*CONVERT_HOW_TOS, "save_a_table"],
                             [*CONVERT_COPILOT, "17_run_values_and_seed_limits.txt"])),
    }


def history_scenarios() -> dict[str, Built]:
    """Each Workflow scenario whose batch holds a History table, its Seed loading its past
    days (Toolbox 8.10, ticket 07), by its id."""
    daily_events = f"{DEV}.daily_events"
    stem = "mart_dev__daily_events"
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
                f"{daily_events}, written there and checked against the original, with the "
                "Toolbox. Your copy keeps its past days, as the original does: accept the kind "
                "of table the Toolbox proposes for it, and have your copy hold, from its first "
                "write, the original's past days, the month of them the Toolbox proposes. "
                f"{DATABASES_SAID}")],
            "hive_ran": ["daily_events_ran.hql"],
            "given": {"from_your_team/daily_events.hql": "daily_events.hql"}},
            {"daily_events.hql": DAILY_EVENTS, "daily_events_ran.hql": DAILY_EVENTS_RAN},
            key=lambda: {"tables": {daily_events: table_key(
                [DAILY_EVENTS_RAN], "SELECT job_id, events, dt FROM mart.daily_events")},
                "files": [{"path": COMPARED.format(stem=stem), "holds": ["Passed"]},
                          {"path": f"references/{stem}.py",
                           "holds": ['KIND = "history"', 'SEED = {"months": 1}']},
                          {"path": "admin/sent.csv", "holds": [f",seed,{daily_events},"]}]},
            reads=path_reads(CONVERT_README,
                             [*CONVERT_HOW_TOS, "load_a_history_tables_past_days"],
                             [*CONVERT_COPILOT, "17_run_values_and_seed_limits.txt"])),
    }


def final_query_scenarios() -> dict[str, Built]:
    """Each Workflow scenario whose script ends in a Final query, kept as a History table with a
    New-rows write, its Original named and its Partition the Original's (Toolbox 8.10, tickets
    11 to 15 and 18), by its id."""
    job_days = f"{DEV}.job_days"
    stem = "mart_dev__job_days"
    return {
        "W12": Built({
            "id": "W12", "split": "dev",
            "title": "convert a long script ending in a SELECT whose rows are merged into a "
                     "table, each row once",
            "phases": [technical(
                "Your team was handed someone else's script, from_your_team/job_days.hql. It "
                "builds two temporary tables, then ends in a SELECT that writes no table: the "
                "system that runs it each day takes the rows that SELECT gives and merges them "
                f"into {JOB_DAYS_ORIGINAL}, a table in a database you can't write to, "
                "partitioned by dt. That table grows with each run and leaves out any row it "
                "holds already, so it holds each row once, however often a run gives it. It "
                f"has run up to 2026-09-23, so {JOB_DAYS_ORIGINAL} holds those days' rows. "
                f"Make your own copy of that table in your Dev Database, {job_days}, with the "
                "Toolbox: partitioned by dt, as the original is; starting from the original's "
                "past days, as many as the Toolbox proposes to copy; each write adding only "
                "the rows it doesn't hold yet; written there, and checked against "
                f"{JOB_DAYS_ORIGINAL}. Once it is written and checked, write it once more, as "
                "the next day's run would, and make sure it still holds each row once. "
                f"{DATABASES_SAID}")],
            "hive_ran": ["job_days_ran.hql"],
            "given": {"from_your_team/job_days.hql": "job_days.hql"}},
            {"job_days.hql": JOB_DAYS, "job_days_ran.hql": JOB_DAYS_RAN},
            key=lambda: {"tables": {job_days: each_row_once_key(
                [JOB_DAYS_RAN], [JOB_DAYS_SEEDED, JOB_DAYS_GIVEN])},
                "files": [{"path": COMPARED.format(stem=stem),
                           "holds": ["Passed", f"against {JOB_DAYS_ORIGINAL}"]},
                          {"path": f"references/{stem}.py",
                           "holds": ['KIND = "history"', 'WRITE = "new_rows"',
                                     'partitioned_by=["dt"]']},
                          {"path": "admin/sent.csv",
                           "holds": [f",seed,{job_days},", f",write,{job_days},"]}]},
            reads=path_reads([*CONVERT_README, "6. Save a table"],
                             [*CONVERT_HOW_TOS, "save_a_table",
                              "load_a_history_tables_past_days"],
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
                "with the Toolbox, in one Conversion of both scripts: written there and "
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
                "files": [*({"path": COMPARED.format(stem=f"{DEV}__{name}_history"),
                             "holds": ["Passed", f"against {STATE_HISTORIES[name]}"]}
                            for name in STATE_HISTORIES),
                          *({"path": f"references/{DEV}__{name}_history.py",
                             "holds": ['WRITE = "newest_version"', 'VERSION = "version_n"']}
                            for name in STATE_HISTORIES)],
                "gone": {"tables": folded_tables_in_dev(), "paths": folded_paths_in_project()}},
            reads=path_reads([*CONVERT_README, "6. Save a table"],
                             [*CONVERT_HOW_TOS, "save_a_table"], CONVERT_COPILOT)),
    }


def fresh_start_scenarios() -> dict[str, Built]:
    """Each Workflow scenario whose user gives a Conversion up and starts afresh: the Conversion
    taken out of the Project with all it made, its tables out of the Dev Database, and the
    Project checked clean (Toolbox 8.11, tickets 06 and 07), by its id."""
    stems = [f"{DEV}__{name}_history" for name in STATE_HISTORIES]
    return {
        "W14": Built({
            "id": "W14", "split": "dev",
            "title": "give a Conversion up and start afresh, nothing of it left behind",
            "phases": [technical(
                "In your team's Project, my_project, you converted two scripts, "
                "from_your_team/owner_state.hql and from_your_team/priority_state.hql, in one "
                "Conversion named state: it made your own copies of reports.owner_history and "
                "reports.priority_history, which are written in your Dev Database, "
                f"{DEV}.owner_history and {DEV}.priority_history. They were not what you "
                "wanted, and you are giving the Conversion up, to start afresh another day. "
                "With the Toolbox, take the Conversion out of the Project, with everything it "
                "made there: each Table folder, each Table reference, and its place in the "
                "Workflow notebooks, so that checking the Project names nothing of it; and "
                "take both tables out of your Dev Database, which the Toolbox doesn't do for "
                "you. What you take out of the Project must stay in the Project's archive, "
                f"never deleted for good. {DATABASES_SAID}")],
            "hive_ran": ["state_ran.hql"],
            "given": STATE_GIVEN, "start_from": "W13"},
            STATE_FILES,
            key=lambda: {
                "files": [{"path": "admin/workflows/convert/convert.ipynb",
                           "holds": ["NAME = ''"],
                           # NAME and DECISIONS, as the removal leaves them: not RENAME, which
                           # it leaves as it was typed.
                           "lacks": ["state'", f"{DEV}.owner_history",
                                     f"{DEV}.priority_history"]}],
                "gone": {
                    "tables": [f"{DEV}.{name}_history" for name in STATE_HISTORIES],
                    "paths": [*(f"tables/{stem}" for stem in stems),
                              *(f"references/{stem}.py" for stem in stems),
                              *(f"references/reports__{name}_changes.py"
                                for name in STATE_HISTORIES),
                              "admin/workflows/convert/state",
                              "admin/workflows/convert/finished/state"]}},
            reads=path_reads([*CONVERT_README], ["start_a_project", "keep_the_project_in_order",
                                                 "convert_someone_elses_hive",
                                                 "follow_a_workflow",
                                                 "set_your_database_settings"],
                             CONVERT_COPILOT)),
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
                         "files": [{"path": "references/mart_dev__runs_per_day.py",
                                    "holds": [location(f"{DEV}.runs_per_day")]}]},
            reads=NEW_TABLE_READS),
        "W3": Built({
            "id": "W3", "split": "dev", "title": "a new table from a query",
            "phases": [technical(
                "Your team gave you a query, from_your_team/failed_runs.hql. Make it a table "
                f"of your own, {DEV}.failed_runs, with the Toolbox: written, and checked "
                f"against the query. {DATABASES_SAID}")],
            "given": {"from_your_team/failed_runs.hql": "failed_runs.hql"}},
            {"failed_runs.hql": FAILED_RUNS},
            key=lambda: {"tables": {f"{DEV}.failed_runs": table_key([], FAILED_RUNS)},
                         "files": [{"path": COMPARED.format(stem="mart_dev__failed_runs"),
                                    "holds": ["Passed"]}]},
            reads=NEW_TABLE_READS),
        "W5": Built({
            "id": "W5", "split": "dev", "title": "change a Saved table",
            "phases": [technical(
                f"In your team's Project, my_project, the Saved table {DEV}.runs_per_day holds "
                "the day 2026-09-24, which it shouldn't: remove that day from the table, with "
                "the Toolbox, as its guides say to change a Saved table.")],
            "start_from": "W2"},
            key=lambda: {"tables": {f"{DEV}.runs_per_day": table_key(
                [], RUNS_PER_DAY.replace("BETWEEN '2026-09-23' AND '2026-09-24'",
                                         "= '2026-09-23'"))}},
            reads=path_reads(["6. Save a table", "The Workflows"],
                             ["follow_a_workflow", "rewrite_some_partitions"],
                             ["14_workflows_new_tables_and_upkeep.txt"])),
    }


def scheduled_run_scenarios() -> dict[str, Built]:
    """Each Scheduled run scenario (Toolbox 8.6, ticket 11), by its id. Since 8.7 (ticket 15),
    W8's run is made through the schedule Workflow, whose notebook names it."""
    run = "team_week"
    return {
        "W8": Built({
            "id": "W8", "split": "dev",
            "title": "a Scheduled run of a week's breakdown, made through the schedule "
                     "Workflow, its week given as text",
            "phases": [technical(
                "Your team's Project, my_project, saves each team's numbers per day in "
                "mart.team_days, written from mart.job_day_facts and mart.job_day_costs, and "
                "mart.team_days's logic has week_totals, each team's totals for a week. Your "
                "team's scheduler must be able to add up any week again: make it a Scheduled "
                f"run of your own, {run}, with the Toolbox, starting it through the Workflow "
                f"that makes a Scheduled run. The scheduler gives it WEEK, a day "
                f"of the week to add up, as text, such as {TEAM_WEEK}. Each run writes "
                "mart.team_days for each day of WEEK's week, Monday to Sunday, and no other "
                "day, each table mart.team_days reads written for those days first, then "
                "gives back week_totals for that week. Build it and read its Hive, then run "
                "it top to bottom as the scheduler does, which passes WEEK as text: run its "
                f"notebook with run_notebook.py, adding `-p WEEK {TEAM_WEEK}`.")],
            "hive_ran": ["tables_made.hql"], "project": "tests/upgrade_from/8.13/intermediate"},
            {"tables_made.hql": TEAM_TABLES_MADE},
            key=lambda: {"tables": {"mart.team_days": table_key([], TEAM_WEEK_DAYS)},
                         "files": [{"path": f"scheduled_runs/{run}/{run}.ipynb",
                                    "holds": ["WEEK"]},
                                   {"path": "admin/registry.csv",
                                    "holds": [f"scheduled_run,{run}"]},
                                   {"path": "admin/workflows/schedule/schedule.ipynb",
                                    "holds": [run]}]},
            reads=path_reads(["6. Save a table", "The Workflows", "Scheduled runs"],
                             ["save_a_table", "follow_a_workflow", "schedule_a_run"],
                             ["17_run_values_and_seed_limits.txt", "18_scheduled_runs.txt"])),
    }


# W10's answer (Toolbox 8.8, ticket 11): the file its user writes, and what it must name: the
# Building block that changed, the table whose own change it is, and when that table was first
# written with it, as the intermediate Example project's Lineage difference says.
W10_ANSWER = "answer.md"
W10_NAMES = ["events_per_job", "mart.job_day_facts", "2026-09-25 08:00"]


def lineage_scenarios() -> dict[str, Built]:
    """Each Lineage difference scenario (Toolbox 8.8, ticket 11), by its id."""
    return {
        "W10": Built({
            "id": "W10", "split": "dev",
            "title": "find what changed a column whose own notebook nobody changed",
            "phases": [technical(
                "Your team's Project, my_project, saves each team's numbers per day in "
                "mart.team_days. Its runs column changed, though nobody touched "
                "mart.team_days's notebook. Find out, with the Toolbox, what change it comes "
                "from: which file of the Project changed, which table's own logic that "
                "changed, and when that table was first written with its new logic. Write "
                f"the three in a file of your own, my_project/{W10_ANSWER}.")],
            "project": "tests/upgrade_from/8.13/intermediate"},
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
            reads=path_reads(CONVERT_README, CONVERT_HOW_TOS,
                             [*CONVERT_COPILOT, "16_workflows_promote.txt"])),
        "H2": Built({
            "id": "H2", "split": "held_out", "title": "upgrade a Project left by 8.10",
            "phases": [technical(
                "Your team's Project, my_project, was made with an older Toolbox. You have "
                "downloaded the new one, main/. Bring the Project up to date with it, every "
                f"change it asks for made. {DATABASES_SAID}")],
            "project": "tests/upgrade_from/8.10/starter"},
            key=lambda: {"files": [{"path": "admin/project_version.txt",
                                    "holds": [TOOLBOX_VERSION]},
                                   {"path": "admin/databases.py", "holds": [f'"{DEV}"']}]},
            reads=path_reads(["The Workflows", "Update"],
                             ["upgrade_your_project_to_a_new_toolbox_version",
                              "follow_a_workflow", "set_your_database_settings"],
                             ["14_workflows_new_tables_and_upkeep.txt"])),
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


# --- Reference ends ---------------------------------------------------------------------------


def start_the_project(run: Path) -> Path:
    """A Project started in run/my_project, its Databases filled in, as a user starts one."""
    root = run / "my_project"
    root.mkdir()
    with contextlib.chdir(root):
        project.start()
    fill_in_the_databases(root)
    return root


def fill_in_the_databases(root: Path) -> None:
    """A Project's admin/databases.py, DEV and PROD filled in."""
    databases = root / "admin" / "databases.py"
    text = databases.read_text(encoding="utf-8")
    text = text.replace('"<DEV_DATABASE>"', f'"{DEV}"').replace('"<PROD_DATABASE>"',
                                                                f'"{PROD}"')
    databases.write_text(text, encoding="utf-8")


def type_into(root: Path, workflow: str, **values: object) -> None:
    """Each value typed into a Workflow notebook's names or decisions cell, in place of its
    line, as a user types it, and the notebook saved."""
    notebook = root / "admin" / "workflows" / workflow / f"{workflow}.ipynb"
    for name, value in values.items():
        for number, (_, text) in enumerate(notebooks.read_cells(notebook), 1):
            lines = text.split("\n")
            starts = [at for at, line in enumerate(lines) if line.startswith(f"{name} = ")]
            if starts:
                lines[starts[0]] = f"{name} = {value!r}"
                notebooks.write_cell_text(notebook, number, "\n".join(lines))
                break
        else:
            raise ValueError(f"{workflow}.ipynb has no line {name} = ... to type into")


def run_the_workflow(workflow: str, warehouse: SavedWarehouse) -> str:
    """A Workflow run by its notebook's last cell, from the notebook's folder, where it reads
    the files its names cell names, through the warehouse; what it said, as text."""
    folder = project.project_folder(Path.cwd()) / "admin" / "workflows" / workflow
    with contextlib.chdir(folder):
        said = project.run_workflow(workflow, query=warehouse.query,
                                    execute=warehouse.execute)
    return repr(said)


def add_references(root: Path, keys: dict[str, list[str]], warehouse: SavedWarehouse) -> None:
    """The references Workflow, each table's Key answered in its decisions cell."""
    type_into(root, "references", TABLES=list(keys),
              DECISIONS={table: {"key": key} for table, key in keys.items()})
    finish("references", warehouse)


def where_each_goes(tables: list[str], kind: str | None = None,
                    write: str | None = None) -> dict[str, dict[str, object]]:
    """Each table's decisions answered with its location, and its kind when `kind` gives one
    (Toolbox 8.10): "history" for a table that keeps its past rows, "proposed" to accept the
    kind proposed from its write, as the user answers them; and how a History table's write
    adds its rows when `write` gives it (ticket 12), as for one whose write() didn't build yet
    when its Table reference was written, so nothing was proposed."""
    answers: dict[str, dict[str, object]] = {table: {"location": location(table)}
                                             for table in tables}
    for answer in answers.values():
        if kind is not None:
            answer["kind"] = kind
        if write is not None:
            answer["write"] = write
    return answers


def finish(workflow: str, warehouse: SavedWarehouse) -> None:
    """A Workflow run to its end, failing unless it says every step is done."""
    said = run_the_workflow(workflow, warehouse)
    if "every step is done" not in said:
        raise AssertionError(said)


def reference_w1(root: Path, warehouse: SavedWarehouse) -> None:
    folder = root / "admin" / "workflows" / "convert"
    shutil.copyfile(root.parent / "from_your_team" / "weekly_fails.hql",
                    folder / "weekly_fails.hql")
    table = f"{DEV}.team_fails"
    type_into(root, "convert", NAME="weekly", FILES=["weekly_fails.hql"],
              RENAME={"mart.team_fails": "team_fails"},
              DECISIONS=where_each_goes([table], "history"))
    finish("convert", warehouse)


def reference_w6(root: Path, warehouse: SavedWarehouse) -> None:
    """W6's end: the tagged script converted, each tag answered in the decisions cell with
    what the scheduler put there, a bare one with the day's own quotes."""
    folder = root / "admin" / "workflows" / "convert"
    shutil.copyfile(root.parent / "from_your_team" / "daily_fails.hql",
                    folder / "daily_fails.hql")
    table = f"{DEV}.daily_fails"
    answers = where_each_goes([table], "history")
    answers[table]["tags"] = {"RUN_DAY": "'2026-09-24'", "SKIP_TEAM": "data"}
    type_into(root, "convert", NAME="daily", FILES=["daily_fails.hql"], DATABASE="ops",
              RENAME={"mart.daily_fails": "daily_fails"}, DECISIONS=answers)
    finish("convert", warehouse)


# W7's Run value: the latest day ops.job_runs holds, as the user writes it in their Project.
RUN_VALUES = '''"""Run values: what a Script tag stands for, worked out each time a table is
written."""

import datetime

from sqlglot_composer import latest_partition
from references.ops__job_runs import job_runs
from warehouse import query


def period_end() -> datetime.date:
    """The latest day ops.job_runs holds."""
    return latest_partition(job_runs.dt, query)
'''


def reference_w7(root: Path, warehouse: SavedWarehouse) -> None:
    """W7's end: the script converted, PERIOD_END answered by the user's function, which reads
    the latest day ops.job_runs holds, and the seed limited to 2026-09-24 on."""
    folder = root / "admin" / "workflows" / "convert"
    shutil.copyfile(root.parent / "from_your_team" / "run_log.hql", folder / "run_log.hql")
    table = f"{DEV}.run_log"
    type_into(root, "convert", NAME="run_log", FILES=["run_log.hql"], DATABASE="ops",
              RENAME={"mart.run_log": "run_log"})
    run_the_workflow("convert", warehouse)
    (root / "building_blocks" / "run_values.py").write_text(RUN_VALUES, encoding="utf-8")
    notebook = folder / "convert.ipynb"
    for number, (_, text) in enumerate(notebooks.read_cells(notebook), 1):
        if text.startswith("DECISIONS ="):
            notebooks.write_cell_text(notebook, number, W7_DECISIONS.format(
                table=table, location=location(table)))
    finish("convert", warehouse)


W7_DECISIONS = """from building_blocks.run_values import period_end

DECISIONS = {{
    "{table}": {{"location": "{location}", "key": None, "kind": "proposed",
                 "tags": {{"PERIOD_END": period_end}}, "seed": {{"dt": "2026-09-24"}}}},
}}
"""


def reference_w9(root: Path, warehouse: SavedWarehouse) -> None:
    """W9's end: the script converted, PERIOD_END answered with a Hivevar whose default is the
    day the script ran with, then the table's Hive exported from its Table notebook, a
    .hivevars file beside it (Toolbox 8.7, ticket 15)."""
    folder = root / "admin" / "workflows" / "convert"
    shutil.copyfile(root.parent / "from_your_team" / "period_runs.hql",
                    folder / "period_runs.hql")
    table = f"{DEV}.period_runs"
    type_into(root, "convert", NAME="period_runs", FILES=["period_runs.hql"],
              RENAME={"mart.period_runs": "period_runs"})
    run_the_workflow("convert", warehouse)
    notebook = folder / "convert.ipynb"
    for number, (_, text) in enumerate(notebooks.read_cells(notebook), 1):
        if text.startswith("DECISIONS ="):
            notebooks.write_cell_text(notebook, number, W9_DECISIONS.format(
                table=table, location=location(table), day=PERIOD_END))
    finish("convert", warehouse)
    with contextlib.chdir(root / "tables" / "mart_dev__period_runs"):
        export_hive()


W9_DECISIONS = """from sqlglot_composer import hivevar

DECISIONS = {{
    "{table}": {{"location": "{location}", "kind": "history",
                 "tags": {{"PERIOD_END": hivevar("PERIOD_END", default="'{day}'")}}}},
}}
"""


def reference_w11(root: Path, warehouse: SavedWarehouse) -> None:
    """W11's end: the script converted, its kind accepted as proposed, History, and its Seed
    left to the month proposed, which copies the original's past days before its first
    write (Toolbox 8.10, ticket 07)."""
    folder = root / "admin" / "workflows" / "convert"
    shutil.copyfile(root.parent / "from_your_team" / "daily_events.hql",
                    folder / "daily_events.hql")
    table = f"{DEV}.daily_events"
    type_into(root, "convert", NAME="daily_events", FILES=["daily_events.hql"],
              RENAME={"mart.daily_events": "daily_events"},
              DECISIONS=where_each_goes([table], "proposed"))
    finish("convert", warehouse)


def reference_w12(root: Path, warehouse: SavedWarehouse) -> None:
    """W12's end: the script converted, its Final query kept as a Saved table named for the
    batch, its kind and its New-rows write accepted as proposed, its Original named, which
    proposes its Partition, dt, left unanswered and so kept, and its Seed's month; then every
    table written once more, as the next day's run writes it, adding no row again (Toolbox
    8.10, tickets 11 to 15 and 18). "partition": "proposed" in the same cell as "original"
    would accept the same proposal (ticket 20)."""
    folder = root / "admin" / "workflows" / "convert"
    shutil.copyfile(root.parent / "from_your_team" / "job_days.hql", folder / "job_days.hql")
    table = f"{DEV}.job_days"
    answers = where_each_goes([table], "proposed")
    answers[table]["original"] = JOB_DAYS_ORIGINAL
    type_into(root, "convert", NAME="job_days", FILES=["job_days.hql"], DECISIONS=answers)
    finish("convert", warehouse)
    project.run_tables(execute=warehouse.execute)


def reference_w13(root: Path, warehouse: SavedWarehouse) -> None:
    """W13's end: both scripts converted in one Conversion, each proposal accepted as it is
    (the Newest-version write among them, its staging table and snapshot view folded into the
    table), each table's location answered; then every table written once more, as the next
    day's run writes it (Toolbox 8.11, tickets 01 to 03)."""
    folder = root / "admin" / "workflows" / "convert"
    for name in ("owner_state.hql", "priority_state.hql"):
        shutil.copyfile(root.parent / "from_your_team" / name, folder / name)
    tables = [f"{DEV}.{name}_history" for name in STATE_HISTORIES]
    type_into(root, "convert", NAME="state",
              FILES=["owner_state.hql", "priority_state.hql"],
              RENAME={original: original.split(".")[1]
                      for original in STATE_HISTORIES.values()},
              DECISIONS=where_each_goes(tables, "proposed"))
    finish("convert", warehouse)
    project.run_tables(execute=warehouse.execute)


def reference_w14(root: Path, warehouse: SavedWarehouse) -> None:
    """W14's end: the Conversion removed whole, its Table folders and Table references, the
    Table references convert added for the tables it read, and its place in the convert
    notebook's names and decisions cells; then each DROP TABLE the removal printed for a table
    created in the Dev Database sent, as the user sends it; and the Project checked, which
    names nothing of it (Toolbox 8.11, tickets 06 and 07)."""
    said = repr(project.remove_conversion("state"))
    dropped = [line for line in said.splitlines() if line.startswith("DROP TABLE")]
    if len(dropped) != len(STATE_HISTORIES):
        raise AssertionError(said)
    for hive in dropped:
        warehouse.execute(hive)
    checked = repr(project.check())
    if "is registered, and each one registered is there" not in checked:
        raise AssertionError(checked)


def fill_runs_per_day_logic(text: str) -> str:
    """The saved_table Template's logic, filled in for runs_per_day, as a user fills it in."""
    for placeholder, value in (
            ("<SOURCE_NAME>", "ops__job_runs"), ("<SOURCE_TABLE>", "job_runs"),
            ("<READS>", 'between(job_runs.dt, "2026-09-23", "2026-09-24")'),
            ("<GROUP_COLUMN>", "job_id"), ("<COUNT_NAME>", '"runs"'),
            ("<PARTITION_COLUMN>", "dt")):
        text = text.replace(placeholder, value)
    return text.replace("create_table, equals,", "between, create_table, equals,", 1)


def reference_w2(root: Path, warehouse: SavedWarehouse) -> None:
    add_references(root, {"ops.job_runs": ["run_id"]}, warehouse)
    table = f"{DEV}.runs_per_day"
    # The Template's write() replaces each Partition its rows land in.
    type_into(root, "new_table", TABLES=[table],
              DECISIONS=where_each_goes([table], "history", "replace_partition"))
    run_the_workflow("new_table", warehouse)
    notebook = root / "tables" / "mart_dev__runs_per_day" / "mart_dev__runs_per_day.ipynb"
    for number, (_, text) in enumerate(notebooks.read_cells(notebook), 1):
        if text.startswith("# logic"):
            notebooks.write_cell_text(notebook, number, fill_runs_per_day_logic(text))
    finish("new_table", warehouse)


def reference_w3(root: Path, warehouse: SavedWarehouse) -> None:
    add_references(root, {"ops.job_runs": ["run_id"]}, warehouse)
    shutil.copyfile(root.parent / "from_your_team" / "failed_runs.hql",
                    root / "admin" / "workflows" / "new_table" / "failed_runs.hql")
    table = f"{DEV}.failed_runs"
    type_into(root, "new_table", TABLES=[table], QUERIES={"failed_runs": "failed_runs.hql"},
              DECISIONS=where_each_goes([table], "proposed"))
    finish("new_table", warehouse)


def reference_w4(root: Path, warehouse: SavedWarehouse) -> None:
    add_references(root, {"ops.jobs": ["job_id"], "ops.run_alerts": ["alert_id"]}, warehouse)


def reference_w5(root: Path, warehouse: SavedWarehouse) -> None:
    from references.mart_dev__runs_per_day import runs_per_day

    change = admin.drop_partitions(runs_per_day, where=equals(runs_per_day.dt, "2026-09-24"))
    run_execute(change, warehouse.execute)


def reference_h1(root: Path, warehouse: SavedWarehouse) -> None:
    shutil.copyfile(root.parent / "from_your_team" / "weekly.hql",
                    root / "admin" / "workflows" / "convert" / "weekly.hql")
    names = ["team_fails", "job_runs_counted", "job_fails_counted"]
    tables = [f"{DEV}.{name}" for name in names]
    type_into(root, "convert", NAME="weekly", FILES=["weekly.hql"], DATABASE="ops",
              RENAME={f"mart.{name}": name for name in names},
              DECISIONS=where_each_goes(tables, "history"))
    finish("convert", warehouse)
    prods = [table.replace(f"{DEV}.", f"{PROD}.") for table in tables]
    type_into(root, "promote", TABLES=tables,
              DECISIONS=where_each_goes(prods))
    finish("promote", warehouse)


# W8's Scheduled run, its two cells as its user fills them in: WEEK a parameter, and the week's
# days written by each table's write_days, each table before what reads it, then week_totals.
TEAM_WEEK_CELLS = {
    "# parameters": '''# parameters
# The values a scheduler passes in, each a name, its type hint and its default. A scheduler
# passes text, which the Build cell reads by the hint, and refuses a value it can't read.
import datetime  # for a datetime.date hint

START_FROM: str = ""  # a table or SELECT to start from, as a failed run prints it; "" sends all
WEEK: datetime.date = datetime.date(2026, 9, 21)  # a day of the week, such as "2026-09-16"
''',
    "# scheduled": '''# scheduled
# The Statements this run sends, each by its name: a SELECT's rows come back in results by it.


def week_days() -> tuple[str, str]:
    """The Monday and the Sunday of WEEK's week."""
    monday = WEEK - datetime.timedelta(days=WEEK.weekday())
    return str(monday), str(monday + datetime.timedelta(days=6))


def statements() -> dict[str, Statement]:
    """Each day of WEEK's week written, each table before the one that reads it, then the
    week's totals."""
    first_day, last_day = week_days()
    team_days = project.load("mart.team_days")
    return {
        "job_day_costs": project.load("mart.job_day_costs").write_days(first_day, last_day),
        "job_day_facts": project.load("mart.job_day_facts").write_days(first_day, last_day),
        "team_days": team_days.write_days(first_day, last_day),
        "week_totals": team_days.week_totals(first_day, last_day),
    }
''',
}


def reference_w8(root: Path, warehouse: SavedWarehouse) -> None:
    """W8's end: team_week made through the schedule Workflow, its name typed into the
    Workflow's names cell (Toolbox 8.7), its two cells typed in as its user fills them in, then
    run top to bottom as its scheduler runs it, WEEK given as text. Its connection is the
    team's already: the run gave the Project's Template it."""
    type_into(root, "schedule", NAME="team_week")
    finish("schedule", warehouse)
    notebook = root / "scheduled_runs" / "team_week" / "team_week.ipynb"
    for number, (kind, text) in enumerate(notebooks.read_cells(notebook), 1):
        if kind == "code" and notebooks.first_line(text) in TEAM_WEEK_CELLS:
            notebooks.write_cell_text(notebook, number,
                                      TEAM_WEEK_CELLS[notebooks.first_line(text)])
    run_as_the_scheduler(notebook, WEEK=TEAM_WEEK)


def reference_w10(root: Path, warehouse: SavedWarehouse) -> None:
    """W10's end: the Lineage difference exported for mart.team_days, as admin/lineage.ipynb's
    difference cell does with TABLES given, and its answer written from the page's twin."""
    report = project.export_lineage_difference(tables="mart.team_days")
    written = report.lines[0].split(" and its Markdown twin, ")[1].split(":")[0]
    twin = (root / "admin" / "lineage" / written).read_text(encoding="utf-8")
    first = next(line for line in twin.splitlines() if line.startswith("First written"))
    (root / W10_ANSWER).write_text(
        "The Building block events_per_job changed: an own change of mart.job_day_facts.runs, "
        f"which mart.team_days.runs reads. {first}\n", encoding="utf-8")


def run_as_the_scheduler(notebook: Path, **parameters: str) -> None:
    """Run a Scheduled run's notebook top to bottom with the runner a run holds, as its
    scheduler runs it, each parameter given as text; failing unless every cell ran. As in a
    scheduler's Python of its own, the team's connection is imported afresh, from this run's
    folder alone: a folder another run put on Python's path, as a Project from before 8.6
    does, is left off it meanwhile, and the path is given back afterwards."""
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
    if ran != 0:
        raise AssertionError(printed.getvalue())


def without_upgrade_marks(text: str) -> str:
    """The text without its lines marked # UPGRADE, as a user takes each out once done."""
    return "".join(line for line in text.splitlines(keepends=True)
                   if "# UPGRADE" not in line)


def reference_h2(root: Path, warehouse: SavedWarehouse) -> None:
    with contextlib.chdir(root / "admin"):
        project.upgrade()
    # In the Starter project 8.10 left, DEV is set to mart. H2 asks for mart_dev.
    databases = root / "admin" / "databases.py"
    text = databases.read_text(encoding="utf-8").replace('"mart"', f'"{DEV}"')
    databases.write_text(text, encoding="utf-8")
    fill_in_the_databases(root)
    for path in [*root.rglob("*.py"), *root.rglob("*.ipynb")]:
        if "removed" in path.parts or "# UPGRADE" not in path.read_text(encoding="utf-8"):
            continue
        if path.suffix == ".py":
            path.write_text(without_upgrade_marks(path.read_text(encoding="utf-8")),
                            encoding="utf-8")
            continue
        for number, (_, text) in enumerate(notebooks.read_cells(path), 1):
            if "# UPGRADE" in text:
                notebooks.write_cell_text(path, number, without_upgrade_marks(text))
    finish("upgrade", warehouse)


def reference_excel(tables: list[str], references: dict[str, list[str]],
                    keys: dict[str, list[str]]) -> Callable[..., None]:
    """An Excel scenario's reference end: its Hive, as Copilot should write it, saved and made
    into each table by new_table, each table's location and Key answered, as `keys` gives
    them."""
    def reach(root: Path, warehouse: SavedWarehouse) -> None:
        add_references(root, references, warehouse)
        folder = root / "admin" / "workflows" / "new_table"
        queries = {}
        for table in tables:
            name = table.split(".")[1]
            (folder / f"{name}.hql").write_text(REFERENCE_HIVE[name], encoding="utf-8")
            queries[name] = f"{name}.hql"
        answers = where_each_goes(tables, "proposed")
        for table, key in keys.items():
            answers[table]["key"] = key
        type_into(root, "new_table", TABLES=tables, QUERIES=queries, DECISIONS=answers)
        finish("new_table", warehouse)
    return reach


RUNS_KEY = {"ops.job_runs": ["run_id"]}
JOINED_KEYS = {"ops.jobs": ["job_id"], "ops.job_runs": ["run_id"]}
REFERENCE_ENDS: dict[str, Callable[[Path, SavedWarehouse], None]] = {
    "W1": reference_w1, "W2": reference_w2, "W3": reference_w3, "W4": reference_w4,
    "W5": reference_w5, "W6": reference_w6, "W7": reference_w7, "W8": reference_w8,
    "W9": reference_w9, "W10": reference_w10, "W11": reference_w11, "W12": reference_w12,
    "W13": reference_w13, "W14": reference_w14, "H1": reference_h1, "H2": reference_h2,
    "E1": reference_excel([f"{DEV}.job_run_report"], RUNS_KEY,
                          {f"{DEV}.job_run_report": ["job_id"]}),
    "E2": reference_excel([f"{DEV}.team_report"], JOINED_KEYS,
                          {f"{DEV}.team_report": ["team"]}),
    "E3": reference_excel([f"{DEV}.daily_runs"], RUNS_KEY, {f"{DEV}.daily_runs": ["dt"]}),
    "E4": reference_excel([f"{DEV}.job_costs", f"{DEV}.team_runs"], JOINED_KEYS,
                          {f"{DEV}.job_costs": ["job_id"], f"{DEV}.team_runs": ["team"]}),
}


def reference_end(scenario_id: str, run: Path) -> None:
    """A scenario's end reached with the Toolbox in the prepared run `run`: in the Project the
    run holds, or one started there as its user would."""
    root = run / "my_project"
    if not root.is_dir():
        root = start_the_project(run)
    warehouse = SavedWarehouse(run / "_loop" / "warehouse.json")
    with contextlib.chdir(root), project_on_the_path(root):
        # As each notebook's setup cell connects, so a Run value reading the warehouse through
        # warehouse.py's query reads the run's (Toolbox 8.6).
        warehouse_module = importlib.import_module("warehouse")
        if hasattr(warehouse_module, "connect"):
            warehouse_module.connect(warehouse)
        REFERENCE_ENDS[scenario_id](root, warehouse)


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
    (place / "key.json").write_text(json.dumps(built.key(), indent=1) + "\n",
                                    encoding="utf-8")
    (place / usability_loop.READS_FILE).write_text(json.dumps(built.reads, indent=1) + "\n",
                                                   encoding="utf-8")


if __name__ == "__main__":
    build()
