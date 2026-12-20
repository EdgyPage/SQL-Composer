# Convert writes tables' files

Type: task
Status: open
Blocked by: 06, 10
Size: L

## Question

The Conversion moved into `onboarding/`, ending in each table's `.py` and `.hql`.

## Settled

Planning 07 Q3, Q8; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `converting.py` moved into `onboarding/` unchanged in what it reads; `onboarding.convert(...)` writes each table's file (B1) and `.hql`.
- It stops before it writes over a file, with 8.12's per-file `OVERWRITE`, archiving what it writes over to `admin/removed/`.
- No batches, `finished/`, batch index or `run_values.json`.

## Files

- `sqlglot_composer/onboarding/` (convert)
- `sqlglot_composer/converting.py` (moved)
- tests

## Comments
