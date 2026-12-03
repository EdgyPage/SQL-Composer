# Admin statements for the ALTERs that have none

Type: task
Status: resolved
Blocked by: -
Size: L

## Question

No admin function renames a table, changes a column, sets a location or adds a Partition;
the user didn't know whether the Toolbox lacked them or the docs were unclear.

## Settled

The map's Q7, Q8, Q9 and Q23 to Q26. Each for the user's own Saved tables (`location=`);
a table that isn't one is refused as today, the refusal naming `unchecked_hive` as the way to
run it anyway. Each shows what it changes and what can't be undone before its Hive, as every
Admin statement does, and is logged.

- **`project.rename_table("mart_dev.a", "mart_dev.b")`**, a Project action: moves and rewrites
  the Table folder, the Table reference, the Database module and every notebook importing it,
  registry and Lineage state followed, the old files archived; it gives back
  `ALTER TABLE ... RENAME TO` for the user to run. Refused where the new name is taken.
- **`admin.change_column(t, "old", name="new", type="bigint")`**: `ALTER TABLE ... CHANGE
  COLUMN ... CASCADE`; the Table reference's columns written again; each notebook whose logic
  names the old column named, never rewritten; a type change Hive 3 refuses by default
  (`hive.metastore.disallow.incompatible.col.type.changes`) refused, naming drop, create
  again, write again; a partition column refused.
- **`admin.set_location(t)`**: `ALTER TABLE ... SET LOCATION` to the location the Table
  reference names, for a table with no Partitions, warning that no file moves; one with
  Partitions refused, naming `move_to_own_folder`.
- **`admin.add_partitions(t, where=...)`**: `ALTER TABLE ... ADD IF NOT EXISTS PARTITION
  (...)`, each at the table's own folder for that Partition unless `location=` is given; a
  table with no Partition refused.
- `unchecked_hive`'s notes (`unchecked.py:571-615`) name each new function where an ALTER
  matches it.

## Done when

- Each function's Hive, check-first line and refusals, through the stand-in warehouse.
- rename_table's files: every import followed, the registry, the Lineage state; refused on a
  taken name; nothing written when refused.
- `help(admin)` and the admin module's list in `tools/toolbox_registry.py`.

## Answer

Built 2026-12-03, on branch `claude/t04-admin-alters-a3f17b` from 5fc32189, beside tickets 01,
02 and 05. No version raise: 8.10 stays until ticket 10.

