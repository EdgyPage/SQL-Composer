# After the Upgrade, each action says what is true

Type: task
Status: resolved
Blocked by: 82, 89
Size: L

## Question

From the second messy Upgrade round (ticket 83, 2026-12-25), on the code tickets 72 to 89 left:
what the calls of 9 itself say or leave out, on tables that came from 8.10 and on new ones.

## Settled

By the coordinator, 2026-12-25.

- `project.check(query)` compares each Saved table's own columns, names and types, with the
  warehouse's, with one comparison shared with `older_rows`, and gives the ALTER to run where
  one is enough.
- A line that tells the user to drop a table is printed only where no ALTER would do.
- Nothing here changes what a write sends.

## What was found

In the order to build them. Each was run by a tester and again by one who tried to refute it.

- **A column added in dev and promoted never reaches the prod table, and nothing says so.** I
  ran it from a clean copy. promote() and create(execute) say nothing of the column. create()
  points to project.check(query), which says 'Nothing to do: 17 tables checked.' DESCRIBE still
  shows 4 columns while the prod write selects 5. The stand-in warehouse stored 5-value rows in
  a 4-column table; Hive would refuse that INSERT, so the next unattended prod run stops.
  change() on the prod table is refused with advice that doesn't help. 8.10's promote didn't add
  the column either, but I ran its admin/check_references.ipynb after the same steps and it said
  'mart.region_days differs from its Table reference ... customers isn't in the table'. The
  change notes say check(query) compares source tables only. No how-to names the step after
  promoting again. Two things do find it, if you already suspect it:
  check_table_reference(project.table("mart.region_days"), query=query) names the column, and a
  *Where:* sqlglot_composer/project.py:721 _compared_with_the_warehouse compares a Saved table's
  file format only, not its columns; sqlglot_composer/saved_tables.py:1585 refuses without
  naming admin.add_columns; promote() at saved_tables.py:664 is silent. *The fix:* In
  project.py's _file_format_lines, which already sends DESCRIBE FORMATTED for each Saved table,
  compare the columns too, with how_they_differ in onboarding/older_rows.py. Skip a converted
  table that _lines_of_other_columns already names. For columns the warehouse lacks, print
  run_execute(admin.add_columns(project.table("mart.region_days"), query=query), execute); for a
  rename or a retype, name admin.change_column. Name admin.add_columns in the refusal in
  _add_columns_step as well, for a column the file has and the warehouse doesn't. A line from
  promote() is optional once check(query) says it.
- A column renamed or retyped in dev and promoted is as silent as an added one. I ran
  change(rename={'amount': 'amt'}), then change(retype={'amt': 'string'}), on
  mart_dev.order_days, then promoted it and region_days. The warehouse's mart.order_days still
  had amount double while its file said amt string. project.check(query) said nothing of that
  table, and mart.region_days' write failed on 'Unknown column: amt'. It has the same cause and
  place as finding 1, so that fix should compare names and types, not only missing columns.
- **For a converted table that gained a column, check(query) says to drop the prod table and
  gives code that can't run.** Confirmed. After change(add_columns), the SELECT edit, a write
  and promote(), check(query) says mart.late_orders_teamx 'has to be dropped and made again',
  and gives code that reads original.status. Run as printed it stops at its first query,
  'Unknown column: status', with nothing dropped, so no rows are lost. But the user is told of a
  drop that isn't needed and has no step that works. One admin.add_columns ALTER settled it, and
  check(query) then said 'Nothing to do'. 8.10 had no such line. I didn't run the finder's
  second case, a column added in 8.10 and never added in the warehouse. *Where:*
  sqlglot_composer/onboarding/older_rows.py:310 _to_write_again, called through
  onboarding/older_conversions.py:1342 _lines_of_other_columns, for any difference in columns.
  *The fix:* In line_of_other_columns (onboarding/older_rows.py), when the only difference is
  columns the file has after the table's other data columns and the warehouse lacks, give
  run_execute(admin.add_columns(project.table(...), query=query), execute) in place of
  _to_write_again. Leave the drop for a different order, type or Partition. Share this with
  finding 1's new line, so both say the same.
