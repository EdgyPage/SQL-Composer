# Beginner reader: ticket 58, the builder runs the Toolbox

**What I read and ran**
- I read the changed parts of CHANGES.md, the README, how-tos 01 and 33, CONTEXT.md and ADR 0019.
- I read the changed docstrings, the `project.check()` and `project.upgrade()` messages, and every message in the page's script.
- I drew 12 small queries over the page's own sample tables, through the tests' node stand-in and the real `answer`, and read the Hive and rows that came back.
- I did not open the page in a real browser. Layout, start-up time and the Copy buttons are not covered, so the ticket's "a beginner draws a query and copies its Hive from the page alone" is only partly checked.
- I read only what the ticket changes, not the whole cheat sheet or a whole Worked example.

Paths are under `.claude/worktrees/t9-58-builder/`.

**What went well.** Filter, then new column, then Join, then Group gave Hive I could follow. The rows matched what I worked out by hand (data 0.2, finance 1.25). The missing-database comment and `<database>` were clear at once.

## Getting the page to show Hive

**1. Where do I get "Python's own files"? Stuck.**
- `sqlglot_composer/builder_page.py:1977`: "The others are Python itself: copy them from a builder_files/ that has them."
- `CHANGES.md:125`: "That folder needs Python's own files too"
- `docs/clean-branch-readme.md:174`: "If Python's own files aren't beside them, the page says so"
- I expected `Project.start()` to give me a working page. It writes only toolbox.js, sqlglot.js and a license, so a new Project shows no Hive and no rows.
- I already have Python, so "Python's own files" confused me. No page says who has a `builder_files/` with them. The tool that adds them, `tools/builder_files.py`, is named only in the ADR and code, and is on dev.

**2. CHANGES promises first, then takes it back. A reread.**
- `CHANGES.md:123`: "The Hive stands beside the drawing, ready to copy and run"
- I read this as true for my Project. Two sentences later it depends on the missing files.

**3. The missing-files message leaves out opening a workbook. A reread.**
- `builder_page.py:1973`: "Without them you can still draw and save."
- The README (line 1040) says the page then can't open a workbook either. The message at the top of the page doesn't.

## Filling in the page

**4. The page already holds two tables. A reread.**
- `worked_examples/how_to/33_convert_an_excel_workbook.py:348`: "Then add each source table, and paste a few of its rows"
- The page opens with sample tables `job_runs` and `jobs`. Neither the how-to nor the page calls them samples, or says to replace them.
- I looked for a way to remove one and found none in the script. A table I add starts with `column_a,column_b`, also unexplained.

**5. The name I gave the table was not used. Stuck.**
- `builder_page.py:327`: "The table you save is called" (it holds `result`)
- With only a New column drawn, the table that came back was `job_runs`, my source's name. The file would still save as `result.xlsx`.
- The page doesn't say so. I would convert it and look for a table called `result`.

**6. The total's choices are `List.Sum`, `List.Max` and so on. A reread.**
- `builder_page.py:109`: "The total"
- I expected Sum, Max, Average. The join choices have plain words beside them; these don't.
- There is no count, the first total I wanted, and nothing says how to get one.

**7. A new Group picks a column that can't be added up. Stuck.**
- `builder_page.py:743` starts it as `List.Sum` of the last column, which in the sample is `dt`, a date.
- It gave `SUM(dt) AS total`, NULL on every row, with no warning. I thought I had done something wrong.

**8. What a new Join asks for. A reread.**
- `builder_page.py:855`: "still needs: choose as many columns to match on each side"
- I read "as many as possible". It means the same number on both sides, and at least one.

**9. "still needs: the rows before have no column X". A moment.**
- `builder_page.py:831`. "Still needs" is followed by a fault, not something to do. "what comes before it put right first" (line 1447) reads oddly the same way.

## Reading the answer

**10. A wrong value with no `?`. Stuck.**
- `TEXT([@dt],"yyyy-mm")` showed `2026-09strict` in every row.
- The page's help says a value it can't work out is `?`. The Hive, `DATE_FORMAT(dt, 'yyyy-MM')`, looked right, so I didn't know which to believe. The ticket already lists this for ticket 60. A beginner would meet it with the first month column they make.

**11. A refusal with three colons. A reread.**
- "The Toolbox can't convert the column x of job_runs: NULL in its place: MEDIAN has no Hive here"
- I had to split it myself: which column, what happened to it, why. "NULL in its place" comes before the reason. It also doesn't say what to do next.
- A mistyped column reads the same way: "it reads [durration], which job_runs doesn't have". That is my typo, not something the Toolbox can't convert.

**12. "it can't run INITCAP". A reread.**
- `builder_answers.py:319`: "? is a value this page can't work out, in x: it can't run INITCAP. Run the Hive to see it."
- I typed `PROPER`. I had to find INITCAP in the Hive to see they are the same thing.

**13. "type the table name typed for job_runs again". A reread.**
- `builder_answers.py:275`. I read it as "type the same name again", but the name is not allowed. The database message, "type another database for job_runs", is clear.
- "no word of Hive's" in the same line also took a second look.

**14. Why the Hive has `result_1`, `r` and a query inside a query. A reread.**
- Filter, New column, Join and Group gave `WITH result_1 AS (SELECT ... FROM (SELECT ...) AS r)`.
- I know only simple SELECTs. Nothing on the page says that `result_1` is one of my steps, or which.

## The how-to, README and messages

**15. "as step 3 of the steps above does". A reread.**
- `33_convert_an_excel_workbook.py:361`. This list has its own step 3, just above. I needed to scroll up to "### 3. Convert it".

**16. The workbook's name changes. A moment.**
- The how-to converts `"drawing.xlsx"`. The page saves `result.xlsx`, or whatever I named the table, into the browser's downloads. "Save it in your Project's `admin/` folder" doesn't say I may have to move it.

**17. I type the database twice. A moment.**
- Once on the page, once as `database="ops"` in `convert_workbook`. Nothing says whether the page's one is saved in the workbook, or that the two should match.

**18. What `check()` says of an old builder. A moment.**
- `project.py`, `_builder_lines`: "differs from what the Toolbox and sqlglot installed here give, so the builder may show other Hive than they write"
- I had to work out who "they" are. The fix after it, `project.upgrade()`, is clear.

**19. The docstring's words. A reread.**
- `builder_page.py:12`: "**The page works no rule out.**", and the same phrase in CONTEXT.md.
- I didn't know what a "rule" was until "the Hive, the rows, and what it can't convert" two sentences later.

## The three that cost most

1. **Stop 1, Python's own files.** The page's main new feature is off in every new Project, and the message sends me to a folder I don't have.
2. **Stop 10, `2026-09strict`.** A wrong value shown as if it were right makes me doubt every other row, and breaks the help's promise about `?`.
3. **Stop 5, the table name ignored.** I would convert a table named after my source and not know why. Stop 7, a new Group adding up a date, comes close behind.
