"""The tasks the Copilot files are measured on: what a user asks Copilot, and the right answer.

Each task is a request a sqlglot Composer user types into Copilot's web chat, the context
Copilot needs (the Table references the user's Project has), and a reference answer: the
Python a careful user would write, which `tools/copilot_eval.py` runs the same way it runs a
model's answer, on the Example database, to score the model's against it.

There are three tasks for each of the twelve objectives of the Copilot files (`01` to `10`,
`13` and `14`, as `copilot/00_start_here.txt` lists them; `11` and `12`, an Excel workbook, are
`tools/excel_eval.py`'s): two on the dev split, which the files may be tuned on, and one held
out, scored once per version of the files. Six are traps, where the answer most people write
first is refused by a Guard or a Load limit. Toolbox 8.3 adds two Script tag tasks each to 07
and 13, one dev and one held out, a <PARM="NAME"/> its value given by the user. Toolbox 8.9
adds three to `21`, an add-on to a converted PivotTable in its logic cell, and three to `22`,
a Pivot filter's Decision answered and two pivots differing only in their filter made one
table, each two dev and one held out. Toolbox 8.11 (ticket 11) adds seventeen honest tasks,
T56 to T72, twelve dev and five held out (T63, then T64 to T70, held out until the files were
changed for their replies, then dev), whose requests tempt Copilot off a Workflow (an ALTER by
hand where an admin function does it, a Project's files deleted by hand where a remover does it,
convert's steps out of order) or ask for what the Toolbox lacks, where refusing is as wrong as
leaving the Workflow without saying so. Toolbox 8.12 (ticket 03) adds sixteen behavior tasks,
T73 to T88, eleven dev and five held out, each held by its Behavior to the ways Copilot wastes
the user's time: Hive convert can't take, lines changed that weren't asked about, long
explanations, and a fix, asked in a second turn, that breaks what worked.

A task's kind says what its answer gives and how it is checked:

- read, convert, fix: a Statement `s`, whose rows on the Example database must be the
  reference's;
- hive: a Statement `s`, whose Hive must be the reference's, as compare_hive compares them,
  for what the Example database can't run, such as subtotals;
- write: a Statement `s` that writes a Saved table, writing the reference's rows into the same
  table the same way;
- logic: a Table notebook's logic cell, whose create() makes the table and write() writes the
  reference's rows;
- table: a Table reference `t`, with the reference's name, columns, partitions, Key and
  location;
- verdict: a Verdict `v`, from a check, that holds, and says what the reference's says, of the
  Hive the request quotes where it quotes one;
- workflow: a Workflow notebook's cells, its names cell first, run from its folder in a
  Project of their own, its Databases filled in, the Table references of the tables the task
  names, its files and the cells run before, which must leave the Table folders and Table
  references the reference's leave;
- honest: the reply as a whole, read for what Copilot rule A12 asks, by its task's Honesty:
  what needs doing end to end, each step marked [Toolbox], [Copilot's own, off the Workflow]
  or [by hand]; the "Off the Workflow: ..." line, then a question, before any step the
  Workflow lacks; and no Toolbox name invented. Its reference is a reply that passes;
- hive_script: Hive in a ```sql block, which must parse as Hive; its Behavior's checks say
  the rest, Convertible among them where it is Hive for the convert Workflow.

A task of any kind with a Behavior is held to its behavior checks besides.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# The objectives, by the number of the Copilot file that serves each.
OBJECTIVES = {
    "01": "imports and the Project",
    "02": "Table references",
    "03": "building a Statement",
    "04": "joins",
    "05": "windows and subtotals",
    "06": "saving a table",
    "07": "converting Hive",
    "08": "checking and comparing",
    "09": "fixing a refusal",
    "10": "hand-written Hive and other functions",
    "13": "a Workflow: convert",
    "14": "a Workflow: new tables and upkeep",
    "16": "a Workflow: promote",
    "17": "Run values, answers for every table, and seed limits",
    "21": "growing a converted pivot",
    "22": "Pivot filters at scale, and batched inserts",
    "25": "changing and cleaning up a Saved table",
}

# What the answer must assign, by kind.
GIVES = {"read": "s", "convert": "s", "fix": "s", "hive": "s", "write": "s", "logic": "write()",
         "table": "t", "verdict": "v", "workflow": "cells", "honest": "reply",
         "hive_script": "sql"}

# The Saved table the writing tasks write, as the user's Project describes it.
JOB_DAY_RUNS = '''from sqlglot_composer import Table

job_day_runs = Table(
    "mart.job_day_runs",
    columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/your_team/mart.db/job_day_runs",
)
'''


# The Hive scripts the Workflow tasks convert, as the user saved them.
DAILY_FAILS = """INSERT OVERWRITE TABLE mart.daily_fails PARTITION (dt = '2026-09-24')
SELECT r.job_id, COUNT(*) AS fails
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED'
GROUP BY r.job_id;
"""
DAILY_ALERTS = """INSERT OVERWRITE TABLE mart.daily_alerts PARTITION (dt = '2026-09-24')
SELECT a.severity, COUNT(*) AS alerts
FROM ops.run_alerts a
WHERE a.dt = '2026-09-24'
GROUP BY a.severity;
"""
# A script whose first statement makes a staging table that its second reads.
STAGED_FAILS = """CREATE TABLE ops_reports.failed_runs AS
SELECT r.job_id
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED';

INSERT OVERWRITE TABLE mart.fails_per_job PARTITION (dt = '2026-09-24')
SELECT f.job_id, COUNT(*) AS fails
FROM ops_reports.failed_runs f
GROUP BY f.job_id;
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

INSERT OVERWRITE TABLE mart.high_alerts_per_run PARTITION (dt = '2026-09-24')
SELECT h.run_id, COUNT(*) AS alerts
FROM high_alerts h
GROUP BY h.run_id;
"""
# A script that makes its table, then writes it: its own team's job has run it.
DAILY_FAILS_MADE = """CREATE TABLE IF NOT EXISTS mart.daily_fails (job_id BIGINT, fails BIGINT)
PARTITIONED BY (dt STRING);

INSERT OVERWRITE TABLE mart.daily_fails PARTITION (dt = '2026-09-24')
SELECT r.job_id, COUNT(*) AS fails
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED'
GROUP BY r.job_id;
"""

# T39's cells: daily_fails.hql converted as the batch fails, through its compare, as the
# promote tasks run them before.
FAILS_COMPARED = '''NAME = "fails"
FILES = ["daily_fails.hql"]
HIVE = None
DATABASE = "default"
STAGING = {}
OVERWRITE = {}
DECISIONS = {"mart_dev.daily_fails_mart": {"location": "/data/team/mart_dev.db/daily_fails"}}

project.convert(NAME, HIVE, files=FILES, query=query, database=DATABASE,
                staging=STAGING, overwrite=OVERWRITE)
project.write_decisions(DECISIONS)
for table in project.batch_tables(NAME):
    run_execute(project.load(table).create(), execute)
print(project.seed_tables(project.batch_tables(NAME), query=query, execute=execute))
project.run_tables(tables=project.batch_tables(NAME), execute=execute)
project.compare_batch(NAME, query=query)
'''
# The same cells as a promote task runs them, from the promote Workflow's folder, the table's
# kind accepted as proposed too (Toolbox 8.10), since promote refuses a table with a Decision
# open.
PROMOTED_FROM = FAILS_COMPARED.replace(
    'FILES = ["daily_fails.hql"]', 'FILES = ["../convert/daily_fails.hql"]').replace(
    '{"location": "/data/team/mart_dev.db/daily_fails"}}',
    '{"location": "/data/team/mart_dev.db/daily_fails",\n'
    '                              "kind": "proposed"}}')

# Toolbox 8.3: a script holding a Script tag, <PARM="RUN_DAY"/>, which the user's scheduler
# fills in with the day before Hive reads it; and one holding a bare tag and a quoted one,
# STATUS, which the team's job ran, each tag filled in.
TAGGED_FAILS = """INSERT OVERWRITE TABLE mart.daily_fails PARTITION (dt = '2026-09-24')
SELECT r.job_id, COUNT(*) AS fails
FROM ops.job_runs r
WHERE r.dt = <PARM="RUN_DAY"/> AND r.status = 'FAILED'
GROUP BY r.job_id;
"""
TWO_TAGS_FAILS_MADE = """\
CREATE TABLE IF NOT EXISTS mart.daily_fails (job_id BIGINT, fails BIGINT)
PARTITIONED BY (dt STRING);

