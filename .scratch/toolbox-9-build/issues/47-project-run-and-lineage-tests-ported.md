# The Project, run, lineage and admin tests ported to 9

Type: task
Status: resolved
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

- Tests phase, 2026-12-23. The seam is a Project of 9 on disk, driven through `Project`, a table's own methods, `run_log()` and the two lineage exports. The ports end `tests/test_admin_9.py`, `test_project_9.py`, `test_project_check_9.py`, `test_table_methods.py`, `test_change_and_remove_9.py`, `test_promote_9.py`, `test_scheduled_runs_9.py` and `test_lineage_on_9.py`. As ports of what 9 does already, they pass: none met a fault, so there is nothing to implement. Tickets 43 and 44 had written the ports that waited on a fault. The new texts they show wait for the whole-suite run with `SNAPSHOT_WRITE=1`: the snapshot is the only error left in the files changed.
- Engine tests on 9's setup, in place: `test_connect.py`, `test_python_steps.py`, `test_lineage_state.py`, `test_lineage_difference.py`, `test_effective_logic.py`, `test_html_page.py`, `test_build_run.py`, `test_built_run.py`, `test_guards_warn.py`; and with the old shell's tests moved below a mark, `test_run_values.py`, `test_export_hive.py`, `test_newest_version_write.py`, `test_self_read.py`, `test_seed_limits.py`, `test_admin_alters.py`. D12: `test_html_page.py` reads every file of the Toolbox, its subfolders too, and none breaks it.
- Not ported: a prod `location=` set by hand (checked.md's section 4, for the user); the words of a refusal or page naming a call 9 lacks (D3, ticket 50), so the difference with no recording is held as refused and no more; `test_an_action_given_many_names_records_once`, not worth holding by checked.md. Seen: a build's failure outside `log.day` doesn't say which tables were written before it, as 8.x's did beside START_FROM.
- Old files 28 may delete whole: `test_fresh_start`, `test_nothing_left_behind`, `test_check_open_kinds`, `test_check_unrecorded`, `test_where_it_records`, `test_prod_building_blocks`, `test_promotion`, `test_scheduled_runs`, `test_new_scheduled_run`, `test_new_run_value`, `test_run_logs`, `test_run_lineage_and_describe_logic`, `test_lineage_notebook`, `test_no_cell_of_your_own`, `test_seed_widened` (with `seeding.py`), `test_workflow_steps`, `test_schedule_workflow`, and `repo/test_workflow_graph` (with its tool). `test_project_lineage` too, in the same commit as the marked parts of `test_build_run.py` and `test_built_run.py`, which import its LOGIC.
- Whole once ticket 46's ports to `test_add_table_9.py` and `test_convert_9.py` stand: `test_project`, `test_database_settings`, `test_run_workflow`.
- Not whole. From the line "Goes with the old shell: ticket 28 deletes from here down" to the end, with the imports only that part uses: `test_connect`, `test_run_values`, `test_export_hive`, `test_python_steps`, `test_lineage_state`, `test_lineage_difference`, `test_effective_logic`, `test_newest_version_write`, `test_self_read`, `test_seed_limits`, `test_admin_alters`, `test_build_run`, `test_built_run`. All but `test_the_readme_names_each_template_the_toolbox_ships`, whose list becomes `TEMPLATES_9` with ticket 29's README: `test_project_templates`. Kept whole: `test_html_page`, `test_guards_warn`. `test_workflows_page` stays for ticket 30, and `repo/test_one_source_of_steps` until its port (every call the docs quote exists) follows 29, 31 and 50.
- Implement phase, 2026-12-23. Nothing built: the changed test files were run again and every test passes; the 53 errors, all at teardown, are texts `tests/snapshot/known.txt` lacks, for the whole-suite phase. Choice left as it is: a build's failure outside `log.day` still names no table written before it, as no port in checked.md asks for it.
- Fix phase, 2026-12-23. Outside Files: `docs/main/examples.html` written again by `tools/example_gallery.py`; the base commit ddc9294c, where a SavedTable made in a cell shows its Hive, had left one label stale.
- Review fixes, 2026-12-23. The two reviewers' findings: the old shell's helpers renamed, `make_table_reading` shared from `test_lineage_on_9.py`, "source table" reworded, and a table only a Scheduled run writes held as keeping its rows while the run doesn't build. In `test_build_run.py`, a SELECT in a list is held as refused by 9 for its lack of a name. The three list tests below the mark still go with the old shell: only 8.x's `load` marks a SELECT with its logic function, so 9 names none in a list, and its refusal comes before the one of two from one function.
- `tests/journeys/test_workflow_journeys.py` is ticket 46's to judge: its new journeys file ports it. This ticket's ports from it (audit-workflows.md's PORT 8, 10 and 11) stand in `test_promote_9`, `test_scheduled_runs_9` and `test_lineage_on_9`, so 28 may delete it whole once 46's file stands.
- Whole-suite phase, 2026-12-23. `tests/snapshot/known.txt` and `known-30.34.0.txt` were written again by whole-suite runs with `SNAPSHOT_WRITE=1`, at the pin and at 30.34.0, every test passing, for the texts the new tests show. In `tests/conftest.py`, the `TableLogic` type hint is imported from `table_logic.py`, not the old shell.

- Coordinator (47): promote() run again keeps a prod `location=` set by hand, and says so, unless it is
  a blank or a folder of the dev tables: a table in the warehouse stays in its folder whatever its
  file says. Held in `tests/test_promote_9.py`. The refusal's words stay for ticket 50.

## Answer

What the old shell's Project, run, lineage and admin tests held, 9's own tests now hold. No port met
a fault, so the Toolbox is unchanged.

- The ports end the eight 9 test files the first Done when line names. What tickets 43 and 44 had
  already written with their fixes isn't repeated.
- The engine's tests that borrowed the old shell for their setup now borrow 9's, in place. Where a file
  also tests the old shell itself, those tests are below the line "Goes with the old shell: ticket 28
  deletes from here down".
- D12: `test_html_page.py` reads every file of the Toolbox, in its subfolders too.
- The Comments list each old file of this group and whether 28 may delete it whole, now or once
  ticket 46's ports stand.

The second and third Done when lines hold. The first waits on one port, so the ticket stays open:

- `promote()` run again over a prod file whose `location=` was set by hand: it writes over it and
  archives the old copy. checked.md's section 4 leaves what it should do to the user, and the port
  follows that answer.

A Lineage difference asked for before any recording is held as refused, writing no page. Its words
still name a call 9 lacks (D3); ticket 50 changes them, and its own test reads them.
