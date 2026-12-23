# A Project of 9 that knows itself

Type: task
Status: resolved
Blocked by: 27
Size: L
User-facing: yes

## Question

What the shared calls and `check()` miss in a Project of 9.

## Settled

The faults named below are in the [audit](../reports/audit-of-the-old-shell/checked.md), each reproduced there: read each one's entry before writing its
test, and make the test the way the audit reproduced it (its scripts are in `repro/` beside your
phase's scratch folder). Each fix has a test that fails without it. B1 to B14 hold. The engine in
`core/` changes only where an entry says so.

## Done when

- C1, H4, O5: one finder for both layouts (`admin/log.csv`, and 8.x's `admin/registry.csv`).
  `database_settings()` works in a Project of 9; a bare send is logged once in `admin/log.csv`,
  never twice through a table's own call; a Python step is named by its path from the Project's top.
- The import and `check()` say when a Project is behind this Toolbox, whichever version it is at,
  and name the call that upgrades it. 8.10's own `upgrade.ipynb` calls `project.upgrade()` on the
  module: a test holds that the way in it uses works on an 8.10 Project.
- A6, C3, C9 in `check()`: a blank left in quotes, a loop of tables (a table that reads itself is
  none), a `KIND` or `WRITE` that isn't one of its values.
- D1 for `write_decision`, D4, D8. The workbench shows where the Project lineage and the Lineage
  difference are exported.

## Files

The files section 4 of the inventory lists for 28b, and their tests.

## Comments

- Tests phase. The seam is a Project on disk, read through `check()`, `admin/log.csv`, the import's warning and the notebooks `start()` writes: the new tests end `tests/test_project_check_9.py`, `tests/test_admin_9.py`, `tests/test_project_9.py`, `tests/test_python_steps.py` and `tests/test_upgrade_checks_itself.py`. All fail for the missing behaviour but one, `test_the_upgrade_notebook_of_8_10_upgrades_its_project_to_9`, which holds what works today and must keep working. The tests settle two shapes the ticket leaves open: `Project("admin").check()` gives a line rather than a refusal, and a bare send's `table` is the table its Hive names.
- Implement phase. `project_log.project_on_either_layout` is the one finder for both layouts, asked by `database_settings`, `python_step`, the import's warning and nothing that writes; a bare send asks for a Project of 9. `project_files.project_folder` stays for 8.x's own files, and goes with them. Choices the ticket left open: every bare send is logged, a SELECT and a SET line too, as a table's own call logs them; `set_admin_log` changes nothing in a Project of 9; a blank in quotes is looked for in the `Table(...)` or `SavedTable(...)` call alone, so `'<BR>'` in a WHERE is none; an unmarked `KIND = None` is named, as it is none of its values. The workbench got commented cells for the write and the upgrade too, since the messages name them. One test now ignores the UncheckedNote its ALTER rightly gives. Outside Files: `example_projects/` written again by its tool.
- Fix phase. `test_check_in_9_lists_upgrade_marks_after_unfinished_column_changes` in `tests/test_upgrades.py` makes a `tables/` folder first, as `check()` now says a folder without one is no Project. `docs/main/example_projects.html` written again by `tools/example_projects_page.py`. The snapshots wait for the whole-suite run.
- Review fixes. One function for each job the review found twice: `project_lineage.what_loops` says a loop in both checks, `project_files.nearest_folder_holding` walks up for all three finders, and `project_files.found_or_refused` refuses for `project_root` and `database_settings`. `_write_lines` is now `_unbuilt_and_loop_lines`. A loop of tables that import each other at the top of their files is named too, beside each file's ImportError; it is found from those imports, by `graph.tables_in_a_loop`.
- Declined, `set_admin_log` ignored in a Project of 9: a second log at another path is what "logged once in `admin/log.csv`, never twice" rules out, and its docstring says so.
- Declined, the workbench's `write` and `upgrade` cells: `check()` and the import name those calls, so the notebook holds them.
- Declined, the `UncheckedNote` ignored in `test_a_bare_unchecked_send_is_one_line_of_the_log`: the note is right for the ALTER the test sends, and no assertion changed.
- Wording phase: the beginner reader's report is [reports/43-beginner-reader.md](../reports/43-beginner-reader.md), saved with the worktree path as `<user folder>`. Fixed: stops 1 to 3 (each docstring names one log for a Project of 9, `set_admin_log` says so second, and its refusals name `admin/log.csv`), 4, 5 (an example finding, and what a Decision line is), 6 ("the two cells this prints"), 8 ("None is for a rebuilt table."), 9 (with `project_9.start()` for no Project yet), 10 (what to copy, and where), 11, 12, and 13's comment on both `#`. Left for the user: 7 (the loop's line before the ImportErrors, a change of order), 10's kernel restart and where 8.10 comes from, 13's call as a method of the Project, and 14 (a word on a SET line's empty table).
- Outside Files, wording phase: `example_projects/` and `docs/main/example_projects.html` written again by their tools, for the workbench's text.
- Fix phase, after the whole suite. `graph.tables_in_a_loop` builds its reads in a loop, as `test_standard.py` counted its comprehension as dense; `docs/main/examples.html` written again by `tools/example_gallery.py`. The errors left are the new texts the snapshots don't know, which wait for the whole-suite run with `SNAPSHOT_WRITE=1`.
- Finish. The whole suite passes at the pin and at sqlglot 30.34.0. Each run wrote its snapshot again with `SNAPSHOT_WRITE=1`, for the new texts: `tests/snapshot/known.txt` and `known-30.34.0.txt`.

## Answer

A Project of 9 is found by the same finder as one of 8.x, `project_log.project_on_either_layout`.

- `database_settings()` works in a Project of 9. A bare send is one line of `admin/log.csv`, and a table's own call still logs each of its Statements once. A Python step is named by its path from the Project's top.
- The import and `check()` say when a Project is behind this Toolbox, and name the call that upgrades it. A test holds that 8.10's own `upgrade.ipynb` upgrades its Project to 9.
- `check()` also names a blank left in quotes in a table's settings, a loop of tables (a table that reads itself is none), a `KIND` or `WRITE` that isn't one of its values, and a folder that is no Project.
- `write_decision` on a table with no file is refused, naming the file it looked for. The workbench has cells for `check()` and for exporting the Project lineage and the Lineage difference, and the onboarding notebook points at cells that exist.

Every Done when line holds. The beginner reader's stops left for the user are in the Comments' wording phase.
