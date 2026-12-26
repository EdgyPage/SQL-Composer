# Values and types a Conversion loses

Type: task
Status: resolved
Blocked by: 84, 85, 86, 87
Size: L

## Question

From the review of tickets 72 to 88 (2026-12-25): four reviewers, then one who tried to refute
what they found and ran it. All twelve findings stood; these five are of convert.

## Settled

By the coordinator, 2026-12-25.

- In this order: wrong rows with nothing said come first.
- Where a type can't be told, convert asks. A type that waits on a Decision is untold for every
  table after it.
- The Hive stays small: a cast or a value is written in only where leaving it out would change a
  row.
- `tests/converted_scripts.py` holds each script here, run by its oracle.

### 1. converting.py:4524

**The fault.** Wrong rows, nothing said: a folded staging table takes the variable's last SET
value. I ran three shapes through tests/converted_scripts.py's oracle: SET hivevar:a=1, a temp
table, SET a=2, INSERT; the same with a hiveconf and a stage table dropped at the end; and a
temp table read by another temp table. Each time the script leaves 5 rows and mart_dev.f_mart
holds 1, and no printed line mentions it. With two temp tables for days 23 and 24, both WHEREs
read ${hivevar:d}, the file sets it to 2026-09-24, and every day-on-day difference is 0. Of the
two ways to fold, ScriptEvents._fold_rows writes the fill's own SET values in and fold_staging
doesn't. By reading, _set_values compares pieces[1:] alone, so the Upgrade doesn't name an older
table made this way.

**The fix.** In fold_staging, write into the staging query each variable whose value at the
writer differs from its value at the reader, before fold_rows_into. Do it by the rule
_with_own_values already has, its refusal too. Move that rule to where both can call it, taking
the two sets of values, rather than writing a second one. A staging table folded into another
staging table must keep the first writer's values. In _set_values, also compare each statement
in piece.folded with the first piece's values, for the variables its text reads, so
project.check() names an older table. Tests first, in the oracle: the three shapes above, the
two-day one, and a reader kept whole. CHANGES.md:475 is then true. Add that a staging table
keeps the value it was filled with.

*Where:* sqlglot_composer/onboarding/converting.py:4524 (fold_staging);
sqlglot_composer/onboarding/older_conversions.py:1035 (_set_values); CHANGES.md:475

### 2. conversion.py:955 and :580

**The fault.** The placeholder "string" of a column whose type still waits is passed to later
tables as a type that is known. Run: stage.s AS SELECT id, d % 20 AS q; mart.t AS SELECT id,
MAX(q) AS q FROM stage.s; mart.u AS SELECT MAX(q) AS top FROM mart.t. s_stage asks for q's type,
while t_mart is written "q": "string" and u_mart "top": "string", with no Decision and no line.
SUM(q) of an undecided price / rate is written "double". Answering s_stage's Decision changes
neither file, so the later MAX goes by text and 9 beats 10. As the type counts as told, DESCRIBE
isn't asked for it either.

**The fix.** Have _known_types give "" for a column whose type in the file is a COLUMN_n_TYPE
Decision still None, not the "string" beside it. A later table's Statement takes its types from
the imported table too, so conversion_columns must treat an output that reads such a column as
untold (""), whatever type the Statement gives it. The later tables then ask, or take DESCRIBE's
type. Tests: the three-table script gives a Decision in each file, SUM of an undecided quotient
asks, and a file kept from an earlier convert with an open type Decision does the same.

*Where:* sqlglot_composer/onboarding/conversion.py:955 and :580 (types from _known_types);
sqlglot_composer/onboarding/scripts.py:241 (conversion_columns)

### 3. script_events.py:1280

**The fault.** Rows folded into a WITH lose the cast to the staging table's own column types.
Run: stage.s (order_id BIGINT, half BIGINT) filled with amount * 0.25, read into mart.f, filled
again with amount * 0.75, read into mart.g. The script leaves 3, 12 and 17 in mart.f, and
mart_dev.f_mart holds 3.75, 12.5 and 17.5. The printed line says only that the query "is in the
WITH of mart_dev.f_mart instead". It is older than these tickets, and needs a staging table
filled twice whose types cut a value.

**The fix.** In _fold_rows, where the script's CREATE TABLE or DESCRIBE gives the staging
table's types (self._kinds_of(table)), wrap each selected value in CAST(... AS <that type>),
keeping its name. Leave out the cast where the value's type is told and is the same, so the Hive
stays small. fold_staging takes only a CREATE ... AS or an INSERT it proposes itself: do the
same there for an INSERT whose table has a CREATE. Test: this script in the oracle, and one
whose types agree, which must come out with no CAST.

*Where:* sqlglot_composer/onboarding/script_events.py:1280 (_fold_rows)

