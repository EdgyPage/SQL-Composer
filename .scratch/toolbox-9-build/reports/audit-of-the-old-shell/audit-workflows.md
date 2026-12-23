# Audit: the Workflow tests against Toolbox 9

Read-only, on toolbox-9 at 8d4577e6. 'Tried' means run on throwaway Projects in a scratch folder (a.py to m.py) against tools/workflow_warehouse.py's Warehouse. Nothing of the suite was run.

## tests/test_run_workflow.py

Plan: port-some. 39 tests: 18 DROP, 11 HELD, 10 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_a_name_no_workflow_has_is_refused` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_a_workflow_not_started_says_where_to_name_what_it_works_on` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_it_stops_at_an_open_decision_and_goes_on_once_it_is_answered` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07); a waiting Decision line is tests/test_convert_9.py::test_each_script_tag_waits_in_the_file_until_answered. The source's Key it answers has no 9 twin: fault 4 |
| `test_a_compare_that_cant_read_its_dev_table_stops_nothing` | HELD | tests/test_compare_9.py::test_warehouse_failure_is_kept_in_full_in_the_report (a failed read is a result, not an error); finished/ dropped (story 25) |
| `test_a_step_that_ran_and_isnt_done_stops_it` | DROP | no batches, finished/ or batch index in 9 (story 25) |
| `test_rename_in_the_names_cell_names_a_copy_in_dev` | HELD | tests/test_convert_9.py::test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage (rename= gives the Dev name) |
| `test_staging_given_as_a_list_is_refused_as_its_cell_refuses_it` | PORT | PORT 4. 9 does it wrong: AttributeError (fault 2) |
| `test_a_names_cell_naming_several_batches_runs_each_and_a_stop_names_which` | DROP | no batches, finished/ or batch index in 9 (story 25) |
| `test_a_dry_run_sends_nothing_and_says_each_hive` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07); table.hive() shows a table's Hive |
| `test_change_a_saved_table_with_no_change_given_says_to_pass_it` | HELD | tests/test_change_and_remove_9.py::test_change_given_no_change_is_refused_and_nothing_sent |
| `test_each_workflow_notebook_has_its_run_cell` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_a_promote_named_in_a_project_with_a_reference_sheet_starts_at_its_first_step` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_files_left_empty_reads_every_hql_beside_the_notebook_in_name_order` | PORT | PORT 3: convert(files=[]). Tried: right |
| `test_files_left_empty_with_no_hql_beside_the_notebook_is_refused` | PORT | PORT 3. Tried: refused, nothing written |
| `test_a_file_outside_the_project_is_read_where_it_is` | PORT | PORT 3. Tried: right |
| `test_hive_given_as_text_is_kept_in_the_batchs_scripts` | HELD | tests/test_convert_9.py::test_convert_keeps_the_original_and_drawing_without_a_batch (.original.hql) |
| `test_each_its_own_batch_refuses_scripts_reading_each_others_tables` | DROP | no batches, finished/ or batch index in 9 (story 25); one convert orders them, tests/test_convert_9.py::test_several_files_share_the_existing_source_without_a_connection |
| `test_each_its_own_batch_refuses_two_files_of_one_name` | PORT | PORT 3. Tried: refused, nothing written |
| `test_each_its_own_batch_names_each_batch_in_check` | DROP | no batches, finished/ or batch index in 9 (story 25) |
| `test_promote_left_empty_with_no_finished_table_says_so_and_stops` | DROP | promote() is a call on one table (ticket 11, story 16); no finished/ (story 25) |
| `test_promote_given_no_table_is_refused` | DROP | promote() takes no list (ticket 11, story 16) |
| `test_new_table_makes_a_table_from_its_query_a_batch_of_one_in_dev` | HELD | tests/test_convert_9.py::test_convert_writes_editable_logic_and_its_export_beside_it |
| `test_a_table_made_from_its_query_has_files_naming_new_table` | DROP | no new_table, checklist, scan or batch.md (stories 14, 25) |
| `test_a_query_reading_a_list_typed_in_has_its_columns_typed` | PORT | PORT 5. Tried: right |
| `test_a_query_kept_whole_as_hive_has_its_columns_typed` | PORT | PORT 5. Tried: right. test_a_whole_unchecked_query_names_the_type_its_functions_return holds the annotation alone, not the columns |
| `test_new_table_from_a_query_refuses_a_table_outside_the_dev_database` | DROP | convert takes a name without a Database and writes under DEV (ticket 13). See fault 3 for a dotted name |
| `test_new_table_refuses_a_query_for_a_table_it_isnt_given` | DROP | no QUERIES dictionary; one query a call (story 14) |
| `test_new_table_from_a_query_adds_the_table_reference_of_a_source_with_none` | HELD | tests/test_convert_9.py::test_convert_writes_editable_logic_and_its_export_beside_it (DESCRIBE sent, the source's file made). Its proposed Key isn't in 9: fault 4 |
| `test_new_table_from_a_query_with_no_connection_is_refused_at_once` | PORT | PORT 2. Tried: right |
| `test_convert_with_no_connection_stops_at_its_first_step_and_writes_no_batch` | PORT | PORT 2. Tried: right |
| `test_a_batch_that_made_no_saved_table_converts_again_when_its_notebook_runs_again` | HELD | tests/test_convert_9.py::test_a_refused_convert_takes_out_only_the_source_it_wrote (nothing is left, so the same call runs again; tried) |
| `test_a_dry_run_shows_the_describe_of_a_reference_it_would_add_and_writes_nothing` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_new_table_from_a_query_keeps_a_table_reference_there_already` | HELD | tests/test_convert_9.py::test_several_files_share_the_existing_source_without_a_connection (source bytes unchanged) |
| `test_new_table_from_a_query_needs_your_query_for_a_source_with_no_table_reference` | HELD | tests/test_convert_9.py::test_a_missing_source_needs_query_and_leaves_the_project_unchanged |
| `test_new_table_from_a_query_refuses_a_source_whose_describe_fails` | HELD | tests/test_convert_9.py::test_a_refused_convert_takes_out_only_the_source_it_wrote |
| `test_new_table_from_a_query_refuses_hive_that_isnt_one_query` | DROP | no new_table; convert takes a CREATE or a script as well (ticket 13) |
| `test_new_table_from_a_query_refuses_a_table_it_made_already` | HELD | tests/test_convert_9.py::test_a_conflict_on_the_last_table_stops_every_write_and_lists_each_answer |
| `test_convert_given_overwrite_true_is_refused_with_the_overwrite_to_paste` | PORT | PORT 4: refused in 9 (TypeError) and no 9 test holds it; the dictionary to paste comes from the conflict stop |
| `test_overwrite_true_in_the_convert_notebooks_names_cell_stops_step_1` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07); the refusal is PORT 4 |

