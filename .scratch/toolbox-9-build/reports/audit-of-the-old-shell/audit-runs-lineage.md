# Audit: runs and lineage tests

## tests/test_scheduled_runs.py: port-some

16 tests: HELD 9, PORT 6, DROP 1

| test | verdict | where held, or why |
|---|---|---|
| test_the_days_and_loop_cells_stand_in_place_of_build_and_run | HELD | test_scheduled_runs_9::test_the_notebook_imports_a_tables_file_and_reruns_whole_days |
| test_the_days_cell_sets_where_the_loop_starts_and_ends_with_the_day_helpers | PORT | 9's own Days cell gives today alone in the zone; no test runs it as made. 9 right |
| test_the_loop_cell_builds_and_sends_each_run_day_in_the_run_log | HELD | test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log runs those cells |
| test_the_steps_say_to_seed_with_a_wide_range_then_run_daily | DROP | B5, and 9's Template words its catch-up step anew |
| test_each_day_runs_as_of_its_run_day | HELD | test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log: each day has its own rows |
| test_a_failed_day_is_printed_and_the_next_day_run | HELD | test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log |
| test_each_run_day_is_a_line_of_the_run_log_beside_the_notebook | HELD | test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log; one line only, by test_scheduled_runs_9::test_the_loop_shows_the_fix_and_logs_only_what_happened |
| test_the_run_started_is_read_from_the_clock_today_counts_from | PORT | with the second run: run_started in UTC. 9 right |
| test_a_refusal_is_logged_by_its_what_happened_line | HELD | test_scheduled_runs_9::test_the_loop_shows_the_fix_and_logs_only_what_happened (the CSV half; 9 prints the whole refusal on purpose) |
| test_a_day_written_as_text_is_logged_as_that_day | HELD | test_scheduled_runs_9::test_build_adds_both_writes_in_order_and_warns_that_append_repeats_rows and test_the_admin_notebook_collates_the_runs_by_day_then_name |
| test_a_second_run_appends_its_lines_under_the_one_header | PORT | one header, lines appended. 9 right |
| test_done_prints_the_failed_days_to_paste_back_in | HELD | test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log |
| test_done_says_when_no_day_failed | PORT | with the second run. 9 right |
| test_a_run_log_outside_a_scheduled_run_is_refused | PORT | refused, no file made. 9 right |
| test_three_days_run_by_a_scheduler_the_second_failing | HELD | test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log |
| test_inside_a_run_day_the_lines_name_the_rows_results_day_keeps | PORT | the printed lines name results[day]. 9 right |

## tests/test_new_scheduled_run.py: port-some

16 tests: HELD 5, DROP 8, PORT 3

| test | verdict | where held, or why |
|---|---|---|
| test_start_makes_scheduled_runs_and_the_template | HELD | test_admin_9::test_start_makes_the_four_folders_of_a_project and test_start_writes_a_scheduled_run_template |
| test_the_project_tree_in_projects_docstring_names_scheduled_runs | DROP | project.py's docstring goes (ticket 28) |
| test_it_makes_the_notebook_from_the_template_and_registers_it | HELD | test_scheduled_runs_9::test_a_named_append_warns_and_logs_its_settings_and_write (the logged action) and test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log (the notebook). Registry half DROP: no registry in 9 |
| test_the_notebooks_cells_come_in_order | HELD | test_scheduled_runs_9::test_the_notebook_imports_a_tables_file_and_reruns_whole_days; the 8.13 cells go with B2 |
| test_only_the_parameters_cell_is_tagged_parameters | HELD | test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log: build_run refuses an untagged parameters cell |
| test_each_code_cell_parses_once_its_placeholders_are_filled | HELD | test_scheduled_runs_9::test_a_scheduler_gets_each_days_rows_after_a_failed_day_and_the_run_log runs every cell |
| test_the_template_is_no_table_notebook_template | DROP | new_table and Table notebooks are gone (B1) |
| test_a_name_taken_is_refused | PORT | refused, the notebook kept. 9 right |
| test_a_name_the_registry_lists_is_refused_though_its_folder_was_deleted | DROP | no registry.csv (test_admin_9::test_start_makes_nothing_9_cuts) |
| test_a_name_python_cant_import_is_refused | PORT | 9 refuses each, making no folder. 9 right |
| test_outside_a_project_it_is_refused | DROP | new_scheduled_run is a method of a Project already opened by its folder |
| test_a_list_makes_each | PORT | with the names. 9 right |
| test_remove_scheduled_run_archives_it_and_marks_its_row | DROP | 9's Project has no remove_scheduled_run (upgrade_tables.missing_action_mark; ONLY_IN_8 in test_lineage_on_9) |
| test_the_remove_notebook_removes_one | DROP | remove.ipynb is not made (test_admin_9::test_start_makes_nothing_9_cuts) |
| test_check_reports_a_scheduled_run_made_by_hand_and_the_call_that_adopts_it | DROP | no registry, so nothing to register |
| test_check_reports_a_scheduled_run_deleted_by_hand | DROP | no registry; the Lineage state names a deleted run (test_lineage_on_9::test_a_scheduled_run_deleted_by_hand_is_named_with_no_call_9_lacks) |

