# promote

Type: task
Status: open
Blocked by: 05, 06
Size: M

## Question

A table copied to Prod.

## Settled

B12; planning 07 Q4; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `SavedTable.promote()` copies the file from the Dev folder to the Prod one, Database names swapped, Prod settings from `databases.py`, the Building blocks it reads copied (8.5).
- It prints the import line to change in each Scheduled run that imports the Dev file, and edits none (B12).

## Files

- the table objects' module (promote)
- tests

## Comments
