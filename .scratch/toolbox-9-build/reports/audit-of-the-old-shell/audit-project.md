# Audit of the Project tests against Toolbox 9

Verdicts: DROP, HELD, KEEP, PORT. "Tried" means run on a throwaway Project of 9 in r5/project (scripts t1 to t6).

## tests/test_project.py

108 tests: 51 DROP, 35 HELD, 1 KEEP, 21 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_start_lays_out_a_project` | HELD | test_admin_9: test_start_makes_the_four_folders_of_a_project, test_start_makes_what_admin_keeps, test_start_makes_nothing_9_cuts |
| `test_each_admin_notebook_puts_the_project_on_the_path_and_parses` | HELD | workbench: test_admin_9.test_the_workbench_is_a_notebook_whose_code_cells_are_python; onboarding cells run alone in test_onboarding_notebook_9 (run_alone); run_logs run in test_scheduled_runs_9.test_the_admin_notebook_collates_the_runs_by_day_then_name |
| `test_the_admin_notebooks_speak_of_no_day` | DROP | run_tables and change_a_saved_table notebooks are cut (B9, test_start_makes_nothing_9_cuts) |
| `test_start_says_to_connect_each_notebook` | PORT | what start() prints: where to go next and to fill in connect(...). Merged with test_connect.test_start_says_to_connect |
| `test_start_logs_a_project_action` | HELD | test_admin_9.test_start_is_the_logs_first_action |
| `test_start_refuses_a_folder_that_has_any_of_its_parts` | PORT | 9 does it right (tried: admin, tables, building_blocks, warehouse.py; nothing made); no 9 test |
| `test_start_refuses_a_folder_inside_a_project` | PORT | 9 does it right (tried); no 9 test |
| `test_start_run_again_in_a_project_adds_only_what_it_lacks` | PORT | part held (test_start_adds_a_missing_builder, test_onboarding_notebook_9.test_start_restores_a_missing_notebook_and_keeps_my_edits, test_start_run_again_writes_over_no_file_of_yours); the two reports, "lacks nothing" and "Added what it lacked", and warehouse.py kept are not |
| `test_start_run_again_in_a_project_from_before_7_writes_no_warehouse_py` | DROP | send.py is from before 7.0; Upgrades start at 8.10 (map, Out of scope) |
| `test_new_table_makes_a_table_folder_and_a_reference` | HELD | test_add_table_9.test_from_admin_a_saved_table_uses_the_projects_edited_template_leaving_logic_to_fill_in; folder, reference and registry go (B1) |
| `test_new_table_keeps_a_reference_that_is_there` | HELD | test_add_table_9.test_keep_prints_waiting_decisions_without_changing_or_archiving_the_file |
| `test_new_table_uses_a_template_of_yours` | HELD | same add_table test: the edited Template is used. Choosing among several Templates (template=) is gone (ticket 10) |
| `test_new_table_refuses_a_table_folder_that_is_there` | HELD | test_add_table_9.test_an_existing_file_stops_with_its_overwrite_answer_and_keeps_the_file |
| `test_new_table_refuses_a_table_the_registry_lists` | DROP | no registry (B8; test_project_9.test_tables_reads_the_folders_not_a_registry) |
| `test_new_table_refuses` | PORT | no Database is held (test_a_name_without_its_database_is_refused_before_writing); a name Python can't import, mart.class or mart.daily-runs, is refused right (tried) and not held |
| `test_a_project_action_outside_a_project_is_refused` | PORT | onboarding.add_table outside a Project is refused right (tried); no 9 test |
| `test_a_project_action_runs_from_any_folder_inside_it` | HELD | test_add_table_9's from_admin test chdirs to admin/ |
| `test_remove_table_archives_the_folder_and_its_reference` | HELD | test_change_and_remove_9: test_remove_takes_the_tables_file_out_of_tables, test_remove_keeps_the_tables_file_in_admin_removed, test_remove_says_what_it_moved_and_where |
| `test_remove_table_refuses_a_table_folder_neither_there_nor_registered` | HELD | remove() is on the table; naming one that isn't there: test_project_9.test_table_refuses_a_table_with_no_file_naming_where_it_looked |
| `test_remove_table_marks_removed_a_registered_folder_deleted_by_hand` | DROP | no registry (B8); a file deleted by hand: test_lineage_on_9.test_a_table_file_deleted_by_hand_is_named_with_9s_own_action |
| `test_remove_reference_archives_the_file` | DROP | a source is its file; 9 has no action removing one (Table has no remove()) |
| `test_remove_reference_refuses_while_its_table_folder_is_there` | DROP | one file a table (B1) |
| `test_remove_reference_refuses_a_file_that_isnt_there` | DROP | as above |
| `test_new_table_doesnt_register_a_reference_twice` | DROP | no registry (B8) |
| `test_check_finds_nothing_in_a_new_project` | HELD | test_project_check_9.test_a_project_with_nothing_waiting_names_no_file; test_example_projects.test_the_check_finds_nothing_to_do_and_each_source_as_the_warehouse_has_it |
| `test_check_reports_what_was_made_or_moved_by_hand` | DROP | no registry, the folders are the list (B8, B13) |
| `test_check_reads_a_database_holding_two_underscores_back_at_its_first` | DROP | the Database is a folder (B8), no __ stem |
| `test_an_action_on_several_names_reads_the_registry_once` | DROP | no registry |
| `test_check_reports_a_send_py_with_no_warehouse_py` | DROP | send.py, before 7.0 |
| `test_check_changes_nothing` | HELD | test_project_check_9.test_check_changes_no_file |
| `test_register_adopts_what_was_made_by_hand` | DROP | no register(), no registry; a file put in tables/ is a table (test_tables_lists_every_table_by_its_database_folder) |
| `test_register_refuses_when_there_is_nothing_to_adopt` | DROP | as above |
| `test_new_block_writes_a_building_block_from_the_template` | HELD | test_project_9.test_new_block_uses_the_projects_template_and_keeps_an_existing_block |
| `test_new_block_uses_the_projects_own_template` | HELD | same test, its second half |
| `test_new_block_refuses_a_name_already_taken` | HELD | same test, its last part; the registry half goes |
| `test_new_block_refuses_a_name_python_cant_import` | HELD | test_project_9.test_new_block_refuses_a_name_python_cant_import, the same six names |
| `test_new_block_refuses_a_project_with_no_template` | HELD | test_project_9.test_new_block_says_how_to_restore_the_missing_template |
| `test_remove_block_archives_the_file` | HELD | test_project_9.test_remove_block_archives_each_file_and_frees_the_names |
| `test_remove_block_refuses_while_something_imports_it` | HELD | test_project_9.test_remove_block_refuses_an_import_in_a_project_file and ..._passes_over_a_similar_name_and_a_comment |
| `test_remove_block_passes_over_a_notebook_jupyter_cant_read` | PORT | 9 does it right with a broken Scheduled run notebook (tried); no 9 test |
| `test_a_cell_jupyter_keeps_as_one_string_is_read_as_its_text` | KEEP | notebooks.py stays; needs no Project. Move it out of this file; drop the logic_cell line if 28 drops logic_cell |
| `test_remove_block_marks_removed_a_block_deleted_by_hand` | DROP | no registry |
| `test_remove_block_refuses_a_block_neither_there_nor_registered` | HELD | test_project_9.test_remove_block_archives_each_file_and_frees_the_names, its FileNotFoundError part |
| `test_a_building_block_made_by_hand_is_adopted_with_register` | DROP | no register() |
| `test_the_new_block_notebook_makes_and_removes_a_building_block` | DROP | notebook cut (B9); the workbench's cell: test_project_9.test_the_workbench_offers_optional_block_and_reference_sheet_actions |
| `test_the_check_references_notebook_checks_each_table_and_its_key` | HELD | columns: test_project_check_9's check(query) tests. The notebook's Key check is not in 9 (B13 compares columns); check_key itself is held by the engine's tests |
| `test_add_references_writes_each_table_and_registers_it` | HELD | test_add_table_9.test_a_source_in_the_project_matches_the_warehouses_columns_and_partitions; the proposed Key and the Database module are gone (ticket 10, B8) |
| `test_add_references_names_three_files_or_more_as_a_sentence_does` | DROP | add_table takes one name (ticket 10) |
| `test_add_references_skips_what_it_cant_write_and_finishes_the_list` | DROP | one name a call; a failed DESCRIBE leaves nothing: test_convert_9.test_a_refused_add_table_keeps_the_log_and_every_file_it_didnt_write |
| `test_add_references_with_no_connection_raises_one_runtime_error_and_writes_nothing` | PORT | 9 does it right (tried): add_table shows warehouse.py's own refusal and leaves no file; no 9 test |
| `test_add_references_refuses_send_naming_query` | DROP | add_table never had send=; the engine's: test_warehouse_answers.test_send_is_refused_naming_query |
| `test_add_references_takes_one_name_as_well_as_a_list` | DROP | one name a call |
| `test_add_references_refuses_what_is_neither_a_name_nor_a_list` | DROP | as above |
| `test_a_list_of_names_does_each_in_turn_in_one_report` | HELD | test_project_9: remove_block/new_block with a list, test_refreshing_a_list_keeps_each_report_and_all_the_tables |
| `test_one_name_refused_stops_the_rest_and_says_what_was_done` | PORT | run_for_each_name stays; new_block(["a_block", "class", "b_block"]) does it right (tried); no 9 test |
| `test_the_call_that_runs_the_rest_keeps_the_template` | DROP | no template= in 9 |
| `test_a_list_that_isnt_names_is_refused` | PORT | new_block([]) and new_block(["x", 5]) refused right (tried); no 9 test. Fold into the test above |
| `test_the_reference_sheet_refreshes_a_list_of_tables` | HELD | test_project_9.test_refreshing_a_list_keeps_each_report_and_all_the_tables |
| `test_the_reference_sheet_has_a_row_per_column_with_its_aliases` | PORT | mostly held by test_project_9.test_the_reference_sheet_lists_source_and_saved_columns_and_their_aliases; not held: a condition reading two columns is nobody's alias (9 right, tried). Add a line to that test |
| `test_refreshing_one_table_replaces_only_its_rows` | HELD | test_project_9.test_refreshing_one_table_keeps_the_other_rows_and_leaves_out_unfinished_edits |
| `test_a_reference_still_to_fill_in_is_left_out_of_the_sheet` | HELD | same test, and test_the_sheet_explains_which_names_must_match_the_file |
| `test_a_named_refresh_keeps_the_rows_of_a_file_that_cant_be_read` | HELD | same test: rows kept after the file no longer parses |
| `test_a_describe_refused_by_the_toolbox_is_named_by_what_happened` | DROP | SkippedTables is gone; add_table's own no-columns refusal is one message |
| `test_refreshing_a_table_with_no_reference_is_refused` | PORT | 9 refuses, naming tables/ops/jobs.py (project_9._refresh_sheet_rows); no 9 test |
| `test_a_database_gives_its_tables_and_their_columns` | DROP | no Database modules (B8) |
| `test_a_name_a_database_doesnt_have_names_the_tables_it_has` | DROP | as above; a column's "Did you mean" is the engine's |
| `test_a_database_module_says_what_it_is_and_lists_its_tables` | DROP | as above |
| `test_check_and_the_reference_sheet_leave_a_database_module_out` | DROP | as above |
| `test_a_reference_still_to_fill_in_joins_its_database_once_filled_in` | PORT | the module goes; what stays: a type holding < and >, array<string>, is no blank to fill in and its rows are in the sheet (9 right, tried; no 9 test) |
| `test_a_reference_with_a_placeholder_left_in_text_is_left_out` | PORT | FAULT in 9: location="<LOCATION>" passes check() and is sent (possible fault 4) |
| `test_register_writes_the_database_module` | DROP | no register(), no Database modules |
| `test_remove_reference_writes_the_database_again_and_removes_it_once_empty` | DROP | as above |
| `test_an_unchanged_database_module_isnt_written_again` | DROP | as above |
| `test_a_file_of_yours_named_like_a_database_module_is_never_written_over` | DROP | as above |
| `test_a_database_python_cant_import_by_name_isnt_written` | DROP | no modules; the name rule is the PORT at test_new_table_refuses |
| `test_two_tables_of_one_database_by_one_name_leave_the_second_out` | DROP | one file a table; mismatched names: test_project_9.test_the_sheet_explains_which_names_must_match_the_file |
| `test_load_gives_the_logic_cells_functions` | HELD | test_table_files.test_a_saved_table_takes_write_preview_and_create_from_its_module (load goes, ADR 0018) |
| `test_load_reads_the_references_as_they_are_now` | HELD | test_table_files.test_a_saved_table_reads_its_function_as_the_module_holds_it_now; files read afresh for a build and a recording: test_scheduled_runs_9.test_a_day_at_the_top_of_a_tables_file_follows_each_run_day_of_one_loop, test_lineage_on_9.test_a_building_block_edited_in_an_open_notebook_is_read_as_it_is_on_disk |
| `test_load_refuses_a_notebook_it_cant_find` | HELD | test_project_9.test_table_refuses_a_table_with_no_file_naming_where_it_looked |
| `test_load_refuses_a_notebook_jupyter_cant_read` | DROP | a table is a module (B1); a file that doesn't import: test_project_check_9.test_a_table_file_that_does_not_import_is_named_with_its_error |
| `test_load_refuses_a_logic_cell_it_cant_run_safely` | DROP | imported plainly, not read and run (ADR 0018); a syntax error is the check test above |
| `test_load_refuses_a_logic_cell_with_write_day_and_no_write` | DROP | write_day is before 7.0 |
| `test_load_refuses_a_logic_cell_with_no_write` | PORT | check() names the file and "has no function write" (9 right, tried); no 9 test |
| `test_load_refuses_a_write_that_needs_a_value_given` | PORT | check() says "its write() doesn't build: ... missing 1 required positional argument: 'day'" (9 right, tried); no 9 test. Fold with the one above |
| `test_load_takes_a_write_whose_arguments_all_have_defaults` | DROP | plain Python: the table calls write() with nothing |
| `test_run_tables_takes_no_day` | DROP | no run_tables (spec; admin notebooks cut) |
| `test_run_tables_with_no_execute_prints_each_write_writers_first` | HELD | test_scheduled_runs_9.test_build_adds_both_writes_in_order_and_warns_that_append_repeats_rows |
| `test_run_tables_sends_every_registered_table_to_execute_in_order` | HELD | test_table_methods: test_a_saved_tables_write_sends_each_write_through_execute, ..._turns_on_dynamic_partitions_before_its_first_write |
| `test_run_tables_refuses_send_naming_query_and_execute` | DROP | no run_tables |
| `test_run_tables_refuses_a_keyword_it_doesnt_take` | DROP | no run_tables |
| `test_run_tables_stops_at_the_first_that_fails` | HELD | test_built_run.test_a_failure_halfway_stops_the_rest_and_its_start_from_reruns_the_rest holds BuiltRun.run (its START_FROM half goes, B2); in 9 a failed day: test_scheduled_runs_9.test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log |
| `test_run_tables_refuses_a_loop` | PORT | two files importing each other stop at import and check() names both (tried; Python's words, "circular import"); no 9 test |
| `test_run_tables_refuses_what_write_gives_that_it_cant_send` | PORT | table.write(execute) refuses each and sends nothing (9 right, tried all six); 9 holds only None, through build_run |
| `test_run_tables_refuses_a_read_that_write_gives_before_sending_anything` | PORT | the same test's read case (tried) |
| `test_run_tables_with_no_table_folder_says_so` | DROP | no run_tables |
| `test_lineage_crosses_table_folders_through_load` | HELD | test_lineage_on_9.test_the_project_page_draws_every_table_file_and_an_arrow_to_each_that_reads_it |
| `test_one_write_s_lineage_goes_in_its_table_folder_named_by_the_time` | HELD | test_table_methods.test_a_saved_tables_lineage_is_written_beside_its_file_with_each_writes_hive |
| `test_an_admin_statement_run_inside_a_project_logs_in_its_admin_folder` | PORT | ticket 28's own Done when (O5): a bare send in a Project of 9 is one line in admin/log.csv. Today it writes admin_log.md beside the script (tried) |
| `test_check_names_the_next_step_of_a_workflow_once_it_is_started` | DROP | no Workflow notebooks (map, For you 2) |
| `test_check_names_an_open_key_after_a_later_step_ran` | DROP | no Workflows; no Key Decision on a source (ticket 10) |
| `test_check_names_a_read_tables_open_key_while_new_table_goes_on` | DROP | as above |
| `test_check_says_why_the_reference_sheet_needs_a_refresh` | DROP | not in B13's list |
| `test_the_references_workflow_says_how_to_check_a_key_and_what_a_todo_left_means` | DROP | no Workflows |
| `test_do_next_runs_file_steps_up_to_the_first_that_is_yours` | DROP | no do_next |
| `test_a_conversion_is_started_once_it_is_named` | DROP | no Workflows |
| `test_a_step_the_files_cant_tell_of_is_passed_once_a_later_one_is_done` | DROP | no Workflows |
| `test_a_call_is_written_out_once_for_each_name_it_reads` | DROP | ready_call goes with workflows.py |
| `test_a_send_from_a_project_adds_a_row_to_sent_csv` | PORT | the same O5 test as above, its Unchecked case; a table's own sends are held by test_admin_9.test_a_write_adds_a_sent_line_for_each_statement_it_sends |

## tests/test_fresh_start.py

13 tests: 8 DROP, 2 HELD, 3 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_a_batch_given_up_is_removed_whole_and_check_names_nothing_of_it` | HELD | no batches or remove_conversion (B10); a converted table's files all go: test_convert_9.test_remove_archives_the_original_and_drawing_with_the_table |
| `test_a_batch_created_in_dev_prints_the_drop_of_each_table_and_sends_nothing` | DROP | remove() says the warehouse table stays; dropping it is change(drop_table=True): test_change_and_remove_9.test_a_table_dropped_is_sent_as_drop_table_purging_its_data |
| `test_a_batch_name_in_a_list_is_taken_out_and_the_rest_kept` | DROP | no names cell |
| `test_a_table_of_the_batch_that_something_outside_reads_is_kept_and_named` | PORT | remove() refuses a table another table file imports, naming it (9 right, tried); no 9 test |
| `test_a_promoted_tables_prod_copy_is_left_as_it_is` | HELD | test_change_and_remove_9.test_remove_leaves_the_projects_other_tables_as_they_were |
| `test_remove_table_takes_its_table_reference_too` | DROP | one file a table (B1) |
| `test_remove_table_keeps_a_reference_another_tables_logic_reads` | PORT | the same refusal as above |
| `test_tables_removed_together_take_their_references_in_either_order` | DROP | remove() is on one table |
| `test_remove_table_keeps_a_reference_a_building_block_reads` | PORT | FAULT: remove() doesn't look in building_blocks/ or scheduled_runs/ (possible fault 3) |
| `test_remove_table_prints_the_drop_of_a_dev_table_and_never_a_prod_one` | DROP | remove() prints no Hive (ticket 12) |
| `test_a_removed_table_is_taken_out_of_every_workflows_names_and_decisions_cells` | DROP | no Workflow notebooks |
| `test_a_names_cell_keeps_its_comments_and_lines` | DROP | no names cells |
| `test_a_removed_scheduled_run_is_taken_out_of_the_schedule_notebook` | DROP | no schedule notebook, no remove_scheduled_run |

