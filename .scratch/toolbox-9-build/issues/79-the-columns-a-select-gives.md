# The columns a SELECT gives, and what * stands for

Type: task
Status: resolved
Blocked by: 74, 76, 77
Size: L

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** Confirmed. The copies disagree on CAST(x AS INT), tags[0].owner and (mins). Two
CASTs of one column typed the STRING one as int, with no Decision for its type. SELECT * over a
LEFT SEMI JOIN wrote CREATE TABLE with one column called `*`. A struct field read through a CTE
ended in a bare AttributeError. The proposed module and its USING rules are more than the faults
need, so I cut the change to two functions in a file that may already import sqlglot. I did not
run the compare_with_original case.

**The change.** Do it after the Unchecked tables ticket. Tests first: one table of cases run
through every caller, plus the three conversions above. Then add two functions to
sql_builder/core/writing.py. own_name(item) takes brackets off, then gives the alias, or the
last name of a Column or a Dot, or ''; a caller that wants Hive's name adds _c and the place.
star_reads(select) gives the FROM and each join except the right side of a SEMI or ANTI.
compared_hive._names_given and _name_stars, read_unchecked_select, hive_names._name_outputs and
_write_stars_out, and converting's outputs, star, columns_named, star_columns, names_given_by,
selected_columns and _hive_name use them. typed_selected_columns pairs names with typed.selects
by place, never by alias_or_name. A * that can't be written out is refused by convert, with what
to do, never written as a column. Leave JOIN ... USING as it is.

**The evidence, as run.** Names each copy gives one SELECT item:
`CAST(mins AS INT)`: compared_hive 'mins', read_unchecked_select 'mins', converting '_c0',
hive_names '_c0'.
`tags[0].owner`: converting '_c0', hive_names 'owner', compared_hive 'owner'.
`(mins)`: compared_hive 'mins', converting and hive_names '_c0'.
From my memory of Hive's getColAlias, not checked against its source here, the right answers are
_c0, owner and mins.

`SELECT * FROM ops.runs r LEFT SEMI JOIN ops.jobs j ON r.job_id = j.job_id`:
- sqlglot's qualify gives job_id, mins, tags.
- hive_names adds `j.job_id AS job_id_2, j.team`, and read_drawing returned is_proven True.
- convert_query writes `*all_columns(r), *all_columns(j)`.
- onboarding.convert wrote "CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.`semi` (`*` STRING)".

onboarding.convert of `WITH c AS (SELECT r.job_id, r.tags[0].owner FROM ops.runs2 r) SELECT
c.job_id, c.owner FROM c` gave "AttributeError c has no column 'owner'. Its columns are: job_id,
tags."

compare_with_original with the original `SELECT job_id, CAST(cost AS INT) FROM ops.jobs` sent
`from_original.cost AS column_2` over a CTE whose second column has no name.

unchecked_derived accepted columns={run_id, duration_mins} for `SELECT run_id,
CAST(duration_mins AS INT)`. It refused {run_id, _c1} for `SELECT run_id, SUM(duration_mins)`,
saying "its SELECT gives run_id".

## Seen by the builder of 76, and part of this ticket

- Read SQL of `SELECT A.mins FROM ops.runs A WHERE A.${kind} > 3`, the alias in capitals, drops the
  alias and still says it was checked.
- `SELECT a.${kind} FROM ops.runs a` is refused with "this SQL has . Give it such a name"; a variable
  inside a longer name before an alias (`runs_${day} r`) is refused without naming the variable.
- `convert_workbook` on a header that starts with two underscores stops at a bare AttributeError.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/core/compared_hive.py:91 (_names_given), :129 (_name_stars), :161
  (_columns_under_name); sqlglot_composer/sql_builder/core/writing.py:835 (read_unchecked_select,
  named_selects at :846); sqlglot_composer/sql_builder/hive_names.py:357 (_write_stars_out), :551
  (_name_outputs); sqlglot_composer/onboarding/converting.py:762 (outputs), :787 (star), :893
  (columns_named), :913 (star_columns), :1923 (names_given_by), :3979 (selected_columns), :4875
  (_hive_name)
