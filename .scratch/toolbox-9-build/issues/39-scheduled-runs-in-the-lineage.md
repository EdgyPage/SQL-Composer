# Scheduled runs in the Lineage, and each Run day built afresh

Type: task
Status: open
Blocked by: 35
Size: L
User-facing: no

## Question

What 9 lost of 8.7's and 8.8's lineage, and a day worked out once for a whole loop.

## Settled

The findings H1, H5, U12, F2 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- The Project lineage page lists each Scheduled run and what it writes, and the Lineage state records each run's SELECTs, both from one build of each `scheduled_runs/<name>/` notebook under stand-ins, a loop built as of today (H1).
- After an Upgrade no `export()` prints that a live run "isn't in the Project", and the lines for what is gone name 9's own actions (U12).
- A table changed by a Building block says so in its `because`, for a dev and a prod block (8.8's two tests ported) (H5).
- A Run value or `today()` at the top of a table's file follows the Run day: each `build_run` reads the tables afresh. Tested on two Run days in one loop, and on an upgraded Project (F2).

## Files

- `lineage/effective_logic.py`, `lineage/project_lineage.py`, `lineage/lineage_state.py`
- `scheduled_runs.py`, `project_9.py` (`build_run`)
- `tests/test_lineage_on_9.py`, `tests/test_scheduled_runs_9.py`

## Comments