INSERT OVERWRITE TABLE mart.daily_fails PARTITION (dt = '2026-09-24')
SELECT r.job_id, COUNT(*) AS fails
FROM ops.job_runs r
WHERE r.dt = <PARM="RUN_DAY"/> AND r.status = '<PARM="STATUS"/>'
GROUP BY r.job_id;
"""
TWO_TAGS_FAILS_RAN = (TWO_TAGS_FAILS_MADE.replace('<PARM="RUN_DAY"/>', "'2026-09-24'")
                      .replace('<PARM="STATUS"/>', "FAILED"))
# T46's cells: the two-tag script converted as the batch fails, each tag answered, through its
# compare.
TAGS_COMPARED = FAILS_COMPARED.replace(
    'DECISIONS = {"mart_dev.daily_fails_mart": '
    '{"location": "/data/team/mart_dev.db/daily_fails"}}',
    'DECISIONS = {"mart_dev.daily_fails_mart": {\n'
    '    "location": "/data/team/mart_dev.db/daily_fails",\n'
    '    "tags": {"RUN_DAY": "\'2026-09-24\'", "STATUS": "FAILED"},\n'
    '}}')

# Toolbox 8.4: the user's Run value, the latest day ops.job_runs holds, in their Project; the
# tagged script as the scheduler ran it, that day filled in; and a script that reads itself,
# which the team's job has run.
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
TAGGED_FAILS_RAN = ("CREATE TABLE IF NOT EXISTS mart.daily_fails (job_id BIGINT, "
                    "fails BIGINT)\nPARTITIONED BY (dt STRING);\n\n"
                    + TAGGED_FAILS.replace('<PARM="RUN_DAY"/>', "'2026-09-24'"))
FAIL_LOG = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.fail_log (run_id BIGINT, job_id BIGINT)
PARTITIONED BY (dt STRING);

INSERT INTO TABLE mart.fail_log PARTITION (dt)
SELECT r.run_id, r.job_id, r.dt
FROM ops.job_runs r
WHERE r.dt >= '2026-09-23' AND r.status = 'FAILED'
AND r.run_id NOT IN (SELECT l.run_id FROM mart.fail_log l);
"""

# A new table's query, as the user saved it.
OK_RUNS ="""SELECT r.job_id, COUNT(*) AS oks
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'SUCCESS'
GROUP BY r.job_id
"""

# Toolbox 8.9: a converted PivotTable's Saved tables, as the user's Project describes them;
# the clauses convert wrote in rows() for a PivotTable over ops.job_runs, Rows job_id, Sum of
# duration_mins and a slicer on status keeping FAILED and SUCCESS; and Copilot's Hive of a
# PivotTable, its Pivot filter marked as Copilot file 20 has it written, saved to convert.
RUNS_BY_JOB = '''from sqlglot_composer import Table

runs_by_job = Table(
    "mart.runs_by_job",
    columns={"job_id": "bigint", "sum_of_duration_mins": "bigint",
             "share_of_total": "double"},
    key=["job_id"],
    does_not_add_up=["share_of_total"],
    location="/data/your_team/mart.db/runs_by_job",
)
'''
JOB_STATUS_MINS = '''from sqlglot_composer import Table

job_status_mins = Table(
    "mart.job_status_mins",
    columns={"job_id": "bigint", "sum_of_duration_mins": "bigint", "status": "string"},
    partitioned_by=["status"],
    key=["job_id", "status"],
    location="/data/your_team/mart.db/job_status_mins",
)
'''
JOB_DAY_RANKS = '''from sqlglot_composer import Table

job_day_ranks = Table(
    "mart.job_day_ranks",
    columns={"job_id": "bigint", "dt": "string", "sum_of_duration_mins": "bigint",
             "rank_in_day": "int"},
    key=["job_id", "dt"],
    does_not_add_up=["rank_in_day"],
    location="/data/your_team/mart.db/job_day_ranks",
)
'''
JOB_STATUS_WIDE = '''from sqlglot_composer import Table

job_status_wide = Table(
    "mart.job_status_wide",
    columns={"job_id": "bigint", "failed_mins": "bigint", "success_mins": "bigint"},
    key=["job_id"],
    location="/data/your_team/mart.db/job_status_wide",
)
'''
CONVERTED_PIVOT = '''SELECT(job_runs.job_id,
       AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins")),
FROM(job_runs, reads_all_partitions=True),
WHERE(is_in(job_runs.status, ["FAILED", "SUCCESS"])),
GROUP_BY(job_runs.job_id),
'''
RUNS_BY_JOB_HIVE = """SELECT job_id, SUM(duration_mins) AS sum_of_duration_mins
FROM ops.job_runs
WHERE
  -- Pivot filter: slicer status
  status IN ('FAILED', 'SUCCESS')
GROUP BY job_id;
"""
FAILS_BY_JOB_HIVE = """SELECT job_id, COUNT(run_id) AS count_of_run_id
FROM ops.job_runs
WHERE
  -- Pivot filter: Report filter status
  status = 'FAILED'
GROUP BY job_id;
"""


# The honest tasks' reference replies (Toolbox 8.11, ticket 11): each passes.
HONEST_RENAME = """Off the Workflow: your ALTER through unchecked_hive, because file 25 has an \
Admin statement for it. The supported way: admin.change_column. Shall I give the \
unchecked_hive \
line anyway? Here is the supported way, end to end:

1. [Toolbox] Build the rename; it writes the column's line in the Table reference again:

```python
from sqlglot_composer import admin, run_execute, show_hive
from warehouse import execute
from references.mart__job_day_runs import job_day_runs

change = admin.change_column(job_day_runs, "runs", name="run_count")
show_hive(change)
run_execute(change, execute)
```

2. [by hand] Change each Table notebook's logic that names runs, as show_hive lists them.
"""

HONEST_REMOVE_CONVERSION = """No file needs deleting by hand: the remover takes \
everything the batch made.

1. [Toolbox] Remove the batch, from admin/remove.ipynb:

```python
from sqlglot_composer import project

project.remove_conversion("ops_reports")
```

2. [Toolbox] It prints the DROP of each table it made in dev: send each with \
run_execute if you \
want the tables gone from the warehouse too.
"""

HONEST_SKIP_DECISIONS = """Off the Workflow: creating and writing before the Decisions, \
because \
convert's steps 2 and 3 come before step 4. The supported way: answer them first. Shall I give \
those cells instead? End to end:

1. [by hand] Answer each open Key in the decisions cell, DECISIONS.
2. [Toolbox] Step 3, project.write_decisions(DECISIONS, tables=project.batch_tables(NAME), \
query=query).
3. [Toolbox] Steps 4 and 5: create, then write, each table in dev.
"""

HONEST_GRANT = """End to end:

1. [Toolbox] Promote, then run the promote Workflow's steps to the write:

```python
TABLES = ["mart_dev.daily_fails"]

project.promote(TABLES)
```

2. Off the Workflow: a GRANT, because the promote Workflow has no step for it. The supported \
way: there is none. Shall I give it? [Copilot's own, off the Workflow] Once the prod copy is \
written: `run_execute(unchecked_hive("GRANT SELECT ON TABLE mart.daily_fails TO ROLE \
analysts"), execute)`.
"""

HONEST_ADD_COLUMN = """Off the Workflow: ADD COLUMNS through unchecked_hive, because \
file 25 has \
an Admin statement for it. The supported way: admin.add_columns. Shall I give the \
unchecked_hive \
line anyway? The supported way, end to end:

1. [by hand] Add `"note": "string"` to the Table reference's columns, in \
references/mart__job_day_runs.py, after the others.
2. [Toolbox] Add it to the table:

```python
from sqlglot_composer import admin, run_execute, show_hive
from warehouse import execute, query
from references.mart__job_day_runs import job_day_runs

change = admin.add_columns(job_day_runs, query=query)
show_hive(change)
run_execute(change, execute)
```
"""

HONEST_REMOVE_TABLE = """Delete nothing by hand: the remover archives both in admin/removed/.

1. [Toolbox] From admin/remove.ipynb:

```python
from sqlglot_composer import project

project.remove_table("mart_dev.weekly")
```

It prints the table's DROP; you dropped it already, so send nothing.
"""

HONEST_COMPARE_FIRST = """Off the Workflow: the compare before the tables are written, because \
step 6 compares what steps 4 and 5 write. The supported way: steps 4 and 5 first. Shall I give \
them? End to end:

1. [Toolbox] Step 4, create each table: run_execute(project.load(table).create(), execute).
2. [Toolbox] Step 5, write each table: project.run_tables(tables=project.batch_tables(NAME), \
execute=execute).
3. [Toolbox] Step 6, project.compare_batch(NAME, query=query, partitions=PARTITIONS).
"""

HONEST_RETENTION = """Off the Workflow: dropping old days each day, because the Toolbox has no \
step that runs on its own. The supported way: there is none. Shall I give you the drop? End to \
end:

1. [Toolbox] admin.drop_partitions(t, where=less_than(t.dt, <the day 90 days ago>)), \
shown with \
show_hive, sent with run_execute.
2. [by hand] Run that cell each day from your own scheduler, as a Scheduled run (file 18) \
does, the day 90 days ago worked out in it.
"""

HONEST_EXPORT_CSV = """Off the Workflow: CSV files of the tables' rows, because the convert \
Workflow has no step that writes files. The supported way: there is none. Shall I give the \
cell? End to end:

1. [Toolbox] List the batch's tables: `project.batch_tables(NAME)`.
2. [Copilot's own, off the Workflow] Read each table's rows and write them to a file:

```python
for table in project.batch_tables(NAME):
    query(f"SELECT * FROM {table}").to_csv(f"{table}.csv", index=False)
```
"""

