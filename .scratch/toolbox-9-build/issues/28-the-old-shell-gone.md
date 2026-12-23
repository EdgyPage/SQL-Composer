# The old shell deleted, and 9's modules named

Type: task
Status: resolved
Blocked by: 48, 51, 52
Size: M

## Question

8.x's shell out, 9's names in.

## Settled

Planning 08 Q1; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

The rest of the first version of this ticket is tickets 42 to 50. Steps 28f and 28g of the
[inventory](../reports/audit-of-the-old-shell/inventory.md).

- `project.py`, `workflows.py`, `decisions.py`, `seeding.py` and what only they used deleted, by the
  inventory's lists, each name grepped first as the call graph doesn't follow attributes; the old
  tests 46 and 47 clear, deleted; `tests/upgrade_from/` keeps 8.10 on (O9).
- `project_9.py` is `project.py`, with a module-level `start()` and `upgrade()`, and `tables_9.py` is
  `saved_tables.py`; no name ends in `_9`. An 8.10 Project's own `upgrade.ipynb` upgrades it.
- `seed_copy`, `write_table_reference`, `export_hive` and a Scheduled run's own lineage page and Hive file
  go, on the user's word (2026-12-23); the steps to 8.11 to 8.13 stay (U11). The offline and code audit
  lists follow each renamed file, on the user's word, allowing nothing new.

## Files

- the old shell's files, and the modules and tests that import `project_9` or `tables_9`
- `tools/toolbox_registry.py`

## Comments

- Coordinator, from 13. The 8.13 shell still reads Hive through the shared conversion
  helpers. Once its callers go, finish moving the shared Hive reader under `onboarding/`
  and check the import boundary. Keep only one reader throughout the transition.
- Coordinator, from 15. Move the shared workbook modules into onboarding/ when the
  8.13 callers go. Keep ADR 0016's reader usable alone, including copilot/workbook_text.py.
  The builder needs the same vocabulary. Keep the registry's one-way boundary.
- Coordinator, from wave 9. A standalone run_query on an Unchecked statement in
  a Project still reached unchecked._append and wrote admin_log.md. Use B11's
  admin/log.csv for in-Project calls, including bare calls in a workbench or a
  Scheduled run. Log each send once, including those through LoggedSend. Keep
  standalone logging outside Projects.
- Coordinator, from 16. Move the shared comparison helpers from project.py into
  onboarding/ when their 8.13 callers go. Keep the report headings, warnings,
  Partition results, Key checks and Hivevar handling. Retire the batch-only
  instructions, extra Partitions list and reads of sent.csv.
- Coordinator, from 17. The comparison needs rows already in Dev. The old
  run_execute(table.logic.create(), execute) advice after a drop bypasses
  Project logging. Retire that path with an explicit Saved table action for
  the first CREATE. Use the table file's create(), check the external table
  and target, log the send and action and record Lineage under B14. Show when to
  use it in the notebook. Keep the onboarding cells free of warehouse writes.

- Coordinator, 2026-12-23. Everything this needed is in: 29 to 32, 42 to 48, 51 and 52. Which old test file may go whole is in
  the Comments of [46](46-conversion-tests-ported.md) and [47](47-project-run-and-lineage-tests-ported.md);
  tests of the old shell in a file that stays sit below a line saying this ticket deletes them, and the five
  files ending `_old_shell.py` go. Move out first what the [audit](../reports/audit-of-the-old-shell/checked.md)
  says to move or keep ("Before deleting files"), but the Seed's own tests go with `seed_copy`.
  `tests/repo/test_off_the_old_shell.py` counts the texts in `sqlglot_composer/` that still name 8.x: its counts reach nothing here,
  or the rest is named for ticket 50.
- Do it in two commits' worth of work, in this order, each leaving the nearby tests passing: the deletion (28f), then
  the rename (28g), a move alone, with `git mv`, so its diff reads as moves. The inventory's call graph is old by ten
  tickets: take it again, and grep each name before deleting it. The Upgrade from 8.10 and later keeps working:
  `tests/test_to_9_accepted.py`, `test_upgrades.py`, `test_in_use_project.py` and `test_upgrade_checks_itself.py` are its proof,
  and what the Upgrade needs of a deleted module moves into the upgrade modules, unchanged.
