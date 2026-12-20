# change and remove

Type: task
Status: open
Blocked by: 11
Size: M

## Question

change_a_saved_table and remove as actions on the table.

## Settled

B6; planning 07 Q6; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `SavedTable.change(...)` takes each change 8.11's Workflow took (a column added, renamed, retyped, a Partition added, a table dropped), editing the file and running the Admin statement.
- `SavedTable.remove()` archives its files to `admin/removed/` (8.11).

## Files

- the table objects' module (change, remove)
- tests

## Comments
