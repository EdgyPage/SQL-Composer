"""`ByPlaceHive`, the oracle of the tests that run a script beside its Conversion, such as
`tests/test_convert_work_scripts.py`: tables of plain rows, filled by place as Hive fills
them, each SELECT answered by sqlite3. Each statement of a script changes the tables in turn: a
DROP, a TRUNCATE, a DELETE, a Partition emptied, a CREATE, a RENAME, an INSERT. A view holds its
SELECT, so its rows are always what its tables hold then. It reads the Hive it is given with
sqlglot, so it stands here, apart from the shared tests, which import no library themselves."""

from __future__ import annotations

import contextlib
import itertools
import operator
import re
import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal

import pandas as pd
import sqlglot
from sqlglot import exp

from sqlglot_composer import Table
from sqlglot_composer.core import describe

Row = tuple[object, ...]
# How sqlite3 compares a column of each type, so an INT's 9 equals '09', as in Hive.
AFFINITIES = {"string": "TEXT", "bigint": "INTEGER", "int": "INTEGER"}
BITS = {"tinyint": 8, "smallint": 16, "int": 32, "bigint": 64}  # a whole-number type's
WITH_A_FRACTION = ("decimal", "double", "float")  # how each such type starts
OF_A_LENGTH = re.compile(r"(?:var)?char\((\d+)\)")


def _hive_as_it_is() -> sqlglot.Dialect:
    """sqlglot's Hive, but for the length of a VARCHAR(3) or a CHAR(3), which it drops from a
    CAST, as Spark cuts nothing there; Hive does."""
    hive = type(sqlglot.Dialect.get_or_raise("hive"))()
    hive.parser_class = type("KeepsLengths", (hive.parser_class,),
                             {"_parse_types": sqlglot.Parser._parse_types})
    return hive


_HIVE = _hive_as_it_is()


@dataclass
class Held:
    """One table: its columns' types, the Partition columns last, and its rows."""

    data: dict[str, str]
    partitions: dict[str, str]
    rows: list[Row] = field(default_factory=list)

    @property
    def columns(self) -> dict[str, str]:
        return {**self.data, **self.partitions}

    def partition_of(self, row: Row) -> Row:
        return row[len(self.data):]


SOURCES = {
    "ops.job_runs": Held(
        {"run_id": "bigint", "job_id": "bigint", "status": "string", "duration_mins": "bigint"},
        {"dt": "string"},
        [(99, 1, "TEST", 11, "2026-09-23"), (100, 1, "SUCCESS", 12, "2026-09-23"),
         (101, 2, "FAILED", 25, "2026-09-23"), (102, 1, "SUCCESS", 50, "2026-09-24"),
         (103, 2, "FAILED", 20, "2026-09-24"), (104, 3, None, 30, "2026-09-24"),
         (105, 1, "SUCCESS", 7, "2026-09-24")]),
    # Sorted as text, its run_ids and costs keep other rows than sorted as numbers.
    "raw.runs": Held(
        {"run_id": "bigint", "job_id": "bigint", "mins": "bigint", "cost": "bigint",
         "team": "string"},
        {"dt": "string"},
        [(7, 71, 15, 900, "a", "2026-09-23"), (8, 72, 16, 80, "b", "2026-09-23"),
         (9, 73, 17, 1000, "a", "2026-09-23"), (10, 74, 18, 95, "b", "2026-09-23"),
         (11, 71, 31, 500, "a", "2026-09-24"), (12, 72, 32, 70, "b", "2026-09-24"),
         (13, 73, 33, 1100, "a", "2026-09-24"), (14, 74, 34, 60, "b", "2026-09-24"),
         (15, 71, 35, 85, "b", "2026-09-24")]),
    "raw.names": Held({"job_id": "bigint", "job_name": "string"}, {},
                      [(71, "n1"), (72, "n2"), (73, "n3"), (74, "n4")]),
    # An order changes from one day to the next, so its newest version is the later day's.
    "sales.orders": Held(
        {"order_id": "bigint", "customer_id": "bigint", "region": "string", "amount": "bigint",
         "ver": "bigint", "updated_at": "string"},
        {"dt": "string"},
        [(1, 1, "N", 10, 1, "2026-09-23 01", "2026-09-23"),
         (2, 2, "S", 20, 1, "2026-09-23 02", "2026-09-23"),
         (3, 3, "N", 40, 1, "2026-09-23 03", "2026-09-23"),
         (1, 1, "N", 15, 2, "2026-09-24 01", "2026-09-24"),
         (4, 2, "S", 50, 1, "2026-09-24 02", "2026-09-24"),
         (5, 4, "E", 70, 1, "2026-09-24 03", "2026-09-24")]),
    "sales.customers": Held({"customer_id": "bigint", "customer_name": "string"}, {},
                            [(1, "Ann"), (2, "Bo"), (3, "Cy")]),
    "sales.regions": Held(
        {"region_id": "bigint", "code": "varchar(3)", "full_name": "string"}, {},
        [(1, "N", "North"), (2, "S", "South"), (3, "E", "East")]),
    "sales.refunds": Held({"order_id": "bigint", "amount": "bigint"}, {"dt": "string"},
                          [(1, 3, "2026-09-24"), (2, 21, "2026-09-23")]),
    # What is left of a price over 20 is 9, 10 or 7: as text, 9 is the largest.
    "sales.prices": Held({"id": "bigint", "price": "decimal(10,2)", "rate": "decimal(10,2)",
                          "total": "decimal(24,2)", "weight": "double", "code": "string"}, {},
                         [(1, 29, 4, 100, 1.5, "8"), (2, 30, 8, None, 2.5, "9"),
                          (3, 47, 2, 300, None, "10")]),
}

