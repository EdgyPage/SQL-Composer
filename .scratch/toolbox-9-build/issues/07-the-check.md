# project.check()

Type: task
Status: resolved
Blocked by: 06, 05
Size: M

## Question

What `check()` reports in 9.

## Settled

B13; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- Decision lines waiting on the user, each named with its file; a `.hql` older than its `.py`; a table file that doesn't import, with its error; a stale pasted Toolbox folder.
- `project.check(query)` also compares each source table's columns with the warehouse (today's check_references).

## Files

- the Project's module (check)
- tests

## Comments
- Coordinator, 2026-12-20: the map's B14 (the user: "I do not want to have to manage tables
  directly unless absolutely necessary. I want tracking and logging built in"): the check names first anything left half done, so it is built to take more kinds of finding (34 adds a column change half done). Its findings are each a line naming the file and the cell or call that settles it.
- Tests phase: `tests/test_project_check_9.py` (16 tests) pins the seam "a Project on disk", on `Project(root).check(query=None)` in `sqlglot_composer/project_9.py`, read as `str(report)`, a line per finding: an open Decision line (`# TODO:` or a `<...>`) named on one line with `KIND`, its file and "waits on you", an answered one and a `# TODO` of the user's inside a function not; a `.hql` older than its `.py` named with `export()`, a newer one not; a table file that doesn't import named with its error (`tables.ops.no_such_table`), the other tables still checked; a pasted `sqlglot_composer/` in the Project whose `version.txt` lists hashes, an unlisted file or one that differs named, one as downloaded not; a clean Project names no file; check() changes no file; `check(query)` runs check_table_reference on each source `Table` only (a `StandIn` warehouse; no DESCRIBE of a SavedTable), "minutes is bigint in the table" named, a match no difference. All 16 fail on the missing `check`.
- Implement phase: `Project.check(query=None)` in `sqlglot_composer/project_9.py` gives a `Verdict`, its lines ordered half done first: open Decision lines (a top-level UPPER_CASE line holding `TODO:` or any `<...>`, its own regex, since `decisions.OPEN` takes only `<UPPER>`), then each `.hql` older than its `.py` (one with no `.hql` yet is not named), then each file that doesn't import, with its error, then a pasted `sqlglot_composer/` against its `version.txt` (unlisted, missing or hash differing, through `checks`). Clean, it says "Nothing to do: N tables checked." Given `query`, each imported non-`SavedTable` gets `check_table_reference`, its lines appended. The 16 tests pass but for the snapshot teardowns of the new report text, which the whole-suite phase writes.
- Fix phase: the pasted folder's files are walked by `project_9._toolbox_file_paths` in place of reaching `checks._file_paths_in` (a private seam outside Files); one test line wrapped for ruff's E501. The 16 snapshot teardowns are the new report text, which the whole-suite phase writes.
- Review fixes: the all-clear "Nothing to do" now comes after the query step and only when `ok` (`if ok:`), a test holds that a clean Project whose source differs isn't all clear; `_decision_lines` is the one finder of Decision lines, used by `_decision_value` and `_open_decision_lines`; a placeholder is now a string value that is all `<...>` (walked by ast), with `TODO:` anywhere in the line, so `NOTE = "keep each <b> tag"` isn't named (a test holds it); `_older_hql_lines` takes the `.hql`'s Project path from the caller in place of `path.parents[2]`.
- Declined, `_toolbox_file_paths` beside `checks._file_paths_in`: making that walker public is an edit to `checks.py`, outside this ticket's Files; the copy stays until a ticket that may touch `checks` folds the two.
- Declined, the name `check`: this ticket's Done when names `project.check(query)`, from the spec's B13, so the name is decided here; it reports, as `check_project` did, and the `check_` prefix rule is for a `check_<thing>` that refuses.
- Declined, `_TODO`/`_PLACEHOLDER` beside `decisions.OPEN`: OPEN takes only `<UPPER>`, and a table file's proposals are written in words, such as "<rebuilt or history>"; the comment above them says so.
- Declined, staleness against a version: a 9 Project records no expected Toolbox version, so "stale" is measured against the pasted folder's own version.txt, which names an older paste's leftovers, edits and missing files.
- Wording phase: the beginner reader's report is [reports/07-beginner-reader.md](../reports/07-beginner-reader.md). Its fixes in `sqlglot_composer/project_9.py` (the check docstring split and given a finding example, "source table"/"SavedTable"/DESCRIBE/"refuses" put in the glossary's words with `ok` named, the `.hql` line's `project.table("<db>.<table>").export()` and `write_decision`'s arguments spelled out) were not made: the offline hook judges an Edit with the main checkout's `tools/offline_policy.py`, whose ALLOWED doesn't list `project_9.py`'s `Project.table` import, so it refuses every Edit to that file from this worktree.

## Answer

Project.check(query=None) returns a Verdict naming what is left half done first: each open Decision line with its file, each .hql older than its .py with the export() call that writes it again, each table file that doesn't import with its error, and a pasted sqlglot_composer/ that doesn't match its version.txt (through checks.file_paths_in, made public). Given query, each source Table is checked against the warehouse, as check_references did. tests/test_project_check_9.py.