## tests/test_nothing_left_behind.py

10 tests: 6 DROP, 4 HELD.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_new_table_from_a_query_refused_after_adding_references_writes_nothing` | HELD | test_convert_9.test_a_refused_convert_takes_out_only_the_source_it_wrote and test_a_conflict_on_the_last_table_stops_every_write_and_lists_each_answer |
| `test_new_table_for_a_list_keeps_the_names_done_and_writes_nothing_of_the_refused_one` | DROP | convert and add_table take one name; several scripts are all or nothing (the conflict test above) |
| `test_write_decisions_refused_after_leaving_a_table_out_writes_nothing` | DROP | no write_decisions, no "keep": False; a Decision is a line (B1) |
| `test_a_refusal_naming_a_table_whose_describe_fails_says_nothing_was_written` | HELD | test_convert_9.test_a_refused_convert_takes_out_only_the_source_it_wrote: files gone, log line says the files are as before |
| `test_new_run_value_refused_after_adding_a_reference_writes_nothing` | DROP | no new_run_value (B4: run_value(function) written in the file) |
| `test_a_table_reading_itself_that_fails_leaves_no_table_reference` | HELD | the same refused convert test; a refused convert puts every file back |
| `test_check_names_a_table_reference_no_row_names_with_its_remove_call` | DROP | no registry |
| `test_check_names_a_conversion_folder_no_row_names_with_its_remove_call` | DROP | no batches (test_convert_keeps_the_original_and_drawing_without_a_batch) |
| `test_check_names_no_registered_conversion_folder` | DROP | as above |
| `test_check_names_no_stray_in_the_example_projects` | HELD | test_example_projects.test_the_check_finds_nothing_to_do_and_each_source_as_the_warehouse_has_it |

## tests/test_project_templates.py

12 tests: 6 DROP, 1 HELD, 1 KEEP, 4 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_a_templates_first_lines_list_every_placeholder_it_holds` | PORT | 9's building_block lists its blanks, its saved_table lists none; hold that each blank the building_block holds is listed. Merge with the filled-in test |
| `test_the_fills_fill_every_placeholder` | DROP | holds this file's own fixture, for the Table notebook Templates |
| `test_no_template_speaks_of_a_day` | DROP | Table notebook Templates go |
| `test_a_filled_notebook_has_six_code_cells_that_parse` | DROP | a table is no notebook (B1; test_admin_9.test_the_templates_are_no_notebooks) |
| `test_a_filled_notebooks_logic_writes_the_partitions_its_rows_fill` | PORT | 9's saved_table Template filled in is a table that imports, whose hive(), preview(query) and check() work; nothing runs it filled in. As shipped it has no partitioned_by= and no WHERE, so any partitioned source is refused by the Load limit until the user adds one (tried) |
| `test_a_notebook_for_a_table_with_no_partitions_writes_it_whole` | PORT | the same test: the Template as shipped writes a whole table from an unpartitioned source such as ops.team_notes |
| `test_a_templates_functions_take_nothing` | HELD | by the filled-in test above once ported; test_admin_9.test_start_writes_a_saved_tables_file_template_in_b1s_layout holds KIND, WRITE and write() |
| `test_quality_checks_find_no_repeated_keys_on_the_example_database` | DROP | TEMPLATES_9 has no quality_checks (no note says so: worth a line in CHANGES.md); the logic: test_example_projects.test_the_quality_checks_save_each_days_row_count |
| `test_the_saved_table_reference_template_is_a_table_before_its_columns_are_written` | DROP | no Table reference Template |
| `test_reference_from_logic_takes_the_logics_partition_columns_and_key` | DROP | no reference_from_logic; convert's own: test_convert_9.test_the_preview_types_and_key_reach_the_file_after_a_join |
| `test_the_building_block_template_filled_in_is_a_derived_table` | PORT | 9 right (tried): BUILDING_BLOCK_9 filled in gives derived('per_job', columns: job_id, row_count, minutes); no 9 test imports it |
| `test_the_readme_names_each_template_the_toolbox_ships` | KEEP | its list becomes TEMPLATES_9; the README's Templates section is ticket 29's |

