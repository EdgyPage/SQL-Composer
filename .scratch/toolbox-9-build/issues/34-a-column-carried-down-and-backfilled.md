# A column carried down the chain, and backfilled

Type: task
Status: resolved
Blocked by: 09, 12, 18, 22
Size: L
User-facing: yes

## Question

A column added to (or taken out of) a table upstream, carried to every table between it and
the final SELECT that should read it, each table's existing days written again over a range
the user gives, as one action, not a dozen ALTERs and hand rewrites.

The user, 2026-12-20: "I am planning for the case to make an addition to some upstream table
that a final selects selects from. Every time this happens, it's an enormous pain. Also,
assume all table drops on all the tables (my tables are external) purge the physical and meta
data." And, asked whether to add it to 9: "Add it".

## Settled

- Every table of the user's purges on a drop: the action never drops a table or a Partition to
  change a column; it changes columns with ALTER only (`ADD COLUMNS ... CASCADE`, and for a
  column taken out, `REPLACE COLUMNS ... CASCADE`, which keeps the files).
- What the Toolbox has now, kept: `SavedTable.change(...)` over the Admin statements
  (`add_columns`, `change_column`), Effective logic and column lineage (18), the catch-up loop
  and its Run log (09).
- Q1 to Q5 (Comments) as recommended: the user, 2026-12-20, "All as you said."
- The user, 2026-12-20: "I do not want to have to manage tables directly unless absolutely
  necessary. I want tracking and logging built in to table management." So the action is the
  one way a column changes: the user names the column and the tables, never writes an ALTER,
  and the Project keeps the record itself (below).

## Done when

- **One action** on the Project (its name settled in the first phase, beside
  `SavedTable.change(...)`): given the column (its type for a new one), the table that gains
  or loses it, and the final table(s), it finds every table on the lineage between them, and
  shows, before writing anything, each edit: the column's line in each table's file, each
  logic that passes its input's columns through by name gaining the column, each other logic
  marked with a Decision line naming where the column is wanted, and the ALTER for each table
  (`ADD COLUMNS ... CASCADE`; for a column taken out, `REPLACE COLUMNS ... CASCADE`, warning
  when the table's files are text, read by position). A table on the path is left out by name.
  No table and no Partition is ever dropped.
- **The backfill**: given `days_between(first, last)`, it writes the tables in lineage order,
  each History table day by day as of that day, each Rebuilt table once after the History
  tables it reads; a failed day is logged and the next run, and it prints `days = [...]` to
  run again. Nothing is sent until the user runs it; the ALTERs are sent first, in its run.
- **Tracked, never by hand**: each step goes into `admin/log.csv` (B11): the change asked,
  each file edit, each ALTER sent, each day written or failed; the Lineage state is recorded
  as each table's file changes. A change half done (an ALTER sent and days not yet written, or
  a Decision line still waiting for its logic) is what `project.check()` names first, with
  the cell to run next; running the action again with the same column carries on from there,
  sending no ALTER twice.
- `project.check(query)`, naming a new column in a source table someone else owns, names
  this action with the line to run.
- Tests at the seams the spec names: a Project on disk (the Example database's tables, a chain
  of three Saved tables to a final SELECT), the action and its backfill run as a user runs
  them, the log and the check read back; a column taken out; a failed day rerun; a run
  stopped halfway and carried on.

## Files

- The table objects' module, the Project's module, `sqlglot_composer/schedule/` (the backfill
  loop), and their tests; `tests/snapshot/known*.txt` written by the whole suite with
  SNAPSHOT_WRITE=1.

## Comments

