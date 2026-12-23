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
- The raise to 9.0 asked of the user before `sqlglot_composer/version.txt` changes; then it reads 9.0,
  every generated file written again, and `tests/test_upgrades.py` holds the step.
- The code review and the beginner reader run over tickets 28, 49 and 50 as one.

## Files

- `sqlglot_composer/`
- `sqlglot_composer/version.txt`
- `docs/main/`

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
