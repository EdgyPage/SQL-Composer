# Audit: Decisions, writes, Self-reads and Seeds

Throwaway Projects behind each "tried" are in `decisions/` beside this file.

## tests/test_decisions.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| test_each_open_line_is_a_decision_of_its_kind | HELD | test_project_check_9 an_open_decision_line_is_named_with_its_file; guessed type: test_convert_9 a_guessed_type_waits... 9 has no KEY or LOCATION Decision (tickets 13, 14) |
| test_a_todo_that_is_no_decision_and_a_comment_wait_on_nothing | HELD | test_project_check_9 an_answered_decision_line_and_a_todo_of_your_own_are_not_named |
| test_a_docstring_todo_is_counted_once_as_waiting_on_nothing | DROP | todo_lines, write_decisions' report of TODO lines, goes with the decisions cell (B1, B13: only Decision lines wait) |
| test_each_todo_line_is_given_by_its_line_in_the_file | DROP | as above |
| test_a_placeholder_names_itself_and_its_docstring_is_not_read | HELD | test_project_check_9 a_decision_line_holding_a_placeholder..., ..._whose_text_holds_angle_brackets_is_not_named; add_table_9 the_waiting_decision_lines_are_printed |
| test_an_answer_is_written_into_each_open_line | HELD | test_project_9 a_decision_line_is_rewritten_and_every_other_byte_kept |
| test_none_answers_a_key_that_none_names | DROP | no key Decision in 9; key= is edited in the file (B1) |
| test_a_location_left_none_is_open_with_its_todo_taken_off | DROP | 9 refuses convert until location_root is given; no open location line (ticket 13) |
| test_a_line_made_already_is_kept_and_a_different_answer_named | DROP | write_decision rewrites the line it names on purpose (ticket 06; its docstring) |
| test_a_type_for_a_column_not_guessed_is_named | HELD | test_project_9 a_decision_the_file_has_no_line_for_is_refused_and_the_file_kept |
| test_write_decisions_writes_each_answer_and_says_what_is_left | DROP | decisions cell and Table reference from add_references gone (B1, ticket 14) |
| test_an_answer_that_matches_nothing_is_refused_writing_nothing | PORT | Only the wrong-table row lives on: write_decision of a table with no file. The rest is the decisions cell (gone) or HELD by a_decision_the_file_has_no_line_for. FAULT 6 |
| test_each_answer_that_matches_nothing_is_named_at_once | DROP | decisions cell gone; write_decision takes one answer |
| test_a_tag_answered_already_is_a_match_for_its_new_answer | HELD | test_project_9 a_decision_line_is_rewritten... rewrites an answered line (KIND "rebuilt" to "history") |
| test_a_decisions_cell_not_by_table_is_refused | DROP | decisions cell gone |
| test_a_tag_holding_itself_is_an_open_decision_naming_where_it_stands | HELD | test_convert_9 each_script_tag_waits_in_the_file_until_answered (the tag and the line; 9 names no script line) |
| test_a_tag_answered_is_written_into_its_line_its_comment_kept | HELD | same test, and test_project_9 every_other_byte_kept |
| test_a_tag_answered_again_is_written_over_the_old_value_and_said | HELD | test_project_9 every_other_byte_kept; the "in place of" report is gone with write_decisions |
| test_a_tag_answer_in_a_form_that_cant_stand_there_is_named | PORT | bare date: HELD by test_script_tags script_tag_refuses_a_date_with_no_quotes; number, blank: script_tag_refuses_what_isnt_text and its isn't-text branch; quoted twice inside quotes: held by nothing, and 9 is wrong. FAULT 4 |
| test_tags_that_arent_a_dict_write_nothing_here_as_write_decisions_refuses_them | DROP | decisions cell gone |
| test_a_tag_is_answered_by_its_name_under_tags | DROP | is_answered gone |
| test_the_open_decisions_print_as_decisions_to_paste | DROP | DECISIONS to paste gone (B10, ticket 14: lines in the file) |
| test_a_fill_in_pasted_and_left_is_no_answer | HELD | test_project_check_9 a_decision_line_holding_a_placeholder...; tried, "<FILL IN>" is still open and script_tag refuses it |
| test_what_is_left_of_a_fill_in_is_no_answer_either | DROP | <FILL IN> is only the decisions cell's |
| test_a_tag_of_a_table_with_tags_names_them_when_none_is_close | HELD | test_project_9 a_decision_the_file_has_no_line_for... |
| test_each_write_proposes_its_tables_kind_saying_why | PORT | tried in 9: all six right; test_convert_9 holds only WRITE = None |
| test_a_proposed_kind_is_open_until_accepted_then_read_as_answered | DROP | 9 writes a proposed KIND as made (ticket 13), no accepting |
| test_a_kind_that_cant_be_written_is_refused | PORT | 9 takes any text in KIND and WRITE. FAULT 7 |
| test_a_table_with_no_kind_line_has_no_kind_to_answer | HELD | test_project_9 a_decision_the_file_has_no_line_for... |

