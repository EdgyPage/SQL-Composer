# The Project, its check, and the workbench

Type: task
Status: open
Blocked by: 03
Size: L

## Question

P2b (planning 07 Q1, Q5, Q7): the `Project` object, Decision lines rewritten, the workbench notebook, `admin/` trimmed.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- `Project.tables` walks `tables/<db>/`; `Project.check()` prints what waits on the user, naming each file and Decision line.
- A Project action rewrites only an `UPPER_CASE = ...` line (an ast-located edit), every other byte kept.
- `admin/workbench.ipynb`: name a table, see its Hive, rows and lineage.
- `admin/` keeps `databases.py`, the version file, `removed/`, lineage, `templates/`; one log in place of `sent.csv` and `admin_log.md`; no `registry.csv`.

## Files

- `sqlglot_composer/project_9.py` (or the name settled), `project_templates.py` (9's templates), new tests.

## Comments
