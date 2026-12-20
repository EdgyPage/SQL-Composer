# The Project: its tables and its Decision lines

Type: task
Status: open
Blocked by: 04
Size: M

## Question

The `Project` object, finding tables by their folders, and the one edit an action makes.

## Settled

B1, B8; planning 07 Q7; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `Project.tables` walks `tables/<db>/`; `project.table("mart_dev.team_days")` gives one; no `registry.csv`.
- A Project action rewrites only an `UPPER_CASE = ...` Decision line, located by `ast`, every other byte of the file kept; a test on a file with comments, odd spacing and a user's own lines.
- `databases.py` read for Dev and Prod as today.

## Files

- the Project's new module
- tests

## Comments
- Coordinator, 2026-12-20: 04's reader stop 2 (what `WRITE` means, and whether a constant
  such as `DAY` is a Decision line) is this ticket's: a Decision line is one of B1's named
  `UPPER_CASE` lines the Project rewrites; say so where the Project reads them.
- `tools/toolbox_registry.py` takes the new module's line here too; 20 adds its own: the
  coordinator merges the two.
