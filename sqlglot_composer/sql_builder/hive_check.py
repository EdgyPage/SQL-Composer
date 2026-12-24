"""Whether two queries give the same rows, tried on rows made up here (toolbox-9-build ticket
59): `hive_reader.py` holds the SQL of the shapes it draws to the SQL given by it.

The rows are made from the queries themselves: each column holds the values they compare it
with, the values beside those, some of its own kind, and blanks, so that each condition keeps
some rows and leaves some out. They come from fixed seeds, the same on each run. Both queries
run on the executor that runs the Workbook check, on this computer.
"""

from __future__ import annotations

import datetime
import decimal
import random
import re
from collections import Counter
from typing import NamedTuple

from sqlglot import exp

from ..core.shared import day_written
from ..core.writing import sql_text
from ..hive_executor import MissingPart, joins_as_exists, run_on_executor
from ..workbooks.check import WORKBOOK_FUNCTIONS




class _Set(NamedTuple):
    """One set of rows to try: its seed; how many rows each table has; whether some values are
    blank, as a NOT IN of a list with a blank keeps no row; and whether the values are those the
    queries name alone, so that many conditions at once, or a large total, still keep some."""

    seed: int
    count: int
    has_blanks: bool
    is_narrow: bool


# The last two are small, so that a join leaves some rows with no match.
SETS = (_Set(1, 24, True, False), _Set(2, 24, False, False), _Set(3, 60, True, True),
        _Set(4, 60, False, True), _Set(5, 5, False, False), _Set(6, 7, False, False))
NUMBER, DAY, TEXT, TRUTH = "number", "day", "text", "truth"
# The Hive type a column of each kind is given.
HIVE_TYPES = {NUMBER: "double", DAY: "string", TEXT: "string", TRUTH: "boolean"}
# Some values of each kind, beside those the queries name.
VALUES = {
    NUMBER: (1, 2, 3, 0, 10, 25),
    DAY: ("2026-09-23", "2026-09-24", "2026-09-25", "2026-08-31", "2025-09-24"),
    TEXT: ("a", "b", "Bc", ""),
    TRUTH: (True, False),
}
# What a column's name says it holds, where nothing in the queries does.
NAMED_AS_NUMBER = re.compile(
    r"(^|_)(id|ids|n|num|count|cnt|mins|minutes|secs|seconds|hours|days|cents|cost|amount|amt|qty|total|rate|"
    r"price|size|attempts|retries|retry|runs|score|avg|sum|rank|seq|value)$", re.IGNORECASE)
NAMED_AS_DAY = re.compile(r"(^|_)(dt|ds|day|date|at|time|ts|month)$", re.IGNORECASE)
# The parts of SQL whose columns are numbers, and those whose columns are days.
OF_NUMBERS = (exp.Add, exp.Sub, exp.Mul, exp.Div, exp.Mod, exp.Neg, exp.Sum, exp.Avg, exp.Round,
              exp.Stddev, exp.StddevSamp, exp.Floor, exp.Ceil, exp.Abs)
OF_DAYS = (exp.DateAdd, exp.DateSub, exp.DateDiff, exp.TsOrDsAdd, exp.TsOrDsDiff, exp.Year,
           exp.Month, exp.Day, exp.LastDay, exp.TsOrDsToDate, exp.AddMonths, exp.DateTrunc)
SIGNS = (exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE, exp.NullSafeEQ)
COMPARED = (*SIGNS, exp.In, exp.Between, exp.Like)
# What gives a value of the kind of the column it reads, near one of that column's.
KEEPS_ITS_KIND = (exp.Sum, exp.Avg, exp.Max, exp.Min, exp.Lag, exp.Lead)
# The database the tables made here are in.
MADE = "made"
# The table that stands in for what a LATERAL VIEW makes of a row, which the executor can't run.
ITEMS = "items_made"
# A column each table made here has, and no query names.
NOT_NAMED = "not_named_in_the_sql"
# How many of a query's functions the executor hasn't got may be stood in for.
STAND_INS = 9


