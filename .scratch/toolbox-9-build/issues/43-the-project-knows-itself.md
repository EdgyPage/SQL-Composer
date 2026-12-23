# A Project of 9 that knows itself

Type: task
Status: open
Blocked by: 27
Size: L
User-facing: yes

## Question

What the shared calls and `check()` miss in a Project of 9.

## Settled

The faults named below are in the [audit](../reports/audit-of-the-old-shell/checked.md), each reproduced there: read each one's entry before writing its
test, and make the test the way the audit reproduced it (its scripts are in `repro/` beside your
phase's scratch folder). Each fix has a test that fails without it. B1 to B14 hold. The engine in
`core/` changes only where an entry says so.

## Done when

- C1, H4, O5: one finder for both layouts (`admin/log.csv`, and 8.x's `admin/registry.csv`).
  `database_settings()` works in a Project of 9; a bare send is logged once in `admin/log.csv`,
  never twice through a table's own call; a Python step is named by its path from the Project's top.
- The import and `check()` say when a Project is behind this Toolbox, whichever version it is at,
  and name the call that upgrades it. 8.10's own `upgrade.ipynb` calls `project.upgrade()` on the
  module: a test holds that the way in it uses works on an 8.10 Project.
- A6, C3, C9 in `check()`: a blank left in quotes, a loop of tables (a table that reads itself is
  none), a `KIND` or `WRITE` that isn't one of its values.
- D1 for `write_decision`, D4, D8. The workbench shows where the Project lineage and the Lineage
  difference are exported.

## Files

The files section 4 of the inventory lists for 28b, and their tests.

## Comments
