# compare

Type: task
Status: resolved
Blocked by: 14
Size: M

## Question

The compare with the original, optional.

## Settled

Planning 07 Q3; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `onboarding.compare(table)` compares a converted table with its original on the warehouse, filling a Script tag from its Decision line; the compare's report as 8.12's.

## Files

- `sqlglot_composer/onboarding/` (compare)
- tests

## Comments

- Coordinator: Files include project.py and shared compare helpers to use one implementation while both shells remain, plus the registry. Read 13's .original.hql beside the file and 14's original TAGS names. Use 8.12's warehouse comparison and report for a table, a partition or a query with tags. Do not send CREATE, SET, INSERT or raw script text as a query. Never compare the Dev table to itself when a generated INSERT uses the Dev name. Support calling from the Project or admin with the Saved table and the supplied query callback, log warehouse reads, and keep the warehouse unchanged. No batches or legacy folders. Include a readable per-table report and actionable refusals.

- Coordinator. Include tables_9.py so remove() archives the per-table .compare.md together with the rest of what conversion wrote, as in story 19.

- Tests (16). Proposed `onboarding.compare(table, query=query)` from the Project or admin/,
  with the Saved table from `project.table("mart_dev.slow")`. Keep 8.12's results and
  warnings in `tables/mart_dev/slow.compare.md`, created only on request and archived
  on remove(). Log each read against the Dev table in admin/log.csv.
- For a table, read its warehouse original even if the Script tag answer would give
  different rows today. Run 103 appears only in reports.late in the Example database test.
  Check the latest shared Partition and name each last Partition when none is shared.
  For a query, fill its original Script tag names from TAGS, including a Run value.
  An unanswered tag should name the Decision to edit and send nothing. A fixed date
  function works in admin/ where there is no Scheduled run or run_values.json.
- The workbook's generated INSERT targets the Dev table. Its SELECT for team data gives
  two jobs, with team supplied by the Partition. The Dev rows in the test contain one
  different job. Reading Dev twice would incorrectly pass.
- Red evidence. All 10 tests in `tests/test_compare_9.py` reached the missing public call
  and failed with AttributeError on sqlglot 30.23.0. The 10 additional teardown errors
  are unknown snapshot texts for the whole-suite phase. No snapshots written.

- Implementation (16). Call onboarding.compare(project.table("mart_dev.slow"), query=query)
  from the Project or admin/. It logs each send and replaces slow.compare.md beside the
  original, which it only reads. remove() archives the report. A table named by CREATE
  or INSERT is read in the warehouse on the latest shared Partition, or in full.
- For a SELECT or a single write to Dev itself, compare uses its query. TAGS supplies
  the Decision answers and Run values for the current day. An INSERT's fixed Partition
  values supply the missing columns and select that Partition. Mixed or dynamic
  Partitions on such an INSERT, self-reads and ambiguous targets stop before a send.
  Conversion keeps a non-default Database needed by unqualified names in a Hive
  comment with the original, so keeping either file separately keeps that choice.
- Ticket 28 should retain project.py's shared compare_table_rows and report helpers,
  answered_tags, hivevars_set_by and the report text constants now in workflows.py.
  Only the old shell needs the extra Partitions list and notebook instructions.
- Ruff and diff checks passed. The focused run had 249 passes across comparison,
  conversion and repo checks, plus 18 ticket snapshot teardown errors for the whole-suite
  phase. No snapshots written.

- Review fixes for ticket 16, Spec axis
  1. Compare now checks each table in the query's scope, including the right side
     of SEMI and ANTI joins. It qualifies bare warehouse names, keeps WITH names
     local and refuses self-reads and empty SELECT lists before a warehouse call.
  2. Each INSERT from a shared FROM now keeps its own write and source in its
     .original.hql. Both warehouse targets passed separate comparisons.
  3. Ticket 14's columns_named pairs unnamed outputs by place. The warehouse
     SELECT reads _c1 AS runs after that Decision, and the report for a CREATE AS
     or a query names both columns.
  4. Both versions use write_compare_md. A new comparison replaces that Partition,
     keeps other current results and puts warnings and failures first. The report
     records the last write's admin/log.csv entry in a Markdown comment so a new
     write clears stale results even within the same second. Reads and SET do not.
  5. Each Run value is remembered by the callable itself for the comparison. Two
     functions made by the same function can give 101 and 103 in the same query.

- Review fixes for ticket 16, Standards axis
  1. Both versions use original_query_heading and shared.possessive. The exact
     heading assertion in test_compare_step.py now expects “failed_ops_reports' rows”
     for that name ending in s.
  2. Conversion and comparison use decision_tag and shared.escaped_literal, so
     the report names SCRIPT_TAG_1 even for the tag “número”.
  3. A missing Hivevar or failed Run value names the table's .py and tells the
     user to reload the table and run onboarding.compare again. Core is unchanged.
  4. original_table_heading_and_query names both results of the shared helper.
  5. The target, session settings and other Partition checks now use explicit
     comparisons.

