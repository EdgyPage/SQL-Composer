# A column with no name is a Decision

Type: task
Status: resolved
Blocked by: 01
Size: M
User-facing: yes

## Question

Copilot's Hive for the user's convert had no aliases. Convert named each calculation `_c0`,
`_c1` (`converting.py:749`, 859), the name spread into every file convert wrote, and the final
write was refused, its SELECT not lining up with the Table reference (map Notes, Q3, Q13).

## Settled

Map Q13 and Q24.

- Each column convert would name `_cN`, in a Staging table or a final, becomes a Decision of
  its table in the convert notebook: `"columns": {"_c0": "sum_duration"}`, proposed from the
  expression (a function and its column: `sum_duration`, `count_job_id`; a CASE: `case_N`
  only when nothing better shows), each proposal checked unique in its table.
- Convert stops on an open one, as on any open Decision; answered, the name is used
  everywhere convert writes the column: the Statement, the Table reference, every reader of
  it, the notebook.
- The compare pairs each renamed column with the original's `_cN` by the batch's record, and
  its report names both.
- With every column named, the final write lines up, and the user's case converts.

## Done when

- A test rebuilds the user's case on the Example database: six Staging tables with
  unaliased calculations and a final write. Convert stops on the `_cN` Decisions with a
  proposal each; answered with the proposals, it converts and compares equal.
- A renamed column's compare report names both names.

## Files

- `sqlglot_composer/converting.py`: the names, the proposal.
- `sqlglot_composer/decisions.py`: the `columns` Decision.
- `sqlglot_composer/comparisons.py`: the pairing.
- `sqlglot_composer/project.py`, `workflows.py`: only where the Decision is read and written.
- `tests/`: new, and the convert tests whose `_cN` output changes.
- `tests/test_copilot_behavior.py`, `tools/copilot_eval_tasks.py`: T85 quotes the refusal of
  `... also selects _c2`, which this ticket changes (8.12 ticket 03's hand-over).
- `tests/test_upgrades.py`: only its `AWAITING_ITS_STEP`, if the convert notebook changes.

## Answer

Convert names each column Hive gives no name (`_c0`, `_c1`, in a Staging table, a folded one,
or the final) as a `"columns"` Decision of its table: `COLUMN_NAMES` in its Table reference,
each proposed from its function and column (`sum_duration_mins`, `count_run_id`), `case_N` for
a CASE reading no column, or the written table's column at its place where CREATE or DESCRIBE
knows them, unique in its SELECT. Convert stops on an open one; `write_decisions` renames it in
the table's Hive, Statement, notebook, Table reference, scan.md and every table of the batch
reading it, keeps the names in written.json's `columns_named`, and refuses once the table is
created in dev. The compare pairs a query alone's `_cN` by that record and compare.md's
heading names both.

Done when: both lines hold, in `tests/test_unnamed_columns_are_decisions.py` (the user's six
Staging tables and final on the Example database, stopped, answered with the proposals,
converted and compared equal; compare.md naming both names). The whole suite passed at the
pin and at 30.34.0; CI waits on the push. The beginner reader's stops 9, 12, 13 and 14 are the
user's to decide.

## Comments

Tests phase: `tests/test_unnamed_columns_are_decisions.py` (9), through `project.convert`, `project.check`, `project.write_decisions` and `project.run_workflow("convert", ...)` on `tools/workflow_warehouse.py`: the user's six Staging tables stop on step 2 with a `"columns"` proposal each (the final's are mart.job_day_health's names), and answered as pasted every step is done, the compare passes and no `_cN` is left in what convert wrote; `{"_c1": "sum_duration_mins", "_c2": "count_run_id"}` proposed; check() names `<table>: columns`; a proposal unique in its table; an answer written into the Statement and Table reference; a name taken, or a `_cN` not there, refused; the compare.md names both names. 8 fail today; the all-named guard passes. Their new Hive shows up as snapshot teardown errors until the whole-suite run rewrites `tests/snapshot/known*.txt`. T85's `UNNAMED_REFUSED` and its two tests in `tests/test_copilot_behavior.py` are left for the build to update to what the Toolbox says then.

Implement phase: `converting.columns_named` reads a table's Hive scope by scope (sqlglot's `traverse_scope`), names each `_cN` and each read of it, and proposes `<function>_<column>` (`case_N` for a CASE reading no column), unique in its scope, or, where the write fills a table whose columns are known (CREATE or DESCRIBE), that column at its place; convert writes them as `COLUMN_NAMES = {...}` in the Table reference, a new `column name` kind answered by `"columns"`. Choices left open: a folded Staging table's columns are keyed `"run_counts._c1"`; convert still writes `_cN`, and `write_decisions`, once every one of a table's is answered, renames in its `in_dev.hql` and writes its notebook, reference columns and scan.md again from it, as a Pivot filter answer does, then takes `COLUMN_NAMES` out and keeps the names in written.json's `columns_named`; the compare names a query alone's `_cN` from that record and says both names in compare.md's heading; refused once the table is created in dev. T85's `UNNAMED_REFUSED` still holds unchanged. `tests/test_decisions.py`'s list of answer kinds gains `columns`.

