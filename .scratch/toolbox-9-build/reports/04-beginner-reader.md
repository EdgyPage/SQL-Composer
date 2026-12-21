Beginner reader report: toolbox-9-build ticket 04 (a table's file: Table and SavedTable)

What I read. The diff from 4a8ae7cb in the worktree `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-04-file`, which covers:
- the new module `sqlglot_composer/tables_9.py`: the module docstring, `SavedTable` and `Logic` with its three properties, and the refusal;
- ADR `docs/adr/0018-a-table-is-one-file-imported.md`;
- the registry comment in `tools/toolbox_registry.py`;
- the fixture file in `tests/test_table_files.py`, which I read only because it is the one complete table file anywhere.

To see the refusal and how `logic` behaves, I ran `SavedTable(...)` in the worktree's interpreter. I edited nothing.

This ticket changes no README, cheat-sheet line, `>>>` example or Worked example. `SavedTable` is not exported from `sqlglot_composer`, so the cheat sheet and the README don't show it yet. The only way in is `from sqlglot_composer.tables_9 import SavedTable`.

## Stops

1. **`sqlglot_composer/tables_9.py:1`**: "A table's file in Toolbox 9 (toolbox-9-build ticket 04; ADR 0018): `tables/<db>/<table>.py`."
   - I expected the first line to say what the module gives me. Instead it gives a ticket and an ADR number, and the module is named `tables_9`.
   - Line 8 ("This module's name is a working one ... ticket 28 renames it") tells me not to rely on the import path. But nothing says what I should import instead, and `from sqlglot_composer import SavedTable` fails.
   - Held me: a reread.

2. **`tables_9.py:4`**: "its Decision lines, then its logic".
   - "Decision lines" is used and never shown: the docstring example at lines 28-32 has none. `CONTEXT.md:167` defines "Decision" but not "Decision line".
   - I found `KIND = ...` and `WRITE = ...` only in the ADR (line 16), and their real values (`KIND = "rebuilt"`, `WRITE = None`) only in the test fixture.
   - I still don't know what `WRITE` means, or what values it may take besides None. I also can't tell whether `DAY = "2026-09-24"` in the fixture is a Decision line or just a constant.
   - Held me: stuck. I looked it up in CONTEXT.md, which counts as a stop.

3. **`tables_9.py:5`**: "as a Table notebook's logic cell holds them today".
   - This explains the new thing by the old thing, and a new user has never seen a logic cell.
   - Held me: a moment.

4. **`tables_9.py:28-32`**, the docstring example:
   `job_days = SavedTable("mart_dev.job_days", columns={...}, ...)` / `def write() -> Statement: return statement(INSERT_OVERWRITE(job_days), ...)`
   - I expected a whole small file I could copy: its imports, `create`, `preview` and `write`, and the Hive it gives.
   - Instead it has `{...}` and `...`, shows no imports (where do `Statement`, `statement`, `INSERT_OVERWRITE` and `SavedTable` come from?), no `create` or `preview`, no `>>>` and no Hive.
   - I had to open the test fixture to see a working file.
   - Held me: stuck until I read the test.

5. **`tables_9.py:34-35`**: "`job_days.logic.write` is then that file's `write`, found by its name each time you ask, so it is the function as the file defines it now."
   - Why would the function change after the import? I worked out that this covers redefining `write` later in the file, or in a notebook, but the line doesn't say when that happens.
   - Held me: a reread.

6. **`tables_9.py:37-40`**: "SavedTable(...) finds that file as the one that calls it ... not inside a helper function or a class of your own".
   - This is unusual: a constructor that looks at who called it. I wasn't sure about one case. If I write a helper *in the same file* and call `SavedTable` from it, the docstring forbids it. But as far as I can tell it would still find the same file's names (`sys._getframe(1).f_globals` at line 48). What actually breaks is a helper in *another* module.
   - So the rule as written is broader than the real one, and I had to read the code to know which is true.
   - Held me: a reread, plus reading the code.

7. **`tables_9.py:48`**: `self.logic = Logic(...)`.
   - Ticket 04's own comment says a Table's attributes give its columns. So I wondered what happens to a column named `logic`.
   - I ran `SavedTable('mart_dev.job_days', columns={'job_id': 'bigint', 'logic': 'string'})`: `t.logic` is the `Logic` object, and the column can't be reached as an attribute.
   - Nothing in the docstring warns about this.
   - Held me: stuck until I ran it.

8. **`tables_9.py:43`**: `def __init__(self, name, columns, **arguments: Any)`.
   - `help(SavedTable.__init__)` shows only `**arguments` and "Initialize self. See help(type(self))". The class docstring says "the same arguments as Table(...)".
   - So to learn `partitioned_by`, `key` and `location` I had to go to `Table`'s docstring.
   - Held me: a moment.

9. **`tables_9.py:52`**: the `Logic` docstring's first line, "A Saved table's logic: the functions its own file defines, `create`, `preview` and".
   - As a cheat-sheet line it stops in the middle of a sentence.
   - I also wasn't sure whether `Logic` is something I ever build myself (it's public, with no underscore) or only something I reach through `.logic`.
   - Held me: a moment.