- Coordinator, 2026-12-20: questions for the user, each with the recommended answer.
  - Q1 What the action edits: (a) each table's Table line and the ALTER, and it marks each
    table's logic with a Decision line naming where the column is wanted, for the user to
    write; or (b) also writes the column into a logic whose SELECT passes its input's columns
    through by name, marking only the rest. Recommended: (b), every edit shown before it is
    written, nothing sent until the user runs it.
  - Q2 Which tables: from the table that gains the column to the one(s) named, along the
    lineage between them; a table on the path that doesn't need it is left out by name.
    Recommended: as said.
  - Q3 The backfill: an explicit range of days (`days_between(first, last)`), in lineage
    order, each History table written day by day under a Run log, each Rebuilt table written
    once at the end; a failed day prints `days = [...]` to rerun, as the loop does.
    Recommended: as said, with nothing sent until the user runs the backfill's cell.
  - Q4 A column taken out: in this ticket too, by `REPLACE COLUMNS ... CASCADE` (files kept,
    no drop), with a warning that a file format reading by position (text) shifts columns.
    Recommended: yes, in this ticket.
  - Q5 A source table someone else owns gaining a column: `project.check(query)` already
    compares a source's columns with the warehouse (13); it names the new column and offers
    this action. Recommended: yes.

- Coordinator: Files include project_9.py, tables_9.py and a focused module for the action, related schedule, Lineage, Admin and Project record helpers, tests and tools/toolbox_registry.py. Keep the engine unchanged. Design the Project action in the tests phase. Exercise its dry preview, explicit run, pause for Decisions, a later session resuming from recorded steps, and the warehouse source addition suggestion. Never issue a DROP for column changes. Guard against a stale plan, repeated ALTERs after interruption and marking failed sends as successes. Reuse the loop and logs and Lineage records. Limit edits to named tables and supported, unambiguous Python logic.

- Tests phase, 2026-12-21. Settled the public action beside `SavedTable.change`. The first
  cell prints every proposed file edit and ALTER, as `project.build_run` shows a run.
  It makes no change, including to the log. Only the second cell changes anything.

      change = project.change_column("status", "string", from_table="mart.run_history",
                                     to="mart.all_runs")
      change.run(query, execute, days=days_between("2026-09-23", "2026-09-24"))

  Give `to=["mart.all_runs", "mart.other_runs"]` for two final tables. Give
  `leave_out=["mart.other_runs"]` to skip that branch on a path. Carry the column through
  the Saved tables. The final Scheduled run reads the last table with a SELECT, leaving
  its notebook alone. For a column the warehouse added, `project.check(query)` offers
  `project.change_column("status", "string", from_table="ops.job_runs", to="mart.all_runs")`.
  Update the source's local Table reference only. Never send an ALTER for it.
- For removal use `project.change_column("run_id", remove=True, from_table="mart.run_history",
  to="mart.all_runs")`. Refuse a partition column. Show a conditional warning on removals
  that text files read by position and later values can shift. The engine only declares
  ORC and Parquet. Keep it unchanged. REPLACE COLUMNS lists the remaining data columns.
  Use CASCADE on partitioned tables for both changes. No DROP.
- A file edited after preview stops that run before any effect. Pass a named column through
  a plain SELECT in preview() and write(). For a total, show and write an open
  `UPPER_CASE = None  # Decision: ...` naming the input column. Pause before sending
  anything. The user edits both SELECTs and their GROUP BY and answers that Decision with
  True. Check the resulting logic before sending. A fresh Project resumes by repeating the
  two cells. Its check() names the outstanding change first, the Decision file or failed
  table and day, and the cells to run. A failed day prints `days = ["2026-09-23"]` and
  the check gives `change.run(query, execute, days=["2026-09-23"])` for that example.
- Hand-off. Keep a successful ALTER across interruptions. A refused ALTER raises the
  warehouse error and needs a retry. The log of a send by itself cannot prove success.
  Record each changed file and its Lineage state before backfilling. Continue after a
  failed Run day, retry only the missing writes and defer the Rebuilt table until its
  inputs are complete. Tests use the user's callbacks and read the two logs and Lineage
  state. A separate run of the three writes and scheduled SELECT on Example rows produced
  nine runs including the two failures. The 13 new tests fail at the missing action (12)
  and source suggestion (1). Two additional snapshot teardowns cover new Hive and report
  text. Leave them for the whole suite.