## tests/test_workflow_steps.py

Plan: port-some. 22 tests: 18 DROP, 3 HELD, 1 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_new_tables_logic_step_is_done_once_its_preview_builds` | HELD | tests/test_project_check_9.py::test_a_table_whose_write_does_not_build_is_named_with_its_error |
| `test_new_table_checks_its_rows_with_preview_before_it_writes` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_the_change_is_written_once_the_change_cell_names_an_admin_statement` | DROP | change_a_saved_table's step 1 cell; 9 has SavedTable.change(...) (story 17, ticket 12) |
| `test_the_change_is_written_once_it_is_an_unchecked_statement_or_a_list` | DROP | change_a_saved_table's step 1 cell; 9 has SavedTable.change(...) (story 17, ticket 12) |
| `test_the_change_is_not_written_while_its_line_is_empty_or_commented` | DROP | change_a_saved_table's step 1 cell; 9 has SavedTable.change(...) (story 17, ticket 12) |
| `test_step_one_teaches_unchecked_hive_and_the_list` | DROP | change_a_saved_table's step 1 cell; 9 has SavedTable.change(...) (story 17, ticket 12) |
| `test_the_send_cell_sends_a_statement_an_unchecked_statement_or_each_of_a_list` | DROP | change_a_saved_table's step 1 cell; 9 has SavedTable.change(...) (story 17, ticket 12); the engine's sends are tests/test_admin_module.py::test_every_step_of_the_move_goes_to_execute |
| `test_an_unchecked_change_is_sent_once_admin_sent_csv_records_it` | PORT | PORT 6. 9 does it wrong today: the send isn't in admin/log.csv (fault 6, ticket 28's own O5) |
| `test_the_change_to_show_is_an_unchecked_statement_with_no_check_to_read` | HELD | tests/test_unchecked_statements.py::test_show_hive_marks_it_as_unchecked (the Hive shown; the runner's part drops) |
| `test_the_change_to_show_is_a_list_each_step_printed_and_each_check_read_once` | DROP | the runner's show_the_change, no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_a_change_of_none_and_a_list_of_none_are_refused` | HELD | tests/test_change_and_remove_9.py::test_change_given_no_change_is_refused_and_nothing_sent |
| `test_the_check_is_run_before_the_send_from_the_hive_show_hive_prints` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_the_check_its_check_first_line_names_has_a_cell_that_reads_it` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_run_workflow_reads_the_check_a_change_names_first` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_a_table_reference_is_written_once_its_columns_are_with_its_docstring_unchanged` | DROP | no Table reference apart from the table's file (B1) |
| `test_reference_from_logic_writes_the_columns_preview_gives` | DROP | no reference_from_logic: a table is one file (B1) |
| `test_reference_from_logic_says_a_key_it_proposes_is_from_the_logic` | DROP | no reference_from_logic (B1) |
| `test_reference_from_logic_keeps_one_whose_columns_you_wrote` | DROP | no reference_from_logic (B1) |
| `test_a_step_no_file_tells_of_says_so` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_a_step_that_only_reads_waits_on_nothing_and_is_named_beside_the_next` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_a_todo_line_left_is_counted_and_waits_on_nothing` | DROP | 9 writes no TODO line and check() passes over one of yours: tests/test_project_check_9.py::test_an_answered_decision_line_and_a_todo_of_your_own_are_not_named |
| `test_each_step_s_text_cell_says_its_goal_action_and_when_it_is_done` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |

## tests/test_schedule_workflow.py

Plan: delete. 7 tests: 6 DROP, 1 HELD.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_start_writes_the_schedule_notebook_its_names_cell_then_the_call` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_its_cell_does_what_new_scheduled_run_does_and_nothing_more` | HELD | tests/test_scheduled_runs_9.py::test_the_notebook_imports_a_tables_file_and_reruns_whole_days (the call makes the notebook), and test_a_named_append_warns_and_logs_its_settings_and_write (logged); registry gone (story 12) |
| `test_check_names_its_step_once_name_is_typed_and_do_next_runs_it` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_the_runner_runs_its_step_then_says_it_is_done` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07). project.new_scheduled_run([...]) of a list belongs to tests/test_new_scheduled_run.py's audit |
| `test_a_run_named_as_a_finished_convert_batch_is_still_made` | DROP | no batches, finished/ or batch index in 9 (story 25) |
| `test_the_scheduled_runs_notebook_no_longer_makes_runs_but_keeps_runs_and_tables` | DROP | no admin/scheduled_runs.ipynb (ticket 08's admin/) |
| `test_remove_archives_a_run_beside_the_other_removals` | DROP | no admin/remove.ipynb and no remove_scheduled_run in 9's Project (story 19 names tables and Conversions alone). Noted under gaps |

## tests/test_workflows_page.py

Plan: keep. 16 tests: 3 DROP, 13 KEEP.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_the_committed_page_is_what_the_tool_writes` | KEEP | ticket 30 writes the overview again as 9's actions; EXPECTED, HAND_OFFS and the tool's imports change |
| `test_every_workflow_and_the_excel_path_is_a_box_of_the_drawing` | KEEP | ticket 30 writes the overview again as 9's actions; EXPECTED, HAND_OFFS and the tool's imports change: EXPECTED is the list of actions |
| `test_every_workflow_workflows_py_holds_is_on_the_page` | DROP | 28 deletes workflows.py; the box test holds the list |
| `test_each_workflows_steps_are_its_notebooks_step_headings_in_order` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07). No notebook matches its glob since ticket 26, so it runs on nothing already |
| `test_each_workflows_steps_are_its_steps_in_workflows_py` | DROP | 28 deletes workflows.py |
| `test_the_excel_paths_steps_are_workflow_graphs` | KEEP | ticket 30 writes the overview again as 9's actions; EXPECTED, HAND_OFFS and the tool's imports change; the steps to say are convert_workbook, the Decision lines, compare, promote |
| `test_each_hand_off_is_an_arrow_between_two_boxes_and_said_on_both_parts` | KEEP | ticket 30 writes the overview again as 9's actions; EXPECTED, HAND_OFFS and the tool's imports change |
| `test_each_box_has_its_tripping_points` | KEEP | ticket 30 writes the overview again as 9's actions; EXPECTED, HAND_OFFS and the tool's imports change |
| `test_every_tripping_point_is_for_a_box_or_for_every_workflow` | KEEP | ticket 30 writes the overview again as 9's actions; EXPECTED, HAND_OFFS and the tool's imports change; its 'Run All' goes |
| `test_each_part_links_a_how_to_that_is_there` | KEEP | ticket 30 writes the overview again as 9's actions; EXPECTED, HAND_OFFS and the tool's imports change |
| `test_each_link_inside_the_page_lands_on_a_part` | KEEP | needs no old module |
| `test_the_page_is_built_by_the_page_module_and_holds_to_the_html_standard` | KEEP | html_page.py stays |
| `test_without_its_script_every_part_shows` | KEEP | needs no old module |
| `test_every_tag_on_the_page_is_closed` | KEEP | needs no old module |
| `test_the_readme_links_the_page_from_the_workflows` | KEEP | the README's section name changes with ticket 29 |
| `test_the_page_ships_in_mains_docs` | KEEP | needs no old module |

## tests/repo/test_workflow_graph.py

Plan: delete. 8 tests: 8 DROP.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_the_page_is_what_the_tool_writes` | DROP | a graph of workflows.py's steps, which 28 deletes; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_the_seven_workflows_are_drawn` | DROP | a graph of workflows.py's steps, which 28 deletes; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_each_step_has_what_it_needs_and_the_end_is_reached` | DROP | a graph of workflows.py's steps, which 28 deletes; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_each_step_is_one_of_the_four_kinds` | DROP | a graph of workflows.py's steps, which 28 deletes; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_fiddling_only_falls` | DROP | a graph of workflows.py's steps, which 28 deletes; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_a_gap_is_found` | DROP | a graph of workflows.py's steps, which 28 deletes; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_every_chart_a_user_reads_is_what_the_tool_writes` | DROP | a graph of workflows.py's steps, which 28 deletes; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07). Tickets 29 writes the README and how-to 29 again; if its program_flow or excel chart stays generated, this one test goes with it |
| `test_the_readme_has_each_workflows_chart_the_program_flow_and_the_excel_flow` | DROP | a graph of workflows.py's steps, which 28 deletes; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07). As above for program_flow and excel |

## tests/repo/test_one_source_of_steps.py

Plan: port-some. 5 tests: 4 DROP, 1 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_each_page_lists_each_workflows_steps_in_order` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_its_copilot_file_lists_each_workflows_steps_in_order` | DROP | Copilot files 13, 14, 16 and 17 are cut and 18 rewritten (ticket 31); no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_each_example_projects_workflow_notebook_runs_its_steps_in_order` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07). Runs on no notebook since ticket 26 |
| `test_its_copilot_file_quotes_each_steps_call` | DROP | as above, ticket 31 |
| `test_every_project_call_a_copilot_file_or_how_to_quotes_is_one_that_runs` | PORT | PORT 7, read against 9's Project, onboarding and SavedTable, and over the Toolbox's own messages too. 9's own text breaks it (fault 1). Green for docs once 29 and 31 land |

## tests/journeys/test_workflow_journeys.py

Plan: port-some. 60 tests: 28 DROP, 10 HELD, 22 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_convert_then_promote_one_script` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse. Tried: dev = original, compare passed, prod = dev |
| `test_convert_compares_another_partition_listed_in_partitions` | DROP | compare takes no list of Partitions: it compares the latest both hold (ticket 16; ticket 28 retires the extra Partitions list). Held for the latest: tests/test_compare_9.py::test_compare_reads_the_latest_partition_both_tables_hold; a result per Partition kept: test_partition_results_last_until_replaced_or_the_table_is_written |
| `test_the_runner_compares_the_partitions_listed` | DROP | compare takes no list of Partitions: it compares the latest both hold (ticket 16; ticket 28 retires the extra Partitions list). Held for the latest: tests/test_compare_9.py::test_compare_reads_the_latest_partition_both_tables_hold; a result per Partition kept: test_partition_results_last_until_replaced_or_the_table_is_written |
| `test_the_runner_compares_a_finished_batch_again_on_the_partitions_listed` | DROP | compare takes no list of Partitions: it compares the latest both hold (ticket 16; ticket 28 retires the extra Partitions list). Held for the latest: tests/test_compare_9.py::test_compare_reads_the_latest_partition_both_tables_hold; a result per Partition kept: test_partition_results_last_until_replaced_or_the_table_is_written |
| `test_the_runner_refuses_a_partition_in_quotes` | DROP | no partitions= in 9's compare (ticket 16) |
| `test_convert_then_promote_one_script_through_the_runner` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse. Tried: dev = original, compare passed, prod = dev |
| `test_convert_then_promote_the_long_script` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse. Tried: dev = original, compare passed, prod = dev |
| `test_convert_proposes_each_tables_kind_and_the_user_accepts_both` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse, and KIND/WRITE as proposed with their reasons. Tried: history and rebuilt, both compares passed |
| `test_convert_proposes_an_append_and_the_user_answers_a_new_rows_write` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: WRITE proposed append; write() edited to only_new_rows adds none twice (tried: right). See fault 7 for WRITE changed alone |
| `test_a_final_query_with_its_original_is_seeded_from_it_and_compared_with_it` | DROP | the Seed and SEED line go (B5); no Original answer in 9 (ticket 16: a SELECT alone is compared with its query) |
| `test_a_final_query_with_no_original_is_compared_with_its_query` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: a Final query, its staging table folded, KIND history and WRITE new_rows. Tried: right |
| `test_a_final_querys_table_partitioned_as_its_original_is_seeded_its_last_month` | DROP | the Seed and SEED line go (B5) |
| `test_a_final_query_reading_a_typed_in_day_with_no_original_has_no_seed` | DROP | the Seed and SEED line go (B5) |
| `test_a_final_querys_table_is_promoted_its_prod_seed_copying_its_original` | DROP | the Seed and SEED line go (B5); its promotion is a case of PORT 1 |
| `test_the_runner_waits_on_a_kind_nothing_was_proposed_for` | HELD | tests/test_convert_9.py::test_a_history_write_without_a_proposal_waits_for_an_answer (named by convert and check()). 9 still creates and writes while KIND waits: ticket 40 leaves that to the user |
| `test_convert_a_script_with_script_tags` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: one tag name with a value of its own in each table, bare and quoted, a staging table's tag on the table it folds into. Tried: right |
| `test_convert_a_script_with_script_tags_through_the_runner` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: one tag name with a value of its own in each table, bare and quoted, a staging table's tag on the table it folds into. Tried: right |
| `test_the_runner_creates_nothing_while_a_tag_is_open` | HELD | tests/test_convert_9.py::test_create_with_an_unanswered_tag_is_refused_naming_its_line_and_sends_nothing, and the write's twin |
| `test_a_tag_answered_wrong_is_answered_again_in_the_decisions_cell` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: compare fails naming the tag, the line answered again, written and compared, passes. Tried: right |
| `test_a_tag_answered_with_a_hive_variable_its_scripts_set` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: '${hivevar:period_end}' as the answer, its SET line sent first. Tried: right |
| `test_convert_the_users_batch_with_run_values` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: the user's batch of 8.4, a Run value read from the warehouse in three tables, one reading itself. Tried: right. new_run_value and all_tables are gone (B4) |
| `test_convert_the_users_batch_with_run_values_through_the_runner` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: the user's batch of 8.4, a Run value read from the warehouse in three tables, one reading itself. Tried: right. new_run_value and all_tables are gone (B4) |
| `test_convert_a_batch_whose_partition_is_a_tag_answered_by_a_run_value` | HELD | tests/test_convert_9.py::test_one_tag_in_a_setting_partition_and_where_changes_with_the_day; its rows are a case of PORT 1 (tried: right) |
| `test_convert_then_promote_scripts_with_params_none_stopping_you` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: filled and passed; a Hivevar nobody sets, not compared; another day, failed: none stops create, write or promote. Tried: right, but promote doesn't warn (fault 5) |
| `test_convert_then_promote_scripts_with_params_through_the_runner` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: filled and passed; a Hivevar nobody sets, not compared; another day, failed: none stops create, write or promote. Tried: right, but promote doesn't warn (fault 5) |
| `test_promote_a_seeded_table_limiting_its_prod_seed` | DROP | the Seed and SEED line go (B5); the prod Building block is tests/test_promote_9.py::test_the_prod_copies_import_the_prod_building_blocks |
| `test_a_run_value_changed_in_dev_reaches_prod_only_when_promoted_again` | PORT | PORT 8. Tried: right. The two tests in test_promote_9.py edit the PROD block by hand, not dev's |
| `test_convert_three_unrelated_scripts_each_its_own_batch` | HELD | tests/test_convert_9.py::test_several_files_share_the_existing_source_without_a_connection (several files in one call); no batches, finished/ or batch index in 9 (story 25) |
| `test_promote_left_empty_finishes_a_promotion_its_cell_began` | DROP | promote() is one call that ends (ticket 11); no promoted.json |
| `test_promote_left_empty_promotes_a_table_changed_in_dev_again` | HELD | tests/test_promote_9.py::test_promoting_again_keeps_the_prod_copy_edited_by_hand_in_admin_removed (the prod file becomes dev's again) |
| `test_new_table_then_change_it` | DROP | the Template's logic and change are tests/test_add_table_9.py::test_from_admin_a_saved_table_uses_the_projects_edited_template_leaving_logic_to_fill_in and tests/test_admin_module.py::test_drop_partitions_drops_the_partitions_where_picks; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_new_table_then_change_it_through_the_runner` | DROP | the Template's logic and change are tests/test_add_table_9.py::test_from_admin_a_saved_table_uses_the_projects_edited_template_leaving_logic_to_fill_in and tests/test_admin_module.py::test_drop_partitions_drops_the_partitions_where_picks; no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_new_table_then_change_it_with_an_unchecked_alter` | DROP | the engine's tests/test_unchecked_statements.py::test_run_execute_sends_the_text_to_execute_and_gives_back_none holds the send; its record is PORT 6 |
| `test_new_table_then_change_it_with_an_unchecked_alter_through_the_runner` | DROP | the engine's tests/test_unchecked_statements.py::test_run_execute_sends_the_text_to_execute_and_gives_back_none holds the send; its record is PORT 6 |
| `test_new_table_then_change_it_with_a_list_of_steps_each_sent_in_turn` | DROP | change_a_saved_table's step 1 cell; 9 has SavedTable.change(...) (story 17, ticket 12) |
| `test_new_table_then_move_it_to_its_own_folder_each_step_sent_in_turn` | HELD | tests/test_admin_module.py::test_every_step_of_the_move_goes_to_execute and test_the_move_creates_and_copies_then_the_check_keeps_files_drops_and_renames |
| `test_new_table_answered_a_new_rows_write_adds_nothing_written_again` | HELD | tests/test_new_rows_write.py::test_a_second_write_of_the_same_rows_adds_none |
| `test_new_table_from_a_query_then_promote_it` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: a query alone, Rebuilt, compared and promoted. The source's proposed Key isn't in 9: fault 4 |
| `test_new_table_from_a_query_cell_by_cell` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse: a query alone, Rebuilt, compared and promoted. The source's proposed Key isn't in 9: fault 4 |
| `test_convert_a_daily_load_seeds_its_month_from_its_original` | DROP | the Seed and SEED line go (B5) |
| `test_convert_a_daily_load_seeds_its_month_through_the_runner` | DROP | the Seed and SEED line go (B5) |
| `test_new_table_runs_its_write_as_of_each_past_day` | PORT | PORT 9: a write reading CURRENT_DATE, looped over past Run days. 9 does it wrong (fault A) |
| `test_new_table_runs_its_write_as_of_each_past_day_through_the_runner` | HELD | tests/test_scheduled_runs_9.py::test_a_day_at_the_top_of_a_tables_file_follows_each_run_day_of_one_loop, and tests/test_example_projects.py::test_the_daily_run_catches_up_from_the_oldest_partition (B5: the loop in the Seed's place) |
| `test_check_project_warns_of_the_days_a_seeded_table_lacks` | DROP | the Seed and SEED line go (B5), and with it the days it should hold; gap detection is out of scope (spec, Out of Scope); a failed day is in the Run log |
| `test_check_project_counts_an_empty_day_as_missing` | DROP | the Seed and SEED line go (B5), and with it the days it should hold; gap detection is out of scope (spec, Out of Scope); a failed day is in the Run log |
| `test_check_project_reads_every_seed_limit_alike` | DROP | the Seed and SEED line go (B5), and with it the days it should hold; gap detection is out of scope (spec, Out of Scope); a failed day is in the Run log |
| `test_check_project_gives_a_rebuilt_table_no_warning` | DROP | the Seed and SEED line go (B5), and with it the days it should hold; gap detection is out of scope (spec, Out of Scope); a failed day is in the Run log |
| `test_check_project_says_when_its_query_cant_list_a_tables_partitions` | DROP | the Seed and SEED line go (B5), and with it the days it should hold; gap detection is out of scope (spec, Out of Scope); a failed day is in the Run log |
| `test_check_project_passes_over_a_history_table_that_has_no_seed` | DROP | the Seed and SEED line go (B5), and with it the days it should hold; gap detection is out of scope (spec, Out of Scope); a failed day is in the Run log |
| `test_check_project_warns_until_a_seeds_missing_days_are_written` | DROP | the Seed and SEED line go (B5), and with it the days it should hold; gap detection is out of scope (spec, Out of Scope); a failed day is in the Run log |
| `test_references` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07); columns, Partitions and Lineage are tests/test_add_table_9.py::test_a_source_in_the_project_matches_the_warehouses_columns_and_partitions; the sheet tests/test_project_9.py::test_the_reference_sheet_lists_source_and_saved_columns_and_their_aliases. The proposed Key isn't in 9: fault 4 |
| `test_references_through_the_runner` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07); columns, Partitions and Lineage are tests/test_add_table_9.py::test_a_source_in_the_project_matches_the_warehouses_columns_and_partitions; the sheet tests/test_project_9.py::test_the_reference_sheet_lists_source_and_saved_columns_and_their_aliases. The proposed Key isn't in 9: fault 4 |
| `test_a_notebook_run_without_its_connect_line_refuses` | PORT | PORT 2. Tried: right |
| `test_references_of_many_tables_accept_every_proposed_key` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07); no Key proposed for a source: fault 4 |
| `test_upgrade_a_project_the_version_before_left` | HELD | tests/test_upgrades.py::test_check_in_9_lists_upgrade_marks_after_unfinished_column_changes (marks listed, gone once mended); the upgrade notebook goes (story 15) |
| `test_upgrade_through_the_runner` | HELD | tests/test_upgrades.py::test_check_in_9_lists_upgrade_marks_after_unfinished_column_changes (marks listed, gone once mended); the upgrade notebook goes (story 15) |
| `test_convert_a_state_based_script_into_a_newest_version_write` | PORT | PORT 1: converted scripts run end to end on the stand-in warehouse, both scripts: staging and snapshot view folded, WRITE newest_version, a second write changes nothing. Tried: right, but the first compare fails with no reason given (fault 8) |
| `test_every_workflow_has_a_journey` | DROP | no Workflow notebooks, names/decisions cells, run_workflow or do_next in 9 (spec Solution, story 15; planning 07) |
| `test_a_scheduled_run_made_filled_in_run_by_a_scheduler_and_rerun_from_a_failure` | PORT | PORT 10. Tried: right. tests/test_scheduled_runs_9.py::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log holds the printed line, not that pasting it reruns the day's write |
| `test_a_building_block_changed_then_found_in_the_lineage_difference` | PORT | PORT 11. Tried: right. tests/test_lineage_on_9.py holds the state's because=, not the page's words; tests/test_lineage_difference.py, which holds them, is on 8's layout |

## The ports

1. Converted scripts end to end on tools/workflow_warehouse.py's Warehouse, which keeps rows: convert, answer, create, write, compare, promote, create and write in prod; dev = original, prod = dev. No 9 test writes a converted table's rows anywhere: test_compare_9.py gives the rows itself. One parametrized test over the journeys' scripts (ONE_SCRIPT, LONG_SCRIPT, DAILY_LOAD + DROPPED_AND_FILLED, DAILY_STATUSES, FINAL_QUERY_SCRIPT, the tagged script, HIVEVAR_SCRIPT, PERIOD_SCRIPT, NIGHTLY_SCRIPT, PARAM_SCRIPTS, NEWEST_BY_*), plus the tag answered wrong then right.
2. An onboarding cell run as start() wrote it, connect(...) not filled in: refused naming connect, no table file written.
3. convert(files=[]) reads every .hql of the folder, each Final query named for its file; none there is refused; a path outside the Project is read; two files of one name are refused.
4. staging=, rename= and overwrite= not given as dictionaries: refused in the Toolbox's words, nothing written.
5. Columns of a query over typed-in values, and of one kept whole, typed from their values; the DECIMAL left as a COLUMN_n_TYPE line.
6. A bare run_execute of an Admin or Unchecked statement in a Project logged once in admin/log.csv (28's O5).
7. Every project., onboarding. and table call the docs, Copilot files and the Toolbox's own messages quote exists in 9 and takes those keywords.
8. A Building block changed in dev leaves prod's copy until promote() runs again, the old copy archived.
9. A table whose Hive reads CURRENT_DATE, looped over past Run days: each day's own Partition, or a warning.
10. A Scheduled run whose write fails one day: the printed days line pasted into Days reruns that day's write and SELECT; Run log failed, then ok.
11. A Building block changed, exported, written: the Lineage difference names the block, the column and when it was first written.

## Possible faults

- A. (high) CURRENT_DATE doesn't follow the Run day. Input: convert `INSERT OVERWRITE mart.ev PARTITION (dt) SELECT ... FROM ops.job_events e WHERE e.dt = date_sub(current_date, 1) ...`, then loop project.build_run over 2026-09-22 and 2026-09-24. Happens: both days send the same Hive, `DATE_ADD(CURRENT_DATE, 1 * -1)`; each prints 'ran' and is logged ok, and neither day is written. Should: as of the Run day (8.10's Seed wrote the day in place of CURRENT_DATE, seeding.py:615), or a warning from the build and from convert. B5 puts the loop in the Seed's place; story 44: 'code written for a daily run catches up unchanged'.
- 1. (medium) 9 prints calls 9 lacks. After promote(), convert, add_table and export: 'project.export_lineage_difference() shows them' (lineage/lineage_state.py:423); calling it gives AttributeError, as only sqlglot_composer.lineage.export_lineage_difference(root) exists. Also project.record_lineage_state() (lineage_difference.py:154, project_shared.py:81), project.rename_table (unchecked.py:563; 9 has no rename), project.load( (scheduled_runs.py:791), project.convert (core/refusals.py:791). Partly ticket 28's O8/H10; workflows/m.py lists each line.
- 2. (medium) convert(..., staging=['a.b']) or rename=['a.b'] raises AttributeError: 'list' object has no attribute 'items'. Should refuse as convert_workbook does ('needs a dictionary for rename=') and as 8.x did.
- 3. (low) convert('mart.spare', hive): refused as "'mart_dev.mart.spare' isn't a Database and a table name", its fix 'Write the name as ops.job_events', which gives the same refusal. convert wants the name without its Database, and should say so.
- 4. (medium, may be a choice nobody recorded) No Key is proposed for a source: add_table('ops.job_owners', query) writes no key= and says nothing of one. 8.5 to 8.13 proposed it and checked it on the rows. Story 2 lists the Key among what a source's file holds. Without it a join to the source needs many_matches=True. No B-note or ticket found that drops it.
- 5. (low) promote() says nothing when tables/mart_dev/<t>.compare.md says Failed or Not compared; 8.10's promote warned and named the file. The report itself says it doesn't block Promotion.
- 6. (known, ticket 28 O5) run_execute(admin.drop_partitions(...), execute) or of an unchecked ALTER, in a Project: sent, and no line in admin/log.csv.
- 7. (low) WRITE = "new_rows" answered on a table converted as an append changes nothing: write() still appends, so two writes gave 8 rows for 4, and check() said 'Nothing to do'. convert's docstring says to edit write() too; check() could name a WRITE that write() doesn't do.
- 8. (low) A Newest-version table's first compare fails: with the Seed gone (B5) dev lacks the older rows the original holds (job 2's version 5 against dev's 4). The report gives the rows, not that reason. A user will read a right conversion as wrong.
- 9. (low, older than 9) convert of a script with a SET hivevar: line lets sqlglot's log line through: "'SET hivevar:...' contains unsupported syntax. Falling back to parsing as a 'Command'". 8.13 does too. Readers of the W9 usability round took it for a failure.

## Gaps to put to the user

- 9's Project has no call that archives a Scheduled run (8.x: remove_scheduled_run); no note says so.
- create() and write() go ahead while KIND, REVIEWED or COLUMN_n_TYPE waits (a guessed string type is created): ticket 40 leaves it to the user.

For whoever carries it out: tests/file_seconds.json, tests/workers.py and tools/workflow_graph.py (imported by tools/workflows_page.py and tools/copilot_files.py) name these files or modules.
tools/offline_policy.py's ALLOWED entry for tests/journeys/test_workflow_journeys.py (Journey.run_to, dynamic code) goes with that file's Journey class.