## tests/test_new_run_value.py: delete

15 tests: DROP 15

| test | verdict | where held, or why |
|---|---|---|
| test_it_writes_the_latest_partition_of_a_table | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_second_adds_only_the_imports_it_lacks | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_an_integer_partition_column_gives_a_number | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_table_named_as_one_imported_already_is_imported_by_its_files_name | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_run_again_as_it_was_it_changes_nothing | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_it_adds_to_a_file_written_by_hand_and_registers_it | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_name_already_in_the_file_is_refused | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_table_with_no_table_reference_gets_one_and_goes_on | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_table_with_no_table_reference_needs_your_query | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_table_whose_describe_fails_is_refused_naming_it | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_table_with_no_table_reference_and_no_connection_is_refused_at_once | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_column_that_isnt_a_partition_column_is_refused | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_latest_partition_that_isnt_a_column_by_its_table_is_refused | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_a_name_python_cant_import_is_refused | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |
| test_the_decisions_cell_names_it | DROP | new_run_value is gone: upgrade_tables._REPLACEMENT_FOR_ACTION says nothing takes its place, write the function in building_blocks/ and use run_value (B4) |

## tests/test_run_values.py: keep

24 tests: KEEP 21, HELD 1, DROP 2

| test | verdict | where held, or why |
|---|---|---|
| test_a_run_value_is_written_as_hive | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_run_value_bounds_the_partitions_read_and_runs | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_run_value_is_called_each_time_the_statement_is_built | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_run_value_that_isnt_one_value_is_refused | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_failed_run_value_shows_in_a_dry_run_and_is_never_sent | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_tag_text_calls_a_run_value_for_a_tag_inside_quotes | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_tag_answered_with_a_function_is_written_into_its_reference | HELD | test_convert_9::test_one_import_fills_bare_and_quoted_tags_on_each_run_day_and_with_an_override |
| test_a_function_answered_again_with_text_drops_its_import | DROP | write_decisions and references/ are gone; the user edits the Decision line (B1, B4) |
| test_a_function_made_in_the_notebook_is_left_unwritten | DROP | write_decisions is gone; the function is written in the table's file or building_blocks/ (B4) |
| test_today_is_utc_or_an_offset_from_it | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_latest_partition_reads_show_partitions | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_latest_partition_reads_any_partition_column | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_latest_partition_refuses_what_it_cant_read | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_hive_date_writes_a_date_in_quotes | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_run_value_is_drawn_with_its_tag_its_function_and_its_value | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_run_value_of_a_statement_of_its_own_shows_its_name_and_value | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_partition_takes_a_script_tags_value_as_its_hive | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_run_value_naming_a_partition_is_drawn_into_the_column_it_fills | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_partition_takes_a_run_values_day | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_partition_refuses_a_day_moved_from_a_tag | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_partition_still_refuses_a_column_that_reads_a_table | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_run_value_writes_what_any_function_gives_and_bounds_a_partition | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_a_traced_function_that_runs_a_query_draws_the_tables_it_read | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |
| test_run_value_refuses_what_isnt_a_function_or_gives_none | KEEP | engine (core/run_values.py, the lineage graph). Take out the project and decisions imports, the started fixture and its three tests |

