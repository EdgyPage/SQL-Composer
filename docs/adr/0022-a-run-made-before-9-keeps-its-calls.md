# A Scheduled run made before 9 keeps its calls

Status: accepted 2026-12-25, built by Toolbox 9 (toolbox-9-build ticket 84); takes the place of ADR
0018's last point on `project.load`, and of story 55 of the spec

ADR 0018 had `project.load` go once the Upgrade had made each load in a Scheduled run an import.
The first messy Upgrade (ticket 82) broke runs in 17 ways, and nearly all came of that rewriting. A
load ran the table's logic at each call and an import runs it once, so a hand-written catch-up loop
wrote the same day three times. A load the Upgrade didn't foresee, in a helper, a class, an f-string
or a `%time` line, was left behind, and the run stopped the next morning. A cell it couldn't read
stopped the whole Upgrade.

So 9 keeps the calls, and the Upgrade leaves the run's code alone.

- **`older_calls.py` holds them,** each a few lines over what 9 has: `load`, `build_run`,
  `run_tables`, `check` and the others `project.__all__` lists. `project.py` gives them under their
  old names, so the module a run imports from the Toolbox works as it did. Each finds the Project
  from the folder the code runs in, up.
- **`load` reads the table's file again at each call,** through `Project.table`'s own import, so
  nothing is added to the offline policy's list. `exec` stays gone.
- **The Upgrade changes two things in `scheduled_runs/`.** An import from `references/`, as that
  folder goes: the new import gives the same names. And where 9's star import gives a name the run
  imports above it, such as a `days_between` of the user's own, it adds that import again on one
  line below the star, so the run reads the user's as before. No other line changes. What else
  names something that moved gets a box in the checklist, with its file and line, and no mark.
- **`build_run` and `run_tables` send what 8.10 sent, in its order** (ticket 88). 9 sees every
  table a query kept as Hive names, so it would send some runs in another order, add a table's
  write or refuse a loop. Those two calls find the query's tables as 8.10 did, by the words
  before them: `as_before_9`, passed to the one rule in `unchecked.py` and `lineage/graph.py`.
  Where a run made in 9 would do otherwise, the run prints one line that names the tables, and
  changes nothing. One order did change, in both kinds of run: a DELETE or an UPDATE written by
  hand keeps its place beside each other write of its table in the list it was given in. 8.10
  could send an INSERT given after a DELETE before it, and lose the new rows.
- **They are for old code.** No Template and no how-to but the Upgrade's names them. A new run
  imports its tables from their files. A table's file and a Building block can call them too, and
  the Upgrade's proof of each table's Hive (ticket 85) runs them as they are. A load in a function
  of either stays, as it reads the table afresh at each call. One at the top of a table's file runs
  once, as an import does, so there the Upgrade writes the import.

## Considered options

- **Rewrite each load better.** Rejected: each shape of code is one more case, and the next user's
  run holds one more.
- **Mark what the rewriting can't follow.** Rejected: the run still stops until someone reads the
  mark, and at work nobody can try it first.
- **Refuse the Upgrade until each run is changed.** Rejected: one unused notebook would hold the
  whole Project at 8.10.

## Consequences

- 9 has two ways to reach a table's functions, `project.load("mart.x")` and `from tables.mart.x
  import x`. The first is for code that has it already.
- `with_result_names`, which the Upgrade wrote into runs, is gone from the public names before 9 was
  released: `load` names each result itself.
- A table 8.x's registry didn't list was read by runs and never written. Its file now says so, in
  the line `WRITTEN_BY_RUNS = False`.
- `run_tables()` with no `tables=` took the tables as 8.x's registry listed them. 9 keeps no such
  list, so it takes each after every table it reads. It prints no line on it: a run made in 9
  sends the same order, and nothing the run reads tells what 8.10's was. Named in `tables=` in
  the old registry's order, they go as 8.10 sent them.
- A run made before 9 whose Hive reads a variable nothing sets is warned of, where a new one is
  refused: its own cell may send the SET line.
- `export_hive`, `seed_copy` and `write_table_reference` can be imported again, by name alone. The
  first works on a Statement; the other two refuse when called.
