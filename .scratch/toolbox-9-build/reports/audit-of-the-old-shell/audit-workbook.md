# Audit: the workbook, Pivot filter, Final query and converting-again tests

P and F numbers are the ports, listed after the tables. 9 was tried on throwaway Projects in this folder's workbook/.

## tests/test_convert_workbooks.py

50 tests: DROP 14, HELD 18, KEEP 5, PORT 13

| Test | Verdict | Where held, or why |
| --- | --- | --- |
| test_each_final_of_a_workbook_is_a_saved_table_in_dev | HELD | test_convert_workbook_9.py::test_each_copilot_final_gives_the_rows_on_its_hive_sheet_without_a_connection, test_one_slicer_filters_both_pivots_and_leaves_their_grand_totals_out, test_the_cells_of_a_plain_range_give_the_sources_columns_offline |
| test_each_table_a_workbook_made_runs_on_the_example_database | HELD | the same tests check each preview's rows (check_preview); all seven kinds tried on 9, rows right |
| test_each_finals_hive_is_kept_in_the_batchs_scripts_and_the_workbook_read_where_it_is | DROP | no batch folder in 9 (ticket 13, 15). The original beside the table is held by test_convert_workbook_9.py::test_two_finals_share_a_source_and_are_logged_with_their_lineage |
| test_the_batch_records_the_workbook_and_the_final_each_table_came_from | DROP | no written.json (ticket 15). The file's docstring names the workbook: test_convert_workbook_9.py::test_a_final_with_no_decision_lines_still_names_its_workbook |
| test_each_total_a_pivot_shows_is_in_its_tables_checklist_with_how_to_get_it | PORT | P1: printed in 9, no test holds it; the Hive of each total is held by the engine (pl2 tests) |
| test_a_workbook_converts_beside_scripts_in_one_batch | DROP | no batches: convert and convert_workbook are separate calls (ticket 15, B10) |
| test_file_names_one_workbook_as_files_does | DROP | one file argument in convert_workbook; see fault 4 |
| test_the_conversion_marks_and_unchecked_pieces_are_a_batchs | PORT | P11: reads_all_partitions is added and marked when query= describes a partitioned source; tried, right. The other 9 workbook tests use no partitioned source |
| test_each_mark_refusal_and_thing_left_alone_is_in_its_tables_checklist | PORT | P1: printed in 9, right when tried; no test |
| test_a_pivot_filter_is_in_its_tables_checklist | HELD | test_convert_workbook_9.py::test_one_slicer_filters_both_pivots_and_leaves_their_grand_totals_out (Decision line in check()) |
| test_a_pivots_default_name_is_a_decision_check_lists | HELD | test_convert_workbook_9.py::test_excel_formula_then_power_query_join_then_filtered_pivot (NAME waits, printed and in check()) |
| test_answering_proposed_keeps_the_name | HELD | "proposed" is "keep" in 9: test_convert_workbook_9.py::test_check_names_a_workbook_decision_that_isnt_what_was_converted writes "keep" and the line closes |
| test_answering_a_name_renames_the_table_and_its_total_row_with_it | HELD | test_convert_workbook_9.py::test_renaming_a_table_also_names_its_total_row |
| test_answering_a_name_renames_the_pivots_table | HELD | test_convert_workbook_9.py::test_a_changed_name_says_to_take_out_the_old_table (the notes' use of the new name goes in P1) |
| test_converting_again_keeps_the_name_answered | DROP | the name is in the call's rename=, kept in the notebook cell; no batch record (ticket 15) |
| test_a_table_renamed_is_placed_in_its_own_folder_under_the_location_root | HELD | location comes from the table's name: test_convert_9.py::test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage, renamed table's folder |
| test_answering_a_name_again_renames_it_again | DROP | no rename in place; another rename= writes other files, the old removed: test_convert_workbook_9.py::test_a_changed_name_says_to_take_out_the_old_table |
| test_a_name_that_cant_be_given_is_refused_and_nothing_written | PORT | P2: refused in 9 when tried (capitals, spaces, another final's name); no test |
| test_a_table_created_in_dev_keeps_its_name | DROP | convert_workbook never renames a table in place; remove() is the way out (ticket 40) |
| test_a_table_with_no_name_to_decide_refuses_a_name | DROP | rename= takes any final in 9; an unknown one is refused by the same check as test_convert_workbook_9.py::test_an_unknown_filter_on_the_second_pivot_stops_both |
| test_a_final_named_as_a_table_it_reads_is_proposed_a_report | HELD | test_convert_workbook_9.py::test_each_copilot_final_gives_the_rows_on_its_hive_sheet_without_a_connection (PROPOSALS) |
| test_a_pivot_over_a_range_reads_the_table_proposed_for_its_sheet | HELD | test_convert_workbook_9.py::test_the_cells_of_a_plain_range_give_the_sources_columns_offline |
| test_answering_a_ranges_table_points_the_logic_at_it | HELD | test_convert_workbook_9.py::test_changing_a_source_keeps_the_local_query_of_the_same_name holds sources=; a range tried too, right |
| test_each_table_a_final_reads_is_a_decision_proposed_from_its_name | HELD | test_convert_workbook_9.py::test_excel_formula_then_power_query_join_then_filtered_pivot (two sources waiting) |
| test_a_source_the_database_has_is_a_decision_too | HELD | test_convert_workbook_9.py::test_check_names_a_workbook_decision_that_isnt_what_was_converted (SOURCE_1 on ops.job_runs, "keep" closes it) |
| test_answering_each_tables_source_points_the_logic_at_two_databases | PORT | P3: right when tried; 9's test changes one source, in one Database, and reads no rows |
| test_the_workbook_check_runs_over_the_workbooks_own_tables_whatever_the_answer | HELD | test_convert_workbook_9.py::test_changing_a_source_keeps_the_local_query_of_the_same_name ("not checked:" not printed) |
| test_a_ranges_table_answered_with_no_table_reference_needs_your_query | DROP | 9 takes the columns from the workbook's cells with no query= (ticket 15) |
| test_a_source_answered_with_a_table_that_isnt_named_as_one_is_refused | PORT | P2: refused when tried ("x names no Database"); no test |
| test_a_source_answered_with_a_table_with_no_table_reference_gets_one | HELD | test_convert_workbook_9.py::test_existing_source_is_kept_and_the_other_comes_from_the_warehouse |
| test_a_source_whose_describe_fails_is_refused_naming_it_and_nothing_is_written | PORT | P4, fault 2: test_convert_workbook_9.py::test_a_refused_workbook_takes_out_only_the_source_it_wrote holds that nothing is left; the message is the warehouse's own, with no way out |
| test_a_source_answered_with_no_connection_is_refused_at_once | DROP | 9 lets query's own refusal through ("No connection: call connect(...) first"); tried, clear, nothing written. "Nothing written" is held by test_convert_workbook_9.py::test_a_refused_workbook_takes_out_only_the_source_it_wrote |
| test_a_workbooks_pivot_filter_is_recorded_for_its_table | DROP | no written.json; the Decision line stands for it (ticket 15) |
| test_a_kept_pivot_filter_reads_back_as_the_workbook_gave_it_its_days_as_dates | DROP | no written.json; the reader's days are held by the engine tests of tests/sqlglot_checks/test_sqlglot_workbook_pivot_hive.py |
| test_a_copilot_scripts_pivot_filter_gives_the_record_the_workbook_does | PORT | P5, fault 3: Copilot files 20 and 24, kept by ticket 31, still have the mark written "so convert asks you what to do with it"; 9's convert passes over it |
| test_a_copilot_script_beside_its_workbook_stands_for_its_final | DROP | no batch of a script and a workbook together (ticket 15) |
| test_the_code_paths_hive_gives_back_each_pivot_filter_of_its_workbook | KEEP | only if P5 is built, as pivot_filters_in is called by project.py alone. If not, it goes with that function in 28 |
| test_a_value_filters_record_from_the_code_paths_hive | KEEP | as above |
| test_a_mark_above_a_condition_is_read_as_its_kind_of_pivot_filter | KEEP | as above |
| test_each_mark_above_a_condition_joined_by_and_is_read_for_its_own | KEEP | as above |
| test_hive_with_no_mark_has_no_pivot_filter | KEEP | as above |
| test_the_convert_notebook_says_files_takes_a_workbook | HELD | test_onboarding_notebook_9.py::test_the_builder_link_and_the_builder_or_copilot_workbook_cell |
| test_a_workbook_whose_pieces_read_each_other_in_a_loop_is_refused | HELD | test_convert_workbook_9.py::test_an_unconvertible_workbook_leaves_the_project_untouched ("loop") |
| test_a_workbook_with_nothing_to_convert_is_refused | HELD | the same test ("nothing to convert") |
| test_a_workbook_each_final_of_which_holds_a_name_to_fill_in_is_refused | PORT | P6: refused when tried; no test |
| test_a_final_holding_a_name_to_fill_in_beside_others_is_skipped_and_kept | PORT | P6: skipped and named when tried; no test |
| test_an_xls_is_refused | PORT | P2: refused when tried; no 9 test |
| test_a_file_named_xlsx_that_isnt_a_workbook_is_refused | PORT | P2: refused when tried; no 9 test |
| test_a_workbook_that_isnt_there_is_refused_with_a_workbooks_example | PORT | P2: refused when tried; no 9 test |
| test_two_workbooks_finals_of_one_name_are_refused | DROP | one workbook a call; the second call stops at OVERWRITE: test_convert_workbook_9.py::test_a_conflict_on_the_second_final_stops_both_before_any_write |

## tests/test_pivot_filter_decision.py

34 tests: DROP 13, HELD 8, KEEP 3, PORT 10

| Test | Verdict | Where held, or why |
| --- | --- | --- |
| test_each_pivot_filter_is_a_decision_kept_as_converted | PORT | P7 for the count of tables; that it waits is HELD by test_convert_workbook_9.py::test_one_slicer_filters_both_pivots_and_leaves_their_grand_totals_out |
| test_the_checklist_translates_what_the_table_shows_and_each_answer | DROP | no checklist (ticket 15); its count goes in P7 |
| test_keep_makes_the_decision_and_leaves_the_table_as_converted | HELD | test_convert_workbook_9.py::test_excel_formula_then_power_query_join_then_filtered_pivot (last lines) |
| test_proposed_keeps_it_as_keep_does | DROP | 9's word is "keep" (ticket 15) |
| test_fold_drops_the_condition_and_puts_its_column_in_the_grain | HELD | test_convert_workbook_9.py::test_fold_adds_each_team_to_the_grouping (rows); its Key goes in P8 |
| test_batch_partitions_the_table_and_proposes_the_value_each_run_writes | HELD | test_convert_workbook_9.py::test_a_batch_writes_only_the_team_selected_by_its_script_tag |
| test_a_batch_answered_as_proposed_leaves_each_runs_value_to_the_warehouse | HELD | a Script tag answered with hivevar(...): test_convert_9.py::test_convert_writes_the_hivevars_that_export_would; 9 proposes none |
| test_a_batch_of_days_proposes_the_run_value_of_the_latest_partition | DROP | 9 proposes no Run value: the user writes run_value(function) (B4, ticket 14) |
| test_a_batch_tables_compare_reads_its_latest_partition_against_its_query | HELD | test_compare_9.py::test_workbook_insert_compares_the_selected_team_with_its_query |
| test_tables_makes_a_table_per_value_each_holding_its_slice | PORT | P8: test_convert_workbook_9.py::test_tables_makes_a_table_per_team_using_the_values_in_the_workbook has no blank value; tried, right |
| test_a_table_per_value_holds_its_own_location_and_answers_of_its_own | PORT | P8: each its own location= when tried |
| test_a_key_you_answered_is_kept_unless_what_one_row_is_changes | DROP | no Key answer: another choice writes the file afresh, the old one in admin/removed/ (ticket 15) |
| test_a_key_that_still_fits_is_kept_through_a_fold | DROP | as above |
| test_a_key_whose_columns_are_gone_is_proposed_again | DROP | as above; the fresh Key goes in P8 |
| test_answering_again_changes_it_back | HELD | test_convert_workbook_9.py::test_the_call_check_shows_makes_every_change_to_the_workbook (another choice rewrites the table) |
| test_answering_a_table_per_value_again_makes_it_one_table | PORT | P9, fault 5: 9 leaves the other tables per value |
| test_converting_again_keeps_each_answer_and_the_tables_it_made | DROP | the answers are in the call, filters= (ticket 15, 40) |
| test_a_table_per_value_keeps_its_decision_through_converting_again | DROP | as above |
| test_converting_again_keeps_each_location_answered | DROP | location is from DEV's location_root; an edit is kept by OVERWRITE "keep" |
| test_the_tables_per_value_outlive_an_edit_to_the_hive_the_answers_wrote | DROP | no in_dev.hql |
| test_an_answer_given_again_on_hive_changed_since_says_to_convert_again_first | DROP | no in_dev.hql; 9 stops at OVERWRITE before any file: test_convert_workbook_9.py::test_a_conflict_on_the_second_final_stops_both_before_any_write |
| test_a_name_and_pivot_filters_answered_at_once_rename_then_rewrite | PORT | P8: rename= with filters= tried, right; no test gives both |
| test_a_table_created_in_dev_keeps_its_pivot_filters | DROP | convert changes files alone (ticket 15), never a created table in place |
| test_an_answer_no_pivot_filter_takes_is_refused_and_nothing_written | HELD | test_convert_workbook_9.py::test_an_unknown_filter_on_the_second_pivot_stops_both, test_a_pivot_read_by_a_formula_offers_only_choices_each_filter_can_take |
| test_a_table_with_no_pivot_filter_refuses_an_answer | HELD | the same check, _check_workbook_keys: test_convert_workbook_9.py::test_an_unknown_filter_on_the_second_pivot_stops_both |
| test_a_filter_in_a_step_others_read_refuses_fold_and_batch_saying_what_to_do | KEEP | engine; needs the for_batch=False text, the only one once 28 takes the flag out |
| test_a_value_filter_folds_to_every_item_and_has_nothing_to_batch | PORT | P8: choices held by test_convert_workbook_9.py::test_a_pivot_read_by_a_formula_offers_only_choices_each_filter_can_take; the fold's rows by none |
| test_a_scripts_pivot_filter_says_its_count_isnt_known_and_why | PORT | P5, fault 3 |
| test_each_layer_counts_its_tables_and_the_layers_together | KEEP | engine: layer_counts, layers_in_words, table_slices, pure |
| test_two_layers_keep_both_slices_when_their_names_coincide | KEEP | engine: table_slices, pure |
| test_a_workbook_with_two_layers_counts_each_and_both | PORT | P7 |
| test_two_layers_answered_each_its_own_way | PORT | P8, fault 1: its fixture, 08, no longer converts at all in 9 |
| test_a_note_names_a_timelines_layer_by_its_days | DROP | pivot_filter_note is the checklist's, called by project.py alone |
| test_promotion_waits_on_a_pivot_filter_left_open | PORT | P10, fault 6: 9 promotes it |

## tests/test_workbook_check.py

26 tests: DROP 1, KEEP 19, PORT 6

| Test | Verdict | Where held, or why |
| --- | --- | --- |
| test_the_reader_gives_each_formulas_stored_value_and_none_where_none_was_stored | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_tables_formula_columns_match_their_stored_values | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_tables_formula_cell_that_differs_is_one_line_on_its_key | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_formula_column_excel_never_stored_is_named_not_compared | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_querys_table_matches_the_rows_excel_stored | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_querys_table_that_differs_is_one_line_a_cell | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_total_row_matches_its_stored_total | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_total_row_that_differs_is_one_line | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_pivots_body_cells_match_and_its_totals_are_said_not_compared | KEEP | engine; its expected text changes to 9's (for_batch=False) once 28 takes the flag out: no "as its checklist says" |
| test_each_pivot_fixture_matches_its_stored_cells | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_pivot_cell_that_differs_is_one_line_naming_its_items | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_total_cell_is_never_compared | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_pivots_hive_giving_rows_the_pivot_doesnt_show_is_named | KEEP | engine; its expected text changes to 9's (for_batch=False) once 28 takes the flag out: FIX_THE_HIVE names a notebook's # logic cell |
| test_a_function_the_executor_cant_run_is_named_with_why | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_value_column_the_hive_doesnt_give_is_said_once | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_table_the_workbook_holds_no_rows_of_is_named | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_numbers_match_within_a_relative_1e_9_on_stored_values | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_blank_matches_null_and_excels_0_for_a_blank_only_where_m1_marks_it | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_an_excel_error_where_hive_gives_null_is_listed_apart | KEEP | engine, workbook_check.py; needs no old module (drop the project import, started and its helpers) |
| test_a_convert_of_a_workbook_ends_with_its_check_in_the_report_and_batch_md | PORT | P12, printed by convert_workbook; batch.md DROP |
| test_a_copilot_hql_beside_its_workbook_is_checked_the_same_way | DROP | no batch of a script and a workbook together (ticket 15) |
| test_a_copilot_hql_that_differs_lists_each_cell_and_blocks_nothing | PORT | P12 for "lists each and blocks nothing"; the Copilot script itself DROP |
| test_a_pivot_filter_answered_otherwise_than_keep_is_checked_as_converted | PORT | P12: right for all three when tried, no test |
| test_each_table_per_value_beside_the_first_is_not_checked_and_the_report_says_why | PORT | P12: right when tried, no test |
| test_a_pivot_filter_kept_is_checked_as_today | PORT | P12 |
| test_the_check_never_calls_query | PORT | P12: tried, only DESCRIBE and SHOW PARTITIONS sent |

## tests/test_final_queries.py

53 tests: DROP 44, HELD 2, PORT 7

| Test | Verdict | Where held, or why |
| --- | --- | --- |
| test_a_scripts_final_query_is_a_saved_table_named_for_the_batch | HELD | test_convert_9.py::test_a_script_writes_both_tables_and_records_both_in_the_log_and_lineage |
| test_of_several_scripts_each_final_query_is_named_for_its_file | PORT | F1: test_convert_9.py::test_several_files_share_the_existing_source_without_a_connection has one final query, not two; tried, right |
| test_drops_and_set_lines_after_it_leave_the_last_query_the_final_one | PORT | F1: a DROP after is held by test_convert_9.py::test_the_original_final_query_can_run_after_its_staging_table_is_dropped; a SET after by none. Tried, right |
| test_a_staging_table_it_reads_is_folded_into_it | HELD | test_convert_9.py::test_the_original_final_query_can_run_after_its_staging_table_is_dropped |
| test_a_query_a_create_or_an_insert_follows_is_listed_as_hive | PORT | F2: 9 has no batch.md to list it in, so it refuses the script, naming the line; tried, no test |
| test_a_final_query_named_for_the_batch_like_a_table_it_reads_is_refused | PORT | F3: refused when tried; no 9 test |
| test_a_final_query_named_for_its_file_like_a_table_the_batch_reads_is_refused | PORT | F3 |
| test_its_statement_gives_the_same_rows_and_is_compared_with_its_query | PORT | F4: compare passed when tried, no Staging table read; 9 holds the .original.hql, not the compare nor the New-rows write |
| test_keep_false_takes_its_table_out_and_lists_its_query_as_hive | DROP | no "keep": False in 9: leaving it out is table.remove() (ticket 12) |
| test_keep_true_once_left_out_brings_it_back_as_it_was | DROP | no "keep": False in 9: leaving it out is table.remove() (ticket 12) |
| test_keep_true_or_no_answer_keeps_it_and_blocks_nothing | DROP | no "keep": False in 9: leaving it out is table.remove() (ticket 12) |
| test_a_batch_converted_again_leaves_out_what_keep_false_left_out | DROP | no "keep": False in 9: leaving it out is table.remove() (ticket 12) |
| test_keep_for_a_table_no_final_query_made_is_refused | DROP | no "keep": False in 9: leaving it out is table.remove() (ticket 12) |
| test_keep_that_is_no_bool_is_refused | DROP | no "keep": False in 9: leaving it out is table.remove() (ticket 12) |
| test_keep_true_once_its_moved_files_are_gone_says_to_convert_again | DROP | no "keep": False in 9: leaving it out is table.remove() (ticket 12) |
| test_its_original_answered_is_recorded_for_its_seed_and_compare | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16); the Seed is gone (B5) |
| test_its_original_answered_again_changes_it_and_none_forgets_it | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16); B5 |
| test_its_original_is_kept_when_the_batch_is_converted_again | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16) |
| test_its_original_is_kept_while_keep_false_leaves_it_out | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16) |
| test_an_answered_seed_is_kept_when_its_original_is_answered | DROP | B5 |
| test_an_original_that_doesnt_exist_is_refused | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16) |
| test_an_original_whose_columns_differ_is_refused_naming_each_difference | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16) |
| test_an_original_whose_columns_are_in_another_order_is_refused | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16) |
| test_an_original_that_lacks_a_column_is_refused | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16) |
| test_an_original_for_a_table_no_final_query_made_is_refused | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16) |
| test_an_original_that_is_no_tables_name_is_refused | DROP | no "original" answer in 9: a Final query is compared with its query (ticket 16) |
| test_a_partition_answered_partitions_its_table_and_its_write | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1). The hand edit was tried: export gives INSERT INTO ... PARTITION(dt); the engine's Hive is held by test_new_rows_write.py::test_a_new_rows_write_reads_each_piece_once_matching_partitions_with_equals |
| test_a_partition_answered_again_changes_it_and_none_takes_it_away | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_with_no_partition_answered_its_table_stays_as_it_was | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_a_partition_that_cant_be_picked_is_refused | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_a_partition_for_a_table_no_final_query_made_is_refused | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_a_partition_answered_once_its_dev_table_exists_is_refused | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_a_partitioned_original_proposes_its_partition | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_an_original_with_no_partition_proposes_none | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_an_original_taken_away_takes_its_proposal_with_it | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_an_original_with_no_partition_named_after_takes_the_proposal_away_saying_so | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_a_partition_answered_is_kept_over_any_proposal | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_an_original_and_its_partition_answered_together | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_its_seed_is_proposed_again_from_its_partition_and_original | DROP | B5 |
| test_its_seed_is_proposed_from_its_partition_with_no_original | DROP | B5 |
| test_an_answered_seed_is_kept_when_its_partition_is_answered | DROP | B5 |
| test_proposed_accepts_the_partition_its_original_proposed | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_proposed_where_no_partition_is_proposed_is_refused | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_a_partition_answered_alone_is_checked_against_the_original_named_before | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_a_partition_answered_once_its_dev_table_is_dropped_is_written | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_proposed_beside_its_original_accepts_the_partition_the_original_proposes | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_proposed_beside_an_original_with_no_partition_is_refused_saying_why | DROP | no "partition" or "original" answer in 9 (ticket 14 lists convert's Decisions; ticket 16 compares a query with its own .original.hql): the user edits partitioned_by= in the file (B1) |
| test_replace_partition_beside_the_partition_it_replaces_is_written | DROP | WRITE only records the choice, the user edits write() (ticket 13's convert docstring; test_convert_9.py::test_a_history_write_without_a_proposal_waits_for_an_answer) |
| test_append_for_a_final_query_whose_rows_have_a_key_of_their_own_is_written | DROP | as above |
| test_a_write_that_would_save_a_row_its_final_query_gives_twice_is_refused | DROP | as above: no answer writes the write() |
| test_new_rows_for_a_final_query_whose_rows_repeat_is_written | PORT | F4: new_rows is proposed and written at once in 9, its Key every column; no 9 test reads it |
| test_a_write_after_its_cell_was_refused_says_its_location_wasnt_written | DROP | no decisions cell; location= is written by convert from DEV's location_root |
| test_append_is_written_once_write_opts_out_with_unproven_key | DROP | as above: the user edits write() |

## tests/test_docs_on_converting_again.py

12 tests: DROP 1, KEEP 11

| Test | Verdict | Where held, or why |
| --- | --- | --- |
| test_the_convert_how_to_says_how_a_run_again_stops_and_how_to_answer_it | KEEP | reads the docs of 8.x, which tickets 29 to 31 rewrite after 28: 9 keeps the OVERWRITE stop, so its words hold for the new how-to |
| test_the_convert_how_to_shows_a_column_with_no_name_answered | KEEP | only the pattern changes: 9 answers COLUMN_1_NAME = "..." in the file (ticket 14), no "columns" dictionary |
| test_the_workflows_overview_says_how_convert_run_again_stops | KEEP | setup alone: part("convert") reads the Workflows page, which becomes the actions (ticket 30) |
| test_no_doc_names_a_fresh_copy_or_overwrite_true | KEEP | as it is; docs/workflows.md leaves the list if ticket 30 takes it out |
| test_the_overview_names_no_fresh_copy_or_overwrite_true | KEEP | setup alone, as above |
| test_the_readme_s_answer_each_decision_step_has_a_columns_bullet | DROP | the README's step 4 and its "columns" answer are the decisions cell's, absent in 9 (ticket 14, 29) |
| test_the_readme_says_how_convert_run_again_stops | KEEP | reads the docs of 8.x, which tickets 29 to 31 rewrite after 28 |
| test_context_s_decision_entry_names_a_column_with_no_name | KEEP | as it is; ticket 30 must leave "no name" in the entry |
| test_context_defines_convertible_hive | KEEP | as it is |
| test_changes_8_12_names_each_change | KEEP | as it is: CHANGES.md keeps 8.12 |
| test_no_copilot_file_example_project_or_page_names_overwrite_true | KEEP | as it is |
| test_converts_docstring_names_no_overwrite_true | KEEP | read onboarding.convert.__doc__ in place of project.convert.__doc__; it is also free of it today |

## Ports

- P1 What convert_workbook prints: each total left out with the query that gives it, naming the renamed table; each mark; each refused formula, NULL in its place; a chart left alone.
- P2 Refused with nothing written: a rename with capitals or spaces, a rename to another final's name, a source with no Database, an .xls, a file that isn't a workbook, a missing file.
- P3 Two sources pointed at two Databases, the rows right.
- P4 A proposed source DESCRIBE can't find (fault 2).
- P5 A Copilot script's `-- Pivot filter:` mark (fault 3).
- P6 A final whose Hive holds a name to fill in: skipped beside others, refused alone.
- P7 How many tables "tables" makes, each layer and together.
- P8 Each kind of filter through each choice, the blank value, the Key, the location, two layers, with rename=.
- P9 "tables" changed to one table (fault 5).
- P10 promote() with an open workbook Decision (fault 6).
- P11 A source DESCRIBE says is partitioned: reads_all_partitions=True, marked CONVERSION.
- P12 The Workbook check as convert_workbook prints it: matches, totals, a difference that stops nothing, a filter answered, tables per value, never a SELECT to query.
- F1 Two scripts each with a Final query; SET and DROP after one.
- F2 A SELECT in the middle of a script refused, its line named.
- F3 A Final query named as a table the scripts read refused.
- F4 A Final query's KIND history, WRITE new_rows, Key every column, write() and compare.
- P13 A PivotTable with Show Values As (fault 1; found through fixture 08, which two old tests use).

## Possible faults

1. Every PivotTable with a Show Values As converts to nothing. Fixtures 08 and 10, and built pivots with % of Grand, Row and Column Total, running total, difference and rank, all stop convert_workbook: "sum_of(sum_of(job_runs.duration_mins)) has SUM(...) inside it", with "Usual fix: derived(...)", which a workbook's user can't act on, and the other finals of the workbook are lost with it. The same Hive through convert() stops too: SUM(SUM(x)) OVER (), which Hive runs. 8.x wrote every table, the logic cell of this one refusing alone when loaded. The Workbook check runs the same Hive and matches. It should keep such a query as an Unchecked statement with REVIEWED, as a Top filter's is.
2. With query= given, a source the warehouse has no table for (Table1, or a range named for its sheet) stops with the warehouse's raw DESCRIBE error. 8.x wrote the reference from the workbook's cells. 9 should do so, or refuse naming the Table and sources=.
3. convert() passes over `-- Pivot filter: slicer status` in a Copilot script: no Decision, nothing in the .py or .hql, only in .original.hql. Copilot files 20 and 24, kept as they are, say convert asks about it.
4. convert("x", file="runs.xlsx") or files=["runs.xlsx"], 8.x's own way to give a workbook, raises a bare UnicodeDecodeError. It should name convert_workbook.
5. After "tables", then "fold", the tables per value stay (pivot_blank, pivot_failed, pivot_success, pivot_test beside pivot). check()'s advice removes only the one whose line was edited.
6. promote() copies a table whose NAME, SOURCE_1 and PIVOT_FILTER_1 all wait on the user, and says nothing. 8.x refused it.
7. Small. A Final query's docstring says "converted from ops.fails", a table that doesn't exist, in place of its script's name.
8. Small, shared with 8.x. The Workbook check says "15 of 15 cells match the workbook; below, 10 differences" where whole rows don't match.
