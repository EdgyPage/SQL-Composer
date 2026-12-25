# What the Upgrade says of a converted table, and what its lines do

Type: task
Status: resolved
Blocked by: 74, 75
Size: M

## Question

The first messy round (ticket 82) converted 156 scripts with 8.10, upgraded, and compared rows
with the scripts' own. Some printed lines, followed as printed, leave a table empty or wrong;
some wrong tables are not named; and two faults in types are in 9.0's own convert.

## Settled

By the coordinator, 2026-12-25.

- **A printed line is run by a test as it is printed,** for each kind of table it can be printed
  for (with a Key, a History table, other columns, other Partitions, a prod copy), and gives the
  script's rows.
- Nothing is dropped before everything after it has been built.
- Where a type can't be known, convert asks: it never takes a literal's type for a column's.
- `project.check(query)` compares a converted table's own DESCRIBE with its file, and its file's
  types with the original's.

## What was found

Each run by a tester on a messy Project made with 8.10 itself, and run again by a second who tried to refute it, but where it says otherwise.

- **The code project.check() prints to refill a History table that has a Key empties the table,
  then stops.** The Upgrade names the table ("each run adds its rows again"). Its call works and
  writes key=["region", "dt"]. The code it then prints, run as printed, first sends
  admin.drop_partitions(table, where=at_least(table.dt, "")) and then stops at its last line:
  "GuardRefused: INSERT_OVERWRITE(region_day_team_x) can't show that each row it writes has a
  Key (region, dt) of its own: region_day declares no Key". The table is left with no rows,
  every past day gone. A comment in that code says "This stops here, with nothing changed, if
  the original can't be read". It happened for each keyed History table I carried out:
  alter_drop_into, alter_drop_old, keyed_history, tag_env_partition, dynamic_other_name.
  *Where:* sqlglot_composer/onboarding/older_rows.py:241 (_copy_of_the_original writes
  INSERT_OVERWRITE(table) with no opt-out, after the drops it adds above). *The fix:* The
  finder's fix is right, and I tested it: build copy = statement(INSERT_OVERWRITE(table,
  unproven_key=True), ...) above the drop, then send the drop, the settings and copy. All 7 rows
  came back, and project.check(query) then said nothing more of the table. It belongs in
  _copy_of_the_original in sqlglot_composer/onboarding/older_rows.py, which also serves the prod
  copy. Hold it with a test that runs the printed code for a table with a key=.
