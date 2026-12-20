# The engine into core/

Type: task
Status: open
Blocked by: 01
Size: L

## Question

The SQL engine moved into `core/`, unchanged.

## Settled

Planning 08 Q1, 07 Q9; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The engine's modules (the list settled in the first phase from `tools/toolbox_registry.py`: clauses, tables, writing, joins, windows, stacking, lean Hive, calculations and their kin) in `sqlglot_composer/core/` with an `__init__.py`; every public name still imported from `sqlglot_composer`.
- Their tests unchanged but for imports; a test that must change otherwise means the move changed behaviour: stop and ask.
- The whole suite passes at both sqlglots; both snapshots written again.

## Files

- `sqlglot_composer/core/` (the moved modules)
- `sqlglot_composer/__init__.py`
- `tools/toolbox_registry.py`
- the tests' imports

## Comments