class CannotTell(Exception):
    """Why the rows of two queries couldn't be compared."""


def gives_the_same_rows(given: exp.Query, drawn: exp.Query, tables: dict[str, list[str]]
                        ) -> bool:
    """Whether two queries over `tables`, each table's columns by its name, give the same rows,
    in any order, on each set of rows made. Refused (CannotTell) where either can't be run, or
    where neither ever gives a row."""
    for _ in range(STAND_INS):
        try:
            return _gives_the_same_rows(given, drawn, tables)
        except MissingPart as missing:
            stood_in = [_with_a_stand_in(each, missing.missing) for each in (given, drawn)]
            if stood_in == [given, drawn]:
                raise CannotTell(f"SQL Builder can't run {missing.missing}") from missing
            given, drawn = stood_in
    raise CannotTell("SQL Builder can't run this SQL")


def _gives_the_same_rows(given: exp.Query, drawn: exp.Query, tables: dict[str, list[str]]
                         ) -> bool:
    told = _Told([given, drawn])
    has_rows = False
    for each in SETS:
        rows = _rows_made(tables, told, each)
        one, other = _rows_of(given, tables, told, rows), _rows_of(drawn, tables, told, rows)
        if one != other:
            return False
        has_rows = has_rows or any(set(row) != {None} for row in one)
    if not has_rows:
        raise CannotTell("neither gives a row on the rows made to try them")
    return True


def _rows_of(query_tree: exp.Query, tables: dict[str, list[str]], told: _Told,
             rows: dict[str, list[dict[str, object]]]) -> Counter[tuple[object, ...]]:
    """The rows a query gives, each with how many times. A table with a database is itself, and
    none of the WITH's; and each has a column no query names, which a SELECT * would show."""
    query_tree = joins_as_exists(_with_items_made(query_tree), {"SEMI", "ANTI"})
    ctes = {cte.alias.lower() for cte in query_tree.find_all(exp.CTE)}
    for table in query_tree.find_all(exp.Table):
        if table.db or table.name.lower() not in ctes:
            table.set("db", exp.to_identifier(MADE))
            table.set("this", exp.to_identifier(table.name.lower()))
    schema = {ITEMS: {"item": HIVE_TYPES[TEXT]}}
    for name, columns in tables.items():
        schema[name.lower()] = {NOT_NAMED: HIVE_TYPES[NUMBER]} | {
            column.lower(): HIVE_TYPES[told.kind_of(column)] for column in columns}
    rows = {**rows, ITEMS: [{"item": "one"}, {"item": "two"}]}
    try:
        _, found = run_on_executor(query_tree, {MADE: schema},
                                   {MADE: {name: list(each) for name, each in rows.items()}},
                                   WORKBOOK_FUNCTIONS)
    except MissingPart:
        raise  # _with_a_stand_in may stand in for it
    except Exception as error:  # whatever stops the executor, nothing is told of the rows
        raise CannotTell("SQL Builder can't run this SQL") from error
    return Counter(tuple(map(_compared, row)) for row in found)


def _with_items_made(query_tree: exp.Query) -> exp.Query:
    """A copy of a query with each LATERAL VIEW as a CROSS JOIN of ITEMS, each column it makes
    an item after the columns it is made from. Two queries that make theirs alike still give
    the same rows, and two that don't, don't."""
    query_tree = query_tree.copy()
    for lateral in list(query_tree.find_all(exp.Lateral)):
        select, alias = lateral.parent, lateral.alias
        names = [column.name.lower() for column in lateral.args["alias"].columns]
        made = _made_of(lateral.this)
        made.append("expressions", exp.column("item", table=alias))
        for column in list(select.find_all(exp.Column)):
            if column.table.lower() == alias.lower() and column.name.lower() in names and (
                    column.find_ancestor(exp.Lateral) is None):
                given = made.copy()
                if isinstance(column.parent, exp.Select):
                    given = exp.alias_(given, column.name)
                column.replace(given)
        select.set("laterals", [each for each in select.args["laterals"]
                                if each is not lateral])
        select.append("joins", exp.Join(kind="CROSS", this=exp.alias_(
            exp.to_table(ITEMS), alias, table=True)))
    return query_tree


