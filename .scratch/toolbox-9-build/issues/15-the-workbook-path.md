# A Formula workbook converted in onboarding/

Type: task
Status: resolved
Blocked by: 13
Size: L

## Question

The workbook modules moved into `onboarding/`, ending in tables' files.

## Settled

Planning 07 Q8; ADR 0016; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The workbook reader, formulas, Power Query, pivots and pivot filters moved into `onboarding/`, unchanged in what they read.
- `onboarding.convert_workbook(...)` writes each table's file and `.hql`, with OVERWRITE as convert.

## Files

- `sqlglot_composer/onboarding/` (workbook)
- the workbook modules (moved)
- tests

## Comments

- Coordinator: Files include the shared conversion helpers, the builder generator and shared vocabulary, tools/toolbox_registry.py, the standalone reader and its consumers as needed. The 8.13 shell still reads the same workbooks. Move the Project conversion path into onboarding now. Keep one reader while 8.13 needs it as in 13, completing the physical move of remaining shared modules in 28 when deleting the old shell. No duplicated readers, import exemptions or daily path imports of onboarding. Keep ADR 0016's reader usable alone, share the generated vocabulary with the builder, and cover the actual shipped workbooks. Reuse 13 for files, conflicts and the log and Lineage records. Include the 9 shape of any workbook Decisions. No dashboard, batch folders or new workbook language.
- Tests (15). Proposed `onboarding.convert_workbook(file, *, database="default", query=None, rename=None, overwrite=None)` from the Project or admin/. Read one workbook in place and save every final under DEV with its 8.13 proposed name. Use convert's `rename=` keyed by the workbook final, such as `{"job_runs": "run_costs"}`. Keep existing sources, use DESCRIBE when connected and take missing sources from workbook cells offline. Show proposed names, sources and each Pivot filter as Decision lines in the table file, in the output and in `project.check()`. The saved slicer is in effect by default and answering `"keep"` accepts it.
- The 18 cases in `tests/test_convert_workbook_9.py` reach the missing public call, with no snapshot teardown errors. They use the three shipped Copilot examples, the Example project's job_hours.xlsx, pivot fixtures and all six steps from the Project's builder page. The examples' expected rows agree with the existing reader on the Example database. Check 13's file handling across all finals together, with the log and Lineage state written before a user exports again.
- Implementation (15). The new onboarding/workbook.py reads the workbook once using the shared reader and keeps its Workbook check local. It gives every final to 13's one save_conversion call. A missing source comes from DESCRIBE with query= or the workbook cells offline. Existing files use 13's per-file OVERWRITE, archive, log and Lineage state. The shared reader, formula and Pivot code remain in place for 8.13 until 28. The standalone reader and the builder vocabulary needed no changes.
- NAME, SOURCE_1 and PIVOT_FILTER_1 are Decision lines. Answer "keep" to accept the proposal. To change it, convert again with rename= by final, sources= by proposed Database and table, or filters= by final and field. New tests cover "fold", "tables", a source change beside a local query of the same name, an unknown filter on the second pivot and renaming a Table with its Total Row.
- Merge check with 14. On job_hours.xlsx, filters={"PivotTable1": {"team": "batch"}} produces one query with team = '<PARM="TEAM"/>' through the existing Pivot filter helper. Ticket 13 still refuses Script tags on this branch. Keep 14's tag handling together with 15's workbook_decisions and samples in onboarding/conversion.py and check that the tag becomes a Decision line after merging.
- Verification (15). Ruff and git diff --check clean. The focused run had 329 passing test bodies across workbook 9, Hive 9, 8.13 workbook conversions, Workbook checks, tree standards, imports and file registry, offline policy and code audit. The 23 new cases alone reported snapshot teardown errors for new Hive and messages. Snapshots left to the whole-suite phase.

- Coordinator. The shared workbook helpers include pivot_filters.py and workbook_pivot_hive.py. Verify that batch writes target one Partition per answer. Ticket 14 supplies the Script tag handling after merge. The combined tests will cover writes for two distinct values.

### Spec review report (15)

- High. A batch filtered the query but could replace the entire table. Build the INSERT before applying the answer and check for one distinct Partition column per batch filter before saving. The job_hours.xlsx regression checks that the original INSERT overwrites only the selected team's Partition and uses the same TEAM tag in WHERE. Ticket 14 supplies the Script tag answers for the two actual writes after merge.
- High. A changed slicer left Top and Bottom ranking the saved selection. Update the matching condition in the ranking query too, as PF5 requires. On the Example database, the Top test checks the FAILED table and the Bottom test checks the rows after folding status.
- Two layers could drop a table when their values gave the same name. Check the full name before adding each table and append _2 until it is free. The North and North East case keeps all four combinations.
- A Decision line offered fold even when another step reads the pivot. Use the same answer check for the example and the conversion. A GETPIVOTDATA workbook now offers keep or tables for its slicer.

