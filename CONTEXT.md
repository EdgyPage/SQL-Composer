# The Toolbox: sqlglot Composer

A toolbox for writing Hive SQL in Python. Queries are composed from Python functions and a small
stack of the user's own scripts, emitted as a single Hive SQL string - sent to a query API that
accepts only strings - and traced back to the table columns they read.

## Language

### What ships to work

**Toolbox**:
The set of Python functions that compose Hive SQL - the only thing copied to work, as one
folder, sqlglot Composer's. Before 6.0 it came in two Editions, and was copied as two
folders, a shared core and an Edition's own.
_Avoid_: library, package, framework, SQL module, Edition, Composer core

**Toolbox version**:
The feature number of the Toolbox (`7.2`), raised only when a big feature lands, and written in
one place: the Toolbox folder's `version.txt`, which also lists each of its files, so the import
can tell one that differs from the download. SQL Builder's folder says the same version in a
`version.txt` of its own, for a copy of it alone. Two copies of the same Toolbox version are told
apart by when they were exported.
_Avoid_: release, build, hash

**Clean branch**:
The branch holding only the Toolbox (its Templates inside it), the pages in its docs folder
(the How-tos, the Example gallery, the Workflows overview and the Example projects page), the
Copilot files, and their README, change notes, license and requirements.txt, with the nightly
run, whose schedule GitHub runs only from the Clean branch, generated from the Dev branch and never
edited by hand.
_Avoid_: release branch, prod branch, copy branch

**Dev branch**:
The branch where all work happens: the Toolbox plus its tests, agents and tracker.
_Avoid_: develop, internal branch, testing branch

**Warehouse**:
Where Statements run at work: the tables, and the Hive that runs a Statement's Hive on them.
Each Toolbox user has one; the Example database stands in for it. The Toolbox reaches it only
through the user's two calls: `query`, which gives back rows as a DataFrame, and `execute`, which
gives back nothing. Both pass the Hive to the user's connection, which each notebook gives
the Project's warehouse.py with `connect(...)` before either is called, so each notebook, a
Scheduled run among them, picks the account it runs as. The user chooses which call sends each
Statement; the Toolbox never chooses for them.
_Avoid_: backend, engine, server, platform, send

**Dev Database**:
The database in the Warehouse where the user may create and write tables of their own: each
Saved table is built, written and compared there first.
_Avoid_: sandbox, scratch schema, my db

**Prod Database**:
The database others read the user's finished Saved tables from. A table reaches it only once
promoted from the Dev Database.
_Avoid_: live, production schema

**Database settings**:
What differs between the Dev Database and the Prod Database, kept as one set of values for
each, under the same names in both: the database's name, the folder its tables' files go
under, the account its connection runs as, and any value of the user's own. Carrying a table
or a Building block from dev to prod swaps one Database's settings for the other's, name by
name, so a value missing from one of them is refused. The file format of new Saved tables is the
exception: it may stand in one alone, as a table keeps its own format when it is promoted.
_Avoid_: config, environment, profile, Session settings (a Hive SET)

**Promotion**:
The user's choice to carry one or more Saved tables from the Dev Database to the Prod Database:
a prod copy of each table's code and of each Building block it uses, each prod copy reading the
prod copies of the others promoted with it and the Prod Database's settings. The dev table
stays the source: a change is made in dev and promoted again, never in the prod copy, so dev's
Building blocks may change freely while prod's change only when promoted. A table with a
Decision still open, or a Conversion's table whose compare failed or wasn't run, is promoted
all the same, named as such, since the choice is the user's.
_Avoid_: deploy, release, convert to prod, publish

### The user's own scripts

**Project**:
The user's folder at work holding the Toolbox and their own files in one fixed layout: an admin
folder, a tables folder with a folder for each Database and a file for each table, Building
blocks, and a folder for each Scheduled run. It records, in its admin folder, the Toolbox version
that last wrote it. In Python, `Project(".")` opens one, and its methods are the Project's own
actions, such as `project.check()`, which names what waits on the user.
_Avoid_: workspace, repo, codebase

**Scheduled run**:
A notebook in a Project that an outside scheduler runs top to bottom: it takes the values the
scheduler passes in, builds the Statements it names from the tables' files and its own cells,
with the writes of each Saved table they read, in Lineage order, and only then sends them,
giving back what each read returns. It runs what it names, in whichever Database that is; two
Scheduled runs may write the same table, and keeping them from stepping over each other is the
user's design. Within its own cell a Guard Hive runs past as written only warns. Since 8.13 its
Days cell lists its Run days, and its Loop cell builds and sends its Statements once for each.
_Avoid_: job, DAG, pipeline, schedule

**Run day**:
One day a Scheduled run's loop takes as today, one of the days its Days cell lists: while it
runs, `today()`, `today_in(...)` and each Run value built on them give that day, so a Statement
built on them writes that day's Partitions. A Run value that reads a table, such as its latest
Partition, gives the same on every Run day. A Run day that fails is printed and logged, and the
next one runs, so the notebook still ends as a success for the scheduler. It isn't a Partition,
though each Run day's write most often fills one. A long list of them loads a History table's
past days.
_Avoid_: batch date, as-of date, business date

