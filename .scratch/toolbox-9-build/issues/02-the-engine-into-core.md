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
- the tests' imports, and `tests/` helpers that find a module by name (`toolbox_module`)
- Every repo check and tool that names a moved module's path or the Toolbox's file list:
  `sqlglot_composer/checks.py` (the import self-check, the hash list), `tools/export_clean.py`,
  `tools/offline_policy.py`, `tools/code_audit.py` (their reviewed sites, moved with their file:
  the same site, a new path, needs no new OK), `tests/repo/known_breaks.py`, `tools/` generators
  that read a module's source by path; generated files they write again (`docs/main/`,
  `copilot/`, `example_projects/` if a path appears in them).
- `tests/snapshot/known*.txt`, written by the whole suite with SNAPSHOT_WRITE=1.

## Comments

- Coordinator, 2026-12-20: built on `toolbox-9`. A user still pastes one folder: `core/` is a
  subfolder of `sqlglot_composer/`, and the import self-check must still pass on a pasted
  copy (ticket 03 makes it walk subfolders; until then keep it passing, by listing `core/`'s
  files if it must). An `ALLOWED` or `AUDITED` entry moved with its file, unchanged, is not a
  new entry.
