# The intermediate Example project

A Project made for the Example database's tables `ops.job_events`, `ops.job_owners`,
`ops.region_costs`, `ops.region_budgets` and `ops.team_notes`, laid out as yours is. It builds
on the starter Example project: read that one first.

Its ops tables are of every kind: `ops.job_events` and `ops.job_owners` are partitioned by dt,
the day, `ops.region_costs` by region and then dt, `ops.region_budgets` by region alone, and
`ops.team_notes` not at all, with no Key. Its Saved tables are too.

## Its Saved tables

Each is one file in `tables/mart_dev/`, the Dev Database's folder. Six were added with
`onboarding.add_table(...)` and filled in by hand:

- `mart_dev.job_day_costs`: each job's cost per day, all regions added up, from
  `ops.region_costs`, which writes its days like 20260924. Each write saves its last 3 days
  again.
- `mart_dev.job_day_facts`: each job's events, runs and minutes per day, beside the team that
  owned the job that day, looked up in `ops.job_owners`' snapshots. It also writes its last 3
  days.
- `mart_dev.team_days`: each team's day, read from the two tables above, so it is written after
  them, and `week_totals`, which adds the saved days up into weeks.
- `mart_dev.job_events_checks`: the row count of each day of `ops.job_events`, and checks for
  repeated keys and NULLs.
- `mart_dev.budget_overruns`: each job's budget in its region, and the days its cost went over,
  partitioned by region, with a write per region.
- `mart_dev.job_notes`: each team note beside the jobs the team owned on the day it was written,
  not partitioned, with no Key, and stored as Parquet: its file says `stored_as="PARQUET"`.

Two were converted, each then written and compared with its original:

- `mart_dev.team_failures`: each team's events and fails per day, from Hive the ops team wrote,
  which writes `ops_reports.team_failures`. It was converted with
  `onboarding.convert("team_failures", hive, query=query, database="ops", rename={"ops_reports.team_failures": "team_failures"})`.
  Its one open Decision, `KIND`, was answered `"history"`.
- `mart_dev.job_hours`: the hours each job's runs took while each team owned it, from a Formula
  workbook, `admin/job_hours.xlsx`. The workbook holds a Table of `ops.job_events`' rows with a
  formula, `hours`, a Power Query that keeps each run's finish event and looks up the team, and
  a PivotTable of each job's hours, with a slicer keeping the data team. It was converted with
  `onboarding.convert_workbook("job_hours.xlsx", database="ops", rename={"PivotTable1": "job_hours"}, filters={"PivotTable1": {"team": "fold"}})`:
  `"fold"` keeps every team, a row for each job and team. Its two open Decisions, the tables
  the workbook's samples stand for, were answered `"keep"`.

Beside each converted file are its original, `.original.hql`, its comparison, `.compare.md`, and
its drawing, `.drawing.json`, which `admin/builder.html` opens.

Rows can come in late here, a bill a day or two after its day, so the three tables that count
or add up rows per day write their last 3 days again each time, and a day written again
replaces itself. The number 3 is written once, in `building_blocks/days_rewritten.py`.
`mart_dev.job_events_checks` writes only the day its `READS` names: a check is of the rows in on
the day it runs, and a check written again later would hide what was missing then.

Each table's `KIND` line says what a write does to the rows before. `mart_dev.job_notes` and
`mart_dev.job_hours` are `"rebuilt"`: each write replaces the whole table. The others are
`"history"`, with `WRITE = "replace_partition"`: each write replaces the Partitions it holds and
keeps the others.

## Dev and Prod

`mart_prod` is the Prod Database, where tables other people rely on are written. Three tables
were promoted to it, each after the ones it reads: `job_day_costs`, `job_day_facts` and
`team_days`. Each `promote()` copied the file from `tables/mart_dev/` to `tables/mart_prod/`,
with `mart_prod` in place of `mart_dev`, and the Building blocks it reads to
`building_blocks/prod/`.

An hour later, `building_blocks/events_per_job.py` was changed to count a restart as a run, and
`mart_dev.job_day_facts` was exported and written. The Lineage difference in `admin/lineage/`
shows what that changed and when the table was next written. It hasn't been promoted, so
`building_blocks/prod/events_per_job.py`, and `mart_prod` with it, still counts runs the old
way.

## Its Scheduled runs

Each is a notebook a scheduler runs top to bottom. Its Loop cell runs each Run day in `days` in
turn, as of that day, and writes a line for each in `run_log.csv` beside the notebook. A day
that fails doesn't stop the next one. Both import their table from `tables/mart_prod/`.

- `weekly_team` adds up a week of `mart_prod.team_days` with `week_totals`. The build writes the
  three `mart_prod` tables first, since the SELECT reads them. Its parameter `WEEK`, a day of
  the week to add up, is passed in as text, such as `"2026-09-23"`. Left as None, a Run value,
  `week_first_day`, takes the week of the latest day `ops.job_events` holds. It runs the last 7
  Run days up to the end of that week, or to today if the week isn't over, so every day it adds
  up is written. The last Run day's rows are the whole total.
