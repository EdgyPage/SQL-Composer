# The audits checked: toolbox-9 at 8d4577e6, sqlglot as pinned

All six audits were there. Each fault below was run by me on a started Project (scripts c1.py to c12.py beside this file) unless it says "by reading". P = `project_9.Project(root)`; every path is under `sqlglot_composer/` unless it starts with `tests/` or `tools/`. The repo is unchanged.

## 1. REAL faults, worst first (duplicates merged)

### A. Wrong rows or wrong place, with nothing said

A1. **An edited table file is not read again in the same kernel.** `t = P.table("mart_dev.job_days"); t.export()`; change `count_rows()` to `count_distinct(...)` in the .py; `t.export()`, or `P.table(...).write(execute)`: both give the old Hive. The Lineage state does record the new logic, and the .hql is now newer than the .py, so check() says "Nothing to do". Fix: `tables_9.py` (export, hive, write, create, preview: read afresh, or refuse and say to restart) and `project_9.py` `Project.table`.

A2. **promote() with no usable PROD location_root.** Two forms. (a) `DEV = "mart_dev"`, `PROD = "mart_prod"`, dev `location="/data/x/job_days"`: the prod file gets the same folder. In that session its import is refused ("the same folder as mart_dev.job_days"), but a fresh Python that imports only the prod table sends `CREATE ... mart_prod.job_days ... LOCATION '/data/x/job_days'`. (b) `"location_root": "<PROD_LOCATION_ROOT>"`: the prod file, and the CREATE sent, hold `<PROD_LOCATION_ROOT>/mart_prod.db/job_days`; check() says "Nothing to do". Fix: `tables_9.py` `_check_promoted_from_dev`, a refusal before any file is written. (b) is stop 5 of reports/11-beginner-reader.md.

A3. **promote() misses `from building_blocks import words`.** Table file with `from building_blocks import day` and `day.D`; promote(); edit building_blocks/day.py: `to_hive` of the prod write changes at once, though building_blocks/prod/day.py was written. Fix: `tables_9.py` `_prod_copy_text`, whose regex takes only `building_blocks.<name>`.

A4. **CURRENT_DATE doesn't follow the Run day.** Convert `INSERT OVERWRITE TABLE mart.ev PARTITION (dt) SELECT e.event_id, e.dt FROM ops.job_events e WHERE e.dt = date_sub(current_date, 1)`; build_run(...).run(...) for 2026-09-22 and 2026-09-24: both send `DATE_ADD(CURRENT_DATE, 1 * -1)`, both logged ok, no warning. Against spec story 44, and B5 puts the loop in the Seed's place. Fix: `scheduled_runs.py` `build_run_in` (write the Run day in, or warn). The code that does it, `seeding.py` lines 580 to 618, is deleted by ticket 28: move it out first.

A5. **Values that match no row are sent, and an INSERT OVERWRITE then empties the table.** check() says "Nothing to do" for all four:
- `'<PARM="DAY"/>'` answered `DAY = "'2026-09-24'"`: sends `r.dt = '\'2026-09-24\''`.
- the same tag answered `hivevar("DAY", default="'2026-09-24'")`: sends `SET hivevar:DAY='2026-09-24'` and reads it inside quotes.
- `'${hivevar:run_date}'` that no SET line fills, in the script or as a tag's answer: sent as it is.
- tags A and B answered `hivevar("D", default="'2026-09-23'")` and `hivevar("D", default="'2026-09-24'")`: one `SET hivevar:D=2026-09-24` for both ends of the range, and the same in the .hivevars.
Fix in the shell, as the engine is not to change: `tables_9.py` (`Logic.check_tags_answered`, `exported_hive`, `_send_writes`) and `project_9.py` check(). 8.13's checks are in `decisions.py`, which 28 deletes: move them first.

A6. **A blank left in quotes passes.** `location="<LOCATION>"` left in a filled-in file: check() says "Nothing to do" and create(execute) sends `LOCATION '<LOCATION>'`. Fix: `project_9.py` check() (it reads placeholders in Decision lines alone) and `tables_9.py` create(). One check here would also catch A2(b).

