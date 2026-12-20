# What a table does: hive, preview, rows, export

Type: task
Status: open
Blocked by: 04
Size: M

## Question

The calls on a table the workbench and the rest of 9 use.

## Settled

B9; spec stories 10, 11; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `Table.latest_partition()`, `Table.rows()`; `SavedTable.hive()`, `.preview()`, `.write()`, `.lineage()`, `.export()` (the `.hql` beside the `.py`, and the Lineage state recorded, as `export_hive()` does today).
- Each the same Hive and rows as 8.12's call it replaces, on the Example database.

## Files

- the table objects' module
- tests

## Comments
- Coordinator, 2026-12-20, from 04's beginner reader (`reports/04-beginner-reader.md`): stop 7,
  a column named `logic` clashes with `SavedTable.logic`: settle it here, a column reached as
  `t.c.<name>` or the method renamed, whichever keeps a table's columns reached as today; stop
  6, say `SavedTable(...)` belongs in the table's own file only as far as the code holds it.
  Stops 2 and 13 (what `WRITE` means; who puts the Project on Python's path) are 06's and 08's.
