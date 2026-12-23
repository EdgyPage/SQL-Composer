"""Follow lineage

For: Getting started

## Goal

See where each column comes from: the table columns that feed it, the conditions that decide
which rows count towards it, and the Hive that ran. A Statement is one query; its Lineage is the
record of which table columns feed each of its output columns. `export_lineage` writes one
Statement's Lineage as two files, an HTML page to explore in your browser, where a click on a
box opens what it holds, and a Markdown file, its text alone, to read anywhere. A Saved table, a
table of your own that your Statements write, draws its own with `lineage()`. Last, you draw the
whole Project, every table and what reads it, and what changed since you last looked.

## When you'd use it

- If you hand someone a number, export its Lineage first, so you can answer "where does this
  come from?" by pointing at the files.
- If a number looks wrong, click its box on the HTML page, or find it in the Markdown file:
  each lists every condition that decides which rows count towards it, from every step, in
  one place.
- If a Saved table's logic changes, draw its Lineage again: each is kept, beside the ones
  before, to compare.
- If you are about to change a table, draw the Project first, as step 7 does: it shows every
  table that reads it.
- If a step of a table is done in pandas, [Declare a change made in
  Python](#declare_a_change_made_in_python) keeps the Lineage going through it.

## Steps

### 1. Set up the Project the last how-to left

Goal: a Project with the source tables and the Building block the steps read. A Building block
is a piece of your own code reused across tables, here a Derived table, a named Statement
another Statement reads from. [Save a table](#save_a_table) left the Project with its source
tables, its Building block and one Saved table. The calls below make the parts this how-to reads
again; in your own Project, leave them out:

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
>>> project = Project(".")
>>> project.new_block("runs_per_job")
Wrote building_blocks/runs_per_job.py, from admin/templates/building_block.py:
fill in its <...> and TODO lines.

The file `admin/databases.py`, after you fill it in:

    \"\"\"databases - the settings of the two Databases you own: DEV, where
    you build and check tables, and PROD, where tables other people rely on are written.\"\"\"

    DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev"}
    PROD = {"database": "mart_prod", "location_root": "/data/your_team/prod"}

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

Then import the two tables:

>>> from tables.ops.job_runs import job_runs
>>> from tables.ops.jobs import jobs

Done when the two imports run without an error. Then step 2.

### 2. Build a Statement to follow

Goal: a Statement whose result you want to trace. This one counts each team's runs, and their
failed runs, over two days:

>>> team_runs = statement(  # -> Statement
...     SELECT(
...         jobs.team,
...         AS(count_rows(), "runs"),
...         AS(count_rows(where=equals(job_runs.status, "FAILED")), "failed_runs"),
...     ),
...     FROM(job_runs),
...     JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id)),
...     WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
...     GROUP_BY(jobs.team),
... )
>>> run_query(team_runs, query)  # -> DataFrame
      team  runs  failed_runs
0     data     4            0
1  finance     5            2

Done when the result shows the teams data and finance. Then step 3.

### 3. Export its Lineage

Goal: the Statement's Lineage, as two files. `export_lineage` takes the Statement itself, its
Hive and its result aside. It writes the two files and gives back their paths, the HTML page
first. Nothing is sent to the warehouse: the Lineage is worked out from the Statement alone.

The files go in a folder named lineage, beside the notebook you run it from. Their names are the
same but for `.html` and `.md`: the time it ran, such as `20260925-090000` for 09:00:00 on
2026-09-25, so each export gets a name of its own; the git commit of your scripts, here pinned
to `1a2b3c4` (`"nogit"` outside a git repository); the notebook's name; and the name of the
variable that holds the Statement, here `team_runs`. So put a Statement in a variable with a
meaningful name before you export it.

`to=`, such as `to="lineage/team_runs.html"`, names the files instead, replacing the last ones
of that name.

>>> html_file, markdown_file = export_lineage(team_runs)  # -> tuple[Path, Path]
>>> markdown_file.name  # -> str
'20260925-090000_1a2b3c4_lineage_notebook_team_runs.md'
>>> markdown_file.parent.name  # -> str
'lineage'

Done when the Markdown file is in lineage/, named for `team_runs`. Then step 4.

### 4. Read the Lineage

Goal: where each column of the result comes from. Open the HTML page in your browser; it needs
no internet. It draws each table read as a group holding the columns the Statement uses: a
solid arrow carries a value, and a dotted one carries a column into a condition. Click a box,
or press Tab until it is outlined and press Enter, to light up every column it comes from,
every condition that decides its rows and everything it feeds, and to open a panel on the
right. Escape, or a click on empty space, closes it. The panel shows, for a calculated
column, the column first, then its Statement's section, `team_runs`:

- what it reads and writes, here `ops.job_runs` and `ops.jobs`, and no table: its rows come
  back to you; then any Run values it holds, and any Session settings sent before it;
- Hive as submitted: the Hive `run_query` or `run_execute` sends, whole, its long lines
  wrapped, with a Copy button;
- Calculated columns: each column worked out rather than copied, here `"runs"` and
  `"failed_runs"`, with a small tree down to the table columns it reads (`"failed_runs"` reads
  `job_runs.status`), its Rows that count, every condition that decides which rows count
  (here the two days in WHERE, and the match in JOIN's `ON=`; when a number looks wrong, look
  here first), and what one row stands for, from GROUP_BY;
- Copied columns: `"team"`, from `jobs.team`;
- Keys: which columns tell the rows apart, here `"team"`; a table's Key is the columns whose
  values name exactly one row.

The Markdown file is the same sections as text, with no drawing, to read anywhere, such as
in a review: every line of it is on the HTML page too.

Done when you can name the condition that decides which rows `"failed_runs"` counts. Then
step 5.

### 5. Add two Saved tables, one reading the other

Goal: Saved tables whose Lineage the next steps draw. mart_dev.daily_job_runs saves each job's
runs, failed runs and minutes per day, from the Building block. mart_dev.team_day adds up each
team's day from what mart_dev.daily_job_runs saved: it imports that table from its file, as it
imports any other. Add and fill in each as [Save a table](#save_a_table) does; here they are
filled in, as in the Starter Example project, a Project made for the Example database:

>>> onboarding.add_table("mart_dev.daily_job_runs")
Wrote tables/mart_dev/daily_job_runs.py.
...
>>> onboarding.add_table("mart_dev.team_day")
Wrote tables/mart_dev/team_day.py.
...

The file `tables/mart_dev/daily_job_runs.py`, after you fill it in:

    \"\"\"mart_dev.daily_job_runs - one row per job and day: runs, failed runs and minutes.

    Why: it saves these numbers once a day, so mart_dev.team_day and anyone else can read them
    without counting every run again.
    \"\"\"

    from sqlglot_composer import (
        FROM, INSERT_OVERWRITE, SELECT, Clause, SavedTable, Statement, create_table, equals,
        statement,
    )
    from building_blocks.runs_per_job import runs_per_job
    from tables.ops.job_runs import job_runs

    daily_job_runs = SavedTable(
        "mart_dev.daily_job_runs",
        columns={
            "job_id": "bigint",
            "runs": "bigint",
            "failed_runs": "bigint",
            "minutes": "bigint",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["job_id", "dt"],
        stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
        location="/data/your_team/dev/mart_dev.db/daily_job_runs",  # its own folder
        descriptions={
            "runs": "every run of the job that day, TEST runs among them",
            "failed_runs": "its runs whose status is FAILED",
            "minutes": "the minutes of all the job's runs that day",
            "dt": "the day of the runs, as yyyy-MM-dd",
        },
    )

    KIND = "history"  # the days a write doesn't hold stay as they were
    WRITE = "replace_partition"  # the days it holds are replaced


    # The rows write() reads: change it to write others.
    READS = equals(job_runs.dt, "2026-09-24")


    def create() -> Statement:
        \"\"\"Create mart_dev.daily_job_runs, if it isn't there yet:
        may_exist=True writes CREATE EXTERNAL TABLE IF NOT EXISTS, so it never changes a table
        that is there.\"\"\"
        return create_table(daily_job_runs, may_exist=True)


    def rows() -> list[Clause]:
        \"\"\"The clauses preview and write share: each job's numbers for each dt of the rows READS
        picks, from the Building block. dt comes last in SELECT: INSERT_OVERWRITE(daily_job_runs)
        writes the rows into the Partitions their dt names, PARTITION(dt), and replaces only
        those. The workbench's hive() cell prints the Hive it makes.\"\"\"
        per_job = runs_per_job(READS)
        return [
            SELECT(per_job.job_id, per_job.runs, per_job.failed_runs, per_job.minutes, per_job.dt),
            FROM(per_job),
        ]


    def preview() -> Statement:
        \"\"\"The rows write() would save, as a SELECT to run and check first.\"\"\"
        return statement(*rows())


    def write() -> Statement:
        \"\"\"Save the rows, replacing whatever the Partitions they fill held, so sending it
        twice leaves the same rows, not twice as many.\"\"\"
        return statement(INSERT_OVERWRITE(daily_job_runs), *rows())

The file `tables/mart_dev/team_day.py`, after you fill it in:

    \"\"\"mart_dev.team_day - one row per team and day: runs, failed runs and minutes.

    Why: it saves each team's day, made from what mart_dev.daily_job_runs saved, so a Statement
    about teams reads a few rows instead of every run.
    \"\"\"

    from sqlglot_composer import (
        AS, FROM, GROUP_BY, INSERT_OVERWRITE, JOIN, SELECT, WHERE, Clause, Condition,
        SavedTable, Statement, create_table, equals, statement, sum_of,
    )
    from building_blocks.runs_per_job import runs_per_job
    from tables.mart_dev.daily_job_runs import daily_job_runs
    from tables.ops.job_runs import job_runs
    from tables.ops.jobs import jobs

    team_day = SavedTable(
        "mart_dev.team_day",
        columns={
            "team": "string",
            "runs": "bigint",
            "failed_runs": "bigint",
            "minutes": "bigint",
            "dt": "string",
        },
        partitioned_by=["dt"],
        key=["team", "dt"],
        stored_as="ORC",  # "ORC" or "PARQUET": choose before create()
        location="/data/your_team/dev/mart_dev.db/team_day",  # its own folder
        descriptions={
            "team": "the team that owns the jobs",
            "dt": "the day, as yyyy-MM-dd",
        },
    )

    KIND = "history"  # the days a write doesn't hold stay as they were
    WRITE = "replace_partition"  # the days it holds are replaced


    # The rows write() reads: change it to write others.
    READS = equals(daily_job_runs.dt, "2026-09-24")


    def create() -> Statement:
        \"\"\"Create mart_dev.team_day, if it isn't there yet.\"\"\"
        return create_table(team_day, may_exist=True)


    def rows() -> list[Clause]:
        \"\"\"The clauses preview and write share: each team's numbers for each dt of the rows READS
        picks, from daily_job_runs, the table in FROM, whose dt comes last in SELECT:
        INSERT_OVERWRITE writes the rows into the Partitions their dt names.\"\"\"
        return [
            SELECT(
                jobs.team,
                AS(sum_of(daily_job_runs.runs), "runs"),
                AS(sum_of(daily_job_runs.failed_runs), "failed_runs"),
                AS(sum_of(daily_job_runs.minutes), "minutes"),
                daily_job_runs.dt,
            ),
            FROM(daily_job_runs),
            JOIN(jobs, ON=equals(jobs.job_id, daily_job_runs.job_id)),
            WHERE(READS),
            GROUP_BY(jobs.team, daily_job_runs.dt),
        ]


    def preview() -> Statement:
        \"\"\"The rows write() would save, as a SELECT to run and check first.\"\"\"
        return statement(*rows())


    def write() -> Statement:
        \"\"\"Save the rows, once mart_dev.daily_job_runs has written them.\"\"\"
        return statement(INSERT_OVERWRITE(team_day), *rows())


    def team_runs_from_job_runs(reads: Condition) -> Statement:
        \"\"\"Each team's runs, failed runs and minutes for the rows of ops.job_runs `reads` picks,
        such as equals(job_runs.dt, "2026-09-24"), through the Building block mart_dev.daily_job_runs
        reads: so it runs on the Example database, and at work checks a day that table hasn't
        saved yet.\"\"\"
        per_job = runs_per_job(reads)
        return statement(
            SELECT(
                jobs.team,
                AS(sum_of(per_job.runs), "runs"),
                AS(sum_of(per_job.failed_runs), "failed_runs"),
                AS(sum_of(per_job.minutes), "minutes"),
            ),
            FROM(per_job),
            JOIN(jobs, ON=equals(jobs.job_id, per_job.job_id)),
            GROUP_BY(jobs.team),
        )

>>> project.check()
Nothing to do: 4 tables checked.

Done when `project.check()` says `Nothing to do`. Then step 6.

### 6. Draw a Saved table's Lineage

Goal: where each column a table saves comes from, beside its file. `lineage()` draws the table's
write() into `tables/<db>/lineage/`, named by the time and the table, and gives back the two
paths, the HTML page first:

>>> daily_job_runs = project.table("mart_dev.daily_job_runs")
>>> html_file, markdown_file = daily_job_runs.lineage()  # -> tuple[Path, Path]
>>> markdown_file.name  # -> str
'20260925-090000-daily_job_runs.md'

Each call adds a pair, so the folder keeps the table's history, oldest first. The page draws the
Building block as a group of its own, named `"runs_per_job"` as the block names it:
`"failed_runs"` is counted there, from `job_runs.status`, and copied into the table. Below, it
draws the table's shapes, each table it reads, each Derived table and each join, as the builder,
admin/builder.html, draws them.

A table that reads another Saved table stops at it: team_day's Lineage says its numbers come
from mart_dev.daily_job_runs, and that table's own Lineage says the rest. To see both in one
page, give `export_lineage` the two writes, each in a variable named for it. logic.write() gives
the Statement the file's write() makes:

>>> write_daily = daily_job_runs.logic.write()  # -> Statement
>>> write_team = project.table("mart_dev.team_day").logic.write()  # -> Statement
>>> html_file, markdown_file = export_lineage(write_daily, write_team)
>>> markdown_file.name  # -> str
'20260925-090000_1a2b3c4_lineage_notebook_write_daily__write_team.md'

Pass the writes in any order: `export_lineage` puts each write before the ones that read the
table it fills. The team's `"failed_runs"` now goes on through the Saved table and the Building
block, back to `job_runs.status`: the file answers "what counts as a failed run here?" in one
place.

Done when the second Markdown file is named for both writes. Then step 7.

### 7. Draw the whole Project

Goal: every table, what it reads, and which Scheduled runs write it, on one page. A Scheduled
run is a notebook a scheduler runs, which writes the tables you name. The Project's own pages
come from the `lineage` part of the Toolbox, imported by its name, and take the Project's
folder, `project.root`:

>>> from sqlglot_composer import lineage
>>> for line in lineage.export_project_lineage(project.root):
...     print(line)
Wrote admin/lineage/20260925-090000-project.html and its Markdown twin,
    20260925-090000-project.md: 4 tables and 0 Scheduled runs.

Open the page before you change a table: click the table to light up everything that reads it.

Done when the page is in `admin/lineage/`. Then step 8.

### 8. See what changed

Goal: which columns hold something else since the last recording. The Project keeps a Lineage
state, admin/lineage/lineage_state.csv: what each column of each table really holds, its logic
followed back through every table and Building block. A table's export(), and each action that
changes a table, records it. Here the Building block starts to leave out TEST runs, the kind of
change that reaches two tables without either file changing:

>>> project.table("mart_dev.daily_job_runs").export()
Wrote daily_job_runs.hql beside daily_job_runs.py, the Hive of 2 steps, in the order they are
    sent: create() and write().
Lineage state: 10 columns changed (10 added): project.export_lineage_difference() shows them.
>>> from pathlib import Path
>>> block = Path("building_blocks/runs_per_job.py")
>>> code = block.read_text(encoding="utf-8")
>>> code = code.replace("SELECT, WHERE, Condition", "SELECT, WHERE, Condition, not_equals")
>>> character_count = block.write_text(
...     code.replace("WHERE(reads)", 'WHERE(reads, not_equals(job_runs.status, "TEST"))'),
...     encoding="utf-8")
>>> project.table("mart_dev.daily_job_runs").export()
Wrote daily_job_runs.hql beside daily_job_runs.py, the Hive of 2 steps, in the order they are
    sent: create() and write().
Lineage state: 10 columns changed (5 own, 5 inherited): project.export_lineage_difference() shows
    them.
Building blocks changed: runs_per_job.
>>> for line in lineage.export_lineage_difference(project.root):
...     print(line)
Wrote admin/lineage/20260925-090000-difference.html and its Markdown twin,
    20260925-090000-difference.md: 2 tables changed, since the recording of 2026-09-25 09:00:03,
    to the newest, of 2026-09-25 09:00:04: 10 columns (5 own, 5 inherited).

The page shows each change where it was made, and each table that takes it on because it reads
it. [Find what changed a column](#find_what_changed_a_column) reads one in full.

Done when the difference names both tables. Then check it worked, below.

## Check it worked

The page of both writes has a section for each, and reaches back through the Saved table to
`ops.job_runs`:

>>> text = markdown_file.read_text(encoding="utf-8")  # -> str
>>> [line for line in text.splitlines() if line.startswith("## ")]
['## write_daily', '## write_team']
>>> "written by write_daily above" in text, "ops.job_runs.status" in text
(True, True)

Before you go on, check that:

- `tables/mart_dev/lineage/` holds an .html and an .md file of the same name, for
  daily_job_runs;
- the page of both writes names `ops.job_runs.status`, so the team's `"failed_runs"` reaches
  back to it;
- `admin/lineage/` holds the Project's page and the difference.

## Common mistakes

### Passing the list of writes as one argument

`show_hive` takes a list, but `export_lineage` takes each Statement as its own argument, and
refuses a list:

>>> export_lineage([write_daily, write_team])
Traceback (most recent call last):
...
TypeError:
  What happened:  export_lineage was given [<Statement reading runs_per_job - print(to_hive(s))
    shows its Hive>, <Statement reading mart_dev.daily_job_runs, ops.jobs - print(to_hive(s))
    shows its Hive>], which isn't a Statement that reads a table.
...

Pass each write as its own argument: `export_lineage(write_daily, write_team)`.

### Asking a source table for its Lineage

A source table has no logic, so nothing in the Project says where its columns come from, and it
has no `lineage()`:

>>> job_runs.lineage()
Traceback (most recent call last):
...
AttributeError: job_runs has no column 'lineage'. Its columns are: run_id, job_id, status,
    duration_mins, avg_retry_secs, dt.

Its columns are where each tree starts. To see which tables read it, draw the Project, as step 7
does.

## Next

- See what waits on you, promote a table and keep the Project tidy:
  [Keep the Project in order](#keep_the_project_in_order).
- Compare a table's Lineage before and after a change: [Review and test a
  change](#review_and_test_a_change).
- More on a change made in Python: [Declare a change made in
  Python](#declare_a_change_made_in_python).
- The gallery's [`export_lineage`](examples.html#export_lineage) and
  [`python_step`](examples.html#python_step) entries.
"""  # noqa: E501 - what a step prints or writes, shown as it is
