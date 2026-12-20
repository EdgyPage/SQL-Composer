# Adding, promoting and changing a table

Type: task
Status: open
Blocked by: 04
Size: L

## Question

P4a (planning 07 Q2, Q4, Q6): `add_table`, `promote`, `change`, the Admin statements as actions.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- `project.add_table(...)` writes a source's file from the warehouse (DESCRIBE, SHOW PARTITIONS) or one of the user's from the template, its logic to fill in.
- `SavedTable.promote()` copies the file from the Dev Database's folder to the Prod one's, Database names swapped, Prod settings from `databases.py`, the Building blocks it reads copied (8.5).
- `SavedTable.change(...)` takes each change 8.11's change_a_saved_table took, editing the file and running the ALTER.
- Removing a table archives its files to `admin/removed/` (8.11).

## Files

- `sqlglot_composer/onboarding/` (adding), the table objects' `promote` and `change`, tests.

## Comments
