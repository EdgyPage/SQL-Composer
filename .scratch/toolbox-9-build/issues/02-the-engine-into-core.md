# The engine into core/, and a check that walks subfolders

Type: task
Status: open
Blocked by: 01
Size: L

## Question

P1 (planning 08 Q1, 07 Q9): the SQL engine moved into `core/` unchanged, and the pasted-folder check able to hold subfolders.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- The engine's modules (clauses, tables, writing, joins, windows, stacking, lean Hive, calculations and their kin; the list settled in the ticket's first phase from `tools/toolbox_registry.py`) in `sqlglot_composer/core/`, with an `__init__.py`; every public name still imported from `sqlglot_composer`; their tests unchanged but for imports.
- `checks.check_folder` and the export's version hash list walk every subfolder, each file by its relative posix path such as `core/writing.py`; a stale file in a subfolder stops as an extra one.
- `tools/toolbox_registry.py` lists the subfolders and holds imports one way (nothing outside `onboarding/` imports it, once it exists).
- The whole suite passes at both sqlglots, both snapshots written again.

## Files

- `sqlglot_composer/` (the moved modules, `core/__init__.py`, `checks.py`), `tools/toolbox_registry.py`, `tools/export_clean.py`, the tests' imports.

## Comments
