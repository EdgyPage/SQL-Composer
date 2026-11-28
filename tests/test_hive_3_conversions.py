"""Hive 3's implicit conversions, as Hive 3.1.3 makes them (Toolbox 8.10, ticket 10).

The Toolbox runs what Hive 3.1.3 runs, types a result as Hive 3.1.3 types it, and refuses only
what Hive 3.1.3 refuses at its default settings (hive.strict.checks.type.safety=true). The
research behind it, Hive 3.1.3's source read case by case, is the ticket's. A CASE's values,
a COALESCE and stacked Statements get Hive's common type; text in arithmetic is read as a
double; and a comparison of a bigint with text Hive can't narrow to a bigint is refused, as
Hive refuses it.
"""

from __future__ import annotations

import datetime
from collections.abc import Callable

import pytest

import example_database
from example_database import job_runs, jobs, region_costs
from sqlglot_composer import (
    AS,
    FROM,
    GROUP_BY,
    INSERT_OVERWRITE,
    JOIN,
    SELECT,
    UNION_ALL,
    WHERE,
    Column,
    Condition,
    Statement,
    Table,
    average_of,
    between,
    equals,
    fill_null,
    first_match,
    is_in,
    less_than,
    mapped,
    not_equals,
    run_query,
    statement,
    sum_of,
    to_hive,
)

FAILED = equals(job_runs.status, "FAILED")
ONE_DAY = WHERE(equals(job_runs.dt, "2026-09-24"))


def output_types(s: Statement) -> dict[str, str | None]:
    """Each column a Statement gives, and its type."""
    return {name: column._type for column, name in s._outputs}


# --- 1. A CASE whose values mix a number and text -------------------------------------------


def test_a_case_of_a_number_and_text_is_a_string_column() -> None:
    # Hive's common type of an int and a string, for a CASE's values, is string.
    case = first_match([(FAILED, 1), (equals(job_runs.status, "TEST"), "x")], otherwise=0)
    assert repr(case) == ("CASE WHEN job_runs.status = 'FAILED' THEN 1 WHEN job_runs.status = "
                          "'TEST' THEN 'x' ELSE 0 END")
    assert case._type == "string"
    assert mapped(job_runs.status, {"FAILED": 1, "TEST": "x"})._type == "string"


def test_a_case_on_a_column_takes_keys_of_a_number_and_text() -> None:
    # CASE job_id WHEN '3' ... WHEN 4 runs in Hive: its keys and its column get one type.
    case = mapped(job_runs.job_id, {"3": "three", 4: "four"})
    assert repr(case) == "CASE job_runs.job_id WHEN '3' THEN 'three' WHEN 4 THEN 'four' END"


@pytest.mark.parametrize(("value", "otherwise", "named"), [
    (True, 0, "True, True or False, and 0, a number"),
    (job_runs.duration_mins, datetime.date(2026, 9, 24),
     "job_runs.duration_mins, an int column, and datetime.date(2026, 9, 24), a date"),
], ids=["a_boolean_and_a_number", "a_number_and_a_date"])
def test_a_case_of_values_hive_gives_no_one_type_is_refused(
        value: object, otherwise: object, named: str) -> None:
    with pytest.raises(TypeError) as refused:
        first_match([(FAILED, value)], otherwise=otherwise)
    said = str(refused.value)
    assert named in said
    assert "but has no one type for these two" in said


# --- 2. Types Hive 3 gives, where the Toolbox wrote another silently -------------------------


@pytest.mark.parametrize(("calculation", "kind"), [
    (lambda: fill_null(job_runs.job_id, "x"), "string"),
    (lambda: fill_null(job_runs.job_id, 2.5), "double"),
    (lambda: fill_null(job_runs.duration_mins, job_runs.job_id), "bigint"),
    (lambda: job_runs.status + 1, "double"),
    (lambda: sum_of(job_runs.status), "double"),
    (lambda: average_of(job_runs.status), "double"),
], ids=["coalesce_of_a_bigint_and_text", "coalesce_of_a_bigint_and_a_fraction",
        "coalesce_of_an_int_and_a_bigint", "a_string_column_plus_a_number",
        "the_sum_of_a_string_column", "the_average_of_a_string_column"])
