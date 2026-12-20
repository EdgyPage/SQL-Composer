## Beginner reader: ticket 02, the Loop and the Run log (worktree t813-02-loop)

What I read, in order:
1. The cheat sheet, as main will hold it. I built it with `tools/export_clean.py --preview` into the scratchpad, where the README lands at `.github/README.md`.
2. The new and changed docstrings: `run_log`, `RunLog.day` and `.done`, `project.collate_run_logs`, `new_scheduled_run`, and the `scheduled_runs.py` module docstring.
3. The Scheduled run Template text and `admin/run_logs.ipynb`.
4. One Worked example from start to finish: `example_projects/intermediate/scheduled_runs/weekly_team/weekly_team.ipynb`. I ran a copy of it in the scratchpad against the Example database, and also read its printout on `docs/main/example_projects.html`.

I edited nothing in the repo. The only files written were the preview and the run copy, both in the scratchpad.

### Stops

**1. A failed day prints no reason** (stuck)
- Where: `docs/main/example_projects.html:7460`, which reads `Scheduled run weekly_team, Run day 2026-09-25, failed: RuntimeError`. My own run printed the same, and its `run_log.csv` line was `2026-12-20 03:44:59,2026-12-20,failed,RuntimeError,` with an empty `error` column.
- I expected the reason. The page from before this change (53883c67) showed the full four-part message: "The Example database couldn't run this Hive: it has no table mart.team_days."
- Cause: `sqlglot_composer/scheduled_runs.py:1251`, `lines = str(error).splitlines()`, keeps the first line. Every Toolbox and Example-database refusal comes from `_four_part_message` in `sqlglot_composer/__init__.py:50`, which starts with `"\n  What happened: ..."`, so its first line is always empty.
- `log.day` also swallows the traceback. So for any refusal, the Run log, the printout and `collate_run_logs` all say only the error's type.
- The tests don't catch this: they raise one-line `RuntimeError("The warehouse lost a node.")`.
- The Worked example's only output is a failure the reader can't explain.

**2. Does each Run day really write its own Partitions?** (stuck)
- Where: `sqlglot_composer/project_templates.py:494`, "Run day: ... `today()`, `today_in(...)` and each Run value built on them give it, so each day writes its own Partitions."
- In `weekly_team`, `week_first_day()` reads `latest_partition(job_events.dt, query)` and never `today()`.
- My run, "Run day 2026-12-20", built `BETWEEN '2026-09-22' AND '2026-09-24'` and the week 2026-09-21 to 2026-09-27. Any other Run day would build the same Hive.
- I couldn't tell when the loop's day matters and when it doesn't. The same doubt covers `run_values={"period_end": RUN_DATE}` in the Loop cell comment (`project_templates.py:603`): inside a loop, should it be `day`?

**3. What does the scheduler see when days fail?** (stuck)
- Where: `scheduled_runs.py:1198`, "An error in the block is printed, the rest of the block skipped, and the loop goes on to the next day". Also Step 5, "Done when `log.done()` prints that no Run day failed".
- The docstrings say the error is caught, but not that the notebook then ends as a success, so papermill or the scheduler reports success even if every day failed.
- It also catches my own typo (a `NameError` in `statements()`) as a "failed day".
- The only way to notice seems to be opening `admin/run_logs.ipynb` by hand. No docstring or Template line says this.

**4. Rerunning a failed day by pasting `days = [...]`** (reread)
- Where: the Template's Step 5 (`project_templates.py`, around line 528) and the `run_logs.ipynb` text: "paste that line into the Days cell in place of its `days = ` line, and run the Loop cell again. Once it has run, put back `days = days_between(first_day, last_day)`".
- For a notebook an outside scheduler runs from a committed file, that means editing, committing, running and reverting. I couldn't see how to rerun a day through a parameter instead.
- Also, by default `first_day = last_day = today`, so a day that failed is never retried unless someone reads the log.

