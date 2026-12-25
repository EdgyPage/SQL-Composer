# Usability tests for SQL Builder, its documentation included

Type: task
Status: open
Blocked by: nothing
Size: M

## Question

The user, 2026-12-24: "Make sure we have usability tests for the SQL builder including documentation." The usability loop's 20 scenarios are jobs in the Toolbox and in Excel; none is
in SQL Builder.

## Settled

By the coordinator.

- **Five scenarios,** each scored by what it leaves behind, played by a zero-context agent from what ships alone:
  - B1, the owner: has a download of main, and gives SQL Builder to colleagues: an empty folder becomes a repo that holds it, set up as its README says, and its first cell runs. No push is
    asked for: a run has no network.
  - B2, a colleague who knows Excel and a little SQL, no Python: has only SQL Builder's folder, two CSVs with names Hive can't take, and a question in a sentence (a join, a filter, a total). Leaves the SQL in
    `outputs/`, whose rows, run on the CSVs, are the key's.
  - B3, the same person: a query of two CTEs from someone else, one filter to change and one column to add; leaves the SQL saved, the rest of the query as it was, by its rows.
  - B4, the same person: a workbook with a PivotTable; leaves its SQL saved.
  - B5, held out: B2's work a week later, by another person: opens the saved file, finds the latest row of each group in place of the total, saves it under another name; then the Toolbox's owner makes a table of it by the line the screen gave.
- **Hands and eyes for a notebook.** An agent has no mouse, so a small script in the run's folder shows SQL Builder's screen as text, the picture's boxes and arrows, each tab, control, message and row as a person
  would read them in place, and presses, ticks, types, chooses and uploads by the words on the control. It drives the controls' own handlers, keeps the session between calls, and says nothing a screen
  wouldn't: no control's inside name, no hint. A control hidden in a closed tab can't be pressed. `openpyxl` stands in for Excel's hands in the E scenarios in the same way.
- **The documentation is what is measured.** B2 to B4 are given the folder's README and the screen's own words, B1 main's README and the folder's. `reads.json` names each, so a changed page asks its scenario again, and
  the report says which page a failure read.
- A run fails on the wrong rows, on a file outside `inputs/`, `outputs/` and what B1 makes, or on Python typed beyond the first cell in B2 to B4.
- **Tests on every push, with no agent:** a script plays each scenario's right path through the same hands, so a renamed button, a README step that no longer works, or a page naming what isn't there fails in the suite.

- **Its outputs speak for themselves.** The user, the same day: "make sure there are helpful messages in the builder outputs too." Each saved file starts with what it is, what it gives, what it read, what still needs a
  person and what to do next, and costs `convert` nothing; each thing that finishes on the screen says what happened and what comes next. Built with the review's fixes.

## Done when

- The five are in `tools/usability_scenarios/`, written by `tools/usability_scenario_files.py`, planned, prepared and scored by `tools/usability_loop.py` as the others are; `docs/usability-loop.md` tells of them.
- The suite plays each right path and one wrong one for each, which scores as a failure.
- The README's every step, and every button it names, is read by a test against the controls.
- Ticket 33's round runs B1 to B5 with its own.

## Files

- `tools/usability_*.py`, `tools/usability_scenarios/`, `docs/usability-loop.md`, `.claude/agents/zero-context-user.md` only where it says what such a person is; `tests/`; `sql_builder/README.md` and messages where a test finds
  them wrong

## Comments
