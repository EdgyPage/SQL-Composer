# Three names read right: a Hive variable's, a workbook header's, a Database's in capitals

Type: task
Status: resolved
Blocked by: nothing
Size: M

## Question

From the architecture sweep of 2026-12-25: three readers proposed 24 refactors, a sceptic ran
each one's evidence and kept twelve. The user asked for the sweep before 9.0 is exported.

## Settled

### A table named after a Hive variable loses its database, and SQL Builder says the result is checked

**The fault.** Confirmed. read_drawing of FROM ${hivevar:src}.runs gives FROM runs, with
is_proven True and nothing listed as left out. Joined to ops.jobs it does the same. (SELECT
job_id FROM ops.runs) is said to write the table ops.runs. SQL Builder tells the user it checked
SQL that reads another table.

**The change.** Tests first: the three inputs above. Then, in hive_names.py alone, _table_name
refuses a table whose db is given and isn't an Identifier, naming the variable and asking for
the real name in its place. _the_select sets target and its line only for an Insert or a Create.
The Unchecked tables ticket covers dotted_lower_name. Leave converting.full_table_name, as
convert fills these names in before it reads them.

**The evidence, as run.** read_drawing("SELECT job_id FROM ${hivevar:src}.runs") gave the sql
`SELECT job_id FROM runs`, is_proven True, left_out []. With a second table joined,
`${hivevar:src}.runs r JOIN ops.jobs j` gave `FROM runs AS r JOIN ops.jobs AS j`, also proven.

dotted_lower_name gave 'runs', full_table_name(t, 'default') gave 'default.runs', and
read_unchecked_select gave ['runs']. For `ops.${hivevar:t}`, dotted_lower_name and
full_table_name gave 'ops.hivevar'.

Also in _the_select: read_drawing("(SELECT job_id FROM ops.runs)") says it left out "that it
writes the table ops.runs", as brackets alone make the statement differ from its query.

### A workbook column's Hive name is worked out two ways, so a header such as _c0 or run__id stops the conversion

**The fault.** check._hive_column and formulas.hive_name keep _c0 and run__id, while
_guessed_columns uses snake_case and gives c0 and run_id. So the Table reference lacks the
column its own Hive reads. I ran the name functions and read the code, but did not rebuild the
workbook. _c0 is a likely header, since it is what Hive calls an unnamed column when someone
pastes a result into Excel. The fix is small.

**The change.** Test first: convert a workbook whose headers are _c0, mins and run__id, with no
query, and with one whose DESCRIBE fails. Then move check._hive_column to workbooks/formulas.py
as column_in_hive(header), beside hive_name. Call it from check.py and from
workbook_conversion._guessed_columns. In pivot_filters, change only the two places that turn a
header into a column name (:357 and :526). Leave every other use of snake_case, which names
tables and Finals.

**The evidence, as run.** A workbook SQL Builder saved from a table with the columns _c0, mins,
run__id. workbook_finals gave the Hive ``SELECT `_c0`, mins, run__id, mins * 2 + `_c0` AS twice
FROM ops.runs`` but the source columns {'c0': 'bigint', 'mins': 'bigint', 'run_id': 'bigint'}.

onboarding.convert_workbook in a fresh Project, with a query whose DESCRIBE fails, ended:
"AttributeError: runs has no column '_c0'. Did you mean 'c0'? Its columns are: c0, mins,
run_id."

check.py's own version is right: `if PLAIN_NAME.fullmatch(header): return header.lower()`, else
snake_case.

### What counts as your Dev or Prod Database's name depends on which function asks

**The fault.** Confirmed. With DEV 'MART_DEV', project.dev gives mart_dev but
database_settings('mart_dev.x') is refused. The refusal is loud and names the cause, and I found
no Toolbox caller that passes location_root a name it can't match. So the refactor, which
changes the text a public function returns, doesn't pay. Two comparisons do.

**The change.** Test first: DEV in capitals, asked for by the name in small letters and in
capitals. Then in project_databases.py compare with .lower() on both sides in database_settings
and location_root, as file_format_of does already. Nothing else moves, and the dict still gives
the name as the user wrote it.

