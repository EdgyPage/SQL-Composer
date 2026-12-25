# A column change reads Building blocks afresh each Run day

Type: task
Status: resolved
Blocked by: nothing
Size: S

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** Confirmed by running it. With DAY = today().isoformat() at the top of a block,
change.run for 2026-09-23 and 2026-09-24 sent WHERE dt = '2026-12-25' both times, then printed
'No Run day failed: 2 Run days ran. Finished changing status.' It is silent and overwrites a
History table. _check_reads_the_run_day doesn't catch it, because it reads the files afresh and
the write doesn't. I wrapped RunLog.day in files_read_afresh in memory, and the two days came
out right.

**The change.** Tests first, in test_change_column.py: change.run over two days with the day in
a Building block; and a block edited while the change waits, with the table already imported in
the notebook. Then in backfill._write_history_days open `with log.day(day),
project.files_read_afresh(root):`. Do the same around the Rebuilt _write_once in backfill.run
and around the loop in column_changes._checked_tables. Keep load_table and the write in the same
block, since checked_write compares tables by identity. Have Progress.forget_tables also drop
the building_blocks.* modules, so the notebook's next import reads the edited block. Touch only
schedule/backfill.py and column_changes.py, and leave saved_tables.forget_written_modules as it
is.

**The evidence, as run.** Run in a scratch Project: mart_dev.all_runs (history,
replace_partition) reads DAY from building_blocks/the_day.py (DAY = today().isoformat()).
project.change_column('status', 'string', ...), then change.run(...,
days=days_between('2026-09-23', '2026-09-24')).
Sent: INSERT OVERWRITE ... WHERE job_runs.dt = '2026-12-25', twice (the day I ran it).
admin/log.csv: 'change_column: wrote 2026-09-23', 'change_column: wrote 2026-09-24', 'completed
status'. Printed: 'No Run day failed: 2 Run days ran. Finished changing status.'
The same DAY at the top of the table's own file sends 09-23 and 09-24. The same block through
project.build_run under as_of(day) also gives 09-23 and 09-24.
Second run: the block holds the SELECT, and the notebook had called project.table() first. After
answering the Decision and editing the block, the two cells were refused ('it leaves out
status'). With the modules dropped, as after a restart, they worked.
Tried in memory: wrapping backfill._write_once in project.files_read_afresh(root) sent 09-23 and
09-24.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/column_changes.py:122 (forget_tables), :127 (refresh_tables), :163
  (load_table), :936 (_checked_tables); sqlglot_composer/schedule/backfill.py:226 (_write_once),
  :262 (_write_history_days); sqlglot_composer/saved_tables.py:1391 (forget_written_modules);
  against sqlglot_composer/project.py:916 (files_read_afresh), :958 (imported_tables_read_afresh)

## Comments

- 2026-12-25, built. Both faults were borne out, each by a test that failed first. `change.run()` now reads the tables and the Building blocks from disk for each Run day, for each Rebuilt write and for its
  checks before the first ALTER, all through `project.files_read_afresh`. `Progress.forget_tables` drops the `building_blocks.*` modules too. `Progress.refresh_tables` is now `check_files`: it only refuses a table's file
  edited since the run checked it, as the fresh read does the rest.
- Worse than the ticket says: with `DAY = run_value(today)` in the block, the checks imported it with its stand-in and the write used that. A Rebuilt table was sent `WHERE ... dt = '1970-01-01'`, which replaces the whole table with no
  rows, and no count of rows stops a Rebuilt write. A History table's day was refused for having no rows.
- Near relations, mended the same way, in `column_changes.py`: a Building block imported inside `write()` or `preview()` was read once for every day compared, so `_check_reads_the_run_day` refused a right table for
  having "no condition on the Run day", and `_check_history_writes` missed an append the block chose on a later day. The preview alone also left the block's stand-in, 1970-01-01, for the notebook's next import, as did a run whose
  ALTER failed.
- Not borne out: nothing. Of the wraps, the Rebuilt write's can't be told apart by a test, as `forget_tables` runs just before it; it is kept as settled. Each of the others was taken out in turn, and a test failed.
- Left, shown by running it. A Building block edited while a change waits is used from then on, but the days already written with the old one aren't written again, as they are when a table's own file is edited: `pending.json`
  records only table files. That was so before. An edit to a block during a run now reaches the next Run day, as in a Scheduled run's loop; before, the run kept the first copy.
- For the whole-suite phase, which writes `tests/snapshot/known.txt`: the Hive of the new tests in `tests/test_change_column.py`. No message, docstring a page shows or public name changed. Nothing outside Files but the tests.
