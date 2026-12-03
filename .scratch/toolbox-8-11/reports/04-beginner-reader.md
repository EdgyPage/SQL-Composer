## Beginner-reader report, ticket 04: Admin statements for the ALTERs that had none

Read at 5fc32189 with ticket 04's working tree (2026-12-03), on the newest Opus, read-only: the
admin module's docstring and cheat-sheet order; the docstrings, notes and refusals of
`admin.change_column`, `admin.set_location`, `admin.add_partitions` and
`project.rename_table`; `need_saved_table`'s fix; `unchecked_hive`'s notes for the ALTERs. It
ran `tests/test_admin_alters.py` and three throwaway scripts in its scratchpad to print the
notes and refusals. The how-tos and Copilot files were left out (ticket 08). 27 stops.

## The three costliest

1. **rename_table's undo fails in the same Python** (stuck): "Can be undone:
   project.rename_table(new, old)", run in the session that renamed, was refused as two
   Saved tables sharing one folder, and so was `project.table_reference(new)`; the
   refusal's fix (give location= another folder) would break the rename. A fresh process
   worked.
2. **change_column writes the Table reference when it is made, not when it is sent**
   (stuck): "Run in a Project" reads as "sent"; making the Statement to look at it with
   show_hive writes references/; the "Wrote ..." note prints after "Check first:"; the write
   isn't in the Admin log and seems to add no Lineage state row (CONTEXT.md says one is
   recorded whenever a Table reference changes); CONTEXT.md says a Project action, not an
   Admin statement, changes files.
3. **rename_table's "files" means two things, and "Check first" follows the rename** (stuck):
   the Project's files in one paragraph, the table's data files in the next; "Check first:
   SHOW TABLES ... lists nothing" prints after the Project's files are renamed, and nothing
   says what to do if it lists a table.

A close fourth: set_location against move_to_own_folder, and "copy the files there first",
with no way named.

## Every stop

admin.py:

1. `__all__` (the cheat sheet) and the module docstring list the functions in different
   orders.
2. "rename_table renames a table: its files in the Project": "its files" read as data files.
3. The three new docstrings' examples print `to_hive(...)`; the older ones use `show_hive`,
   so the notes are never seen in a docstring.
4. change_column's write at build time (costliest 2).
5. "Hive 3 refuses ... a new type that can't hold every value of the old one ... It refuses
   any other, so this refuses it first": "It" against "this"; and bigint to varchar(5) was
   taken, though varchar(5) can't hold every bigint.
6. The note "renames the column runs of mart.daily_runs run_count" wants a "to".
7. "the rows written before may read NULL in run_count, by how your warehouse matches a
   file's columns: check them after": what that means and how to check is not said.
8. "Can be undone for a name" printed for a type-only change.
9. type="integer" refused in create_table's words, as column_definition runs first.
10. `admin.change_column(daily_runs, daily_runs.runs, ...)`, as drop_partitions takes
    columns: refused as "no column daily_runs.runs", not told to pass the name in quotes.
11. The type-change refusal's fix leaves out purge=True and set_properties before the drop,
    which drop_table's docstring says or the old files come back.
12. "a Saved table with no Partitions": unpartitioned, or partitioned and empty?
13. set_location's "So copy the files there first, or write the table again after": copy
    them how?
14. set_location against move_to_own_folder: neither says which to choose;
    check_table_reference names only the move.
15. "Add Partitions to a Saved table's list": which list, until a later line.
16. Two is_in conditions giving every mix of values took working out.
17. With one Partition, "reads the files in each one's folder" reads oddly.
18. `equals(t.dt, "")` gave `PARTITION(dt = '')` at the default Partition's folder; Hive
    probably refuses an empty value.
19. drop_table's docstring still says renaming a column needs a drop.

project.py:

20. "Rename one of your Saved tables: its files now": "files" again.
21. "files" as Project files, then as data files; "the table named so" took a reread.
22. "Check first" after the rename (costliest 3).
23. The undo in the same Python (costliest 1).
24. "Its files stay in ...: Hive renames a table whose files are in a folder you give without
    moving them": true for an external table; a managed one made before 5.0, at
    `<db folder>/<table name>`, may have its folder moved by Hive 3's metastore, and
    rename_table never DESCRIBEs.
25. "the Database module": not a bold glossary term.

tables.py:

26. need_saved_table's fix runs about 110 words over three ways; "send it as
    unchecked_hive(...)" read as though unchecked_hive sends it.

unchecked.py:

27. The SET LOCATION note named admin.set_location(t) for a Partition's own SET LOCATION,
    which set_location doesn't do, and for a partitioned table's, which it refuses.

## Clearly wrong, as the reader marked it

- The undo in the same Python (23).
- drop_table's docstring on renaming a column (19).
- The SET LOCATION note for a Partition (27).
- The type-change fix without purge=True (11).
- "can't hold every value" and "A type made wider can't be made narrower again" against what
  it took: bigint to varchar(5), decimal(12,2) to decimal(10,2) (5).
- name=5 raising a bare TypeError, as column_definition ran before the name check (9).

To check: the Lineage state on change_column's write; an empty Partition value; a managed
table's folder on rename; convert's Decision text "drop it with admin.drop_table first to
rename it" (project.py), which could name project.rename_table.

## What was fixed here

Only what was clearly wrong:

- **The undo** (23): rename_table gives the old name's folder back (`tables.give_back_folder`),
  so the renamed Table reference, and the rename back, take it in the same Python
  (`test_a_rename_is_undone_in_the_same_python`).
- **drop_table** (19): "that admin.add_columns and admin.change_column can't make, such as
  removing one".
- **The SET LOCATION note** (27): an ALTER of one Partition's own folder or column names no
  function (`_A_PARTITIONS_OWN`); a whole table's SET LOCATION still names set_location,
  whose refusal for a partitioned table names move_to_own_folder.
- **The type-change fix** (11): purge=True and admin.set_properties first, then drop, create
  and write.
- **The type wording** (5, 8): the docstring says which new types Hive takes by default, as
  is_type_change_allowed reads Hive's rule (text from any single value, varchar(5) included,
  as Hive takes it); a decimal with fewer whole or fraction digits is refused too. The notes
  say "A new name can be undone" only for a new name and "A new type can't be undone" only
  for a new type.
- **name=5** (9, in part): the name is checked before the column's definition is written, so
  it is refused in change_column's words. type="integer" is still refused by
  column_definition, in create_table's words.
- **Wording** (6, 17): "to run_count"; "reads the files in its folder".
- **An empty value** (18): add_partitions refuses `""`, which Hive refuses, saying rows with
  no value go to the Partition `dt=__HIVE_DEFAULT_PARTITION__`.
- **The first line** of rename_table (20): "Rename one of your Saved tables, in the Project
  and then in the warehouse."