**The evidence, as run.** Run with DEV = {"database": "MART_DEV", ...}.
onboarding.add_table('MART_DEV.new_one') writes tables/mart_dev/new_one.py. Then
database_settings('mart_dev.new_one') is refused: 'mart_dev is neither your Dev Database,
MART_DEV, nor your Prod Database, mart_prod.' With "Mart_Dev", location_root(root, 'mart_dev')
is None while file_format_of(root, 'mart_dev') finds the entry and project.dev gives 'mart_dev'.
No test covers database_settings with capitals.

## Done when

- Each fault above has a test that failed first and passes now.
- Every table file, notebook and Scheduled run a user has works as before; no public name changes.
- `CHANGES.md` says, in plain words, what a user would notice.

## Files

- sqlglot_composer/sql_builder/hive_names.py:222 (_table_name), :96 (_the_select);
  sqlglot_composer/sql_builder/core/writing.py:350 (dotted_lower_name), :835
  (read_unchecked_select); sqlglot_composer/onboarding/converting.py:2622 (_with_names_filled_in),
  :3401 (full_table_name)
- sqlglot_composer/onboarding/workbook_conversion.py:390-402 (_guessed_columns);
  sqlglot_composer/sql_builder/workbooks/check.py:347 (_hive_column);
  sqlglot_composer/sql_builder/workbooks/formulas.py:272 (hive_name), :281 (snake_case); also
  sqlglot_composer/onboarding/pivot_filters.py:357, :526
- sqlglot_composer/project_databases.py:110 (database_name), :116 (location_root, exact match),
  :126 (file_format_of, lower case), :189-193 (database_settings, exact match);
  sqlglot_composer/project.py:433, :439, :985, :991 (dev, prod, in_small_letters);
  sqlglot_composer/onboarding/adding.py:97-99; sqlglot_composer/onboarding/conversion.py:174;
  sqlglot_composer/onboarding/workbook.py:83

## Comments

- 2026-12-25, built on `claude/t9-76-names`. Each fault was reproduced first, and each of its
  tests seen to fail for the reason given: all three were borne out.
- **Hive variables.** The refusal is `hive_names._check_names_are_real`, run on the query before
  any table is named, not a check of `db` in `_table_name`: sqlglot also reads `runs_${day}` as
  `runs_` with the alias `${day}`, and `job_${kind}` as `job_ AS ${kind}`, so those read another
  table or column in the same way, proven too. It names the variable and asks for what it stands
  for. A variable that is a value, or a whole column after its alias, as `j.${kind}`, is drawn as
  before.
- **Near relations, fixed the same way in `hive_names.py`**: `hive.ops.runs` lost its first part
  and is refused; `INSERT OVERWRITE DIRECTORY` was said to write the table it reads, and is now
  said to write files in its folder; and `(SELECT ..) LIMIT 5` lost its LIMIT, called checked,
  and is refused as the same LIMIT inside a FROM is. A line that writes `mart.${day}` is called
  result, not day.
- **A workbook's headers.** `formulas.column_in_hive` is the one function, called by the check, by
  `_guessed_columns` and at the two places of `pivot_filters.py`. The Script tag of a batch on
  such a header is now `_STATE__NOW`, not `STATE_NOW`; no table already converted is touched.
- **Databases.** `database_settings` and `location_root` compare in small letters. The name comes
  back as admin/databases.py writes it.
- **Not touched, seen on the way**: `dotted_lower_name` (the Unchecked tables ticket);
  `convert_workbook` on a header that starts with two underscores, `__x`, which stops at
  `AttributeError: __x` in `core/tables.py`, as before; and a drawing of `FROM ops.runs A WHERE
  A.${kind} > 3`, which loses the alias A, so Hive refuses its SQL.
- Each query above gives the same on sqlglot 30.19.0, 30.23.0 and 30.34.0. `tests/snapshot` lacks the
  new texts until it is written at the end.
