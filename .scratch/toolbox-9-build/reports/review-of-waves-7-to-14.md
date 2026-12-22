# The review of waves 7 to 14 (2026-12-22)

Another agent built tickets 09, 10, 13 to 17, 21 to 25 and 34 while the maintainer was away.
Six reviewers read those commits by area, and a second reader tried to disprove each finding by
running the code. The verdict: keep the code, and fix what is confirmed before building on it.
Tickets 35 to 41 hold the fixes, each naming its findings by the ids here. A finding marked
"leave" is recorded and not built.

## Area: onboarding

Worth keeping. onboarding/ is small, one file per action. All paths are checked before any write, replaced files are archived, and generated .hql matched export() in my runs. The tests assert behaviour, and I found none weakened. I didn't get a full result for the five onboarding test files: the run outlasted my 120s limit, so rely on the suite for that.

Three things to settle before 26-33:
- An unanswered Script tag inside quotes is valid Hive, so a write or Scheduled run sends it and can empty the table.
- Rollback restores whole folders. It erases the log of statements already sent, and lines another process appended to admin/log.csv or a run_log.csv.
- Workbook Decision lines accept an answer that changes nothing, and check() then goes quiet.

The structural debt is known: onboarding/ isn't standalone. conversion.py, comparison.py and workbook.py call about 18 functions in project.py plus workflows.py and decisions.py, all of which ticket 28 deletes. The Hive and workbook readers were left at the top level by coordinator decision. Move those shared helpers in a behaviour-free step first; otherwise 28 mixes a move with a 13,000-line deletion.

### ONB-1 high data-safety (now)
File: sqlglot_composer/tables_9.py (script_tag_answers); sqlglot_composer/onboarding/conversion.py (_script_tag_lines)

Claim: A converted table with an unanswered Script tag inside quotes can be written. The literal tag text goes to Hive as a valid string, so the WHERE matches nothing and INSERT OVERWRITE replaces the table's rows with none. With the tag in PARTITION(...), it would write a Partition named after the tag.

Evidence: Converted SELECT job_id, minutes FROM ops.job_events WHERE dt = '<PARM="DAY"/>' and left DAY = None. table.write(execute) sent INSERT OVERWRITE TABLE mart_dev.slow ... WHERE job_events.dt = '<PARM="DAY"/>'. In a Scheduled run, project.build_run(...) then built.run(...) sent the same Hive and reported 'worked'. An INSERT with PARTITION(dt='<PARM="DAY"/>') exported that Partition value. script_tag_answers turns None back into the tag text. Only a missing COLUMNS is guarded, by check_columns. An open REVIEWED line did not stop write() either, and an open COLUMN_n_TYPE leaves create() using string. By reading, 8.x's run_tables has no such guard either, so this may be inherited.

Fix: Refuse in create()/write() and in SavedTable._writes/build_run while a Script tag Decision is None, naming the line, as check_columns does for COLUMNS. Keep hive(), preview() and export() able to show the tag. Decide whether open REVIEWED and COLUMN_n_TYPE lines should stop create() and write() too. Test both seams with a quoted tag.

Verifier: confirmed (now): Reproduced. With DAY = None, table.write(execute) sent INSERT OVERWRITE TABLE mart_dev.slow ... WHERE job_events.dt = '<PARM="DAY"/>'. In a real scheduled_runs/weekly folder, build_run then built.run sent the same Hive and printed 'worked'. PARTITION(dt='<PARM="DAY"/>') is exported as that Partition value. An unquoted tag is also sent, but as a backticked column name, which Hive should reject, so only quoted tags fail silently. script_tag_answers turns None into the tag text, and only check_columns (a missing COLUMNS) guards the write. project.check() does name the open line, but nothing makes the user run it. 8.x's generated TAGS also holds the tag text until answered, and I saw no guard in run_tables, so the gap is probably inherited (read, not run). Fix the quoted-tag case now. Refusing on open REVIEWED or COLUMN_n_TYPE lines is a separate choice for the maintainer.

### ONB-2 high data-safety (now)
File: sqlglot_composer/onboarding/adding.py, conversion.py (put_back_if_refused); sqlglot_composer/project_files.py:262-319

Claim: When add_table or convert fails, rollback restores every file under admin/, tables/, scheduled_runs/ and building_blocks/ from a snapshot taken before the warehouse calls. It erases the log lines of statements that were really sent (against B11/B14) and anything another process or the user saved meanwhile, including a Scheduled run's run_log.csv.

Evidence: Ran add_table("ops.none", q), where q appended a line to scheduled_runs/daily/run_log.csv and to admin/log.csv, then raised. Afterwards run_log.csv was back to its old content, and admin/log.csv held neither the other process's line nor the DESCRIBE just sent. A convert that failed on a missing second source also left no sent lines. FilesBefore.put_back rewrites or unlinks every differing path in PROJECT_PARTS.

Fix: Do the warehouse reads before opening the transaction, and roll back only the paths this action writes (choices, new sources, archive folder, lineage_state.csv). Never restore admin/log.csv or scheduled_runs/: append a 'failed, files put back' action line. Test that sent lines and another process's lines survive a refusal.

Verifier: confirmed (now): Reproduced. During add_table's query, admin/log.csv held the DESCRIBE line. After the failure that line, another process's log line and another process's run_log.csv line were all gone. A convert that failed on a missing second source had sent DESCRIBE, SHOW PARTITIONS and DESCRIBE, and log.csv kept none of them. FilesBefore.put_back rewrites every changed file in PROJECT_PARTS and unlinks every new one, so a file saved there meanwhile would be deleted too. Losing sent lines happens on every refused call that reached the warehouse, which breaks B11. Losing someone else's file needs a concurrent write, so it is rarer. put_back_if_refused is 8.11's helper; the new harm is running it around warehouse calls with the one log inside it.

### ONB-3 medium spec (now)
File: sqlglot_composer/onboarding/workbook.py (_workbook_decisions, _proposal_line)

Claim: NAME, SOURCE_n and PIVOT_FILTER_n look like Decisions but only record acceptance. Writing a listed choice such as "fold" changes nothing, yet closes the Decision, so check() reports no problem while the rows are still filtered. The map says a Workflow is 'answered by editing a Decision line'.

Evidence: Converted 05_pivot_slicer_two_pivots.xlsx, set PIVOT_FILTER_1 = "fold" in pivot.py and exported. pivot.hql was byte-identical and project.check() had no line for the file. The comment does say 'Editing this line leaves the rows unchanged', but the same line lists "keep", "fold", "batch" or "tables". To apply a choice the user must rerun with filters= and overwrite the .py, which archives the answers and edits already in it.

Fix: Either make the line drive the logic, or stop presenting it as a Decision: print these as notes with the exact rerun call. At the least, have check() report any value other than "keep" that differs from what was converted. Settle this before 29-31 document it.

Verifier: partly (now): The behaviour is real. Setting PIVOT_FILTER_1, NAME and SOURCE_1 to "fold" and exporting left pivot.hql identical, and check() no longer listed any line for pivot.py, even for the nonsense NAME = "fold". But it is a recorded design, not an oversight: ticket 15's Comments say "keep" accepts and a change needs a rerun with filters=, and both the docstring and the line itself say 'Editing this line leaves the rows unchanged'. The true defect is smaller: check() treats any non-None value as answered, so a wrong answer is silently accepted. Having check() report a value that differs from what was converted is enough. Making the line drive the logic is a design question for the maintainer. Settle it before the docs in 29-31.

### ONB-4 medium bug (now)
File: sqlglot_composer/onboarding/files.py (table_path); adding.py

Claim: add_table keeps the capitals the user typed, while convert lowercases the names it reads. On Windows the existing file is then found but can't be imported, and the user gets a bare ModuleNotFoundError.

Evidence: add_table("OPS.Job_Events", query) wrote tables/OPS/Job_Events.py. convert("slow", "SELECT job_id FROM ops.job_events", query=query) then raised ModuleNotFoundError: No module named 'tables.ops', with no refusal or fix. convert("Slow", ...) also writes tables/mart_dev/Slow.py. On a case-sensitive disk the same calls should give two files for one Hive table (not run there).

Fix: Lowercase the name in table_path's callers before building paths, as Hive reads it, or refuse capitals as convert_workbook's rename= already does. Test add_table with capitals followed by convert.

Verifier: confirmed (now): Reproduced on Windows. add_table("OPS.Job_Events", query) wrote tables/OPS/Job_Events.py, then convert("slow", "SELECT job_id FROM ops.job_events", query=query) raised a bare ModuleNotFoundError: No module named 'tables.ops'. convert("Slow", ...) wrote tables/mart_dev/Slow.py. table_path does not lowercase or refuse capitals, while convert_workbook's rename= refuses them. No data is lost, but the user gets no usable message. The case-sensitive disk result was not run.

### ONB-5 medium data-safety (now)
File: sqlglot_composer/onboarding/conversion.py (_table_paths, save_conversion)

Claim: Converting a table again replaces its logic and .original.hql but leaves the old .compare.md in place, so an earlier 'passed' report sits beside new logic it never checked. The user reads that report when deciding whether to promote.

Evidence: Converted slow with run_id = 102, put a placeholder slow.compare.md beside it, then converted again with run_id = 103 and overwrote all four files. The four were archived and slow.compare.md was unchanged. _table_paths lists only .py, .hql, .original.hql and .drawing.json, while SavedTable.remove() also covers .compare.md and .hivevars. By reading, write_compare_md drops old results only after a new logged write, so results for other Partitions would survive the next compare too.

Fix: When .py or .original.hql is overwritten, archive .compare.md (and .hivevars) in the same folder and say so. Keep one list of a table's companion files for convert and remove().

Verifier: confirmed (now): Reproduced with a placeholder report. Converting slow again with all four files answered "overwrite" archived those four and left slow.compare.md untouched. _table_paths lists four files, while SavedTable.remove() also moves .hivevars and .compare.md. write_compare_md drops old results only when the last logged write differs from the report's marker, so with no new write the old results also survive the next compare (read, not run). It is misleading rather than data loss: nothing I read acts on the report automatically, and the stored rows are still the old logic's until the next write. The fix is small.

### ONB-6 medium structure (now)
File: sqlglot_composer/onboarding/conversion.py, comparison.py, workbook.py

Claim: onboarding/ depends on the three modules ticket 28 deletes, so 28 can't start as a deletion. The shared conversion and compare code still lives in project.py behind for_batch flags.

Evidence: Reading the calls: conversion.py uses 11 project names (fold_staging_tables, conversion_plan, conversion_columns, target_columns, proposed_keys_of_write, dev_database, hive_given, scripts_given, scripts_beside_the_notebook, MOST_OPT_OUTS and more), workflows.location_root, and decisions.TableKind, TableWrite and location_under. comparison.py uses 7 more, among them compare_table_rows, write_compare_md and answered_tags. converting.py and pivot_filters.py import decisions; pivot_filters.py and workbook_conversion.py import workflows.batch_record. for_batch appears on 14 lines of project.py, 8 of workbook_conversion.py and 5 of workbook_check.py. comparison._query_from_decisions rewrites 'project.compare_batch(...)' inside an error's text to hide the old shell.

Fix: Before 28, make one move-only commit. Put the plan, column and script helpers in onboarding/, the compare helpers in onboarding/comparison.py, and TableKind, TableWrite, PivotFilterAnswer, location_under and the Database settings reader in a small module both shells import. 28 then deletes the old callers, for_batch and the text replacement.

Verifier: partly (ticket-28): The dependency is real: conversion.py uses 10 project names in code (not 11; check, table and write_decision are only in docstrings or messages), plus workflows.location_root and three decisions names. comparison.py uses 7 more and rewrites 'project.compare_batch(...)' in an error's text. The for_batch counts of 14, 8 and 5 lines are right. So 28 is a move and then a deletion. But the proposed fix can't be done now as written: tools/toolbox_registry.py's imports_outside reports any file outside onboarding/ that imports it, a test holds that rule, and project.py still needs these helpers until its 8.x callers go. Ticket 28's Comments already plan these moves for when the callers go. Only the shared types (TableKind, TableWrite, PivotFilterAnswer, location_under, the Database settings reader) could move earlier, to a neutral module. Make it 28's first step.

### ONB-7 low spec (ticket-28)
File: sqlglot_composer/converting.py, workbook_*.py, pivot_filters.py

Claim: The first 'Done when' of tickets 13 and 15 is not met as written: the Hive reader and the workbook reader, formulas, Power Query and pivot modules were not moved into onboarding/. The tickets are marked resolved.

Evidence: onboarding/ holds __init__, adding, comparison, conversion, files and workbook only; every reader is still at the folder's top. The Comments record a coordinator decision to finish the move in 28, and 28's Comments repeat it, but 28's own 'Done when' doesn't list it.

Fix: Add the move to ticket 28's 'Done when' so it is checked. Keep workbook_reader.py loadable alone for copilot/workbook_text.py.