def _made_of(node: exp.Expression) -> exp.ConcatWs:
    """A text that tells one use of a function from another: its SQL, and the values of the
    columns it reads."""
    return exp.ConcatWs(expressions=[
        exp.Literal.string("|"),
        exp.Literal.string(sql_text(node.transform(_without_its_table))),
        *[exp.Coalesce(this=exp.cast(column.copy(), "string"),
                       expressions=[exp.Literal.string("blank")])
          for column in node.find_all(exp.Column)]])


def _with_a_stand_in(query_tree: exp.Query, missing: str) -> exp.Query:
    """A copy of a query with each use of a part the executor hasn't got as a text made of what
    it reads. Two queries that use it alike still give the same rows."""
    query_tree = query_tree.copy()
    for node in list(query_tree.find_all(exp.Func, exp.Predicate)):
        called = sql_text(node)
        if missing.upper() not in (called.upper(), called.partition("(")[0].upper()):
            continue
        stand_in: exp.Expression = _made_of(node)
        if isinstance(node, exp.AggFunc) or node.find(exp.AggFunc) is not None:
            stand_in = exp.Max(this=stand_in)
        elif isinstance(node, exp.Predicate):
            stand_in = _true_of_some(stand_in)
        if node.find_ancestor(exp.Query) is not None:
            node.replace(stand_in)
    return query_tree


def _true_of_some(text: exp.ConcatWs) -> exp.Expression:
    """A condition true of some of the texts made, which depend on the SQL stood in for."""
    turn = sum(map(ord, sql_text(text)))
    length = exp.Add(this=exp.Length(this=text), expression=exp.Literal.number(turn % 101))
    return exp.LT(this=exp.Mod(this=exp.paren(length), expression=exp.Literal.number(5)),
                  expression=exp.Literal.number(2))


def _without_its_table(node: exp.Expression) -> exp.Expression:
    return exp.column(node.name) if isinstance(node, exp.Column) else node


