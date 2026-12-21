"""Write the in-use 8.10 Project, `tests/in_use/8.10/`, and what 8.10 gave beside it.

The frozen Example projects in tests/upgrade_from/ are clean, generated Projects; a user's is
not. This writes a Project shaped like one used at work (Toolbox 8.13, ticket 05), made and used
by the 8.10 Toolbox as main held it, on the Example database's tables, so it runs offline:

    .venv/Scripts/python tools/in_use_project.py <toolbox_folder> tests/in_use/8.10

`<toolbox_folder>` holds 8.10's `sqlglot_composer/` and `example_database/`, such as a git
worktree of dev's 56e83658, whose Toolbox is main's 8.10 export: it goes first on Python's path,
so run this in a Python of its own, as above. It refuses an `<out_folder>` that holds anything,
and a record beside it, `<out_folder>.expected.json`, that is there already, so it writes over
nothing. It was run once, on dev; the fixture is frozen, as tests/upgrade_from/ is, and no test
writes it again. It runs no git and starts no process.

In the empty folder, as a user makes and uses a Project, with the clock pinned, it:

- starts the Project, fills in DEV and PROD in admin/databases.py, adds a Table reference for
  each of the Example database's nine tables and accepts each proposed Key in a decisions cell;
- makes the Building blocks the tables share, and a Run value, period_end;
- makes each Saved table in DEV_TABLES with new_table, fills in its logic, writes its Table
  reference from it and answers its Decisions; a cell of the user's own goes below some;
- converts a script someone else wrote, compares it and so finishes its batch, its History
  table seeded first; and converts a script of six Staging tables with no aliases, its
  Decisions answered in the convert notebook's decisions cell, comparing only some of its
  tables, so the batch is left half-compared;
- writes each table once, as admin/run_tables.ipynb does, promotes one into the Prod Database,
  and removes one, into admin/removed/;
- makes five Scheduled runs with the schedule Workflow and fills in their cells, one carrying
  the json.dumps workaround of 8.12 ticket 08's report, given a date for its Run value;
- exports each table's Hive beside its notebook, then runs each Scheduled run as a scheduler
  runs it, refusing if any fails, and records each table's Hive and each run's parameters and
  rows in `<out_folder>.expected.json`, the record tests/test_in_use_project.py compares an
  upgraded copy with, so CI needs no 8.10.
"""

from __future__ import annotations

import contextlib
import datetime
import io
import json
import shutil
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import FrameType, ModuleType

import pandas as pd

import notebook_runner

# The time the Project was made at, and when it was used after: each later step a day on.
MADE_AT = datetime.datetime(2026, 9, 24, 7, 0)
USED_AT = MADE_AT + datetime.timedelta(days=1)
PINNED_COMMIT = "nogit"  # what scripts_commit gives for a folder that isn't in git
# The Project's two Databases, as admin/databases.py names them.
DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev"}
PROD = {"database": "mart", "location_root": "/data/your_team/prod"}
# The Example database's last day, which the tables write.
LAST_DAY = "2026-09-24"
# Each notebook's line connect(...), filled in with the Example database.
EXAMPLE_CONNECTION = "import example_database\nconnect(example_database)"

# The Table references a user fills in after add_references: each table's line saying what one
# row is, and its Key, where accepting the proposed one isn't what the user did.
ONE_ROW = {
    "ops.jobs": "one row per job: its name, its team and its region.",
    "ops.job_runs": "one row per run of a job, on the day it ran.",
    "ops.run_alerts": "one row per alert a run raised.",
    "ops.scheduler_runs": "one row per run the scheduler started.",
    "ops.job_events": "one row per event of a run.",
    "ops.job_owners": "one row per job per day: its team and owner that day.",
    "ops.region_costs": "one row per job, region and day: its cost in cents.",
    "ops.region_budgets": "one row per job and region: its budget for a day.",
    "ops.team_notes": "one row per note a team wrote.",
}

# Each counting table, as the saved_table Template's logic counts: its name in DEV, the table it
# reads, by its file in references/, the rows it reads, the column each row is for, the
# count's name, and the column it is partitioned by, or None for none.
COUNTS = [
    ("runs_per_job", "ops__job_runs", 'equals(job_runs.dt, "2026-09-24")', "job_id", "runs",
     "dt"),
    ("runs_per_status", "ops__job_runs", 'equals(job_runs.dt, "2026-09-24")', "status",
     "runs", "dt"),
    ("alerts_per_severity", "ops__run_alerts", 'equals(run_alerts.dt, "2026-09-24")',
     "severity", "alerts", "dt"),
    ("alerts_per_run", "ops__run_alerts", 'equals(run_alerts.dt, "2026-09-24")', "run_id",
     "alerts", "dt"),
    ("events_per_job", "ops__job_events", 'equals(job_events.dt, "2026-09-24")', "job_id",
     "events", "dt"),
    ("jobs_per_owner_team", "ops__job_owners", 'equals(job_owners.dt, "2026-09-24")', "team",
     "jobs", "dt"),
    ("bills_per_job", "ops__region_costs", 'equals(region_costs.region, "eu")', "job_id",
     "bills", "region"),
    ("budgets_per_job", "ops__region_budgets", 'equals(region_budgets.region, "us")',
     "job_id", "budgets", "region"),
    ("notes_per_team", "ops__team_notes", None, "team", "notes", None),
    ("jobs_per_team", "ops__jobs", None, "team", "jobs", None),
    ("jobs_per_region", "ops__jobs", None, "region", "jobs", None),
]

