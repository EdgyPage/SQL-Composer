# Nothing left behind

Type: task
Status: resolved
Blocked by: -
Size: M

## Question

Partial starts left stray files the user deleted by hand. Three Project actions write before
a later refusal, and `project.check()` can't see some of what is left.

## Settled

The map's Q6: a Project action that refuses writes nothing; and `check()` names each stray
file it can't see today, with the call that removes it.

- convert: a table that reads itself gets its Table reference written early
  (`_write_first_reference`, `project.py:4982`), never registered when the table then fails
  (`:4298-4305`): registered with it, or taken back.
- `new_table(queries=...)`: references registered before a later refusal (`:795-806`).
- `write_decisions` with `"keep": False`: files moved before the sources step that can refuse
  (`:6460-6461`).
- `add_references` keeps what it could and raises `SkippedTables`, by design: unchanged.
- `check()`: a Conversion folder no registry row names, a `fresh/` copy, a Table reference no
  row names, each named with its remove call.

## Done when

- **Tests**: each of the three refused partway writes nothing (the Project's files as before,
  byte for byte); `check()` naming each kind of stray, and naming none in the Example projects.

## Answer

Built 2026-12-03, on branch `claude/t07-nothing-left-0f87d8` from dev at 4d50566c, beside
tickets 03, 05 and 06. No version raise: 8.10 stays until ticket 10.

- **A Project action that refuses writes nothing** (Q6). `project_files.FilesBefore` keeps
  every file and folder of a Project's own parts (admin/, references/, building_blocks/,
  tables/, scheduled_runs/, warehouse.py) as bytes, and `put_back()` makes them so again;
  `put_back_if_refused(root)` runs a block and, on any exception, puts the files back and
  raises it again. The registry, the Admin log, the Lineage state, the Reference sheet, the
  Database modules and any `__pycache__` the action wrote are all in those parts.
  - `write_decisions`: its body is `_write_decisions`, run inside it, so `"keep": False`
    moving files and then a "sources" answer's DESCRIBE failing leaves the Project byte for
    byte as before.
  - `new_table(queries=...)`: each name adds the Table references its own query reads, then
    converts, inside it (`_new_table_from_query`), so a refusal after the references were
    added takes them back. The checks of every name's query still run first, before anything
    is made. For a list, a name refused writes nothing of its own, and the names done before
    it stay done, as `_run_for_each_name`'s note has always said; a reference only the refused
    name reads is not written.
  - `project.convert`: its `_convert_batch` runs inside it too, so moving the old fresh/ copies
    (below) is taken back when a later step refuses.
  - Past the ticket's three, `new_run_value`: it adds the table's Table reference, then may
    refuse its column; the same bug, so the same fix (`_new_run_value`).
  - The refusal `_refuse_a_reference_not_added` said "a Table reference added already is
    kept" and named those added. Every caller now takes them back, so it says "Nothing was
    written: a Project action that stops leaves your files as they were."
  - `add_references` is unchanged: it keeps what it could and raises `SkippedTables`.
- **convert's early Table reference** (`_write_first_reference`): before writing it, the
  batch keeps references/, its own folder and admin/removed/ (`_BatchFiles.keep_what_is_there`)
  and its record of what it wrote; a table that then fails has them put back
  (`take_back`, from `_convert_or_take_back`), so it leaves no Table reference that nothing
  registers. Taken back, not registered, as the table isn't made.
- **check() names each stray, with the call that removes it** (Q6):
  - a Table folder, Table reference, Building block or Scheduled run no registry row lists:
    "Not registered, made by hand or left behind. Adopt each with its register call, or
    archive it with its remove call:", each line giving `project.register(...)` and its
    remover (`remove_table`, `remove_reference`, `remove_block`, `remove_scheduled_run`).
    Past the ticket's Table reference, every kind, as each can be left behind and each
    remover archives one no row lists (Q17).
  - a Conversion folder no row lists, in admin/workflows/convert/ or its finished/ (a folder
    holding batch.md or written.json, so a folder of your own scripts there is none), with
    `project.remove_conversion(...)`.
  - a fresh copy, each file in a batch's fresh/, with `project.convert("<batch>", ...)`,
    saying overwrite=True takes each copy, keeping yours in admin/removed/, and that without
    it the copies are moved to admin/removed/ and written again only where yours still
    differs.