## tests/test_decisions_for_every_table.py: delete

| Test | Verdict | Where held, or why |
|---|---|---|
| test_all_tables_answers_every_table_the_notebook_names | DROP | all_tables is the decisions cell's; 9 answers each table in its own file (B1, ticket 14) |
| test_a_tables_own_kind_overwrites_all_tables_and_answering_again_changes_it | DROP | as above |
| test_all_tables_accepting_each_proposed_kind_leaves_one_with_none_open | DROP | as above |
| test_a_tables_own_answer_overwrites_all_tables_kind_by_kind | DROP | as above |
| test_a_tag_answered_with_a_run_value_is_written_into_every_table | HELD | test_convert_9 one_import_fills_bare_and_quoted_tags_on_each_run_day_and_with_an_override (one table; writing into every table is all_tables, gone) |
| test_a_tag_no_table_of_the_tables_holds_is_passed_over_for_that_table | DROP | table_answer, all_tables |
| test_the_location_under_a_root_is_its_database_folder_then_its_table | KEEP | location_under is in decision_types.py: import it from there, move to a file that stays (test_convert_9) |
| test_a_seed_under_all_tables_is_passed_through_for_each_table | DROP | B5, all_tables |
| test_an_answer_all_tables_cant_give_is_refused_writing_nothing | DROP | all_tables |
| test_all_tables_with_no_tables_given_is_refused | DROP | all_tables |
| test_a_table_given_with_no_table_reference_is_refused | DROP | all_tables |
| test_a_tag_more_than_one_table_holds_is_offered_under_all_tables | DROP | paste_lines |
| test_a_tag_bare_in_one_table_and_quoted_in_another_stays_with_each | DROP | paste_lines |
| test_check_offers_all_tables_for_the_batch | DROP | paste_lines, all_tables |
| test_the_decision_step_is_done_once_all_tables_answers_each | DROP | Workflows gone |
| test_each_write_step_gives_write_decisions_the_notebooks_tables | DROP | Workflows gone |
| test_do_next_writes_all_tables_into_every_table_of_the_batch | DROP | Workflows gone |
| test_the_decisions_cell_says_all_tables | DROP | Workflows gone |

