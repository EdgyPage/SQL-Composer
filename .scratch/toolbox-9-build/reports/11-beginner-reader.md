Beginner reader report for ticket 11 (promote), worktree .claude/worktrees/t9-11-promote, diff against 2a4ad1a1

## What I read

- The change is `SavedTable.promote()` in `<user folder>/.claude/worktrees/t9-11-promote/sqlglot_composer/tables_9.py`: its line in the SavedTable class docstring, its own docstring, its refusals and its printout.
- I read the cheat sheet entry first, then the docstrings.
- Then I ran promote() on a scratch Project built from `tests/test_promote_9.py`'s file texts, to see the real printout. I ran three cases: a table with Building blocks and a Scheduled run; a table that reads a dev table not promoted yet; and PROD's location_root left as its placeholder.
- I looked up CONTEXT.md (Promotion, Database settings, Building block) and the README's promote step. Each lookup is counted as a stop.

What printed for the first case:
```
Wrote tables/mart_prod/job_minutes.py.
Wrote building_blocks/prod/minutes_per_job.py.
Wrote building_blocks/prod/the_day.py.
scheduled_runs/weekly_team/weekly_team.ipynb still writes mart_dev.job_minutes: change its line
    from tables.mart_dev.job_minutes import job_minutes
to
    from tables.mart_prod.job_minutes import job_minutes
Lineage state: the first recording, 11 columns of 3 tables, in admin/lineage/lineage_state.csv.
```
This printout is clear. The Scheduled run lines are the best part of the change.

## Stops

1. **tables_9.py:10 (module docstring, the cheat sheet's view of the module)**
   - Quote: "A Saved table adds the methods on its logic: `hive()`, `preview(query)`, `write(execute)`, `lineage()` and `export()`."
   - Expected: promote() in this list, since the class docstring lists it.
   - What happened: I went back to check whether promote is a method on the logic or something else. It is a method like export(); this line just wasn't updated.
   - Cost: a moment.

2. **tables_9.py:345 (promote's first line, which the cheat sheet shows)**
   - Quote: "Copy the table's file from your Dev Database's folder to your Prod Database's, as"
   - Expected: one sentence that fits on one line.
   - What happened: cut at the line end, it stops at "as" and doesn't say where the copy goes. The full sentence runs over three lines and also packs in "record the Project's Lineage state and print what it did". I had to read on to know what promote does.
   - Cost: a moment.

3. **tables_9.py:206-208 (class docstring bullet)**
   - Quote: "copies tables/mart_dev/job_days.py to tables/mart_prod/job_days.py, your Prod Database in place of your Dev one, and says which Scheduled run's import line to change."
   - What confused me: "your Prod Database in place of your Dev one" has no verb. Is the Database replaced, or the name inside the file? "which Scheduled run's import line" reads as if there is exactly one.
   - Cost: a reread.

4. **tables_9.py:351-352**
   - Quote: "so it writes mart_prod.job_days and reads the prod copy of each dev table it reads, which you promote first."
   - What confused me: three "it"s and two "reads". "which you promote first" can be read as a description ("which you have promoted") or as an order ("promote those first"). It is the order, and it matters. When I promoted job_totals before job_days, promote() still wrote the file, then printed "Lineage state not recorded: ModuleNotFoundError: No module named 'tables.mart_prod.job_days'. Promote the table again once it is fixed."
   - Why that cost time: the message doesn't say what "it" is or what to fix. I had to work out myself that it meant "promote mart_dev.job_days first, then this one again".
   - CONTEXT.md's Promotion entry ("A table is promoted ... with each dev table it reads") made it worse: it says the tables read are carried with it, and this promote() doesn't do that.
   - Cost: stuck until I ran it.

5. **tables_9.py:352-353**
   - Quote: "A location= outside DEV's location_root is placed under PROD's, as <location_root>/mart_prod.db/job_days."
   - Questions: why would a dev table's location be outside DEV's root? And does `<location_root>` mean DEV's or PROD's? (PROD's, judging by "mart_prod.db".)
   - Then I asked what happens if I haven't filled PROD's location_root. The docstring is silent and there is no refusal. Running it wrote `location="<PROD_LOCATION_ROOT>/mart_prod.db/job_days"` into the prod file, and the printout didn't mention it.
   - The README's step 6 says an unfilled location_root makes the location a Decision. CONTEXT.md's Database settings say "a value missing from one of them is refused." So I had three different answers.
   - Cost: stuck; I worked it out only by running it.

6. **tables_9.py:354-356**
   - Quote: "Each Building block the file imports, and each one that block imports, gets a prod copy in building_blocks/prod/, which the prod copies import in its place."
   - What confused me: "its place" has no clear "it" (the dev block's place?). "the prod copies" is plural while the sentence is about one table. I looked up Building block in CONTEXT.md to be sure it means a file in building_blocks/.
   - Cost: a reread plus a lookup.

7. **tables_9.py:356**
   - Quote: "and a prod copy promoted before is written again."
   - What stopped me: does that mean overwritten without asking? Would a fix I made by hand in prod be lost? CONTEXT.md's Promotion ("a change is made in dev ... never in the prod copy") answered it.
   - The README says the opposite about location: "If a prod copy was promoted before, it keeps that location." Here the location comes from dev again.
   - Cost: a reread plus a lookup.

8. **The two promotes: tables_9.py:344 against docs/clean-branch-readme.md:956-970**
   - The README teaches `project.promote([...])`, run from the promote Workflow's notebook. It takes many tables, `rename=`, warnings, keeps the earlier location, and makes Decisions.
   - The new `job_days.promote()` takes one table, no options, and acts differently on the location.
   - I couldn't tell which one to use, or whether one replaces the other. The module docstring says these names are "working ones", but nothing at promote says it is the 9 replacement for project.promote.
   - Cost: stuck.

9. **tables_9.py:419-430 (the refusals)**
   - "mart_other.job_copy is not in your Dev Database, mart_dev, so promote() can't copy it." is clear.
   - The second refusal, "admin/databases.py's PROD gives the Database <PROD_DATABASE>.", says what but not what's wrong. I had to read the "why" line to see that the problem is an unfilled name (or the same name as dev).
   - Cost: a moment.

10. **The printout's last line**
    - Quote: "Lineage state: the first recording, 11 columns of 3 tables"
    - What stopped me: I promoted one table, so why 3 tables? They are ops.job_events, the dev table and the prod copy.
    - Cost: a moment.

## The three costliest stops

1. **Stop 5**: an unfilled PROD location_root is written into the prod file as `<PROD_LOCATION_ROOT>/...` with no refusal and no printed word. This disagrees with the README (it should be a Decision) and with CONTEXT.md (it should be refused).
2. **Stop 4**: "which you promote first" is ambiguous. Doing it in the wrong order writes a prod file that can't be imported. The only sign is "Lineage state not recorded: ModuleNotFoundError ... once it is fixed", which doesn't name the table to promote first.
3. **Stop 8**: two promotes, `project.promote([...])` in the README and `job_days.promote()` here. They behave differently on location, on carrying the tables read, and on earlier prod copies, and nothing tells the reader which one to use.

Files: `<user folder>/.claude/worktrees/t9-11-promote/sqlglot_composer/tables_9.py`, `<user folder>/.claude/worktrees/t9-11-promote/docs/clean-branch-readme.md`, `<user folder>/.claude/worktrees/t9-11-promote/CONTEXT.md`. Scratch runs: `<scratchpad>/run_promote.py`, `run_promote2.py` and `run_promote3.py` in that same folder. I edited nothing in the repo.
