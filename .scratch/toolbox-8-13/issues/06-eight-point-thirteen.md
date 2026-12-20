# 8.13: the Upgrade step and the raise

Type: task
Status: resolved
Blocked by: 01, 02, 03, 04, 05
Size: S
User-facing: yes

## Question

The raise the user approved (Toolbox 9 map, ticket 11: "8.13 approved") and the Upgrade step
every raise ships.

## Done when

- **`upgrades.to_8_13`**, in `STEPS`: writes `admin/run_logs.ipynb`; leaves every file in
  `scheduled_runs/<name>/` as it is (map Notes); a convert notebook passing `overwrite=True`
  marked with the `OVERWRITE` line to use.
- The Example projects frozen at 8.12 in `tests/upgrade_from/8.12/`, without their Lineage
  pages; `tests/test_upgrades.py` passes, and Upgrades from 8.10, 8.11 and 8.12 to 8.13 do, and from the in-use Project (05) with its three acceptance tests.
- `sqlglot_composer/version.txt` reads 8.13; how-to 28 and the README upgrade to 8.13; the
  generated files written again.

## Files

- `sqlglot_composer/version.txt`, `sqlglot_composer/upgrades.py`.
- `tests/upgrade_from/8.12/`: new.
- The generated files the version line is in.
- The version words a raise changes, as 8.12's raise (7907a760) did: how-to 28
  (`worked_examples/how_to/28_*.py`), `sqlglot_composer/__init__.py`'s docstring and
  `project.upgrade`'s, `tests/journeys/test_workflow_journeys.py`'s `MARKS_NOTHING`,
  `tools/usability_scenarios/H2/key.json`, the README's upgrade section
  (`docs/clean-branch-readme.md`) and `CHANGES.md`'s 8.13 section (which must not say there
  is nothing to change by hand: the step marks a changed Scheduled run Template and each
  `overwrite=True`).
- `tests/test_upgrades.py` (`AWAITING_ITS_STEP` emptied of what the step now writes),
  `tests/test_in_use_project.py`, and `tests/snapshot/known*.txt` written by the whole suite
  with SNAPSHOT_WRITE=1.

## Comments