## tests/test_write_decision.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| test_each_write_proposes_how_it_adds_its_rows_saying_why | PORT | tried: right for all four; held by nothing (one test with each_write_proposes_its_tables_kind) |
| test_a_final_query_is_proposed_a_history_table_with_a_new_rows_write | KEEP | engine, converting.py; import TableKind and TableWrite from decision_types |
| test_a_new_rows_write_is_read_back_from_its_hive | DROP | proposed_write_of_hive is called by project.py alone (new_table), so it goes with it: dead code after 28 |
| test_accepting_new_rows_writes_it_into_write_and_answering_again_changes_it_back | DROP | 9 records WRITE and leaves write() to the user (ticket 13, stop 8); with_write_answered goes too |
| test_replace_partition_writes_insert_overwrite_into_write | DROP | as above |
| test_a_named_partition_is_kept_as_the_answer_rewrites_the_write | DROP | as above |
| test_a_write_that_cant_be_written_is_refused | PORT | with a_kind_that_cant_be_written: "daily" is taken in silence. FAULT 7. "no Partition to replace" is dropped with the rewriting |
| test_a_rebuilt_table_has_no_write_to_answer | DROP | no cross-check of KIND and WRITE in 9; the WRITE line always stands (B1) |
| test_a_table_with_no_write_line_has_no_write_to_answer | HELD | test_project_9 a_decision_the_file_has_no_line_for... |
| test_all_tables_accepts_each_tables_proposed_write_and_offers_an_open_one_once | DROP | all_tables |
| test_a_final_querys_table_is_proposed_history_new_rows_and_every_column_its_key | PORT | tried: right (history, new_rows, every column its key, INSERT_INTO(..., only_new_rows=True)). Its "append" refusal is dropped |
| test_promote_refuses_a_history_table_whose_write_is_open | PORT | 9 promotes with Decisions open. FAULT 5 |

## tests/test_proposals.py: delete

| Test | Verdict | Where held, or why |
|---|---|---|
| test_all_tables_accepts_each_proposed_key_as_if_typed | DROP | all_tables; a proposed key is written as made (ticket 13), HELD so by test_convert_9 the_preview_types_and_key_reach_the_file_after_a_join |
| test_a_tables_own_key_wins_and_one_with_no_proposal_stays_open | DROP | as above |
| test_a_tables_own_key_of_proposed_accepts_its_proposal | DROP | as above |
| test_check_offers_accepting_every_proposed_key_at_once | DROP | as above |
| test_check_names_each_proposed_line_left_until_it_is_accepted | DROP | no "# proposed" lines in 9 |
| test_one_proposed_key_is_not_offered_for_every_table | DROP | paste_lines |
| test_add_references_proposes_each_key_from_the_rows_and_checks_it | DROP | ticket 10: add_table writes a source from DESCRIBE and SHOW PARTITIONS alone, no key |
| test_one_table_proposed_is_accepted_by_its_own_line | DROP | as above |
| test_a_table_with_no_id_column_keeps_its_key_and_first_line_todo | DROP | as above |
| test_what_one_row_is_and_what_doesnt_add_up_are_proposed | DROP | as above; source_text writes no does_not_add_up |
| test_does_not_add_up_is_proposed_from_names_and_types | DROP | proposed_does_not_add_up is add_references' alone |
| test_another_key_answered_proposes_what_one_row_is_again | DROP | as above |
| test_accepting_a_proposed_key_from_the_rows_leaves_no_todo_line | DROP | as above |

## tests/test_newest_version_decision.py: delete

| Test | Verdict | Where held, or why |
|---|---|---|
| test_answering_a_newest_version_write_writes_its_version_line_and_its_write | DROP | 9 has no VERSION line and rewrites no write() (ticket 13, stop 8). The write's Hive: HELD by test_newest_version_write |
| test_a_version_answered_alone_changes_the_column_and_text_is_warned_of | DROP | as above; the text warning HELD by test_newest_version_write a_version_column_of_text_warns... |
| test_another_write_answered_later_takes_the_version_line_out | DROP | as above |
| test_a_newest_version_write_with_no_key_or_no_version_column_is_refused | DROP | as a Decision; no Key HELD by test_newest_version_write a_table_with_no_key_is_refused |
| test_a_version_that_names_no_column_is_refused | DROP | as a Decision; HELD in the engine by anything_but_one_of_its_own_columns_is_refused |
| test_a_version_column_hive_cant_order_is_refused_naming_its_type | HELD | test_newest_version_write a_version_column_hive_cant_order_is_refused_naming_its_type |
| test_a_version_for_a_write_that_isnt_newest_version_is_refused | DROP | no version answer |
| test_a_newest_version_write_under_all_tables_is_refused | DROP | all_tables |
| test_a_rebuilt_table_has_no_newest_version_write | DROP | no version answer |
| test_a_partition_column_is_no_version_column | HELD | test_newest_version_write a_partition_column_is_refused_and_a_column_outside_the_key_suggested |
| test_an_open_version_line_waits_while_the_write_is_newest_version | DROP | no VERSION line |

