"""A calculation's type, from what it reads (Toolbox 8.2, ticket 08).

A query converted into a Saved table gets each calculated column's type as Hive gives it,
where what the column reads tells it, so its Table reference holds the type, not a guess for
the user to answer. A calculation whose type nothing tells stays a Decision.
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path

import pytest
import test_convert as hive_conversion

import example_database
from sqlglot_composer import (
    AS, FROM, SELECT, UNION_ALL, Column, Statement, Table, average_of, derived, equals,
    fill_null, first_match, hive_function, if_else, mapped, max_of, min_of, onboarding,
    statement, sum_of, unchecked_column,
)
from sqlglot_composer.core.describe import StandIn

project = hive_conversion.project
job_runs = example_database.job_runs

CALCULATED = """SELECT r.job_id,
       COUNT(r.run_id) AS runs,
       COUNT(DISTINCT r.status) AS statuses,
       SUM(r.duration_mins) AS minutes,
       AVG(r.duration_mins) AS average_minutes,
       SUM(r.avg_retry_secs) AS retry_seconds,
       MAX(r.status) AS last_status,
       SUM(CASE WHEN r.status = 'FAILED' THEN 1 ELSE 0 END) AS fails,
       COALESCE(SUM(r.duration_mins), 0) * 50 AS cost_cents,
       SUM(r.duration_mins) / 60 AS hours,
       UPPER(MAX(r.status)) AS shouted,
       CASE WHEN r.job_id = 1 THEN 'one' ELSE 'other' END AS label,
       TRUNC(AVG(r.duration_mins), 1) AS untold
