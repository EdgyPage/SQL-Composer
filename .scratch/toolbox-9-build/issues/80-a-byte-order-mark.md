# A table file with a byte order mark, read alike everywhere

Type: task
Status: resolved
Blocked by: 73, 78
Size: S

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** Confirmed. An open KIND = None is reported without the mark, and with it check()
says 'Nothing to do: 16 tables checked.' promote() and change_column() stop with a bare
SyntaxError while hive() works. The code already reads past the mark in over a dozen places, and
git log shows reviews adding that one place at a time, so a single reader is due. The claim
about form feeds and U+2028 is too rare to act on.

**The change.** Do it after the imports ticket, which touches the same files. Tests first:
check() on an open Decision, refresh_reference_sheet, promote, change and change_column on a
file with the mark. Then add python_text(path) to project_files.py, which reads as utf-8-sig,
and use it at the seven reads in project.py that parse a table's file, the three in
table_files.py, saved_tables.py:788 and :1117, and column_changes._file_text. An action that
rewrites the file writes it without the mark, which Python doesn't need. A file without one must
come back byte for byte. Move column_changes._replace_text there too, and have
SavedTable.change() write through it, as it writes just after its ALTER has been sent. Don't
change how lines are split or how offsets are worked out.

**The evidence, as run.** Run on job_notes.py with KIND = None  # Decision: ...
Without the mark, check() says 'its Decision line KIND waits on you'. With the mark it says
'Nothing to do: 16 tables checked.'
With the mark, refresh_reference_sheet() leaves the file out (0 rows for it), telling the user
to fill in <...>.
promote(), change(add_columns=...) and change_column(...) each raise 'SyntaxError: invalid
non-printable character U+FEFF (<unknown>, line 1)', while hive() works.
Line counting differs too: _is_open uses text.splitlines(), which also breaks at a form feed,
U+2028 and U+0085. With one of those in a comment above it, the same open KIND was reported as
'can't be None' instead of as waiting on you.

## Seen by the builder of 73, and part of this ticket

- A Building block edited while a column change waits, or while it runs, is used from then on, and the
  days written with the old block are neither written again nor named. Hold the blocks a table reads
  with its files in the waiting change (`pending.json`), so an edit is treated as a table file's is.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/project.py:1157, :1227, :1259, :1321, :1340, :1355, :1391 (read_text utf-8,
  then ast.parse); sqlglot_composer/table_files.py:116, :195, :210;
  sqlglot_composer/project_making.py:185; sqlglot_composer/column_changes.py:241;
  sqlglot_composer/saved_tables.py:788, :1117, :1696; against saved_tables.py:1745,
  lineage/effective_logic.py:559 and onboarding/carried.py:166 (utf-8-sig)

## Comments

- For each phase (coordinator, 2026-12-25): `project_files.python_text` is there since ticket 86, and
  reads a file in its own encoding, a byte order mark too. Of the claims, check which still fail.
  `saved_tables._prod_copy_text` decodes utf-8 alone, so `promote()` of a table with a cp1252 Building
  block stops with a bare UnicodeDecodeError: it reads the file's own encoding, and leaves out its
  encoding comment, as `upgrade_tables.reference_text` does, since the prod copy is written in UTF-8.
- Also part of this ticket, seen by the builder of 78: `project_files.files_importing` and
  `runs_loading` don't read a helper `.py` beside a Scheduled run's notebook, so `remove()` moves away a
  table, or `remove_block()` a block, that such a helper uses, and `promote()` says no run does. They
  read every `.py` in `scheduled_runs/<name>/` too, but a saved output, and name the helper. Its Files
  add `project_files.py` for that. A file that can't be read is passed over, as now.
