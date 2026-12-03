# Beginner reader: Toolbox 8.11, ticket 01, "A Self-read is never a loop"

Run 2026-12-03 on the newest Opus, over the uncommitted diff against 5fc32189 and
`tests/test_self_read.py`, with the pages that test writes. Advisory only. The last section
says what the ticket fixed.

## Scope

The diff, `tests/test_self_read.py`, the public docstrings that speak of a loop
(`project.run_tables`, `project.build_run`, `project.check`, `project.export_project_lineage`,
`export_lineage`) and the README's lines on loops and History tables. No Worked example holds
a Self-read. `lineage.in_order` and `lineage.box_lines` are not public (`lineage.py`'s
`__all__` holds only `export_lineage`), so their docstrings weigh less. What worked: the
two-table loop refusal is unchanged and reads well; on `export_lineage`'s page the group
"mart.daily, before this write" made the self-JOIN and Derived-table cases clear at a glance.

## Every stop

1. **The Project lineage page says "Reads: no table", then that the table reads its own
   rows** (reread, close to stuck). `project_lineage.py`'s `Reads:` line drops the table's
   own name (`_reads_of_each_table`, "none reading itself", older than this ticket), and the
   new fact, three lines lower, says "Reads its own rows held before each write". The Hive
   below says `FROM mart.kept AS kept`; mart.seen's "Reads: ops.jobs" leaves out its
   `JOIN mart.seen`. Saved by: the Self-read on the `Reads:` line itself.
2. **"Self-read" is a capitalised term nothing on main defines** (reread, then stuck looking
   it up). Only `CONTEXT.md` defines it, and main doesn't ship `CONTEXT.md`; the README never
   says it. The sentence mostly carries the meaning. Saved by: one README sentence where
   History tables are introduced (around line 869) or in run_tables' step, or the term in
   lower case.
3. **run_tables' and build_run's docstrings don't say what happens to a table that reads
   itself** (a reread of each). `project.py:10506-10508`: "a table is written before any table
   that reads it, and a loop, two tables each reading the other, is refused": read literally, a
   table reading itself is written before itself. build_run's step 4: "a loop is refused,
   naming its tables". The README's lines 1548 and 1587-1591 say the same. Saved by: a clause
   in run_tables, build_run's step 4 and export_project_lineage's loop sentence.
4. **The glossary's "a newer one" doesn't say a newer what** (reread). `CONTEXT.md:452`,
   "a History table's write keeping the rows a newer one doesn't replace". Saved by: "keeping
   each old row that no newer row replaces".
5. **in_order's "given before it"** (reread; not public). Saved by: "passed before it in the
   list". That order matters for two writes of one table, which nothing public says.
6. **In the Markdown's copied columns, a column of mart.daily "comes from" mart.daily.team**
   (a moment): circular without the drawing's "before this write". Saved by: "comes from
   mart.daily.team, as held before this write".
7. **Two boxes with the same name and the same hover text** (a moment): the Self-read box's
   title lacks "rows held before this write"; its group told them apart.
8. **"before this write" on one page, "before each write" on the other** (a moment): both
   right in their place.
9. **"the rows mart.daily held" first read as a name** (a moment). Saved by: "the rows that
   mart.daily held before this write".

The three costliest: 1, 2, 3.

## What the ticket did with it

- **Fixed** 1: the Self-read is on the `Reads:` line, "Reads: ops.jobs, and its own rows held
  before each write (a Self-read)", and the separate fact is gone.
- **Fixed** 3: run_tables, build_run's step 4 and export_project_lineage's loop sentence say a
  table whose write reads its own rows, a Self-read, is never a loop.
- **Fixed** 5, 6, 7 and 9: "passed before it in the list"; a Self-read box's full name, which
  the Markdown's trees, copied columns and the hover title show, is "mart.daily.team, held
  before this write"; "the rows that mart.daily held before this write".
- **Left for the user**: 2, the term on main, which ticket 08 (the docs) can teach in the
  README; 4, the glossary's wording, written in the grilling; 8, kept as is.
