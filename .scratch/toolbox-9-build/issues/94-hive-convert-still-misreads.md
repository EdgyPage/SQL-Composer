# Hive convert still misreads, and the tables it left in 8.10

Type: task
Status: resolved
Blocked by: 90
Size: L

## Question

From the second messy Upgrade round's tester of conversions (ticket 83, 2026-12-25), on the code
tickets 72 to 90 left: thirty handed-over scripts, sixteen nights lived beside them, and some
380 small shapes. Nearly all of it is ordinary SQL that convert has misread since 8.10 or
before, with nothing said, so tables the user writes in production now may hold these faults.

## Settled

By the coordinator, 2026-12-25.

- **Two halves, both needed.** convert gives the script's rows from now on; and the Upgrade and
  `project.check()` name each table an older convert made with the same fault, from the script
  it kept, with the lines that put it right, as tickets 70 and 87 do.
- Where convert can't say it, the piece stays Hive, the smallest piece that is right. The
  verifier tried each fix on a copy: build its fix.
- **A hand-written `unchecked_condition` with an OR at its top, or an `unchecked_column` with an
  operator at its top, beside another piece, keeps the Hive it gives today,** as an upgraded
  table must; `project.check()` names each such table and says where to put the brackets,
  showing the line it sends. The docstrings, the how-to on Unchecked pieces and Copilot file 07
  say to write the brackets. What convert itself writes has them.
- The fault with DELETE of a file the checklist asks for, and a run that needs a table whose
  file is gone, are fixed so that no step the Toolbox prints can stop a run.
- A statement convert can't write is kept as Hive, or refused with its file and line; the
  scripts and statements beside it convert.

## What was found

In the order to build them. Each was run by a tester and again by one who tried to refute it.

- **CAST(x AS VARCHAR(3)) or CHAR(n) becomes CAST(x AS STRING), which cuts nothing, even in Hive
  that is "kept whole".** Reproduced on 8.10, after the Upgrade and on a fresh 9.0 convert, with
  nothing said. The most likely of the six wrong-rows faults: CAST(order_ts AS VARCHAR(10)) is a
  usual way to take the day of a timestamp. Grouped by it, 9.0 gave 33 rows for the script's 11.
  It is worse than reported for a query with no original table: compare also sends the original
  with CAST(order_ts AS STRING), so the wrong table "passed, every row". Hive cuts a cast to
  VARCHAR(n) to n characters. sqlglot drops the length because Spark doesn't cut. *Where:*
  sqlglot/parsers/hive.py:230 drops the length as it parses, and
  sqlglot_composer/sql_builder/core/writing.py:189 (read_hive) doesn't put it back or notice.
  *The fix:* Simpler than SUBSTR: keep the length as it is read. In the Toolbox's own Hive
  dialect (sql_builder/core/writing.py:148, the parser_class it already subclasses), set
  _parse_types to sqlglot.Parser._parse_types, which skips the Hive override that turns CHAR and
  VARCHAR into STRING. Tested on a patched copy: CAST(x AS VARCHAR(10)) stays as written in
  converted columns, GROUP BY and Unchecked statements, and all six of my cases gave the
  script's rows. The same line mends compare's side and a hand-written unchecked_column. Older
  files already hold AS STRING, so name the tables whose script casts to CHAR(n) or VARCHAR(n).
- Wrong rows, nothing said, on 8.10 and 9.0: a piece convert keeps as Hive loses its brackets
  inside a bigger calculation. `60 * (order_id DIV 60)` becomes `60 * orders.order_id DIV 60`,
  so 1010 is saved for 960. `total / (cust_id DIV 10)` gives 0 for 8.447. After the Upgrade the
  checklist says nothing is needed and check(query) says "Nothing to do". Cause: bracketed() at
  sqlglot_composer/onboarding/converting.py:1073 writes `(unchecked_column("{x} DIV 60"))`, and
  Python drops the brackets. Fix tested on a patched copy: raise Unconvertible there when the
  inside became an unchecked_column, so the text is "({x} DIV 60)". Both tables then gave the
  script's rows.