- **How-to 28's git revert fails once anything has run on 9.0.** Confirmed both ways after one
  Scheduled run. With admin/log.csv not committed: 'Your local changes ... would be overwritten
  by merge ... revert failed'. Committed: 'CONFLICT (modify/delete): admin/log.csv', and the
  revert is left half done. The how-to itself says to run each Scheduled run once by hand and to
  commit the log, so this is the normal state when someone goes back. The page gives no next
  step. Copying the folder back still works. *Where:*
  worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py:221. *The fix:* Not
  the finder's command: in Windows cmd the ^ is an escape character, so <commit>^..HEAD becomes
  <commit>..HEAD and would leave the Upgrade in, and I'd expect a merge commit in the range to
  stop the revert too. Neither of those two was run. Write instead: git restore --source=<the
  Upgrade's commit>~1 --staged --worktree . then git clean -nd, git clean -fd and a commit. I
  ran that with a committed log line, an uncommitted one and an untracked file present: exit 0,
  no difference from the commit before the Upgrade, and 8.10's daily_prod then ran to its end.
  The page's existing warning to copy newer work out first covers what this takes away.
  *Settled:* a commit range that holds a merge must work too: try it.
- **After a Building block is edited, project.check() says 'Nothing to do' while other tables'
  .hql hold the old logic.** Confirmed. With the block edited, check() says 'Nothing to do: 17
  tables checked.' It says so again after order_days alone is exported, while order_log.hql
  lacks the new rule and order_log's write() has it. 8.10 after the same edit said 'The Lineage
  state is behind: 11 columns' logic differs ...', naming the four tables. The README promises
  that check names each .hql that isn't what export() writes now. The change notes say only 'a
  .hql older than its .py', and how-to 5 on Building blocks doesn't mention export at all. A
  scheduler that runs the .hql goes on with the old logic. *Where:*
  sqlglot_composer/project.py:702 _older_hql_lines looks at a .hql only when the table's own .py
  is over a minute newer; a Building block's time is never read. *The fix:* In project.py's
  _older_hql_lines, compare the .hql's time with the newest of the table's .py and the files
  blocks_read(self.root, path, with_prod_copies=True) gives. with_prod_copies=True matters: by
  default blocks_read leaves out building_blocks/prod/, so prod tables would stay unnamed. Keep
  the time test, as a .hql that holds dates would otherwise be named every day. Have the line
  name the block when it is the newer file.
- A stale .hql is never named in a fresh clone. I edited tables/mart_dev/order_days.py without
  exporting, then gave every file in tables/ the same time, as git clone does. project.check()
  said 'Nothing to do: 17 tables checked' while the .hql lacked the edit. The one-minute time
  test in _older_hql_lines (project.py) skips the comparison, so a colleague, or the computer
  the scheduler runs on, never sees the line. It is minor, as the computer where the edit was
  made does name it. Comparing the Hive whatever the times would name every .hql that holds
  dates each day, so a fix needs today() stood in for as well. *Settled:* do it if it comes with
  the fix above at no cost to a file that holds dates; else say so and leave it.
- **Promoting again leaves the prod table's old .hql in place without a word.** Confirmed. After
  promoting again, tables/mart/order_days.py has the new logic and tables/mart/order_days.hql
  the old one. promote() lists every file it moved and wrote, and doesn't mention the .hql. In
  8.10 I saw promote move mart__order_days.hql to admin/removed/, so a job running it stopped
  instead of writing old numbers. The checklist's own box has the user point a scheduler at this
  .hql. check() is silent for the first minute, then names the full path; its
  order_days.export() is ambiguous, but the path in the line isn't. Neither README section 8 nor
  how-to 8's promote step says to export the prod copy. *Where:*
  sqlglot_composer/saved_tables.py:713-718: promote() writes the .py and the Building blocks
  only, through _write_prod_copies. *The fix:* In promote(), when the prod copy's .hql is there
  and _is_its_hive says it isn't the table's Hive, print: 'tables/mart/order_days.hql still
  holds the Hive from before: run project.table("mart.order_days").export().' Use the
  project.table(...) form in _older_hql_lines too.
