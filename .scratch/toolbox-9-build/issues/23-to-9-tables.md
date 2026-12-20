# to_9: each table into its file

Type: task
Status: open
Blocked by: 07, 08, 09, 12, 17, 21, 22
Size: L

## Question

The first part of the Upgrade.

## Settled

Planning 08 Q3; B1, B5; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `upgrades.to_9`, after the steps to 8.13: each Table reference and its Table notebook's logic cell into `tables/<db>/<t>.py` (B1), the `.hql` carried; a Table notebook's other code cells the logic uses carried, the rest kept in `admin/removed/`; each `SEED` line kept there (B5).
- The steps before 8.10 deleted.

## Files

- `sqlglot_composer/upgrades.py` (to_9, tables)
- tests/test_upgrades.py

## Comments
