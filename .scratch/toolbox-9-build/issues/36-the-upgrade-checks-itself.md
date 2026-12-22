# The Upgrade checks its result, and survives being killed

Type: task
Status: open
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
