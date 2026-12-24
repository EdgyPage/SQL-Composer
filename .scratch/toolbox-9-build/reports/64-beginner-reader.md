# Beginner reader: ticket 64, SQL Builder in a notebook

I read the changed docs, docstrings, refusals and notebook text. I also ran `SQLBuilder` through its own controls, using the helper in `tests/builder_notebook.py` with nothing saved. I tried all eight shapes, the latest run of each job, a join, a formula with slips in it, and reading and running with a fake `query`. I did not see it in a real notebook, and I did not press **Save as a table** or **Save the Formula workbook**. What I say about those two comes from the code and the docs.

All paths are under the ticket's worktree, `<user folder>/.../worktrees/t9-64-notebook/`.

19 stops: 3 stuck, 12 rereads, 4 moments.

## The docs

**1. The how-to's numbered steps collapse on the page. Stuck.**
`docs/main/how_to.html:16976-16977`, from `worked_examples/how_to/33_convert_an_excel_workbook.py:355-392`:
> "...press **Undo**, which takes back your last change. 3. Choose a shape at **Shape** to see the rows... 4. Under **The Hive**, tick... 5. To keep the result as a table..."

- I expected steps 1 to 5 as a list, with a bullet for each shape. The page shows only 1 and 2 as a list.
- The four shape bullets run together inside step 2, as "buttons. - **Filter** keeps ... - **Group and total** gives". Steps 3, 4 and 5 sit inside the paragraph "If you forgot a step".
- I could not find how to copy the Hive or save a table until I read the source file. The nested bullets, and the unindented-looking paragraph after them, seem to be what the page writer doesn't handle.

**2. After checking a Copilot workbook, nothing says to save it, or under which name. Stuck.**
`docs/clean-branch-readme.md:1037-1041`:
> "choose one at **Shape** to see its rows, and fix it there. Done when each step does what you meant; then step 3." / "Action: run `onboarding.convert_workbook("drawing.xlsx", database="ops")`, with the workbook's name"

- I fixed a step and went on to step 3. That would convert the old workbook, without my fix: the README never says to press **Save the Formula workbook**.
- The how-to (line 404) does say "and save it", but not under what name. I opened `opened.xlsx`, and **The table you save is called** said `result`, so a save would make `result.xlsx`, a second file.
- If the two names do match, the save is refused, as the file "isn't as SQL Builder saved it here".
- What would help: "Press Save the Formula workbook, and convert the file it names."

**3. `query=query` with no hint where `query` comes from. Reread.**
`example_projects/starter/admin/onboarding.ipynb:121`, and `sqlglot_composer/project_templates.py`:
> "Run `SQLBuilder(query=query)` instead, once the notebook is connected, to read a table's rows and run the result."

- The cell below imports only `SQLBuilder`. I had to look at another cell to find `from warehouse import connect, query` and `connect(...)`. Typed as it stands in a new notebook, it is a NameError.
- The docstring's "Give it your query function" and the how-to's step 1 have the same gap.

**4. "run SQLBuilder() in a notebook cell", with no import. A moment.**
`docs/clean-branch-readme.md:101`, which is also the `Project.start()` printout:
> "To draw a query from a few rows you paste, run SQLBuilder() in a notebook cell."

- The lines around it name a notebook to open. This one doesn't say that `admin/onboarding.ipynb` already has the cell, import and all.

**5. Two answers to "how do I keep it". Reread.**
`worked_examples/how_to/33_convert_an_excel_workbook.py:386-392`:
> "press **Save as a table**. It writes the files step 3 above does ... **Save the Formula workbook** keeps the drawing too ... to convert yourself."

- "Step 3 above" is step 3 of the page's main list ("3. Convert it"), not step 3 of this list, which is about choosing a shape. I went to the wrong one first.
- It doesn't say that **Save as a table** shows only when the notebook is inside a Project. The class docstring does say so.

**6. "its steps as data". Reread.**
`docs/clean-branch-readme.md:187`; also `CONTEXT.md` and how-to 01:
> "`<table>.drawing.json` ...: the Hive you gave, its steps as data, and what the compare found."

- I wondered what this file is for, and whether SQL Builder opens it, since "drawing" is SQL Builder's word too. It doesn't: it opens only `.xlsx`.
- How-to 09 does answer it: "To see them drawn, open the page the table's lineage() writes."

**7. The old name is left in one place. A moment.**
`docs/main/workflows.html:62`:
> "...whose data and formulas are in Excel Tables: your team's, the builder's or Copilot's."

- Everything else on that page says SQL Builder. I looked for a second tool.

## The docstring and its example

**8. The example's output is not what a notebook shows. A moment.**
`sqlglot_composer/sql_builder/controls.py:80-81`:
> `>>> SQLBuilder()` / `<SQL Builder: a notebook shows its controls here>`

- The gallery page labels this "Python shows". I expected either the controls or some Hive. The docstring shows no Hive at all, though its first line promises "copy its Hive". A three-line sample of the Hive you would copy would settle what the tool is for.

## The controls

**9. Two names and two databases for each table. Reread.**
`controls.py:157-169`:
> "The database they are in" / "Its name" / "Its database" / "Its real name"

- I had just named my table in "Its name", so I couldn't tell what its "real" name was. Nothing on the screen, in "How SQL Builder works" or in the how-to explains the last two fields.
- I worked out that they are only for a table whose warehouse name differs from the pasted one, or that lives in another database. The grey placeholder text (the values used if left blank) is the only clue.

