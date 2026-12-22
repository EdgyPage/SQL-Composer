# A column change with a way out

Type: task
Status: open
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
