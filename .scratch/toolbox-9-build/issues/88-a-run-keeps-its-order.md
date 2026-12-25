# A run made before 9 keeps its order, and a DELETE keeps its place

Type: task
Status: resolved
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

- 2026-12-25, tests phase. In `tests/test_older_runs.py`, "The order a run made before 9 sends", upgraded runs run as a scheduler runs them (`project.build_run`, `project.run_tables`); in `tests/test_build_run.py`, "A DELETE and an UPDATE keep their place", the build in both kinds of run. 29 fail for the missing behaviour; 7 pass and hold what must stay.
  - Each older order was checked by running the same runs on 8.10's own code (the export commit `c40a01e6`), not worked out from its rule.
  - The one line is found by the words `run made in 9`; it names both tables, and says `loop` where 9 would refuse. A MERGE into a Project's table, where 9 would leave that table's own write out, gets the line too.
  - **8.10's order is kept where it was wrong**, as Settled says: a `TRUNCATE` given last is sent before the INSERT that reads the table, and the line says so. 77's `_place_cleared` is 9's reading alone.
  - **`run_tables()` with no `tables=`** took the registry's order in 8.10, and takes the tables by name in 9. With the older reading alone, `mart.report`, which reads `mart.totals` after a comma, would go first, as 8.10 never sent it. A test that passes now holds this.
  - `_step_of` reads the table a step writes too: with 9's reading, a table's session settings go before a MERGE that 8.10 sent them after.
  - **Not settled, so in no test.** An `UPDATE mart.daily` given with a reader of `mart.daily`: the added write goes after the UPDATE and undoes it, in 8.10 and now, where a DELETE goes after the added write. And a reader given after a DELETE that waits on an added write is sent before the DELETE.
- 2026-12-25, implement phase. `as_before_9=True` has `unchecked.tables_read_and_written` find a query's tables by its words; `graph.in_order(..., lists=, as_before_9=)` holds both orders and the DELETE's place, `graph.kept_order_note` and `scheduled_runs._kept_note` write the one line, "Kept from before Toolbox 9: ...". Choices the ticket left open:
  - **Where a DELETE's place and the lineage order can't both hold, those Statements go as given,** and nothing is refused: `INSERT a FROM b`, `DELETE b` where in `a`, `INSERT b`. A test holds it in both kinds of run.
  - **A list is what `statements()` gives, or what one table's `write()` gives.** A DELETE still waits on a write the build added from another list, as before.
  - `run_tables()` with no `tables=` takes the tables in 9's order first, as the registry's is gone, then orders as 8.10 did.
  - One line only, the first that holds: a write 9 would leave out, a loop, another order, a write 9 would add. A table file only 9 would read, and that can't be imported, stops nothing and gets no line.
  - `export_lineage` and a table's `lineage()` draw a DELETE in its place too, as they share `in_order`.
  - **Left as they were:** the two cases the tests phase noted, an UPDATE undone by an added write, and a reader sent before a DELETE that waits. Both need the coordinator's word.
  - Outside Files: `CHANGES.md`, this ticket's lines under 9.0.
- 2026-12-25, fix phase. Four names ended as a working name does (`_9`), so they are now `graph.KEPT_FROM_BEFORE`, `graph.kept_order_note`, `scheduled_runs._kept_note` and `scheduled_runs._new_run_writes`; no text changed.
  - The other 93 are snapshot errors at teardown alone, left for the whole-suite phase. 75 fail the same on the base commit, from earlier tickets; this ticket's 18 are its new tests, with four new texts, each the Hive of a table those tests make.
- 2026-12-25, review fixes phase. All six Standards findings fixed: `in_words` in `tables_or_name` and `_refuse_loop`; `scheduled_runs._note_on_what_9_would_change` and `_is_written_by_a_new_run` (were `_kept_note`, `_new_run_writes`); clearer names in `kept_order_note` and `_earlier_to_stay_after`, and its pair picked by a loop. `graph.reads_or_read` gives the line "a, b and c read", which said "reads".
  - **Declined, in the code: a line from `run_tables()` with no `tables=`.** The line compares this run with one made in 9, and here both send the same order; nothing the run reads tells what 8.10's was, so the line could only guess, each night. But `CHANGES.md` and the docstring promised 8.10's order: they and ADR 0022 now give this exception, and `CHANGES.md` says how to get the old order, by `tables=[...]` as the registry's copy in `admin/removed/` lists them. Keeping the registry's order for the run would take an edit to `upgrades.py`, outside Files: the coordinator's word.
  - **Kept: `export_lineage` and `table.lineage()` draw a DELETE in its place,** as a page that drew another order than the run sends would be wrong. `CHANGES.md` now says so, and `tests/test_lineage.py` holds it.

## Answer

`project.build_run` and `project.run_tables` send what 8.10 sent, in its order, and print one line,
"Kept from before Toolbox 9: ...", where a run made in 9 would send another order, add a write, leave
one out or refuse a loop. `Project(...).build_run` and Loop keep ticket 77's reading. In both, a DELETE
or an UPDATE written by hand keeps its place beside each other write of its table in the list it was
given in. The older reading is `as_before_9=True`, passed to `unchecked.tables_read_and_written` and
`graph.in_order`; there is no second copy of the rule. ADR 0022 and `CHANGES.md` say so.

- **Done when, both lines hold,** in `tests/test_older_runs.py` (a comma, a MERGE and a view, each
  against what 8.10's own code sent) and `tests/test_build_run.py` (the four orders, in both kinds of
  run).
- **Not run on this branch: the whole suite,** at the pin or at the newest sqlglot. It runs once, after
  this wave is merged, and writes the snapshots. On sqlglot 30.23.0 the three test files this ticket
  changed have no failure; 89 of their tests end in a snapshot error alone, for texts
  `tests/snapshot/known.txt` doesn't hold yet, most of them earlier tickets'.
- **Not run: the beginner reader.** The new line and two docstrings are what a beginner would see.
- **One exception to 8.10's order:** `run_tables()` with no `tables=`, as the registry that gave it is
  gone. Each table goes after every table it reads, with no line.
- **Left, each a run that can send wrong rows, as before this ticket.** Both were built again to see it,
  in both kinds of run.
  - An `UPDATE` of a Project table, given with a query that reads it: the build adds the table's own
    write after the UPDATE and undoes it. A DELETE goes after that write.
  - A DELETE that waits on a write the build adds, and a query given after it that reads the table it
    deletes from: the query is sent first, and reads the rows the DELETE was to take out.
