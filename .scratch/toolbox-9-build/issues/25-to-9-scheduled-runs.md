# to_9: Scheduled runs

Type: task
Status: resolved
Blocked by: 24
Size: M

## Question

The third part, under the rule for `scheduled_runs/`.

## Settled

Planning 08 Q4; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- Each `project.load(...)` line rewritten into an import from the table's file; the Build and Run cells left and marked (the loop can replace them); nothing in `scheduled_runs/<name>/` moved, renamed or taken out; the `json.dumps` workaround marked as 8.12 marks it.

## Files

- `sqlglot_composer/upgrades.py` (to_9, Scheduled runs)
- tests/test_upgrades.py

## Comments

- Coordinator: Files include Upgrade helpers, project_9.py and scheduling support with related tests. Finish the 9 Upgrade path from recorded versions 8.10 to 8.13. Use the real Project.upgrade() entry point with 9 as target in tests. Keep version.txt unchanged until 28. Preserve code cells, outputs, metadata and parameters outside the necessary line edits. Keep each Scheduled run file at exactly its original path. Handle old project imports, reference imports and repeated/expression-level project.load() calls with aliased table modules where needed, including a table's own logic functions. Keep existing Build and Run working through Project.build_run and built.run. Mark them and the workaround without duplicating marks from 8.12. Exercise real notebooks as a scheduler would on the Example database. Never edit frozen Projects themselves or send warehouse statements during Upgrade. Accept only recorded official versions, including 9 as a no-op. Refuse a missing, newer or unsupported version (e.g. 8.14, 8.99), even if numerically between 8.13 and 9. Preserve original user files from the earliest supported step, including in a partly upgraded Project. Ensure that the single operation rolls back failed edits, including scheduled paths, and does not mark success prematurely. Include project.py, project_files and Lineage helpers if needed. Reuse or share the version, checklist, notebook edits and import handling, with no duplicate Upgrade driver. Do not depend on calling the old project's upgrade action from 9. For B14, record the Upgrade itself once in admin/log.csv and the Lineage state with by_upgrade so changes are attributed to the Toolbox. Retain all previous Lineage state and log rows. Do not run any Scheduled run cells or experiments from the old notebooks during the Upgrade. Use stand-ins for Run values when recording Lineage and never send to the warehouse. Ticket 27 owns comprehensive cross-version acceptance. Keep the old 8.13 public shell usable through 27 and preserve 23–24's direct to_9 tests.

- Coordinator. Include the minimum scheduling or Lineage imports to remove a reproducible fresh-process import loop in sqlglot_composer.scheduled_runs at 73171bd9. It reaches project_9, column_changes and lineage.project_lineage before BuiltRun exists. Verify each import in a fresh interpreter. For 24 tests of every Scheduled run byte, require every path, unchanged surrounding content, untouched unrelated files and archived exact originals on any intended edit. Only the required edits in this ticket may differ.

- RED. In tests/test_upgrades.py, -k upgrade_to_9 reaches the missing project_9.Project(root).upgrade() in all 12 cases. Only the test sets both Toolbox version bindings to 9.0. The 8.13 setup now restores STEPS after making the copy. The tests cover recorded versions, rollback, the first originals, one log and Lineage recording without sends or cell execution, weekly_team through Build and all nine original period_close rows on Example data.
- RED. The two ticket 24 comparisons now check every Scheduled run path, unchanged support files, each edited notebook's exact archived bytes and surrounding content. Both and the 8.13 Scheduled run byte check passed. Fresh imports of project_9, tables_9 and lineage passed. scheduled_runs failed on the BuiltRun import loop before implementation.

- Coordinator. Include tools/toolbox_registry.py for the focused Scheduled run source changes in upgrade_runs.py alongside upgrade_admin.py and upgrade_tables.py.

- Implementation. The two Upgrade entry points share project.upgrade_in. The 9.0 path runs the earlier steps under one rollback, records only the converted table files with Run value stand-ins, logs once and keeps the original version file before the last write. Earlier Lineage bytes stay at the start of the file. Unchecked writes now keep the Saved table's named columns.
- Implementation. upgrade_runs.py shares the source and Table reference edits with upgrade_tables.py. It reads code without running it, keeps each original before editing in place, follows imported aliases across cells and refuses indirect loads. The Build and Run marks and json.dumps marks go in from the bottom up. Fresh scheduled_runs, project_9, tables_9 and lineage imports passed.
- Verification. All assertions passed in the Upgrade and two Lineage files. The final focused run passed all 23 test bodies, including the Example period's nine rows, weekly_team through Build and rollback. Its only errors were 13 teardown reports of new messages or Hive unknown to tests/snapshot/known.txt. Left snapshots to the whole-suite phase.

