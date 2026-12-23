# One import: 9's final names

Type: task
Status: resolved
Blocked by: 27
Size: M
User-facing: yes

## Question

What a user's files import from 9, before the docs are written on it.

## Settled

Section 3 of the [inventory](../reports/audit-of-the-old-shell/inventory.md). The coordinator, 2026-12-23: `from sqlglot_composer import Project,
SavedTable, Table` is the one import a user learns, with `check_columns`, `script_tag_answers`,
`script_tag_function` and `with_result_names` beside it. `Table` is 9's, a subclass of the engine's.
`Project.start()` starts a Project; `project_9.start()` stays for ticket 28, whose `project.py` keeps a
module-level `start()` and `upgrade()`. The module files keep their working names until 28.

## Done when

- The names are public, with docstrings a beginner reads and an example each in the gallery.
- Every line 9 writes into a user's file imports from `sqlglot_composer` alone: the Templates, the
  notebooks, `add_table`, `convert`, the builder, promotion and the Upgrade. A test reads what each
  writes and finds no `_9` in it.
- The lineage finds a Scheduled run's Project by the new import, and still by the old one.
- The Example projects, their page and the gallery written again. An 8.10 Project upgrades to files
  with the final names (`tests/test_to_9_accepted.py`).

## Files

The files section 4 of the inventory lists for 28a.

## Comments

- Tests phase: `tests/test_one_import.py`, seam a Project on disk: table files written with the one import open, `Project.start()` starts a Project, no file that `start()`, `new_scheduled_run`, `add_table`, `convert`, `convert_workbook` or `promote()` writes, nor an Example project, holds `project_9` or `tables_9` or imports from inside the Toolbox (`wrong_imports`), and an Upgrade's marks name the one import. Beside it: `test_every_file_the_upgrade_leaves_imports_from_the_toolbox_itself` in `tests/test_to_9_accepted.py`; `test_a_scheduled_run_is_in_the_lineage_by_either_import_of_its_project` in `tests/test_lineage_on_9.py`, whose old-import case passes already; `test_new_block_says_how_to_restore_the_missing_template` in `tests/test_project_9.py`; the names (130) in `tests/repo/test_toolbox_checks.py`; and `TOOLBOX_IMPORTS` in `tests/repo/test_levels.py`. The docstring and gallery tests take each name in `__all__`, so they read the new ones once public. For the implementer: once `Project` has `start`, `_project_action_mark("start")` takes its "a method of a Project" branch, which would say `Project(".").start(...)`; the test wants `Project.start()`.
- Implementation phase: `public.py` exports the seven names (`Table` now `tables_9.py`'s, its help holding all of `core/tables.py`'s), `Project.start()` holds the help text and calls `project_9.start()`, and everything 9 writes imports from `sqlglot_composer` alone. Choices left open: the Upgrade changes `Table` to `SavedTable` inside the user's own import line, leaves a source table's line as it is, and a run's `project.start()` is no longer marked, as it still starts a Project; the lineage takes the old import too; `script_tag_function as run_value` stays its own line in a converted file, as it must follow the main import. A test corrected: `latest_partition` gives a `datetime.date`, not text, in `tests/test_one_import.py`. Outside Files: `tests/test_scheduled_runs_9.py`'s pin of `project_9.start()` is now `Project.start()`; `docs/main/examples.html` and `docs/main/example_projects.html`, and `example_projects/`, written again by their tools. For the whole-suite phase: the snapshot doesn't know the new texts, nor ticket 27's, as this branch began before `68878af6`.
- Review fixes: `SavedTable`'s example keeps `text = jobs_seen.hive()`, as `show_hive`'s does, with a line saying a notebook cell ends with `jobs_seen.hive();`: a doctest would show the returned text again after a `;`. `Project`'s example no longer calls `project.new_block`, now in its words, so its gallery entry names `Project` alone; the gallery written again. The Upgrade's import edit names `SavedTable` itself.
- Declined, the README's 130 names (both reviewers): the export puts the cheat sheet in at `<!-- CHEAT SHEET -->`, one line per name in `__all__`. Its text was made for this change: all 130 are there, the six new ones too, before the admin module.
- Declined, a run's `project.start()` with no mark: after the Upgrade, `project` there is a Project, whose `start()` refuses inside a Project, as 8.x's did, so there is nothing to change. `test_a_scheduled_runs_start_call_needs_no_mark` holds it.
- For 28e: `tools/example_gallery.py`'s `names_in` reads any `project.<name>` as 8.x's `project` module, so an example calling a method on a Project named `project` would list the old function.
- Wording phase: the [beginner reader's report](../reports/42-beginner-reader.md), saved with its one local path written as `<repo>`. Fixed: stops 4, 6, 9 and 10 (the two refusals), and the wording of 2 (who needs it comes first; `built`, `week_totals` and `job_days` told apart), 3 (the file's second `run_value` import), 5 (which lines the Decision lines are) and 8 (the example's columns are filled in). The gallery written again by its tool. Left for the user: 1, 7, 11 and 12, what 2's example shows, and `KIND = "rebuilt"` in `SavedTable`'s help (stop 5): its `write()` replaces one day's Partition, which the glossary calls a History table, so `team_day.py`'s comments can't be copied without changing the values.
- Fix phase, blocked on one edit outside Files: `tools/how_to_page.py`'s `EXAMPLE_TABLES` asks `isinstance(value, sqlglot_composer.Table)`, now 9's subclass, while the Example database's tables are `core/tables.py`'s `Table`, so it lists none and two tests in `tests/test_how_tos.py` fail. Importing `Table` from `sqlglot_composer.core.tables` there and asking for that one fixes it: tried in memory, the page comes out equal to the committed one. `tests/conftest.py`'s `statements_in` holds the same check, in a helper no test calls. The other failures are snapshot teardowns only, for the whole-suite phase.
- Coordinator (42): `tools/how_to_page.py` and `conftest.py` check the engine's own Table. Reader stops 5, 7, 11
  and 12 fixed: SavedTable's example is a History table with its Decision lines explained, Table's help
  names the onboarding notebook alone, the gallery titles `Project.start`, and the Scheduled run Template has
  one import. Stop 1 is ticket 29's. Stop 2 stays: the function is for upgraded runs, as its help says.

## Answer

`from sqlglot_composer import Project, SavedTable, Table` is the one import, with check_columns, script_tag_answers, script_tag_function and with_result_names beside it; Table is 9's, a subclass of the engine's. Project.start() starts a Project. Every line 9 writes into a user's file, by the Templates, the notebooks, onboarding, the builder, promotion and the Upgrade, imports from sqlglot_composer alone, held by a test; the lineage finds a run's Project by the new import and the old. The Example projects, their page and the gallery are written again.
