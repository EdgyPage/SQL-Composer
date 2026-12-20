# project.check()

Type: task
Status: open
Blocked by: 06, 05
Size: M

## Question

What `check()` reports in 9.

## Settled

B13; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- Decision lines waiting on the user, each named with its file; a `.hql` older than its `.py`; a table file that doesn't import, with its error; a stale pasted Toolbox folder.
- `project.check(query)` also compares each source table's columns with the warehouse (today's check_references).

## Files

- the Project's module (check)
- tests

## Comments
