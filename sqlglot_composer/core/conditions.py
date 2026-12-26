"""Conditions: the tests that go in WHERE, HAVING and JOIN's ON=.

Each condition is a named function, never a Python operator: `equals(job_runs.status,
"FAILED")`, not `job_runs.status == "FAILED"`. Every one comes with its own opposite, so there
is no `not_(...)`. Values are escaped by the Toolbox, so any string is safe to pass.
"""

from __future__ import annotations

import datetime
import zoneinfo
from collections.abc import Iterator
from contextlib import contextmanager
from typing import NoReturn

from .refusals import (
    guard_none_in_condition,
    is_count,
    refuse,
)
from .run_values import as_day
from .tables import (
    Column,
    check_compare_is_safe,
    literal,
    made_by,
    python_text,
    type_family,
)
from .script_tags import is_built_of_values, is_filled_in_later
from ..sql_builder.core.trees import Node, combined, has_aggregate
from ..sql_builder.core.writing import hive_text


def today(utc_offset_hours: float = 0) -> datetime.date:
    """Today's date in UTC, or utc_offset_hours from it.

    >>> today(utc_offset_hours=-6) <= today() <= today(utc_offset_hours=14)
    True

    In UTC, it is the day last_n_days counts back from. Write utc_offset_hours=-6 for a
    warehouse that keeps its days six hours behind UTC, such as Central Standard Time, or 5.5
    for India's: the offset stays as given all year, as no zone's name is read. It is the
    usual start of a Run value's function, which works out a day each time a table is
    written, such as today(utc_offset_hours=-6) - datetime.timedelta(days=1) for yesterday
    where the warehouse is. today_in gives the day on a named zone's clock instead, right
    across each change of clocks. Inside as_of, it gives as_of's day.
    """
    if isinstance(utc_offset_hours, bool) or not isinstance(utc_offset_hours, (int, float)) \
            or not -24 < utc_offset_hours < 24:
        refuse(
            what=f"today(utc_offset_hours={utc_offset_hours!r}) isn't an offset from UTC.",
            why="It gives the date that many hours from UTC.",
            fix="Give a number of hours between -24 and 24, such as -6 or 5.5.",
            error=ValueError,
        )
    if _DAYS_RUN_AS_OF:
        return _DAYS_RUN_AS_OF[-1]
    return (utc_now() + datetime.timedelta(hours=utc_offset_hours)).date()


def today_in(zone: str) -> datetime.date:
    """Today's date on a named zone's clock, such as "America/Chicago".

    >>> today_in("Pacific/Kiritimati") >= today_in("America/Chicago")
    True

    The zone is read from Python's zoneinfo, with the tzdata package the Toolbox's
    requirements install, so the day is right across each change of clocks, where
    today(utc_offset_hours=-6) keeps one offset all year.
    It is the usual end of a catch-up loop's days, and the start of a Run value's function,
    such as today_in("America/Chicago") - datetime.timedelta(days=1) for yesterday there.
    Inside as_of, it gives as_of's day.

    It refuses a zone it doesn't know, naming it.
    """
    try:
        clock = zoneinfo.ZoneInfo(zone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError, TypeError):
        refuse(
            what=f"today_in was given {zone!r}, which isn't a zone's name.",
            why="It reads today on that zone's clock, by its name in the tz database.",
            fix="Give a zone's name, such as \"America/Chicago\" or \"Europe/London\".",
            error=ValueError,
        )
    if _DAYS_RUN_AS_OF:
        return _DAYS_RUN_AS_OF[-1]
    return utc_now().astimezone(clock).date()


def days_between(first_day: datetime.date | int | str,
                 last_day: datetime.date | int | str) -> list[datetime.date]:
    """Each day from first_day to last_day, both included, as datetime.dates.

    >>> days_between("2026-09-23", 20260925)
    [datetime.date(2026, 9, 23), datetime.date(2026, 9, 24), datetime.date(2026, 9, 25)]

    Each day is read by as_day, so it may be a date, digits or text. The list is empty when
    first_day is after last_day. A catch-up loop, a for loop over days such as those a
    Scheduled run missed, runs its writes once for each of them:

        from sqlglot_composer import as_of, days_between, earliest_partition, today_in
        from tables.ops.job_runs import job_runs
        from warehouse import query

        first = earliest_partition(job_runs.dt, query)
        for day in days_between(first, today_in("America/Chicago")):
            with as_of(day):
                ...  # each write here runs as of day
    """
    first, last = as_day(first_day), as_day(last_day)
    return [first + datetime.timedelta(days=step) for step in range((last - first).days + 1)]


