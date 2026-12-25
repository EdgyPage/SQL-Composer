# The type of +, -, * and /, by Hive's own rule

Type: task
Status: resolved
Blocked by: nothing
Size: M

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

**The fault.** Confirmed. convert writes decimal(10,2) for both price * rate and price + rate,
and date for d1 - d2, with no Decision line. So create() makes a column that rounds amounts, or
gives NULL where the digits don't fit. I read Hive 3.1.3's source for the rule, so the types can
be right at once rather than left untold. Multiply gives scale s1+s2 and precision p1+p2+1. Plus
gives scale max(s1,s2) and precision max(p1-s1, p2-s2) + scale + 1. adjustPrecScale caps
precision at 38, keeping the whole digits and at least min(scale, 6) fraction digits. A decimal
beside a double or text gives a double. I did not read the Minus and Divide classes.

**The change.** Tests first, in test_calculation_types.py: decimal(10,2) times and plus
decimal(10,2) give decimal(21,4) and decimal(11,2); one product past 38 digits; integer beside
int; double precision beside int; a decimal beside a double; date minus date is a Decision. Then
move calculated_type, given the operator, and aggregate_type to sql_builder/core/hive_types.py.
Each starts from hive_type_name and takes its lists from NUMBER_RANKS, and WHOLE_NUMBERS and
FRACTIONS go from tables.py. Two decimals follow the rule above for * and +. Use the + rule for
- only after checking GenericUDFOPNumericMinus. A division of two decimals, a decimal beside a
whole number (Hive may size a typed-in number by its own digits) and any + or - of days give
None, so convert asks. Say in CHANGES.md that table files already written keep their types.

**The evidence, as run.** convert('totals', 'SELECT order_id, price * rate AS amount, price +
rate AS both_, d1 - d2 AS gap FROM ops.orders') with price and rate decimal(10,2), d1 and d2
date, writes `"amount": "decimal(10,2)", "both_": "decimal(10,2)", "gap": "date"` and no
Decision line. The same product in a query kept whole goes through the other typer, _HIVE_TYPES,
whose comment says a decimal 'is left untold', and gives `COLUMN_2_TYPE = None  # Decision: Hive
type for "amount"`. Also run: calculated_type(['integer','int']) is None and common_type gives
int; calculated_type(['double precision','int']) is None and common_type gives double;
aggregate_type('Sum','integer') is None, 'int' gives bigint. tests/test_calculation_types.py has
no decimal case.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/core/tables.py:330 (calculated_type), :286 (arithmetic, its one caller), :309
  WHOLE_NUMBERS, :310 FRACTIONS, :70 NUMBER_TYPES; sqlglot_composer/core/calculations.py:121
  (aggregate_type); sqlglot_composer/sql_builder/core/hive_types.py:19 NUMBER_RANKS, :77
  hive_type_name, :157 _decimal_digits; sqlglot_composer/onboarding/converting.py:3990
  (_HIVE_TYPES)

## Comments

- 2026-12-25, built. Each fault held, and each has a test that failed first, in `tests/test_calculation_types.py`: two decimals multiplied, added and taken away, products and sums past 38 digits, integer and
  double precision spelled so, a decimal beside a double, and a day less another. `calculated_type`, given the operator, and `aggregate_type` are in `sql_builder/core/hive_types.py`; `WHOLE_NUMBERS` is there too,
  cut from `NUMBER_RANKS`, and `FRACTIONS` is gone from `core/tables.py`.
- Read in Hive 3.1.3's source: GenericUDFOPNumericMinus has the rule of +, word for word, so - uses it. GenericUDFOPDivide has a rule of its own for decimals (scale max(6, s1+p2+1)); a / of decimals stays
  untold, as settled.
- Not borne out as written: "a decimal beside a double gives a double" holds for a double column, not for a number typed with a point. Hive 3.1.3 reads 1.5 as a decimal(2,1) (TypeCheckProcFactory,
  NumExprProcessor), where `literal_type` says a double. So a decimal beside a double is told only where the double is a table's own column; `price * 1.5`, `price * if_else(..., 1.2, 1.0)` and the same through a
  Derived table still ask, as before.
- The same fault's near relations, fixed the same way: `COALESCE(SUM(price), 0)`, and any untold calculation filled with a number, was told as the number's type, an int, so a column of amounts lost its cents;
  it asks now (`fill_null`). True and False, a day and text, and other things Hive doesn't add are untold too.
- Two edits outside the ticket's files, each for something that would have changed: `core/stacking.py`, where price / rate stacked on an int would have gone from a double to an int, now that it is untold; and
  `schedule/backfill.py`, where a column change asked for as a decimal(10,2) and filled with price * rate would have been refused, now that Hive's own decimal(21,4) is told.
  `tests/test_change_column.py` holds the second.
- Left as it is: a float beside a whole number or a float is told as a double, where Hive gives a float, which a double holds; SUM and AVG of a decimal ask, though GenericUDAFSum's and GenericUDAFAverage's
  rules are as plain (precision + 10; 4 more fraction digits); and a number typed with a point is told as a double beside whole numbers and in a CASE or a COALESCE.
- Left, in `onboarding/converting.py`'s typer of a query kept whole (`typed_selected_columns`): it tells d1 - d2 as a date, text + 1 as an int, and a stacked column as its first SELECT's type, with no Decision line.