# Statements that change no rows.
CHANGES_NOTHING = re.compile(
    r"(?is)\s*(SHOW|MSCK|ANALYZE|DESCRIBE|DESC|ADD\s+JAR|CREATE\s+(DATABASE|SCHEMA)|"
    r"ALTER\s+TABLE\s+\S+\s+SET\s+TBLPROPERTIES)\s")
QUOTED = r"'(?:\\.|[^'\\])*'" + '|"(?:\\\\.|[^"\\\\])*"'


def statements_in(hive: str) -> list[str]:
    """Each statement of the text, its comments taken out: a `;` in quotes or in a comment ends
    none."""
    found = [""]
    for part in re.finditer(rf"(?s){QUOTED}|--[^\n]*|/\*.*?\*/|.", hive):
        if part[0] == ";":
            found.append("")
        elif not part[0].startswith(("--", "/*")):
            found[-1] += part[0]
    return [each for each in found if each.strip()]


class ByPlaceHive:
    """Hive's by-place rules over tables of plain rows, each SELECT answered by sqlite3."""

    def __init__(self) -> None:
        self.tables = {name: Held(held.data, held.partitions, list(held.rows))
                       for name, held in SOURCES.items()}
        # Each SET value of the session, by its namespace and name: a bare SET is a hiveconf.
        self.variables: dict[str, str] = {}
        self.temporary: set[str] = set()
        # Each view's SELECT, and the database its bare names are in.
        self.views: dict[str, tuple[exp.Expression, str]] = {}
        self.database = "default"

    def new_session(self) -> None:
        """What a new Hive session starts without: SET values, temporary tables and a USE."""
        for name in self.temporary:
            self.tables.pop(name, None)
        self.temporary, self.variables, self.database = set(), {}, "default"

    def _filled_in(self, hive: str) -> str:
        """`hive` with each variable's value in its place; one nothing sets stays as text."""

        def value(found: re.Match[str]) -> str:
            return self.variables.get(f"{found[1] or 'hivevar'}:{found[2]}".lower(), found[0])

        return re.sub(r"\$\{(?:(\w+):)?([\w.]+)\}", value, hive)

    def execute(self, hive: str) -> None:
        # A Key, as Hive declares it: sqlglot can't read it, and Hive checks none.
        hive = re.sub(r",\s*PRIMARY KEY \([^)]*\) DISABLE NOVALIDATE", "", hive)
        for text in statements_in(hive):
            setting = re.fullmatch(r"(?is)\s*SET\s+(?:(hivevar|hiveconf):)?([\w.]+)\s*=(.*)",
                                   text)
            if setting:
                name = f"{setting[1] or 'hiveconf'}:{setting[2]}".lower()
                self.variables[name] = self._filled_in(setting[3].strip())
            elif not CHANGES_NOTHING.match(text):
                self._run_text(self._filled_in(text))
                self._look_at_the_views()

    def _run_text(self, text: str) -> None:
        # sqlglot reads neither a DROP PARTITION's PURGE nor an INSERT's IF NOT EXISTS.
        text = re.sub(r"(?i)\)\s*PURGE\s*$", ")", text)
        if_there_is_none = re.compile(r"(?i)(PARTITION\s*\([^)]*\))\s*IF\s+NOT\s+EXISTS")
        if re.match(r"(?i)\s*INSERT\s", text) and if_there_is_none.search(text):
            tree = sqlglot.parse_one(if_there_is_none.sub(r"\1", text), read=_HIVE)
            held, filled, replaced = self._rows_to_insert(tree)
            if not any(held.partition_of(row) in replaced for row in held.rows):
                self._land(held, filled, replaced)
            return
        self._run(sqlglot.parse_one(text, read=_HIVE))

    def _look_at_the_views(self) -> None:
        """Have each view hold what its SELECT gives now; one whose table is gone is as it
        was."""
        used = self.database
        for name, (query, self.database) in self.views.items():
            with contextlib.suppress(KeyError):
                self.tables[name].rows = self._select(query)[1]
        self.database = used

    def _run(self, tree: exp.Expression) -> None:
        if isinstance(tree, exp.Create):
            self._create(tree)
        elif isinstance(tree, (exp.Drop, exp.TruncateTable, exp.Alter)):
            self._take_out(tree)
        elif isinstance(tree, exp.Delete):
            self._delete(tree)
        elif isinstance(tree, exp.Select):
            self._select(tree)
        elif isinstance(tree, exp.Use):
            self.database = tree.this.name.lower()
        elif isinstance(tree, exp.MultitableInserts):
            # Hive reads the shared FROM once, before any INSERT of it lands.
            filled = []
            for insert in tree.expressions:
                each = insert.copy()
                each.expression.from_(tree.args["source"].copy(), copy=False)
                filled.append(self._rows_to_insert(each))
            for each in filled:
                self._land(*each)
        elif isinstance(tree, exp.Insert):
            self._land(*self._rows_to_insert(tree))
        else:
            raise AssertionError(f"The oracle doesn't run {tree.sql('hive')}")

    def _take_out(self, tree: exp.Expression) -> None:
        """Drop or empty what a DROP, a TRUNCATE or an ALTER TABLE .. DROP PARTITION names."""
        if isinstance(tree, exp.Drop):
            for table in tree.args.get("tables") or [tree.this]:
                self.tables.pop(self._full_name(table), None)
                self.views.pop(self._full_name(table), None)
        elif isinstance(tree, exp.TruncateTable):
            for table in tree.expressions:
                self._empty(table, tree.args.get("partition"))
        for dropped in tree.find_all(exp.DropPartition):
            for partition in dropped.expressions:
                self._empty(tree.this, partition)
        for renamed in tree.find_all(exp.AlterRename):
            self.tables[self._full_name(renamed.this)] = self.tables.pop(
                self._full_name(tree.this))

    def _delete(self, tree: exp.Delete) -> None:
        """Keep the rows its WHERE isn't true of, as where it gives NULL."""
        where = tree.args.get("where")
        meets = where.this.copy() if where is not None else exp.true()
        kept = exp.select("*").from_(tree.this.copy()).where(
            exp.func("COALESCE", exp.paren(meets), exp.false()).not_())
        self.tables[self._full_name(tree.this)].rows = self._select(kept)[1]

    def _full_name(self, table: exp.Expression) -> str:
        return f"{table.db or self.database}.{table.name}".lower()

    def _empty(self, table: exp.Expression, partition: exp.Expression | None) -> None:
        """Take out the rows of the Partitions that meet every comparison given, or all with
        none."""
        held = self.tables[self._full_name(table)]
        asked = []
        for each in partition.expressions if partition else []:
            name = each.this.name.lower()
            value = as_type(each.expression.to_py(), held.columns[name])
            asked.append((_COMPARED[type(each)], list(held.columns).index(name), value))
        held.rows = [row for row in held.rows
                     if not all(meets(row[place], value) for meets, place, value in asked)]

    def _create(self, tree: exp.Create) -> None:
        target = tree.this.this if isinstance(tree.this, exp.Schema) else tree.this
        name = self._full_name(target)
        if tree.find(exp.TemporaryProperty):
            self.temporary.add(name)
        if name in self.tables and tree.expression is None:
            return
        like = tree.find(exp.LikeProperty)
        if like is not None:
            other = self.tables[self._full_name(like.this)]
            self.tables[name] = Held(dict(other.data), dict(other.partitions))
            return
        partitioned = [column for found in tree.find_all(exp.PartitionedByProperty)
                       for column in found.this.expressions]
        if tree.expression is not None:
            names, rows = self._select(tree.expression)
            partitions = [column.name.lower() for column in partitioned]
            data = [column for column in names if column not in partitions]
            assert [*data, *partitions] == names, "The oracle wants the Partition columns last"
            self.tables[name] = Held(dict.fromkeys(data, ""), dict.fromkeys(partitions, ""),
                                     rows)
            if tree.kind == "VIEW":
                self.views[name] = (tree.expression.copy(), self.database)
            return
        self.tables[name] = Held(_types(tree.this.expressions), _types(partitioned))

    def _rows_to_insert(self, tree: exp.Insert) -> tuple[Held, list[Row], set[Row]]:
        """The table an INSERT fills, the rows it adds and the Partitions it replaces."""
        listed: list[str] = []
        target = tree.this
        if isinstance(target, exp.Schema):
            listed = [column.name.lower() for column in target.expressions]
            target = target.this
        held = self.tables[self._full_name(target)]
        clause = target.args.get("partition") or tree.args.get("partition")
        fixed: dict[str, object] = {}
        dynamic = [] if clause else list(held.partitions)
        for each in clause.expressions if clause else []:
            if isinstance(each, exp.EQ):
                fixed[each.this.name.lower()] = each.expression.to_py()
            else:
                dynamic.append(each.name.lower())
        query = tree.expression.copy()
        if tree.args.get("with_") is not None:
            query.set("with_", tree.args["with_"].copy())
        names, rows = self._select(query)
        # The one rule: each SELECT column's own table column, in turn.
        places = listed or [*held.data, *dynamic]
        if len(names) != len(places) or not set(dynamic) <= set(places):
            raise AssertionError(f"Hive refuses {len(names)} columns for {places}")
        filled = []
        for row in rows:
            values = {**dict(zip(places, row, strict=True)), **fixed}
            filled.append(tuple(as_type(values.get(column), kind)
                                for column, kind in held.columns.items()))
        replaced: set[Row] = set()
        if tree.args.get("overwrite"):
            replaced = {held.partition_of(row) for row in filled}
            if not dynamic:
                # A fixed Partition, or a table with none, is emptied even by no rows.
                replaced = {tuple(as_type(fixed[column], kind)
                                  for column, kind in held.partitions.items())}
        return held, filled, replaced

    def _land(self, held: Held, filled: list[Row], replaced: set[Row]) -> None:
        kept = [row for row in held.rows if held.partition_of(row) not in replaced]
        held.rows = kept + filled

    def _select(self, query: exp.Expression) -> tuple[list[str], list[Row]]:
        tree = _each_copy_kept(_grouping_sets_as_unions(query.copy()))
        _cut_to_lengths(tree)
        _work_out_decimals(tree)
        with contextlib.closing(sqlite3.connect(":memory:")) as database:
            database.create_function("YEAR", 1, _year_of)
            database.create_function("MONTH", 1, _month_of)
            derived = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
            loaded = set()
            for table in list(tree.find_all(exp.Table)):
                if not table.db and table.name.lower() in derived:
                    continue
                name = self._full_name(table)
                stored = name.replace(".", "__")
                if name not in loaded:
                    loaded.add(name)
                    held = self.tables[name]
                    columns = ", ".join(f'"{column}" {AFFINITIES.get(kind, "")}'
                                        for column, kind in held.columns.items())
                    database.execute(f'CREATE TABLE "{stored}" ({columns})')
                    marks = ", ".join("?" * len(held.columns))
                    database.executemany(f'INSERT INTO "{stored}" VALUES ({marks})', held.rows)
                table.replace(exp.to_table(stored).as_(table.alias or table.name))
            for column in tree.find_all(exp.Column):
                column.set("db", None)
            for select in tree.find_all(exp.Select):
                for only_spreads in ("distribute", "sort", "cluster"):
                    select.set(only_spreads, None)
            for union in list(tree.find_all(exp.SetOperation)):
                for side in ("this", "expression"):
                    branch = union.args[side]
                    if isinstance(branch, exp.Subquery):
                        union.set(side, exp.select("*").from_(branch.copy()))
            answer = database.execute(tree.sql(dialect="sqlite"))
            return [column[0] for column in answer.description], answer.fetchall()

    def query(self, hive: str, hidden: str = "") -> pd.DataFrame:
        """Answer the DESCRIBE convert sends, for each table but `hidden`, or a SELECT."""
        if re.match(r"\s*(?:SELECT|WITH)\b", hive):
            names, rows = self._select(sqlglot.parse_one(self._filled_in(hive), read=_HIVE))
            return pd.DataFrame(rows, columns=names)
        known = [Table(name, held.columns, partitioned_by=list(held.partitions))
                 for name, held in self.tables.items() if name != hidden]
        return describe.StandIn(*known).answer(hive)


