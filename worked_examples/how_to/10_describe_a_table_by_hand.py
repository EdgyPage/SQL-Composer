"""Describe a table by hand

For: Intermediate

## Goal

Write a table's file yourself, one argument at a time, for a table onboarding.add_table can't
ask about. A table's file, `tables/<db>/<table>.py`, describes one table: its columns and their
types, its Partitions and its Key. Here the table is mart_dev.job_day, a table that doesn't
exist yet, with one row per job per day. Along the way you see what each argument of `Table` is
for: the columns and their types, `partitioned_by=`, `key=`, `does_not_add_up=` and `location=`,
and how to describe a table partitioned by two columns, whose days are written another way.

## When you'd use it

- If a table doesn't exist yet, such as one your own Python will write, or one another team is
  about to make, write its file by hand: there is nothing to DESCRIBE, so you write
  what it will hold.
- If you fill in the file onboarding.add_table makes for a Saved table, describe it in the same
  way, as [Save a table](#save_a_table) shows.
- If you know a table better than the warehouse does, fill in what DESCRIBE never holds, its
  Key and the columns that don't add up, even in a file
  onboarding.add_table wrote, as [Add your source tables](#add_your_tables_references) shows.
- If you have not yet done the Getting started how-tos, do
  [Start a Project](#start_a_project) and
  [Add your source tables](#add_your_tables_references) first.

## Steps

### 1. Copy the Intermediate Example project

Goal: a Project to work in. A Project is your folder at work, in the Toolbox's fixed
layout, and an Example project is one made for the Example database's tables, to read. Work in
your own Project, at its top. This page works in a copy of the Intermediate Example project,
which the download's Example projects page shows file by file: `example_project("intermediate")`
makes that copy in the folder the page runs in. It is a line of this page alone, not a Toolbox
name, as `conn` is this page's connection: in your own Project leave it out.

>>> example_project("intermediate")

Done when the folder holds the Intermediate Example project's files. Then step 2.

### 2. Import the Toolbox and your query

Goal: every name the steps call. Import the Toolbox, a source table from
its file and your query:

>>> from sqlglot_composer import *
>>> from tables.ops.region_costs import region_costs
>>> from warehouse import connect, query, execute
>>> connect(conn)
>>> project = Project(".")

Done when the three imports run without an error. Then step 3.

### 3. Decide what one row is

Goal: the sentence that decides the columns and the Key. Before you write anything, say in one
sentence what one row of the table is. For mart_dev.job_day it is "one job on one day": how many
times the job ran that day, how many of those runs failed, their minutes in all, and the
average minutes of a run. Each of those becomes a column, and the sentence decides the Key, the
columns whose values name exactly one row.

Done when you have the sentence, and the columns it names. Then step 4.

### 4. Write its file

Goal: one file every other file and notebook of the Project imports. It holds one call to
`Table`, in a folder named for the table's Database, the group of tables mart_dev in
mart_dev.job_day names, and is named for the table:

The file `tables/mart_dev/job_day.py`, after you write it:

    \"\"\"mart_dev.job_day - one row per job and day: runs, failed runs, minutes and the average.\"\"\"
    from sqlglot_composer import Table

    job_day = Table(
        "mart_dev.job_day",
        columns={
            "job_id": "bigint",
            "runs": "bigint",
            "failed_runs": "bigint",
            "minutes": "bigint",
            "avg_minutes": "double",  # minutes / runs: the average run that day
            "dt": "string",  # the day of the runs, as 2026-09-24
        },
        partitioned_by=["dt"],
        key=["job_id", "dt"],
        does_not_add_up=["avg_minutes"],
        location="/data/your_team/mart.db/job_day",
    )

What each argument says:

- `"mart_dev.job_day"` is the table's name as the warehouse knows it: the database, a dot, then
  the table.
- `columns=` maps each column's name to its Hive type, spelled as DESCRIBE prints it:
  `"bigint"` for whole numbers, `"string"` for text, `"double"` for numbers with a decimal
  point, `"decimal(10,2)"` for exact amounts such as money. The Toolbox checks the values you
  compare a typed column with, so comparing `job_day.runs` with `"3"` stops, since `"3"` is
  text.
- `partitioned_by=["dt"]` lists the columns the table is split into Partitions by, in the
  order Hive partitions by them: here one, the day. A Partition is a slice of the table: the
  rows that share one value of each of those columns. Each is a column in `columns=` too. The
  warehouse stores a Partition at a time, and every Statement that reads the table must filter
  at least one of them. A table that isn't partitioned, such as `ops.team_notes`, leaves it
  out.
- `key=["job_id", "dt"]` lists the columns that pick out one row of the table. A job has a row
  on every day, so `job_day.job_id` alone repeats; the job and the day together pick out one
  row. JOIN reads the Key to warn you when a join could repeat rows. A table with no Key,
  such as `ops.team_notes`, says `key=None`, and nothing is checked against one.
- `does_not_add_up=["avg_minutes"]` lists the columns that are averages, ratios or counts of
  different values. Adding up two days' averages gives a number that means nothing, so the
  Toolbox refuses to add these up.
- `location="/data/your_team/mart.db/job_day"` is the table's own folder, used exactly as you
  write it: the Toolbox adds nothing to it. Only a table you create yourself has one, and no
  two of your Saved tables may name one folder. A Saved table is a real table your own
  Statements write. A table someone else owns, such as `ops.job_events`, leaves it out.

Done when tables/mart_dev/job_day.py holds the call to `Table` above. Then step 5.

### 5. Check that the Project finds it

Goal: the table among the Project's own. The Project finds every table by its file, so there is
nothing to register. `project.check()` reads each file, and names one that doesn't import:

>>> project.check()  # -> a report, printed
Nothing to do: 17 tables checked.

Done when it says `Nothing to do`. Then step 6.

### 6. Import it

Goal: the table by its name. Import it from its file, as any other table:

>>> from tables.mart_dev.job_day import job_day
>>> job_day  # -> Table
Table('mart_dev.job_day', columns: job_id, runs, failed_runs, minutes, avg_minutes, dt)

Done when `job_day` shows its six columns. Then step 7.

### 7. Read it in a Statement

Goal: a Statement, one query, that reads your table. A file written by hand works
exactly like one onboarding.add_table wrote. Its columns are its attributes, and a
Statement reads it with `FROM`:

>>> long_days = statement(  # -> Statement
...     SELECT(job_day.job_id, job_day.dt, job_day.minutes),
...     FROM(job_day),
...     WHERE(between(job_day.dt, "2026-09-23", "2026-09-24"), at_least(job_day.minutes, 30)),
... )
>>> text = show_hive(long_days)  # -> str
SELECT
  job_day.job_id,
  job_day.dt,
  job_day.minutes
FROM mart_dev.job_day AS job_day
WHERE
  job_day.dt BETWEEN '2026-09-23' AND '2026-09-24' AND job_day.minutes >= 30;

The table mart_dev.job_day isn't on the Example database, so this how-to shows its Hive but
can't run it. At work, once the table exists and holds some days, `run_query(long_days, query)`
runs it.

Done when the Hive reads `FROM mart_dev.job_day AS job_day`. Then step 8.

### 8. Read a table partitioned by two columns

Goal: a Statement on a table whose days are written another way. The Project's
`ops.region_costs`, each job's cost in cents per region per day, is partitioned by two columns:
the region, then the day. Its Key is the job, the region and the day. It writes its days like
20260924 rather than 2026-09-24. onboarding.add_table wrote its file,
tables/ops/region_costs.py, from its DESCRIBE, both partition columns among it, and its
Key was filled in by hand:

    partitioned_by=["region", "dt"],
    key=["job_id", "region", "dt"],  # filled in by hand

The Toolbox compares a value with a column exactly as you write it, so write each day the
table's way:

>>> costs = statement(  # -> Statement
...     SELECT(region_costs.job_id, region_costs.cost_cents),
...     FROM(region_costs),
...     WHERE(equals(region_costs.dt, "20260923")),
... )
>>> run_query(costs, query)  # -> DataFrame
   job_id  cost_cents
0       1         120
1       2         180

Filtering either partition column is enough for the Load limit, the check that refuses a
Statement that would read too much: the step above filters the day alone, and one that filters
the region alone, or both, is let through too.

Done when the result holds jobs 1 and 2. Then step 9.

### 9. Keep a range of days written another way

Goal: several days from the same table. Days written year first, as both 20260924 and
2026-09-24 are, sort in date order as text, so `between` works on them as on dates:

>>> two_days = statement(  # -> Statement
...     SELECT(region_costs.job_id, region_costs.cost_cents),
...     FROM(region_costs),
...     WHERE(between(region_costs.dt, "20260923", "20260924")),
... )
>>> text = show_hive(two_days)  # -> str
SELECT
  region_costs.job_id,
  region_costs.cost_cents
FROM ops.region_costs AS region_costs
WHERE
  region_costs.dt BETWEEN '20260923' AND '20260924';

Done when the Hive's WHERE reads `BETWEEN '20260923' AND '20260924'`. Then check it worked,
below.

## Check it worked

Compare a table that already exists with its file:

>>> check_table_reference(region_costs, query=query)  # -> Verdict
ops.region_costs matches its Table reference.

It matches, both partition columns in their order included.

The table mart_dev.job_day doesn't exist yet. `create_table` writes the Hive that makes it from
your table's file: read it to check the columns, their types and the partition are what you
meant.

>>> text = show_hive(create_table(job_day))  # -> str
CREATE EXTERNAL TABLE mart_dev.job_day (
  job_id BIGINT,
  runs BIGINT,
  failed_runs BIGINT,
  minutes BIGINT,
  avg_minutes DOUBLE,
  PRIMARY KEY (job_id, dt) DISABLE NOVALIDATE
)
PARTITIONED BY (
  dt STRING
)
STORED AS ORC
LOCATION '/data/your_team/mart.db/job_day';

The partition column, dt, goes under PARTITIONED BY rather than among the other columns: that
is how Hive splits a table into Partitions. LOCATION is the folder you wrote, as you wrote it.
STORED AS ORC says how Hive keeps the table's files: ORC, a compact format Hive reads quickly.
EXTERNAL and LOCATION say the files are yours, in the table's own folder.

At work, once `run_execute(create_table(job_day), execute)` has made the table,
`check_table_reference(job_day, query=query)` compares it with your file, as above. And the
Project knows the file:

>>> project.check()  # -> a report, printed
Nothing to do: 17 tables checked.

Before you go on, check that:

- `check_table_reference` says the table matches its file;
- the Hive of `create_table(job_day)` holds dt under PARTITIONED BY and your LOCATION;
- `project.check()` says `Nothing to do`.

## Common mistakes

### A partition column left out of columns

A partition column is a column of the table too, so it goes in `columns=` as well as in
`partitioned_by=`. One that is only in `partitioned_by=` stops:

>>> job_day_no_dt = Table(
...     "mart_dev.job_day",
...     columns={"job_id": "bigint", "runs": "bigint"},
...     partitioned_by=["dt"],
... )
Traceback (most recent call last):
...
ValueError:
  What happened:  Table('mart_dev.job_day'): partitioned_by names 'dt', which isn't one of its
    columns.
...

Add `"dt": "string"` to `columns=`.

### A Key that names a column the table doesn't have

>>> job_day_typo = Table(
...     "mart_dev.job_day",
...     columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
...     partitioned_by=["dt"],
...     key=["job_id", "day"],
... )
Traceback (most recent call last):
...
ValueError:
  What happened:  Table('mart_dev.job_day'): key names 'day', which isn't one of its columns.
...

Name in `key=`, `partitioned_by=` and `does_not_add_up=` only columns from `columns=`,
spelled the same way.

### Adding up a column that doesn't add up

>>> week = statement(
...     SELECT(job_day.job_id, AS(sum_of(job_day.avg_minutes), "avg_minutes")),
...     FROM(job_day),
...     WHERE(between(job_day.dt, "2026-09-21", "2026-09-24")),
...     GROUP_BY(job_day.job_id),
... )
Traceback (most recent call last):
...
sqlglot_composer.core.refusals.GuardRefused:
  What happened:  sum_of(job_day.avg_minutes) adds up job_day.avg_minutes, which is listed in
                  does_not_add_up in its Table reference.
...
  Opt-out:        sum_of(job_day.avg_minutes, adds_up=True)

The Toolbox stops it with a Guard, a check that refuses a Statement that would give a wrong
result. Each day's average is right for its day, but a week's average isn't the sum of the
days', nor their average when the days had different numbers of runs. The table keeps
`job_day.minutes` and `job_day.runs`, which add up: total those over the week, and work the
average out from the totals. Keep the Opt-out for the rare call where a total really is what
you mean.

### A day written the other way

The Toolbox doesn't know how a table writes its days: it compares the value as you wrote it. A
day written like 2026-09-23, on a table that writes 20260923, matches no row, and nothing
stops it:

>>> wrong_day = statement(  # -> Statement
...     SELECT(region_costs.job_id),
...     FROM(region_costs),
...     WHERE(equals(region_costs.dt, "2026-09-23")),
... )
>>> run_query(wrong_day, query)  # -> DataFrame
Empty DataFrame
Columns: [job_id]
Index: []

When a result comes back empty, look at how the table writes the column: `first_look` shows a
few of its rows. Then write the day the table's way.

### date_partition= from an older Toolbox

A table's file written for Toolbox 6 said `date_partition=` and, for days written another
way, `date_format=`. Both stop, saying what to write instead:

>>> old_reference = Table(
...     "ops.region_costs",
...     columns={"job_id": "bigint", "cost_cents": "bigint", "region": "string",
...              "dt": "string"},
...     date_partition="dt",
... )
Traceback (most recent call last):
...
TypeError:
  What happened:  Table('ops.region_costs') was given date_partition=, which Toolbox 7.0
                  replaced.
...
  Usual fix:      Write partitioned_by=["dt"] where it said date_partition="dt", leave it out
                  where it said date_partition=None, and remove date_format=. CHANGES.md, under
                  7.0, says more.
...

Write the table's file as the Usual fix says.

## Next

- Give a Saved table's file its logic, and write rows into the table:
  [Save a table](#save_a_table).
- Join your table to another without repeating rows, which is what `key=` is for:
  [Count, join and stay safe](#count_join_and_stay_safe).
- Rewrite some of a partitioned table's Partitions, the days or the regions it holds:
  [Rewrite some partitions](#rewrite_some_partitions).
- The gallery's Worked examples of [`Table`](examples.html#Table) and
  [`create_table`](examples.html#create_table), and a Saved table built and written step by
  step: [Worked example of a Saved table](examples.html#saved_table).
"""  # noqa: E501 - a file it writes, shown byte for byte as the Project writes it