# Each table whose logic the user wrote whole: its name in DEV and its logic cell.
WRITTEN = {
    "failed_runs": '''# logic
# 2. The logic: imports, the rows it reads, and functions only
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause, Statement, count_rows,
    create_table, statement,
)
from building_blocks.days import LAST_DAY, on_day
from building_blocks.failures import failed
from references.mart_dev__failed_runs import failed_runs
from references.ops__job_runs import job_runs

PARTITIONED_BY = ["dt"]


def create() -> Statement:
    """Step 1: create mart_dev.failed_runs from its Table reference, if it isn't there yet."""
    return create_table(failed_runs, may_exist=True)


def rows() -> list[Clause]:
    """The failed runs of each job on LAST_DAY."""
    return [
        SELECT(job_runs.job_id, AS(count_rows(), "failures"), job_runs.dt),
        FROM(job_runs),
        WHERE(on_day(job_runs.dt, LAST_DAY), failed(job_runs)),
        GROUP_BY(job_runs.job_id, job_runs.dt),
    ]


def preview() -> Statement:
    """Step 2: the rows write() would save."""
    return statement(*rows())


def write() -> Statement:
    """Step 3: save the rows, replacing the day they fill."""
    return statement(INSERT_OVERWRITE(failed_runs), *rows())
''',
    "run_minutes": '''# logic
# 2. The logic: imports, the rows it reads, and functions only
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause, Statement, create_table,
    statement, sum_of,
)
from building_blocks.days import LAST_DAY, on_day
from references.mart_dev__run_minutes import run_minutes
from references.ops__job_runs import job_runs

PARTITIONED_BY = ["dt"]


def create() -> Statement:
    """Step 1: create mart_dev.run_minutes from its Table reference, if it isn't there yet."""
    return create_table(run_minutes, may_exist=True)


def rows() -> list[Clause]:
    """The minutes each job's runs took on LAST_DAY."""
    return [
        SELECT(job_runs.job_id, AS(sum_of(job_runs.duration_mins), "minutes"), job_runs.dt),
        FROM(job_runs),
        WHERE(on_day(job_runs.dt, LAST_DAY)),
        GROUP_BY(job_runs.job_id, job_runs.dt),
    ]


def preview() -> Statement:
    """Step 2: the rows write() would save."""
    return statement(*rows())


def write() -> Statement:
    """Step 3: save the rows, replacing the day they fill."""
    return statement(INSERT_OVERWRITE(run_minutes), *rows())
''',
    "day_report": '''# logic
# 2. The logic: imports, the rows it reads, and functions only
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause, Statement, count_rows,
    create_table, equals, hivevar, script_tag, statement,
)
from references.mart_dev__day_report import day_report
from references.ops__job_runs import job_runs

# The day it reports, which the scheduler gives Hive as --hivevar RUN_DAY=...
TAGS = {"RUN_DAY": hivevar("RUN_DAY", default="'2026-09-24'")}

PARTITIONED_BY = []


def create() -> Statement:
    """Step 1: create mart_dev.day_report from its Table reference, if it isn't there yet."""
    return create_table(day_report, may_exist=True)


def rows() -> list[Clause]:
    """The runs of each status on the day RUN_DAY gives."""
    return [
        SELECT(job_runs.status, AS(count_rows(), "runs")),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, script_tag(TAGS["RUN_DAY"]))),
        GROUP_BY(job_runs.status),
    ]


def preview() -> Statement:
    """Step 2: the rows write() would save."""
    return statement(*rows())


def write() -> Statement:
    """Step 3: save the rows, replacing the whole table."""
    return statement(INSERT_OVERWRITE(day_report), *rows())
''',
    "period_runs": '''# logic
# 2. The logic: imports, the rows it reads, and functions only
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, Clause, Statement, at_most, create_table,
    script_tag, statement,
)
from building_blocks.run_values import period_end
from references.mart_dev__period_runs import period_runs
from references.ops__job_runs import job_runs

# The last day of the period, worked out each time the table is written.
TAGS = {"PERIOD_END": period_end}

PARTITIONED_BY = []


def create() -> Statement:
    """Step 1: create mart_dev.period_runs from its Table reference, if it isn't there yet."""
    return create_table(period_runs, may_exist=True)


def rows() -> list[Clause]:
    """Every run up to the period's last day."""
    return [
        SELECT(job_runs.run_id, job_runs.job_id, job_runs.status),
        FROM(job_runs),
        WHERE(at_most(job_runs.dt, script_tag(TAGS["PERIOD_END"]))),
    ]


def preview() -> Statement:
    """Step 2: the rows write() would save."""
    return statement(*rows())


def write() -> Statement:
    """Step 3: save the rows, replacing the whole table."""
    return statement(INSERT_OVERWRITE(period_runs), *rows())
''',
    "busy_jobs": '''# logic
# 2. The logic: imports, the rows it reads, and functions only
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, Clause, Statement, at_least, create_table,
    equals, statement,
)
from references.mart_dev__busy_jobs import busy_jobs
from references.mart_dev__runs_per_job import runs_per_job

PARTITIONED_BY = ["dt"]


def create() -> Statement:
    """Step 1: create mart_dev.busy_jobs from its Table reference, if it isn't there yet."""
    return create_table(busy_jobs, may_exist=True)


def rows() -> list[Clause]:
    """The jobs that ran at least once a day, from mart_dev.runs_per_job."""
    return [
        SELECT(runs_per_job.job_id, runs_per_job.runs, runs_per_job.dt),
        FROM(runs_per_job),
        WHERE(equals(runs_per_job.dt, "2026-09-24"), at_least(runs_per_job.runs, 1)),
    ]


def preview() -> Statement:
    """Step 2: the rows write() would save."""
    return statement(*rows())


def write() -> Statement:
    """Step 3: save the rows, replacing the days they fill."""
    return statement(INSERT_OVERWRITE(busy_jobs), *rows())
''',
}