# While as_of runs, its day, which today() and today_in() give whatever their offset or zone:
# only the run's today changes, never the logic. A catch-up loop runs each of its days this way.
_DAYS_RUN_AS_OF: list[datetime.date] = []


@contextmanager
def as_of(day: datetime.date | int | str) -> Iterator[None]:
    """Used as `with as_of(day):`, today() and today_in() give day inside the block.

    >>> with as_of("2026-09-01"):
    ...     today()
    datetime.date(2026, 9, 1)

    The day is read by as_day. Each Run value's function that starts from today() or
    today_in() counts from that day, and so does last_n_days. A catch-up loop runs each of its
    days this way. An as_of inside another gives its own day until it ends.
    """
    _DAYS_RUN_AS_OF.append(as_day(day))
    try:
        yield
    finally:
        _DAYS_RUN_AS_OF.pop()



def utc_now() -> datetime.datetime:
    """The time now, in UTC, which today counts from. The tests replace it with a fixed
    time."""
    return datetime.datetime.now(datetime.timezone.utc)


class Condition:
    """A test on rows, for WHERE, HAVING or ON=: the condition functions give one back.

    >>> equals(job_runs.status, "FAILED")
    job_runs.status = 'FAILED'

    Combine several with all_of(...) or any_of(...). Write the name in a type hint, to say
    that a function of yours gives back a Condition:

    >>> def failed(status: Column) -> Condition:
    ...     return equals(status, "FAILED")
    >>> failed(job_runs.status)
    job_runs.status = 'FAILED'
    """

    def __init__(self, tree: Node, *, bounds: frozenset[tuple[str, str]] = frozenset(),
                 keeps_unmatched: frozenset[str] = frozenset()) -> None:
        self._tree = tree
        # The (table alias, column) pairs this condition holds to values, such as
        # equals(dt, ...) or between(dt, ...): the read limit counts a partition column among
        # them as bounding its table's Partitions.
        self._bounds = bounds
        # The tables whose rows with no match this condition keeps, as is_null(...) of one of
        # their columns does, so LEFT_JOIN allows it in WHERE.
        self._keeps_unmatched = keeps_unmatched
        self._aggregate = has_aggregate(tree)

    def __repr__(self) -> str:
        return hive_text(self._tree)

    def _tables(self) -> set[str]:
        return {column.table for column in self._tree.find_all("Column") if column.table}

    def __and__(self, other: object) -> NoReturn:
        _refuse_combining("&", "all_of(...), or separate conditions in WHERE(...)")

    __rand__ = __and__

    def __or__(self, other: object) -> NoReturn:
        _refuse_combining("|", "any_of(...)")

    __ror__ = __or__

    def __invert__(self) -> NoReturn:
        _refuse_combining("~", "the opposite condition, such as not_equals(...)")

    def __bool__(self) -> NoReturn:
        _refuse_combining("if, and, or or not", "all_of(...) or any_of(...)")


def _refuse_combining(symbol: str, instead: str) -> NoReturn:
    """Refuse a condition used with Python's `symbol`, naming the function to use `instead`."""
    refuse(
        what=f"A condition was used with Python's {symbol}.",
        why="Python would combine the Python objects, not the conditions, and the result "
        "would not mean what you wrote.",
        fix=f"Use {instead}.",
    )


def _condition_column(column: object, call: str) -> Column:
    """The column a condition tests; it refuses anything else."""
    if isinstance(column, Column):
        return column
    fix = ("Pass the column as an attribute of its Table reference, such as "
           "equals(job_runs.status, \"FAILED\").")
    function = call.split("(")[0]
    if isinstance(column, str) and function in _COMPARING:
        # Most often a name given with AS, tested in HAVING, which works before SELECT names.
        fix += (f" If {python_text(column)} is a name you gave with AS, write the calculation "
                f"itself in its place, as in {function}(count_rows(), ...) for "
                f"AS(count_rows(), {python_text(column)}): WHERE and HAVING are worked out "
                "before SELECT names anything.")
    refuse(
        what=f"{call} was given {column!r} where a column goes.",
        why="A condition tests a column of a table, such as job_runs.status, or a "
        "calculation, such as count_rows().",
        fix=fix,
        given=column, call=call,
    )


# The conditions that compare a column with a value, where a calculation can go too.
_COMPARING = ("equals", "not_equals", "at_least", "at_most", "more_than", "less_than",
              "between")


