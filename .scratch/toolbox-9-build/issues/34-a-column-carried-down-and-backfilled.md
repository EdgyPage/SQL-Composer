# A column carried down the chain, and backfilled

Type: task
Status: open
Blocked by: 09, 12, 18, 22
Size: L
User-facing: yes

## Question

A column added to (or taken out of) a table upstream, carried to every table between it and
the final SELECT that should read it, each table's existing days written again over a range
the user gives, as one action, not a dozen ALTERs and hand rewrites.

The user, 2026-12-20: "I am planning for the case to make an addition to some upstream table
that a final selects selects from. Every time this happens, it's an enormous pain. Also,
assume all table drops on all the tables (my tables are external) purge the physical and meta
data." And, asked whether to add it to 9: "Add it".

## Settled

- Every table of the user's purges on a drop: the action never drops a table or a Partition to
  change a column; it changes columns with ALTER only (`ADD COLUMNS ... CASCADE`, and for a
  column taken out, `REPLACE COLUMNS ... CASCADE`, which keeps the files).
- What the Toolbox has now, kept: `SavedTable.change(...)` over the Admin statements
  (`add_columns`, `change_column`), Effective logic and column lineage (18), the catch-up loop
  and its Run log (09).
- Q1 to Q5 (Comments) as recommended: the user, 2026-12-20, "All as you said."
- The user, 2026-12-20: "I do not want to have to manage tables directly unless absolutely
  necessary. I want tracking and logging built in to table management." So the action is the
  one way a column changes: the user names the column and the tables, never writes an ALTER,
  and the Project keeps the record itself (below).

## Done when

- **One action** on the Project (its name settled in the first phase, beside
  `SavedTable.change(...)`): given the column (its type for a new one), the table that gains
  or loses it, and the final table(s), it finds every table on the lineage between them, and
  shows, before writing anything, each edit: the column's line in each table's file, each
  logic that passes its input's columns through by name gaining the column, each other logic
  marked with a Decision line naming where the column is wanted, and the ALTER for each table
  (`ADD COLUMNS ... CASCADE`; for a column taken out, `REPLACE COLUMNS ... CASCADE`, warning
  when the table's files are text, read by position). A table on the path is left out by name.
  No table and no Partition is ever dropped.
- **The backfill**: given `days_between(first, last)`, it writes the tables in lineage order,
  each History table day by day as of that day, each Rebuilt table once after the History
  tables it reads; a failed day is logged and the next run, and it prints `days = [...]` to
  run again. Nothing is sent until the user runs it; the ALTERs are sent first, in its run.
- **Tracked, never by hand**: each step goes into `admin/log.csv` (B11): the change asked,
  each file edit, each ALTER sent, each day written or failed; the Lineage state is recorded
  as each table's file changes. A change half done (an ALTER sent and days not yet written, or
  a Decision line still waiting for its logic) is what `project.check()` names first, with
  the cell to run next; running the action again with the same column carries on from there,
  sending no ALTER twice.
- `project.check(query)`, naming a new column in a source table someone else owns, names
  this action with the line to run.
- Tests at the seams the spec names: a Project on disk (the Example database's tables, a chain
  of three Saved tables to a final SELECT), the action and its backfill run as a user runs
  them, the log and the check read back; a column taken out; a failed day rerun; a run
  stopped halfway and carried on.

## Files

- The table objects' module, the Project's module, `sqlglot_composer/schedule/` (the backfill
  loop), and their tests; `tests/snapshot/known*.txt` written by the whole suite with
  SNAPSHOT_WRITE=1.

## Comments

- Coordinator, 2026-12-20: questions for the user, each with the recommended answer.
  - Q1 What the action edits: (a) each table's Table line and the ALTER, and it marks each
    table's logic with a Decision line naming where the column is wanted, for the user to
    write; or (b) also writes the column into a logic whose SELECT passes its input's columns
    through by name, marking only the rest. Recommended: (b), every edit shown before it is
    written, nothing sent until the user runs it.
  - Q2 Which tables: from the table that gains the column to the one(s) named, along the
    lineage between them; a table on the path that doesn't need it is left out by name.
    Recommended: as said.
  - Q3 The backfill: an explicit range of days (`days_between(first, last)`), in lineage
    order, each History table written day by day under a Run log, each Rebuilt table written
    once at the end; a failed day prints `days = [...]` to rerun, as the loop does.
    Recommended: as said, with nothing sent until the user runs the backfill's cell.
  - Q4 A column taken out: in this ticket too, by `REPLACE COLUMNS ... CASCADE` (files kept,
    no drop), with a warning that a file format reading by position (text) shifts columns.
    Recommended: yes, in this ticket.
  - Q5 A source table someone else owns gaining a column: `project.check(query)` already
    compares a source's columns with the warehouse (13); it names the new column and offers
    this action. Recommended: yes.
