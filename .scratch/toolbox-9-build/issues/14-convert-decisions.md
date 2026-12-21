# Convert's Decisions in the table's file

Type: task
Status: resolved
Blocked by: 13
Size: M

## Question

What convert asks of the user, answered in the file.

## Settled

B4; planning 07 Q3; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- A Script tag answered as a Decision line, such as `PERIOD_END = run_value(period_end)`; an unnamed column a Decision with a name proposed (8.12); Hive it can't read an Unchecked statement.
- Each printed as waiting, and named by `check()`.

## Files

- `sqlglot_composer/onboarding/` (convert's Decisions)
- tests

## Comments

- Coordinator, from ticket 09. Test a file imported once, then built on two Run days and
  with an explicit override. An eager `run_value(period_end)` at import loses the Run day.
  Keep the B4 spelling and the engine unchanged. The Script tag readers already accept a
  function and call it each time the Statement is built.

- Coordinator: Files include the shared conversion helpers in converting.py and project.py, 9 Decision reading in project_9.py, tables_9.py, and the registry if needed. Keep one Hive reader and no legacy or daily imports of onboarding. Generate importable table files with B4 spelling and run values resolved per build, waiting Decisions that check() names and a working proposal for an unnamed column. Preserve original Hive for 16. Leave the engine untouched. Exercise the Project and Scheduled run seams, including bare and quoted tags. Ticket 15 will use the same 13 path for workbooks.

- Tests phase, 14. In `tests/test_convert_9.py` the refusal of all Script tags gives way
  to five cases through `onboarding.convert`, `Project.check()` and the Saved table.
  Print each open Decision line as check() does, with the table file and what waits.
  Keep the original Hive beside the table, including its tags and unnamed expression.
- Script tags. A bare MINUTES and LIMIT_ID can be answered separately as Hive text
  with `project.write_decision`. For the Scheduled run the user defines period_end()
  returning today() above the Decision lines and edits them to
  `PERIOD_END = run_value(period_end)` and `LABEL = run_value(period_end)`.
  The file needs run_value in scope for this spelling. One import must give both
  `dt = '2026-09-23'` and `label = 'day-2026-09-23'`, then the 24th, then the
  30th when build_run gets `run_values={"period_end": "2026-09-30"}`.
  Keep the existing restriction on one tag name used both bare and quoted.
- Unnamed column. Show the 8.12 proposal sum_minutes for the second SELECT item,
  SUM(e.minutes), on the waiting line. Use it in CREATE and AS until the answer,
  then use the single edited name total_minutes in both on a fresh import and export.
  The test gets the Decision name from check() so the spelling is open.
- Unchecked statement. Keep a LATERAL VIEW and a SELECT ending in `WHERE (` as
  Unchecked statements in the file, with their original Hive and a waiting review
  line naming the Unchecked statement. A type question alone misses the review.
  Avoid guessing columns for input the parser could not read.
- Red at sqlglot 30.23.0 with `-n 0`. The 25 other cases passed. Both tag queries
  are refused, the sum and LATERAL VIEW lack their waiting lines, and the unreadable
  SELECT is refused. All five also give unknown snapshot teardowns for the whole-suite
  phase. Ruff, offline policy and code audit passed. No snapshots written.

- Implementation, 14. Script tag Decisions feed TAGS under the original names for 16.
  The table file imports script_tag_function as run_value to keep the callable until
  script_tag or tag_text builds each Statement. Tagged CTEs build inside the function.
  The shared 8.12 naming pass carries each proposed name and its Decision through AS,
  CTE reads and the SavedTable columns. An Unchecked statement gets its own REVIEWED
  line, separate from type questions. A single SELECT the parser cannot read waits on
  COLUMNS too. Its file explains the marker, create and write refuse it, and the export
  and drawing show preview only. Unreadable scripts with no safe target still stop.
- At sqlglot 30.23.0, 534 test bodies passed across test_convert_9, test_converting,
  test_script_tags, test_unnamed_columns_are_decisions and the standard, Toolbox,
  offline policy and code audit checks. Nine snapshot teardowns in test_convert_9
  await the whole-suite run. Ruff and git diff --check passed. No snapshots written.

- Nearby fix, 14. The dead-code check missed script_tag_function and script_tag_answers
  in the single lines convert writes. A direct test now checks that TAGS keeps the
  function without calling it, keeps empty text and uses the original Script tag name
  in each waiting marker. No production change or exception to the check was needed.
- At sqlglot 30.23.0 the conversion test bodies, dead-code, offline policy and code audit
  checks passed. The same nine snapshot teardown errors in test_convert_9 await the
  whole-suite phase. Ruff and git diff --check passed. No snapshots written.

- Review fix, Spec 1. The reader of a Saved table kept c._c1 and the reader of a CTE
  missed an unqualified _c1. The naming pass now follows a unique source and carries
  earlier tables' proposed names. A reader imports the source file's Decision so a
  fresh import after one answer changes its SELECT, WHERE and Saved table too.
- Spec 2. An Unchecked statement lost unnamed outputs. Keep the SELECT order and each
  proposal in the Saved table, asking for unknown types. The Unchecked Hive fills the
  table by place and still waits for review. Tests put x + 1 first and last.
- Spec 3. SET before an unreadable SELECT lost its target. Count the statements other
  than SET when deciding whether the SELECT is alone and keep its Session settings.
  COLUMNS and REVIEWED still wait. The test checks the SET after answering COLUMNS.
- Spec 4. A SET-only tag had no Decision and tagged settings froze at import. SET now
  shares tag discovery with the file and session_settings() builds its values on each
  call. One import on two Run days fills the same bare or quoted tag in a SET, a
  static Partition and WHERE. A SET-only tag also takes a Project answer.
- Spec 5. A Script tag in LIMIT was passed as a row count. Keep the query as an
  Unchecked statement when LIMIT has no literal integer. The tag and review both
  wait and the answered LIMIT reaches preview and export.
- Review fix, Standards 1. The Script tag binding hid the ordinary run_value. The file
  explains how PERIOD_END = run_value(period_end) stores the function, then imports
  the Toolbox's run_value for the logic. Tests build Columns with and without arguments.
- Standards 2. The converter and Project now use one Decision name pattern.
- Standards 3. The function changing the conversion is named _add_column_decisions.
- Standards 4. The tag answer hints name Hive text, a function or a Hivevar, with None
  on input. The test function that fails on an early call returns NoReturn.
- Standards 5. Each proposal carries its Decision name from the naming pass. The file
  uses that name directly, so it no longer numbers the same lines independently.
- Checks at sqlglot 30.23.0. All 580 bodies passed in the conversion, Project and repo
  checks including standards, dead code, offline policy and code audit. All 640 bodies
  passed in the overlapping conversion and 8.13 compatibility run, including both
  column orders and both tag forms. Its 19 snapshot teardown errors in test_convert_9
  await the whole-suite phase. Ruff and git diff --check passed. No snapshots written.

- Wording, 14. [Beginner reader's eight stops](../reports/14-beginner-reader.md).
  For 1 to 5, convert shows the Script tag as Hive and how to quote each date.
  The file shows a no-argument period_end() returning today() for the Run day.
  Answer between the two run_value imports in the .py. The first keeps the function
  for each Statement and the second builds Columns. check() and write_decision's
  help distinguish fixed values from calls written directly in the file.
- For 6, NAME counts unnamed SELECT items and TYPE counts every Saved table column.
  For 7 and 8, check both copies of Unchecked Hive in converted() and write().
  Repair both or correct the input and convert again. Give COLUMNS the output
  names and Hive types in SELECT order. The tests build the example on two Run
  days and an override, and check the repaired preview and two-column export.
- At sqlglot 30.23.0, 275 test bodies passed across conversion, Project, add_table,
  gallery, standards, offline policy and code audit. All 24 teardown errors were
  unfamiliar snapshots (20 conversion, 4 Project check) for the whole-suite phase.
  No snapshots written. The gallery was current. Ruff and git diff --check passed.

- Whole suite, 14. Both runs exited 0 with 11,833 passed and 3 skipped apiece.
- sqlglot 30.23.0 wrote `tests/snapshot/known.txt` with `SNAPSHOT_WRITE=1`.
- sqlglot 30.34.0 wrote `tests/snapshot/known-30.34.0.txt` with `SNAPSHOT_WRITE=1`.

## Answer

`convert` prints each waiting Decision line with its table file. `Project.check()`
names the same lines until the user answers them.

- A Script tag takes fixed Hive text or a line such as
  `PERIOD_END = run_value(period_end)`. Each build uses that Run day's value or
  an explicit override, even when the Scheduled run imports the file only once.
- An unnamed column gets a proposed name such as `sum_minutes`. One answer
  changes the SELECT alias, the Saved table and the queries that read it.
- Hive the converter cannot read stays in an Unchecked statement with its own
  `REVIEWED` Decision. If the output columns are unknown, the export shows only
  a preview until the user gives `COLUMNS` the names and Hive types in order.
  The original Hive stays beside the table file.