## tests/test_run_logs.py: port-some

6 tests: HELD 4, PORT 2

| test | verdict | where held, or why |
|---|---|---|
| test_start_makes_the_run_logs_notebook_of_one_cell | HELD | test_scheduled_runs_9::test_the_admin_notebook_collates_the_runs_by_day_then_name runs the notebook start() made |
| test_every_run_log_is_collated_sorted_by_run_day_then_run | HELD | test_scheduled_runs_9::test_the_admin_notebook_collates_the_runs_by_day_then_name |
| test_a_collated_line_keeps_its_runs_error | HELD | test_scheduled_runs_9::test_the_admin_notebook_collates_the_runs_by_day_then_name |
| test_it_prints_the_failed_lines_alone | PORT | only failed lines printed. 9 right |
| test_a_scheduled_run_with_no_run_log_yet_is_passed_over | PORT | with the one above. 9 right |
| test_the_notebook_collates_as_its_cell_runs | HELD | test_scheduled_runs_9::test_the_admin_notebook_collates_the_runs_by_day_then_name |

## tests/test_run_lineage_and_describe_logic.py: port-some

17 tests: DROP 15, PORT 1, HELD 1

| test | verdict | where held, or why |
|---|---|---|
| test_a_runs_lineage_goes_in_its_folder_named_by_the_time_and_the_run | DROP | 9 has no export_run_lineage (upgrade_tables.missing_action_mark). No B-note names it: tell the user |
| test_a_runs_session_settings_are_in_the_footer | PORT | onto a table's own lineage(): possible fault 4 |
| test_what_makes_no_column_from_another_is_left_out_and_named | DROP | 9 has no export_run_lineage (upgrade_tables.missing_action_mark). No B-note names it: tell the user |
| test_a_list_of_runs_writes_each_ones_lineage | DROP | 9 has no export_run_lineage (upgrade_tables.missing_action_mark). No B-note names it: tell the user |
| test_a_run_that_doesnt_build_is_refused_as_the_build_refuses_it | HELD | test_lineage_on_9::test_the_project_page_shows_a_scheduled_run_that_doesnt_build_with_why |
| test_a_name_with_no_scheduled_run_is_refused_naming_close_ones | DROP | 9 has no export_run_lineage (upgrade_tables.missing_action_mark). No B-note names it: tell the user |
| test_a_runs_hive_is_written_beside_its_notebook_headed_as_the_build_prints_it | DROP | 9 has no export_run_hive; build_run prints the same Hive. No B-note names it: tell the user |
| test_a_runs_hive_written_again_is_the_same_text | DROP | 9 has no export_run_hive; build_run prints the same Hive. No B-note names it: tell the user |
| test_a_name_with_no_scheduled_run_is_refused_by_export_run_hive | DROP | 9 has no export_run_hive; build_run prints the same Hive. No B-note names it: tell the user |
| test_describe_logic_gives_each_function_its_hints_and_first_sentence | DROP | 9 has no describe_logic; a table's logic is a plain .py file (B1). No B-note names it: tell the user |
| test_describe_logic_leaves_out_what_the_cell_imports | DROP | 9 has no describe_logic; a table's logic is a plain .py file (B1). No B-note names it: tell the user |
| test_describe_logic_takes_a_list_each_table_in_turn | DROP | 9 has no describe_logic; a table's logic is a plain .py file (B1). No B-note names it: tell the user |
| test_describe_logic_sends_nothing_and_changes_no_file | DROP | 9 has no describe_logic; a table's logic is a plain .py file (B1). No B-note names it: tell the user |
| test_a_name_with_no_table_folder_is_refused_naming_close_ones | DROP | 9 has no describe_logic; a table's logic is a plain .py file (B1). No B-note names it: tell the user |
| test_a_name_close_to_none_is_refused_naming_each_table_folder | DROP | 9 has no describe_logic; a table's logic is a plain .py file (B1). No B-note names it: tell the user |
| test_a_logic_cell_that_isnt_python_yet_is_refused_as_load_refuses_it | DROP | 9 has no describe_logic; a table's logic is a plain .py file (B1). No B-note names it: tell the user |
| test_the_scheduled_runs_notebook_runs_each_by_hand_and_sends_nothing | DROP | admin/scheduled_runs.ipynb is not made (test_admin_9::test_start_makes_nothing_9_cuts) |

