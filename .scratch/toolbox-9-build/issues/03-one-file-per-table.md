# One file per table, and Table and SavedTable

Type: task
Status: open
Blocked by: 02
Size: L

## Question

P2a (planning 04, 07 Q7): `tables/<db>/<t>.py` and the two table objects.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- A source table's file holds a `Table(...)` alone; a Saved table's a `SavedTable(...)`, its `UPPER_CASE` Decision lines and its logic; imported plainly, `from tables.ops.job_events import job_events`; no `exec`.
- `Table.latest_partition()`, `Table.rows()`; `SavedTable.hive()`, `.write()`, `.lineage()`; the `.hql` written beside the `.py`.
- The user's logic code runs unchanged in a table's file (a Worked example's logic copied in byte for byte gives the same Hive).
- ADR 0018 (one file per table, imported) supersedes ADR 0010.
- The old shell untouched beside it (it goes in 10).

## Files

- `sqlglot_composer/tables_9.py` (or the name the first phase settles), `docs/adr/0018-*`, new tests.

## Comments