- **NULLS FIRST and NULLS LAST are dropped, in windows and in ORDER BY ... LIMIT, so another row
  is kept.** Reproduced on 8.10, after the Upgrade and on a fresh 9.0 convert: the stopped drug
  is kept for the open one, and other orders for the first five. Nothing is printed or named.
  sqlglot reads nulls_first rightly and writes it back when the piece stays Hive, so the loss is
  only in convert's own ordering. `ORDER BY stop_on DESC NULLS FIRST` with rn = 1 is a usual way
  to keep the open row. 8.10 was no better. *Where:*
  sqlglot_composer/onboarding/converting.py:1526-1529 (ordering reads only desc), and the
  query's own ORDER BY at :736. *The fix:* As proposed. In ordering() (converting.py:1526) and
  order() (:1507), raise Unconvertible where nulls_first equals desc, that is, isn't Hive's
  default for the direction. Tested on a patched copy: both tables gave the script's rows. In a
  window only the column stays Hive. An ORDER BY ... LIMIT makes the whole query an Unchecked
  statement with REVIEWED. For a write, do that only where there is a LIMIT, as ORDER BY alone
  changes no saved row. Name older tables made so.
- **LAST_VALUE(x) OVER (PARTITION BY a ORDER BY b) with no frame becomes the last value of the
  whole group.** Reproduced on 8.10, after the Upgrade, and on a fresh 9.0 convert. 9.0's Hive
  adds ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING, and no line says so. 8.10 did
  the same, so it isn't a regression, but nothing names the table. A missing frame on LAST_VALUE
  is a very common slip in other people's Hive, so a sloppy Project would hold it. 9.0 already
  treats the same case rightly elsewhere: SUM, COUNT and MAX with ORDER BY and no frame are kept
  as Hive with a REVIEWED line. I ran all three and their rows matched. FIRST_VALUE is right as
  it is, and so is last_value(x, true). *Where:*
  sqlglot_composer/onboarding/converting.py:1274-1276. *The fix:* As proposed, in windowed() at
  converting.py:1274: for a LastValue with an order and no spec, raise Unconvertible. Tested on
  a patched copy: the rows matched, with no Decision to answer, as only that column stays Hive.
  Name older tables made so.
- **A number worked out in the script, such as amount * (1 - 0.07), is worked out in Python's
  binary floats: cents are lost, and long decimals are rounded.** Reproduced from clean copies.
  8.10, the upgraded table and a fresh 9.0 convert all give 552.88 for the script's 552.89.
  9.0's Hive is `txns.amount * 0.9299999999999999`. The checklist says nothing is needed and
  check(query) says "Nothing to do". 8.10 was no better, so this is no Upgrade regression. It is
  a lasting wrong write that 9.0's convert repeats and that the notes' promise to name wrong
  tables misses. It isn't the stand-in: the Toolbox's stated target is Hive 3, where 0.07 is a
  decimal. Only rows that land on half a cent differ. The literal of more than 15 digits is
  rare. onboarding.compare does catch it where the original table exists. *Where:*
  sqlglot_composer/onboarding/converting.py:1081 (arithmetic writes values alone as Python + - *
  /) and :466 (python_of_literal gives a decimal literal as a Python float). *The fix:* NOT the
  fix as the finder wrote it. I tried unchecked_column("1 - 0.07") on a patched copy. It gave
  `txns.amount * 1 - 0.07`, which is wrong on every row, because an Unchecked piece loses its
  brackets (see missed). What worked: in arithmetic() (converting.py:1081) raise Unconvertible
  when a piece of values alone holds a literal with a decimal point. In bracketed() (:1073)
  raise it too when what is inside became an unchecked_column, so the brackets go into the text:
  unchecked_column("(1 - 0.07)"). In python_of_literal (:466) return None for a decimal literal
  of more than 15 digits. With these three, both of the finder's tables gave the script's rows.
  Name older tables whose script holds such arithmetic.