## tests/test_export_hive.py: port-some

15 tests: HELD 5, PORT 3, DROP 2, KEEP 5

| test | verdict | where held, or why |
|---|---|---|
| test_a_table_notebooks_hive_goes_beside_it_create_then_write | HELD | test_table_methods::test_a_saved_tables_export_writes_its_hql_beside_its_py |
| test_its_steps_come_in_the_order_they_are_sent | HELD | test_convert_9::test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage (settings before the write) and test_table_methods::test_a_saved_tables_export_writes_its_hql_beside_its_py; seed() DROP B5 |
| test_run_twice_with_no_change_it_writes_the_same_text | HELD | test_table_methods::test_a_saved_tables_export_again_with_no_change_records_nothing_new |
| test_it_reads_the_notebook_as_last_saved_so_a_change_shows_when_run_again | PORT | possible fault 1 |
| test_a_write_that_gives_several_is_each_headed_by_its_place | HELD | test_table_methods::test_a_saved_tables_export_writes_its_hql_beside_its_py |
| test_a_python_step_in_write_shows_as_comment_lines | PORT | the .hql shows a Python step as comment lines. 9 right |
| test_a_write_run_tables_refuses_is_refused_here_too | PORT | refused with no .hql written; the message names export_hive() (possible fault 6). check() names it (test_project_check_9::test_a_table_whose_write_does_not_build_is_named_with_its_error) |
| test_a_converted_tables_notebook_has_the_cell_and_its_hive_holds_the_set_lines | HELD | test_convert_9::test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage |
| test_outside_a_table_notebook_it_is_refused_in_four_parts | DROP | export_hive() with nothing passed is a Table notebook's; 9 has t.export() (B9) |
| test_outside_a_project_it_is_refused_in_four_parts | DROP | as above |
| test_given_a_statement_it_writes_its_hive_as_show_hive_shows_it | KEEP | the engine's export_hive(statement). Its beside_the_notebook fixture needs no Project; take out the project import |
| test_a_statement_in_no_variable_is_written_as_statement_hql | KEEP | the engine's export_hive(statement). Its beside_the_notebook fixture needs no Project; take out the project import |
| test_its_files_have_unix_line_endings_on_every_computer | KEEP | the engine's export_hive(statement). Its beside_the_notebook fixture needs no Project; take out the project import |
| test_given_a_list_it_is_refused_in_four_parts | KEEP | the engine's export_hive(statement). Its beside_the_notebook fixture needs no Project; take out the project import |
| test_the_list_refusals_fix_writes_a_file_per_statement | KEEP | the engine's export_hive(statement). Its beside_the_notebook fixture needs no Project; take out the project import |

## tests/test_python_steps.py: port-some

19 tests: KEEP 16, HELD 1, DROP 1, PORT 1

| test | verdict | where held, or why |
|---|---|---|
| test_a_function_in_a_project_is_named_by_its_file_from_the_project | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_outside_a_project_its_file_is_named_with_the_folder_it_is_in | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_in_a_notebook_it_is_named_by_the_notebook_and_a_line_of_its_cell | KEEP | with a Scheduled run's notebook in the fixture: it fails today, possible fault 3 |
| test_in_a_notebook_that_cant_be_told_it_says_a_notebook | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_a_decorated_function_is_found_where_its_own_def_is | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_what_isnt_a_function_written_with_def_is_refused_saying_why | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_a_table_reference_in_reads_stands_for_every_one_of_its_columns | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_reads_of_nothing_is_a_step_that_reads_no_table | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_what_isnt_a_column_or_a_table_reference_is_refused | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_run_and_to_hive_refuse_it_since_it_sends_nothing | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_show_hive_prints_comment_lines_saying_what_it_is | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_lineage_draws_it_as_one_box_from_the_columns_it_read_to_the_table_it_wrote | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_its_section_says_it_is_a_change_made_in_python_and_where_it_lives | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_the_page_draws_it_as_an_output_marked_python | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_it_comes_before_a_statement_that_reads_its_table_whose_copies_stop_at_it | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_one_reading_the_table_it_writes_is_no_loop | KEEP | engine (python_steps.py, the lineage graph), setup only: a_project calls project_9.start() |
| test_inside_a_project_its_lineage_goes_in_its_tables_folder | HELD | test_table_methods::test_a_saved_tables_lineage_is_written_beside_its_file_with_each_writes_hive |
| test_a_dry_run_prints_it_in_order_as_comment_lines | DROP | run_tables is gone; build_run prints the step as show_hive does, which this file's show_hive test holds |
| test_run_tables_passes_over_it_and_sends_the_rest_in_order | PORT | onto write(execute): possible fault 5 |

