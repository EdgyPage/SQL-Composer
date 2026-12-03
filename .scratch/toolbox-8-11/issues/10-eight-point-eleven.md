# 8.11: the Upgrade step and the raise

Type: task
Status: open
Blocked by: 01, 02, 03, 04, 05, 06, 07, 08, 09
Size: S

## Question

The version the user named ("This is 8.11", 2026-12-03) and the Upgrade step every raise
ships. Never raised without the user's OK in chat when this ticket starts.

## Done when

- **`upgrades.to_8_11`, in `STEPS`** (the map's Q30): `admin/remove.ipynb`, the
  change_a_saved_table notebook and check_project.ipynb's text written again, each cell the
  user wrote kept; the Lineage state recorded as the Upgrade's; nothing sent; nothing under
  `scheduled_runs/<name>/` moved, renamed or taken out. No `# UPGRADE` mark expected.
- The Example projects frozen at 8.10 in `tests/upgrade_from/8.10/`, without their Lineage
  pages; `tests/test_upgrades.py` passes.
- `sqlglot_composer/version.txt` reads 8.11; how-to 28 upgrades to 8.11; the generated files
  written again at 8.11.
