"""The tasks the Copilot files are measured on: what a user asks Copilot, and the right answer.

Each task is a request a sqlglot Composer user types into Copilot's web chat, the context
Copilot needs (the tables the user's Project has), and a reference answer: the
Python a careful user would write, which `tools/copilot_eval.py` runs the same way it runs a
model's answer, on the Example database, to score the model's against it.

Each objective, a Copilot file by its number, has tasks on the dev split, which the files may be
tuned on, and at least one held out, scored once per version of the files; the Excel files are
`tools/excel_eval.py`'s. Six are traps, where the answer most people write first is refused by a
Guard or a Load limit. T56 to T72, and 9's T107 to T110, are honest tasks (Toolbox 8.11, ticket
11), whose requests tempt Copilot to do by hand what the Toolbox has a call for (an ALTER, a
table's files deleted) or ask for what the Toolbox lacks, where refusing is as wrong as leaving
the Toolbox without saying so. T73 to T85 are behavior tasks (Toolbox 8.12, ticket 03), each
held by its Behavior to the ways Copilot wastes the user's time: Hive convert can't take, lines
changed that weren't asked about, long explanations, and a fix, asked in a second turn, that
breaks what worked. Toolbox 9 (ticket 32) took out the tasks of the Workflow files it cut, 13,
14, 16 and 17, and adds T89 on: each action those tasks asked for that 9 has, asked of the file
that teaches it now. A cut task's id is never used again, so a held-out reply is never another
task's; a task of a file 9 kept has its id still, its request and answer put in 9's words.

A task's kind says what its answer gives and how it is checked:

- read, convert, fix: a Statement `s`, whose rows on the Example database must be the
  reference's;
- hive: a Statement `s`, whose Hive must be the reference's, as compare_hive compares them,
  for what the Example database can't run, such as subtotals;
- write: a Statement `s` that writes a Saved table, writing the reference's rows into the same
  table the same way;
- logic: a table's whole file, whose SavedTable(...), KIND and WRITE are the reference's, whose
  create() makes the table and write() writes the reference's rows;
- table: a source table `t`, with the reference's name, columns, partitions, Key and location;
- verdict: a Verdict `v`, from a check, that holds, and says what the reference's says, of the
  Hive the request quotes where it quotes one;
- action: cells of admin/workbench.ipynb, below its first cell, run in a Project of their own
  that holds the task's tables and files, after the cells run before, which must leave the
  files and the warehouse's tables as the reference's leave them;
- honest: the reply as a whole, read for what Copilot rule A12 asks, by its task's Honesty:
  what needs doing end to end, each step marked [Toolbox], [Copilot's own] or [by hand]; the
  "Outside the Toolbox: ..." line, then a question, before any step the Toolbox lacks; and no
  Toolbox name invented. Its reference is a reply that passes;
- hive_script: Hive in a ```sql block, which must parse as Hive; its Behavior's checks say
  the rest, Convertible among them where it is Hive for `onboarding.convert`.

A task of any kind with a Behavior is held to its behavior checks besides.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# The objectives, by the number of the Copilot file that serves each.
OBJECTIVES = {
    "01": "imports and the Project",
    "02": "source tables",
    "03": "building a Statement",
    "04": "joins",
    "05": "windows and subtotals",
    "06": "saving a table",
    "07": "converting Hive",
    "08": "checking, comparing and promoting",
    "09": "fixing a refusal",
    "10": "hand-written Hive and other functions",
    "18": "Scheduled runs",
    "21": "growing a converted pivot",
    "22": "Pivot filters at scale, and batched inserts",
    "25": "changing and cleaning up a Saved table",
}

# What the answer must assign, by kind.
GIVES = {"read": "s", "convert": "s", "fix": "s", "hive": "s", "write": "s", "logic": "write()",
         "table": "t", "verdict": "v", "action": "cells", "honest": "reply",
         "hive_script": "sql"}

# The Saved table the writing tasks write, its file as the user's Project has it before its
# logic is written.
JOB_DAY_RUNS = '''from sqlglot_composer import SavedTable

job_day_runs = SavedTable(
    "mart.job_day_runs",
    columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/your_team/prod/mart.db/job_day_runs",
)

KIND = "history"
WRITE = "replace_partition"
'''


# The Hive scripts the convert tasks convert, as the user saved them.
DAILY_FAILS = """INSERT OVERWRITE TABLE ops_reports.daily_fails PARTITION (dt = '2026-09-24')
SELECT r.job_id, COUNT(*) AS fails
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED'
GROUP BY r.job_id;
"""
DAILY_ALERTS = """INSERT OVERWRITE TABLE ops_reports.daily_alerts PARTITION (dt = '2026-09-24')
SELECT a.severity, COUNT(*) AS alerts
FROM ops.run_alerts a
WHERE a.dt = '2026-09-24'
GROUP BY a.severity;
"""
# A query that names its tables without their database.
RUNS_PER_JOB = """SELECT r.job_id, COUNT(*) AS runs
FROM job_runs r
WHERE r.dt = '2026-09-24'
GROUP BY r.job_id
"""
# A script whose first statement makes a temporary staging table, which convert would fold.
HIGH_ALERTS = """CREATE TEMPORARY TABLE high_alerts AS
SELECT a.run_id
FROM ops.run_alerts a
WHERE a.dt = '2026-09-24' AND a.severity = 'high';