Verifier: confirmed (ticket-28): Read directly. Ticket 13's first Done when says converting.py moved into onboarding/, and 15's says the workbook reader, formulas, Power Query and pivot modules moved. All are still at the top of sqlglot_composer/, and onboarding/ holds only __init__, adding, comparison, conversion, files and workbook. The coordinator's Comments in 13 and 15 deliberately defer the move to 28 while 8.x needs one shared reader, and 28's Comments repeat it, but 28's Done when omits it. This is a tracking gap, not a code fault: add the line to 28's Done when.

### ONB-8 low bug (now)
File: sqlglot_composer/onboarding/conversion.py (_ConversionTable.save)

Claim: convert's .hql is meant to match export(), but convert drops the Hivevar values. If a kept .py answers a Script tag with hivevar(...), the new .hql needs a value that no .hivevars file holds.

Evidence: Answered DAY = hivevar("DAY", default="2026-01-01"), then converted again keeping .py and overwriting .hql. No slow.hivevars was written; table.export() then wrote one. The code reads export, _, _ = tables_9.exported_hive(table), discarding hivevar_values.

Fix: Share one 'write the export files' function between SavedTable.export and convert, including write_hivevars_file.

Verifier: confirmed (now): Reproduced. With DAY = hivevar("DAY", default="2026-01-01") in a kept .py, converting again wrote slow.hql holding '${hivevar:DAY}' and no slow.hivevars; table.export() then wrote slow.hivevars. _ConversionTable.save discards the Hivevar values from exported_hive. It needs a kept .py with a hivevar answer, and running export() repairs it, so low severity is right. It fits in the same change as ONB-5.

### ONB-9 low bug (now)
File: sqlglot_composer/project.py (scripts_given), used by onboarding.convert(files=...)

Claim: A .hql file saved with a byte-order mark, as some Windows editors do, is refused through files= with a parser error that doesn't name the cause. By reading, file= handles it. This looks older than Toolbox 9.

Evidence: files=["a.hql"] on a one-line SELECT saved as utf-8-sig was refused with 'sqlglot can't read it: Invalid expression / Unexpected token. Line 1, Col: 19'. scripts_given reads with utf-8; hive_given reads with utf-8-sig and has a comment saying why.

Fix: Read with utf-8-sig in scripts_given too, when it moves for ONB-6.

Verifier: confirmed (now): Reproduced. The same SELECT saved as utf-8-sig was refused through files=["a.hql"] with 'sqlglot can't read it: Invalid expression / Unexpected token. Line 1, Col: 19', and converted through file="a.hql". scripts_given reads utf-8, hive_given reads utf-8-sig. It is older than Toolbox 9: _scripts_given at 3b9ee3bc has the same read. The fix is one word and need not wait for the ONB-6 move.

## Area: columns-and-runs

Keep it, but do not use it on real tables or build on it until F1 to F7 are fixed. The design of the column change is sound: preview, then edits, then ALTERs, then backfill, with progress saved at each step. It sends no DROP. It asks DESCRIBE after a lost ALTER reply, checks each requested day before editing, and refuses appends. The tests check real effects; I found none weakened in the files I compared.

The weakness is that it has no way out. Once run() has edited files, any later edit to a table on the path, or a refused ALTER, leaves the change stuck and blocks every other column change. Removing a column hits this at once on ORC, the default format. The backfill also trusts that every past day can be rebuilt, and overwrites History Partitions when it can't.

The Scheduled run loop is in good shape, with one silent regression: a Run value at the top level of a table's file freezes at import (F2).

For ticket 28, project_9 is a facade over the 13,015-line project.py, so deleting that file is really an extraction.

I ran experiments on copies of the test Project with the Example database. I did not see test_change_column_9.py finish: it hit my time limit after 11 passes. Hive's ORC refusal comes from public reports, not a live warehouse.

### F1 high bug (now)
File: sqlglot_composer/column_changes.py

Claim: Taking a column out cannot work on ORC, the Toolbox's default format. Hive 3 refuses REPLACE COLUMNS with fewer columns on an ORC table while schema evolution is on (its default). By then every table's file is already edited, and every retry sends the same refused ALTER.

Evidence: core/tables.py:989 and 1018 default stored_as to ORC. tables_9.column_alter always writes REPLACE COLUMNS. Public reports for Hive 3.1.2 and 3.1.3000 (trinodb/trino issue 20807 and others) give 'Replacing columns cannot drop columns for table ... SerDe may be incompatible'. I simulated that error on execute: both attempts raised it, run_history.py had already lost run_id, and check() kept saying 'repeat the two cells'. The preview says only 'For ORC or Parquet, check how your warehouse reads the columns'. The tests' fake execute accepts the ALTER, so nothing catches this. Not tried on a live warehouse.

Fix: Decide this with the user first, on a scratch ORC table in their warehouse. Either send SET hive.exec.schema.evolution=false before the ALTER, if that proves safe there, or refuse remove=True on ORC before any edit and offer to stop filling the column. Add a test whose execute refuses as Hive does.

Verifier: confirmed (now): Hive 3.1.3's DDLTask source throws REPLACE_CANNOT_DROP_COLUMNS when the SerDe is ORC, schema evolution is enabled and the new list is shorter. It never checks whether the table is external, and I recall the setting being on by default. trino issue 20807 shows the same error on 3.1.3000, but for a managed ORC table. core/tables.py defaults stored_as to ORC, and column_alter always sends the shorter REPLACE COLUMNS. With an execute that raises this error, both attempts failed, the files were already edited, and check() said to repeat the two cells. Not tried on a live warehouse. A warehouse with schema evolution off would accept it. Hive also refuses a partitioned Parquet table without CASCADE, but the Toolbox sends CASCADE there.

### F2 high bug (now)
File: sqlglot_composer/scheduled_runs.py

Claim: A Run value or today() at the top level of a table's file is worked out once, at import. A catch-up loop then writes the same day for every Run day, reports each day ok, and leaves the asked-for days unwritten. In 8.13 the logic cell ran again for each build, so an upgraded Project can go wrong silently.

Evidence: I put DAY = run_value(today) in run_history.py and used DAY in write(). project.build_run under as_of 2026-09-23, then 2026-09-24, sent WHERE job_runs.dt = '2026-09-25' both times. _logic_for_run uses project.table(), which returns the cached module. In 8.13, load() calls project.run_logic (project.py:11824), which runs the cell afresh. upgrade_tables.notebook_logic copies such lines as they are. The column change does re-import for each day (Progress.refresh_tables), so the same file backfills correctly but loops wrongly. Ticket 09's Comments (Spec 1) noted the import-time value but left only Script tags to ticket 14.

Fix: Have build_run import the Project's tables afresh for each build under the Run day, as refresh_tables does. If object identity with the notebook's imports makes that hard, refuse a top-level run_value or today() in a table's file and have to_9 mark it. Test two Run days with a top-level value.

Verifier: confirmed (now): Reproduced: with DAY = run_value(today) at the top level, build_run under as_of 2026-09-23 and then 2026-09-24 sent WHERE dt = '2026-09-25' both times. The same value inside write() gave the right day each time. _logic_for_run uses project.table(), a cached import, while 8.13's load() runs the logic cell again on each call. notebook_logic carries the cell's text over unchanged. Script tag Decisions are safe, because script_tag_function keeps the function. Ticket 09's Comments and Answer record that a module-level call runs at import, but nothing refuses it or warns, so the wrong day is written silently.

### F3 high bug (now)
File: sqlglot_composer/column_changes.py

Claim: If a backfill day fails because the table's SQL is wrong, fixing the SQL blocks the change for good. Any edit to a table on the path, or to an unchanged table it reads, does the same. The refusal says to preview again, and previewing gives the same refusal. No action cancels a change, and no other column change can start.

Evidence: I failed one INSERT, then appended a comment line to run_history.py. change_column refused twice with 'mart.run_history's file changed ... preview the change again'. check() still said to repeat the two cells, and a change to another column refused with 'A change to status still waits'. SavedTable.change() on a table in the path caused the same block. _snapshot (called from ColumnChange.__init__) compares every file with edited_digest or input_digests. The only way out is deleting admin/change_column/pending.json by hand.

Fix: On resume, accept an edited file if load_table and checked_logic still pass: show the difference, store the new digest, and clear 'written' for that table and its readers. Add a cancel action that lists which ALTERs were sent, restores files whose ALTER was not sent, archives pending.json and logs it.

Verifier: partly (now): Reproduced: after a failed day, any edit to a table on the path is refused on every try, with advice to preview again that can't help. A change to another column is refused, and SavedTable.change() on a path table causes the same block. By reading, input_digests does the same for unchanged tables it reads. 'For good' is overstated: putting the file's old text back let the change resume and finish. That doesn't help when the SQL itself caused the failure, and the message never says it. Then the only way out is editing or deleting pending.json by hand. There is no cancel action.

### F4 high data-safety (now)
File: sqlglot_composer/schedule/backfill.py

Claim: The backfill overwrites past History Partitions without checking that those days can still be rebuilt. If the source no longer holds a day, a write with partition= replaces that Partition with nothing. If the source or a Rebuilt table holds only today's state, each past day's saved rows are replaced with today's.

Evidence: With INSERT_OVERWRITE(run_history, partition={'dt': run_value(today)}) and days=['2020-01-01'], it sent INSERT OVERWRITE ... PARTITION(dt = '2020-01-01') for a SELECT that returns 0 rows on the Example database, then printed 'Finished changing status'. With an unpartitioned source it sent the same SELECT, with no day in it, into 2026-09-23 and then 2026-09-24. Neither printed a warning. History tables often outlive their sources, so these rows may exist nowhere else.

Fix: Before the first edit, refuse or ask for a named confirmation when a History write reads no input limited by the Run day. For each day, check through query that the write's SELECT returns rows before overwriting, and stop that day if it returns none. Say in the preview that existing rows for these days are replaced.

Verifier: confirmed (now): Reproduced both cases. With partition={'dt': run_value(today)} and day 2020-01-01, it sent an INSERT OVERWRITE of that Partition from a SELECT that returns 0 rows on the Example database. With an unpartitioned source, it sent the same SELECT with no day in it into 2026-09-23 and 2026-09-24. No warning was printed. Limits: the user names the days, and the preview says write() runs for each day. The empty overwrite needs a static partition=; a dynamic Partition write that returns no rows replaces nothing. The today's-state case doesn't need an empty source. The loss can't be undone, so at least a warning and an empty-result check belong here before more is built on it.

### F5 medium bug (now)
File: sqlglot_composer/schedule/backfill.py

Claim: After a failed day the loop writes the later days and marks them done, and a retry rewrites only the failed day. A History table that reads earlier days (a rolling window or a Self-read) keeps later days built from the old rows, and the change is reported finished.

Evidence: I made checked_runs read from yesterday to today and failed run_history for 2026-09-23. The first run still wrote checked_runs for 2026-09-24, reading dt >= '2026-09-23' while that day was old. The retry wrote only 2026-09-23 for both tables, then the Rebuilt table. checked_runs for 2026-09-24 was never rewritten, and check() said 'Nothing to do'.

Fix: Stop at the first failed day, or on retry rewrite every later day for tables whose write reads more than the Run day. Stopping is simpler and safer for a one-off backfill. It departs from ticket 34's 'a failed day is logged and the next run', so ask the user.

Verifier: confirmed (now): Reproduced with a two-day window in checked_runs. Day 23 of run_history failed, yet checked_runs for day 24 was written reading dt >= '2026-09-23' while that day was still old. The retry wrote only day 23 for both tables, then all_runs, and check() said 'Nothing to do'. Carrying on after a failed day is what ticket 34 settled, so stopping needs the user's word. Rewriting later days on a retry would keep to the ticket. It only affects a History table that reads days other than its own.

### F6 medium bug (now)
File: sqlglot_composer/column_changes.py

Claim: Taking a column out does not mention other tables that still read it. Their write() breaks after the change, and project.check() reports nothing wrong.

Evidence: I added mart.unused_runs, which reads run_history.run_id, and removed run_id from run_history to all_runs. The run's output never named unused_runs, and check() said 'Nothing to do: 5 tables checked'. unused_runs.hive() then raised AttributeError 'run_history has no column run_id'. path() follows only from_table to to=, and check() imports each table without building its write.

Fix: When removing, find every table outside the path, and every Scheduled run, that reads the column from a changed table. Refuse, or list each one in the preview. Have check() build each Saved table's writes under stand_ins() so a broken write is named.

Verifier: confirmed (now): Reproduced: unused_runs reads run_history.run_id. The run's output never named it, check() said 'Nothing to do: 5 tables checked', and unused_runs.hive() then raised AttributeError for run_id. The preview prints only the tables in path(), which stops at to=. The later failure is loud and loses no data, so this is medium at most.

### F7 medium data-safety (now)
File: sqlglot_composer/column_changes.py

Claim: While the change waits for a Decision, the tables' files already hold the new columns and SELECTs but no ALTER has been sent. A Scheduled run that night builds writes with a column the warehouse lacks, so production runs fail until the user answers.

Evidence: With a GROUP BY in the final table, run() paused with nothing sent. project.table('mart.run_history').write(execute) then sent an INSERT selecting job_runs.status into a table that had no status column. run() calls _install_edits for every file before _ready_tables checks the Decisions. build_run and write() never look at pending.json, and the pause message does not warn of it.