FROM ops.job_runs r
WHERE r.dt = '2026-09-24'
GROUP BY r.job_id
"""
TYPED = {"job_id": "bigint", "runs": "bigint", "statuses": "bigint", "minutes": "bigint",
         "average_minutes": "double", "retry_seconds": "double", "last_status": "string",
         "fails": "bigint", "cost_cents": "bigint", "hours": "double", "shouted": "string",
         "label": "string"}


@pytest.fixture
def code(project: Path) -> str:
    """The table file a Conversion of CALCULATED writes, in a started Project."""
    onboarding.convert("calculated", CALCULATED, query=example_database.query)
    return (project / "tables/mart_dev/calculated.py").read_text(encoding="utf-8")


def test_each_calculation_gets_the_type_hive_gives_it(code: str) -> None:
    given = dict(re.findall(r'^\s*"(\w+)": "([a-z]+)",', code, re.MULTILINE))
    assert {column: given.get(column) for column in TYPED} == TYPED


def test_a_calculation_whose_type_nothing_tells_stays_a_decision(code: str) -> None:
    [decision] = re.findall(r"^COLUMN_\d+_TYPE = .*$", code, re.MULTILINE)
    assert decision.startswith(f"COLUMN_{len(TYPED) + 1}_TYPE") and "untold" in decision


FAILED = equals(job_runs.status, "FAILED")
EACH_RULE = {
    "a smallest value is its column's type": (lambda: min_of(job_runs.duration_mins), "int"),
    "a largest fraction is a double": (lambda: max_of(job_runs.avg_retry_secs), "double"),
    "whole numbers widen to the widest": (
        lambda: if_else(FAILED, job_runs.duration_mins, job_runs.job_id), "bigint"),
    "whole numbers and fractions share a double": (
        lambda: first_match([(FAILED, 1)], otherwise=2.5), "double"),
    "a NULL goes with the other value": (
        lambda: mapped(job_runs.status, {"FAILED": "bad"}, otherwise=None), "string"),
    "fill_null of an untold column is its value's type": (
        lambda: fill_null(hive_function("reverse", job_runs.status), "none"), "string"),
    "a number times a fraction is a double": (lambda: job_runs.duration_mins * 1.5, "double"),
    "True or False is a boolean": (lambda: if_else(FAILED, True, False), "boolean"),
    "a date is a date": (lambda: if_else(FAILED, datetime.date(2026, 9, 24), None), "date"),
    "a whole number past int's range is a bigint": (
        lambda: if_else(FAILED, 2**40, 0), "bigint"),
}


@pytest.mark.parametrize("rule", sorted(EACH_RULE))
def test_each_type_rule_holds(rule: str) -> None:
    calculation, kind = EACH_RULE[rule]
    assert calculation()._type == kind


def test_values_that_share_no_type_leave_it_untold() -> None:
    # Hive 3 has no one type for True and a number (Toolbox 8.10, ticket 10).
    assert if_else(FAILED, True, 1)._type is None


# --- + - * and /, and what is made of them (Toolbox 9, ticket 75) ----------------------------

# The prices of an orders table, its types spelled as a Table reference may spell them.
orders = Table("ops.orders", columns={
    "order_id": "bigint", "price": "decimal(10,2)", "rate": "decimal(10,2)",
    "tax": "DECIMAL(5, 4)", "big": "decimal(38,10)", "whole": "decimal", "qty": "int",
    "packs": "integer", "weight": "double", "size": "double precision", "code": "string",
    "is_open": "boolean", "d1": "date", "d2": "date", "seen_at": "timestamp"})
OPEN = equals(orders.is_open, True)
fees = derived("fees", statement(
    SELECT(orders.price, AS(if_else(OPEN, 1.2, 1.0), "factor")), FROM(orders)))
ARITHMETIC = {
    # GenericUDFOPMultiply: p1 + p2 + 1 digits, s1 + s2 of them a fraction's.
    "two decimals multiplied": (lambda: orders.price * orders.rate, "decimal(21,4)"),
    "decimals of two sizes multiplied": (lambda: orders.price * orders.tax, "decimal(16,6)"),
    # GenericUDFOPNumericPlus and GenericUDFOPNumericMinus: a digit more than the wider.
    "two decimals added": (lambda: orders.price + orders.rate, "decimal(11,2)"),
    "one decimal less another": (lambda: orders.price - orders.rate, "decimal(11,2)"),
    "decimals of two sizes added": (lambda: orders.price + orders.tax, "decimal(13,4)"),
    "a decimal with no sizes is a decimal(10,0)": (
        lambda: orders.price * orders.whole, "decimal(21,2)"),
    # Past 38 digits, adjustPrecScale keeps the whole digits, and at least 6 of the fraction's.
    "a product past 38 digits": (lambda: orders.big * orders.price, "decimal(38,6)"),
    "a sum past 38 digits": (lambda: orders.big + orders.price, "decimal(38,9)"),
    "a product of a product": (
        lambda: orders.price * orders.rate * orders.tax * orders.rate, "decimal(38,10)"),
    "an integer beside an int": (lambda: orders.packs + orders.qty, "int"),
    "a double precision beside an int": (lambda: orders.size * orders.qty, "double"),
    "a whole number divided": (lambda: orders.packs / 2, "double"),
    "a decimal beside a double": (lambda: orders.price * orders.weight, "double"),
    "a decimal divided by a double": (lambda: orders.price / orders.weight, "double"),
    "a decimal beside text": (lambda: orders.price * orders.code, "double"),
    # Hive sizes a whole number typed into the Hive by its own digits, and reads 1.5 typed into
    # it as a decimal(2,1), not a double, wherever in the calculation it is.
    "a decimal beside a typed whole number": (lambda: orders.price * 2, None),
    "a decimal beside a whole number": (lambda: orders.price * orders.qty, None),
    "a decimal beside a typed fraction": (lambda: orders.price * 1.5, None),
    "a decimal beside a typed fraction inside a calculation": (
        lambda: orders.price * if_else(OPEN, 1.2, 1.0), None),
    "a decimal beside a typed fraction of a Derived table": (
        lambda: fees.price * fees.factor, None),
    "a decimal divided by a decimal": (lambda: orders.price / orders.rate, None),
    "one day less another": (lambda: orders.d1 - orders.d2, None),
    "a day less text": (lambda: orders.d1 - "1", None),
    "one time less another": (lambda: orders.seen_at - orders.seen_at, None),
    "True and False added": (lambda: orders.is_open + orders.is_open, None),
    "a sum of an integer": (lambda: sum_of(orders.packs), "bigint"),
    "a sum of a double precision": (lambda: sum_of(orders.size), "double"),
    "an average of an integer": (lambda: average_of(orders.packs), "double"),
    "a largest value of an integer": (lambda: max_of(orders.packs), "int"),
    # GenericUDAFSum: ten more whole digits. GenericUDAFAverage: four more fraction digits.
    "a sum of a decimal": (lambda: sum_of(orders.price), "decimal(20,2)"),
    "a sum of a decimal past 38 digits": (lambda: sum_of(orders.big), "decimal(38,10)"),
    "an average of a decimal": (lambda: average_of(orders.price), "decimal(14,6)"),
    "an average of a decimal past 38 digits": (
        lambda: average_of(orders.big), "decimal(38,10)"),
    "a sum of a decimal filled with 0": (
        lambda: fill_null(sum_of(orders.price), 0), "decimal(20,2)"),
    # What fills the NULLs of a calculation whose type nothing tells doesn't tell it: a
    # rounded decimal, filled with 0, is no int.
    "a rounded decimal filled with 0": (
        lambda: fill_null(hive_function("round", orders.price, 1), 0), None),
    "text read from JSON filled with 0": (
        lambda: fill_null(hive_function("get_json_object", orders.code, "$.a"), 0), None),
    "a sum of a rounded decimal filled with 0": (
        lambda: sum_of(fill_null(hive_function("round", orders.price, 1), 0)), None),
    "an untold division filled with 0": (
        lambda: fill_null(orders.price / orders.rate, 0), None),
    "an int filled with an untold division": (
        lambda: fill_null(orders.qty, orders.price / orders.rate), None),
    # Hive reads 0.0 typed into it as a decimal, so its digits may widen the column's.
    "a decimal filled with a typed fraction": (lambda: fill_null(orders.price, 0.0), None),
    "a sum of a decimal filled with a typed fraction": (
        lambda: fill_null(sum_of(orders.price), 0.0), None),
    "a decimal or else a typed fraction": (lambda: if_else(OPEN, orders.price, 0.0), None),
    "a typed fraction or else a decimal": (
        lambda: first_match([(OPEN, 0.5)], otherwise=orders.price), None),
    "a decimal filled with a typed fraction inside an if_else": (
        lambda: fill_null(orders.price, if_else(OPEN, 1.2, 1.0)), None),
    # A double worked out from no typed fraction is a double, as a table's own column is.
    "a decimal's sum filled with a double's": (
        lambda: fill_null(sum_of(orders.price), sum_of(orders.weight)), "double"),
    "a decimal or else an average of a double": (
        lambda: if_else(OPEN, orders.price, average_of(orders.weight)), "double"),
    "a decimal filled with a double column": (
        lambda: fill_null(orders.price, orders.weight), "double"),
    "an untold calculation filled with True": (
        lambda: fill_null(hive_function("isnull", orders.code), True), "boolean"),
}


@pytest.mark.parametrize("rule", sorted(ARITHMETIC))
def test_arithmetic_gets_the_type_hive_gives_it_or_none(rule: str) -> None:
    calculation, kind = ARITHMETIC[rule]
    assert calculation()._type == kind


def test_a_conversion_writes_hives_types_of_calculations_and_asks_for_the_rest(
        project: Path) -> None:
    onboarding.convert(
        "totals", "SELECT order_id, price * rate AS amount, price + rate AS both_, "
        "d1 - d2 AS gap, COALESCE(SUM(price), 0) AS paid, AVG(price) AS usual, "
        "COALESCE(ROUND(SUM(price), 1), 0) AS rounded FROM ops.orders "
        "GROUP BY order_id, price * rate, price + rate, d1 - d2", query=StandIn(orders))

    code = (project / "tables/mart_dev/totals.py").read_text(encoding="utf-8")
    assert '"amount": "decimal(21,4)"' in code
    assert '"both_": "decimal(11,2)"' in code
    assert '"paid": "decimal(20,2)"' in code
    assert '"usual": "decimal(14,6)"' in code
    assert '"rounded": "decimal(20,1)"' in code
    asked = re.findall(r"^COLUMN_\d+_TYPE = None  # Decision: .*$", code, re.MULTILINE)
    assert [re.search(r'"(\w+)"', line).group(1) for line in asked] == ["gap"]


STACKED = {
    "a whole number beside an untold division": (
        lambda: orders.price / orders.rate, lambda: orders.qty, None),
    "a whole number beside NULL": (
        lambda: orders.qty, lambda: unchecked_column("NULL"), "int"),
    "a double beside an untold division": (
        lambda: orders.price / orders.rate, lambda: orders.weight, "double"),
    "text beside an untold function": (
        lambda: hive_function("reverse", orders.code), lambda: orders.code, "string"),
}


@pytest.mark.parametrize("rule", sorted(STACKED))
def test_a_stacked_column_is_told_only_where_an_untold_one_cant_change_it(rule: str) -> None:
    first, second, kind = STACKED[rule]

    def rows(amount: Column) -> Statement:
        return statement(SELECT(AS(amount, "amount")), FROM(orders))

    stacked = derived("stacked", UNION_ALL(rows(first()), rows(second())))
    assert stacked.amount._type == kind
