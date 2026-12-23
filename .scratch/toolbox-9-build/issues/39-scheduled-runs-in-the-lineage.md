# Scheduled runs in the Lineage, and each Run day built afresh

Type: task
Status: resolved
Blocked by: 35
Size: L
User-facing: no

## Question

What 9 lost of 8.7's and 8.8's lineage, and a day worked out once for a whole loop.

## Settled

The findings H1, H5, U12, F2 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- The Project lineage page lists each Scheduled run and what it writes, and the Lineage state records each run's SELECTs, both from one build of each `scheduled_runs/<name>/` notebook under stand-ins, a loop built as of today (H1).
- After an Upgrade no `export()` prints that a live run "isn't in the Project", and the lines for what is gone name 9's own actions (U12).
- A table changed by a Building block says so in its `because`, for a dev and a prod block (8.8's two tests ported) (H5).
- A Run value or `today()` at the top of a table's file follows the Run day: each `build_run` reads the tables afresh. Tested on two Run days in one loop, and on an upgraded Project (F2).

## Files

- `lineage/effective_logic.py`, `lineage/project_lineage.py`, `lineage/lineage_state.py`
- `scheduled_runs.py`, `project_9.py` (`build_run`)
- `tests/test_lineage_on_9.py`, `tests/test_scheduled_runs_9.py`

## Comments

- Tests (red): 16 in `tests/test_lineage_on_9.py` (its three ticket 39 sections: Scheduled runs, what is gone, Building blocks) and 6 in `tests/test_scheduled_runs_9.py` (its last section), each driving a Project on disk through `record_lineage_state`, `export_project_lineage`, `export()`, `remove()`, `Project.upgrade()` and `Project.build_run`. For the implementer: a run that doesn't build must not also be called gone (its rows are `<run>.<result>`, `not_built` holds `<run>`); a named `history.logic.write()` follows the Run day too, as upgraded runs call it; the recording reads Building blocks afresh, as 8.13's `run_logic` did; `tests/test_upgrades.py` puts a `query(...)` in a # scheduled cell and holds that an Upgrade never calls it; `tests/test_lineage_state.py` pins 8.x's line for a Project with a registry.
- Implementation: `project_lineage.built_runs` builds each run's notebook once a call, as of today, under stand-ins and with `warehouse.py`'s connect, query and execute refused; the page and the state both read it. `project_9.imported_tables_read_afresh` runs the table files again for each `build_run`, lending the notebook's own imported modules the new names and putting theirs back after. Choices left open: with no registry, a table or run gone from the files is recorded as removed, with one line saying so (silent after `remove()`), since 9 has no call to mark a run or source table removed; a table with no file keeps its rows while any run doesn't build, as that run may write it. The whole 9 page shows stand-ins for Run values, with a line saying so, so a table's write and a run's step of it show as one. A `build_run` call that uses the Loop's own `day` in its arguments isn't built for the lineage, as in 8.13. Not edited, outside Files: `lineage/__init__.py`'s docstrings, which name only the table files.
- Fix: blocked on one test outside Files, `tests/test_promote_9.py::test_a_scheduled_run_not_reading_the_dev_file_is_not_named`. Its `weekly_other` notebook has no # scheduled cell, so the recording `promote()` makes now names it as not built, with why, as this ticket asks; the test wants the name nowhere in the output. The import line it guards against isn't printed. Its assertion needs to pass over lines starting "Not recorded, its rows from before kept: ". Every other failure listed is only the snapshot lacking text, for the whole-suite phase.
- Review fixes: the six Standards findings are fixed.
- Declined (Spec, stand-ins and Session settings on a table's own write): the page shows a table's write and a run's step of it as one only when their Hive, Run values and settings are the same, and the runs must be built under stand-ins, so either alone would show each write twice. Whether the page's Hive may show stand-ins stays the maintainer's choice.
- Not done (Spec, `tests/test_promote_9.py`): the finding holds, but the test is outside Files and pins no path, count or name, so its assertion waits for the maintainer: look for the run only in the lines not starting "Not recorded, its rows from before kept: ".
- Coordinator (39): the assertion in tests/test_promote_9.py now passes over the recording's own lines,
  and lineage/__init__.py's docstrings name the Scheduled runs. The page keeps the stand-ins, and with no
  registry a table or run whose file is gone is recorded as removed, with one line saying so.

## Answer

The Project lineage page and the Lineage state read one build of each Scheduled run's notebook, as of today, under stand-ins and with the warehouse refused. A run that doesn't build keeps its rows and is named with why, and no live run is called gone after an Upgrade. A Building block that changed a table is named in because, for a dev and a prod block. Each build_run reads the table files afresh, so a Run value at the top of a table's file follows the Run day.
