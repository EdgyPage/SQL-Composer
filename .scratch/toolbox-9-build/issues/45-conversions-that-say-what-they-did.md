# Conversions that take the user's scripts, and say what they did

Type: task
Status: open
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
