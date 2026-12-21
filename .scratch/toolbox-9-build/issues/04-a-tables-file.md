# A table's file: Table and SavedTable

Type: task
Status: resolved
Blocked by: 02
Size: L

## Question

`tables/<db>/<t>.py` as B1 says, imported plainly.

## Settled

B1, B8; planning 04; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- A source table's file holds a `Table(...)`; a Saved table's a `SavedTable(...)`, its Decision lines and its logic, as B1 lays out; `SavedTable` takes `write`, `preview` and `create` from its module by name.
- Imported as `from tables.ops.job_events import job_events`; no `exec`; a Worked example's logic copied in byte for byte gives the same Hive.
- ADR 0018 (one file per table, imported) supersedes ADR 0010.
- The old shell untouched beside it; a working module name if needed (renamed in 28).

## Files

- the table objects' new module
- `docs/adr/0018-*`
- `tools/toolbox_registry.py`: the new module's line (what it may import).
- tests (new)

## Comments
- Tests phase: `tests/test_table_files.py` (8 tests) pins the seam "a Project on disk": it writes `tables/ops/job_events.py` and `tables/mart_dev/job_days.py`, imports them plainly and reads back the table, `SavedTable.logic.write/preview/create` (the module's functions by name, read when asked), the Hive, the Worked example `statements/saved_table.py` copied in byte for byte, and ADR 0018's Status line. Working module name `sqlglot_composer/tables_9.py`; note a Table's `__getattr__` gives columns, so `logic` must be a real attribute.
- Implement phase: `sqlglot_composer/tables_9.py` holds `SavedTable(Table)` and its `Logic`, whose `create`, `preview` and `write` properties read the calling file's own names (its globals, taken from the frame that wrote `SavedTable(...)`), by names written out, so no `sys.modules` or dynamic getattr, and refuse when the file has no such function; `tools/toolbox_registry.py` lists it in `PYTHON_FILES` with the shell's imports; ADR 0018 written. Left open and chosen: the frame lookup rather than a module name passed in, so the file reads as B1 lays it out. The two snapshot errors on the new Hive are the whole-suite phase's to write. Ruff's line length fixed in the test fixture.
- Review fixes: `Logic._function` takes only `name` and reads the file's names itself, its `found` hinted `Callable[[], Statement] | None`; SavedTable's docstring says it finds its file as the caller, so write it in the table's own file, not in a helper or subclass; the test's unused first `path` dropped.
- Declined: the three properties stay, written out, so `help(Logic)` and an editor show `create`, `preview` and `write`, not a `__getattr__`; `**arguments: Any` and `file_names: dict[str, Any]` stay, as Table's keyword arguments differ in type and `globals()` is `dict[str, Any]`.
- Declined: `names=globals()` in place of the frame lookup, as B1 lays the file out with no more than Table's arguments; the docstring now says why and where to write it, and `test_a_saved_table_takes_write_preview_and_create_from_its_module` holds the lookup.
- Declined: renaming `tables_9` here, as this ticket's Done when sets a working name and 28 renames it; the module docstring cites this ticket and ADR 0018 for `SavedTable` and `Logic`.
- Declined: glossary words in `CONTEXT.md` are ticket 30's (map: `CONTEXT.md` belongs to 30). ADR 0010's Status line ("superseded by ADR 0018") follows the repo's convention but lies outside this ticket's Files: left to the maintainer. The AttributeError refusal is kept: `logic.write` is an attribute, and a missing one is that error.
- Wording phase: the beginner reader's report is [reports/04-beginner-reader.md](../reports/04-beginner-reader.md), saved with the worktree path as `<user folder>`. Fixed: the module docstring opens on what it gives and says how to import `SavedTable`; the logic-cell comparison dropped; SavedTable's docstring shows a whole table file with its Decision lines and the Hive `write` gives, and says when `write` is looked up; `__init__` names Table's arguments; `Logic`'s first line whole, and that you reach it through `.logic`; the refusal names the file `tables/<db>/<table>.py`, says why, and puts code in backticks; ADR 0018's "one the file names again" spelled out. Left for the user: stops 2/11 (what `WRITE` means, and whether a constant like `DAY` is a Decision line), 6 (the caller rule is broader than the code), 7 (a column named `logic`), 13 (who puts the Project folder on Python's path), 14 (ADR 0010's Status).
- Whole-suite phase: the suite passed at sqlglot's pin and at 30.34.0; `tests/snapshot/known.txt` and `tests/snapshot/known-30.34.0.txt` written again with `SNAPSHOT_WRITE=1`, each two lines for the new Hive.

## Answer

Built `sqlglot_composer/tables_9.py` (the working name; 28 renames it): `SavedTable(Table)` and its `Logic`, whose `write`, `preview` and `create` are the table file's own functions, found by name when asked. A table is `tables/<db>/<t>.py`, imported plainly (`from tables.ops.job_events import job_events`), with no `exec`; a Worked example's logic copied in byte for byte gives the same Hive (`tests/test_table_files.py`). ADR 0018 (one file per table, imported) is written and supersedes ADR 0010; the old shell is untouched beside it; `tools/toolbox_registry.py` lists the new module.

Every Done when line holds. Waiting on the maintainer, outside this ticket's Files: ADR 0010's Status line ("superseded by ADR 0018"), and the beginner reader's stops 2, 6, 7, 13 and 14 listed under Comments.
