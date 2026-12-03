# A Self-read is never a loop

Type: task
Status: resolved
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

## Answer

Built 2026-12-03, on dev at 5fc32189, beside tickets 02, 04 and 05. No version raise: 8.10
stays until ticket 10.

- **What a write waits on** (`lineage._needs`, `_tables_waited_on`): a Statement that writes
  waits on every other Statement writing a table it reads, less its own table, a Self-read,
  which reads the rows held before this write: of its own table it waits only on a write
  passed before it in the list, never on itself or a later one. So FROM it, a JOIN of it, or a
  derived table (a CTE or subquery) reading it is never a loop, in `in_order` (run_tables,
  build_run, export_lineage) and `names_in_a_loop` (check() and the Project lineage). An
  Unchecked statement or a Python step keeps its rule, waiting only on others. A loop through
  two or more tables is refused and drawn as before, its words unchanged; a Self-read in it
  names no link to itself.
- **Past the spec, from the Spec review**: the wait on an earlier write of its own table.
  Dropping the table's every writer would let a later Self-read go first when the earlier write
  waits on something listed after both; the wait keeps "the rows held before this write" true
  for two writes of one table, which ticket 02 builds on.
- **export_lineage's page** (`lineage._table_box`, `_whole_table_box`, `Graph.writing`): the
  columns a write reads of its own table are boxes of their own, in a group "mart.daily,
  before this write", each with the line "rows held before this write", and the full name
  "mart.daily.team, held before this write", which the text trees, copied columns and hover
  title show; the written columns keep the table's own group, so no arrow leads back into what
  the write reads. Its section says "It reads the rows that mart.daily held before this write:
  a Self-read." A later Statement reading the table reads the written boxes, as before.
- **The Project lineage page**: a table a write of which reads it says so on its Reads line,
  "Reads: ops.jobs, and its own rows held before each write (a Self-read, never a loop)"
  (`project_lineage._reads_line`, `ProjectLineage.self_reads`), never "in a loop".
- **Words**: run_tables', build_run's (step 4) and export_project_lineage's docstrings say a
  Self-read is never a loop. The README's loop lines (docs/clean-branch-readme.md 1548 and
  1587) are still true; teaching the term there is ticket 08's.
- **Left to ticket 07**: convert's early, unregistered Table reference for a table that reads
  itself (`_write_first_reference`), untouched.
- **Tests**: `tests/test_self_read.py`, 13: on the stand-in warehouse, run_tables writing a
  self-FROM and a self-JOIN from the rows held before, and a table reading a self-reader after
  it; a two-table loop still refused beside them, naming only its tables; check() naming no
  loop, and the loop of two beside a Self-read; the Project lineage's Reads line and no red;
  build_run adding a self-reader once before what reads it, and building self-readers it names
  itself; export_lineage drawing a Self-read through FROM and through a derived table, waiting
  on a write of its table passed before it, and still refusing a loop of two. `tests/
  test_lineage.py`'s `test_a_statement_reading_the_saved_table_it_writes_is_a_loop` is gone,
  as it held the old rule. Both snapshots written again from whole-suite runs, at the pin and
  at 30.34.0.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 5fc32189)

Standards: no hard breach. Settled:

- **Fixed**: `BEFORE` and `HELD_BEFORE` read alike and came after their first use: they are
  `SELF_READ_GROUP`, `SELF_READ_LINE` and `SELF_READ_FULL`, above `_table_box`.
- **Fixed**: `_self_reads` named like the field is `_tables_reading_themselves`; the
  `SELF_READ` sentence is now the Reads line's `SELF_READ_READS` (after the beginner reader).
- **Answered, not changed**: `_table_box` and `_whole_table_box` build alike-shaped Self-read
  boxes, but their fields differ and a shared function would take most of them as parameters.
  `Graph.writing`, set and cleared in `build_graph`, is the one place that knows which
  Statement is being added; threading it through `_resolver`, `_run_value_boxes`,
  `_add_unchecked_derived` and the stack would touch every reader of a table box. The
  one-line Self-read test in three places (`_tables_waited_on`, `_about`,
  `_tables_reading_themselves`) is a set intersection each reads for its own job.

Spec: nothing missing. Settled:

- **Fixed**: a Scheduled run naming the self-readers themselves, and a Self-read through a
  derived table, each tested.
- **Fixed**: the wait on an earlier write of its own table (above).
- **Answered, not changed**: the Project lineage names a Self-read of an Unchecked statement or
  a Python step too, as CONTEXT.md's Self-read is any write reading its table's own rows, and
  neither is a loop.

### Beginner reader (newest Opus)

Its report: [reports/01-beginner-reader.md](../reports/01-beginner-reader.md), 9 stops.
Fixed: the Reads line saying "no table" beside the Self-read (its costliest), run_tables' and
build_run's silence on a table reading itself, "given before it", the copied column that
"comes from" its own table, the hover title, and "the rows that mart.daily held". Left for the
user:

- "Self-read" is defined only in CONTEXT.md, which main doesn't ship, and the README never
  says it: ticket 08 (the docs) can teach it where History tables are introduced;
- CONTEXT.md's "the rows a newer one doesn't replace", which could read "each old row that no
  newer row replaces";
- "before this write" on the Statement's page and "before each write" on the Project's, each
  right in its place.