10. **`tables_9.py:79-82`**, the refusal. Output as it printed:
    - "What happened: mart_dev.job_days's file has no function write."
    - "Why it matters: ... and mart_dev.job_days.logic.write is that function."
    - "Usual fix: Define def write() -> Statement: in mart_dev.job_days's file, or name one of its functions, as write = your_function."

    Problems:
    - `mart_dev.job_days.logic.write` is not code I can type: my variable is `job_days`. The table's name is mixing with the Python name.
    - "Why it matters" restates what happened rather than saying why it matters.
    - "Define def write() -> Statement:" reads as two colons run together.
    - "or name one of its functions, as write = your_function" took a reread before I saw it means aliasing.
    - It never says the file path `tables/mart_dev/job_days.py`, which would be the most useful thing to show.

    Held me: a reread.

11. **ADR 0018 line 16**: "its Decision lines (`KIND = ...`, `WRITE = ...`), the only lines a Project action rewrites".
    - Same gap as stop 2, from the other side. If a Project action rewrites these lines, will it also rewrite anything else I put beside them, such as `DAY` in the fixture?
    - Held me: a reread.

12. **ADR 0018 line 20**: "so a function defined after `SavedTable(...)` is found, and so is one the file names again."
    - "one the file names again" took me a while. I think it means `write = other_function` assigned again later.
    - Held me: a reread.

13. **ADR 0018 line 36**: "A Project's folder is on Python's path where its notebooks and Scheduled runs run".
    - Who puts it there? If I open a notebook or a Python shell somewhere else, `from tables.ops.job_events import job_events` will raise ModuleNotFoundError, and nothing I read tells me what to do.
    - The test does it with `monkeypatch.syspath_prepend`, which the user won't have.
    - Held me: stuck. I couldn't answer it from what I read.

14. **ADR 0018 line 3**: "supersedes ADR 0010".
    - I went to ADR 0010 to see what it said, and it doesn't say it is superseded. The ticket's own comment leaves this to the maintainer.
    - Held me: a moment.

On the Worked example: the ticket's test copies `statements/saved_table.py` in byte for byte and checks the Hive is the same, but no doc a user reads shows a Worked example laid out as a table file. So there was no new Worked example for me to read start to finish for this change.

## The three costliest stops

1. **Stop 4** (`tables_9.py:28-32`): the only example is a fragment with no imports, no `create` or `preview`, and no Hive. I couldn't write a table file without opening the test fixture.
2. **Stop 2, with stop 11** (`tables_9.py:4`, ADR 0018 line 16): "Decision lines" is used and never shown. `KIND`, `WRITE` and their values appear only in a test, and `WRITE` is still unexplained.
3. **Stop 7, with stop 6** (`tables_9.py:48` and lines 37-40): `.logic` quietly hides a column named `logic`. And the "found from the caller" rule is stated more broadly than the code behaves. I only settled both by reading the code and running it.
