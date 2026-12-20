# The intermediate Example project

A Project made for the Example database's tables `ops.job_events`, `ops.job_owners`,
`ops.region_costs`, `ops.region_budgets` and `ops.team_notes`, laid out as yours is. It builds
on the starter Example project: read that one first.

Its tables are of every kind: `ops.job_events` and `ops.job_owners` are partitioned by dt, the
day, `ops.region_costs` by region and then dt, `ops.region_budgets` by region alone, and
`ops.team_notes` not at all, with no Key. Its Saved tables are too.

It builds six Saved tables, each in a Table folder of its own, five made from the
`saved_table` Template and one from `quality_checks`:

- `mart.job_day_costs`: each job's cost per day, all regions added up, from
  `ops.region_costs`, which writes its days like 20260924. An incremental load: each run
  writes its last 3 days again.
- `mart.job_day_facts`: each job's events, runs and minutes per day, beside the team that
  owned the job that day, looked up in `ops.job_owners`' snapshots: an as-of lookup, also
  writing its last 3 days.
- `mart.team_days`: each team's day, read from the two tables above, so it is written after
  them, and `week_totals`, a weekly rollup that adds the saved days up into weeks.
- `mart.job_events_checks`, from `quality_checks`: the row count of each dt of
  `ops.job_events`, and checks for repeated keys and NULLs.
- `mart.budget_overruns`: each job's budget in its region, and the days its cost went over,
  partitioned by region, with a write per region.
- `mart.job_notes`: each team note beside the jobs the team owned on the day it was written,
  not partitioned and with no Key, so each write replaces the whole table.

And a seventh, `mart.team_failures`, each team's events and fails per day, is a finished
Conversion: Hive the ops team wrote, which writes `ops_reports.team_failures`, converted with
`project.convert("team_failures", ..., rename={"ops_reports.team_failures": "team_failures"})`
into this Project's Dev Database, `mart`, as `admin/databases.py` names it. Its one
`# CONVERSION:` mark was decided by keeping the opt-out, each Decision made in its Table
reference, its location and its Key, and
the table compared with its original, `project.compare_batch("team_failures", query=query)`,
which finished the batch: its folder is in `admin/workflows/convert/finished/team_failures/`. Its Table
folder's `conversion/` keeps the statement it came from, and its notebook the cells that
compare the two.

And an eighth, `mart.job_hours`, the hours each job's runs took while each team owned it,
is a finished Conversion of an Excel workbook, `admin/workflows/convert/job_hours.xlsx`, as
how-to "Convert an Excel workbook" makes it: a Table of `ops.job_events`' rows with a formula,
`hours`, a Power Query keeping each run's finish event and joining it to `ops.job_owners` for
the team that owned the job that day, and a PivotTable over the query's Table, the hours of
each job, with a slicer keeping the data team. It was converted with
`project.convert("job_hours", files=["job_hours.xlsx"], query=query, database="ops")`, the
Workbook check matching each of the PivotTable's cells, and its Decisions answered in the
convert Workflow's decisions cell: its name, `"name": "job_hours"` in place of the proposed
`teams_pivot`, which moved the files convert first wrote to `admin/removed/`; its location;
and its Pivot filter, the slicer on team, `"pivot_filters": {"team": "fold"}`, so the table
keeps every team, a row for each job and team, where the PivotTable showed the data team's.
Its proposed Key, `["job_id", "team"]`, was accepted, and its compare against its query
finished the batch: its folder is in `admin/workflows/convert/finished/job_hours/`, which
keeps its Hive in `scripts/job_hours.hql`, renamed with the table.

And a Scheduled run, `weekly_team`, a notebook a scheduler runs top to bottom each week: it
adds up a week of `mart.team_days` with `week_totals`, and its build writes the three tables
that week reads first, `mart.job_day_costs` and `mart.job_day_facts`, then `mart.team_days`.
Its parameter `WEEK`, a day of the week to add up, is passed in as text, such as
`"2026-09-23"`; left as None, a Run value of the run's own, `week_first_day`, takes the week of
the latest day `ops.job_events` holds. Its Run value reads a table, not the Run day, so it
gives the same week on each Run day its Loop cell runs.

And a second, `daily_team`, made with the catch-up loop of Toolbox 8.13: each Run day, it
counts each team's day from `ops.job_events` with `team_day_from_job_events`, its day a Run
value, `run_day`, that gives `today()`, so each Run day reads its own Partition. Its Days cell
catches up: `first_day = earliest_partition(job_events.dt, query)`, the oldest Partition of
`ops.job_events`, to `last_day`, today in Chicago, so its first run runs every day the table
holds, each a line in its Run log, `run_log.csv` beside it. Once caught up, `first_day =
last_day` would run it daily.

