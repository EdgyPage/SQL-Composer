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
- Coordinator, 2026-12-20: `project_9`, `tables_9` and `sqlglot_composer/lineage/` import
  one another as modules (`from . import project_9`, then `project_9.Project`), never by name,
  as wave 5's merge (97530c8f) left them: a name imported from one of them at the top makes an
  import loop. Keep to it in any import you add.
- Coordinator, 2026-12-20: B14 (the user: "I do not want to have to manage tables directly
  unless absolutely necessary. I want tracking and logging built in"). A column added is
  `ALTER TABLE ... ADD COLUMNS (...) CASCADE`, and a column retyped or renamed is `CHANGE
  COLUMN ... CASCADE`: no change drops the table or a Partition to change its columns. A table
  dropped purges its data and its metadata (the user: every table is external, and a drop
  purges both). change() and remove() show every edit before they write, record the Lineage
  state, and say what they did. Each also adds a line to `admin/log.csv` through
  `project_9.log_action(root, action, table, detail)`, which ticket 08 writes beside this one:
  leave that call out here; the coordinator adds it when both are merged.
