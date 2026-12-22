# The old shell deleted, and the raise to 9

Type: task
Status: open
Blocked by: 27, 34, 41
Size: M

## Question

8.x's shell out, 9's names in.

## Settled

Planning 08 Q1; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `project.py`, `workflows.py`, `decisions.py` and what only they used deleted; working names renamed; the registry and the suite on 9 alone.
- The Hive reader and the workbook modules in `onboarding/`, one reader only, ADR 0016's reader
  usable alone (left by 13 and 15).
- The flags that serve two products (`for_batch`, `table_files`, `from_files`, `batch`) gone, 9's
  path the only one (O6); docstrings and pages say 9's calls alone (O8, H10), and the workbench
  shows where the Project lineage and the Lineage difference are exported.
- `check()` and the import say when a Project is behind and name `upgrade()` (H4, O5); a bare send
  in a Project of 9 is logged once in `admin/log.csv` (O5).
- An 8.10 Project still upgrades to 9.0; `tests/upgrade_from/` keeps 8.10 on (O9).
- The raise to 9 asked of the user before `version.txt` changes; then `version.txt` reads 9.0.

## Files

- the old shell's files
- `sqlglot_composer/version.txt`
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