- **Tests (2026-12-25).** Every claim still holds, run first. The seam is a small Project on disk whose files are saved with a byte order mark (`conftest.add_byte_order_mark`), or in cp1252 with its comment, then what each action says, sends and leaves. 50 fail on the code before, each for the missing behaviour: `test_project_check.py` (an open Decision, a blank, a wrong KIND, a loop, cp1252), `test_project.py` (the Reference sheet, `write_decision()`, a helper for `remove_block()`), `test_change_and_remove.py` (`change()`, the file put in place whole, a helper for `remove()`), `test_promote.py` (a table's file, a Building block, a helper), `test_change_column.py` (the mark, cp1252, a Building block edited while a change waits or runs), `test_convert.py` (an unanswered Script tag) and `test_convert_workbook.py` (a changed workbook Decision). Three pass now and must stay so: `promote()` and `change_column()` keep Windows line ends, and a block no table reads any more can go while a change waits.
  Worse than the ticket says: in a file with the mark, `write_decision()` on the first line writes over the wrong bytes. For the implementation: `python_text` ends every line `\n`, so an action that writes the file back needs its own line ends, and a cp1252 file written in UTF-8 under its encoding comment would garble each accent, so the tests ask only that Python reads the same text. "A saved output" is read as `upgrade_runs.is_saved_output` has it, a notebook papermill saved of a past run: `remove()` refuses for one now, and the test has it pass over.
  Not pinned, as Files leaves it out: `onboarding/adding.py` reads a Template you saved with the mark as it is, so `add_table("mart_dev.write")` isn't refused for the name the Template uses. The new tests' Hive and messages aren't in `tests/snapshot/known.txt`: the whole-suite phase writes it.
- **Implementation (2026-12-25).** `project_files.py` gives `text_to_edit`, a file's text with its own line ends and no mark, `bytes_to_write`, its bytes in the encoding its first lines name, and `replace_file`, `_replace_text` moved. Reads that write nothing back use `python_text`. The waiting change holds each Building block's text in `block_texts` (`pending.json`), prod copies too; one that waits from before has none, so its blocks are first held when it is next previewed. Choices the ticket left open: an edited cp1252 file stays cp1252, byte for byte but for the edit, and goes to UTF-8 without its comment only when the edit has a letter cp1252 lacks; a refused `change_column()` puts back the mark too, and a cancelled one leaves it out; a block that is new to a table's file isn't an edit of its own, as the file that imports it was edited; an 8.x or 9 Template with a mark, or in cp1252, gives a UTF-8 block or run (two tests added in `test_project.py`). `upgrade_tables.reference_text` could use `project_files.without_encoding_comment`; it is outside Files, so left. `CHANGES.md` has the ticket's lines.
- **Review fixes (2026-12-25).** `Progress.read_blocks` is `take_block_edits`, its check of an edited block says `block in texts and texts[block] != before`, and the `CHANGES.md` entry on an edited Building block is reworded.
  Three findings hold, each run and seen, and are left for the maintainer, as their files are outside Files:
  - `upgrade_tables.reference_text` does `without_encoding_comment`'s job its own way. `return project_files.without_encoding_comment(project_files.python_text(path))` gave the same text on nine files tried (a mark, cp1252, latin-1 on line 2, ascii, one Python can't read), and `_NAMES_AN_ENCODING` then goes.
  - `onboarding/workbook.py:123`: with the mark, `convert_workbook()` doesn't name a table left from an earlier "tables" answer; one in cp1252 stops it with a bare UnicodeDecodeError. `python_text(path)` there reads both.
  - `onboarding/adding.py:112`: a `saved_table.py` Template with the mark isn't refused for `mart_dev.write`, whose file is then made, mark and all; one in cp1252 stops `add_table()` with a bare UnicodeDecodeError. It needs what `project_making._project_template` does.
  Seen beside them: `onboarding/carried.py:161` reads past the mark, but a table's file in cp1252 stops a conversion that replaces it the same way.

## Answer

A table's file, a Building block, or a Template of yours for a Building block or a Scheduled run, saved with
a byte order mark or in an encoding its first lines name, is now read alike by `check()`,
`refresh_reference_sheet()`, `write_decision()`, `change()`, `promote()` and `change_column()`. What only
reads uses `project_files.python_text`. What writes the file back uses `text_to_edit` and `bytes_to_write`,
which keep its line ends and its encoding and leave out the mark. `_replace_text` moved there as
`replace_file`, and `SavedTable.change()` writes through it. `promote()` writes each prod copy in UTF-8,
without the encoding comment.

A column change holds the text of each Building block its tables read in `pending.json`. A block edited while
the change waits is shown, and the days written with the old one are written again, in each table that reads
it and each that reads one of those. One edited while the change runs stops it before the next write. A
change that waits from before this ticket holds no block until it is next previewed.

`remove()`, `remove_block()` and `promote()` read each `.py` beside a Scheduled run's notebook and name it,
and pass over the notebooks papermill saved of past runs.

Done when:

- **Each fault has a test that failed first and passes now:** holds, in `tests/test_project_check.py`,
  `test_project.py`, `test_change_and_remove.py`, `test_promote.py`, `test_change_column.py`,
  `test_convert.py` and `test_convert_workbook.py`. In those seven files, on sqlglot 30.23.0, no test's own
  checks fail; 58 end in the snapshot's "doesn't know".
- **Every table file, notebook and Scheduled run works as before; no public name changes:** waits on the
  whole suite, which runs once, after this wave is merged. `public.py` is unchanged.
- **`CHANGES.md` says what a user would notice:** holds.

Waiting, beside that:

- The whole-suite run writes `tests/snapshot/known.txt`. Of the 58, some are this ticket's new texts; others
  are in tests it didn't add, such as `remove()`'s refusal, reworded by ticket 78.
- The newest sqlglot, 30.34.0, hasn't run these tests.
- The Comments record no beginner reader's run on the changed refusals: a column change now names a Building
  block that changed, and `remove()`, `remove_block()` and `promote()` a helper beside a run.

Left undone, as their files are outside Files, each under Review fixes above: `upgrade_tables.reference_text`
could be one call; and `onboarding/workbook.py`, `onboarding/adding.py` and `onboarding/carried.py` still
read a file as UTF-8 alone, so one in cp1252 stops them with a bare UnicodeDecodeError, and the first two
misread one with the mark.
