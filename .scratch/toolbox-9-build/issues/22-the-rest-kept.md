# The Reference sheet, Hivevars and Python steps on 9

Type: task
Status: resolved
Blocked by: 09
Size: M

## Question

What 9 keeps, on its layout.

## Settled

B6; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The Reference sheet written from `tables/` by one action; Hivevars with defaults; Python steps; Building blocks in `building_blocks/`; each as 8.12 gives it, its tests moved.

## Files

- the modules for each, as settled
- tests

## Comments

- Coordinator: Files include project_9.py and the existing Project and runner helpers for sharing the 8.13 behavior, the 9 Templates, the Toolbox registry and tests. Build on Project.refresh_reference_sheet(), tables/reference_sheet.csv and Project.new_block() where the Project needs it. Keep the 8.13 shell green until 28. Exercise Hivevars and Python steps in real 9 Scheduled runs, plus Building blocks from their folder. B14 always applies. The engine stays unchanged.
- Tests (22). Three tests in tests/test_project_9.py fail on the missing Project.refresh_reference_sheet and Project.new_block. They cover source and Saved table columns and Aliases, refreshing one table and keeping its last rows while unfinished, and making a Building block from the supplied or edited Template without overwriting a file. The new tests in tests/test_scheduled_runs_9.py pass their assertions on 09's runner for a Hivevar default, empty and overridden values, and a Python step importing a Building block over three Run days on the Example database. All four have new Hive for the whole-suite snapshot run. No 8.13 test changed.
- Implementation (22). Project.refresh_reference_sheet() uses the shared column and Alias reader on tables/<db>/<table>.py, then records the Lineage state through tables_9.py. A full rebuild leaves unfinished files out. A named refresh keeps their previous rows and checks that the assignment and table name match the file. It refuses a misshapen CSV before replacing rows. Project.new_block() shares the name check, Template reader and Building block function with 8.13. It creates a new file exclusively, from the Project's own Template with 9's imports. Both actions log to admin/log.csv.
- Implementation (22, coordinator). The Scheduled run now takes a Saved table's logic from its internal _logic. A regression in tests/test_scheduled_runs_9.py showed that a column called logic could hide its write. The column still reads as table.logic. The existing runner already handled Hivevar defaults and Python steps. Eight new snapshot teardowns in the focused 9 tests remain for the whole-suite phase.

- Coordinator. Files also include project_files.py for FileKind.archive to keep each copy of a Building block removed twice within one second. Keep the usual path for the first copy.
- Review fix (22, Spec). Refresh now reports each table the Lineage state could not record. Recording, drawing and the Project page read a Saved table's _logic even with a column called logic. Project.remove_block checks imports in tables, Scheduled runs and other Building blocks, archives the file with FileKind.archive and logs the move. A second archive with the same name and time gets a number so both copies survive. The workbench offers commented new_block and refresh_reference_sheet calls so running every cell leaves those actions alone. A named refresh keeps rows by column name when the CSV header is reordered and refuses missing or duplicate columns. Added tests for Toolbox 9 covering these cases, lists of tables, invalid names, a missing Template, the .hivevars file beside the .hql and a Python step refused before any send without rows=. The 8.13 tests remain.
- Review fix (22, Standards). The 9 report lists skipped files with in_words and shows jobs = Table("ops.jobs", ...) or SavedTable in tables/ops/jobs.py. The Template refusal uses with_article. The 8.13 wording stays as it was. The reader skips unnamed **options, names the rows table_rows and shares table_name_from_file with the Project and the import check. Lineage now uses the Project's table_names_in.
- Review checks (22). The focused tests passed their assertions, including the 8.13 cases, the tree rules, the code audit and offline policy. Ruff passed. The whole-suite phase has 29 new snapshot teardowns to record, 22 in test_project_9.py and 7 in test_scheduled_runs_9.py.
- Wording (22). The [beginner reading](../reports/22-beginner-reader.md) raised ten questions. The 9 Building block Template now names the source and receiving Saved table, shows preview() returning counts and minutes, and explains when to group by day. The Project docstrings explain reuse, the Reference sheet fields, the files updated and when unfinished tables keep their rows. The workbench points to the cell output. The refusals explain when the CSV stays untouched and how to retry remove_block. No new naming or design question arose. Earlier tickets' open questions stay with the user.
- Wording checks (22). Ran the Template's preview() with the example job_runs columns and checked its Hive. All 28 focused cases passed their assertions, with the same 22 snapshot teardowns in test_project_9.py pending the whole suite. Ruff, offline policy and code audit passed. The 8.13 examples and doctests stayed as they were.
- Whole-suite fix (22). Regenerated docs/main/examples.html with tools/example_gallery.py. Only the Project.start() paragraph changed to name the Building block Template and explain the first entry in log.csv.
- Whole-suite fix (22). Applied ticket 13's fixture change from f5e4b73b to tests/test_project_templates.py. The started fixture uses project_on_the_path to restore imports after each test. The Building block Template test followed by the Toolbox 9 Promotion test passed in one process, with each using its own minutes_per_job.
- Finish (22). Ticket 13's final commit for the fixture change is 5aaa9b05, superseding the work in progress named above.
- Whole suite (22). Both runs passed with SNAPSHOT_WRITE=1. sqlglot 30.23.0 updated `tests/snapshot/known.txt` and sqlglot 30.34.0 updated `tests/snapshot/known-30.34.0.txt`.

## Answer

On Toolbox 9, `Project.refresh_reference_sheet()` writes
`tables/reference_sheet.csv` from source and Saved tables in `tables/` and
records the Lineage state. A full refresh omits unfinished files. A refresh
by name keeps the previous rows for an unfinished table.

`Project.new_block()` creates a file in `building_blocks/` from the Project's
Template. `Project.remove_block()` checks for imports before archiving it
in `admin/removed/`. Removing a reused name twice in one second keeps both
copies by numbering the second archive.

Scheduled runs keep Hivevar defaults and overrides, export the defaults
beside the Hive and run Python steps that import Building blocks. A column
called `logic` no longer hides a Saved table's write from the Scheduled run
or the Lineage state. The Template tests restore imports after each Project
so later tests load their own Building blocks.

The full suite passed with SNAPSHOT_WRITE=1 on sqlglot 30.23.0 and 30.34.0.
Each run updated its own snapshot.
