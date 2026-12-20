# 8.13: the Upgrade step and the raise

Type: task
Status: open
Blocked by: 01, 02, 03, 04, 05
Size: S
User-facing: yes

## Question

The raise the user approved (Toolbox 9 map, ticket 11: "8.13 approved") and the Upgrade step
every raise ships.

## Done when

- **`upgrades.to_8_13`**, in `STEPS`: writes `admin/run_logs.ipynb`; leaves every file in
  `scheduled_runs/<name>/` as it is (map Notes); a convert notebook passing `overwrite=True`
  marked with the `OVERWRITE` line to use.
- The Example projects frozen at 8.12 in `tests/upgrade_from/8.12/`, without their Lineage
  pages; `tests/test_upgrades.py` passes, and Upgrades from 8.10, 8.11 and 8.12 to 8.13 do, and from the in-use Project (05) with its three acceptance tests.
- `sqlglot_composer/version.txt` reads 8.13; how-to 28 and the README upgrade to 8.13; the
  generated files written again.

## Files

- `sqlglot_composer/version.txt`, `sqlglot_composer/upgrades.py`.
- `tests/upgrade_from/8.12/`: new.
- The generated files the version line is in.

## Comments