- **Money loses its cents: NVL/COALESCE(ROUND(..) or CAST(..), 0) becomes an INT column, and
  neither the Upgrade nor project.check(query) says so; 9.0's convert still does it.** 9.0's
  write() saves the same cut numbers. The Upgrade says nothing, and project.check(query), which
  has just had the original's DESCRIBE (double, decimal(10,2)), passes the table as right. 9.0's
  own convert of a CREATE TABLE .. AS, or of a query alone, still writes "gross": "int" with no
  Decision and no line, and its write() cuts the cents too. For an INSERT into a table it can
  DESCRIBE, 9.0 takes the original's types and is right. *Where:*
  sqlglot_composer/core/calculations.py:666 (fill_null: with the column's type unknown, the type
  is the literal's alone, 0 -> int); sqlglot_composer/onboarding/older_conversions.py:627
  (faults() never compares the file's types with the original's). *The fix:* Mend the root, not
  only convert: in fill_null (sqlglot_composer/core/calculations.py), when the column's type is
  unknown, keep the value's type only if the value is text, else None. I patched a copy that
  way: gross and biggest each got a COLUMN_n_TYPE Decision and no cents were lost. For older
  tables, faults() can name a column whose file type is a whole number where the original's
  DESCRIBE has a double or decimal. That line also needs finding 3's drop and create: I
  converted such a table again, its file then said double, and write() still saved 74 into the
  int column.
- **Following the lines for a table with other columns leaves the wrong rows and calls it
  settled: nothing says the dev table must be made again in the warehouse.**
  project.check(query) names it rightly, and its call writes the file again as (kind, note, n).
  The warehouse table is still (note, kind, n), so the printed project.table(..).write(execute)
  fills it by position and every value lands where it was: still wrong. project.check(query)
  then says nothing more of it. Where the number of columns differs, the printed code stops at
  the warehouse instead: several_into, null_cols, group_alias, partition_exprs, type_narrowing,
  like_table ("Hive refuses 3 columns .. for 6"), as 8.10's create step had made those tables
  with its _c0-style columns. No line says to drop and create the dev table. *Where:*
  sqlglot_composer/onboarding/older_rows.py:192 (_one_write) and :218 (_copy_of_the_original)
  take it that the warehouse's table has the new file's columns. *The fix:* Tested:
  table.change(execute, drop_table=True), then table.create(execute), then write(execute) gave
  the original's rows in both cases, and also mended finding 8's table. Print those two calls
  before the write when the file made again differs from the replaced one in column names,
  order, types or Partitions. For a History table, use the same two calls in place of the
  drop_partitions line. Comparing each converted table's DESCRIBE with its file in
  project.check(query) is a good second step, as it already asks the warehouse for each Saved
  table's file format.
- **year(..) in a query convert keeps whole as Hive goes into a TINYINT column.** The same in
  9.0. The Upgrade and project.check(query), which has the original's DESCRIBE with y int, say
  nothing. 9.0's own convert of a CREATE TABLE .. AS of that query still writes "y": "tinyint",
  with no Decision for the type. *Where:* sqlglot_composer/onboarding/converting.py:3991 and
  :4016 (typed_selected_columns takes sqlglot's TINYINT for a date's parts). *The fix:* In
  _HIVE_TYPES (sqlglot_composer/onboarding/converting.py) give TINYINT and SMALLINT as "int": a
  real tinyint column read as int loses nothing. Older tables can be named by the type check in
  finding 2.
- **Two INSERT OVERWRITEs of two fixed days: a day whose SELECT gives no rows keeps its old
  rows, and the Upgrade doesn't name the table.** 9.0's write() leaves it too, and the Upgrade
  and project.check(query) say nothing of the table. 9.0's own convert of the same script does
  say it: "if one of its SELECTs gives no rows, your script empties the Partition it fills, but
  write() leaves its old rows there", with the lines to run before each write(). *Where:*
  sqlglot_composer/onboarding/older_conversions.py:627 (faults() leaves out what script_events'
  _line_of_no_rows finds). *The fix:* Don't put it in faults(). A fault prints the call that
  makes the table again, and 9.0's convert makes the same write(), so following it changes
  nothing and then calls the table settled. Add a note of its own to the table's line, reusing
  _line_of_no_rows from script_events.py with its drop_partitions calls, ended by RIGHT_AS_IT_IS
  = True.
- **A right table is called wrong, and following its line breaks it: CREATE TABLE .. PARTITIONED
  BY (dt) AS SELECT.** As upgraded it is still right, but the check says "it keeps rows your
  script takes out .. write() replaces only the Partitions it fills". That is false, and the
  same line goes on to say "Its write() replaces every row". The call makes the file again with
  partitioned_by=["dt"], while the warehouse table has none, so the printed code and the next
  night's write() both stop at the warehouse ("Hive refuses 3 columns .. for 4"). *Where:*
  sqlglot_composer/onboarding/older_conversions.py:693 (_partitions_kept looks at the script's
  Partitions, not at whether the table's file has any). *The fix:* As proposed, at the top of
  _partitions_kept in older_conversions.py: return nothing when the file's write is an INSERT
  OVERWRITE with no PARTITION. I tested it on a copy and the false line went. With finding 3's
  drop and create, making the table again also works: I ran those calls and the rows matched.
- **The call the Upgrade gives makes an Unchecked write that a strict-mode warehouse refuses.**
  The Upgrade says it wasn't checked and gives a call. That makes write() an Unchecked INSERT
  OVERWRITE .. PARTITION(dt), which fills dt from its rows, and nothing sends
  hive.exec.dynamic.partition.mode=nonstrict. Once REVIEWED = True, a warehouse in Hive's
  default strict mode refuses it: "Dynamic partition strict mode requires at least one static
  partition column". No line says so. Any script with two fixed days that is kept whole, such as
  for a NOT IN (SELECT ..), sends the same kind of write. *Where:*
  sqlglot_composer/saved_tables.py:599 (the setting is sent only when kinds.kind(each) ==
  kinds.WRITE, which an Unchecked statement never is). *The fix:* As proposed: when convert
  stacks fixed Partitions into an Unchecked INSERT .. PARTITION(dt), write the two SET lines
  into the file's session_settings(). That covers write(execute) and shows in the file the user
  is asked to review.
- **A Final query over a staging table: the check says its script "has changed since it was
  converted", though nobody touched it.** "tables/mart_dev/busiest.py wasn't checked .. its
  script, busiest.hql, has changed since it was converted." The archived script is byte for byte
  the one converted. No call is given, so the user looks for an edit that was never made and has
  no way to have it checked but by hand. *Where:*
  sqlglot_composer/onboarding/older_conversions.py:271 (8.10's statement.hql for a Final query
  has the staging table folded into a WITH, which is no statement of the script). *The fix:* In
  _check_writes_are_there (older_conversions.py), skip a table whose original is None, that is,
  a query alone. The test of each statement's first words just before it still catches an edited
  script. Tested on a copy: the table was then read, and nothing was said of it.
- Converting a table again over a file whose column types were wrong doesn't mend the table, and
  nothing says so. Script: INSERT OVERWRITE TABLE team_x.money SELECT o.region,
  COALESCE(ROUND(SUM(o.amount) * 1.07, 2), 0) AS gross. 9.0's convert, run again with
  query=query, writes gross as double, but the warehouse column stays int, so write() still
  saves 74 for 74.9. As the Upgrade had named no fault, there is no 'was made again' line
  either.
- 9.0's convert types a text column as int: COALESCE(GET_JSON_OBJECT(o.region, '$.a'), 0) in a
  CREATE TABLE .. AS gives "int" with no Decision, so text that isn't a number would be saved as
  NULL. SUM(NVL(ROUND(amount, 2), 0)) gives bigint. Same root as finding 2, fill_null. I read
  the types from the files convert wrote; I didn't write rows for these.

## Seen by the builders of 74 and 75, and part of this ticket

- **A query kept whole is typed by sqlglot, not by Hive.** `typed_selected_columns` tells, with no
  Decision, one date less another as a date, a text plus 1 as an int, and a UNION ALL's column as its
  first SELECT's type, so an int stacked on a double loses its fractions. Use
  `hive_types.calculated_type` and `aggregate_type`, now the one place for it, and ask where Hive's
  type can't be told.
- **A script that sets one variable twice** (`SET hivevar:a=1; SET hivevar:b=${hivevar:a}; SET
  hivevar:a=2;`) converts with `a=2` alone, so `b` becomes 2 where Hive had 1: wrong rows, nothing said.
- `SET hive.exec.parallel;` only shows a value in Hive, and converts to a line that empties it.
- `SET hivevar:p=/data/*/part;`, an unquoted folder, stops convert with sqlglot's own error.
- **SUM and AVG of a decimal still ask for a type** Hive's rule tells (SUM adds 10 to the precision, up
  to 38; AVG adds 4 to both, within 38): read Hive's own rule, as 75 did, and tell it.

## Done when

- Every script of the first round's folder for converted tables passes from a clean copy.
- The oracle in tests/converted_scripts.py holds each of these scripts.

## Files

- `onboarding/older_rows.py`, `onboarding/older_conversions.py`, `onboarding/converting.py`, `onboarding/conversion.py`, `core/calculations.py`

## Comments

- 2026-12-25, built. Each claim was run first, with the testers' own 8.10 Projects and in a test that failed on the code before. `tests/test_older_conversions_messy.py` upgrades a Project 8.10 made of 16 of their
  scripts (`tests/converted_by_8_10/messy.json`), runs each printed line as it is printed, for a table with a Key, a History table, other columns, other types, a query kept whole and three prod copies, and compares
  the rows with the script's. The same scripts converted today are held by the oracle. The testers' 156 were upgraded again with this code: each line followed gives the script's rows, but for what is listed below.
- The rows' code: all that can stop stands above the first line that takes a row out. The copy of the original is built first, `unproven_key=True` where the table has a Key, and it reads the original's columns, not a
  count, so a column that is gone stops it. Where the new file gives other columns than the one before, `admin/log.csv` keeps those, and the code is `table.hive()`, which builds each Statement,
  `change(drop_table=True)`, `create()`, then the write or the copy. A write into the old columns no longer ends the line. While a type, a Script tag or REVIEWED waits, no code is given: it would drop the table too soon.
- The line that names a wrong table no longer prints that code: only the file made again tells its columns. The call prints it, and `project.check()` after it.
- `project.check(query)` names a type that cuts a value, or keeps what the original rounds, and a column the file lacks because the INSERT lists the others. It asks DESCRIBE of an original where only that tells, and
  of each converted table itself: one with other columns than its file is named, with what to run.
- A note, no fault, for what `convert` makes the same today: two fixed days with a SELECT of no rows, and a SUM(CASE .. THEN 1 END) written as a count.
- `converting.py`'s typer of a query kept whole follows `hive_types`; SUM and AVG of a decimal are told. A SET value set twice, `SET name;`, a folder with `/*`, and a SET line that ends in a comment are read as Hive does,
  and an 8.10 table that follows the wrong value of one set twice is named. An Unchecked write whose Partitions its rows fill has the two SET lines in its `session_settings()`.
- **Not borne out as written:** ticket 75 had already mended `fill_null`, so today's convert asked for the type of `COALESCE(ROUND(..), 0)` and of `COALESCE(GET_JSON_OBJECT(..), 0)`; only the Upgrade's half was left.
  A wrong table was already named "waiting" in the types' finding where no compare had matched; it was silent once its order was known.
- Near relations, fixed the same way: a CREATE TABLE .. AS with INSERTs after it takes the types of its own query, as Hive gives them; several INSERTs kept whole took the first one's types; a table made again whose file
  before gave other columns is said, whoever made it.
- Left: a converted table that differs from the original only because that rounds a fraction is named though its rows may be the same (`age_txt + 1` in an INT column), unless an older compare matched; two tables that
  read each other (`two_loop`), where `convert`'s line on reading the original stands; and in a Project no Toolbox before 9 made, no converted table is compared with its DESCRIBE, as `upgrade_driver.py` looks at none.
- Outside Files: `shared.py`'s `QUOTED_OR_COMMENT_IN_SET` is public; two phrases of `docs/clean-branch-readme.md`; `tests/workers.py` has the new fixture; `by_place_hive.py` answers a SELECT, cuts to a whole number's type
  and knows YEAR.
- For the whole-suite phase, which writes `tests/snapshot/known.txt`: the lines above, and the Hive of the new tests.