## tests/test_newest_version_write.py: keep

| Test | Verdict | Where held, or why |
|---|---|---|
| test_a_named_partition_reads_the_rows_held_there_once_beside_the_new_rows | KEEP | engine |
| test_filled_from_the_rows_the_rows_held_are_joined_to_the_partitions_they_land_in | KEEP | engine |
| test_a_column_named_like_its_markers_is_never_read_as_two_things | KEEP | engine |
| test_a_newer_version_replaces_the_row_held_and_an_older_one_is_left_out | KEEP | engine |
| test_a_tie_goes_to_the_new_row | KEEP | engine |
| test_a_key_the_new_rows_dont_name_is_kept_and_of_several_new_versions_the_highest | KEEP | engine |
| test_a_write_sent_twice_keeps_the_same_rows | KEEP | engine |
| test_a_key_whose_newer_version_lands_in_another_partition_keeps_its_older_one | KEEP | engine |
| test_its_key_needs_no_proof_from_its_rows | KEEP | engine |
| test_anything_but_one_of_its_own_columns_is_refused | KEEP | engine |
| test_a_partition_column_is_refused_and_a_column_outside_the_key_suggested | KEEP | engine |
| test_a_table_with_no_key_is_refused | KEEP | engine |
| test_a_version_column_hive_cant_order_is_refused_naming_its_type | KEEP | engine |
| test_a_version_column_of_a_type_hive_orders_is_taken_quietly | KEEP | engine |
| test_a_version_column_of_text_warns_that_10_sorts_before_9 | KEEP | engine |
| test_its_hive_is_proposed_a_newest_version_write_by_its_version_column | DROP | proposed_write_of_hive and newest_version_of_hive are called by project.py alone; then drop the file's imports of converting and decisions |

## tests/test_self_read.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| test_a_self_from_is_written_from_the_rows_held_before_its_write | PORT | run_tables is gone, SavedTable.write(execute) does it; tried on the stand-in warehouse: right |
| test_a_self_join_is_written_from_the_rows_held_before_its_write | PORT | with the test above; run_tables gone |
| test_a_table_reading_a_self_reader_waits_on_it_alone | PORT | as build_run's order; tried: kept, seen, seen_count |
| test_a_loop_of_two_tables_is_still_refused_naming_only_its_tables | PORT | run_tables gone; build_run refuses it, tried: right, names only the loop's tables |
| test_check_names_no_loop_for_a_self_read | PORT | tried: "Nothing to do" |
| test_check_names_a_loop_of_two_tables_beside_a_self_read | PORT | FAULT 3 |
| test_the_project_lineage_draws_a_self_read_as_a_read_of_its_earlier_rows | PORT | only the setup changes: 9 table files, lineage.export_project_lineage(root); tried: right. No 9 test names a Self-read |
| test_a_scheduled_run_builds_a_self_reader_once_before_what_reads_it | PORT | tried: right |
| test_a_scheduled_run_builds_a_self_reader_it_names_itself | PORT | same test as above |
| test_export_lineage_draws_a_self_read_from_the_rows_held_before_the_write | KEEP | engine; drop the file's old fixtures and imports |
| test_a_self_read_in_a_derived_table_is_of_the_rows_held_before_the_write | KEEP | engine |
| test_a_self_read_waits_on_a_write_of_its_table_given_before_it | KEEP | engine |
| test_export_lineage_still_refuses_a_loop_of_two_statements | KEEP | engine |

