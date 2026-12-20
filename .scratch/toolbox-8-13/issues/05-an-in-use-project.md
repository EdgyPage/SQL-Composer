# An in-use 8.10 Project, as a fixture

Type: task
Status: open
Blocked by: -
Size: L
User-facing: no

## Question

The frozen Example projects in `tests/upgrade_from/` are clean, generated Projects; the user's
is not. A fixture shaped like the user's Project at work, so 8.13's Upgrade and 9's `to_9` are
tested on what a Project gathers in use (the user, 2026-12-19: "a handful of scheduled runs and
dozens of Tables and references. All scheduled runs work, including the one you noted with the
workaround. the toolbox code is as from main.").

## Settled

The user, 2026-12-19: the fixture is built on the 8.13 map, before the raise ("all else as you
said"), and `to_9`'s acceptance tests run on it (build map Notes).

## Done when

- **`tests/in_use/8.10/`**: a Project made and used by the 8.10 Toolbox exactly as main held
  it (main's 8.10 export, `c40a01e6`), anonymized, on the Example database's tables so it runs
  offline. A generator, `tools/in_use_project.py`, drives 8.10's Toolbox in a scratch folder
  and writes the fixture; the committed fixture is its output, and a test says so.
- **What it holds**: five Scheduled runs, every one working; two to three dozen Table
  references and two to three dozen Tables across a Dev Database, with Building blocks; one
  Scheduled run carrying the `json.dumps` workaround (8.12 ticket 08's report); one carrying a
  Run value given a date; a convert batch of six Staging tables with no aliases, as the user
  met in 8.10 (8.12 map, Q3); a batch half-compared and one finished; Decisions answered in
  the Workflow notebooks; a promoted table in the Prod Database; something in
  `admin/removed/`; cells the user added to Table notebooks; Unchecked statements; Hivevars
  with defaults; a History table seeded.
- **Every Scheduled run runs** on the fixture, as a scheduler runs it, at 8.10.
- **Upgraded to 8.13**, every table's Hive the same byte for byte, every Scheduled run giving
  the same rows, and every file either where it was or in `admin/removed/` (the three
  acceptance tests, build map Notes).

## Files

- `tools/in_use_project.py`: new.
- `tests/in_use/8.10/`: new.
- `tests/test_in_use_project.py`: new; `tests/workers.py`'s `GROUPS` if its fixture is costly.

## Comments