# The cells a user added below a Table notebook's own, by the table's name in DEV.
ADDED_CELLS = {
    "runs_per_job": "# My check: the busiest job of the day, by hand\n"
                    "run_query(preview(), query).sort_values(\"runs\").tail(1)",
    "failed_runs": "# Asked by the ops team, 2026-09-24: how many failed in all\n"
                   "run_query(preview(), query)[\"failures\"].sum()",
}

# The script someone else wrote that the user converted and finished: the batch's name, its
# Hive, and the name it got in DEV; and its original's Partitions, as SHOW PARTITIONS lists
# them.
FINISHED_BATCH = ("daily_failures", """-- Failed runs per day, as the ops team wrote it
INSERT OVERWRITE TABLE ops_reports.daily_failures PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.run_id, r.duration_mins
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED'
""", "daily_failures")
ORIGINAL_PARTITIONS = ["dt=2026-09-23", "dt=2026-09-24"]

# The script of six Staging tables, written with no aliases, which the user converted and
# compared only in part (the 8.12 map's Q3): the batch's name and its Hive.
OPEN_BATCH = ("team_day", """-- The team day report, as the reporting team wrote it
CREATE TABLE ops_reports.stg_runs AS
SELECT job_runs.run_id, job_runs.job_id, job_runs.status, job_runs.duration_mins
FROM ops.job_runs
WHERE job_runs.dt = '2026-09-24';

CREATE TABLE ops_reports.stg_jobs AS
SELECT jobs.job_id, jobs.team
FROM ops.jobs;

CREATE TABLE ops_reports.stg_alerts AS
SELECT run_alerts.run_id, COUNT(*) AS alerts
FROM ops.run_alerts
WHERE run_alerts.dt = '2026-09-24'
GROUP BY run_alerts.run_id;

CREATE TABLE ops_reports.stg_events AS
SELECT job_events.job_id, COUNT(*) AS events
FROM ops.job_events
WHERE job_events.dt = '2026-09-24'
GROUP BY job_events.job_id;

CREATE TABLE ops_reports.stg_run_jobs AS
SELECT stg_runs.run_id, stg_runs.job_id, stg_jobs.team, stg_runs.duration_mins
FROM ops_reports.stg_runs
JOIN ops_reports.stg_jobs ON stg_runs.job_id = stg_jobs.job_id;

CREATE TABLE ops_reports.stg_run_alerts AS
SELECT stg_run_jobs.run_id, stg_run_jobs.job_id, stg_run_jobs.team,
       stg_run_jobs.duration_mins, COALESCE(stg_alerts.alerts, 0) AS alerts
FROM ops_reports.stg_run_jobs
LEFT JOIN ops_reports.stg_alerts ON stg_run_jobs.run_id = stg_alerts.run_id;

INSERT OVERWRITE TABLE ops_reports.team_day
SELECT stg_run_alerts.team, COUNT(*) AS runs, SUM(stg_run_alerts.duration_mins) AS minutes,
       SUM(stg_run_alerts.alerts) AS alerts, SUM(stg_events.events) AS events
FROM ops_reports.stg_run_alerts
LEFT JOIN ops_reports.stg_events ON stg_run_alerts.job_id = stg_events.job_id
GROUP BY stg_run_alerts.team;
""")
# The tables of the open batch the user compared, by their name in DEV.
COMPARED = ["stg_jobs_ops_reports", "stg_runs_ops_reports"]

# The table promoted into PROD, and the one removed, by their names in DEV.
PROMOTED = "jobs_per_team"
REMOVED = "jobs_per_region"

