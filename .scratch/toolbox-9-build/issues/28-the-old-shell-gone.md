# The old shell deleted, and 9's modules named

Type: task
Status: open
Blocked by: 48, 51, 52
Size: M

## Question

8.x's shell out, 9's names in.

## Settled

Planning 08 Q1; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

The rest of the first version of this ticket is tickets 42 to 50. Steps 28f and 28g of the
[inventory](../reports/audit-of-the-old-shell/inventory.md).

- `project.py`, `workflows.py`, `decisions.py`, `seeding.py` and what only they used deleted, by the
  inventory's lists, each name grepped first as the call graph doesn't follow attributes; the old
  tests 46 and 47 clear, deleted; `tests/upgrade_from/` keeps 8.10 on (O9).
- `project_9.py` is `project.py`, with a module-level `start()` and `upgrade()`, and `tables_9.py` is
  `saved_tables.py`; no name ends in `_9`. An 8.10 Project's own `upgrade.ipynb` upgrades it.
- `seed_copy`, `write_table_reference`, `export_hive` and a Scheduled run's own lineage page and Hive file
  go, on the user's word (2026-12-23); the steps to 8.11 to 8.13 stay (U11). The offline and code audit
  lists follow each renamed file, on the user's word, allowing nothing new.

## Files

- the old shell's files, and the modules and tests that import `project_9` or `tables_9`
- `tools/toolbox_registry.py`

## Comments

- Coordinator, from 13. The 8.13 shell still reads Hive through the shared conversion
  helpers. Once its callers go, finish moving the shared Hive reader under `onboarding/`
  and check the import boundary. Keep only one reader throughout the transition.
- Coordinator, from 15. Move the shared workbook modules into onboarding/ when the
  8.13 callers go. Keep ADR 0016's reader usable alone, including copilot/workbook_text.py.
  The builder needs the same vocabulary. Keep the registry's one-way boundary.
- Coordinator, from wave 9. A standalone run_query on an Unchecked statement in
  a Project still reached unchecked._append and wrote admin_log.md. Use B11's
  admin/log.csv for in-Project calls, including bare calls in a workbench or a
  Scheduled run. Log each send once, including those through LoggedSend. Keep
  standalone logging outside Projects.
- Coordinator, from 16. Move the shared comparison helpers from project.py into
  onboarding/ when their 8.13 callers go. Keep the report headings, warnings,
  Partition results, Key checks and Hivevar handling. Retire the batch-only
  instructions, extra Partitions list and reads of sent.csv.
- Coordinator, from 17. The comparison needs rows already in Dev. The old
  run_execute(table.logic.create(), execute) advice after a drop bypasses
  Project logging. Retire that path with an explicit Saved table action for
  the first CREATE. Use the table file's create(), check the external table
  and target, log the send and action and record Lineage under B14. Show when to
  use it in the notebook. Keep the onboarding cells free of warehouse writes.
