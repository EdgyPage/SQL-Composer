Beginner reader report: ticket 20, the builder page (worktree t9-20-builder, diff against 66150393)

Scope. The diff adds `sqlglot_composer/builder_page.py`, ADR 0019, a test, and one registry line. It does not touch the README template, `__init__`'s public names, the cheat sheet or any Worked example. `builder_page()` is not public; its docstring says so at line 7. So steps 1 and 3 of my reading order had nothing new in them. What a beginner sees is:
- the module's docstrings and comments;
- the page itself: its header, the help list, the controls, the question labels, the "Still needs" problems and the save messages in SCRIPT;
- ADR 0019.

I read all of them, and looked up "builder", "Formula workbook" and "Power Query" in `CONTEXT.md`.

Stops

1. `sqlglot_composer/builder_page.py:1`, "The builder (Toolbox 9, ...)", and the page's `<h1>The builder</h1>` (line 163).
   - Expected: "builder" to be a glossary word for this page.
   - What confused me: `CONTEXT.md:347` lists "builder" under _Avoid_ for **Clause function** ("_Avoid_: builder, chain, method"). The glossary tells me not to use the word this page is named after. I had to decide whether "the builder" means the Clause functions or a new thing.
   - Cost: reread, plus a lookup.

2. `builder_page.py:12`, "an M step of a Power Query or a formula column's formula", and line 31, `QUERY = "query"  # an M step of a Power Query`.
   - Expected: a definition of "M" or "M step".
   - What confused me: neither "M" nor "Power Query" has a glossary entry. Power Query only appears inside the Formula workbook entry (CONTEXT.md:750). I guessed that M is Power Query's formula language from the templates (`Table.SelectRows(...)`).
   - Cost: a moment, plus a lookup.

3. `builder_page.py:43`, `VALUE = "value"  # a value typed: a number as it is, or text in quotes`, against line 80, `"this value: a number, or text without quotes"`.
   - Expected: both lines to agree.
   - What confused me: one says text is typed in quotes and the other says without. I worked out that line 43 describes what the template receives, and the page adds the quotes (`slotText`, around line 800). The comment reads as though it describes what I type.
   - Cost: reread.

4. `builder_page.py:73-74`, "Its formula, as you type it in Excel after the =, a column of the same row written [@name]".
   - Expected: the Excel-style placeholder `[@column]`.
   - What confused me: the slot just above, line 72, is literally called `name` ("The new column's name"). So `[@name]` reads as "refer to the new column's own name". I had to work out that `name` stands for any column. `[@duration_mins]` or `[@column]` would not clash.
   - Cost: reread.

5. `builder_page.py:152`, `"aggregates": list(workbook_power_query.LIST_AGGREGATES)`, shown under the label "The total" (line 87).
   - Expected: words like Sum, Max, Min, Average.
   - What confused me: the drop-down shows `List.Sum`, `List.Max`, `List.Min`, `List.Average` and `List.StandardDeviation`. Those are M function names. The join kinds get plain words beside them (`JOIN_KIND_WORDS`, line 104), but the totals don't.
   - Cost: a moment.

6. `builder_page.py:187-188`, "The table you save is called [result]", the legend at line 167 ("output", "the last step, the table you save"), and `workbookPieces`, lines 841-876.
   - Expected: the saved workbook's final Table to be named what I typed ("result").
   - What confused me: a Table is only named `finalName` when the drawing ends in a query step. If the last shape is a New column:
     - after a Pick, the formula goes on a Table named `result_1` (line 868), and no Table is called "result";
     - with only New columns, the formula goes on the pasted table itself (for example `job_runs`).
   The page promises a name that the workbook, and then the Hive's new table, doesn't use. ADR 0019:37-38 hints at `<name>_<n>` but doesn't say that the final name is lost.
   - Cost: stuck. I had to trace the script to see why.