### Standards review report (15)

- Beginner readability and glossary. The docstring explains the limits on value filters and shared steps. Decision lines and invalid-choice refusals list the answers this Pivot filter takes. The shared pivot test checks that its Top filter offers only keep or fold.
- Names in conversion. Use values_by_filter for each table's slice and workbook_decision_lines for the text added to that table.
- Names in tests. The helpers load_and_check_export and rows_sorted_by_all_columns name the export check and the rows they sort.
- Workbook origin. An empty string still identifies a workbook final. Only None means no workbook. A test of the shared writer checks that a final with no workbook Decision lines names its workbook in the file.

Review fix verification. All 569 focused test bodies passed, including 8.13 workbook and Pivot filter cases, SQLGlot pivot checks, standards, offline policy and code audit. Pytest reported 28 snapshot teardown errors, all in tests/test_convert_workbook_9.py. The whole-suite phase owns those snapshots. Ruff and git diff --check passed.

### Wording after the [beginner reading](../reports/15-beginner-reader.md)

- Stops 1 to 4. The example follows job_hours.xlsx from the source Database through PivotTable1 to the local .py and .hql. Running the exported Hive writes the rows.
- Stops 5 to 7. Keep the existing Decision names. In the .py, "keep" accepts the proposal. To change the rows, rerun convert_workbook with filters= and overwrite both .py and .hql. For "batch", set the Script tag Decision in that file, for example TEAM = "finance". Ticket 14 still needs to merge before the two team writes can be checked.
- Stops 8 and 9. A refusal names the PivotTable the calculation reads in Excel and the valid choices. The Workbook check explains that it uses the saved workbook before sources=, filters= or edits to the .py. The 8.13 messages stay the same.
- Checked the printed filter example on job_hours.xlsx, keeping and overwriting the .py, the preview for every team, rename= and sources=. Checked the shared PivotTable refusal for "fold" and "batch" and the difference report. All 280 focused test bodies passed, including the gallery, standards, offline policy and code audit. The 28 snapshot teardown errors were confined to test_convert_workbook_9.py and await the whole-suite phase. Ruff and git diff --check passed.
- Coordinator verification. Chrome opened, edited and saved ten workbooks in ticket 21's browser test. All ten converted in fresh Projects. All 14 finals imported and exported again byte for byte, and each preview matched the workbook's Hive on the Example database.

- Whole suites. Both runs exited 0 with 11,848 passed and 3 skipped each. The new Hive and messages in the workbook tests now match both snapshots.
- Refreshed `tests/snapshot/known.txt` on sqlglot 30.23.0 with `SNAPSHOT_WRITE=1`.
- Refreshed `tests/snapshot/known-30.34.0.txt` on sqlglot 30.34.0 with `SNAPSHOT_WRITE=1`.
- Integration. The coordinator will check two writes with different TEAM answers after ticket 14 supplies the Script tag Decisions. Each write must replace only that team's Partition.

- Integration with 14. Converted job_hours.xlsx with the team filter set to "batch".
  Before 14, the Script tag stopped conversion. Now convert and check() name TEAM.
  The two writes captured for "data" and "finance" each used their own team in both
  PARTITION and WHERE. The exported Hive matched each send.

## Answer

`onboarding.convert_workbook` reads a Formula workbook once. For each final it writes
the Saved table's editable `.py`, exported `.hql`, original Hive and Lineage drawing
under the Project's DEV Database. It leaves the workbook and warehouse unchanged.
It keeps existing sources. For a missing source it reads the columns with
DESCRIBE when given `query=` or uses the workbook's cells offline.

Decision lines show the proposed name, sources and Pivot filters. Use `"keep"` to
accept each proposal or convert again with `rename=`, `sources=` or `filters=`.
As with `convert`, one check covers all finals before saving. Use `OVERWRITE` to
keep or replace each file. The Project archives replaced files in `admin/removed/`
and records changes in the log and Lineage state.

The Project action lives in `onboarding/`. Both shells share the reader, formulas,
Power Query, PivotTables and Pivot filters until ticket 28 removes the 8.13 shell
and moves the shared modules. The batch test checks that the Partition and filter
use the same TEAM tag. The coordinator will verify the two team writes when
ticket 14 adds Script tag Decisions at integration.

Both whole suites passed with SNAPSHOT_WRITE=1, refreshing known.txt on sqlglot
30.23.0 and known-30.34.0.txt on 30.34.0.