- **A CASE that names one value twice takes the last WHEN, where Hive takes the first.**
  Reproduced on 8.10, after the Upgrade and on a fresh 9.0 convert: every web order is 'Website
  (old)' for 'Online', and nothing is said. 8.10 was no better. It needs a repeated value with a
  different result, so it is rarer than the others, but a long CASE edited by many hands does
  hold them. WHEN 1 and WHEN 1.0 collide too, as Python takes them for one key: I ran it and got
  'b' for 'a'. *Where:* sqlglot_composer/onboarding/converting.py:1175-1192 (mapped builds a
  dict from the pairs). *The fix:* As proposed, in mapped() at converting.py:1175: keep only the
  first pair of each value. Compare the values as Python keys, not as text, so that 1 and 1.0
  count as one. Tested on a patched copy with the repeated text value: the rows matched. Name
  older tables whose dict holds a key twice.
- **EXCEPT ALL and INTERSECT ALL lose their ALL.** EXCEPT ALL reproduced on 8.10, after the
  Upgrade and on a fresh 9.0 convert: 0 rows for the script's 3, and nothing said. A reconcile
  that says nothing is missing is a bad way to be wrong. I didn't run INTERSECT ALL's rows, but
  the same line drops it. Both are Hive 3 syntax and sqlglot writes both back unchanged. Rare in
  practice, and 8.10 was no better. *Where:* sqlglot_composer/onboarding/converting.py:762-765
  (stack reads distinct only for a UNION). *The fix:* As proposed, in stack() at
  converting.py:762: for an Except or Intersect whose distinct is False, raise Unconvertible.
  Tested on a patched copy: the query is kept as an Unchecked statement with a REVIEWED line and
  gives the script's 3 rows. Name older tables made so.
- onboarding.compare can pass a wrong conversion. For a script that is a query alone, it sends
  the original with CAST(order_ts AS VARCHAR(10)) already turned into CAST(order_ts AS STRING),
  so both sides are wrong alike and it says "passed, every row". The parser fix in the VARCHAR
  verdict should mend it, but hold it with a test of its own.
- A hand-written unchecked_column("CAST({x} AS VARCHAR(3))", x=...) is sent as CAST(... AS
  STRING) on 8.10 and 9.0, though its text is meant to stay as you wrote it. The same parser fix
  mends it (tested).
- The same fault by hand, on 8.10 and 9.0, and worse: WHERE(equals(orders.dt, day),
  unchecked_condition("{a} RLIKE 'x' OR {b} = 1", ...)) writes `orders.dt = '2026-11-10' AND
  orders.channel RLIKE 'x' OR orders.store_id = 1`, so the day's filter no longer holds for the
  second half and every day is read. all_of(...) does the same, and `100 - unchecked_column("{x}
  + 1")` writes `100 - orders.order_id + 1`. No page I searched says to add brackets, and
  Copilot file 07 teaches unchecked_column("{m} DIV 60"). Fix: in _unchecked_tree
  (sqlglot_composer/unchecked.py:625), or where such a piece joins another, put brackets round
  text that is an operator expression. That changes the Hive of tables a Project already has, so
  by reading, the Upgrade's proof that each table's Hive is the same must let it through and
  name the table.
- **The checklist's own step, "Once that one is made, delete this file", stops the Scheduled run
  that writes the table.** Reproduced by following the printed words. The run worked after the
  Upgrade. After the printed call and the deletion, project.check() says "Nothing to do: 2
  tables checked.", and the next run stops at its Build cell with nothing sent. The line also
  promises that project.check() "then says what to run", but it never says to create or write
  the new table. table.remove() on the same file refuses and names the run, so the Toolbox
  already knows better than its own line. 8.10's run worked, so the user breaks production by
  doing what the checklist says. *Where:* sqlglot_composer/onboarding/older_conversions.py:1582.
  *The fix:* As proposed, in _why_not_written (older_conversions.py:1582). In place of "delete
  this file", say in order: create and write the new table; read it in place of the old one in
  whatever loads the old one, naming each run, table and block (remove() already finds them);
  then call project.table("<old>").remove(). The same words, "delete that file", stand in the
  line for a table convert no longer makes (about :1561): change them too.
