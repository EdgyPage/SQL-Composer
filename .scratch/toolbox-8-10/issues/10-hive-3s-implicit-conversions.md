# Hive 3's implicit conversions, as Hive 3 makes them

Type: task
Status: open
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