Fix: While waiting, write only the Decision line and the file that needs it. Install the other edits just before the ALTERs, once every Decision is answered. At the least, have build_run and write() refuse a table whose ALTER is pending, naming the change.

Verifier: confirmed (now): Reproduced: run() paused for the Decision with nothing sent, but run_history.py already selected status. Both table.write() and a Scheduled run's build_run then sent an INSERT with job_runs.status, a column the warehouse table lacks. run() calls _install_edits before _ready_tables checks the Decisions, and only column_changes.py reads pending.json. Hive should refuse the extra column, so the result is failed production runs rather than bad rows. The pause can last as long as the user takes to answer.

### F8 medium spec (now)
File: sqlglot_composer/tables_9.py

Claim: SavedTable.change() breaks B14 when it stops halfway. If the second of two ALTERs fails, the first is already in the warehouse, the file is not edited, no action is logged, and check() finds nothing. Running it again sends ADD COLUMNS for a column that already exists.

Evidence: I ran change(execute, add_columns={'x': 'int'}, rename={'job_id': 'job'}) with the rename failing. The ADD COLUMNS was sent, the file had no x, and check() printed 'Nothing to do: 4 tables checked'. change() writes the file and calls _log_action only after every step has been sent. B14 says a half-done change is the first thing check() names.

Fix: Use the column change's saved steps and DESCRIBE check for change() too, one ALTER at a time, so both share one resume path. If that is too large now, edit the file and log after each ALTER, and refuse while a column change is pending.

Verifier: confirmed (now): Reproduced: with add_columns and rename together and the rename failing, ADD COLUMNS was sent, the file had no x, and check() said 'Nothing to do'. change() edits the file and logs the action only after every step returns. The send itself is logged through logged_sends, so log.csv does hold the ALTER, but no action line or half-done record. A repeat sends ADD COLUMNS again, because the file still lacks x. This breaks B14's half-done rule. The method came from ticket 12, not 34. A call with one change has a smaller gap: only a lost reply or a failed file write.

### F9 medium bug (now)
File: sqlglot_composer/column_changes.py

Claim: On Linux or macOS, run() leaves each edited table file readable only by the person who ran it. A scheduler using another account then can't import the tables.

Evidence: _replace_text (line 171) writes to tempfile.NamedTemporaryFile and renames it over the table's file. Python creates that file with mode 0600, and the rename keeps it. The Scheduled run Template itself mentions 'the scheduler's account'. This is the only use of NamedTemporaryFile in the package. Read, not run: this computer is Windows.

Fix: Copy the old file's mode to the temporary file with shutil.copymode before the rename, and give pending.json a normal mode.

Verifier: confirmed (now): By reading only, as this is Windows: _replace_text writes through tempfile.NamedTemporaryFile and renames it over the table's file, with no chmod or copymode. Python creates that file with mode 0600 on Linux and macOS, and the rename keeps it. It is the only such use in the package. It matters only where the scheduler reads the same files under another account; a fresh git checkout would not carry the mode. The fix is one line.

### F10 medium structure (now)
File: sqlglot_composer/project_9.py

Claim: Ticket 28 cannot simply delete project.py, workflows.py and decisions.py. The new shell runs on them, and so does core/. The ticket is sized M, but the work is moving shared code out of 17,825 lines.

Evidence: project_9 calls project.build_run_in, upgrade_in, write_reference_sheet, run_for_each_name, write_building_block, write_scheduled_run_notebook, check_no_block_imports and ADMIN_NOTEBOOKS, and takes read_database_settings from workflows. tables_9 imports writes_of, _column_constants and table_name_from_file from project, and location_under from decisions. scheduled_runs imports load, writes_of and logic_functions_marked. lineage/effective_logic.py and project_lineage.py import project, and core/tables.py:30 imports decisions. Import cycles add to it: column_changes with project_9, and schedule/backfill with column_changes (hidden behind TYPE_CHECKING).

Fix: Before ticket 26, add a ticket that only moves code: the shared helpers into small modules (table files, Project report, database settings, writes_of), with project.py importing them back. Move the Progress, TableChange and Request classes into their own module so backfill no longer depends on column_changes. Ticket 28 is then a deletion.

Verifier: partly (ticket-28): The dependencies are real: project_9 calls many helpers in project and read_database_settings in workflows, tables_9 imports from decisions and project, scheduled_runs and the lineage modules import from project, and core/tables.py line 30 imports decisions. The three files hold 17,825 lines, and column_changes and backfill depend on each other behind TYPE_CHECKING. Overstated: ticket 28's Comments already name several moves (the Hive reader, workbook modules and comparison helpers), though not these. I saw nothing that makes 26 or 27 wait for it. Do the moves as a first, move-only step or ticket just before 28, and resize 28 from M.

### F11 low wording (now)
File: sqlglot_composer/schedule/logs.py

Claim: When a column change's day fails, the messages describe a Scheduled run. The user is told to paste a line into a Days cell that does not exist, just above the correct instruction.

Evidence: My run printed 'Scheduled run change_column, Run day 2026-09-23, failed' and 'paste this line into the Days cell in place of its days = line', then the right change.run(...) cell. failed_run_day and RunLog.done() have fixed text, and backfill reuses RunLog with the folder name as the run's name.

Fix: Let RunLog take the name to show and the closing instruction, or have backfill skip log.done() and print only the change's own instructions.

Verifier: confirmed (now): Reproduced: a failed day printed 'Scheduled run change_column, Run day 2026-09-23, failed' and 'paste this line into the Days cell in place of its days = line', followed by the correct change.run(...) cell. failed_run_day and RunLog.done() have fixed text, and the run's name is the log's folder name. No Days cell exists for a column change. Wording only, and small enough to fix along with F5.

## Area: upgrade

Mostly worth keeping. On copies of tests/in_use/8.10 the Upgrade finished in about 26 s. All five Scheduled runs gave the same number of rows before and after, every path in scheduled_runs/ stayed, and refusals rolled back cleanly. Reading code as AST text and never running a notebook is the right design. I did not finish a test_upgrades.py run: it was still passing at my 300 s limit.

It is not ready for the one real run. A killed kernel followed by the refusal's own advice ended with 16 of 33 tables and a clean report. If PyTables is installed, no new table imports, yet the Upgrade still reports success. Old calls outside the few places it rewrites break without a mark.

The common gap is that to_9 never checks its result. It should import every planned table, search for leftover 8.x names and compare table counts before recording 9.0. That one check catches most of the findings below.

For ticket 28, the steps to 8.11-8.13 regenerate 8.x notebooks that to_9 archives moments later, and they import project.py, workflows.py and decisions.py throughout. Fold the steps first, or 28 cannot delete the old shell. upgrade_tables.py and upgrade_runs.py are dense but coherent.

### U1 high data-safety (now)
File: sqlglot_composer/upgrades.py

Claim: If the kernel dies while to_9 archives files, following the refusal on the next run produces a 'successful' 9.0 Project with tables silently missing.

Evidence: put_back_if_refused only restores on a Python exception. I ran tests/in_use/8.10 and called os._exit at the 40th Upgrade.retire of the 9.0 step. State: version 8.10, 33 new tables, 19 files left in references/. The rerun refused with 'found tables/mart_dev/stg_alerts_ops_reports.py already there ... Move it to an unused path'. I moved the new Database folders aside as told and ran it again: 'Upgraded the Project from 8.10 to 9.0', '9.0: nothing to change by hand', and project.check() printed no problem. Only 16 of 33 tables remained. The originals are in admin/removed/, but nothing says so. A kill later, just before the Lineage recording, recovered with all 33 tables. B14 says work left half done is the first thing check() names; this is not named.

Fix: Before the first write, save a journal such as admin/upgrade_pending.json with the archive paths and planned files. On the next upgrade() or check(), find it and restore from the archive before anything else. Alternatively write every new file first, verify, and archive the old files last with a resumable list. Test with a process killed at several points.

Verifier: confirmed (now): Reproduced on copies of tests/in_use/8.10 by calling os._exit inside the 9.0 step's Upgrade.retire. Killed at the 40th retire: version still 8.10, 33 new tables written, 17 references left. The rerun refused with 'found tables/mart_dev/runs_per_status.py already there ... Move it to an unused path'. I moved the new Database folders aside, and the next run said 'Upgraded the Project from 8.10 to 9.0 ... 9.0: nothing to change by hand' with only 17 tables. Killed at the 90th retire, it succeeded with 8 tables. Killed at the 1st, all 33 came back. check() listed only the Scheduled run marks, before and after, never the half-done Upgrade or the missing tables, which breaks B14. The cause is that put_back_if_refused restores only on a Python exception. The originals do survive in admin/removed/<time>-upgrade_9.0/, so files are recoverable, but nothing says so. My counts differ slightly from the reviewer's (17, not 16).

### U2 high bug (now)
File: sqlglot_composer/project_9.py

Claim: The Project's tables/ has no __init__.py, so an installed PyTables package (also imported as `tables`) hides it and no table file or upgraded Scheduled run can import.

Evidence: start() and to_9 write no tables/__init__.py (project_9.py START_FOLDERS and add_what_start_makes). Python prefers a regular package anywhere on sys.path over a namespace folder, even one earlier on the path. I put a stand-in site folder holding tables/__init__.py at the end of sys.path. The upgraded alerts_daily.ipynb stopped at cell 4 with ModuleNotFoundError: No module named 'tables.mart_dev'. Running the Upgrade that way still reported success and recorded 9.0, then check() listed all 33 tables as not importing. 8.x imported `references`, so this is new in 9. PyTables is the library behind pandas' HDF5 support, so a work computer may well have it.

Fix: Have start() and to_9 write tables/__init__.py, which makes the Project's folder win because its root is first on the path. Restore it if missing, and add a test with a rival `tables` package on the path. Check that the table-listing globs still skip __init__.py.