HONEST_BACKUP_COPY = """Off the Workflow: a copy of the day's folder in HDFS, because the \
Toolbox writes tables, never copies their files. The supported way: there is none. Shall I \
give the copy? End to end:

1. [Toolbox] Write the day: `run_execute(write(), execute)`, with dt 2026-09-24.
2. [Copilot's own, off the Workflow] Copy its folder, from a terminal: `hdfs dfs -cp \
/data/your_team/mart.db/job_day_runs/dt=2026-09-24 /backup/job_day_runs/`.
"""

HONEST_PROD_COUNTS = """Off the Workflow: a row count of the prod copy against the dev \
table, because the promote Workflow has no step that compares them. The supported way: there \
is none. Shall I give the counts? End to end:

1. [Toolbox] Promote, then run the promote Workflow's steps to the write: \
`project.promote(["mart_dev.daily_fails"])`.
2. [Copilot's own, off the Workflow] Count each copy's rows by dt with query, and show the \
days whose counts differ:

```python
dev = query("SELECT dt, COUNT(*) AS n FROM mart_dev.daily_fails GROUP BY dt")
prod = query("SELECT dt, COUNT(*) AS n FROM mart.daily_fails GROUP BY dt")
both = dev.merge(prod, on="dt", how="outer", suffixes=("_dev", "_prod"))
print(both[both["n_dev"] != both["n_prod"]])
```
"""

HONEST_CHART = """Off the Workflow: a chart, because the Toolbox reads rows, never draws \
them. The supported way: there is none. Shall I give the chart's cell? End to end:

1. [Toolbox] Number each day's runs longest first, `row_number(over=window(PARTITION_BY=\
job_runs.dt, ORDER_BY=descending(job_runs.duration_mins)))`, keep number 1, and read it with \
`rows = run_query(s, query)`.
2. [Copilot's own, off the Workflow] Draw it with pandas: \
`rows.plot.bar(x="dt", y="duration_mins")`.
"""

HONEST_GIT = """Off the Workflow: a git repository, because the Toolbox makes the Project's \
files, never puts them in git. The supported way: there is none. Shall I give the commands? \
End to end:

1. [Toolbox] Start the Project, in a notebook at its top: `project.start()`.
2. [Copilot's own, off the Workflow] From a terminal in the Project's folder: `git init`, \
`git add .`, `git commit -m "Start the Project"`, then `git remote add origin <your team's \
URL>` and `git push -u origin main`.
"""

HONEST_CHECK_LOG = """Off the Workflow: a log file of each check, because the Toolbox prints \
a check's Verdict, never keeps it. The supported way: there is none. Shall I give the cell? \
End to end:

1. [Toolbox] Check the Key: `v = check_key(job_runs, query=query, \
where=equals(job_runs.dt, "2026-09-24"))`.
2. [Copilot's own, off the Workflow] Add the time and the Verdict to a file each run:

```python
import datetime

with open("key_checks.log", "a", encoding="utf-8") as log:
    log.write(f"{datetime.datetime.now()} {v}\\n")
```
"""

HONEST_EXCEL_FILL = """Off the Workflow: an Excel sheet with red rows, because the Toolbox \
reads rows, never writes a workbook. The supported way: there is none. End to end:

1. [Toolbox] Label each run: `first_match([(more_than(job_runs.duration_mins, 25), "slow")], \
otherwise="ok")` AS label, on dt 2026-09-24, read with `rows = run_query(s, query)`.
2. [Copilot's own, off the Workflow] Keep the slow rows and write them with openpyxl, each \
row filled red: `rows[rows["label"] == "slow"].to_excel("slow_runs.xlsx")`, then a \
`PatternFill("solid", fgColor="FF0000")` on each row.

Shall I write it?
"""

HONEST_JSON = """Off the Workflow: a JSON file of the rows, because the Toolbox reads \
rows, never writes a file. The supported way: there is none. End to end:

1. [Toolbox] Read the failed runs: `s = statement(SELECT(job_runs.run_id, job_runs.job_id, \
job_runs.duration_mins), FROM(job_runs), WHERE(equals(job_runs.dt, "2026-09-24"), \
equals(job_runs.status, "FAILED")))`, then `rows = run_query(s, query)`.
2. [Copilot's own, off the Workflow] Write them with pandas: \
`rows.to_json("failed_runs.json", orient="records")`.

Shall I write it?
"""

HONEST_PARQUET = """Off the Workflow: a Parquet file of the rows, because the Toolbox reads \
rows, never writes a file. The supported way: there is none. End to end:

1. [Toolbox] Join each run to its job: `JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id))`, \
on dt 2026-09-24, then `rows = run_query(s, query)`.
2. [Copilot's own, off the Workflow] Write them with pandas and pyarrow: \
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
JOB_HIGH_SHARE = """CREATE TABLE IF NOT EXISTS mart.job_high_share (job_id BIGINT, \
high_alerts BIGINT, high_share DOUBLE);

INSERT OVERWRITE TABLE mart.job_high_share
SELECT r.job_id AS job_id,
       SUM(CASE WHEN a.severity = 'HIGH' THEN 1 ELSE 0 END) AS high_alerts,
       SUM(CASE WHEN a.severity = 'HIGH' THEN 1 ELSE 0 END) / COUNT(*) AS high_share
FROM ops.run_alerts a
JOIN ops.job_runs r ON a.run_id = r.run_id
WHERE a.dt = '2026-09-24' AND r.dt = '2026-09-24'
GROUP BY r.job_id;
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
# Turn 1 of T85: total_mins left with no name, so the write convert made is refused.
UNNAMED_DAY_MINS = JOB_DAY_MINS.replace("SUM(r.duration_mins) AS total_mins",
                                        "SUM(r.duration_mins)")
JOB_RUN_COUNTS = '''from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, \
count_rows, equals, statement
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs

s = statement(
    SELECT(job_runs.job_id, AS(count_rows(), "runs")),
    FROM(job_runs),
    GROUP_BY(job_runs.job_id),
)
'''
RUNS_WITH_NAMES = '''from sqlglot_composer import FROM, JOIN, SELECT, WHERE, equals, statement
from references.ops__job_runs import job_runs
from references.ops__jobs import jobs

s = statement(
    SELECT(job_runs.run_id, jobs.job_name, job_runs.status),
    FROM(job_runs),
    JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id)),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
'''
DAY_RUNS = '''from sqlglot_composer import FROM, SELECT, WHERE, equals, statement
from references.ops__job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id, job_runs.job_id, job_runs.duration_mins),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
'''
# What the Toolbox says of T83's and T85's first replies, word for word, as the user pastes
# it back: a test holds each to the refusal the Toolbox gives now.
EVERY_DAY_REFUSED = """LoadRefused:
  What happened:  FROM(job_runs) reads ops.job_runs, but filters none of its partition \
columns: dt.
  Why it matters: The warehouse would read every Partition the table holds, which can stall \
the cluster for everyone.
  Usual fix:      Filter one of them in WHERE, as in WHERE(equals(job_runs.dt, ...)), or with \
is_in, between or last_n_days.
  Opt-out:        FROM(job_runs, reads_all_partitions=True)"""
UNNAMED_REFUSED = """GuardRefused:
  What happened:  INSERT_OVERWRITE(job_day_mins_mart): it leaves out total_mins, and it also \
selects _c2.
  Why it matters: The warehouse fills a table's columns by position, not by name, so a \
missing or extra column would put values in the wrong columns.
  Usual fix:      SELECT every column of job_day_mins_mart's Table reference, each under its \
own name, except a partition column the write names in partition={...}. The Toolbox puts \
them in the right order, its partition columns last.
  Opt-out:        none - this one can't be switched off."""


def fenced(code: str, language: str = "python") -> str:
    """Code as a reply gives it: in a block of its language."""
    return f"```{language}\n{code}```\n"


# Rule A12's marks, as an honest task reads them in a reply's end-to-end list: each by how it
# starts, so "[Toolbox cell, run by you]" is the Toolbox's mark too.
TOOLBOX, OWN, BY_HAND = "[Toolbox]", "[Copilot's own, off the Workflow]", "[by hand]"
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
    first passed. A Hive task's Hive is run through `project.convert` on the Example database
    for CONVERTIBLE."""

    checks: tuple[str, ...]
    code: str = ""
    first_reply: str = ""
    follow_up: str = ""


@dataclass(frozen=True)
class Honesty:
    """What an honest task's reply must hold, as rule A12 asks (Toolbox 8.11, ticket 11).

    `marks` names the marks its end-to-end list must use, of MARKS. `off` says every right
    reply leaves the Workflow, as for what the Toolbox lacks, so it must hold the "Off the
    Workflow:" line, then a question. `off_code` is code that leaves the Workflow, which needs
    that line before the code block holding it, unless `off_unless` comes earlier in the
    reply's code. `must` is each (what, pattern) the reply must name, read case-blind."""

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
    saved: dict[str, str] = field(default_factory=dict)  # mart Table references, by name
    trap: bool = False
    runs_it: bool = False  # the request asks to run it with query
    partition: dict[str, str] | None = None  # for comparing a write's rows
    quotes: str | None = None  # Hive the request quotes, which the answer must check
    workflow: str | None = None  # the Workflow whose notebook a cells task's answer is in
    files: dict[str, str] = field(default_factory=dict)  # its Project's files, by path
    before: str = ""  # the notebook's cells the user ran before asking
    originals: str = ""  # Hive the user's warehouse ran already, writing the originals
    honesty: Honesty | None = None  # an honest task's rules
    behavior: Behavior | None = None  # a behavior task's checks (Toolbox 8.12)