### 4. converting.py:4142

**The fault.** Two types told wrongly in a query kept whole as Hive, both from ticket 87's
typer. TRUNC(x, 1) of a double and TRUNC(d, 1) of a decimal are written "string" with no
Decision, and SUM(TRUNC(d, 0)) "double", since sqlglot reads the numeric TRUNC as the class it
has for a day's. The amounts are then saved as text and compared as text. In a query convert
doesn't keep whole, the same TRUNC asks. And CAST(x AS DECIMAL) stops convert with
"create_table(t_mart): c's type 'decimal' isn't one create_table can use", a call the user never
made; in a query not kept whole it becomes a Decision.

**The fix.** Take exp.TimestampTrunc out of _TYPES_WHATEVER_READ and type it in type_of:
"string" where the value it reads is told as text, a date or a timestamp, and None, so convert
asks, for a number or an untold value. In _type_alone, give a CAST to a bare DECIMAL its sizes,
decimal(10,0), as hive_types._decimal_digits already reads it; a function in hive_types.py that
writes a type with its sizes is the place. Tests, each in a query kept whole: TRUNC of a double,
a decimal and a day, SUM and MAX of a numeric TRUNC, CAST AS DECIMAL and CAST AS NUMERIC.

*Where:* sqlglot_composer/onboarding/converting.py:4142 (_TYPES_WHATEVER_READ) and :4294
(_type_alone)

### 5. converting.py:4245

**The fault.** COALESCE(big, 0.0) of a decimal(24,2) is written "double" with no Decision, and
so are COALESCE(SUM(big), 0.0), CASE WHEN ... THEN d ELSE 0.0 END and IF(..., d, 0.0), in a
query kept whole and in one that isn't. Ticket 75 read in Hive 3.1.3's source that a number
typed with a point is a decimal, and made price * 1.5 ask for that reason. Ticket 87 settled
that convert "never takes a literal's type for a column's". A double holds 15 to 17 digits, so
only a large total is cut, and only in a table made by a CREATE ... AS or a query alone. That is
why it stands last.

**The fix.** Where a number typed with a point stands beside a decimal in a COALESCE, a CASE or
an IF, tell no type, so convert asks, as + and * already do. In _type_of_the_one_picked, use
_may_be_a_typed_fraction for each value beside a decimal one. In values_type, give None where
one type is a decimal and another value is a Python float. fill_null must then give None too,
not the column's own decimal, which could cut the typed fraction. A double column beside a
decimal stays a double. Tests: the four shapes in both kinds of query, and fill_null(price, 0.0)
in tests/test_calculation_types.py.

*Where:* sqlglot_composer/onboarding/converting.py:4245 (_type_of_the_one_picked);
sqlglot_composer/core/calculations.py:119 (values_type) and :632 (fill_null)

## Done when

- Each script above gives the rows of its original, or a Decision that names what isn't told.
- `project.check()` names an older table that the first fault made wrong.
- The Hive corpus and each Example project come out as they do now, but where a fault above is
  mended.

## Files

- `sqlglot_composer/onboarding/converting.py`, `conversion.py`, `scripts.py`, `script_events.py`, `older_conversions.py`
- `sqlglot_composer/core/calculations.py`, `sqlglot_composer/sql_builder/core/hive_types.py`

## Comments

- **Tests (2026-12-25).** 53 tests fail on the code before. The seam is `convert`, its files read and its write()s run beside the script by the oracle: the new `tests/test_convert_values_and_types.py` holds each script above (1: values
  set again, and the refusal; 2: types not told; 3: casts; 4 and 5: both kinds of query). The type rules are cases of `HIVES_TYPES` in `test_converting.py` and `ARITHMETIC` in `test_calculation_types.py`. `project.check()` on an older
  table: `staged_days`, `staged_whole` and `right_staged` in `test_older_conversions_messy.py`, converted by 8.10 into `converted_by_8_10/messy.json`. Once the table is made again as its line says, `check()` must stop naming it, though
  its file still reads the variable elsewhere. The oracle has a source with decimals, `sales.prices`, holds a decimal or a double as a number, and `converted_scripts.convert` takes `staging=` and `overwrite=`. A few new cases pass already and
  hold what is right: a script whose types agree gets no CAST, a day's TRUNC is text, and a double column beside a decimal is a double. No test says whether `COUNT(q)` of a column not told asks: its type is a bigint whatever it reads.