## tests/test_project_lineage.py: port-some

21 tests: PORT 10, HELD 9, DROP 2

| test | verdict | where held, or why |
|---|---|---|
| test_check_reports_a_loop_naming_each_table_and_its_logic_cell | PORT | possible fault 2 |
| test_check_says_nothing_of_a_loop_when_there_is_none | HELD | test_project_check_9::test_a_project_with_nothing_waiting_names_no_file |
| test_check_passes_over_a_table_whose_logic_isnt_filled_in_yet | HELD | test_project_check_9::test_a_file_that_does_not_import_leaves_the_other_tables_checked; 9 names the unfilled file on purpose (B13) |
| test_check_names_a_table_whose_logic_fails_on_a_line | HELD | test_project_check_9::test_a_table_whose_write_does_not_build_is_named_with_its_error |
| test_check_names_a_table_whose_logic_has_a_typo_python_cant_read | HELD | test_project_check_9::test_a_table_file_that_does_not_import_is_named_with_its_error |
| test_the_lineage_draws_every_table_and_an_arrow_to_each_that_reads_it | HELD | test_lineage_on_9::test_the_project_page_draws_every_table_file_and_an_arrow_to_each_that_reads_it |
| test_each_run_writing_a_table_is_named_on_it_and_two_mark_it | PORT | two runs writing one table marked. 9 right |
| test_a_loop_is_drawn_red_and_its_tables_listed_at_the_top | PORT | with the loop in check(). 9 draws it when one import is inside write() |
| test_a_run_left_as_its_template_made_it_is_shown_not_raised | HELD | test_lineage_on_9::test_the_project_page_shows_a_scheduled_run_that_doesnt_build_with_why |
| test_a_table_folder_whose_logic_doesnt_load_is_shown_not_raised | HELD | test_lineage_on_9::test_the_project_page_shows_a_table_file_that_doesnt_import_never_raising |
| test_nothing_is_sent_and_no_other_file_changes | HELD | test_lineage_on_9::test_recording_a_scheduled_run_reaches_no_warehouse_and_logs_no_run: the page builds each run through the same built_runs |
| test_a_run_is_built_with_its_defaults_and_its_build_cells_keywords | PORT | with the build from outside its notebook. 9 right |
| test_a_run_built_leaves_out_what_its_build_cell_leaves_out | PORT | with the build from outside its notebook. 9 right |
| test_a_run_with_no_build_cell_is_refused | PORT | with the build from outside its notebook. 9 right |
| test_only_the_imports_of_the_cells_above_are_run | PORT | with the build from outside its notebook. 9 right |
| test_an_import_above_the_scheduled_cell_that_fails_is_passed_over | PORT | with the build from outside its notebook. 9 right |
| test_a_name_defined_above_the_scheduled_cell_is_refused_saying_to_move_it | PORT | with the build from outside its notebook. 9 right |
| test_a_name_defined_nowhere_is_raised_as_python_raises_it | PORT | with the build from outside its notebook. 9 right |
| test_start_makes_the_scheduled_runs_notebook_and_its_calls_run | DROP | admin/scheduled_runs.ipynb is not made (test_admin_9::test_start_makes_nothing_9_cuts) |
| test_start_run_again_adds_the_notebook_to_an_older_project | HELD | test_admin_9::test_start_adds_a_missing_builder |
| test_no_scheduled_run_exports_the_lineage | DROP | it kept 8.6's Template apart from admin/scheduled_runs.ipynb, which is gone |

