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
- Coordinator, 2026-12-20: the map's B14 (the user: "I do not want to have to manage tables
  directly unless absolutely necessary. I want tracking and logging built in"): promote records the Lineage state for the Prod file it writes, and says in what it prints each file it wrote and each Scheduled run's line to change; its line in `admin/log.csv` waits on 08's log. `tools/toolbox_registry.py` and the module's imports are routine here.
