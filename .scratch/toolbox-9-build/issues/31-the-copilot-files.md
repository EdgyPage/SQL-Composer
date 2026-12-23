# The Copilot files for 9

Type: task
Status: resolved
Blocked by: 42, 43, 44, 45
Size: M

## Question

Cut, rewritten and kept.

## Settled

Planning 09 Q5; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- Files 13, 14, 16, 17 cut; 01, 02, 06 to 09, 18, 25 rewritten; 03 to 05, 10, 11, 12, 15, 19 to 24 kept; each at most 9,000 characters; `copilot/` and `all_in_one` written again.

## Files

- `tools/copilot_sources/`
- `copilot/`

## Comments

- Coordinator, 2026-12-23. The old shell is still there while this is written, and its `project`
  module with it: teach 9's one import (ticket 42), `from sqlglot_composer import Project, SavedTable,
  Table`, and nothing of 8.x. What this ticket's own files no longer need of the old shell goes with it.
- File 22 uses `project.write_decisions`, `batch_tables` and `new_run_value`, which 9 lacks: rewrite it too.
- **Tests phase.** The seam is the text in `copilot/`, its Python blocks run in a copy of the intermediate
  Example project. New: `tests/test_copilot_files_teach_9.py` (nothing of 8.x, no cut file named, each
  call one 9 takes, each action taught where file 00's Index sends you). Changed: `tests/test_copilot_files.py`
  (22 files, blocks run in a Project of 9 through `notebook_runner.run_cell`, file 22's 8.x answers
  out), `test_file_07_quotes_convert_with_its_overwrite_answers`, file 18's names in
  `tests/test_docs_on_the_catch_up_loop.py`, and `tests/repo/test_one_source_of_steps.py`, whose tests
  of the cut Workflow files are gone. For the implementer: the kept files 03, 04, 05, 10, 15, 19 and 21
  still hold `references/` imports or name a Workflow or a cut file, so they change there; their
  blocks (09's too) run once the import is `from tables.ops.job_runs import job_runs`. File 22 loads with 06
  alone. Outside Files and needed: `tools/copilot_files.py`, whose `{names:}` takes no `Project.` or
  `onboarding.` name; `tools/copilot_eval.py`'s `LOADED_WITH`, which loads the cut 17 with 22.
- **Implement phase.** 22 files, each at most 9,000 characters: 13, 14, 16 and 17 cut, the rest taught as
  9 has it. Choices the ticket left open: promote is in file 08, after compare; `project.upgrade()` in 01;
  Building blocks in 06; Script tags, Run values and Hivevars in 07; `filters=` in 22. File 02 keeps its
  name, `02_table_references.txt`, and teaches source tables. The `Project`, `onboarding` and table
  calls in each names list are written by hand, as `{names:}` takes none (`tools/copilot_files.py` is
  outside Files). File 18's worked pattern reads `ops.job_events`, as the Example database never holds a
  Saved table's rows. 9 has no call that renames a table or removes a Scheduled run: file 25 says so of
  the rename. Left failing, for `LOADED_WITH` and the tasks of file 17 in `tools/copilot_eval.py` and
  `copilot_eval_tasks.py`: two tests of `tests/test_eval_rounds.py`.
- **Fix phase.** No code changed. `test_every_path_the_readme_names_is_on_main` is right and stays failing:
  `docs/clean-branch-readme.md`, outside Files, still names the cut files 13 and 16 (and "file 14") under
  "Have Copilot write it"; promote is now in `copilot/08_check_and_compare.txt`, convert in
  `copilot/07_convert_hive.txt`. The snapshot error is file 22's own new `mart_dev.costs_pivot` Hive,
  for the whole-suite phase to write.
- **Review fixes.** Done: each step of files 06 to 09 and 25 names the next; 06 and 07 say in plain words
  what a Building block, a Run value, a Hivevar, the Dev Database and the day a scheduler runs for are;
  08's R9 and R10 reworded; `tests/test_copilot_files.py`'s helpers are `write_stand_in`,
  `run_first_cells` and `run_block`. Answered:
  - "Source table" and "Decision line" in `CONTEXT.md`: holds, and left, as `CONTEXT.md` is outside Files;
    the terms are the spec's and ADR 0018's, so the glossary should take them.
  - The README's cut files (ticket 29) and `LOADED_WITH` with the file-17 tasks (ticket 32): both hold, and
    left, as those files and those tickets are outside Files; the coordinator is told of each.
  - A12's "Off the Workflow": declined here, as it is the label `tools/copilot_eval.py` grades by and
    `docs/copilot-eval.md` names, so the label, its grader and its tests change together, in ticket 32.
- Coordinator (31): `LOADED_WITH` loads 22 with 06, and the README names 07 and 08 in place of the cut files.
  The evaluation's tasks for files 13, 14, 16 and 17, the grader's "Off the Workflow" label and
  `docs/copilot-eval.md` stay for ticket 32; the glossary's two terms for ticket 30.

## Answer

22 Copilot files teach 9, each at most 9,000 characters: 13, 14, 16 and 17 are cut, and what a user still needs of them is in 07 (convert, Script tags, Run values, Hivevars), 08 (compare, promote), 01 (start, upgrade) and 06 (Building blocks, table files). Every Python block runs in a Project of 9, and a test holds that no file names a call 9 lacks or a cut file. The all-in-one file is written again. The evaluation's tasks are ticket 32's.