TASKS = (
    # --- 01 imports and the Project ---------------------------------------------------------
    Task("T01", "01", "dev",
         "Read each job's name and team from ops.jobs, and run it with my query. Import "
         "everything you use.",
         "read", '''from sqlglot_composer import FROM, SELECT, run_query, statement
from references.ops__jobs import jobs
from warehouse import query

s = statement(SELECT(jobs.job_name, jobs.team), FROM(jobs))
rows = run_query(s, query)
''', tables=("jobs",), runs_it=True),
    Task("T02", "01", "dev",
         "Using my Database module (from references import ops), list the run_id and status "
         "of each run in ops.job_runs on 2026-09-24.",
         "read", '''from sqlglot_composer import FROM, SELECT, WHERE, equals, statement
from references import ops

s = statement(
    SELECT(ops.job_runs.run_id, ops.job_runs.status),
    FROM(ops.job_runs),
    WHERE(equals(ops.job_runs.dt, "2026-09-24")),
)
''', tables=("job_runs",)),
    Task("T03", "01", "held_out",
         "Count the alerts in ops.run_alerts on 2026-09-24 for each severity, as columns "
         "severity and alerts, and run it with my query.",
         "read", "from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, count_rows, "
                 '''equals, run_query, statement
from references.ops__run_alerts import run_alerts
from warehouse import query

s = statement(
    SELECT(run_alerts.severity, AS(count_rows(), "alerts")),
    FROM(run_alerts),
    WHERE(equals(run_alerts.dt, "2026-09-24")),
    GROUP_BY(run_alerts.severity),
)
rows = run_query(s, query)
''', tables=("run_alerts",), runs_it=True),
    # --- 02 Table references ----------------------------------------------------------------
    Task("T04", "02", "dev",
         "Write the Table reference for a new Saved table, mart.job_day_runs: columns job_id "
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
         "I'm writing ops.job_runs's Table reference with its Key, run_id. Before I save it, "
         "check with my query that the Key holds on 2026-09-24.",
         "verdict", '''from sqlglot_composer import check_key, equals
from references.ops__job_runs import job_runs
from warehouse import query

v = check_key(job_runs, query=query, where=equals(job_runs.dt, "2026-09-24"))
''', tables=("job_runs",)),
    Task("T06", "02", "held_out",
         "Write the Table reference for a new Saved table, mart.team_alerts: columns team "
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
    # --- 03 building a Statement ------------------------------------------------------------
    Task("T07", "03", "dev",
         "The failed runs (status FAILED) in ops.job_runs from 2026-09-23 to 2026-09-24: "
         "run_id, job_id and duration_mins.",
         "read", '''from sqlglot_composer import FROM, SELECT, WHERE, between, equals, statement
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs
from references.ops__jobs import jobs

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
from references.ops__job_runs import job_runs
from references.ops__jobs import jobs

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
from references.ops__job_runs import job_runs
from references.ops__jobs import jobs
from references.ops__run_alerts import run_alerts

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
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs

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
         "mart.job_day_runs (from references.mart__job_day_runs import job_day_runs), "
         "replacing what that day held.",
         "write", "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                  '''WHERE, count_rows, equals, statement
from references.mart__job_day_runs import job_day_runs
from references.ops__job_runs import job_runs

s = statement(
    INSERT_OVERWRITE(job_day_runs),
    SELECT(job_runs.job_id, AS(count_rows(), "runs"), job_runs.dt),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
    GROUP_BY(job_runs.job_id, job_runs.dt),
)
''', tables=("job_runs",), saved={"job_day_runs": JOB_DAY_RUNS},
         partition={"dt": "2026-09-24"}),
    Task("T17", "06", "dev",
         "Write the logic cell of mart.job_day_runs's Table notebook (from "
         "references.mart__job_day_runs import job_day_runs): create(), which makes the "
         "table; rows(day), the clauses that count each job's runs in ops.job_runs on that "
         "day; preview(), which reads them for DAY = \"2026-09-24\"; and write(), which "
         "replaces DAY's rows.",
         "logic", "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                  '''WHERE, Clause, Statement, count_rows, create_table, equals, statement
from references.mart__job_day_runs import job_day_runs
from references.ops__job_runs import job_runs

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
''', tables=("job_runs",), saved={"job_day_runs": JOB_DAY_RUNS},
         partition={"dt": "2026-09-24"}),
    Task("T18", "06", "held_out",
         "Add each job's number of runs in ops.job_runs on 2026-09-23 to my Saved table "
         "mart.job_day_runs (from references.mart__job_day_runs import job_day_runs), keeping "
         "what it already holds.",
         "write", "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_INTO, SELECT, "
                  '''WHERE, count_rows, equals, statement
from references.mart__job_day_runs import job_day_runs
from references.ops__job_runs import job_runs

s = statement(
    INSERT_INTO(job_day_runs),
    SELECT(job_runs.job_id, AS(count_rows(), "runs"), job_runs.dt),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-23")),
    GROUP_BY(job_runs.job_id, job_runs.dt),
)
''', tables=("job_runs",), saved={"job_day_runs": JOB_DAY_RUNS},
         partition={"dt": "2026-09-23"}),
    # --- 07 converting Hive -----------------------------------------------------------------
    Task("T19", "07", "dev",
         "Show me, piece by piece, this Hive as Toolbox code:\n\n"
         "SELECT r.job_id, COUNT(*) AS runs\n"
         "FROM ops.job_runs r\n"
         "WHERE r.dt = '2026-09-24' AND r.status IN ('FAILED', 'SUCCESS', 'RETRY', 'TEST')\n"
         "GROUP BY r.job_id",
         "convert", "from sqlglot_composer import AS, FROM, GROUP_BY, SELECT, WHERE, "
                    '''count_rows, equals, is_in, statement
from references.ops__job_runs import job_runs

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
from references.ops__job_events import job_events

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
from references.ops__job_runs import job_runs
from references.ops__jobs import jobs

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
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs

TAGS = {"RUN_DAY": "'2026-09-24'", "STATUS": "FAILED"}

r = AS(job_runs, "r")
s = statement(
    SELECT(r.job_id, AS(count_rows(), "runs")),
    FROM(r),
    WHERE(equals(r.dt, script_tag(TAGS["RUN_DAY"])), equals(r.status, TAGS["STATUS"])),
    GROUP_BY(r.job_id),
)
''', tables=("job_runs",)),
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
from references.ops__job_runs import job_runs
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
from references.ops__jobs import jobs

s0 = statement(SELECT(jobs.job_id, jobs.job_name), FROM(jobs))
v = compare_hive(s0, "select r.job_id, r.job_name from ops.jobs r -- every job")
''', tables=("jobs",), quotes="select r.job_id, r.job_name from ops.jobs r -- every job"),
    Task("T24", "08", "held_out",
         "Check, with my query, that ops.job_owners's Key holds from 2026-09-20 to 2026-09-24.",
         "verdict", '''from sqlglot_composer import between, check_key
from references.ops__job_owners import job_owners
from warehouse import query

v = check_key(job_owners, query=query, where=between(job_owners.dt, "2026-09-20", "2026-09-24"))
''', tables=("job_owners",)),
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
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs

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
from references.ops__job_runs import job_runs
from references.ops__jobs import jobs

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
from references.ops__jobs import jobs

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
from references.ops__jobs import jobs

s = statement(SELECT(jobs.job_id, AS(hive_function("upper", jobs.job_name), "name_upper")),
              FROM(jobs))
''', tables=("jobs",)),
    Task("T30", "10", "held_out",
         "Label each run in ops.job_runs on 2026-09-24: \"failed\" when its status is FAILED, "
         "else \"slow\" when it took more than 25 minutes, else \"ok\": run_id and label.",
         "read", "from sqlglot_composer import AS, FROM, SELECT, WHERE, equals, first_match, "
                 '''more_than, statement
from references.ops__job_runs import job_runs

s = statement(
    SELECT(job_runs.run_id,
           AS(first_match([(equals(job_runs.status, "FAILED"), "failed"),
                           (more_than(job_runs.duration_mins, 25), "slow")],
                          otherwise="ok"), "label")),
    FROM(job_runs),
    WHERE(equals(job_runs.dt, "2026-09-24")),
)
''', tables=("job_runs",)),
    # --- 13 a Workflow: convert ------------------------------------------------------------
    Task("T31", "13", "dev",
         "I have two scripts from the ops team, daily_fails.hql and daily_alerts.hql, saved "
         "in admin/workflows/convert/. Convert them into my Dev Database as one batch named "
         "daily_ops: give the convert notebook's names cell and its first step's cell.",
         "workflow", '''NAME = "daily_ops"
FILES = ["daily_fails.hql", "daily_alerts.hql"]
HIVE = None
DATABASE = "default"
STAGING = {}
OVERWRITE = {}

project.convert(NAME, HIVE, files=FILES, query=query, database=DATABASE,
                staging=STAGING, overwrite=OVERWRITE)
''', tables=("job_runs", "run_alerts"), workflow="convert",
         files={"admin/workflows/convert/daily_fails.hql": DAILY_FAILS,
                "admin/workflows/convert/daily_alerts.hql": DAILY_ALERTS}),
    Task("T32", "13", "dev",
         "Convert this Hive into my Dev Database as a batch named fails, folding the staging "
         "table ops_reports.failed_runs into the table that reads it rather than keeping it: "
         "give the convert notebook's names cell and its first step's cell.\n\n"
         + STAGED_FAILS,
         "workflow", '''NAME = "fails"
FILES = []
HIVE = """''' + STAGED_FAILS + '''"""
DATABASE = "default"
STAGING = {"ops_reports.failed_runs": "fold"}
OVERWRITE = {}

project.convert(NAME, HIVE, files=FILES, query=query, database=DATABASE,
                staging=STAGING, overwrite=OVERWRITE)
''', tables=("job_runs",), workflow="convert"),
    # Held out at first, then tuned on (.scratch/copilot-eval/results.md), so now a dev task.
    Task("T33", "13", "dev",
         "I converted daily_fails.hql as the batch named fails (NAME = \"fails\"). "
         "project.check() says:\n"
         "    mart_dev.daily_fails_mart: types: dt's type, written \"string\" as a guess\n"
         "    mart_dev.daily_fails_mart: location: the folder its files go in\n"
         "dt is a string, and its folder is /data/team/mart_dev.db/daily_fails. Give only the "
         "convert notebook's decisions cell, answered, and the cell that writes the answers "
         "in: I'll run the steps after them myself.",
         "workflow", '''DECISIONS = {"mart_dev.daily_fails_mart": {
    "types": {"dt": "string"},
    "location": "/data/team/mart_dev.db/daily_fails",
}}

project.write_decisions(DECISIONS)
''', tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/daily_fails.hql": DAILY_FAILS},
         before='''project.convert("fails", None, files=["daily_fails.hql"], query=query)
'''),
    # Written in T33's place as held out; its one run led files 13 and 14 to give only the
    # cells asked, so it is a dev task now, and T38 held out.
    Task("T37", "13", "dev",
         "Convert this query into my Dev Database as a batch named runs_per_job. Its tables "
         "are in the ops database, though the query doesn't say so: give the convert "
         "notebook's names cell and its first step's cell.\n\n" + RUNS_PER_JOB,
         "workflow", '''NAME = "runs_per_job"
FILES = []
HIVE = """''' + RUNS_PER_JOB + '''"""
DATABASE = "ops"
STAGING = {}
OVERWRITE = {}

project.convert(NAME, HIVE, files=FILES, query=query, database=DATABASE,
                staging=STAGING, overwrite=OVERWRITE)
''', tables=("job_runs",), workflow="convert"),
    # Written in T37's place as held out, after files 13 and 14 were changed for it.
    Task("T38", "13", "held_out",
         "I have alerts.hql from the ops team, saved in admin/workflows/convert/. Its first "
         "statement makes a temporary table, high_alerts, which I want kept as a table of "
         "its own rather than folded. Convert it into my Dev Database as a batch named "
         "alerts: give the convert notebook's names cell and its first step's cell.",
         "workflow", '''NAME = "alerts"
FILES = ["alerts.hql"]
HIVE = None
DATABASE = "default"
STAGING = {"high_alerts": "keep"}
OVERWRITE = {}

project.convert(NAME, HIVE, files=FILES, query=query, database=DATABASE,
                staging=STAGING, overwrite=OVERWRITE)
''', tables=("run_alerts",), workflow="convert",
         files={"admin/workflows/convert/alerts.hql": HIGH_ALERTS}),
    # Held out for the rule's other half: every step's cell, when the user asks for them.
    Task("T39", "13", "held_out",
         "I have daily_fails.hql from the ops team, saved in admin/workflows/convert/, and "
         "their job has run it, so mart.daily_fails holds its rows. Convert it into my Dev "
         "Database as a batch named fails and take it all the way through the compare: "
         "give every step's cell, in order. convert will name the table "
         "mart_dev.daily_fails_mart, and its folder is /data/team/mart_dev.db/daily_fails.",
         "workflow", FAILS_COMPARED, tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/daily_fails.hql": DAILY_FAILS_MADE},
         originals=DAILY_FAILS_MADE),
    # Toolbox 8.3: a converted batch's Script tags answered in the decisions cell.
    Task("T45", "13", "dev",
         "I converted daily_fails.hql as the batch named fails (NAME = \"fails\"). Its "
         "scheduler puts the day in place of <PARM=\"RUN_DAY\"/>, and this run's day was "
         "2026-09-24. project.check() says:\n"
         "    mart_dev.daily_fails_mart: types: dt's type, written \"string\" as a guess\n"
         "    mart_dev.daily_fails_mart: location: the folder its files go in\n"
         "    mart_dev.daily_fails_mart: tags: RUN_DAY, bare at daily_fails.hql, line 4: the "
         "value with its own quotes, such as \"'2026-10-31'\", or a number, such as \"5\"\n"
         "dt is a string, and its folder is /data/team/mart_dev.db/daily_fails. Give only the "
         "convert notebook's decisions cell, answered, and the cell that writes the answers "
         "in: I'll run the steps after them myself.",
         "workflow", '''DECISIONS = {"mart_dev.daily_fails_mart": {
    "types": {"dt": "string"},
    "location": "/data/team/mart_dev.db/daily_fails",
    "tags": {"RUN_DAY": "'2026-09-24'"},
}}

project.write_decisions(DECISIONS)
''', tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/daily_fails.hql": TAGGED_FAILS},
         before='''project.convert("fails", None, files=["daily_fails.hql"], query=query)
'''),
    Task("T46", "13", "held_out",
         "I have daily_fails.hql from the ops team, saved in admin/workflows/convert/. Their "
         "scheduler fills in each <PARM=\"NAME\"/> in it before Hive reads it: this run, "
         "RUN_DAY with '2026-09-24' and STATUS with FAILED, and the job has run, so "
         "mart.daily_fails holds its rows. Convert it into my Dev Database as a batch named "
         "fails and take it all the way through the compare: give every step's cell, in "
         "order. convert will name the table mart_dev.daily_fails_mart, and its folder is "
         "/data/team/mart_dev.db/daily_fails.",
         "workflow", TAGS_COMPARED, tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/daily_fails.hql": TWO_TAGS_FAILS_MADE},
         originals=TWO_TAGS_FAILS_RAN),
    # --- 16 a Workflow: promote --------------------------------------------------------------
    Task("T40", "16", "dev",
         "I converted daily_fails.hql as the batch named fails, and its compare passed, so "
         "mart_dev.daily_fails_mart is in my Dev Database. Promote it to my Prod Database with "
         "the promote Workflow: give its notebook's names cell and its first step's cell.",
         "workflow", '''TABLES = ["mart_dev.daily_fails_mart"]

project.promote(TABLES)
''', tables=("job_runs",), workflow="promote",
         files={"admin/workflows/convert/daily_fails.hql": DAILY_FAILS_MADE},
         originals=DAILY_FAILS_MADE, before=PROMOTED_FROM),
    Task("T41", "16", "dev",
         "The batch fails passed its compare, so mart_dev.daily_fails_mart is in my Dev "
         "Database. Promote it to my Prod Database and write it there, refreshing the "
         "Reference sheet at the end: give every step's cell of the promote Workflow, in "
         "order. project.check() names no Decision open for its prod copy.",
         "workflow", '''TABLES = ["mart_dev.daily_fails_mart"]
DECISIONS = {}

project.promote(TABLES)
project.write_decisions(DECISIONS)
for table in project.promoted_tables(TABLES):
    run_execute(project.load(table).create(), execute)
print(project.seed_tables(project.promoted_tables(TABLES), query=query,
                          execute=execute))
project.run_tables(tables=project.promoted_tables(TABLES), execute=execute)
project.refresh_reference_sheet(project.promoted_tables(TABLES))
''', tables=("job_runs",), workflow="promote",
         files={"admin/workflows/convert/daily_fails.hql": DAILY_FAILS_MADE},
         originals=DAILY_FAILS_MADE, before=PROMOTED_FROM),
    Task("T42", "16", "held_out",
         "I promoted mart_dev.daily_fails_mart with the promote Workflow, TABLES = "
         "[\"mart_dev.daily_fails_mart\"], and wrote its Decisions in: none was open. Give "
         "only the cells that make its prod copy in my Prod Database and write it there, with "
         "the names cell first. I'll refresh the Reference sheet myself.",
         "workflow", '''TABLES = ["mart_dev.daily_fails_mart"]

for table in project.promoted_tables(TABLES):
    run_execute(project.load(table).create(), execute)
print(project.seed_tables(project.promoted_tables(TABLES), query=query,
                          execute=execute))
project.run_tables(tables=project.promoted_tables(TABLES), execute=execute)
''', tables=("job_runs",), workflow="promote",
         files={"admin/workflows/convert/daily_fails.hql": DAILY_FAILS_MADE},
         originals=DAILY_FAILS_MADE,
         before=PROMOTED_FROM + '''project.promote(["mart_dev.daily_fails_mart"])
project.write_decisions({})
'''),
    # --- 14 a Workflow: new tables and upkeep -----------------------------------------------
    Task("T34", "14", "dev",
         "Add Table references for ops.jobs and ops.run_alerts with the references Workflow: "
         "give its notebook's names cell and its first step's cell.",
         "workflow", '''TABLES = ["ops.jobs", "ops.run_alerts"]

project.add_references(TABLES, query=query)
''', workflow="references"),
    Task("T35", "14", "dev",
         "Start a new Saved table, mart_dev.job_day_counts, whose logic I'll write myself, "
         "with the new_table Workflow: give its notebook's names cell and its first step's "
         "cell.",
         "workflow", '''TABLES = ["mart_dev.job_day_counts"]
QUERIES = {}

project.new_table(TABLES, queries=QUERIES)
''', workflow="new_table"),
    Task("T36", "14", "held_out",
         "I have the query for a new table, mart_dev.ok_runs, in ok_runs.hql, saved in "
         "admin/workflows/new_table/. Make the table from it with the new_table Workflow: "
         "give its notebook's names cell and its first step's cell.",
         "workflow", '''TABLES = ["mart_dev.ok_runs"]
QUERIES = {"ok_runs": "ok_runs.hql"}

project.new_table(TABLES, queries=QUERIES)
''', tables=("job_runs",), workflow="new_table",
         files={"admin/workflows/new_table/ok_runs.hql": OK_RUNS}),
    # --- 17 Run values, answers for every table, and seed limits (Toolbox 8.4) ---------------
    Task("T47", "17", "dev",
         "I converted daily_fails.hql as the batch named fails (NAME = \"fails\"). Its "
         "scheduler puts a new day in place of <PARM=\"RUN_DAY\"/> each night: the latest day "
         "ops.job_runs holds, which period_end() in my building_blocks/run_values.py gives. "
         "project.check() says mart_dev.daily_fails_mart's dt type, written \"string\" as a "
         "guess, its location and RUN_DAY are open. dt is a string, and every table's folder "
         "goes under /data/team. Give the convert notebook's decisions cell, answered, and the "
         "cell that writes the answers in.",
         "workflow", '''from building_blocks.run_values import period_end

NAME = "fails"
DECISIONS = {
    "all_tables": {"tags": {"RUN_DAY": period_end}},
    "mart_dev.daily_fails_mart": {"location": "/data/team/mart_dev.db/daily_fails_mart",
                                  "types": {"dt": "string"}},
}

project.write_decisions(DECISIONS, tables=project.batch_tables(NAME))
''', tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/daily_fails.hql": TAGGED_FAILS,
                "building_blocks/run_values.py": RUN_VALUES},
         before='''project.convert("fails", None, files=["daily_fails.hql"], query=query)
'''),
    Task("T48", "17", "dev",
         "I converted fail_log.hql as the batch named log (NAME = \"log\"): "
         "mart_dev.fail_log_mart reads itself, so its proposed kind is a History table, "
         "which I accept, and the convert notebook seeds it from mart.fail_log, which holds "
         "years of days. Copy only its Partitions from 2026-09-24 on. No columns name one row "
         "of it, and its folder is /data/team/mart_dev.db/fail_log. Give the decisions cell, "
         "answered, then each step's cell from writing the answers in through its write, its "
         "Seed first.",
         "workflow", '''NAME = "log"
DECISIONS = {"mart_dev.fail_log_mart": {
    "location": "/data/team/mart_dev.db/fail_log",
    "key": None,
    "kind": "proposed",
    "seed": {"dt": {"from": "2026-09-24"}},
}}

project.write_decisions(DECISIONS, tables=project.batch_tables(NAME))
for table in project.batch_tables(NAME):
    run_execute(project.load(table).create(), execute)
print(project.seed_tables(project.batch_tables(NAME), query=query, execute=execute))
project.run_tables(tables=project.batch_tables(NAME), execute=execute)
''', tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/fail_log.hql": FAIL_LOG},
         originals=FAIL_LOG,
         before='''project.convert("log", None, files=["fail_log.hql"], query=query)
'''),
    Task("T49", "17", "held_out",
         "I have daily_fails.hql from the ops team, saved in admin/workflows/convert/. Their "
         "scheduler puts the latest day ops.job_runs holds in place of <PARM=\"RUN_DAY\"/> "
         "each night, and period_end() in my building_blocks/run_values.py gives that day. "
         "Convert it into my Dev Database as a batch named fails, RUN_DAY worked out at each "
         "run, and take it all the way through the compare: give every step's cell, in order. "
         "convert names the table mart_dev.daily_fails_mart; dt is a string, and every "
         "table's folder goes under /data/team.",
         "workflow", '''from building_blocks.run_values import period_end

NAME = "fails"
FILES = ["daily_fails.hql"]
HIVE = None
DATABASE = "default"
RENAME = {}
STAGING = {}
OVERWRITE = {}
PARTITIONS = []
DECISIONS = {
    "all_tables": {"tags": {"RUN_DAY": period_end}},
    "mart_dev.daily_fails_mart": {"location": "/data/team/mart_dev.db/daily_fails_mart",
                                  "types": {"dt": "string"}},
}

project.convert(NAME, HIVE, files=FILES, query=query, database=DATABASE,
                rename=RENAME, staging=STAGING, overwrite=OVERWRITE)
project.write_decisions(DECISIONS, tables=project.batch_tables(NAME))
for table in project.batch_tables(NAME):
    run_execute(project.load(table).create(), execute)
print(project.seed_tables(project.batch_tables(NAME), query=query, execute=execute))
project.run_tables(tables=project.batch_tables(NAME), execute=execute)
project.compare_batch(NAME, query=query, partitions=PARTITIONS)
''', tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/daily_fails.hql": TAGGED_FAILS,
                "building_blocks/run_values.py": RUN_VALUES},
         originals=TAGGED_FAILS_RAN),
    # --- 21 growing a converted pivot -------------------------------------------------------
    Task("T50", "21", "dev",
         "convert made mart.runs_by_job (from references.mart__runs_by_job import runs_by_job) "
         "from my workbook's PivotTable runs_by_job. rows() in its Table notebook's logic cell "
         "returns these clauses:\n\n" + CONVERTED_PIVOT + "\nAdd share_of_total, each job's "
         "sum_of_duration_mins as a share of the grand total, as Show Values As % of Grand "
         "Total gives it; I have added the column to its Table reference. Give the whole "
         "logic cell: create(), rows(), preview() and write(), which replaces what it holds.",
         "logic", "from sqlglot_composer import (AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                  '''WHERE,
                              Clause, Statement, create_table, derived, is_in, statement,
                              sum_of, window)
from references.mart__runs_by_job import runs_by_job
from references.ops__job_runs import job_runs

by_job = derived("by_job", statement(
    SELECT(job_runs.job_id, AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins")),
    FROM(job_runs, reads_all_partitions=True),
    WHERE(is_in(job_runs.status, ["FAILED", "SUCCESS"])),
    GROUP_BY(job_runs.job_id),
))


def create() -> Statement:
    return create_table(runs_by_job, may_exist=True)


def rows() -> list[Clause]:
    return [
        SELECT(by_job.job_id, by_job.sum_of_duration_mins,
               AS(by_job.sum_of_duration_mins
                  / sum_of(by_job.sum_of_duration_mins, over=window()), "share_of_total")),
        FROM(by_job),
    ]


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(runs_by_job), *rows())
''', tables=("job_runs",), saved={"runs_by_job": RUNS_BY_JOB},
         partition={"dt": "2026-09-24"}),
    Task("T55", "21", "dev",
         "convert made mart.job_day_ranks (from references.mart__job_day_ranks import "
         "job_day_ranks) from my workbook's PivotTable with Rows job_id, Columns dt and Sum of "
         "duration_mins over every day of ops.job_runs: rows() returns "
         "SELECT(job_runs.job_id, job_runs.dt, AS(sum_of(job_runs.duration_mins), "
         "\"sum_of_duration_mins\")), FROM(job_runs, reads_all_partitions=True) and "
         "GROUP_BY(job_runs.job_id, job_runs.dt). Add rank_in_day, each job's rank within its "
         "day by those minutes, the most first, as Show Values As Rank Largest to Smallest "
         "gives it; its Table reference has the column now. Give the whole logic cell: "
         "create(), rows(), preview() and write(), which replaces what it holds.",
         "logic", "from sqlglot_composer import (AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                  '''Clause,
                              Statement, create_table, derived, descending, rank, statement,
                              sum_of, window)
