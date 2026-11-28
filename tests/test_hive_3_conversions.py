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

import pytest

from example_database import job_runs
from sqlglot_composer import (
    equals,
    first_match,
    mapped,
)

FAILED = equals(job_runs.status, "FAILED")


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
    assert "Hive has no one type for them" in said
