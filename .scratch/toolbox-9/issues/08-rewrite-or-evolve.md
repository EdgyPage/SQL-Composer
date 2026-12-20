# Rewrite or evolve, and the move from 8.10

Type: grilling
Status: resolved
Blocked by: 01, 04, 07

## Question

With the audit (01), one file per table (04) and the Workflows decided (07): is 9 a fresh
Toolbox folder built to the decisions, keeping only parts that earn their place, or 8.12
changed in steps? And how does a Project move from 8.10, 8.11 or 8.12 to 9 (Q5): one Upgrade
step, a one-time converter, or a fresh Project with its tables' logic carried over?

## Answer

Grilled 2026-12-19 (the user: "all as you said").

- **Keep the engine, rewrite the shell** (Q1 c): the SQL engine (`clauses`, `tables`,
  `writing`, `joins`, `windows`, `stacking`, `lean_hive`, `calculations` and their kin) moves
  into `core/` with its tests, unchanged. `Project`, the tables layout, `onboarding/`,
  `schedule/` and the Upgrade are written fresh against new tests; the old shell
  (`project.py`'s 12,887 lines, `workflows.py`, `decisions.py`, the Upgrades before 8.10) is
  deleted, not adapted.
- **The user's logic code unchanged** (Q2): `statement`, `FROM`, `SELECT`, `AS`, conditions,
  joins and windows stay as they are, a rule of the build; moving a table moves its logic
  into its `.py` without changing it.
- **One Upgrade step, `to_9`** (Q3): from 8.10 and 8.11 the existing steps run to 8.12 first.
  `to_9` writes each `references/<db>__<t>.py` and its Table notebook's logic cell into
  `tables/<db>/<t>.py`, carrying the `.hql`; moves the old notebooks, the Workflow notebooks,
  `registry.csv` and the per-Database files to `admin/removed/`; writes the workbench and
  onboarding notebooks; merges the two logs. Steps before 8.10 are deleted (map Q5).
- **Scheduled runs keep running** (Q4): `to_9` rewrites each `project.load(...)` line in
  `scheduled_runs/<name>/` into an import from `tables/<db>/<t>.py`, leaves the Build and Run
  cells (`build_run` and `run` stay in 9) and marks them: the loop section can replace them.
  No file there moves (the user's rule, 2026-11-14).
- **8.12 to main first** (Q5): exported once its CI passes, independent of 9; pushing main
  stays the user's step.