def _bounds_of(column: Column) -> frozenset[tuple[str, str]]:
    """(table alias, column name) of a column a condition holds to values, for its _bounds;
    none for a column made by a calculation, which has no table."""
    if column._table is None or column._tree.kind != "Column":
        return frozenset()
    return frozenset([(column._table._alias, column._name)])


def _comparison(name: str, kind: str, column: object, value: object,
                bounds: bool = True) -> Condition:
    """A comparison of a column with one value. `bounds` says whether it holds the column to
    some values, as at_least(...) does and not_equals(...) doesn't."""
    call = f"{name}({python_text(column)}, ...)"
    column = _condition_column(column, call)
    if value is None:
        guard_none_in_condition(f"{name}({python_text(column)}, None)")
    if isinstance(value, Column) and not is_built_of_values(value):
        check_compare_is_safe(column, value, call)
    use = "equals" if kind == "EQ" else "comparison"
    tree = Node(kind, this=column._tree.copy(),
                expression=literal(value, call=call, column=column, use=use))
    made_by(tree, name, column, value)
    # A Script tag, or a day moved from one, is a value, as a plain one is; any other Column
    # holds nothing to a value.
    if not bounds or (isinstance(value, Column) and not is_built_of_values(value)):
        return Condition(tree)
    return Condition(tree, bounds=_bounds_of(column))


def equals(column: Column,
           value: str | int | float | bool | datetime.date | Column) -> Condition:
    """Rows where the column equals the value.

    >>> equals(job_runs.status, "FAILED")
    job_runs.status = 'FAILED'
    >>> equals(job_runs.status, "O'Brien")
    job_runs.status = 'O\\'Brien'

    Hive compares a number column with text by reading the text as a number, so text that
    reads as one is written as you gave it, and matches the rows of that number:

    >>> equals(job_runs.job_id, "3")
    job_runs.job_id = '3'

    Text that reads as no number, such as "one", is refused, since Hive reads it as NULL. A
    string column may be compared with a number the same way, Hive reading each row's text as
    a number, so it matches the rows whose text reads as that number:

    >>> equals(job_runs.status, 1)
    job_runs.status = 1

    Text beside a number column is read as a number, so equals(job_runs.job_id, "3") is fine.
    Three such compares Hive 3 refuses, at the warehouse's default settings, and so does the
    Toolbox, since Hive 3 would compare both sides as doubles, and a bigint can lose its last
    digits as a double:

    - a bigint column with text that isn't written as a whole number, such as "2.5" or "3.0":
      pass the number itself, as in equals(job_runs.job_id, 3). This is for a bigint column
      only: beside an int column, such as job_runs.duration_mins, a double holds every value
      exactly, so equals(job_runs.duration_mins, "2.5") runs, and matches no row;
    - a string column with a whole number bigger than an int holds, 2147483647 (about 2.1
      billion), such as 10000000000: pass it as text, "10000000000";
    - a bigint column with a string column, as in equals(job_runs.job_id, job_runs.status):
      where the text column holds whole numbers, turn it into a bigint with a CAST, written
      by hand, as in unchecked_condition("{number} = CAST({text} AS BIGINT)",
      number=job_runs.job_id, text=job_runs.status).

    To find missing values use
    is_null(column): equals(column, None) is refused, because in SQL nothing equals NULL.
    """
    return _comparison("equals", "EQ", column, value)


def not_equals(column: Column,
               value: str | int | float | bool | datetime.date | Column) -> Condition:
    """Rows where the column differs from the value; rows where it is NULL drop out.

    >>> not_equals(job_runs.status, "TEST")
    job_runs.status <> 'TEST'

    Unlike pandas' !=, SQL's <> leaves out rows where the column is NULL. To keep them, use
    any_of(not_equals(column, value), is_null(column)).
    """
    return _comparison("not_equals", "NEQ", column, value, bounds=False)


def at_least(column: Column,
             value: str | int | float | bool | datetime.date | Column) -> Condition:
    """Rows where the column is greater than or equal to the value (>=).

    >>> at_least(job_runs.duration_mins, 30)
    job_runs.duration_mins >= 30
    """
    return _comparison("at_least", "GTE", column, value)


def at_most(column: Column,
            value: str | int | float | bool | datetime.date | Column) -> Condition:
    """Rows where the column is less than or equal to the value (<=).

    >>> at_most(job_runs.duration_mins, 30)
    job_runs.duration_mins <= 30
    """
    return _comparison("at_most", "LTE", column, value)


