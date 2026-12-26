"""Change and clean up a Saved table

For: Intermediate

## Goal

Change a Saved table, a table your own Statements write, after it is in the warehouse, and clean
up what you no longer need. `change(...)`, on the table, adds, renames or retypes a column, adds
Partitions or drops the table: it shows the Hive, sends it, and writes the same change into the
table's file, `tables/<db>/<table>.py`. `project.change_column` carries one new source column
through every table on the way to the ones that need it. remove() archives a table's files. For
the rest of Hive's ALTER TABLE, there is the `admin` module, and Hive you write yourself.

## When you'd use it

- If one of your tables needs a new column, a new name for one, or a type that holds more,
  change it as steps 2 to 4 do.
- If a source table got a column that a table several steps down should have too, carry it there
  with `project.change_column`, as step 5 does.
- If you want Partitions listed, or some gone, do step 6.
- If the table's properties or its folder should change, or no action does the job, do step 7.
- If a table was a false start, drop it and archive its files, as step 8 does.
- If the table shares its folder with other tables, move it first, as [Move a Saved table to
  its own folder](#move_a_saved_table_to_its_own_folder) does.
- If you have not saved a table yet, do [Save a table](#save_a_table) first.

The Example database can't be written to, so each change sent on this page prints its first line
and changes nothing there; the Project's files do change.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project, your folder at work, holding Saved tables. Work in your own Project, at its
top. This page works in a copy of the Intermediate Example project, which the download's Example
projects page shows file by file: `example_project("intermediate")` makes that copy in the
folder the page runs in. It is a line of this page alone, not a Toolbox name, as `conn` is this
page's connection: in your own Project leave it out.

>>> example_project("intermediate")
>>> from sqlglot_composer import *
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> project = Project(".")

Done when `connect(conn)` runs without an error. Then step 2.

### 2. Add a column

Goal: a column in the warehouse and in the file. Name each new column and its Hive type:

>>> job_notes = project.table("mart_dev.job_notes")
>>> job_notes.change(execute, add_columns={"owned_on": "string"})
job_notes.change(execute, add_columns={"owned_on": "string"}) will:
- add "owned_on": "string" to the columns in tables/mart_dev/job_notes.py
- send 1 statement through your execute:
-- job_notes.change(execute, add_columns={"owned_on": "string"}) adds owned_on to
-- mart_dev.job_notes, after its other columns. The rows already there read NULL in them
-- until they are written again.
ALTER TABLE mart_dev.job_notes ADD COLUMNS (
  owned_on STRING
);
execute: ALTER TABLE mart_dev.job_notes ADD COLUMNS (
Sent 1 statement to mart_dev.job_notes through your execute.
Wrote tables/mart_dev/job_notes.py:
- add "owned_on": "string" to the columns in tables/mart_dev/job_notes.py
This notebook's job_notes has this change too. Edit preview() and write() yourself: give a
    column you added a value in their SELECT, and a renamed one its new name.
Lineage state: no change since the last recording.
Not recorded, its rows from before kept: mart_dev.job_notes: INSERT_OVERWRITE(job_notes): it
    leaves out owned_on.

It shows the Hive first, with what it does and whether it can be undone, sends it, then writes
the column into the table's `columns=`. The rows already there read NULL in it until they are
written again.

The last line is about the Lineage state, admin/lineage/lineage_state.csv, not the table's data:
that file keeps what it held of job_notes until write() builds again, which step 3 sees to.

Done when it says `Wrote tables/mart_dev/job_notes.py`. Then step 3.

### 3. Give the column its values

Goal: a write() that fills it. `change(...)` leaves your logic alone, so write() now leaves out
a column the table has, and `project.check()` says so:

>>> project.check()
tables/mart_dev/job_notes.hql is older than tables/mart_dev/job_notes.py, so it may not be the
    table's Hive now: run project.table("mart_dev.job_notes").export() to write it again.
tables/mart_dev/job_notes.py: its write() doesn't build: GuardRefused:
    INSERT_OVERWRITE(job_notes): it leaves out owned_on. Fix the file, then check again.

Add the column to the SELECT of preview() and write(), in the file. Here owned_on is the day of
the row that says which team owned the job, added to the rows() both share, with `AS` in the
import:

>>> from pathlib import Path
>>> file = Path("tables/mart_dev/job_notes.py")
>>> code = file.read_text(encoding="utf-8")
>>> code = code.replace("    FROM, INSERT_OVERWRITE,", "    AS, FROM, INSERT_OVERWRITE,")
>>> code = code.replace("team_notes.written_on),\\n        FROM",
...                     'team_notes.written_on,\\n               AS(job_owners.dt, "owned_on")),\\n        FROM')
>>> character_count = file.write_text(code, encoding="utf-8")
>>> project.check()
tables/mart_dev/job_notes.hql is older than tables/mart_dev/job_notes.py, so it may not be the
    table's Hive now: run project.table("mart_dev.job_notes").export() to write it again.

Then export and write the table, as [Save a table](#save_a_table) does: a table's own calls read
its file as you last saved it. The new column works in this notebook too, as
`job_notes.owned_on`, with no restart. A History table, which keeps its days, needs
each day written again to have the new column filled: [Load a table's past
days](#load_a_history_tables_past_days).

Done when `project.check()` names no write() that doesn't build. Then step 4.

### 4. Rename or retype a column

Goal: a column with a better name, or room for more. The same call, with `rename=` or `retype=`:

>>> job_hours = project.table("mart_dev.job_hours")
>>> job_hours.change(execute, rename={"sum_of_hours": "hours"})
job_hours.change(execute, rename={"sum_of_hours": "hours"}) will:
- rename the column sum_of_hours to hours in tables/mart_dev/job_hours.py
- send 1 statement through your execute:
-- job_hours.change(execute, rename={"sum_of_hours": "hours"}) renames the column
-- sum_of_hours of mart_dev.job_hours to hours. No file is written: Hive changes the table's
-- definition alone.
-- A file stored as ORC or Parquet names its columns inside it, so the rows written before
-- may read NULL in hours, by how your warehouse matches a file's columns: check them after,
-- and write them again if they do.
-- A new name can be undone: change hours back the same way.
-- Check first: DESCRIBE mart_dev.job_hours lists the table's columns and their types now.
ALTER TABLE mart_dev.job_hours CHANGE COLUMN sum_of_hours hours DOUBLE;
execute: ALTER TABLE mart_dev.job_hours CHANGE COLUMN sum_of_hours hours DOUBLE
Sent 1 statement to mart_dev.job_hours through your execute.
Wrote tables/mart_dev/job_hours.py:
- rename the column sum_of_hours to hours in tables/mart_dev/job_hours.py
This notebook's job_hours has this change too. Edit preview() and write() yourself: give a
    column you added a value in their SELECT, and a renamed one its new name.
Lineage state: 1 column changed (1 added): project.export_lineage_difference() shows them.
Not recorded, its rows from before kept: mart_dev.job_hours: INSERT_OVERWRITE(job_hours): it
    leaves out hours, and it also selects sum_of_hours.

As it says, change the name in write() too, `"hours"` in its AS, and in each table that reads
it. A type can only grow, as from int to bigint, or become text: any other is refused, as Common
mistakes shows.

Done when the file and the warehouse name the column alike. Then step 5.

### 5. Carry a new source column down to your tables

Goal: one new column in every table on the way. Say the warehouse added priority to
ops.job_events, and mart_dev.team_days should have it: mart_dev.job_day_facts, which stands
between them, needs it too. Leave ops.job_events' file as it is. The first cell shows each edit
and each ALTER, and changes nothing:

>>> change = project.change_column("priority", "string", from_table="ops.job_events",
...                                to="mart_dev.team_days")
tables/ops/job_events.py
-        "dt": "string",
+        "priority": "string", "dt": "string",
The Project edits the local Table reference. The source stays unchanged in the warehouse.
tables/mart_dev/job_day_facts.py
-        "dt": "string",
+        "priority": "string", "dt": "string",
+ADD_PRIORITY = None  # Decision: In preview() and write(), choose how to give priority from
    ops.job_events.priority. For totals, decide which rows go together in GROUP_BY. Set True to
    confirm both SELECTs match your choice.
Wait for the second cell to pause before editing this file.
ALTER TABLE mart_dev.job_day_facts ADD COLUMNS (
  priority STRING
) CASCADE
History table. The Project runs write() for each day in days= not written yet, as if that day
    were today.
Each write replaces the rows the table holds for that day with what its SELECT gives now.
tables/mart_dev/team_days.py
-        "dt": "string",
+        "priority": "string", "dt": "string",
+ADD_PRIORITY = None  # Decision: In preview() and write(), choose how to give priority from
    mart_dev.job_day_facts.priority. For totals, decide which rows go together in GROUP_BY. Set
    True to confirm both SELECTs match your choice.
Wait for the second cell to pause before editing this file.
ALTER TABLE mart_dev.team_days ADD COLUMNS (
  priority STRING
) CASCADE
History table. The Project runs write() for each day in days= not written yet, as if that day
    were today.
Each write replaces the rows the table holds for that day with what its SELECT gives now.
To apply these edits, replace the example dates with yours and run this cell.
change.run(query, execute, days=days_between("2026-09-23", "2026-09-24"))

The second applies them. It writes the edits, and stops for you before it sends anything:

>>> change.run(query, execute, days=days_between("2026-09-23", "2026-09-24"))
Column priority still waits. Next, open tables/mart_dev/job_day_facts.py and edit the SELECT in
    preview() and write(). Set ADD_PRIORITY = True to confirm both reflect your choice, then
    repeat the two cells below.
change = project.change_column("priority", "string", from_table="ops.job_events",
    to="mart_dev.team_days")
change.run(query, execute, days=["2026-09-23", "2026-09-24"])
Until this is finished or cancelled, a Scheduled run that writes these tables stops.
To give up the change, run project.cancel_column_change().

Only you know how priority should reach a table of totals. So open the file it names, add the
column to the SELECT of preview() and write(), and to GROUP_BY if rows should be apart by it,
and set its `ADD_PRIORITY = True`. Then run the two cells again: it sends the ALTER, writes the
table's rows for the days you gave, and goes on to the next table. `project.check()` names the
next thing to do, even in a new session.

To take a column out instead, give `remove=True` in place of the type. Hive can't take one out
of a table stored as ORC, which a table is unless its file says otherwise, and the refusal says
how to keep the column with NULL in it.

To give the change up, put back each file whose ALTER wasn't sent:

>>> project.cancel_column_change()
Cancelled the change to priority: no ALTER was sent.
Put tables/mart_dev/job_day_facts.py back as it was before the change. A copy of what it held is
    in admin/removed/20260925-090000-change_column/tables/mart_dev/job_day_facts.py.
Put tables/mart_dev/team_days.py back as it was before the change. A copy of what it held is in
    admin/removed/20260925-090000-change_column/tables/mart_dev/team_days.py.
Lineage state: 6 columns changed (6 inherited): project.export_lineage_difference() shows them.
Not recorded, its rows from before kept: mart_dev.job_hours: INSERT_OVERWRITE(job_hours): it
    leaves out hours, and it also selects sum_of_hours.
Its record is in admin/removed/20260925-090000-change_column/.

Done when `project.check()` says nothing of the column. Then step 6.

### 6. Add or drop Partitions

Goal: Partitions listed, or gone. A Partition is the rows that share one value of each column
the table is partitioned by. `add_partitions=` lists the ones a condition names, for files put
there some other way; a write needs none, as it lists the Partitions it fills:

>>> job_day_facts = project.table("mart_dev.job_day_facts")
>>> job_day_facts.change(execute, add_partitions=equals(job_day_facts.dt, "2026-09-25"))
job_day_facts.change(execute, add_partitions=equals(job_day_facts.dt, "2026-09-25")) will:
- send 1 statement through your execute:
-- admin.add_partitions(mart_dev.job_day_facts, where=equals(job_day_facts.dt, "2026-09-25"))
-- adds the Partition dt=2026-09-25 to mart_dev.job_day_facts: the warehouse lists it, and
-- reads the files in its folder, none if it is empty.
-- Each is at its own folder inside the table's,
-- /data/your_team/dev/mart_dev.db/job_day_facts, where a write would put it.
-- No file is written or moved, and a Partition already listed stays as it is.
-- Can be undone: admin.drop_partitions(t, where=...) takes it off the list again; with
-- external.table.purge true in the table, that deletes the files in its folder too.
-- Check first: SHOW PARTITIONS mart_dev.job_day_facts lists the Partitions it has now.
ALTER TABLE mart_dev.job_day_facts ADD IF NOT EXISTS
  PARTITION(dt = '2026-09-25') LOCATION
    '/data/your_team/dev/mart_dev.db/job_day_facts/dt=2026-09-25';
execute: ALTER TABLE mart_dev.job_day_facts ADD IF NOT EXISTS
Sent 1 statement to mart_dev.job_day_facts through your execute.
Lineage state: no change since the last recording.
Not recorded, its rows from before kept: mart_dev.job_hours: INSERT_OVERWRITE(job_hours): it
    leaves out hours, and it also selects sum_of_hours.

The Hive's comment names `admin.add_partitions`, the function of the `admin` module that does the
same as `add_partitions=` here.

To drop some, every row of them, use the `admin` module, which the star import leaves out. It
gives a Statement, so read its Hive, then send it with `run_execute`:

>>> from sqlglot_composer import admin
>>> old_days = admin.drop_partitions(  # -> Statement
...     job_day_facts, where=between(job_day_facts.dt, "2026-09-01", "2026-09-03"))
>>> text = show_hive(old_days)
-- admin.drop_partitions(mart_dev.job_day_facts, where=between(job_day_facts.dt,
-- "2026-09-01", "2026-09-03")) drops each Partition of mart_dev.job_day_facts where dt >=
-- '2026-09-01' and dt <= '2026-09-03', every row of it, so no Statement reads it again.
-- Those Partitions' files stay in the table's folder,
-- /data/your_team/dev/mart_dev.db/job_day_facts, unless the table itself has
-- external.table.purge true: purge=True isn't in its Table reference. The warehouse reads
-- them again once repair_partitions(t) lists their Partitions, even in a table made there
-- again, and an INSERT_INTO of one of those Partitions adds to its old rows; only someone
-- with access to the folder can delete them.
-- Check first: SHOW PARTITIONS mart_dev.job_day_facts lists its Partitions: the ones where
-- dt >= '2026-09-01' and dt <= '2026-09-03' go.
ALTER TABLE mart_dev.job_day_facts DROP IF EXISTS PARTITION (dt >= '2026-09-01', dt <=
    '2026-09-03');
>>> run_execute(old_days, execute)
execute: ALTER TABLE mart_dev.job_day_facts DROP IF EXISTS PARTITION (dt >= '2026-09-01', dt <=
    '2026-09-03')

Done when you have read what each says can't be undone. Then step 7.

### 7. Change anything else

Goal: the rest of ALTER TABLE. The `admin` module has a function for each:

- admin.set_properties(t): the properties the file gives, `purge=`, `compression=` and
  `properties=`;
- admin.set_location(t): the folder `location=` names, for a table with no Partitions;
- admin.move_to_own_folder(t, query=query): a table's rows moved to a folder of its own;
- `help(admin)` lists them all.

Where none does the job, write the Hive yourself with `unchecked_hive("...")`, which
`run_execute` sends as written, checking nothing in it:

>>> text = show_hive(unchecked_hive(
...     "ALTER TABLE mart_dev.job_day_facts PARTITION (dt = '2026-09-24') CONCATENATE"))
-- Unchecked statement, written by hand: no Guard, Warning or Load limit looked inside
ALTER TABLE mart_dev.job_day_facts PARTITION (dt = '2026-09-24') CONCATENATE;

Done when you know which of them your change needs. Then step 8.

### 8. Start again: drop a table and archive its files

Goal: a table gone from the warehouse and from the Project. Drop it first, while its file still
says which table it is. That deletes its rows, and can't be undone:

>>> job_hours.change(execute, drop_table=True)
job_hours.change(execute, drop_table=True) will:
- send 2 statements through your execute:
-- 1 of 2
-- job_hours.change(execute, drop_table=True) sets external.table.purge true on
-- mart_dev.job_hours first, so dropping it deletes its files too.
ALTER TABLE mart_dev.job_hours SET TBLPROPERTIES (
  'external.table.purge'='true'
);
<BLANKLINE>
-- 2 of 2
-- job_hours.change(execute, drop_table=True) drops mart_dev.job_hours, its data and its
-- definition in the warehouse. It can't be undone: create the table again and write its rows
-- again.
-- Check first: DESCRIBE FORMATTED mart_dev.job_hours shows, under Table Parameters, whether
-- external.table.purge is true in the table itself: that, not the Table reference, decides
-- whether the files go.
DROP TABLE IF EXISTS mart_dev.job_hours PURGE;
execute: ALTER TABLE mart_dev.job_hours SET TBLPROPERTIES (
execute: DROP TABLE IF EXISTS mart_dev.job_hours PURGE
Sent 2 statements to mart_dev.job_hours through your execute.
Dropped mart_dev.job_hours, with its data. Kept tables/mart_dev/job_hours.py as it was: run the
    table's create(execute) to make it again, then write it.
Lineage state: no change since the last recording.
Not recorded, its rows from before kept: mart_dev.job_hours: INSERT_OVERWRITE(job_hours): it
    leaves out hours, and it also selects sum_of_hours.

Then remove() moves its file, and each file beside it, to `admin/removed/`. It refuses while
another table, a Building block or a Scheduled run imports it, naming each:

>>> job_hours.remove()
Moved tables/mart_dev/job_hours.py to admin/removed/20260925-090000-mart_dev.job_hours/.
Moved tables/mart_dev/job_hours.hql to admin/removed/20260925-090000-mart_dev.job_hours/.
Moved tables/mart_dev/job_hours.original.hql to admin/removed/20260925-090000-mart_dev.job_hours/.
Moved tables/mart_dev/job_hours.compare.md to admin/removed/20260925-090000-mart_dev.job_hours/.
mart_dev.job_hours in the warehouse stays as it is.
Lineage state: 3 columns changed (3 removed): project.export_lineage_difference() shows them.

A table of the same name can be added again, as if new.

Done when its files are in `admin/removed/`. Then check it worked, below.

## Check it worked

The table's files are gone from `tables/`:

>>> sorted(path.name for path in Path("tables/mart_dev").glob("job_hours.*"))
[]

Before you go on, check that:

- `project.check()` names no file whose write() doesn't build;
- at work, `project.check(query)` and DESCRIBE show the columns you changed;
- admin/log.csv holds a line for each Statement sent.

## Common mistakes

### A type change Hive refuses

Hive changes a type only to one that holds every value of the old one, so a bigint can't become
an int:

>>> job_day_facts.change(execute, retype={"runs": "int"})
Traceback (most recent call last):
...
ValueError:
  What happened:  job_day_facts.change(execute, retype={"runs": "int"}): runs is bigint, and Hive
    3 refuses to make it int.
...

### Changing the file by hand, and not the warehouse

A column typed into the file's `columns=` isn't in the warehouse, and the next write fails
there. Use `change(...)`, which does both.

### Changing a table someone else owns

A source table, a `Table`, has no `change(...)`: only your own Saved tables do. Ask its owner,
then bring its file up to date, as [Keep the Project in order](#keep_the_project_in_order) does.

## Next

- [Load a table's past days](#load_a_history_tables_past_days): fill a new column for days
  already written.
- [Find what changed a column](#find_what_changed_a_column): which columns a change reached.
- [Move a Saved table to its own folder](#move_a_saved_table_to_its_own_folder).
"""  # noqa: E501 - what a step prints or writes, shown as it is