## tests/test_lineage_state.py: keep

19 tests: KEEP 15, HELD 3, DROP 1

| test | verdict | where held, or why |
|---|---|---|
| test_the_first_recording_writes_every_column_as_first | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_recording_with_nothing_changed_adds_no_row | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_an_own_change_upstream_is_an_inherited_change_downstream | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_retyped_root_is_inherited_by_every_column_reading_it | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_change_two_tables_up_names_its_root | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_an_opaque_step_changed_is_opaque | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_column_added_and_one_gone_from_a_table_that_builds | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_renamed_column_is_removed_and_added_and_its_reader_an_own_change | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_table_the_registry_marks_removed_is_removed | HELD | test_lineage_on_9::test_a_table_taken_out_with_remove_is_recorded_as_removed |
| test_a_scheduled_runs_statement_is_removed_with_its_run | KEEP | without the registry line: with no registry a run gone from the files is removed. Tried in 9, right |
| test_a_table_that_didnt_build_or_is_gone_by_hand_keeps_its_rows | HELD | in half by test_lineage_on_9::test_a_table_file_that_doesnt_import_keeps_its_rows_and_is_named; PORT the rows kept while the run that writes them doesn't build. 9 right |
| test_an_own_change_with_its_building_block_names_the_block | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_prod_copys_own_change_names_its_prod_building_block | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_building_blocks_hash_reads_line_endings_as_one | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_an_upgrades_recording_marks_each_change_toolbox | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_the_state_replays_to_any_recording | KEEP | without the registry lines: tables not in the logic given are removed anyway |
| test_record_lineage_state_is_a_logged_project_action | DROP | each Project action logs itself and records (B14); lineage.record_lineage_state is a plain call |
| test_a_whole_table_read_names_each_column_it_could_come_from | KEEP | lineage_state.record, setup only: start_registry_folder makes no registry. Run so, it passes |
| test_a_building_block_changed_in_the_example_project_is_recorded_end_to_end | HELD | test_lineage_on_9::test_an_own_change_made_in_a_building_block_names_the_block and test_an_edited_table_file_is_an_own_change_and_inherited_by_what_reads_it |

## tests/test_lineage_difference.py: keep

23 tests: KEEP 21, HELD 1, PORT 1

| test | verdict | where held, or why |
|---|---|---|
| test_an_own_change_and_the_inherited_change_it_makes_downstream | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_the_effective_logic_is_written_out_down_to_the_tables_the_project_doesnt_write | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_a_column_met_twice_is_written_once | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_a_retyped_root_is_inherited_two_tables_down_with_its_chain | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_a_building_block_is_named_by_the_own_change_it_came_with | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_added_removed_and_opaque_columns | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_an_upgrades_rewrite_is_shown_apart_never_as_your_change | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_since_left_out_compares_the_newest_with_the_one_before | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_since_a_time_or_a_commit_shows_every_change_after_it | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_since_matching_no_recording_is_refused_naming_the_nearest | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_tables_keeps_those_named_and_the_chains_that_reach_them | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_a_table_the_state_holds_nothing_of_is_refused_naming_the_nearest | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_no_lineage_state_yet_is_refused | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_one_recording_has_nothing_to_compare_yet | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_each_changed_saved_table_says_when_it_was_next_written | KEEP | SentRows' file is admin/log.csv once 28 takes sent.csv out |
| test_a_log_send_in_the_second_of_the_change_counts_but_an_earlier_one_does_not | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_every_line_of_the_markdown_is_on_the_page_which_comes_from_the_one_module | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_each_table_is_drawn_by_what_changed_of_it_and_opens_its_section | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_the_panel_holds_each_own_changes_logic_with_copy_and_each_chain | KEEP | admin/log.csv in place of admin/sent.csv, as above |
| test_given_tables_only_those_and_their_chains_are_drawn | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_nothing_to_compare_still_draws_a_page | KEEP | lineage_difference.py, setup only: no registry in the fixture. Run so, all 23 pass |
| test_the_example_projects_building_block_change_is_written_as_a_page | HELD | test_lineage_on_9::test_the_difference_page_shows_an_own_change_and_the_change_it_makes_downstream, test_the_difference_says_when_a_changed_table_was_next_written_from_the_log and test_an_own_change_made_in_a_building_block_names_the_block |
| test_two_differences_in_one_second_each_keep_their_page | PORT | through lineage.export_lineage_difference. 9 right |

