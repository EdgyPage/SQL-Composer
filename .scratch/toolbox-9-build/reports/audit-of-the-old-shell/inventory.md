# Inventory for ticket 28 (toolbox-9 at 8d4577e6), taken 2026-12-23

Method: an ast call graph over every `sqlglot_composer/**/*.py`. A name is "old only" when it is
reached from project.py, workflows.py, decisions.py or seeding.py and not from: the public
names, `admin.__all__`, `onboarding.__all__`, `schedule.__all__`, every name of
`lineage/__init__.py`, every public name of project_9.py, tables_9.py, checks.py and
upgrade_driver.py, all of upgrades.py, or any kept module's top-level code.
Limits: a class counts whole once reached (its methods are listed apart, by attribute name);
a call through an object's attribute isn't followed. Before deleting a name, grep it.

## 1. Toolbox modules

### Deleted

project.py (10,693 lines), workflows.py (1,488), decisions.py (2,008), seeding.py (907): 15,096
lines. No kept module imports them but `__init__.py`'s `__getattr__`
(`test_no_module_9_keeps_imports_the_old_shell` holds it).

### Kept: every other module

- Engine, unchanged: `core/`, `hive_executor.py`, `comparisons.py`, `admin.py`, `upkeep.py`,
  `checks.py`, `html_page.py`, `running.py`, `unchecked.py`, `python_steps.py`, `notebooks.py`.
- Conversion: `converting.py`, `pivot_filters.py`, `workbook_*.py`.
- 9's shell: as the task lists it, with `project_databases.py`, `project_files.py`,
  `project_log.py`, `project_templates.py`.
- Kept for the Upgrade alone: `upgrade_*.py`, `upgrades.py`, and what section 1d lists.

### 1a. Definitions in kept modules that only the old shell reaches

Module, names (count), old only:

- `admin.py` (1, 5 lines): rename_statement
- `conversion_batches.py` (2, 13 lines): batch_record_path, batch_record
- `converting.py` (14, 184 lines): CONVERSION_MARK_LINE, marked_opt_outs, WRITE_FINDING, proposed_write_of_hive, newest_version_of_hive, WRITE_IMPORT_NOTE, with_write_answered, _is_a_write_of, _offset_in, _with_imported, proposed_kind_of_hive, day_on_column, _day_given_by, _whole_number_of
- `core/refusals.py` (9, 62 lines): CHANGED_SINCE, AS_IT_WROTE, NOT_THE_BATCHS, FINISHED_FOLDER, _WHOSE, ConvertStopped, overwrite_block, refuse_overwrite_true, stop_before_overwriting
- `core/tables.py` (8, 122 lines): GUESSED, PROPOSED, give_back_folder, table_reference_text, LIKELY_ID, proposed_key_from_rows, _id_counts, _partitions_condition
- `lineage/lineage_state.py` (1, 8 lines): unrecorded_changes
- `lineage/project_lineage.py` (7, 109 lines): loop_lines, failing_logic_lines, _is_logic_not_there_yet, _DRAWN, _built_as, write_run_lineage, write_run_hive
- `notebooks.py` (1, 4 lines): notebook_bytes
- `pivot_filters.py` (27, 292 lines): PIVOT_FILTERS, PIVOT_FILTER_MARK_IN_TEXT, _CAPTION_WORDS, pivot_filters_in, _pivot_filters_in_where, _pivot_filter_of, _condition_values, _dropped_values, _value_filter_of, _caption_of, _literal_value, with_field_values_of, TIME_KEPT, DAY_KEPT, pivot_filter_record, pivot_filter_of_record, json_value, value_of_json, pivot_filters_of_batch, NOTE_START, pivot_filter_line_text, pivot_filter_note, _every_value_said, _tables_said, batch_default, answers_in_words, shown_by
- `project_files.py` (5, 19 lines): KINDS, PROD_BLOCK, CONVERSION_FOLDER, kinds_named_by, start_registry
- `project_shared.py` (1, 1 lines): PLACEHOLDER
- `scheduled_runs.py` (1, 5 lines): lines_before_steps
- `table_files.py` (1, 1 lines): NO_CONNECTION
- `unchecked.py` (2, 15 lines): run_values_written, _value_from_json
- `upgrade_notebooks.py` (1, 1 lines): OLD_SEND
- `workbook_check.py` (1, 13 lines): batch_md_lines
- `workbook_conversion.py` (9, 99 lines): WORKBOOK_FINALS, FinalOrigin, BatchWorkbooks, converted_workbook, names_kept_of, final_origins_of_batch, filters_retargeted_to, not_converted_text, is_copilots_hive_of

In all 91 names, about 953 lines.

`nobody` in the appendix marks a name no Toolbox file reads (`__all__`, `describe.StandIn` and
what it uses, `workbook_hive.map_text`, `hive_executor.executor_counts_right`,
`scheduled_runs.with_result_names`): these are not the old shell's. StandIn and map_text have
readers in tests/ and tools/; executor_counts_right is read by example_database/executor.py;
with_result_names is written into upgraded Scheduled runs by upgrade_runs.py:250. All stay.

Two whole groups to look at before deleting:
- `lineage/project_lineage.py`: `write_run_lineage`, `write_run_hive`, `loop_lines`,
  `failing_logic_lines`: a Scheduled run's own lineage page and Hive file. 9's Project has no
  call for them. Dropping the feature isn't settled in anything I read: ask.
- `pivot_filters.py`, 27 names, `workbook_conversion.BatchWorkbooks`, `core/refusals.py`'s
  convert-stops: the batch's own answers. onboarding/ has its own.

### 1b. Methods and fields only the old shell reads (by attribute name)

`ComparedRows.chosen`, `FileKind.remover`, `.named_as`, `.writes_databases`,
`Registry.mark_removed`, `Step.reads_only`, `Step.why_due`, `Workflow.instances`.

### 1c. Parameters and flags

| Function | Parameter | 9 always gives | On deletion |
|---|---|---|---|
| onboarding_conversion.scripts_given, refuse_no_file, scripts_beside_the_notebook, fold_staging_tables, _staging_choices, conversion_plan | for_batch | False | drop, keep the False branch |
| workbook_check.report_lines, _final_lines | for_batch | False | drop, keep False |
| workbook_conversion.workbook_finals, checklist_note_text | for_batch | False | drop, keep False |
| pivot_filters.answer_problem | for_batch | False (onboarding/workbook.py:261) | drop, keep False |
| pivot_filters.hive_answered | pretty, every_batch | True, False | drop both |
| onboarding_comparison.write_compare_md, its line helper | batch_writes, batch | None, False | drop |
| onboarding_comparison.compare_table_rows, _given_partition_to_compare | listed, batch | None, False | drop |
| project_making.check_no_block_imports, _importers, _imports_block | table_files | True | drop, keep True |
| project_making.check_block_name | scheduled_run_too | False | drop |
| table_files.write_reference_sheet, _left_out_of_sheet | table_files | True | drop, keep True |
| table_files.read_reference, _reference_rows | table_file | True from 9; False only from the old shell or the Upgrade | check the Upgrade's calls first |
| scheduled_runs._given_steps, _named_steps, _step_of, _refuse_given, _refuse_leave_out, _check_python_steps_have_rows | from_files | True | drop, keep True |
| scheduled_runs.build_run_in, the build, _logic_for_run, _added_writes | project=None | a Project | make it required; `_split_at_start_from`, `_start_from`, `START_FROM`, `passed_over`, `start_from_name` go (B2) |
| lineage/project_lineage.built_run_of | from_files | True | drop |
| converting: logic, _bindings, _session_settings_lines, _write_imports, _the_one_query, _ColumnNaming | table_file | mixed: compare's `query=` reads one query without it | keep where compare passes False, drop on the rest |
| converting.tags_block(where), batch_statements(named_for_files), columns_named(names, tables) | as named | default | drop |
| project_shared.log_call(skipped, result), run_for_each_name(more), project_action_call(more) | as named | default | drop |
| upgrade_files.batch_folders(include_stopped) | | True | drop |

`table_files` in column_changes.py and lineage/ is `project_lineage.table_files(root)`, a
function, and `project_log.logged_sends(table_file, ...)` is a path: neither is a flag.
As the review's O6 verifier says, `table_file=True` changes behaviour (which call is read, the
name checked against the file, how imports are searched), so its branch must be the one kept.

### 1d. Kept only because the Upgrade runs 8.x's own steps (8.11 to 8.13)

Reached from upgrade modules alone: `conversion_batches.py` whole; 16 names of
`decision_types.py` (the Decision comments and kinds); `project_templates.py`'s 8.x Templates
(`TEMPLATES`, `SAVED_TABLE`, `QUALITY_CHECKS`, `SAVED_TABLE_REFERENCE`, `NOTEBOOK_TEMPLATES` ...);
`schedule/template.py`'s `DAYS` and `LOOP`; `running.warehouse_closed_for_upgrade`;
`notebooks.write_cell_text`; `project_shared.log_call`, `this_toolbox_version`;
`table_files.REFERENCE_SHEET`; `refusals.warn_upgrade_needed`.
`table_logic.load` and `run_logic` (the reviewed `exec`): `run_logic` is used by
upgrade_driver.py and upgrade_notebooks.py; `load` also by the 8.x branches of running,
scheduled_runs and lineage/project_lineage.
The lineage modules' 8.x branches (`Registry`, `TABLE_FOLDER`, `table_notebook`,
`table_references`) serve `record_after_a_change`, which the steps before 9.0 call.
Folding those steps into `to_9` is U11, left to the user. It would let most of this go.

### 1e. Public names of 8.x that 9 no longer needs, each a user decision

- `seed_copy`: with `_seed_conditions`, `_seed_value`, `is_a_day`. B5 drops the Seed.
- `write_table_reference`: `onboarding.add_table` takes its place. It unlocks 11 names of
  core/tables.py, the engine, so check the "engine unchanged" rule.
- `export_hive`: `SavedTable.export()` takes its place, but shares `_steps_sent`,
  `_steps_held`, `_HIVE_FILE_END`, `_values_worked_out`. Given one Statement it still works
  without a Table notebook.
- `set_admin_log`: still where Admin statements outside a Project are logged. Keep.
- `check_table_reference`: `Project.check(query)` calls it. Keep.

### 1f. Still blind in a Project of 9 (O5)

`project_files.project_folder` finds a Project by `admin/registry.csv` alone, which 9 has not.
So these do nothing there: `upgrade_driver.warn_if_behind`, `unchecked._append` (falls back to a
file admin_log.md), `unchecked.record_sent`, `unchecked.record_run_values`,
`python_steps._where_it_lives`, `lineage.graph._table_folder_path`,
`table_files.write_column_changed`, `running._export_table_hive`. `project_root`, through it,
serves `database_settings()`, which so refuses in a Project of 9.
`Project.check()` names only a Project from before 8.10 (`before_8_10_line`), not one behind (H4).
`warn_if_behind`'s fix names admin/workflows/upgrade/upgrade.ipynb, which only 8.x has.
9's finder exists: `project_log.enclosing_project_folder`.

## 2. Files outside the Toolbox that name the old shell

The appendix lists every file with what it uses. This is who should change what.

### tools/

| File | Uses | Ticket |
|---|---|---|
| workflow_graph.py | workflows.WORKFLOWS, Step, kinds; project.WORKFLOW_PATH_LINES. Writes docs/workflows.md, how-to 29, the README's charts, and each `{workflow: x}` in the Copilot files | 30 retires it. The README's charts (29) and `{workflow:}` in sources 13, 14, 16, 18 (31) must go in the same state |
| workflows_page.py | workflows.*, workflow_graph.EXCEL_FLOW. Writes docs/main/workflows.html | 30: rewritten as the actions |
| copilot_files.py | `project`, `admin` as the modules of `{names: ...}`; `project.__all__` | 31: give it `Project.<method>` and onboarding's names |
| example_gallery.py | `sqlglot_composer.project.__all__`, read as it is imported, so eight other tools stop with it | 28 |
| export_clean.py | `describe_toolbox` lists the `admin` and `project` modules for the cheat sheet | 28 |
| how_to_page.py | example projects frozen at 8.13; docstring | 29 |
| copilot_eval.py | TableLogic, WORKFLOW_PATH_LINES, `project.__all__`, start, add_references, convert, write_decisions, batch_tables, load | 32, but it must import before the deletion: 28 |
| copilot_eval_tasks.py | 44 project calls, 22 admin/workflows, 69 references/ in the tasks' texts | 32 |
| usability_loop.py | workflows.WORKFLOWS, notebook_cells, notebook_path | 28 for the import, 33 for the scenarios |
| usability_scenario_files.py, usability_scenarios/ (W2, W4, W6 to W8, W11 to W14 keys) | check, run_workflow, run_tables, start, upgrade, export_lineage_difference | 28 for the import, 33 for the scenarios |
| in_use_project.py | 8.10's calls. Run once; tests/in_use/8.10 is its frozen output. tests/test_in_use_project.py imports it and calls it on the upgraded copy too | 28: keep the fixture and the part the test calls on the upgraded copy; the 8.10 writer goes |
| example_project.py, example_project_sources/ | the `_9` names alone | 28 (names) |
| offline_policy.py | `ALLOWED` names project_9.py (`Project.table`) and table_logic.py (`run_logic`) | 28, each move with the user's OK |
| toolbox_registry.py | file lists, `imports_outside`, comments | 28 |

