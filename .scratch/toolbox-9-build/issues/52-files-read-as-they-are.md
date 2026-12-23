# Files read as they are, everywhere

Type: task
Status: open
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
