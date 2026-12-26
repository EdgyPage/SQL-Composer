"""Reading someone else's Hive as the Toolbox's own Python: Toolbox 7.2's ticket 05.

converting.convert_query reads one Hive query with sqlglot and writes the Python that builds it
again from Clause functions. What no Toolbox function writes stays Hive at the smallest size it
can be (ADR 0014). These tests read the Python it writes; tests/test_conversions.py runs it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import toolbox_folder, toolbox_module

converting = toolbox_module("converting")

# The Example database's tables a Conversion reads in these tests, with their columns.
COLUMNS = {
    "ops.job_runs": ["run_id", "job_id", "dt", "status", "duration_mins"],
    "ops.jobs": ["job_id", "job_name", "team"],
}


def convert_query(hive: str) -> converting.ConvertedQuery:
    return converting.convert_query(hive, COLUMNS.get, database="ops")


def found(hive_read: converting.ConvertedQuery, kind: str) -> list[str]:
    return [str(one) for one in hive_read.findings if one.kind == kind]


# --- What it reads ---------------------------------------------------------------------------


def test_a_query_becomes_a_statement_of_clause_functions() -> None:
    done = convert_query("SELECT r.job_id, r.status FROM ops.job_runs r "
                     "WHERE r.dt = '2026-09-24' ORDER BY r.job_id DESC LIMIT 5")
    assert done.assignments == [("r", 'AS(ops.job_runs, "r")')]
    assert done.query == (
        "statement(\n"
        "    SELECT(\n        r.job_id,\n        r.status,\n    ),\n"
        "    FROM(r),\n"
        '    WHERE(equals(r.dt, "2026-09-24")),\n'
        "    ORDER_BY(descending(r.job_id)),\n"
        "    LIMIT(5),\n"
        ")")
    assert done.tables == ["ops.job_runs"]


def test_a_table_read_under_its_own_name_needs_no_alias() -> None:
    assert convert_query("SELECT job_runs.job_id FROM ops.job_runs").assignments == [
        ("job_runs", "ops.job_runs")]


def test_a_table_named_without_its_database_is_in_the_one_given() -> None:
    assert convert_query("SELECT job_id FROM job_runs").tables == ["ops.job_runs"]


def test_a_column_named_without_its_table_is_found_by_its_name() -> None:
    done = convert_query("SELECT job_name, status FROM ops.job_runs r JOIN ops.jobs j "
                     "ON r.job_id = j.job_id")
    assert "j.job_name" in done.query and "r.status" in done.query


def test_a_cte_is_a_derived_table() -> None:
    done = convert_query("WITH failed AS (SELECT job_id FROM ops.job_runs "
                     "WHERE status = 'FAILED') "
                     "SELECT f.job_id FROM failed f")
    assert done.assignments[1] == ("failed", 'derived("failed", statement(\n'
                                   "    SELECT(job_runs.job_id),\n    FROM(job_runs),\n"
                                   '    WHERE(equals(job_runs.status, "FAILED")),\n))')
    assert done.assignments[2] == ("f", 'AS(failed, "f")')


def test_a_long_in_list_is_a_named_constant() -> None:
    done = convert_query("SELECT run_id FROM ops.job_runs WHERE status IN ('A', 'B', 'C', 'D')")
    assert done.constants == [("STATUS_VALUES", '["A", "B", "C", "D"]')]
    assert "is_in(job_runs.status, STATUS_VALUES)" in done.query
    assert found(done, "constant") == [
        "line 1: the IN list of 4 values is the constant STATUS_VALUES"]


def test_a_short_in_list_stays_where_it_is() -> None:
    done = convert_query("SELECT run_id FROM ops.job_runs WHERE status IN ('A', 'B')")
    assert 'is_in(job_runs.status, ["A", "B"])' in done.query and not done.constants


def test_a_lookup_case_is_mapped_from_a_named_dict() -> None:
    done = convert_query("SELECT CASE job_id WHEN 1 THEN 'one' WHEN 2 THEN 'two' "
                     "ELSE 'many' END AS label FROM ops.job_runs")
    assert done.constants == [("LABEL_BY_JOB_ID", '{\n    1: "one",\n    2: "two",\n}')]
    assert ('AS(mapped(job_runs.job_id, LABEL_BY_JOB_ID, otherwise="many"), "label")'
            in done.query)


def test_a_case_comparing_one_column_with_values_is_mapped_too() -> None:
    done = convert_query("SELECT CASE WHEN status = 'F' THEN 1 WHEN status = 'O' THEN 0 END "
                     "AS x FROM ops.job_runs")
    assert "mapped(job_runs.status, X_BY_STATUS)" in done.query


def test_an_if_else_chain_is_first_match() -> None:
    done = convert_query("SELECT CASE WHEN duration_mins > 60 THEN 'long' "
                     "WHEN status = 'FAILED' THEN 'failed' ELSE 'ok' END AS kind "
                     "FROM ops.job_runs")
    assert ('first_match([ (more_than(job_runs.duration_mins, 60), "long"), '
            '(equals(job_runs.status, "FAILED"), "failed"), ], otherwise="ok")'
            in " ".join(done.query.split()))


def test_one_when_is_if_else() -> None:
    done = convert_query("SELECT CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END AS f "
                     "FROM ops.job_runs")
    assert 'if_else(equals(job_runs.status, "FAILED"), 1, 0)' in done.query


def test_a_sum_over_one_when_with_no_else_is_its_where() -> None:
    done = convert_query("SELECT SUM(CASE WHEN status = 'FAILED' THEN duration_mins END) AS m "
                     "FROM ops.job_runs")
    assert ('sum_of(job_runs.duration_mins, where=equals(job_runs.status, "FAILED"))'
            in done.query)


@pytest.mark.parametrize("over", ["", " OVER (PARTITION BY job_id)"])
def test_a_count_over_one_when_with_no_else_is_count_rows_where(over: str) -> None:
    # COUNTIFS over its own Table, as Copilot writes it: a count of the rows where all hold.
    done = convert_query("SELECT COUNT(CASE WHEN status = 'FAILED' AND duration_mins >= 20 "
                         f"THEN 1 END){over} AS n FROM ops.job_runs")
    where = ('where=all_of(equals(job_runs.status, "FAILED"), '
             "at_least(job_runs.duration_mins, 20))")
    windowed = ", over=window(PARTITION_BY=[job_runs.job_id])" if over else ""
    # As one line, the trailing commas a statement's lines end on left out.
    written = "".join(done.query.split()).replace(",)", ")")
    assert "".join(f"count_rows({where}{windowed})".split()) in written
    assert not found(done, "unchecked")


def test_a_hive_function_is_kept_as_hive_function_when_it_writes_back_the_same() -> None:
    done = convert_query("SELECT regexp_extract(status, 'F(A)', 1) AS f FROM ops.job_runs")
    assert 'hive_function("regexp_extract", job_runs.status, "F(A)", 1)' in done.query
    assert not found(done, "unchecked")


# --- SORT_ARRAY's TRUE (Toolbox 8.7, ticket 10) -----------------------------------------------

# Hive's SORT_ARRAY takes one argument and sorts ascending; Spark's takes a second, TRUE for
# ascending, which the user's Hive refuses. The shapes of the 2026-11-13 sweep, each holding the
# user's line, its {t} the second argument or nothing.
SORTED = "CONCAT_WS(' | ', SORT_ARRAY(COLLECT_SET(exception_reason){t}))"
SORT_ARRAY_SHAPES = {
    "the_users_line": f"SELECT run_id, {SORTED} AS r FROM ops.exceptions GROUP BY run_id",
    "distinct": "SELECT run_id, CONCAT_WS(' | ', SORT_ARRAY(COLLECT_SET(DISTINCT "
                "exception_reason){t})) AS r FROM ops.exceptions GROUP BY run_id",
    "in_a_cte": "WITH a AS (SELECT run_id, exception_reason FROM ops.exceptions) "
                f"SELECT run_id, {SORTED} AS r FROM a GROUP BY run_id",
    "in_a_subquery": f"SELECT run_id, r FROM (SELECT run_id, {SORTED} AS r "
                     "FROM ops.exceptions GROUP BY run_id) t",
    "in_an_insert": f"INSERT OVERWRITE TABLE ops.reasons SELECT run_id, {SORTED} AS r "
                    "FROM ops.exceptions GROUP BY run_id",
    "in_a_case": f"SELECT run_id, CASE WHEN COUNT(*) > 1 THEN {SORTED} ELSE '' END AS r "
                 "FROM ops.exceptions GROUP BY run_id",
    "in_a_coalesce": f"SELECT run_id, COALESCE({SORTED}, '') AS r FROM ops.exceptions "
                     "GROUP BY run_id",
    "in_a_join": "SELECT r.run_id, CONCAT_WS(' | ', SORT_ARRAY(COLLECT_SET(e.exception_reason)"
                 "{t})) AS r FROM ops.job_runs r JOIN ops.exceptions e ON r.run_id = e.run_id "
                 "GROUP BY r.run_id",
    "nested_twice": "SELECT run_id, CONCAT_WS(',', SORT_ARRAY(SORT_ARRAY(COLLECT_LIST("
                    "exception_reason){t}){t})) AS r FROM ops.exceptions GROUP BY run_id",
    "in_a_size": "SELECT run_id, SIZE(SORT_ARRAY(COLLECT_SET(exception_reason){t})) AS r "
                 "FROM ops.exceptions GROUP BY run_id",
    "with_an_index": "SELECT run_id, SORT_ARRAY(COLLECT_SET(exception_reason){t})[0] AS r "
                     "FROM ops.exceptions GROUP BY run_id",
    "over_a_window": "SELECT run_id, SORT_ARRAY(COLLECT_SET(exception_reason) OVER "
                     "(PARTITION BY run_id){t}) AS r FROM ops.exceptions",
    "lower_case": "select run_id, concat_ws(' | ', sort_array(collect_set(exception_reason)"
                  "{t})) as r from ops.exceptions group by run_id",
    "beside_a_script_tag": f"SELECT run_id, {SORTED} AS r FROM ops.exceptions "
                           "WHERE dt <= <PARM=\"PERIOD_END\"/> GROUP BY run_id",
}
EXCEPTIONS = {**COLUMNS, "ops.exceptions": ["run_id", "exception_reason", "dt"],
              "ops.reasons": ["run_id", "r"]}
TRUE_LEFT_OUT = ("SORT_ARRAY sorts ascending by default; its TRUE is left out, as Hive's takes "
                 "one argument")


def convert_sorted(hive: str) -> converting.ConvertedQuery:
    return converting.convert_query(hive, EXCEPTIONS.get, database="ops")


def python_of(hive_read: converting.ConvertedQuery) -> str:
    """All the Python a Conversion wrote: its assignments, a Derived table's among them, and
    its Statement."""
    return "\n".join([value for _, value in hive_read.assignments] + [hive_read.query])


def test_the_users_line_converts_to_sort_array_of_one_argument() -> None:
    done = convert_sorted(SORT_ARRAY_SHAPES["the_users_line"].format(t=""))
    assert ('hive_function("sort_array", hive_function("collect_set", '
            "exceptions.exception_reason))") in done.query
    assert not any("TRUE" in finding for finding in found(done, "changed"))


@pytest.mark.parametrize("name", list(SORT_ARRAY_SHAPES))
def test_sort_arrays_true_is_left_out_saying_so(name: str) -> None:
    hive = SORT_ARRAY_SHAPES[name]
    with_true = convert_sorted(hive.format(t=", TRUE"))
    assert python_of(with_true) == python_of(convert_sorted(hive.format(t="")))
    assert "True" not in python_of(with_true) and "TRUE" not in python_of(with_true)
    assert f"line 1: {TRUE_LEFT_OUT}" in found(with_true, "changed")


def test_sort_arrays_true_in_lower_case_is_left_out() -> None:
    done = convert_sorted("SELECT run_id, sort_array(collect_set(exception_reason), true) AS r "
                          "FROM ops.exceptions GROUP BY run_id")
    assert "True" not in python_of(done) and "true" not in python_of(done)
    assert f"line 1: {TRUE_LEFT_OUT}" in found(done, "changed")


def test_sort_arrays_true_is_left_out_of_a_query_kept_whole() -> None:
    done = convert_sorted("SELECT run_id, SORT_ARRAY(COLLECT_SET(exception_reason), TRUE) "
                          "AS r, (SELECT MAX(dt) FROM ops.exceptions) + 1 AS m "
                          "FROM ops.exceptions GROUP BY run_id")
    assert done.kept_whole
    assert "SORT_ARRAY(COLLECT_SET(exception_reason)) AS r" in done.query
    assert f"line 1: {TRUE_LEFT_OUT}" in found(done, "changed")


@pytest.mark.parametrize("name", list(SORT_ARRAY_SHAPES))
def test_sort_arrays_false_is_kept_saying_your_hive_may_refuse_it(name: str) -> None:
    done = convert_sorted(SORT_ARRAY_SHAPES[name].format(t=", FALSE"))
    assert "False" in python_of(done) or "FALSE" in python_of(done)
    assert ("line 1: SORT_ARRAY's FALSE is kept as written, though Hive's SORT_ARRAY takes one "
            "argument and sorts ascending, so your Hive may refuse it: if it does, and "
            "ascending will do, take out its second argument") in found(done, "kept")


def test_sort_arrays_false_is_kept_in_a_query_kept_whole() -> None:
    done = convert_sorted("SELECT run_id, SORT_ARRAY(COLLECT_SET(exception_reason), FALSE) "
                          "AS r, (SELECT MAX(dt) FROM ops.exceptions) + 1 AS m "
                          "FROM ops.exceptions GROUP BY run_id")
    assert done.kept_whole
    assert "SORT_ARRAY(COLLECT_SET(exception_reason), FALSE) AS r" in done.query


# Toolbox 8.10, ticket 01: Spark's ARRAY_SORT(x) in someone else's Hive becomes Hive's
# SORT_ARRAY(x), as sqlglot writes it, with no finding of the Toolbox's own about it.
@pytest.mark.parametrize("name", list(SORT_ARRAY_SHAPES))
def test_array_sort_becomes_sort_array_as_sqlglot_writes_it(name: str) -> None:
    hive = SORT_ARRAY_SHAPES[name].format(t="")
    sorted_by_spark = convert_sorted(re.sub("sort_array", "array_sort", hive,
                                            flags=re.IGNORECASE))
    sorted_by_hive = convert_sorted(hive)
    assert python_of(sorted_by_spark) == python_of(sorted_by_hive)
    assert ([str(one) for one in sorted_by_spark.findings]
            == [str(one) for one in sorted_by_hive.findings])


def test_only_the_engine_asks_which_array_sort_sqlglot_has() -> None:
    # Toolbox 8.10, ticket 01: sqlglot 30.24.0 removed SortArray; engine.py answers which
    # shape this sqlglot has, by what it holds, and every other file asks it.
    folder = toolbox_folder()
    naming = sorted(path.name for pattern in ("*.py", "core/*.py", "sql_builder/core/*.py")
                    for path in folder.glob(pattern)
                    if "SortArray" in path.read_text(encoding="utf-8"))
    assert naming == ["engine.py"]


def test_hive_function_still_takes_sort_arrays_second_argument() -> None:
    hive_function = toolbox_module("calculations").hive_function
    table = toolbox_module("tables").Table("ops.exceptions",
                                           columns={"exception_reason": "string"})
    listed = hive_function("collect_set", table.exception_reason)
    hive_function("sort_array", listed)
    hive_function("sort_array", listed, False)
    hive_function("sort_array", listed, True)


def test_a_comparison_written_value_first_is_turned_round() -> None:
    assert ("less_than(job_runs.duration_mins, 60)"
            in convert_query("SELECT run_id FROM ops.job_runs WHERE 60 > duration_mins").query)


def test_like_becomes_starts_with_or_contains() -> None:
    done = convert_query("SELECT run_id FROM ops.job_runs WHERE status LIKE 'F%' "
                     "AND status LIKE '%AIL%'")
    assert 'starts_with(job_runs.status, "F")' in done.query
    assert 'contains(job_runs.status, "AIL")' in done.query


def test_a_window_function_is_the_toolboxs_own() -> None:
    done = convert_query("SELECT ROW_NUMBER() OVER (PARTITION BY job_id "
                     "ORDER BY dt DESC) AS n, "
                     "LAG(duration_mins, 2) OVER (PARTITION BY job_id ORDER BY dt) AS before "
                     "FROM ops.job_runs")
    assert ("row_number(over=window(PARTITION_BY=[job_runs.job_id], "
            "ORDER_BY=[descending(job_runs.dt)]))") in done.query
    assert ("lag(job_runs.duration_mins, over=window(PARTITION_BY=[job_runs.job_id], "
            "ORDER_BY=[job_runs.dt]), back=2)") in done.query


def test_union_all_is_a_stack() -> None:
    done = convert_query("SELECT job_id FROM ops.jobs UNION ALL "
                         "SELECT job_id FROM ops.job_runs")
    assert done.query.startswith("UNION_ALL(\n    statement(")


def test_set_lines_are_session_settings() -> None:
    done = convert_query("SET hive.exec.parallel=true;\nSELECT job_id FROM ops.jobs")
    assert done.settings == {"hive.exec.parallel": "true"}
    assert done.constants[0][0] == "HIVE_SETTINGS"


def test_a_table_with_no_table_reference_is_a_finding_not_a_refusal() -> None:
    done = convert_query("SELECT a FROM ops.elsewhere")
    assert done.missing == ["ops.elsewhere"]
    assert found(done, "table") == ["line 1: ops.elsewhere has no Table reference yet"]


# --- What stays Hive --------------------------------------------------------------------------


def test_an_expression_no_function_writes_is_an_unchecked_column() -> None:
    done = convert_query("SELECT CAST(duration_mins AS INT) AS mins FROM ops.job_runs")
    assert ('AS(unchecked_column("CAST({duration_mins} AS INT)", '
            'duration_mins=job_runs.duration_mins), "mins")') in done.query


def test_a_brace_in_kept_hive_is_doubled_so_only_placeholders_are_filled() -> None:
    done = convert_query("SELECT CAST(regexp_extract(status, 'A{2}') AS INT) AS x "
                         "FROM ops.job_runs")
    assert "'A{{2}}'" in done.query and "{status}" in done.query


def test_a_condition_no_function_writes_is_an_unchecked_condition() -> None:
    done = convert_query("SELECT run_id FROM ops.job_runs WHERE status RLIKE '^F'")
    assert ('WHERE(unchecked_condition("{status} RLIKE \'^F\'", status=job_runs.status))'
            in done.query)


def test_a_cte_no_statement_can_be_is_an_unchecked_derived_table() -> None:
    done = convert_query("WITH e AS (SELECT job_id, x FROM ops.jobs LATERAL VIEW "
                     "explode(array(1, 2)) t AS x) SELECT e.job_id FROM e")
    name, value = done.assignments[0]
    assert name == "e" and value.startswith('unchecked_derived("e", ')
    assert value.endswith('columns={\n    "job_id": None,\n    "x": None,\n})')
    assert ("the CTE e stays Hive, in unchecked_derived(...): LATERAL VIEW"
            in found(done, "unchecked")[0])


def test_a_query_the_toolbox_cant_read_is_one_unchecked_statement() -> None:
    done = convert_query("SELECT job_id, x FROM ops.jobs "
                         "LATERAL VIEW explode(array(1, 2)) t AS x")
    assert done.query.startswith('unchecked_hive("SELECT')
    assert "the whole query stays an Unchecked statement" in found(done, "unchecked")[0]


def test_an_expression_no_function_writes_says_why_once() -> None:
    done = convert_query("SELECT CAST(duration_mins AS INT) AS mins FROM ops.job_runs")
    assert found(done, "unchecked") == [
        "line 1: CAST(duration_mins AS INT) stays Hive, in unchecked_column(...): no Toolbox "
        "function writes CAST yet, and hive_function(...) writes only calls such as name(a, b)"]


def test_a_plain_value_selected_is_an_unchecked_column_as_as_takes_no_value() -> None:
    done = convert_query("SELECT job_id, 1 AS one, NULL AS nothing FROM ops.jobs")
    assert 'AS(unchecked_column("1"), "one")' in done.query
    assert 'AS(unchecked_column("NULL"), "nothing")' in done.query
    assert found(done, "unchecked")[1] == (
        "line 1: NULL stays Hive, in unchecked_column(...): no Toolbox function gives a plain "
        "value as a column yet")


def test_a_piece_inside_a_case_stays_hive_alone() -> None:
    done = convert_query("SELECT CASE WHEN status = 'F' THEN CAST(run_id AS STRING) "
                         "ELSE 'x' END AS label FROM ops.job_runs")
    assert 'if_else(equals(job_runs.status, "F"), unchecked_column(' in done.query
    assert found(done, "unchecked")[0].startswith("line 1: CAST(run_id AS STRING) stays Hive")


def test_a_select_with_no_from_is_one_unchecked_statement() -> None:
    done = convert_query("SELECT 1 AS one")
    assert done.query == 'unchecked_hive("SELECT 1 AS one")'
    assert "a SELECT with no FROM" in found(done, "unchecked")[0]


# --- Names, whatever their case ---------------------------------------------------------------


def test_names_are_read_whatever_their_case() -> None:
    done = convert_query("select J.Job_Id, j.TEAM from OPS.JOBS j Where j.Team = 'Data'")
    assert done.tables == ["ops.jobs"] and not done.missing
    assert done.clauses == ["SELECT(\n    j.job_id,\n    j.team,\n)", "FROM(j)",
                            'WHERE(equals(j.team, "Data"))']


def test_a_cte_named_in_another_case_is_the_same_cte() -> None:
    done = convert_query("WITH Recent AS (SELECT job_id FROM ops.job_runs) "
                         "SELECT RECENT.job_id FROM recent")
    assert done.tables == ["ops.job_runs"]
    assert "FROM(recent)" in done.query


# --- *, whether its columns are known or not --------------------------------------------------


def test_a_star_becomes_all_columns_and_a_finding_lists_them() -> None:
    done = convert_query("SELECT j.* FROM ops.jobs j")
    assert done.clauses[0] == "SELECT(*all_columns(j))"
    assert found(done, "changed") == [
        "line 1: the * of j becomes its columns, job_id, job_name, team"]


@pytest.mark.parametrize("hive", [
    "SELECT * FROM ops.elsewhere",
    "WITH a AS (SELECT * FROM ops.elsewhere WHERE x = 1) SELECT a.x FROM a",
    "WITH a AS (SELECT e.* FROM ops.elsewhere e) SELECT a.x, a.y FROM a",
])
def test_a_star_of_a_table_with_no_table_reference_still_converts(hive: str) -> None:
    """The scan lists the table, and convert adds its Table reference, then reads it again."""
    done = convert_query(hive)
    assert done.missing == ["ops.elsewhere"]
    assert "all_columns(" in done.logic() and not found(done, "unchecked")
    assert found(done, "changed")[0].endswith("becomes its columns, as its Table reference "
                                              "lists them")


def test_a_star_read_under_the_wrong_database_raises_nothing() -> None:
    """A Conversion may read the Hive under another database than the one it names."""
    done = converting.convert_query("WITH a AS (SELECT * FROM jobs) SELECT job_id FROM a",
                                    COLUMNS.get, database="mart")
    assert done.missing == ["mart.jobs"]


def test_a_cte_that_cant_convert_and_hides_its_columns_makes_the_whole_query_unchecked(
) -> None:
    done = convert_query("WITH e AS (SELECT * FROM ops.elsewhere "
                         "LATERAL VIEW explode(a) t AS x) SELECT e.x FROM e")
    assert done.query.startswith('unchecked_hive("WITH e AS (SELECT * FROM ops.elsewhere')
    assert done.assignments == [] and done.tables == ["ops.elsewhere"]


# --- What the Toolbox writes another way, said in a finding -----------------------------------


def test_a_sub_query_in_from_is_a_derived_table_written_as_a_cte() -> None:
    done = convert_query("SELECT s.job_id FROM (SELECT j.job_id FROM ops.jobs j) s")
    assert done.assignments[1][1].startswith('derived("s", statement(')
    assert found(done, "changed") == [
        "line 1: the sub-query s becomes a Derived table, which the Toolbox writes at the top, "
        "as WITH s AS (...)"]


def test_a_case_looking_one_column_up_says_it_is_written_as_case_column_when() -> None:
    done = convert_query("SELECT CASE WHEN status = 'F' THEN 1 WHEN status = 'O' THEN 0 END "
                         "AS x FROM ops.job_runs")
    assert found(done, "changed") == [
        "line 1: the CASE WHEN status = ... becomes mapped(...), which the Toolbox writes as "
        "CASE status WHEN ..., the same lookup"]


@pytest.mark.parametrize(("group", "written"), [
    ("GROUP BY job_id, status WITH ROLLUP",
     "GROUP_BY(rollup(job_runs.job_id, job_runs.status))"),
    ("GROUP BY job_id, status WITH CUBE", "GROUP_BY(cube(job_runs.job_id, job_runs.status))"),
    ("GROUP BY ROLLUP(job_id, status)", "GROUP_BY(rollup(job_runs.job_id, job_runs.status))"),
    ("GROUP BY CUBE(job_id, status)", "GROUP_BY(cube(job_runs.job_id, job_runs.status))"),
    ("GROUP BY dt, ROLLUP(job_id, status)",
     "GROUP_BY(job_runs.dt, rollup(job_runs.job_id, job_runs.status))"),
])
def test_rollup_and_cube_are_subtotals_and_a_finding_says_how_they_are_written(
        group: str, written: str) -> None:
    done = convert_query(f"SELECT job_id, status, COUNT(*) AS n FROM ops.job_runs {group}")
    assert done.clauses[-1] == written
    assert found(done, "changed")[0].endswith(
        f"becomes {written}, which the Toolbox writes as the GROUPING SETS it stands for")


def test_hives_grouping_sets_are_grouping_sets_as_the_toolbox_writes_them() -> None:
    done = convert_query("SELECT job_id, status, COUNT(*) AS n FROM ops.job_runs "
                         "GROUP BY job_id, status GROUPING SETS ((job_id, status), job_id, ())")
    assert done.clauses[-1] == ("GROUP_BY(grouping_sets([job_runs.job_id, job_runs.status], "
                                "[job_runs.job_id], []))")
    assert not found(done, "changed") and not found(done, "unchecked")


def test_grouping_sets_leaving_a_column_of_group_by_out_stay_hive() -> None:
    done = convert_query("SELECT job_id, status, dt, COUNT(*) AS n FROM ops.job_runs "
                         "GROUP BY job_id, status, dt GROUPING SETS ((job_id), (status))")
    assert done.query.startswith("unchecked_hive(")
    assert ("grouping_sets(...) groups by the columns its sets name"
            in found(done, "unchecked")[0])


@pytest.mark.parametrize(("hive", "said"), [
    ("DISTRIBUTE BY job_id SORT BY run_id",
     ["line 1: DISTRIBUTE BY job_id is dropped: it only said how Hive spreads the rows over "
      "its workers",
      "line 1: SORT BY run_id is dropped: it only sorted the rows within each worker, not the "
      "result, as ORDER_BY does"]),
    ("CLUSTER BY job_id",
     ["line 1: CLUSTER BY job_id is dropped: it only said how Hive spreads and sorts the rows "
      "over its workers"]),
])
def test_distribute_sort_and_cluster_by_are_dropped_saying_so(hive: str,
                                                              said: list[str]) -> None:
    done = convert_query(f"SELECT run_id FROM ops.job_runs {hive}")
    assert found(done, "dropped") == said
    assert done.clauses == ["SELECT(job_runs.run_id)", "FROM(job_runs)"]


def test_a_set_line_sqlglot_cant_look_inside_is_a_set_line_too() -> None:
    done = convert_query("SET hivevar:day=2026-09-24;\nSELECT run_id FROM ops.job_runs")
    assert done.settings == {"hivevar:day": "2026-09-24"}
    assert found(done, "settings")[0].startswith("line 1: its SET line is")


@pytest.mark.parametrize(("line", "value"), [
    ("SET hivevar:label='late -- check'", "'late -- check'"),
    ('SET hivevar:label="late -- check" -- the label', '"late -- check"'),
    ("SET hivevar:label=late -- the day's label", "late"),
    # Hive takes only a -- comment off a SET line: a /* is the value's own, as in a folder.
    ("SET hivevar:folder=/data/*/2026/*/part -- each region's", "/data/*/2026/*/part"),
    ("SET hivevar:folder=/data/* -- each region's", "/data/*"),
    ("SET hivevar:least=10 /* rows */", "10 /* rows */"),
])
def test_a_set_lines_value_is_whole_but_for_a_comment_after_it(line: str, value: str) -> None:
    assert converting.setting_given(line) == (line[4:line.index("=")], value)


@pytest.mark.parametrize("statement", [
    "SELECT 1 /* the day's; rows */", "SELECT 1 -- the day's; rows\n",
    "SELECT 'a;b', 'it\\'s;', \"it's;\", `a``b;c`", "SELECT 'two\\\n;lines'"])
def test_a_semicolon_in_quotes_or_a_comment_ends_no_statement(statement: str) -> None:
    script = f"{statement};\nSELECT 2;"
    assert [text for _, text in converting.split_statements(script)] == [
        statement.strip(), "SELECT 2"]


def test_a_hive_variable_stays_as_text_and_a_finding_says_so() -> None:
    done = convert_query("SELECT run_id FROM ops.job_runs\nWHERE dt = '${hivevar:day}'")
    assert 'equals(job_runs.dt, "${hivevar:day}")' in done.query
    assert found(done, "variable") == [
        "line 2: ${hivevar:day} is kept as written, and Hive fills it in from a SET line sent "
        "first: session_settings() holds the original's, which the table's write() "
        "sends before the write; with none, send one with hive_settings(...), or have your "
        "query put the value in"]


def test_a_hive_variable_in_an_unchecked_expression_is_written_as_it_is() -> None:
    done = convert_query("SELECT run_id FROM ops.job_runs\n"
                         "WHERE dt <= ${hivevar:day} AND status RLIKE '^F{2}'")
    assert 'unchecked_condition("{dt} <= ${hivevar:day}", dt=job_runs.dt)' in done.query
    # A brace meant as a brace is still doubled.
    assert "unchecked_condition(\"{status} RLIKE '^F{{2}}'\", status=job_runs.status)" in (
        done.query)


# --- Every table read, and the line each finding is on ----------------------------------------


def test_lateral_view_lists_the_table_it_reads() -> None:
    done = convert_query("SELECT job_id, x FROM ops.jobs "
                         "LATERAL VIEW explode(array(1, 2)) t AS x")
    assert done.tables == ["ops.jobs"]


def test_in_a_sub_query_lists_both_tables_and_says_what_stays_hive() -> None:
    done = convert_query("SELECT run_id FROM ops.job_runs\n"
                         "WHERE job_id IN (SELECT job_id FROM ops.jobs WHERE team = 'data')")
    assert done.tables == ["ops.job_runs", "ops.jobs"]
    assert found(done, "unchecked") == [
        "line 1: the whole query stays an Unchecked statement, unchecked_hive(...): no "
        "condition function writes IN (SELECT ...): SEMI_JOIN(...) writes it as a join; and "
        "an Unchecked expression can't hold it, as it reads a table of its own"]


def test_a_case_over_several_lines_is_found_at_the_line_it_starts_on() -> None:
    done = convert_query("SELECT run_id,\n  CASE\n    WHEN status = 'F' THEN 'bad'\n"
                         "    WHEN status = 'S' THEN 'good'\n  END AS label\nFROM ops.job_runs")
    assert found(done, "constant") == [
        "line 2: the CASE on status is the constant LABEL_BY_STATUS"]


def test_several_set_lines_are_one_finding() -> None:
    done = convert_query("SET hive.exec.parallel=true;\nSET hive.exec.dynamic.partition=true;\n"
                         "SELECT job_id FROM ops.jobs")
    assert found(done, "settings") == [
        "line 1: its 2 SET lines are the Session settings HIVE_SETTINGS, which "
        "session_settings() gives"]


def test_a_saved_tables_file_says_what_sends_its_set_lines() -> None:
    logic = convert_query("SET hive.exec.parallel=true;\nSELECT job_id FROM ops.jobs").logic()
    written = " ".join(converting.saved_table_logic(logic, "mart.t", "t", None, {},
                                                    definition="t = None").split())
    assert ("A Scheduled run sends these SET lines before this table's first write. Calling "
            "the Saved table's write(execute) sends them too.") in written
    assert "session_settings" not in converting.saved_table_logic(
        convert_query("SELECT job_id FROM ops.jobs").logic(), "mart.t", "t", None, {},
        definition="t = None")


# --- INSERT, every form -----------------------------------------------------------------------


@pytest.mark.parametrize(("hive", "write"), [
    ("INSERT INTO TABLE mart.t SELECT run_id FROM ops.job_runs", "INSERT_INTO"),
    ("INSERT INTO mart.t SELECT run_id FROM ops.job_runs", "INSERT_INTO"),
    ("INSERT OVERWRITE TABLE mart.t SELECT run_id FROM ops.job_runs", "INSERT_OVERWRITE"),
    ("INSERT OVERWRITE mart.t SELECT run_id FROM ops.job_runs", "INSERT_OVERWRITE"),
])
def test_each_insert_keeps_its_query_and_how_it_wrote(hive: str, write: str) -> None:
    done = convert_query(hive)
    assert done.write == write and done.written_table == "mart.t"
    assert done.query.startswith("statement(")
    assert found(done, "dropped")[0].startswith(f"line 1: its {write.replace('_', ' ')} mart.t")


def test_an_inserts_partition_keeps_its_columns_and_values() -> None:
    done = convert_query("INSERT OVERWRITE TABLE mart.t PARTITION (dt='2026-09-24', status) "
                     "SELECT run_id, status FROM ops.job_runs")
    assert done.partition_columns == ["dt", "status"]
    assert done.static_partition == {"dt": '"2026-09-24"'}


def test_an_inserts_column_list_names_the_selects_columns() -> None:
    done = convert_query("INSERT INTO mart.t (a, b) SELECT run_id, job_id FROM ops.job_runs")
    assert done.insert_columns == ["a", "b"]
    assert 'AS(job_runs.run_id, "a")' in done.query and 'AS(job_runs.job_id, "b")' in done.query


def test_a_with_before_insert_is_read() -> None:
    done = convert_query("WITH c AS (SELECT run_id FROM ops.job_runs) "
                     "INSERT OVERWRITE TABLE mart.t SELECT c.run_id FROM c")
    assert [name for name, _ in done.assignments][:2] == ["job_runs", "c"]


@pytest.mark.parametrize(("hive", "said"), [
    ("INSERT INTO TABLE mart.t VALUES (1, 'a')", "its INSERT writes VALUES, not a query"),
    ("INSERT OVERWRITE DIRECTORY '/exports/x' SELECT run_id FROM ops.job_runs",
     "it writes files into DIRECTORY '/exports/x', not a table"),
    ("FROM ops.job_runs INSERT OVERWRITE TABLE mart.a SELECT run_id "
     "INSERT INTO TABLE mart.b SELECT job_id",
     "it is one FROM with 2 INSERTs, into mart.a, mart.b"),
    ("SELECT 1 FROM ops.jobs; SELECT 2 FROM ops.jobs", "it holds 2 statements"),
    ("INSERT INTO mart.t (a, b) SELECT run_id FROM ops.job_runs",
     "its INSERT lists the columns a, b, and its query doesn't give one column for each"),
])
def test_what_a_conversion_cant_take_is_refused_saying_what_to_do(hive: str, said: str) -> None:
    with pytest.raises(converting.ConversionRefused, match="^" + said.replace("(", r"\(")
                       .replace(")", r"\)")):
        convert_query(hive)


# --- Opt-outs, from a refusal -----------------------------------------------------------------

LOGIC = ('x = derived("x", statement(\n    SELECT(r.a),\n    FROM(r),\n))\n'
         'y = statement(\n    SELECT(AS(sum_of(p.fails), "f")),\n    FROM(p),\n'
         '    JOIN(j, ON=equals(p.job_id, j.job_id)),\n    ORDER_BY("f"),\n)\n')


@pytest.mark.parametrize(("refusal", "added", "line"), [
    ("Opt-out:        FROM(r, reads_all_partitions=True)", "FROM(r, reads_all_partitions=True)",
     "    FROM(r, reads_all_partitions=True),"),
    ("Opt-out:        JOIN(j, ON=..., many_matches=True)", "JOIN(j, many_matches=True)",
     "    JOIN(j, ON=equals(p.job_id, j.job_id), many_matches=True),"),
    ("Opt-out:        sum_of(p.fails, adds_up=True)", "sum_of(p.fails, adds_up=True)",
     '    SELECT(AS(sum_of(p.fails, adds_up=True), "f")),'),
    ("Opt-out:        ORDER_BY(..., sorts_everything=True), but not in a Statement",
     "ORDER_BY(..., sorts_everything=True)", '    ORDER_BY("f", sorts_everything=True),'),
])
def test_an_opt_out_goes_on_the_call_its_refusal_names_marked(refusal: str, added: str,
                                                               line: str) -> None:
    logic, said = converting.with_opt_out(LOGIC, refusal)
    assert said == added
    lines = logic.splitlines()
    at = lines.index(line)
    keyword = added.split(", ")[-1].split("=")[0]
    assert lines[at - 1] == (f"    # CONVERSION: {keyword}=True: check "
                             f"{converting.WHAT_TO_CHECK[keyword]}")


def test_each_opt_out_a_refusal_names_has_what_to_check() -> None:
    toolbox = Path(converting.__file__).parents[1]
    named = set()
    for path in toolbox.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for given in re.findall(r"opt_out=f?\"[^\"]*", text):
            named.update(re.findall(r"(\w+)=True", given))
    assert named and named <= set(converting.WHAT_TO_CHECK)


def test_an_opt_out_already_there_or_named_by_no_refusal_is_none() -> None:
    logic, _ = converting.with_opt_out(LOGIC,
                                       "Opt-out:        FROM(r, reads_all_partitions=True)")
    assert converting.with_opt_out(logic,
                                   "Opt-out:        FROM(r, reads_all_partitions=True)") is None
    assert converting.with_opt_out(LOGIC,
                                   "Opt-out:        none - it can't be switched off.") is None


# --- What no Clause function writes, and why ------------------------------------------------


@pytest.mark.parametrize(("hive", "why"), [
    ("SELECT run_id, SUM(duration_mins) OVER (PARTITION BY job_id ORDER BY run_id RANGE "
     "BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS so_far FROM ops.job_runs",
     "window(...) writes ROWS frames only, not RANGE"),
    ("SELECT r.run_id FROM ops.job_runs r JOIN ops.jobs j USING (job_id)",
     "JOIN ... USING, which no Clause function writes"),
    ("SELECT r.run_id FROM ops.job_runs r RIGHT JOIN ops.jobs j ON r.job_id = j.job_id",
     "RIGHT JOIN, which no Clause function writes"),
    ("SELECT run_id FROM ops.job_runs TABLESAMPLE (10 PERCENT)",
     "TABLESAMPLE, which no Clause function writes"),
    ("SELECT run_id FROM ops.job_runs UNION ALL SELECT job_id FROM ops.jobs ORDER BY 1 LIMIT 5",
     "ORDER BY or LIMIT on a whole UNION, which no Stack takes"),
    ("SELECT COUNT(DISTINCT job_id, status) AS pairs FROM ops.job_runs",
     "no Toolbox function counts the distinct values of more"),
    ("SELECT run_id FROM ops.job_runs WHERE status = NULL",
     "a comparison with NULL is never true"),
    ("SELECT r.run_id FROM (SELECT run_id FROM ops.job_runs)",
     "a sub-query in FROM with no name"),
], ids=["range_frame", "join_using", "right_join", "tablesample", "order_by_on_a_union",
        "count_distinct_of_two", "equals_null", "unnamed_sub_query"])
def test_what_no_clause_function_writes_stays_hive_and_says_why(hive: str, why: str) -> None:
    # Toolbox 8.2, 17: each stays Hive, the smallest piece it can be, and the finding says why.
    done = convert_query(hive)
    assert any(why in finding for finding in found(done, "unchecked")), found(done, "unchecked")


def test_not_of_an_or_keeps_hive_only_for_the_part_no_function_negates() -> None:
    # Toolbox 8.2, 17: De Morgan writes each part's opposite; LIKE 'F_ILED' has none, so only
    # NOT of it stays Hive, in brackets, so it reads as Hive reads it.
    done = convert_query("SELECT run_id FROM ops.job_runs WHERE NOT (status = 'TEST' OR "
                         "status LIKE 'F_ILED' AND duration_mins > 30)")
    assert "WHERE(all_of(\n" in done.query
    assert 'not_equals(job_runs.status, "TEST")' in done.query
    assert "any_of(" in done.query and "at_most(job_runs.duration_mins, 30)" in done.query
    assert ('unchecked_condition("NOT ({status} LIKE \'F_ILED\')", status=job_runs.status)'
            in done.query)


# --- The types of a query kept whole as Hive (Toolbox 9, ticket 87) --------------------------

SALES = {"ops.sales": {
    "n": "int", "id": "bigint", "size": "tinyint", "price": "decimal(10,2)", "rate": "double",
    "code": "string", "day": "date", "days": "array<date>"}}
# What Hive 3.1.3 gives each value, by its own source, where sqlglot says another; "" where the
# table's file asks.
HIVES_TYPES = {
    "year(day)": "int",  # A TINYINT to sqlglot, which holds no 2026.
    "weekofyear(day)": "int",
    "code + 1": "double",  # An int to sqlglot.
    "n / 2": "double",
    "n % 2": "int",
    "n DIV 2": "bigint",
    "day - day": "",  # A date to sqlglot.
    "price * price": "decimal(21,4)",
    "price + 1": "decimal(11,2)",
    "price * 1.5": "decimal(13,3)",
    "price * rate": "double",
    "-code": "double",
    "SUM(price)": "decimal(20,2)",
    "AVG(price)": "decimal(14,6)",
    "SUM(n) OVER (PARTITION BY code)": "bigint",
    "LAG(price) OVER (ORDER BY id)": "decimal(10,2)",
    "ROUND(n, 1)": "int",
    "ROUND(rate, 1)": "double",
    "ROUND(price, 1)": "decimal(10,1)",
    "CEIL(rate)": "bigint",
    "ABS(size)": "int",
    "COALESCE(ROUND(price, 1), 0)": "decimal(11,1)",
    "COALESCE(n, 0.5)": "decimal(11,1)",
    "1.50": "decimal(2,1)",
    "0.0": "decimal(1,0)",
    "CASE WHEN n > 1 THEN 0.015 ELSE 0.2 END": "decimal(3,3)",
    "n * 0.5": "decimal(12,1)",
    "n / 60.0": "decimal(16,6)",
    "rate * 0.5": "double",
    # Hive counts the digits of the 1 and the 12 typed in, not an int's.
    "1 - 0.07": "decimal(4,2)",
    "0.07 / 12": "decimal(6,6)",
    "n * 1.07 / 2": "decimal(18,6)",
    "ROUND(SUM(n) * 1.07, 2)": "decimal(23,2)",
    "ROUND(price, -1)": "decimal(9,0)",
    "FLOOR(n * 0.5)": "decimal(12,0)",
    "price / price": "decimal(23,13)",
    "SUM(price) / COUNT(*)": "decimal(38,20)",
    "AVG(n) * 1.5": "double",
    "price % 3": "",
    "-0.5": "decimal(1,1)",
    "NVL(id, 0)": "bigint",
    "CASE WHEN n > 1 THEN 1 ELSE rate END": "double",
    "IF(n > 1, NULL, day)": "date",
    "LAST_DAY(day)": "string",
    # A day's TRUNC gives text; a number's, a number whose type nothing tells.
    "TRUNC(day, 'MM')": "string",
    "TRUNC(CURRENT_TIMESTAMP(), 'MM')": "string",
    "TRUNC(code, 'MM')": "string",
    "TRUNC(rate, 1)": "",
    "TRUNC(price, 1)": "",
    "TRUNC(ROUND(price, 1), 0)": "",
    "SUM(TRUNC(price, 0))": "",
    "MAX(TRUNC(rate, 1))": "",
    "PERCENTILE(n, 0.5)": "double",
    "3000000000": "bigint",
    "CAST(code AS DECIMAL(12,3))": "decimal(12,3)",
    "CAST(code AS DECIMAL)": "decimal(10,0)",
    "CAST(code AS NUMERIC)": "decimal(10,0)",
    "CAST(code AS DECIMAL(12))": "decimal(12,0)",
    # Hive reads a number typed with a point as a decimal, not the double sqlglot says.
    "COALESCE(price, 0.0)": "decimal(10,2)",
    "COALESCE(0.0, price)": "decimal(10,2)",
    "NVL(SUM(price), 0.0)": "decimal(20,2)",
    "CASE WHEN n > 1 THEN price ELSE 0.0 END": "decimal(10,2)",
    "IF(n > 1, price, 0.0)": "decimal(10,2)",
    "COALESCE(price, IF(n > 1, 1.2, 1.0))": "decimal(10,2)",
    "COALESCE(price, rate)": "double",
    "GREATEST(n, rate)": "double",
    "days[0]": "date",
    "NULL": "",
    "(SELECT MAX(s.id) FROM ops.sales s)": "bigint",
}


def _types_told(hive: str) -> dict[str, str]:
    [statement] = converting.batch_statements([("given.hql", hive)], "ops", "ops.given")
    return converting.typed_selected_columns(statement, SALES)


@pytest.mark.parametrize("value", HIVES_TYPES)
def test_a_query_kept_whole_has_hives_types(value: str) -> None:
    assert _types_told(f"SELECT {value} AS made FROM ops.sales") == {
        "made": HIVES_TYPES[value]}


@pytest.mark.parametrize(("hive", "kind"), [
    ("SELECT n AS made FROM ops.sales UNION ALL SELECT rate FROM ops.sales", "double"),
    ("SELECT NULL AS made FROM ops.sales UNION ALL SELECT rate FROM ops.sales", "double"),
    ("SELECT n AS made FROM ops.sales UNION ALL SELECT code FROM ops.sales", ""),
    ("SELECT n AS made FROM ops.sales UNION ALL SELECT id FROM ops.sales UNION ALL "
     "SELECT price FROM ops.sales", "decimal(10,2)"),
    ("WITH years AS (SELECT YEAR(day) AS y FROM ops.sales) SELECT y + 1 AS made FROM years",
     "int"),
    ("SELECT t.made FROM (SELECT n AS made FROM ops.sales UNION ALL SELECT rate "
     "FROM ops.sales) t", "double"),
])
def test_a_column_of_another_query_has_that_querys_type(hive: str, kind: str) -> None:
    """A UNION ALL's is of every branch, not its first."""
    assert _types_told(hive) == {"made": kind}