A7. **convert says nothing when it changes or leaves out rows.** (a) `SUM(CASE WHEN r.status = 'FAILED' THEN 1 END)` becomes `count_rows(where=...)`, 0 where the original gave NULL: nothing printed, no mark in the .py. (b) A script that fills rep.stage, reads it, then refills it: the refill is only in stage_rep.original.hql. Opt-outs are not silent: the .py has `# CONVERSION:` above each, they are only not printed. Fix: `onboarding/conversion.py` (`ConvertedQuery.findings` is dropped; later writes go in `without_next_run_writes`).

### B. The user's script or workbook is refused

B1. **A query that reads a converted table and itself, or stacks itself with no CREATE, is refused on a false type clash.** `INSERT OVERWRITE TABLE rep.stage SELECT j.job_id FROM ops.jobs j; INSERT OVERWRITE TABLE rep.main SELECT s.job_id FROM rep.stage s UNION ALL SELECT m.job_id FROM rep.main m` gives "job_id is bigint in its 1st Statement and string in its 2nd". The 8.11 state-based script (STATE_BASED), and the "join on the key alone" and "lowest kept" scripts, stop here too. With a CREATE for each table it converts. Cause proven: `onboarding/conversion.py` `_ConversionTable.write_python` passes `types` under the Dev names while the original tree names rep.stage, and passes no `query` to the first `conversion_columns`, so untold types become "string". With the original names added and the table's own DESCRIBE, both state-based forms converted.