# Each Scheduled run: its name, the parameters a scheduler passes it, as text, and its cells,
# each written over the Template's cell with the same first line, # parameters, # scheduled,
# the Build cell's or the Run cell's.
BUILD_CELL = "# Build: the Statements, in order, and their Hive, printed; nothing sent"
RUN_CELL = "# Run: each one sent, in the build's order"
SCHEDULED_RUNS = {
    "daily_runs": ({"DAY": "2026-09-24"}, {
        "# parameters": '''# parameters
START_FROM: str = ""  # a table to start from, as a run that failed prints it; "" sends all
DAY: str = "2026-09-24"  # the day whose runs it lists
''',
        "# scheduled": '''# scheduled
from sqlglot_composer import FROM, SELECT, WHERE, equals
from references.ops__job_runs import job_runs


def statements() -> dict[str, Statement]:
    """The day's run tables written, then the day's runs."""
    return {
        "runs_per_job": project.load("mart_dev.runs_per_job").write(),
        "busy_jobs": project.load("mart_dev.busy_jobs").write(),
        "runs_per_status": project.load("mart_dev.runs_per_status").write(),
        "day_runs": statement(SELECT(job_runs.run_id, job_runs.job_id, job_runs.status),
                              FROM(job_runs), WHERE(equals(job_runs.dt, DAY))),
    }
''',
    }),
    "alerts_daily": ({}, {
        "# parameters": '''# parameters
START_FROM: str = ""  # a table to start from, as a run that failed prints it; "" sends all
''',
        "# scheduled": '''# scheduled
def statements() -> dict[str, Statement]:
    """The alert tables written, then the day's alerts by severity."""
    return {
        "alerts_per_run": project.load("mart_dev.alerts_per_run").write(),
        "alerts_per_severity": project.load("mart_dev.alerts_per_severity").write(),
        "severities": project.load("mart_dev.alerts_per_severity").preview(),
    }
''',
    }),
    "period_close": ({"RUN_DATE": "2026-09-24"}, {
        "# parameters": '''# parameters
import datetime  # for a datetime.date hint

START_FROM: str = ""  # a table to start from, as a run that failed prints it; "" sends all
RUN_DATE: datetime.date = datetime.date(2026, 9, 24)  # the period's last day
''',
        "# scheduled": '''# scheduled
def statements() -> dict[str, Statement]:
    """The period's runs written, then read back from their logic."""
    return {
        "period_runs": project.load("mart_dev.period_runs").write(),
        "failed_runs": project.load("mart_dev.failed_runs").write(),
        "period": project.load("mart_dev.period_runs").preview(),
    }
''',
        BUILD_CELL: f'''{BUILD_CELL}
built = project.build_run(statements, run_values={{"period_end": f"'{{RUN_DATE}}'"}},
                          leave_out=[])
''',
        RUN_CELL: '''# Run: temporarily serialize Python date/datetime values in run metadata.
import datetime
import json

original_dumps = json.dumps

def dumps_with_dates(obj, *args, **kwargs):
    def serialize(value):
        if isinstance(value, (datetime.date, datetime.datetime)):
            return value.isoformat()
        raise TypeError(
            f"Object of type {type(value).__name__} "
            "is not JSON serializable"
        )

    kwargs.setdefault("default", serialize)
    return original_dumps(obj, *args, **kwargs)

try:
    json.dumps = dumps_with_dates
    results = built.run(query, execute)
finally:
    json.dumps = original_dumps
''',
    }),
    "day_report": ({"RUN_DAY": "2026-09-23"}, {
        "# parameters": '''# parameters
START_FROM: str = ""  # a table to start from, as a run that failed prints it; "" sends all
RUN_DAY: str = "2026-09-24"  # the day the report is of
''',
        "# scheduled": '''# scheduled
from sqlglot_composer import unchecked_hive


def statements() -> dict[str, Statement]:
    """The day's report written, its statistics computed, and its rows read."""
    return {
        "day_report": project.load("mart_dev.day_report").write(),
        "statistics": unchecked_hive("ANALYZE TABLE mart_dev.day_report COMPUTE STATISTICS"),
        "report": project.load("mart_dev.day_report").preview(),
    }
''',
        BUILD_CELL: f'''{BUILD_CELL}
built = project.build_run(statements, run_values={{}}, leave_out=[],
                          hivevars={{"RUN_DAY": RUN_DAY}})
''',
    }),
    "team_costs": ({"REGION": "eu"}, {
        "# parameters": '''# parameters
START_FROM: str = ""  # a table to start from, as a run that failed prints it; "" sends all
REGION: str = "eu"  # the region whose bills it lists
''',
        "# scheduled": '''# scheduled
from sqlglot_composer import FROM, GROUP_BY, SELECT, WHERE, AS, equals, sum_of
from references.ops__region_costs import region_costs


def statements() -> dict[str, Statement]:
    """The cost tables written, then the region's cost per job."""
    return {
        "bills_per_job": project.load("mart_dev.bills_per_job").write(),
        "budgets_per_job": project.load("mart_dev.budgets_per_job").write(),
        "team_day": project.load("mart_dev.team_day_ops_reports").write(),
        "costs": statement(
            SELECT(region_costs.job_id, AS(sum_of(region_costs.cost_cents), "cost_cents")),
            FROM(region_costs),
            WHERE(equals(region_costs.region, REGION)),
            GROUP_BY(region_costs.job_id),
        ),
    }
''',
    }),
}

# The Building blocks the tables share, each written over the file new_block wrote.
BLOCKS = {
    "days": '''"""days - the day the Project's tables write, and the condition naming it.

Why: every table of the Project writes the Example database's last day, named once here.
"""

from sqlglot_composer import Column, Condition, equals

LAST_DAY = "2026-09-24"


def on_day(column: Column, day: str) -> Condition:
    """The rows of `day`, by its day column."""
    return equals(column, day)
''',
    "failures": '''"""failures - what a failed run is, as the ops team counts one.

Why: the tables that count failures count them alike.
"""

from sqlglot_composer import Condition, Table, equals


def failed(runs: Table) -> Condition:
    """The runs of ops.job_runs that failed."""
    return equals(runs.status, "FAILED")
''',
}


class NotWritten(RuntimeError):
    """A step of making or using the Project didn't give what a user saw it give."""


# --- In the Project's folder, on the 8.10 Toolbox --------------------------------------------


