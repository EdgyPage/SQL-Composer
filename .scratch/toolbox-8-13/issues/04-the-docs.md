# The docs

Type: task
Status: open
Blocked by: 02, 03
Size: M
User-facing: yes

## Question

What a user reads about the loop, the day helpers and the Run log.

## Done when

- How-to 31 (`worked_examples/how_to/31_schedule_a_run.py`): seed a table with a wide range and then run daily; add the loop
  to a Scheduled run made before 8.13, by hand; read a Run log and the collated one.
- `CONTEXT.md`: **Run day** and **Run log** (map Q6).
- `docs/adr/0017-the-catch-up-loop-is-the-users-cell.md`: supersedes ADR 0011's own-loop line.
- `tools/copilot_sources/18_scheduled_runs.txt`: the loop section and the helpers, written
  through `{names: ...}`; `copilot/` written again; the Copilot evaluation's tasks for file
  18 run again (`docs/copilot-eval.md`).
- `CHANGES.md` 8.13, the README's Update bullet, `example_projects/` written again (a new
  Scheduled run there showing the loop), main's pages written again.
- The beginner reader's report linked here.

## Files

- `worked_examples/how_to/31_schedule_a_run.py`, `docs/clean-branch-readme.md`, `docs/adr/0017-*`, `docs/main/`.
- `CHANGES.md`, `CONTEXT.md`.
- `tools/copilot_sources/18_scheduled_runs.txt`, `copilot/`.
- `example_projects/`, `worked_examples/` as generated; `tools/example_project_sources/` and
  `tools/example_project.py` for the new Scheduled run; `docs/workflows.md`.
- The tests that pin what these generate or count (the gallery, the how-tos, the Example
  projects, the journeys, `tests/test_copilot_files.py`), and `tests/snapshot/known*.txt`,
  written by the whole suite with SNAPSHOT_WRITE=1.

## Comments

- Coordinator, 2026-12-20: a builder can't spawn agents, so the Copilot evaluation's round for
  file 18 is run by the coordinator after the commit; write file 18 and `copilot/`, and leave
  the round. The beginner reader's stops from ticket 02 (the glossary's Run day, Run log and
  Loop cell; the README, how-to 31 and `docs/workflows.md` still teaching the Build and Run
  cells, `results[...]` and START_FROM) are this ticket's: see
  `.scratch/toolbox-8-13/reports/02-beginner-reader.md`. A failed day leaves the notebook
  successful for the scheduler (planning map Q9): say so where the loop is taught.
