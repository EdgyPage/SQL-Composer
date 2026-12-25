# The Upgrade checks the tables an older convert made

Type: task
Status: resolved
Blocked by: 66
Size: M

## Question

Tickets 53, 63 and 66 found scripts that convert has long turned into wrong writes: DROP, CREATE, INSERT INTO that doubles its rows; a day deleted and added again; a newest version by
a text date that loses its history; values in the wrong column. A Project made with 8.10 may hold such tables. The user, 2026-12-24: "i'm not checking the converted tables at
work". So the Toolbox does.

## Settled

By the coordinator.

- **On this computer, from the files alone.** 8.10 keeps the Hive a table was made from in its `conversion/` folder and in a finished batch's `scripts/`; later versions beside the table, as
  `.original.hql`. Nothing is sent to the warehouse, and no file of the user's is changed.
- **Each converted table's original is read again by today's reader** (`onboarding/script_events.py` and what 53 made). Where what it does to the table differs from what the
  table's file does now, the table is named: adds where it should replace, or the reverse; Partitions it leaves that the script empties; a value in another column; a read of itself
  that is gone; a SET value changed. The user's own edits aren't faults: only these are compared, never the text.
- **Said once, in the Upgrade's checklist, and by `project.check()` until it is settled:** the table, what goes wrong in one plain sentence ("each run adds the rows again"), and the one call that makes it
  again, which stops before it overwrites, as always. A table that is right on purpose is settled by a Decision line that says so.
- Where the original isn't there or can't be read, it says that table wasn't checked. It never says a table is right that it didn't read.

## Done when

- Frozen 8.10 Projects made with each fault, by the converter of 8.10 (its tag, or main), are upgraded, and each table is named with its fault; the same tables converted by 9 aren't.
- The Example projects of every version in `tests/upgrade_from/` upgrade with no such line.
- Following the call for each gives a table whose rows are the script's, by the oracle.

## Files

- `sqlglot_composer/onboarding/`, `upgrade_*.py`, `upgrades.py`, `project.py`; `tests/`; docs, `CHANGES.md`; what the tools write

## Comments

- 2026-12-24, built in one go on `claude/t9-70-upgrade`, from 66's code at 83c1909e. `onboarding/older_conversions.py` reads each batch the Upgrade to 9 archived as `convert` reads
  one now, and compares three things: the script's events, the older `in_dev.hql`, and the table's `write()` today. Where the file no longer does what the older convert made, the user
  changed it, and it isn't named. The tests were written after the code, not before.
- **Named**, beside Settled's list: rows of a write the script takes out again, and rows read from a staging table before its last fill. A prod copy is named too, its fix `promote()`.
  Settled by a table made again by 9's convert, or by `RIGHT_AS_IT_IS = True` in its file.
- **Not named:** a table with no Partitions that its script overwrites and then empties at its end. Its rows stay until its next write, which replaces them; 9's convert prints that.
  Nor can a value in another column be seen where the script has no CREATE TABLE: 8.10 kept no DESCRIBE answer.
- `.original.hql` is not read back: it leaves out DROP and TRUNCATE, so it can't say whether a table adds or replaces, and only 9's own reader has written one.
- **The registry's rule changed:** nothing outside `onboarding/` could import it, and the check must. `tools/toolbox_registry.py`'s `READS_ONBOARDING` lets `upgrade_driver.py` import that one
  module, with a test. The file isn't in Files: for the coordinator to accept.
- **Found on the way, and fixed:** the Upgrade stopped on any table 8.10 converted that reads its own rows, as its logic says `orders = mart_dev.orders` ("two meanings").
- Frozen: `tests/converted_by_8_10/project.json`, one Project made by 8.10's Toolbox from `main`, 22 batches and one prod copy, its admin notebooks and the Table notebooks' other cells left out.
- Outside Files: `tests/workers.py`'s line for the fixture; `docs/main/how_to.html` and `docs/main/examples.html`, by their tools. Changed of 66's: `convert`'s first steps are now
  `statements_to_convert`, `settle_reads` calls `mark_next_runs`, `keep_the_history` calls `read_history_again`, and two helpers of `conversion.py` lost their underscore. No behaviour changed.