- Implementation, 2026-12-21. The preview follows the writes and shows the proposed Python
  lines and ALTERs. The run keeps one outstanding request in `admin/change_column/pending.json`
  beside its Run log. A Decision pauses sends until both SELECTs build and the user answers
  True. Repeat the two cells from check() to resume a changed file, ALTER or missing write.
  A lost reply and a refusal both need DESCRIBE before another ALTER. The refusal test now
  supplies the original warehouse columns. Added tests for a lost reply, an unexpected
  schema, an incomplete Decision and a misplaced Admin statement.
- The action supports a literal columns= dictionary and one checked INSERT per Saved table.
  It refuses to remove columns named by a Key or other table settings. The focused run
  passed 394 tests. All 16 teardown errors were new snapshot text for the whole-suite phase.
  Ruff, tree rules, offline and code audit checks passed.

- Coordinator. The near-test fix may include scheduled_runs.py for a shared callback check and tests/repo/test_dead_code.py solely to document the one engine helper tables._same_type in PRIVATE_SEAMS if no public equivalent exists. Keep the engine unchanged. Give shared shell helpers public module names. Regenerate the gallery with its tool.

- Nearby fix, 2026-12-21. Shared decision_value, file_with_columns_changed and
  check_query_and_execute across the modules that call them. A test now checks that swapped
  callbacks point to change.run(query, execute, days=days) before any Project file changes.
- Documented tables._same_type in PRIVATE_SEAMS. This keeps check_table_reference's exact
  comparison, including spaces in nested types. hive_type_name treats aliases differently
  and leaves some of those spaces in place. The engine is unchanged.
- Regenerated docs/main/examples.html with tools/example_gallery.py. Only the description of the order of project.check() changed.
- Ruff passed. The two previously failing checks, tree rules, offline policy and code audit
  passed (183 tests). The affected files passed 153 tests with 17 snapshot teardown errors
  for the whole-suite phase, including the new callback test. No snapshots were written.

- Spec review fixes, 2026-12-21.
  1. Before a removal, compare DESCRIBE for all affected Saved tables with the complete
     expected columns, order, types and Partitions. A mismatch on the last table prevents
     even the first ALTER. The removal tests use a warehouse with every table and exercise
     an extra column and an interrupted removal that resumes without a second ALTER.
  2. Refuse INSERT_INTO, including only_new_rows. Check each requested History day before
     installing edits, and again after any Decision. An append on just one day also stops
     the change. The refusal explains when an INSERT_OVERWRITE is safe.
  3. Import the tables afresh under each actual Run day. Check both SELECTs and send that
     very write and its checked Session settings. A module-level DAY = run_value(today)
     now gives each requested date.
  4. Compare the proposed dictionary order with the expected columns before installing
     anything. If Partition columns are out of order, the preview explains how to move
     them to the end. No pending change is created.
  5. Keep every input of each write separately from the inputs carrying the column.
     Require the same dependencies in both SELECTs after a Decision and on each day.
     This preserves the preview's checked order and excludes new loops. A test adds
     a dependency on another selected final and verifies that nothing is sent.
  6. Log the write before marking it complete. If saving progress fails, undo the mark
     before the loop continues. A failed Run day holds back the Rebuilt tables. Tests
     interrupt both records and retry only the outstanding write and its reader.
  7. A literal list in SELECT now passes named columns through for additions and removals.

- Standards review fixes, 2026-12-21.
  1. The literal-dictionary refusal explains how to write columns= for either kind of
     table without suggesting change() on a source.
  2. Both table-name possessives use shared.possessive.
  3. Renamed the functions to _checked_reference_columns, _edit_logic and
     _write_history_days to distinguish the result from the actions.
  4. The conditions now use bool(node.args) and not inputs.isdisjoint(found).
  5. Refusals and Lineage records describe rewriting rows or days.
  6. The deliberately misplaced Admin statement's session_settings() now hints Statement.
  7. TableChange.proposed_digest computes the digest in one place.
  8. original_digest, proposed_text, edited_digest and input_digests distinguish the file
     text from its digests. column_inputs and read_tables distinguish the two input lists.