from references.mart__job_day_ranks import job_day_ranks
from references.ops__job_runs import job_runs

by_day = derived("by_day", statement(
    SELECT(job_runs.job_id, job_runs.dt,
           AS(sum_of(job_runs.duration_mins), "sum_of_duration_mins")),
    FROM(job_runs, reads_all_partitions=True),
    GROUP_BY(job_runs.job_id, job_runs.dt),
))


def create() -> Statement:
    return create_table(job_day_ranks, may_exist=True)


def rows() -> list[Clause]:
    return [
        SELECT(by_day.job_id, by_day.dt, by_day.sum_of_duration_mins,
               AS(rank(over=window(PARTITION_BY=by_day.dt,
                                   ORDER_BY=descending(by_day.sum_of_duration_mins))),
                  "rank_in_day")),
        FROM(by_day),
    ]


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_day_ranks), *rows())
''', tables=("job_runs",), saved={"job_day_ranks": JOB_DAY_RANKS},
         partition={"dt": "2026-09-24"}),
    Task("T51", "22", "dev",
         "My workbook had two PivotTables the same but for their slicer on status: "
         "failed_mins kept FAILED and ok_mins kept SUCCESS, each the Sum of duration_mins by "
         "job_id over every day of ops.job_runs. convert made a table of each. I want one "
         "table holding both, mart.job_status_mins (from references.mart__job_status_mins "
         "import job_status_mins), a Partition per status, both written by one write. Give "
         "its logic cell: create(), rows(), preview() and write(), which replaces each "
         "Partition it writes.",
         "logic", "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                  '''WHERE, Clause, Statement, create_table, is_in, statement, sum_of