def pin(clock: list[datetime.datetime]) -> None:
    """Pin what would differ between computers, by assigning over four of the 8.10 Toolbox's own
    names, as a test's monkeypatch does, since 8.10 has no setting for any of them:

    - `unchecked.now`, the time an Unchecked statement and a log line name: `clock[0]`, which
      write_project moves on a day;
    - `lineage.scripts_commit`, the commit a lineage names: PINNED_COMMIT, as no git runs;
    - `lineage.calling_file`, the script a lineage names: none, as it would name this tool;
    - `lineage._version`, private, the version a lineage's footer names, sqlglot's with it:
      the Toolbox's alone, so another sqlglot writes the same pages.
    """
    import sqlglot_composer
    from sqlglot_composer import unchecked
    from sqlglot_composer.lineage import graph as lineage

    def pinned_now() -> datetime.datetime:
        return clock[0]

    def pinned_commit(_folder: Path) -> str:
        return PINNED_COMMIT

    def no_calling_file(_frame: FrameType) -> None:
        return None

    def pinned_version() -> str:
        return f"sqlglot Composer {sqlglot_composer.TOOLBOX_VERSION}"

    unchecked.now = pinned_now
    lineage.scripts_commit = pinned_commit
    lineage.calling_file = no_calling_file
    lineage._version = pinned_version


def dev(table: str) -> str:
    """A table's name in DEV."""
    return f"{DEV['database']}.{table}"


def stem(name: str) -> str:
    """A table's file name, db__table: "mart_dev.busy_jobs" gives "mart_dev__busy_jobs"."""
    return name.replace(".", "__", 1)


def table_name(file_stem: str) -> str:
    """The table a file name names, as stem() wrote it: "mart_dev__busy_jobs" gives
    "mart_dev.busy_jobs"."""
    return file_stem.replace("__", ".", 1)


def replaced(text: str, old: str, new: str) -> str:
    """`text` with `old` replaced once, refusing if it isn't there."""
    if old not in text:
        raise NotWritten(f"{old!r} isn't in the text it fills in: the 8.10 Toolbox wrote "
                         "something else.")
    return text.replace(old, new, 1)


def project_query(rows_of: dict[str, str]) -> Callable[[str], pd.DataFrame]:
    """The query of a user whose warehouse holds the Example database, the originals a
    Conversion copies and its dev tables: each table of `rows_of` read as the rows of its
    query, an original's SHOW PARTITIONS answered with ORIGINAL_PARTITIONS and a dev table's
    with none, as it is new."""
    import example_database

    def query(hive: str) -> pd.DataFrame:
        words = hive.split()
        if [word.upper() for word in words[:2]] == ["SHOW", "PARTITIONS"]:
            table = words[-1].strip("`;")
            if not table.startswith("ops."):
                given = [] if table.startswith(DEV["database"]) else ORIGINAL_PARTITIONS
                return pd.DataFrame({"partition": given})
        return example_database.query(read_through(hive, rows_of))
    return query


def read_through(hive: str, rows_of: dict[str, str]) -> str:
    """`hive` with each table of `rows_of` it reads replaced by the query of its rows.

    One table's rows may read another of `rows_of` (a Staging table's dev copy reads the one
    before it), so each pass replaces one more step of such a chain. A chain is at most as long
    as `rows_of`, so that many passes reach its end: a bound, so rows that named their own
    table would stop there rather than loop.
    """
    for _ in rows_of:
        for name, rows in rows_of.items():
            hive = hive.replace(name, f"({rows})")
    return hive


def write_project(clock: list[datetime.datetime]) -> None:
    """Make and use the Project in the empty folder this Python works in."""
    from sqlglot_composer import project

    pin(clock)
    project.start()
    databases = Path("admin/databases.py")
    text = databases.read_text(encoding="utf-8")
    text = replaced(text, '"<DEV_DATABASE>"', f'"{DEV["database"]}"')
    text = replaced(text, '"<DEV_LOCATION_ROOT>"', f'"{DEV["location_root"]}"')
    text = replaced(text, '"<PROD_DATABASE>"', f'"{PROD["database"]}"')
    text = replaced(text, '"<PROD_LOCATION_ROOT>"', f'"{PROD["location_root"]}"')
    databases.write_text(text, encoding="utf-8")
    add_references()
    add_blocks()
    add_counting_tables()
    add_written_tables()
    connect_each_notebook()
    convert_finished_batch()
    convert_open_batch()
    clock[0] = USED_AT
    use_the_tables()
    add_scheduled_runs()
    connect_each_notebook()
    export_each_hive()


def add_references() -> None:
    """A Table reference for each of the Example database's tables, each proposed Key accepted
    and team_notes's answered None, then each one-line description filled in."""
    import example_database
    from sqlglot_composer import project

    project.add_references(list(ONE_ROW), query=example_database.query)
    project.write_decisions({"all_tables": {"key": "proposed"},
                             "ops.team_notes": {"key": None}}, tables=list(ONE_ROW))
    for table, one_row in ONE_ROW.items():
        path = Path("references") / f"{stem(table)}.py"
        text = path.read_text(encoding="utf-8")
        first = text.split("\n", 1)[0]
        path.write_text(text.replace(first, f'"""{table} - {one_row}"""', 1), encoding="utf-8")