- **fresh/ copies: the user's decision**, asked through the coordinating session when no call
  removed one: "(a) Convert archives it". Each convert run first moves the batch's fresh/,
  whole, into admin/removed/<stamp>-<batch>/fresh/ (`_archive_fresh_copies`; -2, -3 and on
  where a run in the same second moved some there already), then writes again only the copies
  still needed; its report and the Admin log say where they went. No new public name.
  `compare_batch` finishing a batch moves its fresh/ the same way first (`_finish_batch`), as
  no convert of a finished batch runs to move them.
- **Tests**: `tests/test_nothing_left_behind.py`: each refused partway writes nothing, byte
  for byte (new_table one name and a list, write_decisions after "keep": False, new_run_value,
  the refusal's words); a self-reading table that fails leaves references/ as before; check()
  naming each kind of stray, and none in either Example project; fresh/ archived on each run,
  in the same second, and on finishing. The older tests pinning check()'s words and "check()
  never names fresh/" (`test_batches`) follow the decision.

For ticket 08: the docs and Copilot files don't yet say that a refused action writes nothing,
nor teach the new check() lines; how-tos 08 and 10 only had check()'s printed output updated.
For ticket 10: a batch finished before 8.11 may still hold a fresh/ that check() doesn't name
(it names only a running batch's); the 8.11 Upgrade step could move it to admin/removed/.

### Code review (Sonnet, both axes, against dev)

Standards, no hard breach; judgement calls:
- `FilesBefore.found`, `kept`: renamed `bytes_by_path`, `removed_folder`. Fixed.
- A 4-tuple in `before_first_reference`: now the NamedTuple `_BeforeFirstReference`. Fixed.
- check()'s fresh-copy text one long sentence, and "the first call ... the second": split
  into two lines, and "its register call ... its remove call". Fixed.
- `except BaseException` in `put_back_if_refused`: a comment says why. Fixed.
- `_refuse_a_query_it_cant_make` refuses and returns: as before this ticket, now called per
  name too; left, its name ("refuse") says the part a reader must know.
- `sorted(x.rglob("*"))` three times: the jobs differ (bytes of every path, files only, a
  whole folder moved); kept apart, as "Simple over short" allows. Answered.
- `_write_decisions`, `_new_run_value` as middle men: each is the body run inside
  `put_back_if_refused`, its docstring says so. Answered.
- `fresh_archived = ""` for none: matches the file's other fields. Answered.
Spec:
- A finished batch's fresh/: finishing now moves it (`_finish_batch`). Fixed; before 8.11,
  left to ticket 10 (above).
- The self-read test wasn't byte for byte: now references/ equals before and admin/removed/
  holds nothing. Fixed.
- Remove calls on every unregistered kind, new_run_value, the refusal's words: past the
  ticket's letter, each under Q6 and Q17 (above). Answered.
- Two runs in one second wrote over archived copies: the -2 suffix. Fixed.
- A plain convert refusing after moving fresh/: convert now runs inside
  `put_back_if_refused`. Fixed.
- take_back restores only references/, the batch folder and admin/removed/: nothing else is
  written before a table fails (`_write_table_reference` writes references/ only); noted.

### Beginner reader (Opus)

[Report](../reports/07-beginner-reader.md). Its three costliest stops, and the rest:
- Stop 2, "Nothing was written" over a list whose names before stay done: the refusal now
  says "it wrote nothing for this table: your files are as they were before it", and its fix
  "for a list of names, the note below gives the call that runs the rest". Fixed.
- Stop 3, the fresh-copy lines: now "Compare each with your own file, at the same path
  without admin/workflows/convert/<batch>/fresh/", then "run the convert notebook's convert
  call again, as the call beside each: with overwrite=True added, each copy replaces your
  file, yours kept in admin/removed/; without it, the copies move to admin/removed/ ...".
  Fixed.
- Stop 1, "left behind" by what: CONTEXT.md's **Registry** and check()'s docstring now say
  "left behind by a Project action stopped partway before 8.11". Fixed; the heading itself
  kept short.
- Stops 5, 6 and 9, three docstring sentences (new_table's "once", convert's order of steps,
  check()'s five clauses): rewritten. Fixed.
- Stop 4, one folder named under two sections: rare (a Conversion folder no row lists that
  also holds fresh copies); left. Stop 7, how-to 08's "the call that mends it" over two
  calls, and stop 8, wrapped lines in the docs: the how-tos' teaching is ticket 08's. Stop
  10, "archive" by a "remove" call: the removers' own docstrings say archive; left for the
  user.

The whole suite passes at sqlglot's pin and at 30.34.0 (a `pip install --target` copy on
`PYTHONPATH`), both snapshots written again with `SNAPSHOT_WRITE=1`.
