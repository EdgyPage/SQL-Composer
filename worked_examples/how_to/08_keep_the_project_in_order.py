"""Keep the Project in order

For: Getting started

## Goal

Keep your Project's files true as its tables change. `project.check()` names whatever waits on
you: a line to fill in, a table's file that doesn't import, an export older than its logic.
Given your query, it also compares each source table with the warehouse. The Reference sheet
lists every column of every table in one CSV file. promote() copies a finished table to your
Prod Database, where others read it. remove() archives a table you no longer need, and
`project.remove_block(...)` a Building block, a piece of your own code reused across tables.
Each is a Project action: it changes the Project's files, and is logged.

## When you'd use it

- If you come back to a Project, or have just edited a file, run `project.check()` first: it
  says what is left to do, a line each.
- If a table's owners say it changed, or on a schedule, say every Monday, run
  `project.check(query)`: a file out of date lets through Statements the warehouse then refuses.
- If you look for a column and don't know which table has it, or someone new asks what the
  Project's tables hold, read the Reference sheet.
- If a table is ready for others to rely on, promote it.
- If a table or a Building block is no longer needed, archive it.

## Steps

### 1. Set up the Project the last how-to left

Goal: a Project with source tables, a Building block and a Saved table to keep in order. A Saved
table is a table your own Statements write. [Follow lineage](#follow_lineage) left the Project
with all of them. The calls below make it again, with one Saved table; in your own Project,
leave them out:

>>> from sqlglot_composer import *
>>> from sqlglot_composer import onboarding
>>> Project.start()
Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
scheduled_runs/ and warehouse.py.
...
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> onboarding.add_table("ops.jobs", query)
Wrote tables/ops/jobs.py.
...
>>> onboarding.add_table("ops.job_runs", query)
Wrote tables/ops/job_runs.py.
...
>>> onboarding.add_table("ops.run_alerts", query)
Wrote tables/ops/run_alerts.py.
...
>>> project = Project(".")
>>> project.new_block("runs_per_job")
Wrote building_blocks/runs_per_job.py, from admin/templates/building_block.py:
fill in its <...> and TODO lines.

The file `admin/databases.py`, after you fill it in:

    \"\"\"databases - the settings of the two Databases you own: DEV, where
    you build and check tables, and PROD, where tables other people rely on are written.\"\"\"

    DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev"}
    PROD = {"database": "mart_prod", "location_root": "/data/your_team/prod"}

>>> onboarding.add_table("mart_dev.alerts_per_severity")
Wrote tables/mart_dev/alerts_per_severity.py.
...

The file `building_blocks/runs_per_job.py`, after you fill it in:

    \"\"\"runs_per_job - each job's runs, failed runs and minutes for each dt it reads.

    Why: more than one Statement needs each job's runs, failed runs and minutes, such as each
    team's failed runs and a check of one day, and writing them once here means they can never
    be counted two different ways.

    Every run counts, TEST runs and runs still going among them, since each one takes the
    cluster's time: a team that wants TEST runs left out says so in its own Statement.
    \"\"\"

    from sqlglot_composer import (
        AS, FROM, GROUP_BY, SELECT, WHERE, Condition, Table, count_rows, derived, statement,
        sum_of,
    )
    from tables.ops.job_runs import failed, job_runs, minutes  # failed, minutes: Aliases


    def runs_per_job(reads: Condition) -> Table:
        \"\"\"One row per job for each dt of the rows `reads` picks: its runs, failed runs and
        minutes.

        `reads` is a condition on ops.job_runs, such as equals(job_runs.dt, "2026-09-24"):
        the table is partitioned by dt, so it must filter dt. dt is kept in GROUP_BY, so the
        counts of each dt stay apart when `reads` picks several, and in SELECT, so a Statement
        that reads this can tell its days apart, or keep them apart in its own GROUP_BY.
        \"\"\"
        return derived(
            "runs_per_job",
            statement(
                SELECT(
                    job_runs.job_id,
                    job_runs.dt,
                    AS(count_rows(), "runs"),
                    AS(count_rows(where=failed), "failed_runs"),
                    AS(sum_of(minutes), "minutes"),
                ),
                FROM(job_runs),
                WHERE(reads),
                GROUP_BY(job_runs.job_id, job_runs.dt),
            ),
        )

The file `tables/ops/job_runs.py`, after you fill it in:

    \"\"\"ops.job_runs - one row per run of a job, on the day it ran.\"\"\"

    from sqlglot_composer import Table, equals

    job_runs = Table(
        "ops.job_runs",
        columns={
            "run_id": "bigint",
            "job_id": "bigint",
            "status": "string",
            "duration_mins": "int",
            "avg_retry_secs": "double",
            "dt": "string",
        },
        descriptions={
            "status": "SUCCESS / FAILED / TEST, NULL while running",
        },
        partitioned_by=["dt"],
        key=["run_id"],
        does_not_add_up=["avg_retry_secs"],
    )

    # Aliases: this table's own names for a column or a condition
    minutes = job_runs.duration_mins
    failed = equals(job_runs.status, "FAILED")

The file `tables/ops/run_alerts.py`, after you fill it in:

    \"\"\"ops.run_alerts - one row per alert a run raised.\"\"\"

    from sqlglot_composer import Table, equals

    run_alerts = Table(
        "ops.run_alerts",
        columns={
            "alert_id": "bigint",
            "run_id": "bigint",
            "severity": "string",
            "dt": "string",
        },
        descriptions={
            "severity": "low / high",
        },
        partitioned_by=["dt"],
        key=["alert_id"],
    )

    # Aliases: this table's own names for a column or a condition
    high = equals(run_alerts.severity, "high")

One file is out of date, for step 5 to find. The table has a column its file lacks, region, and
its job_id is a bigint:

The file `tables/ops/jobs.py`, after you fill it in:

    \"\"\"ops.jobs - one row per job: its name and the team that owns it.\"\"\"

    from sqlglot_composer import Table

    jobs = Table(
        "ops.jobs",
        columns={
            "job_id": "string",
            "job_name": "string",
            "team": "string",
        },
        key=["job_id"],
    )

Done when `tables/ops/` holds three files, and `building_blocks/` one. Then step 2.

### 2. Ask what waits on you

Goal: the next line to edit. mart_dev.alerts_per_severity was only just added, so its file is as
the Template left it. `project.check()` reads every table's file, sends nothing, and gives a
line for each thing to do:

>>> project.check()
tables/mart_dev/alerts_per_severity.py: its Decision line KIND waits on you (KIND = "<rebuilt or
    history>"). Answer it in that line.
tables/mart_dev/alerts_per_severity.py doesn't import, so nothing in it was checked: SyntaxError:
    invalid syntax (alerts_per_severity.py, line 14). Fix the file, then check again.

Done when you know which file to open. Then step 3.

### 3. Do what it says, and check again

Goal: nothing left to do. Here is the file filled in, as [Save a table](#save_a_table) does it,
but with its Decision line KIND still to answer:

The file `tables/mart_dev/alerts_per_severity.py`, after you fill it in:

    \"\"\"mart_dev.alerts_per_severity - one row per severity and day: the alerts raised.

    Why: it saves the day's count of low and high alerts, so a dashboard of alerts reads two rows a
    day rather than every alert.
    \"\"\"

    from sqlglot_composer import (
        AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Clause, SavedTable, Statement,
        count_rows, create_table, equals, statement,
    )
    from tables.ops.run_alerts import run_alerts

    alerts_per_severity = SavedTable(
        "mart_dev.alerts_per_severity",
        columns={
            "severity": "string",
            "alerts": "bigint",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["severity", "dt"],
        stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
        location="/data/your_team/dev/mart_dev.db/alerts_per_severity",  # its own folder
        descriptions={
            "severity": "low / high, as ops.run_alerts holds it",
            "alerts": "the alerts of that severity raised that day",
            "dt": "the day the alerts were raised, as yyyy-MM-dd",
        },
    )

    KIND = "<rebuilt or history>"  # the days a write doesn't hold stay as they were
    WRITE = "replace_partition"  # the days it holds are replaced


    # The rows write() reads: change it to write others. A condition that calls something other
    # than equals, such as between or is_in, needs it added to the import above.
    READS = equals(run_alerts.dt, "2026-09-24")


    def create() -> Statement:
        \"\"\"Create mart_dev.alerts_per_severity, if it isn't there yet.\"\"\"
        return create_table(alerts_per_severity, may_exist=True)


    def rows() -> list[Clause]:
        \"\"\"The clauses preview and write share, so the two can never disagree: a count per group
        of the rows READS picks.

        A partitioned table's partition columns come last in SELECT, in the order partitioned_by=
        gives, named as it names them: INSERT_OVERWRITE fills each Partition from the rows' own
        values, and replaces only the Partitions they fill. They stay in GROUP_BY too, so each
        Partition's rows stay apart.
        \"\"\"
        return [
            SELECT(
                run_alerts.severity,  # what each row is for
                AS(count_rows(), "alerts"),
                run_alerts.dt,  # this table's partition column, last
            ),
            FROM(run_alerts),
            WHERE(READS),
            GROUP_BY(
                run_alerts.severity,
                run_alerts.dt,  # kept, so each Partition's rows stay apart
            ),
        ]


    def preview() -> Statement:
        \"\"\"The rows write() would save, as a SELECT to run and check first.\"\"\"
        return statement(*rows())


    def write() -> Statement:
        \"\"\"Save the rows, replacing the Partitions they fill, or the whole table if it
        isn't partitioned: sent twice, it leaves the same rows, not twice as many.\"\"\"
        return statement(INSERT_OVERWRITE(alerts_per_severity), *rows())

>>> project.check()
tables/mart_dev/alerts_per_severity.py: its Decision line KIND waits on you (KIND = "<rebuilt or
    history>"  # the days a write doesn't hold stay as they were). Edit that line. Use
    project.write_decision(...) only for fixed values.

A Decision line is a line in capital letters that only you decide. Type the answer over it in
the file, or have the Project write it: `project.write_decision` rewrites that one value, and
keeps every other character of the file:

>>> project.write_decision("mart_dev.alerts_per_severity", "KIND", "history")
>>> project.check()
Nothing to do: 4 tables checked.

Done when it says `Nothing to do`. Then step 4.

### 4. Keep each `.hql` as new as its `.py`

Goal: exported Hive that is the table's Hive now. export() writes a Saved table's Hive into its
`.hql`. Edit the `.py` later, and the `.hql` still holds the old Hive, so `project.check()`
names it until you export again:

>>> alerts_per_severity = project.table("mart_dev.alerts_per_severity")
>>> alerts_per_severity.export()
Wrote alerts_per_severity.hql beside alerts_per_severity.py, the Hive of 2 steps, in the order
    they are sent: create() and write().
Lineage state: 5 columns changed (1 retyped, 3 added, 1 removed):
    project.export_lineage_difference() shows them.
Building blocks changed: runs_per_job.

The Lineage state counts every file's changes since it was last recorded, not this table's alone:
the 3 added are this table's columns, and the other 2 are in ops.jobs' file, which step 5 puts
right.

Here is the line you see after an edit. This page edits nothing: it makes the `.hql` hold an
earlier Hive, an hour old, instead, which you leave out:

>>> import os
>>> from pathlib import Path
>>> hql = Path("tables/mart_dev/alerts_per_severity.hql")
>>> character_count = hql.write_text("-- An earlier Hive.\\n", encoding="utf-8")
>>> an_hour_ago = hql.stat().st_mtime - 3600
>>> os.utime(hql, (an_hour_ago, an_hour_ago))
>>> project.check()
tables/mart_dev/alerts_per_severity.hql is older than tables/mart_dev/alerts_per_severity.py, so
    it may not be the table's Hive now: run
    project.table("mart_dev.alerts_per_severity").export() to write it again.

After you edit a Building block, it names the `.hql` of each table that reads it. Do what it
says, and the line is gone:

>>> project.table("mart_dev.alerts_per_severity").export()
Wrote alerts_per_severity.hql beside alerts_per_severity.py, the Hive of 2 steps, in the order
    they are sent: create() and write().
Lineage state: no change since the last recording.
>>> project.check()
Nothing to do: 4 tables checked.

Done when `project.check()` names no `.hql`. Then step 5.

### 5. Check the source tables against the warehouse

Goal: files that still say what the warehouse holds. A source table goes on changing after its
file is written. Given your query, `project.check` asks the warehouse for each one's columns and
compares them, and each Saved table's columns and file format too. Here ops.jobs has changed
since its file was written:

>>> project.check(query)
ops.job_runs matches its Table reference.
ops.jobs differs from its Table reference.
Problems:
  - job_id is bigint in the table: change its line to "job_id": "bigint",
Notes:
  - region is in the table but not in the Table reference: add "region": "string", if you want it.
Optional. To use the two cells, leave the local file alone. Skip the edit suggested above.
Preview one new column below. The second cell adds its entry for you.
change = project.change_column("region", "string", from_table="ops.jobs", to="ops.jobs")
ops.run_alerts matches its Table reference.

For each table that differs it says which column, and the line to write in the file. Write them,
as here, and save the file:

The file `tables/ops/jobs.py`, after you fill it in:

    \"\"\"ops.jobs - one row per job: its name, the team that owns it and its region.\"\"\"

    from sqlglot_composer import Table

    jobs = Table(
        "ops.jobs",
        columns={
            "job_id": "bigint",
            "job_name": "string",
            "team": "string",
            "region": "string",
        },
        key=["job_id"],
    )

Then check again, with no restart: `project.check` reads each file as you last saved it, as a
table's own calls, such as hive(), do:

>>> project.check(query)
ops.job_runs matches its Table reference.
ops.jobs matches its Table reference.
ops.run_alerts matches its Table reference.
Nothing to do: 4 tables checked.

To carry a new source column on to the Saved tables that read it, leave the file alone and run
the `change = ...` line it prints, the first of two cells. That one shows the change and prints
the second, which makes it: [Change and clean up a Saved
table](#change_and_clean_up_a_saved_table) shows both.

Done when each table matches, and it ends `Nothing to do`. Then step 6.

### 6. Write the Reference sheet

Goal: every column of every table in one place. `project.refresh_reference_sheet` writes
tables/reference_sheet.csv from the files in `tables/`, a row for each column:

>>> project.refresh_reference_sheet()
Wrote tables/reference_sheet.csv: 17 rows, 4 tables.

It is a plain CSV file: open it in Excel, or read it here to find a column. Which tables have a
column named job_id?

>>> import pandas as pd
>>> sheet = pd.read_csv("tables/reference_sheet.csv")  # -> DataFrame
>>> print(sheet.loc[sheet["column"] == "job_id", ["table", "type", "in_key"]].to_string())
          table    type in_key
4  ops.job_runs  bigint    NaN
9      ops.jobs  bigint    yes

After you edit one table, `project.refresh_reference_sheet("ops.jobs")` writes that table's rows
again and keeps the others.

Done when the sheet names the tables that have job_id. Then step 7.

### 7. Promote a finished table

Goal: the table in your Prod Database, where others read it. You build and check a table in your
Dev Database, here mart_dev. Once it is right, promote() copies its file to `tables/mart_prod/`,
with the Prod Database's name and folder, from admin/databases.py, in place of the Dev one's:

>>> alerts_per_severity.promote()
Wrote tables/mart_prod/alerts_per_severity.py.
No Scheduled run imports tables/mart_dev/alerts_per_severity.py.
Lineage state: 3 columns changed (3 added): project.export_lineage_difference() shows them.
>>> prod = project.table("mart_prod.alerts_per_severity")
>>> prod.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_prod.alerts_per_severity (
Sent create() of tables/mart_prod/alerts_per_severity.py. If mart_prod.alerts_per_severity was
    there already, it is as it was, its file format too: project.check(query) compares that with
    the file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: no change since the last recording.

promote() writes files only: create(execute) and write(execute) on the prod copy make and fill
it in the warehouse. Each Building block the table imports gets a prod copy too, in
`building_blocks/prod/`, so a change you make in dev reaches prod only when you promote again.
If the table reads another of your dev tables, promote that one first.

Once you promote the table again, bring what is outside its file up to date too:

- If you added, renamed or retyped a column, run `project.check(query)` before the prod table's
  next write: promote() changes nothing in the warehouse, and the check gives the lines that
  change the prod table's columns.
- If the prod copy has a `.hql`, run `project.table("mart_prod.alerts_per_severity").export()`:
  until then it holds the Hive from before, as promote() says.

Edit the dev file, never the prod copy: `project.check()` names a prod copy edited by hand.

Done when tables/mart_prod/alerts_per_severity.py is there. Then step 8.

### 8. Keep each file to its Level

Goal: imports that never go round in a circle. Your files sit at three Levels, and each imports
only the Toolbox and what the table says:

- a source table's file in `tables/`, and warehouse.py, import the Toolbox alone;
- a Building block imports the Toolbox and source tables. One that needs another block takes the
  Derived table it gives back as an argument, from the file that imports both, as
  [Share Building blocks](#share_building_blocks) shows;
- a Saved table's file imports the Toolbox, source tables, Building blocks and the Saved tables
  it reads. Two Saved tables never read each other: `project.check()` names tables that read
  each other in a loop.

Notebooks sit above them all, and import from any.

Done when each file you write imports only what its line above says. Then step 9.

### 9. Archive what you no longer need

Goal: a Project that holds what you use, with nothing lost. `project.remove_block` moves a
Building block to `admin/removed/`, and a table's remove() moves its file, its `.hql` and what
else is beside it. Each refuses while another file imports it, naming the file:

>>> project.remove_block("runs_per_job")
Moved building_blocks/runs_per_job.py to admin/removed/20260925-090000-runs_per_job.py.
>>> prod.remove()
Moved tables/mart_prod/alerts_per_severity.py to
    admin/removed/20260925-090000-mart_prod.alerts_per_severity/.
mart_prod.alerts_per_severity in the warehouse stays as it is.
Lineage state: 3 columns changed (3 removed): project.export_lineage_difference() shows them.
Building blocks changed: runs_per_job.

The table in the warehouse stays as it is. To drop it too, do that first: [Change and clean up a
Saved table](#change_and_clean_up_a_saved_table) shows how. To bring a file back, move it back
to where it was, under its own name.

Done when both are in `admin/removed/`. Then step 10.

### 10. Read the log

Goal: what was done to the Project, and what was sent. admin/log.csv has a line for each Project
action, kind action, and each Statement sent, kind sent:

>>> log = pd.read_csv("admin/log.csv")  # -> DataFrame
>>> print(log.loc[log["kind"] == "action", "table"].dropna().tail(4).to_string(index=False))
 mart_dev.alerts_per_severity
mart_prod.alerts_per_severity
mart_prod.alerts_per_severity
mart_prod.alerts_per_severity

Its when and what columns say when, and what each did.

Done when the last lines name what you archived. Then check it worked, below.

## Check it worked

The Project has nothing waiting:

>>> project.check()
Nothing to do: 4 tables checked.

Before you go on, check that:

- `project.check()` says `Nothing to do`;
- `project.check(query)` says each source table matches;
- tables/reference_sheet.csv has a row for each column of each table;
- `admin/removed/` holds what you archived.

## Common mistakes

### Deleting a file by hand

A table's file deleted by hand is gone, with its Key, its notes and its logic, and any file that
imports it stops. Archive it with remove() instead: it checks what imports the table first, and
keeps the files in `admin/removed/`.

### Deleting an admin notebook by mistake

`Project.start()`, run again in the Project's folder, adds back only what start() makes and
the Project is missing, and writes over nothing:

>>> Path("admin/workbench.ipynb").unlink()
>>> Project.start()
This folder is a Project already. Added what it lacked: admin/workbench.ipynb.

### Editing the Reference sheet by hand

Each refresh writes the sheet again from the tables' files, so a change typed into the CSV file
is gone the next time. Write a description in the table's `descriptions={...}`, and an Alias
below its Table(...) call, then refresh: the file is where it lives, and the sheet only shows
it.

## Next

- Convert Hive someone else wrote into tables of your own:
  [Convert someone else's Hive](#convert_someone_elses_hive).
- Run your tables each day from a scheduler: [Schedule a run](#schedule_a_run).
- Change a table that is already in the warehouse, or start again without it:
  [Change and clean up a Saved table](#change_and_clean_up_a_saved_table).
- Move a Saved table that shares its folder: [Move a Saved table to its own
  folder](#move_a_saved_table_to_its_own_folder).
- The gallery's [`check_table_reference`](examples.html#check_table_reference) and
  [`check_key`](examples.html#check_key) entries.
"""  # noqa: E501 - what a step prints or writes, shown as it is