# How DROP PARTITION compares a partition column with a value.
_COMPARED = {exp.EQ: operator.eq, exp.NEQ: operator.ne, exp.LT: operator.lt,
             exp.LTE: operator.le, exp.GT: operator.gt, exp.GTE: operator.ge}


def _types(columns: list[exp.Expression]) -> dict[str, str]:
    """Each column's type as Hive's DESCRIBE writes it, decimal(12,2) with no blank in it."""
    return {column.name.lower(): column.args["kind"].sql("hive").lower().replace(", ", ",")
            for column in columns if isinstance(column, exp.ColumnDef)}


def _year_of(day: str | None) -> int | None:
    """Hive's YEAR, which sqlite3 lacks."""
    return None if day is None else int(day[:4])


def _month_of(day: str | None) -> int | None:
    return None if day is None else int(day[5:7])


def as_type(value: object, kind: str) -> object:
    """A value as the column it lands in holds it: NULL where a number's column gets text."""
    if value is None or kind == "":
        return value
    if kind in BITS:
        if not re.fullmatch(r"-?\d+(\.\d*)?", str(value)):
            return None
        # A fraction is cut, and a number too large for its type wraps, as Hive's CAST does.
        half = 2 ** (BITS[kind] - 1)
        return (int(str(value).partition(".")[0]) + half) % (2 * half) - half
    if kind.startswith(WITH_A_FRACTION):
        if kind.startswith("decimal") and isinstance(value, float) and value.is_integer():
            value = int(value)  # sqlite3 casts a count to a float, and a decimal is exact.
        # Held as a number, so the largest of them is by number and not by text.
        return value if isinstance(value, (int, float)) else _number_in(str(value))
    of_a_length = OF_A_LENGTH.fullmatch(kind)
    return str(value)[:int(of_a_length[1])] if of_a_length else str(value)


