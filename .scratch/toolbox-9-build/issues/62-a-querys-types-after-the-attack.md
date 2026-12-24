# A query's types, after the attack on 60

Type: task
Status: open
Blocked by: 61
Size: M

## Question

An agent set to break ticket 60 ran 198 workbooks and 250 random chains, old against new, on 2026-12-24. Every random chain came out right, where the old
code had 30 wrong, and no chain changed with the loaded rows. These did not come out right.

## Settled

Worse than before 60, so first (`sqlglot_composer/workbooks/`):

1. **`""` beside a date or a number is a blank, not text.** `IF([@late]="",[@dt],[@late])`, `MAX([@dt],[@late])` with a blank, `IFERROR(XLOOKUP(..),"")`,
   `IF([@b],[@dt],"")`, and M's ReplaceValue of null by `""`: the column is a date that may be blank, so `[@end]-[@dt]` is a `DATEDIFF`, not a minus
   that gives NULL. (`either_kind`, `_leaf_kind`.) So too a COUNT of `IF([@n]>=0,[@n],"")`.
2. **A running total isn't refused for a blank that can't be there:** `row_keys` reads `hrs = [@n]/60`, and a LeftOuter's column, as able to be blank. Where a
   blank only might be there, mark it; refuse only where the total would be wrong whatever the rows.
3. **A division by a number that isn't 0 is not blank** if its top isn't: no `COALESCE`, no M1 mark. By a column, it is only where that column can hold 0.
   `if [gap]=null then 0 else [gap]` can't be blank either.

60's own rules, not met yet:

4. `Table.Pivot`'s list of columns, `List.Distinct` of a query's column, comes from the loaded rows. It can't come from the steps, so it is marked: the
   columns are those of Excel's last load. A header that differs in case alone still finds its step.
5. TRIM's mark is true: joined text with a blank in the middle, and SUBSTITUTE by two spaces, can make double spaces, so they take the fuller form.
6. `AND` and `OR` leave out a blank cell, as Excel does, and don't read it as 0.

Older, found on the way:

7. `XLOOKUP` of a date, then `+1`, is a `DATE_ADD`. `IF([@gap]="",..)` on a number column asks whether it is blank. `MIN([@n],[@gap])` leaves out a blank. A date
   or a boolean as IF's condition is never compared as text.
8. The check's `DATE_FORMAT` of `yyyy-MM` gives `2026-09`, not sqlglot's `2026-09strict`; it runs `BROUND`, and a `DATEDIFF` of a blank date.

## Done when

- Each is in the tests by its workbook, with the rows worked out by hand.
- `tests/test_one_copy.py` holds random chains, from a fixed seed, against an evaluator apart from the Toolbox's: at least 200, dates, blanks, `""`, divisions
  and every join kind among them, in under 30 s.
- The 124 evaluation tasks, the examples and the Hive corpus change only where a rule above says so, each named in the Comments.

## Files

- `sqlglot_composer/workbooks/`, `sqlglot_composer/hive_executor.py`, `tests/`, `tests/snapshot/` apart
- `tools/copilot_sources/`, `tools/excel_eval.py`, `CHANGES.md`; what the tools under `tools/` write

## Comments

- The attack's scripts are in the build's scratch folder, `t62/`: `judge.py` and `fuzzjudge.py` hold the evaluator, by their names: read them.
