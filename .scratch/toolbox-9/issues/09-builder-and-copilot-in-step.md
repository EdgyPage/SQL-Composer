# The builder and the Copilot files in step

Type: grilling
Status: resolved
Blocked by: 02, 05

## Question

How do the HTML builder and the Copilot files stay free of drift (map Q4: developed in
parallel, the builder preferred)? Both end in a Formula workbook the Toolbox converts (02),
and the builder offers a fixed set of steps (05). Is there one source both are written from
(the steps the builder offers, with the Copilot files' teaching written from that list), a
test that holds them together, or do the Copilot files shrink to what the builder can't do?
What happens when one gains a step the other lacks?

## Answer

Grilled 2026-12-19 (the user: "all as you said"). At charting the Copilot files were already
written from `tools/copilot_sources/` with `{names: ...}` filled from the Toolbox's own
signatures, and both the builder and Copilot end in a Formula workbook (02).

- **One source, the Excel conversion** (Q1): what `workbook_formulas.py` reads (its
  aggregates, `SAME_IN_HIVE`, the IFS forms, comparisons, date letters) writes the builder's
  steps and the functions its formula field takes, when the page is generated, and a new
  `{functions}` placeholder in the Copilot Excel files (11, 12, 15, 20 to 24).
- **Two tests** (Q2): each step the builder offers saves a workbook the conversion turns into
  the Hive expected; each function the Copilot files name is one the conversion reads.
- **A new step** (Q3): shapes are structure only (pick, filter, join, group, stack, later
  pivot); a New column shape holds any formula the conversion reads as text, so a new
  function reaches both at once. A new structural step lands in the conversion first, the
  builder's shape and the Copilot files' lines in the same commit, the Q2 tests failing until
  they do.
- **The builder opens a workbook** (Q4): it reads a Formula workbook back (an `.xlsx` is a
  zip, opened with the browser's own `DecompressionStream`, offline from disk) and draws it
  as shapes, so Copilot's draft is checked by eye and fixed in the builder.
- **What the Copilot files teach** (Q5): kept, Formula workbooks (11, 12, 15, 20 to 24), the
  logic code for what the builder can't draw (03 to 05, 10) and the Metric request (19); cut,
  the Workflow files (13, 14, 16, 17); rewritten to one file per table and the loop, 01, 02,
  06 to 09, 18 and 25.
