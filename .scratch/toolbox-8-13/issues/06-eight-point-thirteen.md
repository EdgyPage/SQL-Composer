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
- `tests/test_upgrades.py` (`AWAITING_ITS_STEP` emptied of what the step now writes),
  `tests/test_in_use_project.py`, and `tests/snapshot/known*.txt` written by the whole suite
  with SNAPSHOT_WRITE=1.

## Comments

- Coordinator, 2026-12-20: what 02 and 04 left for this step, each in `AWAITING_ITS_STEP`
  until it is written: `admin/run_logs.ipynb`, `admin/scheduled_runs.ipynb`,
  `admin/templates/scheduled_run.py`, and the lines inside `scheduled_runs/weekly_team/`
  (`weekly_team.hql`'s header from `export_run_hive`, which no longer names the Build cell;
  the notebook's lines), rewritten in place, never moved or renamed; and the Project's own
  `warehouse.py` words "a Scheduled run's Run cell" (`_WAREHOUSE_WORDS_8_6` in `upgrades.py`
  shows how an earlier step rewrote them). A Scheduled run made before 8.13 keeps its Build
  and Run cells: the step adds no loop to it (how-to 31 shows the user how).
