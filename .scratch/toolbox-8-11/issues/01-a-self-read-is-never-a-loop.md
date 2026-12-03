# A Self-read is never a loop

Type: task
Status: open
Blocked by: -
Size: S

## Question

A checked Statement whose write reads its own table waits on itself, and `run_tables` and
`build_run` refuse it as a loop ("T writes T, which T reads", `lineage._needs`,
`lineage.py:740-755`); only Unchecked statements, Python steps and a New-rows write's added
read are exempt. The user's state-based script reads main in main's own write.

## Settled

The map's Q12, and CONTEXT.md's **Self-read**: a table's write reading its own rows reads
the rows held before this write, so the table never waits on itself and a Self-read is never
a loop, however its Statement reads them (FROM, a JOIN, a subquery, a CTE).

## Done when

- `lineage.in_order`, `run_tables`, `build_run`, `names_in_a_loop` (check() and the Project
  lineage) and `export_lineage` leave a table's read of itself out of what it waits on; a
  loop through two or more tables is still refused and drawn as today.
- The Lineage page draws a Self-read as a read of the table's earlier rows, not a red loop.
- convert's early, unregistered Table reference for a table that reads itself
  (`_write_first_reference`) is left to ticket 07.
- **Tests**: a checked self-JOIN and a self-FROM through `run_tables` on the stand-in
  warehouse; a Scheduled run building it; a two-table loop still refused.