**Run log**:
A Scheduled run's record of its Run days: `run_log.csv` beside its notebook, a line for each
Run day each run ran, with when the run started, the day, ok or failed, and a failed day's
error. `project.collate_run_logs()`, which `admin/run_logs.ipynb` runs, collates every run's
Run log into `admin/run_log.csv`, sorted. It is neither the Admin log, which records Project
actions, nor a table in the warehouse.
_Avoid_: job history, run table, audit log

**Parameter**:
A value an outside scheduler passes into a Scheduled run, one of the names in its parameters
cell, read by that name's type hint and checked before anything is built, so the run refuses a
value it can't read rather than run with it. A parameter may stand in for a Run value for that
run only, by the Run value's name; it is neither a Run value, a Script tag nor a Session
setting.
_Avoid_: argument, variable, input, setting

**Source table**:
A table the user reads and doesn't write. Its file, `tables/<database>/<table>.py`, such as
`tables/ops/jobs.py`, holds one `Table(...)`, which describes it: `onboarding.add_table` writes
it from what the Warehouse says of the table.
_Avoid_: input table, raw table, upstream table, Table reference

**Table's file**:
The one Python file that holds everything about one table, `tables/<database>/<table>.py`, which
other files import it from: `from tables.ops.jobs import jobs`. A Source table's holds its
description alone, its columns and their types, its Partitions and its Key; a Saved table's holds
that, its Decision lines and the logic that writes it. A Saved table's exported Hive, a `.hql`,
is beside it, to read, never to edit. A message of the Toolbox may still call the description
in it by its old name, a reference.
_Avoid_: Table reference, Table notebook, Table folder, table config, schema file, model

**Onboarding**:
Bringing a table into a Project, once: adding a Source table or a new Saved table, a Conversion
of Hive or of a Formula workbook, and comparing a converted table with its Original. Its calls
are in `sqlglot_composer.onboarding`, and `admin/onboarding.ipynb` has a cell for each. Nothing
that runs each day, a table's file or a Scheduled run, imports it.
_Avoid_: setup, import, ingestion, Workflow notebook

**SQL Builder**:
The controls a person draws one query with in a notebook, over sample rows from files or pasted,
and saves as Hive that `convert` takes: `SQLBuilder()`. It reads nothing from a warehouse. It
shows the rows and the SQL after each step, worked out by a Conversion's own code. It saves a
Formula workbook too, and opens one, such as one Copilot drafted, to change. It reads SQL
someone wrote back into steps, and checks them by it. Its folder, `sqlglot_composer/sql_builder/`,
also works copied out alone, for a person who shouldn't have the whole Toolbox.
_Avoid_: the builder page, designer, query editor, canvas, diagram tool

**Line**:
One run of steps in SQL Builder, with a name: it starts from a table or from another line, and a
Join or a Stack in it takes either. A drawing holds one or more, and saves one of them, the last
unless another is chosen. A line is a CTE of its name in the Hive, and a query of its name in the
Formula workbook.
_Avoid_: branch, track, chain, sub-drawing

