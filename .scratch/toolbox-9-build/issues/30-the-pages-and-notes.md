# The pages, the change notes and the glossary

Type: task
Status: resolved
Blocked by: 29, 31
Size: M

## Question

The rest of what main ships.

## Settled

Spec stories 59, 60; Further Notes; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The Workflows overview as the actions, the gallery and the Example projects page; `CHANGES.md` 9.0 saying what moved where; `CONTEXT.md` (Table reference, Table notebook and Workflow notebook retired; the builder, the workbench and onboarding added).

## Files

- docs/main/ and its generators
- `CHANGES.md`
- `CONTEXT.md`

## Comments

- Coordinator, 2026-12-23. The old shell is still there while this is written, and its `project`
  module with it: teach 9's one import (ticket 42), `from sqlglot_composer import Project, SavedTable,
  Table`, and nothing of 8.x. What this ticket's own files no longer need of the old shell goes with it.
- Coordinator, 2026-12-23, from 29 and 31. The glossary gains "Source table" and "Decision line", and
  "source table" leaves Original's _Avoid_ list. `docs/main/workflows.html` becomes the overview of the actions, at
  the same path, written without `tools/workflow_graph.py`; that tool, `docs/workflows.md`,
  `tests/repo/test_one_source_of_steps.py` and `test_workflow_graph.py` go. The gallery's header and its
  `from references` lines are 9's; `worked_examples/references/` moves with them. `CHANGES.md`'s 9.0 section covers what
  the user notices from every ticket of the map, by what they do, and what moved where from 8.10, in
  plain words: it is written under a 9.0 heading though `version.txt` reads 8.13 until ticket 50.
  A Scheduled run's own lineage page and `.hql` file, `seed_copy`, `write_table_reference` and `export_hive` go in 28, on the
  user's word; a Saved table is stored as ORC or PARQUET by the user's choice (ticket 51).
  The usability scenarios that name cut Copilot files are ticket 48's.
- Tests phase, 2026-12-23. The seam is each page and note as a user reads it. New: `tests/test_notes_on_9.py`
  (`CHANGES.md`'s 9.0: where each thing of 8.x went, one bullet or table row naming the old and the new, each
  `project` call 9 lacks; the glossary's retired and new terms) and `tests/words_of_8_x.py`, what
  `test_docs_on_9.py` read 8.x's words with, now shared. Rewritten: `tests/test_workflows_page.py`, whose `ACTIONS`
  names the page's ten boxes and the call each gives; its `HAND_OFFS`, `TRIPPING_POINTS` and `page_text()` stay the
  tool's. Changed to 9: `test_example_gallery.py` (scripts, header, `tables/mart/runs_to_review.py`, no entry
  for a call of 8.x's `project` module), `repo/test_levels.py` (`worked_examples/tables/`), and the overview's
  tests in `test_docs_on_the_catch_up_loop.py` and `test_docs_on_converting_again.py`. Gone:
  `repo/test_one_source_of_steps.py` and `repo/test_workflow_graph.py`. The Example projects page is 9's
  since ticket 26: its tests stay as they are. For the next phase: `tools/copilot_files.py`, outside Files, imports
  `workflow_graph` for a `{workflow:}` placeholder no source uses, so both go together. A
  `worked_examples/tables/` with no `__init__.py`, imported before a test's own Project, stays in
  `sys.modules` as `tables` and can hide that Project's `tables/`: run the Project tests in one process with
  the gallery's (`-n 0`) after the move.
- Implementation, 2026-12-23. Built the overview (`tools/workflows_page.py`, ten boxes, each its call), the gallery in 9's
  layout without 8.x's examples, `worked_examples/tables/mart/runs_to_review.py`, `CHANGES.md` 9.0 and the glossary.
  Choices: the glossary also drops Table folder, Registry, Batch, Conversion folder and Seed, which 9 has no more, and gains
  "Table's file"; `docs/workflows.md` is gone. Path pins outside Files changed to match: `tests/test_table_files.py`,
  `tests/repo/test_levels.py`'s Level lookup (a nested file's folder), `tests/file_seconds.json`'s two deleted files.
  Left: `tools/workflow_graph.py`, since `tools/copilot_files.py`, outside Files, still imports it;
  `test_the_page_is_written_without_the_old_workflows` fails until both go together.
- Fix, 2026-12-23. `docs/main/how_to.html` written again by `tools/how_to_page.py`: its "Toolbox names used" lines drop
  8.x's `project.` names, as the gallery's `names_in`, which it shares, no longer lists them. Left, each outside Files:
  `tools/copilot_files.py`'s import of `workflow_graph`, which keeps `tools/workflow_graph.py` here; and how-to 33's
  missing "tables" choice line, already fixed on `toolbox-9` in 250dcdcb. The snapshot's unknown texts wait for
  the whole-suite phase.
- Review fixes, 2026-12-23. Fixed: `PartText` and `PART_TEXTS` for `Said` and `SAID`; the page's "Decision line" words; the
  glossary's Run value, with no Seed; the gallery's test reads `example_gallery.OLD_SHELL` and `OLD_LOAD`; `CHANGES.md` names the
  drawing on a table's lineage page and `project.remove_block(...)`.
- Declined, the builder's box of kind "excel": the kind is a row of `sqlglot_composer/html_page.py`'s `KINDS`, outside Files, and
  its CSS is in every lineage page, so a rename writes all of them again.
- Left, `tools/workflow_graph.py`: the finding holds, but `tools/copilot_files.py`, outside Files, imports it. Taking out that
  import, `WORKFLOW`, `_steps_of` and the docstring's `{workflow: convert}` item lets the tool go;
  `test_the_page_is_written_without_the_old_workflows` fails until then.
- Wording, 2026-12-23. The beginner reader's report is [reports/30-beginner-reader.md](../reports/30-beginner-reader.md), saved
  verbatim but for the worktree's path, written with `<user folder>`. Fixed, each sentence claiming what it did: "plays" is "written
  as" (4) and the two kinds of import line are told apart (5) in the gallery's header; the overview's restart rule (7), accepting or
  changing a proposal (10), `statements()` (11), the Days cell's `first_day` and `last_day` (12) and running a column change again
  (13); "a fixed value" in `CHANGES.md` and the glossary (15); the glossary's naming of a converted table (16) and a reference as the
  old name (17). Left: 1 to ticket 28, 6 to ticket 50. For the user, as each would change what is claimed: 2, 3, 8, 9, 14, what is
  left of 7, 10 and 13, and the "Toolbox names used" lines without `project.` calls.
- Coordinator (30): `tools/copilot_files.py` no longer reads 8.x's Workflows, and `tools/workflow_graph.py` is gone. Reader
  stops 2, 3, 8, 9 and 14 fixed: the gallery's Saved table is a `SavedTable`, its page says when to use
  `table.create(execute)` and when `run_execute`, and the overview says what a conversion's name is for, that
  `query=` adds the files of the tables the Hive reads, and what `convert_workbook` does without it.

## Answer

docs/main/workflows.html is the overview of 9's ten actions, each its call, what it starts from and what it leaves; the gallery is in 9's layout; CHANGES.md has its 9.0 section, by what the user does, and where each part of 8.10 went; the glossary retires 8.x's words and gains Source table, Decision line, Table's file, the builder, the workbench and onboarding. tools/workflow_graph.py and docs/workflows.md are gone. [The beginner reader's report](../reports/30-beginner-reader.md); its first stop is ticket 28's and its sixth ticket 50's.