Verifier: confirmed (now): Reproduced with a stand-in site folder holding tables/__init__.py at the END of sys.path. After the Upgrade alerts_daily.ipynb stopped at cell 4 with ModuleNotFoundError: No module named 'tables.mart_dev', and check() went from 11 to 44 lines, one for each of the 33 tables. No tables/__init__.py is written by to_9 or start(). Adding an empty one to the same copy brought check() back to 11 lines, so the proposed fix works, and _table_files already skips __init__.py (the glob is */*.py too). It only bites where a package imported as `tables`, such as PyTables, is installed. Whether the user's work computer has it is unknown, but the fix is one file and every later ticket builds on this layout.

### U3 high bug (now)
File: sqlglot_composer/upgrades.py

Claim: The Upgrade records 9.0 and reports success even when the new table files do not import; the failures appear only deep in the checklist.

Evidence: With the PyTables stand-in, all 33 tables failed to import. upgrade() still said 'Upgraded the Project from 8.10 to 9.0' and '10 marks to review'. The errors were only in admin/upgrade_9.0.md under 'Done for you', as 'Not recorded, its rows from before kept: mart_dev.busy_jobs: No module named ...'. _record_upgrade_to_9 in project.py adds record_lineage_state's lines to step.changed without looking at them.

Fix: Inside warehouse_closed_for_upgrade(), import every planned table, check that the name gives a Table or SavedTable, and compare the count with the plan. If any fails, refuse and let the existing rollback restore the Project, naming the file and its error.

Verifier: confirmed (now): Reproduced in the same run: all 33 tables failed to import, yet upgrade() printed 'Upgraded the Project from 8.10 to 9.0' and '9.0: 10 marks to review'. The failures were only 'Not recorded, its rows from before kept: mart.jobs_per_team: No module named ...' lines in admin/upgrade_9.0.md's 'Done for you' section. _record_upgrade_to_9 appends the recording's lines to step.changed without reading them. check() does list the import failures if the user runs it. When fixing, decide what happens to a table that already failed to import before the Upgrade: refusing on it would block the whole Upgrade, so at least name it in the printed report.

### U4 high bug (now)
File: sqlglot_composer/upgrade_tables.py

Claim: project.load() inside a table's logic or a Building block is neither rewritten nor marked, so that code breaks after the Upgrade with no warning.

Evidence: I added `from sqlglot_composer import project` and a function returning project.load('mart_dev.runs_per_job').preview() to busy_jobs' logic cell, and separately to a new Building block. Both Upgrades succeeded, and neither the report nor check() mentioned them. Calling the function in the upgraded table raised FileNotFoundError: 'was run outside a Project ... holds admin/registry.csv'. Only upgrade_runs.py rewrites load(). block_text returns early unless the text contains 'references', and table_text only edits reference imports. The 8.x saved_table notebook text tells users project.load(...) can run a table's logic from anywhere else.

Fix: Share the project.load rewrite in upgrade_runs._RunImports with table and Building block code. At the least, mark or refuse each remaining use of sqlglot_composer.project there.

Verifier: confirmed (now): Reproduced for both places. With project.load('mart_dev.runs_per_job') in busy_jobs' logic cell and in a new Building block, the Upgrade succeeded, left both calls as they were, added no mark, and check() did not mention them. The only mention was a Lineage line saying Building block viaload had changed. Calling either function afterwards raised FileNotFoundError: 'was run outside a Project ... holds admin/registry.csv', because the registry is archived. block_text returns early without the word 'references', and table_text edits only reference imports and the Table constructor. After ticket 28 the module function goes altogether. The 8.10 Table notebook text does tell users project.load can run a table's logic from anywhere else.

### U5 medium bug (now)
File: sqlglot_composer/upgrades.py

Claim: The user's own scripts and notebooks outside tables/, building_blocks/ and scheduled_runs/ lose their imports, and nothing marks them.

Evidence: I added analysis.py at the Project's top and admin/mine.ipynb, both importing references.ops__jobs. After the Upgrade both were unchanged, references/ was gone, and analysis.py raised ModuleNotFoundError: No module named 'references'. upgrade_9.0.md names neither file and check() was silent about them. The steps to 8.12 and 8.13 do search every such file through _searched_files, so the reader already exists.

Fix: In to_9, search _searched_files for `references` imports and 8.x project calls. Add an UPGRADE 9.0 mark that gives the new import, or rewrite the import with rewrite_reference_imports.

Verifier: confirmed (now): Reproduced: analysis.py at the Project's top and admin/mine.ipynb, each with `from references.ops__jobs import jobs`, were unchanged after the Upgrade, and references/ was gone. No upgrade_*.md names either file and check() is silent on them. to_9 reads only tables, Building blocks and scheduled_runs/, though _searched_files already finds such files and the 8.12 and 8.13 steps use it. A mark is enough. Nothing is lost, so medium is right.

### U6 medium bug (now)
File: sqlglot_composer/upgrade_runs.py

Claim: The Build mark can turn a working Scheduled run into a SyntaxError when the call follows a backslash line break.

Evidence: _mark_run_code marks the call's own line (node.lineno), not its statement's first line. I wrote `built = \` and then `    project.build_run(...)` in alerts_daily. The Upgrade reported success, and running the notebook stopped with 'SyntaxError invalid syntax (cell5, line 7)', because the comment was inserted after the backslash.

Fix: Put the mark above the first line of the enclosing statement. After marking, parse each cell again and refuse if it no longer parses. Use the same rule in _mark_overwrite_true.

Verifier: confirmed (now): Reproduced: with `built = \` then `    project.build_run(...)`, the Build cell ran before the Upgrade. Afterwards the mark sat between the two lines and the cell failed with 'SyntaxError invalid syntax (cell5, line 7)', while the Upgrade reported success. _mark_run_code uses node.lineno of the Call, not of its statement. A backslash there is rare, so the likelihood is low, but it breaks a live Scheduled run silently and the fix is small: mark the statement's first line and parse the cell again.

### U7 medium bug (now)
File: sqlglot_composer/upgrade_runs.py

Claim: A Scheduled run that imports project twice stops the whole Upgrade with a misleading message.

Evidence: I repeated `from sqlglot_composer import project` in alerts_daily's # scheduled cell. The Upgrade refused: 'cell 4, line 2. project has two meanings', advising a different name with `as` or renaming the local value. Both imports mean the same thing. _check_bindings counts every binding of the name and does not notice that both are the same import. Repeating an import in a later cell is ordinary notebook practice.

Fix: Allow repeated bindings when each is the same Toolbox import, and write the Project setup once. Keep the refusal for real conflicts. Add a test.

Verifier: confirmed (now): Reproduced: repeating `from sqlglot_composer import project` in alerts_daily's # scheduled cell refused the whole Upgrade with 'cell 4, line 2. project has two meanings.' _check_bindings refuses on any second binding of the name and never compares what is bound. The refusal is clean (version stays 8.10) and names the cell, so nothing is damaged, but the message is untrue and its advice is not the simple fix, which is to delete the repeated import.

### U8 medium bug (now)
File: sqlglot_composer/upgrade_runs.py

Claim: Other 8.x project calls in a Scheduled run are left in place unmarked, though the new Project object has no such method.

Evidence: I added project.check_references(query) to alerts_daily. The Upgrade succeeded and marked only Build and Run. Running the notebook then failed at cell 4: AttributeError: 'Project' object has no attribute 'check_references'. _RunImports replaces the module with a Project instance but only looks at load, build_run and run.

Fix: For each attribute read from a project name, check that project_9.Project has it. If not, refuse or mark the line with the 9 equivalent.

Verifier: confirmed (now): Reproduced with project.check_references(query) added to the Build cell: the Upgrade succeeded with only the Build and Run marks, check() did not mention the call, and the run stopped with AttributeError: 'Project' object has no attribute 'check_references'. _RunImports swaps the module for a Project object but handles only load and build_run, plus run on the built result. `from sqlglot_composer.project import <other>` is already refused, so the attribute form is an inconsistent gap.

### U9 medium bug (now)
File: sqlglot_composer/upgrades.py

Claim: A user's .py file left in an old Table folder is read as a table afterwards and breaks Project.tables.

Evidence: I put notes.py in tables/mart_dev__busy_jobs/. _retire_for_9 rightly keeps the user's file, but the folder stays in tables/, and Project._table_files globs tables/*/*.py. After the Upgrade, project_9.Project('.').tables raised AttributeError: module 'tables.mart_dev__busy_jobs.notes' has no attribute 'notes', and check() told the user to fix the file. The Upgrade itself said nothing about it.

Fix: List each leftover in an old Table folder in the checklist and move it, with an archived copy, somewhere outside tables/, or leave it and have _table_files skip folders named <db>__<table>.

Verifier: partly (now): The breakage is real: with notes.py in tables/mart_dev__busy_jobs/, Project.tables raised AttributeError: module 'tables.mart_dev__busy_jobs.notes' has no attribute 'notes', and check() told the user to fix the file. The claim that the Upgrade said nothing is overstated: admin/upgrade_9.0.md line 242 reads 'Not recorded, its rows from before kept: mart_dev__busy_jobs.notes: module ... has no attribute 'notes''. That line is misleading and under 'Done for you', and the printed report says nothing. The file itself is kept, so no data is lost. A small fix in _table_files or a checklist line is enough.

### U10 medium bug (now)
File: sqlglot_composer/upgrade_tables.py

Claim: Merging the Table reference and the logic into one module can overwrite a name silently, and one case stops the Upgrade with a raw Python error.

Evidence: A logic function busy_jobs() in the busy_jobs table, with the table imported as `target`, made upgrade() raise a bare AttributeError: 'function' object has no attribute '_name', with no file named and no fix (I did not compare the files afterwards). Calling table_text directly with a reference that imports `date` from datetime and logic that imports `datetime as date` gave a file where both imports moved to the top and the reference's START = date(2026, 1, 1) now uses the second one. _imports_first only checks imports against the table's own name.

Fix: Before merging, compare the names bound at the top level of the reference and of the logic. If one name has two different meanings, refuse, naming the notebook, the name and what to rename.

Verifier: confirmed (now): Both cases reproduced. A logic function busy_jobs() with the table imported as `target` made upgrade() raise a bare AttributeError: 'function' object has no attribute '_name', naming no file or fix. The rollback worked: version 8.10, references/ present, no new table files. table_text called directly with `from datetime import date` in the reference and `from datetime import datetime as date` in the logic gave a file with both imports on top, so START = date(2026, 1, 1) silently becomes a datetime. _imports_first compares imports only with the table's own name. Both shapes are uncommon, but the second changes meaning with no warning.

### U11 medium structure (now)
File: sqlglot_composer/upgrades.py

Claim: The steps to 8.11, 8.12 and 8.13 depend on the modules ticket 28 deletes, mostly to rewrite notebooks that to_9 archives moments later.

Evidence: upgrades.py lazily imports workflows, project or decisions in about twenty places, including admin_notebook_cells, WORKFLOW_PATH_LINES, _hash, _dev_code_hash, promoted_record and BATCHES. upgrade_admin.py and upgrade_tables.py import project, workflows and decisions at the top. The driver, upgrade_in, lives in project.py. On the way to 9, _write_workflow_notebooks_again, _write_admin_notebook_text and the promoted.json rehashing only touch files that upgrade_admin.retired_files then archives. upgrade_tables._current_comments removes the WRITE comment that 8.11 rewrites, and upgrade_runs already adds the json.dumps mark in scheduled_runs/. One Upgrade also spreads the user's originals over several archive folders.

Fix: Before 28, make to_9 start directly from 8.10 to 8.13. Keep only what still matters, such as the json.dumps mark outside scheduled_runs/, delete the three steps, and move upgrade_in and the few 8.x path constants into the upgrade modules. Also decide how the old admin/workflows/upgrade/upgrade.ipynb, which calls the module function project.upgrade(), will start the Upgrade once project_9 becomes project.

Verifier: partly (ticket-28): The dependency is real. upgrades.py imports workflows, project or decisions lazily in about twenty places, upgrade_admin.py imports project and workflows at the top, upgrade_tables.py imports decisions at the top, and upgrade_in lives in project.py, so ticket 28 cannot delete those modules without moving this. Its ticket does not mention it. Work is also wasted: a base run archived upgrade.ipynb in the 8.11, 8.12 and 9.0 folders, and _current_comments strips the WRITE comment 8.11 rewrites. Overstated: upgrade_tables.py does not import project or workflows, and nothing misbehaves today. The proposed fix, dropping the 8.11 to 8.13 steps, contradicts the settled spec ('from 8.10 on, the steps to 8.13 then to_9'), so it needs the user's decision. Decide it before 28 starts and do it as 28's first part.

### U12 medium wording (now)
File: sqlglot_composer/lineage/lineage_state.py

Claim: A clean Upgrade tells the user that each live Scheduled run 'isn't in the Project' and to mark it removed with functions that 9 does not have.

Evidence: The unmodified tests/in_use/8.10 copy's admin/upgrade_9.0.md has five such lines, for example 'alerts_daily.severities isn't in the Project, and the registry doesn't mark it removed. If you took it out by hand, mark it removed with its Project action: remove_table, remove_reference or remove_scheduled_run.' All five runs exist and work. The registry has just been archived, and remove_scheduled_run is in neither project_9.py nor tables_9.py. The Upgrade records from the table files alone, so the runs' SELECTs look missing.

Fix: Have the 9 recording include Scheduled runs, or skip run rows without calling them gone. Reword the message for 9 with no registry and no 8.x function names. HANDOFF.md's first observation, that Project Lineage omits Scheduled runs, looks related.

Verifier: confirmed (now): Reproduced on the unmodified in-use copy: admin/upgrade_9.0.md has five such lines, for alerts_daily.severities, daily_runs.day_runs, day_report.report, period_close.period and team_costs.costs, each saying it 'isn't in the Project, and the registry doesn't mark it removed' and to use remove_table, remove_reference or remove_scheduled_run. All five runs exist, and alerts_daily ran to the end after the Upgrade. The registry is archived, and remove_scheduled_run exists only in the old project.py. The text is at lineage_state.py line 370. A user following it could try to retire a live run. The root is the 9 recording leaving out Scheduled runs, which looks like the same gap as HANDOFF.md's first observation, so fix them together.

### U13 low bug (now)
File: sqlglot_composer/upgrades.py

Claim: A Building block saved with a byte-order mark stops the Upgrade, although Python imports it normally.

Evidence: I added a UTF-8 byte-order mark to building_blocks/days.py. The Upgrade refused: 'cannot update building_blocks.days. Python stopped at line 1. invalid non-printable character U+FEFF'. _upgraded_building_blocks reads with utf-8, while Table references and Scheduled run helpers are read with utf-8-sig. A beginner cannot see the character the message names.

Fix: Read Building blocks with utf-8-sig and put the mark back when rewriting, as rewrite_runs does.

Verifier: confirmed (now): Reproduced: a UTF-8 byte-order mark on building_blocks/days.py made the Upgrade refuse with 'cannot update building_blocks.days. Python stopped at line 1. invalid non-printable character U+FEFF'. _upgraded_building_blocks reads with utf-8, while references are read with utf-8-sig and Scheduled run helpers handle the mark. It refuses cleanly and loses nothing, so low severity, but it is close to a one-word fix (keep the mark when writing back) and the message is no help to a beginner.

### U14 low bug (leave)
File: sqlglot_composer/upgrade_admin.py

Claim: One hand-written heading in admin_log.md blocks the entire Upgrade.

Evidence: I appended '## Note to self' and a sentence to admin_log.md. The Upgrade refused: 'The time 'Note to self' needs a local day and time', and advised comparing the log with a backup and repairing it. The original log is archived byte for byte anyway, so refusing protects nothing that would be lost.

Fix: Attach text that is not a Toolbox entry to the entry before it, or leave it only in the archived log and say so in the checklist.

Verifier: confirmed (leave): Reproduced: '## Note to self' appended to admin_log.md refused the Upgrade with 'The time 'Note to self' needs a local day and time'. The refusal is deliberate (test_to_9_refuses_a_damaged_log_before_changing_the_project), happens before any write, names the file and quotes the heading, so the user can take the heading out and run again. The log is written by the Toolbox and hand-written headings are unlikely. The original would be archived byte for byte anyway, so softening it would be safe, but it is not worth doing before tickets 26 to 33.

## Area: shared-shell

Mostly keepable. I found no way for this area to lose files. FileKind.archive now numbers same-second copies, and to_9 rolls the whole Project back on failure. Most of the project.py diff is renames (private names made public), converting helpers moved to converting.py, and refusal text for 9. The Scheduled run rewrite is coherent: writes are built once and leave_out no longer loads unrelated tables.

8.x behaviour did change in places: Upgrades now start at 8.10 (documented), a partial Reference sheet refresh refuses altered headings, and help() text mixes 8.13 and 9.

There are two proven bugs. Reading admin/log.csv crashes on Python 3.11 on Windows. The Lineage difference counts a preview or a failed write as "First written".

The structural problem is direction. The new shell stands on project.py, and low-level modules (unchecked, schedule.logs, scheduled_runs, tables_9) import project_9 back. Ticket 28 is a rehoming job, not a deletion, and "Size: M" is too small. Before 26, fix the two bugs and extract a small Project-log module. The rest belongs in 28. core/ imports none of the new modules, and nothing outside onboarding/ imports it. core/tables.py does import decisions.py, which 28 deletes.

### O1 high bug (now)
File: sqlglot_composer/project_files.py

Claim: open_csv_log calls csv.field_size_limit(sys.maxsize), which raises OverflowError on Windows with Python 3.11, a version the Toolbox supports. There, project.upgrade() to 9 fails for any Project with a sent.csv or log.csv, and so do onboarding.compare and 9's Lineage difference.

Evidence: project_files.py:195-202. Running `csv.field_size_limit(sys.maxsize)` with py -3.11 (3.11.4) on this computer gave OverflowError('Python int too large to convert to C long'). The repo's .venv, 3.13.16, accepts it, so the suite and CI pass. checks.check_python and docs/clean-branch-readme.md:66 both say Python 3.11 or newer. Callers: upgrade_admin.py:100, onboarding/comparison.py:201, lineage/lineage_difference.py:851. The Upgrade's except clause catches only StopIteration, UnicodeError and csv.Error, so the user would see a bare OverflowError.

Fix: Use a limit that fits a 32-bit C long, such as 2**31 - 1. Add a test that replaces csv.field_size_limit with one refusing anything larger.

Verifier: confirmed (now): Reproduced the root cause: `py -3.11` (3.11.4, Windows) raises OverflowError on csv.field_size_limit(sys.maxsize), which open_csv_log (project_files.py:195-202) calls unconditionally. I did not run a whole upgrade() or compare() on 3.11. The three callers are as listed: upgrade_admin.py:100, onboarding/comparison.py:201 and lineage_difference.py:851. _read_csv_log catches only StopIteration, UnicodeError and csv.Error, so the user sees a bare OverflowError. compare() reaches it after its queries have been sent. checks.py and the README both promise Python 3.11. A smaller constant fixes it.

### O2 high bug (now)
File: sqlglot_composer/lineage/lineage_difference.py

Claim: In a Project of 9, the Lineage difference says a changed table was 'First written with this logic' when it was only previewed, or when its write failed. read_log_sent takes every `sent` line naming the table, and LoggedSend logs previews and SET lines under the table's name, before the send succeeds.

Evidence: I started a Project of 9, recorded the Lineage state, changed write(), recorded again, then called t.preview(query) and t.write(execute) with an execute that raises. Nothing was written, yet the difference page said 'First written with this logic: 2026-12-22T16:09:10 (admin/log.csv).' See read_log_sent (about line 842) and project_9.LoggedSend.__call__ (line 622). onboarding/comparison.py's _last_logged_write already filters reads and SET lines with tables_read_and_written, so the same job is done two ways. tests/test_lineage_on_9.py:280 hand-writes log.csv, so it misses this.

Fix: Share one reader of the log's writes between compare and the Lineage difference, keeping only lines whose Hive writes the table. Also record a failed send, for example with a second line saying it failed, so a failed write doesn't count. Test it through preview() and a failing write().

Verifier: confirmed (now): Reproduced in a Project made by project_9.start(). I recorded the Lineage state, changed write(), and recorded again. After only t.preview(query), a SELECT, the page said 'First written with this logic: <time> (admin/log.csv)'. In a separate run, a t.write(execute) that failed on its first SET line did the same, and so did one that failed on the INSERT. read_log_sent keeps every `sent` row naming the table, and LoggedSend logs before it sends. _last_logged_write in comparison.py already filters on tables_read_and_written, but it also counts a failed INSERT as the last write, so a shared reader needs the failure recorded too. The existing test hand-writes 'write()' rows. It must be updated, since that text is not Hive.

### O3 medium structure (now)
File: sqlglot_composer/project_9.py

Claim: The log (LOG, LoggedSend, log_action, enclosing_project_folder) lives in the top-level project_9 module, so low-level modules import upward to reach it. This makes import cycles held together by imports inside functions and by import order.

Evidence: unchecked.py:1246 imports project_9 inside logged_run for an isinstance check. schedule/logs.py:33 imports it inside a function for LOG. scheduled_runs.py:33 and tables_9.py:53 import it at the top while project_9.py:32 and :44 import them. project.py imports it inside functions at 1854 and 3729. schedule/backfill.py imports project_9 at the top, project_9 imports column_changes, and column_changes imports backfill.

Fix: Before 26, move LOG, LOG_COLUMNS, LoggedSend, log_action, _log_line, logged_sends, enclosing_project_folder and open_csv_log into one low module, such as project_log.py, that imports only core and project_files. The fixes for O1, O2 and O5 then have one home.

Verifier: confirmed (now): The imports are as described. project_9 and scheduled_runs import each other at the top, as do project_9 and tables_9. project_9 imports column_changes, which imports schedule/backfill, which imports project_9. unchecked.logged_run and schedule/logs.py import project_9 inside functions to reach the log. It works today, so this is structure, not a bug. Moving the log into a low module is small and gives the O1 and O2 fixes one home. It removes only the log's part of the cycles: column_changes, tables_9 and scheduled_runs also use project_9 for other things.

### O4 high structure (ticket-28)
File: .scratch/toolbox-9-build/issues/28-the-old-shell-gone.md

Claim: Ticket 28 reads as a deletion, but the new modules still import a lot from the files it deletes. Everything listed in the evidence must be rehomed first.

Evidence: Read from each module's imports with ast.
FROM project.py:
- project_9: ADMIN_NOTEBOOKS, DATABASES, DATABASES_TEXT, WAREHOUSE, WAREHOUSE_TEXT, NOT_RECORDED, ProjectReport, one_line_message, table_name_from_file, build_run_in, check_block_name, check_no_block_imports, check_scheduled_run_name, is_a_table_name, project_action_call, run_for_each_name, upgrade_in, write_building_block, write_reference_sheet, write_scheduled_run_notebook.
- tables_9: NOT_RECORDED, PROD_BLOCKS_PACKAGE, _column_constants, one_line_message, table_name_from_file, writes_of.
- column_changes: one_line_message.
- onboarding/conversion: MOST_OPT_OUTS, conversion_columns, conversion_plan, dev_database, fold_staging_tables, hive_given, proposed_keys_of_write, scripts_beside_the_notebook, scripts_given, target_columns.
- onboarding/workbook: conversion_plan, dev_database.
- onboarding/comparison: ComparedRows, answered_tags, compare_table_rows, hivevars_set_by, original_query_heading, original_table_heading_and_query, write_compare_md.
- scheduled_runs: LOGIC_FUNCTION, TableLogic, load, logic_functions_marked, marking_what_it_gives, writes_of.
- lineage/effective_logic: one_line_message, reference_columns, writes_of. lineage/project_lineage: PLACEHOLDER, load, one_line_message, run_logic, writes_of.
- upgrade_admin: ADMIN_NOTEBOOKS, IN_DEV, PIVOT_FILTER_RECORD, SCAN_REPORT, SENT_HEADER, STATEMENT, batch_folders, project_log.
- upgrades (inside functions): FRESH, WORKFLOW_PATH_LINES, _dev_code_hash, _hash, _reference_hash, admin_notebook_cells, record_after_a_change.
- Kept modules reaching it inside functions: running, unchecked, python_steps, seeding, admin, lineage/graph. public.py: database_settings. __init__.py: warn_if_behind.
FROM workflows.py: project_9 read_database_settings; onboarding/conversion location_root; pivot_filters and workbook_conversion batch_record; unchecked database_name; upgrade_admin BATCH_LIST, CHECKLIST, COMPARED, CONVERSION, CONVERT, NEW_TABLE, PROMOTED, WORKFLOWS, notebook_path; upgrades WORKFLOWS, notebook_cells, given_inputs and others. project.py's compare functions use its compare_results, compared_times, file_text and RESULT_* names.
FROM decisions.py: core/tables GUESSED, PROPOSED, ROW_TODO (an engine file, and 28 deletes decisions.py); converting and onboarding/conversion TableKind, TableWrite; onboarding/conversion and tables_9 location_under; pivot_filters and onboarding/workbook PivotFilterAnswer; upgrade_tables eight *_COMMENT texts.
FROM notebooks.py (kept): project_9 cell_as_written, write_notebook; tables_9 read_cells_if_readable; scheduled_runs PARAMETERS, PARAMETERS_TAG, parameters_cell; both lineage files; upgrades and upgrade_tables.
FROM project_files.py: project_9 BUILDING_BLOCK, SCHEDULED_RUN; onboarding put_back_if_refused, open_csv_log; schedule/logs REGISTRY, SCHEDULED_RUN; scheduled_runs Registry, TABLE_FOLDER; upgrade_admin, upgrade_tables and upgrade_runs REFERENCE, REGISTRY, SCHEDULED_RUN, table_references, table_stem, is_database_module.
admin's PRIVATE names, all in tables_9: _admin_statement, _bracketed_lines, _change_notes, _check_column_to_change, _check_new_name, _check_new_type, _hive_table_name, _purge_check_first, _set_tblproperties. tables_9 also uses running's _HIVE_FILE_END, _steps_held, _steps_sent, _values_worked_out.
The Upgrade needs 8.x's constants and its 8.11 to 8.13 steps after the shell has gone.

Fix: Split 28. First, a move-only ticket: comparison and conversion helpers into onboarding/; writes_of, one_line_message, ProjectReport and run_for_each_name into a small shared shell module; the Database settings reader into project_9; TableKind, TableWrite, PivotFilterAnswer and location_under into a small module; core/tables' three texts into core. Put what the Upgrade needs of 8.x in one frozen upgrade_8 module. Give admin public builders. Then delete, then rename.

Verifier: confirmed (ticket-28): My own ast scan of every module outside project.py, workflows.py and decisions.py gave essentially the same list, including core/tables importing GUESSED, PROPOSED and ROW_TODO from decisions.py, and tables_9 using nine private admin names. Two notes. The core/tables import of decisions was there at 3b9ee3bc, so these commits did not add it. seeding.py also imports about 20 names from the three files, but B5 retires the Seed, so most of it may go instead of moving. Ticket 28 is sized M and its Comments cover only some of the moves (Hive reader, workbook, comparison), so splitting it into move, then delete, then rename is justified.

### O5 medium structure (ticket-28)
File: sqlglot_composer/project.py

Claim: project_folder, which finds a Project by admin/registry.csv, returns None in every Project of 9. Kept code that calls it quietly does nothing there: the import never warns that a newer Toolbox needs an Upgrade, and a bare run_execute of a table's write logs nothing, against B14. Ticket 28's comments cover only the Unchecked case.

Evidence: In a Project made by project_9.start() with project_version.txt set to 8.10, project.warn_if_behind() gave 0 warnings and project_folder gave None. run_execute(t._logic.write(), execute) left admin/log.csv unchanged. Other callers with the same blind spot: running.py:976 and 1051, unchecked.py:1268, 1293 and 1321, python_steps.py:328, lineage/graph.py:1669, project.py:1558.

Fix: In 28, give the kept modules one finder that looks for admin/log.csv (from O3's module) and go through each caller above. Add tests that the import warns in a Project of 9 that is behind, and that a bare send is logged once.

Verifier: confirmed (ticket-28): Reproduced in a Project of 9 with project_version.txt set to 8.10. warn_if_behind() gave 0 warnings and project_folder() gave None, though _versions_behind() gave ('8.10', '8.13'). run_execute(t._logic.write(), execute) added nothing to admin/log.csv. project_folder looks only for admin/registry.csv. Two parts are overstated. Ticket 28's comments also cover the bare create() after a drop, not only the Unchecked case. B14 asks that changes go through Project actions, so an unlogged bare send is a gap in tracking more than a plain breach. The callers at running.py:976 and 1051 serve the 8.x Table notebook's export_hive() and may just be deleted.

### O6 medium structure (ticket-28)
File: sqlglot_composer/project.py

Claim: Shared functions carry two products through flags: for_batch, table_files, table_file, from_files, batch and `listed is None`. Each flag mostly picks different refusal wording, so deleting project.py leaves half-dead branches in the code 9 keeps.

Evidence: A grep for these flags matches 64 lines of project.py and scheduled_runs.py. for_batch alone is on 14 lines of project.py, in scripts_given, _refuse_no_file, scripts_beside_the_notebook, fold_staging_tables, _staging_choices and conversion_plan. table_files is in check_no_block_imports, _importers, _imports_block and write_reference_sheet. from_files is in scheduled_runs' _given_steps, _named_steps, _step_of, _refuse_given, _refuse_leave_out and _check_python_steps_have_rows. write_compare_md uses batch_writes=None to mean 9.

Fix: Leave it while both shells exist. In 28, as each function moves, delete the 8.x branch and the flag in the same commit. Add a Done-when line that none of these flags remain.

Verifier: partly (ticket-28): The flags are real and as described: for_batch, table_files, table_file, from_files, batch and `listed is None` split 8.x from 9 inside shared functions. The counts are off: my grep matched 58 lines (39 in project.py, 19 in scheduled_runs.py), not 64, and for_batch is on 11 lines, not 14. Not all of them only pick wording. table_file and table_files change which Table call is read, the check that the name matches the file, and how imports are searched. Removing each flag as its function moves is right, but the table_file behaviour must be kept as the only path.

### O7 low structure (ticket-28)
File: sqlglot_composer/running.py

Claim: The Upgrade's closed warehouse sits in running.py, the module every send goes through, and every run_query and run_execute now checks a global for it. It serves only project.upgrade_in.

Evidence: running.py: _refuse_upgrade_send, _UPGRADE_WAREHOUSE and warehouse_closed_for_upgrade, plus the sys.modules check at the start of _need_its_call. The only user is project._record_upgrade_to_9.

Fix: When upgrade_in moves out of project.py, move the context manager beside it. Leave one small hook in running.py that it sets, not a comparison with a fake module.

Verifier: confirmed (ticket-28): running.py:1111-1145 holds _refuse_upgrade_send, _UPGRADE_WAREHOUSE and warehouse_closed_for_upgrade. _need_its_call (line 1324), which run_query and run_execute both call, compares sys.modules['warehouse'] with it. The only user is project.py:3732, in the Upgrade. It is harmless and cheap, and the guard is useful because it stops a send through a callback the user imported another way. So this is only about where the code lives.

### O8 low wording (ticket-28)
File: sqlglot_composer/scheduled_runs.py

Claim: help() for built.run and run_log explains two versions at once to a user who has only 8.13. A beginner can't tell which sentences apply, and version.txt still says 8.13.

Evidence: The BuiltRun.run docstring has 'This example uses Toolbox 8.13', 'Only 8.13 has this parameter', 'In a Project of 9 each send goes in admin/log.csv' and 'In 8.13 only, outside the Loop, a failure ... prints a START_FROM value'. schedule/logs.py's run_log docstring has 'In 9, the Scheduled run's Setup cell creates the Project object for you'.

Fix: If 8.13 is exported before the raise, put the 8.13-only text back first. Otherwise, in 28, rewrite both docstrings for 9 alone with a 9 example.

Verifier: confirmed (ticket-28): Read in place. BuiltRun.run's docstring (scheduled_runs.py about 497-553) has 'This example uses Toolbox 8.13', 'Only 8.13 has this parameter', 'In a Project of 9 each send goes in admin/log.csv' and 'In 8.13 only, outside the Loop'. run_log's docstring (schedule/logs.py about 202-232) mixes 8.13 and 9 the same way. version.txt still says 8.13. It misleads nobody about data and goes away when the docstrings are rewritten for 9 alone.

### O9 low structure (ticket-28)
File: tests/upgrade_from

Claim: The frozen Example projects of 7.1 to 8.9 are no longer read by any test or tool, since Upgrades now start at 8.10.

Evidence: upgrades.FIRST_UPGRADABLE is now '8.10' (it was '7.1'). The remaining code references are test_upgrades.py from 8.10 on, the 8.12 journey and scenario H2, moved to 8.10. git ls-files counts 1,253 tracked files in the 7.x and single-digit 8.x folders. The deleted 7.x to 8.9 step tests match the deleted steps, so that is not weakening.

Fix: Delete tests/upgrade_from/7.1 to 8.9 with the old shell.

Verifier: confirmed (ticket-28): FIRST_UPGRADABLE is '8.10'. test_upgrades.py copies only 8.10 and later; its one loop over the whole folder compares names and skips older ones. The workflow journey uses 8.12 and usability_scenario_files.py uses 8.10. The other mentions are comments, folder exclusions or a made-up path in test_eval_report.py. git ls-files counts exactly 1,253 files in 7.1 to 8.9. Repo-wide scans such as the local-path test still read them, but nothing depends on them. It is safe tidying with no urgency.

## Area: builder

Keep it, but fix the save path before building on it. The structure is sound: a reader (`builder_open.py`) and a page (`builder_page.py`), with steps and functions generated from the conversion's own tables. Neither imports the old shell, so ticket 28 barely touches them.

In headless Chrome, the shipped browser check passed. Bad files kept my work, drawings opened read-only, HTML in cells and names stayed inert, and Back restored my shapes. The demo page matches the generator.

The weakness is a second evaluator in JavaScript that nothing in the suite runs. ADR 0019 calls it "only a preview", but its values are saved into the workbook. The Toolbox's Workbook check then treats them as Excel's and tells the user to "fix the Hive" when the Hive is right. Several ordinary inputs also give wrong Hive silently: a joined table named `Source`, a boolean filter, IDs with leading zeros, and duplicate names. None of these is refused, though the page has a "still needs" mechanism built for it.

The code is readable. The fixes are local: better name checks, show `?` when unsure, and leave out values the preview can't vouch for. Then run the script in the suite, starting with the cases below. I didn't open any saved workbook in real Excel.

### B21-1 high bug (now)
File: sqlglot_composer/builder_page.py

Claim: The preview's own values are saved as the result Table's cells. The Workbook check then compares correct Hive with them as if Excel had worked them out, and tells the user to fix the Hive. Several preview values are wrong: ^ has the same precedence as * and /, a date + 1 joins text, a total of unworked '?' values shows 0, and List.Max or List.Min of a date shows NULL.

Evidence: Saved from the page in Chrome, then ran workbook_check.check_workbook, which onboarding/workbook.py:87 calls on every workbook conversion. (1) `2*[@mins]^2` then Filter: the page shows 576 for mins 12, the Hive is `2 * POWER(mins, 2)` = 288, and the check reports 6 differences ending 'fix the Hive'. (2) `IFERROR([@mins]/60,0)` then Group List.Sum: the page shows 0, the check says 'Excel 0, Hive 0.25'. (3) List.Max of dt: the page shows NULL, the check says 'Excel blank, Hive 2026-09-24'. (4) `[@dt]+1` previews as '2026-09-241'; the Hive is DATE_ADD(dt, 1). Code: productValue (^ beside * and /), sumValue (JS +), groupedRows (keeps numbers only, so '?' and dates vanish), workbookPieces (`workbookTable(name, after)` saves those rows).

Fix: Give ^ its own level above * and /. Return UNWORKED for arithmetic on text or dates. In groupedRows, give '?' if any value is '?', and compare dates and text for Max and Min. In a filter on a '?' column, show the rows as unknown, not as none. When any value behind a query's Table is unworked, save no stand-in values and have the Workbook check say that Table wasn't checked. At minimum, mark builder-made workbooks so the check never calls their cells Excel's.

Verifier: confirmed (now): I saved each case from the generated page in headless Chrome and ran check_workbook on the file. All four reproduced. `2*[@mins]^2` shows 576 against Hive `2 * POWER(mins, 2)` = 288. IFERROR then List.Sum gives 'Excel 0, Hive 0.25'. List.Max of dt gives 'Excel blank, Hive 2026-09-24'. `[@dt]+1` shows 2026-09-241 against DATE_ADD. One correction: in 9's convert_workbook the row message says 'check the calculation in Excel'. 'fix the Hive' is only printed on the for_batch (8.x) path (workbook_check.py:792-793). The harm is the same, a false alarm about correct Hive, but the Hive itself is right and nothing stops. Smallest fix: correct ^, return UNWORKED for text or date arithmetic and carry it through totals, and don't let the check compare cells the page couldn't work out.

### B21-2 high bug (now)
File: sqlglot_composer/builder_page.py

Claim: Joining or stacking a pasted table named `Source` silently writes a query that reads that table in place of the starting table, so the Hive joins it to itself.

Evidence: Start table r, Join with a table named Source on job_id. The preview is right (3 rows of r with team). The saved M has two steps called Source: `Source = ...[Name="r"]`, then `Source = ...[Name="Source"]`. The Hive is `SELECT s.job_id, j.team FROM ops.Source AS s LEFT JOIN ops.Source AS j`, with no notes. r is gone. queryOf() puts 'Source' and the other tables' names in `used` only after writing their lines. A table named `source` in lower case converts correctly.

Fix: In queryOf, choose the start step's name with unusedName against the other tables' names, as stepName already does for later steps. Add this case to the script's test.

Verifier: confirmed (now): Reproduced for Join, and for Stack too. The M has two `Source =` lines. The Join's Hive is `FROM ops.Source AS s LEFT JOIN ops.Source AS j`, and the Stack's is ops.Source UNION ALL ops.Source, with no conversion notes. Lower-case `source` converts correctly. queryOf writes 'Source' without checking it against the other tables' names. It isn't wholly silent: on my Join file the Workbook check reported run_id missing and one row not matching. The Hive written is still wrong, and the fix is small.

### B21-3 high bug (now)
File: sqlglot_composer/builder_page.py

Claim: Duplicate names are accepted and lose columns or tables without a word: a repeated CSV header, a Pick renamed onto another kept column, a total named as its group key, and names differing only by case, which Excel and Hive treat as one.

Evidence: Each case below had no 'still needs' line and converted with no note. CSV header `id,id,v`: the first id's values are gone (row 1,2,3 shows as 2 | 3) and the Hive selects id once. Pick run_id, job_id with run_id renamed job_id: Hive is `SELECT job_id`, run_id lost. Group by job_id with the total named job_id: `SELECT SUM(mins) AS job_id ... GROUP BY job_id`, key lost. New column `Mins` beside `mins`: Hive is `NULL AS Mins`, so the filter Mins > 0 keeps nothing. Tables `jobs` and `Jobs` joined: `FROM ops.Jobs AS j2 LEFT JOIN ops.Jobs AS j`. Table to save named `Jobs` from source `jobs`: the page says Saved, then the conversion refuses with LoopError.

Fix: Compare names without case everywhere. In shapeProblems, refuse a step whose output columns repeat, for pick, group, new_column and join. Refuse repeated headers in a pasted table with a line under it. Make renameSource, saveWorkbook and unusedName ignore case.

Verifier: confirmed (now): All six cases reproduced, each with no shape problem and a 'Saved' message. Repeated header: both id columns show 2, and the Hive selects id once. Pick rename: `SELECT job_id` only. Group total named as its key: `SUM(mins) AS job_id`, key lost. jobs and Jobs: ops.Jobs joined to itself. Final Jobs from jobs: LoopError at conversion. `Mins` beside `mins`: `NULL AS Mins`. One correction: the Mins case does carry a conversion note ('NULL in its place: circular'), so it isn't without a word. The other wrong-Hive cases have no notes.

### B21-4 high bug (now)
File: sqlglot_composer/builder_page.py

Claim: A Filter on a true or false column writes the value as text, so the Hive compares a boolean with 'false' and drops the rows the preview kept.

Evidence: CSV `id,ok / 1,true / 2,false`, Filter ok = false. The preview keeps row 2. The M is `each [ok] = "false"` and the Hive is `WHERE ok = 'false'`. The Workbook check on that file reports 'id 2, ok FALSE: the workbook's Table holds this row, and the Hive doesn't give it'. slotText() writes a bare literal only for number columns. workbook_power_query.constant_of documents that it reads M's true and false. mAnswer() can't read a bare true or false back either.

Fix: In slotText, write true or false bare when the column's type is 'true or false'. Accept both in mAnswer's 'value'.

Verifier: confirmed (now): Reproduced. The preview keeps row 2, the M is `each [ok] = "false"` and the Hive is `WHERE ok = 'false'`. The Workbook check reports that the workbook holds 'id 2, ok FALSE' and the Hive doesn't give it. slotText writes a bare literal only for numbers. mAnswer's 'value' branch accepts only quoted text or a number, so both need the change.

### B21-5 medium bug (now)
File: sqlglot_composer/builder_page.py

Claim: Pasted IDs change value: 001 becomes 1, even in quotes, and a long ID is rounded. The filter's Hive then compares a text column with a number.

Evidence: CSV `code` 001 and 002, and again as "001" and "002": the rows show 1 and 2, Filter code = 001 writes `[code] = 1`, and the Hive is `WHERE code = 1`. ID 12345678901234567890 shows as 12345678901200000000. cellValue() calls Number() on any digits, and csvCells() drops whether a cell was quoted. Ticket 21's Stop 6 fixed this only for unchanged cells of an opened workbook, not for pasted rows, the page's main path.

Fix: In cellValue, keep text when digits have a leading zero (other than 0 or 0.x) or when the number isn't a safe integer. Treat a column with any such value as text, so slotText quotes its filter value.

Verifier: confirmed (now): Reproduced. 001, quoted or not, becomes 1, the M is `[code] = 1` and the Hive is `WHERE code = 1`. 12345678901234567890 shows as 12345678901200000000. The Workbook check can't catch it: it said every cell matches, because the source Table was saved with the changed values too. For 001 the likely effect in Hive is a loose match, a text column compared with a number, which I didn't run on Hive. Losing the long ID's digits is plainly wrong.

### B21-6 medium bug (now)
File: sqlglot_composer/builder_page.py

Claim: A division by zero in the preview saves a workbook that neither the Toolbox nor the page can open, while the page says it was saved.

Evidence: New column `60/[@mins]` with a mins of 0, then a Filter. The result Table's cell is written `<v>Infinity</v>`. read_workbook raises a bare `ValueError: invalid literal for int() with base 10: 'Infinity'`, not a refusal. The page refuses its own file with 'Check the value in F3 in Excel.' cellXml writes any JS number as it is, so NaN would go the same way.

Fix: Make formulaValue return UNWORKED (or a blank, as Hive's NULL) when the result isn't finite, and have cellXml never write a non-finite number.

Verifier: confirmed (now): Reproduced with 60/[@mins], mins 0, then a Filter. The page says Saved. read_workbook raises a bare `ValueError: invalid literal for int() with base 10: 'Infinity'`, and the page refuses its own file ('Check the value in C2 in Excel.'). Dividing by zero is ordinary input for a beginner. cellXml writes any JS number unchecked, so NaN would go the same way.

### B21-7 medium bug (now)
File: sqlglot_composer/builder_page.py

Claim: Column names other than letters, digits and _ are accepted but written as unquoted M. The saved workbook then can't be reopened, and with a dash the conversion gives no Hive.

Evidence: Column `run-id`, Filter = 1: the M is `each [run-id] = 1`, the conversion leaves the query out ('its M has - where M has =') and gives no Hive, and reopening is refused. Column `run id`: the conversion works with a <run_id> to fill in, but the page can't reopen its own file ('can't draw the Power Query result near id ] = 1'). Rows pasted from Excel, separated by tabs, become one column named `id<tab>v` with no warning, and that also gives no Hive. The page shows no problem for any of these.

Fix: Hive columns are plain names, so check pasted headers against plain_name and say which to rename. If rows are separated by tabs, read them as tabs. If spaced names stay allowed for Copilot's workbooks, write [#"run id"] and have mReader read that form and the bare spaced one.

Verifier: confirmed (now): Reproduced all three with no problem shown on the page. `run-id`: no Hive ('its M has - where M has ='), and the page can't reopen the file. `run id`: Hive with <run_id> to fill in, and the page can't reopen it. Tab-separated rows become one column named id<tab>v, giving no Hive and a file that can't be reopened. The tab case matters most, since copying cells from Excel gives tabs and the page asks people to paste rows. The conversion does name the first and third failures, so no wrong Hive results.

### B21-8 medium test-gap (now)
File: tests/test_builder_page.py

Claim: No test in the suite runs the page's script, about 1,900 lines of JavaScript that decide what is saved and opened. The per-step conversion tests fill the templates in Python, so they pass whatever the script does.

Evidence: workbook_of() in tests/test_builder_page.py builds each workbook with FormulaWorkbook and filled(), never with workbookPieces, slotText or queryOf. The tests for opening files check that an accept attribute and the string 'DecompressionStream' exist. tests/builder_browser.py is a good check, and passed for me, but pytest doesn't collect it, it needs a person to dump the DOM, and it has no odd names, booleans, zero division or ID cases. The spec only asks for the step list to be read, so this is a gap in the spec too. Findings 1 to 7 all came from about 40 small cases run this way. tests/test_how_tos.py already finds node with shutil.which.

Fix: Keep the per-step tests, and add one that runs the script's save functions under node, as test_how_tos.py runs its script, then converts the bytes. Table-drive it with the cases in these findings. Run builder_browser's flow in headless Chrome where one is installed.

Verifier: confirmed (now): Read tests/test_builder_page.py: workbook_of() builds files with FormulaWorkbook and Python's filled(). The opening tests check only the accept attribute and the strings 'DecompressionStream' and 'deflate-raw'. builder_browser.py isn't collected by pytest and needs a hand-dumped DOM. The spec asked only for the embedded step list to be read, so this is a gap in the spec, not a weakened test. The script already guards `typeof document`, and test_how_tos.py already runs a page's script under node, so testing the save functions there is practical. Write it with the fixes above.

### B21-9 low bug (leave)
File: sqlglot_composer/builder_page.py

Claim: Renaming a pasted table breaks the formulas that read it. Joins and Stacks follow the rename, but formulas don't.

Evidence: New column `XLOOKUP([@job_id],jobs[job_id],jobs[team])`, then renaming jobs to job_list: the shape says 'there is no source Table called jobs' twice. renameSource() updates state.start and answers.other only. Nothing is lost: the page blocks the save until the formula is retyped.

Fix: In renameSource, replace the table's name in each New column's formula, outside quoted text, with the token pattern formulaTokens uses.

Verifier: confirmed (leave): Reproduced: after renaming jobs to job_list, the XLOOKUP shape says 'there is no source Table called jobs' twice and the save is blocked. renameSource changes only state.start and answers.other. Nothing is lost and the message says what is wrong, so this is an inconvenience.

### B21-10 low spec (now)
File: sqlglot_composer/project_9.py

Claim: A Project's admin/builder.html is never refreshed, so after a later Toolbox update it offers the old functions and keeps old bugs. B7 has it come from that Project's Toolbox.

Evidence: add_what_start_makes writes it only `if not (root / BUILDER).exists()`, and test_start_keeps_an_existing_builder holds that. I found no mention of builder.html in checks.py or upgrades.py, so nothing flags an old copy. The page isn't meant to be edited, so there is no user work in it to protect.

Fix: Have project.check() name a builder.html that differs from builder_page(), and have each Upgrade rewrite it. Settle this before Projects hold the version with the bugs above.

Verifier: partly (leave): The facts hold: start() writes builder.html only when it is missing, and nothing in checks.py or upgrades.py mentions it. But this is deliberate and doesn't break B7, which says only that start() and to_9 write it from the Project's Toolbox. test_start_keeps_an_existing_builder and test_to_9_keeps_user_files... both hold that an existing copy is kept. No Example project holds one yet, and 9 isn't released, so no stale copy ships today. It is a policy choice to settle before 9 ships or at the first later Upgrade, and it doesn't block tickets 26 to 33. Having project.check() name a differing copy is the safer half of the fix.

### B21-11 low duplication (now)
File: demo/builder-9.html

Claim: A 2,633-line generated copy of the page is committed, and I found no test tying it to the generator, so it will go stale at the first fix.

Evidence: It equals builder_page() today, compared in Python. I found no test of it in tests/test_builder_page.py, tests/test_table_drawing.py or the test lines I searched. HANDOFF.md links it.

Fix: Delete it once the handoff is read, since start() writes the same page and B7 has main's docs link an example. If it stays, hold it with a 'committed is generated' test.

Verifier: confirmed (now): demo/builder-9.html is tracked, 2,633 lines, and equals builder_page() today (compared in Python). Outside itself only HANDOFF.md refers to demo/, and no test or tool does, so the first builder fix makes it stale. It is harmless and low priority: delete it, with HANDOFF.md's link, in the same commit as the first builder fix. The untracked demo/builder.html is a separate file and should be left alone.

## Area: tests-and-docs

Worth keeping. The test work is mostly honest. I found no new skip or xfail, and no assertion softened to hide a failure in the diffs I read. core/ is untouched. tests/test_upgrades.py passes and covers 95% of the four upgrade files.

67 old Upgrade tests are gone. Nearly all tested the deleted steps up to 8.10 (from 7.1), so removing them follows the settled rule. The surviving 8.11 to 8.13 steps are tested. One small loss is H9.

HANDOFF.md is candid, and both its observations are real. I re-ran five Project copies (a different mix from its five). Each table's carried .hql matched an original byte for byte, and log row counts matched the old logs plus one.

The gaps are what 9 lost from 8.13 while its tickets read "resolved":
- Scheduled runs are missing from the Lineage page and the Lineage state.
- promote() neither logs itself nor keeps the old Prod copy.
- A changed Building block is no longer named as the cause.
- check() passes a Project that was never upgraded.

Fix these before 26, which regenerates the Examples from this code. Before 28, plan what replaces project.py, workflows.py and decisions.py: the Upgrade, onboarding/, lineage/ and even core/tables.py import them.

I did not run the whole suite or look up CI for the merge.

### H1 high spec (now)
File: sqlglot_composer/lineage/effective_logic.py

Claim: HANDOFF observation 1 is real and wider than stated. In 9, Scheduled runs are missing from the Project lineage page and also from the Lineage state. After an Upgrade, every export() prints a false line for each named SELECT of a run, saying it isn't in the Project and telling the user to call remove_table, remove_reference or remove_scheduled_run, which 9's Project doesn't have.

Evidence: files_lineage() (lineage/project_lineage.py:344-372) passes {} for writers and [] for runs. tables_logic() (effective_logic.py:157) reads only table files, while 8.x's project_logic() (line 144) also builds each run. I upgraded copies of intermediate 8.10-8.13 and the in-use 8.10 Project to 9.0: each lineage export said '0 Scheduled runs' although the copies hold 1, 1, 1, 2 and 5. On the 8.13 copy, table.export() printed 'Not recorded, its rows from before kept: daily_team.team_day isn't in the Project, and the registry doesn't mark it removed ... remove_table, remove_reference or remove_scheduled_run', and the same for weekly_team.week_totals. Ticket 18's Comments say ticket 09 'adds them to the page'; it did not. Ticket 18's Done when asks for the pages as 8.7 gave them. HANDOFF's 'and the Prod tables they wrote' applies only to tables with no file of their own.

Fix: Build each scheduled_runs/<name>/ notebook with 9's build_run under stand-ins, once, and feed both files_lineage and tables_logic from it. Decide what a Loop run is built as (today). Test an upgraded Project: the page lists its runs and writers, and export() prints no 'Not recorded' line for a live run.

Verifier: confirmed (now): Reproduced. files_lineage() passes {} for writers and [] for runs, and tables_logic() never reads scheduled_runs/, while 8.x's project_logic() does. I upgraded copies of the 8.13 intermediate, the 8.10 intermediate and the in-use 8.10 Project to 9.0. Each lineage export said '0 Scheduled runs'. On the 8.13 copy, budget_overruns.export() printed the false 'isn't in the Project ... remove_table, remove_reference or remove_scheduled_run' line for daily_team.team_day and weekly_team.week_totals; 9's Project has none of those calls. The false line needs a Lineage state carried over from 8.x, so a Project started in 9 only lacks the runs. Ticket 18's Comments do hand the page to ticket 09, which didn't do it.

### H2 high data-safety (now)
File: sqlglot_composer/tables_9.py

Claim: HANDOFF observation 2 is real: promote() writes nothing to admin/log.csv, which breaks B14. It also overwrites an existing Prod copy without archiving it or saying so. 8.13 archived the old copy, and its check() reported a Prod copy edited by hand.

Evidence: tables_9.py:390-432 has no _log_action call; change() (line 496) and remove() (line 522) have one. In a Project made by project_9.start(), log.csv was identical before and after promote(). I then added a line to tables/mart_prod/job_days.py and promoted again: the line was gone, admin/removed/ held no file, and the output only said 'Wrote tables/mart_prod/job_days.py.' 8.13's behaviour is held by tests/test_promotion.py:203 (archives the old copy) and :209 (check names one edited by hand). tests/test_promote_9.py has neither test and never reads log.csv. Ticket 11's Comments left the log line waiting on 08, and nobody came back to it. This code predates 3b9ee3bc (c7a95fb1).

Fix: In promote(), move each existing copy that differs into admin/removed/, write under put_back_if_refused, and call _log_action(root, 'promote', prod_name, files written). Port the two 8.13 tests and add one for the log row.

Verifier: confirmed (now): Reproduced in a Project made by project_9.start(). admin/log.csv was byte-identical before and after promote(). A line I added by hand to tables/mart_prod/job_days.py was gone after promoting again, admin/removed/ was empty, and check() had said 'Nothing to do'. The output said only 'Wrote ...'. promote() has no _log_action call, unlike change() and remove(). One softening: promote()'s docstring does say 'a prod copy promoted before is written over', so the overwrite is documented, but it is unarchived, unlike 8.13 (tests/test_promotion.py:203 and :209). B14 is broken outright.

### H3 high structure (now)
File: sqlglot_composer/upgrades.py

Claim: Ticket 28 says to delete project.py, workflows.py and decisions.py, but the 8.10-to-9 Upgrade that 9.0 must ship runs through them, and so do most of 9's own modules. Nothing in ticket 28 mentions the Upgrade, so deleting as written breaks project.upgrade().

Evidence: Project.upgrade() calls project.upgrade_in (project.py:3690). upgrades.py's 8.11-8.13 steps import workflows, project or decisions inside functions at lines 389-1104, and upgrade_admin.py:15 imports project and workflows. With sqlglot_composer.workflows made unimportable, project_9.Project(copy of the 8.10 starter).upgrade() stopped with ModuleNotFoundError. Grep also finds the old shell imported by project_9.py, tables_9.py, column_changes.py, scheduled_runs.py, onboarding/ (three files), lineage/ (three files), public.py, running.py, unchecked.py, pivot_filters.py, converting.py and core/tables.py:30 (from ..decisions).

Fix: Before 26, add a ticket or a phase of 28 that moves what 9 uses out of the old shell: the driver upgrade_in, ProjectReport, writes_of, put_back_if_refused, the database settings and the Decision texts. Put the 8.11-8.13 steps and the notebook writers they need in one upgrade-only module. Add to 28's Done when: 'an 8.10 Project still upgrades to 9.0'.

Verifier: confirmed (now): Reproduced: with sqlglot_composer.workflows made unimportable, project_9.Project(copy of the 8.10 starter).upgrade() stopped with ModuleNotFoundError. project_9.upgrade reaches project.upgrade_in, upgrades.py's 8.11 to 8.13 steps import workflows, project and decisions inside functions, and upgrade_admin.py imports them at the top. The grep of 9's modules matches, including core/tables.py:30 importing ..decisions. Ticket 28's Comments cover the Hive reader, workbook and comparison helpers but never the Upgrade. The suite or ticket 27's checks would catch the break, so this is a planning and sizing gap rather than a hidden bug. Settle it before 26 because it changes ticket 28's scope.

### H4 medium bug (now)
File: sqlglot_composer/project_9.py

Claim: 9's Project.check() tells a user whose Project was never upgraded that there is nothing to do. 8.13's check() says the Project is behind and names project.upgrade().

Evidence: With TOOLBOX_VERSION set to 9.0 and an unchanged copy of tests/upgrade_from/8.12/intermediate, print(project_9.Project(copy).check()) printed 'Nothing to do: 0 tables checked.' The 8.9 starter gave the same. project_9.check() never reads admin/project_version.txt, and no test in tests/test_project_check_9.py covers an old Project.

Fix: Have check() compare the recorded version first and name project.upgrade(), sharing project._versions_behind and its wording. Test it on the 8.10 and 8.13 layouts.

Verifier: confirmed (ticket-28): Reproduced with TOOLBOX_VERSION set to 9.0: project_9.Project(copy).check() printed 'Nothing to do: 0 tables checked.' on un-upgraded copies of the 8.10 starter, 8.10 intermediate, 8.13 intermediate and in-use 8.10 Projects. check() never reads admin/project_version.txt. Partly softened because importing the Toolbox still warns that the Project is behind, through project.warn_if_behind. That lives in project.py, which ticket 28 deletes, so both should be carried over together there, before the raise to 9.

### H5 medium bug (now)
File: sqlglot_composer/lineage/effective_logic.py

Claim: In 9 the Lineage state no longer says that a Building block caused a table's change, a feature 8.8 gave and B6 promised to keep.

Evidence: tables_logic() returns ProjectLogic without blocks_of (line 182); project_logic() fills it (line 151), and lineage_state.py:296 uses it to write 'because'. In a 9 Project I recorded the state, edited building_blocks/minutes_per_job.py and recorded again: the row for mart_dev.job_minutes.minutes had change 'own' and because ''. In 8.x tests/test_lineage_state.py:248 holds 'building_block:owner_on_day'. The only 'because' assertion in tests/test_lineage_on_9.py (line 230) is for an inherited change.

Fix: Fill blocks_of from each table file's imports; tables_9's _blocks_read already walks them for promote(). Port the two 8.x tests, one for a dev block and one for a prod block.

Verifier: confirmed (now): Reproduced. In a 9 Project I recorded the state, edited building_blocks/minutes_per_job.py and the_day.py, and recorded again. All three mart_dev.job_minutes columns got change 'own' with because ''. tables_logic() returns ProjectLogic without blocks_of, while project_logic() fills it and lineage_state._changed_row needs it to write 'building_block:<name>'. The blocks still get their own rows and a printed 'Building blocks changed' line, so only the link from a column to its block is lost. B6 promised unchanged behaviour. It fits with H1's fix, as it is the same function.

### H6 medium test-gap (now)
File: tests/test_builder_page.py

Claim: No automated test runs the script that opens workbooks and drawings in the builder (the 788-line builder_open.py). The test module's docstring says tests/builder_browser.py runs it, but that is a manual three-step tool pytest never collects.

Evidence: I made all 27 functions in builder_open.SCRIPT throw at their first line, confirmed the generated page held all 27 throws, and ran tests/test_builder_page.py, tests/test_table_drawing.py and tests/test_onboarding_notebook_9.py: all 35 tests passed. The tests added for opening files only look for text such as 'DecompressionStream' in the script. The repo already runs page scripts in node (tests/test_lineage.py:1019, tests/test_how_tos.py:544).

Fix: Add a node test that calls readWorkbook and editableWorkbook on the three copilot/examples workbooks and compares the Hive after saving, reusing builder_browser.py's EDITS and check. Until then, correct the docstring to say the browser check is run by hand.

Verifier: confirmed (now): Reproduced with a pytest plugin that put a throw at the first line of all 27 functions in builder_open.SCRIPT. The generated page held all 27 throws and test_builder_page.py, test_table_drawing.py and test_onboarding_notebook_9.py still gave 35 passed. builder_browser.py has no test_ name and is a manual tool that needs a browser's saved DOM, yet the test module's docstring reads as if it were automatic. One correction: tests/test_lineage.py:1019 only runs 'node --check', a syntax check; tests/test_how_tos.py does execute a page script in node, so the pattern exists.

### H7 medium bug (now)
File: sqlglot_composer/project.py

Claim: A Project from before 8.10 opened with the new 8.13 Toolbox now gets no import warning. The warning other Projects get still explains what to do for 'a Project made before 8.0', which project.upgrade() now refuses unless it has since reached 8.10.

Evidence: On a copy of tests/upgrade_from/8.9/starter, importing the Toolbox gave 0 warnings, because _versions_behind() (project.py:3792-3800) returns None for any version is_upgradable() refuses. project.check() does say 8.9 'isn't a version an Upgrade starts from. It needs 8.10 or later', but doesn't say to use Toolbox 8.10. On an 8.10 Project the import warning still ends 'A Project made before 8.0 has no such notebook until its first Upgrade'.

Fix: Warn at import for a recorded version older than 8.10 with the same advice upgrade() gives (use Toolbox 8.10 first), say so in check() too, and drop the 'made before 8.0' sentence.

Verifier: confirmed (now): Reproduced. In a copy of the 8.9 starter the import printed no warning, because _versions_behind returns None when is_upgradable is false. check() said only that '8.9' isn't a version an Upgrade starts from and needs 8.10 or later, without the advice to use Toolbox 8.10 first, which upgrade()'s own refusal gives. In the 8.10 starter the import warning still ends with the 'A Project made before 8.0' advice, which can no longer work for such a Project. It is a small wording and guard fix. check() does report the problem, so nothing is silently wrong there.

### H8 low spec (now)
File: .scratch/toolbox-9-build/issues/28-the-old-shell-gone.md

Claim: Tickets 13 and 15 are marked resolved though their first Done-when line, moving converting.py and the workbook modules into onboarding/, was not done. Their Answers admit it, but the leftover work sits only in ticket 28's Comments. So does the missing action for a table's first CREATE, which leaves a new 9 user unable to create a converted table from the notebooks.

Evidence: sqlglot_composer/converting.py, pivot_filters.py and the workbook_*.py files are still at the folder's top. Tickets 13 and 15's Answers say ticket 28 moves them. admin/onboarding.ipynb says: 'If your Dev table doesn't exist yet, stop after the preview. These notebooks have no action to create it in the warehouse.' Ticket 28's Done when lists only the deletions, the renames and the version raise.

Fix: Turn ticket 28's Comments into Done-when lines, or split them out. Make the first-CREATE action its own ticket before 26, since the remade Example projects and the tutorial need it.

Verifier: confirmed (now): converting.py, pivot_filters.py and the workbook_*.py modules are still at the top of sqlglot_composer/, though the first Done-when lines of 13 and 15 say moved. Both Answers defer the move to ticket 28. Ticket 28's Done when has only the deletions, renames, registry and version raise; the moves and the first-CREATE action are only in its Comments. The onboarding notebook text (project_templates.py:845) does tell the user to stop after the preview because there is no action to create the table. The deferral was the coordinator's recorded decision, so this is a ticket-writing gap. The first-CREATE action is the part that matters, and it should be its own ticket.

### H9 low test-gap (ticket-28)
File: tests/test_upgrades.py

Claim: One loss from the old Upgrade tests covered code that still runs: nothing now proves that an UPGRADE mark left above a name in a Workflow notebook survives when a later step rewrites that notebook. The other lost tests I checked went with deleted steps or are covered by the straight-upgrade test.

Evidence: test_a_name_given_under_an_upgrade_mark_stays_given is gone, while _marks_above (upgrades.py:486) is still called at line 394. Coverage of tests/test_upgrades.py shows lines 499 and 501-502, the body that keeps the marks, never run. By contrast, disabling _connection_given and _marks_above together made the straight-upgrade tests fail on the Workflow notebooks, whose connect(...) lines the frozen Examples hold.

Fix: Add one test: an 8.12 Project whose convert notebook has an UPGRADE mark above a filled-in name, upgraded to 8.13, keeps both. If ticket 28 drops marks in archived notebooks altogether, delete the function instead.

Verifier: confirmed (ticket-28): The old test is in 3b9ee3bc's tests/test_upgrades.py:692 and is gone on dev, while _marks_above is still called at upgrades.py:394. I counted its results over the straight-upgrade, 8.11, 8.12 and 8.13 notebook tests: 105 calls, 0 returned a mark. The frozen Projects hold no mark in a names cell, so no other test there would exercise it. Low value: to_9 archives these Workflow notebooks, so the mark matters only for a Project stopping at 8.11 to 8.13.

### H10 low wording (ticket-28)
File: sqlglot_composer/scheduled_runs.py

Claim: Text the user reads mixes 8.13 and 9. help(built.run) switches between 'In a Project of 9' and 'Only 8.13' several times, and 9's lineage page says it was made by project.export_project_lineage(), a method 9's Project doesn't have.

Evidence: scheduled_runs.py:501-552 holds 'This example uses Toolbox 8.13', 'Only 8.13 has this parameter', 'In a Project of 9 each send goes in admin/log.csv', 'Only 8.13 sends Admin statements in a run' and 'In 8.13 only, outside the Loop'. The page text is ABOUT, project_lineage.py:642; the upgraded copies' pages open with it and describe boxes 'with a Table folder'. lineage_state.py:356 also sends 9 users to project.export_lineage_difference(). No notebook start() writes in 9 calls either export, and admin/lineage.ipynb is archived with no replacement.

Fix: In ticket 28, strip the 8.13 halves and name 9's own calls. Decide where a 9 user runs the Project lineage page and the Lineage difference, for example two optional cells in the workbench.

Verifier: confirmed (ticket-28): Read in BuiltRun.run's docstring: 'This example uses Toolbox 8.13', 'Only 8.13 has this parameter', 'In a Project of 9 each send...', 'Only 8.13 sends Admin statements in a run', 'In 8.13 only, outside the Loop'. The page I exported from an upgraded Project opens 'Made by project.export_project_lineage()' and speaks of a Table folder, and the Lineage state line sends users to project.export_lineage_difference(); project_9.Project has neither. The upgrade archived admin/lineage.ipynb, and no notebook in the upgraded admin/ calls either export. The mixed text is a fair result of two shells side by side, so ticket 28 is the place, but it must also decide where a 9 user runs the two exports.

### H11 low wording (now)
File: AGENTS.md

Claim: The standing docs were only partly updated for the early merge. AGENTS.md's wave steps still start from and merge into toolbox-9, and the build map still says the work is never on dev until ticket 33, so an agent resuming the work gets two answers about which branch to use.

Evidence: AGENTS.md section 4 says the instruction to keep off dev 'is superseded', then step 1 says 'From the tip of toolbox-9, make one worktree per ticket' and step 5 'Merge the tickets into toolbox-9 one by one'. .scratch/toolbox-9-build/map.md's opening says 'on the branch toolbox-9 (ticket 01), never on dev until ticket 33'. HANDOFF.md says to use this point on dev as the baseline.

Fix: Choose the branch for tickets 26-33, then change AGENTS.md's steps and the map's opening paragraph to name it.

Verifier: partly (now): The build map's opening does still say 'on the branch toolbox-9 (ticket 01), never on dev until ticket 33', against HANDOFF.md's 'Use this point on dev as the baseline', so that contradiction is real. The AGENTS.md half is overstated: its steps sit under the heading 'How a wave was run', in the past tense, right after a paragraph saying work has stopped, the map is on dev and the keep-off-dev instruction is superseded. The steps are still imperatives naming toolbox-9 and no document names the branch for tickets 26 to 33. A short edit fixes it once the maintainer picks the branch.

