Beginner-reader report: ticket 18, Lineage on 9's layout
Worktree: .claude/worktrees/t9-18-lineage (diff against 2a4ad1a1)

## What I read
Ticket 18 changes what a user sees in these places:
- The new package docstring and its three public calls, in `sqlglot_composer/lineage/__init__.py`.
- The `SavedTable.export()` docstring, in `tables_9.py`.
- The text the Lineage difference uses for "when each table was next written" (it now names `admin/log.csv`), in `lineage/lineage_difference.py`.
- The Project lineage page's "table file" label, in `lineage/project_lineage.py`.

The README is unchanged; it still teaches the 8.x `project.*` calls.

To see the printouts I ran the three calls on a scratch Project: the test's job_events, job_days and job_totals files, in my scratchpad, not in the repo. Then I broke job_totals' GROUP BY (`job_idd`), recorded again, and wrote both pages.

One note: I ran `git add -N sqlglot_composer/lineage` once by mistake. `git status` shows the files were already staged (A / RM), so it changed nothing.

## Stops

1. **`sqlglot_composer/lineage/__init__.py:13`**: "Import from the Toolbox's folder, never from here, but for these three calls."
   - I expected a plain "import these three from here, everything else from `sqlglot_composer`".
   - "but for" means "except", and the sentence opens with the rule and ends with the exception, so I had to reverse it in my head.
   - Cost: a reread.

2. **`lineage/__init__.py:8-9`**: "record_lineage_state, which SavedTable.export() and each Project action make".
   - Is this a call I make, or one made for me? The docstring says the Toolbox makes it, yet it is one of "these three calls" I may import.
   - I couldn't tell whether I should ever call it myself.
   - Cost: a moment.

3. **`lineage/__init__.py:27-29`**: "as `recorded_by`, such as "tables/mart_dev/job_days.py export()": the lines the recording gives, as project.record_lineage_state() gave them in 8.8."
   - I had to guess what to pass as `recorded_by`. Is it free text, a call, or a file path plus a call? Does the Toolbox check it?
   - "as ... gave them in 8.8" points to a version I have never seen, so the return value is explained only by reference.
   - Cost: a reread.

4. **`lineage/__init__.py:43-46`**: "as project.export_lineage_difference() wrote them in 8.8, `since` and `tables` the same".
   - The docstring explains neither argument; it defers to an 8.8 method.
   - I had to open `lineage_difference.difference()` to learn that `since` is a time ("2026-11-20") or a commit, and that `tables` names `<db>.<table>`.
   - Cost: stuck. It needs a line each, or an example.

5. **CONTEXT.md:595-602**, looked up because of "Lineage state" and "Project action" in the docstring.
   - The glossary says the state is recorded by "a Table notebook's Hive export". In 9 it is `SavedTable.export()` from a table file.
   - The glossary has no entry for "table file", the word the new docstrings and page use.
   - Cost: a lookup, then a reread.

6. **`lineage/lineage_difference.py:157`** (unchanged, but reached by the new 9 call).
   - Calling `export_lineage_difference(root)` before any recording refuses with: "Usual fix: Record one first: project.record_lineage_state(), in admin/lineage.ipynb, then again once something has changed."
   - In 9 the call is `sqlglot_composer.lineage.record_lineage_state(root, recorded_by)`, and nothing says a 9 Project has `admin/lineage.ipynb`.
   - The fix it gives is the 8.x call, so I would follow it into the wrong API.
   - Cost: stuck.

7. **`lineage/lineage_difference.py:530`**, the printout after recording twice.
   - It printed: "Nothing to compare yet: the recording since the only recording, of 2026-12-20 18:54:28 starts from, of 2026-12-20 18:54:28, is the newest. Record again once something has changed."
   - `found.since` ("since the only recording, of ...") is dropped into a sentence that already says "the recording ... starts from, of ...". The result doesn't parse.
   - I also expected two recordings: the first, then the one where job_totals broke. The page found only one.
   - The text is not new, but the 9 call is what led me there.
   - Cost: a reread, close to stuck.

8. **`lineage/project_lineage.py:621`**, the Project page's ABOUT: "Made by `project.export_project_lineage()`, run by hand. Each box is a table: one with a Table folder, a Saved table with none, or one read but not written here."
   - Built with the new call, the page still says it was made by the 8.x method.
   - The legend lists "Table folder", but every Saved table's box says "What it is: table file".
   - I couldn't match the boxes to the key.
   - Cost: stuck.

9. **`lineage/project_lineage.py:577`**, `READ_ONLY = "read, not written here"`.
   - `ops.job_events` has its own table file (`tables/ops/job_events.py`), yet its box says "read, not written here", while the Saved tables say "table file".
   - I expected "table file" to mean "has a file in tables/". It means "a Saved table with a file".
   - Cost: a reread.

10. **`lineage/project_lineage.py:374` and `:670`**, together with **`lineage_difference.py:892`**.
    - For the same broken job_totals, the project page printed "Passed over, as its logic doesn't load: mart_dev.job_totals: ..." and "Its logic doesn't load, so what its write reads isn't drawn".
    - The difference printed "Not recorded, as the page shows: mart_dev.job_totals."
    - That is two names for one failure. And the file imports fine; its `write()` fails. The new docstrings say "a file that doesn't import, or whose write() is refused", so "logic doesn't load" is a third wording, and 9 has no "logic" I can see.
    - Cost: a reread.

11. **`lineage/project_lineage.py:693`**: "None yet: make one with `project.new_scheduled_run("<name>")`."
    - The printout also says "3 tables and 0 Scheduled runs".
    - The ticket says the 9 page draws no Scheduled runs yet, but the page tells me I have none and points me to an 8.x call.
    - Cost: a moment.

12. **`lineage/project_lineage.py:680`**, which renders "Hive as submitted by its table file".
    - A file doesn't submit anything; `export()` or a run sends it.
    - Cost: a moment.

13. **`lineage/lineage_difference.py:488`** (ABOUT, now formatted): "Each changed Saved table says when it was next written, from admin/log.csv."
    - My 9 Project has no `admin/log.csv`, and nothing in the three docstrings says what writes it. The ticket says B11's writer is a later ticket.
    - I couldn't tell whether I had to make the file.
    - Cost: a moment.

Not a stop: the new `SavedTable.export()` text at `tables_9.py:305-307` ("each read as it is on disk now, whether the notebook has imported it or not") read cleanly. It is clearer than the old "import each file first".

## The three costliest stops
1. **Stop 6**: the refusal at `lineage_difference.py:157` gives the 8.x fix (`project.record_lineage_state()` in `admin/lineage.ipynb`) to someone who arrived through 9's `export_lineage_difference(root)`. Following it leads to the wrong API.
2. **Stop 8**: the Project page's ABOUT (`project_lineage.py:621`) still says it was "Made by `project.export_project_lineage()`" and keys boxes as "Table folder", while every box says "table file". The legend and the drawing disagree.
3. **Stop 4**: `export_lineage_difference`'s docstring (`lineage/__init__.py:43-46`) leaves `since` and `tables` to "the same" as an 8.8 method, so I had to dig into the module to learn what either takes.
