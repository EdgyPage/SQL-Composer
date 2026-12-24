# Two silent faults in a workbook's Hive

Type: task
Status: resolved
Blocked by: 60
Size: S

## Question

57's second agent found two workbooks whose Hive is wrong or won't run, with nothing refused.

## Settled

- `SUMPRODUCT((job_runs[job_id]=[@job_id])*(job_runs[duration_mins]>[@duration_mins]))+1`, a rank in a group, gives `COUNT(CASE WHEN job_id = job_id AND
  duration_mins > duration_mins ...) OVER () + 1`: each side is this row's, so it is 1 in every row. Write it as the COUNTIFS form's `RANK()`, or
  refuse it. Look for the same loss in every form that takes a whole column beside this row's cell.
- A column or table named by a reserved word, `select`, `group`, `from`, is not quoted, so its Hive can't be read back. Quote it as Hive does, by the
  one function the rest of the Toolbox quotes with.
- `LEN([@n])` and `TRIM([@n])` of a number column: 60's builder says Hive 3 refuses LENGTH and TRIM of a number. Check it against what the repo holds of
  Hive's source or manual; if it does, write the number as text first, as Excel shows it, or mark it.

## Done when

- A test for each, run on the executor, and one that reads every Hive the converter's tests give back through sqlglot.
- The Hive corpus and the examples keep their bytes.

## Files

- `sqlglot_composer/workbooks/`, `tests/`, `tools/copilot_sources/` if a rule there says otherwise; what the tools under `tools/` write

## Comments

- **Tests phase.** `tests/test_workbook_formula_faults.py`, 58 tests, 2 passing now (LEN and TRIM of a text write no CAST), at the seam `workbook_hive` on workbooks the test makes, its Hive run on the
  executor with `test_one_copy.HIVE`: SUMPRODUCT beside this row's cell, over its own Table and another's (Excel's rows, or refused by name); names
  Hive reserves, in every place a name stands, a PivotTable and the Workbook check too; LEN and TRIM of a number, where Hive's own refuse one.
  `tests/workbook_hive_read_back.py`, with `every_workbook_hive_reads_back` in `tests/conftest.py`, reads back every Hive any test has the converter
  give, and wants each name `core/trees.py`'s `plain_name` doesn't take in backticks.
- LENGTH of a number: the repo holds it, S10 of `.scratch/toolbox-8-10/research/hive-3-implicit-conversions.md` (`GenericUDFLength`, refused). TRIM's
  only record is 60's comment (`GenericUDFBaseTrim`). LEN of a blank among numbers is 0 in Excel, and `COALESCE(n, 0)` made text would give 1.
- For the builder: `rows`, `over`, `none` and `more` are among the Toolbox's reserved words, so until names are quoted the new fixture also fails about 90
  existing tests, most in `tests/test_one_copy.py`, whose Table is `rows`; a test that pins such a name bare changes to backticks.
- Found, pinned by no test, and not a reserved word's fault: a formula column with the same header as the column it matches in another Table,
  `=SUMIFS(t[v],t[total],[@id])` in a column `total`, gives `SELECT total, SUM(v) AS total ...`, two columns of one name, and 0 on the executor.
- **Implementation.** A SUMPRODUCT reading this row's cells becomes the `IfsForm` of the same rows (`_sumproduct_form`), so it is written as COUNTIFS or SUMIFS is, and with
  `+1` as `RANK()`; refused (I3) in any other shape, as an OR or `[@tries]*10`, or where a compared column can be blank, which SUMPRODUCT reads as 0. `identifier` puts a name
  in backticks by `plain_name`, and `pivot_hive.py` now uses it for every name. LEN and TRIM of a number read `CAST(n AS STRING)`, a blank `''`, always marked, since the workbook
  can't say the column is DOUBLE, whose 2 Hive writes 2.0. The same-header fault above is fixed too, with a test: the total is `total_2`. Copilot file 11 (N1, F5, I3) says the
  same, other lines shortened to fit 9,000; `copilot/` rewritten by its tools; the ticket's line is in `CHANGES.md`; one pin in `tests/test_workbook_hive.py` is now `` `none` ``.
- **Fix phase.** `tests/test_builder_page.py`'s case "a table named as the page names its own" pinned the reserved word `more` bare; it now expects it in backticks.
  Left: `tests/repo/test_standard.py` fails on the lambda in `tools/excel_eval.py`'s `_regexp_replace`, which came with 60 (1fe987a9) and fails at this ticket's base too; that
  file is outside Files. The snapshot isn't written here: of its 150 errors in the workbook and builder page tests, 87 are at the base too, as `known.txt` was last written after ticket 50.
- **Review fixes.** Fixed: the five names (`read_back_module`, `_means_the_same_in_criteria`, `counted_rank_hive`, `compared`, and `test_i3_`/`test_f5_` on the new tests); a
  SUMPRODUCT condition with a number or a text over a column that can be blank is refused (I3) where Excel's 0 or empty text and Hive's NULL count differently, and
  still written where they agree; file 11's X1 and I1 again name what they did; `CHANGES.md` names the total that shared a header.
  Declined: file 11's W1 without job_id, F9's SUMIF arguments and "as Excel gives", since file 11 is within 9,000 characters only by such cuts and none changes a rule; the
  `total_2` rename stays, as it is a silent 0 in the same Hive, with a test, though the ticket didn't name it.
- Coordinator, 2026-12-24: the lambda in `tools/excel_eval.py` is gone. `total_2` stays, as two columns of one name can't be a table. File 11's shorter
  wording stays; ticket 32's evaluation asks it again.

## Answer

A SUMPRODUCT that compares a whole column with this row's cell is written as COUNTIFS or SUMIFS is, a rank as RANK(), or refused. A column or table named by a reserved word is quoted, in a PivotTable's Hive too. LEN and TRIM of a number read it as text first, marked. Two totals of one name are told apart. A test reads every Hive the converter's tests give back through sqlglot.
