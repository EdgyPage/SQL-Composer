# A table is one file, imported

Status: accepted 2026-12-20, to be built by Toolbox 9 (toolbox-9-build ticket 04); supersedes ADR 0010

ADR 0010 kept a Saved table's logic in its Table notebook's logic cell, and `project.load` read
the notebook as JSON and ran that cell with `exec`, the one reviewed `exec` in the Toolbox. Its
Table reference was a second file, in the Project's flat `references/` folder, and a notebook
reading another table loaded it the same way. In 9 each table is one Python file,
`tables/<db>/<table>.py`, its folder the real Database (`tables/ops/`, `tables/mart_dev/`), and
other code imports it as Python imports any module:

    from tables.mart_dev.job_days import job_days

A source table's file holds its docstring, its imports and its `Table(...)`. A Saved table's
file holds its docstring, its imports, its `SavedTable(...)` with the arguments its Table
reference had, its Decision lines (`KIND = ...`, `WRITE = ...`), the only lines a Project
action rewrites, and then its logic exactly as the logic cell held it. No decorator marks the
logic: `SavedTable` takes `create`, `preview` and `write` from its own file by name, as
`project.load` did, each read when it is asked for (`job_days.logic.write`), so a function
defined after `SavedTable(...)` is found, and so is one the file sets again later, as
`write = another_function`.

## Considered options

- **Keep the logic cell and `exec`.** Rejected: one table split over a notebook and a
  reference file, a second import system beside Python's, and the one `exec` the offline
  policy had to allow.
- **A decorator on each function, `@job_days.write`.** Rejected: a machine to learn before
  the logic, and B1 settled that the logic is copied in as the user wrote it.
- **Import each file by a path the code works out (`importlib`).** Rejected: the offline policy
  reads a module named by a variable as dynamic code; a plain import names the file in the
  code.

## Consequences

- A Worked example's logic copied into a table's file byte for byte gives the same Hive.
- A Project's folder is on Python's path where its notebooks and Scheduled runs run, so
  `tables` is a package of it; a table reading another imports it, and the Project finds its
  tables by walking `tables/<db>/`.
- The reviewed `exec` goes with the old shell, once 9's Upgrade moves each table into its file.
  `project.load` stays, over the import, for code written before 9 (ADR 0022).