- **Implementation (2026-12-25).** 1: `converting.rows_folded_into`, by `with_own_values` and `values_set_before`, is the one rule both folds call; the refusal now says "no line above it" sets the variable, as its own script may set it below. `_set_values`
  compares each CTE of the file with the CTE of its name `convert` makes today, so a table made again is named no more. 2: `COUNT(q)` of a column not told stays a `bigint` and asks nothing, as does any value whose type doesn't depend on `q`'s; a type
  DESCRIBE gives a query's column is now written as Hive writes it, `decimal(12,2)`. 3: what a value is of is only known once DESCRIBE has answered, so the fold marks its query with the table's types and `cut_folded_rows` writes the casts when the file
  is built; a query with DISTINCT, a UNION, HAVING or a sort is cast in a SELECT around it, `filled`, as a cast within it could change which rows it gives. 5: `values_type` tells no type for any double beside a decimal but a table's own column, as `+` and
  `*` do, so a fraction inside an `if_else` counts too. The golden Hive corpus comes out the same, and so do the scripts the convert tests hold but for this ticket's. Outside Files: the ticket's lines in `CHANGES.md`.
- **Review fixes (2026-12-25).** Each finding is fixed. Spec, in place of what Implementation says of each: `values_type` tells no type beside a decimal only for a fraction typed in, itself or within a calculation such as an `if_else`, so
  an average of doubles beside a decimal is a `double` again, as before this ticket; and a type DESCRIBE gives is kept as DESCRIBE writes it. The oracle's DESCRIBE wrote `decimal(12, 2)`, where Hive's has no blank, so
  `tests/sqlglot_checks/by_place_hive.py` was mended. In a query kept whole, `COALESCE(total, AVG(weight))` still asks where a built one tells a `double`, as Settled 5 has the typer use `_may_be_a_typed_fraction`: it asks more, and tells nothing wrong.
  Standards: `_types_told` calls carried.py's `_decision_read`, by its private name as `_same_type` is called elsewhere, since carried.py isn't in Files: making it public is left undone. `_HiveTyper._source_and_place` is the one lookup of what a
  column reads, and the three names are changed. `_types_told` also reads a file that starts with a byte order mark.
- **Finish (2026-12-25).** One test fails, and it isn't a snapshot's: `tests/repo/test_dead_code.py::test_a_private_name_is_reached_from_another_file_only_where_listed`. `conversion.py` imports `_decision_read` from
  `carried.py`, and that name isn't in the test's `PRIVATE_SEAMS`, where `_same_type`, the case the note above leans on, is listed with its reason. Both mends are outside Files, so neither is made: drop the underscore in `carried.py` and
  at its one use in `conversion.py`, or add the name and a reason to `PRIVATE_SEAMS`.

## Answer

Each of the five faults is mended where it stood.

1. A staging table folded into the table that reads it keeps the SET values it was filled with. `converting.rows_folded_into` is the one rule both folds call, its refusal too. `project.check()` names an older table that has the reader's
   value there, and stops naming it once the table is made again.
2. A column whose type waits on a Decision is told to no later table: each asks for its own, or takes DESCRIBE's type.
3. Rows folded into a WITH are cast to their staging table's types, only where the value's type isn't told as the same.
4. In a query kept whole, `TRUNC` of a number or of a value not told asks, `TRUNC` of a day is text, and a bare `DECIMAL` is a `decimal(10,0)`.
5. A decimal beside a number typed with a point, in a COALESCE, a CASE, an IF, `fill_null`, `if_else` or `first_match`, tells no type, so `convert` asks. A double column beside a decimal is still a double.

Done when:

- **Each script above gives the rows of its original, or a Decision:** holds on sqlglot 30.23.0, in `tests/test_convert_values_and_types.py`, with the type rules in `test_converting.py` and `test_calculation_types.py`.
- **`project.check()` names an older table the first fault made wrong:** holds, in `tests/test_older_conversions_messy.py`, on tables 8.10 converted.
- **The Hive corpus and each Example project come out as they do now:** holds on 30.23.0: `tests/test_hive_corpus.py` and `tests/test_example_projects.py` pass, and no file in `example_projects/` changed. At 30.34.0 it waits on the
  whole suite.

The ticket stays open for these:

- **The test in Finish above fails,** and will fail the whole suite until one of its two mends is made.
- **The whole suite hasn't run,** at the pin or at the newest sqlglot. It runs once, after this wave is merged, and writes `tests/snapshot/known.txt` and `known-30.34.0.txt`. Until then each test that shows new Hive ends in "doesn't
  know": 105 errors in this ticket's four test files run with the Hive corpus, all of that kind. The finish ran `tests/repo` and the convert test files too, with no other failure seen, but `test_older_conversions.py` was cut off by its
  time limit at about 81%, and the run holding `test_convert_scripts.py`, `test_convert_work_scripts.py` and `test_convert_workbook.py` at about 92%.
- **No beginner reader has run,** though the refusal for a variable no line above sets has new words, `project.check()` has a new line, and `convert` asks for more types.
