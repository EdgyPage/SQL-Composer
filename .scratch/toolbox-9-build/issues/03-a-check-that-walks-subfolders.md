# A pasted folder checked with its subfolders

Type: task
Status: open
Blocked by: 02
Size: S

## Question

One folder copied in whole still installs the Toolbox, its subfolders checked file by file.

## Settled

Planning 07 Q9; spec stories 57, 58; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `checks.check_folder` and the export's version hash list walk every subfolder, each file by its relative posix path, such as `core/writing.py`.
- A stale file in a subfolder stops as an extra one; a missing one stops; a changed one warns, as today.
- Each subfolder has an `__init__.py`, which the check requires.

## Files

- `sqlglot_composer/checks.py`
- `tools/export_clean.py` (the hash list)
- tests/test_checks.py

## Comments