- `daily_team` counts each team's day from `ops.job_events` itself, its day a Run value,
  `run_day`, so each Run day reads its own Partition. It catches up: `first_day` is
  `earliest_partition(job_events.dt, query)`, so its first run takes every day the table holds.
  Once caught up, `first_day = last_day` runs it daily.

The three tables `weekly_team` writes end on `DAY`, the Run day, so a range of Run days catches
them up, each day writing its own 3. The Example database holds nothing after 2026-09-24, so
`last_day_written`, in `building_blocks/days_rewritten.py`, gives that day for any later one. In
a Project of yours, it would give the Run day alone.

## Every file of this Project

| Path | Made by | What was filled in |
|---|---|---|
| `sqlglot_composer/` | you: copy it in from the download first | nothing: never edit a file inside it |
| `warehouse.py` | `start()` | nothing: each notebook gives it a connection with `connect(...)` |
| `tables/ops/` | `onboarding.add_table("ops.job_events", query)`, and so on: a file for each table it reads | each file's docstring, its key and `does_not_add_up`, and an Alias in `tables/ops/job_events.py`, `ends_a_run` |
| `tables/mart_dev/` | `onboarding.add_table(...)`, `onboarding.convert(...)` or `onboarding.convert_workbook(...)`: a file for each Saved table | each `<...>` of an added table; each converted one's docstring, its open Decision lines, and its `# CONVERSION:` marks, comments on lines to check, deleted once checked |
| each `.hql` in `tables/mart_dev/` | the table's `export()`, in the workbench | nothing: it is the Hive the table sends, to read and commit. Edit the `.py` beside it, then export again |
| `tables/mart_dev/team_failures.original.hql`, and the same for `job_hours` | the conversion | nothing: `onboarding.compare(...)` reads it |
| `tables/mart_dev/team_failures.compare.md`, and the same for `job_hours` | `onboarding.compare(table, query=query)` | nothing |
| `tables/mart_dev/team_failures.drawing.json`, and the same for `job_hours` | the conversion | nothing |
| `tables/mart_dev/lineage/` | the table's `lineage()`, in the workbench | nothing: where each column comes from, as a page |
| `tables/mart_prod/` | the table's `promote()` | nothing: edit the file in `tables/mart_dev/`, then promote it again |
| `tables/reference_sheet.csv` | `project.refresh_reference_sheet()` | nothing: every column of every table |
| `building_blocks/costs_per_job.py`, `building_blocks/days_rewritten.py`, `building_blocks/events_per_job.py` and `building_blocks/owner_on_day.py` | `project.new_block(...)` | their code |
| `building_blocks/prod/` | `promote()`, for each Building block a promoted table reads | nothing |
| `scheduled_runs/weekly_team/weekly_team.ipynb` and `scheduled_runs/daily_team/daily_team.ipynb` | `project.new_scheduled_run(["weekly_team", "daily_team"])` | the text at the top, the parameters, `connect(...)`, `statements()` and the days |
| `admin/databases.py` | `start()` | `DEV` and `PROD`, the two Databases |
| `admin/onboarding.ipynb`, `admin/workbench.ipynb` | `start()` | each line `connect(...)`, and the table the workbench names |
| `admin/job_hours.xlsx` | you, saved beside the onboarding notebook | nothing: converting leaves it as it is |
| `admin/run_logs.ipynb` | `start()` | nothing: it puts the Run logs together in `admin/run_log.csv` |
| `admin/builder.html` | `start()` | nothing: open it in your browser to draw a Formula workbook |
| `admin/log.csv` | `start()`, then a line for each Project action and each Statement sent | nothing |
| `admin/lineage/` | `lineage_state.csv` by each Project action, which records what each column holds; the pages by `export_project_lineage` and `export_lineage_difference` | nothing |
| `admin/templates/` | `start()` | nothing: edit them to change what a new file starts with |

This README was written by hand, as an Example project's own note: a Project of yours needs
none.

## Running it

Copy two folders into this folder first: `sqlglot_composer` and `example_database`, the Example
database each notebook here connects to. Then open `admin/workbench.ipynb` in Jupyter and run
its cells: they show the Hive, the rows, the lineage and the export of the table the second
cell names, `mart_dev.job_day_facts`.

`scheduled_runs/daily_team/daily_team.ipynb` reads only ops tables, so it runs here top to
bottom. `scheduled_runs/weekly_team/weekly_team.ipynb` reads the `mart_prod` tables it writes,
and the Example database keeps no write, so it runs only in a warehouse of yours, once each of
the three is made with `table.create(execute)`.
