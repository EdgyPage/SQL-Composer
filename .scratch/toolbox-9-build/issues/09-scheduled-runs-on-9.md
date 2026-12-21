# Scheduled runs on 9's layout

Type: task
Status: resolved
Blocked by: 05, 08
Size: L

## Question

8.13's loop in `schedule/`, a Scheduled run importing tables' files.

## Settled

B2, B3, B4; planning 06; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- 8.13's day helpers, `run_log` and loop template in `sqlglot_composer/schedule/`, still exported from `sqlglot_composer`.
- `project.new_scheduled_run(...)` writes the loop importing tables' files; `build_run` adds the writes of each table read up the chain; `leave_out` kept (B3); `run_value(function)` kept, no `run_values.json` (B4).
- `START_FROM` gone (B2); building an `append` write in the loop warns that a rerun day adds its rows again, naming `replace_partition`.
- A run on the Example database as a scheduler runs it, its Run log read back; `admin/run_logs.ipynb` collates.

## Files

- `sqlglot_composer/schedule/`
- the Scheduled run template
- tests

## Comments

- Coordinator: Files also include project_9.py for the Project methods, project_templates.py for the notebook, scheduled_runs.py and the day helpers for sharing existing code, public exports, and tools/toolbox_registry.py for schedule/. Keep 8.13 working until 28.
- Tests (red): tests/test_scheduled_runs_9.py starts a Project with project_9.start() and uses Project(root).new_scheduled_run(name), project.build_run(statements, leave_out=[...]) and admin/run_logs.ipynb calling project.collate_run_logs(). Keep 8.13's connection placeholder, # scheduled, Days bounds, loop and results[day][name]. The tests stop at missing new_scheduled_run. The Example database returned the expected rows for both days when the fixture Statements ran directly.
- Coordinator also includes project.py to share the 8.13 notebook and builder, tables_9.py for optional Session settings, and tests/repo/test_pointers.py for the coordinator's wave 6 line wrap.
- Implementation: schedule/ shares the engine day helpers, Run log, collation and loop. Project(root) builds from table files, skips omitted writes, warns on INSERT INTO, and logs sends in admin/log.csv. 8.13 keeps its registry and START_FROM in the shared runner until 28. All seven new tests pass their assertions. Only new reports and Hive need snapshots in the whole-suite phase. Nearby schedule, Project, admin, standards, lint, offline and audit checks passed.
- Coordinator widened Files for these fixes to `unchecked.py` and `running.py`, including export of a table with no Session settings.
- Standards 1. The warning now skips New-rows writes (`only_new_rows=True`). It still names `replace_partition` for a plain append.
- Standards 2. The refusals in 9 now point to the scheduled cell, a dict of named SELECTs, the table's file and the Loop cell. To restore a missing Template, they show how to import `project_9` and call `project_9.start()` from the Project folder. 8.13 keeps its own recovery text.
- Standards 3. The Template says to run parameters, Setup, scheduled and Days, check the days and set `leave_out` before running Loop.
- Standards 4. The two functions the runner uses are `logged_query` and `logged_execute`.
- Standards 5. `unchecked.tables_appended_to` uses the same INSERT matcher as the existing table reader. The shared Project helpers have module-level names and no new private seams.
- Standards 6. `_make_tables_and_build_read_of_all_runs` names both the fixture setup and the read it builds.
- Spec 1 (B4, hand-off to ticket 14). A module-level Decision `PERIOD_END = run_value(period_end)` runs at import, before the loop can give it a Run day or an override. Ticket 14 owns generating Script tag Decisions and must ensure those values are evaluated for each build. The engine is unchanged. Ticket 09 tests both Run days and an explicit `run_values` override with `run_value(period_end)` inside `statements()`.
- Spec 2 (B14). A 9 build refuses Admin statements in the scheduled cell, in added writes and in Session settings before sending anything. It directs the user to the Saved table's `.change()` in the workbench.
- Spec 3 (B11). A send already logged by the Project writes no second Admin log for an Unchecked statement or expression. The regression checks one `admin/log.csv` entry per send and the day's local Run log. The 8.13 Admin log remains.
- Spec 4 (planning 06, B11 and B14). The scheduler writes the Run log beside its own notebook. The account also needs append access to `admin/log.csv` for sent Hive in a started Project. Losing access after the build stops the send and fails that Run day. The Template says both.
- Spec 5 (B2). The New-rows regression covers the same distinction as Standards 1.
- Nearby fixes. Export skips an absent `session_settings` function. All five table, removal and Lineage export regressions passed, as did the 8.13 build and runner checks. All 17 schedule tests for 9 passed their assertions. Their new Hive and messages still need snapshots in the whole-suite phase.
- [Beginner reader](../reports/09-beginner-reader.md), stops 2, 3 and 6. The Run log explains how a failed day can leave a successful notebook. Both shared examples label their 8.13 imports and the older example labels START_FROM. Only 8.13 runs Admin statements.
- Stops 4, 5 and 9 to 11. The 9 Template and Project help explain which shared writes survive `leave_out`, when Python reads a Run value and Hive fills a Hivevar, how to use RUN_DATE in Days and why the example passes `today` to `run_value`. Days and Loop use the same job_runs and runs as the scheduled cell.
- Stops 7, 12 and 13. Days prints the dates and shows how to restore both bounds. The 9 Loop shows the full refusal including its fix. Both layouts keep only the first error line in the CSV. The Run logs notebook in 9 explains how to check a later retry against a previous failure.
- Stop 8. The warning names the table and explains that an append can duplicate rows and that replacing a Partition loses rows missing from the replacement. Check existing rows before retrying. Open for the user is how the Saved table Template should describe WRITE and its relationship to write(). This ticket leaves WRITE alone.
- Open for the user, stops 1 and 3. Should the engine examples explain that Partition values can be numbers or regions, and should the older imports in the engine examples change when 8.13 retires? The engine stays unchanged.
- Regenerated `docs/main/examples.html` with `tools/example_gallery.py` for the revised examples.
- Wording checks. The 18 schedule tests for 9 and nearby 8.13 and docstring checks passed their assertions. Only the expected new Hive, messages and reports need snapshots in the whole-suite phase. Ruff passed.
- Gallery fix. The test now scans the Toolbox's subfolders for examples, including `run_log` in `schedule/logs.py`. The unchanged check counts 173 docstrings and 14 Statement scripts for 187 entries. The gallery, the `run_log` doctest, standards, Ruff, offline policy and code audit passed on sqlglot 30.23.0.
- Whole suite. Both runs exited 0 with `SNAPSHOT_WRITE=1`. The run on sqlglot 30.23.0 updated `tests/snapshot/known.txt` and the run on 30.34.0 updated `tests/snapshot/known-30.34.0.txt`.

## Answer

A Scheduled run in 9 imports tables' files. `project.new_scheduled_run()`
writes the notebook. `project.build_run()` adds upstream writes in order
and honors `leave_out`. The day helpers and `run_log` remain available
from `sqlglot_composer`. The shared loop in `schedule/` keeps 8.13 working.

In 9, rerun a whole Run day from the Days cell. There is no `START_FROM`.
A plain `append` warns that a retry can add the same rows again and
explains when to use `replace_partition`. The loop refuses Admin statements
and logs each send once in `admin/log.csv`.

Inside `statements()`, `run_value(function)` uses the Run day or an
explicit override without `run_values.json`. A module-level call runs at
import time. Ticket 14 owns generating module-level Decision lines for
Script tags so their Run values can be evaluated on each build.

Tests ran the notebook as a scheduler on the Example database, checked
the rows after a failed day, read the Run log and verified collation in
`admin/run_logs.ipynb`. The whole suite passed on sqlglot 30.23.0 and
30.34.0 with `SNAPSHOT_WRITE=1`, updating both snapshots.
