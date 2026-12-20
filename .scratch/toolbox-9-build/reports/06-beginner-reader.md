Beginner reader report, toolbox-9-build ticket 06 (the Project). I read the diff against 6615039 in the worktree `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-06-project`.

Scope: the change adds one public module, `sqlglot_composer/project_9.py`, plus its tests and a registry line. A beginner sees four things: the module docstring, the docstrings of `Project`, `.tables`, `.table`, `.dev`, `.prod`, `.write_decision` and `table_file_path`, the refusals, and the module's README/cheat-sheet line. The change has no `>>>` example, writes no Hive and touches no Worked example, so steps 2 (the Hive part) and 3 do not apply. I ran each refusal against a throwaway Project in a temp folder (since deleted) to see exactly what it prints. I changed no file.

## Stops

1. `sqlglot_composer/project_9.py:10-11`: "Its name is a working one, beside the old shell, and toolbox-9-build ticket 28 renames it (ADR 0018)."
   - Expected: how to import or use it.
   - Confused: "the old shell", "toolbox-9-build ticket 28" and "ADR 0018" are maintainer words. A user doesn't know what a shell is here, or whether to use `project_9` or `project`.
   - Held me: a reread.

2. `sqlglot_composer/project_9.py:4-7`: "A Decision line is one of the named `UPPER_CASE = ...` lines at the top level of a table's file ... A name in UPPER_CASE inside one of your functions is yours, not a Decision line."
   - Expected: a fixed list of Decision names (KIND, WRITE, ...).
   - Confused: the text reads as if *every* top-level UPPER_CASE line is a Decision line, so a constant such as `DAY = 7` or `MY_OWN = {...}` would count too. That is ticket 04's stop 2 again, only half answered. CONTEXT.md's **Decision** (line 167) lists things the user decides (location, Key, Rebuilt or History...), not line names, so looking it up didn't settle which names count.
   - Held me: stuck.

3. `sqlglot_composer/project_9.py:83-86`, the refusal as printed: "tables/mart_dev/job_days.py has no Decision line DAY. ... Usual fix: Add the line DAY = None below the table, then run it again."
   - Expected: `DAY` refused as "not a Decision" if it's just my constant.
   - Confused: the fix invites me to add `DAY = None`, which confirms that any UPPER_CASE name becomes a Decision line once I add it. "Below the table" is also unclear: below the `job_days = SavedTable(...)` assignment, or at the bottom of the file?
   - Held me: a reread.

4. `sqlglot_composer/project_9.py:46-57`: `.table` says it gives "the same object `from tables.mart_dev.job_days import job_days` gives", but when the file exists it raises `NotImplementedError: importing tables/mart_dev/job_days.py waits on an offline policy entry`.
   - Expected: a table object.
   - Confused: the docstring promises an object. The error speaks of an "offline policy entry", which I can't act on. `.tables` (lines 37-44) calls `.table`, so it fails the same way on any Project that has a table. The ticket says 5 of 15 tests fail until the user OKs the `ALLOWED` entry.
   - Held me: stuck. I couldn't use either of the two headline features.

5. `sqlglot_composer/project_9.py:69-72`: `write_decision(self, table: str, name: str, value: object)`.
   - Expected: since `.tables` and `.table` hand me `Table` objects, I'd pass one as `table`.
   - Confused: here `table` is a name string ("mart_dev.job_days"). The same word means an object two methods earlier. I only worked it out from the example in the docstring.
   - Held me: a moment.

6. `sqlglot_composer/project_9.py:80`: `write_decision` on a table whose file doesn't exist.
   - Expected: the same friendly refusal `.table` gives ("The Project has no table ...: there is no tables/...py").
   - Confused: I got a raw `FileNotFoundError` with a full temp path.
   - Held me: a moment.

7. `sqlglot_composer/project_9.py:74-78`, the refusal as printed: "kind is no Decision line's name. ... Usual fix: Change kind in tables/mart_dev/job_days.py yourself."
   - Expected: "Decision lines are in UPPER_CASE: did you mean KIND?"
   - Confused: I typed `kind` meaning KIND. The fix tells me to edit the file by hand rather than pointing out the case. "is no Decision line's name" is also awkward English.
   - Held me: a reread.

8. `sqlglot_composer/project_9.py:59-67`: `.dev`: "The Dev Database's settings, as admin/databases.py's DEV gives them."
   - Expected: a refusal telling me to fill in `admin/databases.py`.
   - Confused: with no `admin/databases.py` (or one without DEV), I got a bare `KeyError: 'DEV'`. `read_database_settings`' own docstring (`workflows.py:216-222`) says a Database it doesn't find "is left out", and also that a value reads "<DEV_DATABASE>" until filled in. `.dev`'s docstring mentions neither, so I didn't know what a "settings" dict holds (database, location_root, run_as?) or what an unfilled one looks like.
   - Held me: a reread, and I looked up `read_database_settings`.

9. `sqlglot_composer/project_9.py:96-98`: `table_file_path` is public (no underscore), and its docstring starts with "The file a table named `name` is in".
   - Expected: only `Project` would be public.
   - Confused: it shows up as a cheat-sheet line beside `Project`, and I wondered whether I'm meant to call it. Its one-line docstring is clear. Its refusal ("Write the name as <database>.job_days.") is fine.
   - Held me: a moment.

Read without stopping: the module's first line, `Project`'s docstring, the `.tables` and `.prod` docstrings, `write_decision`'s promise to keep every other byte (I checked: `KIND = "rebuilt"` became `KIND = "history"` and nothing else changed), and the no-file refusal from `.table`.

## The three costliest stops

1. Stop 4: `.table` and `.tables` raise `NotImplementedError` about an "offline policy entry". Both features the docstring sells fail on any real Project until the user OKs the `ALLOWED` entry in `tools/offline_policy.py`.
2. Stop 2, with stop 3: what counts as a Decision line. The docstring and the "add `DAY = None`" fix both suggest any top-level UPPER_CASE constant is one, which leaves ticket 04's reader stop 2 open. Naming the Decision lines (KIND, WRITE, ...), or saying a plain constant is never rewritten, would settle it.
3. Stop 8: `.dev` and `.prod` give a bare `KeyError: 'DEV'` when `admin/databases.py` doesn't set DEV or PROD, and don't say what keys the settings dict holds or that unfilled values read "<DEV_DATABASE>".

Files: `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-06-project/sqlglot_composer/project_9.py`, `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-06-project/sqlglot_composer/workflows.py` (lines 216-222), `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-06-project/CONTEXT.md` (line 167).