def _number_in(text: str) -> int | float | None:
    """The number a text holds, or None, as Hive's CAST gives NULL."""
    for kind in (int, float):
        with contextlib.suppress(ValueError):
            return kind(text)
    return None


def _cut_to_lengths(tree: exp.Expression) -> None:
    """Write each CAST to a VARCHAR(n) or a CHAR(n), which sqlite3 doesn't cut, as the first n
    characters of its text."""
    def of_a_length() -> list[exp.Cast]:
        return [cast for cast in tree.find_all(exp.Cast)
                if cast.to.this in exp.DataType.TEXT_TYPES and cast.to.expressions]

    while casts := of_a_length():
        length = casts[0].to.expressions[0].this.copy()
        casts[0].replace(exp.func("SUBSTR", exp.cast(casts[0].this.copy(), "text"),
                                  exp.Literal.number(1), length))


def _work_out_decimals(tree: exp.Expression) -> None:
    """Write each +, - or * of typed numbers alone as the number Hive 3 makes of it, a decimal,
    where sqlite3 has only a float: 1 - 0.07 is 0.93."""
    for node in list(tree.find_all(exp.Add, exp.Sub, exp.Mul)):
        value = _decimal_of(node)
        if value is not None:
            node.replace(exp.Literal.number(f"{value:f}"))


