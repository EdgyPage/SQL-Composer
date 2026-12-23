# A table's file kept true: edits, promotion and the Run day

Type: task
Status: open
Blocked by: 27
Size: L
User-facing: yes

## Question

Where a Saved table sends something other than what its file and the Run day say.

## Settled

The faults named below are in the [audit](../reports/audit-of-the-old-shell/checked.md), each reproduced there: read each one's entry before writing its
test, and make the test the way the audit reproduced it (its scripts are in `repro/` beside your
phase's scratch folder). Each fix has a test that fails without it. B1 to B14 hold. The engine in
`core/` changes only where an entry says so.
The coordinator, 2026-12-23. A1: each method reads the table's file, and the Building blocks it
imports, as they are on disk; when the file no longer imports, it refuses with the error. An
upgraded or generated notebook needs no change. promote(): a PROD with no usable `location_root`, or
one that gives the dev table's own folder, is refused; open Decision lines are named, not refused;
a failed or missing compare is named in one line.

## Done when

- A1: an edit is what `hive`, `preview`, `create`, `write`, `lineage` and `export` use, in the same
  kernel, with the notebook's own imported table.
- A2, A3: promotion never points prod at a dev folder or a dev Building block, whichever way the
  file imports it.
- A4: `CURRENT_DATE` and `CURRENT_TIMESTAMP` in a table's Hive follow the Run day in a Scheduled
  run's Loop. `seeding.py` lines 580 to 618 do it for the Seed: move them to a module 9 keeps.
- A6 in `create()`. C2: `remove()` refuses while a table, Building block or Scheduled run imports
  the table, naming each. C4, C5, D6, D7.

## Files

- `sqlglot_composer/tables_9.py`, `project_9.py` (`Project.table`, `build_run`)
- `sqlglot_composer/scheduled_runs.py`, `seeding.py`, `project_log.py`, `python_steps.py`
- their tests

## Comments
