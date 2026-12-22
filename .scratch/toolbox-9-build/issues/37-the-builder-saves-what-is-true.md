# The builder saves only what is true

Type: task
Status: open
Blocked by: 21
Size: L
User-facing: yes

## Question

The page's own arithmetic is a preview (ADR 0019), so it never passes for Excel's, and ordinary input never makes wrong Hive.

## Settled

The findings B21-1 to B21-8, B21-11, H6 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- The page's script runs in the suite, under node as `tests/test_how_tos.py` runs a page's script: a table of cases builds shapes, saves the workbook, converts it and compares the Hive; the opening code (`builder_open.py`) runs the same way on the three `copilot/examples` workbooks. Without node the tests skip here and fail in CI (B21-8, H6).
- `^` binds tighter than `*`; arithmetic the page can't do gives `?`, a total over a `?` is `?`, and Max and Min read dates and text. A saved result the page worked out itself is never compared as Excel's: the Workbook check says that Table wasn't checked (B21-1). A value that isn't finite is never written to a cell (B21-6).
- A table named `Source` joins and stacks rightly (B21-2). Names are compared without case everywhere, and a step or a pasted header that repeats a name is refused under its box (B21-3). A true or false value is written bare and read back (B21-4). Digits with a leading zero, in quotes, or too long for a number stay text (B21-5).
- Rows pasted with tabs, as from Excel, are read as columns; a header Hive has no plain name for is named with what to rename (B21-7).
- `demo/builder-9.html` deleted (B21-11).

## Files

- `builder_page.py`, `builder_open.py`
- `workbook_check.py` (the Table left unchecked)
- `tests/test_builder_page.py`, `tests/builder_browser.py`
- `demo/builder-9.html`

## Comments