B2. **One statement the engine refuses stops the whole script or workbook.** Three inputs, one cause: Show Values As pivots (fixtures 08 and 10: "sum_of(sum_of(...))"); `... GROUP BY r.job_id, r.status WITH ROLLUP` (the write Guard's refusal); `WHERE r.job_id = r.status` in one of two CREATE ... AS. No message names the script, line or table, and the good tables beside it are not made. Fix: `onboarding/conversion.py` `finish_export`: a refusal with no opt-out should keep that query as an Unchecked statement with REVIEWED, as story 26 says for Hive it can't read, or at least name the statement. A comparison Hive itself refuses should be named, not kept.

B3. **A CREATE of the target above the load of the table it reads.** `CREATE TABLE mart.fails (...); CREATE TABLE mart.failed AS ...; INSERT OVERWRITE TABLE mart.fails SELECT ... FROM mart.failed`: DESCRIBE mart.failed is sent and convert stops; it converts with the first two swapped. Fix: `converting.py` `tables_in_order` (order by first write, not by CREATE). Older than 9.

B4. **A connected workbook whose source isn't in the warehouse.** Fixture 09 with `query=`: the warehouse's raw DESCRIBE error, naming neither the Excel Table nor sources=. Fix: `onboarding/conversion.py` `_add_conversion_sources` (it has the cells in `samples`).

### C. A public call or action does the wrong thing

C1. **`project_files.project_folder` still looks for admin/registry.csv, which 9 doesn't have.** One root, several faults:
- `database_settings("mart_dev")` is refused as "outside a Project" in a new Project, and in one upgraded from 8.13 (tried on tests/upgrade_from/8.13/intermediate; the Upgrade archives registry.csv). An 8.x Building block that calls it stops after the Upgrade.
- a bare `run_execute(unchecked_hive("ALTER ..."), execute)` adds no line to admin/log.csv; it wrote admin_log.md beside the script (ticket 28's O5).
- a Python step is named `mart_dev/lens.py:f`, not `tables/mart_dev/lens.py:f`. That text is in the Lineage state, so fix it before 9 ships.
- the same function is used in `running.py` (972, 1045), `unchecked.py` (1247 to 1296), `table_files.py` 56, `table_logic.py` and `lineage/graph.py` 1668.
Fix: `project_files.py` `project_folder` and `project_root` (find admin/log.csv, as `project_log.enclosing_project_folder` does), and the refusal's text.

C2. **remove() looks only in tables/.** mart_dev.job_days imported by building_blocks/bb.py, or by a run's `# scheduled` cell: moved, not refused. check() then says "Nothing to do". For the run only, a "Not recorded ... weekly" line hints. Fix: `tables_9.py` `_check_no_table_imports`; check() should also name a block or run that doesn't import (`project_9.py`).

C3. **check() misses a loop.** ping.py and pong.py each import the other inside write(): "Nothing to do: 3 tables checked", while the Project page says "project.check() names the logic cell to mend". With the imports at the top, check() gives Python's circular ImportError for each. Fix: `project_9.py` check(), with `loop_lines` of `lineage/project_lineage.py`, which only project.py calls today.

C4. **write(execute) of a Python step alone sends, prints and logs nothing.** A step in a list is passed over in the same way (by reading). Fix: `tables_9.py` `_send_writes`.

C5. **t.lineage() drops Session settings.** A file with `session_settings()` giving map_joins: the page says each Statement has its Session settings, and shows none. Fix: `tables_9.py` `lineage()`, which passes empty lists.

C6. **A Copilot script's `-- Pivot filter: slicer status` is passed over**: no Decision, nothing printed. Copilot file 24 says it is "marked so convert asks you what to do with it". Fix: `onboarding/conversion.py`, with `pivot_filters_in`; or change files 20 and 24 in ticket 31.

C7. **Tables per value left behind.** Fixture 05 with `{"status": "tables"}`, then `"fold"`: pivot_blank, pivot_failed, pivot_success and pivot_test stay beside pivot, and nothing says to remove them. Fix: `onboarding/workbook.py`.

C8. **add_table("mart_dev.x") writes `location="<LOCATION>"`** though DEV has a location_root, which convert uses. Fix: `onboarding/adding.py` `_saved_table_text`.

C9. **Bad values for KIND and WRITE pass.** `KIND = "daily"`, `WRITE = "sometimes"`: "Nothing to do". Also `WRITE = "new_rows"` on a converted append leaves a plain INSERT INTO; the file's docs say to edit write(), but check() could name it. Fix: `project_9.py` check().

### D. Refusals and texts

D1. Bare Python errors: `convert(..., staging=["a.b"])` or `rename=["a.b"]` (AttributeError); `convert("x", file="runs.xlsx")` or `files=["runs.xlsx"]` (UnicodeDecodeError; should name convert_workbook); `P.write_decision("mart_dev.slo", "KIND", "history")` with no such file (FileNotFoundError). Fix: `onboarding/conversion.py`, `project_9.py`.
D2. `convert("mart.spare", hive)` is told to write "ops.job_events", which is refused in the same way. Fix: `onboarding/conversion.py`.
D3. Messages naming calls 9 lacks: `lineage/lineage_state.py` 423, `lineage/lineage_difference.py` 154, `lineage/project_lineage.py` 779, 1092 and the loop text, `lineage/effective_logic.py` 53, `project_shared.py` 81, `project_files.py` 392 to 396, `project_making.py` 152 and 231, `scheduled_runs.py` 791, `unchecked.py` 563, `core/refusals.py` 791, `converting.py` 1920, script_tag's "Give TAGS, or the convert notebook's decisions cell"; docstring examples in `project_databases.py`, `running.py`, `table_logic.py`, `schedule/logs.py`. Partly ticket 28's O8 and H10.
D4. admin/onboarding.ipynb says "Run `print(project.check())` in a new cell"; the workbench has none. Fix: `project_templates.py` 845.
D5. An unreadable `CREATE TABLE mart.a AS SELECT IF(AND(...))` in a script is refused as "This statement has no table to write". Stopping is by design (ticket 13, 14); the reason is wrong. Fix: `check_conversion_statements`.
D6. `export()` of a write() giving a SELECT names export_hive(). Fix: `tables_9.py` / `project_shared.py` `writes_of`.
D7. With lineage_state.csv locked, remove() (and promote()) end "Export the table again once it is fixed." Fix: `tables_9.py`, the `fix=` argument.
D8. `Project("admin").check()` says "Nothing to do: 0 tables checked." Fix: `project_9.py`.
D9. The docstring "mart_dev.fails, converted from ops.fails." names a table that doesn't exist, for a Final query. Fix: `onboarding/conversion.py` `write_python`, `origin`.
D10. By reading: the Workbook check counts a PivotTable's extra Hive rows as differences but not as differing cells (`workbook_check.py`, `_compare_pivot` and `_final_lines`), so it can say "15 of 15 cells match ... below, 10 differences". Older than 9; I did not rebuild the audit's Table input.
D11. A script with `SET hivevar:x=1;` prints sqlglot's own "contains unsupported syntax" line. Older than 9, says the audit.
D12. A gap in a test: `tests/test_html_page.py` `toolbox_files()` globs only the top folder, so 36 files in subfolders go unread. Use rglob.

## 2. BY DESIGN, or NOT REAL

- An edited Building block not named by check(): B13 lists only "a .hql older than its .py". BY DESIGN.
- `ANALYZE TABLE` at a script's end stops convert, naming its line: ticket 13, "Unsupported statements ... stop". BY DESIGN.
- The first compare of a Newest-version table lists version 5 against 4: true, as B5 took the Seed out, so dev starts empty. BY DESIGN; a line saying so would help.
- create() and write() go ahead with KIND, REVIEWED or COLUMN_n_TYPE open (reproduced: `w STRING` created): ticket 40 left it to the maintainer.
- promote() of a table before the dev table it reads: writes and says which to promote first. BY DESIGN.
- One Hivevar twice in at_least(...) written by hand is refused; only tags reach A5's fourth case.
- Not faults, but do them before deleting a file: location_under's test (tests/test_decisions_for_every_table.py) and the Final query proposal test (tests/test_write_decision.py) move to tests/test_convert_9.py; the five seed_copy tests, the four export_lineage tests of tests/test_self_read.py and the newest-version write tests stay. Dead once 28 is done: proposed_write_of_hive, proposed_kind_of_hive, newest_version_of_hive, with_write_answered, day_on_column.

## 3. Ports that stand, by the 9 test file they belong in

"(after X)" waits on that fault's fix. "KEEP" is an old test kept with 9's setup. I looked for each by test name and keyword in the 9 tests and found none that holds it; I did not read every 9 test body.

**tests/test_admin_9.py**: start() refuses a folder with any of its parts; refuses inside a Project; run again says what it added or that nothing lacks (today's test takes either result); what start() prints; warehouse.py's seven tests KEEP; each notebook's connect line, setup cells ending in a newline, CONNECT_LINES KEEP; no notebook asks for a cell of your own (after D4); a bare send is one line of admin/log.csv (after C1); the workbench's lineage calls (ticket 28).
**tests/test_project_9.py**: a half-done list's note and its refused lists; the Reference sheet's two-column condition and array<string>; refreshing a missing table refused; remove_block past a damaged notebook; new_block's file filled in imports; write_decision on a missing table (after D1); database_settings and an unnamed or non-text setting (after C1; the second KEEP).
**tests/test_project_check_9.py**: a blank in quotes (after A6); no write(), or one needing an argument; a loop of two, and a self-read not called one (after C3); bad KIND or WRITE (after C9).
**tests/test_add_table_9.py**: class.jobs; outside a Project; no connection; the Template filled in for a table with no Partitions writes, previews and checks clear; location under DEV's root (after C8).
**tests/test_table_methods.py**: write() refuses Session settings, text, None, [], a SELECT, sending nothing; export() of the same (after D6); an edited file (after A1); a Python step in write() and in the .hql (after C4, C1); Session settings in lineage() (after C5); a self-reading table written from the rows it held, FROM and JOIN in one test.
**tests/test_change_and_remove_9.py**: remove() refused when a table, a block or a run imports it (first part now, the rest after C2); a locked lineage_state.csv never fails export, promote, remove or the sheet.
**tests/test_promote_9.py**: `from building_blocks import x` (after A3); PROD's root missing or unfilled (after A2); open Decision lines (after the user's word); a prod location set by hand (same); the order hint; a removed prod copy isn't called edited; a dev block edited reaches prod only on promote.
**tests/test_convert_9.py**: DEV or its location_root unfilled; no connection; Hive given twice or not at all; names refused; staging= (keep, fold, its refusals) and files=[], both with no 9 test; the name clashes and two-script loops as one parametrized test; overwrite= bad values and a partly answered OVERWRITE; staging, rename as lists (after D1); a comment above TRUNCATE and MSCK REPAIR; a table read before it is written; SET lines kept to their own table; later overwrites; CTEs of one name; self MAX(id) insert; one unreadable statement beside a good one; the Key proposals; opt-outs marked; KIND and WRITE per write shape; Final queries F1 to F4; a middle SELECT refused; tag cases (staging tag, FROM tag, 5-3, hivevar answers sent, SET hivevar); the four values (after A5); six staging tables, unique proposal, a name taken; newest-version conversions (the refused two after B1); state-based, left-out writes (after B1, A7); CREATE order (after B3); ROLLUP (after B2).
**Kept as their own files, setup changed to onboarding.convert**: the 56 shapes, typed-in rows, pasted Hive (tests/test_conversions.py); the implicit conversions (tests/test_batches.py); tests/test_conversion_chart.py; tests/test_calculation_types.py; the engine tests of tests/test_hivevars.py and tests/test_script_tags.py.
**tests/test_convert_workbook_9.py**: P1 printed totals and marks; P2 refusals; P3 two sources in two Databases, with rows; P4 (after B4); P5 (after C6); P6 a final with a name to fill in; P7 the count of tables, better printed; P8 each filter choice's rows; P9 (after C7); P11 a partitioned source; P12 the Workbook check's words, and only DESCRIBE and SHOW PARTITIONS sent; P13 Show Values As (after B2). P10 is the promote port.
**tests/test_compare_9.py**: a repeated Key fails, a kept one passes; Hivevar answers filled in. First move the helpers `warehouse` and `sending` out of tests/test_compare_step.py: tests/test_compare_9.py and tests/test_onboarding_notebook_9.py import them.
**tests/test_scheduled_runs_9.py**: the Days cell as made gives today alone; a second run_log() appends under one header, and done() with no failure; run_log() outside a run; results[day] in the prints; a name taken; names refused; collating passes over a run with no log; the printed days line pasted and rerun; hivevars= wrong value or name; a self-reader built once, two in a loop refused; CURRENT_DATE (after A4).
**tests/test_lineage_on_9.py**: a run writing nothing to the state; a loop drawn red, a self-read not; two runs writing one table; a run built with its defaults and leave_out=, and Setup imports passed over; a changed Building block in the difference's words; two differences in one second; two recordings in one second KEEP; export_hive(statement) records nothing KEEP; no recording yet (after D3).
**A journeys file on tools/workflow_warehouse.py**: convert, create, write, compare, promote, one parametrized test over the old journeys' scripts, with tags, Run values, PARAM_SCRIPTS and the newest-version script. No 9 test writes a converted table's rows. This one matters most.
**tests/repo**: every project., onboarding. and table call quoted in the docs, Copilot files and Toolbox texts exists and takes its keywords (after D3; docs half after 29 and 31); the README's Templates list KEEP (29).

Not worth holding: "a list of names records once" (I counted one recording; low value); "a table a run writes keeps its rows while the run doesn't build" (tests/test_lineage_on_9.py::test_a_scheduled_run_that_doesnt_build_keeps_its_rows_and_is_named_with_why holds the rule for a run's rows; add one assert for a table only it writes); the separate no-connection tests of test_run_workflow and the journeys (one each in add_table and convert is enough).

## 4. Not settled

For the user:
1. promote() with open Decision lines: refuse as 8.x did, or name them? It copies `KIND = None  # Decision:` in silence; check() then names the prod file too. No ticket settles it.
2. promote() again writes over a location= set by hand in the prod file (old copy archived). The advice "make it in its dev file too" can't work. Stop 7 of reports/11-beginner-reader.md.
3. promote() after a failed compare says nothing (reproduced); 8.10 warned.
4. Converting unchanged Hive again asks OVERWRITE for all four files (reproduced). Ticket 13 says only "8.12's per-file OVERWRITE".
5. No Key proposed or mentioned by add_table for a source, nor said when convert finds none. Story 2 lists the Key in a source's file.
6. Nothing archives a Scheduled run, and export_run_lineage, export_run_hive and describe_logic have no successor. I found no note that cuts them.

Not checked by me: most ports the audits call "tried, right" were taken from them. I re-ran the start(), add_table, convert, remove and promote refusals, the bad write() values, the newest-version by MAX, the self-join, the .xls and bad workbook refusals, the tag 5-3 and the duplicate name. I did not run journeys with PARAM_SCRIPTS, and I read the 8.13 claims without running 8.13's shell.
