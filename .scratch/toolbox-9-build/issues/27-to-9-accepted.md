# to_9 accepted on frozen and in-use Projects

Type: task
Status: open
Blocked by: 26
Size: M

## Question

The three acceptance tests.

## Settled

Build map Notes, "Converts nicely"; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- On the Example projects frozen at 8.10 and 8.13 (`tests/upgrade_from/8.13/` frozen here) and on the in-use 8.10 Project (8.13's ticket 05): every table's Hive the same byte for byte; every Scheduled run the same rows, run as a scheduler runs it; every file in 9's layout or in `admin/removed/`.

## Files

- tests/upgrade_from/8.13/
- tests/test_to_9_accepted.py

## Comments

- Coordinator, from 26. `tests/upgrade_from/8.13/` is frozen already, by ticket 26; what is left is
  `tests/test_to_9_accepted.py`. Compare each table's Hive before and after, each one's create() and
  every write, and run each Scheduled run as a scheduler does, its rows before and after against one
  stand-in warehouse (`tools/notebook_runner.py`, and `tests/test_example_projects.py`'s stand-in
  Warehouse). `tests/test_upgrades.py` and `tests/test_in_use_project.py` hold parts of this: reuse
  their helpers, repeat none of their tests. A fault this finds in the Upgrade is fixed in the
  upgrade modules here, each with its test, and named in the Comments. Ticket 28 deletes the
  8.x shell next, so read the Hive of before from the files on disk (the exported `.hql`), or
  freeze it beside the fixtures, where a test would otherwise import `project.py`.
