# What a script does to its table, step by step

Type: task
Status: resolved
Blocked by: nothing
Size: L

## Question

Two agents tried 580 more scripts on ticket 53's code on 2026-12-24 (`reports/63-second-attack-cases.json`, `ordinary-1` to `13`, `several-1` to `16`). The
commonest script of all goes wrong: DROP TABLE, CREATE TABLE, INSERT INTO converts to a write that only adds, so each run doubles the rows. Most of the faults
are older than 9; four are 53's own.

## Settled

By the coordinator, 2026-12-24. Not a patch for each: **one reading of a script's effect.**

- **Events, in order, for each table.** One module in `onboarding/` turns a Conversion's scripts into what happens to each table: made (a temporary table is new
  each run), dropped or emptied whole, a Partition emptied (`TRUNCATE .. PARTITION`, `ALTER TABLE .. DROP PARTITION`), a write (adds or replaces, to which
  Partitions, its SELECT), and a read by another write. A statement keeps its place after the one before it in its own script, across files too.
  KIND, WRITE, what is stacked or left out, the printed lines and the refusals all come from these events, and from nothing else.
- **A Partition's values** are compared as the column's type, SET values filled in, and a variable is known by its namespace and name: a bare SET is a
  hiveconf. A variable one file sets isn't given to another file that doesn't set it.
- **DROP, or a temporary table, is an emptied table,** as TRUNCATE is: a whole write is INSERT OVERWRITE, and a Partition's write prints the line TRUNCATE prints.
- **A Partition emptied, then added to,** is an INSERT OVERWRITE of it: the usual way to run a day again converts, without a refusal.
- **A table filled twice and read in between:** each fill goes to the reader that follows it, folded into it, or is refused, naming the two fills and the
  reader, with a way out that works.
- **Emptied at the end** (a staging table): the write is kept, and one line says the script empties it and write() doesn't.
- **One fixed Partition** stays `PARTITION (dt='..')` when every piece fills it, so no rows still empties it.
- **Every refusal's advice is true:** a test carries it out and gets the rows it promises. No refusal for ADD IF NOT EXISTS PARTITION, ANALYZE, SHOW or a
  SELECT's MSCK; USE x is read, its names being in x. CREATE TABLE LIKE takes the other table's columns where `query=` or the script gives them, or says what
  to write.
- **Values kept as written:** a SET line's value is its own text, `2026-09-24` and not `2026 - 09 - 24`. A `${name}` or `${hiveconf:name}` nothing sets gets a
  line that names it, and write() refuses it, as it does a hivevar. BETWEEN two variables is never judged as dates.
- **A renamed table keeps its old short name as its alias** where the script's columns use it.
- **A column whose name the CREATE TABLE, DESCRIBE or the INSERT's list gives** is not asked for. `partitioned_by` follows a Decision's name.
- The rest of the report's cases as its `fix` says, unless the events settle them another way.
- An ordinary clean script converts to the same bytes as before, with no new line printed. Hive stays lean.

## Done when

- Each case in the report is a test, by its Hive, against the sqlite3 oracle of `tests/test_convert_by_place.py`, or by its message.
- **Made scripts:** from a fixed seed, at least 400 sequences of these events over one to three tables and one or two files, each run by the oracle and by the
  converted code, twice, over rows already there: the same rows, or a printed line that names the difference, or a refusal; never a silent difference. The
  test says how many of each, and fails if refusals pass a third.
- The four faults that are 53's own (`older_than_53` says no) are gone.
- The Hive corpus, the Example projects and the gallery keep their bytes.

## Files

- `sqlglot_composer/onboarding/`, `sqlglot_composer/core/`, `tools/toolbox_registry.py`'s line for a new module
- `tests/`, `tests/snapshot/` apart
- `docs/clean-branch-readme.md`, `CHANGES.md`, `CONTEXT.md`, how-tos on converting, `tools/copilot_sources/`, only where a sentence is untrue; what the tools
  under `tools/` write

## Comments

