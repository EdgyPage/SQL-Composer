# The conversion tests ported to 9

Type: task
Status: resolved
Blocked by: 45
Size: L
User-facing: no

## Question

What the old conversion, workbook and Pivot filter tests hold that no 9 test holds.

## Settled

The verdict on each old test is in the audits in `../reports/audit-of-the-old-shell/` (`audit-*.md`), and
what stands after checking them in `checked.md`, "Ports that stand". Tests only: a fault a port meets
is fixed where it is, with that port as its test, and named in the Comments. Port the behaviour, not
the old test's words; repeat no test 9 has. Delete no old test file yet: 28 does.

## Done when

- Every port listed for `test_convert_9`, `test_convert_workbook_9`, `test_compare_9`, `test_add_table_9`
  and the "own files" stands in a 9 test, and those files need no old module.
- One journeys file on `tools/workflow_warehouse.py`: convert, create, write, compare, promote, with
  the rows the converted tables write checked against pandas, for scripts and workbooks.
- The Comments list each old file of this group and whether 28 may delete it whole.

## Files

- `tests/`

## Comments

- **Tests phase.** New: `tests/test_convert_scripts.py` (what a script becomes and what is refused), `tests/journeys/test_conversion_journeys.py` (scripts and workbooks converted, created, written, compared and promoted on `Warehouse`, rows checked with pandas), `tests/test_implicit_conversions.py` (from `test_batches.py`), and `tests/standing_in.py`, which holds `stand_in_query` and `recording_query` (once `warehouse` and `sending`) out of `test_compare_step.py`. Ports added to `test_convert_workbook_9.py`, `test_compare_9.py` and `test_add_table_9.py`; `test_conversions.py`, `test_conversion_chart.py` and `test_calculation_types.py` now start 9's Project. The seam is a started Project on disk through `convert`, `convert_workbook`, `add_table`, a table's calls and `compare`. The ports pass, as the audits found, but one: `test_convert_says_how_many_tables_each_layer_of_filters_would_make` (P7) fails, as `convert_workbook` writes the count of tables in the file and never prints it.
- **Old files split.** The tests that need 8.x's shell moved, unchanged, from `test_conversions.py`, `test_hivevars.py`, `test_script_tags.py`, `test_workbook_check.py` and `test_pivot_filter_decision.py` to a file of the same name ending `_old_shell.py`; the first names keep the tests that stay, with no old module. The five tests of `pivot_filters_in` moved from `test_convert_workbooks.py` to `test_pivot_filter_decision.py`.
- **For 28, delete whole:** the five `_old_shell.py` files, `test_batches.py`, `test_compare_step.py`, `test_convert_stops_before_it_overwrites.py`, `test_unnamed_columns_are_decisions.py`, `test_newest_version_convert.py`, `test_newest_version_decision.py`, `test_written_read_written.py`, `test_final_queries.py`, `test_convert_workbooks.py`, `test_write_decision.py`, `test_proposals.py` and `test_decisions_for_every_table.py`. With 47's ports standing too: `test_decisions.py` (write_decision with no file, a bad KIND or WRITE) and `journeys/test_workflow_journeys.py` (its Run value block, CURRENT_DATE, Scheduled run and Lineage difference journeys, and the notebook with no connect line).
- **Keep:** `test_conversions.py`, `test_conversion_chart.py`, `test_calculation_types.py`, `test_hivevars.py`, `test_script_tags.py`, `test_workbook_check.py`, `test_pivot_filter_decision.py`, `test_newest_version_write.py`, and `test_docs_on_converting_again.py`, whose docs tickets 29 to 31 rewrite. Tests of `test_workbook_check.py` that pin the batch's words change when 28 takes `for_batch` out.
- **Implement phase.** P7's fault fixed where it is, in `sqlglot_composer/onboarding/workbook.py` (outside Files, as Settled says): `convert_workbook` now prints, for each final, how many tables the "tables" choice makes, in the words its file holds. Choice left open: it prints only while a Pivot filter that can take "tables" has no answer in `filters=`.
- **Review fixes.** Every finding fixed, none declined. The new tests' names say what each value is, in `test_conversion_journeys.py`, `standing_in.py` and its readers, `test_convert_scripts.py`, `test_convert_workbook_9.py`, `test_compare_9.py` and `test_implicit_conversions.py`. PARAM_SCRIPTS' "unset" is now a journey: 9 creates the table, refuses its write and compares nothing. `test_conversion_chart.py` holds the `DROP TABLE` refusal again, in 9's words. Its other old case, one FROM with two INSERTs, is dropped: 9 converts it, and a journey holds its rows. `known.txt` lacks the new tests' text until the whole-suite phase writes it.
- **Whole suite.** It passed at sqlglot's pin and at 30.34.0. `tests/snapshot/known.txt` and `known-30.34.0.txt` were written again by those runs with `SNAPSHOT_WRITE=1`.

## Answer

Every Done when line holds.

- **The ports.** What a script becomes, and what `convert` refuses, is in `test_convert_scripts.py`, beside `test_convert_9.py`; the workbook, compare and `add_table` ports are in their 9 files. The old tests that stay start 9's Project or read the engine alone, and need no old module. The tests that need 8.x's shell are apart, in five `_old_shell.py` files.
- **The journeys.** `tests/journeys/test_conversion_journeys.py` converts, creates, writes, compares and promotes scripts and workbooks on `tools/workflow_warehouse.py`, and checks each table's rows against pandas.
- **One fault met and fixed.** `convert_workbook` wrote how many tables the "tables" choice makes in the file and never printed it. It now prints it while a Pivot filter that can take "tables" has no answer in `filters=`.
- **For 28.** The Comments list the old files it may delete whole, two of them only once 47's ports stand too, and the files to keep.

Merging into toolbox-9: ticket 47 went in after this branch began, and `tests/snapshot/known.txt` conflicts with it. Both snapshots need writing again after the merge. CI runs once dev is pushed.