Fix phase: `_ColumnNaming.name_in` wrote every SELECT item through `writing.sql_text`, which the snapshot records as Hive, so 302 existing tests showed new texts; it now copies them and writes Hive only for a column it names. The 12 errors left (`test_decisions.py` 3, the new file 9) are only the ticket's new Hive and refusal text, for the whole-suite `SNAPSHOT_WRITE=1` run to add to `tests/snapshot/known*.txt`.

Review fixes phase: the notebook a converted table's Hive gives is made by one `_saved_table_cells`, which convert, a Pivot filter answer and a `columns` answer all call, and `_write_of_reference` reads the write a notebook is made with; the Table reference is renamed by `decisions.with_columns_renamed`, from `ColumnsNamed.renamed`, the query's own columns named again. That fixed a gap Spec found: a table of the batch reading another's `_c1` kept `"_c1"` in its Table reference (new test, `test_an_answered_name_is_written_into_each_table_of_its_batch_reading_it`). Also `named`/`to_name` in place of `unnamed`, `_has_named_every_column`, `_is_to_be_named`, `_is_no_name_given` and `_is_a_column_name_to_give` (its type checked first), `_proposed_name` and `name_of` written with `if`s, `name_in` naming each Hive name once, `_named_again` apart.
- Declined, Spec, the pairing in `comparisons.py`: the pairing reads the batch's record in the Project, which only `project.py` reads; `comparisons.py` reads no Project file, so moving it there would add a second reader.
- Declined, Spec, Settled lacks the refusal once created in dev and COLUMN_NAMES taken out: both follow from "the name is used everywhere convert writes the column" (a table created in dev would keep its old names; an answered COLUMN_NAMES would name columns no longer there); they are in `write_decisions`' docstring, and the map's Settled is the maintainer's to edit.
- Answered, Spec, T85: checked, not assumed: `tests/test_copilot_behavior.py`'s T85 tests pass, as `convertible_issues` answers no `"columns"` Decision, so the write still refuses with `UNNAMED_REFUSED` word for word; nothing there to change.
- Answered, Spec, `AWAITING_ITS_STEP`: `tests/test_upgrades.py` passes unchanged; the convert notebook's template didn't change, and it is listed there already.

Wording phase: the beginner reader's report is [reports/02-beginner-reader.md](../reports/02-beginner-reader.md) (its worktree path written relative). Fixed: COLUMN_NAMES' comment and `write_decisions`' docstring say a key is the name Hive gives a column, `_cN` by its place in its SELECT counted from 0, or the `_c` name of the column it reads, and that a CTE's key is read only inside the table's Hive and may repeat another's (stops 1, 3, 4); `check()` and the pasted DECISIONS say "which has no name but the one Hive gives it" (2); `convert`'s docstring split into short sentences, naming CREATE or DESCRIBE (7); the compare pairs each with "its own _c0, _c1 and so on" (8); the refusals say "in the same SELECT" (10) and `run_execute(admin.drop_table(<its Table>), execute)` (11). Left for the user: stops 9, 12, 13 and 14. The tests touched pass; their 13 errors are the snapshot's new texts only.

Fix phase: `docs/main/examples.html` written again by `tools/example_gallery.py` (the new Decision paragraph). The code audit read stray `__pycache__` folders an ad hoc Python run had left in the worktree (the suite writes none); removed, nothing tracked. The snapshot errors are the ticket's new texts, for the whole-suite run with `SNAPSHOT_WRITE=1`.

Fix phase (failed.txt stale id): `tests/test_decisions.py::test_an_answer_that_matches_nothing_is_refused_writing_nothing` exists and its 9 cases pass; its 2 teardown errors are the snapshot not knowing the refusal that now names `columns`, the ticket's own new text, for the whole-suite run with `SNAPSHOT_WRITE=1`. No code change.

The coordinator (2026-12-19): the whole suite passed at the pin and at 30.34.0 with
`SNAPSHOT_WRITE=1`, writing `tests/snapshot/known.txt` and `known-30.34.0.txt` for this
ticket's new Hive and refusal texts (commit "wip(8.12): 02 snapshots"). The failed-tests rerun
after a fix couldn't write them; `phased-build.js` now sends such a round to the whole scope.
