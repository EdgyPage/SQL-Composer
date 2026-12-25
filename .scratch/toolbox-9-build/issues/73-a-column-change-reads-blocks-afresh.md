# A column change reads Building blocks afresh each Run day

Type: task
Status: open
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
