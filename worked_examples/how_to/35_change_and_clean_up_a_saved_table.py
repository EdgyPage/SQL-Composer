"""Change and clean up a Saved table

For: Intermediate

## Goal

Maintenance, the ALTER TABLE work of Hive: change one of your own Saved tables after it is
made, and clean up what you no longer need. A Saved table is a real table in your warehouse
that your own Statements, the queries you build with the Toolbox, write. The admin module
writes and checks each change for you as an Admin statement: a Statement that changes a Saved
table's definition or deletes its data, and says what it changes, and what can't be undone,
before its Hive. Where no admin function does the job, `unchecked_hive` sends Hive you write
yourself. And when a table was a false start, one call archives it with what goes with it, for
a fresh start.

## When you'd use it

- If a column needs a new name, or a type that holds more, change it with
  `admin.change_column`, as step 3 does.
- If you added a column to a table's Table reference, add it to the table with
  `admin.add_columns`, as step 4 does.
- If you want a Partition listed before its files are written, or some Partitions gone, use
  `admin.add_partitions` or `admin.drop_partitions`, as step 5 does.
- If you changed a table's properties or its folder in its Table reference, set them with
  `admin.set_properties` or `admin.set_location`, as step 6 does.
- If a table needs a new name, rename it with `project.rename_table`, as step 7 does.
- If no admin function does the job, such as merging a Partition's small files with
  CONCATENATE, write the Hive with `unchecked_hive`, as step 8 does.
- If you want a change taken through as a Workflow, each step a cell, run
  admin/workflows/change_a_saved_table/change_a_saved_table.ipynb, as step 9 says.
- If a table was a false start, remove it with its Table reference, as step 10 does; for a
  whole batch you gave up, see Giving up a batch in [Convert someone else's
  Hive](#convert_someone_elses_hive).
- If the table shares its folder with other tables, move it first, as [Move a Saved table to
  its own folder](#move_a_saved_table_to_its_own_folder) does.
- If you have not saved a table yet, do [Save a table](#save_a_table) first.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project, your folder of scripts at work, holding Saved tables. Work in your own
Project, at its top. This page works in a copy of the Intermediate Example project, which the
download's Example projects page shows file by file: `example_project("intermediate")` makes
that copy in the folder the page runs in. It is a line of this page alone, not a Toolbox name,
as `conn` is this page's connection: in your own Project leave it out.

>>> example_project("intermediate")

Done when the folder you work in holds the Project's admin/, references/ and tables/ folders.
Then step 2.

### 2. Import the admin module

Goal: the admin module, beside the everyday names. The star import leaves it out, so import
it by name, and it is plain where a notebook changes a table:

>>> from pathlib import Path
>>> from sqlglot_composer import *
>>> from sqlglot_composer import admin, project
>>> from warehouse import connect, query, execute
>>> connect(conn)
>>> from references import mart
>>> job_notes = mart.job_notes  # -> Table

mart.job_notes holds each note a team wrote, once for each job the team owned that day; its
Table reference, the file that describes the table, is references/mart__job_notes.py. Each
admin function takes only your own Saved tables, the ones whose Table reference has
`location=`, and gives back an Admin statement, which `show_hive` prints and
`run_execute(..., execute)` sends, as any Statement. Each one sent adds an entry to the Admin
log, admin/admin_log.md, and a row to admin/sent.csv. `show_hive` sends nothing. This page
sends nothing to change a table, since the Example database is never written to: at work,
send each change once you have read it, and run the check its `Check first` line names
before you do.

Done when `job_notes` is set. Then step 3.

### 3. Rename a column or change its type

Goal: a column with a new name. `admin.change_column`, given the table, the column and a
`name=`, a `type=` or both, renames a column, changes its type, or both. As it makes the
Statement it writes the column's line in the Table reference again, so the reference matches
the table once you send it:

>>> change = admin.change_column(job_notes, "note", name="note_text")  # -> Statement
>>> text = show_hive(change)
-- admin.change_column(mart.job_notes, "note", name="note_text") renames the column note of
-- mart.job_notes to note_text. No file is written: Hive changes the table's definition
-- alone.
-- A file stored as ORC or Parquet names its columns inside it, so the rows written before
-- may read NULL in note_text, by how your warehouse matches a file's columns: check them
-- after, and write them again if they do.
-- A new name can be undone: change note_text back the same way.
-- Check first: DESCRIBE mart.job_notes lists the table's columns and their types now.
-- Wrote references/mart__job_notes.py's line for note again, as "note_text": "string", so it
-- matches the table once this is sent.
ALTER TABLE mart.job_notes CHANGE COLUMN note note_text STRING;

So build it once you mean to send it. Changed your mind before sending? Build the change back,
`admin.change_column(job_notes, "note_text", name="note")`, which writes the line back, and
send neither. A notebook whose logic names the old column is named in the notes, never
rewritten: change each by hand, or its next run stops at the old name. A type is changed only
to one that holds every value of the old one, such as int to bigint, as Hive 3 allows; any
other is refused, as Common mistakes shows.

Done when `change` holds the ALTER TABLE ... CHANGE COLUMN. Then step 4.

### 4. Add the columns its Table reference gained

Goal: a new column in the table. Add the column's line to its Table reference first, here
noted_by, after written_on; this page stands in for your edit:

>>> reference = Path("references/mart__job_notes.py")
>>> _ = reference.write_text(reference.read_text(encoding="utf-8").replace(
...     '"written_on": "string",', '"written_on": "string",\\n        "noted_by": "string",'),
...     encoding="utf-8")
>>> job_notes = project.table_reference("mart.job_notes")  # -> Table, read from the file again

`admin.add_columns(job_notes, query=query)` sends DESCRIBE through your query, to see which
columns the table has, and adds each one its Table reference has that the table doesn't. The
Example database holds no mart.job_notes, so a stand-in query plays the warehouse at work,
answering DESCRIBE with the columns the table has:

>>> import pandas as pd
>>> def query_at_work(hive: str) -> pd.DataFrame:
...     return pd.DataFrame([
...         ("job_id", "bigint", ""), ("team", "string", ""), ("note_text", "string", ""),
...         ("written_on", "string", ""),
...     ], columns=["col_name", "data_type", "comment"])
>>> text = show_hive(admin.add_columns(job_notes, query=query_at_work))
-- admin.add_columns(mart.job_notes, query=...) adds the column noted_by to mart.job_notes,
-- after its other columns. The rows already there read NULL in it until they are written
-- again.
-- Hard to undo: Hive drops a column only when every other column is listed again by hand,
-- with ALTER TABLE ... REPLACE COLUMNS.
-- Check first: DESCRIBE mart.job_notes lists the table's columns now.
ALTER TABLE mart.job_notes ADD COLUMNS (
  noted_by STRING
);

Done when its Hive adds noted_by. Then step 5.

### 5. Add or drop Partitions

Goal: Partitions listed, or dropped, by a Condition on the partition columns. A Partition is
the rows of a table that share one value of each column it is partitioned by.
mart.job_day_facts is partitioned by dt. `admin.add_partitions`, given a `where=`, lists a
Partition each value names, at its own folder inside the table's, unless `location=` gives
another; `admin.drop_partitions` drops each Partition the Condition holds for,
every row of it:

>>> job_day_facts = mart.job_day_facts  # -> Table
>>> text = show_hive(admin.add_partitions(job_day_facts,
...                                       where=equals(job_day_facts.dt, "2026-09-26")))
-- admin.add_partitions(mart.job_day_facts, where=equals(job_day_facts.dt, "2026-09-26"))
-- adds the Partition dt=2026-09-26 to mart.job_day_facts: the warehouse lists it, and reads
-- the files in its folder, none if it is empty.
-- Each is at its own folder inside the table's, /data/your_team/mart.db/job_day_facts, where
-- a write would put it.
-- No file is written or moved, and a Partition already listed stays as it is.
-- Can be undone: admin.drop_partitions(t, where=...) takes it off the list again; with
-- external.table.purge true in the table, that deletes the files in its folder too.
-- Check first: SHOW PARTITIONS mart.job_day_facts lists the Partitions it has now.
ALTER TABLE mart.job_day_facts ADD IF NOT EXISTS
  PARTITION(dt = '2026-09-26') LOCATION '/data/your_team/mart.db/job_day_facts/dt=2026-09-26';
>>> text = show_hive(admin.drop_partitions(
...     job_day_facts, where=between(job_day_facts.dt, "2026-09-01", "2026-09-03")))
-- admin.drop_partitions(mart.job_day_facts, where=between(job_day_facts.dt, "2026-09-01",
-- "2026-09-03")) drops each Partition of mart.job_day_facts where dt >= '2026-09-01' and dt
-- <= '2026-09-03', every row of it, so no Statement reads it again.
-- Those Partitions' files stay in the table's folder, /data/your_team/mart.db/job_day_facts,
-- unless the table itself has external.table.purge true: purge=True isn't in its Table
-- reference. The warehouse reads them again once repair_partitions(t) lists their
-- Partitions, even in a table made there again, and an INSERT_INTO of one of those
-- Partitions adds to its old rows; only someone with access to the folder can delete them.
-- Check first: SHOW PARTITIONS mart.job_day_facts lists its Partitions: the ones where dt >=
-- '2026-09-01' and dt <= '2026-09-03' go.
ALTER TABLE mart.job_day_facts DROP IF EXISTS PARTITION (dt >= '2026-09-01', dt <= '2026-09-03');

A dropped Partition can't be got back from the warehouse: write it again from its sources, as
[Rewrite some partitions](#rewrite_some_partitions) does.

Done when you have read both. Then step 6.

### 6. Set its properties or its folder

Goal: the table as its Table reference says. `admin.set_properties(job_notes)` sets the
properties its Table reference gives, `purge=`, `compression=` and `properties=`: here
purge=True, added to the reference after its location= line, so that dropping the table deletes
its files too:

>>> _ = reference.write_text(reference.read_text(encoding="utf-8").replace(
...     '# its own folder\\n', '# its own folder\\n    purge=True,\\n'), encoding="utf-8")
>>> job_notes = project.table_reference("mart.job_notes")  # -> Table
>>> text = show_hive(admin.set_properties(job_notes))
-- admin.set_properties(mart.job_notes) sets 1 table property of mart.job_notes, as its Table
-- reference says. Its other properties, and its rows, stay as they are.
-- With external.table.purge true, dropping the table or its Partitions deletes their files
-- too, from now on.
-- Can be undone: change purge=, compression= or properties= in the Table reference back to
-- what the table had, and send this again.
-- Check first: DESCRIBE FORMATTED mart.job_notes lists the table's properties now, under
-- Table Parameters.
ALTER TABLE mart.job_notes SET TBLPROPERTIES (
  'external.table.purge'='true'
);

`admin.set_location` points a table with no Partitions at the folder its Table reference's
`location=` names, for a table made somewhere else. No file moves:

>>> text = show_hive(admin.set_location(job_notes))
-- admin.set_location(mart.job_notes) makes mart.job_notes read its files from
-- /data/your_team/mart.db/job_notes from now on, the folder its Table reference's location=
-- names.
-- No file moves: the files in its old folder stay there, and it reads none of them. It reads
-- the files in its new folder, none if there are none: copy them there first, or write the
-- table again after.
-- Can be undone: give location= its old folder again, and send this again.
-- Check first: DESCRIBE FORMATTED mart.job_notes shows its folder now, under Location.
ALTER TABLE mart.job_notes SET LOCATION '/data/your_team/mart.db/job_notes';

A table with Partitions is refused, as each Partition keeps its own folder: move it instead,
as [Move a Saved table to its own folder](#move_a_saved_table_to_its_own_folder) does, with
`admin.move_to_own_folder`, then `admin.check_the_copy`.

Done when you have read both. Then step 7.

### 7. Rename the table

Goal: a table with a new name, in your Project and in the warehouse. `project.rename_table`,
given the old name and the new, is a Project action, a change to your Project's files: it moves
and rewrites the Table folder, the Table reference, the Database module and each notebook that
imports the table, keeping the old ones in admin/removed/, then gives back the `ALTER TABLE ...
RENAME TO` for you to send. mart.job_hours, which counts each job's hours by team, becomes
mart.job_team_hours:

>>> rename = project.rename_table("mart.job_hours", "mart.job_team_hours")  # -> Statement
>>> text = show_hive(rename)
-- project.rename_table("mart.job_hours", "mart.job_team_hours") renamed its files:
-- references/mart__job_team_hours.py, tables/mart__job_team_hours/conversion/checklist.md,
-- tables/mart__job_team_hours/conversion/compare.md,
-- tables/mart__job_team_hours/conversion/in_dev.hql,
-- tables/mart__job_team_hours/conversion/pivot_filters.json,
-- tables/mart__job_team_hours/conversion/scan.md,
-- tables/mart__job_team_hours/conversion/statement.hql,
-- tables/mart__job_team_hours/lineage/20260925-060000-mart__job_team_hours.html,
-- tables/mart__job_team_hours/lineage/20260925-060000-mart__job_team_hours.md,
-- tables/mart__job_team_hours/mart__job_team_hours.hql and
-- tables/mart__job_team_hours/mart__job_team_hours.ipynb; the old ones are in
-- admin/removed/.
-- This ALTER TABLE renames the table in the warehouse: send it now, or each notebook that
-- reads it stops at the name mart.job_team_hours, which the warehouse hasn't got yet.
-- Its files stay in /data/mart.db/job_hours: Hive renames a table whose files are in a
-- folder you give without moving them, and its Table reference keeps location=.
-- Can be undone: project.rename_table("mart.job_team_hours", "mart.job_hours"), and send
-- what it gives back.
-- Check first: SHOW TABLES IN mart LIKE 'job_team_hours' lists nothing: no table has the
-- name yet.
-- Wrote references/mart.py: from references import mart gives mart.budget_overruns,
-- mart.job_day_costs, mart.job_day_facts, mart.job_events_checks, mart.job_notes,
-- mart.job_team_hours, mart.team_days and mart.team_failures.
-- Restart the kernel of a notebook that imported references, to see a table added since.
ALTER TABLE mart.job_hours RENAME TO mart.job_team_hours;

Send it as soon as you can: each notebook now reads the new name, which the warehouse hasn't
got until it is sent.

Done when references/mart__job_team_hours.py is there. Then step 8.

### 8. Write the Hive yourself where no admin function does it

Goal: any other change, sent as you wrote it. No admin function merges a Partition's small
files, makes a view, or changes one Partition's own folder: write the Hive yourself with
`unchecked_hive("...")`, an Unchecked statement, which `run_execute` sends as written, with no
Guard, Warning or Load limit looking inside it. Read it before you send it. As you build it, it
warns you, under the cell: its note, which isn't part of the Hive, says no admin function does
the job, and the Admin log keeps it as something the Toolbox should learn to write:

>>> text = show_hive(unchecked_hive(
...     "ALTER TABLE mart.job_day_facts PARTITION (dt = '2026-09-24') CONCATENATE"))
-- Unchecked statement, written by hand: no Guard, Warning or Load limit looked inside
ALTER TABLE mart.job_day_facts PARTITION (dt = '2026-09-24') CONCATENATE;

Where an admin function does the job, the Warning names it, here
`admin.drop_partitions`, so you can use the one that checks for you:

>>> text = show_hive(unchecked_hive(
...     "ALTER TABLE mart.job_day_facts DROP PARTITION (dt = '2026-09-01')"))
-- Unchecked statement, written by hand: no Guard, Warning or Load limit looked inside
ALTER TABLE mart.job_day_facts DROP PARTITION (dt = '2026-09-01');

TRUNCATE TABLE is no way to empty one: Hive refuses it on an external table, one whose files
stay in the folder you give it, and every Saved table of yours is one. Drop its Partitions with
`admin.drop_partitions`, or write a Partition again with INSERT_OVERWRITE, which replaces it.
`unchecked_hive` is also the way to change a table that isn't one of your Saved tables, once
its owner agrees, since every admin function refuses one.

Done when you have read each. Then step 9.

### 9. Or take a change through its Workflow

Goal: a change made a step at a time, in a notebook. The change_a_saved_table Workflow,
admin/workflows/change_a_saved_table/change_a_saved_table.ipynb, takes one change through in
three steps: write it, print its Hive and run its check, then send it. Fill in its names cell,
`TABLE = "mart.job_notes"`, then in step 1's cell set `change` to any of the above: an Admin
statement, an Unchecked statement, or a list of them, which step 3 sends in turn. Moving a
table to its own folder, step 6, is two rounds of steps 1 to 3: `admin.move_to_own_folder`,
then `admin.check_the_copy`.
[Follow a Workflow](#follow_a_workflow) shows how to run one.

Done when you know which step sends the change. Then step 10.

### 10. Start again: remove a table with what goes with it

Goal: a table you no longer need gone from your Project, for a fresh start. Say mart.job_notes
was created in your Dev Database, and then you found you didn't need it. This page sends
its CREATE to the Example database, which stands in for your warehouse, and prints the
first line of what it sent:

>>> run_execute(project.load("mart.job_notes").create(), execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart.job_notes (

`project.remove_table`, from admin/remove.ipynb, moves its Table folder to admin/removed/, with
its Table reference, unless another table's logic or a Building block reads it, which the
report then names. It takes the table's name out of every Workflow notebook's names cell and
decisions cell, and for a table created in your Dev Database it prints the
`admin.drop_table` Hive, since removing changes only files, never the warehouse:

>>> print(project.remove_table("mart.job_notes"))  # the time it ran, as yyyymmdd-hhmmss
Moved tables/mart__job_notes/ to admin/removed/20260925-090000-mart__job_notes/.
Moved references/mart__job_notes.py to admin/removed/20260925-090000-mart__job_notes.py.
mart.job_notes was created in your Dev Database, as admin/sent.csv says, and stays there, as nothing here calls the warehouse. To drop it, send this Hive where you run Hive, such as Hue or Beeline:
-- admin.drop_table(mart.job_notes) drops the table mart.job_notes: the warehouse forgets it,
-- and every Statement that reads it fails until it is created again.
-- Can't be undone when the table itself has external.table.purge true, as purge=True in its
-- Table reference asks: then the table's files go too, and nothing brings them back.
-- Check first: DESCRIBE FORMATTED mart.job_notes shows, under Table Parameters, whether
-- external.table.purge is true in the table itself: that, not the Table reference, decides
-- whether the files go.
DROP TABLE IF EXISTS mart.job_notes;
Wrote references/mart.py: from references import mart gives mart.budget_overruns, mart.job_day_costs, mart.job_day_facts, mart.job_events_checks, mart.job_team_hours, mart.team_days and mart.team_failures.
Restart the kernel of a notebook that imported references, to see a table added since.

Send the drop with `run_execute(admin.drop_table(job_notes), execute)`: `job_notes`, imported
before the remove, still describes the table, though its file is now in admin/removed/; or paste the Hive where you run Hive, such as Hue or Beeline. A table in your
Prod Database gets no drop printed: others read it, so drop it only by your own call. Nothing
is deleted from your Project: admin/removed/ keeps each file, and is yours to empty.

Done when the report names both files moved. Then check it worked, below.

## Check it worked

`project.check()` names nothing of the removed table, nor of the renamed one's old name:

>>> project.check()
Every Table folder, Table reference, Building block and Scheduled run is registered, and each one registered is there.
Open in a Table reference, which only promote waits on: each table's kind, Rebuilt or History, or its Seed, below. Answer each by the table's name in the decisions cell of the Workflow you run next on it, or in admin/check_project.ipynb, such as project.write_decisions({"mart.x": {"kind": "history"}}).
  references/mart__budget_overruns.py: mart.budget_overruns' seed, nothing proposed
  references/mart__job_day_costs.py: mart.job_day_costs' kind, nothing proposed
  references/mart__job_events_checks.py: mart.job_events_checks' kind, nothing proposed
  references/mart__team_days.py: mart.team_days' kind, nothing proposed
  references/mart__team_failures.py: mart.team_failures' kind, nothing proposed
Done: each convert batch below.
  admin/workflows/convert/convert.ipynb, job_hours: every table the batch wrote passed its compare, and its folder is admin/workflows/convert/finished/job_hours/.
  admin/workflows/convert/convert.ipynb, team_failures: every table the batch wrote passed its compare, and its folder is admin/workflows/convert/finished/team_failures/.

Before you go on, check that:

- references/mart__job_team_hours.py is there, and references/mart__job_hours.py isn't;
- admin/removed/ holds mart__job_notes' folder and file;
- `project.check()` names no Table folder or Table reference of mart.job_notes or
  mart.job_hours;
- at work, admin/sent.csv records each change you sent, and admin/admin_log.md logs it.

## Common mistakes

### Changing a table someone else owns

Every admin function refuses a table whose Table reference has no `location=`, a table
someone else owns, before anything is sent, and says how to send the change anyway:

>>> from references import ops
>>> admin.drop_table(ops.job_events)
Traceback (most recent call last):
...
ValueError:
  What happened:  admin.drop_table(...) was given ops.job_events, which isn't one of your Saved
                  tables: its Table reference has no location=.
...

Ask its owner first; only then send your own Hive with `unchecked_hive`.

### A type change Hive refuses

Hive 3 changes a column's type only to one that holds every value of the old one. Any other is
refused before anything is sent, naming the way round, which writes the table again:

>>> admin.change_column(job_day_facts, "team", type="int")
Traceback (most recent call last):
...
ValueError:
  What happened:  admin.change_column(mart.job_day_facts, "team", type="int"): team is string,
                  and Hive 3 refuses to make it int.
...

### Setting the folder of a table with Partitions

>>> admin.set_location(job_day_facts)
Traceback (most recent call last):
...
ValueError:
  What happened:  admin.set_location(...) was given mart.job_day_facts, which has Partitions:
                  its Table reference has partitioned_by=.
...

Move it with `admin.move_to_own_folder`, as [Move a Saved table to its own
folder](#move_a_saved_table_to_its_own_folder) does.

### Deleting a table's files by hand

A Table folder or Table reference deleted by hand is still in the registry, the Project's list
of its files: `project.check()` names it, with the call that marks it removed. Remove a table
with `project.remove_table`, as step 10 does, and its files stay in admin/removed/.

## Next

- Move a table to a folder of its own: [Move a Saved table to its own
  folder](#move_a_saved_table_to_its_own_folder).
- Give up a whole batch, with every table it made: Giving up a batch, in [Convert someone
  else's Hive](#convert_someone_elses_hive).
- Keep the Project's files in order: [Keep the Project in order](#keep_the_project_in_order).
- Each admin function has its entry in the gallery:
  [`admin.change_column`](examples.html#admin.change_column),
  [`admin.add_columns`](examples.html#admin.add_columns),
  [`admin.add_partitions`](examples.html#admin.add_partitions),
  [`admin.drop_partitions`](examples.html#admin.drop_partitions),
  [`admin.set_properties`](examples.html#admin.set_properties),
  [`admin.set_location`](examples.html#admin.set_location) and
  [`admin.drop_table`](examples.html#admin.drop_table).
"""  # noqa: E501 - the reports it shows, line for line
