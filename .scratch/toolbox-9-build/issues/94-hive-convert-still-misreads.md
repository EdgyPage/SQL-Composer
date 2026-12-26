# Hive convert still misreads, and the tables it left in 8.10

Type: task
Status: open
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
