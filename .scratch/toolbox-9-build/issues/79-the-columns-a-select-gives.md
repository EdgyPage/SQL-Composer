# The columns a SELECT gives, and what * stands for

Type: task
Status: open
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

## Comments
