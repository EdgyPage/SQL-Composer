# SQL Builder stands alone, and saves Hive, not a drawing

Status: accepted 2026-12-24, built by Toolbox 9 (toolbox-9-build ticket 67); amends ADR 0019,
whose SQL Builder read tables through the user's `query` and wrote a Saved table's files

The user: "I want to minimize that as much as possible such that the builder submodule can work
independently." SQL Builder may be handed to a person who has no Project and no way to the
warehouse, so nothing in `sqlglot_composer/sql_builder/`, nor anything it imports, reaches
either. `SQLBuilder()` takes no `query`, and "Save as a table", "Read this table" and "Run the
Hive" are gone. Files go in and files come out.

- **In: CSVs**, from the Inputs folder, `inputs/` beside the notebook, from another folder, from
  an upload, or pasted. A file is named as its table, `ops.job_runs.csv`. The first rows of a
  large file are read, and that is said.
- **Out: what the conversion already takes**, in the Outputs folder, `outputs/`: a `.hql` of one
  SELECT, for `onboarding.convert(..., file=...)`; the same as `.txt`; and the Formula workbook.
  A file that is there is replaced only after a second press that names it.

## Why Hive and not a drawing

A file of the drawing itself was weighed: its shapes and answers, opened by SQL Builder and by
the Toolbox. It would be a format of ours to define, to version and to read, beside the two the
conversion reads. The user: "Check whatever convert or new_table accept and have that be the
standard format ... I don't want to develop yet another parsing capability."

- **One reader does for both.** `convert` reads the Hive a drawing gives as it reads anyone's.
  Drawing the shapes of someone's SQL, a later ticket, reads that same Hive, so opening a drawing
  and drawing a query are one job.
- **The Toolbox gains no format**, so no version of it to carry forward.

## Consequences

- The Formula workbook is what opens again as the same drawing, its sample rows with it.
- A `.hql` holds one table. A workbook opened that makes several is saved as a workbook alone.
- Saving again never changes a table converted before: `convert` keeps its own copy of the Hive,
  and converting again asks before it replaces anything. Nothing watches the file.
- To the person drawing, SQL Builder says SQL. That it is Hive's is said once, in its help.
- `tests/test_sql_builder_files.py` follows every import from `sql_builder/` and fails on one
  that leads to a warehouse or a Project.