- Tried in the scratch folder: 176 made scripts converted by 8.10, upgraded, and run by the oracle. Each table that differed was named, unchecked or read one that was, but for the case above and one table 8.10 never made.
- 2026-12-24, after an attack on the commit: eleven faults, all real, all fixed, in `older_conversions.py` but for one new reader in `converting.py`, `selects_with_unknown_stars`.
  1. *A swap between two joined tables' columns of one name:* each column is compared with the table it is from, by name, or by its place in the FROM where a table is read twice or is a query.
  2. *A wrong UNION branch another branch hid:* each branch is compared with its own, also in a UNION inside another query. Where the file has other SELECTs than its script and they disagree, the
     table is said to be unchecked.
  3. *Two batches of one table:* it is judged by the batch whose Hive its logic was built from, by the hash the batch recorded; of two with the same Hive, by the last in the log; else unchecked.
  4. *`SELECT *`:* written out from the Project's table files, as `convert` does from DESCRIBE; unchecked where they can't be.
  5. *No CREATE TABLE:* the table is said to be unchecked, with the DESCRIBE to run and the order that makes it right. **So every table filled by an INSERT whose script doesn't create it gets a line**,
     right or wrong, unless the INSERT lists its columns, it has one column, the Project has the original's own file, or 8.x's compare step found the original's rows in it. This replaces the second half of "Not named" above.
  6. *A byte order mark* is left out of what is compared. 7. *A script added to, or changed past its first words,* is one that has changed: each statement must be listed in batch.md, and each write must be in
     the script as `statement.hql` has it. 8. *USE:* the record is matched by the table's short name, and the call gives `rename=`, so the same file is made again. A table read from the wrong Database
     because of the USE is named too. 9. *RENAME:* the line says what it is renamed to, and gives the call.
  10. *A swap mended in other words:* no line once the column reads what the script's does.
  11. *Time:* a check run again in the same notebook reads only what changed. 60 converted tables: 1.3 s, and 1.0 s without the check, where it was 2.7 s and 1.0 to 1.1 s. The first check
     of a notebook still reads every script, in 2.9 s. Kept in memory alone, as the check writes no file.
- The neighbours tried: one table joined to itself, CTEs and subqueries joined, a staging table joined, `n.*` in a join, a `*` in one branch, two UNIONs in one query, NVL and IF, a filter changed by hand beside a
  swap. Each wrong table was named or said to be unchecked, and no right one was called wrong. Following each call gave the script's rows, but for two: the table made under its last name does once the old file is
  deleted, as its line says, and one with a Script tag has no value to run on. The 176 made scripts again: no line was lost, and the only new ones, 32, are of fault 5. The oracle can't run 3 of them.
- Frozen again: `tests/converted_by_8_10/project.json` now has 42 batches and `admin_log.md`, made the same way.
- **One line for the order of columns, 2026-12-24.** This replaces what fault 5 above says is shown. The tables whose script has no CREATE TABLE are one line, with their files, in the checklist and in
  `project.check()`. `project.check(query)` sends DESCRIBE of each original once, keeps the answer as `described.json` beside the batches in `admin/removed/`, and reads each table again: one that is right
  is named no more, then or in a later check with no query; one filled in another order gets its own line and call; one whose columns no longer fit the script says so; and one DESCRIBE stops on stays in the
  one line, with why. The Upgrade, and `check()` with no query, send nothing. The Upgrade's "8 converted tables to check" counts tables, not lines. Files outside Files: how-to 28 and the README's Upgrade part.
- **The review of tickets 59 to 70, 2026-12-24.**
  - **The rows saved before.** Making a table again mends its code alone, and nothing said so. `convert` now notes in `admin/log.csv` each table it makes again that a check named, and `project.check()` keeps a
    line for it, with the code to run, until the log holds a write of it: `onboarding/older_rows.py`. A table whose `write()` replaces every row is written once. A History table is started afresh from its
    original's rows, its Partitions dropped first. The Toolbox has no call for that in 9, so the line gives the Statement, which `run_execute` logs as a write. A prod copy waits for its own write, after its
    `promote()`. A table mended by hand gets no such line, as nothing records when.
  - **What was recorded.** `onboarding/carried.py` copies key=, the other settings and the answers to Decisions into the file made again, each only where the file still builds with it, for every file `convert`
    replaces. KIND and WRITE say what `write()` does, so they are copied only where the new file leaves them open. A change of the logic is never copied, and is said. Of 45 frozen files, 33 are known to be unchanged;
    for the rest, whose Hive the older Upgrade wrote another way, it says "if you had changed it".
  - **The lines.** A refused script's says to change a copy, and its call names the copy. A swapped table's shows both sides, column by column. Each call names its notebook and cell.
  - The oracle runs each wrong table twice, then the call and the code, but for own_rows, whose original is read for good until its own line is followed.
  - Files outside Files: `project_log.py`, `table_files.py`, `tools/toolbox_registry.py`; the pages by their tools.
