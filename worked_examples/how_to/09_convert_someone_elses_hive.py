"""Convert someone else's Hive

For: Getting started

## Goal

Turn Hive someone else wrote into your own code. Hive is the SQL your warehouse runs.
`onboarding.convert` reads it, and for each table it makes writes one Python file,
`tables/<db>/<table>.py`, a Saved table, one your own Statements write, whose query is built
from the Toolbox's functions. It writes files only: nothing is sent to the warehouse. You answer
what only you can decide in the file itself, look at the rows, write the table in your Dev
Database, the database where you build and check tables, and compare it with the original. What
no Toolbox function writes stays Hive, so you get the rest converted rather than none of it.
From then on you change the table by editing its Python.

## When you'd use it

- If a colleague's script, a scheduler's job or Copilot's Hive makes a table you need to own,
  convert it as the steps below do.
- If the Hive is a SELECT alone, convert makes a table of its rows, as in the steps below.
- If one script reads a table another writes, convert them in one call, as "Several scripts at
  once", below, does.
- If a script holds a Script tag, `<PARM="RUN_DAY"/>`, which a scheduler fills in before Hive
  reads it, convert it as it is: the tag becomes a line you answer.
- If the logic is in an Excel workbook, or you would rather draw it,
  [Convert an Excel workbook](#convert_an_excel_workbook).
- If you have no Project yet, do [Start a Project](#start_a_project) first.

## Steps

### 1. Start from the Project the story leaves

Goal: a Project to convert into, its Dev Database named. Work in your own Project. This page
uses a copy of the Starter Example project, which the download's Example projects page shows
file by file, made in the folder the page runs in by `example_project("starter")`, a line you
leave out in your own Project. Its admin/databases.py names its Dev Database, mart_dev, and the
folder its tables go under; fill in yours, as [Set your Database
settings](#set_your_database_settings) shows, since convert puts each new table there:

>>> example_project("starter")
>>> from pathlib import Path
>>> from sqlglot_composer import Project, onboarding
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> project = Project(".")
>>> project.dev["database"]
'mart_dev'

Done when `project.dev["database"]` is your Dev Database. Then step 2.

### 2. Save the Hive

Goal: the script in a file, as it is. Here it adds up each job's minutes on one day, which its
scheduler puts in place of the Script tag, and its SUM has no name of its own:

The file `minutes_by_job.hql`, after you save it:

    SELECT r.job_id, SUM(r.duration_mins)
    FROM ops.job_runs r
    WHERE r.dt = <PARM="RUN_DAY"/>
    GROUP BY r.job_id

A short query needs no file: give its text in the call, as
`onboarding.convert("minutes_by_job", "SELECT ...", query=query)`.

Done when the file is beside your notebook. Then step 3.

### 3. Convert it

Goal: your own code for the table. At work, run this from admin/onboarding.ipynb, whose "Convert
Hive" cell holds the call. A SELECT names no table, so the first argument does. `query=query`
lets convert read the columns of a source table that has no file in `tables/` yet; it adds that
file too. `database=` names the Database of a table the Hive names without one:

>>> onboarding.convert("minutes_by_job", file="minutes_by_job.hql", query=query, database="ops")
Wrote tables/mart_dev/minutes_by_job.py.
Wrote tables/mart_dev/minutes_by_job.original.hql.
Wrote tables/mart_dev/minutes_by_job.hql.
Wrote tables/mart_dev/minutes_by_job.drawing.json.
mart_dev.minutes_by_job: job_id looks like its Key, from the query, so convert wrote
    key=["job_id"] in tables/mart_dev/minutes_by_job.py.
Lineage state: 2 columns changed (2 added): project.export_lineage_difference() shows them.
tables/mart_dev/minutes_by_job.py: its Decision line COLUMN_1_NAME waits on you (COLUMN_1_NAME =
    None  # Decision: Name the column for "SUM(r.duration_mins)". Replace None with
    "sum_duration_mins" or your own name.). Edit that line. Use project.write_decision(...) only
    for fixed values.
tables/mart_dev/minutes_by_job.py: its Decision line RUN_DAY waits on you (RUN_DAY = None  #
    Decision: Script tag <PARM="RUN_DAY"/>. Use "5" for a number. For a date, keep the single
    quotes in "'2026-09-24'". For a Run value, write run_value(your_function) here in the .py.).
    Edit that line. Use project.write_decision(...) only for fixed values.
Save your answers and start a fresh session in admin/workbench.ipynb. Run its first code cell,
    then print(project.check()).
To replace each .hql with the Hive from its edited .py, run the matching call below.
project.table("mart_dev.minutes_by_job").export()

It says what it wrote, which columns look like the Key, the columns whose values name one row,
and each line that waits on you.

Done when it says `Wrote tables/mart_dev/minutes_by_job.py.` Then step 4.

### 4. Read the file

Goal: know what your code holds. This is the file:

>>> print(Path("tables/mart_dev/minutes_by_job.py").read_text(encoding="utf-8"))
"mart_dev.minutes_by_job, converted from minutes_by_job.hql."
<BLANKLINE>
from sqlglot_composer import (
    AS,
    Clause,
    FROM,
    GROUP_BY,
    INSERT_OVERWRITE,
    SELECT,
    SavedTable,
    Statement,
    WHERE,
    create_table,
    equals,
    script_tag,
    script_tag_answers,
    statement,
    sum_of,
)
from tables.ops.job_runs import job_runs as r
<BLANKLINE>
# For NAME, count only unnamed SELECT items, including those in WITH.
# For TYPE, count every column in the Saved table, in order.
COLUMN_1_NAME = None  # Decision: Name the column for "SUM(r.duration_mins)". Replace None with
    "sum_duration_mins" or your own name.
<BLANKLINE>
minutes_by_job = SavedTable(
    "mart_dev.minutes_by_job",
    columns={
        "job_id": "bigint",
        COLUMN_1_NAME or "sum_duration_mins": "bigint",
    },
    key=["job_id"],
    stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
    location="/data/your_team/dev/mart_dev.db/minutes_by_job",
)
<BLANKLINE>
KIND = "rebuilt"  # it is a query alone, which each write writes whole
WRITE = None
<BLANKLINE>
# Keep Script tag Decisions between the two run_value imports.
# Here run_value saves your function. Each Statement calls it with no arguments.
from sqlglot_composer import script_tag_function as run_value
<BLANKLINE>
# To use the Run day, uncomment the example and replace None on the
# tag's line below with run_value(period_end) in this file.
# import datetime
# from sqlglot_composer import today
#
# def period_end() -> datetime.date:
#     return today()
<BLANKLINE>
RUN_DAY = None  # Decision: Script tag <PARM="RUN_DAY"/>. Use "5" for a number. For a date, keep
    the single quotes in "'2026-09-24'". For a Run value, write run_value(your_function) here in
    the .py.
<BLANKLINE>
TAGS = script_tag_answers({
    "RUN_DAY": RUN_DAY,
})
<BLANKLINE>
# From here on, run_value calls the function and gives a Column for the logic.
from sqlglot_composer import run_value
<BLANKLINE>
r = AS(r, "r")
<BLANKLINE>
<BLANKLINE>
def rows() -> list[Clause]:
    \"\"\"The clauses of the query, which converted() and a write share.\"\"\"
    return [
        SELECT(
            r.job_id,
            AS(sum_of(r.duration_mins), COLUMN_1_NAME or "sum_duration_mins"),
        ),
        FROM(r),
        WHERE(equals(r.dt, script_tag(TAGS["RUN_DAY"]))),
        GROUP_BY(r.job_id),
    ]
<BLANKLINE>
<BLANKLINE>
def converted() -> Statement:
    \"\"\"The query, as the Hive this Conversion was made from writes it.\"\"\"
    return statement(*rows())
<BLANKLINE>
<BLANKLINE>
def create() -> Statement:
    \"\"\"Create mart_dev.minutes_by_job from its Table reference, if it isn't there yet.\"\"\"
    return create_table(minutes_by_job, may_exist=True)
<BLANKLINE>
<BLANKLINE>
def preview() -> Statement:
    \"\"\"The rows write() would save, as a SELECT to run and check first.\"\"\"
    return converted()
<BLANKLINE>
<BLANKLINE>
def write() -> Statement:
    \"\"\"Build the statement that saves the query's rows in mart_dev.minutes_by_job.\"\"\"
    return statement(INSERT_OVERWRITE(minutes_by_job), *rows())
<BLANKLINE>

- KIND says what each write does to the rows before. convert works it out of the Hive: a SELECT
  alone is `"rebuilt"`, each write replacing the whole table. For an INSERT it is `"history"`,
  and WRITE says how: `"replace_partition"`, `"append"`, `"new_rows"` or `"newest_version"`.
- A line ending `# Decision:` with `None` on it waits on you: here the name of the SUM, and the
  day the Script tag stands for.
- run_value is imported twice, and the order matters. Between the two imports, where the Script
  tags' Decision lines are, it saves your function; after the second, it calls the function and
  gives a Column. Keep each line where convert put it.
- TAGS holds each Script tag's answer by the tag's name, and script_tag(...) puts it in
  the query.
- The line that starts with r = AS gives ops.job_runs the short name your Hive gave it, r, so
  the file's Hive says `ops.job_runs AS r`. Before it, r is only Python's name for the table.
- rows() is the query, one Toolbox function for each clause, and create(), preview() and
  write() use it, as in a table you write yourself.

Beside it are `minutes_by_job.hql`, the Hive your code writes; `minutes_by_job.original.hql`,
the Hive you gave; and `minutes_by_job.drawing.json`, its steps as shapes. To see them drawn,
open admin/builder.html in your browser and open that drawing in it.

Done when you have found the two lines that wait. Then step 5.

### 5. Answer each Decision line

Goal: no line left at `None`. Type each answer over its `None` in the file, and save it:

    COLUMN_1_NAME = "minutes"
    RUN_DAY = "'2026-09-24'"

- A column with no name: take the name the comment proposes, or give your own.
- A Script tag: give the Hive that goes in its place. A date on its own needs its own quotes,
  `"'2026-09-24'"`: without them Hive reads 2026 minus 9 minus 24. A tag already inside quotes
  in the Hive, `'<PARM="RUN_DAY"/>'`, is answered without them. Step 9 answers it with a day
  that moves.
- A guessed type, COLUMN_3_TYPE: give the column's Hive type, such as `"string"`.

`project.write_decision` types one in for you, which is how this page does it:

>>> table_name = "mart_dev.minutes_by_job"
>>> project.write_decision(table_name, "COLUMN_1_NAME", "minutes")
>>> project.write_decision(table_name, "RUN_DAY", "'2026-09-24'")
>>> project.check()
Nothing to do: 10 tables checked.

The next two steps need no restart, whatever the printout in step 3 said: a table's own calls,
such as hive() and write(execute), read its file as you last saved it. Step 8's compare does.

Done when `project.check()` names no Decision line of the table. Then step 6.

### 6. Read its Hive, and look at its rows

Goal: proof that the code gives the rows you expect, before anything is written. In
admin/workbench.ipynb, name the table and run the cells; they call these:

>>> minutes_by_job = project.table("mart_dev.minutes_by_job")
>>> text = minutes_by_job.hive()  # -> str
-- 1 of 2
CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.minutes_by_job (
  job_id BIGINT,
  minutes BIGINT,
  PRIMARY KEY (job_id) DISABLE NOVALIDATE
)
STORED AS ORC
LOCATION '/data/your_team/dev/mart_dev.db/minutes_by_job';
<BLANKLINE>
-- 2 of 2
INSERT OVERWRITE TABLE mart_dev.minutes_by_job
SELECT
  r.job_id,
  SUM(r.duration_mins) AS minutes
FROM ops.job_runs AS r
WHERE
  r.dt = '2026-09-24'
GROUP BY
  r.job_id;
>>> minutes_by_job.preview(query)  # -> DataFrame
   job_id  minutes
0       1       50
1       2       20
2       3       30

Done when the rows are the ones the script gives. Then step 7.

### 7. Write it in your Dev Database

Goal: the table's rows in the warehouse. create(execute) makes the table, once, and
write(execute) writes its rows. The Example database can't be written to, so here each prints
the first line it was sent:

>>> minutes_by_job.create(execute)
execute: CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.minutes_by_job (
Sent create() of tables/mart_dev/minutes_by_job.py. If mart_dev.minutes_by_job was there
    already, it is as it was, its file format too: project.check(query) compares that with the
    file's.
Next, check the table's rows with its preview(query), then save them with its write(execute).
Lineage state: 3 columns changed (1 own, 1 added, 1 removed): project.export_lineage_difference()
    shows them.
>>> minutes_by_job.write(execute)
execute: INSERT OVERWRITE TABLE mart_dev.minutes_by_job

Done when both run with no error. Then step 8.

### 8. Compare it with the original

Goal: proof that your table holds what the script's does. `onboarding.compare` runs the original
query, its tags filled in from your Decision lines, and compares its rows with your table's as
they are stored. If the script writes a table of its own, it compares with that table instead,
on the last Partition both have. At work, pass your `query`. The Example database kept nothing
of step 7, so this page's `query_in_dev` answers with the rows that would be there:

compare uses the table as this notebook first imported it, which convert did before your
answers. So restart the kernel first, or run compare from a notebook you open now, such as
admin/workbench.ipynb. This page can't restart, so it drops the old import instead:

>>> import sys
>>> del sys.modules["tables.mart_dev.minutes_by_job"]
>>> minutes_by_job = project.table("mart_dev.minutes_by_job")
>>> stored = ("(SELECT job_id, SUM(duration_mins) AS minutes FROM ops.job_runs "
...           "WHERE dt = '2026-09-24' GROUP BY job_id)")
>>> def query_in_dev(hive: str) -> object:
...     return query(hive.replace("mart_dev.minutes_by_job", stored))
>>> onboarding.compare(minutes_by_job, query=query_in_dev)
mart_dev.minutes_by_job passed, every row: it has no Partitions. See
    tables/mart_dev/minutes_by_job.compare.md.
>>> report = Path("tables/mart_dev/minutes_by_job.compare.md").read_text(encoding="utf-8")
>>> print(next(line for line in report.splitlines() if line.startswith("The Statement and")))
The Statement and the original give the same rows: 3 rows each.

If they differ, the report shows rows only one side has. Fix the logic in the `.py`, write the
table, restart the kernel and compare again.

Comparing is yours to skip: nothing waits on it.

Done when it says passed. Then step 9.

### 9. Give the tag a day that moves

Goal: the right day each time the table is written. A day typed in is the day it is written for
until you change it. A Run value is a function of yours, called each time a Statement is built,
and the Hive holds what it gives. The file has one ready, as a comment, just above the tag's
line. Take off its `#`s, then name it on the tag's line, as RUN_DAY = run_value(period_end):

    import datetime
    from sqlglot_composer import today

    def period_end() -> datetime.date:
        return today()

Write the function's name with no brackets after it: run_value(period_end()) would call it once
and keep that day. A date needs no quotes here. This page makes that edit, and shows the Hive on
2026-09-25, which is today on this page:

>>> file = Path("tables/mart_dev/minutes_by_job.py")
>>> code = file.read_text(encoding="utf-8")
>>> for line in ("import datetime", "from sqlglot_composer import today",
...              "def period_end() -> datetime.date:", "    return today()"):
...     code = code.replace(f"# {line}\\n", f"{line}\\n")
>>> code = code.replace("RUN_DAY = \\"'2026-09-24'\\"", "RUN_DAY = run_value(period_end)")
>>> character_count = file.write_text(code, encoding="utf-8")
>>> text = minutes_by_job.hive()
-- 1 of 2
CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.minutes_by_job (
  job_id BIGINT,
  minutes BIGINT,
  PRIMARY KEY (job_id) DISABLE NOVALIDATE
)
STORED AS ORC
LOCATION '/data/your_team/dev/mart_dev.db/minutes_by_job';
<BLANKLINE>
-- 2 of 2
INSERT OVERWRITE TABLE mart_dev.minutes_by_job
SELECT
  r.job_id,
  SUM(r.duration_mins) AS minutes
FROM ops.job_runs AS r
WHERE
  r.dt = '2026-09-25'
GROUP BY
  r.job_id;

In a Scheduled run, a notebook a scheduler runs, `today()` is the day being run, so the same
line catches up days that were missed: [Schedule a run](#schedule_a_run).

Done when the Hive names the day the function gave. Then step 10.

### 10. Keep its Hive, and promote it

Goal: the table others read, in your Prod Database. export() writes the `.hql` again from your
edited code, and promote() copies the table's file to `tables/mart_prod/`, its Database's name
changed. It names what is still open or failed to compare, and carries on: the choice is yours.

>>> minutes_by_job.export()
Wrote minutes_by_job.hql beside minutes_by_job.py, the Hive of 2 steps, in the order they are
    sent: create() and write().
Lineage state: 2 columns changed (2 own): project.export_lineage_difference() shows them.
>>> minutes_by_job.promote()
Wrote tables/mart_prod/minutes_by_job.py.
No Scheduled run imports tables/mart_dev/minutes_by_job.py.
Lineage state: 2 columns changed (2 added): project.export_lineage_difference() shows them.

Then create and write mart_prod.minutes_by_job as step 7 did the dev one. [Keep the Project in
order](#keep_the_project_in_order) says more of promoting.

Done when tables/mart_prod/minutes_by_job.py is there. Then check it worked, below.

### Several scripts at once

Give scripts that read each other's tables in one call, in any order: `files=[...]`, or
`files=[]` for every .hql file beside the notebook. Here the ops team's nightly script keeps the
day's failed runs in a temporary table, then counts the day's alerts two ways from one FROM; the
weekly one adds each failed job to a history it reads itself:

The file `daily.hql`, after you save it:

    SET hive.exec.parallel=true;
    DROP TABLE IF EXISTS ops_reports.failed_runs;
    CREATE TEMPORARY TABLE ops_reports.failed_runs AS
    SELECT r.run_id, r.job_id, r.dt
    FROM ops.job_runs r
    WHERE r.dt = '2026-09-24' AND r.status = 'FAILED';
    FROM ops.run_alerts a
    INSERT OVERWRITE TABLE ops_reports.alerts_by_severity PARTITION (dt='2026-09-24')
      SELECT a.severity, COUNT(*) AS alerts WHERE a.dt = '2026-09-24' GROUP BY a.severity
    INSERT OVERWRITE TABLE ops_reports.alerted_runs PARTITION (dt='2026-09-24')
      SELECT a.run_id, COUNT(*) AS alerts WHERE a.dt = '2026-09-24' GROUP BY a.run_id;

The file `weekly.hql`, after you save it:

    CREATE TABLE IF NOT EXISTS ops_reports.fail_history (job_id BIGINT, fails BIGINT)
    PARTITIONED BY (dt STRING) STORED AS ORC;
    INSERT INTO TABLE ops_reports.fail_history PARTITION (dt='2026-09-24')
    SELECT f.job_id, COUNT(*) AS fails
    FROM ops_reports.failed_runs f
    WHERE f.job_id NOT IN (SELECT h.job_id FROM ops_reports.fail_history h WHERE h.dt = '2026-09-24')
    GROUP BY f.job_id;

>>> onboarding.convert("ops_reports", files=["daily.hql", "weekly.hql"], query=query,
...                    rename={"ops_reports.fail_history": "fail_history"})
Wrote tables/mart_dev/alerts_by_severity_ops_reports.py.
Wrote tables/mart_dev/alerts_by_severity_ops_reports.original.hql.
Wrote tables/mart_dev/alerts_by_severity_ops_reports.hql.
Wrote tables/mart_dev/alerts_by_severity_ops_reports.drawing.json.
mart_dev.alerts_by_severity_ops_reports: severity and dt look like its Key, from the query, so
    convert wrote key=["severity", "dt"] in tables/mart_dev/alerts_by_severity_ops_reports.py.
Wrote tables/mart_dev/alerted_runs_ops_reports.py.
Wrote tables/mart_dev/alerted_runs_ops_reports.original.hql.
Wrote tables/mart_dev/alerted_runs_ops_reports.hql.
Wrote tables/mart_dev/alerted_runs_ops_reports.drawing.json.
mart_dev.alerted_runs_ops_reports: run_id and dt look like its Key, from the query, so convert
    wrote key=["run_id", "dt"] in tables/mart_dev/alerted_runs_ops_reports.py.
Wrote tables/mart_dev/fail_history.py.
Wrote tables/mart_dev/fail_history.original.hql.
Wrote tables/mart_dev/fail_history.hql.
Wrote tables/mart_dev/fail_history.drawing.json.
mart_dev.fail_history: no column looks like its Key, from the query. If you know which columns
    tell its rows apart, add them as key=[...] in tables/mart_dev/fail_history.py.
Lineage state: 9 columns changed (9 added): project.export_lineage_difference() shows them.
tables/mart_dev/alerts_by_severity_ops_reports.py: its Decision line COLUMN_3_TYPE waits on you
    (COLUMN_3_TYPE = None  # Decision: Hive type for "dt". Replace None with its type, such as
    "bigint". Until then the table uses "string".). Edit that line. Use
    project.write_decision(...) only for fixed values.
tables/mart_dev/alerted_runs_ops_reports.py: its Decision line COLUMN_3_TYPE waits on you
    (COLUMN_3_TYPE = None  # Decision: Hive type for "dt". Replace None with its type, such as
    "bigint". Until then the table uses "string".). Edit that line. Use
    project.write_decision(...) only for fixed values.
tables/mart_dev/fail_history.py: its Decision line REVIEWED waits on you (REVIEWED = None  #
    Decision: weekly.hql line 3 is kept as an Unchecked statement: no condition function writes
    IN (SELECT ...): SEMI_JOIN(...) writes it as a join; and an Unchecked expression can't hold
    it, as it reads a table of its own. The Toolbox skips its Guards for it. Check the Hive in
    converted() and write(). If needed, fix both copies or correct the input and convert again.
    Then set REVIEWED = True.). Edit that line. Use project.write_decision(...) only for fixed
    values.
Save your answers and start a fresh session in admin/workbench.ipynb. Run its first code cell,
    then print(project.check()).
To replace each .hql with the Hive from its edited .py, run the matching call below.
project.table("mart_dev.alerts_by_severity_ops_reports").export()
project.table("mart_dev.alerted_runs_ops_reports").export()
project.table("mart_dev.fail_history").export()

- Each table a script writes is a file of its own. It is named for its table and the Database it
  came from, alerted_runs_ops_reports, so two Databases' tables of one name stay apart, unless
  `rename=` gives it a name.
- The temporary table is written only so the next statement can read it, a Staging table, so its
  query goes inside the one that reads it. `staging={"ops_reports.failed_runs": "keep"}` keeps
  it as a table of its own.
- The SET line becomes the settings each table's write sends first. The DROP becomes nothing.
- fail_history stays Hive, whole: its WHERE holds a query, which no Toolbox function writes. Its
  file gives the text through unchecked_hive(...), an Unchecked statement, one the Toolbox sends
  as it is and doesn't check. Read it, in converted() and in write(), then answer
  `REVIEWED = True`. [Hand-written Hive with your tables'
  columns](#hand_written_hive_with_your_table_references) shows how to replace such a piece.

### Converting again

Run again, such as after the script changed, convert stops before it writes over any file. It
writes nothing, lists every file at once, and prints an OVERWRITE for you to answer:

>>> onboarding.convert("minutes_by_job", file="minutes_by_job.hql", query=query, database="ops")
Traceback (most recent call last):
...
FileExistsError:
  What happened:  convert("minutes_by_job", ...) would write over
    tables/mart_dev/minutes_by_job.drawing.json, tables/mart_dev/minutes_by_job.hql,
    tables/mart_dev/minutes_by_job.original.hql and tables/mart_dev/minutes_by_job.py. It wrote
    nothing.
  Why it matters: The OVERWRITE dictionary below selects "overwrite" for each unanswered file.
    This moves the old file to admin/removed/ before replacing it. If you keep the .py and
    replace the .hql, convert exports the Hive from the .py you kept. A new .original.hql comes
    from the input script.
  Usual fix:      Copy the dictionary into your code before the call. Change "overwrite" to
    "keep" for each file you want to leave alone. Then run the call with overwrite=OVERWRITE.
  Opt-out:        Skip this call to leave everything as it is.
<BLANKLINE>
OVERWRITE = {
    "tables/mart_dev/minutes_by_job.drawing.json": "overwrite",
    "tables/mart_dev/minutes_by_job.hql": "overwrite",
    "tables/mart_dev/minutes_by_job.original.hql": "overwrite",
    "tables/mart_dev/minutes_by_job.py": "overwrite",
}

Copy it into your notebook and answer each file, then run the call with overwrite=OVERWRITE:

- `"overwrite"`: the old file goes to `admin/removed/`, and the new one is written;
- `"keep"`: the file stays as you left it. Keep a `.py` you edited and overwrite its `.hql`, and
  the `.hql` is written from the `.py` you kept.

### Giving up a conversion

A table's remove() moves its file, and everything convert wrote beside it, to `admin/removed/`:

>>> project.table("mart_dev.fail_history").remove()
Moved tables/mart_dev/fail_history.py to admin/removed/20260925-090000-mart_dev.fail_history/.
Moved tables/mart_dev/fail_history.hql to admin/removed/20260925-090000-mart_dev.fail_history/.
Moved tables/mart_dev/fail_history.original.hql to
    admin/removed/20260925-090000-mart_dev.fail_history/.
Moved tables/mart_dev/fail_history.drawing.json to
    admin/removed/20260925-090000-mart_dev.fail_history/.
mart_dev.fail_history in the warehouse stays as it is.
Lineage state: 3 columns changed (3 removed): project.export_lineage_difference() shows them.

The table in the warehouse, if you created it, stays: drop it first, as
[Change and clean up a Saved table](#change_and_clean_up_a_saved_table) shows.

## Check it worked

The table's files are side by side:

>>> sorted(path.name for path in Path("tables/mart_dev").glob("minutes_by_job.*"))
['minutes_by_job.compare.md', 'minutes_by_job.drawing.json', 'minutes_by_job.hql',
    'minutes_by_job.original.hql', 'minutes_by_job.py']

Before you go on, check that:

- `project.check()` names no Decision line of the table;
- the table's `.compare.md` says Passed, or you have checked its rows yourself;
- the `.hql` was exported after your last edit of the `.py`.

## Common mistakes

### Converting related scripts one at a time

A table one script writes and another reads is known to both only when they are in one call.
Give them together, with `files=`.

### Sending the table with a tag unanswered

Until each tag has its answer, `hive()` shows the tag in its place, and create(execute),
write(execute) and compare stop, sending nothing. Answer it in the file, as step 5 does.

### Answering a tag through write_decision with a function

`project.write_decision(...)` writes a fixed value, so `"run_value(period_end)"` would be saved
as text. Write a Run value in the file yourself, as step 9 does.

### Editing the .hql

`minutes_by_job.hql` is written from the `.py`, so an edit there is gone at the next export().
Edit the `.py`. Leave `minutes_by_job.original.hql` alone, as compare reads it.

## Next

- [Schedule a run](#schedule_a_run): write your tables each day, and catch up missed ones.
- [Convert an Excel workbook](#convert_an_excel_workbook): the same, from a workbook or a
  drawing.
- [Hand-written Hive with your tables' columns](#hand_written_hive_with_your_table_references):
  the Unchecked pieces a conversion leaves, and how to replace them.
"""  # noqa: E501 - the Hive it converts and the files it shows, line for line
