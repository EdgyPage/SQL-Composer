# The Project, run, lineage and admin tests ported to 9

Type: task
Status: open
Blocked by: 43, 44
Size: L
User-facing: no

## Question

The same for the rest of the old shell's tests.

## Settled

The verdict on each old test is in the audits in `../reports/audit-of-the-old-shell/` (`audit-*.md`), and
what stands after checking them in `checked.md`, "Ports that stand". Tests only: a fault a port meets
is fixed where it is, with that port as its test, and named in the Comments. Port the behaviour, not
the old test's words; repeat no test 9 has. Delete no old test file yet: 28 does.

## Done when

- Every port listed for `test_admin_9`, `test_project_9`, `test_project_check_9`, `test_table_methods`,
  `test_change_and_remove_9`, `test_promote_9`, `test_scheduled_runs_9` and `test_lineage_on_9` stands,
  and the engine's tests that only borrow the old shell for their setup borrow 9's.
- D12: `test_html_page.py` reads every file of the Toolbox.
- The Comments list each old file of this group and whether 28 may delete it whole.

## Files

- `tests/`

## Comments