- Ticket 53 is resolved with this one open: its rule, by position, held under both attacks.
- Tests phase: `tests/test_convert_events.py` (each case of the report) and `tests/test_convert_made_scripts.py` (420 seeds, 4 blocks) test `convert` in a Project,
  then `create()` and `write()`, against `ByPlaceHive`, which now runs DROP, TRUNCATE, ALTER .. DROP PARTITION, temporary tables, USE, LIKE, SET by namespace and a
  session for each file. `tests/converted_scripts.py`, their shared runner, says what a printed line must hold to count, and carries it out: the table's new name,
  "empties" or "drops", then "admin.drop_partitions" for Partitions write() keeps, or "write() doesn't" for a table emptied at the end.
  Before the build, about 29 in 100 made scripts are refused and 34 are wrong. No test holds "partitioned_by follows a Decision's name": where only the PARTITION
  clause names the column, convert already takes that name and asks nothing. One INSERT's list case already passes, and stays as a guard.
- Implement phase: `onboarding/script_events.py` (`ScriptEvents`, `settle_reads`) reads each table's events, and the write, KIND, WRITE, lines and refusals come from it;
  what `converting.py` held of that moved there. Made scripts: 212 same rows, 151 named by a line, 57 refused (14 in 100), 0 wrong. Choices: a read between two fills is folded
  only where no row from before the run is in it, else refused; a write after the last reader is still left out as the next run's where it reads that reader back, or where
  `staging=` keeps the table, else it is the table's write; a table read before its first write is read as it was, by its original name, even with its CREATE above; VALUES and a bare
  variable in PARTITION are refused, showing the Hive to write; scripts run whole, one after another, where their reads allow. **Left:** write() doesn't refuse `${run_day}` or
  `${hiveconf:run_day}` that nothing sets, as `hivevar_problems` and `hivevars_set_by` in `sqlglot_composer/saved_tables.py` are outside Files: 2 tests of
  `test_a_variable_nothing_sets_is_named_by_convert_and_refused_by_write` fail for it.
  Tests changed: the events tests' leading blank line, which convert doesn't count, is a comment; the shared runner passes over a table the script only reads; the older tests that asked for a name
  the CREATE TABLE gives, a fixed Partition's column inside the stacked SELECT, or a write left out after a reader of rows held before the run, now hold what Settled says.
- Fix phase: blocked on the same 2 tests. The one edit that fixes them is `hivevar_problems` in `sqlglot_composer/saved_tables.py`: also find a `${name}` or `${hiveconf:name}` with no dot, and
  refuse each that no SET line gives. Tried in a scratch copy, both then raise. Until it is in, the line convert prints, "write() refuses to run", is untrue for these two.
  The snapshot errors left are the whole-suite phase's. Six of them fail on the base commit too: 2 of `test_builder_page.py`, 2 of `test_compare.py`, and the workbook and Copilot file 11 cases.
  Not in this phase's list, but failing since this ticket's change: the tests of `tests/test_copilot_behavior.py` that expect a column with no name to be a Decision.
- Review fixes phase: every Standards finding is fixed as written: `with_article` reads capitals; `is_filled_in_later` (`core/script_tags.py`) and `setting_given` (`converting.py`) each do their job
  once; `HIVE_VARIABLE` is the one variable pattern; loops and names plain; `_note_when_to_drop` is called apart from `_gives_the_same_rows`. Spec: a refused read that finds no rows is now told
  how to keep finding none, and a test carries it out after a DROP and after a TRUNCATE; a CREATE-only file is as it was before the ticket, and the shared runner sends its write() as its CREATE;
  the runner passes over a table only where no statement of the script makes, writes or empties it. The two T74 tests of `tests/test_copilot_behavior.py` leave out the CREATE TABLE, which gives the names.
- Declined, tests with `-- daily` in place of a blank first line: the reviewer found no loosening, and convert counts lines from the first text.
- **Left, outside Files:** (1) `hivevar_problems` in `sqlglot_composer/saved_tables.py`, as above: 2 tests. (2) T85 in `tools/copilot_eval_tasks.py`: its first reply, `UNNAMED_DAY_MINS`, has a CREATE TABLE
  that now gives the name, so its follow-up quotes a Decision convert no longer asks. Without that CREATE, as in `JOB_DAY_MINS.partition(";\n\n")[2].replace(...)`, its 3 failing tests pass (tried in memory).
