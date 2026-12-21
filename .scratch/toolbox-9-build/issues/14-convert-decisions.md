# Convert's Decisions in the table's file

Type: task
Status: open
Blocked by: 13
Size: M

## Question

What convert asks of the user, answered in the file.

## Settled

B4; planning 07 Q3; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- A Script tag answered as a Decision line, such as `PERIOD_END = run_value(period_end)`; an unnamed column a Decision with a name proposed (8.12); Hive it can't read an Unchecked statement.
- Each printed as waiting, and named by `check()`.

## Files

- `sqlglot_composer/onboarding/` (convert's Decisions)
- tests

## Comments

- Coordinator, from ticket 09. Test a file imported once, then built on two Run days and
  with an explicit override. An eager `run_value(period_end)` at import loses the Run day.
  Keep the B4 spelling and the engine unchanged. The Script tag readers already accept a
  function and call it each time the Statement is built.
