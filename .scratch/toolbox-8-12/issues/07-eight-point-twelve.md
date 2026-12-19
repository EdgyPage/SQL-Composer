# 8.12: the Upgrade step and the raise

Type: task
Status: open
Blocked by: 01, 02, 03, 04, 05, 06
Size: S

## Question

The version the user named ("go to 8.12 on main when the time comes", map Q2, Q26) and the
Upgrade step every raise ships.

## Done when

- **`upgrades.to_8_12`, in `STEPS`**: the convert notebooks' names cell gains `OVERWRITE = {}`
  and step 1 passes it, each cell the user wrote kept; each batch's `fresh/` archived to
  `admin/removed/` (map Q23); nothing under `scheduled_runs/<name>/` moved, renamed or taken
  out.
- The Example projects frozen at 8.11 in `tests/upgrade_from/8.11/`, without their Lineage
  pages; `tests/test_upgrades.py` passes, and an Upgrade from 8.10 straight to 8.12 does.
- `sqlglot_composer/version.txt` reads 8.12; how-to 28 upgrades to 8.12; the generated files
  written again at 8.12.

## Files

- `sqlglot_composer/version.txt`, `sqlglot_composer/upgrades.py`.
- `tests/upgrade_from/8.11/`: new.
- The generated files the version line is in.

## Comments