- Added by the coordinator, 2026-12-25: sqlglot_composer/unchecked.py (`_check_select`,
  `unchecked_derived`) and sqlglot_composer/core/tables.py (`Table.__getattr__`), for the two edits the
  implement phase tried; its patch is `outside-files.diff` in the ticket's scratch folder

## Comments

- For the tests phase (2026-12-25): the claims were run before tickets 74 to 77 and 87 changed these
  files. Check each first; one that no longer holds gets a line here, and its code stays as it is. A
  user in production who can't test at work gets this next: nothing a table file, a notebook or a
  Scheduled run does now may change beyond the fault, and wrong rows with nothing said come first.
- Tests phase, 2026-12-25. Every claim in Settled and the three of 76 still hold after 74 to 77 and 87. The new
  `tests/test_columns_a_select_gives.py` holds the one table of cases, `HIVES_NAMES`, run through `compare_with_original`,
  `unchecked_derived`, `read_drawing` and `onboarding.convert` (a Statement, and a query kept whole), and what a * stands for
  in each. Beside it: `test_a_variable_beside_an_alias_..` and `test_an_alias_in_capitals_..` (`test_sqlglot_hive_reader.py`),
  `test_a_header_that_starts_with_two_underscores_..` (`test_convert_workbook.py`), and `.._column_in_brackets_..`
  (`test_compare.py`). Each failed for the fault it names.
- **Five pass today on purpose, and must still**, as the plain change breaks the first four. `test_a_table_file_hive_runs_today_still_runs`
  (three): an `unchecked_derived` that declares fewer columns than its SELECT gives, or a CAST by its column's name, and whose
  Statement reads only what Hive does give, runs in production today, so it can't be refused at import. What is refused
  is a read of the name Hive doesn't have (`test_a_cast_isnt_read_..`). `test_two_fields_of_one_name_each_keep_a_column`:
  `tags[0].owner, tags[1].owner` are both `owner` to Hive, and convert's Decisions keep a column each. And compare still reads
  the answer a table file gave for `(duration_mins)` when convert asked for its name.
- Found by running: a UNION's `SUM(mins)` gave a table a column with no name at all, `""`; compare read `_c1` in a created table
  whose column Hive calls `duration_mins`; sqlglot writes the * of `LATERAL VIEW EXPLODE(..) x AS tag` over structs with their
  fields as well as `tag`, so its list isn't Hive's there. ORDER BY a struct field's name stopped at the same AttributeError.
- For the implementation: the `__x` header stops in `core/tables.py`'s `Table.__getattr__`, which isn't in Files; and
  `conversion.py`'s `columns_in_order`, not in Files either, finds a renamed column's type by its new name, so the types of two
  CASTs are asked for unless `converting.py` gives them by those names. The test takes a type asked for or the right one.
- For the whole-suite phase, which writes `tests/snapshot/known.txt`: the Hive and messages of these tests.
- Implement phase, 2026-12-25. `writing.py` has `own_name`, `star_reads` and `output_names`, a third function: `compared_hive`'s
  `_names_given` moved there, as three callers list Hive's names. 71 of the 75 tests pass; **the last four wait on two edits
  outside Files**, tried in a throwaway copy, where all 75 pass. (1) `unchecked.py`: `_check_select` takes the columns declared
  where they are `SelectFacts.names_in_hive`, or `outputs` as today, and says the first; `unchecked_derived` gives its Table
  Hive's columns where one declared isn't among them. Nothing reads `names_in_hive` until then, so no table file is refused
  that wasn't. (2) `core/tables.py`: `Table.__getattr__` refuses a `__x` only where the table has no such column.
  Choices the ticket left open: two fields of one name each get a name Decision, as before. A `*` that gives a name twice, or
  whose columns nothing tells in a query kept whole (a JOIN ... USING, whose order in Hive isn't checked, or a LATERAL VIEW with
  no column named), is refused; a CREATE TABLE's or DESCRIBE's columns are taken as before. Types are paired by convert's own
  names, so `conversion.py` stays as it is. Beyond the tests: a `*` in a WITH has its LATERAL VIEW's columns, compare no longer
  leaves those out without a word, and a bare Script tag gives no column its name. Read SQL shows `runs.${kind}` for `A.${kind}`
  of a table read alone. In CHANGES.md; its line for `unchecked_derived` and the `__` header goes in with the two edits.
