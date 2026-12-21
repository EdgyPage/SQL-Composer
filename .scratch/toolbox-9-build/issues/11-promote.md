# promote

Type: task
Status: resolved
Blocked by: 05, 06
Size: M

## Question

A table copied to Prod.

## Settled

B12; planning 07 Q4; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `SavedTable.promote()` copies the file from the Dev folder to the Prod one, Database names swapped, Prod settings from `databases.py`, the Building blocks it reads copied (8.5).
- It prints the import line to change in each Scheduled run that imports the Dev file, and edits none (B12).

## Files

- the table objects' module (promote)
- tests

## Comments
- Coordinator, 2026-12-20: the map's B14 (the user: "I do not want to have to manage tables
  directly unless absolutely necessary. I want tracking and logging built in"): promote records the Lineage state for the Prod file it writes, and says in what it prints each file it wrote and each Scheduled run's line to change; its line in `admin/log.csv` waits on 08's log. `tools/toolbox_registry.py` and the module's imports are routine here.
- Tests phase: `tests/test_promote_9.py` (16 tests) pins the seam "a Project on disk": it writes `admin/databases.py` (DEV mart_dev, PROD mart_prod, each with a location_root), `tables/<db>/*.py`, `building_blocks/*.py` and Scheduled run notebooks, imports each table through `Project.table`, and calls `SavedTable.promote()`: `tables/mart_prod/<t>.py` is the dev file byte for byte with `mart_dev` and DEV's location_root swapped for PROD's (a location outside DEV's root placed as `<PROD root>/mart_prod.db/<t>`), the dev file kept, the prod write's Hive the dev one swapped, a dev table it reads read as its prod copy; each Building block it reads, and each that block reads, copied to `building_blocks/prod/`, imported from there by the prod copies, dev's kept; it prints each file written and, for each `scheduled_runs/<name>/<name>.ipynb` importing the dev file, that run's path, its import line and the prod line, naming no other run and editing none; it records `admin/lineage/lineage_state.csv` rows for `mart_prod.<t>`; a table not in DEV is refused (ValueError naming mart_dev) with no file written. Each fails as `promote` is missing; 2 snapshot teardown errors on the new Hive are the whole-suite phase's.
- Implement phase: `SavedTable.promote()` in `sqlglot_composer/tables_9.py` (imports `project_9.Project`, `decisions.location_under`, `project.PROD_BLOCKS_PACKAGE`, `notebooks.read_cells_if_readable`; no registry change needed). Choices left open: it refuses also when PROD's "database" is unfilled or is DEV's; the copy keeps the dev file's bytes and line endings; a location outside DEV's root moves under PROD's only when PROD has a location_root; a prod copy promoted before is written again; with no importing Scheduled run it prints one line saying so; the Lineage state is recorded after importing the prod copy afresh (a failure gives one "not recorded" line, never failing promote). Tests: `JOB_TOTALS_FILE` now reads `FROM(job_days, reads_all_partitions=True)`, as the Load limit refused it, and two lines shortened for ruff. 4 snapshot teardown errors (the new Hive and the refusal text) are the whole-suite phase's.
- Review fixes: renamed `tree_text` to `source_text` and `what_was_done`/`what_was_written` to `lines_printed`; the location swap now replaces the location in either quote, with a comment, in place of `repr` beside `python_literal`; `.decisions` import moved into order; added `test_a_prod_database_unfilled_or_devs_is_refused_and_nothing_written` (2 cases, whose refusal text adds 2 snapshot teardown errors for the whole-suite phase). Declined: `promote` as a new public name, because this ticket's Done when names `SavedTable.promote()` (B12); the `.core.shared` import split, because it is already in sorted order among the `.core.*` lines; the whole-text `mart_dev` swap, because the spec asks for Database names swapped and a word-bounded swap is the plain way to do that.
- Wording phase: the beginner reader's report is [reports/11-beginner-reader.md](../reports/11-beginner-reader.md), saved with the worktree path as `<user folder>` and the scratch folder as `<scratchpad>`. Fixed: the module docstring lists `promote()` (stop 1); promote's first line is one sentence on one line (2); the class bullet says the Prod Database's name is written in place of the Dev one's, for each Scheduled run that imports the dev file (3); "promote each of those tables first", with an example, and the "not recorded" line says to promote the named prod table's dev file first, then this one again (4); `<PROD's location_root>` (5, in part); the Building blocks sentence without "its place" (6); "written over" (7, in part); the PROD refusal's first line says the Database is not filled in or is the Dev one (9). Left for the user: 4's CONTEXT.md Promotion entry, 5 (an unfilled PROD location_root written as `<PROD_LOCATION_ROOT>`, against the README and CONTEXT.md), 7 (the README keeps an earlier prod location), 8 (`project.promote([...])` against `job_days.promote()`), 10 (the Lineage state's table count). Tests: tests/test_promote_9.py passes; its 6 snapshot teardown errors (the new Hive and refusal text) stay for the whole-suite phase.

## Answer

SavedTable.promote() copies a Dev table's file into the Prod folder, Database names swapped and Prod's settings from databases.py, copies the Building blocks it reads into building_blocks/prod/, records the Lineage state for the Prod file, and prints each file it wrote and the import line to change in each Scheduled run that imports the Dev file, editing none (B12). It refuses an unfilled PROD database or one equal to DEV's. tests/test_promote_9.py.