- Wording phase: the [beginner reader's report](../reports/63-beginner-reader.md), saved with its one local path made relative to the repo. Fixed: stops 2 (the condition is printed, as the Toolbox
  writes it: `dt < DATE_ADD(CURRENT_DATE, 30 * -1)`), 6, 7, 8, 10 (with the tables' new names), 11 to 15 and 17; 9 in part (each choice starts "Or, if", but they aren't on lines of their own); 16 in part.
  Left for the user, as each changes what a line claims or does: stops 1, 3, 4, 5, the rest of 16, and the silent case, where `convert` of a temporary table nothing reads prints nothing and writes no table.
- 2026-12-24, after the coordinator's decisions; `toolbox-9` is merged in first. **write() refuses what convert says it does:** `hivevar_problems` finds `${name}`,
  `${hivevar:name}` and `${hiveconf:name}`, by the one reader convert uses (`unset_variables_in`, `core/shared.py`). It passes over what `session_settings()` or
  `hivevar(...)` gives, a setting of Hive's own (a dot in its name) and, in `create(execute)`, a variable in `location=`, whose SET line the user sends first, as `help(Table)` says;
  before, `create(execute)` refused `${hivevar:root}` there. T85's first reply has no CREATE TABLE. Both edits are outside Files, on the coordinator's word.
  **Stop 1:** each line that advises `admin.drop_partitions` shows the lines to copy, for its own table. No form of it means every Partition, so the call compares one partition column with what
  each value meets: `at_least(table.dt, "")` for text, `at_most(...)` a whole number's largest, `at_least(..., "0001-01-01")` for a date. A value convert can't know is left as `"..."`, and the line
  says what to write. It says where the lines go: just above `table.write(execute)`, or after it once the readers are written. The shared runner reads the printed lines and sends their Statements; only for a `"..."`
  does it drop, itself, the Partitions the script left empty. **Stop 3:** names `KIND = "rebuilt"`, `WRITE = None` and the import. **Stop 5:** one Partition dropped, then filled from its rows,
  gets the line on a SELECT with no rows alone. **Stop 16:** its own bullet in `CHANGES.md`. **A table nothing reads,** temporary or dropped at the script's end, gets no file, and one line says why and
  how to keep it; beside another table it used to get a file. Made scripts: 212 same rows, 152 named by a line, 56 refused, 0 wrong. The six failures of the base commit are gone with the merge.
- 2026-12-24, variables in compare, run and not only read: compare filled in `${hivevar:name}` alone and sent `${name}` and `${hiveconf:name}` as text, set or not; `preview(query)` sent all three as text, though
  `session_settings()` set them, as it sends no SET line. Both now fill in each spelling by `with_variables_filled_in` (`core/shared.py`), a SET value that reads another variable too, and compare names one nothing sets, with the
  SET line it needs, and sends nothing. `run_query` of a Hivevar answer fills in each spelling of its name. The stand-in warehouse of the journeys, `tools/workflow_warehouse.py`, does too (outside Files). Read and right as they
  are, as they hold only `hivevar(...)` answers, always written `${hivevar:NAME}`: the `.hivevars` files, `build_run(hivevars=)`, the lineage pages. The four shared functions have their rows in `docs/agents/standards.md`.

## Answer

onboarding/script_events.py reads a Conversion's scripts as what happens to each table, in order: made, dropped, emptied whole or by Partition, written and read. KIND, WRITE, what is stacked or left out, the printed lines and the refusals come from that alone. DROP, CREATE, INSERT INTO replaces the rows and no longer doubles them; a day emptied and added to is one overwrite of it. A SET value keeps its own text; every spelling of a variable is filled in as Hive does, by one function, in write, preview and compare, and a name nothing sets is refused. 420 made scripts run against the sqlite3 oracle: 212 the same rows, 152 named by a printed line, 56 refused, none silently wrong.
