# The Workflows compressed

Type: grilling
Status: resolved
Blocked by: 01, 04

## Question

Of the seven Workflows (change_a_saved_table, convert, new_table, promote, references,
schedule, upgrade), which survive in 9, merged or cut, once the builder writes the logic and
one file per table is decided? How short can convert get: its steps, Decisions, compare,
OVERWRITE, finished/? Which admin records go?

## Answer

Grilled 2026-12-19 (the user: "all as you said", and on the layout, "does this support the
copy and paste design of the toolbox? ... if it does, all as you say"). At charting each
Workflow was a notebook with a names cell, a decisions cell, step cells and `do_next()`, which
every Upgrade rewrote; four of the seven were one call each.

- **No Workflow notebooks** (Q1 b): each Workflow is one Project action called in a notebook.
  It writes or changes the tables' `.py` files and prints what is left, such as "`KIND` in
  `tables/mart_dev/team_days.py` waits on you"; the user answers by editing that Decision line.
  No names or decisions cell, no `do_next`, nothing for an Upgrade to rewrite.
- **references and new_table are one action** (Q2): `add_table(...)` writes a source's file
  from the warehouse, or a table of the user's from the template, its logic left to fill in.
- **convert** (Q3): writes each table's `.py` and `.hql`, stopping before it writes over a
  file with 8.12's per-file OVERWRITE; Script tags answered as Decision lines. The seed is the
  Scheduled run's loop (06). The compare with the original is an optional
  `compare(table)`, filling a tag from its Decision line. Batches, `finished/`, the batch
  index and `run_values.json` are cut.
- **promote** (Q4): one table's file copied from `tables/<dev>/` to `tables/<prod>/`, the
  Database names swapped, the Prod settings from `databases.py`, Building blocks it reads
  copied (8.5); seeded with a Scheduled run's loop.
- **The admin records** (Q5): kept: `databases.py`, the version file, `removed/`, the lineage
  state and its pages, `templates/`; `sent.csv` and `admin_log.md` merged into one log; cut:
  `registry.csv` (the `tables/` folders are the registry) and the admin notebooks whose one
  call moves into a notebook below (check_references, new_block, refresh_reference_sheet,
  remove, run_tables, scheduled_runs).
- **change_a_saved_table** (Q6): actions on the table, editing its `.py` and running the ALTER.
- **Objects, not one crowded `project.`** (Q7; the user: "I don't want it to become cramped
  ... but I do like the idea of less moving parts"): `Table` (a source: its description and
  reads such as `latest_partition()`, `rows()`); `SavedTable(Table)`, the one inheritance, a
  table with logic, with `hive()`, `write()`, `lineage()`, `change(...)`, `promote()`;
  `Project` (`tables`, `check()`, `add_table(...)`, `new_scheduled_run(...)`, `upgrade()`).
  Everything else plain functions and composition.
- **The one-time machinery apart** (Q8; the user: "a lot of our machinery is a one time use
  ie convert and new table ... tightly tied"): `sqlglot_composer.onboarding` (add from the
  warehouse, convert, the workbook and builder recipe, compare), with its own
  `admin/onboarding.ipynb` beside the daily `admin/workbench.ipynb`; no table file or
  Scheduled run imports it.
- **The Toolbox's layout** (Q9): still one folder copied in whole (ADR 0009), with
  subfolders `core/`, `schedule/`, `onboarding/`, `lineage/` and the files `tables.py`,
  `project.py`; `tools/toolbox_registry.py` holds the imports one way (nothing imports
  `onboarding`). **Needed for copy and paste**: `checks.check_folder` reads only the folder's
  top level (`os.listdir`) against `version.txt`, so it would stop on a subfolder as an extra
  file and never check what's inside; in 9 it walks every subfolder, listing files as
  `core/hive.py`, which also catches a stale file a paste over an older version leaves.