- **`project.rename_table(old, new)`** (Q23), a Project action that gives back an Admin
  statement, `ALTER TABLE old RENAME TO new` (`admin.rename_statement`, which builds it as
  every Admin statement is built, so it is logged when sent). First it writes the files: the
  Table reference and the Table folder at the new name, its `location=` kept
  (`_write_table_renamed`, reusing 8.4's rename of a converted table), the old ones archived
  in admin/removed/, the registry and any batch record that made it followed, the checklist
  written again; then each file outside the table's own folder that imports its Table
  reference or names it in full (each Table notebook and its `.hql`, Building block, and
  Scheduled run and its `.hql`, `_files_reading`), its variable renamed only where the file
  imports `references.<stem>`; the Database modules (`_write_databases`); the Admin log; and
  the Lineage state, at its end. Its notes say what it wrote, that every notebook reading it
  stops at the new name until the ALTER is sent, that the files stay in `location=`, the undo
  (`project.rename_table(new, old)`), and `Check first: SHOW TABLES IN db LIKE 'new'`. The
  old name's folder is given back in this Python (`tables.give_back_folder`), so the renamed
  reference, and the undo, load in the same session (the beginner reader's costliest stop).
  Refused, writing nothing (`_table_to_rename`, before any write): a name taken, by a Table
  reference or a Table folder, on disk or in the registry; a name that isn't one; the same
  name; a new name in another Database (a Database module and a Database's folder are per
  Database, and a Saved table's `location=` is under its Database's: moving one is
  promote's job); a table promote's record names (its prod copy would be orphaned); and,
  as Q9, a table that isn't a Saved table, its refusal naming `unchecked_hive`. Past the
  spec, the batch records and the checklist: without them `compare` and the convert
  notebook would name a table that's gone. `admin/sent.csv` is history and keeps the old
  name; a Workflow notebook's names cell isn't rewritten (the user's own answer).
- **`admin.change_column(t, column, *, name=None, type=None)`** (Q24): `ALTER TABLE t CHANGE
  COLUMN old new TYPE`, with CASCADE only where the table has `partitioned_by=`, as
  `add_columns` writes it: CASCADE is about Partitions, and Hive writes nothing for it on an
  unpartitioned table. Made in a Project, it writes the column's line in the Table reference
  there and then (`project.write_column_changed`): its key and type in `columns=`, each item
  naming it in the call's other lists, such as `key=`, and each Alias naming it; it records
  the Lineage state; and it names each Table notebook, Building block and Scheduled run whose
  logic names the column, rewriting none. Made again, it finds the line written ("already").
  Outside a Project it says the line to write. Refused: no name= or type=; a name that isn't
  one or that another column has; a change that changes nothing; a partition column; a column
  the table hasn't got; a column whose type the Table reference doesn't give; and a type Hive
  3 refuses by default (`hive_types.is_type_change_allowed`: the same type, a number of the
  same rank or higher, text from any single value), the refusal naming purge=True with
  `admin.set_properties`, `admin.drop_table`, `create_table`, write again, and
  `unchecked_hive` for a warehouse that sets the setting false. Past what Hive's rule says,
  a decimal with fewer whole or fraction digits is refused too: it doesn't hold every value
  the old one did, which is the refusal's own reason; whether Hive's metastore check catches
  it couldn't be confirmed offline.
- **`admin.set_location(t)`** (Q25): `ALTER TABLE t SET LOCATION '<location=>'`; its notes say
  no file moves and what it reads then; a table with `partitioned_by=` refused, naming
  `admin.move_to_own_folder`.
- **`admin.add_partitions(t, *, where, location=None)`** (Q26): `ALTER TABLE t ADD IF NOT
  EXISTS` and one `PARTITION(...) LOCATION '...'` line for each mix of values `where=` gives
  (`equals`, `is_in`, `all_of(...)`), each at its own folder inside the table's, its value
  written as Hive names the folder (escaping as `FileUtils.escapePathName`). Refused: a table
  with no `partitioned_by=`; a condition that isn't equals or is_in on a partition column; a
  column given twice, or none for a partition column; a value that isn't one; an empty value,
  which Hive refuses; and `location=` for more than one Partition, as it is one folder.
- **Q9, a table that isn't yours**: `need_saved_table`'s fix, which every admin function and
  rename_table reach, ends naming `unchecked_hive("...")` (`help(unchecked_hive)`).
- **`unchecked_hive`'s notes** (`unchecked._ALTERED_BY`) name `admin.add_partitions`,
  `admin.change_column`, `admin.set_location` and `project.rename_table` where an ALTER
  matches; an ALTER of one Partition's own folder or column (`_A_PARTITIONS_OWN`) and a
  Partition's RENAME TO PARTITION name none.
- **`help(admin)`** lists every function and names `project.rename_table` and
  `unchecked_hive`; `admin.__all__` and `project.__all__` hold the new names. The ticket's
  "admin module's list in `tools/toolbox_registry.py`" is `ADMIN_NAMES` and `PROJECT_NAMES`
  in `tests/repo/test_toolbox_checks.py`: the registry lists files and their imports, and
  needed no change. `CONTEXT.md`'s **Project action** and **Admin statement** say each.
- **Tests**: `tests/test_admin_alters.py`, through the stand-in warehouse: each function's
  Hive, notes, check-first line and every refusal; each sent with `run_execute` and logged;
  `unchecked_hive`'s note for each ALTER; and, in a Project of mart.daily_runs read by
  mart.team_runs, its `.hql`, a Building block and a Scheduled run: rename_table's files,
  every reader followed, the Database module, the registry, the Admin log, the Lineage state,
  the undo in the same Python, each refusal writing nothing, a promoted table; change_column
  writing the Table reference and the Lineage state, naming the notebooks and writing none.
  The golden corpus gains the new Hive (`_alter_cases`); the Example gallery and the how-to
  page are written again from the new docstrings; both snapshots written again from
  whole-suite runs, at the pin and at 30.34.0.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 5fc32189)

Standards: three findings on the documented standards, four smells. Settled:

- **Fixed**: `x or default` (Plain expressions), three places: `add_partitions`' location, an
  `In`'s values, and an unreadable notebook in `_logic_naming_column`, each an `if`.
- **Fixed**: `_check_change` checked six things: `_check_new_name` and `_check_new_type`, the
  name checked before the column's definition is written (so `name=5` is refused in
  change_column's words). `_DROP`, `_ADD` are `_DROP_CLAUSE`, `_ADD_CLAUSE`; the folder comment
  no longer names a constant it doesn't hold.
- **Fixed**: the five globs in `_files_reading` and `_logic_naming_column` are one
  `_files_holding_logic`.
- **Answered, not changed**: `rename_statement` and `write_column_changed` are public names
  outside `__all__`, as every function one Toolbox file imports from another is (a private
  name is its file's own); `__all__` is what the user is taught. admin.py and project.py
  calling each other is the existing shape: project.py imports admin.py, so change_column's
  import of project.py is deferred, with its comment. The `clause` and `function` strings
  `_check_has_partitions` and `_value_compared` branch on are two values each and name the
  clause in their refusals; two lookup tables would be more to read. `rename_statement` is a
  Middle Man by need: `_admin_statement` is admin.py's own.

Spec: nothing missing. Settled:

- **Recorded above**: CASCADE only for a partitioned table; the refusals past the spec (another
  Database, a promoted table, the same name, a name that isn't one, a column with no type,
  `location=` for several Partitions); the batch records and checklist; `key=` and the Aliases
  written with the columns (the columns written again means wherever the Table reference names
  the column); the Table reference written when the Statement is made.
- **Fixed**: a decimal with fewer digits, which the type check let through, is refused.
- **Answered, not changed**: `\bCHANGE\b` is matched only in what follows `ALTER TABLE
  <name>`, where CHANGE has no other meaning; a Partition's own CHANGE is caught first.

### Beginner reader (newest Opus)

Its report: [reports/04-beginner-reader.md](../reports/04-beginner-reader.md), 27 stops. Fixed
here only what was clearly wrong (its last section says how): the undo in the same Python,
drop_table's docstring, the SET LOCATION note for a Partition, the type-change fix without
purge=True, the type wording, `name=5`, an empty Partition value, the Lineage state on
change_column's write, and three wordings. Left for the user (ticket 08's docs may take
some):

- the cheat sheet's order (`__all__`) against the module docstring's;
- the docstring examples printing `to_hive(...)`, not `show_hive`, so the notes aren't seen;
- "files" meaning the Project's files and the table's data files in rename_table's texts;
- "Check first" printed after rename_table has written the files, and nothing said if SHOW
  TABLES lists one (the undo);
- "by how your warehouse matches a file's columns: check them after", for a renamed column;
- `daily_runs.runs` passed as change_column's column, refused without saying to pass the
  name;
- `type="integer"` refused in create_table's words;
- set_location against move_to_own_folder, and how to "copy the files there first";
- need_saved_table's fix, now three ways in about 110 words;
- "the Database module" not a bold glossary term;
- a pre-5.0 managed table at its Database's default folder, whose folder Hive 3 may move on
  a rename, which rename_table doesn't DESCRIBE to tell;
- convert's Decision text "drop it with admin.drop_table first to rename it", which could
  name project.rename_table.
