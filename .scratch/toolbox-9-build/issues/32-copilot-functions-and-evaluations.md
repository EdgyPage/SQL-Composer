# The {functions} placeholder and the evaluations

Type: task
Status: resolved
Blocked by: 31
Size: M

## Question

The Copilot Excel files written from the conversion, and measured.

## Settled

Planning 09 Q1, Q2; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- A `{functions}` placeholder in files 11, 12, 15, 20 to 24, from the conversion's tables; the Copilot, Excel and Metric request evaluations run on what changed (`docs/copilot-eval.md`), records in `.eval-local/`.

## Files

- `tools/copilot_files.py`
- `tools/copilot_sources/` (the placeholder)
- the evaluations' tasks

## Comments

- Coordinator, 2026-12-23, from 31. In the building phases: the `{functions}` placeholder, and the
  evaluations moved to 9. The tasks of the cut files 13, 14, 16 and 17 go; each action they asked
  for that 9 has (convert, compare, promote, a changed column, a Run value) is a task of the file that teaches it now
  (06, 07, 08, 18, 25), one of them held out for each file, and every task's reference, checks and stand-in Project
  are 9's, importing nothing ticket 28 deletes. "Off the Workflow" (A12), its grader and
  `docs/copilot-eval.md` change together. No builder runs an evaluation: the session does, by the
  numbered steps of `docs/copilot-eval.md`, on what changed, once the building phases are green.
- **Tests phase.** Two seams: what `copilot_files.rendered` writes, and `copilot_eval`'s prompts and
  scores with the tasks. New: `tests/test_copilot_functions.py` (each of the 8 Excel sources holds a
  `{functions}` or `{functions: ...}` line; 11, 12, 20 and 23 list every name of the conversion's tables;
  a function learnt or dropped changes the file) and `tests/test_copilot_evaluation_on_9.py` (no task of a
  cut file or of 8.x; each action a fresh task, id over T88, with a dev and a held-out one in each of
  06, 07, 08, 18 and 25; an answer without its action fails; 9's names; no import of the old shell;
  `docs/copilot-eval.md` in step). Changed: `tests/test_copilot_eval.py`, `test_copilot_behavior.py`,
  `test_copilot_files.py` and one test of `test_excel_eval.py`. Chosen here, as the ticket left it open: A12's
  line is "Outside the Toolbox: <what>, because", its mark `[Copilot's own]`, its block
  `copilot_files.OUTSIDE_THE_TOOLBOX`, and the scorer's notes say "leaves the Toolbox ...". For the
  implementer: files 11, 15 and 20 have 7 characters or fewer to spare, so generated names replace prose
  written by hand; convert now leaves an unnamed column as the Decision line `COLUMN_1_NAME`,
  which `convertible_issues` must report. T63's test, a day the user's scheduler runs marked `[by hand]`,
  went with file 14's task: a fresh honest task of 18 may ask it.
- **Implement phase.** `{functions: NAME}`, by a name of `copilot_files.FUNCTION_LISTS`, writes each Excel
  file's functions from the conversion's tables, trimming the prose they replace; A12 is
  `_outside_the_toolbox.txt`; `{workflow: ...}`, which no source used, went with its import of the old shell. The
  scorer runs an answer in a stand-in Project of 9, and the new `action` kind in a Project of its own,
  compared by the files and warehouse it leaves; a task's `calls` names what an answer must call. T89 to
  T106 are fresh; T52 and T54 now answer a filter in `convert_workbook`; T73 to T75, T78 and T85 moved to file 10.
  Chosen: file 18's tasks ask only for the notebook, so filling in its cells isn't measured.
  Outside Files: `copilot/` by its tools; a pin in `tests/test_copilot_writes_convertible_hive.py`
  (`project.convert` is `onboarding.convert`; the A12 source's name). For the whole suite: new Hive to snapshot.
- **Fix phase.** The three breaks of the standard in `tools/copilot_eval.py` and `tools/copilot_files.py` are
  named functions and plain loops now, writing the same text. The snapshot errors left are new text for
  the whole-suite phase to write: this ticket's tasks', and file 22's W2 (`costs_pivot`), from ticket 31.
- **Review fixes.** Fixed: `in_words` for `_joined`; `Reference` types a task's reference; `write_line`;
  files 12 and 15 introduce their lists, and 15 defines its Marks again, other prose shortened for it; the
  doc on held-out tasks and kept ids; fresh honest tasks T107 to T109 (08: a GRANT, a compare too early, prod
  counted against dev) and T110 (07: a Script tag skipped). Declined: a task for T64, as T70 to T72 already
  ask for rows saved to a file, and 9 has no batch of tables to list; new ids for T52 and T54, as each still
  asks for its Pivot filter answered, the memo asks a changed prompt again, and the doc now says so. Not
  this phase's: the evaluation rounds, still to run by the session before the ticket closes.
- **Fix phase, after the whole suite.** The 36 failures reading another Project's tables came from `tests/test_copilot_files.py`'s
  `ran` fixture: file 18's Setup cell put its Project on Python's path a second time, and it stayed for later
  files on the worker. The fixture gives the path back now. Outside Files, left undone:
  `test_every_name_a_scenario_lists_is_on_main` needs `tools/usability_scenarios/*/reads.json` to drop the cut
  Copilot files 13, 14, 16 and 17, which `toolbox-9` has already done (1884e4c8); merging it in fixes the test.
  The snapshot errors left are new text for the whole-suite phase.

## Answer

Files 11, 12, 15 and 20 to 24 list the functions the conversion takes from its own tables, through {functions}. The Copilot evaluation's tasks, scorer and docs/copilot-eval.md are 9's: the tasks of the cut files are gone and T89 to T110 ask for what 9 has, one held out for each file. The evaluations themselves are run by the session, on what changed.

## The rounds (2026-12-23, haiku, arm C, dev)

- **Copilot, `2026-12-23-t9-c01`:** 49 of 55. Four misses were gaps in files 06, 07 and 25, now said there; one was the scorer's
  (T68, git's steps); T107 leaves the GRANT to the user, accepted.
- **Copilot, `2026-12-23-t9-c02`,** the 19 tasks whose files changed: 53 of 55 in all. T52 gave `"admin/job_hours.xlsx"` from a
  notebook in `admin/`: 9 will look from the Project's top too (after 28).
- **Excel, `2026-12-23-t9-x01`:** 61 of 62, each reply's Hive right, once the scorer converts each query in a file of its own, as
  file 07 says. X92 doesn't say that Excel's Grand Total counts the Calculated Item twice.
- **Metric request:** not asked. File 19 changed only in the line naming the next file to load, after the request; its last
  round, `2026-12-19-m812b`, was 15 of 15.
- The held-out tasks are asked once, after the last change to the files (ticket 50).

## The last rounds (2026-12-24, haiku, arm C, at 9.0)

In most files only the version line had changed since the rounds before, so only what a real change touched was asked, with every held-out task once for 9.0.

- **Copilot, the 29 held-out tasks:** 27 pass (93%), no invented name. T97 gave a Script tag's answer without the quotes of its Hive; T60 left out its `[by hand]` step.
- **Excel, all 124 tasks,** as each loads file 11, which tickets 60 to 62 changed: 117 pass (94%); of the held-out 62, 59. X14 and X40 converted the pivot and called it "Pivot" where the scorer asks for "PivotTable"; X78 and X92 gave
  other rows; X99 typed a sample's rows in; X102 and X115 left a part out. None is a rule missing from the files, so no file changed.
- The Metric request wasn't asked: file 19 changed in its version line alone (its last round, 15 of 15).