## tests/test_written_read_written.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| test_a_state_based_script_keeps_the_write_its_readers_saw | PORT | 9 refuses this very script. FAULT 1. With a CREATE of main just before its INSERT it converts and reads as it should |
| test_each_later_write_is_a_note_in_batch_md_with_its_hive | PORT | batch.md is gone (ticket 13), the note is not replaced. FAULT 2b |
| test_each_later_write_is_a_note_in_its_tables_checklist | PORT | checklist gone; same fault, one test |
| test_only_the_tables_read_as_they_were_get_a_table_reference_from_describe | PORT | tried: sources written are ops.job_owners and ops_reports.owner_history alone; one test with the first |
| test_insert_intos_before_the_read_stack_and_the_write_after_it_is_a_note | PORT | tried: stacked, the later write left out |
| test_a_tables_read_of_itself_splits_nothing | PORT | tried: the last INSERT OVERWRITE is the logic |
| test_a_table_written_twice_with_no_read_between_keeps_its_last_overwrite | PORT | tried: right |
| test_a_read_before_the_first_write_reads_the_table_as_it_was_and_splits_nothing | PORT | tried: right |
| test_two_tables_each_reading_the_other_across_scripts_are_refused | PORT | tried: refused, no table file written |
| test_a_read_in_another_script_splits_nothing | PORT | tried: right |

## tests/test_no_cell_of_your_own.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| test_no_notebook_a_project_ships_asks_for_a_cell_of_your_own | PORT | 9's admin/onboarding.ipynb asks for a new cell. FAULT 8 |
| test_each_call_a_step_asks_you_to_run_has_its_cell | PORT | as one test over 9's notebooks: each call a notebook asks for has its cell in it or in workbench.ipynb; project.check() has none. FAULT 8 |
| test_each_step_you_run_has_a_cell_under_its_heading | DROP | Workflows gone |
| test_the_workflows_with_names_and_decisions_read_straight_down | DROP | Workflows gone |
| test_a_notebooks_intended_path_is_its_first_cells_in_order | DROP | Workflows gone |
| test_the_intended_paths_text_sends_you_only_down | DROP | Workflows gone |
| test_the_runner_stopping_at_a_decision_sends_you_to_the_cell_under_it | DROP | run_workflow gone |

## tests/test_seed_limits.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| test_a_seed_copies_the_partitions_its_limits_name | KEEP | seed_copy is public and in unchecked.py, which 28 keeps; B5 drops only the action and the line. (If 28 also takes seed_copy out of public.py, these five go) |
| test_a_run_values_function_is_called_once_for_its_limit | KEEP | as above |
| test_a_limit_that_doesnt_fit_is_refused | KEEP | as above |
| test_a_table_with_no_partitions_copies_everything | KEEP | as above |
| test_a_history_tables_seed_limits_are_a_decision_and_a_rebuilt_table_has_none | DROP | B5 |
| test_a_tables_own_seed_answer_limits_its_seed | DROP | B5 |
| test_all_tables_seed_limits_each_table_with_that_partition_column | DROP | B5 |
| test_a_seed_answer_that_matches_nothing_is_refused | DROP | B5 |
| test_a_run_value_limits_a_seed | DROP | B5; a function as a limit is in the KEEP test of seed_copy |
| test_an_empty_list_or_a_number_that_isnt_one_is_refused | KEEP | as seed_copy above |
| test_all_tables_seed_naming_no_tables_column_is_refused | DROP | B5 |
| test_all_tables_seed_says_which_tables_it_was_written_into | DROP | B5 |

## tests/test_seed_widened.py: delete

