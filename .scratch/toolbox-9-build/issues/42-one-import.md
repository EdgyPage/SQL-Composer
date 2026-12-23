# One import: 9's final names

Type: task
Status: open
Blocked by: 27
Size: M
User-facing: yes

## Question

What a user's files import from 9, before the docs are written on it.

## Settled

Section 3 of the [inventory](../reports/audit-of-the-old-shell/inventory.md). The coordinator, 2026-12-23: `from sqlglot_composer import Project,
SavedTable, Table` is the one import a user learns, with `check_columns`, `script_tag_answers`,
`script_tag_function` and `with_result_names` beside it. `Table` is 9's, a subclass of the engine's.
`Project.start()` starts a Project; `project_9.start()` stays for ticket 28, whose `project.py` keeps a
module-level `start()` and `upgrade()`. The module files keep their working names until 28.

## Done when

- The names are public, with docstrings a beginner reads and an example each in the gallery.
- Every line 9 writes into a user's file imports from `sqlglot_composer` alone: the Templates, the
  notebooks, `add_table`, `convert`, the builder, promotion and the Upgrade. A test reads what each
  writes and finds no `_9` in it.
- The lineage finds a Scheduled run's Project by the new import, and still by the old one.
- The Example projects, their page and the gallery written again. An 8.10 Project upgrades to files
  with the final names (`tests/test_to_9_accepted.py`).

## Files

The files section 4 of the inventory lists for 28a.

## Comments