def more_than(column: Column,
              value: str | int | float | bool | datetime.date | Column) -> Condition:
    """Rows where the column is strictly greater than the value (>).

    >>> more_than(job_runs.duration_mins, 30)
    job_runs.duration_mins > 30
    """
    return _comparison("more_than", "GT", column, value)


def less_than(column: Column,
              value: str | int | float | bool | datetime.date | Column) -> Condition:
    """Rows where the column is strictly less than the value (<).

    >>> less_than(job_runs.duration_mins, 30)
    job_runs.duration_mins < 30
    """
    return _comparison("less_than", "LT", column, value)


def between(column: Column, low: str | int | float | bool | datetime.date | Column,
            high: str | int | float | bool | datetime.date | Column) -> Condition:
    """Rows where the column is from low to high, both ends included.

    >>> between(job_runs.dt, "2026-09-01", "2026-09-24")
    job_runs.dt BETWEEN '2026-09-01' AND '2026-09-24'

    On a partition column, such as a day, this is the usual way to bound the Partitions a
    Statement reads.
    """
    call = f"between({python_text(column)}, ...)"
    column = _condition_column(column, call)
    if low is None or high is None:
        guard_none_in_condition(f"between({python_text(column)}, {low!r}, {high!r})")
    tree = Node(
        "Between",
        this=column._tree.copy(),
        low=literal(low, call=call, column=column, position="the low end"),
        high=literal(high, call=call, column=column, position="the high end"),
    )
    made_by(tree, "between", column, low, high)
    ends = [end for end in (low, high) if isinstance(end, Column)]
    if ends:
        # Ends built of values alone, such as date_sub(PERIOD_END, 14) and PERIOD_END, still
        # bound the column, though only Hive knows which comes first.
        if all(is_built_of_values(end) for end in ends):
            return Condition(tree, bounds=_bounds_of(column))
        return Condition(tree)
    if _is_comparable_pair(low, high) and low > high:
        refuse(
            what=f"between({python_text(column)}, {low!r}, {high!r}) starts after it ends.",
            why="No value is both at least the first and at most the second, so this would "
            "match nothing.",
            fix="Put the lower value first.",
            error=ValueError,
        )
    return Condition(tree, bounds=_bounds_of(column))


def _is_comparable_pair(low: object, high: object) -> bool:
    """Whether between's two ends compare as Hive compares them: two numbers, two dates, or
    two strings, which Hive compares as text, as Python does."""
    if isinstance(low, bool) or isinstance(high, bool):
        return False
    if any(isinstance(end, str) and is_filled_in_later(end) for end in (low, high)):
        return False
    for kind in (int, float, datetime.date, str):
        if isinstance(low, kind) and isinstance(high, kind):
            return True
    return False


def last_n_days(column: Column, n: int) -> Condition:
    """Rows from the n days before today; today itself isn't included.

    >>> last_n_days(job_runs.dt, 7)
    job_runs.dt BETWEEN '2026-09-18' AND '2026-09-24'

    The dates are worked out when the condition is made, and written into the Hive as
    yyyy-MM-dd, so the days a Statement reads are there to see. last_n_days(job_runs.dt, 1)
    is yesterday. It works on any column of dates, a partition column or not.
    """
    call = f"last_n_days({python_text(column)}, {n!r})"
    column = _condition_column(column, call)
    if not is_count(n):
        refuse(
            what=f"{call}: n must be a whole number of days, 1 or more.",
            why="It counts back that many days from yesterday.",
            fix="Use a number such as last_n_days(job_runs.dt, 7).",
            error=ValueError,
        )
    last = today() - datetime.timedelta(days=1)
    first = today() - datetime.timedelta(days=n)
    if type_family(column._type) == "timestamp":
        tree = combined("And", [
            Node("GTE", this=column._tree.copy(), expression=literal(first, call=call)),
            Node("LT", this=column._tree.copy(), expression=literal(today(), call=call)),
        ])
    elif first == last:
        tree = Node("EQ", this=column._tree.copy(), expression=literal(first, call=call,
                                                                         column=column))
    else:
        tree = Node(
            "Between",
            this=column._tree.copy(),
            low=literal(first, call=call, column=column),
            high=literal(last, call=call, column=column),
        )
    made_by(tree, "last_n_days", column, n)
    return Condition(tree, bounds=_bounds_of(column))


