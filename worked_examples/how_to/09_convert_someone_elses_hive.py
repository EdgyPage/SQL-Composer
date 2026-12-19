"""Convert someone else's Hive

For: Getting started

## Goal

Turn scripts of Hive someone else wrote, with their temporary tables, their FROMs with several
INSERTs, their incremental INSERTs and their Script tags, into your own code. Hive is the SQL
your warehouse runs. You end with a Saved table, a real table your own Statements write, in your
Dev Database for each table the scripts write; your Dev Database is the database where you may
create and write tables of your own. Each Saved table's notebook builds the same query from the
Toolbox's functions, is compared with the table it copies, its original, and is then promoted to
your Prod Database, the database others read your finished tables from. That is a Conversion,
and the convert Workflow, an ordered list of steps in a notebook of its own, takes you through
it, step by step. What no Toolbox function writes yet stays Hive, at the smallest size it can,
so you get the rest converted rather than none of it.

## When you'd use it

- If you inherit Hive that works but that you can't maintain, such as a nightly job another
  team wrote or a folder of scripts that has grown for years, convert it as the steps below
  do. Converted, the Guards check it, Lineage traces it, and you change it in one place, dev,
  before promoting it.
- If one script writes a table another reads, convert both in one batch, as step 3 does.
- If a Script tag stands for a day that changes each run, such as the latest day a table
  holds, answer it with a Run value, the value a function of yours gives at each write, as
  step 8 does.
- If a History table, which each write adds to, has years of rows you don't need, limit its
  Seed, the one copy of the original's past rows before its first write, as step 6 does.
  [Load a History table's past days](#load_a_history_tables_past_days) shows the Seed of a
  table with no original.
- If several tables share an answer, such as accepting each one's proposed Key, give it once
  under "all_tables", as step 6 does.
- If the scripts are simple and read none of each other's tables, convert each as a batch of
  its own, as One batch per script, below, says.
- If a long script ends in a SELECT whose rows something else stores, its Final query, keep
  it, leave it out or name the table it is stored in, as A long script ending in a Final
  query, below, says.
- If a script keeps the newest version of each row, with a staging table and a view filled
  again for the next run, convert it as it is, as A script that keeps the newest version of
  each row, below, does: nothing in it is a loop.
- If a column of the Hive has no name of its own, such as SUM(...) with no AS, answer its name
  under "columns", as A column with no name, below, shows.
- If you run convert again on a batch and it stops, answer each file it lists in OVERWRITE,
  as Converting a batch again, below, does.
- If you give up a batch, archive it with what it made, as Giving up a batch, below, does,
  so `project.check()` names none of it.
- If your Database settings aren't filled in yet, do
  [Set your Database settings](#set_your_database_settings) first: each table is placed under
  DEV's "location_root", so its folder is no Decision.
- If you have no Project yet, do [Start a Project](#start_a_project) first.
- If you have not yet written a Saved table of your own, read [Save a table](#save_a_table)
  first.

## Steps

### 1. Start from the Project the story leaves

Goal: a Project to convert into. A Project is your folder of scripts at work, in the Toolbox's
fixed layout. Work in your own Project. This page uses a copy of the Starter Example project,
which the download's Example projects page shows file by file, made in the folder the page runs
in by `example_project("starter")`, a line you leave out in your own Project. It is much like
the one the how-tos before this one build, and its Dev Database, DEV's "database" in
admin/databases.py, is mart (yours is any database you own, such as mart_dev). Fill in DEV's
"location_root", the folder its tables' files go under, as
[Set your Database settings](#set_your_database_settings) shows; this page stands in for your
edit:

>>> from pathlib import Path
>>> example_project("starter")
>>> from sqlglot_composer import project, run_execute, hive_settings, show_hive
>>> from warehouse import connect, query, execute
>>> connect(conn)
>>> databases = Path("admin/databases.py")
>>> _ = databases.write_text(databases.read_text(encoding="utf-8").replace(
...     '"<DEV_LOCATION_ROOT>"', '"/data/dev"'), encoding="utf-8")

Done when `connect(conn)` runs without an error. Then step 2.

### 2. Save the scripts

Goal: the scripts where the convert Workflow reads them. Save each script as it is, a .hql
file beside the convert Workflow's notebook, in admin/workflows/convert/. Each is read where it
is, never copied; a script kept somewhere else is named in FILES by its path, such as
"C:/work/daily.hql". Here the ops team's
two: the nightly one keeps the day's failed runs in a temporary table, then counts the day's
alerts two ways from one FROM; the weekly one adds each failed job to a history the job reads
itself. The nightly one holds a Script tag, `<PARM="RUN_DAY"/>`: the scheduler that runs the
script puts the day in its place before Hive reads it. Its author tagged only that one day; the
others are typed in, and the converted code keeps them as they are:

The file `admin/workflows/convert/daily.hql`, after you save it:

    SET hive.exec.parallel=true;
    DROP TABLE IF EXISTS ops_reports.failed_runs;
    CREATE TEMPORARY TABLE ops_reports.failed_runs AS
    SELECT r.run_id, r.job_id, r.dt
    FROM ops.job_runs r
    WHERE r.dt = '2026-09-24' AND r.status = 'FAILED';
    FROM ops.run_alerts a
    INSERT OVERWRITE TABLE ops_reports.alerts_by_severity PARTITION (dt='2026-09-24')
      SELECT a.severity, COUNT(*) AS alerts WHERE a.dt = <PARM="RUN_DAY"/> GROUP BY a.severity
    INSERT OVERWRITE TABLE ops_reports.alerted_runs PARTITION (dt='2026-09-24')
      SELECT a.run_id, COUNT(*) AS alerts WHERE a.dt = '2026-09-24' GROUP BY a.run_id;

The file `admin/workflows/convert/weekly.hql`, after you save it:

    CREATE TABLE IF NOT EXISTS ops_reports.fail_history (job_id BIGINT, fails BIGINT)
    PARTITIONED BY (dt STRING) STORED AS ORC;
    INSERT INTO TABLE ops_reports.fail_history PARTITION (dt='2026-09-24')
    SELECT f.job_id, COUNT(*) AS fails
    FROM ops_reports.failed_runs f
    WHERE f.job_id NOT IN (SELECT h.job_id FROM ops_reports.fail_history h WHERE h.dt = '2026-09-24')
    GROUP BY f.job_id;

Done when both .hql files are in admin/workflows/convert/. Then step 3.

### 3. Convert them

Goal: your own code for each table the scripts write. Open
admin/workflows/convert/convert.ipynb and fill in its names cell: the batch's name as NAME, a
plain lowercase one, the scripts as FILES, and DATABASE, the database of a table the Hive names
without one. A batch is the scripts converted together by one Conversion. FILES left [] reads
every .hql file beside the notebook, in name order, here these two, and the report names each.
Save the cell, and run "Run up to your Decisions", under it, which runs this call, the first
step, from the notebook's folder, then stops at the Decisions. `rename=` gives a
table a name of your own in dev; left out, ops_reports.fail_history would be
mart.fail_history_ops_reports, its database at the end:

>>> import os
>>> os.chdir("admin/workflows/convert")  # where the notebook runs: this page stands in
>>> print(project.convert("ops_reports", files=["daily.hql", "weekly.hql"], query=query,
...                       database="ops", rename={"ops_reports.fail_history": "fail_history"}))
Converted ops_reports: ...
>>> os.chdir("../../..")  # back to the Project's folder, where the rest of this page runs

Done when `project.convert` prints `Converted ops_reports: ...`. Then step 4.

### 4. Read what each statement became

Goal: know what the Conversion made of each statement. The scripts' order doesn't matter: the
batch orders each statement by what reads what. Each table the scripts write is a Saved table in
mart, with its Table folder, the folder that holds everything about one Saved table, its Table
reference, the file that describes the table's columns, Partitions and Key, and its Decisions to
answer. Its location=, the folder its files go in, is placed under DEV's "location_root", as
/data/dev/mart.db/fail_history, so it is no Decision. The one exception is the temporary table:
a Staging table, a table a script writes only so a statement after it can read it. The weekly
script reads it, so it is folded into fail_history, its query a Derived table there, a named
query that lives only inside the Statement that reads it, and never made a table of its own. To
keep it a table instead, give staging={"ops_reports.failed_runs": "keep"}. The FROM with two
INSERTs gives each target a Saved table of its own. The DROP becomes nothing, and the SET line
becomes the Session settings of the writes after it: a Session setting is a Hive SET sent before
a Statement. The Script tag is read past, as if a day stood there: alerts_by_severity's WHERE
becomes WHERE(equals(a.dt, script_tag(TAGS["RUN_DAY"]))), and TAGS, in its Table reference, says
<PARM="RUN_DAY"/> until you answer it. admin/workflows/convert/ops_reports/batch.md names where
each script is, read where it is, and lists what each statement became:

>>> print(Path("admin/workflows/convert/ops_reports/batch.md").read_text(encoding="utf-8"))
# Batch ops_reports
...

Open tables/mart__alerted_runs_ops_reports/mart__alerted_runs_ops_reports.ipynb. Its logic
cell holds your code: the query's clauses, and create(), preview() and write().
mart.fail_history's stays Hive, whole, an Unchecked statement, Hive text run through the
Toolbox that no Guard looks inside: its WHERE holds a query, NOT IN (SELECT ...), which no
Toolbox function writes yet, as its conversion/scan.md says. Its write reads its own table, as
an incremental INSERT does, so in dev it would start from nothing. All three are History
tables, each write keeping the rows already there, so each has a Seed: its past rows, copied
from its original once, before its first write. Which of the original's Partitions it copies
is SEED, in its Table reference: at work, `{"months": 1}`, one month back from the newest, is
proposed; here the Example database can't list the originals' Partitions, so it is a Decision
you answer in step 6.

Done when batch.md starts `# Batch ops_reports` and you have read what each statement became.
Then step 5.

### 5. Read each table's open Decisions

Goal: know what only you can decide. What only you can decide of a table is a Decision: here
mart.fail_history's Key, the columns whose values name one row, its kind, a History table,
proposed since its write reads its own table, to accept, and its seed limits, which past rows
its Seed copies. Each table's
conversion/checklist.md lists its open Decisions, and project.check() names each one:

>>> checklist = Path("tables/mart__fail_history/conversion/checklist.md")
>>> text = checklist.read_text(encoding="utf-8")  # -> str
>>> print(text.split("Open Decisions")[1].split("## Notes")[0].strip())
- key: the columns whose values name one row, or None when none do, in
  references/mart__fail_history.py
- kind: proposed a History table, as its write reads its own table, adding to the rows it
  holds: accept it with "proposed", or answer "rebuilt" if each write replaces the whole
  table, "history" if it keeps the rows already there, in references/mart__fail_history.py
- seed: which past rows its Seed loads, if it is a History table, nothing proposed, as the
  Partitions of ops_reports.fail_history couldn't be read through your query: answer
  {"months": 1}, one calendar month back from the newest Partition, where a partition
  column's every value is a date; or, by partition column, a date, that day or later, such
  as {"dt": "2026-09-01"}, any other value, that value alone, a range {"from": ..., "to":
  ...} or a list; or {} for every Partition, in references/mart__fail_history.py

Each Script tag is a Decision of the table it ends up in, named RUN_DAY, as the tag is.
project.check() says where it stands and how to answer it. A tag that stands alone, as
`= <PARM="RUN_DAY"/>` does here, is a bare tag, answered with the value's own quotes:

>>> said = repr(project.check())  # -> str
>>> print(next(line.strip() for line in said.splitlines() if "tags:" in line))
mart.alerts_by_severity_ops_reports: tags: RUN_DAY, bare at daily.hql, line 9: the value with its own quotes, such as "'2026-10-31'", or a number, such as "5"

Done when you have the list of each table's open Decisions. Then step 6.

### 6. Answer each Decision in the decisions cell

Goal: an answer for each open Decision. Write each answer in the convert Workflow notebook's
decisions cell, DECISIONS, directly under "Run up to your Decisions", by each table's name as
project.check() writes it. "Run up to your Decisions" and project.check() print a whole
DECISIONS to paste there, each answer not given yet shown as "<FILL IN>": paste it, and fill
each in. The tag's line of it reads:

>>> print(next(line.strip() for line in said.splitlines() if '"RUN_DAY":' in line))
"RUN_DAY": "<FILL IN>",  # bare at daily.hql, line 9: the value with its own quotes, such as "'2026-10-31'", or a number, such as "5"

You open no Table reference, and tick nothing. This page stands in for the decisions cell,
where you paste the DECISIONS project.check() printed and fill it in:

>>> DECISIONS = {
...     "all_tables": {"key": "proposed", "kind": "proposed",
...                    "seed": {"dt": {"from": "2026-09-01"}}},
...     "mart.alerts_by_severity_ops_reports": {"types": {"dt": "string"},
...                                             "tags": {"RUN_DAY": "'2026-09-24'"}},
...     "mart.alerted_runs_ops_reports": {"types": {"dt": "string"}},
...     "mart.fail_history": {"key": None},
... }

Each answer, by its kind:

- "all_tables" answers for every table of the batch at once, and a table's own answer
  overwrites it. Its "key": "proposed" accepts each table's proposed Key, as if you typed it:
  a Key project.convert could work out of a table's query, as GROUP BY a.severity gives one,
  is proposed in its Table reference already, marked # proposed, and is kept even unanswered,
  since the query proves it. So "key": "proposed" isn't needed here, but it does no harm: for
  a Key kept already it only takes off the # proposed mark, and you needn't tell the two
  kinds of Key apart. The other kind is the references Workflow's: a Key add_references
  proposes from a table's rows stays open, `key=None,  # TODO: proposed [...]`, until you
  accept it. A table with none, fail_history here, keeps its own answer.
- "kind" under "all_tables", "proposed", accepts each table's kind proposed from its write: a
  Rebuilt table, which each write replaces whole, or a History table, which each write adds to,
  keeping its past rows. All three here are History tables: two replace one day's Partition,
  PARTITION (dt = ...), and fail_history reads its own table.
- "key": None says no columns name one row. fail_history's write reads its own table, so no
  Key could be worked out of it: its Key is open.
- "types": two tables write the Partition dt from a query that doesn't say its type, so each
  one's dt is a guessed type, "string": keep it, or give its type. Here it is kept, the day as
  text. A Partition is a slice of a table: the rows that share one value of each column it is
  partitioned by.
- "tags": the Script tag's answer is the Hive the scheduler put in its place. A bare tag's
  answer is the day with its own quotes, "'2026-09-24'", the day of the run whose rows the
  original holds.
- "seed", under "all_tables", is each History table's Seed: step 12 copies its original's
  rows into it once, before its first write. `{}` would copy every Partition the original
  holds, years of them perhaps; here it copies only those from 2026-09-01 on. **A single date
  means that day or later**, not that one alone: for one day alone, give a list of one,
  `{"dt": ["2026-09-24"]}`. Any other single value, such as `{"region": "US"}`, is that value
  alone. At work, where `{"months": 1}` is proposed, you needn't answer it.

A TODO line left, such as does_not_add_up=, waits on nothing.

Done when DECISIONS holds "key": "proposed", "kind": "proposed" and a "seed", a key for
mart.fail_history, a dt type for the other two and RUN_DAY's day. Then step 7.

### 7. Write each answer into its Table reference

Goal: each Decision made in the table's files. Run "Run the rest", under the decisions cell:
its first step writes each answer into the table's Table reference, then it goes on to the
steps after. This page runs each step on its own, as the notebook's "Step by step" cells do.
The step's cell gives the batch's tables, which "all_tables" answers for:

>>> print(project.write_decisions(DECISIONS, tables=project.batch_tables("ops_reports")))
Wrote 5 answers into references/mart__alerts_by_severity_ops_reports.py.
mart.alerts_by_severity_ops_reports: 2 TODO lines left in references/mart__alerts_by_severity_ops_reports.py, which wait
on nothing: fill each in when you like.
  line 1: mart.alerts_by_severity_ops_reports - TODO: say in one line what one row is.
  line 14: does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
Each Decision of mart.alerts_by_severity_ops_reports is made.
Wrote 4 answers into references/mart__alerted_runs_ops_reports.py.
mart.alerted_runs_ops_reports: 2 TODO lines left in references/mart__alerted_runs_ops_reports.py, which wait
on nothing: fill each in when you like.
  line 1: mart.alerted_runs_ops_reports - TODO: say in one line what one row is.
  line 14: does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
Each Decision of mart.alerted_runs_ops_reports is made.
Wrote 3 answers into references/mart__fail_history.py.
mart.fail_history: 2 TODO lines left in references/mart__fail_history.py, which wait
on nothing: fill each in when you like.
  line 1: mart.fail_history - TODO: say in one line what one row is.
  line 14: does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
Each Decision of mart.fail_history is made.
all_tables: key "proposed": accepted the proposed Key of mart.alerts_by_severity_ops_reports and mart.alerted_runs_ops_reports, each written as if typed. mart.fail_history keeps its own Key.
all_tables: seed: written into mart.alerts_by_severity_ops_reports, mart.alerted_runs_ops_reports and mart.fail_history, each for the partition columns it has; a Rebuilt table has no Seed.
all_tables: kind "proposed": written into mart.alerts_by_severity_ops_reports, mart.alerted_runs_ops_reports and mart.fail_history.

Each table's first line and `does_not_add_up=` are TODO lines here, not `# proposed` ones as
in [Add your tables' references](#add_your_tables_references): add_references proposes them
for a table you read, from its Key and its columns' names, and convert proposes neither for
the tables it writes. They wait on nothing: fill each in when you like.

Done when each table says `Each Decision of ... is made.` Then step 8.

### 8. Answer RUN_DAY with a Run value

Goal: RUN_DAY worked out each time the table is written, rather than typed in once. A day
answered in the decisions cell is the day the table is written for, every night after, until
you answer it again, whereas the scheduler put a new day there each night. A Run value is the
value a function of yours gives each time a table's write is built: the Toolbox calls the
function and writes what it gives into the Hive as plain text, a date as '2026-09-24', quotes
and all. Here it is the latest day ops.run_alerts holds, which `latest_partition` reads from
the warehouse's list of Partitions, reading no row. `project.new_run_value` writes that
function into your Project, in building_blocks/run_values.py, with its imports, registers the
file, and prints the line that imports it. Write the call at the top of the decisions cell,
then, under it, this import line, which the call prints too:
`from building_blocks.run_values import run_day`; and run the cell once:

>>> print(project.new_run_value("run_day", latest_partition="ops.run_alerts.dt"))
Wrote run_day into building_blocks/run_values.py: the latest Partition of ops.run_alerts, by dt.
Registered building_blocks/run_values.py.
Import it at the top of the decisions cell:
from building_blocks.run_values import run_day

The file `building_blocks/run_values.py`, as project.new_run_value wrote it:

    \"\"\"Run values: functions of your Project's, each called as a table is written.

    A Workflow's decisions cell imports one to answer a Script tag or a seed, such as
    "PERIOD_END": period_end. project.new_run_value writes one that gives a table's latest
    Partition; write any other kind here yourself, as a function that takes nothing.
    \"\"\"

    import datetime

    from sqlglot_composer import latest_partition
    from references.ops__run_alerts import run_alerts
    from warehouse import query


    def run_day() -> datetime.date | int | str:
        \"\"\"The latest Partition of ops.run_alerts, by dt.\"\"\"
        return latest_partition(run_alerts.dt, query)

It imports the Table reference of ops.run_alerts, which step 3 added, as it adds one for each
table the scripts read. A Run value that reads a table no script reads gets that table's Table
reference too, given query=query: new_run_value writes it from its DESCRIBE, its Key proposed,
and names the file it added. Run again as it is, as the decisions
cell is each time you mend an answer, the call changes nothing and prints the import line
again.

Then answer RUN_DAY with it, in place of the day: give the function's name, with no brackets,
so the Toolbox calls it at each write. Under "all_tables", it answers RUN_DAY in each table
that holds it, and passes over the others; a table's own "tags" would overwrite it. Run "Run
the rest" again, or, as this page does, the step's own cell as in step 7: it writes the import
and the function's name into the table's TAGS, and says what changed:

>>> from building_blocks.run_values import run_day
>>> DECISIONS["all_tables"]["tags"] = {"RUN_DAY": run_day}
>>> del DECISIONS["mart.alerts_by_severity_ops_reports"]["tags"]
>>> said = repr(project.write_decisions(DECISIONS, tables=project.batch_tables("ops_reports")))
>>> print(next(line for line in said.splitlines() if "in place of" in line))
mart.alerts_by_severity_ops_reports: tags: RUN_DAY is run_day now, in place of '2026-09-24': if the table is written already, write it and compare it again.

The rest of its report says each other answer is kept as written the first time. The table's
Table reference now imports the function, and its TAGS names it:

>>> reference = Path("references/mart__alerts_by_severity_ops_reports.py")
>>> for line in reference.read_text(encoding="utf-8").splitlines():
...     if "run_day" in line:
...         print(line.split("  #")[0])
from building_blocks.run_values import run_day
    "RUN_DAY": run_day,

Only the tag follows run_day. The script's PARTITION (dt='2026-09-24') was typed in, so its
write still goes to that day's Partition: the author tagged only the WHERE's day, and the
converted code keeps what was typed. A nightly script whose Partition changes with the day
tags it, PARTITION (dt=<PARM="RUN_DAY"/>), and that tag is one of the table's Script tags,
like any other: its write() names the Partition with
partition={"dt": script_tag(TAGS["RUN_DAY"])}, so each write goes to the day run_day gives,
and the table's Lineage page shows run_day feeding dt.

Done when RUN_DAY's line in TAGS names run_day. Then step 9.

### 9. See the Hive before you send it

Goal: the day a Run value gives, seen before anything is sent. Open the table's Table notebook,
tables/mart__alerts_by_severity_ops_reports/mart__alerts_by_severity_ops_reports.ipynb, and run
its "Try it" cell, which shows the Hive of each step with `show_hive`, sending nothing. Each
time the Hive is built, the Toolbox calls run_day() and writes the day it gives where the tag
stood:

>>> text = show_hive(project.load("mart.alerts_by_severity_ops_reports").write())  # -> str
INSERT OVERWRITE TABLE mart.alerts_by_severity_ops_reports PARTITION(dt = '2026-09-24')
SELECT
  a.severity,
  COUNT(*) AS alerts
FROM ops.run_alerts AS a
WHERE
  a.dt = '2026-09-24'
GROUP BY
  a.severity;

A dry run, a run cell of the notebook with `dry_run=True` added, calls it the same way. If the
function fails, say with no connection, the Hive holds a placeholder in its place and a
Warning says why; nothing holding it is sent. Common mistakes, below, shows it.

Done when the Hive shows the day RUN_DAY stands for, here '2026-09-24'. Then step 10.

### 10. Create each table in dev

Goal: each Saved table made in your Dev Database. The notebook's steps 4 and 5 are calls to the
warehouse, yours to run, each a cell of the notebook. At work, its step 4 creates each
table in your Dev Database. Here execute is the Example database's, which prints the first line
of each Hive it is given and changes nothing:

>>> for table in project.batch_tables("ops_reports"):
...     run_execute(project.load(table).create(), execute)
execute: ...

Done when execute has been given each table's create. Then step 11.

### 11. Read each History table's Seed

Goal: know what each table's Seed loads before anything is sent. The notebook's step 5 cell
starts with `project.seed_tables`, which loads each History table's past rows once, while it
holds no Partitions yet, copying only the Partitions its "seed" answer names. Given no
execute, it sends nothing and shows the Hive it would send, first the Session settings for
dynamic Partitions, the SET lines that let one write fill several Partitions from its rows:

>>> print(project.seed_tables(project.batch_tables("ops_reports"), query=query))
mart.alerts_by_severity_ops_reports: its Seed, copied from ops_reports.alerts_by_severity, its Original:
...
would send: INSERT OVERWRITE TABLE mart.fail_history PARTITION (dt) SELECT * FROM ops_reports.fail_history WHERE dt >= '2026-09-01'

Done when each History table's Seed shows the WHERE its "seed" answer gave. Then step 12.

### 12. Write each table in dev

Goal: each Saved table's rows in dev. The notebook's step 5 cell, given your execute, sends
each Seed first, then writes each table, in the order they read each other. It sends each
table's SET lines, the original's, before its write: here hive.exec.parallel, which makes Hive
faster and changes no row. The Example database holds no Dev Database to seed, so this page
writes alone:

>>> print(project.run_tables(tables=project.batch_tables("ops_reports"), execute=execute))
execute: SET hive.exec.parallel=true
execute: INSERT OVERWRITE TABLE mart.alerts_by_severity_ops_reports PARTITION(dt = '2026-09-24')
1 of 3: mart.alerts_by_severity_ops_reports  worked
...
3 of 3: mart.fail_history                    worked
Wrote 3 tables, in order.

Done when it prints `Wrote 3 tables, in order.` Then step 13.

### 13. Compare each with its original

Goal: proof that each dev table gives its original's rows. The notebook's step 6 compares each
dev table's rows with the table it copies, on the latest Partition both hold, and on each
Partition the names cell's PARTITIONS lists, and writes each result in its
conversion/compare.md. The Example database holds no Dev Database, so here each says it
couldn't read its dev table, a result that failed. No result stops you: once every table is
compared, the batch is finished, and the report names each table that didn't pass, as the
warning at the top of its compare.md does, in plain words:

>>> print(project.compare_batch("ops_reports", query=query, partitions=[]))
mart.alerted_runs_ops_reports: failed, couldn't compare: The Example database has no table 'mart.alerted_runs_ops_reports'.
mart.alerts_by_severity_ops_reports: failed, couldn't compare: The Example database has no table 'mart.alerts_by_severity_ops_reports'.
mart.fail_history: failed, couldn't compare: The Example database has no table 'mart.fail_history'.
The batch is finished, though not every table passed: ... That stops nothing: promote promotes each all the same, naming it, as promoting is your call: read its conversion/compare.md first. ...

A query alone, a script with no table of its own, is compared with its query, filled in first
as its dev table read it: each tag with its answer, a Run value such as run_day with the day
it gave when the table was written, and each Hivevar with its SET line. One whose value only
your program fills, such as a tag no answer fills, isn't compared: its compare.md says "Not
compared" and why.

A Conversion gives the same rows as each script, so it keeps each script's shape: a CTE a script reads
twice, or a column a CTE carries that nothing after it reads, is in its code too. Once a table
passes, make its logic lean by the rules in [Keep reads and joins
fast](#keep_reads_and_joins_fast), and check its rows are unchanged as [Review and test a
change](#review_and_test_a_change) shows.

Done when the batch is finished and you have read each table's line: at work, check each
that failed or wasn't compared before you promote it. Then step 14.

### 14. Promote them

Goal: each table's code in your Prod Database. `project.promote` copies their code to your
Prod Database, PROD's "database" in admin/databases.py, each notebook reading the others' prod
copies. Fill in PROD's "database" and "location_root", as this page stands in for your edit.
A table whose compare failed, or that wasn't compared, is promoted all the same, since
promoting is your call: promote names each first, as here, where no dev table could be read:

>>> _ = databases.write_text(databases.read_text(encoding="utf-8").replace(
...     '"<PROD_DATABASE>"', '"mart_prod"').replace(
...     '"<PROD_LOCATION_ROOT>"', '"/data/prod"'), encoding="utf-8")
>>> print(project.promote(project.batch_tables("ops_reports")))
Warning: promoting mart.alerts_by_severity_ops_reports, which failed its compare: tables/mart__alerts_by_severity_ops_reports/conversion/compare.md says why.
Warning: promoting mart.alerted_runs_ops_reports, which failed its compare: tables/mart__alerted_runs_ops_reports/conversion/compare.md says why.
Warning: promoting mart.fail_history, which failed its compare: tables/mart__fail_history/conversion/compare.md says why.
Promoted mart.alerts_by_severity_ops_reports to mart_prod.alerts_by_severity_ops_reports: tables/mart_prod__alerts_by_severity_ops_reports/ and references/mart_prod__alerts_by_severity_ops_reports.py.
...
Next: run the promote Workflow's next steps, in admin/workflows/promote/promote.ipynb: create each table in prod, then write each, each History table's Seed first.

At work, open admin/workflows/promote/promote.ipynb, leave its names cell's `TABLES = []`,
and run its cells top to bottom, as the convert notebook's: left [], "Run up to your
Decisions" promotes every finished table not promoted yet, or changed in dev since, naming each
and why, here the three. To promote only some, name them:
`TABLES = ["mart.fail_history"]`. What promote carries:

- Each prod copy's location is the one an earlier promote gave it, else placed under PROD's
  "location_root", as /data/prod/mart_prod.db/fail_history, else a Decision to answer.
- Each Building block a table imports, run_values among them, is copied into
  building_blocks/prod/, and the prod copy imports that copy: change run_day in dev, and prod
  gets it only when you promote again. `project.check()` names a prod copy edited by hand.
- A prod copy keeps its dev table's TAGS, and its SEED: its Seed copies the Partitions its
  dev table's SEED names from the original, until you answer "seed" for it in the promote
  notebook's decisions cell, as step 6 did here, since prod often needs more of the
  original's history than a dev compare did.

Done when the promote Workflow names its next step for the three tables, at work. Then check
it worked, below.

### Run values, in full

What the steps used, and the cases they didn't meet:

- **What it may give:** a `datetime.date` is written as '2026-09-24', in quotes; a datetime
  with its time; a number as it is; True or False as TRUE or FALSE; and text as Hive, as a
  typed-in answer is, so a day given as text needs its own quotes, "'2026-09-24'". Anything
  else is refused, naming the function.
- **When it runs:** each time a Statement holding it is built, such as the table's write(),
  preview(), or each Statement its Seed sends, for each table on its own. If two tables are answered with one
  function, the Toolbox calls it once for each, and they may get two days if the warehouse
  changed between the calls. A tag's function is called with no arguments.
- **Where it lives:** a file of your Project, such as building_blocks/run_values.py, so a
  Table reference can import it. One made in a notebook, a lambda or one inside another
  function is left unwritten by the notebook's step 3, which names it.
- **Any other kind:** `project.new_run_value` writes only a table's latest Partition. Write
  any other function in building_blocks/run_values.py yourself. If new_run_value didn't make
  the file, register it once: `project.check()` names it as made by hand, with the call,
  `project.register("run_values")`, to run in admin/check_project.ipynb.
- **Its name:** new_run_value refuses a name the file holds for something else, a table with
  no Table reference when it isn't given your query, or whose DESCRIBE fails, naming it, and a
  column that isn't one of the table's partition columns, naming them.
- **Its own day:** today() is today's date in UTC, and today(utc_offset_hours=-6) six hours
  behind it; today() - datetime.timedelta(days=1) is yesterday. `latest_partition` gives a
  date when every Partition's value is one, a number when every one is digits, and otherwise
  the last in the order of their text, passing over Hive's Partition for rows with no value.
- **A tag inside quotes**, as '<PARM="RUN_MONTH"/>', reads tag_text(TAGS["RUN_MONTH"]) in the
  converted logic. It gives text as it is. A date a function gives is written with no quotes
  of its own, 2026-09-24, because the original's quotes stand around it already. Lineage draws
  no box for it: it is part of a string.
- **In a Statement of your own**, run_value(function, ...) puts what any function gives where
  a value goes, called each time the Statement is built, with the arguments you give it. A
  partition column held to it is bounded, as by a plain day. Here run_day() is called with
  brackets, since its day is an argument to days_before; a tag's answer never has them:

>>> import datetime
>>> from sqlglot_composer import (FROM, SELECT, WHERE, at_least, latest_partition, run_value,
...                               statement, to_hive)
>>> from references.ops__job_runs import job_runs
>>> def days_before(day: datetime.date, days: int) -> datetime.date:
...     return day - datetime.timedelta(days=days)
>>> print(to_hive(statement(SELECT(job_runs.run_id), FROM(job_runs),
...                         WHERE(at_least(job_runs.dt, run_value(days_before, run_day(), 1))))))
SELECT
  job_runs.run_id
FROM ops.job_runs AS job_runs
WHERE
  job_runs.dt >= '2026-09-23'

### A Run value that runs a query of its own

A function may send a Statement of its own through `run_query`, to find a day no Partition
names, such as the latest day a run succeeded. Build it as any Statement, bounding each
partitioned table it reads, and give back what it read as a value. The table's lineage draws
an arrow into the Run value from each table its Statement read. Here it is, as you would add it
to building_blocks/run_values.py, called on its own to show what it gives; its file imports
what it uses, as run_day's does, `query` from warehouse.py among them:

>>> from sqlglot_composer import AS, equals, max_of, run_query
>>> def last_good_day() -> datetime.date:
...     \"\"\"The latest day a run succeeded, of the last 30 days ops.job_runs holds.\"\"\"
...     newest = latest_partition(job_runs.dt, query)  # -> datetime.date
...     first = str(newest - datetime.timedelta(days=30))  # -> str, such as "2026-08-25"
...     rows = run_query(statement(SELECT(AS(max_of(job_runs.dt), "day")), FROM(job_runs),
...                                WHERE(at_least(job_runs.dt, first),
...                                      equals(job_runs.status, "SUCCESS"))), query)
...     return datetime.date.fromisoformat(rows["day"][0])
>>> last_good_day()
datetime.date(2026, 9, 24)

### When a Run value fails

If the function raises, say with no connection to the warehouse, the Hive still builds, with a
placeholder in the value's place, `<RUN_DAY failed>` for a tag's function and the function's
name for run_value's, and a Warning saying what it raised, so a dry run and
`show_hive` still show the rest. Nothing holding the placeholder is sent: run_query and
run_execute refuse it, before sending. Fix the function, or what it reads, and run the step
again:

>>> def no_day() -> datetime.date:
...     raise ConnectionError("no connection to the warehouse")
>>> broken = statement(SELECT(job_runs.run_id), FROM(job_runs),
...                    WHERE(at_least(job_runs.dt, run_value(no_day))))
>>> print(to_hive(broken))
SELECT
  job_runs.run_id
FROM ops.job_runs AS job_runs
WHERE
  job_runs.dt >= `<no_day() failed>`
>>> try:
...     run_query(broken, query)
... except ValueError as refused:
...     print(str(refused).strip().splitlines()[0])
What happened:  Nothing was sent: the Statement holds a Run value that failed, ...

### all_tables, in full

- It loads first, then each table's own answer overwrites it, kind by kind and, for "tags", tag
  by tag: `{"all_tables": {"tags": {"RUN_DAY": run_day, "TEAM": "'ops'"}},
  "mart_dev.web_fails": {"tags": {"TEAM": "'web'"}}}` answers mart_dev.web_fails's RUN_DAY
  with run_day and its TEAM with 'web', and each other table's with run_day and 'ops'.
- It takes "key", only as "proposed", "tags", "seed", "kind" and "write". "key": "proposed"
  accepts each table's proposed Key as if typed; a table with none keeps its Key open, named
  in the report. "kind": "proposed" accepts each table's proposed kind, and leaves a table
  with none open, named in the report. "write" is written into each table with a WRITE line,
  "proposed" accepting each one's proposed write.
  Any other Key, and a type, is each table's own: under "all_tables" it is refused, naming the
  tables to answer it for.
- "location_root" is refused: it is a Database setting since 8.5, given in DEV and PROD in
  admin/databases.py, as [Set your Database settings](#set_your_database_settings) shows.
- A tag no table holds is refused; a table without it is passed over, and the report says so.
- It needs the notebook's tables, which each Workflow's step 3 cell gives with `tables=`.

### Seed limits, in full

"seed" limits the Partitions the seed copies, by partition column, each column on its own:

- a date, **that day or later**, never that one alone: `{"dt": "2026-09-01"}`, a date as
  text, "2026-09-01" or "20260901", or a `datetime.date`;
- any other value, that value alone: `{"region": "US"}` or `{"batch_no": 400}`, a number
  such as 20260901 too;
- a range, either end left out as you like: `{"dt": {"from": "2026-01-01", "to": "2026-06-30"}}`;
- a list, those values alone, one value alone as a list of one: `{"region": ["US", "CA"]}`.

It works the same on any partition column, not only days: `{"dt": {"from": "2026-01-01"},
"region": ["US", "CA"], "batch_no": {"from": 400}}` copies the Partitions from 2026-01-01 on,
of the US and Canada, from batch 400 on. Each value is written as the column's type says: a
number as it is, text and dates in quotes. Any value may be a Run value's function, called as
the seed is built. A partition column it leaves out is copied whole, and there is no top end unless "to"
gives one. A limit on a column that isn't one of the table's partition columns is refused, as
is one for a Rebuilt table, which has no Seed. Under "all_tables", a limit applies only to
the tables with that partition column; the notebook's step 3 report and the Seed's report
say what was sent. `{"months": 2}` limits the partition column of dates to the 2 calendar
months back from the newest Partition the original holds, both ends included.

The seed copies once, and each write after it reads what its own WHERE says. If a write
reads a window of days, such as the day before RUN_DAY through RUN_DAY, and the seed starts
at RUN_DAY's day, the first write fills the day before too, as the original's write did: the
copy then holds that day as the original does, and its compare passes. There is nothing to
do; start the seed earlier only if you want the copy to hold more days.

### PARTITIONS, in full

- Left [], step 6 compares the latest Partition both tables hold.
- Each Partition listed is compared too, a compare.md section each: `PARTITIONS = [{"dt":
  "2026-09-23"}, {"dt": "2026-09-22"}]`, each value with no quotes of its own.
- A listed one that is the latest is compared once; one a table isn't partitioned by is left
  out for that table, and the report names it.
- A finished batch compares again through the same cell: list the Partition and run "Run the
  rest"; the batch stays in finished/.
- compare_batch's 8.4 keyword, `partition=`, is refused, naming `partitions=`.

### One batch per script

`EACH_SCRIPT_ITS_OWN_BATCH = True`, in the names cell, makes each file of FILES, or each .hql
file beside the notebook with FILES left [], a batch of its own, named for its file without
.hql, daily for daily.hql; NAME is unused. "Run up to your Decisions" converts each, then runs
each batch's steps in turn, and prints one DECISIONS for every batch's open Decisions, for the
one decisions cell, where "all_tables" spans them all. Two scripts where one reads a table the
other writes are refused before anything is written, naming the pair: convert them as one
batch, as this page does. Two files of one name are refused too.

### A long script ending in a Final query

Many scripts at work run for a thousand lines and end in a SELECT, not an INSERT: the system
that runs them stores what that query gives in a table of its own, outside the script, often
adding each run's rows to a table that grows, and leaving out rows it holds already. A script's
last query, with only DROPs and SET lines after it, is its Final query, and convert makes it a
Saved table of its own, named for the batch when the batch is one script, else for its file,
in a batch of several. Here a short one stands in for the long one, saved beside the convert
notebook as before, and converted as a batch of its own, job_fails:

The file `admin/workflows/convert/job_fails.hql`, after you save it:

    SET hive.exec.parallel=true;
    DROP TABLE IF EXISTS ops_reports.failed_today;
    CREATE TEMPORARY TABLE ops_reports.failed_today AS
    SELECT r.job_id, r.dt FROM ops.job_runs r
    WHERE r.dt = '2026-09-24' AND r.status = 'FAILED';
    SELECT f.job_id, f.dt, COUNT(*) AS fails
    FROM ops_reports.failed_today f
    GROUP BY f.job_id, f.dt;
    DROP TABLE ops_reports.failed_today;

>>> os.chdir("admin/workflows/convert")
>>> print(project.convert("job_fails", files=["job_fails.hql"], query=query, database="ops"))
Converted job_fails: ...
>>> os.chdir("../../..")

The temporary table is a Staging table the Final query reads, so it is folded into it, as into
an INSERT. The Final query's table, mart.job_fails, is proposed a History table, and its write
a New-rows write: each write adds only the rows the table doesn't hold yet, leaving out a row
identical to one it holds, as the system that stored the query's rows did. Every column is
proposed as its Key, the one Key a New-rows write is sure to keep:

>>> reference = Path("references/mart__job_fails.py")
>>> for line in reference.read_text(encoding="utf-8").splitlines():
...     if line.startswith(("    key=", "KIND = ", "WRITE = ")):
...         print(line)
    key=["job_id", "dt", "fails"],  # proposed from its query; if it is wrong, answer "key" in the decisions cell
KIND = "history"  # TODO: proposed history: a Final query's rows are stored outside the script, as a table that grows
WRITE = "new_rows"  # proposed new_rows: a Final query's rows are stored outside the script, as a table that grows

Its write() calls INSERT_INTO with only_new_rows=True, which writes one INSERT INTO that
reads the table's own rows and adds the new ones alone. Each column is matched with two =, so
a NULL matches a NULL: one says both are NULL or neither is, and one compares the values,
with a value of the column's type, '' or 0, in place of NULL:

>>> text = show_hive(project.load("mart.job_fails").write())  # -> str
WITH failed_today AS (
  SELECT
    r.job_id,
    r.dt
  FROM ops.job_runs AS r
  WHERE
    r.dt = '2026-09-24' AND r.status = 'FAILED'
)
INSERT INTO mart.job_fails
SELECT
  new_rows.*
FROM (
  SELECT DISTINCT
    f.job_id,
    f.dt,
    COUNT(*) AS fails
  FROM failed_today AS f
  GROUP BY
    f.job_id,
    f.dt
) AS new_rows
LEFT JOIN (
  SELECT DISTINCT
    job_id,
    dt,
    fails,
    TRUE AS held
  FROM mart.job_fails
) AS job_fails
  ON (
    new_rows.job_id IS NULL
  ) = (
    job_fails.job_id IS NULL
  )
  AND COALESCE(new_rows.job_id, 0) = COALESCE(job_fails.job_id, 0)
  AND (
    new_rows.dt IS NULL
  ) = (
    job_fails.dt IS NULL
  )
  AND COALESCE(new_rows.dt, '') = COALESCE(job_fails.dt, '')
  AND (
    new_rows.fails IS NULL
  ) = (
    job_fails.fails IS NULL
  )
  AND COALESCE(new_rows.fails, 0) = COALESCE(job_fails.fails, 0)
WHERE
  job_fails.held IS NULL;

Answer its Decisions in the decisions cell, as step 6 does. Its kind is open, as every
table's is until you answer it: `"kind": "proposed"` accepts History, as keeping the line
convert printed, `"kind": "history"`, does. Its Key and its write are proposed and kept, so
answer them only to change them. Three answers are a Final query's own, and none is ever
open: `"keep"`, `"original"` and `"partition"`. At work, with the query's rows stored in
ops_reports.job_fails, a table with no Partition:

    DECISIONS = {
        "mart.job_fails": {"kind": "proposed", "original": "ops_reports.job_fails"},
    }

Or, to leave the table out, `"mart.job_fails": {"keep": False}`. Each answer:

- **"keep"**: False leaves the table out: its Table folder and Table reference move to
  admin/removed/, and the batch's batch.md lists the query as Hive again. True brings it
  back. With no "keep", the table is kept.
- **"original"**: the table the query's rows are stored in at work, its Original, which no
  statement of the script names. The step reads its DESCRIBE and refuses a table that isn't
  there, or whose columns differ from the query's, naming each difference: the same columns,
  of the same kinds of type, in the same order, as its Seed copies them by place. With one,
  its Seed copies the Original's rows, and the compare step compares the dev table with it.
  With none, the table is compared with its query, and its Seed is a History table's with no
  Original, as [Load a History table's past days](#load_a_history_tables_past_days) shows.
  None takes a named Original away.
- **"partition"**: the column the table is partitioned on, such as `"dt"`, or a list of them,
  in order, such as `["region", "dt"]`; None for none. Any column the query gives may be one,
  a date you add to it from a table it joins too, once you add it to the query's SELECT and
  to the Table reference's columns. A column the query doesn't give is refused, naming the
  columns it does. `"proposed"` accepts one proposed from its Original, below.
- **"write"**, which isn't a Final query's own: how each write adds its rows: `"new_rows"`,
  as proposed; `"append"`, to add every row each write gives; or `"replace_partition"`, to
  replace each Partition its rows land in, for a table with a Partition. The answer is
  written into its Table reference, and into its write() too. Every History table has this
  Decision, proposed from its write: an INSERT INTO is proposed `"append"`, and a Partition
  overwrite `"replace_partition"`. `"append"` and `"replace_partition"` save every row the
  query gives, so they are refused where the Toolbox can't see that no row comes twice: a
  query giving one row per event, where a job's day comes as often as it had events, is
  refused; this page's, whose GROUP BY gives one row for each job_id and dt, isn't. Answer
  `"new_rows"` then, which saves each row once.

A Final query's table has no Partition, since a query names none. So its New-rows write reads
the whole table each time it is written, which grows, and the Warning under the step above
says so; and its Seed copies its Original whole, as its seed limits have no Partition to
limit. Answer "partition" to give it one, before you create it in dev, as Hive can't
partition a table again in place: once it is created, the answer is refused until you drop
it with admin.drop_table. Here it is answered in place of the decisions cell, with the call
the decisions cell's step makes, whose report also names what is still open:

>>> print(project.write_decisions({"mart.job_fails": {"partition": "dt"}}, query=query))
mart.job_fails: 2 TODO lines left in references/mart__job_fails.py, which wait on nothing: fill each in when you like.
  line 1: mart.job_fails - TODO: say in one line what one row is.
  line 13: does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
Still open in mart.job_fails: kind: proposed a History table, as a Final query's rows are stored outside the script, as a table that grows: accept it with "proposed", or answer "rebuilt" if each write replaces the whole table, "history" if it keeps the rows already there.
mart.job_fails: partition: dt, written into references/mart__job_fails.py: partitioned_by=["dt"], dt moved last in its columns, where Hive keeps a partition column, so its write() fills each Partition from its rows.
mart.job_fails: seed: proposed again in references/mart__job_fails.py, since its "original" or "partition" answer changed: SEED = {"months": 1}  # proposed: dt holds dates in ops.job_runs
>>> for line in reference.read_text(encoding="utf-8").splitlines():
...     if line.startswith(("    partitioned_by=", "SEED = ")):
...         print(line)
    partitioned_by=["dt"],
SEED = {"months": 1}  # proposed: dt holds dates in ops.job_runs

The answer writes `partitioned_by=["dt"]` into its Table reference and moves dt last in its
columns, where Hive keeps a partition column, so its write() fills each Partition from its
rows and the Warning goes. Its write() then matches dt with a plain =, so Hive can read only
the Partitions the rows land in, by its dynamic partition pruning, unless it makes the join
a map join, which it does when the rows held are few enough to keep in memory: those few are
then read whole. The Plan of its write(), sent at work, shows the pruning as a Dynamic
Partitioning Event Operator on dt: [Keep reads and joins fast](#keep_reads_and_joins_fast)
shows how to get a Plan and read it. A row whose dt is NULL never matches with =, so each
write adds it again. Its SEED is proposed again from the Partition, `{"months": 1}`, the last
month, as for any History table, from a partition column holding dates, whatever its name, in
a table it reads, or in its Original once you name one; a SEED you answered is kept. Its
query reads a day typed into it, '2026-09-24', not today. So with an Original partitioned by
dt, that month's Seed copies the Original's last month by dt. With no Original, it loads
nothing, and the write step's report says "no Seed: its write reads no today": running the
write as of each past day would write that same day each time, and its first write loads it.

A day typed into a script stays as typed: each write reads that same day, and a window such
as `BETWEEN '2026-09-22' AND '2026-09-24'` stays that window, run after run. Nothing warns of
it, as a day meant to stay looks like one meant to move. To make it move, change the table's
logic, in its Table notebook, where the day is, here equals(r.dt, "2026-09-24"), r being
ops.job_runs as the staging query's FROM names it: in its place, last_n_days(r.dt, 1) reads
the day before the day it is written, and last_n_days(r.dt, 3) the three days before, once
you add last_n_days to the logic cell's import from sqlglot_composer: pick the one that reads
the days the script read on the day it ran at work. Or `run_value(...)` puts in the day a function of yours gives each
time, as "Run values, in full" above shows. Or, before you convert, put a Script tag in the
script in place of the day, its quotes too, `r.dt = <PARM="RUN_DAY"/>`, as step 2's
daily.hql has it, and answer it with a Run value, as step 8 does.

Answering "original" with a table partitioned by columns the query gives proposes them, in
its order, marked `# proposed`: a proposal made, which blocks nothing. A partitioned Original
lists its partition columns last, and so does the dev table then, so its columns come in its
order and "original" is accepted. `"partition": "proposed"` accepts the proposal, whether
"original" is answered in the same cell or in an earlier run of the step, and an answer of your own is kept when you name an
Original. With an Original, pick the Partition it
has, or none where it has none, as ops_reports.job_fails above has none: any other moves the
dev table's columns out of the Original's order, which its Seed copies by place, so it is
refused, whether "original" is in the same cell or was answered before.

### A script that keeps the newest version of each row

Some scripts keep, for each Key, only the newest version of a row, by a column whose higher
value marks a newer one, such as version_n: a staging table gets the new rows, a view takes the
highest version of each Key from the staging table and the main table, the main table
overwrites its Partition from the view and itself, then the staging table and the view are
filled again from the main table, for the next run. Here that column is ops.job_runs's run_id,
so mart's copy keeps each job's latest run of a day:

The file `admin/workflows/convert/latest_runs.hql`, after you save it:

    CREATE TABLE IF NOT EXISTS ops_reports.latest_runs (job_id BIGINT, run_id BIGINT,
      status STRING) PARTITIONED BY (dt STRING) STORED AS ORC;
    CREATE TABLE IF NOT EXISTS ops_reports.latest_staging (job_id BIGINT, run_id BIGINT,
      status STRING) STORED AS ORC;
    INSERT OVERWRITE TABLE ops_reports.latest_staging
    SELECT r.job_id, r.run_id, r.status FROM ops.job_runs r WHERE r.dt = '2026-09-24';
    DROP VIEW IF EXISTS ops_reports.latest_snapshot;
    CREATE VIEW ops_reports.latest_snapshot AS
    SELECT u.job_id, MAX(u.run_id) AS run_id FROM (
      SELECT s.job_id, s.run_id FROM ops_reports.latest_staging s
      UNION ALL
      SELECT h.job_id, h.run_id FROM ops_reports.latest_runs h WHERE h.dt = '2026-09-24') u
    GROUP BY u.job_id;
    INSERT OVERWRITE TABLE ops_reports.latest_runs PARTITION (dt = '2026-09-24')
    SELECT u.job_id, u.run_id, u.status FROM (
      SELECT s.job_id, s.run_id, s.status FROM ops_reports.latest_staging s
      UNION ALL
      SELECT h.job_id, h.run_id, h.status FROM ops_reports.latest_runs h
      WHERE h.dt = '2026-09-24') u
    JOIN ops_reports.latest_snapshot n ON u.job_id = n.job_id AND u.run_id = n.run_id;
    INSERT OVERWRITE TABLE ops_reports.latest_staging
    SELECT h.job_id, h.run_id, h.status FROM ops_reports.latest_runs h
    WHERE h.dt = '2026-09-24';
    DROP VIEW IF EXISTS ops_reports.latest_snapshot;
    CREATE VIEW ops_reports.latest_snapshot AS
    SELECT h.job_id, MAX(h.run_id) AS run_id FROM ops_reports.latest_runs h
    GROUP BY h.job_id;

>>> os.chdir("admin/workflows/convert")
>>> print(project.convert("latest_runs", files=["latest_runs.hql"], query=query,
...                       database="ops"))
Converted latest_runs: ...
>>> os.chdir("../../..")

Each table here reads another that reads it, and still nothing goes round in a loop, which
convert would refuse. The main table reads its own rows, a Self-read: a write reads the rows
its table held before that write, so a table never waits on itself. The staging table and the
view are each written, read, then written again. Convert keeps, as each one's logic, the write
its readers saw: the load of the day's runs, and the view's MAX over both. The fills from the
main table after that only leave the state the next run reads. Both are proposed folded, as
Staging tables, tables only another table in the batch reads: a folded one has no table of its
own, as its query goes inside the query that reads it. So the main table's query is the day's
runs alone, and its write is proposed a Newest-version write: for each Key, it keeps the row
with the highest Version column, of the new rows and the rows held in the Partitions they land
in, a tie going to the new row:

>>> reference = Path("references/mart__latest_runs_ops_reports.py")
>>> for line in reference.read_text(encoding="utf-8").splitlines():
...     if line.startswith(("    key=", "WRITE = ", "VERSION = ")):
...         print(line)
    key=["job_id", "dt"],  # proposed from its query; if it is wrong, answer "key" in the decisions cell
WRITE = "newest_version"  # proposed newest_version: its write keeps, of its new rows and the rows it holds, the row with the highest run_id for each job_id, by a join to MAX(run_id)
VERSION = "run_id"  # proposed run_id: its write kept the highest run_id for each Key

So what the staging table and the view did is one write, and the main table, holding each Key's
newest row, is itself the state the next run reads: the fills for the next run leave nothing to
write. Kept, as `STAGING = {"ops_reports.latest_staging": "keep"}` in the names cell keeps it,
the staging table is a Saved table of its own, and batch.md and its checklist note its fill as
the state the next run reads, with its Hive. The write's two Decisions are answered as any
other, `{"write": "newest_version", "version": "run_id"}`, or accepted with `"write":
"proposed"`, which keeps the VERSION proposed with it. A Version column may be of any type Hive
orders but an array, a map or a struct; a string one is warned of, as '10' sorts before '9'.
Each write reads and replaces only the Partitions its new rows land in: where a newer row of a
job lands in another day's Partition, the older one stays in its own.

### A column with no name

A column the script's Hive gives no name of its own, such as SUM(r.duration_mins) with no AS,
is a Decision of the table it is in. Hive names such a column by its place in the SELECT,
counted from 0: _c0 for the first column, _c1 for the second, and so on. The batch above has
no such column, so this section takes another script, one that writes a table
mart.fails_by_job_ops_reports with SELECT r.job, SUM(r.duration_mins) FROM .... Its SUM is
the second column, so Hive names it _c1. convert proposes a name for each such
column:

- If the script writes the column into a table whose columns are known, as its CREATE TABLE
  or a DESCRIBE gives them, the name proposed is that table's column at the same place: Hive
  fills a table's columns in the order the SELECT gives them.
- Otherwise it is made from the function and the column it reads, such as sum_duration_mins
  for SUM(r.duration_mins).

project.check() names it, and the DECISIONS it prints has a line for it under "columns".
Answer each column one of two ways:

- If the name proposed suits you, answer "proposed":

      DECISIONS = {
          "mart.fails_by_job_ops_reports": {
              "columns": {"_c1": "proposed"},
          },
      }

- If you want a name of your own, answer it, here total_mins for _c1:

      DECISIONS = {
          "mart.fails_by_job_ops_reports": {
              "columns": {"_c1": "total_mins"},
          },
      }

A table with two such columns has a line for each, such as
{"_c1": "total_mins", "_c2": "proposed"}. A column with no name inside a WITH ... AS (...)
block (a CTE) or a sub-query is keyed by that block's name, such as "run_counts._c1". Run "Run the rest", and the name is written
everywhere convert wrote the column: the table's conversion/in_dev.hql, its notebook's logic,
its Table reference, its scan.md, and each other table of its batch that reads it. Check
that it worked: `project.check()` names no "columns" Decision of the table. The compare step still pairs total_mins with _c1 in the
original's query.

### Converting a batch again

Goal: run convert again on a batch, such as after you mended a script, without losing a file
you changed. convert never writes over a file without your answer.

1. **Run convert again.** In the convert notebook, run "Run up to your Decisions". If every file
   it would write is missing or already holds what it would write, it writes the batch, and
   you are done. If a file holds other contents, such as a Table notebook you edited, or one
   the mended scripts now give other contents, it stops: it writes nothing at all, lists every
   such file of the batch at once, and ends with an OVERWRITE to paste, one line for each
   file, each "overwrite". (This OVERWRITE is a setting of the convert notebook, not Hive's
   INSERT OVERWRITE.)

       OVERWRITE = {
           "tables/mart__alerted_runs_ops_reports/mart__alerted_runs_ops_reports.ipynb": "overwrite",
           "references/mart__alerted_runs_ops_reports.py": "overwrite",
       }

   Then go to step 2.
2. **Paste it** over OVERWRITE = {} in the convert notebook's names cell.
3. **Answer each file.**
   - If you didn't change the file, leave it "overwrite": the old file is moved to
     admin/removed/, in a folder named by the time and the batch, then the new one is
     written.
   - If you edited the file and want to keep your edit, change its line to "keep": the file is
     left as it is, and nothing is written in its place.
   - If most files take the same answer, an "all_files" line answers every file no other
     line names, and a file's own line wins over it. Here every file is kept but the
     notebook, written again:

         OVERWRITE = {
             "all_files": "keep",
             "tables/mart__alerted_runs_ops_reports/mart__alerted_runs_ops_reports.ipynb": "overwrite",
         }

     OVERWRITE = {"all_files": "overwrite"} alone writes over every file the list names.
4. **Save the notebook and run "Run up to your Decisions" again.** Then go on from its
   Decisions as before.

Check that it worked: `project.check()` no longer names the batch as stopped (while it is
stopped, check() names it, with the OVERWRITE to paste), each file you answered "overwrite" has its
old copy in admin/removed/, and each file you answered "keep" is as you left it.

What is never asked: convert keeps, in the batch's own folder, a batch.md and a copy of your
scripts in scripts/. While each is still as convert last wrote it, it is moved to admin/removed/ and written again without asking (if you edited one,
it is listed like any other file), and a Table reference of a table the scripts only read is
kept as it is.

### Giving up a batch

A batch you won't finish, such as one whose scripts you will convert again another way, is
archived whole by `project.remove_conversion`, run from admin/remove.ipynb with the batch's
name, the NAME you gave convert. It moves the batch's Conversion folder, its index in the
convert Workflow's folder, to admin/removed/, with every Table folder and Table reference the
batch made, and each Table reference convert added for a table the batch reads, keeping and
naming any that something outside the batch reads. It takes the batch's names out of each
Workflow notebook, so `project.check()` names none of it, and prints the DROP TABLE
Hive for each table it created in your Dev Database, for you to send: removing sends nothing.
Here latest_runs, whose table this page never created, so there is no DROP to print; and
ops.job_runs's Table reference stays, as the Project held it before this batch:

>>> print(project.remove_conversion("latest_runs"))  # the time it ran, as yyyymmdd-hhmmss
Moved admin/workflows/convert/latest_runs/ to admin/removed/...-latest_runs/.
Moved tables/mart__latest_runs_ops_reports/ to admin/removed/...-mart__latest_runs_ops_reports/.
Moved references/mart__latest_runs_ops_reports.py to admin/removed/...-mart__latest_runs_ops_reports.py.
Wrote references/mart.py: from references import mart gives mart.alerted_runs_ops_reports, mart.alerts_by_severity_ops_reports, mart.alerts_per_job, mart.alerts_per_severity, mart.daily_job_runs, mart.fail_history, mart.job_fails and mart.team_day.
Restart the kernel of a notebook that imported references, to see a table added since.

Each file is moved, never deleted, so the batch can be put back by hand; admin/removed/ is
yours to empty. Only references/mart.py, the Database module that imports the Table
references, is written again, without the table. To convert the scripts again, convert them
as a new batch, or under the same name once this one is removed.

## Check it worked

Before you go on, check that:

- RUN_DAY's line in TAGS, in references/mart__alerts_by_severity_ops_reports.py, names
  run_day, and the Hive `show_hive` shows holds the day it gave;
- each Seed's Hive, step 11's, ends with the WHERE its "seed" answer gave, here
  `WHERE dt >= '2026-09-01'`;
- each table's conversion/compare.md says "Passed:", or you have read the warning at its top
  and checked that table's rows yourself;
- `project.check()` names no step of the batch;
- the batch is in admin/workflows/convert/finished/;
- if a script ends in a Final query, its table's Table reference has its KIND and WRITE lines,
  you named its Original if its rows are stored in one, and its partitioned_by= names the
  Partition you picked or accepted, so its write() gives no Warning;
- the promote Workflow has written each table in prod.

## Common mistakes

### Converting related scripts one at a time

A table one script writes and another reads is made once, and read in dev, only when both are
in one batch. Give the scripts together, with `files=`, or FILES left [], and keep
EACH_SCRIPT_ITS_OWN_BATCH False.

### Leaving a Decision open

The Workflow waits on each table's open Decisions, each one only you can make, such as a
table's folder or a Script tag's value. Answer each one project.check() names in the decisions
cell: paste the DECISIONS it prints, and fill in each "<FILL IN>".

### Expecting a copy to keep its table's name

A table's copy in dev is named <table>_<the original's database>,
mart.fail_history_ops_reports, so two databases' tables of one name stay apart. To keep the
table's own name, give it before converting, the name alone: in the convert notebook's names
cell, RENAME = {"ops_reports.fail_history": "fail_history"}, which step 3 passes as rename=,
makes mart.fail_history.

### Answering a bare Script tag without its quotes

A bare tag's answer is put exactly where the tag stood, so a date needs its own quotes,
"'2026-09-24'": written 2026-09-24, Hive reads it as a subtraction, 2026 - 9 - 24.
project.write_decisions names that answer and writes nothing for it. A tag inside quotes,
'<PARM="NAME"/>', is answered with no quotes.

### Answering a nightly tag with one day

A day answered in the decisions cell is the day the table is written for, every night after,
until you answer it again. For a day that changes each run, answer it with a Run value's
function, as step 8 does: the Hive sent holds the day itself. If your warehouse lets you send
Hive variables, "'${hivevar:run_day}'" works too, with a line that sets it, SET
hivevar:run_day=..., kept at the top of the script you convert: the table's
session_settings() keeps it, project.run_tables sends it before each write, and
project.write_decisions says whether a line sets it. With no such line, answer it with
hivevar("RUN_DAY", default=run_day) (help(hivevar)): the Toolbox sends its SET line for you,
and export_hive() writes its value beside the .hql for a scheduler to pass.

### Writing the function's name with brackets

Answer a tag with the function itself, `run_day`, never `run_day()`: with brackets, Python
calls it once, as the decisions cell runs, and the answer is that one day. The Workflow's step
3 leaves a date given so unwritten, naming it in its report, and the tag stays open: answer
with the name alone.

### Working on a table converted before 8.4

A table converted before 8.4 keeps its seed() as it was, copying every Partition, with no SEED
for a "seed" answer to fill: the 8.4 Upgrade marks it so. Its tags in strings the Upgrade
writes through tag_text, as 8.4 writes them, so a Run value's function may answer them. To
limit its seed, convert its scripts again as a new batch, with a new name for each table in
RENAME, and remove the old batch once the new one's compare passes, with
`project.remove_conversion` in admin/remove.ipynb, as Giving up a batch, above, does.

### Promoting a table whose compare didn't pass

promote promotes a table whose compare failed, or that wasn't compared, naming it first, since
promoting is your call: prod may then get rows that differ from the original's. Read the
warning at the top of its conversion/compare.md, and fix the table in dev, or check its rows
yourself, before you promote it.

## Next

- [Follow a Workflow](#follow_a_workflow): every Workflow's steps, drawn and listed.
- [Load a History table's past days](#load_a_history_tables_past_days): a History table's
  kind and Seed, for a table with no original.
- [Hand-written Hive with your Table references](#hand_written_hive_with_your_table_references):
  the Unchecked pieces a Conversion leaves, and how to replace them.
"""  # noqa: E501 - the Hive it converts and the files it shows, line for line
