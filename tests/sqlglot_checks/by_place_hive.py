"""`ByPlaceHive`, the oracle of `tests/test_convert_by_place.py`: tables of plain rows, filled
by place as Hive fills them, each SELECT answered by sqlite3. It reads the Hive it is given with
sqlglot, so it stands here, apart from the shared tests, which import no library themselves."""

from __future__ import annotations

import contextlib
import itertools
import re
import sqlite3
from dataclasses import dataclass, field

import pandas as pd
import sqlglot
from sqlglot import exp

from sqlglot_composer import Table
from sqlglot_composer.core import describe

Row = tuple[object, ...]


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
}


class ByPlaceHive:
    """Hive's by-place rules over tables of plain rows, each SELECT answered by sqlite3."""

    def __init__(self) -> None:
        self.tables = {name: Held(held.data, held.partitions, list(held.rows))
                       for name, held in SOURCES.items()}
        self.hivevars: dict[str, str] = {}

    def _settings_read(self, hive: str) -> str:
        """`hive` with its SET lines taken out, and each Hivevar's value in its place."""
        for name, value in re.findall(r"(?im)^\s*SET\s+hivevar:(\w+)\s*=\s*([^;\n]*)", hive):
            self.hivevars[name] = value.strip()
        for name, value in self.hivevars.items():
            hive = hive.replace(f"${{hivevar:{name}}}", value)
        hive = re.sub(r"(?im)^\s*SET\s[^;\n]*(;|$)", "", hive)
        # A Key, as Hive declares it: sqlglot can't read it, and Hive checks none.
        return re.sub(r",\s*PRIMARY KEY \([^)]*\) DISABLE NOVALIDATE", "", hive)

    def execute(self, hive: str) -> None:
        for tree in sqlglot.parse(self._settings_read(hive), read="hive"):
            if isinstance(tree, exp.Create):
                self._create(tree)
            elif isinstance(tree, exp.TruncateTable):
                for table in tree.expressions:
                    self.tables[_full_name(table)].rows = []
            elif isinstance(tree, exp.MultitableInserts):
                for insert in tree.expressions:
                    each = insert.copy()
                    each.expression.from_(tree.args["source"].copy(), copy=False)
                    self._insert(each)
            elif isinstance(tree, exp.Insert):
                self._insert(tree)
            elif tree is not None:
                raise AssertionError(f"The oracle doesn't run {tree.sql('hive')}")

    def _create(self, tree: exp.Create) -> None:
        if tree.expression is not None:
            names, rows = self._select(tree.expression)
            self.tables[_full_name(tree.this)] = Held(dict.fromkeys(names, ""), {}, rows)
            return
        name = _full_name(tree.this.this)
        partitions = {}
        for found in tree.find_all(exp.PartitionedByProperty):
            partitions.update(_types(found.this))
        if name not in self.tables:
            self.tables[name] = Held(_types(tree.this), partitions)

    def _insert(self, tree: exp.Insert) -> None:
        listed: list[str] = []
        target = tree.this
        if isinstance(target, exp.Schema):
            listed = [column.name.lower() for column in target.expressions]
            target = target.this
        held = self.tables[_full_name(target)]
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
        if tree.args.get("overwrite"):
            replaced = {held.partition_of(row) for row in filled}
            if not dynamic:
                # A fixed Partition, or a table with none, is emptied even by no rows.
                replaced = {tuple(as_type(fixed[column], kind)
                                  for column, kind in held.partitions.items())}
            held.rows = [row for row in held.rows if held.partition_of(row) not in replaced]
        held.rows = held.rows + filled

    def _select(self, query: exp.Expression) -> tuple[list[str], list[Row]]:
        tree = _grouping_sets_as_unions(query.copy())
        with contextlib.closing(sqlite3.connect(":memory:")) as database:
            derived = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
            loaded = set()
            for table in list(tree.find_all(exp.Table)):
                if not table.db and table.name.lower() in derived:
                    continue
                name = _full_name(table)
                stored = name.replace(".", "__")
                if name not in loaded:
                    loaded.add(name)
                    held = self.tables[name]
                    columns = ", ".join(f'"{column}" {"TEXT" if kind == "string" else ""}'
                                        for column, kind in held.columns.items())
                    database.execute(f'CREATE TABLE "{stored}" ({columns})')
                    marks = ", ".join("?" * len(held.columns))
                    database.executemany(f'INSERT INTO "{stored}" VALUES ({marks})', held.rows)
                table.replace(exp.to_table(stored).as_(table.alias or table.name))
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
        """Answer the DESCRIBE convert sends, for each table but `hidden`."""
        known = [Table(name, held.columns, partitioned_by=list(held.partitions))
                 for name, held in self.tables.items() if name != hidden]
        return describe.StandIn(*known).answer(hive)


def _full_name(table: exp.Expression) -> str:
    return f"{table.db}.{table.name}".lower()


def _types(schema: exp.Expression) -> dict[str, str]:
    return {column.name.lower(): column.args["kind"].sql("hive").lower()
            for column in schema.expressions if isinstance(column, exp.ColumnDef)}


def as_type(value: object, kind: str) -> object:
    """A value as the column it lands in holds it: NULL where a number's column gets text."""
    if value is None or kind == "":
        return value
    if kind in ("bigint", "int"):
        return int(value) if re.fullmatch(r"-?\d+", str(value)) else None
    return str(value)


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