def _value_list(values: object, call: str) -> list[object]:
    """is_in's or is_not_in's values as a list, a set's sorted; it refuses anything that isn't
    a list of them, and an empty one."""
    if isinstance(values, (str, bytes, dict)) or not hasattr(values, "__iter__"):
        refuse(
            what=f"{call} was given {values!r} where a list of values goes.",
            why="It tests the column against each value in a list.",
            fix='Pass a list, such as is_in(job_runs.status, ["FAILED", "TEST"]).',
        )
    if isinstance(values, (set, frozenset)):
        values = sorted(values, key=repr)
    values = list(values)
    if not values:
        refuse(
            what=f"{call} was given an empty list.",
            why="No value is in an empty list, so this would match nothing.",
            fix="Check the list before building the Statement.",
            error=ValueError,
        )
    return values


def _in_list(name: str, column: object, values: object, negated: bool) -> Condition:
    """The column IN the values, or NOT IN them when `negated`, made by the function `name`."""
    call = f"{name}({python_text(column)}, ...)"
    column = _condition_column(column, call)
    values = _value_list(values, call)
    if any(value is None for value in values):
        guard_none_in_condition(f"{name}({python_text(column)}, [..., None, ...])")
    items = [
        literal(value, call=call, column=column, position=f"item {number}")
        for number, value in enumerate(values, start=1)
    ]
    tree = Node("In", this=column._tree.copy(), expressions=items)
    if negated:
        tree = Node("Not", this=tree)
    made_by(tree, name, column, values)
    return Condition(tree, bounds=frozenset() if negated else _bounds_of(column))


def is_in(column: Column, values: list[str | int | float | bool | datetime.date]) -> Condition:
    """Rows where the column is one of the values in a list.

    >>> is_in(job_runs.status, ["FAILED", "TEST"])
    job_runs.status IN ('FAILED', 'TEST')
    """
    return _in_list("is_in", column, values, negated=False)


def is_not_in(column: Column,
              values: list[str | int | float | bool | datetime.date]) -> Condition:
    """Rows where the column is none of the values; rows where it is NULL drop out.

    >>> is_not_in(job_runs.status, ["TEST"])
    NOT job_runs.status IN ('TEST')

    A None in the list is refused: in SQL it would make the whole test match nothing.
    """
    return _in_list("is_not_in", column, values, negated=True)


def is_null(column: Column) -> Condition:
    """Rows where the column has no value (NULL).

    >>> is_null(job_runs.status)
    job_runs.status IS NULL
    """
    column = _condition_column(column, "is_null(...)")
    tree = Node("Is", this=column._tree.copy(), expression=Node("Null"))
    # A table's row with no match has NULL in every column, so is_null of one keeps it.
    keeps = frozenset([column._tree.table]) if column._tree.kind == "Column" else frozenset()
    return Condition(made_by(tree, "is_null", column), keeps_unmatched=keeps)


def is_not_null(column: Column) -> Condition:
    """Rows where the column has a value (is not NULL).

    >>> is_not_null(job_runs.status)
    NOT job_runs.status IS NULL
    """
    column = _condition_column(column, "is_not_null(...)")
    tree = Node("Not", this=Node("Is", this=column._tree.copy(), expression=Node("Null")))
    return Condition(made_by(tree, "is_not_null", column))


def _like_condition(name: str, column: object, text: object, before: str,
                    after: str) -> Condition:
    """A LIKE of the column with `text`, its % and _ escaped, between `before` and `after`:
    the % that matches any run of characters on that side."""
    call = f"{name}({python_text(column)}, {text!r})"
    column = _condition_column(column, call)
    if not isinstance(text, str):
        refuse(
            what=f"{call} needs a string to look for.",
            why="It looks for text inside a text column.",
            fix=f'Pass a string, such as {name}(jobs.job_name, "sync").',
        )
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    tree = Node("Like", this=column._tree.copy(),
                expression=literal(f"{before}{escaped}{after}", call=call))
    return Condition(made_by(tree, name, column, text))


def contains(column: Column, text: str) -> Condition:
    """Rows where the column contains your text, a % or _ in it matched as % or _.

    >>> contains(jobs.job_name, "sync")
    jobs.job_name LIKE '%sync%'
    >>> contains(jobs.job_name, "a_b")
    jobs.job_name LIKE '%a\\\\_b%'

    It writes SQL's LIKE, which reads % as any run of characters and _ as any one character.
    So the Hive puts a backslash before each % or _ of your own text, for it to match just
    itself, and writes that backslash as \\\\ inside the quotes.
    """
    return _like_condition("contains", column, text, before="%", after="%")


