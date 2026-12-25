# Values and types a Conversion loses

Type: task
Status: open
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
