# 8.11: the Upgrade step and the raise

Type: task
Status: resolved
Blocked by: 01, 02, 03, 04, 05, 06, 07, 08, 09
Size: S

## Question

The version the user named ("This is 8.11", 2026-12-03) and the Upgrade step every raise
ships. Never raised without the user's OK in chat when this ticket starts.

## Done when

- **`upgrades.to_8_11`, in `STEPS`** (the map's Q30): `admin/remove.ipynb`, the
  change_a_saved_table notebook and check_project.ipynb's text written again, each cell the
  user wrote kept; the Lineage state recorded as the Upgrade's; nothing sent; nothing under
  `scheduled_runs/<name>/` moved, renamed or taken out. No `# UPGRADE` mark expected.
- The Example projects frozen at 8.10 in `tests/upgrade_from/8.10/`, without their Lineage
  pages; `tests/test_upgrades.py` passes.
- `sqlglot_composer/version.txt` reads 8.11; how-to 28 upgrades to 8.11; the generated files
  written again at 8.11.

## The user's OK

The user, in chat on 2026-12-03, asked when to raise to 8.11: "Now." Relayed by the session
that built tickets 01 to 09, which started this one.

## Answer

Built 2026-12-03, on branch `claude/t10-raise-e04485` from dev at 7fb23112, with tickets 01
to 09 merged.

- **`upgrades.to_8_11`, in `STEPS`**:
  - `admin/remove.ipynb`'s text cell is 8.11's, and each list's comment in its names cell
    still as 8.6 to 8.10 wrote it (`REMOVE_COMMENTS_8_10`: TABLES, REFERENCES, CONVERSIONS)
    is 8.11's; the lists you gave, a comment you changed and every other cell are kept.
  - Every Workflow notebook is written again (`_write_workflow_notebooks_again`), each name,
    step cell you wrote in and answered decisions cell kept, the checklist saying so after
    each path. Not only change_a_saved_table's: tickets 03 and 05 changed every decisions
    cell's comment too, and the Example projects carry it. change_a_saved_table's step 1 was
    renamed ("Write the Admin statement for the change" to "Write the change"), so a cell
    written under the old name was lost; `STEPS_RENAMED` maps it, and `STEP_CELLS_BEFORE`
    holds that step's cell as 8.2 to 8.10 wrote it, so one left as written takes 8.11's
    (with `unchecked_hive` imported) and one written in is kept whole.
  - `admin/check_project.ipynb`'s text: it was still 8.10's, as ticket 07 taught `check()` new
    lines but left the text, which CHANGES.md (ticket 08) already said the Upgrade writes. It
    now names each unregistered file "with the call that archives it", a Conversion folder no
    batch lists, and a fresh copy, said in one clause. `_write_admin_notebook_text` writes
    the text cell, code cells kept; 8.8's check_references step now calls it too (its
    checklist line unchanged).
  - Each Table reference's comment above its WRITE line still as 8.10 wrote it
    (`WRITE_COMMENT_8_10`) is 8.11's, naming `"newest_version"` (ticket 03); the WRITE line and
    every other line are kept, a comment you changed is left. An open batch's record and a
    prod copy's follow each file still as convert or promote wrote it, as 8.10's step does.
  - A finished batch's `fresh/` (ticket 07's note for this ticket) is archived into the
    Upgrade's folder in `admin/removed/`, as finishing a batch does since 8.11; an open
    batch's stays, which `check()` names.
  - The Lineage state is recorded as the Upgrade's. No `# UPGRADE` mark; nothing sent;
    nothing under `scheduled_runs/` touched (`_archive_finished_fresh_copies` globs only
    `finished/*/fresh`).
  - Not done: ticket 06's "may" fill in `references_added` for batches converted before 8.11.
    Which Table references convert added can't be told from the files afterwards, and a wrong
    guess would have `remove_conversion` archive a reference of yours; CHANGES.md already
    says to archive one by hand with `project.remove_reference`.
