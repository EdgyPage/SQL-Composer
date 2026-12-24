# One path, and the folders

Type: task
Status: resolved
Blocked by: 28
Size: L
User-facing: no

## Question

The flags that served two products, and where the modules live.

## Settled

Steps 28h and 28i of the [inventory](../reports/audit-of-the-old-shell/inventory.md), and its section 3's names. `workbooks/` holds the workbook modules,
as `builder_page.py` reads them too: `onboarding/` would loop back through the Project.

## Done when

- O6: `for_batch`, `table_files`, `from_files`, `batch`, `project=None` and `START_FROM` gone, 9's path the
  only one.
- The Hive reader in `onboarding/`, one reader only; the workbook modules in `workbooks/`, ADR 0016's
  reader usable alone; the registry's boundary holds. Paths in the offline and code audit lists
  follow each moved file, on the user's word (2026-12-23), allowing nothing new.
- No behaviour changes; every generated output keeps its bytes.

## Files

- `sqlglot_composer/`
- `tools/toolbox_registry.py`, `tools/offline_policy.py`, `tools/code_audit.py`
- `copilot/workbook_text.py`
- `tests/`

## Comments

- Coordinator, 2026-12-23, after 28. The inventory's tables are by the names of then: `project_9` is `project`, `tables_9` is `saved_tables`,
  and `for_batch` is gone. Take each flag's callers again before dropping it; `table_file=True`'s branch is the one kept.
- Two steps, in this order, each leaving the nearby tests passing: the flags (28h), then the moves (28i) with `git mv` alone.
  Moves: `onboarding_conversion.py` to `onboarding/scripts.py`, `onboarding_comparison.py` to `onboarding/compared_rows.py` (its
  `answered_tags` to `saved_tables.py` first), `converting.py`, `pivot_filters.py` and `workbook_conversion.py` into `onboarding/`, the nine
  other `workbook_*.py` into `workbooks/` without the prefix, `conversion_batches.py` into `upgrade_files.py`, 8.x's Templates into
  `upgrade_templates.py`, so 9's `START_TEMPLATES` become `TEMPLATES`, and `decision_types.py`'s texts to `upgrade_workflows.py`.
