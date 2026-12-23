# to_9 accepted on frozen and in-use Projects

Type: task
Status: resolved
Blocked by: 26
Size: M

## Question

The three acceptance tests.

## Settled

Build map Notes, "Converts nicely"; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- On the Example projects frozen at 8.10 and 8.13 (`tests/upgrade_from/8.13/` frozen here) and on the in-use 8.10 Project (8.13's ticket 05): every table's Hive the same byte for byte; every Scheduled run the same rows, run as a scheduler runs it; every file in 9's layout or in `admin/removed/`.

## Files

- tests/upgrade_from/8.13/
- tests/test_to_9_accepted.py

## Comments

- Coordinator, from 26. `tests/upgrade_from/8.13/` is frozen already, by ticket 26; what is left is
  `tests/test_to_9_accepted.py`. Compare each table's Hive before and after, each one's create() and
  every write, and run each Scheduled run as a scheduler does, its rows before and after against one
  stand-in warehouse (`tools/notebook_runner.py`, and `tests/test_example_projects.py`'s stand-in
  Warehouse). `tests/test_upgrades.py` and `tests/test_in_use_project.py` hold parts of this: reuse
  their helpers, repeat none of their tests. A fault this finds in the Upgrade is fixed in the
  upgrade modules here, each with its test, and named in the Comments. Ticket 28 deletes the
  8.x shell next, so read the Hive of before from the files on disk (the exported `.hql`), or
  freeze it beside the fixtures, where a test would otherwise import `project.py`.
- Tests phase: `tests/test_to_9_accepted.py`, seam the Upgrade on frozen Projects (`Project.upgrade()` to 9.0, whole, on copies of the 8.10 and 8.13 Example projects and the in-use 8.10 Project): each table's carried `.hql`, and its create() and every write from `export()`, byte for byte below the header, which 9 words its own way; each Scheduled run run cell by cell as a scheduler does, its rows and the tables it wrote in `tools/workflow_warehouse.py`'s `Warehouse`; and each file in 9's layout or `admin/removed/`, none lost. **Every assertion passes already**: tickets 23 to 25 converted these Projects and no fault was found in the Upgrade. With the Upgrade's result damaged on purpose, each kind of test failed. What is red is the snapshot alone, for the report "Upgraded the Project from 8.10 to 9.0." with 2 marks, which the whole-suite phase writes.
- Outside Files: `tests/fixtures/to_9_scheduled_runs.json`, what each Scheduled run gave before, recorded with the Toolbox of 56e83658 (8.10) and aed808c4 (8.13), not with this branch's old shell, so ticket 28 breaks nothing here. The in-use Project's runs go to the Example database, not the stand-in, and their writes are compared as the Hive sent, since the open batch's Unchecked statement (`mart_dev.team_day_ops_reports`) names its columns by the Staging tables' old names, which the stand-in refuses to run at 8.10 too.
- Implement phase: nothing to build. All 23 tests in `tests/test_to_9_accepted.py` pass with no Toolbox file changed, so no upgrade module was edited; `tests/upgrade_from/8.13/` was frozen by ticket 26. The only errors are 3 at teardown, all for the one new report text the snapshot lacks ("Upgraded the Project from 8.10 to 9.0.", 2 marks), left to the whole-suite phase.
- Review fixes: the one finding (Standards) holds and is left open, as `tests/workers.py` is outside this ticket's Files and is no routine edit. The line `GROUPS` needs: `"tests/test_to_9_accepted.py::upgraded": "to_9_upgraded",`. Until it is there the tests are right but may upgrade a Project again on each worker they reach. A group mark in the test file itself was declined: `GROUPS` is the one map. The Spec axis found nothing.
- Whole-suite phase, a routine edit outside Files: `tests/snapshot/known.txt` and `known-30.34.0.txt`, each written again by a whole-suite run with `SNAPSHOT_WRITE=1`, at the pin and at 30.34.0. They also take in what tickets 26 and 41 showed, as this branch started before that rewrite.

## Answer

`tests/test_to_9_accepted.py` upgrades five Projects whole to 9, the starter and intermediate Example projects frozen at 8.10 and at 8.13 and the in-use 8.10 Project, and holds the three Done when lines. It found no fault in the Upgrade, so no Toolbox file changed.

- **Every table's Hive.** Each `.hql` the old Toolbox exported is carried byte for byte. What 9 exports from the new `.py` has the same create() and writes, byte for byte; only the header above the first step differs, as 9 words it its own way.
- **Every Scheduled run.** Each of the eight runs cell by cell as a scheduler runs it, and gives the rows it gave before. The Example projects' three also leave the same rows in the tables they write, in the stand-in warehouse. The in-use Project's five are held by the rows they return and the Hive they send, not by the rows written: the stand-in can't run one of its Unchecked statements. The starters have no Scheduled run.
- **Every file.** Each is in 9's layout or in `admin/removed/`, and none is lost.

What the runs gave before is in `tests/fixtures/to_9_scheduled_runs.json`, recorded by the 8.10 and 8.13 Toolboxes themselves, so ticket 28 can delete the old shell.

Every Done when line holds. Left open, outside Files: the review's `GROUPS` line in `tests/workers.py`, which only saves time.