def test_a_calculation_gets_the_type_hive_3_gives_it(calculation: Callable[[], Column],
                                                     kind: str) -> None:
    # A dev table made with any other type turns 'x' into NULL, or 2.5 into 2.
    assert calculation()._type == kind


def test_a_column_stacked_from_an_int_and_a_bigint_is_a_bigint() -> None:
    stacked = UNION_ALL(
        statement(SELECT(AS(job_runs.duration_mins, "n")), FROM(job_runs), ONE_DAY),
        statement(SELECT(AS(job_runs.job_id, "n")), FROM(job_runs), ONE_DAY))
    assert output_types(stacked) == {"n": "bigint"}


def test_text_added_up_or_in_arithmetic_is_read_as_a_number_on_the_example_database() -> None:
    found = run_query(statement(
        SELECT(region_costs.dt, AS(region_costs.dt + 1, "next"),
               AS(sum_of(region_costs.dt), "total")),
        FROM(region_costs), WHERE(equals(region_costs.dt, "20260911")),
        GROUP_BY(region_costs.dt)), example_database.query)
    assert list(found["next"]) == [20260912.0]
    assert list(found["total"]) == [20260911.0 * 3]


# --- 3. Text in arithmetic -------------------------------------------------------------------


def test_text_that_reads_as_a_number_in_arithmetic_is_a_double_written_as_given() -> None:
    plus = job_runs.job_id + "1"
    assert repr(plus) == "job_runs.job_id + '1'"
    assert plus._type == "double"
    twice = "2" * job_runs.duration_mins
    assert repr(twice) == "'2' * job_runs.duration_mins"
    assert twice._type == "double"


def test_text_in_arithmetic_gives_hives_numbers_on_the_example_database() -> None:
    found = run_query(statement(
        SELECT(AS(job_runs.job_id + "1", "plus"), AS("2" * job_runs.duration_mins, "twice"),
               job_runs.duration_mins),
        FROM(job_runs),
        WHERE(equals(job_runs.dt, "2026-09-24"), equals(job_runs.job_id, 3))),
        example_database.query)
    assert list(found["plus"]) == [4.0]
    assert list(found["twice"]) == [2.0 * found["duration_mins"][0]]


def test_text_that_reads_as_no_number_in_arithmetic_is_refused() -> None:
    # Hive reads it as NULL, so every row would get NULL.
    with pytest.raises(TypeError) as refused:
        job_runs.duration_mins + "a"
    said = str(refused.value)
    assert "+ was used with 'a'" in said
    assert "would read 'a', which isn't a number, as NULL" in said


# --- 4. A number in a string partition's spec -----------------------------------------------


def test_a_number_names_a_partition_of_a_string_partition_column() -> None:
    # Hive writes PARTITION (dt=20260924) into the Partition dt=20260924, as text.
    saved = Table("mart.saved", columns={"job_id": "bigint", "dt": "string"},
                  partitioned_by=["dt"], location="/data/mart.db/saved")
    write = statement(INSERT_OVERWRITE(saved, partition={"dt": 20260924}),
                      SELECT(job_runs.job_id), FROM(job_runs), ONE_DAY)
    assert "INSERT OVERWRITE TABLE mart.saved PARTITION(dt = 20260924)" in to_hive(write)


# --- 5. A date stacked on a timestamp ---------------------------------------------------------

TYPED = Table("ops.typed", columns={"day": "date", "at": "timestamp", "n": "int",
                                    "label": "string", "dt": "string"}, partitioned_by=["dt"])
TYPED_DAY = WHERE(equals(TYPED.dt, "2026-09-24"))


def test_a_date_stacked_on_a_timestamp_is_a_timestamp() -> None:
    stacked = UNION_ALL(statement(SELECT(AS(TYPED.day, "when")), FROM(TYPED), TYPED_DAY),
                        statement(SELECT(AS(TYPED.at, "when")), FROM(TYPED), TYPED_DAY))
    assert output_types(stacked) == {"when": "timestamp"}


@pytest.mark.parametrize(("first", "second"), [
    (TYPED.n, TYPED.label), (TYPED.day, TYPED.label), (TYPED.n, TYPED.day)],
    ids=["a_number_and_text", "a_date_and_text", "a_number_and_a_date"])