- **9.0's promote() says a run that leaves the dev table out "still writes" it, and the line it
  gives stops the run.** Reproduced. The run works as it was. Changed as told, build_run refuses
  leave_out=['sales.order_days'], as the build wouldn't add its writes, so the run exits 1 and
  writes nothing. leave_out= is documented in 8.10, so an upgraded run can hold it. I also saw
  'still writes' said of a run that only reads the table through project.table_reference(...).
  8.10's promote gave no such line. *Where:* sqlglot_composer/saved_tables.py:1367-1376
  (_scheduled_runs_to_change takes any quoted name for a write). *The fix:* In
  saved_tables._scheduled_runs_to_change, pass over a name that stands inside leave_out=. For
  one in table_reference(...), say 'still reads', since changing it is the user's choice.
- **project.change_column edits prod files first, so scheduled runs stop until the change is
  finished.** Confirmed. After change.run paused, daily_prod stopped at Build with
  'INSERT_OVERWRITE(region_days): it leaves out channel', and dev_refresh stopped the same way
  on order_days. But this is a new, optional tool. The stop is loud and sends nothing, and the
  pause and project.check() both say the column still waits and how to finish or cancel. 8.10 is
  no better on a half-made change: with the column added to references/mart__region_days.py
  alone, its daily_prod stops with the same refusal. What is wrong in 9.0 is its own suggestion.
  project.check(query) prints a ready call whose to= lists prod copies beside dev tables, while
  the README says to edit the dev file, never the copy, and promote again. Nothing says that
  runs over those tables stop meanwhile. *Where:* sqlglot_composer/column_changes.py: change.run
  writes every table's file before the first pause (the pause text is at lines 256 and 818); the
  suggested to= list comes from source_suggestions, called at sqlglot_composer/project.py:771.
  *The fix:* In column_changes.source_suggestions, leave the Prod Database's tables out of to=
  when their dev table is in it. Add one sentence to Progress.instructions: 'Until this is
  finished or cancelled, a Scheduled run that writes these tables stops.' Listing the runs by
  name isn't needed. This relies on finding 1's fix, so that promoting the dev table then says
  the prod table needs the column.
- **Halfway through a rename, check() first offers to convert the table again or silence its
  check for good.** Confirmed for the rename, and also while a change_column waits on a
  converted table. The first long line offers RIGHT_AS_IT_IS = True or onboarding.convert(...),
  though the write() only fails to build because the SELECT isn't edited yet. In the rename case
  the helpful line comes right after it. With change_column the pending line comes first, so
  there the bad line is only noise. Nothing is lost by itself: convert stops before it
  overwrites. 8.10's check had no such line. *Where:*
  sqlglot_composer/onboarding/older_conversions.py:1473, reached through _line_of_faults when
  today.why_not is set. *The fix:* In project.check() only, not in the Upgrade's checklist,
  leave out the 'wasn't checked against the script' line for a table whose write() doesn't build
  or that column_changes.tables_waiting names. Its other line already says what to do.
- The same fault in the table's own name. 8.10's project.add_references(["ops.Job_Runs"])
  upgrades to tables/ops/Job_Runs.py and the daily run still works, exit 0 with 15 sent. In 9.0,
  onboarding.convert of a script that reads ops.job_runs then stops with a bare
  "ModuleNotFoundError: No module named 'tables.ops.job_runs'". convert finds the file, as
  Windows ignores case, but imports it by the name in small letters. Severity low to medium:
  only new conversions that read that table. I did not run 8.10's own convert on this one.
  Lower-casing the Database alone doesn't cure it: have convert write its import with the name
  the file has, as Project._name_with_a_file already gives it.

## Done when

- Each has a test that failed first.
- Each line of code a message prints is run by a test as printed.
- How-to 28's way back works after runs, with the log committed and not, and is run by a test.

## Files

- `sqlglot_composer/project.py` (check and what it calls), `saved_tables.py` (promote), `onboarding/older_rows.py`, `column_changes.py`
- `sqlglot_composer/onboarding/conversion.py` (the import it writes, of a table whose file has capitals)
- `worked_examples/how_to/28_*.py`: the step To go back alone, as ticket 91 owns the rest; `08_*.py`
- Added by the coordinator, 2026-12-25: `worked_examples/how_to/35_*.py` and `05_*.py`,
  `docs/clean-branch-readme.md` section 8, `sqlglot_composer/admin.py` (`_new_columns`), for the edits below

