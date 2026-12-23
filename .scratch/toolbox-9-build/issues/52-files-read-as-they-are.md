# Files read as they are, everywhere

Type: task
Status: resolved
Blocked by: 29, 51
Size: M
User-facing: yes

## Question

Ticket 44 has a table's own calls read its file as it is on disk. The rest of 9 still uses it as Python
first imported it, and asks for restarts that change nothing. Found by ticket 29 on running the docs.

## Settled

One rule, the coordinator's, 2026-12-23: whatever 9 does with a table's file, it reads the file and what that
imports as they are on disk. A restart is asked for only after the Toolbox's own files changed, or for a name
the notebook itself imported and calls.

## Done when

- `project.check()` and `check(query)` name an error, a blank or a wrong column saved after the file was
  imported, and stop naming one once it is mended, in the same session. `onboarding.compare` uses the
  Decision lines as saved, also right after `convert` in the same notebook.
- `project.check()` names a `<...>` blank left in a Building block a table imports.
- No printout, refusal or docstring asks for a restart that isn't needed: `convert`'s next step, a
  Script tag's refusal, `check_columns`, and any other. A test reads them all.
- `project.export_project_lineage()` and `project.export_lineage_difference()` are methods of the Project; the
  workbench calls them, and the lines that name them are true.
- The README, how-tos and Copilot sources 01, 09 and 25 say the one rule.

## Files

- `sqlglot_composer/project_9.py`, `tables_9.py`, `onboarding/`, `onboarding_comparison.py`, `project_templates.py`,
  `lineage/`
- `docs/clean-branch-readme.md`, `worked_examples/how_to/`, `tools/copilot_sources/`, and what their tools write
- their tests

## Comments

- Tests phase. The seams: a Project on disk, edited after its tables were imported, through
  `project.check()`, `check(query)` and a Building block's blank (`tests/test_project_check_9.py`),
  `onboarding.compare` (`test_compare_9.py`) and `table.change()` (`test_change_and_remove_9.py`, under
  the one rule); the Project's two lineage methods (`test_lineage_on_9.py`, the workbench's cells in
  `test_admin_9.py`); and every text of the Toolbox and the docs that asks for a restart
  (`test_restarts_asked_for_9.py`, its rule in `restart_words.py`). `test_compare_9.py`'s old
  assertion that a report says "reload the table" now says it doesn't.
- Implementation phase. `project_9.files_read_afresh(root)` is the one way a file is read again, from that
  Project alone; check, `onboarding.compare`, `change()` and the lineage pages build within it. Choices:
  check imports each file with a stand-in for each Run value, so it reads nothing from the warehouse without
  a query; a quoted blank in a Building block counts only when the Template has it, so "<BR>" is the
  user's; after `change()` the notebook's own table has the new columns, so its printout asks for no
  restart. Outside Files, by their tools: `copilot/`, `example_projects/`, `docs/main/how_to.html` and
  `example_projects.html`; by hand, this ticket's line in `CHANGES.md`.
- Review fixes. Every finding fixed but one part: `files_read_afresh` now always takes the Project
  back off Python's path, and check names any bare `<...>` in a Building block, in capitals or not.
  Declined: naming every quoted `<WORD>` in a Building block, as "<BR>" there is the user's own text
  and nothing tells the two apart but the Template's words.
- Wording phase: the beginner reader's report is
  [reports/52-beginner-reader.md](../reports/52-beginner-reader.md), saved with the worktree path as
  `<user folder>`. Fixed: `change()`'s printout speaks of an old name only where a column was renamed (1);
  check_columns says to save the file, then check its Hive (2); how-to 09 step 8 says compare reads the
  saved file before the paragraph on `query_in_dev`, its second `project.table(...)` dropped (3); the
  README's restart list has the typed-in column on its own line (4), and says how to read `report` (5);
  check's docstring shows both blanks bare (6); export_lineage_difference says what the Lineage state is
  and what records it (7); `project.check()` in the README and CHANGES.md (8); "as admin/workbench.ipynb
  does" (9, in part); "Save the file" (10); each .hql older than its .py (12). Left for the user: what
  `change()` says after an add (1), that a column `change()` adds needs no restart, in the README (4),
  the `print` in convert's printout (9), and promote() in `Project.table`'s list (11).
  `docs/main/how_to.html` written again by its tool.
- Fix phase. Outside Files, by its tool: `docs/main/examples.html`, for the reworded docstring. Not this
  ticket's: the Hive corpus golden still holds 8.x's `project.rename_table` example at this branch's
  start (2208720b writes the same corpus as this branch), and `toolbox-9` took it out in bcb7bf94, so
  merge `toolbox-9` rather than write it here. Of the 131 snapshot errors, 82 are texts of tickets 30, 32
  and 51 that `toolbox-9`'s snapshot has (2aaf6dbf); tried in a throwaway copy with its `tests/snapshot/`,
  recorder and corpus, the golden passes and the 49 errors left are new texts of this ticket, for the
  whole-suite phase to write after the merge.

## Answer

Whatever 9 does with a table's file, it reads the file and what that imports as they are on disk: project.check(), check(query), onboarding.compare, change() and the lineage pages as well as the table's own calls. check() names a blank left in an imported Building block. project.export_project_lineage() and project.export_lineage_difference() are methods of the Project. A restart is asked for only after the Toolbox's own files changed, or for a name the notebook imported and calls; a test reads every text for it, and the README, how-tos and Copilot files say the one rule. [The beginner reader's report](../reports/52-beginner-reader.md).
