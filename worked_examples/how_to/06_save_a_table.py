"""Save a table

For: Getting started

## Goal

Keep a Statement's rows in a Saved table: a real table in the warehouse that your Project
writes, and that other Statements then read like any other table. A Statement is one query; a
Project is your folder at work, in the Toolbox's fixed layout. One file holds everything about a
Saved table, `tables/<db>/<table>.py`: its columns, the lines only you decide, and the
functions that create, preview and write it. `onboarding.add_table` makes the file, you fill it
in, and the calls on the table itself do the rest: hive() shows its Hive, preview(query) its
rows, create(execute) and write(execute) make it and fill it in the warehouse, and export()
keeps its Hive in a `.hql` file beside its `.py`.

## When you'd use it

- If a result is slow to work out, save it in a Saved table: working it out once is cheaper
  than working it out again every time someone asks.
- If many notebooks and dashboards read a result, save it in a Saved table, so each reads the
  rows already worked out.
- If you need each Partition's rows kept as they were when they were written, save them in a
  Saved table. A Partition is a slice of a table: the rows that share one value of each column
  the table is partitioned by, such as one day.
- If you'd rather draw the logic than write it, or have it in someone else's Hive, make the file
  with [Convert an Excel workbook](#convert_an_excel_workbook) or [Convert someone else's
  Hive](#convert_someone_elses_hive), then work on it as steps 5 to 9 do.
- If you only need the rows once, run the Statement with `run_query` instead, as
  [Build and run a first statement](#build_and_run_a_first_statement) shows.

The Example database, the small made-up tables this page runs on, can be read but not written
to. So a write sent on this page goes to warehouse.py's `execute`, which here calls the Example
database's: it prints the first line of what it was sent and changes nothing. At work, the same
calls send it to your warehouse.

## Steps

### 1. Set up the Project the last how-to left

Goal: a Project with the source table the Saved table reads.
[Share Building blocks](#share_building_blocks) left the Project with its source tables' files
filled in and one Building block. The Saved table this how-to makes reads one table,
`ops.run_alerts`, so the calls below make the Project again with that one alone:

>>> from sqlglot_composer import *
>>> from sqlglot_composer import onboarding
>>> Project.start()
Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
scheduled_runs/ and warehouse.py.
...
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> onboarding.add_table("ops.run_alerts", query)
Wrote tables/ops/run_alerts.py.
...

Done when it says `Wrote tables/ops/run_alerts.py.` Then step 2.

### 2. Say where your own tables go

Goal: the Dev Database's name and folder, set once. Your Dev Database is where you build and
check tables; the Prod Database is where tables other people rely on are written. Fill both in,
in admin/databases.py, with the names and folders your team has. PROD is used only when you
promote a table, so it can wait:

The file `admin/databases.py`, after you fill it in:

    \"\"\"databases - the settings of the two Databases you own: DEV, where
    you build and check tables, and PROD, where tables other people rely on are written.\"\"\"

    DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev"}
    PROD = {"database": "mart_prod", "location_root": "/data/your_team/prod"}

Done when DEV holds no `<...>`. Then step 3.

### 3. Make its file

Goal: a file waiting to be filled in. The table is mart_dev.alerts_per_severity: how many alerts
of each severity, low or high, the runs raised each day. Given no `query`,
`onboarding.add_table` makes a Saved table's file from the saved_table Template, the shape a new
one starts from:

>>> onboarding.add_table("mart_dev.alerts_per_severity")
Wrote tables/mart_dev/alerts_per_severity.py.
Open tables/mart_dev/alerts_per_severity.py. Answer the printed Decision lines and fill in every
    <...>.
Check the source imports, columns and types, location, preview() and write().
Until you fill in the blanks, Python may report invalid syntax.
Save the file. In admin/workbench.ipynb, run the first code cell to set up project, then run
    print(project.check()).
After fixing any issues, run project.table("mart_dev.alerts_per_severity").export() to write the
    .hql file and record the table's columns in the Lineage state.
tables/mart_dev/alerts_per_severity.py: its Decision line KIND waits on you (KIND = "<rebuilt or
    history>"). Answer it in that line.
Lineage state: no change since the last recording.
Not recorded, its rows from before kept: mart_dev.alerts_per_severity: invalid syntax
    (alerts_per_severity.py, line 14)

This is the file it wrote. Its `location=` came from DEV, and its `stored_as=` is `"ORC"`, as
DEV names no other file format; every `<...>` is yours:

The file `tables/mart_dev/alerts_per_severity.py`, as onboarding.add_table wrote it:

    \"\"\"mart_dev.alerts_per_severity - TODO: say in one line what one row is.

    Why: TODO: who reads this table, and why it is saved rather than worked out each time.

    Fill in every <...> below, brackets and all: Python stops at the first one left in its code. The
    lines in UPPER_CASE at the top level, KIND and WRITE, are its Decision lines, which a Project
    action rewrites; every other line is yours.
    \"\"\"

    from sqlglot_composer import (
        FROM, INSERT_OVERWRITE, SELECT, SavedTable, Statement, create_table, statement,
    )
    # each table it reads, such as: from tables.ops.job_events import job_events
    from tables.<SOURCE_DB>.<SOURCE_TABLE> import <SOURCE_TABLE>

    alerts_per_severity = SavedTable(
        "mart_dev.alerts_per_severity",
        columns={"<COLUMN>": "<TYPE>"},  # each column write() saves, in its SELECT's order
        stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
        location="/data/your_team/dev/mart_dev.db/alerts_per_severity",  # its own folder, such as "/data/your_team/dev/alerts_per_severity"
    )

    # "rebuilt": each write replaces the whole table; "history": each adds to the rows before.
    KIND = "<rebuilt or history>"
    # How a History table's write keeps the rows before: None for a Rebuilt table.
    WRITE = None


    def create() -> Statement:
        \"\"\"Create mart_dev.alerts_per_severity, if it isn't there yet.\"\"\"
        return create_table(alerts_per_severity, may_exist=True)


    def preview() -> Statement:
        \"\"\"The rows write() would save, as a SELECT to run and check first.\"\"\"
        return statement(SELECT(<SOURCE_TABLE>.<COLUMN>), FROM(<SOURCE_TABLE>))


    def write() -> Statement:
        \"\"\"Save the rows preview() gives, replacing the table's.\"\"\"
        return statement(INSERT_OVERWRITE(alerts_per_severity), SELECT(<SOURCE_TABLE>.<COLUMN>),
                         FROM(<SOURCE_TABLE>))

Until each `<...>` is filled in, the file isn't Python yet. `project.check()` says so, and names
the line that waits on you:

>>> project = Project(".")
>>> project.check()
tables/mart_dev/alerts_per_severity.py: its Decision line KIND waits on you (KIND = "<rebuilt or
    history>"). Answer it in that line.
tables/mart_dev/alerts_per_severity.py doesn't import, so nothing in it was checked: SyntaxError:
    invalid syntax (alerts_per_severity.py, line 14). Fix the file, then check again.

Done when tables/mart_dev/alerts_per_severity.py is there. Then step 4.

### 4. Fill it in

Goal: a file that says what the table holds and how it is worked out. Here it is filled in, as
it is in the Starter Example project, a Project made for the Example database and shown on the
download's Example projects page. It counts alerts per group, so it has more than the Template
does: READS, the rows it reads, and `rows()`, the clauses preview and write share:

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

    KIND = "history"  # the days a write doesn't hold stay as they were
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

From the top:

- The **imports**: the Toolbox's names, then each table it reads, from that table's file.
- `columns=` lists each column write() saves, in the order its SELECT gives them, each with its
  Hive type: `"severity"` is a `"string"`, as in `ops.run_alerts`, the count `"alerts"` is a
  `"bigint"`, and the partition column `"dt"` comes last.
- `partitioned_by=["dt"]` keeps the table a Partition at a time, here a day: a write replaces
  the Partitions it fills, and every Statement that reads the table must filter dt.
- `key=["severity", "dt"]` is its Key, the columns whose values name one row: each row is one
  severity on one day. The warehouse never checks a Key, so the Toolbox does: a write whose rows
  could share one is refused as it is built.
- `stored_as=` is its file format. `"ORC"` is the one Hive reads fastest; more tools outside
  Hive read `"PARQUET"`. Choose before create(execute) makes the table: a change here later
  changes no table in the warehouse.
- `location=` is the table's own folder in the warehouse. Give each Saved table one of its own,
  never one inside another's.
- KIND and WRITE are its **Decision lines**, lines in capital letters that only you decide:
  - `KIND = "rebuilt"` if each write replaces the whole table. Leave `WRITE = None`;
  - `KIND = "history"` if each write adds to the rows before. Then WRITE says how:
    `"replace_partition"` replaces the Partitions its rows fill, as here, `"append"` adds every
    row, `"new_rows"` adds only rows whose Key isn't there, and `"newest_version"` keeps the
    newest version of each. [Rewrite some partitions](#rewrite_some_partitions) and
    [Load a table's past days](#load_a_history_tables_past_days) go further.
- create(), preview() and write() each give a Statement and send nothing. The Toolbox finds
  them by these names.

KIND and WRITE record what you decided; your write() does it. Every other line of the file is
yours, and no Project action changes one, apart from its columns, when you change the table with
change(...).

Done when no `<...>` is left, and `project.check()` finds nothing to do:

>>> project.check()
Nothing to do: 2 tables checked.

Then step 5.

### 5. Read its Hive

Goal: see exactly what the warehouse will be asked. `project.table` gives the table by its name,
and hive() prints the Hive of its create() and each write, ready to paste. It gives the text
back too; in a notebook, end the line with `;` so it isn't shown twice. The workbench,
admin/workbench.ipynb, holds a cell for this and each step below: fill in the table's name once,
and run them there.

>>> alerts_per_severity = project.table("mart_dev.alerts_per_severity")
>>> text = alerts_per_severity.hive()  # -> str
-- 1 of 2
CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.alerts_per_severity (
  severity STRING,
  alerts BIGINT,
  PRIMARY KEY (severity, dt) DISABLE NOVALIDATE
)
PARTITIONED BY (
  dt STRING
)
STORED AS ORC
LOCATION '/data/your_team/dev/mart_dev.db/alerts_per_severity';
<BLANKLINE>
-- 2 of 2
-- The Session setting "dynamic_partitions": this write fills dt from its rows.
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;
INSERT OVERWRITE TABLE mart_dev.alerts_per_severity PARTITION(dt)
SELECT
  run_alerts.severity,
  COUNT(*) AS alerts,
  run_alerts.dt
FROM ops.run_alerts AS run_alerts
WHERE
  run_alerts.dt = '2026-09-24'
GROUP BY
  run_alerts.severity,
  run_alerts.dt;

- The first gives CREATE EXTERNAL TABLE IF NOT EXISTS: EXTERNAL and LOCATION make it a table
  whose files are yours, in its own folder, and IF NOT EXISTS, `may_exist=True` in the file,
  leaves a table that is there already as it is. `PRIMARY KEY ... DISABLE NOVALIDATE` writes the
  Key for whoever reads the table's description: Hive keeps it and never checks it.
- The second gives INSERT OVERWRITE: it replaces whatever the Partitions it fills held, and no
  other, so sending it twice leaves the same rows, not twice as many. The two SET lines before
  it let Hive fill each Partition from the rows' own dt.

After you edit the file, save it and call hive() again, with no restart: a table's own calls
read its file, and the files it imports, as you last saved them. Restart the kernel only to use,
in a cell, a name you imported before the edit, such as a Building block.

Done when the Hive holds create() and write(). Then step 6.

### 6. Look at the rows it would save

Goal: proof that the numbers are right, before anything is written. preview(query) runs the
file's preview() and gives its rows:

>>> alerts_per_severity.preview(query)  # -> DataFrame
  severity  alerts          dt
0     high       2  2026-09-24
1      low       5  2026-09-24

Done when the preview gives one row per severity for 2026-09-24. Then step 7.

### 7. Make it in the warehouse, once

Goal: an empty table to write into. create(execute) sends the file's create():

>>> alerts_per_severity.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.alerts_per_severity (
Sent create() of tables/mart_dev/alerts_per_severity.py. If mart_dev.alerts_per_severity was
    there already, it is as it was, its file format too: project.check(query) compares that with
    the file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: 3 columns changed (3 added): project.export_lineage_difference() shows them.

It refuses any table but one of your Dev and Prod Databases, so a wrong name can't make a table
somewhere else.

Done when it says `Sent create()`. Then step 8.

### 8. Write its rows

Goal: the rows in the table. write(execute) sends each write the file's write() gives, and first
the Session setting `"dynamic_partitions"`, those two SET lines, when a write fills Partitions
from its rows:

>>> alerts_per_severity.write(execute)
execute: SET hive.exec.dynamic.partition=true
execute: SET hive.exec.dynamic.partition.mode=nonstrict
execute: INSERT OVERWRITE TABLE mart_dev.alerts_per_severity PARTITION(dt)

It writes the rows READS picks: change READS in the file to write others. To write the table
each day without you, put it in a notebook a scheduler runs, which also writes each table it
reads first: [Schedule a run](#schedule_a_run).

Done when it returns with no error. Then step 9.

### 9. Keep its Hive beside it

Goal: the table's Hive in a file, to read and to commit with the `.py`. export() writes it, and
records in the Lineage state, the Project's record of what each column holds, whether the logic
changed:

>>> alerts_per_severity.export()
Wrote alerts_per_severity.hql beside alerts_per_severity.py, the Hive of 2 steps, in the order
    they are sent: create() and write().
Lineage state: no change since the last recording.
>>> from pathlib import Path
>>> sorted(path.name for path in Path("tables/mart_dev").glob("alerts*"))
['alerts_per_severity.hql', 'alerts_per_severity.py']

The Python stays the table's definition: edit the `.py`, then export again. `project.check()`
names a `.hql` that isn't the Hive its `.py` gives now.

Done when alerts_per_severity.hql is beside alerts_per_severity.py. Then step 10.

### 10. Choose how a write fills its Partitions

Goal: know which of the two ways a write fills Partitions you want. The write above selects the
partition column, `run_alerts.dt`, and its Hive says PARTITION(dt) with no value: each row goes
to the Partition its own dt names, so a write whose READS picks several days fills each of them.

A write can name its Partition instead, with `partition={...}`. Its SELECT then leaves the
partition column out, and its Hive names the day, with no SET lines:

>>> from tables.mart_dev.alerts_per_severity import alerts_per_severity
>>> from tables.ops.run_alerts import run_alerts
>>> one_day = statement(  # -> Statement
...     INSERT_OVERWRITE(alerts_per_severity, partition={"dt": "2026-09-24"}),
...     SELECT(run_alerts.severity, AS(count_rows(), "alerts")),
...     FROM(run_alerts),
...     WHERE(equals(run_alerts.dt, "2026-09-24")),
...     GROUP_BY(run_alerts.severity),
... )
>>> text = show_hive(one_day)  # -> str
INSERT OVERWRITE TABLE mart_dev.alerts_per_severity PARTITION(dt = '2026-09-24')
SELECT
  run_alerts.severity,
  COUNT(*) AS alerts
FROM ops.run_alerts AS run_alerts
WHERE
  run_alerts.dt = '2026-09-24'
GROUP BY
  run_alerts.severity;

- If each row carries its own Partition's value, select the partition column, and leave
  `partition=` out.
- If you write one Partition you name, give `partition={...}` and leave the partition column out
  of SELECT. Keep the day in it and the day in WHERE the same: nothing checks that they agree.

Done when the Hive of `one_day` names its Partition, PARTITION(dt = '2026-09-24'). Then check it
worked, below.

## Check it worked

The preview gave a row per severity, and its counts add up to the day's alerts:

>>> rows = alerts_per_severity.preview(query)  # -> DataFrame
>>> int(rows["alerts"].sum())
7

Before you go on, check that:

- `tables/mart_dev/` holds alerts_per_severity.py and alerts_per_severity.hql;
- `project.check()` says `Nothing to do: 2 tables checked.`;
- the preview's alerts add up to 7, the day's alerts;
- create(execute) and write(execute) each ran with no error.

## Common mistakes

### Calling the file's write() to send it

The file's write() gives a Statement and sends nothing. write(execute) on the table is what
sends it. Given nothing to send it through, it stops:

>>> alerts_per_severity.write()
Traceback (most recent call last):
...
TypeError: SavedTable.write() missing 1 required positional argument: 'execute'

To hold the Statement itself, such as to check it, write `alerts_per_severity.logic.write()`.

### Selecting the partition column a write names

With `partition={"dt": ...}`, the day comes from `partition=`, so a write that also selects
`run_alerts.dt` is refused as you build it:

>>> statement(
...     INSERT_OVERWRITE(alerts_per_severity, partition={"dt": "2026-09-24"}),
...     SELECT(run_alerts.severity, AS(count_rows(), "alerts"), run_alerts.dt),
...     FROM(run_alerts),
...     WHERE(equals(run_alerts.dt, "2026-09-24")),
...     GROUP_BY(run_alerts.severity, run_alerts.dt),
... )
Traceback (most recent call last):
...
sqlglot_composer.core.refusals.GuardRefused:
  What happened:  INSERT_OVERWRITE(alerts_per_severity): it also selects dt.
...

Pick one of the two ways: select only `run_alerts.severity` and the count with `partition=`,
or leave `partition=` out and let the rows fill it, as this table's write() does.

### Leaving the partition column out of GROUP_BY

Each row of the result is one group, so a column in SELECT must be in GROUP_BY. rows() keeps
the partition column in both: dropped from GROUP_BY, the write is refused by a Guard, a
check that refuses a Statement that would give a wrong result:

>>> statement(
...     INSERT_OVERWRITE(alerts_per_severity),
...     SELECT(run_alerts.severity, AS(count_rows(), "alerts"), run_alerts.dt),
...     FROM(run_alerts),
...     WHERE(equals(run_alerts.dt, "2026-09-24")),
...     GROUP_BY(run_alerts.severity),
... )
Traceback (most recent call last):
...
sqlglot_composer.core.refusals.GuardRefused:
  What happened:  SELECT has run_alerts.dt, which GROUP_BY leaves out.
...

Keep the partition column in GROUP_BY as well as in SELECT: `GROUP_BY(run_alerts.severity,
run_alerts.dt)`, as rows() does.

### Making a file that is already there

`onboarding.add_table` run again for the same table stops, as the file holds your logic:

>>> onboarding.add_table("mart_dev.alerts_per_severity")
Traceback (most recent call last):
...
FileExistsError:
  What happened:  add_table("mart_dev.alerts_per_severity") would write over
    tables/mart_dev/alerts_per_severity.py. It wrote nothing.
...

Open the file that is there instead. To start again, move it away with the table's remove(), as
[Keep the Project in order](#keep_the_project_in_order) shows, then add it.

## Next

- Follow a Saved table's columns back to the tables it reads, and write a table that reads
  another: [Follow lineage](#follow_lineage).
- See what waits on you, promote a table to prod, and keep the Project tidy:
  [Keep the Project in order](#keep_the_project_in_order).
- Add a column to a table that is already in the warehouse:
  [Change and clean up a Saved table](#change_and_clean_up_a_saved_table).
- How a Saved table is stored, and its Key: [Choose how a Saved table is
  stored](#choose_how_a_saved_table_is_stored) and [Keys](#keys).
- The gallery's [`create_table`](examples.html#create_table) and
  [`INSERT_OVERWRITE`](examples.html#INSERT_OVERWRITE) entries.
"""  # noqa: E501 - the file it writes, shown byte for byte as the Project writes it