## tests/test_effective_logic.py: keep

12 tests: KEEP 8, HELD 4

| test | verdict | where held, or why |
|---|---|---|
| test_a_filter_changed_upstream_changes_only_the_effective_hash_downstream | KEEP | setup only: tables/<db>/<table>.py files and tables_logic(root) in place of Table notebooks and project_logic, which 28 deletes. No other 9 test holds it. Tried in 9, right |
| test_a_table_alias_renamed_changes_neither_hash | KEEP | setup only: tables/<db>/<table>.py files and tables_logic(root) in place of Table notebooks and project_logic, which 28 deletes. No other 9 test holds it. Tried in 9, right |
| test_a_run_values_function_is_never_called_and_its_argument_counts | KEEP | setup only: tables/<db>/<table>.py files and tables_logic(root) in place of Table notebooks and project_logic, which 28 deletes. No other 9 test holds it. Tried in 9, right |
| test_a_run_value_giving_a_new_value_changes_neither_hash | KEEP | setup only: tables/<db>/<table>.py files and tables_logic(root) in place of Table notebooks and project_logic, which 28 deletes. No other 9 test holds it. Tried in 9, right |
| test_a_retyped_reference_column_changes_the_effective_hash_of_each_reading_it | KEEP | setup only: tables/<db>/<table>.py files and tables_logic(root) in place of Table notebooks and project_logic, which 28 deletes. No other 9 test holds it. Tried in 9, right |
| test_each_column_names_its_tables_by_name_and_the_columns_it_reads | KEEP | setup only: tables/<db>/<table>.py files and tables_logic(root) in place of Table notebooks and project_logic, which 28 deletes. No other 9 test holds it. Tried in 9, right |
| test_an_unchecked_statement_and_a_python_step_are_each_one_opaque_step | KEEP | setup only: tables/<db>/<table>.py files and tables_logic(root) in place of Table notebooks and project_logic, which 28 deletes. No other 9 test holds it. Tried in 9, right |
| test_derived_tables_a_stack_and_an_unchecked_expression_are_written_out | KEEP | setup only: tables/<db>/<table>.py files and tables_logic(root) in place of Table notebooks and project_logic, which 28 deletes. No other 9 test holds it. Tried in 9, right |
| test_a_table_that_doesnt_build_is_noted_and_the_rest_worked_out | HELD | test_lineage_on_9::test_a_table_file_that_doesnt_import_keeps_its_rows_and_is_named |
| test_the_example_project_is_worked_out_without_the_warehouse | HELD | test_lineage_on_9::test_after_an_upgrade_every_live_scheduled_run_is_in_the_lineage and test_recording_a_scheduled_run_reaches_no_warehouse_and_logs_no_run |
| test_each_table_names_the_building_blocks_its_logic_imports | HELD | test_lineage_on_9::test_an_own_change_made_in_a_building_block_names_the_block |
| test_a_building_block_changed_changes_the_tables_that_import_it | HELD | test_lineage_on_9::test_an_own_change_made_in_a_building_block_names_the_block |

## tests/test_lineage_notebook.py: delete

2 tests: DROP 2

| test | verdict | where held, or why |
|---|---|---|
| test_start_writes_the_notebook_with_its_two_cells | DROP | lineage.ipynb is not made; each Project action records (B14) and the two calls are test_lineage_on_9::'s. Ticket 28 is to show the exports in the workbench: port that (see portTests) |
| test_its_cells_record_and_write_the_difference_with_no_connection | DROP | lineage.ipynb is not made; each Project action records (B14) and the two calls are test_lineage_on_9::'s. Ticket 28 is to show the exports in the workbench: port that (see portTests) |

## tests/test_html_page.py: keep

22 tests: KEEP 22

