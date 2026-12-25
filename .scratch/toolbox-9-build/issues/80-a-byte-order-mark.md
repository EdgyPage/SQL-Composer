# A table file with a byte order mark, read alike everywhere

Type: task
Status: open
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
