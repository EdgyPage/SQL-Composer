# change and remove

Type: task
Status: resolved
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
- Tests phase: `tests/test_change_and_remove_9.py` (22 tests) pins the seam "a Project on disk": it writes `admin/databases.py`, `tables/ops/job_events.py` and `tables/mart_dev/job_days.py`, imports the table through `Project.table`, and calls `job_days.change(execute, ...)` with an execute that keeps what it is sent: `add_columns={"fails": "bigint"}` sends `ALTER TABLE mart_dev.job_days ADD COLUMNS ... CASCADE` and writes the column into the file (create()'s Hive has it), the file from `KIND = ` on unchanged; `rename={"events": "event_count"}` and `retype={"minutes": "bigint"}` each send `CHANGE COLUMN ... CASCADE` and edit the file; no column change sends a DROP; a column the table lacks is refused (ValueError naming it), nothing sent or written; `add_partitions=<Condition>` sends `ADD IF NOT EXISTS PARTITION(...)`, the file untouched; `drop_table=True` sends a DROP TABLE that purges; the Hive, the file and the column are printed before the first send; the Lineage state gets rows recorded by `change(`; it prints the file and the column; no change given is refused (ValueError matching `change(`). `job_days.remove()` moves the `.py`, and an exported `.hql`, into `admin/removed/` byte for byte, leaves other tables, records the Lineage state by `remove(`, and prints the file and `admin/removed/`. Each fails as `change`/`remove` are missing.
- Implement phase: `SavedTable.change(execute, *, add_columns=, rename=, retype=, add_partitions=, drop_table=False)` and `SavedTable.remove()` in `sqlglot_composer/tables_9.py`. change() checks every change first (admin.change_column's own checks for rename/retype), prints each file edit and show_hive of the steps, sends them, then writes the columns into `SavedTable(...)`'s `columns=` (and key= etc. for a rename; a new column goes before the partition columns), leaving the logic untouched, records the Lineage state as `<file> <call>` and reports. Choices left open: rename and retype of the same column make one CHANGE COLUMN; drop_table=True must be given alone and keeps the file, sending `SET TBLPROPERTIES ('external.table.purge'='true')` then `DROP TABLE IF EXISTS ... PURGE`; remove() moves the `.py`, `.hql` and `.hivevars` into `admin/removed/<time>-<db>.<table>/` and refuses a table another table file imports; neither touches the in-memory table (the report says to import it again). The 17 teardown errors are only the snapshot (new printed and Hive text), for the whole-suite phase. Outside Files: `lineage/lineage_state.py` still asks 8.x's registry whether a gone table was removed, so after remove() it prints "the registry doesn't mark it removed ... remove_table" and keeps the table's rows.
- Fix phase: listed the ten admin and project private names tables_9.py's change() and remove() reach in tests/repo/test_dead_code.py's PRIVATE_SEAMS, as ticket 05 did for running's. The snapshot errors from the new ALTER/ADD COLUMNS text and the job_days message are left for the whole-suite phase.
- Review fixes: one `_with_columns(t, columns)` in place of the two copy-and-set lines; the
  docstring says "It refuses a call that gives no change"; change() names its dicts `adds`,
  `renames`, `retypes`, never rebinding its arguments; `.core.trees` imported in order (Node
  stays: the CHANGE COLUMN's old name is a bare column, and core/tables has no function for
  it). 25 pass; the 17 teardown errors are still only the snapshot.
- Declined, Standards (admin's builders copied, PRIVATE_SEAMS): holds, but the fix is in
  `admin.py`, outside Files: admin.change_column's public form writes an 8.x Table reference
  line and names admin.change_column in its notes, admin.add_columns needs a DESCRIBE query,
  and admin.drop_table sends no purge, so none fits as is. Left to the maintainer: public
  admin builders for CHANGE COLUMN, ADD COLUMNS and the purging drop, then these seams go.
- Declined, Spec (remove() refuses an imported table, moves .hivevars, a timed subfolder):
  8.11's remove_table names its archive `admin/removed/<yyyymmdd-hhmmss>-<name>`, moves the
  whole Table folder (whose files these are), and keeps a Table reference another table reads;
  in 9 the file is the reference, so refusing is that keeping.
- Declined, Spec (drop and remove split): 8.11's remove_table calls no warehouse either and
  only prints admin.drop_table's Hive; change(drop_table=True) is the drop, as B14 asks.
- Declined, Spec (rename and retype merged; drop_table alone): admin.change_column takes
  name= and type= in one CHANGE COLUMN too; a dropped table has nothing left to change.
- Declined, Spec (lineage_state.py after remove()): holds, outside Files; left to the
  maintainer. Status stays open until the finish phase.
- Wording phase: the beginner reader's report is
  [reports/12-beginner-reader.md](../reports/12-beginner-reader.md), its local paths written as
  `<user folder>` and `<scratchpad>`. Fixed in tables_9.py: stops 1 (no CASCADE in the class
  line), 2 (before the partition columns), 3 (the warehouse's list of the table's Partitions,
  where equals comes from, `equals(<table>.dt, ...)` in the refusal), 4 (KIND = and WRITE =),
  5 (restart the kernel, then import again, in the docstring and the report), 6 (a new type
  can't be undone, in the docstring; the long line wrapped), 9 (`show_hive(*steps)`, no
  `steps[0]`), 12 ("its definition in the warehouse"), 13 (the call echoed in double quotes),
  14 ("rename the column events to event_count", "make the column minutes bigint (was int)")
  and 16 (remove() says the warehouse table stays). Left for the user: 7, 10 and 11 (admin.py's
  text), 8 (the Lineage state's "Not recorded" and the write() it needs changed), 15 (columns=
  rewritten on one line). 25 pass; the 17 teardown errors are only the snapshot.

## Answer

SavedTable.change(execute, *, add_columns, rename, retype, add_partitions, drop_table) checks every change first, prints each file edit and its Hive, then sends ADD COLUMNS or CHANGE COLUMN ... CASCADE, ADD IF NOT EXISTS PARTITION, or a purging DROP TABLE given alone (B14: no change drops a table to change its columns); it writes the new columns into the file, records the Lineage state, and logs itself in admin/log.csv. SavedTable.remove() moves the .py, .hql and .hivevars to admin/removed/<time>-<db>.<table>/ and refuses a table another table file imports. tests/test_change_and_remove_9.py.
