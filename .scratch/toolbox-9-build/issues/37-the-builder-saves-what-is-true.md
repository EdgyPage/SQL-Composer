# The builder saves only what is true

Type: task
Status: resolved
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

- Tests (37). All in `tests/test_builder_page.py`, from "The page's script, run under node" on.
  The seam is the page itself: `tests/builder_browser.py`'s `run_page` pastes tables, draws
  shapes, clicks Save and opens workbooks under node, and the Toolbox reads and converts the
  bytes saved. B21-2, B21-4, B21-5, B21-7 and B21-8 are rows of `DRAWN`, each saved and
  reopened; B21-1, B21-3 and B21-6 have their own tests. H6's three `copilot/examples` tests
  and the cases that hold what already works pass now, as they fill a test gap. A line under
  a box must hold "still needs", as the page's lines do, with the name repeated or to rename.
  The check's `not_checked` must name the builder. `not_checked` holds for every query's Table
  the page saved, even one whose preview is right. No test holds the deletion of
  `demo/builder-9.html`. The new Hive texts need the snapshot write in the whole-suite phase.
- For the maintainer (37): `tests/repo/test_offline_policy.py` fails until `ALLOWED` in
  `tools/offline_policy.py` (outside Files) lists `tests/builder_browser.py` starting node: its
  `import subprocess`, and `subprocess.run` in `run_page`. A new entry needs the user's OK.
  `tests/test_how_tos.py` has the same two entries for the how-to page's script.
- Built (37). The page names each Table whose rows it worked out in a line on the Power Query
  sheet (`workbook_check.PAGE_ROWS_LABEL`), and the Workbook check leaves that Table, and its Total
  Row, unchecked. Choices the ticket left open: an unknown value is saved as an empty cell; a
  row whose filter is unknown shows every value as `?`, and a row whose group or join key is
  unknown makes the totals or matches it could reach `?`; one text cell makes the whole pasted
  column text; a value compared with a column of no known values is written as typed; and an
  opened workbook keeps its spaced headers, written `[#"run id"]` so the page reads its own file
  back. Also put right: ROUND of a negative half, and a sum of blanks, which is NULL.
- Review fixes (37). Every naming and plain-expression finding is fixed as the reviewers said. A
  decimal is now read as a number only when a number holds its every digit, so
  1.00000000000000000001 stays text; 12345678.123456789 is held, and saved, exactly. ROUND of a
  negative half stays, as the preview must not differ from Excel's, and has its test.
- Declined (37): naming an opened workbook's header, such as `run-id`, as one to rename. The page
  saves it as `[#"run-id"]`, and the conversion gives the same Hive as for the workbook opened,
  with `<run_id>` to fill in, for a dash as for a space; refusing it would stop the user saving
  a workbook that converts. `test_an_opened_workbook_keeps_such_a_header_as_a_name_to_fill_in`
  holds it.
- The two `ALLOWED` entries in `tools/offline_policy.py` are in, OK'd by the user (2026-12-22).
- Beginner reader (37): [its report](../reports/37-beginner-reader.md), its worktree path written
  from the repo's top. The wording of stops 2, 5, 6, 7, 8 ("only"), 9, 10 and 11 is put right.
  Left for the user, as each changes a claim or what the page does: which column a repeat names (6), and the name
  suggested in place of a header (8). Stop 12's opening is older than this ticket.
- Coordinator (37): stops 1, 3 and 4 put right too: the check no longer sends you to compare with
  the page's own rows, and the help says what `?` and a row of `?` mean.

## Answer

The page's script runs in the suite under node: it pastes, draws, saves and opens, and the Toolbox converts what it saved. Its own values are never taken for Excel's: each Table it worked out is named on the workbook's Power Query sheet and the Workbook check leaves it unchecked, and what it can't work out is ?. A table named Source, repeated names, true and false, long or zero-led digits, tabs and odd headers each save the right Hive or are refused under their box. demo/builder-9.html is deleted. Two offline policy entries let tests/builder_browser.py start node, OK'd by the user.
