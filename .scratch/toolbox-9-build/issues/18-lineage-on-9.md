# Lineage on 9's layout

Type: task
Status: open
Blocked by: 05, 06
Size: M

## Question

The Lineage state, difference and pages reading `tables/`.

## Settled

B6; planning 08; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `admin/lineage/lineage_state.csv` recorded by `export()` and each action; the Lineage difference and the Project lineage pages as 8.8 and 8.7 give them, from tables' files.

## Files

- `sqlglot_composer/lineage/` (the lineage modules moved in)
- tests

## Comments
- Coordinator, 2026-12-20: moving the lineage modules into `lineage/` changes their imports
  in `tables_9.py` (05's `PRIVATE_SEAMS` into `effective_logic`, which this ticket may make
  public) and in every module that imports them, `tools/toolbox_registry.py`, the export's file
  list and the tests' imports: all routine here, as 02's move was. Ticket 11 edits
  `tables_9.py` beside this; the coordinator merges the two.