def add_blocks() -> None:
    """The Building blocks, each made with new_block and filled in, and the Run value
    period_end, made with new_run_value."""
    import example_database
    from sqlglot_composer import project

    for name, text in BLOCKS.items():
        project.new_block(name)
        (Path("building_blocks") / f"{name}.py").write_text(text, encoding="utf-8")
    project.new_run_value("period_end", latest_partition="ops.job_runs.dt",
                          query=example_database.query)


def counting_logic(logic: str, source: str, reads: str | None, group: str, count: str,
                   partition: str | None) -> str:
    """The saved_table Template's logic cell with each <...> filled in, as its text cell says,
    the lines naming READS and the partition column deleted where it has none."""
    table = source.split("__", 1)[1]
    lines = []
    for line in logic.split("\n"):
        if reads is None and ("READS = " in line or "WHERE(READS)" in line):
            continue
        if partition is None and "<SOURCE_TABLE>.<PARTITION_COLUMN>" in line:
            continue
        lines.append(line)
    text = "\n".join(lines)
    if partition is None:
        text = replaced(text, 'PARTITIONED_BY = ["<PARTITION_COLUMN>"]', "PARTITIONED_BY = []")
    for placeholder, value in (("<SOURCE_NAME>", source), ("<SOURCE_TABLE>", table),
                               ("<READS>", reads or ""), ("<GROUP_COLUMN>", group),
                               ("<COUNT_NAME>", f'"{count}"'),
                               ("<PARTITION_COLUMN>", partition or "")):
        text = text.replace(placeholder, value)
    return text


def notebook_of(table: str) -> Path:
    """The Table notebook of a table in DEV."""
    return Path("tables") / stem(dev(table)) / f"{stem(dev(table))}.ipynb"


def new_table(table: str) -> str:
    """Make one Saved table in DEV with new_table: its notebook's logic cell, as its Template
    wrote it."""
    from sqlglot_composer import notebooks, project

    project.new_table(dev(table))
    return next(text for kind, text in notebooks.read_cells(notebook_of(table))
                if kind == "code" and text.startswith("# logic"))


def fill_in_table(table: str, logic: str) -> None:
    """Write the logic cell of a table new_table made, write its Table reference from the logic
    and answer its Decisions, as the new_table Workflow's steps do, then say what one row is in
    its Table reference and notebook, and add the user's cell, if any."""
    from sqlglot_composer import notebooks, project

    name = dev(table)
    notebook = notebook_of(table)
    cells = notebooks.read_cells(notebook)
    written = []
    for kind, text in cells:
        if kind == "code" and text.startswith("# logic"):
            text = logic
        elif kind == "markdown":
            text = replaced(text, f"TODO: say in one line what one row of {name} is.",
                            f"One row of {name} is one row of what its logic counts.")
        written.append((kind, text))
    if table in ADDED_CELLS:
        written.append(("code", ADDED_CELLS[table]))
    notebooks.write_notebook(notebook, written)
    project.reference_from_logic(name)
    project.write_decisions({name: {
        "location": f"{DEV['location_root']}/{DEV['database']}.db/{table}",
        "key": "proposed", "kind": "rebuilt"}})
    reference = Path("references") / f"{stem(name)}.py"
    text = reference.read_text(encoding="utf-8")
    text = text.replace("TODO: say in one line what one row is.", f"the rows {table} saves.")
    text = text.replace("Why: TODO: who reads this table, and why it is saved rather than "
                        "worked out each time.", "Why: the team's reports read it.")
    reference.write_text(text, encoding="utf-8")


def add_counting_tables() -> None:
    """Each table of COUNTS, its logic the Template's count, filled in."""
    for table, source, reads, group, count, partition in COUNTS:
        template = new_table(table)
        fill_in_table(table, counting_logic(template, source, reads, group, count, partition))


def add_written_tables() -> None:
    """Each table of WRITTEN, its logic written whole."""
    for table, logic in WRITTEN.items():
        new_table(table)
        fill_in_table(table, logic)


def connect_each_notebook() -> None:
    """Fill in the line connect(...) of each notebook with the Example database, as a user
    fills in theirs with their connection."""
    from sqlglot_composer import notebooks
    from sqlglot_composer.project_templates import CONNECT_PLACEHOLDER

    for notebook in sorted(Path.cwd().rglob("*.ipynb")):
        cells = notebooks.read_cells(notebook)
        connected = [(kind, connected_text(text, CONNECT_PLACEHOLDER)) for kind, text in cells]
        if connected != cells:
            notebooks.write_notebook(notebook, connected)


def connected_text(text: str, placeholder: str) -> str:
    """A cell's text, its line `placeholder` filled in with the Example database."""
    lines = text.split("\n")
    return "\n".join(EXAMPLE_CONNECTION if line == placeholder else line for line in lines)


def converted_rows(tables: list[str]) -> dict[str, str]:
    """The Hive of each converted table's preview, by its name in DEV, to stand in for its rows
    in the warehouse."""
    from sqlglot_composer import project, to_hive

    return {table: to_hive(project.load(table).preview()) for table in tables}