| test | verdict | where held, or why |
|---|---|---|
| test_no_colour_is_written_outside_the_token_table | KEEP | toolbox_files must use rglob: glob("*.py") reads no file of core/, lineage/, onboarding/ or schedule/ since the moves (36 files). Tried: none breaks it |
| test_each_token_is_a_colour_and_each_kind_names_tokens | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_a_colour_changed_in_the_token_table_changes_the_page | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_each_page_names_its_colours_only_through_the_tokens | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_no_markdown_draws_or_colours | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_no_page_has_an_inline_style | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_every_page_loads_nothing_from_outside_itself | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_every_page_comes_from_the_one_module | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_the_drawings_and_the_panels_script_comes_from_the_module | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_every_line_of_each_markdown_is_in_its_html_too | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_each_page_has_a_panel_and_no_report | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_the_markdown_keeps_each_step_what_it_reads_and_writes_and_its_hive | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_each_project_box_is_reached_with_tab_and_opens_its_part | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_each_statement_box_opens_a_part_of_its_step | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_the_panel_shows_a_steps_hive_whole_with_a_copy_button | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_the_project_panel_shows_each_table_its_runs_and_its_hive | KEEP | its expected text is 9's: "its table file", and a stand-in for the Run value |
| test_the_contrast_is_worked_out_as_wcag_says | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_a_boxs_text_reads_on_every_kinds_fill | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_no_two_kinds_on_one_page_share_a_colour | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_the_loops_red_is_used_for_nothing_else | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |
| test_only_the_page_module_starts_a_page_or_its_css | KEEP | rglob, as above |
| test_the_legend_draws_each_kind_by_its_class | KEEP | html_page.py, setup only: the pages fixture is made from table files, by lineage.export_project_lineage, export_lineage_difference and a table's lineage() in place of export_run_lineage. Tried on 9's four pages, each page rule holds |

## Possible faults

1. High. A table's file edited after its import. `t = project.table("mart_dev.teams")`, edit COUNT(*) to COUNT(DISTINCT ...) in teams.py, then in the same kernel run `t.export()`, or `project.table(...)` again and `hive()` or `write(execute)`. The .hql, the printed Hive and the write sent are the old logic, while export() records the new logic in the Lineage state as an own change; the .hql is now newer than the .py, so check() says "Nothing to do". 8.13's project.load and export_hive() read the file each time. The workbench doesn't say to restart. Should use the file as it is on disk, or refuse and say to restart.
2. Medium. A loop between two Saved tables. With one import inside write(), check() says "Nothing to do: 4 tables checked", while the page and its report say "project.check() names the logic cell to mend" and build_run refuses the loop. With both imports at the top, check() and the page give Python's "partially initialized module ... circular import" for three files, one of them (team_count) not in the loop. check() should name the loop's tables and files.
3. Low. A Python step's place. project_files.project_folder looks for admin/registry.csv, which 9 doesn't have, so a step in tables/mart_dev/lens.py is named mart_dev/lens.py, one in building_blocks/prod/m.py is prod/m.py, and one in scheduled_runs/weekly/weekly.ipynb is weekly/weekly.ipynb, in the Hive, the lineage pages and the Lineage state. Should be the path from the Project. The path is in the step's own logic text, so fixing it after 9 ships would record an own change of each such table.
4. Medium. A table with session_settings(). t.lineage() says each Statement has "the Session settings sent before it" and shows none; tables_9.SavedTable.lineage passes empty lists. export_lineage(write(), session_settings()) and the Project page show them.
5. Medium. write(execute) on a table whose write() is a Python step, or a list holding one, prints nothing and logs nothing of the step, so the table looks written. run_tables printed "passed over: a Python step, whose rows your own call saves". Should say so.
6. Low, wording. t.export() refused for a write() that gives a SELECT says "export_hive(): write() in ...", a call the user didn't make.
7. Low, wording (ticket 28's O8 and H10 cover the kind). lineage.export_lineage_difference with no Lineage state says to run project.record_lineage_state() in admin/lineage.ipynb: 9 has neither. The loop note names run_tables.
8. A gap in a test: test_html_page.py's toolbox_files globs only the top folder, so its two source rules no longer read 36 files, the lineage pages' among them.