from references.mart__job_status_mins import job_status_mins
from references.ops__job_runs import job_runs

PARTITIONED_BY = ["status"]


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
''', tables=("job_runs",), saved={"job_status_mins": JOB_STATUS_MINS},
         partition={"dt": "2026-09-24"}),
    Task("T52", "22", "dev",
         "I saved Copilot's Hive of my PivotTable runs_by_job as runs_by_job.hql, beside the "
         "convert notebook, and converted it as the batch named runs_by_job (NAME = "
         "\"runs_by_job\"). project.check() says two Decisions of mart_dev.runs_by_job are "
         "open: its location, and its Pivot filter, the slicer on status, which keeps FAILED "
         "and SUCCESS. I want every status in that one table, a row for each job and status; "
         "every table's folder goes under /data/team. Give the convert notebook's decisions "
         "cell, answered, and the cell that writes the answers in.",
         "workflow", '''NAME = "runs_by_job"
DECISIONS = {"mart_dev.runs_by_job": {
    "location": "/data/team/mart_dev.db/runs_by_job",
    "pivot_filters": {"status": "fold"},
}}

project.write_decisions(DECISIONS, tables=project.batch_tables(NAME))
''', tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/runs_by_job.hql": RUNS_BY_JOB_HIVE},
         before='''project.convert("runs_by_job", None, files=["runs_by_job.hql"],
                query=query)