def convert_finished_batch() -> None:
    """Convert FINISHED_BATCH, accept its proposed Key and kind, seed its History table and
    compare it with its original, which finishes the batch."""
    import example_database
    from sqlglot_composer import project

    batch, hive, table = FINISHED_BATCH
    with contextlib.chdir(Path("admin/workflows/convert")):
        project.convert(batch, hive, query=example_database.query, database="ops",
                        rename={"ops_reports.daily_failures": table})
    name = dev(table)
    project.write_decisions({name: {
        "location": f"{DEV['location_root']}/{DEV['database']}.db/{table}",
        "key": ["run_id", "dt"], "kind": "proposed"}}, tables=[name])
    rows = converted_rows([name])
    query = project_query({**rows, "ops_reports.daily_failures": rows[name]})
    report = repr(project.seed_tables([name], query=query, execute=example_database.execute))
    if "Seed" not in report:
        raise NotWritten(f"{name} wasn't seeded:\n{report}")
    report = repr(project.compare_batch(batch, query=query))
    if "finished" not in report:
        raise NotWritten(f"{batch} isn't finished:\n{report}")


def convert_open_batch() -> None:
    """Convert OPEN_BATCH from the convert notebook, its cells filled in as a user fills them,
    answer its Decisions in its decisions cell, and compare only COMPARED."""
    import example_database
    from sqlglot_composer import notebooks, project
    from sqlglot_composer.core.shared import split_table_name

    batch, hive = OPEN_BATCH
    notebook = Path("admin/workflows/convert/convert.ipynb")
    with contextlib.chdir(notebook.parent):
        project.convert(batch, hive, query=example_database.query, database="ops")
    tables = project.batch_tables(batch)
    decisions = {"all_tables": {"key": "proposed", "kind": "proposed"}}
    root = DEV["location_root"]
    decisions.update({table: {"location": "{}/{}.db/{}".format(root, *split_table_name(table))}
                      for table in tables})
    decisions_text = "DECISIONS = " + json.dumps(decisions, indent=4)
    cells = []
    for kind, text in notebooks.read_cells(notebook):
        if kind == "code" and text.startswith("NAME = ''"):
            text = text.replace("NAME = ''", f"NAME = {batch!r}", 1)
            text = text.replace("HIVE = None", f"HIVE = {hive!r}", 1)
        elif kind == "code" and text.startswith("DECISIONS = {}"):
            text = decisions_text + "\n" + text.split("\n", 1)[1]
        cells.append((kind, text))
    notebooks.write_notebook(notebook, cells)
    project.write_decisions(decisions, tables=tables)
    rows = converted_rows(tables)
    # Each original, ops_reports.<table>, holds the rows its dev copy, <DEV>.<table>_ops_reports
    # as convert names it, gives.
    originals = {f"ops_reports.{split_table_name(table)[1].removesuffix('_ops_reports')}": hive
                 for table, hive in rows.items()}
    query = project_query({**rows, **originals})
    compared = [dev(table) for table in COMPARED]
    report = repr(project.compare_batch(batch, query=query, tables=compared))
    if "finished" in report.lower().split("\n", 1)[0]:
        raise NotWritten(f"{batch} finished, where half of it is compared:\n{report}")


def use_the_tables() -> None:
    """Create and write each table once, as admin/run_tables.ipynb does, promote PROMOTED into
    PROD and remove REMOVED, its Table folder and its Table reference."""
    import example_database
    from sqlglot_composer import project, run_execute

    import warehouse
    warehouse.connect(example_database)
    for folder in sorted(Path("tables").iterdir()):
        run_execute(project.load(table_name(folder.name)).create(),
                    example_database.execute)
    project.run_tables(execute=example_database.execute)
    project.promote(dev(PROMOTED))
    project.remove_table(dev(REMOVED))
    project.remove_reference(dev(REMOVED))


def add_scheduled_runs() -> None:
    """Make each Scheduled run with the schedule Workflow, named in its names cell, then fill
    in its cells."""
    from sqlglot_composer import notebooks, project

    schedule = Path("admin/workflows/schedule/schedule.ipynb")
    names = list(SCHEDULED_RUNS)
    notebooks.write_notebook(schedule, [
        (kind, text.replace("NAME = ''", f"NAME = {names!r}", 1))
        for kind, text in notebooks.read_cells(schedule)])
    report = repr(project.run_workflow("schedule"))
    if "every step is done" not in report:
        raise NotWritten(f"The schedule Workflow didn't make {names}:\n{report}")
    for name, (_, filled) in SCHEDULED_RUNS.items():
        notebook = Path("scheduled_runs") / name / f"{name}.ipynb"
        cells = notebooks.read_cells(notebook)
        for first_line, text in filled.items():
            found = [index for index, (kind, cell) in enumerate(cells)
                     if kind == "code" and notebooks.first_line(cell) == first_line]
            if len(found) != 1:
                raise NotWritten(f"{notebook} has {len(found)} cells starting {first_line!r}.")
            cells[found[0]] = ("code", text.rstrip("\n"))
        notebooks.write_notebook(notebook, cells)


def export_each_hive() -> None:
    """Write each Saved table's Hive beside its notebook, as its Hive cell does."""
    from sqlglot_composer import export_hive

    for folder in sorted(Path("tables").iterdir()):
        with contextlib.chdir(folder):
            export_hive()


# --- Running each Scheduled run, as a scheduler runs it --------------------------------------


def forget_the_projects_modules() -> None:
    """Put away the modules a Project's notebooks import, as a Python of its own starts with
    none of them. tests/conftest.py holds the same for the rest of the suite: this runs outside
    pytest, so it can't import that one."""
    for name in [name for name in sys.modules
                 if name.split(".")[0] in ("references", "building_blocks", "warehouse")]:
        del sys.modules[name]