### docs, README, Copilot, .claude

| File | Ticket |
|---|---|
| docs/clean-branch-readme.md (121 project calls, all its python blocks run as doctests, its name count checked) | 29 |
| worked_examples/how_to/ | 29 |
| worked_examples/statements/ and building_blocks/, references/ | saved_table.py and named_lists_and_lookups.py mention a call in prose: 29. The rest is engine only and stays |
| docs/main/how_to.html | generated: with 29 |
| docs/main/examples.html | generated: loses each `project.*` entry with the deletion: 28, then 30 |
| docs/main/example_projects.html | generated: with the names step, 28; its words, 30 |
| docs/main/workflows.html, docs/workflows.md | 30 (docs/workflows.md goes) |
| CONTEXT.md, CHANGES.md | 30 |
| CLAUDE.md ("A Project's admin folder", two admin/workflows paths) | 30 |
| AGENTS.md (the import-loop note names project_9 and tables_9) | 28, the rename step |
| docs/adr/0010, 0012, 0014, 0018 | history. Only 0018's last consequence ("exec goes") needs a line: it stays for the Upgrade |
| docs/copilot-eval.md | 32 |
| .claude/ | nothing names an old module; builder.md names public.py, which stays |
| tools/copilot_sources/ | 31. `{names: project.x}` is in 01, 02, 06, 07, 08, 13, 14, 16, 17, 18, 22 and 25. Ticket 31 lists 22 as kept, but it uses project.write_decisions, batch_tables and new_run_value, so it must be rewritten too |

### tests/

By an ast closure inside each file, 1,138 of the 1,611 test functions in the 60 or so files that
touch the old shell do use it. Per file in the appendix. Three kinds:
- 8.x's own behaviour, deleted with it: test_batches, test_run_workflow, test_workflow_steps,
  test_no_cell_of_your_own, test_schedule_workflow, test_decisions*, test_seed_*,
  test_compare_step, test_convert_stops_before_it_overwrites, test_fresh_start,
  test_nothing_left_behind, test_promotion, test_prod_building_blocks, test_proposals,
  test_new_run_value, test_new_scheduled_run, test_where_it_records, test_lineage_notebook,
  test_check_*, test_project, test_database_settings, journeys/test_workflow_journeys.
- Engine or kept behaviour reached through project.convert, new_table or load, to port to
  `onboarding.convert`, a table file or `Project.build_run`: test_calculation_types,
  test_conversions, test_conversion_chart, test_converting's callers, test_hivevars,
  test_script_tags, test_python_steps, test_guards_warn, test_newest_version_*,
  test_unnamed_columns_are_decisions, test_pivot_filter_decision, test_convert_workbooks,
  test_workbook_check, test_final_queries, test_self_read, test_written_read_written,
  test_write_decision, test_run_values, test_export_hive, test_build_run, test_built_run,
  test_scheduled_runs, test_run_logs, test_admin_alters, test_effective_logic,
  test_lineage_state, test_lineage_difference, test_project_lineage, test_html_page,
  test_run_lineage_and_describe_logic, test_connect.
- Tests of the repo or the Upgrade that need one call changed: test_upgrades,
  test_upgrade_checks_itself, test_in_use_project, test_usability_loop, test_example_projects,
  test_copilot_files, test_how_tos, repo/test_toolbox_checks, repo/test_workflow_graph.
A file named above needs reading, not deletion on sight: I classed them by calls and name.
tests/conftest.py imports `project.TableLogic` for hints alone (it is in table_logic.py now).

### Which how-tos run without the old shell

Run as doctests with project, workflows, decisions and seeding made unimportable:
- Pass: 11, 12, 14, 17 and 25. All are Intermediate.
- Stop, on their set-up alone (start, add_references, load or register, so a changed first step
  is likely enough): 03, 04, 13, 15, 16, 18, 19, 22, 23, 24, 27.
- Stop, on what they teach: 01, 02, 05 to 10, 20, 21, 26, 28 to 35.
Note that the five passing ones still copy the 8.13 Example project and teach references/, so 29
rewrites those lines too.

### The smallest green state between 28 and 29 to 31

If 28 deletes first, as the map has it, this must happen in the deletion commit:
- how-tos: the 30 failing ones out; the 5 renumbered; their links to 30 gone how-tos rewritten;
  one new Getting started how-to, "Start a Project", as
  `test_there_is_a_how_to_and_how_to_1_starts_a_project` and the numbering check need;
- the README: every python block that calls project, its charts and its links to how-tos
  rewritten, as test_readme.py runs each block;
- pages that stop: docs/workflows.md, docs/main/workflows.html (also in the registry's `PAGES`);
- Copilot: files 13, 14, 16 and 17 out, and the `{names: project...}` lines of 01, 02, 06, 07,
  08, 18, 22 and 25 rewritten, as copilot_files.py refuses an unknown name;
- the usability loop, copilot_eval and in_use_project ported or parked.
That is most of 29 to 31 done badly, once, to be done again. **It isn't a small state.**

Better: 29, 30 and 31 before the deletion. It works, because `Project`, `SavedTable` and `Table`
can be top-level names while the old shell still stands (tested, section 3), so the how-tos, the
README and the Copilot files can be written in their final words first. It needs `Project.start()`: until the deletion,
`from sqlglot_composer import project` still gives 8.x's module. Then the deletion has no
gap to bridge. Only the map's `Blocked by` changes: 29, 30, 31 wait on 28's steps 1 and 2, and
28's deletion waits on them. What a docstring or page says of the version (8.13 until the raise)
is generated, and written again at the raise.

## 3. Names

### Where users' files hold a working name

| Written by | Line | What it writes |
|---|---|---|
| project_templates.py | 633 (Saved table Template), 725 (workbench), 870 (onboarding: `import project_9`, `project_9.Project("..")`) | both |
| project_9.py | 124 (`RUN_LOGS_SETUP`), 97 and start()'s docstring and refusals | project_9 |
| schedule/template.py | 101 | project_9 |
| converting.py | 345, 362, 364 | SavedTable, check_columns, script_tag_answers |
| onboarding/conversion.py | 342, 614 | script_tag_function as run_value, SavedTable |
| onboarding/adding.py | 117; 80 in a refusal | Table |
| upgrade_tables.py | 313, 314, 572; marks at 947, 973, 990 | all |
| upgrade_runs.py | 119 (`Project`), 250 (`from sqlglot_composer.scheduled_runs import with_result_names`) | an internal module path, too |
| lineage/project_lineage.py | 202 READS it: `node.module != "sqlglot_composer.project_9"` finds a run's Project | must learn the new import, or a run falls out of the lineage |
| tools/example_project.py 241 and its sources | | SavedTable, Table |

So the Example projects hold 37 such lines (19 SavedTable, 8 Table, 8 Project, 2 project_9), and every Project `to_9` writes will. None has been
exported yet, so no Project of a user's holds one, and no alias is needed.

### Table now, and whether 9's can take its place

- Now `from sqlglot_composer import Table` gives `core.tables.Table`, a Table reference: no
  methods. `tables_9.Table` is a subclass of it, adding `latest_partition(query)` and
  `rows(query)` and reading a column before a method of the same name. `SavedTable` and `Project`
  aren't exported at all.
- **Yes, 9's can take its place, and `from sqlglot_composer import Project, SavedTable, Table` can
  be the one import.** Tried in a scratch copy: public.py importing the three from project_9 and
  tables_9. It imports with no loop. Of 5,466 passing tests (the suite but for the how-to,
  gallery, evaluation, export, Upgrade, in-use, README, workbook, corpus and builder files), five
  more fail and all are about docstrings: the worked-example rule for Project, SavedTable and
  Table, Table's first line, and help(Table)'s words on a Hive variable in a location. 60
  setups errored with and without the change, as the copy lacked 8.11 and 8.12's frozen
  projects. The Upgrade's own tests were not run.
- core's checks are `isinstance(t, Table)` on the base class, so a subclass passes. The tables
  core makes itself (derived(...)) stay the base class, so `isinstance(derived, Table)` with the
  exported name is False. No kept code asks that through the public name.
- To do: move core's Table docstring's worked example and storage words onto the exported Table;
  give Project and SavedTable a worked example that runs; the README's count of names.
- For an 8.10 Project, `to_9` then leaves a source table's `from sqlglot_composer import Table`
  line as it is, and splits nothing: `_table_edits` changes Table to SavedTable in place for a
  Saved table.

### Proposed final names

| Now | Final | Why |
|---|---|---|
| `from sqlglot_composer.project_9 import Project` | `from sqlglot_composer import Project` | the one import |
| `from sqlglot_composer.tables_9 import SavedTable` / `Table` | `from sqlglot_composer import SavedTable, Table` | |
| `check_columns`, `script_tag_answers`, `script_tag_function` | same names, from `sqlglot_composer` | table files hold them |
| `sqlglot_composer.scheduled_runs.with_result_names` | same name, from `sqlglot_composer` | upgraded Scheduled runs hold it |
| `project_9.start()` | `Project.start()`, with the module's `project.start()` kept for B7's words | a notebook's variable is `project`, which hides a module `project`. The user's choice |
| project_9.py | project.py | free once the old one goes |
| tables_9.py | saved_tables.py | core/tables.py exists, and tests, dead-code checks and toolbox_module find a file by its stem |
| project_templates.TEMPLATES_9 | TEMPLATES | 8.x's TEMPLATES and Workflow Templates go to a new upgrade_templates.py |
| onboarding_conversion.py | onboarding/scripts.py | only onboarding/ imports it |
| onboarding_comparison.py | onboarding/compared_rows.py | tables_9 imports `answered_tags` from it, which goes to saved_tables.py first |
| converting.py, pivot_filters.py, workbook_conversion.py | the same names in onboarding/ | only onboarding/ and each other import them |
| workbook_reader, _formula_reader, _formulas, _m_reader, _power_query, _hive, _pivot_hive, _totals, _check | a new subfolder workbooks/, not onboarding/ | see below |
| conversion_batches.py | into upgrade_files.py | only the Upgrade reads a batch then |
| decision_types.py | keeps TableKind, TableWrite, PivotFilterAnswer, location_under; its 16 texts to upgrade_workflows.py | |
| project_shared.py, project_making.py, project_files.py, project_log.py, project_databases.py, table_files.py, table_logic.py, column_changes.py | kept | none is a working name. table_logic.py loses `load`; `run_logic` could move to an upgrade module, which needs the user's OK in the offline list |
| tests/test_*_9.py, tests/test_lineage_on_9.py | without `_9` | test_project_9.py becomes test_project.py once the old file goes |

**workbook_*.py can't go into onboarding/ as 28's Done when says.** builder_page.py imports
workbook_check, _formulas, _power_query and _reader; the registry lets nothing outside onboarding/
import it; and importing it runs onboarding/__init__.py, which imports the Project, which imports
builder_page.py: a loop. A neutral workbooks/ keeps the rule. copilot/workbook_text.py's path and
the registry's `WORKBOOK_READER` change with it, and copilot/ ships, so main's text file too.

### Coming from 8.10

A user's old admin/workflows/upgrade/upgrade.ipynb runs, on the new Toolbox:
`from sqlglot_composer import admin, hive_settings, project, run_execute, run_query, show_hive`,
then `project.upgrade()`. So the final project.py needs a module-level `upgrade()` that finds the
8.10 Project (by admin/registry.csv) and calls `Project(root).upgrade()`, and those names must
stay public. No ticket says this. Without it the Upgrade's one documented way in fails, and
`warn_if_behind`'s fix names that same notebook.

### Found on the way, checked in a new Project of 9

- `database_settings("mart_dev")`, public, refuses in every Project of 9: "run outside a
  Project", as it looks for admin/registry.csv.
- With project_version.txt set back to 8.11, the import warned nothing and `check()` said
  "Nothing to do" (H4 and O5 still open; 36 covered only a Project before 8.10).

## 4. Ticket 28 in steps

Each is one agent's, leaves the suite green, and is merged before the next. Order: 28a, 28b, then
29, 30, 31 (side by side), then 28c to 28j. Every step regenerates what the Toolbox writes
(Example projects, docs/main, the snapshot) and runs the whole suite once.

**28a One import (M).** Project, SavedTable, Table, check_columns, script_tag_answers,
script_tag_function, with_result_names public; `Project.start()`; every written line of section 3
in the final form; the lineage reader finds a Project by the new import.
Files: public.py, `__init__.py`'s docstring, tables_9.py, project_9.py (docstrings, two texts),
core/tables.py (docstring), project_templates.py, schedule/template.py, converting.py,
onboarding/{adding,conversion}.py, upgrade_tables.py, upgrade_runs.py,
lineage/project_lineage.py; tools/example_project.py and its sources; example_projects/;
tests/test_docstrings.py, repo/test_levels.py, repo/test_toolbox_checks.py and what compares
written text; the README's name count.

**28b 9 finds its own Project (M).** H4, O5: one finder for both layouts; the import and `check()`
say when a Project is behind and name `upgrade()`; a bare send logged once in admin/log.csv;
an Unchecked statement's entry too; `database_settings()` works; the module-level `upgrade()`'s
words; the workbench's two lineage exports.
Files: project_files.py, project_log.py, project_databases.py, unchecked.py, running.py,
python_steps.py, lineage/graph.py, upgrade_driver.py, project_9.py, project_templates.py;
example_projects/; tests/test_admin_9.py, test_project_check_9.py, test_admin_log.py,
test_upgrade_checks_itself.py.

**29, 30, 31 here.** 30 deletes workflow_graph.py, docs/workflows.md and their tests once 29 has
dropped the README's charts and how-to 29, and 31 `{workflow:}`: so 30 last of the three, or it
leaves workflow_graph.py to 28f.

**28c Tests of what stays, off the old shell: conversion (L).** Port the conversion, workbook and
Pivot filter tests to onboarding. Files: tests only (test_calculation_types, test_conversions,
test_conversion_chart, test_script_tags, test_hivevars, test_newest_version_*,
test_unnamed_columns_are_decisions, test_pivot_filter_decision, test_convert_workbooks,
test_workbook_check, test_final_queries, test_write_decision, test_run_values).

**28d Tests of what stays: runs, lineage, admin (L).** Files: tests only (test_build_run,
test_built_run, test_scheduled_runs, test_run_logs, test_guards_warn, test_python_steps,
test_self_read, test_written_read_written, test_export_hive, test_admin_alters,
test_effective_logic, test_lineage_state, test_lineage_difference, test_project_lineage,
test_html_page, test_connect, conftest.py). Settle first whether a run's own lineage page and
Hive file stay.

**28e Tools off the old shell (M).** example_gallery.py, export_clean.py, copilot_eval.py,
usability_loop.py, usability_scenario_files.py, workflow_warehouse.py if needed; in_use_project.py
cut to what its test calls; journeys rewritten for 9 (or parked for 33). Files: those, their tests,
tests/journeys/, tools/usability_scenarios/. The tasks' and scenarios' words stay with 32 and 33.

**28f The deletion (M, mostly removal).** project.py, workflows.py, decisions.py, seeding.py; the
8.x-only tests; the old-only names of 1a and 1b; `__init__.py`'s `__getattr__` (gives nothing
until 28g, one commit later, or do both in one); tests/upgrade_from/7.1 to 8.9 (1,253 files, O9).
Files: those, toolbox_registry.py, repo/test_toolbox_checks.py (OLD_SHELL, MOVED_OUT),
repo/test_dead_code.py, tests/workers.py, tests/file_seconds.json, docs/main/examples.html.