def starts_with(column: Column, text: str) -> Condition:
    """Rows where the column starts with your text, a % or _ in it matched as % or _.

    >>> starts_with(jobs.job_name, "invoice_")
    jobs.job_name LIKE 'invoice\\\\_%'

    As in contains(...), a backslash before your own % or _ makes LIKE match it as itself.
    """
    return _like_condition("starts_with", column, text, before="", after="%")


def conditions_in(items: list[object] | tuple[object, ...], call: str,
                  why: str = "It combines conditions made by functions such as equals(...).",
                  none_why: str = "It combines one or more conditions.",
                  none_fix: str = "Pass at least one condition.") -> list[Condition]:
    """The conditions `call` was given, lists opened; it refuses anything else, and a list
    with none. `why` says what `call` does with them, as any_of(...) does by default;
    `none_why` and `none_fix` say why it needs one, and what to pass."""
    found = []
    for item in items:
        if isinstance(item, (list, tuple)):
            found.extend(conditions_in(item, call, why, none_why, none_fix))
        elif isinstance(item, Condition):
            found.append(item)
        elif getattr(getattr(item, "_tree", None), "kind", None) == "Unchecked":
            # unchecked_column(...) where a condition goes: the same text and columns make one
            # with unchecked_condition(...).
            instead = item._tree.meta["call"].replace("unchecked_column(",
                                                      "unchecked_condition(", 1)
            refuse(
                what=f"{call} was given {item!r}, made by unchecked_column(...), which gives a "
                "column, not a condition.",
                why=why,
                fix=f"Write a condition by hand with unchecked_condition(...): {instead}.",
                given=item, call=call,
            )
        else:
            refuse(
                what=f"{call} was given {item!r}, which isn't a condition.",
                why=why,
                fix="Pass conditions, such as equals(job_runs.status, \"FAILED\").",
                given=item, call=call,
            )
    if not found:
        refuse(what=f"{call} was given no conditions.", why=none_why, fix=none_fix)
    return found


def any_of(*conditions: Condition | list[Condition]) -> Condition:
    """Rows where at least one of the conditions holds (OR); takes a list too.

    >>> any_of(equals(job_runs.status, "FAILED"), is_null(job_runs.status))
    job_runs.status = 'FAILED' OR job_runs.status IS NULL
    """
    found = conditions_in(conditions, "any_of(...)")
    # A column is held to values by OR only when every part holds it.
    bounds = frozenset.intersection(*(condition._bounds for condition in found))
    tree = combined("Or", [condition._tree.copy() for condition in found])
    # Any one part that keeps a table's rows with no match keeps them for the whole.
    keeps = frozenset().union(*(condition._keeps_unmatched for condition in found))
    return Condition(made_by(tree, "any_of", *found), bounds=bounds, keeps_unmatched=keeps)


def all_of(*conditions: Condition | list[Condition]) -> Condition:
    """Rows where every one of the conditions holds (AND), for use inside any_of.

    >>> any_of(all_of(equals(jobs.team, "finance"), equals(jobs.region, "PAR")),
    ...        equals(jobs.team, "data"))
    (jobs.team = 'finance' AND jobs.region = 'PAR') OR jobs.team = 'data'

    WHERE(...) already joins its conditions with AND, so all_of is needed only inside
    any_of(...) or in JOIN's ON=.
    """
    found = conditions_in(conditions, "all_of(...)")
    tree = combined("And", [condition._tree.copy() for condition in found])
    made_by(tree, "all_of", *found)
    return Condition(tree, bounds=bounded_columns(found), keeps_unmatched=_kept_by_all(found))


def _kept_by_all(found: list[Condition]) -> frozenset[str]:
    """The tables whose rows with no match conditions joined with AND keep: those that every
    condition mentioning the table keeps."""
    kept = set()
    for condition in found:
        for table in condition._keeps_unmatched:
            mentioning = [other for other in found if table in other._tables()]
            if all(table in other._keeps_unmatched for other in mentioning):
                kept.add(table)
    return frozenset(kept)


def bounded_columns(conditions: list[Condition]) -> frozenset[tuple[str, str]]:
    """The (table alias, column) pairs several conditions joined with AND hold to values."""
    return frozenset().union(*(condition._bounds for condition in conditions))


__all__ = [
    "equals",
    "not_equals",
    "is_null",
    "is_not_null",
    "at_least",
    "at_most",
    "more_than",
    "less_than",
    "between",
    "last_n_days",
    "is_in",
    "is_not_in",
    "contains",
    "starts_with",
    "any_of",
    "all_of",
]
