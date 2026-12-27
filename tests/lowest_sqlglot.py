"""The tests the lowest sqlglots the Toolbox supports can't run, and why.

The nightly runs the whole suite at the bottom of the supported range, engine.py's `_LOWEST`.
A test here is skipped, with its reason, only where the sqlglot of the run can't do what the
test needs. Where that can be asked of sqlglot itself, it is asked, never read off its version
number. conftest.py marks them.
"""

from __future__ import annotations

import importlib.metadata
from collections.abc import Callable
from types import ModuleType

# One FROM with several INSERTs, which sqlglot reads from 30.22.0 on. Below it the Toolbox
# refuses such a script, or says it couldn't check it, so none of these can hold there.
SEVERAL_INSERTS = "FROM a INSERT OVERWRITE TABLE b SELECT a.x INSERT INTO TABLE c SELECT a.y"
NEEDS_SEVERAL_INSERTS = (
    "tests/journeys/test_usability_scenarios.py::"
    "test_each_scenarios_reference_end_passes_its_answer_key[H1]",
    "tests/journeys/test_usability_scenarios.py::"
    "test_the_committed_scenarios_are_what_their_builder_builds",
    "tests/sqlglot_checks/test_sqlglot_hive_reader.py::"
    "test_an_insert_of_several_tables_is_refused_for_what_it_is",
    "tests/test_compare.py::"
    "test_each_insert_keeps_just_its_own_original_with_the_shared_from",
    "tests/test_convert_by_place.py::"
    "test_inserts_of_one_from_are_named_by_their_own_lines",
    "tests/test_convert_events.py::"
    "test_one_froms_inserts_all_read_the_table_as_it_was",
    "tests/test_convert_events.py::"
    "test_one_froms_appends_each_leave_out_the_rows_there_before",
    "tests/test_convert_events.py::"
    "test_one_day_filled_twice_with_no_rows_is_emptied[one_from]",
    "tests/test_how_tos.py::"
    "test_each_how_to_runs_as_a_doctest[09_convert_someone_elses_hive]",
    "tests/test_how_tos.py::"
    "test_the_committed_page_is_what_the_tool_writes",
    "tests/test_names_hive_reserves.py::"
    "test_a_reserved_name_read_bare_is_written_in_backticks[several INSERTs]",
    "tests/test_older_conversions_messy.py::"
    "test_check_with_your_query_names_each_wrong_table_and_no_right_one",
    "tests/test_older_conversions_messy.py::"
    "test_the_lines_done_as_printed_give_the_scripts_rows[shared_from]",
    "tests/test_older_conversions_messy.py::"
    "test_each_script_converted_today_gives_its_rows_or_says_so[shared_from]",
    "tests/test_older_conversions_messy.py::"
    "test_an_unchecked_write_of_several_days_sends_what_strict_mode_needs",
    "tests/test_older_runs.py::"
    "test_the_line_on_9_lists_every_table_one_query_writes",
    "tests/test_convert_by_place.py::"
    "test_several_inserts_one_write_can_hold_give_the_scripts_rows"
    "[partition_values_in_another_order_from_one_from-create]",
    "tests/test_convert_by_place.py::"
    "test_several_inserts_one_write_can_hold_give_the_scripts_rows"
    "[partition_values_in_another_order_from_one_from-describe]",
    "tests/journeys/test_conversion_journeys.py::"
    "test_a_script_converted_written_compared_and_promoted_holds_the_rows_pandas_gives"
    "[a staging table, and one FROM with two INSERTs]",
    "tests/test_names_hive_reserves.py::"
    "test_a_name_that_needs_no_backticks_is_written_as_it_was[several INSERTs]",
)
# The random chain of shapes sqlglot 30.19.0's executor stops on, with a KeyError of its own,
# and 30.20.0's runs.
CHAIN_THE_EXECUTOR_STOPS_ON = ("tests/test_one_copy.py::"
                               "test_a_random_chain_gives_excels_rows[66]")
EXECUTOR_THAT_STOPS = "30.19.0"


def why_skipped(toolbox_module: Callable[[str], ModuleType]) -> dict[str, str]:
    """Each test this run's sqlglot can't run, by its id, with the reason."""
    skipped = {}
    if toolbox_module("writing").tables_in_query(SEVERAL_INSERTS) is None:
        skipped.update(dict.fromkeys(
            NEEDS_SEVERAL_INSERTS, "this sqlglot can't read one FROM with several INSERTs"))
    if importlib.metadata.version("sqlglot") == EXECUTOR_THAT_STOPS:
        skipped[CHAIN_THE_EXECUTOR_STOPS_ON] = "sqlglot 30.19.0's executor stops on this chain"
    return skipped