## tests/test_check_open_kinds.py

3 tests: 3 HELD.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_check_names_each_kind_and_seed_left_open` | HELD | test_project_check_9.test_an_open_decision_line_is_named_with_its_file; SEED goes (B5) |
| `test_check_names_nothing_once_each_is_answered` | HELD | test_project_check_9.test_an_answered_decision_line_and_a_todo_of_your_own_are_not_named |
| `test_check_never_reads_the_partitions_of_a_history_table_with_no_seed` | HELD | test_project_check_9.test_check_with_query_describes_the_source_tables_and_not_the_saved_ones; no Seed (B5) |

## tests/test_check_unrecorded.py

6 tests: 5 DROP, 1 HELD.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_check_says_to_make_the_first_recording_once_its_notebook_is_there` | DROP | check() doesn't speak of the Lineage state (B13); no admin/lineage.ipynb |
| `test_check_says_nothing_of_a_state_that_is_up_to_date` | DROP | as above |
| `test_check_names_the_tables_changed_since_the_last_recording_and_records_nothing` | DROP | B13 names a .hql older than its .py in its place (test_project_check_9.test_a_hql_older_than_its_py_is_named_with_the_call_that_writes_it_again). An edited Building block is then named nowhere: possible fault 8 |
| `test_a_table_that_doesnt_build_is_named_only_where_check_names_it_already` | HELD | test_project_check_9.test_a_table_whose_write_does_not_build_is_named_with_its_error |
| `test_a_project_with_nothing_to_record_says_nothing_of_it` | DROP | as the first |
| `test_a_table_still_to_fill_in_asks_for_no_first_recording` | DROP | as the first |

