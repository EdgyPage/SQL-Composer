# Audit: the convert tests against Toolbox 9

`...9::` names are in tests/. "ran on a throwaway 9 Project" means tried with onboarding.convert, project.table, check or compare. HELD tests were read.

Before deleting tests/test_compare_step.py, move its `warehouse` and `sending` helpers (and what they need): tests/test_compare_9.py and tests/test_onboarding_notebook_9.py import them.

## tests/test_batches.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_a_batch_needs_the_dev_database_filled_in` | PORT | 9 refuses, naming DEV in admin/databases.py (ran on a throwaway 9 Project: right); no 9 test does an unfilled DEV |
| `test_check_names_databases_py_once_a_conversion_is_started` | DROP | convert notebook's NAME cell, no Workflow notebooks (spec 2, B10) |
| `test_each_table_the_batch_creates_is_a_saved_table_in_dev` | HELD | test_convert_9::test_a_script_writes_both_tables_and_records_both_in_the_log_and_lineage |
| `test_a_table_reference_convert_adds_has_its_key_proposed` | DROP | ticket 10's add_table writes no proposed Key for a source, and 9 has no Decision for one |
| `test_a_statement_that_reads_a_created_table_reads_its_dev_copy` | HELD | test_convert_9::test_a_script_writes_both_tables... and test_several_files_share_the_existing_source_without_a_connection (FROM mart_dev.delays_reports) |
| `test_the_statements_are_in_the_order_of_what_reads_what` | HELD | test_convert_9::test_several_files_share_the_existing_source_without_a_connection gives the reader's file first; batch.md itself gone (13) |
| `test_each_statement_that_becomes_nothing_or_hive_is_listed` | DROP | batch.md (13). ANALYZE now stops convert with a reason; see possible faults |
| `test_a_create_gives_its_tables_columns_types_and_partitions` | HELD | test_convert_9::test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage |
| `test_a_create_as_select_takes_its_columns_from_its_query` | HELD | test_convert_9::test_the_preview_types_and_key_reach_the_file_after_a_join, test_a_script_writes_both_tables... |
| `test_a_source_whose_describe_fails_is_named_and_the_rest_written` | DROP | 9 is all or nothing: test_convert_9::test_a_refused_convert_takes_out_only_the_source_it_wrote (13, 40) |
| `test_a_convert_with_no_connection_refuses_at_once_and_writes_nothing` | PORT | 9 stops with warehouse.py's own message and changes only admin/log.csv (ran on a throwaway 9 Project: right); no 9 test does an unconnected warehouse.py |
| `test_two_tables_that_read_each_other_are_refused` | PORT | ran on a throwaway 9 Project: right, two scripts one each way; no 9 test |
| `test_two_tables_with_one_dev_name_are_refused_until_one_is_renamed` | PORT | 9 refuses and gives rename= (ran on a throwaway 9 Project: right); no 9 test |
| `test_one_query_alone_is_a_saved_table_named_for_the_batch` | HELD | test_convert_9::test_convert_writes_editable_logic_and_its_export_beside_it |
| `test_two_scripts_with_one_file_name_are_refused` | PORT | 9 refuses in words of its own (ran on a throwaway 9 Project: right); no 9 test |
| `test_a_query_alone_named_like_a_table_the_batch_reads_is_refused` | PORT | check_conversion_statements refuses (ran on a throwaway 9 Project: right); no 9 test |
| `test_a_query_alone_named_like_the_table_it_reads_is_refused` | PORT | as above, one case of it (ran on a throwaway 9 Project: right) |
| `test_a_comment_above_a_truncate_still_makes_its_insert_into_an_overwrite` | PORT | ran on a throwaway 9 Project: right. test_convert_9::test_truncate_and_repeated_inserts_make_one_write has no comment above TRUNCATE; add the comment to it |
| `test_msck_repair_becomes_nothing` | PORT | 9 passes MSCK over (ran on a throwaway 9 Project: right); no 9 test, and a script often ends with it |
| `test_a_statement_sqlglot_reads_as_a_command_still_gets_its_names_swapped` | DROP | LOAD DATA is refused by name (13: "Unsupported statements currently stop"); batch.md gone |
| `test_a_create_with_no_write_still_gets_its_table_reference` | HELD | test_convert_9::test_create_without_rows_exports_an_empty_external_table |
| `test_the_report_names_a_table_only_created_apart` | DROP | batch report and batch.md (13); 9 gives the table a file of its own |
| `test_a_table_read_before_the_batch_writes_it_is_read_as_it_was` | PORT | 9 reads the original (ran on a throwaway 9 Project: right); no 9 test |
| `test_a_rename_of_a_table_the_scripts_dont_write_is_refused` | HELD | test_convert_9::test_a_rename_refusal_names_the_script_table_without_a_batch |
| `test_a_batch_run_again_stops_on_a_file_you_changed_and_writes_nothing` | HELD | test_convert_9::test_a_conflict_on_the_last_table_stops_every_write_and_lists_each_answer |
| `test_a_batch_run_again_with_overwrite_keeps_each_file_it_writes_over` | HELD | test_convert_9::test_keep_leaves_one_file_and_overwrite_archives_the_other_byte_for_byte |
| `test_a_type_neither_its_query_nor_describe_tells_is_named_to_check` | HELD | test_convert_9::test_a_guessed_type_waits_for_an_answer_and_the_table_imports |
| `test_each_table_keeps_its_statement_its_scan_and_its_checklist` | HELD | test_convert_9::test_convert_keeps_the_original_and_drawing_without_a_batch; scan, checklist and in_dev.hql gone (13) |
| `test_run_tables_sends_a_tables_set_lines_before_its_write` | HELD | test_convert_9::test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage (write() sends SET, then INSERT) |
| `test_run_tables_sends_no_set_lines_for_a_table_whose_original_had_none` | PORT | 9 gives a table no other statement's SET (ran on a throwaway 9 Project: right); no 9 test has a script with a SET for one table alone |
| `test_a_dry_run_prints_a_tables_set_lines_before_its_write` | DROP | run_tables dry run (13); the .hql shows SET above INSERT, held by the same create_and_insert test |
| `test_no_conversion_the_user_never_made_shows` | DROP | admin_log.md, finish_conversion and new_table are 8.x's (B11) |
| `test_a_creates_stored_as_reaches_its_table_reference` | HELD | test_convert_9::test_create_and_insert_keep_partitions_and_settings_but_use_dev_storage |
| `test_check_names_the_batchs_next_step_and_answering_the_decisions_moves_it_on` | DROP | convert's steps and DECISIONS (spec 2, B13) |
| `test_a_write_that_cant_convert_is_still_made_and_the_batch_goes_on` | PORT | ran on a throwaway 9 Project: right for LATERAL VIEW beside another table (Unchecked, both made); test_convert_9::test_hive_convert_cannot_read_stays_an_unchecked_statement... has only a query alone, where 9 differs from a script. See faults |
| `test_a_reference_you_changed_kept_leaves_your_references_alone` | HELD | test_convert_9::test_keeping_edited_python_exports_the_logic_as_kept |
| `test_a_batch_run_again_keeps_each_box_you_ticked` | DROP | checklists (13) |
| `test_a_table_the_batch_only_creates_asks_its_decisions_too` | DROP | location is worked out from databases.py; a CREATE alone has no open Decision |
| `test_a_checklist_deleted_changes_no_decision` | DROP | checklists (13) |
| `test_batch_md_lists_each_tables_marks` | DROP | batch.md (13) |
| `test_a_key_written_takes_out_the_many_matches_it_makes_needless` | DROP | write_decisions edited the logic; in 9 an action rewrites Decision lines only (B1) and key= is the user's to edit |
| `test_a_many_matches_whose_warning_still_fires_stays` | DROP | as above |
| `test_a_join_on_a_table_with_no_key_keeps_its_many_matches` | DROP | as above |
| `test_a_many_matches_with_no_mark_is_yours_and_stays` | DROP | as above |
| `test_every_other_opt_out_and_mark_stays` | PORT | the removal is dropped (B1), but that convert marks each opt-out it adds with # CONVERSION: is still true (ran on a throwaway 9 Project: right) and no 9 test holds it |
| `test_a_multi_insert_gives_a_saved_table_per_target` | HELD | test_compare_9::test_each_insert_keeps_just_its_own_original_with_the_shared_from |
| `test_several_writes_to_one_table_stack_in_script_order` | HELD | test_convert_9::test_truncate_and_repeated_inserts_make_one_write_and_keep_the_originals |
| `test_a_later_overwrite_replaces_the_writes_before_it` | PORT | ran on a throwaway 9 Project: right; no 9 test |
| `test_a_table_that_reads_itself_is_seeded_from_its_original_first` | DROP | the Seed goes (B5). Its write reading its Dev copy is in the PORT for the incremental INSERT |
| `test_pieces_with_ctes_of_one_name_stack_each_reading_its_own` | PORT | ran on a throwaway 9 Project: right: x and x_2; no 9 test |
| `test_an_incremental_insert_kept_as_hive_is_seeded_then_written` | PORT | the Seed goes (B5); the INSERT INTO kept as Hive reading its own Dev copy is right (ran on a throwaway 9 Project: right) and untested |
| `test_a_later_overwrite_replaces_only_its_own_partitions_writes` | PORT | ran on a throwaway 9 Project: right; no 9 test |
| `test_several_scripts_each_one_query_alone_make_a_saved_table_each` | PORT | ran on a throwaway 9 Project: right: sales and failed each named for its file; test_convert_9::test_several_files... has a CREATE and one query |
| `test_a_grouped_tables_key_is_proposed_from_its_query` | PORT | ran on a throwaway 9 Project: right: key=["job_id", "dt"]. test_convert_9::test_the_preview_types_and_key... has no Partition; one row of the Key table below |
| `test_the_key_proposed_for_each_case` | PORT | 7 of 8 cases right; rollup is refused whole, see faults. No comment names a second Key in 9 |
| `test_a_query_with_no_key_leaves_the_key_to_decide` | DROP | 9 asks no Key Decision: B1's Decision lines are KIND, WRITE and what waits |
| `test_the_decisions_cell_changes_a_proposed_key` | DROP | write_decisions (B1) |
| `test_a_scratch_table_dropped_after_its_read_is_folded` | PORT | ran on a throwaway 9 Project: right; test_convert_9::test_the_original_final_query_can_run_after... checks .original.hql alone, not that no table file is made |
| `test_a_temporary_staging_table_is_folded` | PORT | ran on a throwaway 9 Project: right; as above |
| `test_a_staging_table_neither_temporary_nor_dropped_is_kept` | PORT | ran on a throwaway 9 Project: right: kept as its own file; no 9 test |
| `test_staging_keeps_or_folds_what_it_names` | PORT | ran on a throwaway 9 Project: right; no 9 test passes staging= |
| `test_staging_naming_no_staging_table_is_refused` | PORT | ran on a throwaway 9 Project: right: names the ones there are; no 9 test |
| `test_staging_given_as_a_list_is_refused` | PORT | 9 raises AttributeError: a fault |
| `test_a_staging_tables_own_ctes_come_before_it_in_the_table_that_reads_it` | PORT | ran on a throwaway 9 Project: right; no 9 test |
| `test_a_staging_table_read_by_another_folds_into_both` | PORT | ran on a throwaway 9 Project: right; no 9 test |
| `test_a_read_before_the_create_in_its_script_reads_the_table_as_it_was` | DROP | its source isn't in the warehouse, so 9 stops the whole script; the reading rule is the read-before-written PORT |
| `test_a_number_compared_with_text_converts_is_written_and_compares` | KEEP | both cases build with the value as given (ran on a throwaway 9 Project: right); the engine half is held by test_numbers_beside_strings. Setup only: onboarding.convert |
| `test_a_case_of_a_number_and_text_converts_as_a_string_column` | KEEP | types string, string (ran on a throwaway 9 Project: right); engine half in test_hive_3_conversions. Setup only |
| `test_a_coalesce_and_text_added_up_convert_with_the_types_hive_gives` | KEEP | string, double x4 (ran on a throwaway 9 Project: right); setup only |
| `test_an_int_stacked_on_a_bigint_converts_as_a_bigint` | KEEP | bigint (ran on a throwaway 9 Project: right); setup only |
| `test_text_in_arithmetic_converts_as_hive_reads_it` | KEEP | double, double, rows right (ran on a throwaway 9 Project: right); setup only |
| `test_a_number_naming_a_string_partition_converts_and_is_written` | KEEP | PARTITION(dt = 20260911) (ran on a throwaway 9 Project: right); engine half in test_hive_3_conversions::test_a_number_names_a_partition_of_a_string_partition_column |
| `test_an_int_equal_to_spaced_text_stops_its_conversion_as_it_matches_no_row` | HELD | the refusal by test_hive_3_conversions::test_an_equals_of_a_whole_number_column_and_spaced_text_is_refused; what convert does then is a fault below |
| `test_a_compare_hive_3_refuses_as_unsafe_stops_its_conversion_with_hives_reason` | HELD | the refusal by test_hive_3_conversions::test_a_comparison_hive_3_refuses_as_unsafe_is_refused_with_its_reason; what convert does then is a fault below |

