# One path, and the folders

Type: task
Status: open
Blocked by: 28
Size: L
User-facing: no

## Question

The flags that served two products, and where the modules live.

## Settled

Steps 28h and 28i of the [inventory](../reports/audit-of-the-old-shell/inventory.md), and its section 3's names. `workbooks/` holds the workbook modules,
as `builder_page.py` reads them too: `onboarding/` would loop back through the Project.

## Done when

- O6: `for_batch`, `table_files`, `from_files`, `batch`, `project=None` and `START_FROM` gone, 9's path the
  only one.
- The Hive reader in `onboarding/`, one reader only; the workbook modules in `workbooks/`, ADR 0016's
  reader usable alone; the registry's boundary holds. Paths in the offline and code audit lists
  follow each moved file, on the user's word (2026-12-23), allowing nothing new.
- No behaviour changes; every generated output keeps its bytes.

## Files

- `sqlglot_composer/`
- `tools/toolbox_registry.py`, `tools/offline_policy.py`, `tools/code_audit.py`
- `copilot/workbook_text.py`
- `tests/`

## Comments

- Coordinator, 2026-12-23, after 28. The inventory's tables are by the names of then: `project_9` is `project`, `tables_9` is `saved_tables`,
  and `for_batch` is gone. Take each flag's callers again before dropping it; `table_file=True`'s branch is the one kept.
- Two steps, in this order, each leaving the nearby tests passing: the flags (28h), then the moves (28i) with `git mv` alone.
  Moves: `onboarding_conversion.py` to `onboarding/scripts.py`, `onboarding_comparison.py` to `onboarding/compared_rows.py` (its
  `answered_tags` to `saved_tables.py` first), `converting.py`, `pivot_filters.py` and `workbook_conversion.py` into `onboarding/`, the nine
  other `workbook_*.py` into `workbooks/` without the prefix, `conversion_batches.py` into `upgrade_files.py`, 8.x's Templates into
  `upgrade_templates.py`, so 9's `START_TEMPLATES` become `TEMPLATES`, and `decision_types.py`'s texts to `upgrade_workflows.py`.
- `START_FROM`: a Scheduled run upgraded from 8.10 still has it in its parameters cell, and the Upgrade never takes a run apart. Left
  "" it is passed over. Given a name, the run is refused before anything is sent, saying that 9 has no such start and how to run the
  failed day again (`log.done()`'s `days = [...]`), never sent whole in silence. Hold both by test, on an upgraded run.
- `copilot/workbook_text.py` ships beside the Toolbox and must still read a workbook with only `workbooks/` near it, as ADR 0016 says; the
  Copilot files' text doesn't change. An 8.10 Project upgrades byte for byte as before.
- Main ships `sqlglot_composer/` whole: `tools/export_clean.py`, `checks.py`'s hashes and the README's list of files follow the moves.