- project.check() says "Nothing to do" while a Scheduled run needs a table whose file is gone. I
  tried it with an 8.10 run that calls project.load(...) and a 9.0 run that imports the table:
  neither was named, and the 8.10 run stops at its Build cell the next morning. check() should
  name each run that loads or imports a table with no file. This would also have caught the
  finding on deleting the swapped table's file.
- **A Scheduled run sends a write whose ${hivevar:d} nothing sets, and empties the table, though
  convert says write() refuses.** True only in a much narrower case than the title says. The
  finder's cause is wrong: a new run does have the check, in Logic._checked_write
  (saved_tables.py:1958). In a run made on 9.0 I tried each way the how-to teaches:
  today_orders.logic.write(), project.table(...).logic.write(), and a SELECT that reads the
  table. Each stopped with "Nothing sets ${hivevar:d}" and the hivevars= step, and the table
  kept its 4 rows. Only the file's own function, imported by itself (`from tables.mart_dev.x
  import write`), goes round it: it said "worked" and left 0 rows. No page teaches that for
  write, though the example run does import another function, week_totals, that way. 8.10 was no
  better: the same run through project.load(...).write() sent it and left 0 rows with no word.
  *Where:* sqlglot_composer/scheduled_runs.py:560 (build_scheduled_run has no such check); the
  one there is at sqlglot_composer/saved_tables.py:1912-1935. *The fix:* In build_scheduled_run,
  after _set_hand_written_hivevars, run hivevar_problems over each step that writes a Project
  table and wasn't made through its logic. Refuse in a run made in 9.0, and warn in one made
  before it, as _checked_write does. Don't check twice what came through logic.write().
- **One script with named_struct, grouping__id or a HAVING on a SELECT's name stops the whole
  convert call, with a message that names no script, line or step.** Reproduced: named_struct,
  struct, grouping__id, HAVING on a SELECT's name and 01 each stop the call with a bare message.
  No file, line or step is given, and the good script beside it isn't made. 8.10 stopped on the
  same five with the same words, so nothing got worse. But 9.0's change notes now say "Hive the
  Toolbox can't write is kept as it was ... and the tables beside it convert", which isn't so
  here. The Hive is valid, and unchecked_hive(...) takes the named_struct and grouping__id
  statements as they are, so keeping the text works. With one file in the call the user can
  guess; with many they can't. *Where:* sqlglot_composer/sql_builder/core/writing.py:176
  (unsupported_level RAISE, not caught by the conversion) and the bare errors let through by
  onboarding.convert. *The fix:* As proposed: around each statement's conversion, fall back to
  the script's own text, not sql_text(tree), which is what raises, as an Unchecked statement
  with a REVIEWED line. Where that can't be done, refuse in four parts with the file and line.
  Catch RuntimeError too: `total * (cust_id % 3)` stops the whole call with "This is a bug in
  the Toolbox" (see missed).
- `total * (cust_id % 3)` in one script stops the whole convert call, on 8.10 and 9.0, with
  "sqlglot_composer wrote Hive that doesn't read back the same. This is a bug in the Toolbox",
  naming no file or line, and the good script beside it isn't made. With the bracketed() fix
  above it converts and gives the script's rows.
- **A script that adds rows and then removes repeats (INSERT INTO t; INSERT OVERWRITE t SELECT
  DISTINCT * FROM t) is stopped with a step that doesn't fit it.** Reproduced. 9.0 stops and the
  Upgrade names the table, which is better than 8.10: its table silently never gained the new
  row, 9 rows for 10. But the only step ends "That fits only if ... reads no other rows of the
  table", which this pattern never meets, and no other step follows. The pattern is one of the
  most common in sloppy Hive, so the user is left with none. The UNION ALL form converts and
  gives the script's rows on each of three runs. *Where:*
  sqlglot_composer/onboarding/script_events.py:1378. *The fix:* As proposed, in
  _fix_by_reading_its_query (script_events.py:1378): where the later write overwrites the table
  and reads the rows it held before, print FROM (SELECT <the table's columns> FROM t UNION ALL
  <the first SELECT>) m in place of the step that doesn't fit. Change the same sentence in
  CHANGES.md. Hold it with a test that converts the printed form and compares rows over two
  runs.
- **When the scripts are no longer where 8.10 read them, every converted table gets a line with
  no step but RIGHT_AS_IT_IS.** Reproduced with one table. With the script moved away the line
  says only that it "isn't where admin/removed/.../batch.md says" and offers RIGHT_AS_IT_IS.
  With the script put back, check(query) at once names the real fault (each run adds its rows
  again). Neither the line nor how-to 28 says that putting it back works. The full path is in
  batch.md, so a patient user could find it. Scripts read from an inbox or download folder do
  get tidied away, and 8.10 kept no copy. The danger is that the only step offered silences the
  check on a table that is wrong. Nothing changes in what a run writes. *Where:*
  sqlglot_composer/onboarding/older_conversions.py:320. *The fix:* As proposed, at
  older_conversions.py:320: give the path batch.md holds, and say "put the script back there, or
  a copy of it in <that batch's folder>/scripts/, then run project.check() again". By reading,
  _path_of looks in scripts/ first, so the copy works too where the old folder is gone. Gather
  the tables of one missing script, or one missing folder, into one line. Add a sentence to
  how-to 28, step 5.
- **A right table is said to be wrong: "fee is a decimal(2,1) here and a double there".**
  Reproduced. The original's DESCRIBE in the same warehouse says decimal(2,1), and check(query),
  which had the query to ask with, still says "double there". Hive 3, the Toolbox's stated
  target, types 1.5 as a decimal, so it isn't the stand-in's quirk. It is narrow. Of six CREATE
  TABLE ... AS shapes I ran, only a bare decimal as a column (`0.0 AS adj`, `1.5 AS fee`) gave
  the false line. `total * 1.07`, coalesce(total, 0.0), a CASE of decimals, an int and a double
  cast gave none. The line's own way out, RIGHT_AS_IT_IS = True, settles it, and no row changes.
  *Where:* sqlglot_composer/onboarding/older_conversions.py:811-812 (with no DESCRIBE kept, the
  type guessed from the query stands in for the original's, and a decimal literal is guessed a
  double). *The fix:* In _other_types (older_conversions.py:811), don't let a type guessed from
  the query stand in for the original's where the column is a bare literal with a point: leave
  it untold. With query given, DESCRIBE the original as is already done for tables with no
  CREATE TABLE. No need for "seems to" wording once that is done.
- **Left by 92** (coordinator, 2026-12-26): for a History table made again that gained a column before its
  rows were written again, `project.check(query)` gives an ALTER that works, then a copy that reads the
  new column of the original, which hasn't got it: it stops at its first query, with nothing changed. In
  `older_rows.py`, the copy leaves out, as NULL, a column the original lacks, and the test runs the
  printed lines. And the line `promote()` gives for a Scheduled run that takes `table_reference(...)` is
  run by a test as printed.

## Done when

- `tests/converted_scripts.py` holds each script, and its oracle gives the script's rows, or a
  Decision or a REVIEWED line says what to look at.
- For each wrong-rows fault, a table converted by 8.10 (`tests/converted_by_8_10/`) is named by
  `project.check()`, and the lines it prints, run as printed, give the script's rows.
- A table that is right is named by none of it: the frozen Projects and the Example projects get
  no new line.
- The Hive corpus changes only where a fault above was in it.

## Files

- `sqlglot_composer/onboarding/converting.py`, `older_conversions.py`, `older_rows.py`, `script_events.py`, `conversion.py`, `comparison.py`
- `sqlglot_composer/sql_builder/core/writing.py` (the Hive parser's types), `sqlglot_composer/unchecked.py`, `sqlglot_composer/scheduled_runs.py`
- `sqlglot_composer/project.py`: the two new lines of `check()` alone, as ticket 92 changes the rest
- `tools/copilot_sources/` (file 07) with `copilot/` written again, the how-to on Unchecked pieces, `worked_examples/how_to/28_*.py` step 5, `CHANGES.md`

## Comments

- **Tests (2026-12-26).** 83 tests fail on the code before, each as the behaviour is missing. The seams: `convert`, its write()s run beside the script by the oracle (`tests/test_convert_misreads.py`); and a Project 8.10 made, upgraded and read by
  `project.check()`, each line it prints run as printed (`tests/test_older_conversions_misread.py`, on the new `converted_by_8_10/misread.json`, 13 wrong tables and 8 right ones). The two new lines of `check()` are in `test_project_check.py`, the unset
  variable in `test_build_run.py`, the renamed table's steps and one lost script's two tables in `test_older_conversions.py`, and the docs in `test_docs_on_9.py`. The verifier's fixes, on a scratch copy, pass 25 of the 34 convert tests that fail; the
  other nine are the kept statements, the step for repeats, and 1 beside 1.0. Those fixes also keep a write's ORDER BY with no LIMIT whole, which a test that passes now holds. The oracle (`by_place_hive.py`) now cuts a cast to VARCHAR(n) or CHAR(n),
  works typed decimals out exactly, runs EXCEPT ALL and INTERSECT ALL, and answers a compare. Not tested: the words of `CHANGES.md`, and "delete that file" for a table `convert` no longer makes, as no 8.10 Project held gives that line. Outside Files:
  `tests/workers.py` lists the new fixture.
- **Implementation (2026-12-26).** Every fix above is built but one, and all the tests phase's tests pass; what is left of those runs is snapshot errors, for the new Hive and messages. What the ticket left open: a statement sqlglot reads and can't write (NAMED_STRUCT,
  STRUCT), or that stops the Toolbox with an error of its own (`grouping__id`), is kept in the script's own words, only its tables named as in dev; where one write() stacks or folds it, its table is left out and named, and the others convert. HAVING on a SELECT's name is
  written as the calculation it names. `01` is 1, but `PARTITION (month=01)` keeps '01'. A decimal Python would write as 1e-05 stays as typed too. A bare `1.5 AS fee` needs no DESCRIBE: a decimal column that holds the number typed is right. For repeats, the step prints the
  table's rows UNION ALL each INSERT's SELECT. `scheduled_runs.py` keeps what `statements()` prints, so a run made before 9 isn't warned twice, as `saved_tables.py` isn't in Files. An Unchecked piece is named only where brackets change how Hive groups it.
  **Not built:** the test of `promote()`'s line for a run that takes `table_reference(...)`. That line came with ticket 92, and this branch starts before 91 and 92 merged: `older_rows.py` and `project.py` will meet 92's changes in the merge.
  **A test I changed:** `test_the_notebook_papermill_saved_of_a_past_run_is_not_named` gave the run's own notebook papermill's mark, which `is_saved_output` says is still the run, as `remove()` reads it. It now checks that that one is named, and a copy beside it isn't.
  I added tests for a gained column's copy, the own words after a WITH and a USE, a table left out, and `month=01`. How-to 28 had `convert` in backticks, which `test_how_tos.py` already refused. Outside Files: `docs/main/how_to.html` and `examples.html`, by their tools.
- **Review fixes (2026-12-26).** `_beside` is `_names_beside`, which gives names, so no TypeVar; `_in_plain_words` is `_tree_to_compare`; `_untold` is `_no_columns_of`. `check()`'s lines of a run read its code with `upgrade_runs.run_trees`,
  `upgrade_tables.modules_read` and `upgrade_tables.tables_loaded`, so a run's `project.table_reference(...)` of a table with no file is named too, and its `project.table(...)` no longer is (below). A number typed with a point is held beside the original's type
  first, where DESCRIBE told it: an int or a string there is named, a decimal or a double that holds the number isn't. Where the original isn't told and the file's type cuts the number, the original is asked by DESCRIBE, no more called a double.
  The papermill test is two: the copy of a past run isn't named, as the tests phase had it, and the run's own notebook is.
  Declined or left, each with why:
  - *`_without_quoted` made one function in `shared.py`:* it holds, but `shared.py` and `docs/agents/standards.md`, whose table needs the row, aren't in Files. Left for the maintainer.
  - *`tables_loaded` reads no `project.table("...")`,* as 8.x had none: adding "table" beside "load" there is one word in `upgrade_tables.py`, which isn't in Files. Left for the maintainer.
  - *The scripts in `tests/converted_scripts.py`:* that file is what runs a script beside its Conversion, and holds no script. `test_convert_events.py`, `test_convert_work_scripts.py` and `test_convert_made_scripts.py` each hold their own, and so does `test_convert_misreads.py`, run by its oracle.
  - *`promote()`'s line for a run that takes `table_reference(...)`:* 92's line isn't on this branch, so its test is owed once 92 and this ticket are merged.
  - *The run's own notebook with papermill's mark isn't named:* papermill can save over it, and the scheduler runs it again the next day, so it would stop. `is_saved_output` said so before this ticket.
  - *File 07's Objective:* the file is 8,992 characters of its 9,000, and with "someone else wrote" back it is 9,011. The line under it still says "when the user pastes Hive or has scripts to convert".
- **Finish (2026-12-26).** `tests/sqlglot_checks/`, which no phase had run whole, found an f-string handed to sqlglot in `converting._tables_to_rename`: it now builds the name with `name_in_hive`, and the tests of the script's own words pass on it. The same file still
  fails one test, `test_only_the_edition_files_read_hive_or_name_its_dialect`, for `dialect="hive"` in `converting._cast_columns`. Ticket 90 wrote that line, and `toolbox-9` holds it too, so it is left for the maintainer. No beginner reader's report is in this worktree.

## Answer

convert gives the script's rows for each shape above, or keeps the smallest right piece as Hive, and `project.check()` names each table an older convert made with the same fault.

1. **Casts.** `CAST(x AS VARCHAR(n))` and `CHAR(n)` keep their length, in converted columns, in Hive kept whole, in an `unchecked_column` and in the original a compare sends.
2. **Kept as Hive, with a REVIEWED line where the whole query stays:** a bracketed piece inside a calculation, `NULLS FIRST` and `NULLS LAST` against Hive's default, `LAST_VALUE` with no frame, `EXCEPT ALL` and `INTERSECT ALL`, and arithmetic on decimals typed in the script.
   A CASE that names a value twice takes its first WHEN, with 1 and 1.0 one value.
3. **A statement convert can't write** (NAMED_STRUCT, `grouping__id`) stays in the script's own words, its tables named as in dev. Where one `write()` would stack or fold it, its table is left out and named with its file and line. The others convert. A script that adds rows and then
   takes out the repeats is told what to read in the table's place.
4. **Older tables.** The Upgrade and `check()` name each table with one of these faults, and the call that makes it again. A script moved since is one line, with where to put it back. A number typed with a point is no more called a double. A History table's copy gives NULL for a
   column the original lacks.
5. **Runs.** The line for a renamed table creates and writes the new one, moves each reader over, then calls `remove()`. `check()` names each run that needs a table with no file. A `write()` imported from a table's file is refused for a variable nothing sets, or warned about in a
   run made before 9.
6. **Unchecked pieces** keep the Hive they give today. `check()` names each that needs brackets, with the line it sends, and the docstrings, how-to 03, Copilot file 07 and `CHANGES.md` say to write them.

Done when:

- **Each script gives its rows, or a Decision or REVIEWED line:** holds on sqlglot 30.23.0. The scripts are in `tests/test_convert_misreads.py`, not `converted_scripts.py`, as the Comments say.
- **Each table 8.10 converted wrong is named, and the lines, run as printed, give the script's rows:** holds, in `tests/test_older_conversions_misread.py`. 13 wrong tables are named, and the lines of 11 are run.
  The oracle can't show the other two: a float holds neither number of one, and the other is a query alone, with no original to hold beside it.
- **A right table is named by none of it:** holds. The 8 right tables there get no line, both Example projects say "Nothing to do", and the frozen Projects of 8.10 and 8.13, upgraded, get only their KIND Decisions.
- **The Hive corpus changes only where a fault was in it:** holds on 30.23.0, where no line of it changed. At 30.34.0 it waits on the whole suite.

The ticket stays open for these:

- **The whole suite hasn't run,** at the pin or at the newest sqlglot. It runs once, after this wave is merged, and writes the snapshots. Until then each test that shows new Hive or a new message ends in "doesn't know". Of the tests near the change, the finish saw no other failure but
  ticket 90's above. Its run of nine other convert test files was cut off by its time limit at about 93%, with no failure by then.
- **`promote()`'s line for a run that takes `table_reference(...)`** has no test that runs it as printed. Ticket 92 wrote the line, and isn't on this branch.
- **No beginner reader has run,** though `convert`, `check()`, three docstrings and two how-tos have new words.
- **Two edits outside Files,** in the Review fixes above: `_without_quoted` in `shared.py`, and "table" beside "load" in `upgrade_tables.tables_loaded`.

### After the merge (2026-12-26)

- **Its leftovers are done:** `_without_quoted` is `shared.without_quoted`; `tables_loaded` reads
  `project.table(...)`; `promote()`'s line for a run that takes `table_reference(...)` is run as printed in
  `tests/test_after_the_upgrade.py`; and the type of a cast is read by `writing.py` alone.
- **The conversions tester's scripts, replayed on 8ec19efb:** of 18 cases 14 gone, 3 told, 1 left in other
  shapes. 25 new finance and ops scripts, all right; 69 of 72 small ones, the other 3 one fault. Of 27 right
  tables in the main Project none was named. Five findings, all fixed, each with a table frozen by 8.10
  or a test:
  - **A cent off, unsaid:** `CREATE TABLE ... AS SELECT CASE ... THEN 0.015 ... END AS rate` was made with a
    double, where Hive has a decimal(3,3). convert now gives a number typed with a point Hive's decimal,
    by its digits, and what is worked out with it Hive's too, a `/` among them. A column that asked for
    its type for that reason alone, such as `COALESCE(price, 0.0)`, asks no more. `check(query)` names
    such a table of 8.10's.
  - **False alarms:** a cast to VARCHAR(n) whose value is never longer; a constant with a sign or a
    calculation called a double; a prod notebook that was only run and saved, said to be edited; and a
    `%` in a function, said to be sent without the brackets sqlglot writes.
  The one who tried to refute them caught two faults in these fixes: a cast that a VARCHAR(n) column cuts
  too was passed over even where DISTINCT or a UNION compares the rows first, and a list of rates by
  UNION ALL wasn't named. Both are frozen by 8.10 in `tests/converted_by_8_10/misread.json`.

### The review of those fixes (2026-12-26, on ed256046)

Two of four reviewers tried to break them, on 40 new finance scripts and on small 8.10 Projects. What they
found is fixed, each with a test or a table frozen by 8.10:

- **INSERTs stacked in one write() cut a value** (as in 8.10): a COUNT beside 0.0125 is NULL, as Hive's
  UNION ALL gives both a decimal(4,4). Each value is cast to its column's type where the stack's would cut
  one, and check() names such a table of 8.10's.
- **A UNION's column took one branch's type** (as in 8.10): Hive's rule now, or a Decision.
- **Three slips of the day's own fixes:** a table whose decimal is too narrow for a number typed was named
  no more; a cast after a `*` was held beside another column; and YEAR, MONTH and DATE_FORMAT cast to their
  own length were called cut.
- **An old run was refused for a tag it never sends:** the refusal is now where the Hive is sent, by
  run_execute, and only for Hive that holds the tag. to_hive, show_hive and a run that fills the tag in
  itself go on, with a line that warns.
- A table's file that waits for threads that load tables no longer hangs. A line added beside connect(...)
  in a prod notebook is an edit again.
- The judge of these fixes found three things left, fixed too: `run_tables()` in an old run refused a table
  for a tag its Hive doesn't hold; a thread's import of a table stopped while another loaded one; and
  `remove()` stays as strict for two tables that load each other, as a run may write every table and name none.
- **Fewer types to ask for.** `ROUND(SUM(amount) * 1.07, 2)` had a type before the day's fixes and asked for
  one after them. The typer has Hive 3.1.3's rules for a decimal beside a whole number, a `/`, ROUND, FLOOR and
  CEIL now. Of 48 everyday formulas, 3 ask for a type, where 21 did.

