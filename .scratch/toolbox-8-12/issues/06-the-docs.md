# The docs

Type: task
Status: resolved
Blocked by: 01, 02, 04, 05
Size: M
User-facing: yes

## Question

What the user reads about converting again, `OVERWRITE`, the `columns` Decision and
Convertible Hive.

## Done when

- The convert how-to and the Workflows overview say how a run again stops, how to answer
  `OVERWRITE`, and what goes to `admin/removed/`; none names `fresh/`.
- The convert how-to shows a `_cN` Decision answered.
- `CONTEXT.md`: Convertible Hive (written 2026-12-19, in this map's first commit), and any
  term 01 or 02 settled.
- `CHANGES.md`'s 8.12 section, in the user's words.
- The beginner reader has run over the changed docs, notebook text and refusals, its report
  linked here.

## Files

- `docs/` how-tos and pages, `README`, `CHANGES.md`, `CONTEXT.md`, `worked_examples/` where
  they name convert's run again.

## Comments

The coordinator (2026-12-19), what the earlier tickets left for this one:

- 01: take `fresh/` out of `docs/clean-branch-readme.md`, how-tos 01 and 28 and file 17's
  quote (01's hand-over). 01's reader expected "keep" proposed for the user's own edits; the
  overwrite default stands (Q27), so the how-to says to change a line to "keep" for a file
  the user edited.
- 02 (reader stops, `.scratch/toolbox-8-12/reports/02-beginner-reader.md`): stop 9, a
  "columns" bullet in the README's step 4 "Answer each Decision" and a column's name in
  `CONTEXT.md`'s Decision entry; stop 12, `converted()`'s docstring in
  `sqlglot_composer/converting.py` still says the query is written as the original Hive writes
  it, though answered names differ (add `sqlglot_composer/converting.py` to Files for that
  docstring alone).
- 04 (reader stops, `reports/04-beginner-reader.md`): 1, 2, 3, 6, 7, 12, 13 and 14, where
  they touch these docs.
- `CHANGES.md`: 01, 02, 04 and 05 each have no line yet; write the 8.12 section for all.
- 05 is still building at this ticket's start, in its own worktree (the three rules in every
  Copilot file): leave its `CHANGES.md` line to the coordinator, who adds it when 05 merges,
  and leave `copilot/` and `tools/copilot_sources/` alone but for file 17's `fresh/` quote.

Tests phase: `tests/test_docs_on_converting_again.py` reads the docs as a user does: how-to 09's text (says convert stops, `OVERWRITE`, `"overwrite"` and `"keep"`, admin/removed/; shows a `"columns": {"_cN": ...}` answer), the committed Workflows overview's convert part (`test_workflows_page.part`), the README template's run-again stop and a `"columns"` bullet in its step 4, `CONTEXT.md`'s Decision entry ("no name") and Convertible Hive, `CHANGES.md` opening with `## 8.12` naming `OVERWRITE`, `"columns"` and Convertible Hive, and no README, docs/workflows.md or how-to but 28 (which tells the Upgrades) naming `fresh/`, a fresh copy or `overwrite=True`. 9 fail today; the guards pass. The overview's convert words are `TRIPPING_POINTS` in `tools/workflows_page.py`, outside Files: the build needs it, or the page's tool to read them from elsewhere.

Implement phase: how-to 09 gains "A column with no name" (a `"columns": {"_c1": "total_mins"}` answer, shown as prose, not a doctest, so the Example database is unchanged) and "Converting a batch again" (the stop, `OVERWRITE`, "overwrite"/"keep", `"all_files"`, admin/removed/); the README's step 4 a `"columns"` bullet and its convert rules a run-again bullet; `fresh copy`/`overwrite=True` out of the README and how-to 01; `CONTEXT.md`'s Decision entry names a column with no name; `CHANGES.md` opens with 8.12 (its To update names admin/upgrade_8.12.md, for 07 to hold true; 05's line left to the coordinator). The overview's words are `TRIPPING_POINTS["convert"]` in `tools/workflows_page.py`, edited as the page's source under Files' "docs/ pages", with `docs/main/workflows.html` and `docs/main/how_to.html` written again by their tools. `sqlglot_composer/converting.py`'s `converted()` docstring (02's stop 12) is left: not in Files. The beginner reader has not run yet.

Review fixes phase: fixed `check_says_how_a_run_again_stops` (the `check_` prefix); how-to 09's two sections rewritten to instruction-rules, with If-rules, a `"proposed"` and a named answer, a known table's column as the proposal, steps with goals for running again, `"keep"` and `"all_files"` examples, a self-check each, and two "If" bullets in its When you'd use it; the README's admin/removed/ line and run-again rule name the batch's own batch.md and scripts/ (moved without asking while as convert wrote them, as `project.py`'s `_why_a_conflict` does; the how-to's "only those are moved" read wrongly and is reworded); `CONTEXT.md`'s Decision entry rewrapped. `docs/main/how_to.html` written again by `tools/how_to_page.py`. Declined: the CHANGES.md Convertible Hive lines are ticket 04's (`cf4b48ac`, merged), not 05's (05 is "only what's asked"), and `copilot/19_metric_request.txt` does ask for Convertible Hive; Toolbox 8.13 taking away `overwrite=True` is map Q23 and `refusals.warn_overwrite_true`'s own words. Not done here: the beginner reader, a maintainer agent this phase can't spawn, is the Workflow's to run. 02's stop 9 is done (README step 4, CONTEXT); 04's stops 1-3, 6, 7 and 12-14 are all in `copilot/` files, outside Files but for file 17's `fresh/` quote, so they are left to the maintainer; 02's stop 12, `converted()`'s docstring, is outside Files too.

Wording phase: the beginner reader's report is `.scratch/toolbox-8-12/reports/06-beginner-reader.md` (its two absolute paths made relative). Fixed: stops 1-2 (how-to 09 no longer names COLUMN_NAMES or the Table reference; the self-check is `project.check()` alone), 4-5 (the example's SELECT shown, `_c1` as the second column counted from 0, the table said to be outside the batch above), 6 ("known" as its CREATE TABLE or a DESCRIBE gives them; Hive fills by place, as `project.py` says), 7 (CTE explained, keyed by the block's name), 8 and 9 (other contents than convert would write; one line for each file), 10 (OVERWRITE said to be a notebook setting, not Hive's), 11 (the batch.md and copy of your scripts it keeps), 12-15 (CHANGES.md: `finished/`, "read as", "Ask Copilot for", a write lists the table's columns in the table's order; CONTEXT.md's Decision entry reworded), 16 (how-to 01 points to the convert how-to), 17 (the OVERWRITE to paste). Left for the user: stop 3, whether a Table reference answered "overwrite" gets its Decision answers back from DECISIONS, a new claim. `docs/main/how_to.html` written again by `tools/how_to_page.py`.

## Answer

Built: how-to 09 gains "A column with no name" (a `"columns": {"_c1": ...}` answer, as prose)
and "Converting a batch again" (convert stops before it writes over a file, `OVERWRITE` with
`"overwrite"`, `"keep"` and `"all_files"`, the old file moved to `admin/removed/`); the README
template's step 4 a `"columns"` bullet and its convert rules a run-again rule; `fresh/`, a fresh
copy and `overwrite=True` out of the README, how-to 01 and the Workflows overview (its words in
`tools/workflows_page.py`'s `TRIPPING_POINTS["convert"]`, `docs/main/workflows.html` and
`docs/main/how_to.html` written again by their tools); `CONTEXT.md`'s Decision entry names a
column with no name, beside Convertible Hive; `CHANGES.md` opens with 8.12 for 01, 02 and 04.
`tests/test_docs_on_converting_again.py` holds it. The beginner reader's report is
`.scratch/toolbox-8-12/reports/06-beginner-reader.md`.

Every Done when line holds. Left: 05's `CHANGES.md` line to the coordinator when 05 merges;
the reader's stop 3 (whether a Table reference answered "overwrite" gets its Decision answers
back from DECISIONS) to the user; 02's stop 12 (`converted()`'s docstring) and 04's stops in
`copilot/` files, outside Files, to the maintainer.
