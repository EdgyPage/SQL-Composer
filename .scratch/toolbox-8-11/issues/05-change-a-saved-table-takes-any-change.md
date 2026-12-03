# The change_a_saved_table Workflow takes any change

Type: task
Status: resolved
Blocked by: -
Size: S

## Question

The Workflow's done-check needs `change = admin.<fn>(` (`workflows.py:875`, `Calls.change`
typed Statement), so an Unchecked statement can't finish it; and its step 3 sends one
`change`, though `move_to_own_folder` and `check_the_copy` give a list.

## Settled

The map's Q10: it finishes on an Unchecked statement, `change = unchecked_hive(...)`, and on a
list of steps, each sent in turn, the move's check between them as its notebook says.

## Done when

- The done-check, `Calls.change`, step 2's show and step 3's send take a Statement, an
  Unchecked statement or a list.
- The notebook's text names both, and `unchecked_hive` where no admin function does the job.
- **Tests**: the Workflow's journey with an Unchecked ALTER and with the move.

## Answer

Built 2026-12-03, on dev at 5fc32189, beside tickets 01, 02 and 04 in their own worktrees. No
version raise: 8.10 stays, and the Upgrade step that writes this notebook again in users'
Projects is ticket 10's.

- **The change** (Settled): step 1's cell may set `change` to an Admin statement, an Unchecked
  statement (`change = unchecked_hive(...)`) or a list of Statements, such as
  `admin.move_to_own_folder`'s or `[unchecked_hive(...), unchecked_hive(...)]`.
- **The done-check** (`workflows.change_written`) reads the notebook's code with `ast`, in
  place of a regex that read up to the first `)`: the last top-level `change = ...` must be a
  call of an `admin` function or `unchecked_hive` with arguments, or a non-empty list of such
  calls, with no `...` anywhere in it. So a list whose later element still holds `...` is not
  written (the spec review's finding), and `...` inside an f-string's text is not mistaken for
  the placeholder. `every_change_sent` takes an `admin` row or an `unchecked` row of
  `admin/sent.csv` for the table.
- **`Calls.change` and `run_workflow(change=...)`** are typed Statement, Unchecked statement,
  or a list of them; `the_changes` gives the steps as a list through `shared.items_of` and
  refuses none or `[]` in one refusal that says to run step 1's cell and pass `change=change`.
- **Step 2's show** (`show_the_change`) prints a list's Statements each headed `change[0]`,
  `change[1]`, as the notebook's cell names it, reads each distinct check a `Check first`
  line names once (an Unchecked statement has none; `first_check_hive` asks
  `kinds.kind(...) == kinds.ADMIN`), and a dry run says each. The cell is unchanged:
  `show_hive(change)` shows a list as it shows one.
- **Step 3's cell** sends each Statement of a list in turn,
  `for each in change if isinstance(change, list) else [change]: run_execute(each, execute)`.
  The runner never sends the change (as before: it stops after step 2).
- **The move's check between its halves** (Settled, "as its notebook says"): the move is
  taught as two rounds through steps 1 to 3, not as one list with a check inside it: step 3's
  Action says to write `admin.check_the_copy(table, query=query)` in step 1's cell in place of
  `admin.move_to_own_folder` and run steps 2 and 3 again, and how to go back when it names a
  Partition that differs. Q10's "between them" is read so; a list with a check inside it would
  need the check to read through `query` while step 3 sends.
- **Words**: the Workflow's `about` and Self-check, step 1's name ("Write the change"), Goal
  and Action, step 2's and step 3's Actions, the Term "Unchecked statement", `run_workflow`'s
  docstring, and the artifact the first step makes ("the change written", which was "an Admin
  statement"). The Example projects' notebooks, `docs/workflows.md`, `docs/main/workflows.html`,
  how-to 29, the README template's charts, the gallery page and Copilot file 14 are written
  again by their tools.
- **The Session setting** the move's copy needs (`dynamic_partitions`) is sent by a line the user
  writes above the `for` in step 3's cell, once; step 3's Action says so. Nothing in the Toolbox
  sends it.
- **Tests**: `tests/test_workflow_steps.py` (the done-check on each shape, empty, commented and
  half-written ones; the send cell on one Statement and a list; the show on an Unchecked
  statement, the move and a mix; the refusal); `tests/journeys/test_workflow_journeys.py`: an
  Unchecked ALTER cell by cell and through the runner, a list of two Unchecked statements sent
  in turn, and the move on the stand-in warehouse, `check_the_copy` written in between. The
  move's journey sets the stand-in's table folder to a shared one, and takes the copy's folder
  out of `tables._FOLDERS`, since the stand-in builds its tables in the test's own Python; the
  stand-in doesn't model `RENAME TO`, so the copy keeps its `_moving` name there. KNOWN_FIDDLING's
  hand edit is now "write step 1's change" in every journey.
- **Snapshots** (`tests/snapshot/known.txt`, `known-30.34.0.txt`) are written again: the
  refusal text and the notebooks' texts are new. Tickets 01, 02 and 04 write them too, so the
  merge will conflict on them: write them again from the merged tree.

### Code review (Sonnet, `review-standards` and `review-spec`)

Standards, 4 hard and some judgement calls:

- **Fixed**: `_step_one_with` and `_daily_runs_written` are `write_step_one_with` and
  `write_daily_runs`; `_unchecked` is typed `UncheckedStatement`; `show_the_change` picks
  what `show_hive` gets with an `if`; `first_check_hive` asks the kind, not `getattr`.
- **Answered, not changed**: the list in `show_the_change` stays named `change`, as the
  notebook's cell names it, since `show_hive` heads each Statement by its caller's variable
  name (a comment says so). The union written out three times stays: "Type hints" bans aliases.
  The cell's `isinstance` stays: a beginner's cell can't call `shared.items_of`, which isn't
  public, and `admin.move_to_own_folder` gives a list. The journeys' repeated set-up stays: the
  standards prefer plain repetition in tests a reader reads alone.
- The 112-character line was ruff's: fixed.

Spec, nothing missing, and:

- **Fixed**: the first step's artifact named only an Admin statement; the done-check read only
  the first element of a list (above).
- **Answered**: Copilot file 14's source was reworded (R1, R10, two Terms, the intro line) only
  to make room, within 9,000 characters, for the Workflow's longer step cells, which the file
  copies; R9 itself (the rule that names `unchecked_hive` and lists) is ticket 08's, and file 14
  has 215 characters spare, so ticket 08 has little room for R9. Step 3's Action tells the user to send
  the Session setting by hand because the move's copy needs it; the move's check "between"
  its halves is read as above.

### Beginner reader (newest Opus)

Its report: [reports/05-beginner-reader.md](../reports/05-beginner-reader.md), 11 stops.
Fixed here only what was clearly wrong: the Term "Unchecked statement", "a list of
Statements", the move's call shown in step 1, the missing `Check first` line of the move and
of an Unchecked statement, where the Session setting goes, how to go back from a failed copy
check, `each` for `step`, `run_workflow`'s docstring. Left for the user:

- `project.check()` counts the Workflow done once any Admin statement on `TABLE` was sent,
  halfway through a move: telling the move's halves apart is a design choice;
- the move's second half is taught in step 3, a step after the cell it changes;
- the cell's `change if isinstance(change, list) else [change]`, which a public one-line helper
  would replace (a ticket);
- whether `run_execute` of an `unchecked_hive` SELECT should be refused in this Workflow;
- the Self-check's "You ran the check its `Check first` line names", which still reads for an
  Admin statement alone.