**5. "seed" here vs the glossary's Seed** (reread, with a lookup)
- Where: `project_templates.py:517`, "If this is the first run, a seed, give a wide range: write `first_day = earliest_partition(job_events.dt, query)`".
- `CONTEXT.md:481` defines **Seed** as a History table's one-time load, `seed()` or `project.seed_tables`. I couldn't tell whether a wide loop range replaces that, repeats it or conflicts with it.

**6. The `START_FROM` comment no longer fits** (reread)
- Where: `project_templates.py:557`, `START_FROM: str = ""  # a table or SELECT to start from, as a failed run prints it`.
- Inside `log.day`, a failed run no longer prints a START_FROM (`run_built` checks `_RUN_DAYS_OPEN`), so I searched the output for a line that never comes.

**7. Stale lines in the Worked example** (reread)
- Where: `weekly_team.ipynb`, source lines 94 and 141.
  - Line 94: "which the Build cell reads by the hint". There is no Build cell now.
  - Line 141: "a SELECT's rows come back in results by it". It is now `results[day]`.
- The notebook's markdown describes the new Days and Loop cells, but these code comments describe the old Build and Run cells. The ticket keeps this on purpose for the Upgrade (`AWAITING_ITS_STEP`), but a reader sees two layouts in one notebook.

**8. `RUN_DATE` in the Days cell** (moment)
- Where: `project_templates.py:595`, `last_day = today_in("America/Chicago")  # your zone's today; or RUN_DATE, or a date`.
- The Template's parameters cell has no `RUN_DATE`. It is only an example in Step 1.

**9. The type of `results[day]`'s key** (reread)
- Where: `project_templates.py:612`, `results[day] = built.run(query, execute)`.
- On a normal run, `day` is a `datetime.date` from `days_between`. After pasting `days = ["2026-09-24"]`, it is a str. I had to work out which key to use for `results[...]`.

**10. The cheat sheet line for `run_log`** (reread)
- Where: preview `.github/README.md:2462`, "`run_log` - Give this notebook's Run log, which its loop runs each Run day in."
- A log is a record. "A log the loop runs days in" only made sense after reading `with log.day(day):`. The logger and the day-runner are one object.

**11. "Run log" before `run_log`, and not in the glossary** (a lookup)
- Where: preview `.github/README.md:2449`, "`project.collate_run_logs` - Collate every Run log into admin/run_log.csv, ...".
- The cheat sheet lists `project.py` before `scheduled_runs.py`, so I met "Run log" before `run_log`.
- `CONTEXT.md` defines none of Run log, Run day, Days cell or Loop cell. I know ticket 04 owns the glossary.

**12. The doctest uses names it never imports** (moment)
- Where: `scheduled_runs.py:1270`, `>>> log = run_log()`. The same goes for `days_between` and `today()`.
- The example imports only `project`. Copied into a fresh notebook, it raises `NameError`. The same holds in `collate_run_logs`'s example (`project.py`, from line 12669).

**13. Three files named alike, and two kinds of "log"** (moment)
- The three files: `scheduled_runs/<name>/run_log.csv`, `admin/run_log.csv` and `admin/run_logs.ipynb`.
- The two logs: `project.py:12700` says collate_run_logs "isn't logged", meaning the Admin log, while it writes the Run log.

**14. Reading the Hive before sending** (moment)
- Where: `project_templates.py:537`, "To read the Hive before anything is sent, run `project.export_run_hive("<NAME>")` in `admin/scheduled_runs.ipynb`."
- With the Build cell gone, I didn't know which Run day that export builds as of.

### The three costliest
1. **Stop 1:** a failed day logs and prints only the error's type, because every Toolbox refusal's first line is empty. The Worked example's page now shows `failed: RuntimeError` with no reason, where it used to show the full message.
2. **Stop 2:** "each day writes its own Partitions" doesn't hold for the Worked example, whose Run values ignore the Run day. So the loop builds the same Hive every day.
3. **Stop 3:** nothing says that a day failing leaves the notebook, and so the scheduler, reporting success. A typo in my own cell would fail quietly every day.
