# The starter Example project

A Project made for the Example database's tables `ops.jobs`, `ops.job_runs` and
`ops.run_alerts`, laid out as yours is: each table is one Python file in its Database's folder.

It builds four Saved tables in its Dev Database, `mart_dev`. Each was added with
`onboarding.add_table(...)` from the Saved table Template, then filled in by hand, and each is
partitioned by dt, the day, as `ops.job_runs` and `ops.run_alerts` are:

- `mart_dev.alerts_per_severity`: how many low and high alerts were raised each day, a count
  per group of the rows `READS` picks. It is the plainest of the four, so read
  `tables/mart_dev/alerts_per_severity.py` first.
- `mart_dev.daily_job_runs`: each job's runs, failed runs and minutes per day, its rows from a
  Building block, `building_blocks/runs_per_job.py`, given `READS`.
- `mart_dev.alerts_per_job`: each job's alerts and high alerts per day, each alert joined to its
  run. Its `READS` filters both tables.
- `mart_dev.team_day`: each team's day, read from `mart_dev.daily_job_runs` and `ops.jobs`, so it
  is written after `mart_dev.daily_job_runs`.

Two of them are in its Prod Database too, `mart_prod`, where tables other people rely on are
written: `daily_job_runs`, then `team_day`, which reads it. `promote()` copied each file, so
`tables/mart_prod/team_day.py` reads and writes `mart_prod`.

## The rows each write reads

Each table's file sets `READS`, the rows its `write()` reads:

| Saved table | its write() reads |
|---|---|
| `mart_dev.alerts_per_severity` | `equals(run_alerts.dt, "2026-09-24")`: the alerts raised on 2026-09-24 |
| `mart_dev.daily_job_runs` | `equals(job_runs.dt, "2026-09-24")`: the runs of 2026-09-24, through the Building block |
| `mart_dev.alerts_per_job` | `all_of(equals(run_alerts.dt, "2026-09-24"), between(job_runs.dt, "2026-09-23", "2026-09-24"))`: the alerts raised on 2026-09-24, and the runs of that day and the day before, since a run can raise an alert after midnight |
| `mart_dev.team_day` | `equals(daily_job_runs.dt, "2026-09-24")`: the day `mart_dev.daily_job_runs` saved |

2026-09-24 is the Example database's last day. A table a Scheduled run writes each day would
have `run_value(today)` in its place, as in `equals(job_runs.dt, run_value(today))`, which gives
each Run day its own. Its file imports both, `run_value` and `today`, from `sqlglot_composer`.

Each write fills the Partitions of the dt its rows hold, replaces those and keeps the others. So
each table is a History table: its file says `KIND = "history"` and
`WRITE = "replace_partition"`.

## Every file of this Project

| Path | Made by | What was filled in |
|---|---|---|
| `sqlglot_composer/` | you: copy it in from the download first | nothing: never edit a file inside it |
| `warehouse.py` | `start()` | nothing: each notebook gives it a connection with `connect(...)` |
| `tables/ops/` | `onboarding.add_table("ops.jobs", query)`, and so on: a file for each table it reads | each file's docstring, its key, `does_not_add_up` and its Aliases, such as `failed` in `tables/ops/job_runs.py` |
| `tables/mart_dev/` | `onboarding.add_table("mart_dev.team_day")`, and so on: a file for each Saved table | each `<...>`: its columns, its Decision lines `KIND` and `WRITE`, and its logic |
| each `.hql` in `tables/mart_dev/` | the table's `export()`, in the workbench | nothing: it is the Hive the table sends, to read and commit. Edit the `.py` beside it, then export again |
| `tables/mart_dev/lineage/` | the table's `lineage()`, in the workbench | nothing: where each column comes from, as a page |
| `tables/mart_prod/` | the table's `promote()` | nothing: edit the file in `tables/mart_dev/`, then promote it again |
| `tables/reference_sheet.csv` | `project.refresh_reference_sheet()` | nothing: every column of every table |
| `building_blocks/runs_per_job.py` | `project.new_block("runs_per_job")` | its code |
| `building_blocks/prod/` | `promote()`, for each Building block a promoted table reads | nothing |
| `admin/databases.py` | `start()` | `DEV` and `PROD`, the two Databases |
| `admin/onboarding.ipynb`, `admin/workbench.ipynb` | `start()` | each line `connect(...)`, and the table the workbench names |
| `admin/run_logs.ipynb` | `start()` | nothing: this Project has no Scheduled run yet |
| `admin/builder.html` | `start()` | nothing: open it in your browser to draw a Formula workbook |
| `admin/log.csv` | `start()`, then a line for each Project action and each Statement sent | nothing |
| `admin/lineage/` | `lineage_state.csv` by each Project action, which records what each column holds; the page by `export_project_lineage` | nothing |
| `admin/templates/` | `start()` | nothing: edit them to change what a new file starts with |
| `admin/removed/` | whatever moves a file out of the way, such as `team_day.remove()` | nothing: this Project has moved none, so it has no such folder yet |

This README was written by hand, as an Example project's own note: a Project of yours needs
none.

## Running it

Copy two folders into this folder first: `sqlglot_composer` and `example_database`, the Example
database each notebook here connects to. Then open `admin/workbench.ipynb` in Jupyter and run
its cells: they show the Hive, the rows, the lineage and the export of the table the second
cell names, `mart_dev.daily_job_runs`.

At work, fill in each notebook's `connect(...)` with your connection in place of the Example
database. Then make and write each table, `mart_dev.daily_job_runs` before
`mart_dev.team_day`: `table.create(execute)` once, then `table.write(execute)`.