| Test | Verdict | Where held, or why |
|---|---|---|
| test_months_count_back_calendar_months_both_ends_included | DROP | B5, seeding.py |
| test_the_months_form_is_one_range_from_the_newest_value | DROP | B5, seeding.py |
| test_a_report_writes_each_run_of_days_in_a_row_as_one_range | DROP | B5, seeding.py |
| test_a_months_limit_counts_back_from_the_newest_partition | DROP | B5 |
| test_a_date_written_without_dashes_keeps_its_form | DROP | B5 |
| test_no_date_partition_proposes_nothing | DROP | B5 |
| test_an_unpartitioned_history_table_is_copied_whole | DROP | B5 |
| test_dt_with_hour_limits_dt_and_loads_every_hour | DROP | B5 |
| test_a_rebuilt_table_has_no_seed | DROP | B5 |
| test_a_history_table_with_no_seed_line_loads_the_proposed_month | DROP | B5 |
| test_a_months_limit_that_isnt_a_whole_number_is_refused | DROP | B5 |
| test_the_run_as_of_a_day_changes_only_its_today | DROP | B5; with_today is seeding.py's, and converting.day_on_column is read by seeding.py alone, so it goes too |

## Possible faults

1. **A table that reads a converted table and itself is refused.** `onboarding.convert` of
   `INSERT OVERWRITE TABLE rep.stage SELECT j.job_id FROM ops.jobs j; INSERT OVERWRITE TABLE rep.main
   SELECT s.job_id FROM rep.stage s UNION ALL SELECT m.job_id FROM rep.main m;` stops: "job_id is bigint in
   its 1st Statement and string in its 2nd"; a LEFT JOIN of itself stops on "a string column". The old
   shell converts both. Cause, as read: `write_python` types the first file by `typed_selected_columns`,
   from the original tree, which names rep.stage, while `types` holds it as mart_dev.stage_rep; every type
   is then "" and stands as "string". The original's DESCRIBE isn't asked, as query=None there. The state-based script of 8.11 (Q13) is refused so.
2. **A script creating the final table before the one it reads.** `CREATE TABLE rep.main; CREATE TABLE
   rep.stage; INSERT rep.stage; INSERT rep.main FROM rep.stage`: 9 refuses the lot, sending DESCRIBE
   rep.stage or asking to add mart_dev.stage_rep. With stage created first it converts. The old shell
   skips main, so the ordering fault is older (converting.in_batch_order, a CREATE given its table's
   reads), but 9 now writes nothing. test_newest_version_convert's CREATE at the top works when folded.
   **2b.** A statement convert leaves out is never said: a later write (the state the next run reads) is
   in .original.hql, not in the logic, and neither the print, the .py nor check() says so.
3. **check() doesn't name a loop.** Two table files that read each other, each importing the other below its
   own SavedTable: check() says "Nothing to do"; the lineage page says a loop, and that
   "project.check() names the logic cell" and "run_tables refuses them". With the imports at the top it is
   a circular ImportError. loop_lines in project_lineage.py is called by project.py alone.
4. **A tag inside quotes answered with quotes of its own.** `'<PARM="KINDX"/>'` answered "'nobody'": check()
   says nothing to do and hive() gives `event_type = '\'nobody\''`, which matches no row. 8.x refused it.
5. **promote() copies a table with open Decisions to Prod.** Tried with WRITE, REVIEWED and a Script tag
   open: "Wrote tables/mart_prod/t.py" with no word of them. 8.x refused. No 9 ticket settles it.
6. **write_decision of a table with no file** raises a bare FileNotFoundError with a full path, where
   Project.table refuses, naming the file it looked for.
7. **KIND = "daily", WRITE = "sometimes"** are taken, and check() says nothing to do. Only
   change_column finds the KIND later.
8. **admin/onboarding.ipynb says "Run `print(project.check())` in a new cell"** of the workbench, which has
   no check() cell. The user's rule of 8.4 is that no intended step needs a cell of their own.

Smaller: a table whose query proves no Key gets no key= and no word of it (8.x asked); script_tag's
refusal still names "the convert notebook's decisions cell" (28's docstring line covers it).
Dead once project.py goes: proposed_write_of_hive, proposed_kind_of_hive, newest_version_of_hive,
with_write_answered, day_on_column, loop_lines; check each with test_dead_code.
