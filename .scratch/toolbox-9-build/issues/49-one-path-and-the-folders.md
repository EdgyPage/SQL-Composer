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
