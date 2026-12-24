# The converter reads the steps, not the page's guesses

Type: task
Status: open
Blocked by: nothing
Size: L

## Question

The user, 2026-12-23: "My primary concern with the builder is maintaining two versions of converter code", and "try to solve the code drift
issue between the builder and the composer". `reports/60-one-copy.md` lists the 32 rules the builder page and the Toolbox share and ran 1,295
cases through both: 172 differ. This ticket is the Python half, needed whether or not the Toolbox can run in the page (57, 58).

## Settled

By the coordinator:

- **What the page worked out never changes the Hive.** After a query step the page saves its own rows, and the converter reads those cells for
  a column's type and blanks. For a Table the page worked out (`check.PAGE_ROWS_LABEL`), and for any query's result, the converter takes
  each column's type, and whether it can be blank, from the step that made it, back to the source Table's cells. The case that showed it:
  `next = [@dt]+1`, a Pick, then `[@next]+1`, which gives `COALESCE(r.next, 0) + 1` on a date, not a `DATE_ADD`.
- **An empty source Table is empty:** Excel's one blank row stands for no row, in the converter and in the check.
- **RIGHT of a text shorter than n** gives the whole text, as Excel does. Hive's `SUBSTR(x, -n)` gives empty text there (`UDFSubstr.java`,
  release 3.1.3: `Math.abs(pos) > inputLen`). `RIGHT(x, 0)` gives empty text; `SUBSTR(x, -0)` gives it all. Keep the Hive lean: where n is a
  constant, one expression, x written no more times than it must be.
- **A place before or past a text's ends** in LEFT and MID, as Excel gives it, or a mark that says Hive differs.
- **TRIM:** Hive's takes off outer spaces alone, Excel's also joins inner ones. Written as Excel means it, or marked, whichever the sample's
  rows call for: inner double spaces in the rows give the fuller form.
- **AND or OR of a number** is refused or written as a comparison with 0, not passed on as a number.
- **The check's executor does what Hive does,** by its source of 3.1.3 (named here): ROUND half up from the number's shortest decimal
  (`BigDecimal.valueOf(input).setScale(scale, HALF_UP)`), a division by zero NULL for that row alone, FLOOR, SQRT, PMOD, LEAST and
  GREATEST, text functions of a number, true as text `TRUE`, and a join's keys compared as a filter compares them. What it can't run it still
  says it didn't.
- **Names that break a query:** a Table named by an M word (`each`, `in`, `type`) or a leading digit converts, or is refused by name.

## Done when

- `tests/test_one_copy.py`: the differential cases, made from the two scripts the session hands the builder (`preview_against_hive.py`,
  `preview_into_hive.py`), pass or are listed with why, with the third
  opinion's functions held to Hive's source as quoted; at most 30 s, on one worker.
- A test that a workbook's Hive is the same whatever values stand in a Table the page worked out.
- Copilot file 11 and the others teach what the converter writes, still at or under 9,000 characters each; the Excel evaluation's keys hold.
- The Hive corpus and the examples change only where a rule above changed them, each change named in the Comments.

## Files

- `sqlglot_composer/workbooks/`, `sqlglot_composer/hive_executor.py`, `sqlglot_composer/core/lean_hive.py` if needed
- `tests/`, `tests/snapshot/` apart; `tools/excel_eval_tasks.py` only where a key was untrue
- `tools/copilot_sources/`, `docs/`, `CHANGES.md`; what the tools under `tools/` write
- not `sqlglot_composer/onboarding/`, which ticket 53 is changing, nor `builder_page.py` and `builder_open.py`, which are 54's and 58's

## Comments

- Hive's rules were read from its source by the session on 2026-12-23. Not settled there: whether SORT BY and DISTRIBUTE BY read a number as a
  place (its manual shows names alone), and how `CONCAT` writes a boolean (its text converter gives `TRUE`).
- The two scripts stay out of git, as one imports `base64`, which the code audit refuses: they are in the build's scratch folder, `t60/`. The test reads
  the saved workbook another way, or as `tests/builder_browser.py` does.
