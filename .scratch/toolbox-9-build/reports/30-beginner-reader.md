Beginner reader, ticket 30. Paths are under <user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-30-pages.

I read:
- CHANGES.md 9.0
- the text of docs/main/workflows.html (quoted below from its generator, tools/workflows_page.py)
- the changed parts of the gallery, docs/main/examples.html
- the changed glossary entries in CONTEXT.md
- the changed lines of docs/main/how_to.html
- the Worked example worked_examples/statements/saved_table.py, start to finish, with its Hive

I did not render the pages in a browser, so I can't judge the drawing's layout. I did not reread the README, the cheat sheet or every docstring, only what this change touches. The diff changes no docstring in sqlglot_composer/.

Overall: the overview page reads well. Each box gives the call, what I need, what I get and where people trip. The two "In 8.13 / In 9.0" tables are easy to look things up in. The Worked example's Hive never surprised me. Most of my trouble came from pages that disagree with each other.

STOPS

A. The gallery (docs/main/examples.html)

1. examples.html:3734, in the export_hive entry: "Given nothing, in a cell of a Table notebook, it writes the Hive of the table's steps into <db>__<table>.hql"
   Expected: 9.0's layout, as the page's new header describes it. CHANGES.md says Table notebooks are gone and export_hive() is now table.export().
   Confused: the same page still teaches write_table_reference (1668), export_hive (3731), and answering Script tags in "the convert notebook's decisions cell, under "tags"", as DECISIONS = {...} (4208). I couldn't tell which page was out of date.
   Held me: stuck.
   Note: this text comes from docstrings of the old shell, which the ticket says goes in ticket 28. It only needs action here if the page ships before that.

2. worked_examples/tables/mart/runs_to_review.py, shown in the saved_table entry: "runs_to_review = Table("
   Expected: SavedTable(...). The docstring calls it "a Saved table", and CONTEXT.md says a Saved table's file "holds one `SavedTable(...)`" while Table(...) is for a Source table.
   Confused: is Table also right for a table I write? What do I lose by using it?
   Held me: stuck.

3. worked_examples/statements/saved_table.py:10: "send each one with run_execute(step(), execute)"
   Expected: table.create(execute) and table.write(execute), which CHANGES.md and the overview both teach.
   Confused: this looks like a second way to make and write a Saved table, and nothing says when to use which. The docstring's own steps (create, failed_runs, alerted_runs) don't match the preview() and write() I was told a table's file holds.
   Held me: a reread.

4. examples.html:45-47: "A script plays a table's file: in a Project, its lines would go in tables/<database>/<table>.py"
   Expected: a plain statement that each script is written as if it were a table's file.
   Confused: "plays" is an odd word here, and it is repeated in the label over every script: "which plays the top of a table's file in a Project". For saved_table, the script also imports tables/mart/runs_to_review.py, which is itself the table's file. So which of the two is the table's file?
   Held me: a reread.

5. examples.html:49-52: "paste the top of its script, with the whole file that line imports pasted in place of the line ... The ops tables it reads ... name your own in their place."
   Expected: one instruction for import lines.
   Confused: there are two rules for lines that look the same. The mart import is replaced by the file shown. The ops imports are replaced by my own tables, and no file is shown for them. I had to read it twice to sort out which was which.
   Held me: a reread.

6. examples.html:26: "sqlglot Composer 8.13: Example gallery"
   Expected: 9.0.
   Confused: the header describes 9.0's layout under an 8.13 title. The ticket says version.txt stays at 8.13 until ticket 50, so this should mend itself.
   Held me: a moment.

B. The overview (tools/workflows_page.py, which writes docs/main/workflows.html)

7. Line 258: "A table's own calls read its file as you last saved it. Restart the kernel before you use a new column in a cell, or run compare."
   Expected: one rule on restarting.
   Confused: the first sentence says no restart and the second says restart. "or run compare" also reads as an alternative to restarting, until the compare box (line 301) says compare needs the restart. CHANGES.md:110-111 says "Each reads the file as you last saved it, with no restart" and doesn't mention the exception.
   Held me: a reread, across three places.