- Coordinator, 2026-12-25: the two edits outside Files are agreed, and those files are in Files now.
  The fix phase applies them with the CHANGES.md lines they make true. Leave `hive_selects.py` as it is.
- Fix phase, 2026-12-25. The two agreed edits are in `unchecked.py` and `core/tables.py`, with their two lines in
  CHANGES.md, and the comprehension the standard's test refused is split in two in `converting.py`. All 75 tests pass, but for
  the texts the snapshot doesn't know. Those were compared with a copy of the commit this ticket started from, running
  `test_older_conversions.py`, `test_compare.py`, `test_convert_workbook.py` and `test_sqlglot_hive_reader.py` in both: every
  text an older test shows is unknown there too, so it comes from the tickets before this one, not from this change. The only
  texts this ticket adds are its own new tests'. The whole-suite phase writes them all.
- Review fixes, 2026-12-25. Each finding is fixed. `writing.hive_name` is the one place a column's own name or `_c` and its
  place is chosen; `converting._hive_name` calls it but for a bare Script tag. `types_by_place` takes its names from
  `output_names`. One part is declined: `_name_columns_as_hive_does` and `_name_outputs` stay two loops, as the first leaves
  each AS and * as it is and lets a name come twice, as Hive does, and the second drops each AS for one unique in
  the drawing, once every * is written out.

## Answer

One place now says what Hive calls each column a SELECT gives, and what its `*` stands for: `own_name`, `hive_name`, `output_names` and `star_reads` in `sql_builder/core/writing.py`. Compare, `unchecked_derived`,
Read SQL and `convert` all use them, so a CAST with no AS is `_c1`, `tags[0].owner` is `owner`, `(mins)` is `mins`, and a `*` leaves out the right side of a LEFT SEMI or LEFT ANTI JOIN. `convert` gives each
column its type by its place, and refuses a `*` whose columns nothing tells, or that gives one name twice, with what to do. The three faults 76's builder saw are mended too.
Settled named two functions; `hive_name` and `output_names` came as three callers list Hive's names. JOIN ... USING is left as it is, but for a query kept whole, where a `*` over one is refused.

Done when:

- **Each fault has a test that failed first and passes now:** holds, in `tests/test_columns_a_select_gives.py` and beside the older tests of compare, `convert_workbook` and Read SQL.
- **Every table file, notebook and Scheduled run works as before; no public name changes:** waits on the whole suite, which runs once, after this wave is merged. `public.py` is unchanged, and the tests near the
  change pass, but for the snapshot's check. `test_a_table_file_hive_runs_today_still_runs` holds the files most at risk. One thing stops that didn't: a Statement that reads a CAST of an
  `unchecked_derived` by its column's name, which Hive refuses.
- **`CHANGES.md` says what a user would notice:** holds.

Waiting, beside that:

- The whole-suite run writes `tests/snapshot/known.txt`: until then 75 tests of the four files this ticket touches end in "doesn't know". Of those texts, the ones the commit this ticket started from
  didn't show too are all from this ticket's own new tests.
- The newest sqlglot, 30.34.0, hasn't run these tests: only the pin, 30.23.0, has.
- No beginner reader has read the new refusals, of a `*` in `convert` and of a variable inside a longer name in Read SQL.