## tests/test_conversions.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_start_makes_the_convert_workflows_notebook` | DROP | convert.ipynb (spec 2); admin/onboarding.ipynb is held by test_onboarding_notebook_9 |
| `test_a_scan_says_what_a_conversion_would_make_and_changes_nothing` | DROP | project.scan_hive isn't in 9 (spec; 13 has no scan) |
| `test_a_scan_reads_a_file` | DROP | scan_hive |
| `test_the_hive_is_given_once` | PORT | onboarding.convert refuses none and both (ran on a throwaway 9 Project: right); no 9 test |
| `test_hive_a_conversion_cant_take_is_refused_saying_what_to_do` | DROP | scan_hive; test_converting::test_what_a_conversion_cant_take_is_refused_saying_what_to_do holds the reader's refusal |
| `test_hive_sqlglot_cant_read_is_refused_naming_its_line_and_an_excel_function` | DROP | 14: a query alone it can't read is an Unchecked statement to review, held by test_convert_9::test_hive_convert_cannot_read_stays_an_unchecked_statement_waiting_for_review |
| `test_other_hive_sqlglot_cant_read_is_refused_without_the_excel_advice` | DROP | as above |
| `test_convert_makes_one_query_a_saved_table_in_dev` | HELD | test_convert_9::test_convert_writes_editable_logic_and_its_export_beside_it, test_convert_keeps_the_original_and_drawing_without_a_batch |
| `test_the_conversion_gives_the_same_query_as_the_original` | HELD | test_convert_9::test_convert_writes_editable_logic_and_its_export_beside_it (compare_hive); the CTE and join shapes are in the KEEP below |
| `test_the_opt_outs_the_original_took_are_added_and_marked` | PORT | marked in the .py (ran on a throwaway 9 Project: right); no 9 test. 9 prints none, and check() says nothing to do |
| `test_a_checklist_note_says_what_the_toolbox_refused_beside_its_opt_out` | DROP | checklists (13) |
| `test_batch_md_and_the_checklist_say_each_note_once` | DROP | batch.md, checklists (13) |
| `test_check_gives_the_next_step_before_the_conversion_notes` | DROP | Workflow steps (spec 2) |
| `test_convert_reads_a_file_where_it_is` | HELD | test_convert_9::test_a_script_writes_both_tables... (file=) |
| `test_a_name_that_isnt_plain_is_refused` | PORT | team-runs, mart.team, class, "" and 5 refused before writing (ran on a throwaway 9 Project: right); "Team" is now taken in small letters (40). Held for add_table alone |
| `test_a_table_with_no_reference_needs_your_query` | HELD | test_convert_9::test_a_missing_source_needs_query_and_leaves_the_project_unchanged |
| `test_its_table_reference_has_the_types_the_query_knows` | HELD | test_convert_9::test_the_preview_types_and_key_reach_the_file_after_a_join; CASE of text: test_calculation_types, kept |
| `test_its_write_inserts_the_converted_rows` | HELD | test_convert_9::test_convert_writes_editable_logic... (INSERT OVERWRITE TABLE mart_dev.slow) |
| `test_a_partition_the_original_wrote_is_carried_over` | HELD | test_convert_9::test_create_and_insert_keep_partitions..., test_one_tag_in_a_setting_partition_and_where_changes_with_the_day. An INSERT with no CREATE asks dt's type |
| `test_a_static_partitions_row_compare_reads_every_partition` | DROP | the notebook's compare hint; onboarding.compare picks the Partition itself (test_compare_9::test_workbook_insert_compares_the_selected_team_with_its_query) |
| `test_a_conversion_removed_is_archived_with_its_tables` | HELD | test_convert_9::test_remove_archives_the_original_and_drawing_with_the_table; no batch to remove |
| `test_each_shape_converts_to_the_same_query` | KEEP | 19 of 20 the same query through onboarding.convert; grouping_sets is refused, see faults. Setup only: onboarding.convert and project.table(...).logic.preview() |
| `test_a_cte_of_rows_typed_in_keeps_its_key` | KEEP | ran on a throwaway 9 Project: right: key=["team"]. Setup only |
| `test_a_cte_of_rows_typed_in_has_the_key_its_rows_show` | KEEP | all 4 right. Setup only |
| `test_a_subquery_of_rows_typed_in_converts_as_a_cte_of_them_does` | KEEP | both right, rows the same. Setup only |
| `test_a_column_of_rows_typed_in_whose_values_differ_in_type_is_left_untyped` | KEEP | ran on a throwaway 9 Project: right: "n": None and a type Decision. Setup only |
| `test_hive_pasted_any_way_is_kept_from_its_first_line_to_its_last` | KEEP | test hive_given's text through <name>.original.hql in place of batch.md and scripts/hive.hql |
| `test_a_count_written_as_a_sum_gives_the_originals_rows` | KEEP | ran on a throwaway 9 Project: right. Setup only; the scan line dropped |
| `test_each_shape_written_another_way_builds_and_says_how` | KEEP | 7 of 9 build; with_rollup and cube are refused, see faults. What it "says" was scan.md's: 9 says nothing of any of them, see faults. test_converting holds the findings' words |
| `test_each_mapping_is_toolbox_code_giving_the_originals_rows` | KEEP | all 28 give the original's rows with no unchecked_ (ran on a throwaway 9 Project: right). Setup only: the strongest test of the reader here, held nowhere else |

