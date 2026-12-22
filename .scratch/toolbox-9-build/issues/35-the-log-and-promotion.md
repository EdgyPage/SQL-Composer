# The Project log in one low module, and promotion logged

Type: task
Status: open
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