def _decimal_of(node: exp.Expression) -> Decimal | None:
    """The value of typed numbers alone, or None where a part is anything else."""
    if isinstance(node, exp.Literal):
        return None if node.is_string else Decimal(node.this)
    if isinstance(node, exp.Paren):
        return _decimal_of(node.this)
    if type(node) not in _WORKED_OUT:
        return None
    left, right = _decimal_of(node.this), _decimal_of(node.expression)
    return None if left is None or right is None else _WORKED_OUT[type(node)](left, right)


_WORKED_OUT = {exp.Add: operator.add, exp.Sub: operator.sub, exp.Mul: operator.mul}


def _each_copy_kept(tree: exp.Expression) -> exp.Expression:
    """`tree` with an EXCEPT ALL or an INTERSECT ALL, which sqlite3 lacks, over rows that are
    each numbered among their copies, so that a row there three times is three rows."""
    for both in list(tree.find_all(exp.Except, exp.Intersect)):
        if both.args.get("distinct"):
            continue
        names = both.this.named_selects
        numbered = type(both)(this=_with_copies_numbered(both.this),
                              expression=_with_copies_numbered(both.expression), distinct=True)
        kept = exp.select(*names).from_(numbered.subquery("numbered"))
        if both is tree:
            return kept
        both.replace(kept)
    return tree