## tests/test_compare_step.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_a_table_is_compared_on_the_latest_partition_both_hold` | HELD | test_compare_9::test_compare_reads_the_latest_partition_both_tables_hold |
| `test_once_every_table_passes_the_batch_is_finished_and_check_says_it_is_done` | DROP | finished/ (13) |
| `test_rows_that_differ_fail_and_are_named_and_the_batch_finishes_all_the_same` | HELD | test_compare_9::test_table_compares_warehouse_rows_and_shows_the_missing_run; finished/ gone |
| `test_the_latest_partition_and_each_listed_are_compared_a_section_each` | DROP | partitions= (28's note from 16 retires it) |
| `test_no_partitions_listed_compares_the_latest_alone` | DROP | partitions= |
| `test_a_listed_partition_that_is_the_latest_is_compared_once` | DROP | partitions= |
| `test_partition_is_refused_naming_partitions` | DROP | 8.4's partition= |
| `test_a_finished_batch_compares_again_saying_so` | DROP | finished/ |
| `test_a_partition_not_as_show_partitions_lists_it_is_refused` | DROP | partitions= |
| `test_the_compare_names_partitions_to_compare_another` | DROP | PARTITIONS in the convert notebook |
| `test_a_compare_of_another_partition_keeps_the_first_result_beside_it` | HELD | test_compare_9::test_partition_results_last_until_replaced_or_the_table_is_written |
| `test_a_compare_of_the_same_partition_replaces_its_result` | HELD | the same test (one heading, no Failed left) |
| `test_a_partition_that_failed_fails_the_table_beside_one_that_passed` | HELD | the same test (the failed one first, the passed one kept) |
| `test_a_compare_md_from_before_8_2_is_read_then_written_over` | DROP | 8.1's compare.md; to_9 archives conversion/ |
| `test_a_result_from_before_the_table_was_written_again_is_dropped` | HELD | test_compare_9::test_partition_results_last_until_replaced_or_the_table_is_written (its last write) |
| `test_no_partition_in_common_fails_naming_the_latest_of_each` | HELD | test_compare_9::test_no_partition_in_common_names_the_last_of_each_table |
| `test_a_table_with_no_partitions_is_compared_whole` | HELD | test_compare_9::test_query_uses_original_tag_names_and_both_kinds_of_quotes (Every row) |
| `test_tables_names_which_are_compared` | DROP | compare takes one table (16) |
| `test_a_table_the_batch_didnt_make_is_refused` | DROP | tables= |
| `test_a_batch_cant_be_named_finished` | DROP | finished/ |
| `test_the_workflows_compare_step_calls_compare_batch` | DROP | Workflow steps (spec 2) |
| `test_the_compare_step_says_it_checks_the_latest_partition_and_how_to_check_another` | DROP | Workflow steps |
| `test_the_write_steps_seed_says_why_a_table_has_none_and_sends_nothing` | DROP | the Seed (B5) |
| `test_a_batch_that_wrote_no_table_is_never_finished` | DROP | batches (13) |
| `test_a_finished_batchs_name_stops_on_its_finished_folder` | DROP | finished/ |
| `test_a_partition_naming_no_partition_column_is_refused` | DROP | partitions= |
| `test_a_write_after_a_passing_compare_makes_it_stale` | HELD | test_compare_9::test_partition_results_last_until_replaced_or_the_table_is_written |
| `test_what_stops_a_compare_is_its_result_whole` | HELD | test_compare_9::test_warehouse_failure_is_kept_in_full_in_the_report |
| `test_a_partition_you_give_that_neither_holds_fails_and_still_finishes_the_batch` | HELD | test_compare_9::test_missing_workbook_partition_explains_how_to_choose_a_team; partitions= gone |
| `test_a_finished_batch_is_archived_by_remove_conversion_which_frees_its_name` | DROP | finished/, remove_conversion |
| `test_compare_md_says_what_the_statement_is` | HELD | test_compare_9::test_table_compares_warehouse_rows... reads the heading; "' rows" in test_the_compare_pairs_an_unnamed_column_with_its_answer |
| `test_a_key_the_rows_break_fails_the_compare_naming_the_rows` | PORT | ran on a throwaway 9 Project: right: Failed, "but its Key (run_id) repeats", with the rows; no 9 test |
| `test_a_key_the_rows_keep_passes` | PORT | ran on a throwaway 9 Project: right: "the key (run_id) holds"; no 9 test |
| `test_a_query_alones_tags_and_hivevar_are_filled_and_its_run_value_is_as_written` | HELD | test_compare_9::test_query_uses_original_tag_names..., test_a_run_value_fills_the_original_from_its_decision_line, test_a_tag_in_a_setting_used_by_the_query_waits_for_its_decision; the value recorded at the write is gone (13: no run_values.json) |
| `test_a_bare_tags_hivevar_and_a_quoted_tags_run_value_are_filled` | PORT | hivevar(...) as a tag's answer, text and function defaults, bare and quoted: ran on a throwaway 9 Project: right; no 9 compare test |
| `test_a_tag_no_answer_fills_skips_the_compare_saying_why` | HELD | test_compare_9::test_unanswered_tag_names_what_to_answer_and_sends_nothing |
| `test_a_hivevar_no_set_line_gives_skips_the_compare` | HELD | test_compare_9::test_a_missing_value_names_the_table_file_and_how_to_retry[hivevar] |
| `test_a_run_value_with_no_value_recorded_skips_the_compare` | DROP | run_values.json (13, B4) |
| `test_a_date_an_earlier_write_recorded_is_kept_by_a_write_that_doesnt_give_it` | DROP | run_values.json |
| `test_a_record_that_cant_be_written_warns_and_the_run_goes_on` | DROP | run_values.json; unchecked.record_run_values and RunValueWarning go with it |
| `test_a_failed_compare_of_a_table_whose_tags_were_answered_says_why_it_may_differ` | HELD | test_compare_9::test_table_compares_warehouse_rows_and_shows_the_missing_run (Warning names MINIMUM) |
| `test_a_dry_run_of_the_compare_step_shows_the_query_alone_as_it_would_be_sent` | DROP | run_workflow's dry run |

## tests/test_hivevars.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_a_bare_tags_hivevar_stands_quoted_as_its_default_stood` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_quoted_tags_hivevar_stands_inside_the_originals_quotes` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_bare_tag_in_text_kept_whole_stands_quoted_as_its_default_stood` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_name_hive_cant_read_is_refused` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_default_neither_text_nor_a_function_is_refused` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_bare_default_is_held_to_what_a_text_answer_is` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_value_a_set_line_cant_hold_is_refused` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_show_hive_prints_each_set_line_above_the_statement` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_show_hive_says_a_read_has_its_values_written_in_place` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_each_statement_sends_the_values_tag_text_worked_out_for_it` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_run_execute_sends_each_set_line_first` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_run_execute_sends_an_unchecked_statements_hivevar_first` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_statement_with_no_hivevar_is_sent_alone` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_run_query_writes_each_value_in_its_place` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_compare_with_original_writes_each_value_in_its_place` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_function_default_that_fails_is_never_sent` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_hivevar_is_drawn_as_a_value_with_its_name_its_default_and_its_set_line` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports (lineage.graph) |
| `test_a_hivevars_run_value_default_draws_what_it_read` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_statements_section_lists_its_hivevars_set_line_as_sent_before_it` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_the_export_holds_no_set_line_but_a_hivevars_file_beside_it` | KEEP | export_hive on its own; engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_value_the_shell_would_split_is_quoted` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_with_no_hivevar_the_file_from_before_is_deleted` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |
| `test_a_table_notebooks_hivevars_are_passed_with_its_write_steps_only` | HELD | test_scheduled_runs_9::test_export_writes_the_hivevar_default_beside_the_hive_for_the_write_steps |
| `test_the_build_prints_and_the_run_sends_each_set_line` | HELD | sends: test_scheduled_runs_9::test_a_scheduled_write_sends_the_hivevar_default_or_the_value_given_by_name; the printed SET line is show_hive's, kept above |
| `test_hivevars_gives_one_another_value_by_its_name` | HELD | the same test (a value given by name); datetime.date itself in the PORT below |
| `test_a_parameter_left_empty_sends_the_default` | HELD | the same test, "" case; None ran right |
| `test_a_parameters_date_text_is_read_as_that_date` | HELD | the same test, "2026-09-23" case, quoted as the default stood |
| `test_a_hivevars_value_that_cant_stand_there_is_refused_naming_hivevars` | PORT | ran on a throwaway 9 Project: right: the day fails, naming hivevars= and PERIOD_END, in run_log.csv; no 9 test |
| `test_a_hivevars_name_no_statement_uses_is_refused_naming_those_it_does` | PORT | ran on a throwaway 9 Project: right: the day fails, naming the Hivevars there are; no 9 test |
| `test_the_runs_export_writes_its_hivevars_beside_its_hive` | DROP | export_run_hive isn't in project_9.Project; a built run prints its Hive. project_lineage.py's docstring still names it (28's H10) |
| `test_one_name_given_two_values_is_refused_before_any_file_is_written` | PORT | the call is gone, but 9 has the wrong value silently within one Statement: see faults |
| `test_a_tag_answered_hivevar_is_written_into_its_reference` | PORT | sent, exported and drawn right (ran on a throwaway 9 Project: right); test_convert_9::test_convert_writes_the_hivevars_that_export_would never sends it |
| `test_a_quoted_tag_answered_hivevar_with_a_run_value_imports_both` | PORT | ran on a throwaway 9 Project: right: default=period_end defined in the .py; no 9 test |
| `test_answered_again_with_text_drops_the_hivevar_import` | DROP | write_decisions' import upkeep; the user edits the .py (14) |
| `test_a_hivevar_whose_default_cant_stand_there_is_left_unwritten` | PORT | a fault: sent as '' 2026-09-24 '' doubled quotes, nothing refused |
| `test_the_convert_notebooks_decisions_cell_is_read_with_its_hivevar` | DROP | DECISIONS cell (spec 2) |
| `test_hivevar_is_written_back_as_python` | KEEP | engine test, needs no Project: runs as it is once `project` leaves the imports |

## tests/test_script_tags.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_a_statement_with_a_tag_reads_as_the_table_it_writes` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_staging_tables_tag_reads_too` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_tag_where_no_value_goes_is_refused_naming_its_line` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_text_that_starts_as_a_tag_but_isnt_one_is_refused` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_tag_in_a_comment_is_passed_over` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_bare_tags_place_is_script_tag_of_its_tags_entry` | KEEP | tests converting/script_tags alone; needs no Project; reads ConvertedQuery.logic()'s own TAGS block: if 28 leaves table_file=True the only form, take the TAGS line out |
| `test_a_quoted_tags_place_is_its_tags_entry_as_a_string` | KEEP | tests converting/script_tags alone; needs no Project; TAGS line as above |
| `test_a_tag_inside_a_longer_string_is_read_into_it` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_tag_compared_first_is_compared_as_its_column_is` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_tags_name_keeps_its_case` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_each_tag_is_a_finding_at_its_line` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_one_name_bare_and_inside_quotes_in_one_table_is_refused` | HELD | test_convert_9::test_a_tag_used_both_bare_and_quoted_is_still_refused; harmless to keep |
| `test_a_quoted_tag_in_a_piece_kept_as_hive_reads_its_tags_entry_into_the_text` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_bare_tag_in_an_in_list_binds_its_column_as_a_value_there_would` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_bare_tag_among_values_converts_as_a_value_there_would` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_text_like_a_tag_in_a_comment_or_a_less_than_is_no_tag` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_bare_tag_in_a_piece_kept_as_hive_is_its_placeholder` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_bare_tag_in_partition_names_the_partition_through_script_tag` | HELD | test_convert_9::test_one_tag_in_a_setting_partition_and_where_changes_with_the_day; it reads saved_table_logic's references form, which 28 drops |
| `test_a_tag_only_in_partition_is_a_tag_of_its_table` | KEEP | tests converting/script_tags alone; needs no Project; TAGS line as above. test_convert_9:: PARTITION_TAG holds its waiting line |
| `test_the_saved_tables_logic_imports_tags_from_its_table_reference` | DROP | from references....import TAGS is 8.x's layout (B1) |
| `test_a_batch_with_tags_makes_each_table_reading_tags_from_its_reference` | HELD | test_convert_9::test_a_tag_and_unnamed_column_in_a_cte_reach_the_outer_query, test_each_script_tag_waits_in_the_file_until_answered; the folded table is in the PORT below |
| `test_a_multi_insert_keeps_the_script_and_its_tags_line` | HELD | test_compare_9::test_each_insert_keeps_just_its_own_original_with_the_shared_from |
| `test_a_staging_tables_tag_is_a_tag_of_each_table_it_is_folded_into` | PORT | ran on a throwaway 9 Project: right: a line in each file; no 9 test |
| `test_new_tables_query_with_a_tag_reads_it_too` | DROP | new_table(queries=) isn't in 9 (10: add_table) |
| `test_a_tag_where_no_value_goes_stops_the_batch_naming_its_line` | PORT | ran on a throwaway 9 Project: right: refused with its script and line, nothing written; one case through onboarding.convert |
| `test_hive_written_from_the_tree_keeps_each_tag_as_written` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_compare_hive_reads_a_bare_tag_in_the_original` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_script_tag_writes_an_answer_as_given` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_script_tag_holds_a_partition_column_to_a_value` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_script_tag_refuses_what_isnt_one_value_a_program_puts_there` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_script_tag_refuses_a_date_with_no_quotes_of_its_own` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_script_tag_writes_a_value_as_to_hive_writes_it` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_script_tag_refuses_what_isnt_text` | KEEP | tests converting/script_tags alone; needs no Project |
| `test_a_hive_variable_no_set_line_sets_is_named_when_written` | PORT | a fault: 9 says nothing and sends it unfilled |
| `test_step_3_leaves_a_bare_tags_answer_an_operator_joins_unwritten` | PORT | ran on a throwaway 9 Project: right: check() names it and write() sends nothing. Its fix still says "the convert notebook's decisions cell" |
| `test_a_tag_answered_is_what_the_logic_writes_where_the_tag_stood` | HELD | test_convert_9::test_a_write_is_sent_once_its_tag_is_answered_after_the_refusal |
| `test_a_hive_variable_a_set_line_sets_is_named_as_sent_first` | PORT | ran on a throwaway 9 Project: right: the script's SET hivevar line is sent before the INSERT; no 9 test |
| `test_convert_and_check_print_the_decisions_to_paste` | DROP | DECISIONS to paste (spec 2); waiting lines held by test_convert_9::test_each_script_tag_waits_in_the_file_until_answered |

## tests/test_conversion_chart.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_each_query_of_the_chart_converts_to_the_same_hive` | KEEP | all 5 right through onboarding.convert. Setup only: 9's example_projects/intermediate or a started Project, compare_hive(...).ok in place of scan.md |
| `test_each_query_of_the_chart_converts_to_the_same_rows` | KEEP | all 5 pass on a Partition with rows. Setup only; one test with the line above |
| `test_the_window_and_the_query_in_brackets_convert_as_you_would_write_them` | KEEP | the three lines are in latest_event.py. Setup only |
| `test_what_a_conversion_cant_take_is_refused_saying_what_to_do` | HELD | test_converting::test_what_a_conversion_cant_take_is_refused_saying_what_to_do; scan_hive gone |

## tests/test_convert_stops_before_it_overwrites.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_run_again_over_changed_files_it_writes_nothing_and_lists_every_conflict` | HELD | test_convert_9::test_a_conflict_on_the_last_table_stops_every_write_and_lists_each_answer |
| `test_check_names_a_batch_stopped_on_conflicts_with_the_line_to_answer_them` | DROP | stopped.json (13: no batches) |
| `test_answered_it_archives_each_overwritten_file_and_leaves_each_kept_one` | HELD | test_convert_9::test_keep_leaves_one_file_and_overwrite_archives_the_other_byte_for_byte |
| `test_it_stops_again_only_on_a_conflict_the_answers_dont_name` | PORT | 9 stops again, and repeats the answers given beside the open one (ran on a throwaway 9 Project: right); no 9 test answers some only |
| `test_all_files_answers_every_conflict_at_once` | DROP | 13 keeps 8.12's per-file OVERWRITE alone; {"all_files": ...} is refused as a file it doesn't write |
| `test_the_same_hive_again_is_no_conflict` | DROP | 9 asks for every file that exists (13; test_convert_9::test_keeping_every_file_still_names_the_decisions_to_answer). A possible fault, below |
| `test_an_answer_naming_a_file_convert_doesnt_write_is_refused` | HELD | test_add_table_9::test_an_overwrite_answer_for_another_file_cannot_replace_a_source, the one files_to_write |
| `test_an_answer_but_overwrite_or_keep_is_refused` | PORT | "replace" and a list both refused, nothing written (ran on a throwaway 9 Project: right); no 9 test |
| `test_overwrite_true_is_refused_and_writes_nothing` | PORT | refused (ran on a throwaway 9 Project: right); a third case of the same test |
| `test_a_finished_batchs_name_is_a_conflict_on_its_finished_folder` | DROP | finished/ (13) |
| `test_a_stop_after_the_finished_folder_was_answered_puts_it_back` | DROP | finished/ |
| `test_a_finished_folder_kept_is_refused` | DROP | finished/ |
| `test_the_convert_notebooks_names_cell_holds_overwrite_and_step_1_passes_it` | DROP | convert.ipynb; test_onboarding_notebook_9::test_the_hive_cell_takes_one_overwrite_answer_per_file holds 9's cell |
| `test_step_1_passes_overwrite_from_the_names_cell` | DROP | Workflow steps |

## tests/test_unnamed_columns_are_decisions.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_the_users_six_staging_tables_stop_on_their_columns_and_convert_once_answered` | PORT | ran on a throwaway 9 Project: right: ten names proposed, the last five the CREATE's own, no _cN left; test_convert_9:: has one CTE at most. The user's own case |
| `test_each_unnamed_column_is_proposed_a_name_from_its_function_and_column` | HELD | test_convert_9::test_an_unnamed_column_uses_its_proposal_then_the_answer_in_both_table_and_query |
| `test_an_unnamed_column_is_an_open_decision_check_names` | HELD | the same test (_waiting_decision reads convert's print and check()) |
| `test_a_proposal_is_unique_in_its_table` | PORT | ran on a throwaway 9 Project: right: sum_duration_mins_2; no 9 test |
| `test_a_table_whose_columns_are_all_named_has_no_columns_decision` | HELD | test_convert_9::test_each_script_tag_waits... leaves no Decision line on named columns |
| `test_an_answered_name_is_written_in_its_statement_and_table_reference` | HELD | test_convert_9::test_an_unnamed_column_uses_its_proposal_then_the_answer_in_both_table_and_query |
| `test_an_answered_name_that_another_column_has_is_refused` | PORT | ran on a throwaway 9 Project: right: check() says write() doesn't build, SELECT has more than one job_id; only once no Decision line waits. No 9 test |
| `test_an_answer_naming_a_column_that_isnt_unnamed_is_refused` | HELD | test_project_9::test_a_decision_the_file_has_no_line_for_is_refused_and_the_file_kept (tried: COLUMN_7_NAME refused) |
| `test_a_renamed_columns_compare_pairs_it_with_the_originals_and_names_both` | HELD | test_compare_9::test_the_compare_pairs_an_unnamed_column_with_its_answer |
| `test_an_answered_name_is_written_into_each_table_of_its_batch_reading_it` | HELD | test_convert_9::test_readers_use_the_source_tables_proposal_then_its_answer |

## tests/test_newest_version_convert.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_the_new_rows_alone_are_its_query_and_its_write_keeps_the_newest` | PORT | ran on a throwaway 9 Project: right, INTO and OVERWRITE; no 9 test converts one (test_newest_version_write tests the write itself) |
| `test_staging_kept_by_choice_is_read_by_the_newest_version_write` | PORT | ran on a throwaway 9 Project: right; no 9 test |
| `test_nothing_is_proposed_where_no_key_keeps_its_newest_of_new_and_held_rows` | PORT | 2 of 4 right; a_join_on_the_key_alone and lowest_kept are refused on a false type clash: a fault |
| `test_a_create_of_main_at_the_top_pairs_nothing_once_the_view_is_folded` | PORT | ran on a throwaway 9 Project: right; no 9 test |

## tests/test_calculation_types.py: port-some

| Test | Verdict | Where held, or why |
|---|---|---|
| `test_each_calculation_gets_the_type_hive_gives_it` | KEEP | all 12 types right through onboarding.convert. Setup only: read project.table("mart_dev.calculated")'s columns |
| `test_a_calculation_whose_type_nothing_tells_stays_a_decision` | KEEP | ran on a throwaway 9 Project: right: COLUMN_13_TYPE waits. Setup only |
| `test_each_type_rule_holds` | KEEP | engine test; imports nothing old but `project` |
| `test_values_that_share_no_type_leave_it_untold` | KEEP | engine test |

## Possible faults

1. **A table's CREATE above the load of the table it reads stops convert.** `CREATE TABLE mart.fails (...); CREATE TABLE mart.failed AS SELECT ...; INSERT OVERWRITE TABLE mart.fails SELECT ... FROM mart.failed`. With no mart.failed in the warehouse, convert DESCRIBEs mart.failed and stops. With it there, it stops with "needs a Table reference for mart_dev.failed_mart. Add a missing source with add_table(...)", advice that can't work. With that CREATE moved to just before its INSERT it converts. Files are saved in the order of `converting.tables_in_order`, each table's first CREATE or write, and `_give_each_create_its_reads` doesn't move a CREATE past a write later in the same script. It should save failed_mart first and make both tables. (8.13 skips the table too.)
2. **A History table that stacks its own rows in a sub-query, with no CREATE in the script, is refused on a false type clash.** `INSERT OVERWRITE TABLE mart.seen SELECT u.job_id, COUNT(*) AS n FROM (SELECT r.job_id FROM ops.job_runs r WHERE ... UNION ALL SELECT s.job_id FROM mart.seen s) u GROUP BY u.job_id` gives "UNION_ALL(...): job_id is bigint in its 1st Statement and string in its 2nd". The first draft of the file gives each untold type "string", and the Derived table is built from it at import. 8.13 converts it. It should convert, its types worked out or read by DESCRIBE.
3. **WITH ROLLUP, CUBE and GROUPING SETS stop the whole conversion.** The refusal is the write Guard's, about an INSERT_OVERWRITE the user never wrote, names no script or line, and nothing in the script is saved. 8.13 makes the table's file and the script's others. The same for a comparison Hive 3 refuses (`r.job_id = r.status`): the refusal names no script, line or table, and a good table beside it isn't made. At the least it should name the table and its line.
4. **What a conversion changes is no longer said.** 9 drops `ConvertedQuery.findings`. `SUM(CASE WHEN r.status = 'FAILED' THEN 1 END)` becomes count_rows, which gives 0 where the original gave NULL; convert prints nothing, the .py has no mark, and check() says "Nothing to do". Also silent: DISTRIBUTE BY and SORT BY dropped, SORT_ARRAY's argument, and each `# CONVERSION:` opt-out added. The 0 for NULL, at least, should be said.
5. **A `${hivevar:NAME}` that no SET line fills is never named.** In the script, or as a Script tag's answer, convert and check() say nothing, and write() sends `WHERE r.dt = '${hivevar:run_date}'` in an INSERT OVERWRITE. Hive leaves it unfilled, so it can match no row and empty the table. 8.13 named it.
6. **A quoted Script tag answered with quotes of its own is sent.** For `'<PARM="DAY"/>'`, DAY = "'2026-09-24'" writes `dt = '\'2026-09-24\''`, which matches no row; check() says nothing to do. With hivevar("DAY", default="'2026-09-24'") it sends SET hivevar:DAY='2026-09-24' inside quotes. 8.13 refused both: "stands inside quotes already, so its answer has none".
7. **One Hivevar name with two values in one Statement sends the last for both.** A = hivevar("D", default="'2026-09-23'") and B = hivevar("D", default="'2026-09-24'") in one WHERE send one SET, D=2026-09-24; export writes the same. It should be refused, as 8.13's run export refuses it between Statements.
8. **staging= given a list raises AttributeError**, `'list' object has no attribute 'items'`: `convert` reads `.items()` before `_staging_choices` can refuse it. rename= given a list does the same.
9. **A script's unreadable statement gets the wrong reason.** `CREATE TABLE a AS SELECT IF(AND(...), 1, 0) ...` in a script of two says "This statement has no table to write. sqlglot can't read it", and to write it as a SELECT; it names a table and is one. ANALYZE TABLE at a script's end stops convert too (13 settled that unsupported statements stop), though MSCK REPAIR is passed over.
10. **The same Hive converted again asks OVERWRITE for every file**, and "overwrite" archives identical copies. 8.12's rule was that an unchanged file is no conflict. A judgement for the maintainer, as 13 says only "with 8.12's per-file OVERWRITE".
11. **Wording.** script_tag's refusal still says "Give TAGS, or the convert notebook's decisions cell" (28's O8).
