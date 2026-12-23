# Beginner reader: ticket 40

All paths are under `<repo>/.claude/worktrees/t9-40-onboard/`.

**What I read.** I read the changed docstrings, refusals, printouts, notebook text and Decision lines, not the whole cheat sheet. The ticket changes no README, `docs/` page or Worked example.

**What I ran.** I made the workbook Decision lines and the `check()` lines in memory from `tests/fixtures/workbook_text/05_pivot_slicer_two_pivots.xlsx`, and wrote no file. I read the refusals and the other printouts in the code. I did not trigger them.

## Creating a table

**1. `sqlglot_composer/tables_9.py:356-357`** - stuck
> `f"Next, check its rows with {file.stem}.preview(query), then save them with {file.stem}.write(execute)."`

- I ran `table.create(execute)` in the workbench, as both notebooks say. The printout tells me to run `slow.preview(query)`.
- The workbench has no name `slow`, only `table`, so pasting it gives a NameError. I had to work out that `slow` meant my `table`.
- `tables_9.py:1117-1118` does the same after a drop: "run job_days.create(execute)".

**2. `sqlglot_composer/project_templates.py:799-801`** (onboarding, Add a table) - stuck
> "Fill in every `<...>` in `tables/mart_dev/totals.py`. To make the table in the warehouse, run `table.create(execute)` in the workbench before its first write."

- `table` in the workbench is `mart_dev.team_days` until I change it. Nothing here says to set `table = project.table("mart_dev.totals")` first. Followed literally, I would create the wrong table, or be told it doesn't exist.
- `from warehouse import execute` isn't mentioned here either. The Compare section does say it.
- Line 780 says to fill in `DEV` "Before converting Hive or a workbook", so for adding a table I would skip it. `create(execute)` then refuses, because `mart_dev` isn't my Dev Database yet.

**3. `sqlglot_composer/project_templates.py:741-744`** (workbench cell) - a reread
> "# To run this, take the # off both lines."

- The cell has four lines starting with `#`, and "both lines" comes on the second of the first two. I had to work out it meant the last two.

**4. `sqlglot_composer/project_templates.py:719-720`** (workbench intro) - a reread
> "For a new table, run the cell that creates it in the warehouse once, before its first write."

- I looked for the cell that does the first write, and there isn't one. The workbench never shows `table.write(execute)`. Only the onboarding notebook's Compare section does.
- The create cell also comes after export, so I couldn't tell when in the sequence to run it.

**5. `sqlglot_composer/tables_9.py:332-343`** (`SavedTable.create`) - a reread
> "send the file's create() through your execute"

- Two things are called create: the method I call and the function in my file. Lines 263-265 explain the same split for `write`, but not for `create`.
- "one that isn't external" is never explained where I'm reading. I know tables, not external tables.
- The docstring shows neither the Hive sent nor what is printed.

**6. `sqlglot_composer/tables_9.py:582-583`** (refusal) - a reread
> "Dropping a table that isn't external deletes its rows with it. create(execute) makes only an external table"

- I took this to mean that dropping an external table keeps its rows. But `job_days.change(execute, drop_table=True)` reports "Dropped ..., with its data" for this very kind of table.
- The fix itself was clear and ready to paste.

**7. `sqlglot_composer/tables_9.py:570-571`** (refusal) - a moment
> "If it isn't, add a Saved table in your Dev Database."

- I expected the call, `onboarding.add_table("mart_dev.<name>")`. "It" took a second look: it means "yours to write".

## The Script tag refusal

**8. `sqlglot_composer/tables_9.py:1274-1281`** - a reread
> "mart_dev.slow can't be sent: tables/mart_dev/slow.py has the line DAY = None, for the Script tag <PARM="DAY"/>."

- "Can't be sent" sounds like sending the table somewhere. I had called `create` or `write`, and the message names neither.
- The reason, "the write would replace the rows the table has with none", is puzzling when I called `create()`, or when the table only adds rows.
- When I have already answered but not restarted, it says the file "was read before its answers", then tells me to "replace each None". There is no None left. Only the restart applies.
- Naming the line `DAY = None` and pointing to its comment worked well.

**9. `sqlglot_composer/onboarding/conversion.py:78-80`** (`convert`) - a moment
> "For a Script tag such as <PARM="PERIOD_END"/>, give the Hive text to put in its place."

