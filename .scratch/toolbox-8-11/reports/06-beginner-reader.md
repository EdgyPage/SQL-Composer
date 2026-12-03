# Beginner reader, Toolbox 8.11 ticket 06: a fresh start

Run 2026-12-03 on the newest Opus, over the working tree of `claude/t06-fresh-start-9c5af8`.
It read the docstrings of `project.remove_table`, `remove_reference` and `remove_conversion`,
`example_projects/starter/admin/remove.ipynb`, step 10 and the common mistakes of
`worked_examples/how_to/08_keep_the_project_in_order.py`, and the report lines in
`tests/test_fresh_start.py`. It looked words up in CONTEXT.md twice (Workflow and its names
cell, Conversion and batch). It edited nothing. Line numbers are those of the tree it read.

## Stops

1. `sqlglot_composer/project.py:9983`, `query=query, database="ops")`. The example never
   defines `query`, so the reader couldn't tell where it comes from. `database="ops"` was also
   a guess, because the SQL already names `ops.job_runs`. **Reread.**
2. `project.py:9986`, `Moved tables/mart_dev__spare/ ...`. The reader didn't expect a table
   named `mart_dev.spare`. It had to look up Conversion in CONTEXT.md to learn that a query
   alone becomes a Saved table named for the batch, in the Dev Database. **Stuck, then
   lookup.**
3. `project.py:9997`, "nothing is deleted". The example just above it prints `Removed
   references/mart_dev.py` and `Removed references/ops.py`. Only `remove_reference`'s
   docstring says that a Database module is the one file that does get deleted. The
   notebook's markdown says "Nothing is deleted" too. **Reread, and a cross-read.**
4. `remove.ipynb` cell 2, `CONVERSIONS = []  # batches to archive`, and `project.py:9970`,
   "Remove a batch you gave up". The function is `remove_conversion`, the comment says
   batches, and the glossary defines Conversion as an action, not a thing. The reader had to
   look up both words to learn that you pass the batch's name. **Lookup.**
5. `project.py:1083`, "taken out of each Workflow notebook's names cell and decisions cell",
   and the report line "if one is open in Jupyter, reload it before you save it, or saving
   puts the name back". The reader didn't know what a names cell is, or why saving would undo
   the removal. Looking up Workflow explained the cells. The reader worked out for itself why
   saving puts the name back: the open copy is stale. **Lookup.**
6. `project.py:1076`, "The Table reference stays, named, while another table's logic ...
   reads it". "stays, named" is unclear: it could mean the reference is renamed, or that the
   report names what reads it. The test's `Kept references/...: ... reads mart.daily_runs`
   line settled it. **Reread.**
7. `project.py:1081-1082`, "never one for a table in your Prod Database". No reason is given;
   the reader guessed it is for safety. **A moment.**
8. The drop line, "send this Hive where you run Hive, such as Hue or Beeline", read against
   how-to 08:392-393, "which you send with `run_execute(..., execute)`". These are two ways to
   send the same DROP, and nothing says which to use or why. Step 10 never says that
   `remove_table` prints a DROP. Step 11 talks about dropping without tying it to the
   remover's report. **Reread.**
9. `08_...py:359`, "found mart.daily_job_runs holds its numbers already". The reader looked for
   `mart.daily_job_runs` in the Project the page builds; it is only part of the story.
   **A moment.**
10. Line 436 of the same page prints `Removed references/mart.py`, but step 10 (372-373) does
    not. The reader had to work out that step 10 left `mart.alerts_per_severity` in place,
    which is why `mart.py` stayed. **Reread.**
11. `remove.ipynb` cell 2, `REFERENCES = []  # Table references to archive, by their tables'
    names`. It is the only list with no "such as [...]" example, and since TABLES already
    takes the reference with it, it is unclear when you'd need it. **A moment.**
12. The test line (`test_fresh_start.py:194-196`) "Kept tables/x/ and references/x.py: ...
    reads mart_dev.spare. Remove it with project.remove_table(...)". "it" refers to two things
    here. The conversion docstring's "and so is what it reads" (9999) also made the reader
    wonder whether `ops__job_runs.py` is reported as kept. **Reread.**
13. The report line "... which convert added for spare to read" was clear once the reader had
    read the docstring. **A moment.**

## The three costliest

1. Stop 2, the batch-named Dev table: one clause in the docstring would fix it.
2. Stop 1, the undefined `query` and the unexplained `database="ops"`: the only example can't
   be copied as written.
3. Stops 3 and 4 together: "nothing is deleted" conflicts with the "Removed references/....py"
   lines, and the Conversion and batch naming sent the reader to the glossary twice.

## What ticket 06 changed for it

See the ticket's Answer, "Beginner reader".