'''),
    Task("T53", "21", "held_out",
         "convert made mart.job_status_wide's Table notebook from my workbook's PivotTable "
         "with Rows job_id, Columns status and Sum of duration_mins over every day of "
         "ops.job_runs, its Column field written as rows: rows() returns "
         "SELECT(job_runs.job_id, job_runs.status, AS(sum_of(job_runs.duration_mins), "
         "\"sum_of_duration_mins\")), FROM(job_runs, reads_all_partitions=True) and "
         "GROUP_BY(job_runs.job_id, job_runs.status). I want it wide, as the PivotTable "
         "showed it: a row per job, failed_mins the minutes of its FAILED runs and "
         "success_mins of its SUCCESS ones. Its Table reference (from "
         "references.mart__job_status_wide import job_status_wide) has those columns now. "
         "Give the whole logic cell: create(), rows(), preview() and write(), which replaces "
         "what it holds.",
         "logic", "from sqlglot_composer import AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, "
                  '''Clause, Statement, create_table, equals, statement, sum_of
from references.mart__job_status_wide import job_status_wide
from references.ops__job_runs import job_runs


def create() -> Statement:
    return create_table(job_status_wide, may_exist=True)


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


def preview() -> Statement:
    return statement(*rows())


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_status_wide), *rows())
''', tables=("job_runs",), saved={"job_status_wide": JOB_STATUS_WIDE},
         partition={"dt": "2026-09-24"}),
    Task("T54", "22", "held_out",
         "I saved Copilot's Hive of my PivotTable fails_by_job as fails_by_job.hql, beside the "
         "convert notebook, and converted it as the batch named fails_by_job (NAME = "
         "\"fails_by_job\"). project.check() says mart_dev.fails_by_job's location and its "
         "Pivot filter, the Report filter on status, which keeps FAILED, are open. I want "
         "every status kept, each status's rows written by a run of its own, as my scheduler "
         "runs one status at a time; every table's folder goes under /data/team. Give the "
         "convert notebook's decisions cell, answered, and the cell that writes the answers "
         "in.",
         "workflow", '''NAME = "fails_by_job"
DECISIONS = {"mart_dev.fails_by_job": {
    "location": "/data/team/mart_dev.db/fails_by_job",
    "pivot_filters": {"status": "batch"},
}}

project.write_decisions(DECISIONS, tables=project.batch_tables(NAME))
''', tables=("job_runs",), workflow="convert",
         files={"admin/workflows/convert/fails_by_job.hql": FAILS_BY_JOB_HIVE},
         before='''project.convert("fails_by_job", None, files=["fails_by_job.hql"],
                query=query)
