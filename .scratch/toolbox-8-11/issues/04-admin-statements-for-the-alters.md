# Admin statements for the ALTERs that have none

Type: task
Status: open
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
