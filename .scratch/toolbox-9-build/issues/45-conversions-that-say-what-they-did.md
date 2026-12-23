# Conversions that take the user's scripts, and say what they did

Type: task
Status: resolved
Blocked by: 27
Size: L
User-facing: yes

## Question

Scripts and workbooks 9 refuses or changes without a word.

## Settled

The faults named below are in the [audit](../reports/audit-of-the-old-shell/checked.md), each reproduced there: read each one's entry before writing its
test, and make the test the way the audit reproduced it (its scripts are in `repro/` beside your
phase's scratch folder). Each fix has a test that fails without it. B1 to B14 hold. The engine in
`core/` changes only where an entry says so.

## Done when

- A5: a Script tag's or Hivevar's answer that would put quotes inside quotes, a `${hivevar:...}`
  nothing sets, and two defaults for one Hivevar are refused before anything is sent, and `check()`
  names them. 8.13's checks are in `decisions.py`: move them to a module 9 keeps.
- A7: the report names each write left out of the table's file and each expression whose rows may
  differ, and each opt-out added.
- B1, B3, B4 convert. B2: a statement the engine refuses is kept as an Unchecked statement with its
  REVIEWED line, naming the script and why, and the tables beside it convert.
- C6, C7, C8; D1 for `convert`, D2, D5, D9, D10, D11.
- `add_table` and `convert` say which column looks like the Key, or that none does, in one line.

## Files

- `sqlglot_composer/onboarding/`, `onboarding_conversion.py`, `converting.py`, `workbook_check.py`
- `sqlglot_composer/tables_9.py` (`check_tags_answered`), `project_9.py` (`check`), `decisions.py`
- their tests

## Comments

- **Tests phase.** `tests/test_convert_says_what_it_did_9.py` (new: A5, A7, B1 to B3, C6, D1, D2, D5, D9, D11 and convert's Key line), with tests added to `tests/test_convert_workbook_9.py` (B2's pivots, B4, C7), `tests/test_add_table_9.py` (C8, the source's Key line) and `tests/test_workbook_check.py` (D10); the seam is a started Project on disk through `convert`, `convert_workbook`, `add_table`, a table's `write`, `build_run` and `check()`, and what they print. Three readings to confirm: a comparison Hive itself refuses is named and its table not written, as B2's entry says, while the tables beside it convert; for B4 a source the warehouse lacks takes the workbook's cells and says so, naming `sources=`, so `test_a_refused_workbook_takes_out_only_the_source_it_wrote`, which pinned a refusal there, now fails at the Lineage state instead; and C7's leftover tables are named with their `remove()` call, not removed.
- **Implement phase.** Built as the tests ask, with these choices: 8.13's text-answer checks are now `text_answer_problem` in `tables_9.py`, which `decisions.py` imports until ticket 28 deletes it; a Run value function that returns its own quotes for a quoted tag isn't caught, as it is worked out only when built; every engine refusal with no opt-out keeps the query Unchecked, but a comparison Hive 3 refuses is left out and named, unless every table is refused or another table reads it, when convert stops with the statement named; where a type is guessed (a workbook's cells, or no DESCRIBE), that comparison is kept Unchecked instead; `add_table` finds a source's Key by column name alone, reading no rows; B4 takes the cells on any error `query` raises for the source, printing the error. In `test_a_pivot_with_show_values_as_is_kept_unchecked_for_you_to_review` I matched the file's whole name (`pivot.py` also matched `ranked_pivot.py`) and allowed the ranked pivot's own refusal, which names `GROUP_BY`, not `SUM(`.
- **Review fixes phase.** Every Standards finding is fixed by a rename or a shared helper. Spec: the pivot test names each file's own refusal again (`has SUM(` for the pivots, `GROUP_BY` for the ranked one); `preview(query)` refuses an answer that would match no row, or a Hivevar nothing sets, before sending; B4 takes the workbook's cells only when the error says the table isn't there, and any other error, such as a lost connection, stops the Conversion as it was raised (this replaces the implement phase's choice); `add_table` fills LOCATION from DEV's `location_root` only. Declined in part: `preview(query)` still sends a tag not yet answered as text, as `test_a_table_whose_write_is_refused_still_shows_its_tag_in_hive_preview_and_export` pins, and accepts a Hivevar that `session_settings()` sets, though preview doesn't send those settings.
- **Wording phase.** The beginner reader's report is [reports/45-beginner-reader.md](../reports/45-beginner-reader.md), saved with the worktree path as `<user folder>`. Fixed: 1 in part (the line no longer sends you to read a warning that isn't there), 2 in part (names the file, and where the value goes, first), 5, 6 (`convert wrote key=[...]`), 7 in part (whose rows only the script's next run reads), 8, 9 in part and 10 (an example, and opt-out and Guards explained), 11 (whose answer, with an example tag), 12, 14 (what `remove()` moves and leaves) and 15. Left for the user: 1's reason for each opt-out, 2's Usual fix and how to write `session_settings()`, 3 (why a query is kept, and what to check), 4 (the CAST, and what to convert again), 7 (whether leaving the write out is safe), 8 (how to get the NULL back), 9 (when convert stops instead), 11 (why an open tag is sent), 13 ("line 1" of a PivotTable) and 14's filter and value. The changed messages are new snapshot text, for the whole-suite phase.
- **Fix phase.** `tests/test_decisions.py`'s "quoted twice" case, older than this ticket, expects the wording phase's sentence ("none of its own: write ..."). Outside Files: `docs/main/example_projects.html` written again by `tools/example_projects_page.py`, for the new Key and opt-out lines. The snapshot errors left are this ticket's texts, for the whole-suite phase to write: its new messages and tests, and the Hive `check()` now builds of each write to find a Hivevar nothing sets, which older tests' tables show too.

## Answer

Every Done when line holds, each with its tests. `core/` is unchanged.

- **Values that match no row (A5).** Quotes inside quotes, a Hivevar nothing sets and two defaults for one Hivevar are refused by a write, a preview and a Scheduled run before anything is sent, and `check()` names the file and the value. 8.13's text check is now `text_answer_problem` in `tables_9.py`.
- **What `convert` did (A7).** It names each write it left out, each expression whose rows may differ, each opt-out it added, and the column that looks like the Key or that none does. `add_table` says the same of a source, by the column's name alone.
- **Scripts and workbooks that now convert (B1 to B4).** Types come from the original names and the table's own DESCRIBE, and tables are ordered by their first write. A statement the engine refuses is kept Unchecked with its REVIEWED line. A comparison Hive 3 refuses is left out and named, and the tables beside it convert; `convert` still stops when every table is refused or another table reads the refused one. A workbook takes its own cells for a source the warehouse says it lacks; any other error stops it.
- **C6 to C8.** A script's marked Pivot filter is a Decision. A table per value left by an earlier conversion is named with its `remove()` call, not removed. `add_table` fills LOCATION from DEV's `location_root`.
- **D1 for `convert`, D2, D5, D9 to D11.** Each refusal says what is wrong and what to write, a Final query's docstring names its script, a PivotTable's extra row is no longer beside "every cell matches", and sqlglot's own warning isn't printed.

Limits: `preview(query)` sends a Script tag not yet answered as text, and accepts a Hivevar that `session_settings()` sets though it doesn't send those settings. A Run value function that returns its own quotes for a quoted tag isn't caught.

The whole suite passed at sqlglot's pin and at 30.34.0. Both snapshots were written again with `SNAPSHOT_WRITE=1`; this branch's base is older than the merges of 42 to 44, so they need writing again after the merge into toolbox-9. CI runs once dev is pushed.

Waiting on the user, none of it a Done when line: the beginner reader's stops the wording phase left open in the Comments (1 to 4, 7 to 9, 11, 13 and 14, each in part or whole).
