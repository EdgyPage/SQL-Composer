"""Review and test a change

For: Intermediate

## Goal

Before you change a Building block that several Statements read, see what the change does to
each of them, and check that they give the numbers you meant. A Building block is a piece of
your own code that several tables reuse, such as a filter or a Derived table; a Statement
is one query, built from the Toolbox's Clause functions. Export the Statements' Lineage, the
record of which table columns feed each output column, before the change and after it, and
compare the two Markdown files line by line. Then work the same answer out a second way, in
pandas, from the rows themselves, and compare the two with plain `assert`s.

## When you'd use it

- If you are about to change a Building block or a table's file that other Statements
  rely on, follow these steps before and after the change.
- If you review someone else's change, compare the Lineage before and after it: the lines
  that differ are what the change does, Statement by Statement, whatever the code looked like.
- If other people will read a Statement's numbers, test it against a second answer first. The
  Toolbox's Guards and Warnings catch mistakes of a known shape, such as a join that repeats
  rows; only a test catches a Statement that counts the wrong thing.
- If you haven't yet, read [Share Building blocks](#share_building_blocks),
  [Save a table](#save_a_table) and [Follow lineage](#follow_lineage) first: this how-to
  needs all three.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project to work in, with the Building block and the tables that read it. An
Example project is a Project made for the Example database's tables, filled in, to read.

Work in your own Project, at its top. This page works in a copy of the Intermediate Example
project, which the download's Example projects page shows file by file:
`example_project("intermediate")` makes that copy in the folder the page runs in. It is a line
of this page alone, not a Toolbox name, as `conn` is this page's connection: in your own Project
leave it out.

>>> from pathlib import Path
>>> example_project("intermediate")

Done when the folder you work in holds the Project's admin/, building_blocks/
and tables/ folders. Then step 2.

### 2. Import what the steps call

Goal: the names every step below reads. Import Python's `difflib` and pandas, every Toolbox
name, the Toolbox's project module, your `query` and `execute` from the Project's
warehouse.py, and the tables of the Database ops, a named group of tables:

>>> import difflib
>>> import pandas as pd
>>> from sqlglot_composer import *
>>> from warehouse import connect, query, execute
>>> connect(conn)
>>> project = Project(".")
>>> from tables.ops.job_events import job_events
>>> from tables.ops.job_owners import job_owners

Done when the imports run without an error. Then step 3.

### 3. Build the Statements that read the Building block

Goal: the Statements the change will reach, built by one call you can make again.
building_blocks/events_per_job.py is a Building block, as [Share Building
blocks](#share_building_blocks) shows: a Derived table, a Statement named so another can read
from it, of each job's events, runs and minutes per day. A run's minutes are on the event that
ends it, finish or fail. Two tables' files read it: mart_dev.job_day_facts saves its numbers,
and mart_dev.team_days checks a team's day from them.

Each table's file holds its functions. `importlib.reload` reads a file again as it is at that
moment, so a function of yours reloads the Building block, then the two files that read it, and
builds the two Statements. After you change the Building block, one call builds them again:

>>> import importlib
>>> from building_blocks import events_per_job
>>> from tables.mart_dev import job_day_facts, team_days
>>> def build_statements(day: str) -> tuple[Statement, Statement]:
...     for file in (events_per_job, job_day_facts, team_days):
...         importlib.reload(file)
...     return job_day_facts.write(), team_days.team_day_from_job_events(day)
>>> facts_write, team_day = build_statements("2026-09-18")  # -> Statement, Statement
>>> run_query(team_day, query)  # -> DataFrame
      team  events  runs  minutes
0     data       2     1       14
1  finance       4     2       34

A table's own calls, such as `project.table("mart_dev.job_day_facts").hive()`, read the files
again each time by themselves.

Done when `run_query(team_day, query)` gives the data and finance rows above. Then step 4.

### 4. Work out a second answer, in pandas

Goal: an answer to check `team_day` against, before you change anything. Fetch the rows
themselves, every column of every event of the day, and each job's team that day, and work
the answer out in pandas, which counts in a way of its own. This is an oracle, an answer you
trust because you can read each step of it:

>>> def rows_of(day: str) -> pd.DataFrame:
...     events = run_query(statement(
...         SELECT(all_columns(job_events)),
...         FROM(job_events),
...         WHERE(equals(job_events.dt, day)),
...     ), query)
...     teams = run_query(statement(
...         SELECT(job_owners.job_id, job_owners.team),
...         FROM(job_owners),
...         WHERE(equals(job_owners.dt, day)),
...     ), query)
...     return events.merge(teams, on="job_id", how="left")
>>> def oracle(rows: pd.DataFrame, ending: list[str]) -> pd.DataFrame:
...     counted = rows.assign(
...         started=rows["event_type"] == "start",
...         ended=rows["minutes"].where(rows["event_type"].isin(ending), 0))
...     return counted.groupby("team", as_index=False).agg(
...         events=("event_id", "count"), runs=("started", "sum"), minutes=("ended", "sum"))
>>> oracle(rows_of("2026-09-18"), ending=["finish", "fail"])  # -> DataFrame
      team  events  runs  minutes
0     data       2     1       14
1  finance       4     2       34

Fetching every row is fine for a test over a day or two; it is what the Statement saves you
from on the whole table.

Done when the oracle gives the same rows as `team_day` did in step 3. Then step 5.

### 5. Compare the two with assert

Goal: a test that stops when the Statement and the oracle disagree. `assert` stops with an
AssertionError when what follows it is False, and does nothing when it is True. `same_rows`
puts each DataFrame's rows in one order, by `"team"`, and turns them into a list of plain
dicts, which compare with `==` as Python lists do:

>>> def same_rows(result: pd.DataFrame, expected: pd.DataFrame) -> bool:
...     return (result.sort_values("team").to_dict("records")
...             == expected.sort_values("team").to_dict("records"))
>>> def test_team_day(s: Statement, day: str, ending: list[str]) -> None:
...     result = run_query(s, query)
...     expected = oracle(rows_of(day), ending)
...     assert same_rows(result, expected), f"{day}:\\n{result}\\n{expected}"
>>> test_team_day(team_day, "2026-09-18", ending=["finish", "fail"])

It printed nothing, so the `assert` held. Choose the days to hold the awkward cases: here
2026-09-18, when report_build failed, so a run ended without finishing.

Done when `test_team_day` prints nothing. Then step 6.

### 6. Export the Lineage before the change

Goal: a record of what the Statements do now, to compare with later. Pass both Statements to
[`export_lineage`](examples.html#export_lineage), so one Lineage covers everything the
Building block feeds. `to=` gives the files a name you can find again; without it, each export
gets a new name, from the time it ran:

>>> html_file, markdown_file = export_lineage(facts_write, team_day,
...                                           to="before.html")  # -> tuple[Path, Path]

The Markdown file holds, for each Statement, what it reads and writes, its Hive, then every
calculated column with the table columns it comes from and the conditions that decide which rows
count, then the copied columns, then the Keys, as [Follow lineage](#follow_lineage) shows. A Key
is the columns whose values name exactly one row of a table. Open the HTML page in your browser
to see the same drawn.

Done when the folder holds before.html and before.md. Then step 7.

### 7. Change the Building block

Goal: the new meaning, in the one file that holds it. Say only a finished run's minutes count
now, and a failed run's count none: the minutes line of events_per_job changes, from
where=ends_a_run, the Alias of a finish or a fail, to
`where=equals(job_events.event_type, "finish")`, and its docstring and imports with it. An
Alias is a name you give by hand, in a table's file, to a column or a condition:

The file `building_blocks/events_per_job.py`, after you change it:

    \"\"\"events_per_job - each job's events, runs and minutes for each dt it reads.

    Why: mart_dev.job_day_facts saves these numbers, and mart_dev.team_days' file checks a day from
    them too, and writing them once here means the two always count them the same way.

    A run is counted at its start, and at a restart, the event the scheduler sends from 2026-09-26
    on when someone starts a job again by hand: changed an hour after the Project was made, so the
    Lineage difference in admin/lineage/ shows what it changed (Toolbox 8.8).

    A run's minutes are the minutes since it started, on its finish event: a run that failed
    counts no minutes. A day with no run finishing has 0 minutes, not NULL.
    \"\"\"

    from sqlglot_composer import (
        AS, FROM, GROUP_BY, SELECT, WHERE, Table, between, count_rows, derived, equals,
        fill_null, is_in, statement, sum_of,
    )
    from tables.ops.job_events import job_events


    def events_per_job(first_day: str, last_day: str) -> Table:
        \"\"\"One row per job and dt from first_day to last_day: its events, runs and minutes.

        The day, dt, ops.job_events' partition column, is kept in GROUP_BY, so each day's numbers
        stay apart when first_day and last_day are days apart, and in SELECT, so a Statement that
        reads this can join each row to another table on its day, and a write that reads it fills
        each day's Partition from it.
        \"\"\"
        return derived(
            "events_per_job",
            statement(
                SELECT(
                    job_events.job_id,
                    job_events.dt,
                    AS(count_rows(), "events"),
                    AS(count_rows(where=is_in(job_events.event_type, ["start", "restart"])),
                       "runs"),
                    AS(fill_null(sum_of(job_events.minutes, where=equals(job_events.event_type, "finish")), 0), "minutes"),
                ),
                FROM(job_events),
                WHERE(between(job_events.dt, first_day, last_day)),
                GROUP_BY(job_events.job_id, job_events.dt),
            ),
        )

Done when building_blocks/events_per_job.py holds the file above. Then step 8.

### 8. Build the Statements again

Goal: Statements that hold the changed Building block. Each Statement holds the Building block
as it was when it was built, so build them again with `build_statements`, keeping the old
`team_day` as `team_day_before`:

>>> team_day_before = team_day
>>> facts_write, team_day = build_statements("2026-09-18")

Done when `build_statements` runs without an error. Then step 9.

### 9. Export the Lineage after the change

Goal: a record of what the changed Statements do. Export the same two Statements again, to
after.html:

>>> html_file, markdown_file = export_lineage(facts_write, team_day,
...                                           to="after.html")  # -> tuple[Path, Path]

Done when the folder holds after.html and after.md beside the before files. Then step 10.

### 10. Compare the two Markdown files

Goal: the lines the change made differ, Statement by Statement. Python's `difflib.ndiff`
compares two lists of lines and marks each line that only the first holds with "- ", and each
that only the second holds with "+ ". `changed_lines` prints those lines, each under the part
of the Markdown file it is in: the Statement, from its `##` heading, then the column or the
Hive, from the heading under that. It leaves out the last line of each file, which says when
the file was made, and so differs every time:

>>> def changed_lines(before_file: str, after_file: str) -> None:
...     before = Path(before_file).read_text(encoding="utf-8").splitlines()
...     after = Path(after_file).read_text(encoding="utf-8").splitlines()
...     part = heading = shown = None
...     for line in difflib.ndiff(before, after):
...         text = line[2:]
...         if text.startswith("## "):
...             part, heading = text[3:], None
...         elif text.startswith("###"):
...             heading = text.lstrip("# ")
...         if line.startswith(("- ", "+ ")) and not text.startswith("Made by export_lineage"):
...             where = part if heading is None else f"{part}, {heading}"
...             if where != shown:
...                 print(f"In {where}:")
...                 shown = where
...             print(line[:100])
>>> changed_lines("before.md", "after.md")
In facts_write, Hive as submitted:
-     COALESCE(
-       SUM(
-         CASE WHEN job_events.event_type IN ('finish', 'fail') THEN job_events.minutes END
+     COALESCE(SUM(CASE WHEN job_events.event_type = 'finish' THEN job_events.minutes END), 0)
  AS mi
-       ),
-       0
-     ) AS minutes
In facts_write, `events_per_job in facts_write.minutes`:
- Calculated in **events_per_job in facts_write** as `fill_null(sum_of(job_events.minutes,
  where=is_
+ Calculated in **events_per_job in facts_write** as `fill_null(sum_of(job_events.minutes,
  where=equ
- events_per_job in facts_write.minutes = fill_null(sum_of(job_events.minutes,
  where=is_in(job_event
+ events_per_job in facts_write.minutes = fill_null(sum_of(job_events.minutes,
  where=equals(job_even
In team_day, Hive as submitted:
-     COALESCE(
-       SUM(
-         CASE WHEN job_events.event_type IN ('finish', 'fail') THEN job_events.minutes END
+     COALESCE(SUM(CASE WHEN job_events.event_type = 'finish' THEN job_events.minutes END), 0)
  AS mi
-       ),
-       0
-     ) AS minutes
In team_day, `events_per_job in team_day.minutes`:
- Calculated in **events_per_job in team_day** as `fill_null(sum_of(job_events.minutes,
  where=is_in(
+ Calculated in **events_per_job in team_day** as `fill_null(sum_of(job_events.minutes,
  where=equals
- events_per_job in team_day.minutes = fill_null(sum_of(job_events.minutes,
  where=is_in(job_events.e
+ events_per_job in team_day.minutes = fill_null(sum_of(job_events.minutes,
  where=equals(job_events.
In team_day, `minutes`:
- └─ events_per_job in team_day.minutes = fill_null(sum_of(job_events.minutes,
  where=is_in(job_event
+ └─ events_per_job in team_day.minutes = fill_null(sum_of(job_events.minutes,
  where=equals(job_even

Each line is cut at 100 characters here. Under the minutes column of each Statement's
events_per_job, the calculation changed, so every number added up from it may change, in
both Statements; in each Hive, the minutes' CASE WHEN changed. Nothing else did: no column came
or went, and no column takes its value from anywhere new.

Done when every changed line is under a minutes column or a Hive's minutes. Then step 11.

### 11. Run the test against the old oracle

Goal: see the change on the numbers. Run the test's comparison again. It fails on 2026-09-18,
the day report_build failed: the oracle still counts a failed run's minutes, and the changed
Building block doesn't. The finance team's minutes fell by 12, the minutes report_build ran
before it failed:

>>> result = run_query(team_day, query)
>>> expected = oracle(rows_of("2026-09-18"), ending=["finish", "fail"])
>>> assert same_rows(result, expected), f"2026-09-18:\\n{result}\\n{expected}"
Traceback (most recent call last):
...
AssertionError: 2026-09-18:
      team  events  runs  minutes
0     data       2     1       14
1  finance       4     2       22
      team  events  runs  minutes
0     data       2     1       14
1  finance       4     2       34

That is the change doing what it was meant to, on exactly the day and team it was meant to.

Done when the AssertionError shows only finance's minutes differing, 22 against 34. Then
step 12.

### 12. Test the new meaning on several days

Goal: a test that holds for the new meaning. Change the oracle to finished runs only,
`ending=["finish"]`, and test it on several days, the awkward ones among them.
`test_team_day` prints nothing when every `assert` holds:

>>> for day in ["2026-09-14", "2026-09-18", "2026-09-24"]:
...     facts_write, team_day = build_statements(day)
...     test_team_day(team_day, day, ending=["finish"])

Done when the loop prints nothing. Then check it worked, below.

## Check it worked

The two Markdown files differ, and the after file names the new condition:

>>> 'where=equals(job_events.event_type, "finish")' in Path("after.md").read_text(
...     encoding="utf-8")
True
>>> 'where=equals(job_events.event_type, "finish")' in Path("before.md").read_text(
...     encoding="utf-8")
False

Before you go on, check that:

- `changed_lines("before.md", "after.md")` lists changes only under minutes and the Hive;
- the after file names `where=equals(job_events.event_type, "finish")`, and the before file
  doesn't, as above;
- `test_team_day` with `ending=["finish"]` prints nothing on each day you test.

## Common mistakes

### Exporting the Statements built before the change

A Statement holds its Building block as it was when it was built. Change the file, but
export the Statements you already had, and the Lineage after looks just like the one before.
Here `team_day_before` was built before the change, and still counts a failed run's minutes:

>>> "IN ('finish', 'fail')" in to_hive(team_day_before)
True
>>> "IN ('finish', 'fail')" in to_hive(team_day)
False

Build the Statements again after each change, with `build_statements`, then export. A
function you imported yourself from the Building block also stays as it was until you
restart the notebook's kernel, or reload its file as `build_statements` does: Python reads an
import once.

### Comparing two DataFrames with ==

`==` between two DataFrames compares them cell by cell and gives back a third DataFrame, of
True and False. `assert` can't say whether a whole DataFrame is true, so it stops:

>>> facts_write, team_day = build_statements("2026-09-18")
>>> result = run_query(team_day, query)
>>> expected = oracle(rows_of("2026-09-18"), ending=["finish"])
>>> assert result == expected
Traceback (most recent call last):
...
ValueError: The truth value of a DataFrame is ambiguous...

Compare lists of rows, as `same_rows` does, or use pandas' own `pd.testing.assert_frame_equal`.

### Comparing rows in the order they came back

The Example database gives rows in a fixed order, but your warehouse gives them in no fixed
order. Compare without sorting, and a right answer fails whenever the order differs, as it does
here, with the most minutes first:

>>> most_first = expected.sort_values("minutes", ascending=False)
>>> result.to_dict("records") == most_first.to_dict("records")
False
>>> same_rows(result, most_first)
True

Put both in one order before comparing, as `same_rows` does with `"team"`.

### An oracle that asks the Statement

An oracle built from the Statement's own result always agrees with it, right or wrong. No
message stops you:

>>> same_rows(result, result)
True

Work the oracle out from the rows themselves, as `oracle` does from `rows_of`, and count in a
way of its own, apart from the Statement's.

## Next

- [Check data quality](#check_data_quality): checks on the data itself, so a Statement you've
  tested gets rows you can trust.
- [Declare a change made in Python](#declare_a_change_made_in_python): a step whose Lineage is
  one box, naming the function to review.
- The gallery's [`export_lineage`](examples.html#export_lineage) and
  [`derived`](examples.html#derived) entries.
"""  # noqa: E501 - the files it writes, shown byte for byte as the Project writes them