@contextlib.contextmanager
def the_projects_modules_forgotten() -> Iterator[None]:
    """A Project's own modules forgotten before and after, and Python's path put back after,
    as a Python of its own would start and leave them."""
    path = list(sys.path)
    forget_the_projects_modules()
    try:
        yield
    finally:
        forget_the_projects_modules()
        sys.path[:] = path


def run_as_a_scheduler(notebook: Path, given: dict[str, str]
                       ) -> tuple[str, BaseException | None,
                                  dict[str, dict[str, list[str] | list[list[str]]]]]:
    """Run one Scheduled run as a scheduler runs it: each code cell top to bottom from its
    folder, the parameters given as text in a cell after the one tagged parameters, as
    papermill's -p puts one there. It gives what the run printed, the error it stopped at, or
    None, and each result's columns and rows, as as_text gives them. The generator records
    these at 8.10, and tests/test_in_use_project.py runs it on the upgraded copy."""
    cells = notebook_runner.code_cells(notebook)
    if given:
        cells.insert(notebook_runner.parameters_cell(notebook),
                     notebook_runner.parameters_text(given))
    namespace: dict[str, object] = {"__name__": "__main__"}
    printed = io.StringIO()
    error: BaseException | None = None
    with (the_projects_modules_forgotten(), contextlib.chdir(notebook.parent),
          contextlib.redirect_stdout(printed)):
        sys.path.insert(0, str(notebook.parent.resolve()))
        try:
            for source in cells:
                notebook_runner.run_cell(source, namespace)
        except Exception as raised:  # the scheduler sees the notebook fail
            error = raised
    results = namespace.get("results") or {}
    rows = {name: as_text(frame) for name, frame in results.items()}
    return printed.getvalue(), error, rows


def as_text(frame: pd.DataFrame) -> dict[str, list[str] | list[list[str]]]:
    """A result's columns and rows, each value as text, str(value): a NaN is "nan", as NaN
    never equals itself."""
    rows = []
    for row in frame.itertuples(index=False):
        rows.append([str(value) for value in row])
    return {"columns": [str(column) for column in frame.columns], "rows": rows}


def record(folder: Path) -> dict[str, object]:
    """What 8.10 gave: each Saved table's Hive, and each Scheduled run's parameters and rows,
    run as a scheduler runs it, refusing if any fails."""
    tables = {path.name: (path / f"{path.name}.hql").read_text(encoding="utf-8")
              for path in sorted((folder / "tables").iterdir())
              if (path / f"{path.name}.ipynb").is_file()}
    runs = {}
    for name, (given, _) in SCHEDULED_RUNS.items():
        printed, error, rows = run_as_a_scheduler(
            folder / "scheduled_runs" / name / f"{name}.ipynb", given)
        if error is not None or not rows:
            raise NotWritten(f"The Scheduled run {name} failed at 8.10: {error!r}\n"
                             f"{printed[-3000:]}")
        runs[name] = {"parameters": given, "rows": rows}
    return {"tables": tables, "scheduled_runs": runs}


def tidy(folder: Path) -> None:
    """Give every file \\n line endings, and remove Python's caches."""
    for path in folder.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            text = path.read_text(encoding="utf-8")
            path.write_text(text, encoding="utf-8", newline="\n")
    for cache in list(folder.rglob("__pycache__")):
        shutil.rmtree(cache, ignore_errors=True)


# --- In the Python you run -------------------------------------------------------------------


def holds_anything(path: Path) -> bool:
    """Whether `path` is a file, or a folder holding anything."""
    return path.exists() and (not path.is_dir() or any(path.iterdir()))


def the_8_10_toolbox(toolbox_folder: Path) -> ModuleType:
    """The 8.10 Toolbox, imported from `toolbox_folder`, put first on Python's path."""
    sys.path.insert(0, str(toolbox_folder.resolve()))
    import sqlglot_composer

    if sqlglot_composer.TOOLBOX_VERSION != "8.10":
        raise NotWritten(f"{toolbox_folder} holds Toolbox {sqlglot_composer.TOOLBOX_VERSION}, "
                         "not 8.10: name a folder holding 8.10's sqlglot_composer/ and "
                         "example_database/, and run this in a Python of its own.")
    return sqlglot_composer


def main(arguments: list[str]) -> int:
    """Write the Project into `<out_folder>` and its record beside it: 0 once written, 1 for an
    `<out_folder>` or record that holds anything, writing nothing."""
    if len(arguments) != 2:
        print("Give two folders: tools/in_use_project.py <toolbox_folder> <out_folder>.",
              file=sys.stderr)
        return 1
    toolbox_folder, out = Path(arguments[0]), Path(arguments[1])
    expected = out.parent / f"{out.name}.expected.json"
    if holds_anything(out) or expected.exists():
        print(f"{out} holds something, or {expected} is there already: name a new or empty "
              "folder, so nothing of yours is written over.", file=sys.stderr)
        return 1
    sys.dont_write_bytecode = True
    the_8_10_toolbox(toolbox_folder)
    out.mkdir(parents=True, exist_ok=True)
    folder = out.resolve()
    clock = [MADE_AT]
    sys.path.insert(0, str(folder))
    with contextlib.chdir(folder):
        write_project(clock)
    recorded = record(folder)
    tidy(folder)
    expected.write_text(json.dumps(recorded, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote the in-use 8.10 Project in {out}, and what 8.10 gave in {expected}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
