# Usability scenarios W13 and W14

Type: task
Status: resolved
Blocked by: 03, 06
Size: S

## Settled

The map's Q29: W13, a converter given the user's state-based script shape (map Q13), with
staging loaded by INSERT INTO in one run and INSERT OVERWRITE in another; W14, a fresh start
after a Conversion given up. Written by `tools/usability_scenario_files.py`; each run only
when the user asks (docs/usability-loop.md), records in `.eval-local/`.

## Answer

Neither scenario was run: a round runs only when the user asks. Both are written by
`tools/usability_scenario_files.py`, built into `tools/usability_scenarios/W13/` and
`W14/`, and held by `tests/journeys/test_usability_scenarios.py` (each reference end passes
its key; W14 and W13 fail their keys before their end).

**W13.** One Conversion, `state`, of two scripts of the user's shape (map Q13): `owner_state.hql`
loads its staging table with INSERT INTO and keeps each job's newest by ROW_NUMBER() kept at 1;
`priority_state.hql` loads with INSERT OVERWRITE and keeps it by a join to MAX(version_n), the
two pairings of the journeys in `test_workflow_journeys.py`. The user wants `mart_dev.owner_history`
and `mart_dev.priority_history`, written, compared, and written again. The key is the originals'
rows from the warehouse, plus `WRITE = "newest_version"` and `VERSION = "version_n"` in each Table
reference, a compare that Passed against each original, and `gone`: neither staging table nor
snapshot view kept as a table, Table folder or Table reference in dev.

**W14.** Starts from W13's end (`start_from`). The Conversion is given up: the key needs both dev
tables dropped from the warehouse (by the `DROP TABLE` the removal prints), each Table folder and
Table reference of the batch and the `reports__*_changes` references convert added gone, the
batch's folders gone, and `convert.ipynb`'s NAME and DECISIONS cells no longer naming it.

**Scorer.** Neither key can say "absent" with `holds`, so `usability_loop.score` gained a key's
`gone` (`tables` and `paths`, files or folders), reported as "left behind" and failing a run,
and a file entry's `lacks` (text it must not hold). Tests in `tests/test_usability_loop.py`.

**Snapshots.** Both gained the 49 texts the two reference ends show (as W12's commit did):
`known.txt` from a whole-suite run at the pin, the same hashes added by hand to
`known-30.34.0.txt`. No existing text changed.

### The review

Standards axis: no hard violation. Fixed: the pointless `value = prefix` alias and the
single-letter placeholders (one `{name}`), rows unpacked in place of `row[0]`..`row[3]`, the
`_made` name (now `state_tables_hive`), the two scenarios' repeated file dicts (`STATE_FILES`,
`STATE_GIVEN`), and `reference_w14`'s check, which matched the word "state" anywhere (it now
asks for check()'s "is registered, and each one registered is there"). Left: `STATE_RAN`'s
`_ran`, which matches the file's own `TAGGED_SCRIPT_RAN` and `RUN_LOG_RAN`; the wrapping of
`scenarios()`.

Spec axis, answered:

- *The archive isn't checked.* The key can't name `admin/removed/<stamp>-...`: a run's stamp is
  its own time. The archive is held by `tests/test_fresh_start.py`; the job text keeps its
  sentence so a run that deletes by hand is told not to.
- *The "gone" names were guessed.* Fixed: they now also name each folded table's Table folder
  and Table reference. The names follow `converting.dev_names`, `<table>_<its database>`.
- *The second write.* `reference_w13` runs `finish("convert")` (the Seed and first write) then
  `project.run_tables`, the second, as W12's end does; the key's rows don't change with it.
- *ROW_NUMBER and MAX differ as well as INTO and OVERWRITE.* By design, as the journeys pair
  them: a failure on one script is read with its pairing, and the Toolbox proposes the same write
  for both.
- *W14's docs are thin.* `remove_conversion` is mentioned once on `docs/main/how_to.html`, in
  the `admin/removed/` bullet, and nowhere in `copilot/`; the user can also find it in
  `admin/remove.ipynb`. Ticket 08's how-to is the fix. **Follow-up for 08 or 10:** when it lands,
  add its how-to to W14's `how_tos` in `fresh_start_scenarios` (`tools/usability_scenario_files.py`),
  so a change to it runs W14 again.

Found, not fixed (ticket 06's, not this one's): `remove_conversion` leaves the `RENAME` cell's
entries for a removed batch (`'reports.owner_history': 'owner_history'`), so W14's key doesn't
ask for it clean. check() doesn't name it.