## tests/test_database_settings.py

12 tests: 2 DROP, 4 HELD, 2 KEEP, 4 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_start_writes_each_database_as_its_settings_to_fill_in` | HELD | test_admin_9.test_databases_py_gives_placeholder_settings_until_you_fill_them_in (the names; add the two location_root placeholders there if wanted) |
| `test_check_names_each_setting_to_fill_in_once_a_workflow_is_started` | DROP | not in B13's list, no Workflows; the action that needs a setting names it (convert refuses, tried) |
| `test_database_settings_gives_a_databases_settings_by_its_name_or_a_tables` | PORT | FAULT: refused in every Project of 9 (possible fault 1). Setup is project_9.start() |
| `test_database_settings_refuses_a_database_neither_is` | PORT | the same call and fault |
| `test_a_database_with_no_name_is_refused` | KEEP | project_databases.py stays; read it as Project(".").dev after project_9.start() |
| `test_a_name_in_one_and_not_the_other_is_refused_naming_it` | HELD | test_project_9.test_a_setting_given_in_one_database_and_not_the_other_is_refused |
| `test_a_value_that_isnt_text_is_refused` | KEEP | as the no-name one, through Project(".").dev |
| `test_the_two_names_as_text_are_read_as_each_databases_name` | HELD | test_project_9.test_a_database_given_as_its_name_alone_is_read_as_today |
| `test_convert_places_a_table_with_no_location_of_its_own_under_devs_root` | HELD | test_convert_9.test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage: always Dev's root in 9, the script's own location never kept |
| `test_with_no_root_a_location_stays_a_decision` | PORT | 9 refuses convert before writing, naming location_root in admin/databases.py (tried, unfilled and missing); no 9 test |
| `test_new_table_places_its_table_under_devs_root` | PORT | FAULT: add_table leaves location="<LOCATION>" though DEV has a location_root (possible fault 4) |
| `test_a_location_root_under_all_tables_is_refused_pointing_to_databases_py` | DROP | no write_decisions, no all_tables |

## tests/test_connect.py

12 tests: 1 DROP, 10 KEEP, 1 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_warehouse_py_holds_connect_query_and_execute` | KEEP | WAREHOUSE_TEXT is in project_making.py and project_9.start() writes it: the fixture calls project_9.start() and reads project_making.WAREHOUSE_TEXT. No 9 test holds warehouse.py |
| `test_query_and_execute_pass_each_hive_string_to_the_connection` | KEEP | fixture only |
| `test_connect_again_replaces_the_connection` | KEEP | fixture only |
| `test_the_example_database_is_a_connection` | KEEP | fixture only |
| `test_before_connect_each_call_refuses` | KEEP | fixture only |
| `test_connect_refuses_a_connection_lacking_a_call` | KEEP | fixture only |
| `test_warehouse_py_imports_nothing_of_the_project` | KEEP | fixture only |
| `test_each_notebook_that_reaches_the_warehouse_connects_at_its_top` | KEEP | start() is project_9's; the expected names become workbench and onboarding, plus a new_scheduled_run. Onboarding connects in each cell that calls the warehouse, so check each cell, and drop team_connection for onboarding |
| `test_each_setup_cell_the_toolbox_writes_ends_in_a_newline` | KEEP | for workbench, onboarding and a Scheduled run (9 right, tried). Pick the cells that hold a line starting `from warehouse import`: the workbench's commented create cell isn't one |
| `test_each_line_the_setup_cells_comment_offers_runs_once_its_hash_is_deleted` | KEEP | project_templates.CONNECT_LINES stays, as is |
| `test_each_table_notebook_template_connects_at_its_top` | DROP | no Table notebooks (B1) |
| `test_start_says_to_connect` | PORT | one test with test_project's start_says_to_connect |