7. `builder_page.py:1491`, "The table you save is called by letters, digits and _, and no pasted table's name."
   - Expected: a sentence saying what to fix.
   - What confused me: "is called by letters" doesn't parse. I took it to mean "the name must be letters, digits and _, and must not be a pasted table's name". The same phrasing is at line 1170 ("A table's name is letters, digits and _, and no other table's.").
   - Cost: reread.

8. `builder_page.py:130-131`, help item "Save the Formula workbook, then convert it with the Toolbox, as any Formula workbook is converted: the Hive is the Toolbox's." The save message at line 1501 is the same ("Convert it with the Toolbox, as any Formula workbook.").
   - Expected: a pointer to which notebook, function or how-to converts the `.xlsx`.
   - What confused me: neither the page, the docstring nor the ADR names one. The README's convert mentions are about someone else's Hive (`project.convert(...)`, `admin/workflows/convert/convert.ipynb`), and I could not tell whether a workbook goes the same way. Nothing on the page links to the Formula workbook path.
   - Cost: stuck.

9. `builder_page.py:7-8`, "each Project holds the page as admin/builder.html"; also ADR 0019:60.
   - Expected: to find `builder.html` in `example_projects/intermediate/admin/`.
   - What confused me: it isn't there, and nothing in the repo writes it yet. Only the ADR's "come in later tickets" hints at that, and the docstring states it as fact.
   - Cost: a moment, plus a lookup.

10. `builder_page.py:185`, "Start from [select]", beside "Add a table".
    - Expected: to understand what "start" is for.
    - What confused me: from the drawing code (line 1202) I worked out that the drawing starts from one pasted table, and the others are used only when a Join or Stack picks them. A pasted table that nothing picks is left out of the workbook. The help list doesn't say so.
    - Cost: a moment.

11. `builder_page.py:128`, help item "A joined or stacked table comes in from below."
    - Expected: to understand this before I had drawn anything.
    - What confused me: it only made sense once I saw the dashed arrow (lines 1216-1219).
    - Cost: a moment.

12. `builder_page.py:1460`, `stack: {other: state.start}`.
    - Expected: a new Stack shape to offer the other sample table.
    - What confused me: a new Stack shape stacks the start table on itself ("with job_runs"). With the sample tables, choosing `jobs` instead gives "jobs's columns aren't those of the rows before, in order" (line 729). The default that works is the one that does nothing useful.
    - Cost: a moment.

13. `builder_page.py:1389-1393`, "The functions the conversion reads: ... TEXT's date letters: yyyy, yy, mmmm, ...".
    - Expected: plainer wording.
    - What confused me: I had to guess that "date letters" means TEXT's format codes. "A value the preview can't work out shows ?; the Hive works it out" also took a moment: will a `?` in the preview still convert?
    - Cost: a moment.

14. `docs/adr/0019-the-builder-saves-a-formula-workbook.md:37-38`, "A New column after a query step closes that Power Query into a Table `<name>_<n>`".
    - Expected: to know what "closes" means here.
    - What confused me: I read it as "ends the query and loads its result into a Table". `<name>` is the save field's name, which the ADR doesn't say. This is what led me to stop 6.
    - Cost: reread.

Most costly three

1. Stop 6, `builder_page.py:187`: "The table you save is called [result]". The saved workbook doesn't use that name when the drawing ends in a New column (`workbookPieces`, lines 841-876). I only found this by tracing the script, and the user would meet it as a Hive table named differently from what they typed.
2. Stop 8, `builder_page.py:130` and 1501: "convert it with the Toolbox, as any Formula workbook is converted". No function, notebook or how-to is named, so a beginner holding the saved `.xlsx` has no next step.
3. Stop 1, `builder_page.py:1` and the `<h1>`: "The builder". `CONTEXT.md:347` lists "builder" as an avoided word for Clause functions, so the glossary contradicts the page's name.

Files: `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-20-builder/sqlglot_composer/builder_page.py`, `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-20-builder/docs/adr/0019-the-builder-saves-a-formula-workbook.md`, `<user folder>/Code and Repos/SQL-Composer/.claude/worktrees/t9-20-builder/CONTEXT.md`.