**As written**:
A step of a drawing that holds a piece of someone's SQL no other step says, kept as they wrote
it, with why. SQL Builder draws one when it reads SQL; no button adds one.
_Avoid_: custom step, raw SQL, escape hatch, Unchecked statement (a Statement of the user's own)

**Inputs folder**:
The folder `inputs/` beside the notebook SQL Builder runs in, which holds a CSV of sample rows for
each table, named as the table is: `ops.job_runs.csv` is ops.job_runs. A name Hive can't take gives a
plain one: `Sales 2026.csv` is sales_2026.
_Avoid_: data folder, samples folder, uploads

**Outputs folder**:
The folder `outputs/` beside the notebook SQL Builder runs in, which it makes when it first saves:
the SQL as a `.hql` that `convert` takes, the same as a `.txt`, and the drawing as a Formula
workbook.
_Avoid_: exports, results folder, downloads

**Workbench**:
The notebook the user works on any table from, `admin/workbench.ipynb`: they name a table, and
see its Hive, its rows and its Lineage, write it and export it. One serves every table, and it
holds no logic: that is in each table's file.
_Avoid_: Table notebook, console, dashboard, scratch notebook

**Project action**:
A one-time change to a Project's files, each a call the user makes: starting a Project, adding,
converting, promoting, changing or removing a table, making or removing a Building block, making
a Scheduled run, carrying a column down several tables, or upgrading the Project. Each is a line
of the Admin log. One that would write over the user's file stops first, and asks for an answer
file by file, in `OVERWRITE`. Removing archives in admin/removed/, never deletes, and refuses a
table something else imports. One that refuses writes nothing, putting back each file it wrote
before it stopped. Only two reach the Warehouse to change it, through the user's `execute`: a
table's `change(...)` and the run of a column change. The user makes only the Project's folder
and the copy of the Toolbox in it; a Project action makes every other file, for the user to fill
in.
_Avoid_: admin statement, migration, setup step

**Workflow**:
The steps that take a Project from what the user has to one end goal, such as converting scripts
or promoting tables. Each is one Project action, called in a notebook: it writes or changes the
Project's files and prints what is left to the user, most often a Decision line to answer.
`project.check()` lists whatever still waits, from any of them.
_Avoid_: wizard, menu, pipeline, recipe, playbook, Workflow notebook

**Decision**:
One thing about one table that only the user decides: whether it is a Rebuilt table or a History
table, how a History table's write adds its rows, a column type the Toolbox could only guess,
the value a Script tag stands for, the name of a column the table's Hive gives no name (which
Hive calls `_c0`, `_c1` and so on, by the column's place in the SELECT), a piece of Hive kept as
it was, to read and approve, and, from a Formula workbook, the name proposed for a table, the
warehouse table proposed for cells it reads, and each Pivot filter. The user answers each on its
Decision line. A Script tag's answer may be a Run value's function, called each time the table is
written. The files say whether a Decision is made: nothing is ticked by hand.
_Avoid_: box, checklist item, TODO

**Decision line**:
A line of a table's file that holds one Decision, a name in capital letters and its answer, such
as `KIND = "history"`, or `COLUMN_1_NAME = None` while it waits. The user types the answer over
the `None`, and `project.write_decision(...)` types in a fixed value, such as `"history"`, not a
Run value's function. It is the only kind of line of the user's own file a Project action
rewrites, but for a column that `change(...)` or a column change adds, renames or retypes.
_Avoid_: setting, config line, flag, decisions cell

**Upgrade**:
A Project action that carries a Project's files from the Toolbox version that last wrote them
to the one copied in, one version at a time. It makes the changes that need no judgement,
archiving each file first, and marks every one it leaves for the user with an
`# UPGRADE` comment at the line and a box on a checklist. A Scheduled run gets the box alone, and
runs as it was. It never changes the warehouse. Every Toolbox version ships the step from the
one before. A Project before 8.10 is brought to 8.10 with
that Toolbox first.
_Avoid_: migration, port, conversion, update script

**Conversion**:
A Project action that reads Hive someone else wrote, one query or one or more scripts, or a
Formula workbook, and writes the user's own code for it. Each table the scripts write becomes a
Saved table in the user's Dev Database, named <table>_<its database> unless the user renames it,
and what reads it after its write reads that copy; a Staging table may instead be folded into
the tables that read it, and a temporary or dropped table that nothing reads becomes none. A query alone, and a script's Final query, each become a Saved table
too: named as the user names the Conversion, or, with several scripts, for its script's file.
Each final of a Formula workbook, a result nothing else in the workbook reads, counts as a query
alone: a Saved table named for its Table or its PivotTable.
Each gets its table's file, whose Statement gives the same rows, with a Decision line for each
thing only the user can decide, and beside it the Hive it was made from.
What no Toolbox function writes yet is left as Unchecked pieces, and each risk the
original took is marked `# CONVERSION:` for the user to check. A table the scripts write, then
read, then write again gives each reader the rows it saw; a write after the last read is part of
the table's own write, or, where the table is kept for the next run, is noted as the state that
run reads. Scripts that read each other's tables are converted
together, in one call, ordered by what reads what.
_Avoid_: migration, port, translation, import, upgrade, batch

**Original**:
The table a converted script writes, in the warehouse already, which its Saved table copies, and
which the Saved table is compared with. A query alone has none: the query itself, kept beside
the table's file as `<table>.original.hql`, is run in its place.
_Avoid_: old table

**Final query**:
A script's last query, after the statements that write the tables it reads, which no statement
of the script writes anywhere: what reads the script's result stores its rows outside the
script, often adding each run's rows to a table that grows with time. A Conversion makes it a
Saved table named for its script, unless the user leaves it out.
_Avoid_: final select, trailing select, result query, final (a Formula workbook's word)

**Convertible Hive**:
Hive written to be converted: a Conversion takes it without a guess. Every column it outputs,
in each Staging table and in the final SELECT, has a name of its own, and a write selects its
table's columns in their order. Copilot writes Convertible Hive unless the user asks for
"plain Hive", and a Metric request asks the user's chatbot for it.
_Avoid_: composer Hive, Toolbox-ready Hive

**Script tag**:
A `<PARM="NAME"/>` in Hive someone else wrote, NAME being whatever variable name that program
used, such as `<PARM="PERIOD_END"/>`, which it filled in before Hive read it. It stands for something in one table's
statements only: the same tag may stand for a different value in another table. A Conversion
reads past each, where a value goes, and leaves it as a Decision of the table it ends up in;
the Hive text the user answers stands in its place, and answering again changes it.
_Avoid_: parameter (a Scheduled run's), PARM, variable, placeholder

**Run value**:
The value a Python function gives each time a Statement is built, any function, the
user's own or a library's, filled in where a value goes or where a Script tag stood, such as
the latest Partition the warehouse holds. The Toolbox writes it into the Hive as plain text,
so the Hive it sends, and the Hive a dry run shows, hold the value itself, and the
Statement's lineage traces each one standing as a value: the function, what it was given, the
value it gave, and each table the Toolbox read for it while it ran.
_Avoid_: parameter (a Scheduled run's), variable, runtime param, Hive variable

**Hivevar**:
A `${hivevar:NAME}` in the Hive, which the warehouse fills in each time the Hive runs, from
a value given at that moment. It's how a Script tag's place is left for whatever runs the
Hive to fill in, where a Run value's is filled in as the Statement is built: the Script tag
stays as it is, and a Hivevar is one answer it can be given,
`hivevar("PERIOD_END", default=...)`, standing in quotes where its value does. When the
Toolbox runs the Hive, it sends the value as `SET hivevar:NAME=value` before each write
holding it: the default, Hive text or a Run value's function, unless a Scheduled run gives
another by its NAME. An export writes the default into a `.hivevars` file beside the `.hql`
instead, since Hive lets a SET in a script beat a value given on the command line: a
scheduler passes it when it runs the `.hql`'s write, never its create(). A Scheduled run sends
its own.
_Avoid_: placeholder, runtime param

**Reference sheet**:
One table listing every column of every table in the Project, with its type, its aliases and what
it holds, to read and search outside Python: `tables/reference_sheet.csv`.
_Avoid_: data dictionary, catalog, master sheet

**Alias**:
A name the user gives by hand, in a table's file, to one of its table's columns or to a
condition on that table alone, so Statements can say it shorter or plainer.
_Avoid_: nickname, shortcut, synonym

**Level**:
One of three tiers of the user's own scripts, each importing only from lower Levels and from the
Toolbox. In a Project, each Source table's file and the warehouse calls are Level 0, the Building
blocks Level 1, and each Saved table's file Level 2. A Saved table's file may import another
Saved table's, to read the table, as long as no two read each other in a loop. A Scheduled run,
which runs the Statements of many tables in order, sits above the three.
_Avoid_: layer, tier, stage

**Database**:
A named group of tables in the warehouse, the first part of a table's name (`ops` in
`ops.jobs`). In a Project, each Database whose tables it holds is a folder of `tables/`, such as
`tables/ops/`, with a file for each table.
_Avoid_: schema, namespace

**Key**:
The columns whose values name exactly one row of a table: the table's primary key, declared in
its file as `key=[...]`. Not every table has one, and nothing is checked against a Key a table
doesn't have. The warehouse never checks it; the Toolbox does, before writing a Saved table
that has one and when joining, and Lineage shows where an output keeps or loses it. A Derived
table's Key is worked out from how its Statement makes its rows, and so a Conversion
proposes a Saved table's Key, the one its query makes, which the user may change and its
compare checks on the dev copy. `check_key(...)` and
`check_table_reference(...)` give back a `Verdict`, the name a type hint uses; its `ok` says
whether the check found nothing wrong.
_Avoid_: unique key, id, partition key

**Building block**:
A Level 1 piece of the user's own code reused across tables: most often a piece of a Statement
- a filter, a join or a sub-query - and sometimes what a Statement needs beside it, such as the
function a Python step names or a named set of Session settings. In a Project, each is a file
of its own in the building_blocks folder, named as it is, which a Project action makes from a
Template.
_Avoid_: fragment, component, snippet, helper

**Statement**:
A Level 2 query, assembled from tables and Building blocks, or written by the Toolbox
for one of the user's Saved tables, that becomes one Hive SQL string. A Session setting's `SET`
lines and an Unchecked statement aren't Statements, but are run, shown and listed in a pipeline
the same way. In Python it is a `Statement`, what `statement(...)` gives back, and the name a
type hint uses (`-> Statement`).
_Avoid_: report, case, output script

### Writing a Statement

**Clause function**:
A Toolbox function named after one SQL clause - `SELECT`, `FROM`, `WHERE`, `GROUP_BY` - and
written in SQL order. A Statement is made of them, given in that order. Each gives back a
`Clause`, the name a type hint uses.
_Avoid_: builder (SQL Builder is what a table is drawn in), chain, method

**Column**:
One column of a table, as an attribute of the table (`job_runs.status`), or a calculation
made from columns, as `job_runs.duration_mins / 60` and `sum_of(...)` give back. `Column` is the
name a type hint uses. `AS(...)` gives back a `Named`: a column with the name it gets in the
result. `descending(...)` gives back an `Ordering`: a column to sort by from largest to smallest.
_Avoid_: field

**Condition**:
A test on rows, for `WHERE`, `HAVING` or `ON=`, as `equals(...)` and the other condition
functions give back, and `all_of(...)` and `any_of(...)` combine. `Condition` is the name a type
hint uses.
_Avoid_: predicate, criterion

**Guard**:
A check the Toolbox runs while a Statement is composed, which refuses a Statement that would
silently give a wrong result, unless the call that made the mistake carries the Guard's opt-out.
In a Scheduled run's own cell, one Hive runs past as written warns instead, as a Warning does.
Guards protect the answer.
Load limits protect the cluster, and are not Guards.
_Avoid_: guardrail, check, validation, rule

**Warning**:
A check the Toolbox runs while a Statement is composed, which lets the Statement through but says
at the offending call why a number may come out wrong, unless that call carries the Warning's
opt-out. Used where the risky Statement is often the one the user meant, such as a join off the
joined table's key.
_Avoid_: soft guard, lint, notice, advisory

**Derived table**:
A Statement given a name so another Statement can read from it, with its output columns checked
like any table's. It lives only inside the Statement that reads it, and is never stored.
In Python, `derived(...)` gives back a `Table`, read like any other, so a Building block that
gives one back says `-> Table`.
_Avoid_: view, temp table, CTE (the CTE is how it lands in the string, not what it is)

**Staging table**:
A table a long script writes with a CREATE TABLE ... AS SELECT only so a statement after it can
read it, as a temporary table, or one the script DROPs later. A Conversion
folds one, its query a Derived table in each table that reads it, or keeps it a Saved table of
its own, as the user chooses: folded is proposed for a temporary or DROPped one. A view a
statement after it reads is offered for folding the same way, as is a table one INSERT fills
and the script fills again for the next run, folded into the Newest-version write its new rows
came through. Where a script fills a table again between two queries that read it, a Conversion
folds the rows the first query read into that query.
_Avoid_: temp table, scratch table, intermediate table

**Window**:
The rows a calculation looks across for each row of a Statement: the rows of that row's group,
in an order, and sometimes only those near it, such as the six before it. A calculation over a
Window gives each row a value of its own and keeps every row, as a running total, a rank or the
value of the row before does. Its groups are SQL's PARTITION BY, which has nothing to do with a
Partition. In Python, `window(...)` gives back a `Window`, the name a type hint uses.
_Avoid_: frame, OVER clause (OVER is how it lands in the string), analytic function

**Stack**:
A Statement made of other whole Statements, whose rows it puts together one Statement after
another, their columns matched by name: every row of each (`UNION_ALL`), each different row
once (`UNION`), only the rows found in all of them (`INTERSECT`), or the first one's rows found
in none of the others (`EXCEPT`).
_Avoid_: union (the Hive word for one kind), set operation, combined query, append

**Subtotal row**:
A row a Statement's grouping adds to its groups' rows, totalling the rows of several groups,
such as one per team over all its jobs, or the grand total, one over every row. The columns it
totals over are empty in it, as a real row's may be too, so the Toolbox can say which rows are
subtotal rows. In Python, `rollup(...)`, `cube(...)` and `grouping_sets(...)` give back
`Subtotals`, which go in GROUP_BY to ask for these rows: the name a type hint uses. It is not
Excel's **Total Row**, which a Saved table never holds.
_Avoid_: total row (for this row; Excel's own is the Total Row), rollup row, summary row

**Total Row**:
Excel's row of totals under a Table, turned on in Table Design and filled in from a list in
each column's last cell. A Formula workbook totals a Table with it, never with a row of data
typed in; Copilot writes it as a query of its own, one row, never as a Subtotal row in the
Table's query, since a Saved table refuses one.
_Avoid_: totals row, summary row

**Pivot filter**:
What a PivotTable leaves out, as the workbook was last saved: its Report filter, the items
hidden on a Row or Column field, a slicer's selection, a Timeline's dates, or a value filter
such as Top 10. It is converted as the condition it is, its values written in. Keeping it is a
Decision of the table it ends up in, whose other answers keep every slice instead: the filtered
column becomes part of what one row is, each value is written as its own batch, or each value
gets a table of its own, as many tables as the filter has values. A value filter, such as Top
10, keeps items by their rank among the rest, which changes as the rows do, so it has no fixed
value to write a batch or a table for: it is kept, or folded to keep every item. A table per
value needs the values the PivotTable's cache held, so for a script's Hive alone, which holds
no cache, that answer waits until the script is converted beside its workbook.
_Avoid_: slicer filter, page filter, applied filter, sliced view

**Saved table**:
A real table in the warehouse that the user's own Statements write, which other Statements then
read like any other table. Its file, `tables/<database>/<table>.py`, holds one
`SavedTable(...)`, its Decision lines and its logic, and its methods do the work:
`preview(query)`, `create(execute)`, `write(execute)`, `promote()` and the rest. It is what
Hive calls an external table: its files are in a folder of its own in the warehouse, which its
`SavedTable(...)` names, with how they are stored, as ORC or PARQUET. Hive's other kind, a
managed table, keeps its files where the warehouse chooses: create_table made those before 5.0,
and admin.move_to_own_folder moves one to a folder of its own.
_Avoid_: materialized view, cache, temp table, output table

**Rebuilt table**:
A Saved table each write replaces whole, so its first write leaves it complete. Which kind a
table is, Rebuilt or History, is one of its Decisions. What its query computes doesn't decide
it: a summary rebuilt every run is a Rebuilt table.
_Avoid_: aggregate table, full refresh

**History table**:
A Saved table each write adds rows to, or replaces some of, such as one Partition for the run's
date, keeping the rest: what reads it expects its past rows to be there. A new copy holds only
what its writes have added since, so its past days are loaded once, by a Scheduled run given
every past day in its Days cell. A daily summary that keeps every day's Partition is a History
table. How each write adds its rows is one of its Decisions: it appends them, replaces the
Partitions they land in, or is a New-rows write or a Newest-version write.
_Avoid_: historical table, incremental table, aggregate table

**New-rows write**:
A History table's write that adds only the rows the table doesn't hold yet, row for row: a row
identical to one it holds, NULLs matching NULLs, is left out, and so is a second copy within
one write. A row with the same Key but other values is a new row. Its Hive matches a partition
column with one plain =, and each other column with two, so a NULL matches a NULL, as Hive
3.1 skips no Partition for a join with <=>; a row whose partition column is NULL matches
nothing, so each write adds it again. With a Partition named, it reads only that Partition
of the table; filled from its rows, Hive can read only the Partitions they land in, by its
dynamic partition pruning, unless it makes the join a map join, which it does when the rows
held are few enough to keep in memory: those few are then read whole. The Plan shows the
pruning as a Dynamic Partitioning Event Operator on the partition column. A table with no
Partition it reads whole. Proposed for a Final query's table, as
what stores a Final query's rows outside its script most often does.
_Avoid_: merge (Hive's MERGE is another statement), dedupe, upsert, distinct append

**Newest-version write**:
A History table's write that keeps, for each Key, only the row with the highest Version
column: a new row replaces the row it holds for that Key in the same Partition when its
version is higher or the same, and is left out when lower. It reads and replaces only the
Partitions its new rows land in, so where a row's newer version, the same Key but for its
partition columns, lands in another Partition, its older row stays where it was too. What a script did with a staging table and a snapshot view
it does in one write, the table itself holding the state the next write reads.
_Avoid_: upsert, merge, SCD, snapshot table

**Version column**:
The column of a History table whose higher value marks a newer version of a row with the same
Key, such as version_n, read by its Newest-version write. Which column it is, is one of the
table's Decisions.
_Avoid_: tracking column, sequence column

**Self-read**:
A table's write reading the table's own rows, such as a History table's write keeping the
rows a newer one doesn't replace. It reads the rows held before this write, so the table
never waits on itself and a Self-read is never a loop, however its Statement reads them.
_Avoid_: circular reference, cycle, recursive table

**Unchecked statement**:
Hive text the user writes by hand and runs through the Toolbox, as a Statement is run, when no
Clause function covers it yet. No Guard, Warning or Load limit looks inside it; text that drops,
alters or truncates a table only gets a note naming the admin function that does the job, where
one does. Lineage
shows it as one opaque step. Each one marks something the Toolbox should learn to write. In
Python, `unchecked_hive(...)` gives back an `UncheckedStatement`, the name a type hint uses.
Its smaller kin, the Unchecked expression and the Unchecked derived table, sit inside a
Statement.
_Avoid_: raw SQL, passthrough, custom query

**Unchecked expression**:
Hive text the user, or a Conversion, writes in place of one Column or Condition that no Toolbox
function writes yet, inside an otherwise checked Statement. The Toolbox reads which columns it
names, each written as a `{name}` placeholder and passed as the Column itself, so Lineage
traces it, but no Guard looks inside it. A Hive variable in it, such as `${hivevar:day}`, is
Hive, kept as written, never a placeholder. In Python, `unchecked_column(...)` and
`unchecked_condition(...)` give one back.
_Avoid_: raw expression, SQL snippet, passthrough

**Unchecked condition**:
An Unchecked expression that stands in place of one Condition: hand-written Hive that is true
or false for each row, used in WHERE, HAVING or ON= as a Condition is. In Python,
`unchecked_condition(...)` gives one back, a `Condition`.
_Avoid_: raw condition, raw filter, custom WHERE

**Unchecked derived table**:
A Derived table whose Statement is Hive text kept as written, with its output columns
declared, for a piece no Clause function writes yet. It is read like any Derived table and
shown as one opaque box in Lineage. It has no Key the Toolbox can see unless its `key=[...]`
names one, which the Toolbox takes on trust. In Python, `unchecked_derived(...)` gives back a
`Table`.
_Avoid_: raw CTE, unchecked view

**Python step**:
A change the user makes to data in Python, outside any Statement, and saves to a table
themselves, declared to the Toolbox with the columns it read and the table it wrote. Lineage
shows it as one opaque step naming the function that made the change and where it lives.
Elsewhere the Toolbox never moves its data, but a Scheduled run writes the table of one given
the SELECT its function takes: its rows pulled through `query`, saved through `execute`. In
Python, `python_step(...)` gives back a `PythonStep`, the name a type hint uses.
_Avoid_: transform, pandas step, UDF

**Admin statement**:
A Statement from the Toolbox's admin module that changes a Saved table's definition or deletes its
data, such as dropping a table or some of its Partitions, adding columns, renaming a column or
changing its type, setting its properties or its location, adding Partitions or moving
it to a folder of its own. It runs like any Statement, shows what it will change and what can't
be undone before its Hive, and is refused for any table that isn't one of the user's Saved
tables, the refusal naming `unchecked_hive` as the way to send the change anyway. Renaming a
column or changing its type writes the column's line in the table's file too, in a Project. A
table's own `change(...)` makes, shows and sends the everyday ones. The admin module is imported
by name, apart from the everyday names.
_Avoid_: one-time action, migration, maintenance

**Admin log**:
A Project's record of what was done, `admin/log.csv`: a line for each Project action and for each
Statement sent, with when, the table and what was done or sent. Newest last; the Toolbox only
ever adds to it. It is not a Run log, which is a Scheduled run's own record of its days.
_Avoid_: audit trail, history, sent log

### Reading and loading

**Lineage**:
The record of which table columns feed each output column of a Statement. It is a
Statement's, column by column: the drawing of a whole Project's tables is its **Project
lineage**.
_Avoid_: provenance, trace, data flow

**Project lineage**:
The drawing of every Saved table of a Project, the tables each one's write reads, and the
Scheduled runs that write it, a table more than one run writes marked and a loop among them
drawn red: table by table, with no columns. Written by hand, by
`lineage.export_project_lineage(project.root)` into `admin/lineage/`, never by a Scheduled run
(2026-11-09).
_Avoid_: dependency graph, DAG, data map

**Effective logic**:
What a column of a Saved table or of a Scheduled run's SELECT really holds: its own logic and
the rows that count for it, with each Saved table's column it reads replaced by that column's
Effective logic, all the way down to the tables the Project doesn't write. Its own Statement
may stay the same while its Effective logic changes, when something it reads changes. A Run
value counts as its function and what it was given, never the value it gave, and an Unchecked
statement, Unchecked derived table or Python step counts as a whole (2026-11-17).
_Avoid_: full lineage, resolved logic, deep lineage

**Lineage state**:
The Project's record of each column's own logic and Effective logic, each Source table's
columns and types among them, to which a row is added each time one changes, saying when, at
which commit and from which call. Recorded by the Project actions that change a table's
file, a table's `export()`, an Upgrade, or by hand, never by a Scheduled
run, and never reaching the warehouse. It is a record, not a drawing: neither a Statement's
Lineage nor the Project lineage (2026-11-17).
_Avoid_: snapshot, lineage table, lineage history

**Lineage difference**:
What changed in the Lineage state between two points, by table and column: each Own change and
Inherited change, with the chain from each inherited one down to the change it comes from,
and when each changed table was next written. A change only the Toolbox's new way of writing
Hive made, recorded by an Upgrade, is shown apart, never as an Own change (2026-11-17).
_Avoid_: diff, diff file, changelog

**Own change**:
A change to a column's own logic, or the rows that count for it, in its own Statement, or to a
Source table's column: added, removed or retyped. A change to a Building block the
Statement uses is an Own change of each column it changes, named as coming from that block.
_Avoid_: direct change

**Inherited change**:
A change to a column's Effective logic while its own logic stayed the same, because a column
it reads, at some table up the chain, had an Own change.
_Avoid_: induced change, indirect change, side effect

**Partition**:
A slice of a table: the rows that share one value of each column the table is partitioned by.
Each table has its own partition columns, of any kind - a date, a region, a load - or none, and
a Statement should constrain them rather than read the table whole.
_Avoid_: shard, segment, Date partition

**Bucket**:
One of a fixed number of files a table's rows are spread into by hashing some of its columns,
which makes joins and lookups on those columns cheaper. Unlike a Partition, a Statement never
bounds it.
_Avoid_: shard, chunk, cluster

**Statistics**:
What the warehouse has counted about a table's Partitions and their columns - how many rows and
bytes, how many different values - from which it picks how to join the table. Counting them
changes no row, and they can be counted again at any time.
_Avoid_: stats, metadata, metrics

**Plan**:
How Hive will run a Statement - which tables it reads, with which filters, and how it joins
them - shown without running it.
_Avoid_: query plan, execution plan, explain output

**Map join**:
A join in which the warehouse copies a small table whole to every worker, so the big table's
rows are matched where they are, without first being sorted and sent across the cluster. Hive
chooses one by itself from the tables' sizes and statistics; `broadcast=True` asks for one.
_Avoid_: replicated join, small-table join

**Session setting**:
A Hive `SET` the user sends before a Statement, which holds for the rest of the session. A named
set of them can be kept and sent again in one step. In Python, `hive_settings(...)` gives back
`SessionSettings`, the name a type hint uses.
_Avoid_: config, option, parameter (a Scheduled run's)

**Load limit**:
A check that refuses a Statement that would read or return more than the cluster or the notebook
can take, unless the call that reads or returns too much carries the limit's opt-out.
_Avoid_: guard, quota, throttle, safety check

### Learning the Toolbox

**Example database**:
A small set of made-up tables, each described as a Project's are, and a query and execute over
them, on which Worked examples run and each Guard and Warning is shown catching a wrong number.
It is the Dev branch's alone, beside the Toolbox and never in it (Toolbox 8.7): the Toolbox
holds nothing runnable for examples, so on the Clean branch the Example database is read as
pages, each example showing what it gave, never run. A docstring's example names its tables,
`query` and `execute` alone, in the place of the user's own.
_Avoid_: fixture, sample data, demo database, test tables

**Worked example**:
A Statement written for the Example database's tables, or for a Saved table made from them, shown
with the Python that builds it and the Hive it emits. It sits either in a Toolbox function's docstring or on its own.
_Avoid_: case, sample, recipe, demo

**Example project**:
A Project made for the Example database's tables, as the user makes their own - a file for
each table, Building blocks and Scheduled runs, filled in - to read and copy
from. Where a Worked example shows one Statement and its Hive, an Example project shows the files
around many; a Template is the empty shape to fill in. Its notebooks connect to the Example
database, so it runs on the Dev branch alone, and the Clean branch reads it as pages (Toolbox
8.7).
_Avoid_: sample project, demo, template, starter kit

**Template**:
The shape of one of the user's own scripts, with its specifics left out - the tables, columns,
values and names - each marked as a placeholder, to copy into a project and fill in; a Template
with a placeholder left in doesn't run. Where an Example project shows scripts filled in for the
Example database, a Template is the empty shape of such a script, or of one a project keeps
beside them, such as a Scheduled run's notebook. The Toolbox ships its Templates inside it, and a
Project keeps its own copies in its admin folder, to edit and add to.
_Avoid_: skeleton, boilerplate, stub, scaffold, example

**Copilot files**:
Plain-text files a user loads into Microsoft Copilot before asking it for Toolbox code: one for
each objective, such as building a Statement or converting Hive, each small enough for Copilot
to take whole, and one that says which to load. They teach Copilot the Toolbox's names and
how a Statement is built, so it writes code the user would otherwise write by hand.
_Avoid_: prompt pack, system prompt, cheat sheet

**Metric request**:
Text a user writes, with Copilot's questions (Copilot file 19), that says exactly what each
new column of a metric should hold, built on the user's Column definitions, in a section per
column, each column asked for on its own: its name and one plain sentence, its formula in plain
maths, each quantity in it by its table and column, one row per what, the days counted, what is
left out, the edge cases, how to check it in words, and the questions still open, each Gap
among them with its fix. It is not SQL and works out no numbers: it is given to a chatbot that
knows the databases, which defines the columns from it.
_Avoid_: spec, prompt, requirements doc

**Column definitions**:
The list of a user's tables' columns and what each holds, pasted from their data dictionary,
which a Metric request is built on. Often messy: some vague, some blank, a unit unstated.
_Avoid_: schema, data dictionary (the definitions are what the user pastes from it)

**Gap**:
What a Metric request's metric needs that no Column definition gives, such as a time of day no
table keeps, or a column whose definition is too vague to decide. The request names it under
"Missing data:" with a "Fix:", what to ask or add, and never puts another quantity in its place
unasked.
_Avoid_: missing field, unknown

**False premise**:
What a user says as fact about their data that their own Column definitions or Sample rows
refute, such as "a NULL status is a crash" where the definitions say NULL means still running.
Copilot names what refutes it, pushing back while it asks or in the request, and the request
builds on what the data holds. If the user keeps their reading, the request builds on that.
_Avoid_: wrong assumption, user error

**Quantity**:
A number a Metric request's formula uses, such as "failed runs", said so exactly that a chatbot
can't read it two ways: which rows count, by which column's values, and what is left out.
_Avoid_: measure, field, variable

**Grain**:
What one row of a new column's result is, and which rows there are, as a Metric request says
it: "one row per job with a finished run", "one row per team per day".
_Avoid_: level, granularity, key (a Key is a table's)

**Sample rows**:
Rows a user pastes into a Copilot chat, from a table or a spreadsheet, which show Copilot the
columns and values there are; a Metric request names some of them in how to check it, and
works out nothing on them.
_Avoid_: sample data, test data, dataset

**Formula workbook**:
An Excel workbook laid out so its formulas can be read as SQL: a sample of raw data in Excel
Tables, each calculation in a Table's formulas, a Power Query step or a PivotTable, in any mix,
and fixed values in a Table of their own. What reads what decides each piece's part, so which
of them a calculation uses doesn't matter. A Table's typed columns stand for the database table it samples; which Tables
are final is read from what reads what, never declared; and the Tables keep whatever names they
have. A person moves a presentation workbook's
data and formulas into one, so Copilot can turn it into Hive without anyone explaining the
workbook. A final Table, one no other Table reads, is a table the person wants to keep: its
Hive becomes a new Saved table.
_Avoid_: state table, Excel template, mapping sheet, custom table view

**Example gallery**:
The searchable page holding every Worked example, generated from them, which ships in the
download's docs folder.
_Avoid_: cookbook, docs site, examples page

**README**:
The page the Clean branch opens on: a tutorial of numbered steps, from installing the Toolbox
to a project of the user's own, each pointing to the How-tos that walk through it. A How-to is never called a
tutorial; what changed in each version is in the change notes, never in the README.
_Avoid_: manual, guide, docs

**How-to**:
A walkthrough of one job from start to finish, as one notebook: its goal, when you'd use it, its
steps, how to check it worked, the mistakes people make first, and what to read next. Its steps
run on the Example database; what works only at work, such as your own query and execute, is
shown and not run. There are Getting started how-tos and Intermediate how-tos, on a page in the
download's docs folder beside the Example gallery.
_Avoid_: tutorial, guide, lesson, recipe

**Workflows overview**:
The page in the download's docs folder that shows every Workflow, and SQL Builder, as one
drawing: which leads into which, the call that does each, its steps in a few words, and the
places people trip.
Each Workflow's full walkthrough is its How-to.
_Avoid_: workflow map, flowchart, dashboard

**Example projects page**:
The page in the download's docs folder that shows each Example project as it ran on the Dev
branch: its folders, each notebook's cells with what they printed, and its lineage pages.
_Avoid_: project gallery, sample projects page

**Excel path**:
The way from a Formula workbook to Saved tables: a person fills one in, Copilot drafts
one, or they draw it in SQL Builder, and a Conversion reads the workbook itself, or Hive
Copilot wrote from it, and makes the result the user's own code.
_Avoid_: Excel workflow, spreadsheet import

**Workbook check**:
A Conversion's check of a Formula workbook's Hive, whoever wrote it: each final's rows worked out
from the workbook's own Tables, on this computer, and compared with the values Excel last stored.
It never reads the warehouse, whose rows have moved on from the workbook's. A difference is
listed, cell by cell, and stops nothing.
_Avoid_: offline check, sample test, workbook test