def _with_copies_numbered(query: exp.Expression) -> exp.Expression:
    names = ", ".join(query.named_selects)
    return exp.select(*query.named_selects, f"ROW_NUMBER() OVER (PARTITION BY {names}) AS copy"
                      ).from_(query.copy().subquery("rows_of_it"))


def _grouping_sets_as_unions(tree: exp.Expression) -> exp.Expression:
    """`tree` with a GROUP BY's ROLLUP, CUBE or GROUPING SETS, which sqlite3 lacks, written as
    a UNION ALL of one SELECT for each set, a number standing for the SELECT's own column."""
    for select in list(tree.find_all(exp.Select)):
        sets = _sets_grouped_by(select)
        if not sets:
            continue
        every = {each.sql() for some in sets for each in some}
        union = None
        for some in sets:
            branch = select.copy()
            left_out = every - {each.sql() for each in some}
            branch.set("expressions", [
                exp.alias_(exp.Null(), item.alias_or_name or f"c{place}")
                if item.unalias().sql() in left_out else item.copy()
                for place, item in enumerate(select.expressions)])
            # A set of nothing is one row for all of them, as grouping by a constant text is.
            branch.set("group", exp.Group(expressions=[each.copy() for each in some]
                                          or [exp.Literal.string("all")]))
            union = exp.union(union, branch, distinct=False) if union else branch
        if select is tree:
            return union
        select.replace(union)
    return tree


def _sets_grouped_by(select: exp.Select) -> list[list[exp.Expression]]:
    """Each set of columns a ROLLUP, CUBE or GROUPING SETS groups by; none for a plain one."""
    group = select.args.get("group") or exp.Group()
    # ROLLUP(2, 3) stands among the GROUP BY's own expressions; WITH ROLLUP stands apart.
    kinds = (exp.Rollup, exp.Cube, exp.GroupingSets)
    spreads = [each for each in group.expressions if isinstance(each, kinds)]
    for apart in ("rollup", "cube", "grouping_sets"):
        spreads += group.args.get(apart) or []

    def keys(nodes: list[exp.Expression]) -> list[exp.Expression]:
        return [select.expressions[int(node.name) - 1].unalias()
                if isinstance(node, exp.Literal) else node
                for node in (each.unnest() for each in nodes)]

    plain = keys([each for each in group.expressions if not isinstance(each, kinds)])
    sets: list[list[exp.Expression]] = []
    for spread in spreads:
        if isinstance(spread, exp.GroupingSets):
            sets += [keys(each.expressions if isinstance(each, exp.Tuple) else [each])
                     for each in spread.expressions]
            continue
        on = keys(spread.expressions) or plain
        if isinstance(spread, exp.Rollup):
            sets += [on[:size] for size in range(len(on), -1, -1)]
        else:
            sets += [list(some) for size in range(len(on) + 1)
                     for some in itertools.combinations(on, size)]
    return sets