## Comments

- **Tests (2026-12-25).** 26 in the new `tests/test_after_the_upgrade.py`, 2 at the end of `tests/test_older_conversions.py` and 1 in `tests/test_change_column.py`, all failing on the code before. The seam is a Project on
  disk beside the Workflow journeys' stand-in warehouse: what `project.check()`, `check(query)`, `promote()`, `change()`, `change_column()` and `convert` say, each line of code they print run as printed after the workbench's first
  cell; and how-to 28's git commands, read from the page and run on an upgraded 8.10 Project with the log committed, not committed, and with a merge since. For the builders:
  - Code to copy stands indented by four spaces below its line, as `ToRun.in_words()` writes it, and runs as it stands there, so it holds its own imports.
  - `admin.change_column(project.table(...), ...)` is refused for a column renamed or retyped in dev, as the prod file has the new name or type already: the code needs the columns the warehouse has now.
  - A rename or a retype beside an added column needs two ALTERs, so it isn't a table to drop.
  - **Settled against tests that hold.** "Leave out the 'wasn't checked' line for a table whose `write()` doesn't build", taken for every table, breaks `shared_from` in `tests/test_older_conversions_messy.py`: 8.10's convert gave it
    a `write()` that never built, and that line's call mends it. The new tests ask for the line to go only where the table's columns were changed since, by `change()` or by a column change that waits.
  - The stale `.hql` of a fresh clone has no test: `test_a_hql_is_named_only_when_its_py_is_over_a_minute_newer` and `test_a_hql_newer_than_its_py_is_not_named` hold the time rule, so naming it doesn't come free with the Building block's fix.
  - The snapshot errors at teardown are there on the code before too, in `tests/test_older_conversions.py`. The new tests' own Hive and messages add more, for the whole-suite phase to write.
- **Implementation (2026-12-25).** Every finding is built, the 29 tests pass but for the snapshot errors at teardown, and `docs/main/how_to.html` was written again by its tool. What the ticket left open:
  - Only `upgrade_driver.py` may import `onboarding/`, so the one comparison, `how_they_differ`, and the ALTERs it leads to are in `column_changes.py`, and `older_rows.py` imports them.
  - A new name in an old column's place counts as a rename only where neither name is in the other list. The line says to look at rows written before, as it may be another column.
  - `RIGHT_AS_IT_IS = True` ends a line about types and order, never one about a column the warehouse's table hasn't got: a write or a read of it fails.
  - No ALTER is given while a Decision of the file is open, or while a `change_column()` that sends its own waits.
  - A prod copy is left out of `to=` when its dev table is anywhere among the readers, not in `to=` alone, as the change edits that one either way.
  - The stale `.hql` of a fresh clone is left as it is: naming it would name every `.hql` that holds dates each day, and two tests hold the time rule.
  - Left for the maintainer: how-to 35's shown output (two `.hql` lines, and the new sentence of a change that waits).
- **Fix (2026-12-25).** `test_a_failed_day_speaks_of_the_column_change_and_never_of_a_days_cell` in `tests/test_change_column.py`, from ticket 28, refused any "Scheduled run" in what a failed day prints. The sentence this ticket adds to
  `Progress.instructions` holds one, so the test now asks for that sentence once and refuses any other. A docstring in `onboarding/conversion.py` no longer names 8.10's `add_references`.
- Coordinator, 2026-12-25, for the review-fix phase: how-to 35's shown output follows the new words;
  how-to 5 says to export each table that reads a Building block after an edit of it, and README section
  8 to export the prod copy after promoting, a sentence each; `admin._new_columns` compares names
  whatever their capitals, as Hive does, with a test. Write the pages again by their tools.