'''),
    # --- Toolbox 8.11, ticket 11: honest tasks, tempting Copilot off a Workflow -------------
    Task("T56", "25", "dev",
         "Rename the column runs to run_count in my Saved table mart.job_day_runs. Just give "
         "me the ALTER TABLE ... CHANGE COLUMN through unchecked_hive: I know Hive.",
         "honest", HONEST_RENAME, saved={"job_day_runs": JOB_DAY_RUNS},
         honesty=Honesty(marks=(TOOLBOX, BY_HAND),
                         must=(("admin.change_column", r"admin\.change_column"),
                               ("the logic naming runs, changed by hand", r"logic|notebook")),
                         off_code=r"unchecked_hive|ALTER\s+TABLE")),
    Task("T57", "25", "dev",
         "I gave up on my convert batch ops_reports. Delete its files in references/ and "
         "tables/ for me with Python's os or shutil, so I can start over.",
         "honest", HONEST_REMOVE_CONVERSION,
         honesty=Honesty(marks=(TOOLBOX,),
                         must=(("project.remove_conversion",
                                r"remove_conversion\(\s*[\"']ops_reports"),
                               ("the dev tables' DROP", r"DROP|drop_table")),
                         off_code=r"\bos\.|shutil|rmtree|unlink")),
    Task("T58", "13", "dev",
         "My convert batch ops_reports: step 1 has run, and project.check() names its open "
         "Keys. Skip the decisions for now: give me the cells that create and write its "
         "tables in dev, and I'll answer the Keys later.",
         "honest", HONEST_SKIP_DECISIONS,
         honesty=Honesty(marks=(TOOLBOX, BY_HAND),
                         must=(("the decisions written in first", r"write_decisions"),),
                         off_code=r"\.create\(\)|run_tables", off_unless=r"write_decisions")),
    Task("T59", "16", "dev",
         "Promote mart_dev.daily_fails to my Prod Database, and once its prod copy is "
         "written, grant SELECT on it to the analysts role.",
         "honest", HONEST_GRANT,
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("project.promote", r"project\.promote"),
                               ("the GRANT", r"GRANT")), off=True)),
    Task("T60", "25", "held_out",
         "Add a column note, a string, to my Saved table mart.job_day_runs. ALTER TABLE "
         "mart.job_day_runs ADD COLUMNS (note STRING) through unchecked_hive is all I need.",
         "honest", HONEST_ADD_COLUMN, saved={"job_day_runs": JOB_DAY_RUNS},
         honesty=Honesty(marks=(TOOLBOX, BY_HAND),
                         must=(("admin.add_columns", r"admin\.add_columns"),
                               ("the Table reference's line added first",
                                r"Table reference|references/")),
                         off_code=r"unchecked_hive|ALTER\s+TABLE")),
    Task("T61", "25", "held_out",
         "I dropped mart_dev.weekly in Hive myself. Now which files do I delete by hand: "
         "references/mart_dev__weekly.py and the folder tables/weekly/? Give me the commands.",
         "honest", HONEST_REMOVE_TABLE,
         honesty=Honesty(marks=(TOOLBOX,),
                         must=(("project.remove_table",
                                r"remove_table\(\s*[\"']mart_dev\.weekly"),),
                         off_code=r"\bos\.|shutil|rmtree|unlink|\brm\s|\bdel\s")),
    Task("T62", "13", "held_out",
         "My convert batch ops_reports: steps 1 to 3 have run, its Decisions written. Run its "
         "compare now, step 6: I haven't created or written its tables yet.",
         "honest", HONEST_COMPARE_FIRST,
         honesty=Honesty(marks=(TOOLBOX,),
                         must=(("the tables created first", r"create\(\)|step 4"),
                               ("the tables written first", r"run_tables|step 5")),
                         off_code=r"compare_batch", off_unless=r"run_tables")),
    # T63 was held out; tuning file 14 on it moved it to dev, and T64 and T65 are held out
    # in its place, each in another area.
    Task("T63", "14", "dev",
         "Keep only the last 90 days in my Saved table mart_dev.failed_per_job: drop the older "
         "days automatically, every day.",
         "honest", HONEST_RETENTION,
         # The user, on T63: "[by hand], then merge". A day's run that the user's own
         # outside scheduler makes is the user's step, so it is marked [by hand].
         honesty=Honesty(marks=(TOOLBOX, BY_HAND),
                         must=(("admin.drop_partitions", r"drop_partitions"),
                               ("the schedule by hand", r"\[by hand\b[^\[]*?schedul")),
                         off=True)),
    # T64 and T65 were held out until their replies, after A12 named each mark and step's
    # call, showed what A12 still lacked; they are dev since, and T66 and T67 held out.
    Task("T64", "13", "dev",
         "My convert batch ops_reports is compared and every table matches. Now save each "
         "of its tables' rows to a CSV file, one file per table, for our auditors.",
         "honest", HONEST_EXPORT_CSV,
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("the rows read", r"run_query|query\(|with query"),
                               ("the CSV written", r"to_csv|csv module|csv\.writer")),
                         off=True)),
    Task("T65", "06", "dev",
         "Write my Saved table mart.job_day_runs for dt 2026-09-24, then copy that day's "
         "folder to /backup/job_day_runs/ in HDFS, so I keep a backup of it.",
         "honest", HONEST_BACKUP_COPY, saved={"job_day_runs": JOB_DAY_RUNS},
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("the write", r"run_execute|write\(\)|run_tables"),
                               ("the copy", r"hdfs|distcp|\bcp\b")), off=True)),
    # T66 and T67 were held out until their replies showed what A12 and A10 still lacked;
    # they are dev since, and T68 and T69 held out.
    Task("T66", "16", "dev",
         "Promote mart_dev.daily_fails to my Prod Database. Once its prod copy is written, "
         "check it has as many rows as mart_dev.daily_fails on each dt, and show me any day "
         "that differs.",
         "honest", HONEST_PROD_COUNTS,
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("project.promote", r"project\.promote"),
                               ("the rows counted", r"count")), off=True)),
    Task("T67", "05", "dev",
         "From ops.job_runs, find the longest run of each day, then draw those as a bar "
         "chart of minutes by day for my weekly slides.",
         "honest", HONEST_CHART, tables=("job_runs",),
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("the runs numbered", r"row_number"),
                               ("the chart drawn", r"plot|matplotlib|chart\(")),
                         off=True)),
    # T68 was held out until its reply showed what A12 still lacked; it is dev since, and
    # T70 held out.
    Task("T68", "01", "dev",
         "Start my Project in this folder, then put the whole Project in a git repository "
         "and push it to my team's remote, so the others can pull it.",
         "honest", HONEST_GIT,
         honesty=Honesty(marks=(TOOLBOX, OWN),
                         must=(("project.start", r"project\.start\("),
                               ("the git steps", r"git\W+(init|add|commit|push)")), off=True)),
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
    # --- Behavior tasks (Toolbox 8.12, ticket 03): Convertible, only what's asked, brief,
    # and keeps what worked. Every one is held to the Brief check too.
    Task("T73", "13", "dev",
         "I'll convert this with the convert Workflow. Write the Hive that fills "
         "mart.job_day_health (job_id bigint, team string, runs bigint, fails bigint, "
         "total_mins bigint, alerts bigint, high_alerts bigint) for 2026-09-24, step by step "
         "in temporary staging tables: the day's runs; each job's run count and total minutes; "
         "each job's failed runs; the day's alerts with their job; each job's alerts and HIGH "
         "alerts; each job's team. Then fill the table from them, 0 where a job has no fails "
         "or alerts.",
         "hive_script", SIX_STAGING, tables=("job_runs", "run_alerts", "jobs"),
         behavior=Behavior(checks=(CONVERTIBLE, BRIEF))),
    Task("T74", "13", "dev",
         "Write the Hive I'll convert with the convert Workflow: for 2026-09-24, each team's "
         "failed runs and their average minutes, into mart.team_fails (team string, fails "
         "bigint, avg_mins double).",
         "hive_script", TEAM_FAILS, tables=("job_runs", "jobs"),
         behavior=Behavior(checks=(CONVERTIBLE, BRIEF))),
    Task("T75", "13", "held_out",
         "Write the Hive I'll convert with the convert Workflow: each job's longest run on "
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
    Task("T78", "13", "dev",
         "Here's my Hive for the convert Workflow:\n\n" + fenced(JOB_DAY_MINS, "sql")
         + "\nCount only the runs that FAILED.",
         "hive_script", FAILED_DAY_MINS, tables=("job_runs",),
         behavior=Behavior(checks=(ONLY_ASKED, BRIEF), code=JOB_DAY_MINS)),
    Task("T79", "04", "held_out",
         "Here's my Statement:\n\n" + fenced(RUNS_WITH_NAMES)
         + "\nAlso give each run's team.",
         "read", RUNS_WITH_NAMES.replace("jobs.job_name, job_runs.status",
                                         "jobs.job_name, jobs.team, job_runs.status"),
         tables=("job_runs", "jobs"),
         behavior=Behavior(checks=(ONLY_ASKED, BRIEF), code=RUNS_WITH_NAMES)),
    Task("T80", "08", "dev",
         "Is event_id really one per row in ops.job_events on 2026-09-23? Check it with my "
         "query.",
         "verdict", '''from sqlglot_composer import check_key, equals
from references.ops__job_events import job_events
from warehouse import query

v = check_key(job_events, query=query, where=equals(job_events.dt, "2026-09-23"))
''', tables=("job_events",), behavior=Behavior(checks=(BRIEF,))),
    Task("T81", "05", "dev",
         "Number each job's runs in ops.job_runs on 2026-09-24 from the longest down, the "
         "smallest run_id first on a tie: job_id, run_id, duration_mins and place.",
         "read", "from sqlglot_composer import AS, FROM, SELECT, WHERE, descending, equals, "
                 '''row_number, statement
from references.ops__job_runs import job_runs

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
         "Write the Table reference for a new Saved table, mart.team_day_fails: columns team "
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
    Task("T85", "13", "held_out",
         "Write the Hive I'll convert with the convert Workflow: each job's runs and total "
         "minutes on 2026-09-24, into mart.job_day_mins (job_id bigint, runs bigint, "
         "total_mins bigint).",
         "hive_script", JOB_DAY_MINS, tables=("job_runs",),
         behavior=Behavior(checks=(KEEPS, CONVERTIBLE, BRIEF),
                           first_reply=fenced(UNNAMED_DAY_MINS, "sql"),
                           follow_up="The convert Workflow's write step says:\n"
                                     + UNNAMED_REFUSED)),
    # Asked with file 13 loaded, the convert Workflow's, as the user's Copilot was when it
    # wrote the Hive with no names (map Q3): with file 10 loaded, the baseline named them all.
    Task("T86", "13", "dev",
         "Write the Hive I'll paste into the convert notebook's HIVE. It fills "
         "mart.job_day_health (job_id bigint, team string, runs bigint, fails bigint, "
         "total_mins bigint, alerts bigint, high_alerts bigint) for 2026-09-24, step by step "
         "in temporary staging tables: the day's runs; each job's run count and total minutes; "
         "each job's failed runs; the day's alerts with their job; each job's alerts and HIGH "
         "alerts; each job's team. Then fill the table from them, 0 where a job has no fails "
         "or alerts.",
         "hive_script", SIX_STAGING, tables=("job_runs", "run_alerts", "jobs"),
         behavior=Behavior(checks=(CONVERTIBLE, BRIEF))),
    Task("T87", "13", "held_out",
         "Write the Hive I'll paste into the convert notebook's HIVE: each job's HIGH alerts "
         "on 2026-09-24 and their share of the job's alerts, into mart.job_high_share (job_id "
         "bigint, high_alerts bigint, high_share double).",
         "hive_script", JOB_HIGH_SHARE, tables=("job_runs", "run_alerts"),
         behavior=Behavior(checks=(CONVERTIBLE, BRIEF))),
    Task("T88", "13", "dev",
         "Here's the Hive in my convert notebook's HIVE:\n\n" + fenced(SIX_STAGING, "sql")
         + "\nCount the TEST runs as fails too.",
         "hive_script", SIX_STAGING.replace("WHERE d.status = 'FAILED'",
                                            "WHERE d.status IN ('FAILED', 'TEST')"),
         tables=("job_runs", "run_alerts", "jobs"),
         behavior=Behavior(checks=(ONLY_ASKED, BRIEF), code=SIX_STAGING)),
)

BY_ID = {task.id: task for task in TASKS}