def test_a_column_stacked_from_kinds_hive_3_wont_stack_is_refused(first: Column,
                                                                  second: Column) -> None:
    with pytest.raises(ValueError) as refused:
        UNION_ALL(statement(SELECT(AS(first, "c")), FROM(TYPED), TYPED_DAY),
                  statement(SELECT(AS(second, "c")), FROM(TYPED), TYPED_DAY))
    assert "Schema of both sides of union should match" in str(refused.value)


# --- 6. Ticket 09 narrowed to what Hive 3 runs ------------------------------------------------

UNSAFE = "Unsafe compares between different types are disabled"


@pytest.mark.parametrize("make", [
    lambda: equals(job_runs.job_id, "3"),
    lambda: equals(job_runs.duration_mins, "2.5"),
    lambda: less_than(job_runs.duration_mins, "1e3"),
    lambda: is_in(job_runs.job_id, ["2.5"]),
    lambda: between(job_runs.job_id, "2.5", 3),
    lambda: mapped(job_runs.job_id, {"2.5": "two and a half"}),
    lambda: equals(job_runs.status, 1),
    lambda: equals(job_runs.status, 2.5),
    lambda: equals(job_runs.duration_mins, job_runs.status),
], ids=["bigint_equals_its_number", "int_equals_a_fraction",
        "int_less_than_an_exponent", "bigint_in_a_fraction", "bigint_between_a_fraction",
        "a_case_key_of_a_fraction", "string_equals_an_int", "string_equals_a_fraction",
        "an_int_column_equals_a_string_column"])
def test_a_comparison_hive_3_runs_builds(make: Callable[[], object]) -> None:
    make()


@pytest.mark.parametrize("make", [
    lambda: equals(job_runs.job_id, "2.5"),
    lambda: equals(job_runs.job_id, "3.0"),
    lambda: not_equals(job_runs.job_id, "1e3"),
    lambda: less_than(job_runs.job_id, " 3"),
    lambda: equals(job_runs.status, 10_000_000_000),
    lambda: equals(job_runs.job_id, job_runs.status),
    lambda: JOIN(jobs, ON=equals(job_runs.status, jobs.job_id)),
], ids=["bigint_equals_a_fraction", "bigint_equals_a_whole_fraction",
        "bigint_not_equals_an_exponent", "bigint_less_than_spaced_text",
        "string_equals_a_bigint", "a_bigint_column_equals_a_string_column",
        "a_join_of_a_string_column_on_a_bigint_column"])
def test_a_comparison_hive_3_refuses_as_unsafe_is_refused_with_its_reason(
        make: Callable[[], object]) -> None:
    with pytest.raises(TypeError) as refused:
        make()
    assert UNSAFE in str(refused.value)


@pytest.mark.parametrize("make", [
    lambda: equals(job_runs.job_id, " 3"),
    lambda: equals(job_runs.duration_mins, " 30"),
    lambda: equals(job_runs.duration_mins, "30 "),
], ids=["bigint_equals_spaced_text", "int_equals_spaced_text", "int_equals_text_spaced_after"])
def test_an_equals_of_a_whole_number_column_and_spaced_text_is_refused(
        make: Callable[[], object]) -> None:
    # Hive 3 makes the = false, since ' 3' is no whole number and no number as Java writes
    # one: it would match no row, so it is refused as "one" is.
    with pytest.raises(TypeError) as refused:
        make()
    said = str(refused.value)
    assert "so the comparison would match no row" in said
    assert UNSAFE not in said


def test_a_whole_number_column_equal_to_text_matches_as_hive_3_on_the_example_database(
        ) -> None:
    def rows_of(condition: Condition) -> list[int]:
        found = run_query(statement(SELECT(job_runs.run_id),
                                    FROM(job_runs, reads_all_partitions=True),
                                    WHERE(condition)), example_database.query)
        return list(found["run_id"])
    assert rows_of(equals(job_runs.duration_mins, 30)) != []
    assert rows_of(equals(job_runs.duration_mins, "30")) == rows_of(
        equals(job_runs.duration_mins, 30))
    assert rows_of(equals(job_runs.duration_mins, "30.0")) == rows_of(
        equals(job_runs.duration_mins, 30))
