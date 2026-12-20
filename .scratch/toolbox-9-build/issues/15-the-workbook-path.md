# A Formula workbook converted in onboarding/

Type: task
Status: open
Blocked by: 13
Size: L

## Question

The workbook modules moved into `onboarding/`, ending in tables' files.

## Settled

Planning 07 Q8; ADR 0016; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The workbook reader, formulas, Power Query, pivots and pivot filters moved into `onboarding/`, unchanged in what they read.
- `onboarding.convert_workbook(...)` writes each table's file and `.hql`, with OVERWRITE as convert.

## Files

- `sqlglot_composer/onboarding/` (workbook)
- the workbook modules (moved)
- tests

## Comments
