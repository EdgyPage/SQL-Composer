# Scheduled runs on 9's layout

Type: task
Status: open
Blocked by: 05, 08
Size: L

## Question

8.13's loop in `schedule/`, a Scheduled run importing tables' files.

## Settled

B2, B3, B4; planning 06; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- 8.13's day helpers, `run_log` and loop template in `sqlglot_composer/schedule/`, still exported from `sqlglot_composer`.
- `project.new_scheduled_run(...)` writes the loop importing tables' files; `build_run` adds the writes of each table read up the chain; `leave_out` kept (B3); `run_value(function)` kept, no `run_values.json` (B4).
- `START_FROM` gone (B2); building an `append` write in the loop warns that a rerun day adds its rows again, naming `replace_partition`.
- A run on the Example database as a scheduler runs it, its Run log read back; `admin/run_logs.ipynb` collates.

## Files

- `sqlglot_composer/schedule/`
- the Scheduled run template
- tests

## Comments
