"""Find what changed a column

For: Intermediate

## Goal

Find why a column's numbers moved when its own Statement didn't change. A column's own logic
is how its own Statement makes it, with the rows that count for it: the WHERE, JOIN ON, GROUP BY
and HAVING on its way. Its Effective logic is that logic followed through every Saved table it
reads, down to the tables the Project doesn't write. So a change up the chain changes its
Effective logic, while its own file stays the same. The Lineage state,
admin/lineage/lineage_state.csv, records each column's own logic and Effective logic, a row each
time one changes; the Lineage difference shows what changed between two recordings, each column
marked an Own change or an Inherited change, with the chain down to where it came from and when
your table was first written with its new logic.

## When you'd use it

- If a number moved and nothing in its own table's file changed, export the Lineage difference
  for its table, as step 5 does: it names the change up the chain.
- If you changed a table or a Building block by hand, export a table that reads it, as step 3
  does: that records the whole Project.
- If you want to know when the new numbers reached your table, read its "First written with
  this logic" line, as step 5 shows. It comes from admin/log.csv, which keeps each Statement the
  Toolbox sends from your Project.
- If you want the state itself, to filter in Excel or pandas, open
  admin/lineage/lineage_state.csv: one row per change, never rewritten.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project whose Saved tables read one another, with its Lineage state recorded. Work in
your own Project, at its top. This page works in a copy of the Intermediate Example project,
which the download's Example projects page shows file by file: `example_project("intermediate")`
makes that copy in the folder the page runs in. It is a line of this page alone, not a Toolbox
name, as `conn` is this page's connection: in your own Project leave it out.

>>> example_project("intermediate")
>>> from sqlglot_composer import Project, lineage
>>> from warehouse import connect, execute, query
>>> connect(conn)
>>> project = Project(".")

Each action that changes a table has recorded the Lineage state already. Here
mart_dev.job_day_facts reads ops.job_events, and mart_dev.team_days reads
mart_dev.job_day_facts.

Done when the folder you work in holds admin/lineage/lineage_state.csv. Then step 2.

### 2. Change a source table's Alias, and no Saved table

Goal: a change none of the Saved tables' files shows. mart_dev.job_day_facts counts a run's
minutes on the event that ends it, which ops.job_events' file names with its Alias ends_a_run.
Your team now counts a retry as the end of a run too: one word in one file, and neither
job_day_facts.py nor team_days.py changes. An Alias is written into the Hive of each Statement
that uses it, so changing it is an Own change of each column that uses it,
mart_dev.job_day_facts.minutes here, and an Inherited change of each column that reads that one.

The file `tables/ops/job_events.py`, after you edit it:

    \"\"\"ops.job_events - one row per event of a run: start, retry, finish or fail.

    Why: every other file reads the table through this one, so each column they name, and the key
    each join and count relies on, where it has one, is checked as the Statement is built.

    onboarding.add_table wrote this file from the table's DESCRIBE. What the warehouse doesn't say
    was then filled in by hand: this docstring, the key and does_not_add_up.
    \"\"\"

    from sqlglot_composer import Table, is_in

    job_events = Table(
        "ops.job_events",
        columns={
            "event_id": "bigint",
            "job_id": "bigint",
            "event_type": "string",
            "minutes": "int",
            "dt": "string",
        },
        descriptions={
            "event_type": "start / finish / retry / fail",
            "minutes": "minutes since the run started",
        },
        partitioned_by=["dt"],
        key=["event_id"],  # filled in by hand
        # filled in by hand: none of the columns is an average, a ratio or a distinct count
        does_not_add_up=[],
    )

    # Aliases: this table's own names for a column or a condition
    ends_a_run = is_in(job_events.event_type, ["finish", "fail", "retry"])

Done when the file is saved. Then step 3.

### 3. Record it

Goal: the change in the Lineage state. A table's export() writes its `.hql` again and records
every table of the Project, each read as it is on disk now:

>>> job_day_facts = project.table("mart_dev.job_day_facts")
>>> job_day_facts.export()
Wrote job_day_facts.hql beside job_day_facts.py, the Hive of 2 steps, in the order they are sent:
    create() and write().
Lineage state: 6 columns changed (3 own, 3 inherited): project.export_lineage_difference() shows
    them.

An own change is one whose own logic, through the Building block, now holds 'retry'; an
inherited one has the same logic as before, over something that changed. Recording reads only
files, and never reaches the warehouse.

Done when the line counts the changes. Then step 4.

### 4. Write the table

Goal: the new logic in the warehouse. A table's numbers change only when it is written next:

>>> job_day_facts.write(execute)
execute: SET hive.exec.dynamic.partition=true
execute: SET hive.exec.dynamic.partition.mode=nonstrict
execute: WITH events_per_job AS (

Done when execute has been given its write. Then step 5.

### 5. Export the Lineage difference

Goal: where and when mart_dev.team_days changed. `tables=` keeps the page to that table and
every chain that reaches it. It compares the newest recording with the one before; give `since=`
a time or a commit to see every change since:

>>> for line in lineage.export_lineage_difference(project.root, tables="mart_dev.team_days"):
...     print(line)
Wrote admin/lineage/20260925-090000-difference.html and its Markdown twin,
    20260925-090000-difference.md: 2 tables changed, since the recording of 2026-09-25 07:00:00,
    to the newest, of 2026-09-25 09:00:00: 2 columns (1 own, 1 inherited).

It counts 2 tables though `tables=` named one: mart_dev.job_day_facts is on its chain.

Open the HTML page: each table is a box, one with an Own change in one colour, one with only an
Inherited change in another, and a click on a box opens its columns beside the drawing. Its
Markdown twin holds the same sections; these lines of it answer the question:

>>> from pathlib import Path
>>> twin = Path("admin/lineage/20260925-090000-difference.md").read_text(encoding="utf-8")
>>> for line in twin.splitlines():
...     if line.startswith(("## ", "- `", "First written", "Not written")):
...         print(line.lstrip("# ").split(": 20")[0])
`mart_dev.job_day_facts`: own change
First written with this logic
`mart_dev.team_days`: inherited change only
Not written since the change (admin/log.csv).
- `mart_dev.team_days.minutes` ← `mart_dev.job_day_facts.minutes`

mart_dev.team_days.minutes changed only through what it reads: its chain runs to
mart_dev.job_day_facts.minutes, whose own logic changed. mart_dev.team_days isn't written since,
so its numbers change at its next write.

Done when the page names mart_dev.job_day_facts.minutes as the change mart_dev.team_days comes
from. Then check it worked, below.

## Check it worked

Before you go on, check that:

- admin/lineage/lineage_state.csv's last rows are step 3's recording: an own row for
  mart_dev.job_day_facts.minutes, and inherited rows naming it in their because column;
- the difference page names each changed table, its chain, and when it was first written with
  its new logic.

## Common mistakes

### Reading the table's own Hive

mart_dev.team_days's .hql, its own Hive, is the same before and after, since its own logic
didn't change: its Effective logic did. Read the Lineage difference to find a change up the
chain.

### Forgetting to export after an edit

A change is recorded at the next recording, so a difference dates it then, not when you made it.
Export a table when you change it. `project.check()` names a `.hql` older than its `.py`.

### Expecting a Scheduled run to record

A Scheduled run, the notebook a scheduler runs, records nothing when it runs: it only builds its
Statements and sends them.

### Expecting a new day's value to show as a change

A Run value, a function of yours called as a Statement is built, is recorded as its function and
what it was given, never the value it gave, so a write on a new day is no change. A change to
the function is.

## Next

- [Follow lineage](#follow_lineage): a table's Lineage, column by column, and the Project's
  page.
- [Review and test a change](#review_and_test_a_change): check a change before you write it.
"""  # noqa: E501 - what a step prints or writes, shown as it is
