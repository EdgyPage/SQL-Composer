# Ticket 09 beginner read

I read the public summaries and docstrings, the `saved_table.py` Worked example and its Hive,
then the Scheduled run and Run logs notebooks and refusals. Paths start at
`sqlglot_composer/` unless stated otherwise.

1. `core/run_values.py:742` — “The newest value of a partition column”. **A reread.**
   I expected a date. I looked up Partition in `CONTEXT.md:622` and learned it can also be a
   region or number.
2. `schedule/logs.py:187` — “Run log, which runs each Run day”. **A reread.** I expected
   a log to record events. `CONTEXT.md:94–109` explained the simulated date and why a
   failed day can still leave a successful notebook.
3. `schedule/logs.py:190–193` — “from sqlglot_composer import project” and “references/”.
   **Stuck.** I expected the same Project and folders as the new notebook. The example starts
   the older layout. The imports at `core/conditions.py:103` and `core/run_values.py:757`
   also led me there.
4. `project_9.py:150–152` — “leave it and what only it reads out”. **A reread.** I had to
   sketch two tables feeding a third to understand which writes disappear and whether a
   shared source still runs. I looked up Saved table in `CONTEXT.md:438`.
5. `project_9.py:152–153` — “Give a Run value or Hivevar a value”. **A reread.**
   Both look like dictionaries of parameters. I needed `CONTEXT.md:257–272` to learn which
   value Python fills in and which Hive fills in.
6. `scheduled_runs.py:509,532,545` — “START_FROM = ""”, “an Admin statement”, “Only a run
   outside the loop on 8.13”. **A reread.** I expected the example to match the notebook.
   Only near the end did I learn START_FROM belongs to 8.13. The text also says it sends
   Admin statements, which 9 refuses at line 600.
7. `schedule/template.py:48–50` — “For a daily run, set `first_day = last_day` again.”
   **A reread.** After trying both fixed dates I would leave `last_day` fixed too,
   repeatedly running September 24. I needed to restore line 11 as well. The Days cell
   assigns `days` without displaying the list I was told to check.
8. `schedule/template.py:61` and `scheduled_runs.py:622` — “Use `replace_partition` to
   replace each day's rows.” **Stuck.** I expected an argument or a function I could
   use before retrying. I couldn't tell which write to change without losing rows.
9. `schedule/template.py:71` — “RUN_DATE: datetime.date | None = None”. **A moment.**
   The example beside it is quoted text. I had to check when it becomes a date and
   whether setting it changes `last_day` automatically.
10. `schedule/template.py:95–97` — “Use today()” and “run_value(today)”. **A reread.**
    I had to work out why Python passes the function itself and how that relates to
    the Loop cell's `period_end` example.
11. `schedule/template.py:7–9,24` — “job_events.dt” and “results[day]["week_totals"]”.
    **A moment.** I expected to reuse `job_runs` and `"runs"` from the scheduled cell.
12. `schedule/logs.py:139–141` — “_first_line_of(error)” and “print(failed_run_day(row))”.
    **Stuck.** I expected the Loop to show the refusal's fix. I checked a missing return.
    The displayed text ends at “statements() gave None, a NoneType.” The instructions at
    `scheduled_runs.py:747–750` disappear, including the cell to edit.
13. `project_9.py:162` — “Print the days that failed.” **A reread.** I expected
    outstanding failures. After a successful retry the earlier failure still prints,
    since `schedule/logs.py:79` includes every failed attempt. I had to compare timestamps.

## Most costly, in order

1. I couldn't safely act on the duplicate-row warning.
2. The Loop hides the fix I need to recover.
3. The example starts a different Project layout.