- **Tests** (`tests/test_upgrades.py`, 8.11's section): remove's text and comments with names
  and a comment of yours kept; change_a_saved_table with a step 1 you wrote kept and a decisions
  comment written; check_project's text with your code cells kept; the WRITE comment written
  and one you changed left; a finished batch's fresh copies archived and an open one's left;
  the Lineage state recorded and a prod copy's record following. `AWAITING_ITS_STEP` is empty;
  `LEFT_AS_IT_WAS["8.11"]` leaves `finished/` out of the comparison, as 8.10's entry does (a
  finished batch's record keeps the hashes it had when it finished).
- **The freeze**: `tests/upgrade_from/8.10/` from dev 56e83658, the commit main's 8.10 export
  came from, without the Lineage pages (each `lineage/*.html` and `*.md`; `lineage_state.csv`
  kept, as 8.9's freeze has it).
- **The raise**: `version.txt` and `__init__.py`'s doctest read 8.11; `project.upgrade`'s
  docstring, how-to 28 (a sentence on 8.11's step), the README's Update (an 8.10 to 8.11
  bullet), CHANGES.md's "To update from 8.10" (now: every Workflow notebook, the WRITE
  comment, fresh copies, "nothing changed by hand"); the upgrade journeys' `MARKS_NOTHING`
  gains 8.11; usability scenario H2's key (the version it checks) built again. The Example
  projects, the Copilot files, main's pages and both snapshots written again.

### Code review (Sonnet, both axes, against the merge-base 7fb23112)

Standards, no hard breach; judgement calls:
- A conditional expression in `_step_cells_written`: two plain lines. Fixed.
- `old` in `_write_remove_as_8_11`: `comment_8_10`. Fixed.
- `admin_notebook_cells(Path(relative).stem)` assumes the file is named for its key: a comment
  says so. Fixed.
- `_write_write_comment_again`: `_write_comment_above_write_line`. Fixed.
- The step's constants after their first user: `STEP_CELLS_BEFORE`, `STEPS_RENAMED` and
  `FINISHED_FRESH_8_11` moved above it. Fixed.
- `said` as a parameter name: every `Upgrade.rewrite*` method names it so; kept. Answered.
- `_write_remove_as_8_11` repeats `_write_admin_notebook_text`'s shape: it also rewrites a code
  cell, so kept apart, as "Simple over short" allows. Answered.
Spec, nothing missing:
- Every Workflow notebook, the WRITE comment, the finished fresh copies and the rehash are
  past Q30's letter: each is what 8.11's tickets changed in the Example projects, which
  `test_the_example_projects_of_each_version_since_8_3_upgrade_straight_into_this_ones` holds
  an upgraded 8.10 Project to (the fresh copies are ticket 07's note). Answered above.
- `STEP_CELLS_BEFORE` and `STEPS_RENAMED` live in code earlier steps share: so an upgrade from
  any version since 8.2 keeps a step 1 you wrote, and takes 8.11's where you didn't; every
  frozen version's straight upgrade passes. Answered.
- `fresh[2]`: `admin_notebook_cells` always gives the text, the path cell, then the names
  cell, as 8.6's step reads it. Answered. remove's checklist line on `admin.drop_table`:
  ticket 06's removers print it; reworded, below.
- `references_added`: above.

### Beginner reader

[reports/10-beginner-reader.md](../reports/10-beginner-reader.md), on the newest Opus. Its
three costliest stops were fixed: "fresh copy" said in a clause wherever it appears; remove's
checklist line now says the remover prints the drop "when it removes a table", "for you to
send then"; the README's "names its new answer" now "an answer it can take; your WRITE line is
kept". The rest of its stops in this ticket's text were fixed as the report's last section
lists. Left, as follow-ups outside the raise: the doubled "Lineage state:" in each step's
checklist since 8.8, and the WRITE comment's "which a VERSION line names" (ticket 03's text).