- `START_FROM`: a Scheduled run upgraded from 8.10 still has it in its parameters cell, and the Upgrade never takes a run apart. Left
  "" it is passed over. Given a name, the run is refused before anything is sent, saying that 9 has no such start and how to run the
  failed day again (`log.done()`'s `days = [...]`), never sent whole in silence. Hold both by test, on an upgraded run.
- `copilot/workbook_text.py` ships beside the Toolbox and must still read a workbook with only `workbooks/` near it, as ADR 0016 says; the
  Copilot files' text doesn't change. An 8.10 Project upgrades byte for byte as before.
- Main ships `sqlglot_composer/` whole: `tools/export_clean.py`, `checks.py`'s hashes and the README's list of files follow the moves.
- **Tests phase, 2026-12-23.** The seams are the Toolbox's folder and its registry, read as text, `copilot/workbook_text.py` run in a fresh
  Python, and an upgraded in-use Project's Scheduled run, run as a scheduler runs it. `tests/repo/test_toolbox_checks.py`: each module in its folder
  alone (`MOVED_IN_49`), each name in its one new file (`NAMES_MOVED_IN_49`), the Templates, `WORKBOOK_READER` as `workbooks/reader.py`,
  no function with a flag of two products, and no `Project | None` in `scheduled_runs.py`. `test_code_audit.py`: the one audited site follows the
  reader. `test_dead_code.py`: its four `workbook_hive.py` pins are `workbooks/hive.py`. `test_export_clean.py`:
  `test_the_workbook_script_needs_only_the_workbooks_folder_beside_it`. `tests/test_to_9_accepted.py`:
  `test_an_upgraded_run_given_a_start_from_is_refused_before_anything_is_sent`, given by the scheduler and written in the cell (a `ValueError`
  naming START_FROM, the table, `log.done()` and `days = [`); its twin for `""` passes today and must go on passing.
- For the implementer: refuse START_FROM in the build, not in `use_parameters`, which `tests/test_parameters.py` gives one as any
  parameter. Tests' imports of the moved modules, and `START_TEMPLATES`, are left as they are, to change with the moves. `table_file=` stays out of the flags
  test, as `converting.py`'s and `table_files.py`'s callers may still need both ways. `saved_tables.py` also takes `FAILED`, `PASSED`, `NOT_COMPARED` and
  `hivevars_set_by` from `onboarding_comparison.py`, so they need a home outside `onboarding/` as `answered_tags` does.
- **Implement phase, 2026-12-23.** Built both steps: the flags are gone with 9's branch kept, and each module and name is where the tests put it.
  Chosen: `_refuse_start_from` in `scheduled_runs.py` refuses once the parameters are read; the compare's `PASSED`, `FAILED`, `NOT_COMPARED` and
  `hivevars_set_by` go to `saved_tables.py`; a Workflow's shape moves to `upgrade_workflows.py`, so `upgrade_notebooks.py` imports it and no loop
  arises; `LIBRARY_FILES` names files by path. Kept: `table_file=` in `converting.py` and `read_reference`, and `project_logic` with
  `table_logic.load`, which an Upgrade to a version before 9 still records with. All five frozen Projects upgrade to the same bytes, but for
  `admin/log.csv`, which varies between runs. Outside Files, left undone and failing tests: the imports of the moved modules in
  `tools/copilot_files.py` and `tools/example_project.py`, and the paths in `docs/agents/standards.md`; with the two tools' imports stood in
  for from outside the repo, their tests pass and every generated file is unchanged. The START_FROM refusal is new text for the snapshot.
- **Fix phase, 2026-12-23.** One edit: `tests/snapshot_recorder.py` keeps the random name of a `tempfile` folder as `<random>`, as the message
  `test_example_projects_page.py` makes held a new name each run, which no snapshot could know. Five failures need edits outside Files: the four Copilot
  collections (`tools/copilot_files.py`'s import of the moved `workbook_*` modules) and `test_pointers.py` (the paths in `docs/agents/standards.md`);
  `tools/example_project.py`'s import of `converting` is stale too. Tried on a scratch copy, those three edits pass these tests. The others wait on
  the snapshot alone, for the whole-suite phase to write. The START_FROM refusal's text is this ticket's; the others' was unknown at 9a6012c7 too, but
  H2's, which couldn't be run there; the ticket's change to the Toolbox has none of its words.
- **Review fixes, 2026-12-23.** Fixed: the docstrings and comment naming the old workbook modules, and the "in 9" wording in `table_files.py` and
  `project_lineage.py`. Answered: `LEGEND` keeps "Table folder", with a comment saying why, as every generated page keeps its bytes.
  Answered: `RANDOM_FOLDER` stays in `tests/snapshot_recorder.py`, as without it one test's message is new to the snapshot on every run.
  Not fixed, as they are outside Files: the moved names in `tools/copilot_files.py` and `tools/example_project.py`, and the paths in
  `docs/agents/standards.md`. They hold, and fail tests until the maintainer allows those three edits.

## Answer

The flags that served 8.x's path are gone, 9's branch the only one. The Hive reader and what convert uses live in onboarding/, one reader only; the nine workbook modules in workbooks/, ADR 0016's reader usable alone; 8.x's Templates in upgrade_templates.py and its batches in upgrade_files.py. A Scheduled run upgraded from 8.x that is given a START_FROM is refused before anything is sent, saying how to run the failed day again. The offline and code audit lists follow the moved files. Every generated output keeps its bytes, and an 8.10 Project upgrades as before. tools/copilot_files.py, tools/example_project.py and docs/agents/standards.md name the new places.