- Coordinator. Include sqlglot_composer/running.py for a scoped guard on sends from run_query and run_execute during Upgrade recording. An independent test with an already-imported fake warehouse on 8.10 found calls from a logic cell, a write helper and a Building block. Keep existing connections intact afterward and Run values on stand-ins. Include the Scheduled run and table logic modules for preserving function names of SELECT results in lists. Independently reproduced the lost week_totals result name with an 8.10 weekly_team copy.

- Spec review 1. Six temporary warehouse sentinels caught calls before the fix. While the Upgrade records Lineage, warehouse imports now get stand-ins, Building blocks import afresh and run_query and run_execute refuse even a separate callback. Run values still use stand_ins(). The notebook gets its original modules back on success or failure. A locked Lineage state test also checks rollback.
- Spec review 2. The Upgrade imports the table module and names results from its functions on a copy for the Scheduled run. It shares the Statement marking function without loading a Table notebook. The weekly_team Build now keeps week_totals for a SELECT in a list, both inline and through aliases.
- Spec review 3. The Upgrade refuses a Project or load name with another meaning, including a parameter shadowing a direct import or an assigned alias. The refusal tests compare every Project file before and after.
- Spec review 4. The Upgrade leaves other languages such as %%sql alone, keeps a notes notebook byte for byte and still rewrites the Python in the cells around a SQL cell.
- Spec review 5. A built run assigned with a type hint now gets its Run mark in the next cell as well as the Build mark.

- Standards review 1. The shared refusal says which file the Upgrade cannot update. It no longer suggests moving a Scheduled run into tables/.
- Standards review 2. The Scheduled run refusals give the notebook cell and line. Unsupported imports, mixed imports and calls missing a fixed table name each get a fix for that problem.
- Standards review 3. The sets are build_run_names and built_run_names. The helpers that change imports start with verbs.
- Standards review 4. Upgrade.finish and the checklist use the same _records_version predicate.
- Standards review 5. one_assignment reads both plain and annotated assignments for tables and Scheduled runs. The checks for load, build_run and run share one method name comparison.

- Review verification. The focused Upgrade run passed 91 test bodies. Its 39 errors all came from new text at snapshot teardown. Follow-up checks of restoration on failure, an annotated load alias, refusal text, imports and mixed-language cells also passed their assertions. All 75 nearby scheduling, Lineage and send tests passed. Fresh imports of scheduled_runs, project_9, tables_9 and lineage passed. Snapshots await the whole-suite phase.

- Coordinator. The reader found that the checklist promises project.check() lists outstanding Upgrade marks but only the 8.x implementation does. Include that check in project_9.py and its tests as part of the checklist fix. Share upgrades.marks_in, keep unfinished column changes first, and ignore archived marks. Build and Run can stay. Make the choice and the way to clear their two marks clear.

- [Beginner review](../reports/25-beginner-reader.md). The new test first failed on the missing Build mark. Project.check() now lists live marks after any unfinished column change and passes once the marks are cleared, even when archived copies still have them.
- The checklist explains how to clear both marks. The user can keep Build and Run without a Days cell or switch to the loop. The Upgrade leaves that choice to the user. The messages now show the old import to use before retrying, where to find the Table reference and Project version, and why a Run value avoids a warehouse call. The docstrings identify the Toolbox folder and show a SELECT result key.
- Regenerated docs/main/examples.html with tools/example_gallery.py for the Project.check() docstring.
- Wording verification. All 28 focused Upgrade tests passed their assertions. The 22 teardown errors were all new text in the snapshot check, left for the whole-suite phase. The 200 nearby checks, including the gallery, standards, offline policy and code audit, passed. Ruff passed.
- Regenerated docs/main/how_to.html with tools/how_to_page.py. Only the two copies of the 8.13 Upgrade checklist wording changed.

- Whole suite. Both runs exited 0 with `SNAPSHOT_WRITE=1`. The run on sqlglot 30.23.0 regenerated `tests/snapshot/known.txt` and the run on 30.34.0 regenerated `tests/snapshot/known-30.34.0.txt`.
- Coordinator verification. All ten Scheduled runs gave the same results across five Project copies. The checks covered 48 exports, 202 historical log entries, 11 marks, a named SELECT in a list and four warehouse stub cases.

## Answer

`to_9` replaces `project.load(...)` calls in Scheduled run notebooks and Python
helpers with imports from the table files. It keeps every file at its original
path and preserves the names of SELECT results. Build and Run still work.
The checklist explains how to keep both cells or replace them with the loop.
The Upgrade marks both calls and reuses the 8.12 mark for the `json.dumps`
workaround without adding it twice. `project.check()` lists the remaining
marks after any unfinished column change and ignores archived copies.

For Projects at 8.10 through 8.13, `project.upgrade()` archives the originals
and rolls back all steps together on failure. It records the Upgrade once in
`admin/log.csv` and the Lineage state, preserving earlier entries. It uses
stand-ins for Run values, runs no Scheduled run cells and sends nothing to
the warehouse. A Project already at 9.0 needs no changes. The Toolbox version
stays at 8.13 until ticket 28.
