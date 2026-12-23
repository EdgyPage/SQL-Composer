# The conversion tests ported to 9

Type: task
Status: open
Blocked by: 45
Size: L
User-facing: no

## Question

What the old conversion, workbook and Pivot filter tests hold that no 9 test holds.

## Settled

The verdict on each old test is in the audits in `../reports/audit-of-the-old-shell/` (`audit-*.md`), and
what stands after checking them in `checked.md`, "Ports that stand". Tests only: a fault a port meets
is fixed where it is, with that port as its test, and named in the Comments. Port the behaviour, not
the old test's words; repeat no test 9 has. Delete no old test file yet: 28 does.

## Done when

- Every port listed for `test_convert_9`, `test_convert_workbook_9`, `test_compare_9`, `test_add_table_9`
  and the "own files" stands in a 9 test, and those files need no old module.
- One journeys file on `tools/workflow_warehouse.py`: convert, create, write, compare, promote, with
  the rows the converted tables write checked against pandas, for scripts and workbooks.
- The Comments list each old file of this group and whether 28 may delete it whole.

## Files

- `tests/`

## Comments