## tests/test_where_it_records.py

11 tests: 1 DROP, 5 HELD, 2 KEEP, 3 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_new_table_records_the_state_naming_its_call` | HELD | test_add_table_9.test_adding_a_source_records_the_action_and_the_columns_in_the_lineage_state; test_table_methods.test_a_saved_tables_export_records_the_lineage_state |
| `test_each_recording_has_its_own_time_though_the_clock_stands_still` | KEEP | lineage_state.py stays: drive it with lineage.record_lineage_state(root, ...) twice under a pinned unchecked.now. No 9 test pins the clock |
| `test_an_action_given_many_names_records_once` | PORT | refresh_reference_sheet with a list records once, after every table (code: one recording after run_for_each_name); no 9 test. Low value |
| `test_remove_table_records_its_columns_removed` | HELD | test_lineage_on_9.test_a_table_taken_out_with_remove_is_recorded_as_removed |
| `test_refresh_reference_sheet_records` | HELD | test_project_9.test_refresh_records_the_lineage_of_a_column_named_logic |
| `test_a_recording_that_fails_never_fails_the_action` | PORT | export(), promote(), remove() and the sheet finish and say "Lineage state not recorded" with the state file locked (9 right, tried); no 9 test |
| `test_export_hive_in_a_table_notebook_records_and_prints_what_changed` | HELD | test_table_methods.test_a_saved_tables_export_records_the_lineage_state, ..._again_with_no_change_records_nothing_new; own and inherited: test_lineage_on_9 |
| `test_export_hive_given_a_statement_records_nothing` | KEEP | running.export_hive given a Statement stays public and writes beside the script: start with project_9.start(), assert no admin/lineage/lineage_state.csv. The file itself: test_export_hive.test_a_statement_in_no_variable_is_written_as_statement_hql |
| `test_a_scheduled_run_never_records` | PORT | project.build_run(...).run(...) leaves no lineage_state.csv (9 right, tried); no 9 test |
| `test_change_a_saved_tables_last_step_records` | HELD | test_change_and_remove_9.test_change_records_the_lineage_state |
| `test_the_table_notebook_templates_cell_5_says_it_records` | DROP | no Table notebooks; the workbench's export cell: test_admin_9 |

## tests/test_prod_building_blocks.py

5 tests: 2 DROP, 2 HELD, 1 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_promote_copies_each_block_a_table_imports_and_each_they_import` | HELD | test_promote_9: test_each_building_block_the_table_reads_gets_a_prod_copy, test_the_prod_copies_import_the_prod_building_blocks, test_the_dev_building_blocks_are_left_as_they_were, test_the_prod_table_built_on_building_blocks_writes_the_dev_tables_hive. All use `from building_blocks.x import f`: the other import form is possible fault 2 |
| `test_a_block_changed_in_dev_reaches_prod_only_when_promoted_again` | PORT | FAULT for `from building_blocks import words`: a dev edit reaches prod at once (possible fault 2). For the other form, test_promoting_again_moves_only_the_building_block_that_differs and test_check_names_the_prod_building_block_edited_and_no_copy_only_behind_its_dev_file hold it |
| `test_check_names_a_prod_block_edited_by_hand` | HELD | test_promote_9.test_check_names_the_prod_building_block_edited_and_no_copy_only_behind_its_dev_file |
| `test_a_block_imported_through_another_naming_the_dev_database_is_refused` | DROP | 9 writes the Prod Database's name in the block's copy too (promote's docstring), so nothing is refused (tried) |
| `test_a_run_value_promotes_decisions_cell_gives_reads_its_blocks_prod_copy` | DROP | no promote decisions cell, no SEED (B5) |

## tests/test_promotion.py

25 tests: 14 DROP, 6 HELD, 5 PORT.

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_each_table_gets_a_prod_copy_that_reads_the_others_prod_copies` | HELD | test_promote_9.test_a_prod_table_reads_the_prod_copy_of_a_dev_table_it_reads |
| `test_a_rename_names_the_prod_copy` | DROP | promote() has no rename= (ticket 11) |
| `test_a_prod_copy_is_placed_under_prods_location_root` | HELD | test_promote_9.test_the_prod_file_is_the_dev_file_with_the_database_and_location_swapped |
| `test_a_location_you_filled_in_is_kept_when_promoted_again` | PORT | FAULT or choice: 9 writes PROD's root over it (possible fault 6) |
| `test_a_decision_open_is_refused_before_anything_is_written` | PORT | FAULT or choice: 9 promotes KIND = None  # Decision without a word (possible fault 7) |
| `test_a_table_whose_compare_failed_or_never_ran_is_promoted_and_named_first` | DROP | ticket 11's Done when has no compare in promote; compare writes its own report (test_compare_9) |
| `test_a_table_reading_a_dev_table_not_promoted_with_it_is_refused` | PORT | 9 writes the copy and says "promote that table's dev file first" (by design, promote's docstring; tried); no 9 test holds that line |
| `test_promoting_again_archives_the_old_copy` | HELD | test_promote_9.test_promoting_again_keeps_the_prod_copy_edited_by_hand_in_admin_removed; an identical copy isn't archived in 9 |
| `test_check_reports_a_prod_copy_edited_by_hand` | HELD | test_promote_9.test_check_names_a_prod_copy_edited_by_hand |
| `test_promoted_tables_gives_each_prod_name` | DROP | no promoted_tables, no promoted.json |
| `test_a_prod_database_not_filled_in_is_refused` | HELD | test_promote_9.test_a_prod_database_unfilled_or_devs_is_refused_and_nothing_written |
| `test_the_promote_workflow_has_no_fiddling_and_a_done_function_for_each_step` | DROP | no Workflows |
| `test_a_database_imported_beside_another_is_named_for_prod` | DROP | no Database modules (B8) |
| `test_a_renamed_table_imported_beside_another_keeps_its_dev_name_in_the_code` | DROP | no rename= |
| `test_a_renamed_reference_keeps_its_columns_and_names_itself` | DROP | no rename= |
| `test_a_building_block_reading_the_dev_database_is_refused` | DROP | the block's copy names prod instead (as above) |
| `test_a_table_only_created_is_promoted_by_its_table_reference` | DROP | its file is promoted as any other (B1); the file itself: test_convert_9.test_create_without_rows_exports_an_empty_external_table |
| `test_a_prod_copy_archived_by_remove_table_isnt_said_edited` | PORT | edited_prod_copy_lines passes over a file that is gone (read); no 9 test. One assertion: promote, remove the prod table, check() says nothing "by hand" |
| `test_promoting_again_under_another_name_forgets_the_old_one` | DROP | no rename= |
| `test_a_dev_location_of_its_own_isnt_carried_to_prod` | HELD | test_promote_9.test_a_location_outside_devs_location_root_is_placed_under_prods |
| `test_with_no_prod_root_a_prod_location_is_left_to_fill_in` | PORT | FAULT: the dev folder, or <PROD_LOCATION_ROOT>/..., is written into the prod file (possible fault 5) |
| `test_the_prod_copy_says_it_is_one_and_leaves_dev_records_behind` | DROP | the copy is the dev file byte for byte but for the swaps (test_the_prod_file_is_the_dev_file_with_the_database_and_location_swapped); no conversion/ folder |
| `test_promoted_tables_refuses_several_not_promoted_in_one_sentence` | DROP | no promoted_tables |
| `test_a_new_name_archives_the_prod_copy_under_the_old_one` | DROP | no rename= |
| `test_a_prod_reference_deleted_is_reported` | DROP | by design: edited_prod_copy_lines says a copy moved away or deleted has none |

## Possible faults

1. database_settings("mart_dev") in a Project of 9: refused, "was run outside a Project ... holds admin/registry.csv", since project_files.project_root looks for 8.x's registry. It should give DEV's settings. It is a public name that Building blocks and warehouse.py use, so an upgraded user's import can stop. Tried.
2. promote() of a table whose file has `from building_blocks import words`: building_blocks/prod/words.py is written, but the prod table's file keeps `from building_blocks import words`, the dev block. An edit to the dev block changed the prod table's Hive with no promote. tables_9._prod_copy_text rewrites only `building_blocks.<name>`. (8.x's regex is the same.) Tried.
3. remove() of a table that a Scheduled run's # scheduled cell or a Building block imports: files moved, nothing refused; check() then says "Nothing to do". The next scheduled run stops at its import. It should refuse, or name them, as it does for a table's file. Tried.
4. add_table("mart_dev.t1") writes location="<LOCATION>" though DEV has a location_root. Left so, with the bare <...> filled in, check() says "Nothing to do" and create(execute) sends LOCATION '<LOCATION>'. It should place the table under DEV's root, and check() or create() should name a blank left in quotes (columns={"<COLUMN>": "<TYPE>"} likewise). Tried.
5. promote() with PROD's location_root missing: a dev location that doesn't name the Database, such as /data/x/job_days, goes into the prod file unchanged. In the same session the import is refused, but in a fresh kernel create(execute) sends the prod CREATE at the dev table's folder, so a prod write replaces dev's files. With PROD's root unfilled the prod file gets "<PROD_LOCATION_ROOT>/mart_prod.db/job_days", check() says "Nothing to do" and create() sends it. promote() should refuse either, naming location_root. (The unfilled case is stop 5 of reports/11-beginner-reader.md, left for the user.) Tried.
6. A prod file's location= set by hand is written over by the next promote() with PROD's root, the old file archived. The advice "make it in its dev file too" can't be followed, since a dev location is always moved. The README says it is kept (stop 7 of the same report, left for the user). Tried.
7. promote() of a table with an open Decision line, KIND = None  # Decision: copied to prod with nothing said; 8.x refused. check() names both files later. The user's choice: refuse, or print the waiting lines. Tried.
8. check() after a Building block is edited: nothing, though each .hql that uses it is out of date and the Lineage state behind; it compares a .hql with its own .py alone. 8.x's check named the tables. B13's words are "a .hql older than its .py", so it may be meant. Tried.
9. Small: Project("..") given the wrong folder, such as admin/, checks "Nothing to do: 0 tables checked." where a refusal would help; remove()'s "not recorded" line says "Export the table again once it is fixed", for a table just removed. Tried.