- Verification. Ruff passed. The focused files, nearby Project, Scheduled run, table and
  Lineage tests, tree rules, dead code, offline policy and code audit passed 309 tests.
  All 29 teardown errors were new snapshot text for the whole-suite phase. No snapshots
  were written. The engine and the gallery's public examples were unchanged by this fix.

- Wording fixes, 2026-12-21. [Beginner reader's 12 stops](../reports/34-beginner-reader.md).
  - 1 to 4. The preview includes both ends. Skipping a middle table needs another path
    to each final table. An ALTER changes a Saved table's columns in the warehouse.
    For a source, the Project updates its local Table reference.
  - 5, 8 and 9. Wait for the second cell to pause, then edit both SELECTs in the named
    file. True confirms both give the rows you want. Counting separately by status is
    one example. How to group a total remains the user's Decision. Both SELECTs leave
    out columns supplied by partition=.
  - 6, 10 and 11. The preview gives a runnable second cell with example dates, explains
    the History write for each day and the single whole-table Rebuilt write, and warns
    about old rows under the wrong headings when files are read by position.
  - 7 and 12. The optional source suggestion says to skip the manual edit when using
    the two cells. After an interrupted ALTER, repeat those cells. The Project reads
    DESCRIBE and decides whether the ALTER is still needed.
- Regenerated docs/main/examples.html with tools/example_gallery.py for the optional source suggestion in project.check().
- Verification. Ruff and git diff --check passed. The column change, Project, gallery,
  tree rules, offline policy and code audit tests passed 658 checks. All 30 teardown
  errors were new snapshot text for the whole-suite phase. No snapshots were written.

- Whole-suite import fix, 2026-12-21. Starting Python with lineage.effective_logic,
  lineage.project_lineage or lineage.lineage_state failed while column_changes tried to
  import table_files before project_lineage had finished loading. Both column_changes
  and effective_logic now look up the helpers on the module when they run.
- On sqlglot 30.23.0, each of those three imports and lineage, tables_9, project_9,
  column_changes and schedule.backfill passed in a separate fresh Python process.
  The starter and intermediate Example projects both matched after forced regeneration
  in the tests. Ruff, offline policy and code audit passed. The focused tests passed
  96 checks. All 30 teardown errors were new text for tests/snapshot/known.txt.
  The whole-suite phase writes those snapshots. No Example project or snapshot changed.

- Whole suite, 2026-12-21. Both sqlglot 30.23.0 and 30.34.0 exited with code 0.
  Each passed 11,886 tests and skipped three.
- The suites rewrote `tests/snapshot/known.txt` and `tests/snapshot/known-30.34.0.txt` with `SNAPSHOT_WRITE=1`.

## Answer

Use `project.change_column(..., from_table=..., to=...)` to preview adding a column
or taking one out with `remove=True`. The preview follows Lineage to each final table
and shows every file edit and ALTER. Use `leave_out=` to skip a branch. When a source
gains a column, `project.check(query)` offers the call. Only the local Table reference
changes for that source.

Run `change.run(query, execute, days=days_between(first, last))` to apply the edits.
The Project updates SELECTs that pass columns through by name. For other logic it
pauses for a Decision before sending anything. It checks the remaining columns before
a removal and warns that text files read by position can show values under the wrong
headings. It sends the ALTERs without dropping any table or Partition, then rewrites
each History day and each Rebuilt table once its inputs are ready.

The Project records each step in `admin/log.csv` and updates Lineage as files change.
A failed day leaves later days free to run. The Run log lists the days to retry.
After an interruption, `project.check()` shows the unfinished change first and gives
the cells to resume. The Project checks an uncertain ALTER with DESCRIBE and skips
completed ALTERs and recorded writes.