**28g The rename (S, mechanical).** project_9.py to project.py with module-level start() and
upgrade(); tables_9.py to saved_tables.py; TEMPLATES_9; the `_9` tests. Files: the modules that import
them (appendix D lists project_9's), AGENTS.md, offline_policy.py's `ALLOWED` (the user's OK), toolbox_registry.py,
tests. Kept apart from 28f so its diff is moves alone.

**28h One path (M).** O6: section 1c's flags and `project=None`; START_FROM; batch-only wording;
8.x branches no Upgrade step uses. Files: scheduled_runs.py, table_files.py, project_making.py,
project_shared.py, pivot_filters.py, workbook_check.py, workbook_conversion.py, converting.py,
onboarding_*.py, onboarding/, lineage/project_lineage.py, schedule/, and their tests.

**28i The folders (S to M, moves).** Section 3's onboarding/ and workbooks/ moves,
upgrade_templates.py, conversion_batches.py folded. Files: those, toolbox_registry.py,
copilot/workbook_text.py, checks of the folder, docs/agents/standards.md, tests' imports,
offline_policy.py and code_audit.py's paths (workbook_reader.py is in `AUDITED`).

**28j Words and the raise (M).** O8, H10: scheduled_runs.py's and schedule/logs.py's docstrings,
the lineage pages' and state's words, refusals naming 8.x calls (section 1's `COUNT` files:
scheduled_runs 37, unchecked 35, lineage/project_lineage 26, running 21, table_logic 16). Then ask
the user, and only on yes version.txt to 9.0, with every generated file written again and
tests/test_upgrades.py. The code review and the beginner reader run here over 28 whole.

For the user before 28a: `Project.start()` or `project.start()`; before 28d, whether a Scheduled
run keeps its lineage page and Hive file; before 28f, U11 (folding the 8.11 to 8.13 steps into
to_9), seed_copy, write_table_reference and export_hive; in 28g and 28i the offline list's paths;
in 28j the raise.


## Appendix A. Each old-only or unread name, and who names it

roots none []
## __init__.py
- __all__ (1 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
- __getattr__ (6 lines) ; nobody ; referenced in ; tools/tests: tests/repo/test_toolbox_checks.py, docs/main/how_to.html
## admin.py
- rename_statement (5 lines) ; old ; referenced in project; tools/tests: 
- __all__ (3 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## conversion_batches.py
- batch_record_path (7 lines) ; old ; referenced in conversion_batches,project,workflows; tools/tests: 
- batch_record (6 lines) ; old ; referenced in pivot_filters,project,workbook_conversion,workflows; tools/tests: 
## converting.py
- CONVERSION_MARK_LINE (1 lines) ; old ; referenced in project; tools/tests: tools/example_project.py
- marked_opt_outs (28 lines) ; old ; referenced in project; tools/tests: tests/test_converting.py
- WRITE_FINDING (1 lines) ; old ; referenced in project; tools/tests: 
- proposed_write_of_hive (16 lines) ; old ; referenced in project; tools/tests: tests/test_newest_version_write.py, tests/test_write_decision.py
- newest_version_of_hive (14 lines) ; old ; referenced in converting,project; tools/tests: tests/test_newest_version_write.py
- WRITE_IMPORT_NOTE (1 lines) ; old ; referenced in converting; tools/tests: 
- with_write_answered (41 lines) ; old ; referenced in project; tools/tests: 
- _is_a_write_of (6 lines) ; old ; referenced in converting; tools/tests: 
- _offset_in (6 lines) ; old ; referenced in converting; tools/tests: 
- _with_imported (12 lines) ; old ; referenced in converting; tools/tests: 
- proposed_kind_of_hive (6 lines) ; old ; referenced in project; tools/tests: 
- day_on_column (21 lines) ; old ; referenced in seeding; tools/tests: tests/test_seed_widened.py
- _day_given_by (15 lines) ; old ; referenced in converting; tools/tests: 
- _whole_number_of (16 lines) ; old ; referenced in converting; tools/tests: 
## core/calculations.py
- __all__ (16 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## core/clauses.py
- __all__ (22 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## core/conditions.py
- __all__ (18 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## core/describe.py
- DESCRIBE_COLUMNS (1 lines) ; nobody ; referenced in core.describe; tools/tests: tests/test_describe.py, tests/test_tables.py, tests/test_warehouse_answers.py
- COLUMNS_HEADER (1 lines) ; nobody ; referenced in core.describe; tools/tests: 
- WAYS (1 lines) ; nobody ; referenced in core.describe; tools/tests: tests/test_describe.py, tests/test_saved_table_storage.py, tests/test_tables.py
- of_table (21 lines) ; nobody ; referenced in core.describe; tools/tests: tests/hive_corpus_cases.py, tests/test_describe.py, tests/test_kinds.py
- printed (15 lines) ; nobody ; referenced in core.describe; tools/tests: tools/copilot_eval.py, tools/eval_runs.py, tools/example_gallery.py, tools/example_projects_page.py, tools/excel_eval.py, tools/hive_corpus.py, tools/how_to_page.py, tools/in_use_project.py, tools/not
- _hive_columns (17 lines) ; nobody ; referenced in core.describe; tools/tests: 
- _hive_column_row (3 lines) ; nobody ; referenced in core.describe; tools/tests: 
- _hive_details (19 lines) ; nobody ; referenced in core.describe; tools/tests: 
- _compact_columns (15 lines) ; nobody ; referenced in core.describe; tools/tests: 
- _compact_details (18 lines) ; nobody ; referenced in core.describe; tools/tests: 
- _backticked_names (2 lines) ; nobody ; referenced in core.describe; tools/tests: 
- _input_format (4 lines) ; nobody ; referenced in core.describe; tools/tests: 
- StandIn (54 lines) ; nobody ; referenced in ; tools/tests: tools/hive_corpus.py, tools/workflow_warehouse.py, tests/builder_browser.py, tests/hive_corpus_cases.py, tests/test_add_table_9.py, tests/test_admin_module.py, tests/test_change_column_9.py, tests/tes
- _lookup_name (3 lines) ; nobody ; referenced in core.describe; tools/tests: 
## core/refusals.py
- CHANGED_SINCE (1 lines) ; old ; referenced in core.refusals,project; tools/tests: 
- AS_IT_WROTE (1 lines) ; old ; referenced in core.refusals,project; tools/tests: 
- NOT_THE_BATCHS (1 lines) ; old ; referenced in core.refusals,project; tools/tests: 
- FINISHED_FOLDER (1 lines) ; old ; referenced in core.refusals,project; tools/tests: 
- _WHOSE (10 lines) ; old ; referenced in core.refusals; tools/tests: 
- ConvertStopped (8 lines) ; old ; referenced in core.refusals,project; tools/tests: 
- overwrite_block (6 lines) ; old ; referenced in core.refusals,project; tools/tests: tests/test_convert_stops_before_it_overwrites.py
- refuse_overwrite_true (12 lines) ; old ; referenced in project; tools/tests: 
- stop_before_overwriting (22 lines) ; old ; referenced in project; tools/tests: 
## core/stacking.py
- __all__ (2 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## core/tables.py
- GUESSED (1 lines) ; old ; referenced in core.tables,decisions; tools/tests: tests/repo/test_toolbox_checks.py
- PROPOSED (2 lines) ; old ; referenced in core.tables,decisions; tools/tests: tests/test_batches.py, tests/repo/test_toolbox_checks.py
- give_back_folder (4 lines) ; old ; referenced in project; tools/tests: 
- table_reference_text (35 lines) ; old ; referenced in project; tools/tests: 
- LIKELY_ID (1 lines) ; old ; referenced in core.tables; tools/tests: 
- proposed_key_from_rows (45 lines) ; old ; referenced in project; tools/tests: 
- _id_counts (16 lines) ; old ; referenced in core.tables; tools/tests: 
- _partitions_condition (18 lines) ; old ; referenced in core.tables; tools/tests: 
## core/windows.py
- __all__ (11 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## hive_executor.py
- executor_counts_right (6 lines) ; nobody ; referenced in ; tools/tests: 
## lineage/graph.py
- __all__ (1 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## lineage/lineage_state.py
- unrecorded_changes (8 lines) ; old ; referenced in project; tools/tests: 
## lineage/project_lineage.py
- loop_lines (15 lines) ; old ; referenced in project; tools/tests: 
- failing_logic_lines (7 lines) ; old ; referenced in project; tools/tests: 
- _is_logic_not_there_yet (10 lines) ; old ; referenced in lineage.project_lineage; tools/tests: 
- _DRAWN (1 lines) ; old ; referenced in lineage.project_lineage; tools/tests: 
- _built_as (5 lines) ; old ; referenced in lineage.project_lineage; tools/tests: 
- write_run_lineage (37 lines) ; old ; referenced in project; tools/tests: 
- write_run_hive (34 lines) ; old ; referenced in project; tools/tests: 
## notebooks.py
- notebook_bytes (4 lines) ; old ; referenced in project; tools/tests: tests/test_admin_alters.py, tests/test_prod_building_blocks.py, tests/test_promotion.py, tests/test_workflow_steps.py
## onboarding/__init__.py
- __all__ (1 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## pivot_filters.py
- PIVOT_FILTERS (1 lines) ; old ; referenced in pivot_filters,project; tools/tests: tests/test_copilot_files.py, tests/test_pivot_filter_decision.py, worked_examples/how_to/33_convert_an_excel_workbook.py, docs/main/examples.html, docs/main/how_to.html
- PIVOT_FILTER_MARK_IN_TEXT (3 lines) ; old ; referenced in pivot_filters; tools/tests: 
- _CAPTION_WORDS (2 lines) ; old ; referenced in pivot_filters; tools/tests: 
- pivot_filters_in (27 lines) ; old ; referenced in project; tools/tests: tests/test_convert_workbooks.py
- _pivot_filters_in_where (5 lines) ; old ; referenced in pivot_filters; tools/tests: 
- _pivot_filter_of (14 lines) ; old ; referenced in pivot_filters; tools/tests: 
- _condition_values (16 lines) ; old ; referenced in pivot_filters; tools/tests: 
- _dropped_values (13 lines) ; old ; referenced in pivot_filters; tools/tests: 
- _value_filter_of (18 lines) ; old ; referenced in pivot_filters; tools/tests: 
- _caption_of (7 lines) ; old ; referenced in pivot_filters; tools/tests: 
- _literal_value (7 lines) ; old ; referenced in pivot_filters; tools/tests: 
- with_field_values_of (8 lines) ; old ; referenced in project; tools/tests: 
- TIME_KEPT (1 lines) ; old ; referenced in pivot_filters; tools/tests: 
- DAY_KEPT (1 lines) ; old ; referenced in pivot_filters; tools/tests: 
- pivot_filter_record (7 lines) ; old ; referenced in project; tools/tests: 
- pivot_filter_of_record (8 lines) ; old ; referenced in pivot_filters; tools/tests: 
- json_value (8 lines) ; old ; referenced in pivot_filters,project; tools/tests: 
- value_of_json (7 lines) ; old ; referenced in pivot_filters,project; tools/tests: 
- pivot_filters_of_batch (9 lines) ; old ; referenced in project; tools/tests: tests/test_convert_workbooks.py
- NOTE_START (1 lines) ; old ; referenced in pivot_filters,project; tools/tests: 
- pivot_filter_line_text (22 lines) ; old ; referenced in project; tools/tests: 
- pivot_filter_note (27 lines) ; old ; referenced in project; tools/tests: tests/test_pivot_filter_decision.py
- _every_value_said (24 lines) ; old ; referenced in pivot_filters; tools/tests: 
- _tables_said (12 lines) ; old ; referenced in pivot_filters; tools/tests: 
- batch_default (10 lines) ; old ; referenced in project; tools/tests: 
- answers_in_words (18 lines) ; old ; referenced in project; tools/tests: 
- shown_by (16 lines) ; old ; referenced in pivot_filters; tools/tests: 
## project_files.py
- KINDS (1 lines) ; old ; referenced in project,project_files; tools/tests: tools/workflows_page.py, tools/workflow_graph.py, tests/test_html_page.py, tests/test_project_files.py, tests/test_table_drawing.py, tests/repo/test_workflow_graph.py, tests/sqlglot_checks/test_sqlglo
- PROD_BLOCK (5 lines) ; old ; referenced in project; tools/tests: 
- CONVERSION_FOLDER (5 lines) ; old ; referenced in project; tools/tests: tests/test_conversions.py
- kinds_named_by (5 lines) ; old ; referenced in project; tools/tests: tests/test_project_files.py
- start_registry (3 lines) ; old ; referenced in project; tools/tests: tests/test_lineage_state.py, tests/test_project_files.py
## project_shared.py
- PLACEHOLDER (1 lines) ; old ; referenced in lineage.project_lineage,project; tools/tests: tools/excel_eval.py, tools/local_paths.py, tools/offline_policy.py, tests/test_connect.py, tests/test_decisions.py, tests/test_project_templates.py, tests/repo/test_lean_hive.py
## public.py
- __all__ (141 lines) ; nobody ; referenced in __init__; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## python_steps.py
- __all__ (1 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## running.py
- __all__ (1 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## schedule/__init__.py
- __all__ (2 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## scheduled_runs.py
- with_result_names (15 lines) ; nobody ; referenced in ; tools/tests: 
- lines_before_steps (5 lines) ; old ; referenced in lineage.project_lineage; tools/tests: 
## table_files.py
- NO_CONNECTION (1 lines) ; old ; referenced in project; tools/tests: 
## unchecked.py
- run_values_written (8 lines) ; old ; referenced in project; tools/tests: 
- _value_from_json (7 lines) ; old ; referenced in unchecked; tools/tests: 
- __all__ (2 lines) ; nobody ; referenced in ; tools/tests: tools/copilot_eval.py, tools/copilot_files.py, tools/example_gallery.py, tools/export_clean.py, tests/test_admin_alters.py, tests/test_admin_module.py, tests/test_built_run.py, tests/test_copilot_file
## upgrade_notebooks.py
- OLD_SEND (1 lines) ; old ; referenced in project; tools/tests: 
## workbook_check.py
- batch_md_lines (13 lines) ; old ; referenced in project; tools/tests: 
## workbook_conversion.py
- WORKBOOK_FINALS (1 lines) ; old ; referenced in project,workbook_conversion; tools/tests: 
- FinalOrigin (7 lines) ; old ; referenced in project,workbook_conversion; tools/tests: tests/test_convert_workbooks.py
- BatchWorkbooks (56 lines) ; old ; referenced in project; tools/tests: 
- converted_workbook (9 lines) ; old ; referenced in project; tools/tests: 
- names_kept_of (6 lines) ; old ; referenced in project; tools/tests: 
- final_origins_of_batch (6 lines) ; old ; referenced in project; tools/tests: tests/test_convert_workbooks.py
- filters_retargeted_to (4 lines) ; old ; referenced in project; tools/tests: 
- not_converted_text (5 lines) ; old ; referenced in project; tools/tests: 
- is_copilots_hive_of (5 lines) ; old ; referenced in project; tools/tests: 
## workbook_hive.py
- NOTE_HEADINGS (2 lines) ; nobody ; referenced in workbook_hive; tools/tests: 
- map_text (21 lines) ; nobody ; referenced in ; tools/tests: tools/formula_workbook_examples.py, tests/test_formula_workbook.py, tests/test_workbook_hive.py, tests/test_workbook_power_query.py, tests/sqlglot_checks/test_sqlglot_workbook_pivot_hive.py
- _sources_shown (14 lines) ; nobody ; referenced in workbook_hive; tools/tests: 
- _piece_shown (6 lines) ; nobody ; referenced in workbook_hive; tools/tests: 
total lines 1419


## Appendix B. Files outside the Toolbox: path (lines) | old names imported | words found

AGENTS.md (136) |  | _9 name:6
CHANGES.md (2811) |  | project.<fn>:115 run_workflow:9 references/:15 admin/workflows:27 sent.csv/admin_log.md:6 SEED:10 START_FROM:7
CLAUDE.md (313) |  | admin/workflows:2
CONTEXT.md (801) |  | project.<fn>:1 references/:2
copilot/00_start_here.txt (147) |  | references/:2 admin/workflows:1
copilot/01_imports_and_project.txt (181) |  | project.<fn>:8 references/:10 admin/workflows:1
copilot/02_table_references.txt (162) |  | references/:6
copilot/03_build_a_statement.txt (186) |  | references/:3
copilot/04_joins.txt (178) |  | references/:7
copilot/05_windows_and_subtotals.txt (180) |  | references/:4
copilot/06_save_a_table.txt (178) |  | project.<fn>:3 references/:5
copilot/07_convert_hive.txt (161) |  | project.<fn>:6 references/:2
copilot/08_check_and_compare.txt (168) |  | project.<fn>:9 references/:3
copilot/09_fix_a_refusal.txt (163) |  | references/:2
copilot/10_hand_written_hive_and_functions.txt (165) |  | references/:3
copilot/13_workflows.txt (172) |  | project.<fn>:9 run_workflow:2
copilot/14_workflows_new_tables_and_upkeep.txt (204) |  | project.<fn>:13 run_workflow:3 admin/workflows:1
copilot/16_workflows_promote.txt (159) |  | project.<fn>:13 run_workflow:1 admin/workflows:1 SEED:1
copilot/17_run_values_and_seed_limits.txt (167) |  | project.<fn>:9 references/:1
copilot/18_scheduled_runs.txt (186) |  | project.<fn>:5 references/:1 admin/workflows:1 START_FROM:3
copilot/21_growing_a_converted_pivot.txt (151) |  | references/:2
copilot/22_pivot_filters_at_scale.txt (156) |  | project.<fn>:2 references/:1
copilot/25_change_and_clean_up_a_saved_table.txt (163) |  | project.<fn>:4 references/:3
copilot/all_in_one/all_copilot_files.txt (4240) |  | project.<fn>:81 run_workflow:6 references/:55 admin/workflows:5 SEED:1 START_FROM:3
docs/adr/0010-a-table-notebooks-logic-is-loaded-from-its-cell.md (33) |  | project.<fn>:1
docs/adr/0012-query-and-execute.md (53) |  | project.<fn>:1
docs/adr/0014-a-conversion-keeps-what-converts.md (56) |  | project.<fn>:1
docs/adr/0018-a-table-is-one-file-imported.md (41) |  | references/:1
docs/clean-branch-readme.md (2217) |  | project.<fn>:121 run_workflow:5 references/:36 admin/workflows:22 sent.csv/admin_log.md:2 registry.csv:1 SEED:3 START_FROM:1
docs/copilot-eval.md (474) |  | references/:1
docs/main/example_projects.html (12368) |  | project.<fn>:30 references/:2 _9 name:39
docs/main/examples.html (5772) |  | project.<fn>:122 run_workflow:5 references/:131 admin/workflows:27 sent.csv/admin_log.md:13 SEED:16 START_FROM:8 _9 name:10
docs/main/how_to.html (26285) |  | project.<fn>:830 run_workflow:24 references/:2082 admin/workflows:668 sent.csv/admin_log.md:180 registry.csv:85 SEED:41 START_FROM:9
docs/main/workflows.html (285) |  | project.<fn>:6 run_workflow:1 references/:2 admin/workflows:10 sent.csv/admin_log.md:1
docs/workflows.md (314) |  | project.<fn>:19
example_projects/intermediate/README.md (135) |  | project.<fn>:3
example_projects/intermediate/admin/lineage/20260925-060000-project.html (638) |  | project.<fn>:1
example_projects/intermediate/admin/lineage/20260925-060000-project.md (481) |  | project.<fn>:1
example_projects/intermediate/admin/onboarding.ipynb (221) |  | project.<fn>:1 _9 name:2
example_projects/intermediate/admin/project_version.txt (3) |  | project.<fn>:2
example_projects/intermediate/admin/run_logs.ipynb (57) |  | _9 name:1
example_projects/intermediate/admin/templates/building_block.py (61) |  | project.<fn>:1
example_projects/intermediate/admin/templates/saved_table.py (40) |  | _9 name:1
example_projects/intermediate/admin/templates/scheduled_run.py (112) |  | _9 name:1
example_projects/intermediate/admin/workbench.ipynb (152) |  | project.<fn>:2 _9 name:1
example_projects/intermediate/scheduled_runs/daily_team/daily_team.ipynb (143) |  | _9 name:1
example_projects/intermediate/scheduled_runs/weekly_team/weekly_team.ipynb (154) |  | _9 name:1
example_projects/intermediate/tables/mart_dev/budget_overruns.py (87) |  | _9 name:1
example_projects/intermediate/tables/mart_dev/job_day_costs.py (65) |  | _9 name:1
example_projects/intermediate/tables/mart_dev/job_day_facts.py (75) |  | _9 name:1
example_projects/intermediate/tables/mart_dev/job_events_checks.py (90) |  | _9 name:1
example_projects/intermediate/tables/mart_dev/job_hours.py (101) |  | _9 name:1
example_projects/intermediate/tables/mart_dev/job_notes.py (70) |  | _9 name:1
example_projects/intermediate/tables/mart_dev/team_days.py (132) |  | _9 name:1
example_projects/intermediate/tables/mart_dev/team_failures.py (117) |  | _9 name:1
example_projects/intermediate/tables/mart_prod/job_day_costs.py (65) |  | _9 name:1
example_projects/intermediate/tables/mart_prod/job_day_facts.py (75) |  | _9 name:1
example_projects/intermediate/tables/mart_prod/team_days.py (132) |  | _9 name:1
example_projects/intermediate/tables/ops/job_events.py (33) |  | _9 name:1
example_projects/intermediate/tables/ops/job_owners.py (27) |  | _9 name:1
example_projects/intermediate/tables/ops/region_budgets.py (26) |  | _9 name:1
example_projects/intermediate/tables/ops/region_costs.py (27) |  | _9 name:1
example_projects/intermediate/tables/ops/team_notes.py (25) |  | _9 name:1
example_projects/intermediate/warehouse.py (86) |  | references/:1
example_projects/starter/README.md (78) |  | project.<fn>:2
example_projects/starter/admin/lineage/20260925-060000-project.html (462) |  | project.<fn>:2
example_projects/starter/admin/lineage/20260925-060000-project.md (220) |  | project.<fn>:2
example_projects/starter/admin/onboarding.ipynb (221) |  | project.<fn>:1 _9 name:2
example_projects/starter/admin/project_version.txt (3) |  | project.<fn>:2
example_projects/starter/admin/run_logs.ipynb (57) |  | _9 name:1
example_projects/starter/admin/templates/building_block.py (61) |  | project.<fn>:1
example_projects/starter/admin/templates/saved_table.py (40) |  | _9 name:1
example_projects/starter/admin/templates/scheduled_run.py (112) |  | _9 name:1
example_projects/starter/admin/workbench.ipynb (152) |  | project.<fn>:2 _9 name:1
example_projects/starter/tables/mart_dev/alerts_per_job.py (72) |  | _9 name:1
example_projects/starter/tables/mart_dev/alerts_per_severity.py (77) |  | _9 name:1
example_projects/starter/tables/mart_dev/daily_job_runs.py (69) |  | _9 name:1
example_projects/starter/tables/mart_dev/team_day.py (93) |  | _9 name:1
example_projects/starter/tables/mart_prod/daily_job_runs.py (69) |  | _9 name:1
example_projects/starter/tables/mart_prod/team_day.py (93) |  | _9 name:1
example_projects/starter/tables/ops/job_runs.py (34) |  | _9 name:1
example_projects/starter/tables/ops/jobs.py (23) |  | _9 name:1
example_projects/starter/tables/ops/run_alerts.py (31) |  | _9 name:1
example_projects/starter/warehouse.py (86) |  | references/:1
tests/conftest.py (548) | project.TableLogic | references/:1 sent.csv/admin_log.md:1
tests/file_seconds.json (176) |  | run_workflow:1
tests/hive_corpus/sqlglot_composer-30.34.0.txt (39459) |  | references/:3
tests/hive_corpus/sqlglot_composer.txt (39459) |  | references/:3
tests/hive_corpus_cases.py (1419) |  | SEED:2
tests/journeys/test_usability_scenarios.py (135) |  | references/:1 admin/workflows:2
tests/journeys/test_workflow_journeys.py (2849) | project.batch_tables, project.check, project.load, project.promote, project.promoted_tables, project.remove_scheduled_run, project.run_workflow, project.start, project.upgrade, project.write_decisions | project.<fn>:40 run_workflow:76 references/:4 admin/workflows:3 sent.csv/admin_log.md:4 SEED:9 START_FROM:3
tests/repo/test_dead_code.py (316) | project | 
tests/repo/test_export_clean.py (770) |  | references/:1
tests/repo/test_levels.py (267) |  | references/:6 _9 name:2
tests/repo/test_no_retired_name.py (42) |  | admin/workflows:3
tests/repo/test_one_source_of_steps.py (116) |  | project.<fn>:1 admin/workflows:1
tests/repo/test_toolbox_checks.py (771) | project.__all__ | run_workflow:1 SEED:5 _9 name:9
tests/repo/test_workflow_graph.py (64) | workflows.FIDDLING, workflows.FILE_STEP, workflows.KINDS, workflows.Step, workflows.WORKFLOWS, workflows.Workflow | 
tests/test_add_table_9.py (237) |  | _9 name:5
tests/test_admin_9.py (315) |  | sent.csv/admin_log.md:2 registry.csv:1 _9 name:38
tests/test_admin_alters.py (537) | project.new_table, project.register, project.rename_table, project.start, project.table_reference | project.<fn>:2 references/:10 sent.csv/admin_log.md:3
tests/test_admin_log.py (188) |  | sent.csv/admin_log.md:7
tests/test_admin_module.py (524) |  | sent.csv/admin_log.md:2
tests/test_batches.py (1122) | project.add_references, project.batch_tables, project.check, project.compare_batch, project.convert, project.load, project.run_tables, project.seed_tables, project.start, project.write_decisions | project.<fn>:59 references/:4 admin/workflows:1 sent.csv/admin_log.md:1 SEED:1
tests/test_build_run.py (412) | project.TableLogic, project.build_run, project.load, project.new_scheduled_run, project.new_table, project.start | project.<fn>:4 START_FROM:12
tests/test_built_run.py (417) | project.build_run, project.load, project.new_scheduled_run, project.new_table, project.start | project.<fn>:9 sent.csv/admin_log.md:1 START_FROM:12
tests/test_calculation_types.py (105) | project.add_references, project.convert, project.start | project.<fn>:2
tests/test_change_and_remove_9.py (591) |  | _9 name:4
tests/test_change_column_9.py (1189) |  | project.<fn>:22 _9 name:9
tests/test_check_open_kinds.py (87) | project.check, project.write_decisions | project.<fn>:4 references/:2 SEED:3
tests/test_check_unrecorded.py (125) | project.check, project.new_table, project.record_lineage_state, project.start | project.<fn>:13
tests/test_compare_9.py (622) |  | _9 name:29
tests/test_compare_step.py (681) | project.batch_tables, project.check, project.compare_batch, project.convert, project.remove_conversion, project.run_tables, project.start, project.write_decisions | project.<fn>:58 admin/workflows:7
tests/test_comparisons.py (538) |  | sent.csv/admin_log.md:1
tests/test_connect.py (247) | project.WAREHOUSE_TEXT, project.convert, project.new_scheduled_run, project.new_table, project.start | project.<fn>:7
tests/test_conversion_chart.py (152) | project.convert, project.load, project.scan_hive | project.<fn>:4
tests/test_conversions.py (640) | project.check, project.convert, project.load, project.remove_conversion, project.scan_hive, project.start, project.write_decisions | project.<fn>:37 admin/workflows:1 sent.csv/admin_log.md:1
tests/test_convert_9.py (1092) |  | project.<fn>:1 _9 name:35
tests/test_convert_stops_before_it_overwrites.py (279) | project.check, project.convert, project.start | project.<fn>:4 references/:3 admin/workflows:8
tests/test_convert_workbook_9.py (546) |  | _9 name:18
tests/test_convert_workbooks.py (816) | project.add_references, project.batch_tables, project.check, project.convert, project.load, project.start, project.write_decisions, workflows.CONVERT | project.<fn>:25 references/:5
tests/test_copilot_behavior.py (243) |  | project.<fn>:1 references/:3
tests/test_copilot_eval.py (354) |  | project.<fn>:4 references/:3 admin/workflows:1
tests/test_copilot_files.py (374) | project.__all__ | project.<fn>:1
tests/test_database_settings.py (175) | project.check, project.convert, project.new_table, project.start, project.write_decisions | project.<fn>:6
tests/test_decisions.py (455) | project.add_references, project.check, project.convert, project.start, project.write_decisions | project.<fn>:4 references/:9
tests/test_decisions_for_every_table.py (306) | project.batch_tables, project.check, project.convert, project.start, project.write_decisions | project.<fn>:3
tests/test_docs_on_converting_again.py (125) | project.convert | 
tests/test_docstrings.py (91) | project.__all__ | 
tests/test_effective_logic.py (313) | project.new_table, project.start | project.<fn>:3 references/:1
tests/test_example_gallery.py (303) |  | references/:1
tests/test_example_projects.py (559) |  | project.<fn>:1 admin/workflows:1 SEED:1 START_FROM:1 _9 name:4
tests/test_excel_eval.py (665) |  | references/:1
tests/test_export_hive.py (429) | project.add_references, project.convert, project.load, project.new_table, project.start | project.<fn>:7
tests/test_final_queries.py (818) | project.batch_tables, project.check, project.compare_batch, project.convert, project.load, project.run_tables, project.start, project.write_decisions | project.<fn>:22 references/:2 SEED:9
tests/test_fresh_start.py (350) | project.check, project.compare_batch, project.convert, project.new_block, project.new_scheduled_run, project.new_table, project.promote, project.remove_conversion, project.remove_scheduled_run, project.remove_table, project.run_workflow, project.start, project.write_decisions | project.<fn>:40 run_workflow:1 references/:10 admin/workflows:7 sent.csv/admin_log.md:7 registry.csv:1
tests/test_guards_warn.py (217) | project.build_run, project.load, project.new_scheduled_run, project.new_table, project.start | project.<fn>:4 START_FROM:3
tests/test_hivevars.py (637) | project.build_run, project.convert, project.export_run_hive, project.load, project.new_scheduled_run, project.new_table, project.start, project.write_decisions | project.<fn>:12 START_FROM:4
tests/test_how_tos.py (919) |  | project.<fn>:3 references/:6
tests/test_html_page.py (411) | project.export_project_lineage, project.export_run_lineage, project.new_table, project.start | project.<fn>:8
tests/test_in_use_project.py (362) | project.upgrade | project.<fn>:2 sent.csv/admin_log.md:1
tests/test_lineage_difference.py (439) | project.export_lineage_difference, project.record_lineage_state | project.<fn>:10 sent.csv/admin_log.md:8
tests/test_lineage_notebook.py (68) | project.LINEAGE_NOTEBOOK, project.admin_notebook_cells, project.start | project.<fn>:4
tests/test_lineage_on_9.py (746) |  | references/:1 _9 name:9
tests/test_lineage_state.py (391) | project.record_lineage_state, project.start | project.<fn>:12 sent.csv/admin_log.md:2 registry.csv:3
tests/test_new_run_value.py (232) | project.add_references, project.new_run_value, project.start | project.<fn>:21 references/:6 sent.csv/admin_log.md:1 registry.csv:1
tests/test_new_scheduled_run.py (208) | project.__doc__, project.check, project.new_scheduled_run, project.new_table, project.register, project.remove_scheduled_run, project.start | project.<fn>:26 sent.csv/admin_log.md:1 START_FROM:1
tests/test_newest_version_convert.py (184) | decisions.TableWrite, decisions.table_version, decisions.table_write, project.convert, project.load, project.start | project.<fn>:5
tests/test_newest_version_decision.py (188) | decisions.KEY, decisions.TABLE_VERSION, decisions.TABLE_WRITE, decisions.TableWrite, decisions.open_decisions, decisions.paste_lines, decisions.table_version, decisions.table_write, decisions.version_block, project.convert, project.load, project.start, project.write_decisions | project.<fn>:3
tests/test_newest_version_write.py (273) | decisions.TableWrite | 
tests/test_no_cell_of_your_own.py (131) | project.run_workflow, project.start | project.<fn>:6 run_workflow:3 references/:2 admin/workflows:1
tests/test_nothing_left_behind.py (232) | project.batch_tables, project.check, project.convert, project.new_run_value, project.new_table, project.remove_conversion, project.start, project.write_decisions | project.<fn>:16 references/:3 admin/workflows:3 registry.csv:1
tests/test_onboarding_notebook_9.py (121) |  | _9 name:5
tests/test_parameters.py (250) |  | START_FROM:15
tests/test_pivot_filter_decision.py (623) | project.batch_tables, project.check, project.compare_batch, project.convert, project.load, project.promote, project.write_decisions | project.<fn>:19 references/:1
tests/test_prod_building_blocks.py (188) | project.check, project.compare_batch, project.convert, project.load, project.prod_run_values_pointed, project.promote, project.start, project.write_decisions | project.<fn>:14 references/:3 registry.csv:1 SEED:1
tests/test_project.py (1696) | project.SkippedTables, project.WAREHOUSE_TEXT, project.add_references, project.check, project.do_next, project.load, project.new_block, project.new_table, project.refresh_reference_sheet, project.register, project.remove_block, project.remove_reference, project.remove_table, project.run_tables, project.start, project.table_stem, project.write_decisions | project.<fn>:157 references/:83 admin/workflows:4 sent.csv/admin_log.md:8 registry.csv:4
tests/test_project_9.py (583) |  | project.<fn>:21 references/:1 registry.csv:4 _9 name:22
tests/test_project_check_9.py (320) |  | project.<fn>:21 _9 name:4
tests/test_project_files.py (200) |  | references/:2 registry.csv:3
tests/test_project_lineage.py (411) | project.ProjectReport, project.check, project.export_project_lineage, project.new_scheduled_run, project.new_table, project.start | project.<fn>:28 START_FROM:1
tests/test_project_templates.py (298) | project.TableLogic, project.add_references, project.load, project.new_block, project.new_table, project.reference_from_logic, project.start | project.<fn>:10 references/:2
tests/test_promote_9.py (654) |  | _9 name:8
tests/test_promotion.py (391) | project.check, project.compare_batch, project.convert, project.load, project.promote, project.promoted_tables, project.remove_table, project.start, project.write_decisions | project.<fn>:42 references/:11 SEED:1
tests/test_proposals.py (211) | project.add_references, project.check, project.convert, project.start, project.write_decisions | project.<fn>:6 references/:2
tests/test_python_steps.py (427) | project.add_references, project.new_table, project.run_tables, project.start | project.<fn>:4 references/:4
tests/test_readme.py (59) |  | project.<fn>:1
tests/test_run_lineage_and_describe_logic.py (321) | project.describe_logic, project.export_run_hive, project.export_run_lineage, project.new_scheduled_run, project.new_table, project.start | project.<fn>:21 START_FROM:1
tests/test_run_logs.py (116) | project.collate_run_logs, project.new_scheduled_run, project.start | project.<fn>:3
tests/test_run_values.py (388) | project.convert, project.load, project.start, project.write_decisions | project.<fn>:6 SEED:1
tests/test_run_workflow.py (575) | project.add_references, project.check, project.convert, project.new_table, project.promote, project.refresh_reference_sheet, project.run_workflow, project.start | project.<fn>:32 run_workflow:8 references/:7 admin/workflows:6 sent.csv/admin_log.md:1
tests/test_schedule_workflow.py (151) | project.check, project.do_next, project.new_scheduled_run, project.run_workflow, project.start | project.<fn>:18 run_workflow:3 admin/workflows:3 sent.csv/admin_log.md:1
tests/test_scheduled_runs.py (332) | project.new_scheduled_run, project.start | project.<fn>:2 START_FROM:1
tests/test_scheduled_runs_9.py (728) |  | project.<fn>:4 sent.csv/admin_log.md:2 START_FROM:2 _9 name:8
tests/test_script_tags.py (493) | project.add_references, project.check, project.convert, project.load, project.new_table, project.start, project.write_decisions | project.<fn>:13 references/:3 admin/workflows:1
tests/test_seed_limits.py (220) | project.convert, project.seed_tables, project.start, project.write_decisions | project.<fn>:3 references/:1 SEED:19
tests/test_seed_widened.py (216) | project.batch_tables, project.check, project.convert, project.seed_tables, project.start, project.write_decisions | project.<fn>:8 SEED:24
tests/test_self_read.py (289) | project.build_run, project.check, project.export_project_lineage, project.load, project.new_scheduled_run, project.new_table, project.run_tables, project.start | project.<fn>:12 START_FROM:3
tests/test_style_b_statements.py (208) |  | references/:1
tests/test_table_drawing.py (323) |  | _9 name:6
tests/test_table_files.py (220) |  | _9 name:3
tests/test_table_methods.py (398) |  | _9 name:6
tests/test_tables.py (489) |  | references/:5
tests/test_unchecked_expressions.py (720) |  | sent.csv/admin_log.md:1
tests/test_unchecked_statements.py (209) |  | sent.csv/admin_log.md:1
tests/test_unnamed_columns_are_decisions.py (325) | project.batch_tables, project.check, project.convert, project.load, project.run_workflow, project.start, project.write_decisions | project.<fn>:8 run_workflow:1
tests/test_upgrade_checks_itself.py (579) | project.check, project.warn_if_behind | project.<fn>:10 references/:6 sent.csv/admin_log.md:2 _9 name:9
tests/test_upgrades.py (2464) | project.admin_notebook_cells, project.check, project.start, project.upgrade, project.warn_if_behind | project.<fn>:50 references/:39 admin/workflows:7 sent.csv/admin_log.md:20 registry.csv:2 SEED:3 _9 name:15
tests/test_usability_loop.py (1134) | project.start | project.<fn>:4 references/:1 admin/workflows:1 registry.csv:2
tests/test_where_it_records.py (230) | project.ProjectReport, project.build_run, project.load, project.new_scheduled_run, project.new_table, project.refresh_reference_sheet, project.remove_table, project.start, workflows.CHANGE_A_SAVED_TABLE | project.<fn>:15 START_FROM:2
tests/test_workbook_check.py (516) | project.batch_tables, project.convert, project.start, project.write_decisions | project.<fn>:6 admin/workflows:1
tests/test_workflow_steps.py (418) | project.add_references, project.check, project.new_table, project.reference_from_logic, project.start, project.write_decisions | project.<fn>:8 run_workflow:1 references/:6
tests/test_workflows_page.py (173) |  | admin/workflows:2
tests/test_write_decision.py (261) | decisions.TableKind, decisions.TableWrite, decisions.open_decisions, decisions.table_write, project.add_references, project.check, project.convert, project.load, project.promote, project.start, project.write_decisions | project.<fn>:7 SEED:1
tests/test_written_read_written.py (300) | project.convert, project.load, project.start | project.<fn>:6 references/:2
tools/copilot_eval.py (1667) | project.TableLogic, project.WORKFLOW_PATH_LINES, project.__all__, project.add_references, project.batch_tables, project.convert, project.load, project.start, project.write_decisions | project.<fn>:6 references/:7 admin/workflows:1
tools/copilot_eval_tasks.py (2130) |  | project.<fn>:44 references/:69 admin/workflows:22
tools/copilot_files.py (226) | project | 
tools/copilot_sources/00_start_here.txt (147) |  | references/:2 admin/workflows:1
tools/copilot_sources/01_imports_and_project.txt (131) |  | project.<fn>:5 references/:9 admin/workflows:1
tools/copilot_sources/02_table_references.txt (119) |  | references/:5
tools/copilot_sources/03_build_a_statement.txt (122) |  | references/:2
tools/copilot_sources/04_joins.txt (134) |  | references/:6
tools/copilot_sources/05_windows_and_subtotals.txt (130) |  | references/:3
tools/copilot_sources/06_save_a_table.txt (137) |  | project.<fn>:1 references/:4
tools/copilot_sources/07_convert_hive.txt (108) |  | project.<fn>:3 references/:1
tools/copilot_sources/08_check_and_compare.txt (120) |  | project.<fn>:6 references/:2
tools/copilot_sources/09_fix_a_refusal.txt (110) |  | references/:1
tools/copilot_sources/10_hand_written_hive_and_functions.txt (114) |  | references/:2
tools/copilot_sources/13_workflows.txt (134) |  | project.<fn>:2 run_workflow:2
tools/copilot_sources/14_workflows_new_tables_and_upkeep.txt (114) |  | project.<fn>:2 run_workflow:3 admin/workflows:1
tools/copilot_sources/16_workflows_promote.txt (121) |  | project.<fn>:6 run_workflow:1 admin/workflows:1 SEED:1
tools/copilot_sources/17_run_values_and_seed_limits.txt (156) |  | project.<fn>:7 references/:1
tools/copilot_sources/18_scheduled_runs.txt (172) |  | project.<fn>:3 references/:1 admin/workflows:1 START_FROM:3
tools/copilot_sources/21_growing_a_converted_pivot.txt (141) |  | references/:2
tools/copilot_sources/22_pivot_filters_at_scale.txt (147) |  | project.<fn>:1 references/:1
tools/copilot_sources/25_change_and_clean_up_a_saved_table.txt (113) |  | project.<fn>:2 references/:2
tools/copilot_sources/_always.txt (26) |  | references/:1
tools/example_gallery.py (861) | project.__all__ | references/:5 sent.csv/admin_log.md:1
tools/example_project.py (719) |  | project.<fn>:4 _9 name:8
tools/example_project_sources/intermediate/README.md (135) |  | project.<fn>:3
tools/example_project_sources/intermediate/tables/budget_overruns.py (87) |  | _9 name:1
tools/example_project_sources/intermediate/tables/job_day_costs.py (65) |  | _9 name:1
tools/example_project_sources/intermediate/tables/job_day_facts.py (75) |  | _9 name:1
tools/example_project_sources/intermediate/tables/job_events_checks.py (90) |  | _9 name:1
tools/example_project_sources/intermediate/tables/job_notes.py (70) |  | _9 name:1
tools/example_project_sources/intermediate/tables/team_days.py (132) |  | _9 name:1
tools/example_project_sources/starter/README.md (78) |  | project.<fn>:2
tools/example_project_sources/starter/tables/alerts_per_job.py (72) |  | _9 name:1
tools/example_project_sources/starter/tables/alerts_per_severity.py (77) |  | _9 name:1
tools/example_project_sources/starter/tables/daily_job_runs.py (69) |  | _9 name:1
tools/example_project_sources/starter/tables/team_day.py (93) |  | _9 name:1
tools/example_projects_page.py (497) |  | project.<fn>:1
tools/how_to_page.py (1121) |  | project.<fn>:1 references/:6
tools/in_use_project.py (1045) | project.add_references, project.batch_tables, project.compare_batch, project.convert, project.load, project.new_block, project.new_run_value, project.new_table, project.promote, project.reference_from_logic, project.remove_reference, project.remove_table, project.run_tables, project.run_workflow, project.seed_tables, project.start, project.write_decisions | project.<fn>:29 run_workflow:1 references/:13 admin/workflows:3 START_FROM:5
tools/offline_policy.py (1019) |  | _9 name:1
tools/toolbox_registry.py (186) |  | SEED:2 _9 name:4
tools/usability_loop.py (1597) | workflows.WORKFLOWS, workflows.notebook_cells, workflows.notebook_path | admin/workflows:1 registry.csv:2
tools/usability_scenario_files.py (1702) | project.check, project.export_lineage_difference, project.project_folder, project.remove_conversion, project.run_tables, project.run_workflow, project.start, project.upgrade | project.<fn>:9 run_workflow:1 references/:13 admin/workflows:4 sent.csv/admin_log.md:2 registry.csv:1 SEED:1 START_FROM:1
tools/usability_scenarios/W11/key.json (84) |  | references/:1 sent.csv/admin_log.md:1 SEED:1
tools/usability_scenarios/W12/key.json (87) |  | references/:1 sent.csv/admin_log.md:1
tools/usability_scenarios/W13/key.json (108) |  | references/:6
tools/usability_scenarios/W14/key.json (31) |  | references/:4 admin/workflows:3
tools/usability_scenarios/W2/key.json (51) |  | references/:1
tools/usability_scenarios/W4/key.json (16) |  | references/:2
tools/usability_scenarios/W6/key.json (32) |  | references/:1
tools/usability_scenarios/W7/key.json (73) |  | references/:1
tools/usability_scenarios/W8/key.json (132) |  | admin/workflows:1 registry.csv:1
tools/workflow_graph.py (527) | project.WORKFLOW_PATH_LINES, workflows.DECISION, workflows.DECISIONS_CELL, workflows.FIDDLING, workflows.FILE_STEP, workflows.KINDS, workflows.PERMISSION, workflows.RUN_THE_REST, workflows.RUN_UP_TO_DECISIONS, workflows.WORKFLOWS, workflows.Workflow, workflows.reads_straight_down, workflows.run_cell_text, workflows.step_said | project.<fn>:15 run_workflow:2 references/:3 admin/workflows:5
tools/workflows_page.py (550) | workflows.DECISION, workflows.FIDDLING, workflows.FILE_STEP, workflows.PERMISSION, workflows.WORKFLOWS, workflows.Workflow | project.<fn>:5 run_workflow:1 admin/workflows:3
worked_examples/how_to/01_start_a_project.py (485) |  | project.<fn>:41 references/:9 admin/workflows:4 sent.csv/admin_log.md:3 registry.csv:1
worked_examples/how_to/02_add_your_tables_references.py (488) |  | project.<fn>:5 references/:38 admin/workflows:1 registry.csv:1
worked_examples/how_to/03_build_and_run_a_first_statement.py (556) |  | project.<fn>:1 references/:8
worked_examples/how_to/04_count_join_and_stay_safe.py (873) |  | project.<fn>:1 references/:25
worked_examples/how_to/05_share_building_blocks.py (410) |  | project.<fn>:9 references/:14
worked_examples/how_to/06_save_a_table.py (948) |  | project.<fn>:16 references/:40 admin/workflows:1
worked_examples/how_to/07_follow_lineage.py (838) |  | project.<fn>:14 references/:30
worked_examples/how_to/08_keep_the_project_in_order.py (497) |  | project.<fn>:30 references/:36 admin/workflows:1 registry.csv:3
worked_examples/how_to/09_convert_someone_elses_hive.py (1164) |  | project.<fn>:26 references/:24 admin/workflows:16 SEED:9
worked_examples/how_to/10_describe_a_table_by_hand.py (428) |  | project.<fn>:6 references/:23 admin/workflows:8
worked_examples/how_to/11_latest_row_of_each_group.py (389) |  | references/:2
worked_examples/how_to/12_generate_statements_and_references.py (546) |  | references/:3
worked_examples/how_to/13_rewrite_some_partitions.py (532) |  | project.<fn>:3 references/:5
worked_examples/how_to/14_look_things_up_as_of_a_day.py (356) |  | references/:4
worked_examples/how_to/15_rollups_and_subtotals.py (601) |  | project.<fn>:1 references/:4
worked_examples/how_to/16_check_data_quality.py (393) |  | project.<fn>:2 references/:2
worked_examples/how_to/17_call_other_hive_functions.py (323) |  | references/:2
worked_examples/how_to/18_look_across_rows.py (459) |  | project.<fn>:1 references/:5
worked_examples/how_to/19_review_and_test_a_change.py (438) |  | project.<fn>:2 references/:3
worked_examples/how_to/20_choose_how_a_saved_table_is_stored.py (486) |  | project.<fn>:4 references/:15
worked_examples/how_to/21_keys.py (454) |  | project.<fn>:3 references/:14
worked_examples/how_to/22_semi_anti_and_full_joins.py (494) |  | references/:9
worked_examples/how_to/23_move_a_saved_table_to_its_own_folder.py (338) |  | project.<fn>:1 references/:4 sent.csv/admin_log.md:1
worked_examples/how_to/24_reconcile_two_tables.py (208) |  | references/:5
worked_examples/how_to/25_keep_reads_and_joins_fast.py (401) |  | references/:2
worked_examples/how_to/26_declare_a_change_made_in_python.py (526) |  | project.<fn>:5 references/:14
worked_examples/how_to/27_hand_written_hive_with_your_table_references.py (246) |  | references/:7 sent.csv/admin_log.md:2
worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py (197) |  | project.<fn>:17 references/:10 admin/workflows:3
worked_examples/how_to/29_follow_a_workflow.py (935) |  | project.<fn>:55 run_workflow:24 references/:5 admin/workflows:17 sent.csv/admin_log.md:2
worked_examples/how_to/30_set_your_database_settings.py (168) |  | project.<fn>:3 references/:2
worked_examples/how_to/31_schedule_a_run.py (730) |  | project.<fn>:9 references/:3 admin/workflows:1 START_FROM:5
worked_examples/how_to/32_find_what_changed_a_column.py (256) |  | project.<fn>:13 references/:7 admin/workflows:4 sent.csv/admin_log.md:5
worked_examples/how_to/33_convert_an_excel_workbook.py (517) |  | project.<fn>:10 references/:14 admin/workflows:11
worked_examples/how_to/34_load_a_history_tables_past_days.py (431) |  | project.<fn>:16 references/:14 admin/workflows:4 sent.csv/admin_log.md:2 SEED:21
worked_examples/how_to/35_change_and_clean_up_a_saved_table.py (440) |  | project.<fn>:6 references/:20 admin/workflows:6 sent.csv/admin_log.md:5
worked_examples/statements/named_lists_and_lookups.py (63) |  | project.<fn>:1
worked_examples/statements/saved_table.py (109) |  | references/:1


## Appendix C. Test functions that use the old shell, per file

tests/journeys/test_usability_scenarios.py: 6/6 test functions use the old shell
tests/journeys/test_workflow_journeys.py: 59/60 test functions use the old shell ; NOT: test_every_workflow_has_a_journey
tests/repo/test_dead_code.py: 1/3 test functions use the old shell ; NOT: test_nothing_is_defined_that_nothing_uses, test_a_private_name_is_reached_from_another_file_only_where_listed
tests/repo/test_toolbox_checks.py: 3/44 test functions use the old shell
tests/repo/test_workflow_graph.py: 8/8 test functions use the old shell
tests/test_admin_alters.py: 8/27 test functions use the old shell
tests/test_batches.py: 74/74 test functions use the old shell
tests/test_build_run.py: 23/23 test functions use the old shell
tests/test_built_run.py: 9/14 test functions use the old shell ; NOT: test_a_missing_value_is_saved_as_null_and_a_timestamp_in_full, test_no_rows_saves_nothing, test_a_value_that_doesnt_fit_its_column_is_refused, test_rows_that_isnt_a_select_is_refused, test_the_runs_docstring_example_runs
tests/test_calculation_types.py: 2/4 test functions use the old shell ; NOT: test_each_type_rule_holds, test_values_that_share_no_type_leave_it_untold
tests/test_check_open_kinds.py: 3/3 test functions use the old shell
tests/test_check_unrecorded.py: 6/6 test functions use the old shell
tests/test_compare_step.py: 41/42 test functions use the old shell ; NOT: test_the_compare_step_says_it_checks_the_latest_partition_and_how_to_check_another
tests/test_connect.py: 10/12 test functions use the old shell ; NOT: test_each_line_the_setup_cells_comment_offers_runs_once_its_hash_is_deleted, test_each_table_notebook_template_connects_at_its_top
tests/test_conversion_chart.py: 4/4 test functions use the old shell
tests/test_conversions.py: 30/30 test functions use the old shell
tests/test_convert_stops_before_it_overwrites.py: 14/14 test functions use the old shell
tests/test_convert_workbooks.py: 45/50 test functions use the old shell ; NOT: test_the_code_paths_hive_gives_back_each_pivot_filter_of_its_workbook, test_a_value_filters_record_from_the_code_paths_hive, test_a_mark_above_a_condition_is_read_as_its_kind_of_pivot_filter, test_each_mark_above_a_condition_joined_by_and_is_read_for_its_own, test_hive_with_no_mark_has_no_pivot_filt
tests/test_copilot_files.py: 2/20 test functions use the old shell
tests/test_database_settings.py: 12/12 test functions use the old shell
tests/test_decisions.py: 10/29 test functions use the old shell
tests/test_decisions_for_every_table.py: 11/18 test functions use the old shell
tests/test_docs_on_converting_again.py: 1/12 test functions use the old shell
tests/test_effective_logic.py: 9/12 test functions use the old shell ; NOT: test_the_example_project_is_worked_out_without_the_warehouse, test_each_table_names_the_building_blocks_its_logic_imports, test_a_building_block_changed_changes_the_tables_that_import_it
tests/test_example_projects.py: 8/26 test functions use the old shell
tests/test_export_hive.py: 9/15 test functions use the old shell ; NOT: test_outside_a_project_it_is_refused_in_four_parts, test_given_a_statement_it_writes_its_hive_as_show_hive_shows_it, test_a_statement_in_no_variable_is_written_as_statement_hql, test_its_files_have_unix_line_endings_on_every_computer, test_given_a_list_it_is_refused_in_four_parts, test_the_list_refu
tests/test_final_queries.py: 53/53 test functions use the old shell
tests/test_fresh_start.py: 13/13 test functions use the old shell
tests/test_guards_warn.py: 4/5 test functions use the old shell ; NOT: test_each_guard_family_still_refuses_outside_a_build
tests/test_hivevars.py: 14/37 test functions use the old shell
tests/test_how_tos.py: 3/57 test functions use the old shell
tests/test_html_page.py: 15/22 test functions use the old shell
tests/test_in_use_project.py: 5/23 test functions use the old shell
tests/test_lineage_difference.py: 2/23 test functions use the old shell
tests/test_lineage_notebook.py: 2/2 test functions use the old shell
tests/test_lineage_state.py: 2/19 test functions use the old shell
tests/test_new_run_value.py: 14/15 test functions use the old shell ; NOT: test_the_decisions_cell_names_it
tests/test_new_scheduled_run.py: 16/16 test functions use the old shell
tests/test_newest_version_convert.py: 4/4 test functions use the old shell
tests/test_newest_version_decision.py: 11/11 test functions use the old shell
tests/test_newest_version_write.py: 1/16 test functions use the old shell
tests/test_no_cell_of_your_own.py: 6/7 test functions use the old shell ; NOT: test_the_workflows_with_names_and_decisions_read_straight_down
tests/test_nothing_left_behind.py: 10/10 test functions use the old shell
tests/test_pivot_filter_decision.py: 23/34 test functions use the old shell
tests/test_prod_building_blocks.py: 5/5 test functions use the old shell
tests/test_project.py: 105/108 test functions use the old shell ; NOT: test_a_cell_jupyter_keeps_as_one_string_is_read_as_its_text, test_the_references_workflow_says_how_to_check_a_key_and_what_a_todo_left_means, test_a_call_is_written_out_once_for_each_name_it_reads
tests/test_project_lineage.py: 20/21 test functions use the old shell ; NOT: test_no_scheduled_run_exports_the_lineage
tests/test_project_templates.py: 7/12 test functions use the old shell ; NOT: test_a_templates_first_lines_list_every_placeholder_it_holds, test_the_fills_fill_every_placeholder, test_no_template_speaks_of_a_day, test_a_templates_functions_take_nothing, test_the_readme_names_each_template_the_toolbox_ships
tests/test_promotion.py: 24/25 test functions use the old shell ; NOT: test_the_promote_workflow_has_no_fiddling_and_a_done_function_for_each_step
tests/test_proposals.py: 11/13 test functions use the old shell ; NOT: test_one_proposed_key_is_not_offered_for_every_table, test_does_not_add_up_is_proposed_from_names_and_types
tests/test_python_steps.py: 17/19 test functions use the old shell ; NOT: test_outside_a_project_its_file_is_named_with_the_folder_it_is_in, test_what_isnt_a_function_written_with_def_is_refused_saying_why
tests/test_run_lineage_and_describe_logic.py: 17/17 test functions use the old shell
tests/test_run_logs.py: 6/6 test functions use the old shell
tests/test_run_values.py: 3/24 test functions use the old shell
tests/test_run_workflow.py: 39/39 test functions use the old shell
tests/test_schedule_workflow.py: 7/7 test functions use the old shell
tests/test_scheduled_runs.py: 15/16 test functions use the old shell ; NOT: test_a_run_log_outside_a_scheduled_run_is_refused
tests/test_script_tags.py: 10/38 test functions use the old shell
tests/test_seed_limits.py: 7/12 test functions use the old shell ; NOT: test_a_seed_copies_the_partitions_its_limits_name, test_a_run_values_function_is_called_once_for_its_limit, test_a_limit_that_doesnt_fit_is_refused, test_a_table_with_no_partitions_copies_everything, test_an_empty_list_or_a_number_that_isnt_one_is_refused
tests/test_seed_widened.py: 8/12 test functions use the old shell ; NOT: test_months_count_back_calendar_months_both_ends_included, test_the_months_form_is_one_range_from_the_newest_value, test_a_report_writes_each_run_of_days_in_a_row_as_one_range, test_the_run_as_of_a_day_changes_only_its_today
tests/test_self_read.py: 9/13 test functions use the old shell ; NOT: test_export_lineage_draws_a_self_read_from_the_rows_held_before_the_write, test_a_self_read_in_a_derived_table_is_of_the_rows_held_before_the_write, test_a_self_read_waits_on_a_write_of_its_table_given_before_it, test_export_lineage_still_refuses_a_loop_of_two_statements
tests/test_unnamed_columns_are_decisions.py: 10/10 test functions use the old shell
tests/test_upgrade_checks_itself.py: 15/24 test functions use the old shell
tests/test_upgrades.py: 92/101 test functions use the old shell
tests/test_usability_loop.py: 50/57 test functions use the old shell
tests/test_where_it_records.py: 10/11 test functions use the old shell ; NOT: test_the_table_notebook_templates_cell_5_says_it_records
tests/test_workbook_check.py: 7/26 test functions use the old shell
tests/test_workflow_steps.py: 13/22 test functions use the old shell
tests/test_workflows_page.py: 3/16 test functions use the old shell
tests/test_write_decision.py: 12/12 test functions use the old shell
tests/test_written_read_written.py: 10/10 test functions use the old shell
[1138, 1611]


## Appendix D. Who imports what of the shared modules

```
## comparisons lines 550
    onboarding_comparison : compare_with_original
    public : compare_hive, compare_with_original
    OLD only names imported: []
## conversion_batches lines 33
    pivot_filters : batch_record
    upgrade_files : BATCHES, BATCH_RECORD, FINISHED, WORKFLOWS_FOLDER
    upgrade_notebooks : WORKFLOWS_FOLDER
    upgrades : BATCHES, BATCH_RECORD, FINISHED
    workbook_conversion : batch_record
    OLD only names imported: ['batch_record_path']
## converting lines 4075
    onboarding.comparison : *module*
    onboarding.conversion : *module*, BatchStatement
    onboarding.workbook : *module*
    onboarding_conversion : *module*
    pivot_filters : python_of_literal
    OLD only names imported: ['*', 'day_on_column', 'day_written']
## decision_types lines 118
    converting : TableKind, TableWrite
    onboarding.conversion : TableKind, TableWrite, location_under
    onboarding.workbook : PivotFilterAnswer
    onboarding_conversion : TableWrite
    pivot_filters : PivotFilterAnswer
    project_databases : PLACEHOLDER_WORD
    table_files : has_columns_written
    tables_9 : location_under
    upgrade_notebooks : DECISIONS_NAME, FILL_IN
    upgrade_workflows : ANSWERED_KINDS, KEY, LOCATION
    OLD only names imported: ['ANSWERS', 'COLUMNS', 'COLUMN_NAME', 'GUESSED_TYPE', 'NAME', 'PIVOT_FILTER', 'SEED_LIMIT', 'SOURCE', 'TABLE_KIND', 'TABLE_VERSION', 'TABLE_WRITE', 'TAG', 'code_of']
## notebooks lines 216
    column_changes : read_cells_if_readable
    lineage.effective_logic : LOGIC, first_line, read_cells
    lineage.project_lineage : PARAMETERS, SCHEDULED, first_line, read_cells
    project_9 : cell_as_written, write_notebook
    project_making : read_cells_if_readable, template_cells, write_notebook
    scheduled_runs : PARAMETERS, PARAMETERS_TAG, parameters_cell
    table_files : read_cells_if_readable
    table_logic : LOGIC, logic_cell
    tables_9 : read_cells_if_readable
    upgrade_driver : write_notebook
    upgrade_files : read_cells
    upgrade_notebooks : cell_as_written
    upgrade_tables : LOGIC, first_line, read_cells
    upgrades : read_cells, read_cells_if_readable, write_cell_text, write_notebook
    OLD only names imported: ['notebook_bytes']
## onboarding_comparison lines 431
    onboarding.comparison : ComparedRows, answered_tags, compare_table_rows, hivevars_set_by, original_query_heading, original_table_heading_and_query, write_compare_md
    tables_9 : answered_tags
    OLD only names imported: ['FAILED', 'NOT_COMPARED', 'PASSED', 'compared_times', 'partition_in_words']
## onboarding_conversion lines 325
    onboarding.conversion : MOST_OPT_OUTS, conversion_columns, conversion_plan, fold_staging_tables, hive_given, proposed_keys_of_write, scripts_beside_the_notebook, scripts_given, target_columns
    onboarding.workbook : conversion_plan
    OLD only names imported: ['proposed_keys', 'refuse_no_file', 'scripts_in']
## pivot_filters lines 884
    onboarding.workbook : *module*
    OLD only names imported: ['*', 'PIVOT_FILTERS', 'pivot_filter_record', 'pivot_filters_in', 'with_field_values_of']
## project_9 lines 1114
    column_changes : *module*
    lineage.effective_logic : *module*
    lineage.project_lineage : *module*
    onboarding.adding : *module*
    onboarding.comparison : *module*
    onboarding.conversion : *module*, in_small_letters
    onboarding.files : *module*
    onboarding.workbook : *module*, in_small_letters
    project_making : *module*
    schedule.backfill : *module*
    scheduled_runs : *module*
    tables_9 : *module*
    upgrade_admin : *module*
    upgrade_driver : *module*
    upgrade_runs : *module*
    upgrade_tables : *module*
    upgrades : *module*
    OLD only names imported: []
## project_databases lines 188
    onboarding.conversion : database_name, dev_database, location_root
    onboarding.workbook : dev_database
    project_9 : DATABASES, DATABASES_TEXT, read_database_settings
    public : database_settings
    unchecked : database_name
    upgrade_driver : DATABASES, DATABASES_TEXT
    OLD only names imported: ['DATABASE_NAME', 'LOCATION_ROOT']
## project_files lines 399
    column_changes : REMOVED, SCHEDULED_RUN, new_archive_path
    lineage.effective_logic : Registry, SCHEDULED_RUN, TABLE_FOLDER, table_notebook, table_references, table_stem
    lineage.graph : project_folder, table_stem
    lineage.lineage_state : BUILDING_BLOCK, REGISTRY, Registry
    lineage.project_lineage : Registry, SCHEDULED_RUN, TABLE_FOLDER, table_notebook, table_stem
    onboarding.conversion : TABLE_FILE_ENDS
    onboarding.files : new_archive_path
    onboarding_comparison : file_text
    onboarding_conversion : working_folder
    project_9 : BUILDING_BLOCK, SCHEDULED_RUN
    project_databases : file_text, project_root
    project_log : open_csv_log
    project_making : BUILDING_BLOCK, SCHEDULED_RUN, TABLE_FOLDER
    project_shared : project_log, table_stem
    python_steps : logic_notebook, project_folder
    running : BUILDING_BLOCK, TABLE_FOLDER, project_folder
    schedule.logs : REGISTRY, SCHEDULED_RUN
    scheduled_runs : Registry, TABLE_FOLDER
    table_files : BUILDING_BLOCK, REFERENCE, SCHEDULED_RUN, TABLE_FOLDER, project_folder, table_references, table_stem, working_folder
    table_logic : LOGIC_OF, project_root, table_notebook
    tables_9 : TABLE_FILE_ENDS, new_archive_path, put_back_if_refused
    unchecked : TIME_IN_A_NAME, TIME_SHOWN, project_folder, project_log, table_stem
    upgrade_admin : *module*, project_log
    upgrade_driver : LOGIC_OF, project_folder, table_notebook, working_folder
    upgrade_files : REFERENCE, TABLE_FOLDER, file_text, table_notebook, table_stem
    upgrade_notebooks : file_text
    upgrade_runs : SCHEDULED_RUN
    upgrade_tables : *module*
    upgrades : *module*, FilesBefore, PROJECT_PARTS, REFERENCE, UNFINISHED, project_log
    OLD only names imported: ['CONVERSION_FOLDER', 'DATABASE_TITLE', 'FileKind', 'KINDS', 'PROD_BLOCK', 'is_database_module', 'kinds_named_by', 'start_registry']
## project_log lines 185
    lineage.lineage_difference : LOG, writes_that_reached_a_table
    lineage.lineage_state : ACTION, logged_rows
    onboarding.comparison : *module*
    project_9 : ACTION, LOG, LOG_COLUMNS, LoggedSend, SENT, enclosing_project_folder, log_action, logged_sends
    schedule.logs : LOG
    scheduled_runs : *module*
    tables_9 : *module*
    unchecked : LoggedSend, SAID, what_it_does
    OLD only names imported: []
## project_making lines 270
    project_9 : WAREHOUSE, WAREHOUSE_TEXT, check_block_name, check_no_block_imports, check_scheduled_run_name, write_building_block, write_scheduled_run_notebook
    tables_9 : PROD_BLOCKS_PACKAGE
    OLD only names imported: ['SCHEDULED_RUN_TEMPLATE']
## project_shared lines 192
    column_changes : ProjectReport, one_line_message
    lineage.effective_logic : one_line_message
    lineage.project_lineage : PLACEHOLDER, one_line_message
    onboarding.files : one_line_message
    project_9 : NOT_RECORDED, ProjectReport, is_a_table_name, one_line_message, project_action_call, run_for_each_name, table_name_from_file
    project_making : ProjectReport, filled_template
    running : ProjectReport, record_after_a_change
    table_files : table_name_from_file, unrecorded_lines
    table_logic : table_name_parts
    tables_9 : NOT_RECORDED, one_line_message, table_name_from_file
    upgrade_driver : ProjectReport, log_call, one_line_message, this_toolbox_version
    upgrade_notebooks : ProjectReport
    upgrades : record_after_a_change
    OLD only names imported: ['names_in_list']
## project_templates lines 882
    project_9 : ONBOARDING_CELLS, TEMPLATES_9, WORKBENCH_CELLS
    upgrade_admin : *module*
    upgrade_driver : TEMPLATES
    upgrade_notebooks : CONNECT_LINES
    upgrades : CONNECT_LINES, CONNECT_PLACEHOLDER, TEMPLATES
    OLD only names imported: []
## table_files lines 347
    admin : write_column_changed
    lineage.effective_logic : reference_columns
    onboarding_conversion : types_by_reference
    project_9 : write_reference_sheet
    table_logic : function_called
    tables_9 : column_constants
    upgrades : REFERENCE_SHEET
    OLD only names imported: ['NO_CONNECTION', 'files_holding_logic', 'read_reference']
## table_logic lines 307
    lineage.effective_logic : writes_of
    lineage.project_lineage : load, run_logic, writes_of
    running : TableLogic, load, writes_of
    scheduled_runs : LOGIC_FUNCTION, TableLogic, arguments_needed, load, logic_functions_marked, marking_what_it_gives, writes_of
    tables_9 : writes_of
    upgrade_driver : run_logic
    upgrade_notebooks : run_logic
    OLD only names imported: ['checked_table_logic', 'logic_namespace']
## unchecked lines 1421
    admin : logged_run
    column_changes : *module*, UncheckedStatement
    lineage.effective_logic : UncheckedStatement
    lineage.graph : *module*, SessionSettings, UncheckedStatement, hive_settings, inline_code, tables_read_and_written
    lineage.lineage_difference : *module*, SENT
    lineage.lineage_state : *module*
    lineage.project_lineage : *module*, SessionSettings, UncheckedStatement, inline_code
    onboarding.files : *module*
    onboarding_comparison : *module*
    onboarding_conversion : UncheckedStatement
    project_9 : *module*
    project_shared : *module*, inline_code, script_line, write_entry
    public : SessionSettings, UncheckedStatement, hive_settings, seed_copy, set_admin_log, unchecked_column, unchecked_condition, unchecked_derived, unchecked_hive
    python_steps : UncheckedStatement
    running : SHIPPED, SessionSettings, UncheckedStatement, hive_settings, logged_run, record_run_values, record_sent, settings_text, tables_read_and_written, unchecked_call, unchecked_text
    schedule.backfill : SessionSettings, TIME_SHOWN, UncheckedStatement
    schedule.logs : TIME_SHOWN
    scheduled_runs : *module*, SessionSettings, UncheckedStatement, hive_settings
    table_files : *module*
    table_logic : UncheckedStatement
    tables_9 : *module*, SessionSettings, UncheckedStatement, hive_settings
    upgrade_admin : *module*
    upgrade_driver : *module*
    upgrades : *module*
    OLD only names imported: ['*', 'is_a_day', 'run_values_written']
## workbook_check lines 838
    builder_page : *module*
    onboarding.workbook : *module*
    workbook_conversion : FinalHive
    OLD only names imported: ['WorkbookCheck', 'batch_md_lines', 'check_workbook', 'report_lines']
## workbook_conversion lines 631
    onboarding.workbook : *module*, WorkbookFinal
    onboarding_conversion : *module*
    OLD only names imported: ['*', 'BatchWorkbooks', 'ConvertedWorkbook', 'FinalOrigin', 'WORKBOOK_FINALS']
## workbook_formula_reader lines 392
    workbook_formulas : AnyOf, Call, CellAddress, Constant, FormulaPart, Name, Negative, Omitted, Operation, Percent, Refused, TablePart, ThisRow, WholeColumn, WholeTable, parts_of, read_formula
    workbook_hive : Refused
    workbook_m_reader : Refused
    workbook_pivot_hive : Call, Constant, FormulaPart, Name, Negative, Operation, Refused, parts_of, read_formula
    workbook_power_query : Refused
    workbook_totals : Call, Constant, Refused, WholeColumn, read_formula
    OLD only names imported: []
## workbook_formulas lines 1892
    builder_page : *module*
    pivot_filters : snake_case
    workbook_check : MARK, PLAIN_NAME, hive_name, snake_case, tables_of
    workbook_conversion : KEYS, LEFT_ALONE, MARK, Note, PARAMETERS, PLAIN_NAME, REFUSED, TO_FILL_IN, TYPED_OVER, WRITTEN_IN, snake_case, tables_of
    workbook_hive : Book, Call, FUNCTIONS, KEYS, LEFT_ALONE, MARK, Note, PARAMETERS, Place, REFUSED, TO_FILL_IN, TYPED_OVER, WRITTEN_IN, constant_hive, hive_name, identifier, summary_matches, table_query, tables_of
    workbook_pivot_hive : ARITHMETIC, Book, LEFT_ALONE, MARK, Note, PivotJoin, Place, REFUSED, all_of, binary, column_hive, constant_hive, free_alias, hive_call, hive_of, identifier, operand_hive, rule_hive, snake_case, tables_of, window_order
    workbook_power_query : ARITHMETIC, Book, COMPARISONS, EXCEL_TABLE, MARK, Note, REFUSED, all_of, binary, check_argument_count, column_hive, constant_hive, free_alias, hive_call, hive_name, identifier, operand_hive, rule_hive, tables_of, value_text, window_order
    workbook_totals : Book, EXCEL_AGGREGATES, EXCEL_TABLE, FUNCTIONS, LEFT_ALONE, Note, Place, REFUSED, binary, column_hive, column_named, hive_call, hive_name, identifier, is_own, table_named, tables_of, this_row, totals_read
    OLD only names imported: []
## workbook_hive lines 417
    workbook_check : workbook_hive
    workbook_conversion : DATABASE, SETTINGS, WorkbookHive, hive_texts, is_summary, workbook_hive
    OLD only names imported: []
## workbook_m_reader lines 421
    workbook_power_query : MCall, MEach, MField, MIf, MItem, MLet, MList, MName, MNegative, MNot, MOperation, MPart, MRecord, MValue, read_m
    OLD only names imported: []
## workbook_pivot_hive lines 1260
    onboarding.workbook : ConvertedPivotFilter
    pivot_filters : ConvertedPivotFilter, FILTER_RULES, HIDDEN_ITEMS, ITEM_RANK, TIMELINE, TOP_FILTER
    workbook_check : PivotLevel, own_level, pivot_of, pivot_pieces, range_table_name, value_captioned, value_column_name
    workbook_conversion : ConvertedPivotFilter, DEFAULT_NAME, pivot_filters, pivot_of, pivot_table_names, range_table_name
    workbook_hive : PIVOT_FUNCTIONS, add_pivot_total_notes, add_range_read, write_pivot_query
    OLD only names imported: ['pivot_filter_text']
## workbook_power_query lines 1390
    builder_page : *module*
    workbook_hive : power_query_hive, web_source
    OLD only names imported: []
## workbook_reader lines 1773
    builder_page : *module*
    workbook_check : FORMULA, PivotCell, PivotTable, RANGE, TYPED, Table, VALUES, Workbook, is_formula
    workbook_conversion : Column, EXCEL_TABLE, LoopError, PIVOT_TABLE, Piece, RANGE, TYPED, Workbook, read_workbook
    workbook_formulas : Column, Piece, TYPED, Table, Workbook, is_formula
    workbook_hive : EXCEL_TABLE, PIVOT_TABLE, POWER_QUERY, Piece, RANGE, TYPED, Table, Workbook, coordinate
    workbook_pivot_hive : AUTOMATIC, CONSOLIDATION, DATA_CONNECTION, DATA_MODEL, DAX_MEASURE, EXCEL_TABLE, Grouping, OLAP, OTHER_WORKBOOK, PIVOT_TABLE, Piece, PivotTable, PivotValue, RANGE, Slicer, Timeline, VALUES, VALUE_FILTER, Workbook, is_formula, piece_name
    workbook_power_query : POWER_QUERY, Piece, Query
    workbook_totals : Piece, TYPED, Table, Workbook
    OLD only names imported: []
## workbook_totals lines 215
    workbook_check : TOTAL_ROW
    workbook_hive : TOTAL_ROW, WHOLE_COLUMN_FUNCTIONS, total_row_finals
    OLD only names imported: []
{'project': 10693, 'seeding': 907, 'decisions': 2008, 'workflows': 1488}
```
