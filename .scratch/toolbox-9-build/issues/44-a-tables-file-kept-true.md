# A table's file kept true: edits, promotion and the Run day

Type: task
Status: resolved
Blocked by: 27
Size: L
User-facing: yes

## Question

Where a Saved table sends something other than what its file and the Run day say.

## Settled

The faults named below are in the [audit](../reports/audit-of-the-old-shell/checked.md), each reproduced there: read each one's entry before writing its
test, and make the test the way the audit reproduced it (its scripts are in `repro/` beside your
phase's scratch folder). Each fix has a test that fails without it. B1 to B14 hold. The engine in
`core/` changes only where an entry says so.
The coordinator, 2026-12-23. A1: each method reads the table's file, and the Building blocks it
imports, as they are on disk; when the file no longer imports, it refuses with the error. An
upgraded or generated notebook needs no change. promote(): a PROD with no usable `location_root`, or
one that gives the dev table's own folder, is refused; open Decision lines are named, not refused;
a failed or missing compare is named in one line.

## Done when

- A1: an edit is what `hive`, `preview`, `create`, `write`, `lineage` and `export` use, in the same
  kernel, with the notebook's own imported table.
- A2, A3: promotion never points prod at a dev folder or a dev Building block, whichever way the
  file imports it.
- A4: `CURRENT_DATE` and `CURRENT_TIMESTAMP` in a table's Hive follow the Run day in a Scheduled
  run's Loop. `seeding.py` lines 580 to 618 do it for the Seed: move them to a module 9 keeps.
- A6 in `create()`. C2: `remove()` refuses while a table, Building block or Scheduled run imports
  the table, naming each. C4, C5, D6, D7.

## Files

- `sqlglot_composer/tables_9.py`, `project_9.py` (`Project.table`, `build_run`)
- `sqlglot_composer/scheduled_runs.py`, `seeding.py`, `project_log.py`, `python_steps.py`
- their tests

## Comments

- Tests phase, 2026-12-23. The seam is a Project on disk, its tables' own methods called in one
  kernel, and `build_run` in a `run_log()` loop. A1, C4, C5, D6: the last two sections of
  `tests/test_table_methods.py`. A2, A3, open Decision lines, D7: the last section of
  `tests/test_promote_9.py`. A6, C2, D7: the end of `tests/test_change_and_remove_9.py`. A4: the
  last section of `tests/test_scheduled_runs_9.py`. The compare line: the end of
  `tests/test_compare_9.py`. Three choices the tests hold: a Python step `write(execute)` passes
  over is printed and gets an "action" line in `admin/log.csv`; relative imports in a Building
  block count as "whichever way"; a missing compare is tested on a converted table, as one
  written by hand has no `.original.hql` to compare. For the fix: the `building_blocks` package
  keeps each block it imported as an attribute, so A1 must forget the package too. The new Hive
  isn't in `tests/snapshot/known.txt` yet.
- Implement phase, 2026-12-23. A1: each method works on the table read from its file for that
  call (`_read_afresh`, on `project_9.files_read_afresh()`, which now skips Python's compiled
  files); `job_days` and its `logic` in the notebook stay as imported. promote() takes the
  location from the file too. A3: both import forms, and relative ones between blocks. A4: moved
  to `project_log.py`, which writes `DATE '<day>'` and `TIMESTAMP '<day> 00:00:00'`, not a plain
  string, so each keeps its type; the pin in `tests/test_seed_widened.py` follows. It also holds
  for `job_days.write(execute)` and `preview(query)` inside `log.day(day)`. C2 looks at imports
  alone, not `project.table("...")`. D7 says to record with `project.refresh_reference_sheet()`.
  `unix_timestamp()` in the Hive still gives the real time.
- Fix phase, 2026-12-23. Outside Files: `tests/repo/test_dead_code.py` no longer lists
  `running._steps_sent`, whose import `tables_9.py` dropped for its own `_steps`. The other 48
  failures are the ticket's new texts, which the whole-suite phase writes into the snapshots.
- Review fixes, 2026-12-23. promote() writes the prod folder into the table's own `location=`
  however the dev file builds it, and refuses a call with no `location=` of its own. The line on
  a compare that passed on some rows only says so. `seeding.py` and its pin are as they were
  before this ticket: the typed `DATE` left the Seed writing no rows in two tests of
  `tests/journeys/test_workflow_journeys.py`. So the Seed keeps its own `with_today` until
  ticket 28 deletes it, and the Loop's, in `project_log.py`, is what 9 keeps. Left: `tables_9._steps` repeats
  `running._steps_sent`, which names `export_hive()` in its refusal (D6); joining them needs a
  `call` parameter in `running.py`, outside Files.
- Wording phase, 2026-12-23. The beginner reader's report is
  [reports/44-beginner-reader.md](../reports/44-beginner-reader.md), saved with the worktree path
  as `<user folder>`. Fixed, wording only: change()'s restart is for the new columns in the
  notebook (1); "for these" in the class docstring (2); "skips" a Python step (4); promote()'s
  refusals and printed lines are two sentences (6); "exactly one location=", written once (7);
  remove()'s refusal lists several files once (8); what to fix, and what to run, after a failed
  recording (9); "since you imported it" (10). Left for the user, as each changes a claim: 3, 5,
  11, 12, and the rest of 2, 4, 6 and 8.
- Fix phase after the whole suite, 2026-12-23. Outside Files: `docs/main/examples.html`, written
  again by `tools/example_gallery.py` for `build_run`'s new docstring line. The other 50 failures
  are only texts `tests/snapshot/known.txt` doesn't know yet, those in `tests/test_convert_9.py`
  from the tag refusal's "Then try again."; a whole-suite run with `SNAPSHOT_WRITE=1` writes them.

## Answer

What a Saved table sends is now what its file and the Run day say.

- A1: `hive()`, `preview(query)`, `create(execute)`, `write(execute)`, `lineage()` and `export()`
  each read the table's file, and the Building blocks it imports, as they are on disk. A file that
  no longer imports is refused with its error. `job_days.logic` and the columns a notebook has
  imported stay as they were until its kernel restarts.
- A2, A3: `promote()` refuses, before any file is written, a PROD with no usable `location_root` or
  one that gives the dev table's own folder. It writes the prod folder into the one `location=`,
  and imports each Building block from `building_blocks.prod`, in every import form. It names an
  open Decision line, and a compare that failed, is missing or checked only some rows, and goes on.
- A4: inside a Scheduled run's Loop, `CURRENT_DATE` is sent as `DATE '<Run day>'` and
  `CURRENT_TIMESTAMP` as the start of that day; the build prints them so. The code is in
  `project_log.py`, which 9 keeps. `seeding.py` keeps its own untyped copy for the old Seed,
  since the typed `DATE` left that Seed writing no rows in two journey tests. Ticket 28 deletes
  it with `seeding.py`.
- A6: `create()` refuses a location that still holds a name to fill in, sending nothing.
- C2: `remove()` refuses while a table, Building block or Scheduled run imports the table, naming
  each file. It reads imports alone, so `project.table("...")` in a run doesn't stop it.
- C4: `write(execute)` prints and logs a Python step it skips. C5: `lineage()` shows the file's
  Session settings. D6: a refusal from `export()` names `export()`. D7: after `promote()` or
  `remove()`, a failed recording says to run `project.refresh_reference_sheet()`.

No Done when line waits on anything. Left as they are: `tables_9._steps` repeats
`running._steps_sent`, and the beginner reader's stops the Comments leave to the user.
