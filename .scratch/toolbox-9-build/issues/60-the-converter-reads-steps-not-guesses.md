# The converter reads the steps, not the page's guesses

Type: task
Status: resolved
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
- **Tests phase.** `tests/test_one_copy.py`, 111 tests, 8 passing now: the third opinion on Hive's source, and guards. Three seams:
  `hive_executor.run_on_executor` with `check.WORKBOOK_FUNCTIONS` (`HIVE_SAYS`, each line with its place in Hive 3.1.3's source, read at its tag); the
  page under node, then `read_workbook`, `workbook_hive` and the executor (229 cases, the preview's differences listed in `THE_PREVIEW_DIFFERS`); and
  `workbook_hive` on workbooks the test makes (values in a loaded Table, empty Tables, RIGHT, LEFT, MID, TRIM, AND, OR, names). `builder_browser.run_page`
  takes another script on its stand-in, so node still runs at the one site the offline policy allows.
  `test_a_function_the_executor_cant_run_is_named_with_why` names INITCAP, as FLOOR will run.
- For the builder: `test_f5_the_text_functions` and `test_workbook_power_query.py`'s `Text.End` still pin `SUBSTR(x, -n)`, and change to the form chosen.
  RIGHT with a constant count must write its text once.
- Found in Hive's source, pinned by no test: LENGTH and TRIM refuse a number (`GenericUDFLength`, `GenericUDFBaseTrim`), so `LEN([@n])` and
  `TRIM([@n])` give Hive that Hive 3 refuses. The executor shouldn't be taught an answer for them. Also not pinned, as Hive's answer isn't settled: a
  boolean compared with a number or text, and `0.1+0.2=0.3`.
- **Implement phase.** `formulas.ColumnKind` says what a column holds and whether it can be blank: a source Table's from its cells, any other's from
  the Hive of the step that makes it (`hive_kind`), kept in `Book.kinds`; a query reading a database has no source Table, so its loaded cells still
  say. `hive_executor._HIVE_FUNCTIONS` holds Hive 3.1.3's functions, and a join of text to a number compares row by row. Choices: RIGHT and Text.End are
  `REVERSE(SUBSTR(REVERSE(x), 1, n))`, x once; a constant place LEFT, RIGHT or MID gives an error for is refused, one worked out per row marked
  (F5); a number as a condition is `n <> 0` in IF, IFS and NOT too; a Table named by an M word or a leading digit is refused by name; an I1 total on a
  loaded Table is marked, not refused, where its rows might repeat. Hive changed only for RIGHT and Text.End (`test_f5_the_text_functions`,
  `Text.End`, and the Excel evaluation's X30 and X64), and marks added for TRIM.
- **Needs an edit outside Files:** `tools/excel_eval.py`'s stand-in Hive, SQLite, has no REVERSE or REGEXP_REPLACE, so X30 and X64 of
  `tests/test_excel_eval.py` fail, and a Copilot reply written as file 11 now teaches would score as not running.
- **Fix phase, blocked.** X30 (`tests/test_workbook_hive.py`) and X64 (`tests/test_workbook_power_query.py`) fail only because
  `tools/excel_eval.py`'s `stand_in_hive()` has no REVERSE. With REVERSE added to it in memory, both pass; the edit is one
  `create_function("REVERSE", ...)` there, REGEXP_REPLACE beside it for file 11's TRIM. Not added in the tests' fixtures, which would hide that
  the evaluation itself scores such a reply as not running. The other failures are new Hive text for the snapshot.
- **Review fixes phase.** Fixed: names, hints, `either_kind`, the M refusal's words, and `run_page` (two overloads, no `Any` or callables for its work);
  file 11's F5 (a place Excel refuses is NULL in LEFT, RIGHT and MID, one from a column marked) and I1 (a query's rows are marked), some of its other
  lines shortened to stay under 9,000. A query that reads a database beside a Table now takes each column that goes back to the Table from its steps
  (`steps_kind`, `ColumnKind.outside`), and only the database's own columns from Excel's last load, in place of the whole query by its load.
- Declined: putting back I1's refusal on a Table a query loads. It read whether the loaded rows repeat, so what stands in that Table chose between a
  total and none, which Settled's first rule rules out; refusing every such total would drop right ones. The mark says when the total is right.
- Unanswered, for the maintainer: `REVERSE` and `REGEXP_REPLACE` in `tools/excel_eval.py`'s `stand_in_hive()`, outside Files. X30 and X64 fail until then.
- Coordinator, 2026-12-24: `stand_in_hive()` has REVERSE and REGEXP_REPLACE; X30 and X64 pass. The I1 mark in place of a refusal stands. LEN and TRIM of a
  number column are ticket 61's.

## Answer

A query's column takes its type, and whether it can be blank, from the step that made it, back to the source Table's cells, never from the rows a page or Excel's last load left, but for a database's own columns. RIGHT and Text.End of a short text give it whole, as Excel does; TRIM is written or marked for inner spaces; a number used as a condition compares with 0; a name M reserves converts or is refused by name. The Workbook check's executor does what Hive 3.1.3's source does. tests/test_one_copy.py holds the builder's preview and the Hive together case by case, until 58 leaves one copy.