- An 8.10 Project's own `upgrade.ipynb` runs `from sqlglot_composer import admin, hive_settings, project, run_execute,
  run_query, show_hive`, then `project.upgrade()`: the final `project.py` serves it.
- No alias is kept for `project_9` or `tables_9`: nothing with those names was ever exported to main. A Project's file that
  8.13's dev build or an early 9 wrote with one is not supported.
- `run_logic`'s entry in the offline list, and each other listed path, follows its file; none is added.
- **Tests phase, 2026-12-23.** The seams are the Toolbox's folder read as text, its public names, and a Project on
  disk through the `project` module, as an 8.10 `upgrade.ipynb` imports it. `tests/repo/test_toolbox_checks.py`: the old
  files gone, `project.py` and `saved_tables.py` in place, no working name, 127 public names, `project.__all__` as
  `["start", "upgrade"]` with help that names `help(Project.start)` and `help(Project.upgrade)`, and the five names the
  user let go defined nowhere. `test_dead_code.py`: `test_the_toolbox_defines_nothing_a_user_never_reaches`, which takes the
  call graph again and lists each name left to delete. `test_offline_policy.py`: the Toolbox's two allowed sites, no more.
  `test_suite_layout.py`: no test file ends `_9` as a working name (`_on_9`, `_teach_9` and `_for_9` stay), and
  `tests/upgrade_from/` starts at 8.10. `test_upgrade_checks_itself.py`: the module's `start()` and `upgrade()`.
  `test_off_the_old_shell.py`: the gallery no longer imports or starts 8.x's `project`; the rest it counts is ticket 50's.
- Tests of what stays, moved off the old shell by this phase, and passing: `test_upgrades.py`'s `started` is 8.13's frozen starter, as
  `start()` will make 9's layout; the 8.9 Project in `test_upgrade_checks_itself.py` is the 8.10 one with 8.9 recorded, as
  8.9's frozen Projects go. Left for the implementer: the old test files and marked parts, still there; the imports of
  `project_9` and `tables_9` in tests; and `test_the_upgrade_notebook_of_8_10_upgrades_its_project_to_9`, which passes today through
  the old module and must still pass through the new one.
- Dropped with 8.x's `check()`: it said when a newer Toolbox last wrote the Project. 9's `check()` says "Nothing to do" there, and only
  `upgrade()` refuses. For the maintainer: whether 9's should say it.
- Outside Files, met by the deletion: `tools/hive_corpus.py` and its goldens read `write_table_reference`, and
  `tools/example_gallery.py`, `example_project.py`, `usability_scenario_files.py` and `offline_policy.py`, and `AGENTS.md`, name the old or working modules.
- **Implement phase, 2026-12-23.** Built: 8.x's four modules and every definition only they, or the names the user let go, led to
  are gone, with the test files 46 and 47 cleared, `test_seed_limits.py` (the Seed's own) and `tests/upgrade_from/` 7.1 to 8.9; then
  `project.py` and `saved_tables.py` by `git mv`, with the module's `start()` and `upgrade()`, and 14 test files without `_9`. One
  worktree diff holds both steps; commit the deletion apart from the moves if the two commits are still wanted. Choices left open:
  9's Templates are `START_TEMPLATES`, as 8.x's keep `TEMPLATES` for the Upgrade until 49 moves them; a function whose own
  `project` would hide the module calls it `this_project`; in tests the module is `project_module` there; `project.upgrade()`
  finds a Project on either layout, by `KNOWN_BY` in `project_log.py`. The moves into `onboarding/` are 49's.
- Routine edits outside Files: the README's name count (127); `docs/main/examples.html`, by its tool; `tests/workers.py` and
  `tests/file_seconds.json`, and test paths named in other tests; the offline list's entry for the deleted
  `test_workflow_journeys.py`, out.
- **Left for the maintainer, outside Files, each failing until edited.** `tools/example_gallery.py` and `tests/test_example_gallery.py`: take
  out `OLD_SHELL` and `OLD_LOAD`, then write the page again, as they take 9's `project` for 8.x's and the page has lost the examples of
  `Project.start` and `Project.check`. Tests of a deleted name: `test_tables.py`, `test_warehouse_answers.py`,
  `test_example_database_intermediate.py`, `test_example_database_kinds.py`, and `tools/hive_corpus.py` with its two goldens
  (`write_table_reference`); `test_export_hive.py` and `test_hivevars.py` (`export_hive`); `test_project_files.py` (the registry's
  writers); `test_converting.py` (`marked_opt_outs`). `test_in_use_project.py`: its two tests that run an 8.x Project's notebooks after
  an Upgrade to 8.13, which needs 8.x's shell; `test_to_9_accepted.py` holds both at 9.0. `AGENTS.md` names `project_9.py` and `tables_9.py`.
  `test_how_tos.py`: two tests use `write_table_reference` and 8.x's `project.start()` in a how-to of their own. Not a fault: two setups in
  `test_usability_loop.py` or beside it build main from the last commit, so they pass once this is committed.
- **Fix phase, 2026-12-23. Nothing in Files fixes what is left, so no code changed.** The failures are of three kinds. (1) Tests of
  a name or output this ticket takes out, in files outside Files: those the implement phase lists above, unchanged, for the maintainer.
  (2) `test_usability_loop.py`'s three build main from HEAD, which still holds the five old files; the registry matches the folder on
  disk, so that refusal ends with the commit (not run). (3) Snapshot errors only: every test passed before its teardown. Of the files run again on
  the starting commit, 38 of the 43 errors are there too, as are both `test_how_tos.py` ones, so the snapshot was behind before this
  ticket. The five new ones are `database_settings` and `project.upgrade()` outside a Project, and three `check()` reports in
  `test_upgrades.py`, whose tests now call 9's `check()`. The whole-suite phase writes them.
- **Review fixes, 2026-12-23.** Fixed: the Python step refusal in `running.py` and the loop note in `project_lineage.py` name 9's calls;
  the batch branches of `onboarding_comparison.py`, `onboarding_conversion.py` and `workbook_conversion.py` are gone (`batch_writes`,
  `listed`, `for_batch`), with `proposed_name_note`, which only they reached. The nearby tests pass; the snapshot doesn't know the new refusal.
- Declined: the three `project.run_tables` texts in `converting.py`. 9 shows a user none of them: `onboarding.convert` always gives a table
  file's `definition=` and `table_file=True`, and prints only findings whose rows may differ, which a "variable" one isn't. The branch stays
  as `test_converting.py` and `test_script_tags.py`, outside Files, call it, and the first pins two of the texts.
- Findings that hold but are outside Files, for the maintainer: the wording in `core/run_values.py` (`hivevar`), `python_steps.py`,
  `notebooks.py` and `project_templates.py`; the tests of deleted names, `tools/hive_corpus.py`, `tools/example_gallery.py` and
  `AGENTS.md`, as listed above. `for_batch` in `pivot_filters.py` and `workbook_check.py` stays, as
  `test_pivot_filter_decision.py` and `test_builder_page.py` use it.
- **Finish phase, 2026-12-23. The files left outside Files, done on the coordinator's word.** Tests of a deleted name went; those of what
  9 still does call `onboarding.add_table` (a fixture, `add_source`, in `tests/conftest.py`), a Saved table's `export()`, or
  `saved_table_logic` with a file's `definition=`. `test_export_hive.py` is gone, and `tools/in_use_project.py` keeps only what its tests
  read. The gallery has `Project.start` and `Project.check` again, each run in a Project, and a test holds that "Python stops with an
  error" stands only over an error. `hive_corpus.py` lost `write_table_reference`; in both goldens no Hive changed, but seven refusals'
  fix lines did, as they named the decisions cell for a missing `location=`.
- Same phase, in the Toolbox: `converting.py` writes only a table's file now (its notebook branch, `tags_block` and `TAGS_COMMENT` are gone);
  `for_batch` is gone. New: `check()` and the import say when a newer Toolbox last wrote the Project (`other_version_line`,
  `warn_if_another_version_wrote_it`, once `warn_if_behind`). Until the raise, a Project upgraded to 9.0 gets that line, as this Toolbox is
  still 8.13. `unchecked_hive`'s note no longer offers `project.rename_table`. Mended, met by a ported test: `add_table` sent SHOW
  PARTITIONS with a reserved table name unquoted. `latest_partition` in `core/run_values.py` still does, as in 8.x: for the maintainer.
- **For ticket 50**, wording that needs more than a word, or goes when 49 moves 8.x's modules: `project_templates.py`'s head and 8.x's
  Templates; `table_logic.py`'s refusals; `scheduled_runs.py`'s refusal of a SELECT in a list and its 8.13 comments; the 8.x readers in
  `lineage/effective_logic.py`, `lineage_state.py` (`_kept_lines` names `remove_table`), `project_lineage.py` ("Table folder" on its page)
  and `graph.py`; `table_files.py`; `decision_types.py`; `workbook_conversion.py`'s head; `DAYS` in `schedule/template.py`, which the
  step to 8.13 writes; `run_values.json` in `core/refusals.py` and `unchecked.py`; and `references` imports in `converting.py`'s
  `logic()` for a query with no Saved table, which only tests read. The snapshot is the coordinator's to write.

## Answer

8.x's project.py, workflows.py, decisions.py and seeding.py are deleted with what only they used and the tests 46 and 47 cleared; seed_copy, write_table_reference, export_hive and a Scheduled run's own lineage page and Hive file are gone, on the user's word; tests/upgrade_from/ starts at 8.10. project_9.py is project.py, with a module-level start() and upgrade() that an 8.10 Project's own upgrade.ipynb calls, and tables_9.py is saved_tables.py; no name ends in _9. The Upgrade writes what it wrote. check() and the import say when a newer Toolbox last wrote the Project. add_table quotes a reserved table name.
