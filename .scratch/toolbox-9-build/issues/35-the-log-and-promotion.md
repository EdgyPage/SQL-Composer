# The Project log in one low module, and promotion logged

Type: task
Status: resolved
Blocked by: 22
Size: M
User-facing: yes

## Question

Everything that reads or writes `admin/log.csv` in one place, true about what reached the warehouse, and promotion under B14.

## Settled

The findings O1, O2, O3, H2, F8 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- One low module (`project_log.py`) holds the log: its path, columns, `LoggedSend`, `log_action`, `logged_sends`, the finder of the enclosing Project and `open_csv_log`. It imports only `core/` and `project_files`; `unchecked`, `schedule/logs`, `scheduled_runs` and `tables_9` reach the log through it, none inside a function to dodge a cycle (O3).
- The log opens on Python 3.11 on Windows: a field limit a 32-bit C long holds (O1).
- A send that fails leaves a line saying it failed. One shared reader gives the writes that reached a table; `compare` and the Lineage difference both use it, so a preview, a SET line or a failed write never counts as a write (O2).
- `promote()` logs its action, and an existing Prod copy or Building block that differs is moved to `admin/removed/` first and named in what it prints; `check()` names a Prod copy edited by hand, as 8.13 did (tests/test_promotion.py:203 and :209 ported) (H2).
- `SavedTable.change()` records each ALTER as it succeeds: the file is edited and the action logged after each one, so a stop halfway leaves the file saying what the warehouse holds, and running it again never sends an ALTER already sent (F8).

## Files

- `sqlglot_composer/project_log.py` (new)
- `project_9.py`, `tables_9.py`, `project_files.py`, `unchecked.py`, `schedule/logs.py`, `scheduled_runs.py` (imports only)
- `lineage/lineage_difference.py`, `onboarding/comparison.py`
- `tools/toolbox_registry.py`, their tests

## Comments

- Tests (35). 25 failing cases, each on the missing behaviour, through a Project on disk: tests/test_lineage_on_9.py (preview(), a failing write() and the Lineage difference; the failed line in log.csv, O2), tests/test_compare_9.py (a failed write keeps the Partition results, O2; the field limit within 32 bits, O1), tests/test_change_and_remove_9.py (a change() stopped halfway, run again in the same notebook and after a restart, F8), tests/test_promote_9.py (the log line under the Prod name, the differing copy moved and named, check(), H2) and tests/repo/test_toolbox_checks.py (project_log.py and who reaches it, O3). The hand-written rows in test_lineage_on_9.py's log now hold Hive. For the implementation: the rows `to_9` carries from sent.csv hold "write: <script>" and several tables split by semicolons, not Hive, and still count as writes (tests/test_upgrades.py); project_files imports two constants from unchecked, so unchecked can't import project_log until those move. 14 cases need new Hive in the snapshot, for the whole-suite phase. Running a stopped change again may refuse or go on; no test picks one.
- Implementation (35). `project_log.py` holds the log and `writes_that_reached_a_table`, which counts INSERT, MERGE, LOAD and CREATE TABLE AS SELECT, so an ALTER is no write either. Choices: a failed send adds an `action` line, "send: failed, with <error>", as B11 allows only `action` and `sent`; promote's log line gives each copy's git hash, which check() compares, so no new record file; differing copies go to `admin/removed/<time>-<prod table>/` at their own paths, and a promote that fails puts every file back; change() also updates the notebook's own table's columns, so a rerun there refuses the added column, and prints what is left when it stops. `open_csv_log` is still defined in project_files.py, with the 32-bit limit, and imported by project_log.py, as `upgrade_admin.py` (outside Files) calls it there. project_9 keeps the log's names imported for its callers outside Files. `tools/toolbox_registry.py` lists the new file.
- Review fixes (35). Fixed: `new_archive_path` in project_files.py names every move into admin/removed/; `edited_prod_copy_lines`; "Admin log" in the prose; of the rows carried from sent.csv only `write`, `unchecked` and `seed` count as writes (8.13 counted `unchecked` too, and its rows hold no Hive to tell more); `change()` on a prod copy logs its new hash, unless the copy was edited by hand before, and a copy `project.change_column` edited since is no longer compared, as its log line gives no hash; a failed promote() leaves admin/log.csv alone.
- Declined (35): moving `open_csv_log`'s definition into project_log.py, as `upgrade_admin.py`, outside Files, calls `project_files.open_csv_log`, and project_files can't import project_log without a cycle; project_log.py gives it to every other caller.
- Declined (35): renaming `SAID`, an existing name, as `example_database/__init__.py`, outside Files, imports it from unchecked.
- Beginner reader (35): [its report](../reports/35-beginner-reader.md), verbatim but for the local folder on its first line. Fixed: stop 1 (the refusal for a column there already says to leave out one a stopped change() added), the column part of 4, 7, 8 ("differed from the new copy"), 9 (what to do with an edit not wanted), 10, the bullet in the log line of 11, and 12. Left for the user, as each changes a claim or what is printed: 2, 3, the purge in 4, naming a hand edit in 8 and the dev file in 9, and a failure's own mark in 11. Left as outside Files: 5 (lineage/lineage_state.py) and 6 (admin.py, with its snapshots).
- Coordinator (35): stops 2, 3 and 4 put right too: a change() that stops says what was done and what
  is left, says so when nothing was, and warns that a table set to purge loses its data on any drop.

## Answer

project_log.py holds admin/log.csv, its sends and its one reader of the writes that reached a table, which compare and the Lineage difference share: a preview, a SET line, an ALTER or a failed send is no write, and a failed send leaves a line. It opens on Python 3.11 on Windows. promote() logs itself with each copy's hash, moves a copy that differs to admin/removed/ and names it, and check() names a prod copy edited by hand. change() writes the table's file and the log after each statement that works, and says what is done and left when one fails.
