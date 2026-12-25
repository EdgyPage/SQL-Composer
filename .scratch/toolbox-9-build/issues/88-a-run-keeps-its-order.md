# A run made before 9 keeps its order, and a DELETE keeps its place

Type: task
Status: open
Blocked by: 77, 84
Size: M

## Question

Ticket 77 made 9 see every table a hand-written query names: one after a comma, a MERGE's, a view's.
So a run may send its Statements in another order than 8.10 did, add a table's own write, or be
refused as a loop. In a new run that is right. A run made before 9 is promised to run as it was
(ADR 0022). And 77's builder found an older fault: a run given a hand-written `DELETE FROM b` and then
an `INSERT INTO b` may send the INSERT first, and the day's new rows are then deleted.

## Settled

By the coordinator, 2026-12-25.

- **`project.build_run` and `project.run_tables`, the calls of a run made before 9, order as 8.10 did**
  and add the writes 8.10 added: they read a kept query's tables by 8.10's rule. Nothing they sent in
  8.10 is refused as a loop now.
- **Where 9's own reading would order otherwise,** or add a write, the run prints one line that names
  the two tables, what it sends, and what a run made in 9 would do. It changes nothing.
- 9's own `Project(...).build_run` and Loop keep 77's reading.
- **A DELETE keeps its place** beside each other write of the same table in the list the user gave: what
  stood after it stays after it, what stood before stays before. The same for UPDATE. In both kinds of
  run, as no one can want it otherwise. It counts as no write that fills the table: a run given a
  DELETE alone still adds the table's own write where it did.
- The one rule of what reads and writes what stays in `unchecked.tables_read_and_written` and
  `graph.py`: the older reading is a choice passed in, not a second copy.

## Done when

- A run with `FROM ops.jobs j, mart_dev.teams t` kept as Hive, a MERGE, or a view it makes sends through
  `project.build_run` the Hive 8.10 sent, in its order, and says what 9 would do; through
  `Project(...).build_run`, 77's.
- DELETE then INSERT, DELETE then MERGE, INSERT then DELETE, and UPDATE between two INSERTs go out as
  given, in both.

## Files

- `sqlglot_composer/lineage/graph.py`, `sqlglot_composer/unchecked.py`, `sqlglot_composer/older_calls.py`,
  `sqlglot_composer/scheduled_runs.py`, `docs/adr/0022-a-run-made-before-9-keeps-its-calls.md`, their tests

## Comments
