# Convert writes tables' files

Type: task
Status: resolved
Blocked by: 06, 10
Size: L

## Question

The Conversion moved into `onboarding/`, ending in each table's `.py` and `.hql`.

## Settled

Planning 07 Q3, Q8; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `converting.py` moved into `onboarding/` unchanged in what it reads; `onboarding.convert(...)` writes each table's file (B1) and `.hql`.
- It stops before it writes over a file, with 8.12's per-file `OVERWRITE`, archiving what it writes over to `admin/removed/`.
- No batches, `finished/`, batch index or `run_values.json`.

## Files

- `sqlglot_composer/onboarding/` (convert)
- `sqlglot_composer/converting.py` (moved)
- tests

## Comments

- Coordinator: The Project-facing conversion moves to onboarding/. Keep one shared Hive reader while the 8.13 shell still needs it (map Notes). Complete the physical move of any remaining shared reader modules when deleting that shell in 28. No copies, imports into onboarding from the daily path, or registry exemptions. Files include tools/toolbox_registry.py, project_9.py and tables_9.py as needed to share helpers. Reuse 10 for conflicts, archiving and log/Lineage. Include the table drawing (planning 10 Q1) and keep the original Hive with the table for 16. Tickets 14 and 15 will use this path for Decisions and Formula workbooks.
- Tests (13). Proposed `onboarding.convert(name, hive=None, *, file=None, files=None, query=None, database="default", overwrite=None, ...)` from the Project or admin/. Keep 8.13's Dev names (`<table>_<database>`, `name` for one script's Final query). Read existing sources without a connection or add them from DESCRIBE. A Saved table's logic should run and its .hql should match export(). Record each changed table in the log and Lineage state.
- For 16, keep `<table>.original.hql` beside the table so large or quoted Hive stays out of editable Python. For a script with several statements keep each table's own write statements in order, with the original names and semicolon separators. The Final query gets its own original. For 21, write `<table>.drawing.json` as Lineage does. Include both files in the per-file OVERWRITE choices and archive both with the table on remove() (story 19). Leave promotion alone.
- Red evidence. All 9 tests in `tests/test_convert_9.py` reached the public call on a started Project and failed with AttributeError because onboarding has no convert yet. Ruff passed. Tests cover text, file, files, conflicts with no partial writes, keep, archiving and rollback when the Lineage CSV is unreadable. Use 10's transaction around writes, logging and Lineage recording.
- Coordinator (implementation phase). Files also include sqlglot_composer/project.py for sharing the Hive input, column and write helpers with 8.13. TRUNCATE affects the generated write only. No warehouse changes during conversion.
- Coordinator (implementation phase). Files also include sqlglot_composer/lineage/graph.py to draw a CREATE with no SELECT as its output alone. No rows enter that step.
- Implementation (13). onboarding.convert reads text, file= or files=, using Project settings, rename= and staging=. Shared script and schema helpers stay in project.py until 28, and the shared Hive reader in converting.py now supplies the same statement order, repeated-write handling, settings, names and logic to both shells. No new dynamic import or exec. Source files come from add_table's DESCRIBE path. Convert never sends a warehouse write. Dev storage uses DEV's location_root even when the original gives a LOCATION.
- All choices are checked before writing. A single removal archive and put_back_if_refused cover the files, log and Lineage state. The Saved table's first file uses inferred columns. Project.table imports it for the preview, then convert fills in the preview's types, Key and marked opt-outs before exporting with SavedTable.export's Hive writer. A kept .py supplies the export as edited. A CREATE alone has a single create_table step and an output with no incoming arrow. remove() archives the original and drawing too.
- Extra regressions. A group after a join exposed a newline typo when finishing the inferred columns. A CREATE without rows failed in the drawing's FROM handling. Table names write and rows hid the Saved table behind a function and now stop before DESCRIBE with a rename example. Also covered SET with a partitioned INSERT, external Dev storage, TRUNCATE with stacked INSERTs and a kept edited Python file.
- Verification. All 16 tests/test_convert_9.py bodies pass. The 16 teardown errors are new Hive or messages unknown to the snapshot, to be written at the whole-suite phase. Standards, offline policy, code audit, dead-code and Toolbox checks passed. Ruff and diff checks passed. The coordinator runs the broader tests separately.
- Handoff. 14 can extend _check_conversion_statements, _ConversionTable.write_python and the file's Decision lines for unreadable statements, tags and unnamed columns. Unsupported statements and tags currently stop. 15 can supply its scripts and sources via _conversion_scripts and _add_conversion_sources. 16 has <table>.original.hql with the original CREATE and write statements, including replaced writes, in order. 28 should finish the shared reader move after removing 8.13.
- Coordinator scope for the review fix. Files include lineage/project_lineage.py, lineage/effective_logic.py, the Decision reader in project_9.py and the optional Session settings lookup in running.py.
- Spec 1 fixed. Preview, exported Hive, the table drawing, Project lineage and Lineage state use the existing SavedTable._logic. A column named logic still wins for public access, pending the user's decision on 05. Reproduced the AttributeErrors on preview and export. Both the converted and existing table tests now pass, including the column in Lineage state.
- Spec 2 fixed. The original Final query now carries each folded Staging table in WITH under its original source names. The 8.13 notebook and table files use one original_hive helper. The regression used to read a dropped table.
- Spec 3 fixed. With a table named made, the UNION ALL write calls its Derived table made_rows, leaving INSERT_OVERWRITE's target as the Saved table. Reproduced the refusal on a Derived table and checked the exported target.
- Spec 4 fixed. Conversion reports open Decisions even with every file kept. A History table with no proposed write now identifies WRITE in convert and check(). An answered line clears with write_decision. Kept files stay byte for byte as they were.
- Standards 1 fixed. A table file describes when its Scheduled run and its write(execute) send SET. The notebook still names project.run_tables. Logic.session_settings gives None when absent so hive(), write() and export skip these lines without raising and swallowing a refusal.
- Standards 2 fixed. In a table file, converted() and preview() that return a whole Unchecked statement name UncheckedStatement. The CREATE still imports Statement.
- Standards 3 fixed. Missing KIND, WRITE and column types use None marked with # Decision: and the Project still reads the old TODO: marker. COLUMN_1_TYPE and its peers feed the columns, using string until answered so the file imports. Both convert and check() name a guess and the column it applies to.
- Standards 4 fixed. Renamed the mutating helpers _prepare_own_reference and add_source_import.
- Standards 5 fixed. writes_to is used for the three other identical filters. SET and TRUNCATE use one _earlier_in_script lookup.
- Standards 6 fixed. The conversion refusals identify the actual issue and the remedy, including where to put a missing location and which Script tag to replace in a copy. Answering Script tags in a file remains for 14.
- Standards judgment accepted. SAVED_FUNCTIONS supplies the reserved names to the converter and file checks. The write's local Derived table takes a different name only when needed.
- Review verification. All 25 test_convert_9.py cases passed their assertions. Their 25 snapshot teardown errors for new Hive and messages await the whole-suite phase. No other failure in that run, including test_table_methods, test_project_9, test_lineage_on_9, test_admin_9, test_converting, the folded Final query test, standards, dead code, offline policy and code audit. Ruff and git -c core.fsmonitor=false diff --check passed. No snapshots changed.
- Wording (13). [Beginner reader's report](../reports/13-beginner-reader.md). Stops 1 to 4 and 6. convert now leads with local files and the warehouse staying unchanged. It explains DEV, database=, a SELECT alone, an INSERT, a Staging table folded into WITH and what goes in .original.hql. It names the drawing file for admin/builder.html and how to see the drawing through table.lineage(). A generated write() no longer assumes the input had an INSERT.
- Stops 5 and 7. The overwrite refusal explains that a replacement .hql comes from the .py you kept and .original.hql from the script. A guessed type shows "bigint" as an example. With open Decisions, convert prints how to check after saving and the export call for each affected table in a fresh workbench session.
- Stop 8. Converted History tables waiting on WRITE list the four existing decisions.TableWrite values. WRITE records the choice and leaves write() unchanged. The user still decides what ticket 08's Saved table Template should say about WRITE. No Template or write behaviour changed.
- Stop 9. The shared helpers keep the 8.13 messages and give 9 its own wording for missing or duplicate files, Staging tables, renames and the order of writes. All 26 test_convert_9.py cases passed their assertions with snapshot teardown errors pending the whole-suite phase. Six related 8.13 tests and the example gallery comparison passed. No gallery regeneration or snapshot edits.
- Whole-suite fix (13). Running `test_the_building_block_template_filled_in_is_a_derived_table` then `test_the_prod_table_built_on_building_blocks_writes_the_dev_tables_hive` on one worker reproduced the missing `reads` argument. The Template test left its Project on `sys.path` and its `building_blocks.minutes_per_job` in `sys.modules`. Removing just that module let Promotion import its own zero-argument function. The Template fixture now uses `project_on_the_path` to restore both after each test. The same pair and all 45 tests in the two files passed with `-n 0`.
- Whole suite (13). Both runs passed with exit code 0 and `SNAPSHOT_WRITE=1`. The sqlglot 30.23.0 run refreshed `tests/snapshot/known.txt` and the 30.34.0 run refreshed `tests/snapshot/known-30.34.0.txt` with the new Hive and messages.

## Answer

`onboarding.convert` reads Hive text, one script or several scripts. For each Saved table
it writes editable Python, the exported `.hql`, the original statements in `.original.hql`
and the Lineage drawing in `.drawing.json`. The warehouse stays unchanged. The Project
needs no batch, batch index, `finished/` folder or `run_values.json`.

Conversion checks every file before writing. Use `OVERWRITE` to keep or replace each
existing file. If you keep the Python and replace the export, the new Hive reflects your
edits. Replaced files go to `admin/removed/`. Conversion records changes in the Project
log and Lineage state and restores the files and records if a write fails.

The Project action lives in `onboarding/`. Both shells share one Hive reader in
`converting.py` until ticket 28 removes the 8.13 shell and moves the reader.

The Template fixture now restores the import path and imported modules after each test.
It had left `building_blocks.minutes_per_job` loaded, so a later Promotion test called
the wrong Project's function.
