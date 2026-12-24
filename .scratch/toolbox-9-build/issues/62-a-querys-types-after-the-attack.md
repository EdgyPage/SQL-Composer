# A query's types, after the attack on 60

Type: task
Status: resolved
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
- **Tests phase.** `tests/test_query_types.py`, rules 1 to 7 (34 failing, and 3 guards that pass), at the seam `workbook_hive` on workbooks the test makes, the Table a query loads
  left blank, its Hive run on the executor with `test_one_copy.HIVE`; rule 8's lines in `test_one_copy.HIVE_SAYS` (8 failing). `test_a_random_chain_gives_excels_rows` runs 200 seeds
  against the evaluator in `tests/random_chains.py` (53 failing), 27 s in all. The chains' Hive skips the snapshot's recorder. `tests/workers.py` has the chains' fixture.
- For the builder: each failing chain was read, and each is the converter's or the executor's fault, not the evaluator's. Two are in no rule above. A blank filled before a
  join (`ReplaceValue`, or `if [id] = null then 0 else [id]`, then RightAnti or FullOuter) is filled after it in the Hive, so the join's own blanks are filled too (seeds 106,
  120). `[positive] <> ""` on a column of numbers or `""` keeps no row on the executor (seeds 59, 112, 138, 171), and grouping by one stops it (53, 126, 151, 159).
- **Implement phase.** Built in `formulas.py` (`ColumnKind`, `ruled_out_by`), `power_query.py`, `totals.py`, `check.py` and `hive_executor.py`. Choices left open by the ticket: the Hive keeps `""` as Excel
  shows it, and a column of numbers or `""`, text to Hive, is `CAST(x AS DOUBLE)` in COUNT, MIN and MAX and `CAST(x AS STRING)` beside `""`; a side of a join that fills a blank is read in brackets; the
  executor runs a CAST to DOUBLE and groups by numbers beside `""`. A total is refused only for a source Table's blank or a column no step gives a value. One test says more than rule 3:
  `test_a_division_that_can_be_blank_is_still_read_as_0[of a column with a blank]` keeps `COALESCE(hrs, 0)` and its M1 mark though `COALESCE(gap, 0) / 60` is never NULL; it is kept so
  (`_is_blank_read_as_0`), harmless, for the maintainer to say. `THE_PREVIEW_DIFFERS` has three new lines, `IF([@n]="",..)` and two MINs of a blank, where the page's preview is now the one that is wrong.
- **Review fixes.** A blank TRUE/FALSE cell read as text is `COALESCE(CAST(ok AS STRING), '')` (`text_operand_hive`), so `[@ok]&"!"` is `!` and `LEN([@ok])` 0 again; as a condition it stays FALSE.
  Rule 3 now holds for `[@gap]/60` too: `_is_blank_read_as_0` is gone, and the test's case moved to the columns that can't be blank, M's `[gap] / 60` in its place. Files 11, 12 and 23 say
  the new rules (F2, F4, F5, I1, M1; Q2, Q6, M2; T1), other words cut for room; `copilot/` was written again by its tools. Names and the two unpicked expressions are fixed as found.
- Not done, `day_read_from`'s move to `sqlglot_composer/core/shared.py` with a row in `docs/agents/standards.md`: both are outside Files, so it is the maintainer's to allow. It stays in
  `hive_executor.py`; `day_written` can't stand in, as it reads a whole text alone, not a day with a time after it.
- Declined, `THE_PREVIEW_DIFFERS`: rule 7 changed the Hive of `IF([@n]="",..)` and of the MINs to Excel's answer, so the page's preview, unchanged, is what is wrong. Its JavaScript is outside
  Files, and tickets 54 and 58 take it out.
- Done when, what changes: none. The 124 evaluation tasks' workbooks, the examples in `copilot/examples/` and the tests' own workbooks, 142 in all, were converted by the code before this ticket
  and by this one: no Hive and no note differs. `tests/test_hive_corpus.py` passes on its committed file.
- Seen, in no rule: a blank number joined as text, `[@n]&"!"`, is still `COALESCE(n, 0)`, so `0!` where Excel shows `!`.
- **Finish phase.** The whole suite passed at the pin and at 30.34.0, each run writing its own snapshot again with `SNAPSHOT_WRITE=1` (`known.txt`, `known-30.34.0.txt`). `copilot/` is
  the one routine edit outside Files, by its tools. `CHANGES.md` has its lines, written after those runs; the tests that read it passed again.

## Answer

A date or a number beside `""` keeps its kind and may be blank, so a day's difference is a `DATEDIFF` and a COUNT counts the numbers alone. What can be blank is worked out from the steps:
a division by a number that isn't 0 isn't, and a running total is marked where a blank only might be there, refused where one always is. A Pivot's columns taken from a query's column are
marked as Excel's last load; a header that differs in case finds its step; TRIM takes its fuller form where joined text can hold double spaces. `AND`, `OR`, `MIN` and `MAX` leave out a
blank, and `=""` on a number asks whether it is blank. The executor gives Hive's `yyyy-MM`, `BROUND` and a `DATEDIFF` of a blank date.

Done when, each line holds:

- Rules 1 to 7 are in `tests/test_query_types.py` by their workbooks, rule 8 in `test_one_copy.HIVE_SAYS`.
- `tests/test_one_copy.py` runs 200 random chains from fixed seeds against `tests/random_chains.py`, in 18 s in one process.
- No evaluation task, example or corpus Hive changed, so none is named.

Left for the maintainer, in the Comments: `day_read_from`'s move to `core/shared.py`, and a blank number joined as text, `0!` where Excel shows `!`.