8. Line 129: onboarding.convert("nightly", files=["daily.hql", "weekly.hql"], query=query)
   Expected: to learn what "nightly" names. In the first call, "slow" becomes tables/mart_dev/slow.py.
   Confused: "Ends with" shows only slow.py. With two files, is there a nightly.py? CONTEXT.md (Conversion) says each table is named for its script or for the table it writes, so "nightly" seems to name none of them.
   Held me: stuck, until I opened the glossary.

9. Line 239: the arrow "a file for each table the Hive reads", from add_table to convert.
   Expected: convert's "Starts from" to list those files.
   Confused: it lists only the Hive and the Dev Database. Must I run add_table on every source table first, or does query=query add the missing ones?
   Held me: a reread.

10. Line 151: "Accept each proposal by typing "keep" on its Decision line, or convert again with the change in the call."
    Expected: to type my own answer on a Decision line, as the page's first part and convert's box say.
    Confused: here a Decision line takes only "keep", and changing it does nothing (line 295). The change needs a keyword, and only filters= is named on the page. The docstring also has rename= and sources=. "keep" also means something else in OVERWRITE, where it leaves a file alone.
    Held me: a reread.

11. Line 209: "Fill in your connection, and name what it is for in `statements()`."
    Expected: to know what to write in statements().
    Confused: "what it is for" could mean a description, a table or a Statement. No example shows one.
    Held me: a reread.

12. Line 211: "Then set `first_day = last_day`, and have your scheduler run it."
    Expected: to have seen first_day and last_day.
    Confused: neither name appears before this, and I had to guess they are variables in the Days cell. Step 2 says to "list" the past days, which sounds like a list, not two ends.
    Held me: a reread.

13. Line 188: "Answer the Decision line it names, then run both calls again: it goes on from there."
    Expected: to know what kind of question it asks.
    Confused: running the first call again sounded like starting over. Which choices only I can make isn't said.
    Held me: a moment.

C. CHANGES.md

14. CHANGES.md:119: onboarding.convert_workbook("drawing.xlsx", database="ops")
    Expected: the same call as the overview, which adds query=query.
    Confused: is query needed? The docstring says it is optional: without it, columns come from the workbook's cells and I check the types. Neither page says so.
    Held me: a reread.

15. CHANGES.md:79: "type the answer on its Decision line, or `project.write_decision(...)` for a fixed one"
    Expected: to know what a "fixed" answer is.
    Confused: fixed as opposed to what? I guessed a plain value, not a run_value(...) function. The glossary's Decision line entry uses "a fixed one" without explaining it either.
    Held me: a moment.

D. CONTEXT.md

16. CONTEXT.md:211: "A script's Final query is named as a query alone is. Each final of a Formula workbook is a query alone"
    Expected: how my converted table gets its name, in one place.
    Confused: naming is spread over four sentences with "a query alone", "Final query" and "final", three terms that look alike. I had to list the cases myself.
    Held me: a reread.

17. CONTEXT.md, Table's file: "A message of the Toolbox may still call the description in it a reference."
    Expected: no old words, since Table reference is retired.
    Confused: a beginner on 9 never met "reference", so the line warns of something unexplained. The public name check_table_reference also still carries it.
    Held me: a moment.

NOT STOPS, BUT NOTICED
- docs/main/how_to.html: the "Toolbox names used" lines no longer list project.check, project.new_scheduled_run and others, though the how-tos still use those calls. Someone searching those lines for project.new_block won't find it.
- CHANGES.md:59-60 and the table's first row (66) say the same thing twice.

THE THREE THAT COST THE MOST
1. Stop 1: the gallery teaches Table notebooks, export_hive and DECISIONS under a header that describes 9.0, so I couldn't tell which to trust. Ticket 28 should remove it.
2. Stop 2: the only Saved table shown in full uses Table(...), while the glossary and change notes say SavedTable(...). Stop 3, run_execute(create()) against table.create(execute), adds to it.
3. Stop 8: "nightly" in the two-file convert call names something the page never shows, and I needed the glossary to work out that it probably isn't a table.
