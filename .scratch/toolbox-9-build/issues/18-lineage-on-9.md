# Lineage on 9's layout

Type: task
Status: resolved
Blocked by: 05, 06
Size: M

## Question

The Lineage state, difference and pages reading `tables/`.

## Settled

B6; planning 08; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `admin/lineage/lineage_state.csv` recorded by `export()` and each action; the Lineage difference and the Project lineage pages as 8.8 and 8.7 give them, from tables' files.

## Files

- `sqlglot_composer/lineage/` (the lineage modules moved in)
- tests

## Comments
- Coordinator, 2026-12-20: moving the lineage modules into `lineage/` changes their imports
  in `tables_9.py` (05's `PRIVATE_SEAMS` into `effective_logic`, which this ticket may make
  public) and in every module that imports them, `tools/toolbox_registry.py`, the export's file
  list and the tests' imports: all routine here, as 02's move was. Ticket 11 edits
  `tables_9.py` beside this; the coordinator merges the two.
- Tests phase: `tests/test_lineage_on_9.py` (10 tests) pins the seam "a Project on disk" (`tables/ops/job_events.py`, `tables/mart_dev/job_days.py` and `job_totals.py` reading it, none imported beforehand, the clock frozen through `unchecked.now`): the lineage modules in one folder, `sqlglot_composer/lineage/` (none of `lineage.py`, `lineage_state.py`, `lineage_difference.py`, `project_lineage.py`, `effective_logic.py` left at the top); `sqlglot_composer.lineage.record_lineage_state(root, recorded_by)`, the call each action makes, recording every column of every table file (first, no change, an edited file's own change inherited downstream, a file that doesn't import named with its rows kept); `export()` recording every table file, imported or not; `export_lineage_difference(root)` writing `admin/lineage/*-difference.html`/`.md` as 8.8, "when it reached the data" read from B11's `admin/log.csv` `sent` rows (`(admin/log.csv)`); `export_project_lineage(root)` writing `*-project.html`/`.md` as 8.7, from the files, a file that doesn't import shown, never raised.
- Implement phase: `sqlglot_composer/lineage/` holds `graph.py` (was `lineage.py`, so the package keeps the name), `effective_logic.py`, `lineage_state.py`, `lineage_difference.py` and `project_lineage.py`, with `__init__.py`'s `record_lineage_state(root, recorded_by)`, `export_lineage_difference(root, since=None, tables=None)` and `export_project_lineage(root)` (lazy imports, as project.py's). Every table file is read through `project_9.Project.table` (the allowed import site, no new one), afresh, with `tables.*` taken out of `sys.modules` and put back after (`project_lineage.table_files`); `effective_logic.tables_logic` replaces tables_9's `_tables_logic`, so 05's five PRIVATE_SEAMS are gone and `("lineage", "_version")` is now `("graph", "_version")`. The difference reads admin/log.csv's `sent` rows (`read_log_sent`) and names that file in place of admin/sent.csv (`Difference.written_from`); the 9 page labels a Saved table's box "table file" and draws no Scheduled runs yet. Routine: imports in the Toolbox, `tools/toolbox_registry.py` (`LINEAGE_FILES`, `SUBFOLDERS`), `tools/export_clean.py`, the two page tools, `tests/conftest.py`'s `toolbox_module` and the tests' imports (`toolbox_module("lineage")` is now `("graph")`). Two fixes to the tests phase's test: job_totals reads job_days with `reads_all_partitions=True` (else statement(...) refuses it), and its minutes' `reads` holds job_days.minutes among others (a GROUP BY column counts, as 8.8). The snapshot teardown errors (job_days.minutes) are left to the whole-suite phase.
- Fix phase: `tools/how_to_page.py` and `tools/example_project.py`'s `_export_lineage` patched the package `lineage` for `scripts_commit`/`statement_names`; both now import `sqlglot_composer.lineage.graph as lineage` (routine import edits). `tests/test_example_gallery.py`'s `toolbox_docstrings` reads `lineage/*.py` too. Two dense comprehensions (`project_lineage.files_lineage`'s arrows, `toolbox_registry.PATHS`) made loops. `tests/test_usability_loop.py`'s 3 setup errors are not code: `build_main` exports dev's last commit, which still holds the old top-level lineage files, against this tree's registry; they pass once the ticket is committed. `tests/test_lineage_on_9.py`'s teardown errors (job_days.minutes) are the snapshot, left to the whole-suite phase.
- Fix phase (again): no change. `tests/test_lineage_on_9.py`'s 8 listed tests pass; their errors are the snapshot teardown (job_days.minutes), for the whole-suite phase. `tests/test_usability_loop.py`'s 3 setup errors are `build_main` exporting HEAD, which still holds the old top-level lineage files; they pass once the ticket is committed.
- Fix phase (third): no change. Same two causes: the 3 usability setup errors come from `build_main` exporting HEAD (old top-level lineage files) against this tree's registry, and pass once committed; the lineage_on_9 errors are the snapshot teardown (job_days.minutes), for the whole-suite phase.
- Review fixes: project_logic and tables_logic share `_add_writes` and `_add_roots` (project_logic's docstring says ticket 28 takes it out with 8.x's actions; the two call names stay, as each refusal names its own call); `_code_parts(code: types.CodeType)`, `_function_text(function: Callable[..., object])`; tables_logic names `saved_table`, `_code_parts` `constant`, never `each`. The sent rows and their file travel as one `SentRows(rows, file)`, which `read_sent`/`read_log_sent` give and `difference(sent=)`/`write_difference(sent=)` take (`written_from=` gone); `tests/test_lineage_difference.py` wraps its rows in it. `lineage/__init__.py` says which cycle its deferred imports break (tables_9.py imports the folder; effective_logic.py and project_lineage.py import tables_9.py). job_totals' minutes `reads` pinned whole again: `mart_dev.job_days.job_id;mart_dev.job_days.minutes`.
- Declined: `LOG` stays beside its reader, as no Toolbox code writes admin/log.csv yet (B11's writer is another ticket's). The three calls in `lineage/` are this ticket's: the Question's state, difference and pages, the call `export()` and the actions make, pinned by the tests phase. 8.x's Project actions and project.py's three methods keep `project_logic` on purpose: they are 8.x's shell, which ticket 28 deletes; 9's actions (tickets 10 to 12) call `sqlglot_composer.lineage.record_lineage_state`, and project.py is outside Files. `reads_all_partitions=True` in the fixture fixes the test's own table file, which `statement(...)` refuses without it, and loosens nothing. The 9 page draws no Scheduled runs because 9 has none on its layout until ticket 09 moves them; that ticket adds them to the page. The snapshot teardown errors (job_days.minutes) are the whole-suite phase's; the 3 usability setup errors are `build_main` exporting HEAD, and pass once committed.
- Wording phase: the beginner reader's report is
  [reports/18-beginner-reader.md](../reports/18-beginner-reader.md) (its worktree path made
  relative). Fixed in `lineage/__init__.py`: stop 1 (import these three from here, the rest
  from the Toolbox's folder), stop 2 (record_lineage_state is made for you; call it only to
  record by hand), stops 3 and 4 (`recorded_by`, the return, `since` and `tables` each said
  outright, not by reference to 8.8). Left for the user: stops 5 to 13, each 8.x text the 9
  calls reach (the refusal's 8.x fix, the page's ABOUT and kind labels, "logic doesn't load",
  Scheduled runs, "submitted by", admin/log.csv's writer, the "Nothing to compare" sentence)
  or CONTEXT.md, outside Files or changing what a sentence claims.

## Answer

The lineage modules move into sqlglot_composer/lineage/ (graph.py, once lineage.py; effective_logic.py; lineage_state.py; lineage_difference.py; project_lineage.py). Their calls record_lineage_state(root, recorded_by), export_lineage_difference(root, since, tables) and export_project_lineage(root) read each table's file through Project.table; the difference reads admin/log.csv's sent rows. 05's private seams into effective_logic are gone. tests/test_lineage_on_9.py.
