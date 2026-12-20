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
- The rest waits on the user's answers to the questions below (Comments).

## Done when

(written once the questions are answered)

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