def _compared(value: object) -> object:
    """A value as it is compared: a number to 9 digits, and a day as its text."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float, decimal.Decimal)):
        return float(f"{float(value):.9g}")
    return str(value)


# --- What each column holds -------------------------------------------------------------------


class _Told:
    """What queries say of each column, by its name in lower case: its kind, and the values
    they compare it with. Columns compared with each other share theirs, and a total and
    the column it is of."""

    def __init__(self, queries: list[exp.Query]) -> None:
        self._alike: dict[str, str] = {}
        self._kinds: dict[str, str] = {}
        self._values: dict[str, list[object]] = {}
        for query_tree in queries:
            self._tell_shared(query_tree)
        for query_tree in queries:
            for node in query_tree.find_all(*COMPARED):
                self._tell_compared(node)
            for node in query_tree.find_all(*OF_NUMBERS, *OF_DAYS):
                kind = NUMBER if isinstance(node, OF_NUMBERS) else DAY
                for side in (node.this, node.args.get("expression")):
                    if isinstance(side, exp.Column):
                        self._kinds.setdefault(self._first_of(side.name), kind)

    def _tell_shared(self, query_tree: exp.Query) -> None:
        """Take note of the columns that share what they hold."""
        for compared in query_tree.find_all(*SIGNS):
            sides = (compared.this, compared.expression)
            if all(isinstance(side, exp.Column) for side in sides):
                self._share(sides[0].name, sides[1].name)
        for named in query_tree.find_all(exp.Alias):
            value = named.this.this if isinstance(named.this, exp.Window) else named.this
            if isinstance(value, KEEPS_ITS_KIND) and isinstance(value.this, exp.Column):
                self._share(named.alias, value.this.name)

    def _share(self, one: str, other: str) -> None:
        self._alike[self._first_of(one)] = self._first_of(other)

    def _first_of(self, name: str) -> str:
        """The one name that stands for every column `name` is compared with."""
        name = name.lower()
        while self._alike.get(name, name) != name:
            name = self._alike[name]
        return name

    def _tell_compared(self, node: exp.Expression) -> None:
        """Take note of the constants a comparison holds, for each column beside them."""
        literals = [part for part in node.find_all(exp.Literal, exp.Boolean)
                    if not isinstance(part.parent, exp.Interval)]
        for column in node.find_all(exp.Column):
            for literal in literals:
                value = _value_of(literal)
                name = self._first_of(column.name)
                self._kinds.setdefault(name, _kind_of_value(value))
                self._values.setdefault(name, []).append(value)

    def kind_of(self, column: str) -> str:
        """What a column holds: as the queries say, else as its name does."""
        first = self._first_of(column)
        if first in self._kinds:
            return self._kinds[first]
        if NAMED_AS_DAY.search(first):
            return DAY
        return NUMBER if NAMED_AS_NUMBER.search(first) else TEXT

    def values_of(self, column: str, of_set: _Set) -> list[object]:
        """The values to give a column in a set of rows: those of its kind the queries name,
        and, but in a narrow one, those beside them and a few more."""
        kind, first = self.kind_of(column), self._first_of(column)
        given = list(dict.fromkeys(value for value in self._values.get(first, [])
                                   if _kind_of_value(value) == kind))
        if not of_set.is_narrow:
            for value in list(given):
                given += _beside(value)
            given += VALUES[kind][:4]
        elif not given:
            given += VALUES[kind][:2]
        elif kind == NUMBER:
            for value in list(given):
                given += _beside(value)
        return [*dict.fromkeys(given), *([None] if of_set.has_blanks else [])]


def _value_of(literal: exp.Literal | exp.Boolean) -> object:
    if isinstance(literal, exp.Boolean):
        return bool(literal.this)
    if literal.is_string:
        return literal.name
    number = float(literal.name)
    return int(number) if number.is_integer() else number


def _kind_of_value(value: object) -> str:
    if isinstance(value, bool):
        return TRUTH
    if isinstance(value, str):
        return DAY if day_written(value) else TEXT
    return NUMBER


def _beside(value: object) -> list[object]:
    """A value, and those a condition on it may tell from it: the number, or the day, before and
    after it, and a text with something round it."""
    if isinstance(value, bool):
        return [value]
    if isinstance(value, str) and day_written(value):
        day = day_written(value)
        near = [day + datetime.timedelta(days=days) for days in (-1, 1)]
        return [value, *[each.strftime("%Y-%m-%d" if "-" in value else "%Y%m%d")
                         for each in near]]
    if isinstance(value, str):
        text = value.replace("%", "").replace("\\", "")
        return [value, text, f"x{text}", f"{text}x"]
    return [value, value - 1, value + 1]


def _rows_made(tables: dict[str, list[str]], told: _Told, of_set: _Set
               ) -> dict[str, list[dict[str, object]]]:
    """Rows for each table, each cell one of its column's values, or, but in a narrow set, one
    no other table has, so that some rows match none of another's."""
    chance = random.Random(of_set.seed)
    made = {}
    for place, (name, columns) in enumerate(tables.items()):
        values = {column.lower(): told.values_of(column, of_set) for column in columns}
        for column in columns:
            own = {NUMBER: 40 + place, TEXT: f"of_{place}"}.get(told.kind_of(column))
            if own is not None and not of_set.is_narrow:
                values[column.lower()].append(own)
        rows = []
        for _ in range(of_set.count):
            rows.append({NOT_NAMED: 1} | {column: chance.choice(given)
                                          for column, given in values.items()})
        made[name.lower()] = rows
    return made
