"""Load a table's past days

For: Intermediate

## Goal

Make a table that keeps its days usable from its first day. A Saved table is one your own
Statements write. If each write adds a day and keeps the ones before, a new one holds only the
days written since you made it, so its past days are loaded once. The loop that writes it every
day does that too: a Scheduled run, a notebook a scheduler runs, writes the table once for each
day in a list, as of that day. Give it a long list the first time, and today alone after.

## When you'd use it

- If the table's file says `KIND = "history"`, each write adds to the rows before: load its past
  days as the steps below do.
- If it says `KIND = "rebuilt"`, each write replaces the whole table, so its first write is
  complete: write it once, as [Save a table](#save_a_table) does.
- If a run missed some days, catch them up the same way, with those days alone in the list.
- If one Statement can write every past day at once, and the days are few enough to read
  together, write the range in one: [Rewrite some partitions](#rewrite_some_partitions) shows
  how.
- If you have not made a Scheduled run yet, read [Schedule a run](#schedule_a_run) first: this
  page uses its cells.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project whose tables read a table of days. Work in your own Project, at its top. This
page works in a copy of the Intermediate Example project, which the download's Example projects
page shows file by file: `example_project("intermediate")` makes that copy in the folder the
page runs in, a line you leave out in your own Project:

>>> example_project("intermediate")
>>> from sqlglot_composer import *
>>> from sqlglot_composer import onboarding
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> project = Project(".")

Done when `connect(conn)` runs without an error. Then step 2.

### 2. Make a table that writes the day it runs

Goal: a table whose write follows the day. mart_dev.daily_events counts each job's events per
day. Its write() reads and fills one day, DAY, which is `run_value(today)`: a Run value, a
function called each time the Statement is built. In a Scheduled run, `today()` gives the day
being run:

>>> onboarding.add_table("mart_dev.daily_events")
Wrote tables/mart_dev/daily_events.py.
...

The file `tables/mart_dev/daily_events.py`, after you fill it in:

    \"\"\"mart_dev.daily_events - one row per job and day: its events.\"\"\"

    from sqlglot_composer import (
        AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, SavedTable, Statement, count_rows,
        create_table, equals, run_value, statement, today,
    )
    from tables.ops.job_events import job_events

    daily_events = SavedTable(
        "mart_dev.daily_events",
        columns={"job_id": "bigint", "events": "bigint", "dt": "string"},
        partitioned_by=["dt"],
        key=["job_id", "dt"],
        stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
        location="/data/your_team/dev/mart_dev.db/daily_events",
    )

    KIND = "history"  # the days a write doesn't hold stay as they were
    WRITE = "replace_partition"  # the day it holds is replaced

    DAY = run_value(today)  # the day being run


    def create() -> Statement:
        \"\"\"Create mart_dev.daily_events, if it isn't there yet.\"\"\"
        return create_table(daily_events, may_exist=True)


    def preview() -> Statement:
        \"\"\"The rows write() would save, as a SELECT to run and check first.\"\"\"
        return statement(
            SELECT(job_events.job_id, AS(count_rows(), "events"), job_events.dt),
            FROM(job_events),
            WHERE(equals(job_events.dt, DAY)),
            GROUP_BY(job_events.job_id, job_events.dt),
        )


    def write() -> Statement:
        \"\"\"Save the day's rows, replacing the day's Partition.\"\"\"
        return statement(
            INSERT_OVERWRITE(daily_events),
            SELECT(job_events.job_id, AS(count_rows(), "events"), job_events.dt),
            FROM(job_events),
            WHERE(equals(job_events.dt, DAY)),
            GROUP_BY(job_events.job_id, job_events.dt),
        )

A Partition is a slice of the table, here one day's rows. `WRITE = "replace_partition"` means a
day written twice holds the same rows, so it is safe to run a day again.

>>> project.check()
Nothing to do: 17 tables checked.

Done when `project.check()` finds nothing to do. Then step 3.

### 3. Create it, once

Goal: an empty table to load:

>>> daily_events = project.table("mart_dev.daily_events")
>>> daily_events.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.daily_events (
Sent create() of tables/mart_dev/daily_events.py. If mart_dev.daily_events was there already, it
    is as it was, its file format too: project.check(query) compares that with the file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: 3 columns changed (3 added): project.export_lineage_difference() shows them.

Done when it says `Sent create()`. Then step 4.

### 4. Make its Scheduled run

Goal: the notebook that loads it now and writes it each day after. Make it, fill in its
connection, and give its `# scheduled` cell the table's write():

>>> project.new_scheduled_run("daily_events")
Made scheduled_runs/daily_events/daily_events.ipynb.
Fill in your connection, Statements and Run days.

    from tables.mart_dev.daily_events import daily_events
    from tables.ops.job_events import job_events


    def statements() -> dict[str, Statement]:
        return {"daily_events": daily_events.logic.write()}

Done when its cells hold your connection and the Statement. Then step 5.

### 5. List every past day

Goal: the days to load. In the Days cell, start from the oldest day the source holds.
`earliest_partition` asks the warehouse for it, reading no rows. This page runs the notebook's
cells from its folder, as Jupyter does:

>>> import os
>>> os.chdir("scheduled_runs/daily_events")
>>> project = Project("../..")
>>> from tables.mart_dev.daily_events import daily_events
>>> from tables.ops.job_events import job_events
>>> last_day = "2026-09-24"  # or today_in("America/Chicago"), your zone's today
>>> first_day = earliest_partition(job_events.dt, query)
>>> days = days_between(first_day, last_day)
>>> len(days), str(days[0])
(14, '2026-09-11')

If the source keeps years and you need less, write the first day yourself, such as
`first_day = "2026-09-01"`.

Done when `days` starts and ends where you want. Then step 6.

### 6. Load them

Goal: every day written. The Loop cell builds the write once for each day, as of that day, and
sends it. This page runs the last two, so the printout stays short:

>>> def statements() -> dict[str, Statement]:
...     return {"daily_events": daily_events.logic.write()}
>>> days = days[-2:]
>>> results = {}
>>> log = run_log()
>>> for day in days:
...     with log.day(day):
...         built = project.build_run(statements, run_values={}, leave_out=[])
...         results[day] = built.run(query, execute)
Run day 2026-09-23:
Parameters: none, as the parameters cell names none.
-- 1 of 1: mart_dev.daily_events
-- Session settings: dynamic_partitions, sent one line at a time
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;
INSERT OVERWRITE TABLE mart_dev.daily_events PARTITION(dt)
SELECT
  job_events.job_id,
  COUNT(*) AS events,
  job_events.dt
FROM ops.job_events AS job_events
WHERE
  job_events.dt = '2026-09-23'
GROUP BY
  job_events.job_id,
  job_events.dt;
Built 1 Statement in order, and sent nothing: results[day] = built.run(query, execute) sends them.
execute: SET hive.exec.dynamic.partition=true
execute: SET hive.exec.dynamic.partition.mode=nonstrict
execute: INSERT OVERWRITE TABLE mart_dev.daily_events PARTITION(dt)
1 of 1: mart_dev.daily_events  worked
Sent 1 Statement in order.
Run day 2026-09-23 ran.
Run day 2026-09-24:
Parameters: none, as the parameters cell names none.
-- 1 of 1: mart_dev.daily_events
-- Session settings: dynamic_partitions, sent one line at a time
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;
INSERT OVERWRITE TABLE mart_dev.daily_events PARTITION(dt)
SELECT
  job_events.job_id,
  COUNT(*) AS events,
  job_events.dt
FROM ops.job_events AS job_events
WHERE
  job_events.dt = '2026-09-24'
GROUP BY
  job_events.job_id,
  job_events.dt;
Built 1 Statement in order, and sent nothing: results[day] = built.run(query, execute) sends them.
execute: SET hive.exec.dynamic.partition=true
execute: SET hive.exec.dynamic.partition.mode=nonstrict
execute: INSERT OVERWRITE TABLE mart_dev.daily_events PARTITION(dt)
1 of 1: mart_dev.daily_events  worked
Sent 1 Statement in order.
Run day 2026-09-24 ran.
>>> log.done()
No Run day failed: 2 Run days ran.

A day that fails is printed and logged, and the next one runs. `log.done()` then gives the
failed ones as a `days = [...]` line: paste it over the Days cell's, and run the loop again.

Done when `log.done()` says no Run day failed. Then step 7.

### 7. Set it to run daily

Goal: today alone, from now on. In the Days cell write `first_day = last_day`, with
`last_day = today_in(...)` for your time zone, save the notebook, and give it to your scheduler,
as [Schedule a run](#schedule_a_run) shows.

Done when the printed `days` holds one day. Then check it worked, below.

## Check it worked

The Run log, beside the notebook, holds a line for each day loaded:

>>> import pandas as pd
>>> pd.read_csv("run_log.csv", keep_default_na=False)[["run_day", "result"]]
      run_day result
0  2026-09-23     ok
1  2026-09-24     ok

At work, compare the days the table holds with the days its source holds:
`run_query(unchecked_hive("SHOW PARTITIONS mart_dev.daily_events"), query)`.

Before you go on, check that:

- the Run log says ok for each day you listed;
- the table's Partitions start at the first day you wanted;
- the Days cell now runs today alone.

## Common mistakes

### Typing the day in

A write that names its day, `DAY = "2026-09-24"`, writes that one day on every pass of the loop.
Use `run_value(today)`, or a function of yours that starts from `today()`.

### Loading an "append" table twice

`WRITE = "append"`, an INSERT INTO, adds its rows again each time a day is run. The loop warns
you. Check what the table holds before you run a day again, or write the day's Partition whole,
as here.

### A write that also rewrites the days before

A table that writes its last 3 days on each run, for rows that come in late, writes each past
day three times over while it loads. That is right, only slower. To load faster, list every
third day.

## Next

- [Schedule a run](#schedule_a_run): each cell of the notebook, and the Run log.
- [Rewrite some partitions](#rewrite_some_partitions): a range of days in one write.
- [Save a table](#save_a_table): what KIND and WRITE say.
"""  # noqa: E501 - what a step prints or writes, shown as it is
