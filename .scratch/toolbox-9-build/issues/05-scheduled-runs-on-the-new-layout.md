# Scheduled runs on the new layout

Type: task
Status: open
Blocked by: 04
Size: M

## Question

P3 (planning 06, spec stories 43 to 48): `schedule/`, holding 8.13's loop, helpers and Run log, a Scheduled run importing tables' files.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- 8.13's day helpers, `run_log` and the loop template in `sqlglot_composer/schedule/`, still exported from `sqlglot_composer`.
- `Project.new_scheduled_run(...)` writes the loop section importing tables' files; a run on the Example database as a scheduler runs it, its Run log read back.
- `admin/run_logs.ipynb` collates on the new layout.

## Files

- `sqlglot_composer/schedule/`, the Scheduled run template, tests.

## Comments