# --- SET lines --------------------------------------------------------------------------------


@pytest.mark.parametrize(("script", "kept"), [
    # Hive gives b the value a has by then.
    ("SET hivevar:a=1; SET hivevar:b=${hivevar:a}; SET hivevar:a=2;",
     {"hivevar:b": "1", "hivevar:a": "2"}),
    ("SET hivevar:a=1; SET hivevar:b=${a}; SET hivevar:c=x${b}; SET hivevar:a=${a}2;",
     {"hivevar:b": "1", "hivevar:c": "x${b}", "hivevar:a": "12"}),
    # One set once is still read, so a day changed in one line changes each that reads it.
    ("SET hivevar:a=1; SET hivevar:b=${hivevar:a}; SET hivevar:a=1;",
     {"hivevar:a": "1", "hivevar:b": "${hivevar:a}"}),
    # This only shows its value.
    ("SET hive.exec.parallel; SET hive.exec.reducers.max=9;",
     {"hive.exec.reducers.max": "9"}),
    # A folder's /* starts no comment, nor does the next one's */ end it.
    ("SET hivevar:p=/data/*/part; SET hivevar:q=/more/*/part;",
     {"hivevar:p": "/data/*/part", "hivevar:q": "/more/*/part"}),
    ("SET z = a -- why\n; SET y=2; /* done */", {"z": "a", "y": "2"}),
])
def test_set_lines_are_kept_as_hive_reads_them(script: str, kept: dict[str, str]) -> None:
    read = "SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'"
    assert convert_query(f"{script}\n{read}").settings == kept
    statements = converting.batch_statements([("given.hql", f"{script}\n{read};")], "ops",
                                             "ops.given")
    assert [each.kind for each in statements] == [
        *["setting"] * script.count("SET "), "query"]
