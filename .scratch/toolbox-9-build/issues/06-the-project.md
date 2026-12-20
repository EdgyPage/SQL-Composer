# The Project: its tables and its Decision lines

Type: task
Status: resolved
Blocked by: 04
Size: M

## Question

The `Project` object, finding tables by their folders, and the one edit an action makes.

## Settled

B1, B8; planning 07 Q7; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `Project.tables` walks `tables/<db>/`; `project.table("mart_dev.team_days")` gives one; no `registry.csv`.
- A Project action rewrites only an `UPPER_CASE = ...` Decision line, located by `ast`, every other byte of the file kept; a test on a file with comments, odd spacing and a user's own lines.
- `databases.py` read for Dev and Prod as today.

## Files

- the Project's new module
- tests

## Comments
- Coordinator, 2026-12-20: 04's reader stop 2 (what `WRITE` means, and whether a constant
  such as `DAY` is a Decision line) is this ticket's: a Decision line is one of B1's named
  `UPPER_CASE` lines the Project rewrites; say so where the Project reads them.
- `tools/toolbox_registry.py` takes the new module's line here too; 20 adds its own: the
  coordinator merges the two.
- Tests phase: `tests/test_project_9.py` (15 tests) pins the seam "a Project on disk", on working module `sqlglot_composer/project_9.py`'s `Project(root)`: `.tables` lists each `tables/<db>/*.py` table object (ops, mart_dev, mart_prod; `.hql` beside ignored; a stale `admin/registry.csv` ignored and none written); `.table("db.t")` is the very object `from tables.db.t import t` gives, refused (ValueError naming `tables/<db>/<t>.py`) when no file; `.write_decision(table, NAME, value)` replaces only the module-level `NAME =` line's value span (python_literal), every other byte kept, on a file with prose, comments, a user's own line, odd spacing, a `KIND` inside a function and CRLF ends, and refuses (ValueError, file kept) a name with no line or not UPPER_CASE; `.dev` and `.prod` read `admin/databases.py` as `workflows.read_database_settings` does.
- Implement phase (blocked on the offline policy): `sqlglot_composer/project_9.py` holds `Project(root)`: `.tables` walks `tables/<db>/*.py`, `.dev`/`.prod` read `workflows.read_database_settings`, and `.write_decision` finds the module-level `NAME =` value by `ast` and swaps its byte span for `python_literal(value)` (the docstring says what a Decision line is, per 04's reader stop 2); `tools/toolbox_registry.py` lists it, as the comment above says. 10 of 15 tests pass. `.table` can't import `tables.<db>.<t>` by a computed name: the offline hook refused `importlib.import_module(f"tables.{database}.{table}")` (and the `getattr(module, table)` after it) as dynamic code, so it raises NotImplementedError after the no-file refusal. It needs an `ALLOWED` entry in `tools/offline_policy.py` for `sqlglot_composer/project_9.py`, `table`, `importlib.import_module` and `getattr` (reason: imports the Project's own table files by name, from its own `tables/` folder), which only the user may OK; then the import goes in (with the Project's root put on `sys.path` when absent).
- Review fixes: `table_file_path(name)` is the one function giving a table's file, by `shared.split_table_name`, and refuses a name with no Database (no bare unpack error); `table`'s local is `table_name`; `_decision_value` also finds `NAME: type = value`; the registry tuple rewrapped in order and its comment kept to two lines.
- Declined (Standards and Spec, `.table`'s NotImplementedError and `.tables` with it): not finishable in this phase. Leaving `table` out would drop the no-file refusal and `.tables` too; the import goes in once the user OKs the `ALLOWED` entry in `tools/offline_policy.py` named above. 5 of 15 tests fail until then.
- Wording phase: the beginner reader's report is [reports/06-beginner-reader.md](../reports/06-beginner-reader.md). Fixed: stop 1 (the docstring drops the shell, ticket and ADR words), 3 ("at the top level of <file>, below the table"), 5 (`table` is the name, as text), 7 ("is not a Decision line's name", and the fix points to UPPER_CASE), and 8's wording (`.dev`/`.prod` say what the dict holds and that an unfilled value reads "<DEV_DATABASE>"). Left for the user: 2 (which UPPER_CASE names are Decision lines), 4 (the `ALLOWED` entry), 6 (a friendly refusal for a missing file in `write_decision`), 8's bare `KeyError`, 9 (`table_file_path` public). The two changed refusals are new snapshot text, for the whole-suite phase.
- Coordinator, 2026-12-20: the user OK'd the offline policy entry ("Yes"): `ALLOWED` lists
  `project_9.py`'s `Project.table` calling `importlib.import_module`, to import a Project's
  own table file by its name; `Project.table` now does, with the Project's folder first on
  `sys.path`.

## Answer

project_9.py's Project(root) lists each table in tables/<db>/*.py, imports one by name (Project.table, through the offline policy entry the user OK'd), reads Dev and Prod from admin/databases.py, and write_decision rewrites only the value of a top-level UPPER_CASE Decision line, every other byte kept; a name not in UPPER_CASE is refused as no Decision line. table_file_path(name). 15 tests in tests/test_project_9.py.