- Review fix checks (16). 314 tests passed. After the heading spelling pin was
  fixed, 183 passed on the rerun with standards, dead code and both audits.
  The 34 new snapshot outputs await the whole-suite phase.
- [Beginner reader report](../reports/16-beginner-reader.md). The comparison
  example explains what convert writes, when a reviewed table.write(execute)
  puts rows in Dev and why the read-only check requires query=query. It says
  how compare chooses a stored table or a fresh query, sorts shared Partition
  names and fills Script tags from Decisions automatically. The convert example
  locates the Database comment in .original.hql.
- A missing workbook Partition now points to the Decision in the table's .py,
  gives an existing Partition when available and explains how to reload and retry.
  A test covers team=data missing while team=ops exists. Only the 8.13 notebook
  still says to list a Partition. The query report identifies stored and freshly
  queried rows and says a failure does not block Promotion. The user still decides
  whether to promote. No further wording choices left open by this report.
- Wording checks (16). Ruff and git diff --check passed. The 9 and 8.13 comparison
  tests, both gallery checks, standards and both audits had 704 passes. All 34
  teardown errors were unknown snapshot output for the whole-suite phase.
  The gallery needed no update. No snapshots written.

- Coordinator. Include sqlglot_composer/converting.py for the shared parser and example_projects/intermediate/tables/mart__job_hours/conversion/compare.md regenerated by tools/example_project.py. Preserve the original Script tag locations as well as each INSERT's own text for comparison.

- Coordinator. Include example_projects/intermediate/tables/mart__team_failures/conversion/compare.md and docs/main/how_to.html for the other possessives in generated reports. Regenerate with tools/example_project.py and tools/how_to_page.py.

- Whole-suite fixes (16). For a shared FROM, 8.13 keeps the original script in
  statement.hql and reports RUN_DAY at daily.hql line 9. Each 9 .original.hql
  keeps its own INSERT with the shared WITH and FROM, before conversion changes
  the query. The regression tests cover a tag in the second INSERT only.
- Regenerated the intermediate Example project's job_hours and team_failures compare.md files with tools/example_project.py.
- Regenerated docs/main/how_to.html with tools/how_to_page.py for the same possessives.
- At sqlglot 30.23.0 the three failing checks and nearby comparison, conversion,
  standards and audit tests had 624 passes. All 43 teardown errors were unknown
  snapshot outputs, including in the two how-to checks. Ruff and git diff --check
  passed. The whole-suite phase still needs to write the snapshots.

- Second whole-suite fix (16), exception to Standards finding 1. The frozen 8.13
  Example projects keep compare.md on Upgrade. Changing even the final s in
  job_hours's made every intermediate Upgrade from 8.3 through 8.12 differ.
  _legacy_comparison_rows keeps that spelling for 8.13 only. The original
  test_compare_step.py assertion is back. In 9 both headings use shared.possessive
  and the query heading explains stored and freshly queried rows.
- Ticket 28 can retire _legacy_comparison_rows and the 8.13 calls to it. Keep
  the 9 headings, shared column pairs, SELECT and report generation.
- Regenerated both intermediate compare.md files with tools/example_project.py and
  docs/main/how_to.html with tools/how_to_page.py. All three match 051c1917 byte for byte.
- At sqlglot 30.23.0 the original three checks, ten intermediate Upgrades, Example
  projects page, both comparison suites, Script tags, multi-insert, standards and
  both audits had 358 passes. All 38 errors were unknown snapshot outputs at
  teardown. No snapshots written. Ruff passed.
- Both whole suites exited 0 with 11,937 passed and 3 skipped each. With `SNAPSHOT_WRITE=1`, sqlglot 30.23.0 refreshed `tests/snapshot/known.txt` and 30.34.0 refreshed `tests/snapshot/known-30.34.0.txt`.

## Answer

Call `onboarding.compare(table, query=query)` from the Project folder or `admin/`
to check a converted Saved table. It logs each warehouse read in `admin/log.csv`
and leaves the warehouse unchanged.

If the original script wrote a different table, compare checks its stored rows
against Dev, using the last shared Partition or all rows for unpartitioned
tables. For a SELECT or a single write to Dev itself, it runs only the original
query. It fills Script tags from the table's Decision lines and evaluates each
Run value once. A fixed Partition on an INSERT selects the rows to check.

The `.compare.md` report beside the table keeps 8.12's row counts, warnings
and examples of differences. Each Partition keeps its latest result until the
next write. Removing the table archives the report. Comparison is optional
and a failed check does not block Promotion.
