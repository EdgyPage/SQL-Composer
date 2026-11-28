# Hive 3's implicit conversions, as Hive 3 makes them

Type: task
Status: resolved
Blocked by: 09
Size: L

## Question

The user, 2026-11-28, after ticket 09: "see if there are any other implicit hive conversions
that hive allows that the toolbox nullifies and refuses", "You'll need to do research on hive
conversions", "We're on Hive 3, so just search for those", then "Yes, ticket 10 here" (in
8.10's PR).

The research is [research/hive-3-implicit-conversions.md](../research/hive-3-implicit-conversions.md):
Hive 3.1.3's rules from its source, with each case probed through the Toolbox. Its case
numbers (#) are used below.

## Settled

Recommended by the coordinator from the user's ask; the user may overrule any.

1. **The rule**: the Toolbox runs what Hive 3.1.3 runs, types a result as Hive 3.1.3 types it
   (FunctionRegistry's common class for the case: comparison, union, or a function's
   ReturnObjectInspectorResolver), and refuses only what Hive 3.1.3 refuses, at its default
   settings (`hive.strict.checks.type.safety=true`). Its Hive keeps the value as given, as in
   ticket 09.
2. **This overrules ticket 09's Settled 4** for CASE values and stacked columns: Hive 3 does
   pick one type for the whole column there, and the Toolbox picks the same one in place of
   refusing.
3. **The Example database's executor** compares and types as Hive 3 does wherever this
   ticket changes the Toolbox, so a Conversion's compare holds.
4. **Out of this ticket**: what the Toolbox accepts though Hive 3 refuses it, apart from ticket
   09's own overreach (item 6 below): length of a number (#17), SUM of a boolean or a date
   (#24), if_else and COALESCE of a boolean and a number (#29, #32), and `date = 'garbage'`
   (#11). They write Hive that Hive refuses, which the user sees at once; a later ticket.

## What to change, worst first

1. **A CASE whose values mix a number and text** (#26, #28): `first_match`, `mapped` and the
   convert path's CASE type the column as Hive's common class (string for a number and text),
   in place of "values whose types don't mix". CASE keys compared with its column follow
   ticket 09's comparison rule. A one-WHEN CASE (#27) keeps going through as today.
2. **Wrong types written silently**:
   - COALESCE and NVL (#30, #31) are typed by Hive's common class: bigint with 'x' is string,
     bigint with 2.5 is double, so a dev table's column no longer turns 'x' into NULL or 2.5
     into 2.
   - UNION ALL / stacked Statements (#33) type each column as Hive's union common class: int
     then bigint is bigint.
   - A string column in arithmetic (#18) and SUM or AVG of a string column (#23) are double.
3. **Text in arithmetic** (#19, #20, #22): `job_id + '1'` and `'2' * col` build, typed double,
   and write the value as given. `'3' + 1` converts with no Python TypeError, and
   `job_id = '1' + '2'` is Hive arithmetic (3.0), never Python's `'12'`.
4. **A number in a string partition's spec** (#38): `INSERT ... PARTITION (dt=20260924)` on a
   string partition writes, as Hive does.
5. **UNION ALL of a date with a timestamp** (#35) is a timestamp column, not refused.
6. **Ticket 09 narrowed to what Hive 3 runs** (#3 to #6): a text value beside a number column
   passes only where Hive 3 narrows the constant to the column's type (TypeCheckProcFactory,
   [S4]): `bigint = '3'` runs; `bigint = '2.5'`, `'3.0'` and `'1e3'` are refused, with Hive's
   own reason (strict type safety). `int = ' 30'` matches no row on the Example database, as
   in Hive 3. A bigint column compared with a string column (#6), and a string column with a
   number beyond the int range (#5), are refused, as Hive 3 refuses them. `shared.number_read_from`
   follows, or a new reader for Hive's narrowing takes its place (one function, a row in
   standards.md's table).

The rest of the research's table is right as it is, and stays so: the UNION ALL refusals
(#34), `bigint = 'one'` (#7), `date = 20260924` (#12), and the cases already accepted.

## Done when

- Each item above has a test that fails before and passes after, through the public builders
  and, for every item the convert path reaches, through a Conversion (as
  `tests/test_batches.py` and `tests/test_numbers_beside_strings.py` do): no refusal where
  Hive 3 runs, the column's type in its Table reference as Hive 3 types it, the rows on the
  Example database as Hive 3 gives them, and the compare passing.
- Each refusal kept or added says Hive 3's reason, and `tests/test_misuse_refusals.py` holds it.
- How-to 03's "A value of the wrong type", the docstrings of the builders touched, CHANGES.md's
  8.10 `### Fixed`, and CONTEXT.md if it names the rule, all say the Hive 3 rule.
- The beginner reader runs, since refusals and a how-to change.

## Answer

Built test-first, 2026-11-28, one item at a time, worst first. The rule throughout is
Hive 3.1.3's, read from its source at `rel/release-3.1.3` (the research's [S1] to [S10]).

- **1. A CASE of a number and text** (#26, #27, #28): one function, `hive_types.common_type`,
  gives Hive's common type (FunctionRegistry.getCommonClass for a CASE's, if_else's and
  COALESCE's values; getCommonClassForUnionAll, `stacked=True`, for stacked columns):
  numbers the widest by Hive's ranks (a decimal below a float and a double, a decimal beside a
  whole number as wide as both), a number or a day beside text the text's type, a date beside
  a timestamp a timestamp. `first_match`'s and `mapped`'s values, and `mapped`'s keys, are
  refused only where it gives none (a number and a date, True or False and anything else),
  with Hive's own words ("The expressions after THEN should have the same type"). A key is
  still compared with its column by ticket 09's rule. `values_type` uses it, so the CASE's
  column is typed string; a Conversion of `CASE WHEN ... THEN 1 ... THEN 'two' ELSE 0 END`
  and `CASE r.job_id WHEN '3' ... WHEN 4` converts, is written and compares.
- **2. Wrong types written silently** (#18, #23, #30, #31, #33): `fill_null` is typed by the
  common type of its column and value, so `COALESCE(job_id, 'x')` is a string and
  `NVL(job_id, 2.5)` a double; a stacked column by the union common type, an int on a bigint
  a bigint; arithmetic with a string side (`tables.calculated_type`, `shared_type` renamed) and
  SUM or AVG of a string column a double. The executor reads text in +, -, *, /, % and in SUM
  and AVG as a number, as Hive does.
- **3. Text in arithmetic** (#19, #20, #22): `job_id + "1"` and `"2" * col` build, typed
  double, the value written as given. A Conversion writes a text beside values alone, no
  column or function, as the number Hive reads it as, so `'3' + 1` is `3.0 + 1`, 4.0, and
  `job_id = '1' + '2'` is `job_id = 3.0`; values alone in SELECT stay Hive, in
  `unchecked_column`, as a plain value already did. The executor reads such text as a number
  before sqlglot's optimizer would fold `'1' + '2'` into `'12'`. Both call one function,
  `writing.replace_text_in_arithmetic`.
- **4. A number in a string partition's spec** (#38): `literal(..., use="partition")`
  takes a number for a string partition column, in `INSERT_OVERWRITE(t, partition=...)` and a
  compare's `partition=`; a Conversion of `PARTITION (dt=20260911)` is written.
- **5. A date stacked on a timestamp** (#35) is a timestamp, from item 2's `common_type`;
  a number with text, a date with text and a number with a date stay refused, in Hive's words
  ("Schema of both sides of union should match").
- **6. Ticket 09 narrowed** (#3 to #6): `literal(..., use="equals")` and
  `use="comparison"` tell `=` from `<>`, `<`, `<=`, `>` and `>=`, the comparisons Hive 3 narrows a constant in and checks
  (GenericUDFBaseCompare). Refused, with Hive's reason ("Unsafe compares between different
  types are disabled ...", `hive.strict.checks.type.safety`): a bigint column beside text Hive
  can't narrow to a bigint ('2.5', '3.0', '1e3'), a string column beside a whole number past
  an int's range, and a bigint column beside a string column, in WHERE or a JOIN
  (`tables.check_compare_is_safe`). Two new readers, rows in standards.md's table, each with
  a job of its own: `shared.whole_number_read_from` (Java's Long.valueOf) reads the whole
  number Hive narrows text to, and `shared.is_written_as_a_number` (NumberUtils.isNumber)
  says whether Hive makes an `=` false; `shared.number_read_from` stays the reader of text
  Hive compares as a double. Text that is neither, such as ' 30', Hive makes an `=` with a
  whole-number column false, so `int = ' 30'` matches no row: the executor's `=` makes it
  false, and the Toolbox refuses it, as it refuses `'one'` (the review's gap).
- **Tests**: `tests/test_hive_3_conversions.py` (each item through the public builders, and
  the rows on the Example database); `tests/test_batches.py`'s ticket 10 section (each item a
  Conversion reaches: no refusal, the Table reference's types, written in dev, compare passed;
  and the unsafe compares stopping a Conversion with Hive's reason); four misuses in
  `tests/test_misuse_refusals.py`. Ticket 09's tests that asked for what Hive 3 does
  otherwise were changed: a CASE of a number and text builds, and `at_most` of a fraction uses
  an int column.
- **Docs**: how-to 03's "A value of the wrong type" gains the unsafe compare, `equals`',
  `first_match`'s, `mapped`'s and `fill_null`'s docstrings, CHANGES.md's 8.10 `### Fixed`. No
  CONTEXT.md entry or Copilot file names the rule.

Choices the ticket left open, each made as Hive 3.1.3 does, or as said:

- **Text that reads as no number stays refused**, beside a number column (ticket 09's #7 and
  #8) and now in arithmetic (`job_id + 'x'`), though Hive runs both, as NULL: ticket 09's
  Settled 1 keeps it, and every row would be NULL. In a Conversion, `'x' + 1` of values alone
  stays an Unchecked piece.
- **`=` of a whole-number column with spaced text**, `' 30'`, is refused, as `'one'` is,
  since Hive makes it false before its type check and it matches no row; `<` of a bigint
  with it is refused as unsafe, as Hive refuses it.
- **Only a bigint beside a string is unsafe**, as ExprNodeGenericFuncDesc checks exactly those
  two types: an int beside '2.5' runs, compared as a double, and a varchar beside a bigint
  runs. A bigint beside a double Hive 3.1.3 only warns of, on the console, "loss of
  precision" (ExprNodeGenericFuncDesc lines 254-256), so it runs, and the Toolbox takes it. IN, BETWEEN and a CASE's keys are never checked, as Hive checks only the six
  comparisons.
- **A Python fraction is typed double.** Hive 3.1.3 types the literal 2.5 as decimal(2,1)
  (TypeCheckProcFactory's NumExprProcessor), so its `COALESCE(bigint, 2.5)` is
  decimal(20,1); the Toolbox keeps a fraction a double, as the ticket asks, which holds every
  value. Typing fractions as Hive's decimals would retype every calculation with one: a later
  ticket, if wanted.
- **Two texts are a string**: a varchar beside a char or another varchar is typed string,
  wider than Hive's varchar of the longer, since no case of the research needs that.
- **Arithmetic keeps its own types** but for text: Hive 3 gives an int plus a float a float,
  where the Toolbox gives a double.
- **Narrowing is read for any column**: Hive narrows a constant only beside a plain column,
  so it refuses a bigint calculation, such as `a + b`, beside '3'; the Toolbox takes it.
- **The executor** can't tell a column from a value, so its `=` of text with a whole number
  folds ' 30' to false beside a string column too, where Hive would compare the two as
  doubles; and a CASE of 1 and 'x' gives 1, where Hive gives '1'. Both sides of a compare run
  on it, so a compare holds.
- **Where Hive has no one type for a COALESCE**, as for a boolean and a number (#32, out of
  this ticket), `fill_null` keeps its column's type.
- **A test helper** renames the dev rows' table names in the compare it stands in: sqlglot's
  optimizer, which the Example database runs on, mixes up a table read under one name in both
  sides of a compare once one side is a derived table (seen on 30.23.0, apart from this
  ticket's changes).

The beginner reader ran after the build, with the code review, and both are answered below.
The snapshot files are the coordinator's to write again.

**Review** (2026-11-28, the code review's Standards and Spec axes and the beginner reader, on
5b847cc7...3561e478), fixed:

- **The gap the beginner reader found**: `equals(job_runs.job_id, " 3")` matched no row on
  Hive 3 and built. It is refused now, as `"one"` is, test first, in
  `tests/test_hive_3_conversions.py` and through a Conversion in `tests/test_batches.py`.
- **Standards (a)**: the executor's helpers named for what they give
  (`_hive_3_equality`, `_hive_calculation_of`, `_hive_aggregate_of`), and its tree rewrite a
  verb, `replace_text_in_arithmetic`; the common type's helpers in plain expressions (two
  assignments for the zip, an `if` for each pair of groups, one lookup for a type's name);
  `value_family` called once a value in `_check_one_type`; `fill_null`'s type an `if`; text
  in arithmetic read in one place, `writing.replace_text_in_arithmetic`, which the executor
  and a Conversion call, and `_is_values_alone` built on `python_of_literal`, so a value is
  told in one way; `hive_type_name` takes a type that may be untold, as its callers pass.
- **Standards (b)**: `literal`'s callers pass its `use` directly, typed
  `Literal["equals", "comparison", "condition", "partition", "value"]`, as standards.md's hint
  rules allow (a Literal is no alias), so `_use_of_value` is gone; the unsafe-compare refusal
  is built in one place, `_refuse_unsafe_compare`; Hive's common type is a module of its own,
  `sqlglot_composer/hive_types.py`, in the registry, with standards.md's row; the varchar and
  char widening is dropped, as no case needs it. The `stacked` flag stays: a CASE of a number
  and text is a string (#26), where a stack of them is refused (#34).
- **Spec**: the bigint-beside-a-double line above, with its source, and the two readers' jobs.
- **Beginner reader**, all eleven stops: how-to 03 gives the reason, both sides compared as
  doubles, where a bigint against text is first refused; the "2.5" refusal says "which Hive 3
  refuses as an unsafe compare", and "3.0" and "1e3" are named; the CAST fix has a worked
  example, in the refusal and in how-to 03; the unsafe reason is short sentences, saying the
  setting is the warehouse's default and needn't change; `equals` lists its two refusals,
  with an int's range and the fix; `first_match` and `fill_null` say a number beside text is
  a string column, sorted as text; the mixed refusals say why Hive's own words fit; `mapped`
  says its two key checks apart; `Column` teaches `job_id + "1"`; CHANGES.md's bullet is
  split, in "Hive 3" throughout, and refusals say "an int column".