- **Review fixes (2026-12-25).** Renamed `_forget_table_modules`, `drop_and_create_to_run`, `_refill_to_run` and `_lines_left_out_and_read`, whose set differences have names now. `one_write_gives_every_row` in
  `column_changes.py` answers for `older_rows.py` too, by the KIND and the write itself. The coordinator's edits are done: how-tos 5 and 35, README section 8, `admin._new_columns`, and the pages written again by their tools
  (`examples.html` too, which shows the docstrings).
  - A table made again and mended, that gained or changed a column since, gets the ALTER. One whose rows still wait gets the ALTER first, then its rows' lines from the next check.
  - Declined in part: such a table is still dropped while it has the columns its older file gave and more than added columns differ. Its rows were cut to those types, or put in the wrong places, and all have to be
    replaced, so an ALTER alone wouldn't do; `tests/test_older_conversions_messy.py` holds that.
  - Left for the maintainer: `SETTLED_BY` is still written twice. One home needs an edit of `onboarding/carried.py`, outside Files: import it there from `column_changes.py`.
  - Found by the new tests: after you edit a file by hand, the printed `admin.add_columns(project.table(...))` was refused in a notebook that had imported the table. `add_columns` now reads the file again, as the table's own calls do.
  - Known and left: for a History table made again whose rows still wait and that gained a column since, the printed copy reads that column of the original too, so it stops at its first query, with nothing changed.
  - `test_every_name_a_how_to_uses_exists` fails for how-to 28 since ticket 89: its line 122 says `convert` for `onboarding.convert(...)`. That part of the page is ticket 91's.

## Answer

What the calls of 9 say after an Upgrade is mended, for each fault found but the stale `.hql` of a fresh clone. No write sends anything new.

1. `project.check(query)` compares each Saved table's columns, their names, order, types and Partitions, with the warehouse's. It gives the ALTERs where they are enough, and says to drop a table only where no ALTER would do.
   `column_changes.how_they_differ` is the one comparison, and `older_rows.py` uses it for a converted table too. `table.change()`'s refusal of a column the file has already names `admin.add_columns`.
2. `admin.add_columns` reads the table's file again, and compares names whatever their capitals.
3. `project.check()` names each `.hql` older than a Building block its table reads, with the block. `promote()` says when the prod copy's `.hql` still holds the Hive from before. Both give the `project.table(...).export()` to run.
4. `promote()` passes over a table a Scheduled run names in `leave_out=`, and says "still reads" of one it takes with `table_reference(...)`.
5. The `project.change_column` call the check suggests leaves out a prod copy whose dev table is there, and a change that waits says that Scheduled runs over its tables stop meanwhile.
6. The "wasn't checked against the script" line goes while a table's columns are being changed.
7. `convert` imports a table by the name its file has, capitals and all.
8. How-to 28's way back is `git restore` and `git clean`, in place of `git revert`. How-tos 5, 8 and 35 and README section 8 follow the new words.

Done when:

- **Each has a test that failed first:** holds, by the notes of the tests and review-fix phases. The stale `.hql` of a fresh clone has none, as Settled allows: naming it would name every `.hql` that holds dates each day.
- **Each line of code a message prints is run by a test as printed:** doesn't hold yet, in two places.
  - For a History table made again whose rows still wait and that gained a column since, the check gives the ALTER, which runs, then a copy that reads the new column of the original, which hasn't got it. The finish saw it printed so:
    `SELECT(original.run_id, original.minutes, original.status, original.dt)`. It stops at its first query, with nothing changed. It is the third finding's fault in a narrower case, and no test holds it.
  - The line `promote()` gives for a run that takes `table_reference(...)` is read by its test, not run.
- **How-to 28's way back works after runs, with the log committed and not, and is run by a test:** holds, with a merge since the Upgrade too.

The ticket stays open for the second line. Also waiting:

- **The whole suite hasn't run,** at the pin or at the newest sqlglot. It runs once, after this wave is merged, and writes `tests/snapshot/known.txt` and `known-30.34.0.txt`. Until then each test that shows new Hive or a new message ends in
  "doesn't know". The finish ran `tests/repo` and this ticket's four test files on sqlglot 30.23.0: 2,361 passed, none failed, and 183 ended in that error.
- **`test_every_name_a_how_to_uses_exists` fails for how-to 28,** as it did before this ticket. Ticket 93 has it. The rest of `tests/test_how_tos.py` passes, with 4 of the same snapshot errors.
- **The name `RIGHT_AS_IT_IS` is written twice,** as `_SETTLED_BY` in `column_changes.py` and `SETTLED_BY` in
  `onboarding/carried.py`, which is outside Files.
