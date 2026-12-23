# ORC or PARQUET, by the user's choice

Type: task
Status: open
Blocked by: 45
Size: M
User-facing: yes

## Question

The user, 2026-12-23: "make sure we can save as ORC or PARQUET". The engine takes `stored_as="ORC"` or
`"PARQUET"` and keeps a script's `STORED AS`, but a table 9 adds, converts from a query or a
workbook, or opens from the builder becomes ORC without a word.

## Settled

- `admin/databases.py`'s `DEV` and `PROD` take `"stored_as"`, `"ORC"` or `"PARQUET"`, the format of each new
  table 9 writes a file for. Left out, it is ORC, as today, so no Project needs an edit. Another value
  is refused, naming the two.
- Every Saved table's file 9 writes says it, `stored_as="ORC",` or `stored_as="PARQUET",`, with a short
  comment that the other is allowed: `add_table`, `convert`, `convert_workbook`, the builder's table and
  the Saved table Template. A script's own `STORED AS ORC` or `PARQUET` wins over the setting. A script's
  other format, such as `TEXTFILE`, can't be written: the setting's is used and the report says so.
- A table promoted keeps its dev file's format. An upgraded table keeps the one it had.

## Done when

- The above, each with its test, both formats run through create, write, export, compare, promote,
  `check(query)`, a column added by `change_column`, and an Upgrade, with the CREATE checked.
- For PARQUET, `change_column(..., remove=True)` works; for ORC it is refused, as ticket 38 has it.
- Where the format was changed in a file after the table was created, `check(query)` and `create(execute)` say the
  warehouse's table has the other format and what to do; nothing drops or converts a table.
- The onboarding notebook and `help(SavedTable)` say how to choose. The Example projects show one Parquet table.

## Files

- `sqlglot_composer/onboarding/`, `project_databases.py`, `project_templates.py`, `project_9.py`
- `sqlglot_composer/tables_9.py`, `builder_open.py`, `builder_page.py`
- `tools/example_project.py` and its sources, `example_projects/`
- their tests

## Comments