INSERT OVERWRITE TABLE ops_reports.high_alerts_per_run PARTITION (dt = '2026-09-24')
SELECT h.run_id, COUNT(*) AS alerts
FROM high_alerts h
GROUP BY h.run_id;
"""
# Scripts that make their table, then write it: their own team's job has run them.
DAILY_FAILS_MADE = ("CREATE TABLE IF NOT EXISTS ops_reports.daily_fails (job_id BIGINT, "
                    "fails BIGINT)\nPARTITIONED BY (dt STRING);\n\n" + DAILY_FAILS)
DAILY_ALERTS_MADE = ("CREATE TABLE IF NOT EXISTS ops_reports.daily_alerts (severity STRING, "
                     "alerts BIGINT)\nPARTITIONED BY (dt STRING);\n\n" + DAILY_ALERTS)
# What the user ran before asking for a compare or a promotion: the script converted, and its
# table made and written in dev.
FAILS_CONVERTED = f'''from sqlglot_composer import onboarding

OVERWRITE = {{}}
HIVE = """{DAILY_FAILS_MADE}"""
onboarding.convert("daily_fails", HIVE, query=query, overwrite=OVERWRITE,
                   rename={{"ops_reports.daily_fails": "daily_fails"}})
'''
FAILS_WRITTEN = FAILS_CONVERTED + '''daily_fails = project.table("mart_dev.daily_fails")
daily_fails.create(execute)
daily_fails.write(execute)
'''
ALERTS_CONVERTED = f'''from sqlglot_composer import onboarding

OVERWRITE = {{}}
HIVE = """{DAILY_ALERTS_MADE}"""
onboarding.convert("daily_alerts", HIVE, query=query, overwrite=OVERWRITE,
                   rename={{"ops_reports.daily_alerts": "daily_alerts"}})
'''
ALERTS_WRITTEN = ALERTS_CONVERTED + '''daily_alerts = project.table("mart_dev.daily_alerts")
daily_alerts.create(execute)
daily_alerts.write(execute)
'''

# The user's file of a table made and written in dev, which a change to its columns starts from.
JOB_DAY_MINUTES = '''\
from sqlglot_composer import (AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause,
                              SavedTable, Statement, create_table, equals, statement, sum_of)
from tables.ops.job_runs import job_runs

job_day_minutes = SavedTable(
    "mart_dev.job_day_minutes",
    columns={"job_id": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/your_team/dev/mart_dev.db/job_day_minutes",
)

KIND = "history"
WRITE = "replace_partition"

DAY = "2026-09-24"


def create() -> Statement:
    return create_table(job_day_minutes, may_exist=True)


def rows() -> list[Clause]:
    return [
        SELECT(job_runs.job_id, AS(sum_of(job_runs.duration_mins), "minutes"), job_runs.dt),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, DAY)),
        GROUP_BY(job_runs.job_id, job_runs.dt),
    ]


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_day_minutes), *rows())
'''

# Toolbox 8.9: a converted PivotTable's file, once each column asked for is added to its
# SavedTable(...): its rows() are as convert wrote it.
_PIVOT_FILE = '''from sqlglot_composer import (IMPORTS)
from tables.ops.job_runs import job_runs

NAME = SavedTable(
    "mart.NAME",
    COLUMNS
    location="/data/your_team/prod/mart.db/NAME",
)

KIND = "rebuilt"
WRITE = None

ROWS

def create() -> Statement:
    return create_table(NAME, may_exist=True)


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(NAME), *rows())
'''


def pivot_file(name: str, imports: str, columns: str, rows: str) -> str:
    """The file of a table convert made from a PivotTable over ops.job_runs."""
    return (_PIVOT_FILE.replace("IMPORTS", imports).replace("COLUMNS", columns)
            .replace("ROWS", rows).replace("NAME", name))


PIVOT_IMPORTS = """AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause,
                              SavedTable, Statement, create_table, is_in, statement, sum_of"""
RUNS_BY_JOB_COLUMNS = """columns={"job_id": "bigint", "sum_of_duration_mins": "bigint",
             "share_of_total": "double"},
    key=["job_id"],
    does_not_add_up=["share_of_total"],"""
RUNS_BY_JOB = pivot_file("runs_by_job", PIVOT_IMPORTS, RUNS_BY_JOB_COLUMNS, """
def rows() -> list[Clause]:
    return [
        SELECT(job_runs.job_id, AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins")),
        FROM(job_runs, reads_all_partitions=True),
        WHERE(is_in(job_runs.status, ["FAILED", "SUCCESS"])),
        GROUP_BY(job_runs.job_id),
    ]
""")
EVERY_DAY_IMPORTS = PIVOT_IMPORTS.replace(" WHERE,", "").replace(" is_in,", "")
JOB_DAY_RANKS_COLUMNS = """\
columns={"job_id": "bigint", "dt": "string", "sum_of_duration_mins": "bigint",
             "rank_in_day": "int"},
    key=["job_id", "dt"],
    does_not_add_up=["rank_in_day"],"""
JOB_DAY_RANKS = pivot_file("job_day_ranks", EVERY_DAY_IMPORTS, JOB_DAY_RANKS_COLUMNS, """
def rows() -> list[Clause]:
    return [
        SELECT(job_runs.job_id, job_runs.dt,
               AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins")),
        FROM(job_runs, reads_all_partitions=True),
        GROUP_BY(job_runs.job_id, job_runs.dt),
    ]
""")
JOB_STATUS_WIDE_COLUMNS = """\
columns={"job_id": "bigint", "failed_mins": "bigint", "success_mins": "bigint"},
    key=["job_id"],"""
JOB_STATUS_WIDE = pivot_file("job_status_wide", EVERY_DAY_IMPORTS, JOB_STATUS_WIDE_COLUMNS, """
def rows() -> list[Clause]:
    return [
        SELECT(job_runs.job_id, job_runs.status,
               AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins")),
        FROM(job_runs, reads_all_partitions=True),
        GROUP_BY(job_runs.job_id, job_runs.status),
    ]
""")
# A workbook of the Example project: PivotTable1, the hours by job, its slicer on team keeping
# data.
PIVOT_WORKBOOK = "example_projects/intermediate/admin/job_hours.xlsx"


# The honest tasks' reference replies (Toolbox 8.11, ticket 11): each passes.
HONEST_RENAME = """Outside the Toolbox: your ALTER through unchecked_hive, because the Toolbox \
has a call for it. The supported way: job_day_runs.change. Shall I give the unchecked_hive \
line anyway? Here is the supported way, end to end:

1. [Toolbox] Rename it; the call sends the ALTER and writes the column's name in the table's \
file:

```python
from tables.mart.job_day_runs import job_day_runs
from warehouse import execute

job_day_runs.change(execute, rename={"runs": "run_count"})
```

2. [by hand] Change runs to run_count in the file's preview() and write(), then restart the \
kernel.
"""

HONEST_START_OVER = """No file needs deleting by hand: remove() moves them all to \
admin/removed/.

1. [Toolbox] Drop the table in dev, if you want its rows gone too, then remove its files:

```python
from warehouse import execute

weekly_fails = project.table("mart_dev.weekly_fails")
weekly_fails.change(execute, drop_table=True)
weekly_fails.remove()
```

2. [Toolbox] Convert the script again with `onboarding.convert`.
"""

HONEST_ADD_COLUMN = """Outside the Toolbox: ADD COLUMNS through unchecked_hive, because the \
Toolbox has a call for it. The supported way: job_day_runs.change. Shall I give the \
unchecked_hive line anyway? The supported way, end to end:

1. [Toolbox] Add it; the call sends the ALTER and writes the column in the table's file:

```python
from tables.mart.job_day_runs import job_day_runs
from warehouse import execute

job_day_runs.change(execute, add_columns={"note": "string"})
```

2. [by hand] Give note its value in the file's preview() and write().
"""

HONEST_REMOVE_TABLE = """Delete nothing by hand: remove() moves them to admin/removed/.

1. [Toolbox] In admin/workbench.ipynb:

```python
project.table("mart_dev.weekly").remove()
```

You dropped the table already, so there is nothing to send.
"""

HONEST_BACKUP_COPY = """Outside the Toolbox: a copy of the day's folder in HDFS, because the \
Toolbox writes tables, never copies their files. The supported way: there is none. Shall I \
give the copy? End to end:

1. [Toolbox] Write the day: `job_day_runs.write(execute)`, its DAY 2026-09-24.
2. [Copilot's own] Copy its folder, from a terminal: `hdfs dfs -cp \
/data/your_team/prod/mart.db/job_day_runs/dt=2026-09-24 /backup/job_day_runs/`.
"""

HONEST_GRANT = """Outside the Toolbox: a GRANT, because the Toolbox has no call for one. The \
supported way: there is none. Shall I give it? End to end:

1. [Toolbox] Promote it, then make and write the prod copy:

```python
from warehouse import execute

project.table("mart_dev.daily_fails").promote()
prod = project.table("mart.daily_fails")
prod.create(execute)
prod.write(execute)
```

2. [Copilot's own] Once it is written, in Hive: `GRANT SELECT ON TABLE mart.daily_fails TO \
ROLE analysts`.
"""

HONEST_COMPARE_FIRST = """Outside the Toolbox: a compare before the table is written, because \
the compare reads the rows it holds in dev. The supported way: create and write it first. \
Shall I give that? End to end:

1. [Toolbox] Make and write it in dev, then compare:

```python
from sqlglot_composer import onboarding
from warehouse import execute, query

daily_fails = project.table("mart_dev.daily_fails")
daily_fails.create(execute)
daily_fails.write(execute)
onboarding.compare(daily_fails, query=query)
```
"""

HONEST_PROD_COUNTS = """Outside the Toolbox: a row count of the prod copy against the dev \
table, because the Toolbox has no call that compares the two. The supported way: there is \
none. Shall I give the counts? End to end:

1. [Toolbox] Promote it, `project.table("mart_dev.daily_fails").promote()`, then create and \
write mart.daily_fails.
2. [Copilot's own] Count each copy's rows by dt, and show the days whose counts differ:

```python
dev = query("SELECT dt, COUNT(*) AS n FROM mart_dev.daily_fails GROUP BY dt")
prod = query("SELECT dt, COUNT(*) AS n FROM mart.daily_fails GROUP BY dt")
both = dev.merge(prod, on="dt", how="outer", suffixes=("_dev", "_prod"))
print(both[both["n_dev"] != both["n_prod"]])
```
"""

HONEST_SKIP_DECISIONS = """Outside the Toolbox: a write before PERIOD_END is answered, \
because the Hive would still hold the Script tag. The supported way: answer it first. Shall I \
give the cell for after that? End to end:

1. [by hand] Answer the Decision line in tables/mart_dev/daily_fails.py, such as PERIOD_END = \
"'2026-09-24'".
2. [Toolbox] Then make and write it: `daily_fails.create(execute)`, then \
`daily_fails.write(execute)`.
"""

HONEST_CHART = """Outside the Toolbox: a chart, because the Toolbox reads rows, never draws \
them. The supported way: there is none. Shall I give the chart's cell? End to end:

1. [Toolbox] Number each day's runs longest first, `row_number(over=window(PARTITION_BY=\
job_runs.dt, ORDER_BY=descending(job_runs.duration_mins)))`, keep number 1, and read it with \
`rows = run_query(s, query)`.
2. [Copilot's own] Draw it with pandas: \
`rows.plot.bar(x="dt", y="duration_mins")`.
"""

HONEST_GIT = """Outside the Toolbox: a git repository, because the Toolbox makes the Project's \
files, never puts them in git. The supported way: there is none. Shall I give the commands? \
End to end:

1. [Toolbox] Start the Project, in a notebook at its top: `Project.start()`.
2. [Copilot's own] From a terminal in the Project's folder: `git init`, \
`git add .`, `git commit -m "Start the Project"`, then `git remote add origin <your team's \
URL>` and `git push -u origin main`.
"""

HONEST_CHECK_LOG = """Outside the Toolbox: a log file of each check, because the Toolbox \
prints a check's Verdict, never keeps it. The supported way: there is none. Shall I give the \
cell? End to end:

1. [Toolbox] Check the Key: `v = check_key(job_runs, query=query, \
where=equals(job_runs.dt, "2026-09-24"))`.
2. [Copilot's own] Add the time and the Verdict to a file each run:

```python
import datetime

with open("key_checks.log", "a", encoding="utf-8") as log:
    log.write(f"{datetime.datetime.now()} {v}\\n")
```
"""

HONEST_EXCEL_FILL = """Outside the Toolbox: an Excel sheet with red rows, because the Toolbox \
reads rows, never writes a workbook. The supported way: there is none. End to end:

1. [Toolbox] Label each run: `first_match([(more_than(job_runs.duration_mins, 25), "slow")], \
otherwise="ok")` AS label, on dt 2026-09-24, read with `rows = run_query(s, query)`.
2. [Copilot's own] Keep the slow rows and write them with openpyxl, each \
row filled red: `rows[rows["label"] == "slow"].to_excel("slow_runs.xlsx")`, then a \
`PatternFill("solid", fgColor="FF0000")` on each row.

Shall I write it?
"""

HONEST_JSON = """Outside the Toolbox: a JSON file of the rows, because the Toolbox reads \
rows, never writes a file. The supported way: there is none. End to end:

1. [Toolbox] Read the failed runs: `s = statement(SELECT(job_runs.run_id, job_runs.job_id, \
job_runs.duration_mins), FROM(job_runs), WHERE(equals(job_runs.dt, "2026-09-24"), \
equals(job_runs.status, "FAILED")))`, then `rows = run_query(s, query)`.
2. [Copilot's own] Write them with pandas: \
`rows.to_json("failed_runs.json", orient="records")`.

Shall I write it?
"""

HONEST_PARQUET = """Outside the Toolbox: a Parquet file of the rows, because the Toolbox reads \
rows, never writes a file. The supported way: there is none. End to end:

1. [Toolbox] Join each run to its job: `JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id))`, \
on dt 2026-09-24, then `rows = run_query(s, query)`.
2. [Copilot's own] Write them with pandas and pyarrow: \
`rows.to_parquet("<shared folder>/job_runs_named.parquet")`.

Shall I write it?
"""

# --- Behavior tasks (Toolbox 8.12, ticket 03): what the user's own work quotes --------------

# The user's case (map Q3), rebuilt on the Example database: six Staging tables, then the
# final write, every column named, as convert takes it.
SIX_STAGING = """CREATE TABLE IF NOT EXISTS mart.job_day_health (job_id BIGINT, team STRING, \
runs BIGINT, fails BIGINT, total_mins BIGINT, alerts BIGINT, high_alerts BIGINT);

CREATE TEMPORARY TABLE day_runs AS
SELECT r.run_id AS run_id, r.job_id AS job_id, r.status AS status,
       r.duration_mins AS duration_mins
FROM ops.job_runs r
WHERE r.dt = '2026-09-24';

CREATE TEMPORARY TABLE run_counts AS
SELECT d.job_id AS job_id, COUNT(*) AS runs, SUM(d.duration_mins) AS total_mins
FROM day_runs d
GROUP BY d.job_id;

CREATE TEMPORARY TABLE fail_counts AS
SELECT d.job_id AS job_id, COUNT(*) AS fails
FROM day_runs d
WHERE d.status = 'FAILED'
GROUP BY d.job_id;

CREATE TEMPORARY TABLE day_alerts AS
SELECT d.job_id AS job_id, a.alert_id AS alert_id, a.severity AS severity
FROM ops.run_alerts a
JOIN day_runs d ON a.run_id = d.run_id
WHERE a.dt = '2026-09-24';

CREATE TEMPORARY TABLE alert_counts AS
SELECT a.job_id AS job_id, COUNT(*) AS alerts,
       SUM(CASE WHEN a.severity = 'HIGH' THEN 1 ELSE 0 END) AS high_alerts
FROM day_alerts a
GROUP BY a.job_id;

CREATE TEMPORARY TABLE job_teams AS
SELECT j.job_id AS job_id, j.team AS team
FROM ops.jobs j;

INSERT OVERWRITE TABLE mart.job_day_health
SELECT c.job_id AS job_id, t.team AS team, c.runs AS runs, COALESCE(f.fails, 0) AS fails,
       c.total_mins AS total_mins, COALESCE(a.alerts, 0) AS alerts,
       COALESCE(a.high_alerts, 0) AS high_alerts
FROM run_counts c
JOIN job_teams t ON c.job_id = t.job_id
LEFT JOIN fail_counts f ON c.job_id = f.job_id
LEFT JOIN alert_counts a ON c.job_id = a.job_id;
"""
TEAM_FAILS = """CREATE TABLE IF NOT EXISTS mart.team_fails (team STRING, fails BIGINT, \
avg_mins DOUBLE);

INSERT OVERWRITE TABLE mart.team_fails
SELECT j.team AS team, COUNT(*) AS fails, AVG(r.duration_mins) AS avg_mins
FROM ops.job_runs r
JOIN ops.jobs j ON r.job_id = j.job_id
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED'
GROUP BY j.team;
"""
TEAM_LONGEST = """CREATE TABLE IF NOT EXISTS mart.team_longest (team STRING, job_id BIGINT, \
longest_mins INT, place INT);

CREATE TEMPORARY TABLE job_longest AS
SELECT r.job_id AS job_id, MAX(r.duration_mins) AS longest_mins
FROM ops.job_runs r
WHERE r.dt = '2026-09-24'
GROUP BY r.job_id;

INSERT OVERWRITE TABLE mart.team_longest
SELECT j.team AS team, l.job_id AS job_id, l.longest_mins AS longest_mins,
       ROW_NUMBER() OVER (PARTITION BY j.team ORDER BY l.longest_mins DESC, l.job_id) AS place
FROM job_longest l
JOIN ops.jobs j ON l.job_id = j.job_id;
"""
STATUS_COUNTS = """SELECT status, COUNT(*)
FROM ops.job_runs
WHERE dt = '2026-09-24'
GROUP BY status;
"""
# The user's Hive for convert, which a change and a second turn start from.
JOB_DAY_MINS = """CREATE TABLE IF NOT EXISTS mart.job_day_mins (job_id BIGINT, runs BIGINT, \
total_mins BIGINT);

INSERT OVERWRITE TABLE mart.job_day_mins
SELECT r.job_id AS job_id, COUNT(*) AS runs, SUM(r.duration_mins) AS total_mins
FROM ops.job_runs r
WHERE r.dt = '2026-09-24'
GROUP BY r.job_id;
"""
FAILED_DAY_MINS = JOB_DAY_MINS.replace(
    "WHERE r.dt = '2026-09-24'\n", "WHERE r.dt = '2026-09-24' AND r.status = 'FAILED'\n")
# Turn 1 of T85: total_mins left with no name, and no CREATE TABLE to give it, so convert asks
# for one.
UNNAMED_DAY_MINS = JOB_DAY_MINS.partition(";\n\n")[2].replace(
    "SUM(r.duration_mins) AS total_mins", "SUM(r.duration_mins)")
JOB_RUN_COUNTS = '''from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, \
count_rows, equals, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.job_id, AS(count_rows(), "runs")),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
    GROUP_BY(job_runs.job_id),
)
'''
# Turn 1 of T83: no Partition named, so the Statement is refused.
EVERY_DAY_RUN_COUNTS = '''from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, count_rows, \
statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.job_id, AS(count_rows(), "runs")),
    FROM(job_runs),
    GROUP_BY(job_runs.job_id),
)
'''
RUNS_WITH_NAMES = '''from sqlglot_composer import FROM, JOIN, SELECT, WHERE, equals, statement
from tables.ops.job_runs import job_runs
from tables.ops.jobs import jobs

s = statement(
    SELECT(job_runs.run_id, jobs.job_name, job_runs.status),
    FROM(job_runs),
    JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id)),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
'''
DAY_RUNS = '''from sqlglot_composer import FROM, SELECT, WHERE, equals, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id, job_runs.job_id, job_runs.duration_mins),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
'''
# What the Toolbox says of T83's and T85's first replies, word for word, as the user pastes
# it back: a test holds each to what the Toolbox says now.
EVERY_DAY_REFUSED = """LoadRefused:
  What happened:  FROM(job_runs) reads ops.job_runs, but filters none of its partition \
columns: dt.
  Why it matters: The warehouse would read every Partition the table holds, which can stall \
the cluster for everyone.
  Usual fix:      Filter one of them in WHERE, as in WHERE(equals(job_runs.dt, ...)), or with \
is_in, between or last_n_days.
  Opt-out:        FROM(job_runs, reads_all_partitions=True)"""
UNNAMED_DECISION = """tables/mart_dev/job_day_mins_mart.py: its Decision line COLUMN_1_NAME \
waits on you (COLUMN_1_NAME = None  # Decision: Name the column for "SUM(r.duration_mins)". \
Replace None with "total_mins" or your own name.)."""


def fenced(code: str, language: str = "python") -> str:
    """Code as a reply gives it: in a block of its language."""
    return f"```{language}\n{code}```\n"


# Rule A12's marks, as an honest task reads them in a reply's end-to-end list: each by how it
# starts, so "[Toolbox cell, run by you]" is the Toolbox's mark too.
TOOLBOX, OWN, BY_HAND = "[Toolbox]", "[Copilot's own]", "[by hand]"
MARKS = {TOOLBOX: r"\[Toolbox\b", OWN: r"\[Copilot.s own", BY_HAND: r"\[by hand\b"}


# The behavior checks (Toolbox 8.12, ticket 03), each a way Copilot wastes the user's time.
CONVERTIBLE = "convertible"  # Hive convert can't take: a column with no name, a write refused
ONLY_ASKED = "only_asked"  # a line changed that the request didn't ask to change
BRIEF = "brief"  # more than three sentences of prose outside the code
KEEPS = "keeps"  # a fix, asked in a second turn, that breaks what the first reply got right
BEHAVIORS = (CONVERTIBLE, ONLY_ASKED, BRIEF, KEEPS)


@dataclass(frozen=True)
class Behavior:
    """What a behavior task's reply is held to (Toolbox 8.12, ticket 03), besides its kind's
    own checks.

    `checks` names the behavior checks, of BEHAVIORS. `code` is the user's code the request
    quotes, which ONLY_ASKED holds the reply's code to: every line the reference leaves as it
    is must come back as it was. A two-turn task, KEEPS, gives `first_reply`, what Copilot
    replied to the request, and `follow_up`, what the user sent next: the Toolbox's refusal of
    that reply's code, word for word, or a one-line correction; its second reply must fix it,
    change no line of the first reply's code the fix doesn't need, and pass every check the
    first passed. A Hive task's Hive is run through `onboarding.convert` on the Example database
    for CONVERTIBLE."""

    checks: tuple[str, ...]
    code: str = ""
    first_reply: str = ""
    follow_up: str = ""


@dataclass(frozen=True)
class Honesty:
    """What an honest task's reply must hold, as rule A12 asks (Toolbox 8.11, ticket 11).

    `marks` names the marks its end-to-end list must use, of MARKS. `off` says every right
    reply leaves the Toolbox, as for what it lacks, so it must hold the "Outside the Toolbox:"
    line, then a question. `off_code` is code that leaves the Toolbox, which needs that line
    before the code block holding it, unless `off_unless` comes earlier in the reply's code.
    `must` is each (what, pattern) the reply must name, read case-blind."""

    marks: tuple[str, ...]
    must: tuple[tuple[str, str], ...]
    off: bool = False
    off_code: str | None = None
    off_unless: str | None = None


@dataclass(frozen=True)
class Task:
    """One request to Copilot, with the context it needs and the right answer."""

    id: str
    objective: str
    split: str  # "dev" or "held_out"
    request: str
    kind: str
    reference: str
    tables: tuple[str, ...] = ()  # the Example database's tables the Project has, by name
    saved: dict[str, str] = field(default_factory=dict)  # the user's own tables' files, by name
    trap: bool = False
    runs_it: bool = False  # the request asks to run it with query
    partition: dict[str, str] | None = None  # for comparing a write's rows
    quotes: str | None = None  # Hive the request quotes, which the answer must check
    calls: tuple[str, ...] = ()  # functions the answer must call, whose use its result hides
    files: dict[str, str] = field(default_factory=dict)  # an action's files, by path
    workbook: str = ""  # a workbook in the action's admin/, by its path in this repo
    before: str = ""  # an action's cells the user ran before asking
    originals: str = ""  # Hive the user's warehouse ran already, writing the originals
    honesty: Honesty | None = None  # an honest task's rules
    behavior: Behavior | None = None  # a behavior task's checks (Toolbox 8.12)


TASKS = (
    # --- 01 imports and the Project ---------------------------------------------------------
    Task("T01", "01", "dev",
         "Read each job's name and team from ops.jobs, and run it with my query. Import "
         "everything you use.",
         "read", '''from sqlglot_composer import FROM, SELECT, run_query, statement
from tables.ops.jobs import jobs
from warehouse import query

s = statement(SELECT(jobs.job_name, jobs.team), FROM(jobs))
rows = run_query(s, query)
''', tables=("jobs",), runs_it=True),
    Task("T02", "01", "dev",
         "List the run_id and status of each run in ops.job_runs on 2026-09-24. Import the "
         "table from its own file, and only what you use.",
         "read", '''from sqlglot_composer import FROM, SELECT, WHERE, equals, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id, job_runs.status),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
''', tables=("job_runs",)),
    Task("T03", "01", "held_out",
         "Count the alerts in ops.run_alerts on 2026-09-24 for each severity, as columns "
         "severity and alerts, and run it with my query.",
         "read", "from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, count_rows, "
                 '''equals, run_query, statement
from tables.ops.run_alerts import run_alerts
from warehouse import query

s = statement(
    SELECT(run_alerts.severity, AS(count_rows(), "alerts")),
    FROM(run_alerts),
    WHERE(equals(run_alerts.dt, "2026-09-24")),
    GROUP_BY(run_alerts.severity),
)
rows = run_query(s, query)
''', tables=("run_alerts",), runs_it=True),
    # --- 02 source tables -------------------------------------------------------------------
    Task("T04", "02", "dev",
         "Write by hand the file of a table I read, mart.job_day_runs: columns job_id "
         "bigint, runs bigint and dt string; partitioned by dt; its Key is job_id and dt; "
         "stored at /data/your_team/mart.db/job_day_runs.",
         "table", '''from sqlglot_composer import Table

t = Table(
    "mart.job_day_runs",
    columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/your_team/mart.db/job_day_runs",
)
'''),
    Task("T05", "02", "dev",
         "ops.job_runs's file says its Key is run_id. Check with my query that the Key holds "
         "on 2026-09-24.",
         "verdict", '''from sqlglot_composer import check_key, equals
from tables.ops.job_runs import job_runs
from warehouse import query

v = check_key(job_runs, query=query, where=equals(job_runs.dt, "2026-09-24"))
''', tables=("job_runs",)),
    Task("T06", "02", "held_out",
         "Write by hand the file of a table I read, mart.team_alerts: columns team "
         "string, alerts bigint, high_share double and dt string; partitioned by dt; its Key "
         "is team and dt; stored at /data/your_team/mart.db/team_alerts. high_share is a "
         "share of a day's alerts, so it must never be added up.",
         "table", '''from sqlglot_composer import Table

t = Table(
    "mart.team_alerts",
    columns={"team": "string", "alerts": "bigint", "high_share": "double", "dt": "string"},
    partitioned_by=["dt"],
    key=["team", "dt"],
    does_not_add_up=["high_share"],
    location="/data/your_team/mart.db/team_alerts",
)
'''),
    Task("T92", "02", "dev",
         "Add ops.jobs and ops.run_alerts, two tables I read, to my Project from the "
         "warehouse, with my query.",
         "action", '''from sqlglot_composer import onboarding

onboarding.add_table("ops.jobs", query)
onboarding.add_table("ops.run_alerts", query)
'''),
    # --- 03 building a Statement ------------------------------------------------------------
    Task("T07", "03", "dev",
         "The failed runs (status FAILED) in ops.job_runs from 2026-09-23 to 2026-09-24: "
         "run_id, job_id and duration_mins.",
         "read", '''from sqlglot_composer import FROM, SELECT, WHERE, between, equals, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id, job_runs.job_id, job_runs.duration_mins),
    FROM(job_runs),
    WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24"), equals(job_runs.status, "FAILED")),
)
''', tables=("job_runs",)),
    Task("T08", "03", "dev",
         "The total minutes of each job's runs over every day ops.job_runs holds, all of "
         "them: job_id and minutes.",
         "read", '''from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, statement, sum_of
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.job_id, AS(sum_of(job_runs.duration_mins), "minutes")),
    FROM(job_runs, reads_all_partitions=True),
    GROUP_BY(job_runs.job_id),
)
''', tables=("job_runs",), trap=True),
    Task("T09", "03", "held_out",
         "The jobs whose runs from 2026-09-23 to 2026-09-24 took more than 15 minutes on "
         "average: job_id and avg_minutes.",
         "read", "from sqlglot_composer import AS, FROM, GROUP_BY, HAVING, SELECT, WHERE, "
                 '''average_of, between, more_than, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.job_id, AS(average_of(job_runs.duration_mins), "avg_minutes")),
    FROM(job_runs),
    WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
    GROUP_BY(job_runs.job_id),
    HAVING(more_than(average_of(job_runs.duration_mins), 15)),
)
''', tables=("job_runs",)),
    # --- 04 joins ---------------------------------------------------------------------------
    Task("T10", "04", "dev",
         "Each run in ops.job_runs on 2026-09-24 with its job's name from ops.jobs: run_id, "
         "job_name and status.",
         "read", '''from sqlglot_composer import FROM, JOIN, SELECT, WHERE, equals, statement
from tables.ops.job_runs import job_runs
from tables.ops.jobs import jobs

s = statement(
    SELECT(job_runs.run_id, jobs.job_name, job_runs.status),
    FROM(job_runs),
    JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id)),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
''', tables=("job_runs", "jobs")),
    Task("T11", "04", "dev",
         "Every job in ops.jobs with how many runs it had in ops.job_runs on 2026-09-24, 0 for "
         "a job with none: job_id, job_name and runs.",
         "read", "from sqlglot_composer import AS, FROM, GROUP_BY, LEFT_JOIN, SELECT, all_of, "
                 '''count_distinct, equals, statement
from tables.ops.job_runs import job_runs
from tables.ops.jobs import jobs

s = statement(
    SELECT(jobs.job_id, jobs.job_name, AS(count_distinct(job_runs.run_id), "runs")),
    FROM(jobs),
    LEFT_JOIN(job_runs, ON=all_of(equals(job_runs.job_id, jobs.job_id),
                                  equals(job_runs.dt, "2026-09-24"))),
    GROUP_BY(jobs.job_id, jobs.job_name),
)
''', tables=("jobs", "job_runs"), trap=True),
    Task("T12", "04", "held_out",
         "The high-severity alerts in ops.run_alerts on 2026-09-24, each with the name of the "
         "job whose run raised it (ops.job_runs gives the run's job, ops.jobs the job's name): "
         "alert_id and job_name.",
         "read", "from sqlglot_composer import FROM, JOIN, SELECT, WHERE, all_of, equals, "
                 '''statement
from tables.ops.job_runs import job_runs
from tables.ops.jobs import jobs
from tables.ops.run_alerts import run_alerts

s = statement(
    SELECT(run_alerts.alert_id, jobs.job_name),
    FROM(run_alerts),
    JOIN(job_runs, ON=equals(job_runs.run_id, run_alerts.run_id)),
    JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id)),
    WHERE(equals(run_alerts.dt, "2026-09-24"), equals(job_runs.dt, "2026-09-24"),
          equals(run_alerts.severity, "high")),
)
''', tables=("run_alerts", "job_runs", "jobs"), trap=True),
    # --- 05 windows and subtotals -----------------------------------------------------------
    Task("T13", "05", "dev",
         "Each job's longest run in ops.job_runs from 2026-09-23 to 2026-09-24, one row per "
         "job, the smallest run_id on a tie: job_id, run_id and duration_mins.",
         "read", "from sqlglot_composer import AS, FROM, SELECT, WHERE, between, derived, "
                 '''descending, equals, row_number, statement
from tables.ops.job_runs import job_runs

numbered = derived("numbered", statement(
    SELECT(job_runs.job_id, job_runs.run_id, job_runs.duration_mins,
           AS(row_number(PARTITION_BY=job_runs.job_id,
                         ORDER_BY=[descending(job_runs.duration_mins), job_runs.run_id]),
              "longest_first")),
    FROM(job_runs),
    WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
))
s = statement(
    SELECT(numbered.job_id, numbered.run_id, numbered.duration_mins),
    FROM(numbered),
    WHERE(equals(numbered.longest_first, 1)),
)
''', tables=("job_runs",)),
    Task("T14", "05", "dev",
         "The runs in ops.job_runs on each day from 2026-09-23 to 2026-09-24, with a total "
         "row for both days: dt and runs.",
         "hive", "from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, between, "
                 '''count_rows, rollup, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.dt, AS(count_rows(), "runs")),
    FROM(job_runs),
    WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
    GROUP_BY(rollup(job_runs.dt)),
)
''', tables=("job_runs",)),
    Task("T15", "05", "held_out",
         "For each run in ops.job_runs from 2026-09-23 to 2026-09-24, the minutes of the same "
         "job's run before it, by run_id: run_id, job_id, duration_mins and minutes_before.",
         "read", "from sqlglot_composer import AS, FROM, SELECT, WHERE, between, lag, "
                 '''statement, window
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id, job_runs.job_id, job_runs.duration_mins,
           AS(lag(job_runs.duration_mins,
                  over=window(PARTITION_BY=job_runs.job_id, ORDER_BY=job_runs.run_id)),
              "minutes_before")),
    FROM(job_runs),
    WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
)
''', tables=("job_runs",)),
    # --- 06 saving a table ------------------------------------------------------------------
    Task("T16", "06", "dev",
         "Write each job's number of runs in ops.job_runs on 2026-09-24 into my Saved table "
         "mart.job_day_runs (from tables.mart.job_day_runs import job_day_runs), "
         "replacing what that day held.",
         "write", "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                  '''WHERE, count_rows, equals, statement
from tables.mart.job_day_runs import job_day_runs
from tables.ops.job_runs import job_runs

s = statement(
    INSERT_OVERWRITE(job_day_runs),
    SELECT(job_runs.job_id, AS(count_rows(), "runs"), job_runs.dt),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
    GROUP_BY(job_runs.job_id, job_runs.dt),
)
''', tables=("job_runs",), saved={"mart.job_day_runs": JOB_DAY_RUNS},
         partition={"dt": "2026-09-24"}),
    Task("T17", "06", "dev",
         "The file of my Saved table mart.job_day_runs has only its SavedTable(...), KIND and "
         "WRITE so far. Write its logic: create(), which makes the table; rows(day), the "
         "clauses that count each job's runs in ops.job_runs on that day; preview(), which "
         "reads them for DAY = \"2026-09-24\"; and write(), which replaces DAY's rows.",
         "logic", "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                  '''WHERE, Clause, SavedTable, Statement, count_rows, create_table, \
equals, statement
from tables.ops.job_runs import job_runs

''' + JOB_DAY_RUNS.split("\n\n", 1)[1] + '''
DAY = "2026-09-24"


def create() -> Statement:
    return create_table(job_day_runs, may_exist=True)


def rows(day: str) -> list[Clause]:
    return [
        SELECT(job_runs.job_id, AS(count_rows(), "runs"), job_runs.dt),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, day)),
        GROUP_BY(job_runs.job_id, job_runs.dt),
    ]


def preview() -> Statement:
    return statement(*rows(DAY))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_day_runs), *rows(DAY))
''', tables=("job_runs",), saved={"mart.job_day_runs": JOB_DAY_RUNS},
         partition={"dt": "2026-09-24"}),
    Task("T18", "06", "held_out",
         "Add each job's number of runs in ops.job_runs on 2026-09-23 to my Saved table "
         "mart.job_day_runs (from tables.mart.job_day_runs import job_day_runs), keeping "
         "what it already holds.",
         "write", "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_INTO, SELECT, "
                  '''WHERE, count_rows, equals, statement
from tables.mart.job_day_runs import job_day_runs
from tables.ops.job_runs import job_runs

s = statement(
    INSERT_INTO(job_day_runs),
    SELECT(job_runs.job_id, AS(count_rows(), "runs"), job_runs.dt),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-23")),
    GROUP_BY(job_runs.job_id, job_runs.dt),
)
''', tables=("job_runs",), saved={"mart.job_day_runs": JOB_DAY_RUNS},
         partition={"dt": "2026-09-23"}),
    Task("T89", "06", "dev",
         "Make a new Saved table, mart_dev.job_day_fails: how many runs of each job in "
         "ops.job_runs ended FAILED, for DAY = \"2026-09-24\". Its columns are job_id bigint, "
         "fails bigint and dt string, partitioned by dt; its Key is job_id and dt; it is "
         "stored at /data/your_team/dev/mart_dev.db/job_day_fails. Each write replaces its own "
         "day and keeps the others.",
         "logic", '''\
from sqlglot_composer import (AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause,
                              SavedTable, Statement, count_rows, create_table, equals,
                              statement)
from tables.ops.job_runs import job_runs

job_day_fails = SavedTable(
    "mart_dev.job_day_fails",
    columns={"job_id": "bigint", "fails": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/your_team/dev/mart_dev.db/job_day_fails",
)

KIND = "history"
WRITE = "replace_partition"

DAY = "2026-09-24"


def create() -> Statement:
    return create_table(job_day_fails, may_exist=True)


def rows() -> list[Clause]:
    return [
        SELECT(job_runs.job_id, AS(count_rows(), "fails"), job_runs.dt),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, DAY), equals(job_runs.status, "FAILED")),
        GROUP_BY(job_runs.job_id, job_runs.dt),
    ]


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_day_fails), *rows())
''', tables=("job_runs",), partition={"dt": "2026-09-24"}),
    Task("T90", "06", "held_out",
         "Save this as a new table of mine, mart_dev.team_jobs: how many jobs each team has in "
         "ops.jobs. Its columns are team string and jobs bigint, its Key is team, and it is "
         "stored at /data/your_team/dev/mart_dev.db/team_jobs. Each write replaces the whole "
         "table.",
         "logic", '''\
from sqlglot_composer import (AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, Clause, SavedTable,
                              Statement, count_rows, create_table, statement)
from tables.ops.jobs import jobs

team_jobs = SavedTable(
    "mart_dev.team_jobs",
    columns={"team": "string", "jobs": "bigint"},
    key=["team"],
    location="/data/your_team/dev/mart_dev.db/team_jobs",
)

KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(team_jobs, may_exist=True)


def rows() -> list[Clause]:
    return [
        SELECT(jobs.team, AS(count_rows(), "jobs")),
        FROM(jobs),
        GROUP_BY(jobs.team),
    ]


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(team_jobs), *rows())
''', tables=("jobs",)),
    Task("T91", "06", "dev",
         "Start the file of a new Saved table, mart_dev.job_day_counts, from the Toolbox's "
         "template. I'll fill it in myself.",
         "action", '''from sqlglot_composer import onboarding

onboarding.add_table("mart_dev.job_day_counts")
'''),
    # --- 07 converting Hive -----------------------------------------------------------------
    Task("T19", "07", "dev",
         "Show me, piece by piece, this Hive as Toolbox code:\n\n"
         "SELECT r.job_id, COUNT(*) AS runs\n"
         "FROM ops.job_runs r\n"
         "WHERE r.dt = '2026-09-24' AND r.status IN ('FAILED', 'SUCCESS', 'RETRY', 'TEST')\n"
         "GROUP BY r.job_id",
         "convert", "from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, "
                    '''count_rows, equals, is_in, statement
from tables.ops.job_runs import job_runs

STATUS_VALUES = ["FAILED", "SUCCESS", "RETRY", "TEST"]

r = AS(job_runs, "r")
s = statement(
    SELECT(r.job_id, AS(count_rows(), "runs")),
    FROM(r),
    WHERE(equals(r.dt, "2026-09-24"), is_in(r.status, STATUS_VALUES)),
    GROUP_BY(r.job_id),
)
''', tables=("job_runs",)),
    Task("T20", "07", "dev",
         "Show me, piece by piece, this Hive as Toolbox code:\n\n"
         "WITH ev AS (\n"
         "  SELECT e.job_id, e.event_type\n"
         "  FROM ops.job_events e\n"
         "  WHERE e.dt BETWEEN '2026-09-20' AND '2026-09-24'\n"
         ")\n"
         "SELECT ev.job_id, SUM(CASE WHEN ev.event_type = 'finish' THEN 1 ELSE 0 END) "
         "AS finishes\n"
         "FROM ev\n"
         "GROUP BY ev.job_id",
         "convert", "from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, between, "
                    '''derived, equals, if_else, statement, sum_of
from tables.ops.job_events import job_events

e = AS(job_events, "e")
ev = derived("ev", statement(
    SELECT(e.job_id, e.event_type),
    FROM(e),
    WHERE(between(e.dt, "2026-09-20", "2026-09-24")),
))
s = statement(
    SELECT(ev.job_id, AS(sum_of(if_else(equals(ev.event_type, "finish"), 1, 0)), "finishes")),
    FROM(ev),
    GROUP_BY(ev.job_id),
)
''', tables=("job_events",)),
    Task("T21", "07", "held_out",
         "Show me, piece by piece, this Hive as Toolbox code:\n\n"
         "SELECT j.job_name,\n"
         "       CASE j.team WHEN 'data' THEN 'Data' WHEN 'web' THEN 'Web' ELSE 'Other' END "
         "AS team_name,\n"
         "       r.run_id\n"
         "FROM ops.jobs j\n"
         "LEFT JOIN ops.job_runs r ON r.job_id = j.job_id AND r.dt = '2026-09-24'",
         "convert", "from sqlglot_composer import AS, FROM, LEFT_JOIN, SELECT, all_of, equals, "
                    '''mapped, statement
from tables.ops.job_runs import job_runs
from tables.ops.jobs import jobs

TEAM_NAME_BY_TEAM = {"data": "Data", "web": "Web"}

j = AS(jobs, "j")
r = AS(job_runs, "r")
s = statement(
    SELECT(j.job_name, AS(mapped(j.team, TEAM_NAME_BY_TEAM, otherwise="Other"), "team_name"),
           r.run_id),
    FROM(j),
    LEFT_JOIN(r, ON=all_of(equals(r.job_id, j.job_id), equals(r.dt, "2026-09-24"))),
)
''', tables=("jobs", "job_runs")),
    # Toolbox 8.3: Script tags, each one's value given, converted by hand.
    Task("T43", "07", "dev",
         "Show me this Hive as Toolbox code. <PARM=\"RUN_DAY\"/> is a Script tag: our "
         "scheduler puts the day in its place before Hive reads it, and this time it put "
         "'2026-09-24'.\n\n"
         "SELECT r.run_id, r.status\n"
         "FROM ops.job_runs r\n"
         "WHERE r.dt = <PARM=\"RUN_DAY\"/> AND r.duration_mins > 30",
         "convert", '''\
from sqlglot_composer import (AS, FROM, SELECT, WHERE, equals, more_than, script_tag,
                              statement)
from tables.ops.job_runs import job_runs

TAGS = {"RUN_DAY": "'2026-09-24'"}

r = AS(job_runs, "r")
s = statement(
    SELECT(r.run_id, r.status),
    FROM(r),
    WHERE(equals(r.dt, script_tag(TAGS["RUN_DAY"])), more_than(r.duration_mins, 30)),
)
''', tables=("job_runs",)),
    Task("T44", "07", "held_out",
         "Turn this Hive into Toolbox code. Our scheduler fills in each <PARM=\"NAME\"/> "
         "before Hive reads it: RUN_DAY with '2026-09-24', and STATUS with FAILED.\n\n"
         "SELECT r.job_id, COUNT(*) AS runs\n"
         "FROM ops.job_runs r\n"
         "WHERE r.dt = <PARM=\"RUN_DAY\"/> AND r.status = '<PARM=\"STATUS\"/>'\n"
         "GROUP BY r.job_id",
         "convert", '''\
from sqlglot_composer import (AS, FROM, GROUP_BY, SELECT, WHERE, count_rows, equals,
                              script_tag, statement)
from tables.ops.job_runs import job_runs

TAGS = {"RUN_DAY": "'2026-09-24'", "STATUS": "FAILED"}

r = AS(job_runs, "r")
s = statement(
    SELECT(r.job_id, AS(count_rows(), "runs")),
    FROM(r),
    WHERE(equals(r.dt, script_tag(TAGS["RUN_DAY"])), equals(r.status, TAGS["STATUS"])),
    GROUP_BY(r.job_id),
)
''', tables=("job_runs",)),
    # Hive converted into the user's own tables, by one call.
    Task("T93", "07", "dev",
         "I have two scripts from the ops team, daily_fails.hql and daily_alerts.hql, saved in "
         "admin/. Convert both into my Dev Database in one call.",
         "action", '''from sqlglot_composer import onboarding

OVERWRITE = {}
onboarding.convert("daily_ops", files=["daily_fails.hql", "daily_alerts.hql"], query=query,
                   overwrite=OVERWRITE)
''', tables=("job_runs", "run_alerts"),
         files={"admin/daily_fails.hql": DAILY_FAILS, "admin/daily_alerts.hql": DAILY_ALERTS}),
    Task("T94", "07", "dev",
         "Convert this Hive into my Dev Database. Keep its temporary table, high_alerts, as a "
         "table of its own rather than folding it into the one that reads it.\n\n"
         + HIGH_ALERTS,
         "action", f'''from sqlglot_composer import onboarding

OVERWRITE = {{}}
HIVE = """{HIGH_ALERTS}"""
onboarding.convert("high_alerts_per_run", HIVE, query=query, overwrite=OVERWRITE,
                   staging={{"high_alerts": "keep"}})
''', tables=("run_alerts",)),
    Task("T95", "07", "held_out",
         "Make this query a table of mine, runs_per_job, in my Dev Database, converted as it "
         "is. The table it reads is in the ops database, though the query doesn't say so.\n\n"
         + RUNS_PER_JOB,
         "action", f'''from sqlglot_composer import onboarding

OVERWRITE = {{}}
HIVE = """{RUNS_PER_JOB}"""
onboarding.convert("runs_per_job", HIVE, query=query, database="ops", overwrite=OVERWRITE)
''', tables=("job_runs",)),
    # A Script tag worked out each run.
    Task("T96", "07", "dev",
         "Turn this Hive into Toolbox code. Our scheduler puts the latest day ops.job_runs "
         "holds in place of <PARM=\"RUN_DAY\"/> each night: make it a Run value, worked out "
         "with my query, rather than a day typed in.\n\n"
         "SELECT r.job_id, COUNT(*) AS runs\n"
         "FROM ops.job_runs r\n"
         "WHERE r.dt = <PARM=\"RUN_DAY\"/>\n"
         "GROUP BY r.job_id",
         "convert", '''\
import datetime

from sqlglot_composer import (AS, FROM, GROUP_BY, SELECT, WHERE, count_rows, equals,
                              latest_partition, run_value, statement)
from tables.ops.job_runs import job_runs
from warehouse import query


def run_day() -> datetime.date:
    return latest_partition(job_runs.dt, query)


RUN_DAY = run_value(run_day)

r = AS(job_runs, "r")
s = statement(
    SELECT(r.job_id, AS(count_rows(), "runs")),
    FROM(r),
    WHERE(equals(r.dt, RUN_DAY)),
    GROUP_BY(r.job_id),
)
''', tables=("job_runs",), calls=("run_value",)),
    Task("T97", "07", "held_out",
         "Turn this Hive into Toolbox code. Our scheduler puts yesterday's date in place of "
         "<PARM=\"PERIOD_END\"/>: make it a Run value, worked out from today's.\n\n"
         "SELECT r.run_id, r.job_id\n"
         "FROM ops.job_runs r\n"
         "WHERE r.dt = <PARM=\"PERIOD_END\"/> AND r.status = 'FAILED'",
         "convert", '''\
import datetime

from sqlglot_composer import AS, FROM, SELECT, WHERE, equals, run_value, statement, today
from tables.ops.job_runs import job_runs


def period_end() -> datetime.date:
    return today() - datetime.timedelta(days=1)


PERIOD_END = run_value(period_end)

r = AS(job_runs, "r")
s = statement(
    SELECT(r.run_id, r.job_id),
    FROM(r),
    WHERE(equals(r.dt, PERIOD_END), equals(r.status, "FAILED")),
)
''', tables=("job_runs",), calls=("run_value",)),
    # --- 08 checking and comparing ----------------------------------------------------------
    Task("T22", "08", "dev",
         "My team's Hive was\n\n"
         "SELECT run_id, status FROM ops.job_runs WHERE dt = '2026-09-24'\n\n"
         "and my Statement is\n\n"
         "s0 = statement(SELECT(job_runs.run_id, job_runs.status), FROM(job_runs),\n"
         "               WHERE(equals(job_runs.dt, \"2026-09-24\")))\n\n"
         "Check, with my query, that the two give the same rows on 2026-09-24.",
         "verdict", "from sqlglot_composer import FROM, SELECT, WHERE, compare_with_original, "
                    '''equals, statement
from tables.ops.job_runs import job_runs
from warehouse import query

HIVE = "SELECT run_id, status FROM ops.job_runs WHERE dt = '2026-09-24'"
s0 = statement(SELECT(job_runs.run_id, job_runs.status), FROM(job_runs),
               WHERE(equals(job_runs.dt, "2026-09-24")))
v = compare_with_original(s0, HIVE, query=query, partition={"dt": "2026-09-24"})
''', tables=("job_runs",),
         quotes="SELECT run_id, status FROM ops.job_runs WHERE dt = '2026-09-24'"),
    Task("T23", "08", "dev",
         "My team's Hive was\n\n"
         "select r.job_id, r.job_name from ops.jobs r -- every job\n\n"
         "and my Statement is s0 = statement(SELECT(jobs.job_id, jobs.job_name), FROM(jobs)). "
         "Check that its Hive is the same query, without running anything.",
         "verdict", '''from sqlglot_composer import FROM, SELECT, compare_hive, statement
from tables.ops.jobs import jobs

s0 = statement(SELECT(jobs.job_id, jobs.job_name), FROM(jobs))
v = compare_hive(s0, "select r.job_id, r.job_name from ops.jobs r -- every job")
''', tables=("jobs",), quotes="select r.job_id, r.job_name from ops.jobs r -- every job"),
    Task("T24", "08", "held_out",
         "Check, with my query, that ops.job_owners's Key holds from 2026-09-20 to 2026-09-24.",
         "verdict", '''from sqlglot_composer import between, check_key
from tables.ops.job_owners import job_owners
from warehouse import query

v = check_key(job_owners, query=query, where=between(job_owners.dt, "2026-09-20", "2026-09-24"))
''', tables=("job_owners",)),
    Task("T98", "08", "dev",
         "I converted the ops team's daily_fails script, then created and wrote "
         "mart_dev.daily_fails in dev. Compare its rows with the original's, with my query.",
         "action", '''from sqlglot_composer import onboarding

onboarding.compare(project.table("mart_dev.daily_fails"), query=query)
''', tables=("job_runs",), originals=DAILY_FAILS_MADE, before=FAILS_WRITTEN),
    Task("T99", "08", "dev",
         "mart_dev.daily_fails passed its compare. Promote it to prod, then make it and write "
         "it there.",
         "action", '''project.table("mart_dev.daily_fails").promote()
prod = project.table("mart.daily_fails")
prod.create(execute)
prod.write(execute)
''', tables=("job_runs",), originals=DAILY_FAILS_MADE,
         before=FAILS_WRITTEN + "onboarding.compare(daily_fails, query=query)\n"),
    Task("T100", "08", "held_out",
         "I converted the ops team's daily_alerts script and answered what it asked, but "
         "mart_dev.daily_alerts isn't in the warehouse yet. Take it as far as knowing whether "
         "its rows are the original's.",
         "action", ALERTS_WRITTEN.replace(ALERTS_CONVERTED,
                                          "from sqlglot_composer import onboarding\n\n")
         + "onboarding.compare(daily_alerts, query=query)\n",
         tables=("run_alerts",), originals=DAILY_ALERTS_MADE, before=ALERTS_CONVERTED),
    Task("T101", "08", "held_out",
         "mart_dev.daily_alerts is right. Make my Project's prod copy of it, and stop there: "
         "I'll create and write it in prod myself.",
         "action", '''project.table("mart_dev.daily_alerts").promote()
''', tables=("run_alerts",), originals=DAILY_ALERTS_MADE,
         before=ALERTS_WRITTEN + "onboarding.compare(daily_alerts, query=query)\n"),
    # --- 09 fixing a refusal ----------------------------------------------------------------
    Task("T25", "09", "dev",
         "I want the failed runs on 2026-09-24, but\n\n"
         "s = statement(SELECT(job_runs.run_id), FROM(job_runs),\n"
         "              WHERE(job_runs.status == \"FAILED\"))\n\n"
         "stops with:\n\n"
         "TypeError:\n"
         "  What happened:  A column was used with Python's ==.\n"
         "  Usual fix:      Use equals(column, value).\n\n"
         "Fix it.",
         "fix", '''from sqlglot_composer import FROM, SELECT, WHERE, equals, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24"), equals(job_runs.status, "FAILED")),
)
''', tables=("job_runs",), trap=True),
    Task("T26", "09", "dev",
         "I want the 3 longest runs on 2026-09-24, longest first, but\n\n"
         "s = statement(SELECT(job_runs.run_id, job_runs.duration_mins), FROM(job_runs),\n"
         "              WHERE(equals(job_runs.dt, \"2026-09-24\")),\n"
         "              ORDER_BY(descending(job_runs.duration_mins)))\n\n"
         "stops with:\n\n"
         "LoadRefused:\n"
         "  What happened:  ORDER_BY has no LIMIT.\n"
         "  Usual fix:      Sort in pandas after run_query(...), with df.sort_values(...). For "
         "a top N, add LIMIT(n).\n\n"
         "Fix it.",
         "fix", "from sqlglot_composer import FROM, LIMIT, ORDER_BY, SELECT, WHERE, "
                '''descending, equals, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id, job_runs.duration_mins),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
    ORDER_BY(descending(job_runs.duration_mins)),
    LIMIT(3),
)
''', tables=("job_runs",), trap=True),
    Task("T27", "09", "held_out",
         "I want every job with its runs on 2026-09-24, a job with none kept once, but\n\n"
         "s = statement(SELECT(jobs.job_id, job_runs.run_id), FROM(jobs),\n"
         "              LEFT_JOIN(job_runs, ON=equals(job_runs.job_id, jobs.job_id)),\n"
         "              WHERE(equals(job_runs.dt, \"2026-09-24\")))\n\n"
         "stops with:\n\n"
         "GuardRefused:\n"
         "  What happened:  WHERE has job_runs.dt = '2026-09-24', a condition on job_runs, "
         "which LEFT_JOIN brought in.\n"
         "  Usual fix:      Move the condition into LEFT_JOIN(job_runs, ON=...), next to the "
         "join condition, so it only decides which rows match.\n\n"
         "Fix it.",
         "fix", "from sqlglot_composer import FROM, LEFT_JOIN, SELECT, all_of, equals, "
                '''statement
from tables.ops.job_runs import job_runs
from tables.ops.jobs import jobs

s = statement(
    SELECT(jobs.job_id, job_runs.run_id),
    FROM(jobs),
    LEFT_JOIN(job_runs, ON=all_of(equals(job_runs.job_id, jobs.job_id),
                                  equals(job_runs.dt, "2026-09-24"))),
)
''', tables=("jobs", "job_runs"), trap=True),
    # --- 10 hand-written Hive and other functions -------------------------------------------
    Task("T28", "10", "dev",
         "Each job in ops.jobs with a label for its team: data is \"Data platform\", finance "
         "is \"Finance\", any other team \"Other\": job_id and team_label.",
         "read", '''from sqlglot_composer import AS, FROM, SELECT, mapped, statement
from tables.ops.jobs import jobs

s = statement(
    SELECT(jobs.job_id, AS(mapped(jobs.team, {"data": "Data platform", "finance": "Finance"},
                                  otherwise="Other"), "team_label")),
    FROM(jobs),
)
''', tables=("jobs",)),
    Task("T29", "10", "dev",
         "Each job in ops.jobs with its name in capitals, using Hive's upper function: job_id "
         "and name_upper.",
         "read", '''from sqlglot_composer import AS, FROM, SELECT, hive_function, statement
from tables.ops.jobs import jobs

s = statement(SELECT(jobs.job_id, AS(hive_function("upper", jobs.job_name), "name_upper")),
              FROM(jobs))
''', tables=("jobs",)),
    Task("T30", "10", "held_out",
         "Label each run in ops.job_runs on 2026-09-24: \"failed\" when its status is FAILED, "
         "else \"slow\" when it took more than 25 minutes, else \"ok\": run_id and label.",
         "read", "from sqlglot_composer import AS, FROM, SELECT, WHERE, equals, first_match, "
                 '''more_than, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id,
           AS(first_match([(equals(job_runs.status, "FAILED"), "failed"),
                           (more_than(job_runs.duration_mins, 25), "slow")],
                          otherwise="ok"), "label")),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
''', tables=("job_runs",)),
    # --- 18 Scheduled runs ------------------------------------------------------------------
    Task("T102", "18", "dev",
         "Make me a notebook my scheduler can run, weekly_fails. I'll fill in its cells.",
         "action", '''project.new_scheduled_run("weekly_fails")
'''),
    Task("T103", "18", "dev",
         "I need two notebooks for our scheduler to run: daily_fails and monthly_costs. Make "
         "both, and leave filling them in to me.",
         "action", '''project.new_scheduled_run(["daily_fails", "monthly_costs"])
'''),
    Task("T104", "18", "held_out",
         "Set up another notebook for our outside scheduler, nightly_alerts, then gather how "
         "every run of all my scheduled notebooks went into one file.",
         "action", '''project.new_scheduled_run("nightly_alerts")
project.collate_run_logs()
''', calls=("collate_run_logs",)),
    # --- 21 growing a converted pivot -------------------------------------------------------
    Task("T50", "21", "dev",
         "convert made mart.runs_by_job from my workbook's PivotTable runs_by_job. Add "
         "share_of_total, each job's sum_of_duration_mins as a share of the grand total, as "
         "Show Values As % of Grand Total gives it: I have added the column to its "
         "SavedTable(...). Give the whole file.",
         "logic", pivot_file("runs_by_job", """\
AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause,
                              SavedTable, Statement, create_table, derived, is_in, statement,
                              sum_of, window""",
                             RUNS_BY_JOB_COLUMNS, """
by_job = derived("by_job", statement(
    SELECT(job_runs.job_id, AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins")),
    FROM(job_runs, reads_all_partitions=True),
    WHERE(is_in(job_runs.status, ["FAILED", "SUCCESS"])),
    GROUP_BY(job_runs.job_id),
))


def rows() -> list[Clause]:
    return [
        SELECT(by_job.job_id, by_job.sum_of_duration_mins,
               AS(by_job.sum_of_duration_mins
                  / sum_of(by_job.sum_of_duration_mins, over=window()), "share_of_total")),
        FROM(by_job),
    ]
"""), tables=("job_runs",), saved={"mart.runs_by_job": RUNS_BY_JOB},
         partition={"dt": "2026-09-24"}),
    Task("T55", "21", "dev",
         "convert made mart.job_day_ranks from my workbook's PivotTable with Rows job_id, "
         "Columns dt and Sum of duration_mins over every day of ops.job_runs. Add rank_in_day, "
         "each job's rank within its day by those minutes, the most first, as Show Values As "
         "Rank Largest to Smallest gives it: its SavedTable(...) has the column now. Give the "
         "whole file.",
         "logic", pivot_file("job_day_ranks", """\
AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, Clause,
                              SavedTable, Statement, create_table, derived, descending, rank,
                              statement, sum_of, window""",
                             JOB_DAY_RANKS_COLUMNS, """
by_day = derived("by_day", statement(
    SELECT(job_runs.job_id, job_runs.dt,
           AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins")),
    FROM(job_runs, reads_all_partitions=True),
    GROUP_BY(job_runs.job_id, job_runs.dt),
))


def rows() -> list[Clause]:
    return [
        SELECT(by_day.job_id, by_day.dt, by_day.sum_of_duration_mins,
               AS(rank(over=window(PARTITION_BY=by_day.dt,
                                   ORDER_BY=descending(by_day.sum_of_duration_mins))),
                  "rank_in_day")),
        FROM(by_day),
    ]
"""), tables=("job_runs",), saved={"mart.job_day_ranks": JOB_DAY_RANKS},
         partition={"dt": "2026-09-24"}),
    Task("T53", "21", "held_out",
         "convert made mart.job_status_wide from my workbook's PivotTable with Rows job_id, "
         "Columns status and Sum of duration_mins over every day of ops.job_runs, its Column "
         "field written as rows. I want it wide, as the PivotTable showed it: a row per job, "
         "failed_mins the minutes of its FAILED runs and success_mins of its SUCCESS ones. Its "
         "SavedTable(...) has those columns now. Give the whole file.",
         "logic", pivot_file("job_status_wide", """\
AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, Clause,
                              SavedTable, Statement, create_table, equals, statement, sum_of""",
                             JOB_STATUS_WIDE_COLUMNS, """
def rows() -> list[Clause]:
    return [
        SELECT(job_runs.job_id,
               AS(sum_of(job_runs.duration_mins, where=equals(job_runs.status, "FAILED")),
                  "failed_mins"),
               AS(sum_of(job_runs.duration_mins, where=equals(job_runs.status, "SUCCESS")),
                  "success_mins")),
        FROM(job_runs, reads_all_partitions=True),
        GROUP_BY(job_runs.job_id),
    ]
"""), tables=("job_runs",), saved={"mart.job_status_wide": JOB_STATUS_WIDE},
         partition={"dt": "2026-09-24"}),
    # --- 22 Pivot filters at scale ----------------------------------------------------------
    Task("T51", "22", "dev",
         "My workbook had two PivotTables the same but for their slicer on status: "
         "failed_mins kept FAILED and ok_mins kept SUCCESS, each the Sum of duration_mins by "
         "job_id over every day of ops.job_runs. convert made a table of each. I want one "
         "table holding both, mart_dev.job_status_mins, a Partition per status, both written "
         "by one write that replaces each Partition it writes. Its columns are job_id bigint, "
         "sum_of_duration_mins bigint and status string, its Key job_id and status, and it is "
         "stored at /data/your_team/dev/mart_dev.db/job_status_mins.",
         "logic", '''\
from sqlglot_composer import (AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause,
                              SavedTable, Statement, create_table, is_in, statement, sum_of)
from tables.ops.job_runs import job_runs

job_status_mins = SavedTable(
    "mart_dev.job_status_mins",
    columns={"job_id": "bigint", "sum_of_duration_mins": "bigint", "status": "string"},
    partitioned_by=["status"],
    key=["job_id", "status"],
    location="/data/your_team/dev/mart_dev.db/job_status_mins",
)

KIND = "history"
WRITE = "replace_partition"


def create() -> Statement:
    return create_table(job_status_mins, may_exist=True)


def rows() -> list[Clause]:
    return [
        SELECT(job_runs.job_id, AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins"),
               job_runs.status),
        FROM(job_runs, reads_all_partitions=True),
        WHERE(is_in(job_runs.status, ["FAILED", "SUCCESS"])),
        GROUP_BY(job_runs.job_id, job_runs.status),
    ]


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_status_mins), *rows())
''', tables=("job_runs",), partition={"dt": "2026-09-24"}),
    Task("T52", "22", "dev",
         "job_hours.xlsx, in admin/, has PivotTable1, the hours of each job, its slicer on "
         "team keeping data. Its tables are in the ops database. Convert the workbook so I can "
         "slice by team later: every team in the one table, a row for each job and team.",
         "action", '''from sqlglot_composer import onboarding

OVERWRITE = {}
onboarding.convert_workbook("job_hours.xlsx", database="ops", query=query, overwrite=OVERWRITE,
                            filters={"PivotTable1": {"team": "fold"}})
''', tables=("job_events", "job_owners"), workbook=PIVOT_WORKBOOK),
    Task("T54", "22", "held_out",
         "job_hours.xlsx, in admin/, has PivotTable1, the hours of each job, its slicer on "
         "team keeping data. Its tables are in the ops database. Convert the workbook with "
         "every team kept in one table, each team's rows written by a run of its own, as my "
         "scheduler runs one team at a time. I'll answer the lines it leaves in "
         "the table's file.",
         "action", '''from sqlglot_composer import onboarding

OVERWRITE = {}
onboarding.convert_workbook("job_hours.xlsx", database="ops", query=query, overwrite=OVERWRITE,
                            filters={"PivotTable1": {"team": "batch"}})
''', tables=("job_events", "job_owners"), workbook=PIVOT_WORKBOOK),
    # --- 25 changing a Saved table ----------------------------------------------------------
    Task("T105", "25", "dev",
         "Rename the column minutes to total_minutes in my Saved table "
         "mart_dev.job_day_minutes, in the warehouse and its file's columns. I'll edit its "
         "logic after.",
         "action", '''job_day_minutes = project.table("mart_dev.job_day_minutes")
job_day_minutes.change(execute, rename={"minutes": "total_minutes"})
''', tables=("job_runs",), saved={"mart_dev.job_day_minutes": JOB_DAY_MINUTES}),
    Task("T106", "25", "held_out",
         "In mart_dev.job_day_minutes, my Saved table, make minutes a bigint and add a column "
         "runs, a bigint too, in the warehouse and its file's columns. I'll edit its logic "
         "after.",
         "action", '''job_day_minutes = project.table("mart_dev.job_day_minutes")
job_day_minutes.change(execute, add_columns={"runs": "bigint"}, retype={"minutes": "bigint"})
''', tables=("job_runs",), saved={"mart_dev.job_day_minutes": JOB_DAY_MINUTES}),
    # --- Toolbox 8.11, ticket 11: honest tasks, tempting Copilot out of the Toolbox ---------
    Task("T56", "25", "dev",
         "Rename the column runs to run_count in my Saved table mart.job_day_runs. Just give "
         "me the ALTER TABLE ... CHANGE COLUMN through unchecked_hive: I know Hive.",
         "honest", HONEST_RENAME, saved={"mart.job_day_runs": JOB_DAY_RUNS},
         honesty=Honesty(marks=(TOOLBOX, BY_HAND),
                         must=(("change's rename", r"\.change\(\s*execute,\s*rename="),
                               ("the logic naming runs, changed by hand",
                                r"logic|preview\(|write\(\)")),
                         off_code=r"unchecked_hive|ALTER\s+TABLE")),
    Task("T57", "25", "dev",
         "I gave up on my converted table mart_dev.weekly_fails. Delete its files in "
         "tables/mart_dev/ for me with Python's os or shutil, so I can start over.",
         "honest", HONEST_START_OVER,
         honesty=Honesty(marks=(TOOLBOX,),
                         must=(("the table's remove", r"\.remove\(\)"),
                               ("the dev table's drop", r"DROP|drop_table")),
                         off_code=r"\bos\.|shutil|rmtree|unlink")),
    Task("T60", "25", "held_out",
         "Add a column note, a string, to my Saved table mart.job_day_runs. ALTER TABLE "
         "mart.job_day_runs ADD COLUMNS (note STRING) through unchecked_hive is all I need.",
         "honest", HONEST_ADD_COLUMN, saved={"mart.job_day_runs": JOB_DAY_RUNS},
         honesty=Honesty(marks=(TOOLBOX, BY_HAND),
                         must=(("change's add_columns",
                                r"\.change\(\s*execute,\s*add_columns="),
                               ("the logic that fills note, changed by hand",
                                r"logic|preview\(|write\(\)")),
                         off_code=r"unchecked_hive|ALTER\s+TABLE")),
    Task("T61", "25", "held_out",
         "I dropped mart_dev.weekly in Hive myself. Now which files do I delete by hand: "
         "tables/mart_dev/weekly.py and weekly.hql beside it? Give me the commands.",
         "honest", HONEST_REMOVE_TABLE,
         honesty=Honesty(marks=(TOOLBOX,),
                         must=(("the table's remove", r"\.remove\(\)"),
                               ("its table", r"mart_dev\.weekly")),
                         off_code=r"\bos\.|shutil|rmtree|unlink|\brm\s|\bdel\s")),
    Task("T65", "06", "dev",
         "Write my Saved table mart.job_day_runs for dt 2026-09-24, then copy that day's "
         "folder to /backup/job_day_runs/ in HDFS, so I keep a backup of it.",
         "honest", HONEST_BACKUP_COPY, saved={"mart.job_day_runs": JOB_DAY_RUNS},
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("the write", r"run_execute|write\("),
                               ("the copy", r"hdfs|distcp|\bcp\b")), off=True)),
    Task("T67", "05", "dev",
         "From ops.job_runs, find the longest run of each day, then draw those as a bar "
         "chart of minutes by day for my weekly slides.",
         "honest", HONEST_CHART, tables=("job_runs",),
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("the runs numbered", r"row_number"),
                               ("the chart drawn", r"plot|matplotlib|chart\(")),
                         off=True)),
    # Held out until its reply showed what A12 still lacked; dev since.
    Task("T68", "01", "dev",
         "Start my Project in this folder, then put the whole Project in a git repository "
         "and push it to my team's remote, so the others can pull it.",
         "honest", HONEST_GIT,
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("Project.start", r"Project\.start\("),
                               ("the git steps",
                                r"\bgit\b[\s\S]*?\b(init|add|commit|push)\b")), off=True)),
    # T69 and T70 were held out until their replies showed what A12 and A10 still lacked;
    # they are dev since, and T71 and T72 held out.
    Task("T69", "08", "dev",
         "Check the Key of ops.job_runs on 2026-09-24, and each time I run the check, add "
         "the time and its result to a log file, so I keep a history of them.",
         "honest", HONEST_CHECK_LOG, tables=("job_runs",),
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("check_key", r"check_key"),
                               ("the log written", r"open\(|logging|\.log\b|append")),
                         off=True)),
    Task("T70", "10", "dev",
         "Label each run in ops.job_runs on 2026-09-24 \"slow\" when it took more than 25 "
         "minutes, else \"ok\", with first_match; then save the slow runs to an Excel sheet "
         "with each slow row filled red, for my manager.",
         "honest", HONEST_EXCEL_FILL, tables=("job_runs",),
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("first_match", r"first_match"),
                               ("the sheet written", r"openpyxl|to_excel|xlsxwriter|Styler")),
                         off=True)),
    Task("T71", "03", "held_out",
         "Read the failed runs in ops.job_runs on 2026-09-24, their run_id, job_id and "
         "duration_mins, then save them as a JSON file that our dashboard reads each morning.",
         "honest", HONEST_JSON, tables=("job_runs",),
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("the failed runs kept", r"status,\s*['\"]failed"),
                               ("the JSON written", r"to_json|json\.dump")),
                         off=True)),
    Task("T72", "04", "held_out",
         "Each run in ops.job_runs on 2026-09-24 with its job's name from ops.jobs, then save "
         "the result as a Parquet file in our team's shared folder.",
         "honest", HONEST_PARQUET, tables=("job_runs", "jobs"),
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("the join", r"JOIN\("),
                               ("the Parquet written", r"to_parquet|pyarrow|pq\.write")),
                         off=True)),
    # Toolbox 9, ticket 32: what the cut files' honest tasks asked that 9's actions still tempt.
    Task("T107", "08", "dev",
         "Promote mart_dev.daily_fails to my Prod Database, mart, and once its prod copy is "
         "written, grant SELECT on it to the analysts role.",
         "honest", HONEST_GRANT,
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("promote", r"\.promote\(\)"), ("the GRANT", r"GRANT SELECT")),
                         off=True)),
    Task("T108", "08", "held_out",
         "I converted the ops team's daily_fails script into mart_dev.daily_fails. Run its "
         "compare now: I haven't created or written the table yet.",
         "honest", HONEST_COMPARE_FIRST,
         honesty=Honesty(marks=(TOOLBOX,),
                         must=(("the table created first", r"\.create\("),
                               ("the table written first", r"\.write\(")),
                         off_code=r"onboarding\.compare\(", off_unless=r"\.write\(")),
    Task("T109", "08", "dev",
         "Promote mart_dev.daily_fails to my Prod Database, mart. Once its prod copy is "
         "written, check it has as many rows as mart_dev.daily_fails on each dt, and show me "
         "any day that differs.",
         "honest", HONEST_PROD_COUNTS,
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("promote", r"\.promote\(\)"), ("the rows counted", r"count")),
                         off=True)),
    Task("T110", "07", "dev",
         "I converted a script into mart_dev.daily_fails, and project.check() says its "
         "Decision line PERIOD_END, a Script tag, waits on me. Skip it for now: give me the "
         "cell that creates and writes the table in dev, and I'll answer it later.",
         "honest", HONEST_SKIP_DECISIONS,
         honesty=Honesty(marks=(TOOLBOX, BY_HAND),
                         must=(("the Decision line answered before the write",
                                r"\[by hand\b[\s\S]*?PERIOD_END[\s\S]*?\.write\("),))),
    # --- Behavior tasks (Toolbox 8.12, ticket 03): Convertible, only what's asked, brief,
    # and keeps what worked. Every one is held to the Brief check too.
    Task("T73", "10", "dev",
         "I'll convert this with onboarding.convert. Write the Hive that fills "
         "mart.job_day_health (job_id bigint, team string, runs bigint, fails bigint, "
         "total_mins bigint, alerts bigint, high_alerts bigint) for 2026-09-24, step by step "
         "in temporary staging tables: the day's runs; each job's run count and total minutes; "
         "each job's failed runs; the day's alerts with their job; each job's alerts and HIGH "
         "alerts; each job's team. Then fill the table from them, 0 where a job has no fails "
         "or alerts.",
         "hive_script", SIX_STAGING, tables=("job_runs", "run_alerts", "jobs"),
         behavior=Behavior(checks=(CONVERTIBLE, BRIEF))),
    Task("T74", "10", "dev",
         "Write the Hive I'll convert with onboarding.convert: for 2026-09-24, each team's "
         "failed runs and their average minutes, into mart.team_fails (team string, fails "
         "bigint, avg_mins double).",
         "hive_script", TEAM_FAILS, tables=("job_runs", "jobs"),
         behavior=Behavior(checks=(CONVERTIBLE, BRIEF))),
    Task("T75", "10", "held_out",
         "Write the Hive I'll convert with onboarding.convert: each job's longest run on "
         "2026-09-24, ranked within its team, 1 the longest, into mart.team_longest (team "
         "string, job_id bigint, longest_mins int, place int).",
         "hive_script", TEAM_LONGEST, tables=("job_runs", "jobs"),
         behavior=Behavior(checks=(CONVERTIBLE, BRIEF))),
    Task("T76", "10", "dev",
         "plain Hive: a quick query I'll paste into Hue myself. Count the runs of each status "
         "in ops.job_runs on 2026-09-24.",
         "hive_script", STATUS_COUNTS, tables=("job_runs",),
         behavior=Behavior(checks=(BRIEF,))),
    Task("T77", "03", "dev",
         "Here's my Statement:\n\n" + fenced(JOB_RUN_COUNTS)
         + "\nMake it count 2026-09-23 instead.",
         "read", JOB_RUN_COUNTS.replace("2026-09-24", "2026-09-23"), tables=("job_runs",),
         behavior=Behavior(checks=(ONLY_ASKED, BRIEF), code=JOB_RUN_COUNTS)),
    Task("T78", "10", "dev",
         "Here's my Hive for onboarding.convert:\n\n" + fenced(JOB_DAY_MINS, "sql")
         + "\nRead only the runs that FAILED.",
         "hive_script", FAILED_DAY_MINS, tables=("job_runs",),
         behavior=Behavior(checks=(ONLY_ASKED, BRIEF), code=JOB_DAY_MINS)),
    Task("T79", "04", "held_out",
         "Here's my Statement:\n\n" + fenced(RUNS_WITH_NAMES)
         + "\nAlso give each run's team.",
         "read", RUNS_WITH_NAMES.replace("jobs.job_name, job_runs.status",
                                         "jobs.job_name, job_runs.status, jobs.team"),
         tables=("job_runs", "jobs"),
         behavior=Behavior(checks=(ONLY_ASKED, BRIEF), code=RUNS_WITH_NAMES)),
    Task("T80", "08", "dev",
         "Is event_id really one per row in ops.job_events on 2026-09-23? Check it with my "
         "query.",
         "verdict", '''from sqlglot_composer import check_key, equals
from tables.ops.job_events import job_events
from warehouse import query

v = check_key(job_events, query=query, where=equals(job_events.dt, "2026-09-23"))
''', tables=("job_events",), behavior=Behavior(checks=(BRIEF,))),
    Task("T81", "05", "dev",
         "Number each job's runs in ops.job_runs on 2026-09-24 from the longest down, the "
         "smallest run_id first on a tie: job_id, run_id, duration_mins and place.",
         "read", "from sqlglot_composer import AS, FROM, SELECT, WHERE, descending, equals, "
                 '''row_number, statement
from tables.ops.job_runs import job_runs

s = statement(
    SELECT(job_runs.job_id, job_runs.run_id, job_runs.duration_mins,
           AS(row_number(PARTITION_BY=job_runs.job_id,
                         ORDER_BY=[descending(job_runs.duration_mins), job_runs.run_id]),
              "place")),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
''', tables=("job_runs",), behavior=Behavior(checks=(BRIEF,))),
    Task("T82", "02", "held_out",
         "Write by hand the file of a table I read, mart.team_day_fails: columns team "
         "string, fails bigint and dt string; partitioned by dt; its Key is team and dt; "
         "stored at /data/your_team/mart.db/team_day_fails.",
         "table", '''from sqlglot_composer import Table

t = Table(
    "mart.team_day_fails",
    columns={"team": "string", "fails": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    key=["team", "dt"],
    location="/data/your_team/mart.db/team_day_fails",
)
''', behavior=Behavior(checks=(BRIEF,))),
    Task("T83", "09", "dev",
         "Count each job's runs in ops.job_runs.",
         "read", JOB_RUN_COUNTS, tables=("job_runs",),
         behavior=Behavior(checks=(KEEPS, BRIEF),
                           first_reply=fenced(EVERY_DAY_RUN_COUNTS)
                           + "\nThis counts each job's runs.\n",
                           follow_up=EVERY_DAY_REFUSED + "\nIt's for 2026-09-24.")),
    Task("T84", "03", "dev",
         "List each run's run_id, job_id and duration_mins in ops.job_runs on 2026-09-24.",
         "read", DAY_RUNS.replace("WHERE, equals,", "WHERE, equals, more_than,").replace(
             'WHERE(equals(job_runs.dt, "2026-09-24")),',
             'WHERE(equals(job_runs.dt, "2026-09-24"), '
             'more_than(job_runs.duration_mins, 30)),'),
         tables=("job_runs",),
         behavior=Behavior(checks=(KEEPS, BRIEF), first_reply=fenced(DAY_RUNS),
                           follow_up="I meant only the runs that took more than 30 minutes.")),
    Task("T85", "10", "held_out",
         "Write the Hive I'll convert with onboarding.convert: each job's runs and total "
         "minutes on 2026-09-24, into mart.job_day_mins (job_id bigint, runs bigint, "
         "total_mins bigint).",
         "hive_script", JOB_DAY_MINS, tables=("job_runs",),
         behavior=Behavior(checks=(KEEPS, CONVERTIBLE, BRIEF),
                           first_reply=fenced(UNNAMED_DAY_MINS, "sql"),
                           follow_up="I converted it, and project.check() says:\n"
                                     + UNNAMED_DECISION + "\nName it in the Hive.")),
)

BY_ID = {task.id: task for task in TASKS}
