# Convert, the workbook path and compare, in onboarding/

Type: task
Status: open
Blocked by: 04
Size: L

## Question

P4b (planning 07 Q3, Q8): convert writing tables' files; the Formula workbook path; `compare`; `admin/onboarding.ipynb`.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- `onboarding.convert(...)` writes each table's `.py` and `.hql`, stopping before it writes over a file with 8.12's per-file `OVERWRITE`; Script tags as Decision lines; an unnamed column a Decision (8.12); Hive it can't read an Unchecked statement.
- A Formula workbook converted the same way (ADR 0016's path, re-pointed).
- `onboarding.compare(table)` optional, a tag filled from its Decision line.
- No batches, `finished/`, batch index or `run_values.json`.
- Convert writes each table's drawing (as 08 draws it) for the builder to open.
- `admin/onboarding.ipynb`; nothing outside `onboarding/` imports it.

## Files

- `sqlglot_composer/onboarding/` (convert, workbook, compare), tests; `converting.py` and the workbook modules moved in.

## Comments