**10. The Join's questions read as pieces of one sentence. Reread.**
`sqlglot_composer/sql_builder/steps.py:99-103`:
> "Join the table" / "Where these columns" / "equal its columns, in the same order" / "Keeping" / "Bringing its columns"

- Each piece stands above its own row of checkboxes, so "Where these columns" alone reads as a question with its end missing. "Join the table" and "Keeping" each show twice, once as the words and once as the field's label.
- "In the same order" means the order I tick them in, and the boxes don't show that order. With two keys I could not check my own answer.

**11. Power Query names in the lists. Reread.**
`steps.py:191-207`:
> "LeftOuter: every row before, and the other's where they match" / "List.Sum: the values added up"

- I know "left join" and "sum". The words after the colon rescue it, but `List.StandardDeviation` and `RightAnti` coming first made me think I needed to know another language. The plain words first would read faster.

**12. "Tick each column to give a row for each value of". Reread.**
`steps.py:92-93`:
> "Tick each column to give a row for each value of, or tick none for one row of the whole table"

- I read "value of" twice, looking for the missing word. The wording of Keep is clear: "Tick what makes a group, such as job_id for one group per job".

**13. The Filter's help. Reread.**
`controls.py:48-52`:
> "A group joins the other way: and inside or, or inside and. <> keeps the rows whose column is blank too: to leave those out, add a condition, is not blank."

- "and inside or, or inside and" took three readings. The how-to's "For a and (b or c), choose all, then press Add a group of conditions" says it at once.
- The `<>` line surprised me, but it is worth having.

**14. A new Stack doubles my rows without a word. Reread.**
Pressing **Stack** at the start gives `job_runs` on top of itself:
> "10 rows" ... `FROM <database>.job_runs UNION ALL SELECT ... FROM <database>.job_runs`

- A new Join starts with the other table, `jobs`, and says what it still needs. A new Stack looks finished straight away, and is wrong. I took the 10 rows for a bug until I saw the table chosen.

**15. Good news and refusals look the same. A moment.**
`controls.py:228-233`, where `_say` shows every line as "problem", in bold:
> "Opened opened.xlsx. Choose a shape to change it. Saving builds a new workbook from these steps..."

- "Opened", "Read ops.job_runs" and "Saved" come in the same bold as "couldn't be read". The long "it leaves out formatting, notes and unused sheets" made me check whether opening had failed.

## The messages

**16. A formula slip talks of a workbook I never made. Reread.**
Typing `duration_mins/60` as a New column's formula:
> "The Toolbox can't convert the formula of hours, so hours is NULL: it reads duration_mins, which the workbook doesn't define. Write a column of the same row in brackets, as [@duration_mins]."

- I had pasted rows, not opened a workbook, and I could see `duration_mins` on the screen. The second sentence fixes it. If it came first, I would not have stopped.
- The slip `[@durations]/60` says "There is no column durations in result", and I had no table called result: it is the default name of the table to save. "Did you mean duration_mins?" saved me.

**17. "type the database job_runs is in", but where? A moment... then a reread.**
Pressing **Run the Hive**, and also the comment on top of the Hive:
> "Before you run it, type the database job_runs is in."

- Three fields could take it (stop 9), and as a comment above `FROM <database>.job_runs` it reads as if I should edit the Hive itself. Naming the field, "at The database they are in", would settle it.

## The Hive

**18. A CTE with the same name as the table it reads. Stuck.**
A New column, then a Group and total, on `job_runs`:

    WITH job_runs AS (
      SELECT
        run_id,
        duration_mins / 60 AS hours
      FROM ops.job_runs
    )
    SELECT
      run_id,
      SUM(hours) AS total
    FROM job_runs
    GROUP BY
      run_id

- I read `job_runs` as my table, and could not see where `hours` came from. It looked as if it read itself.
- The help says "A name in it such as result_1 holds the rows up to one of your earlier shapes". With a Join first, the name is `result_1` and is easy to follow. Here it is my own table's name, which that line doesn't cover.

**19. The latest run of each job. Reread.**

    FROM (
      SELECT ...
        ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY dt DESC) AS n
      FROM ops.job_runs
    ) AS r
    WHERE
      n = 1

- `ROW_NUMBER() OVER (PARTITION BY ...)` is past the SQL I know. "How SQL Builder works" explains it: "Its Hive numbers each group's rows, as n, in a query in brackets, then keeps the first."
- That line sits in a closed panel at the top, far from the Hive. I found it only on a second pass.

## What held me up least

- The tie message: "some rows of one group tie on dt ... add another column to order by, such as an ID". I did what it said and it went away.
- "the quotes are read as part of the text. Type FAILED without the quotes."
- "rename Run ID in the first line with only letters, digits and _, such as Run_ID".
- Each "Still needs:" line, which names the shape and what to give it.
- "Type the table to read as database.table, such as ops.job_runs."

## The three that cost the most

1. **Stop 1**, the how-to's steps 3 to 5 lost inside a paragraph on the page. It is the only full walkthrough, and the steps lost are the ones that give you the Hive and the table.
2. **Stop 2**, checking and fixing a Copilot workbook with no step to save it, so the next step converts the unfixed file.
3. **Stop 18**, `WITH job_runs AS (... FROM ops.job_runs)`, where a step's rows take my own table's name.
