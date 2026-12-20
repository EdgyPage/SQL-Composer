# A table's file: Table and SavedTable

Type: task
Status: open
Blocked by: 02
Size: L

## Question

`tables/<db>/<t>.py` as B1 says, imported plainly.

## Settled

B1, B8; planning 04; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- A source table's file holds a `Table(...)`; a Saved table's a `SavedTable(...)`, its Decision lines and its logic, as B1 lays out; `SavedTable` takes `write`, `preview` and `create` from its module by name.
- Imported as `from tables.ops.job_events import job_events`; no `exec`; a Worked example's logic copied in byte for byte gives the same Hive.
- ADR 0018 (one file per table, imported) supersedes ADR 0010.
- The old shell untouched beside it; a working module name if needed (renamed in 28).

## Files

- the table objects' new module
- `docs/adr/0018-*`
- `tools/toolbox_registry.py`: the new module's line (what it may import).
- tests (new)

## Comments
