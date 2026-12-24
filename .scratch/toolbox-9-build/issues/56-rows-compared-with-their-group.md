# The builder: latest row, running total and rank

Type: task
Status: superseded by 64
Blocked by: 55, and the answer of 57
Size: L

## Question

No shape gives the latest row per job, a running total or a rank within a group.

## Settled

The user, 2026-12-23: "No window shape: there's no running total or 'latest row per job'". By the coordinator:

- **Tried 2026-12-23, and the conversion already writes each of these:**
  - the first rows of each group: `Table.AddIndexColumn` of each group's `Table.Sort`, expanded, then a filter on it: `ROW_NUMBER() OVER
    (PARTITION BY .. ORDER BY ..)`, `WHERE n = 1` around it
  - a running total: `SUMIFS(t[v], t[g], [@g], t[d], "<="&[@d])`: `SUM(..) OVER (PARTITION BY .. ORDER BY .. RANGE ..)`
  - a rank: `COUNTIFS(t[g], [@g], t[d], ">"&[@d])+1`: `RANK() OVER (..)`
  - a group's total on each of its rows: `SUMIFS(t[v], t[g], [@g])`: `SUM(..) OVER (PARTITION BY ..)`
- **Two shapes, in plain words.** "Keep the first rows of each group": the group, the column that orders it, newest or oldest first, how many.
  "Compare with its group": a new column, one of running total, rank, row number or the group's total.
- The row number a Keep makes is taken out of the rows after it, unless the user names it.
- Ties are said, not hidden: where two rows of a group tie in the pasted rows, the panel says Hive may keep either, and to add a second
  column to order by. A running total counts tied rows together, as its Hive does.
- The previous row's value (LAG) isn't offered: the conversion refuses every form tried, so it would come to the conversion first.

## Done when

- Each choice's workbook converts to the Hive above, alone and after each other shape, a Join and a Filter too, and before one.
- The preview's rows equal the Hive's, run on the executor, with ties and blanks.
- A saved drawing opens as the same shapes; so does Copilot file 12's own form of the first row per group.
- A beginner reads the two shapes and draws the latest run per job from the page alone (the beginner reader).

## Files

- `sqlglot_composer/builder_page.py`, `sqlglot_composer/builder_open.py`; `sqlglot_composer/workbooks/` only for a fault this finds
- `tests/test_builder_page.py`, `tests/builder_browser.py`
- the how-to on converting a workbook, `docs/clean-branch-readme.md`, `CHANGES.md`, `docs/adr/0019-*`; what the tools under `tools/` write

## Comments

- Coordinator, 2026-12-23: as 55, the preview waits on 57's answer, so that no window is worked out a second time in JavaScript.
- **Built, 2026-12-24,** on ticket 58's branch. Every Done when line holds but the beginner reader's, which comes after, so the ticket stays open.
  - **Keep the first rows of each group** writes one M step: the group, an index of its sorted rows, a filter of it, and the columns, the number taken out unless it is named.
    **Compare with its group** writes `SUMIFS` or `COUNTIFS(..)+1` on the Table it stands on, by that Table's own name; a row number is M, as no formula converts to `ROW_NUMBER()`.
    So a change of what it works out may make it a query's step, or a formula again; the page hands the query's name over, and says so where it can't.
  - **Several columns to order by:** a Keep and a row number take them. A running total and a rank take one, as the conversion reads one.
  - **Ties** are found by the Toolbox (`tied` in `builder_answers.py`), run as Hive, and said only where Hive may choose: where the rows that tie are all kept, or all left out, nothing is said.
  - **Two faults found and put right.** `formulas.py` wrote a window inside a window, for a rank of a running total, and a window in a join's `ON`, for a lookup by a rank; Hive takes neither.
    Such a column is now worked out first, in a query in brackets; rule I6 of Copilot file 11 says so. `hive_executor.py` stopped at a running total of text: it now reads the text as
    numbers, as its `SUM` does. Ties, `RANGE` and where a blank goes were right already, and are now held against rows worked out by hand.
  - **Opened.** File 12's S2 with its steps written apart opens as a Keep, or as a row number with no filter. Where the workbook lists fewer columns, or another order, a Pick follows
    it: so it does where the group isn't the first column, as M puts the group's columns first. `SUM(t[c])` and the three formulas, typed by hand, open as a Compare too.
  - **Tests.** Each choice's Hive and rows, by hand; each after and before each other shape (a Stack before one only), and read by the shape after it, against a small evaluator in
    `test_builder_page.py`, blanks and ties included; each opened again.
  - **In real browsers.** Edge and Chrome, headless, from disk: 174 works each give this Python's Hive and answers; first Hive in 4.5 and 4.0 s, a change 0.07 at the median, 0.5 at
    most; only files beside the page asked for. Both shapes drawn by clicks in each. Firefox wasn't run.
  - **For the user, not done:** a running total of blanks alone is NULL, where Excel's `SUMIFS` gives 0. It is the Hive settled here and in file 11's I5; the group's total has a COALESCE.
  - **Outside Files:** `hive_executor.py`, `workbooks/formulas.py` and `builder_answers.py`; `tests/test_one_copy.py`, `tests/test_workbook_hive.py` and `tests/test_builder_answers.py`;
    `tools/copilot_sources/11_*` and `copilot/`, by its tools; `example_projects/*/admin/builder.html`, `docs/main/example_projects.html` and `docs/main/how_to.html`, by theirs.
    File 11 is a few characters under its 9,000, so its next rule needs room made.
  - **Fails still, for ticket 58's findings alone,** the same 8 a page and 2 of `tools/builder_files.py`: the two `test_the_repo_reads_clean` and
    `test_the_page_comes_from_the_page_module_and_keeps_the_html_standard`. `test_export_clean.py` and the whole suite weren't run; the page's, the converter's and
    `test_one_copy.py`'s tests pass on sqlglot 30.34 too. `tests/snapshot/` doesn't know the new
    Hive and messages: the whole-suite run writes it.
- 2026-12-24: built on `claude/t9-58-builder` for the page; ticket 64 carries it into the notebook, which takes the page's place on the user's word.