- Coordinator, 2026-12-20: what 02 and 04 left for this step, each in `AWAITING_ITS_STEP`
  until it is written: `admin/run_logs.ipynb`, `admin/scheduled_runs.ipynb`,
  `admin/templates/scheduled_run.py`, and the lines inside `scheduled_runs/weekly_team/`
  (`weekly_team.hql`'s header from `export_run_hive`, which no longer names the Build cell;
  the notebook's lines), rewritten in place, never moved or renamed; and the Project's own
  `warehouse.py` words "a Scheduled run's Run cell" (`_WAREHOUSE_WORDS_8_6` in `upgrades.py`
  shows how an earlier step rewrote them). A Scheduled run made before 8.13 keeps its Build
  and Run cells: the step adds no loop to it (how-to 31 shows the user how).
- Tests phase: `tests/test_upgrades.py`'s 8.13 section (8 tests: `test_8_13_adds_admin_run_logs_notebook`, `_leaves_a_run_logs_notebook_you_made`, `_writes_the_scheduled_run_template_as_8_12_wrote_it_again`, `_marks_a_scheduled_run_template_you_changed`, `_writes_scheduled_runs_text_again_keeping_its_code_cells`, `_leaves_every_scheduled_run_file_as_it_was`, `_marks_overwrite_true_in_the_convert_notebook_with_the_overwrite_to_use` (a `# UPGRADE 8.13:` mark above `OVERWRITE = True` naming `OVERWRITE = {"all_files": "overwrite"}`, and a checklist line `<path>, cell N, line M: `), `_leaves_a_convert_notebook_with_no_overwrite_true_unmarked`), seam `project.upgrade()` on a copy of `tests/upgrade_from/8.12/` (frozen here from dev's 9bb90daf `example_projects/`, Lineage pages left out); `AWAITING_ITS_STEP` emptied, `LEFT_AS_IT_WAS["8.13"]` = `scheduled_runs/weekly_team/` (the step leaves its notebook and .hql as 8.12 wrote them); `tests/test_in_use_project.py::test_the_upgrade_runs_8_13s_step_giving_it_admin_run_logs`. Not pinned: the warehouse.py words "a Scheduled run's Run cell" (`project.py` still writes them, and it is outside Files).
- Implement phase: `upgrades.to_8_13` in `STEPS` adds what start() makes (`admin/run_logs.ipynb`, never over yours), writes the scheduled_run Template again by its 8.10-8.12 hash (`TEMPLATES_BEFORE_8_13`) or marks yours, writes `admin/scheduled_runs.ipynb`'s text cell again (code cells kept), marks each `OVERWRITE = True` or `overwrite=True` line of yours outside `scheduled_runs/` (left open by the ticket: any searched file, not only the convert notebook), and records the Lineage state; `version.txt` reads 8.13; `test_a_7_1_project_is_upgraded_and_told_what_it_lacked` gains the 8.12 line. Regenerated: both Example projects, `copilot/` (copilot_files then merge), and `docs/main/` examples, example_projects (run with `conditions.utc_now` pinned to the tool's TODAY: the tool pins `today` but `today_in` reads the real clock), how_to. Left for the maintainer: `worked_examples/how_to/28_...py` still says 8.12 (outside Files), so its doctest fails and `how_to.html`'s how-to 28 must be written again after it.
- Fix phase: `_lines_giving_overwrite_true`'s if/elif folded (ruff SIM114). The upgrade tests' teardown errors are only the snapshot ("known.txt doesn't know" the 8.13 report text), for the whole-suite phase to write. Left outside Files for the maintainer: `sqlglot_composer/__init__.py`'s docstring still shows `'8.12'` and `'sqlglot Composer 8.12, ...'` (fails `test_the_exported_toolbox_docstring_shows_a_true_version`), and `tests/journeys/test_workflow_journeys.py`'s `MARKS_NOTHING` needs `"8.13"` (8.13's step marks nothing in the Starter project, so the upgrade journeys must start before it), as 8.12's raise (7907a760) edited both.
- Review fixes: `_mark_overwrite_true` skips non-code cells with an `if`; `_lines_giving_overwrite_true` split into `_sets_overwrite_true` and `_passes_overwrite_true`, its docstring saying any OVERWRITE target; the 8.13 test's `names`/`at` renamed `names_cell`/`overwrite_line`; `_checklist_8_10` to `_8_13` made one `_checklist(copy, step)`.
- Declined (review): how-to 28, the README, `sqlglot_composer/__init__.py`'s docstring and `MARKS_NOTHING` in `tests/journeys/test_workflow_journeys.py` are outside Files (`__init__.py` is not a generated file), left for the maintainer as the Fix phase said; `how_to.html` is written again after how-to 28.
- Declined (review): the warehouse.py words "a Scheduled run's Run cell": 8.13's `project.py` still writes those words, so a Project's are already what 8.13 writes; nothing to rewrite.
- Declined (review): `tests/snapshot/known*.txt` is the whole-suite phase's, by SNAPSHOT_WRITE=1; only the 8.13 report text is unknown to it.
- Declined (review): marking `overwrite=True` in any searched file, not only the convert notebook: 8.13 refuses it wherever it is passed (ticket 03), so each such line needs the same mark; the Implement phase noted it.
- Review: the Coordinator's "rewritten in place" for `scheduled_runs/weekly_team/` is superseded: the step leaves every Scheduled run file as 8.12 wrote it (Done when, map Notes, `LEFT_AS_IT_WAS["8.13"]`).
- Wording phase: the beginner reader's report is
  [reports/06-beginner-reader.md](../reports/06-beginner-reader.md) (the worktree path in its
  first line written as `<user folder>`). Fixed in `upgrades.py`: the changed Template's mark
  names 8.13's scheduled_run Template in place of "its" (stop 6); the overwrite mark says
  `OVERWRITE = True` gives overwrite=True (9); "where it is still as 8.12 wrote it" (7); "your
  scheduler" (11); the scheduled_runs.ipynb checklist line "its text names ... where it named
  the Build cell" (10). Left for the user: how-to 28 (1, 2), `__init__.py`'s and
  `project.upgrade`'s docstrings at 8.12 (3, 4), CHANGES.md's and the README's "nothing for you
  to change by hand" beside the marks (5), and the docstring's missing scheduled_runs/
  exception (9).
- Coordinator, 2026-12-20, on the first build: Files widened (above) to the version words
  8.12's raise touched. Confirmed: the step marks `overwrite=True` wherever it is passed;
  `warehouse.py`'s "Run cell" words stay, as 8.13's `project.py` still writes them; a run
  made before 8.13 keeps its Build and Run cells, the step adding no loop. Resume at the
  whole suite.
- Fix phase (after the first whole suite): the version words at 8.13, in the widened Files:
  `__init__.py`'s and `project.upgrade`'s docstrings, how-to 28 (its 8.13 step in words),
  `MARKS_NOTHING` gaining "8.13", H2's `key.json`, the README's 8.13 Upgrade (the Template
  mark, scheduled_runs.ipynb's text, any line giving overwrite=True) and CHANGES.md's 8.13
  Upgrade no longer saying "nothing for you to change by hand"; `docs/main/how_to.html`
  and `docs/main/examples.html` written again by their tools. Every error left is the snapshot's teardown ("known.txt
  doesn't know" the 8.13 report text), for the whole-suite phase.
- Fix phase (2): how-to 28 named `overwrite=True` literally, which `test_no_copilot_file_example_project_or_page_names_overwrite_true` refuses on `docs/main/how_to.html`; reworded to "gives convert's overwrite as True" and `docs/main/how_to.html` written again by `tools/how_to_page.py`. The other 155 errors are the snapshot teardown (8.13's new report text), left for the whole-suite phase.
- Whole-suite phase: the whole suite passed at the pin and at 30.34.0; both snapshots,
  `tests/snapshot/known.txt` and `known-30.34.0.txt`, written again by it with SNAPSHOT_WRITE=1
  (8.13's report text).

## Answer

Built `upgrades.to_8_13`, in `STEPS`: it adds `admin/run_logs.ipynb` (never over yours), writes
the scheduled_run Template again where it is as 8.10 to 8.12 wrote it and marks it where you
changed it, writes `admin/scheduled_runs.ipynb`'s text cell again keeping its code cells,
leaves every file in `scheduled_runs/<name>/` as it is, marks each line of yours giving
overwrite=True (`OVERWRITE = True` in the convert notebook, or `overwrite=True` in a call) with
the `OVERWRITE` line to use, and records the Lineage state. The Example projects are frozen at
8.12 in `tests/upgrade_from/8.12/` without their Lineage pages; `version.txt` reads 8.13; how-to
28, the README's upgrade section, CHANGES.md's 8.13 section, `__init__.py`'s and
`project.upgrade`'s docstrings, `MARKS_NOTHING` and H2's key are at 8.13; the Example projects,
`copilot/` and `docs/main/` pages written again by their tools. Every Done when line holds:
`tests/test_upgrades.py` (Upgrades from 8.10, 8.11 and 8.12) and `tests/test_in_use_project.py`
pass in the whole suite, at the pin and at 30.34.0. Left for the user: the beginner reader's
stop 9, that `to_8_13`'s docstring doesn't say a line giving overwrite=True inside
`scheduled_runs/` is left unmarked.
