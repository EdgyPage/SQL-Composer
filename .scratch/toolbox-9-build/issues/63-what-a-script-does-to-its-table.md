# What a script does to its table, step by step

Type: task
Status: open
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
