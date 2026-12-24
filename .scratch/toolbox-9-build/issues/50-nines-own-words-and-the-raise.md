# 9's own words, and the raise

Type: task
Status: open
Blocked by: 49
Size: M
User-facing: yes

## Question

What messages and docstrings still say of 8.x, and the version.

## Settled

O8 and H10 of the [review](../reports/review-of-waves-7-to-14.md); D3 of the [audit](../reports/audit-of-the-old-shell/checked.md).

## Done when

- Every call a message, docstring, page or notebook names exists in 9: a test reads them all.
- The raise to 9.0, which the user OK'd on 2026-12-23: `sqlglot_composer/version.txt` reads 9.0,
  every generated file written again, and `tests/test_upgrades.py` holds the step.
- The code review and the beginner reader run over tickets 28, 49 and 50 as one.

## Files

- `sqlglot_composer/`, and `sqlglot_composer/version.txt` last
- `tests/`, `tests/snapshot/` apart, and `tests/upgrade_from/` where the raise asks for it
- `tools/`, with what each tool writes: `docs/main/`, `copilot/`, `example_projects/`, `tests/hive_corpus/`
- `worked_examples/`, `docs/clean-branch-readme.md`, `CHANGES.md`, `CONTEXT.md`, `AGENTS.md`, `docs/agents/`, `docs/usability-loop.md`,
  `docs/copilot-eval.md`
- in `CLAUDE.md`, only a sentence on the Toolbox's version or layout that the raise makes untrue

## Comments

- Coordinator, 2026-12-23. **The user has OK'd the raise to 9.0** ("all your picks", 2026-12-23): `version.txt` may change here. It
  is written once, last, when every other Done when line holds; then every generated file again.
- What the earlier tickets left for this one:
  - 28's list under "For ticket 50", in its Comments: the wording in `project_templates.py`, `core/run_values.py`, `python_steps.py` and
    `notebooks.py`. `tests/repo/test_off_the_old_shell.py`'s counts reach nothing.
  - A Project upgraded to 9.0 is told that a newer Toolbox than 8.13 wrote it, until `version.txt` says 9.0: its tests and
    snapshot follow the raise, and so do the Upgrade's step and `tests/upgrade_from/8.13/`, the version before.
  - How-to 28's words on which version you are at, once it is 9.0 (29's stop 20); the gallery's title (30's stop 6); each Copilot file's
    version line; how-tos 16 and 18, whose step 2 says to import "the `project` module".
  - `AGENTS.md`'s part on the build says the raise is ticket 28's: say what is true once this ticket is done.
  - The Upgrade writes `admin/builder.html` again, the old page kept in `admin/removed/`, as it is the Toolbox's own page and
    nobody edits it (B21-10, the coordinator's). A Project at this version whose page differs is left alone.
  - The beginner reader's stops still open in the reports of 40, 43, 44, 45 and 52, where one is a wrong or missing instruction.
- After the code review and the beginner reader, the session runs the Copilot and Excel evaluations' held-out tasks once.
- Coordinator: `main` is never exported here, and nothing is pushed. The Upgrade's step for 9.0 is `to_9`, which is there; `VERSION`'s own
  tests, such as "the version before is frozen", then speak of 8.13. An 8.10 Project that upgrades is at 9.0, and `check()` says nothing
  about versions. The suite needs 9.0 everywhere at once, so make the raise in the implement phase, not after it.