Rows can come in late here, a bill a day or two after its day, so the three tables that count
or add up rows per day write their last 3 days again on each run, and a day written again
replaces itself. The number 3 is written once, in `building_blocks/days_rewritten.py`, which
those tables read. `mart.job_events_checks` checks only the dt its `READS` names: a check is of
the rows in on the day it runs, and a check written again later would hide what was missing
then.

Each Saved table's Table reference holds its kind on its `KIND` line: a Rebuilt table, which
each write replaces whole, or a History table, which each write keeps, adding rows or replacing
some. Where the write says, the kind is proposed from it and answered: `mart.budget_overruns`,
which replaces one region's Partition, is a History table, and `mart.job_notes` and
`mart.job_hours`, written whole, are Rebuilt. A write that fills dt from its rows' own values
gets no proposal, so its kind is left open, `KIND = None`, to answer before the table is
promoted. `mart.job_day_facts`'s was answered History by hand, with a Seed, its past days
loaded once before its first write, of one month: `SEED = {"months": 1}`, as how-to "Load a
History table's past days" shows.

## Every file of this Project

The file map of Start a Project, the first step of the download's README, filled in: each
file, the Project action that made it, and what was filled in by hand.

| Path | Made by | What was filled in |
|---|---|---|
| `intermediate/`, this Project's folder | by hand | nothing |
| `sqlglot_composer/` | you: copy it in from the download, before you run anything | nothing: never edit a file inside it |
| the notebook `project.start()` was run from | by hand, in Jupyter; not kept here | nothing |
| `warehouse.py` | `project.start()` | nothing: it is left as `start` writes it; each notebook gives it the Example database with `connect(example_database)` |
| `admin/`: check_project, check_references, new_block, refresh_reference_sheet, remove, run_tables and scheduled_runs, each an .ipynb, and `admin/workflows/`, a folder per Workflow holding its notebook | `project.start()` | each notebook's line `connect(...)`, at its top, that reaches the warehouse: the Example database |
| `admin/databases.py`, the Dev Database and Prod Database | `project.start()` | `DEV`, `mart` |
| `admin/sent.csv`, a row for each change a notebook sends to the warehouse | `project.start()` | nothing: nothing was sent |
| `admin/project_version.txt`, the Toolbox version that last wrote the Project | `project.start()` | nothing |
| `admin/admin_log.md`, the Admin log | `project.start()`, then each Project action added an entry | nothing |
| `admin/registry.csv`, the registry | `project.start()`, then each Project action that made or archived a Table folder, a Table reference, a Building block or a Conversion folder added a row | nothing |
| `admin/templates/`, the Templates | `project.start()` | nothing |
| `references/ops__job_events.py`, `references/ops__job_owners.py`, `references/ops__region_costs.py`, `references/ops__region_budgets.py` and `references/ops__team_notes.py` | `project.add_references([...], query=query)` | their TODO lines, and an Alias, `ends_a_run`, the events that end a run, for ops.job_events, read by `building_blocks/events_per_job.py` |
| `references/mart__job_day_costs.py`, `references/mart__job_day_facts.py`, `references/mart__team_days.py`, `references/mart__job_events_checks.py`, `references/mart__budget_overruns.py` and `references/mart__job_notes.py` | `project.new_table(...)` | their `<...>` and TODO lines; each `KIND` line, its kind proposed from its write and answered, or left open where nothing was proposed; `mart.job_day_facts`'s answered History, with its `SEED` |
| `references/mart__team_failures.py` | `project.convert("team_failures", ...)` | its location= and TODO lines, its Key proposed by convert, its `KIND` left open, as nothing was proposed |
| `references/mart__job_hours.py` | `project.convert("job_hours", ...)`, then the convert Workflow's decisions step, `project.write_decisions(...)`, which renamed it and folded its Pivot filter | its two TODO lines; its name, location, Pivot filter, kind and Key answered in the decisions cell |
| `references/ops.py` and `references/mart.py`, the Database modules | each Project action that added a Table reference | nothing |
| `references/reference_sheet.csv`, the Reference sheet | `project.refresh_reference_sheet()` | nothing |
| `building_blocks/costs_per_job.py`, `building_blocks/days_rewritten.py`, `building_blocks/events_per_job.py` and `building_blocks/owner_on_day.py`, the Building blocks | `project.new_block(...)`, one Building block to a file | its `<...>` and TODO lines; `days_rewritten.py` and `owner_on_day.py` hold a number and a join, not a Derived table, so their Template's code was written over |
| `tables/mart__job_day_costs/mart__job_day_costs.ipynb`, and the same for each of the other five Saved tables | `project.new_table("mart.job_day_costs")`, and so on; `template="quality_checks"` for mart.job_events_checks | its `<...>` lines, and its first cell's `connect(...)`, with the Example database |
| `tables/mart__team_failures/mart__team_failures.ipynb`, and `conversion/` beside it: the statement, the scan and the checklist | `project.convert("team_failures", ...)` | its `# CONVERSION:` mark, deleted once decided, and its Decisions, answered in the convert Workflow's decisions cell; and its first cell's `connect(...)`, with the Example database |
| `lineage/` in each Table folder, the table's Lineage | its notebook's lineage cell | nothing |
| `<db>__<table>.hql` in each Table folder, such as `tables/mart__job_day_costs/mart__job_day_costs.hql`, the table's Hive: each step its notebook's logic sends, in the order they are sent, to read at a glance and to commit | its notebook's `export_hive()` cell, the one after its lineage cell, which writes the file again each time it runs | nothing: never edit it. To change it, edit the notebook's logic, save the notebook, and run its `export_hive()` cell again |
| `scheduled_runs/weekly_team/weekly_team.ipynb`, the Scheduled run | the schedule Workflow, `admin/workflows/schedule/schedule.ipynb`, its names cell `NAME = ['weekly_team', 'daily_team']`, both runs in one list: `project.new_scheduled_run(NAME)` makes each | its `# parameters` cell's `WEEK`, its `# scheduled` cell's Run values and `statements()`, and its setup cell's `connect(...)`, with the Example database |
| `scheduled_runs/weekly_team/weekly_team.hql`, the run's Hive: each Statement its Loop cell builds, in the order it sends them, with its parameters' defaults, to read | `project.export_run_hive("weekly_team")`, run by hand from `admin/scheduled_runs.ipynb` | nothing: never edit it, nor send it, since the run builds its Hive again each time. To change it, edit the notebook and export it again |
| `scheduled_runs/weekly_team/lineage/`, the run's Lineage | `project.export_run_lineage("weekly_team")`, run by hand from `admin/scheduled_runs.ipynb` | nothing |
| `scheduled_runs/daily_team/`, the second Scheduled run, its `daily_team.hql` and `lineage/` | the same Workflow, then `project.export_run_hive` and `project.export_run_lineage`, as for `weekly_team` | its `# scheduled` cell's Run value `run_day` and `statements()`, and its Days cell's `first_day`, the oldest Partition of `ops.job_events` |
| `lineage/` at the Project's top, the Lineage of a Statement exported outside a Table notebook | `export_lineage(...)`, from a notebook in the Project's folder | nothing: every export here is a Table notebook's, so there is none |
| `admin/workflows/convert/team_failures.hql`, the Hive the ops team wrote | you, saved beside the convert notebook | nothing: convert reads it where it is |
| `admin/workflows/convert/finished/team_failures/`, a finished batch | `project.convert("team_failures", ...)`, then `project.compare_batch(...)` | nothing: `batch.md`, naming the script and what each statement became, and `written.json`, moved here once its table passed its compare |
| `admin/workflows/convert/job_hours.xlsx`, the Excel workbook | you, saved beside the convert notebook | nothing: convert reads it where it is |
| `admin/workflows/convert/finished/job_hours/`, a finished batch of the workbook | `project.convert("job_hours", ...)`, then `project.compare_batch(...)` | nothing: `batch.md`, with the Workbook check's report, `scripts/`, the PivotTable's Hive, and `written.json` |
| `tables/mart__job_hours/mart__job_hours.ipynb`, and `conversion/` beside it | `project.convert("job_hours", ...)`, then the decisions step, which wrote its logic again for its Pivot filter's answer | its `# CONVERSION:` marks, deleted once decided, and its first cell's `connect(...)`, with the Example database |
| `admin/removed/`, the files a rename or a removal moved out | the decisions step's rename of `mart.teams_pivot` to `mart.job_hours` | nothing |

This README was written by hand, as an Example project's own note: a Project of yours needs
none.

`ops.region_costs` is partitioned by region, then dt, which `add_references` read from the
table into `references/ops__region_costs.py`, and writes its days like 20260924:
`building_blocks/costs_per_job.py` writes them like 2026-09-24, as the project's other
tables do.

## Running it

Copy the `sqlglot_composer` folder into this folder first, as a Project holds it. Then open a
notebook in Jupyter and run its cells top to bottom. The Example database can be read but not
written, so a notebook's cell 3 prints each write's Hive and runs only what reads ops tables,
and `admin/run_tables.ipynb`, with no execute, prints every write in order, writers first, and
sends nothing.
