# The Upgrade checks its result, and survives being killed

Type: task
Status: resolved
Blocked by: 25
Size: L
User-facing: yes

## Question

The user runs `to_9` once, on a real Project. Nothing may go missing without a word.

## Settled

The findings U1 to U10, U13, H7 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- Killed at any point (a test kills the process at several, as the review did), the next `upgrade()` or `check()` finds the half-done Upgrade first, puts the Project back from the archive and says so; no run ends "Upgraded" with a table missing (U1).
- `tables/__init__.py` is written by `start()` and `to_9`, so an installed package named `tables` never hides the Project's; the table listings skip it (U2).
- Before 9.0 is recorded, every planned table is imported and counted against the plan. One that imported before and doesn't now stops the Upgrade and restores the Project, naming the file and its error; one already broken before is named in the printed report (U3).
- `project.load()` in a table's logic or a Building block is rewritten as it is in a Scheduled run, or marked (U4). A script or notebook of the user's elsewhere in the Project that imports `references` or calls an 8.x Project action gets an `UPGRADE 9.0` mark (U5). An 8.x `project.` call in a Scheduled run that 9 has no method for gets one too (U8).
- A mark goes above its whole statement, and each marked cell is parsed again (U6). The same import twice is one meaning (U7). A user's file left in an old Table folder isn't read as a table and is named in the checklist (U9). Two meanings of one name between the reference and the logic are refused by name (U10). A Building block with a byte-order mark upgrades (U13).
- A Project from before 8.10 is warned at import and in `check()` with the advice `upgrade()` gives, and the "made before 8.0" sentence goes (H7).
- No file in `scheduled_runs/<name>/` moves; every table's Hive keeps its bytes.

## Files

- `upgrades.py`, `upgrade_tables.py`, `upgrade_admin.py`, `upgrade_runs.py`
- `project.py` (`upgrade_in`, `_versions_behind`, `check`), `project_9.py` (`start`, the listing, `check`)
- `tests/test_upgrades.py` and its neighbours

## Comments

- RED. `tests/test_upgrade_checks_itself.py`, every test failing on the missing behaviour, through `Project(root).upgrade()`, `Project(root).check()`, `project_9.start()` and the import warning, on copies of the frozen starter. A kill is the Project copied right after the nth change on disk, a file opened to write still empty, so no process is started (a new one needs an `ALLOWED` entry and the user's OK). Choices the tests pin: the next `upgrade()` says "put the Project back", then goes on to upgrade in the same call; `check()` says it on its first line; a load in a table's logic that can't be rewritten is marked, not refused; `Project.check()` in 9 also names a version from before 8.10.
- BUILT. The Upgrade to 9 copies the Project into `admin/upgrade_unfinished.zip` before its first write and deletes it last; while it is there, the next `upgrade()` or `check()` puts the Project back from it, not from each step's archive, which lacks a list of what was added. Files made or changed since the kill move to `admin/removed/<time>-unfinished_upgrade/`, so nothing of the user's is deleted. Choices left open: a table that stops only because it reads one already broken before is named, not refused; a load in a function is imported inside that function, so two tables that load each other still import; a load at the top level that would form a loop is still refused by name; a file in an old Table folder stays where it is, and the listing skips it unless its text names the table; `Upgrade.mark` itself finds the statement's first line, so the 8.12 and 8.13 marks follow the rule too. `core/refusals.py`'s `warn_upgrade_needed` has no caller now (its warning is in `project.py`, as that file is outside Files) and can be deleted.
- FIX. A table that reads one already broken is told by every Project file its error passed through, not only the last, so a broken Building block no longer stops the Upgrade. The two-meanings refusal names the table and `with as`. Outside Files: `tests/test_add_table_9.py`'s count of files in `tables/` now holds `tables/__init__.py`, which `start()` writes. Left failing: `tests/repo/test_dead_code.py`, until `warn_upgrade_needed` is deleted from `sqlglot_composer/core/refusals.py`, a file outside Files; the snapshot is for the whole-suite phase.
- REVIEW FIXES. Every finding held; all fixed but one. Putting back a killed Upgrade never moves a file in `scheduled_runs/` (its old bytes replace it in one step, the changed copy going to `admin/removed/`), and leaves each Run log and any other file a run made. Lines added since the kill stay in `admin/log.csv`, `admin/sent.csv` and `admin/admin_log.md`. A table that worked before and stops now stops the Upgrade even when the fault is in a table already broken; this replaces the choice BUILT and FIX left open. One that stops only because the Upgrade keeps the warehouse closed is named as not checked, since it may work for the user. Outside Files, in place of an edit: `warn_upgrade_needed` in `sqlglot_composer/core/refusals.py` is still there, since that file isn't in Files. Deleting it settles both reviewers' first finding and `tests/repo/test_dead_code.py`.
- WORDING. The beginner reader's report is [36-beginner-reader.md](../reports/36-beginner-reader.md), verbatim but for the worktree's path, which git may not hold. Reworded: stops 3, 4, 6, 8, 9, 11 and 15, and part of 10, 12 and 14. Left for the user, since the sentence would claim something new: stops 1 (wrong as it stands: a source Table has no `remove()`), 2, 5, 7 and 13, and the rest of 3, 6, 10, 12 and 14.
- Coordinator (36): warn_upgrade_needed is deleted. Stops 1, 2, 5, 7 and 13 put right: a mark names what takes each
  8.x call's place or says nothing does, and a table left unchecked says why and how to check it.

## Answer

The Upgrade to 9 copies the Project into admin/upgrade_unfinished.zip before its first write and deletes it last. While it is there, the next upgrade() or check() puts the Project back first, keeping what a run logged since. Before 9.0 is recorded every planned table is imported: one that worked and no longer does stops the Upgrade and restores the Project. tables/__init__.py keeps an installed package named tables from hiding the Project's. A load, a references import or an 8.x call that 9 lacks is rewritten or marked with what takes its place, a mark goes above its whole statement, and two meanings of one name are refused by name. A Project from before 8.10 is warned at import. The tests give Python's import path back after each test.
