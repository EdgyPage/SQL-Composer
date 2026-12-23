"""Add your source tables

For: Getting started

## Goal

Get every column of the tables you read, each name and its Hive type, into your Project without
typing them. A source table is one you read and don't write. `onboarding.add_table` asks the
warehouse about it and writes its file, `tables/<db>/<table>.py`, which holds one `Table(...)`:
its columns, its Partitions and, once you add it, its Key. You add what only you know, such as
the Key and Aliases, your own names for its columns and conditions, and check the file against
the table. Then `from tables.ops.jobs import jobs` gives the table to any other file or notebook
of the Project, and each column is at a dot after it.

## When you'd use it

- If you read a table at work for the first time, add it as the steps below do. A Statement, a
  query the Toolbox builds, reads a table through its file, so every table you read needs one,
  and a table with forty columns is forty chances to mistype a name or a type.
- If the table is one of your own, which your Statements write into, there is nothing to ask
  the warehouse: [Save a table](#save_a_table) makes its file for you to fill in.
- If you can't reach the warehouse, or want to know every line a table's file may hold,
  [Describe a table by hand](#describe_a_table_by_hand) writes one in full.

## Steps

### 1. Set up the Project the last how-to left

Goal: a Project whose `tables/` folder the steps below fill.
[Start a Project](#start_a_project) left a Project with no tables yet. This page has none, so it
starts one; in your own Project, which is started already, leave `Project.start()` out. The star
import brings every Toolbox name, such as `Table`, `check_key` and `equals`. `onboarding`, the
part of the Toolbox that brings tables in, is imported by its own name, since the star leaves it
out:

>>> from sqlglot_composer import *
>>> from sqlglot_composer import onboarding
>>> Project.start()
Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
scheduled_runs/ and warehouse.py.
...
>>> from warehouse import connect, execute, query
>>> connect(conn)

Every step here passes that `query`; `execute` waits for a step that changes a table. Here it
runs on the Example database, made-up tables the Toolbox's makers keep, which the download
doesn't hold: `conn` is its connection on this page, and each table it reads is shown under
the title. At work `conn` is your team's connection, and you name your own tables.

Done when `connect(conn)` runs without an error. Then step 2.

### 2. See what a table says about itself

Goal: know where a table file's facts come from. A table in the warehouse can describe
itself. The Hive command DESCRIBE lists its columns and
their types, and SHOW PARTITIONS lists the Partitions it holds. Neither reads a single row, so
both are quick on the biggest table. Here is what DESCRIBE says of `ops.run_alerts`, sent
straight through your query:

>>> described = query("DESCRIBE ops.run_alerts")  # -> DataFrame
>>> described
                  col_name  data_type     comment
0                 alert_id     bigint
1                   run_id     bigint
2                 severity     string  low / high
3                       dt     string
4                                 NaN         NaN
5  # Partition Information        NaN         NaN
6               # col_name  data_type     comment
7                       dt     string

The first four rows are its columns. The fifth is a blank line DESCRIBE leaves before its next
section: its name is empty, and its other two cells are missing, NULL in Hive, which pandas
prints as NaN. The rows under `# Partition Information` say which columns split the table into
Partitions, the pieces the warehouse stores it in: here dt alone, one Partition for each value
of dt.

Done when `described` lists alert_id, run_id, severity and dt. Then step 3.

### 3. Add each table

Goal: a file for each table you read. `onboarding.add_table` sends those two commands through
your query, and writes what comes back into the table's file. At work, run it from
admin/onboarding.ipynb, whose "Add a table" cell holds this call, or from any notebook in the
Project's folder, as here:

>>> onboarding.add_table("ops.jobs", query)
Wrote tables/ops/jobs.py.
ops.jobs: job_id looks like its Key, by its name. If each row has its own job_id, add
    key=["job_id"] in tables/ops/jobs.py.
Lineage state: the first recording, 4 columns of 1 table, in admin/lineage/lineage_state.csv.
>>> onboarding.add_table("ops.job_runs", query)
Wrote tables/ops/job_runs.py.
SHOW PARTITIONS listed 2 Partitions.
ops.job_runs: run_id looks like its Key, by its name. If each row has its own run_id, add
    key=["run_id"] in tables/ops/job_runs.py.
Lineage state: 6 columns changed (6 added): project.export_lineage_difference() shows them.
>>> onboarding.add_table("ops.run_alerts", query)
Wrote tables/ops/run_alerts.py.
SHOW PARTITIONS listed 2 Partitions.
ops.run_alerts: alert_id looks like its Key, by its name. If each row has its own alert_id, add
    key=["alert_id"] in tables/ops/run_alerts.py.
Lineage state: 4 columns changed (4 added): project.export_lineage_difference() shows them.

It says how many Partitions a partitioned table has, and which column looks like its Key, the
columns whose values name exactly one row, by its name alone: that is for you to confirm, in
step 5. The Lineage state it names is the Project's record of what each column holds, which
[Follow lineage](#follow_lineage) uses.

Done when it says `Wrote tables/ops/jobs.py.`, and the same for the other two. Then step 4.

### 4. Read a file it wrote

Goal: know what a table's file holds. This is tables/ops/job_runs.py, as add_table wrote it:

>>> from pathlib import Path
>>> print(Path("tables/ops/job_runs.py").read_text(encoding="utf-8"))
\"\"\"ops.job_runs\"\"\"
<BLANKLINE>
from sqlglot_composer import Table
<BLANKLINE>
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
)
<BLANKLINE>

It imports `Table`, then makes one variable, `job_runs`, named as the file is:

- `columns=` holds every column and its Hive type;
- `descriptions=` holds what a column holds, in words, from its comment in the warehouse;
- `partitioned_by=["dt"]` comes from DESCRIBE's `# Partition Information` rows.

Done when you have found the three. Then step 5.

### 5. Add what only you know

Goal: a file that says what one row is. The warehouse can't say which columns name a row, or
which are averages, so you add those by hand. This is the file with them, and with two Aliases:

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

- The first line says, in your own words, what one row is.
- `key=` lists the columns that pick out one row, the table's Key. Every run has its own
  `job_runs.run_id`, so it is `key=["run_id"]`. Ask whoever owns the table if you aren't sure:
  `check_key`, in step 9, checks it. A join uses the Key to warn you when it would repeat rows.
- `does_not_add_up=` lists the columns that are averages, ratios or counts of different values.
  `job_runs.avg_retry_secs` is each run's average wait between retries: adding up two runs'
  averages gives a number that means nothing, so the Toolbox refuses to add it up once it is
  listed here.
- An Alias is your own name for a column or a condition. `minutes` is a shorter name for
  `job_runs.duration_mins`, for you: the Hive, and the DataFrame a query gives back, still call
  the column duration_mins. `failed` names a condition on this table. Add `equals` to the import
  at the top, beside `Table`, since `failed` calls it.
- `descriptions=` is yours too: add what a column holds where the warehouse has no comment, as
  `"duration_mins": "how long the run took, in minutes"`.

The other two the same way. A job is one row of ops.jobs, and nothing in it is an average:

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

A run can raise several alerts, so the Key of ops.run_alerts is its alert_id, not its
run_id. It gets an Alias too, high, for its high alerts:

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

Done when each file has its `key=`. Then step 6.

### 6. Import a table, and reach its columns

Goal: each table and column by name. A table is imported from its own file, by its Database's
folder and its name, in a notebook of the Project's folder and in another table's file alike:

>>> from tables.ops.job_runs import job_runs
>>> job_runs  # -> Table
Table('ops.job_runs', columns: run_id, job_id, status, duration_mins, avg_retry_secs, dt)
>>> job_runs.status  # -> Column
job_runs.status

In a notebook, tab completion lists the columns at the dot. A Column is what the Toolbox's
functions take, as you'll see in
[Build and run a first statement](#build_and_run_a_first_statement). In an f-string, a Column
gives the name the Hive knows it by, and a Table what follows FROM, for the rare Hive you write
by hand
([Hand-written Hive with your tables' columns](#hand_written_hive_with_your_table_references)
shows when):

>>> f"WHERE {job_runs.status} = 'FAILED'"  # -> str
"WHERE job_runs.status = 'FAILED'"
>>> f"FROM {job_runs}"  # -> str
'FROM ops.job_runs AS job_runs'

Done when `job_runs.status` shows `job_runs.status`. Then step 7.

### 7. Import its Aliases beside it

Goal: your own names in a notebook. An Alias is a name in the table's file, so the same line
imports it:

>>> from tables.ops.job_runs import failed, job_runs, minutes
>>> minutes  # -> Column
job_runs.duration_mins
>>> failed  # -> Condition
job_runs.status = 'FAILED'

Done when `minutes` shows `job_runs.duration_mins`. Then step 8.

### 8. Look at its newest rows

Goal: the table's real rows, in one call. `latest_partition` gives the newest value of its first
partition column, and rows every row of that Partition, or every row of a table that isn't
partitioned:

>>> job_runs.latest_partition(query)  # -> datetime.date
datetime.date(2026, 9, 24)
>>> job_runs.rows(query)  # -> DataFrame
   run_id  job_id   status  duration_mins  avg_retry_secs          dt
0     101       1  SUCCESS             10             1.0  2026-09-24
1     102       2   FAILED             20             6.0  2026-09-24
2     103       3  SUCCESS             30             0.0  2026-09-24
3     104       1  SUCCESS             40             3.0  2026-09-24

rows brings the whole Partition to your notebook, so on a big table write a Statement with the
rows you want instead, as the next how-to does.

Done when rows shows the runs of 2026-09-24. Then step 9.

### 9. Check its Key and its columns

Goal: proof that the file says what the table holds. The warehouse never checks a Key: nothing
stops two rows sharing one run_id. `check_key` counts the rows for each Key, and lists any Key
that repeats. ops.job_runs is partitioned, so `where=` says which Partitions to check, here
those whose dt is 2026-09-24; a table that isn't partitioned is checked whole:

>>> check_key(job_runs, query=query, where=equals(job_runs.dt, "2026-09-24"))  # -> Verdict
ops.job_runs: the key (run_id) holds where job_runs.dt = '2026-09-24'.
>>> from tables.ops.jobs import jobs
>>> check_key(jobs, query=query)  # -> Verdict
ops.jobs: the key (job_id) holds.

`reads_all_partitions=True` in place of `where=` checks the whole of a partitioned table. Each
gives back a Verdict: what the check found, which prints as the sentence above, and whose `.ok`
is True when it found nothing wrong.

`project.check(query)` compares every source table's columns with the warehouse's. Run it
whenever a table may have changed. Its lines call a table's file its reference:

>>> project = Project(".")
>>> project.check(query)
ops.job_runs matches its Table reference.
ops.jobs matches its Table reference.
ops.run_alerts matches its Table reference.
Nothing to do: 3 tables checked.

When something differs, it names each column that does, and what to do in the file.

Done when each check says its key holds, and `project.check(query)` ends `Nothing to do`. Then
check it worked, below.

## Check it worked

The Project lists its three tables, by their files in `tables/`:

>>> project.tables
[Table('ops.job_runs', columns: run_id, job_id, status, duration_mins, avg_retry_secs, dt),
    Table('ops.jobs', columns: job_id, job_name, team, region), Table('ops.run_alerts', columns:
    alert_id, run_id, severity, dt)]

Before you go on, check that:

- `tables/ops/` holds job_runs.py, jobs.py and run_alerts.py;
- `project.check(query)` ends `Nothing to do: 3 tables checked.`;
- `check_key` says each Key holds.

## Common mistakes

### A column name the table doesn't have

A table's file is there so you reach each column by name, never typing it as text. Use tab
completion at the dot to pick the name. A misspelt column stops the line it is on, and lists the
columns the table has:

>>> job_runs.stauts
Traceback (most recent call last):
...
AttributeError: job_runs has no column 'stauts'. Did you mean 'status'? Its columns are: run_id,
    job_id, status, duration_mins, avg_retry_secs, dt.

### Importing the file instead of the table

`from tables.ops import jobs` gives the file, a Python module, not the table in it, so it has
none of the table's columns:

>>> from tables.ops import jobs
>>> jobs.job_id
Traceback (most recent call last):
...
AttributeError: module 'tables.ops.jobs' has no attribute 'job_id'

Name the table twice, once for its file and once for itself: `from tables.ops.jobs import jobs`.

### Adding a table that is already there

Once written, the file is yours, and writing it again would lose the Key and the notes you
added. So `onboarding.add_table` stops, and prints a dictionary, OVERWRITE, for you to answer:

>>> onboarding.add_table("ops.jobs", query)
Traceback (most recent call last):
...
FileExistsError:
  What happened:  add_table("ops.jobs", query) would write over tables/ops/jobs.py. It wrote
    nothing.
  Why it matters: The OVERWRITE dictionary below selects "overwrite" for each unanswered file.
    This moves the old file to admin/removed/ before replacing it.
  Usual fix:      Copy the dictionary into your code before the call. Change "overwrite" to
    "keep" for each file you want to leave alone. Then run the call with overwrite=OVERWRITE.
  Opt-out:        Skip this call to leave everything as it is.
<BLANKLINE>
OVERWRITE = {
    "tables/ops/jobs.py": "overwrite",
}

- If you want to keep your file, do nothing: it is as you left it.
- If the table has changed, keep the file and edit it: `project.check(query)` says which columns
  differ.
- If you want a new file, copy the dictionary into your notebook and run the call with
  overwrite=OVERWRITE. The old one goes to `admin/removed/`.

## Next

- Build a Statement on these tables, read its Hive and run it:
  [Build and run a first statement](#build_and_run_a_first_statement).
- Describe a table by hand, line by line:
  [Describe a table by hand](#describe_a_table_by_hand).
- Read every column of the Project's tables in one place, and see what waits on you:
  [Keep the Project in order](#keep_the_project_in_order).
- Each function here has a Worked example in the gallery:
  [`check_table_reference`](examples.html#check_table_reference), which compares one table with
  the warehouse, and [`check_key`](examples.html#check_key).
"""