- It doesn't say what happens if I don't. `hive()` and `preview()` still work with the tag in them, so the refusal at `write` came as a surprise.

## Workbook Decisions

**10. `sqlglot_composer/project_9.py:898`** (`check()`) - stuck
> `SOURCE_1 = "raw.runs" isn't what the workbook was converted with, "keep". ... run onboarding.convert_workbook(..., sources={"ops.job_runs": "raw.runs"}) and overwrite the .py and the .hql.`

- The call stops and prints an OVERWRITE dictionary for both of the workbook's tables, with `.original.hql` and `.drawing.json` too. "The .py and the .hql" names two of about eight files.
- I couldn't tell whether to keep the rest. Keeping `.original.hql` looks wrong, because a later compare would read the old source.
- It doesn't say "overwrite" means `overwrite=OVERWRITE`. I had to go back to the docstring.

**11. `sqlglot_composer/project_9.py:895-897`** (`check()`, NAME changed) - a reread
> "That writes new files under another table name, so then run project.table("mart_dev.pivot").remove()"

- I expected the call to just run, since the name is new. The workbook's other table, `runs_by_day`, already has files, so the call stops for those. The line doesn't warn me.

**12. `sqlglot_composer/onboarding/workbook.py:48-51`** (docstring) - a reread
> "Editing that line only records your acceptance. To change a proposal, run convert_workbook again. print(project.check()) shows the call for any other value you write on that line."

- The first sentence says editing does nothing. The third tells me to write another value there. It took two readings to see the trick: write the value I want, run `check()`, copy its call.

**13. `sqlglot_composer/onboarding/workbook.py:303, 323, 338-339`** (Decision lines) - a reread
> `PIVOT_FILTER_1 = None  # Decision: Replace None with "keep" to accept this proposal. With this Pivot filter, the slicer on status keeps FAILED and SUCCESS. Editing this line leaves the rows unchanged. In filters=, choose "keep", "fold", "batch" or "tables" and overwrite both .py and .hql. For example, run convert_workbook(...)`

- This is one comment of over 400 characters, so I had to scroll sideways to find the call.
- "fold", "batch" and "tables" aren't explained on the line. I went back to the docstring.
- The call here has no `onboarding.` in front, but `check()` prints it with one. In the onboarding notebook only the second runs.
- The NAME and SOURCE lines say nothing about overwriting, though running their calls stops for it.

**14. `sqlglot_composer/project_9.py:866-868`** (`check()`) - a moment
> `NAME = "job_costs" isn't what the workbook was converted with, "keep".`

- I had left that line as None, so I never converted with "keep". It means the proposed name, `pivot`, which the message doesn't show.
- A misspelled filter choice gets the same advice: `PIVOT_FILTER_1 = "nonsense"` prints a call with "nonsense" in it, which `convert_workbook` then refuses.

**15. `sqlglot_composer/project_9.py:370`** (`check` docstring) - a moment
> "a Decision line about a workbook edited since it was converted"

- I read it as the workbook having been edited. It means the line was.

## Smaller ones

**16. `sqlglot_composer/onboarding/conversion.py:70-71`** - a reread
> "The compare report, slow.compare.md, goes with a replaced .py or .original.hql, and slow.hivevars with a replaced .hql."

- "Goes with" first read as "belongs with". It means "is moved to admin/removed/ too". `slow.hivevars` appears here for the first time, with no word on what it is.

**17. `sqlglot_composer/onboarding/files.py:182`** (the line in `admin/log.csv`) - a moment
> "failed with ... Its files are as they were before."

- I wasn't sure whose files: the table's, or those the call wrote.

## What read easily

- Capitals making no difference, in `project.table`.
- "The new table is empty until you write its rows."
- "If it was there already, it is as it was."
- `check()` giving one call that holds every change to a workbook.

## The three that cost the most

1. **Stop 10**, `sqlglot_composer/project_9.py:898`: "overwrite the .py and the .hql" doesn't match the longer OVERWRITE list the call prints. A wrong "keep" could leave an old `.original.hql` behind.
2. **Stop 2**, `sqlglot_composer/project_templates.py:799-801`: `table.create(execute)` for a new table, without saying to set `table`, import `execute` or fill in `DEV`.
3. **Stop 1**, `sqlglot_composer/tables_9.py:356-357`: the next step printed after `create` uses a name the workbench doesn't have.
