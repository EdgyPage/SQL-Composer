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
- **Tests phase, 2026-12-23.** The seams are each text the Toolbox shows and each page, read as text, and the Upgrade on the frozen Projects.
  `tests/repo/test_calls_named.py`, through its reader `tests/calls_named.py`: each call, keyword, import and `help(...)` a message, docstring, page
  or notebook names exists in 9; no message or help names a part of 8.x ("Table reference" is allowed, as the README's Terms explain it), or explains
  two versions at once; each admin notebook a message names is one `Project.start()` makes. The Upgrade's own modules may name 8.13's calls;
  `CHANGES.md`'s 9.0 section is held by `tests/test_notes_on_9.py`. `test_off_the_old_shell.py`: its `STILL_TAUGHT` is gone, so nothing teaches
  `project.start()` or "the `project` module". The raise: `test_the_newest_upgrade_step_is_this_versions`,
  `test_the_toolboxs_version_is_the_newest_section_of_the_change_notes`, `test_the_example_projects_are_at_this_version` (passes until the raise).
- For the implementer: `tests/upgrade_from/9.0/` isn't made, as a raise freezes only the version before, 8.13, which is there. Each older Project
  is compared with 8.13's upgraded, and `tests/test_to_9_accepted.py` holds what that is. `test_upgrades.py`'s tests of 8.x steps now run as
  Toolbox 8.13. Tried with `version.txt` at 9.0, then put back: every test of that file passed but the Example projects' version. In the other files that
  name a version or an Upgrade, what failed was generated files to write again, how-to outputs, and the snapshot's new text. `_upgrade_with_9` and four
  tests that set `TOOLBOX_VERSION` to 9.0 "without raising the shipped version" can drop that once it is raised. `warehouse.py`'s docstring
  (`project_making.py`) names `references/`: check that the Upgrade still knows an unchanged `warehouse.py` when its text changes.
- **Implement phase, 2026-12-23.** `version.txt` reads 9.0, and the Example projects, the Copilot files, the example projects, gallery and
  how-to pages were written again by their tools; `workflows.html` and the hive corpus at the pin came out the same (30.34.0's wasn't run).
  Every message and docstring names 9's calls alone. Choices: 8.x's readers that serve the Upgrade stay (`table_logic.load`, `project_logic`),
  reworded; `admin.change_column`'s help sends a Project's user to the table's `change()`; `warehouse.py`'s docstring no longer names
  `references/`, and the Upgrade never compares that file, so an older one is left as it is. Of the beginner readers' open stops I took three
  that gave a missing instruction: promote() says what to do with an open Decision line in the prod copy (44's 3), the way up from before 8.10
  says to restart the kernel (43's 10), and a left-out table says to convert its statement alone (45's 4). The tests phase's tests pass; the
  errors left are the snapshot's new texts. Left: `converting.py`'s `logic()` still writes `from references import` for a query with no
  Saved table, which only tests read. Outside Files: none.
- **Review fixes, 2026-12-23.** Every finding of both reviewers is fixed; none declined. `to_9` writes `admin/builder.html` again when it isn't this
  Toolbox's page, the old one kept in `admin/removed/`; the test that kept a hand-made builder now holds that, and a Project at 9.0 keeps its page.
  `run_values.json` is gone rather than reworded, as B4 says and nothing read it: `record_run_values`, its Warning and what a Statement kept
  for it are deleted, and only the Upgrade still names the file, to archive an 8.x one. `_kept_lines` can only show in a Project still to upgrade, so it
  says to run `project.upgrade()`. `table_logic.load` refuses as `project.upgrade()`. `test_calls_named.py` now also looks for "convert Workflow",
  `run_values.json` and "the registry" in 9's messages and help. The snapshot's new texts are the whole-suite phase's.
- **Wording, 2026-12-23.** The beginner reader: [reports/50-beginner-reader.md](../reports/50-beginner-reader.md), its worktree path written as
  `<user folder>` since git holds no local path. Stops 1 to 3, 5, 6 and 8 to 12 are reworded; the Example projects, the corpus at both sqlglots
  (`admin.change_column`'s printed line), the gallery, how-to and example projects pages were written again by their tools. Stop 4 is half done:
  the page now says "a Saved table with no file of its own", not where such a table comes from. For the user: what stop 4's
  sentence should say of it, and stop 7, whether the prod copy may be used while its Decision lines are open.
- **Suite fixes, 2026-12-23.** `ABOUT` in `project_lineage.py` is wrapped again, its text the same; `set_admin_log`'s first line is under 80
  characters, and the gallery is written again; `test_admin_alters.py` expects `change_column`'s reworded line. Every other failure was the
  snapshot not knowing the ticket's new texts, which the whole-suite phase writes.
- **Fixes after the review of 28, 49 and 50 as one, 2026-12-23.** Two findings weren't real: standards-5 and upgrade-4. Each other one, by its id:
  - standards-1: `change_column` adds its one line itself; `write_column_changed`, what only it used and `unrecorded_lines` are gone.
    standards-2, 3 and 4: the unread parameter of `_page_about`, `*fixed`, `restore_template` and `FileKind.label` are gone.
  - standards-6: `core/describe.py`'s `show_partitions` is the one that writes SHOW PARTITIONS, with a row in `docs/agents/standards.md`; a
    compare quotes the original's table and columns too, so one named `ops.order` compares.
  - spec-1: `as_of` and `TableKind` no longer name a Seed.
  - reader-1: the help of `hivevar` and `script_tag` says to add `hivevar` to the file's import.
  - reader-2: the Reference sheet reads a column's name from its Decision line, or the name proposed, and an answered `COLUMNS` line, which
    failed the same way; with `COLUMNS` still None the table is left out, and the message says to answer it.
  - reader-3: `project.upgrade()` refuses a version before 8.10 with both imports and both runs, as `check()` says them.
  - reader-4: the README's Update names the 8.10 export's commit, read from `git log main`. reader-5: `CHANGES.md` says where 8.13's other
    admin notebooks went, and that `run_logs.ipynb` stays.
  - upgrade-1: the Upgrade writes a carried `= None  # TODO: nothing proposed` as `# Decision:`, so an answer closes it (KIND, WRITE and
    VERSION tried on 8.10); where 8.x proposed a value, `check()` says to delete the TODO comment to accept it. 8.x's Key is a `key=`
    argument, not a Decision line, so `check()` never lists it.
  - upgrade-2: the import's Warning says 8.x's notebooks may fail until the Upgrade; `CHANGES.md` and how-to 28 say to pause the scheduler.
    upgrade-3: how-to 28 says the first export rewrites the `.hql`'s top comment. upgrade-6: the checklist says a Scheduled run's own
    comments are 8.x's, and what 9 does instead.
  - upgrade-5: for CREATE TABLE plus INSERT, a compare pairs the columns only one of the two tables has, in order, so a table whose
    columns you moved still compares by name; compare.md says which it paired.
  - The reader's stop 4: the lineage page says a Saved table with no file of its own is one a Scheduled run or another table's `write()`
    writes. Stop 7: tried on an open KIND, WRITE, column name and tag. The prod copy's `create()` and `write()` are sent as it stands; only an
    unanswered Script tag or `COLUMNS` line stops them, and `promote()` says so.
  - `logic()` no longer writes `from references import`; `ConvertedQuery.databases`, which only it read, is gone. The corpus is the same at the pin.
  - The generated files are written again; the snapshot's new texts are the whole-suite phase's.
  - Four older faults met on the way, fixed 2026-12-23. (1) An INSERT that lists its columns is read as the same INSERT in the table's own order
    with no list, so its Partition is seen and it isn't proposed "rebuilt"; `tests/test_convert_column_lists.py` runs each converted write and
    reads the rows. Two INSERTs that can't be lined up are refused, and so is a list whose name would change what the query sorts by.
    (2) A fixed Partition with an unnamed column converts, its Decision proposing the CREATE TABLE's name; a query kept whole keeps no
    name Decision nothing reads. (3) Where the script doesn't name the original's columns, a compare asks with DESCRIBE and pairs them, or
    says which don't pair. (4) A carried KIND or WRITE line lists its choices, as convert's does.

## Answer

The Toolbox is at 9.0: `sqlglot_composer/version.txt` says so, and the Example projects, the Copilot files, the pages and the hive corpus
are written again to match. Every message, docstring, page and notebook names 9's calls alone, and `tests/repo/test_calls_named.py`, through
`tests/calls_named.py`, reads them for each call, keyword, import and `help(...)`. The Upgrade to 9 writes `admin/builder.html` again when it
isn't this Toolbox's page, the old one kept in `admin/removed/`. `run_values.json`, which nothing read, is gone with what wrote it; the
Upgrade still archives an 8.x one.

The whole suite passed at the pin and at sqlglot 30.34.0, both snapshots written again for the new texts.

Done when, line by line:

- Every call named exists in 9: holds.
- The raise to 9.0: holds; `tests/test_upgrades.py` passes with the step, `to_9`.
- The code review and the beginner reader over 28, 49 and 50 as one: ran on 2026-12-23. Its findings, and what was done for each, are in the
  Comments, with the beginner reader's stops 4 and 7 and `converting.py`'s `logic()`, all settled.

Still waiting: the snapshots written again for the fixes' new texts by a whole-suite run, and the Copilot and Excel evaluations' held-out
tasks, which the session runs once.
