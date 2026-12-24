# The Upgrade checks the tables an older convert made

Type: task
Status: open
Blocked by: 66
Size: M

## Question

Tickets 53, 63 and 66 found scripts that convert has long turned into wrong writes: DROP, CREATE, INSERT INTO that doubles its rows; a day deleted and added again; a newest version by
a text date that loses its history; values in the wrong column. A Project made with 8.10 may hold such tables. The user, 2026-12-24: "i'm not checking the converted tables at
work". So the Toolbox does.

## Settled

By the coordinator.

- **On this computer, from the files alone.** 8.10 keeps the Hive a table was made from in its `conversion/` folder and in a finished batch's `scripts/`; later versions beside the table, as
  `.original.hql`. Nothing is sent to the warehouse, and no file of the user's is changed.
- **Each converted table's original is read again by today's reader** (`onboarding/script_events.py` and what 53 made). Where what it does to the table differs from what the
  table's file does now, the table is named: adds where it should replace, or the reverse; Partitions it leaves that the script empties; a value in another column; a read of itself
  that is gone; a SET value changed. The user's own edits aren't faults: only these are compared, never the text.
- **Said once, in the Upgrade's checklist, and by `project.check()` until it is settled:** the table, what goes wrong in one plain sentence ("each run adds the rows again"), and the one call that makes it
  again, which stops before it overwrites, as always. A table that is right on purpose is settled by a Decision line that says so.
- Where the original isn't there or can't be read, it says that table wasn't checked. It never says a table is right that it didn't read.

## Done when

- Frozen 8.10 Projects made with each fault, by the converter of 8.10 (its tag, or main), are upgraded, and each table is named with its fault; the same tables converted by 9 aren't.
- The Example projects of every version in `tests/upgrade_from/` upgrade with no such line.
- Following the call for each gives a table whose rows are the script's, by the oracle.

## Files

- `sqlglot_composer/onboarding/`, `upgrade_*.py`, `upgrades.py`, `project.py`; `tests/`; docs, `CHANGES.md`; what the tools write

## Comments
