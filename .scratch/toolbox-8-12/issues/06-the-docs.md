# The docs

Type: task
Status: open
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
