# A column change with a way out

Type: task
Status: resolved
Blocked by: 35
Size: L
User-facing: yes

## Question

Ticket 34's change can stick, and its backfill can write over days that can't be made again.

## Settled

The findings F1, F3 to F7, F9, F11 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- Taking a column out of an ORC table is refused before any edit, as Hive refuses it (REPLACE COLUMNS with fewer columns, schema evolution on); the refusal names the way that works, which keeps the column and writes NULL in it. The tests' execute refuses as Hive does (F1).
- A table's file edited while a change waits is read again on resuming: its difference shown, its written days cleared for it and its readers, and the change goes on. A cancel action puts back each file whose ALTER wasn't sent, says which ALTERs were, archives the plan and logs itself (F3).
- Before a History day is written over, the write's SELECT is counted through `query`: a day that gives no rows isn't written, and is named with the option that accepts it. A History write that reads nothing by the Run day is refused before the first edit, with its opt-out. The preview says the days' rows are replaced (F4).
- A day written again on a retry also rewrites each later day of a table that reads other days than its own (F5).
- Taking a column out lists every table and Scheduled run outside the path that reads it, before any edit; `check()` builds each table's write under stand-ins and names one that breaks (F6).
- While a Decision waits, no table's file but the one that needs the line is edited (F7). An edited file keeps its permissions (F9). Its messages speak of a column change, never a Days cell (F11).

## Files

- `column_changes.py`, `schedule/backfill.py`, `schedule/logs.py`
- `project_9.py` (`check`, the cancel action)
- `tests/test_change_column_9.py`, `tests/test_project_check_9.py`

## Comments

- **Tests phase**: 16 new tests (19 with their parameters, 18 failing now and one skipped), from `test_taking_a_column_out_of_an_orc_table_is_refused_with_the_way_that_works` to the end of `tests/test_change_column_9.py` (F1, F3 to F7, F9, F11), and `test_a_table_whose_write_does_not_build_is_named_with_its_error` in `tests/test_project_check_9.py` (F6), all through a Project on disk: `project.change_column(...)`, `change.run(...)` and `project.check()`. The F9 test is skipped on Windows, so only CI's Linux runs it; it has not been seen to fail. Names the tests chose, as Settled gives none: `project.cancel_column_change()`, archiving `pending.json` under `admin/removed/`; `change.run(..., empty_days=["2020-01-01"])`, the days accepted with no rows; `change.run(..., same_rows_each_day=["mart.run_history"])`, the History tables that read nothing by the Run day. The older removal tests now store their tables as Parquet, with an execute that refuses ORC as Hive does; older `query` stand-ins answer a count with 1.
- For the implementation, not pinned by a test: a later day written again (F5) makes that day old in the tables that read it too; a source's Table reference must keep the column on a cancel if a table reading it was altered; `built_run_of` refuses a 9 notebook, as its `project` is made in the setup cell, so F6 needs another way to read a Scheduled run (ticket 39 works on that function).
- **Implementation phase**: built F1, F3 to F7, F9 and F11 in `column_changes.py`, `schedule/backfill.py`, `schedule/logs.py` and `project_9.py`; the tests pass but for two snapshot errors on teardown (new Hive and message text), left for the whole-suite phase. Choices the ticket left open: "reads nothing by the Run day" compares the conditions on the write's inputs as of the first day and 400 days before, with its Run values really worked out; a History read counts as its own day only when a condition sets its Partition equal to the Run day, so a "yesterday" Run value rewrites later days too; a Scheduled run or its Building blocks count as readers when their code names the changed table and the column, since `built_run_of` refuses 9's notebooks; proposed files are put in place for the checks, then put back, before the real edits; cancel keeps a copy of each file it puts back beside `pending.json`. `pending.json` now holds each file's text in place of its digest. A file edited to read other tables, or whose columns changed, is still refused, and names the cancel action. While a Decision waits, `check()` doesn't build that change's tables. `TEAM_DAYS_FILE` in `tests/test_project_check_9.py` got a `location=` and `reads_all_partitions=True`, as its `write()` never built.
- **Review fixes phase**: fixed every Standards finding but one, and the first Spec finding: a resumed change now checks each History write's days even after every file was edited, held by `test_a_select_mended_to_read_nothing_by_the_run_day_is_refused_on_resuming`. Declined, sharing `_trees` of `core/clauses.py` with `_reads_column`: `test_a_private_name_is_reached_from_another_file_only_where_listed` refuses importing the private name, and making it public edits `core/clauses.py`, outside Files. Declined, a cancel keeping a source's Table reference that an altered table reads the new column from: putting it back would break that table's SELECT, and the cancel's report names the file it kept.
- **Wording phase**: the [beginner reader's report](../reports/38-beginner-reader.md), saved with its one local path made relative to the repo. Fixed: stops 1, 2, 3, 11 and 12, and the wording of 4, 6, 7, 8, 10, 13 and 14; both refusals now give `empty_days=` and `same_rows_each_day=` as their Opt-out. Left for the user, as each changes a claim or what is printed: all of 5 and 9; which of several ORC tables to edit (4); `empty_days=` in the printed cell (6); that the day's rows may not be made again (7); "before any edit" on a resumed change (8); an ALTER with no answer, changing again after a cancel, and an example report (10); a retry writing days outside `days=` (13).
- **Fix phase**: `docs/main/examples.html` written again by `tools/example_gallery.py`, for the new line in `Project.check`. No test failed on its own body: the rest are 103 snapshot errors on teardown, left for the `SNAPSHOT_WRITE=1` run. 60 of them are texts of tickets 35 to 37, which the snapshot committed later on `toolbox-9` (9b3ffdbc) knows; the other 43 are this ticket's own Hive and message text.
- **Finish phase**: the F9 test run on Linux, in a throwaway copy with Python 3.13 and the pinned libraries: it passes, as does the rest of `tests/test_change_column_9.py`, and it fails once `shutil.copymode` is taken out. Outside Files: both snapshots written again by whole-suite runs with `SNAPSHOT_WRITE=1`, `known.txt` at the pin and `known-30.34.0.txt` at 30.34.0.

## Answer

Taking a column out of an ORC table is refused before any edit, with the code that keeps the column and writes NULL in it. A table file edited while a change waits is read again on resuming: its difference is shown, and its days and its readers' days are written again. `project.cancel_column_change()` puts back each file whose ALTER wasn't sent, says which were, archives the plan in admin/removed/ and logs itself. Each History day's SELECT is counted before the write; a day with no rows isn't written until it is in `empty_days=`, and a write that reads nothing by the Run day is refused unless its table is in `same_rows_each_day=`. A day written on a retry also rewrites the later days of a table that reads other days. Taking a column out lists each reader outside the path first, and `check()` names a table whose `write()` doesn't build. While a Decision waits, only the file that needs it is edited. An edited file keeps its permissions, and the messages speak of a column change.

Limits: a file edited to read other tables, or whose columns changed, is still refused on resuming, and the refusal names the cancel. A cancel keeps a source's Table reference that an altered table still reads, and says so.

Every Done when line holds. Two things stay open for the user, neither of them a Done when line: whether ORC takes the shorter REPLACE COLUMNS with schema evolution off (the map's F1 question), and the beginner reader's stops listed in the Comments.
