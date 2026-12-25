"""A warehouse the Workflow journeys and the Copilot evaluation's Workflow tasks write to: the
Example database's tables in ops, and every table a Workflow creates, with the rows each write
gives it.

The Example database never keeps a write, so a journey couldn't read its end goal there. This
stand-in keeps each table's rows, runs each query on the Example database's own engine, and
answers the Hive a Workflow sends: CREATE TABLE (with its columns, or AS a query), INSERT
OVERWRITE and INSERT INTO (a Partition given or filled from the rows, a FROM with several
INSERTs, and Hive's WITH ... INSERT), DROP TABLE, TRUNCATE and ALTER TABLE ... DROP PARTITION,
ADD COLUMNS and CHANGE COLUMN; SET keeps a Session setting for the session's later statements,
and each variable a SET line set, ${name}, ${hivevar:name} or ${hiveconf:name}, is filled in, as
Hive fills it; MSCK REPAIR
or ANALYZE changes nothing here. A table named without its database is in `database`.

As Hive does, it refuses an INSERT that fills every Partition column from its rows unless
hive.exec.dynamic.partition.mode=nonstrict was SET first, a CREATE TABLE of a table it holds
without IF NOT EXISTS, and a read sent through execute. It is a stand-in, not a
warehouse: it checks no type, and a CREATE AS a query gives its columns no types.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import sqlglot
from sqlglot import exp

import example_database
from example_database import executor
from sqlglot_composer import Table
from sqlglot_composer.core import describe
from sqlglot_composer.sql_builder.core.shared import with_variables_filled_in

# Hive's default, which refuses a write whose every Partition column comes from its rows.
DYNAMIC_MODE = "hive.exec.dynamic.partition.mode"


# A SET line of a hiveconf, by its name: a bare SET is one.
_BARE_SET = re.compile(r"(?im)^\s*SET\s+(?:hiveconf:)?([\w.]+)\s*=([^;\n]*)")


def _parsed_quietly(hive: str) -> list[exp.Expression | None]:
    """Each statement of `hive`, as sqlglot reads it, with sqlglot's warnings held back: it
    warns that it reads SET hivevar:NAME=value as a Command, which a team's warehouse never
    prints, and every W9 run of Toolbox 8.7's round read that warning as a failure (ticket
    15)."""
    sqlglot_log = logging.getLogger("sqlglot")
    level = sqlglot_log.level
    sqlglot_log.setLevel(logging.ERROR)
    try:
        return sqlglot.parse(hive, read="hive")
    finally:
        sqlglot_log.setLevel(level)


@dataclass
class Stored:
    """One table the warehouse holds: its Table reference, and its rows."""

    table: Table
    rows: list[tuple[object, ...]] = field(default_factory=list)

    @property
    def columns(self) -> list[str]:
        return list(self.table._columns)

    @property
    def partitioned_by(self) -> list[str]:
        return list(self.table._partitioned_by)


class _Tables(dict[str, Stored]):
    """The warehouse's tables by name, one that isn't there refused in Hive's words, by which
    the Toolbox knows a table not made yet."""

    def __missing__(self, name: str) -> Stored:
        raise ValueError(f"Table not found: {name}")


class Warehouse:
    """The stand-in: `query` and `execute`, as a Project's warehouse.py gives them."""

    def __init__(self, database: str = "default") -> None:
        self.database = database
        self.tables: dict[str, Stored] = _Tables()
        for name, (table, rows) in example_database._TABLES.items():
            self.tables[f"ops.{name}"] = Stored(table, list(rows))
        self.settings: dict[str, str] = {}
        # Each SET hivevar:NAME line's value, by NAME as written.
        self.hivevars: dict[str, str] = {}
        # Each value a SET name= or SET hiveconf:name= line gives, by that name.
        self.hiveconfs: dict[str, str] = {}
        # Each Hive execute was given, in turn: a dry run adds none.
        self.executed: list[str] = []

    # --- query --------------------------------------------------------------------------------

    def query(self, hive: str) -> pd.DataFrame:
        """Answer a SELECT, a DESCRIBE or a SHOW PARTITIONS, as a DataFrame."""
        words = hive.split()
        command = [word.upper() for word in words[:2]]
        if command[:1] == ["DESCRIBE"]:
            stored = self.tables[self._full_name(words[-1])]
            stand_in = describe.StandIn(stored.table)
            return stand_in.answer(" ".join([*words[:-1], stored.table._name]))
        if command == ["SHOW", "PARTITIONS"]:
            return pd.DataFrame({"partition": self._partitions(self._full_name(words[-1]))})
        if command == ["SHOW", "DATABASES"]:
            names = sorted({name.split(".")[0] for name in self.tables})
            return pd.DataFrame({"database_name": names})
        if command == ["SHOW", "TABLES"]:
            database = words[-1].lower() if len(words) > 2 else "default"
            names = sorted(name.split(".")[1] for name in self.tables
                           if name.split(".")[0] == database)
            return pd.DataFrame({"tab_name": names})
        tree = sqlglot.parse_one(hive, read="hive")
        if isinstance(tree, exp.Select) and not tree.args.get("from_"):
            # A SELECT of values alone, such as SELECT 1 AS one to try a connection.
            return pd.DataFrame([[_value_of(item.unalias()) for item in tree.expressions]],
                                columns=[item.alias_or_name for item in tree.expressions])
        columns, rows = self._run(tree)
        if not example_database._sorts_itself(hive.strip()):
            rows = sorted(rows, key=example_database._in_order)
        return pd.DataFrame(rows, columns=columns)

    def rows_of(self, name: str) -> pd.DataFrame:
        """A table's rows, for a test to read."""
        stored = self.tables[name]
        return pd.DataFrame(stored.rows, columns=stored.columns)

    def _partitions(self, name: str) -> list[str]:
        """Each Partition a table holds, as SHOW PARTITIONS lists it, such as dt=2026-09-24."""
        stored = self.tables[name]
        if not stored.partitioned_by:
            raise ValueError(f"Table {name} is not a partitioned table.")
        listed = set()
        for row in stored.rows:
            values = [f"{column}={row[stored.columns.index(column)]}"
                      for column in stored.partitioned_by]
            listed.add("/".join(values))
        return sorted(listed)

    # --- execute ------------------------------------------------------------------------------

    def execute(self, hive: str) -> None:
        """Run Hive that changes something, keeping what it writes."""
        self.executed.append(hive)
        # A Key, as Hive declares it: sqlglot can't read it, and the stand-in checks no Key.
        hive = re.sub(r",\s*PRIMARY KEY \([^)]*\) DISABLE NOVALIDATE", "", hive)
        # As written: sqlglot reads 2026-09-24 as a sum.
        for name, value in _BARE_SET.findall(hive):
            self.hiveconfs[name] = value.strip()
        for tree in _parsed_quietly(hive):
            if tree is None:
                continue
            if isinstance(tree, exp.Command) and tree.name.upper() == "SET":
                # sqlglot reads SET hivevar:NAME=value as a Command: its NAME kept as written,
                # since Hive's hivevar names are case-sensitive.
                name, _, value = str(tree.expression).partition("=")
                if name.strip().startswith("hivevar:"):
                    self.hivevars[name.strip().removeprefix("hivevar:")] = value.strip()
                continue
            written = tree.sql(dialect="hive")
            if "${" in written:
                tree = sqlglot.parse_one(self._filled_in(written), read="hive")
            self._execute_one(tree)

    def _filled_in(self, hive: str) -> str:
        """`hive` with each variable a SET line set filled in, as Hive fills it; one no line
        set is left as written, as Hive leaves it."""
        hivevars = {f"hivevar:{name}": value for name, value in self.hivevars.items()}
        hiveconfs = {f"hiveconf:{name}": value for name, value in self.hiveconfs.items()}
        return with_variables_filled_in(hive, {**hivevars, **hiveconfs})

    def _execute_one(self, tree: exp.Expression) -> None:
        if isinstance(tree, exp.Query):
            raise ValueError("execute was sent a read: run it through query")
        for kind, run in ((exp.Set, self._set), (exp.Create, self._create),
                          (exp.Insert, self._insert), (exp.MultitableInserts, self._inserts),
                          (exp.Drop, self._drop), (exp.TruncateTable, self._truncate),
                          (exp.Alter, self._alter)):
            if isinstance(tree, kind):
                run(tree)
                return

    def _inserts(self, tree: exp.MultitableInserts) -> None:
        """A FROM with several INSERTs: each INSERT, reading the shared FROM."""
        for insert in tree.expressions:
            each = insert.copy()
            each.expression.from_(tree.args["source"].copy(), copy=False)
            self._insert(each)

    def _drop(self, tree: exp.Drop) -> None:
        for table in tree.args.get("tables") or [tree.this]:
            self.tables.pop(self._name_of(table), None)

    def _truncate(self, tree: exp.TruncateTable) -> None:
        for table in tree.expressions:
            self.tables[self._name_of(table)].rows = []

    def _set(self, tree: exp.Set) -> None:
        for item in tree.expressions:
            setting = item.this
            self.settings[setting.this.sql().lower()] = setting.expression.name

    def _create(self, tree: exp.Create) -> None:
        target = tree.this.this if isinstance(tree.this, exp.Schema) else tree.this
        name = self._name_of(target)
        if name in self.tables:
            if tree.args.get("exists"):
                return
            raise ValueError(f"Table {name} already exists")
        if tree.expression is not None:
            columns, rows = self._run(tree.expression)
            self.tables[name] = Stored(Table(name, dict.fromkeys(columns)), rows)
            return
        columns = _column_types(tree.this)
        partitioned_by = []
        for found in tree.find_all(exp.PartitionedByProperty):
            partitioned = _column_types(found.this)
            columns.update(partitioned)
            partitioned_by += list(partitioned)
        location = tree.find(exp.LocationProperty)
        self.tables[name] = Stored(_stored_table(
            name, columns, partitioned_by,
            location.this.name if location is not None else None, _file_format(tree)))

    def _insert(self, tree: exp.Insert) -> None:
        name = self._name_of(tree.this)
        stored = self.tables[name]
        static = _static_partition(tree.this.args.get("partition"))
        self._check_dynamic_partitions(name, stored, static)
        query = tree.expression.copy()
        if tree.args.get("with_") is not None:
            # Hive's WITH ... INSERT puts the CTEs on the INSERT: the query reads them.
            query.set("with_", tree.args["with_"].copy())
        _, written = self._run(query)
        filled = [_with_static(row, stored.columns, static) for row in written]
        if not tree.args.get("overwrite"):
            stored.rows = stored.rows + filled
        elif not stored.partitioned_by:
            stored.rows = filled
        else:
            stored.rows = _overwritten(stored, filled, static)

    def _check_dynamic_partitions(self, name: str, stored: Stored,
                                  static: dict[str, object]) -> None:
        """Refuse, as Hive's strict mode does, a write whose every Partition column comes from
        its rows."""
        if (stored.partitioned_by and not static
                and self.settings.get(DYNAMIC_MODE) != "nonstrict"):
            raise ValueError(f"Dynamic partition strict mode requires at least one static "
                             f"partition column ({name}): SET {DYNAMIC_MODE}=nonstrict first")

    def _alter(self, tree: exp.Alter) -> None:
        stored = self.tables[self._name_of(tree.this)]
        for action in tree.args.get("actions") or []:
            if isinstance(action, exp.DropPartition):
                for partition in action.expressions:
                    values = _static_partition(partition)
                    stored.rows = [row for row in stored.rows
                                   if not _is_in_partition(row, stored.columns, values)]
            elif isinstance(action, exp.Schema):
                _add_columns(stored, _column_types(action))
            elif isinstance(action, exp.AlterColumn):
                _change_column(stored, action)

    # --- names and the engine -----------------------------------------------------------------

    def _full_name(self, name: str) -> str:
        """A table's name with its database, lowercase, without backticks."""
        parts = [part.strip("`").lower() for part in name.split(".")]
        if len(parts) == 1:
            parts.insert(0, self.database)
        return ".".join(parts)

    def _name_of(self, table: exp.Table) -> str:
        if table.db:
            return self._full_name(f"{table.db}.{table.name}")
        return self._full_name(table.name)

    def _run(self, tree: exp.Expression) -> tuple[list[str], list[tuple[object, ...]]]:
        """A query's columns and rows, run on the Example database's engine: each table it
        reads named for the engine as ops.<database>__<table>."""
        derived = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
        renamed = tree.copy()
        tables_read: dict[str, tuple[Table, list[tuple[object, ...]]]] = {}
        for table in list(renamed.find_all(exp.Table)):
            if not table.db and table.name.lower() in derived:
                continue
            stored = self.tables[self._name_of(table)]
            engine_name = self._name_of(table).replace(".", "__")
            tables_read[engine_name] = (stored.table, stored.rows)
            table.replace(exp.to_table(f"ops.{engine_name}").as_(table.alias or table.name))
        for cast in list(renamed.find_all(exp.Cast)):
            # DATE '2026-09-24', as a Scheduled run's Loop writes current_date: the engine has
            # no DATE, and its date functions read the day as text, as Hive's do.
            if cast.is_type("date") and cast.this.is_string:
                cast.replace(cast.this.copy())
        try:
            return executor.run_query(renamed.sql(dialect="hive"), tables_read)
        # The engine is the Example database's, but the warehouse is the team's to its user.
        except ValueError as refusal:
            raise ValueError(str(refusal).replace("The Example database",
                                                  "The team's warehouse")) from None


def _column_types(schema: exp.Schema) -> dict[str, str]:
    """Each column a CREATE's schema names, and its Hive type in lowercase."""
    columns = {}
    for column in schema.expressions:
        if isinstance(column, exp.ColumnDef):
            columns[column.name] = column.args["kind"].sql(dialect="hive").lower()
    return columns


def _file_format(create: exp.Create) -> str | None:
    """The format a CREATE's STORED AS names, when it is one a Table reference can hold: ORC
    or PARQUET. None for any other, or for none."""
    stored_as = create.find(exp.FileFormatProperty)
    named = stored_as.this.name.upper() if stored_as is not None else ""
    return named if named in describe.INPUT_FORMATS else None


def _stored_table(name: str, columns: dict[str, str], partitioned_by: list[str],
                  location: str | None, stored_as: str | None) -> Table:
    """The Table reference of a table held here. A Table reference takes a format only beside
    a location, so a table with no location is described as ORC, whatever its format."""
    return Table(name, columns, partitioned_by=partitioned_by, location=location,
                 stored_as=stored_as if location is not None else None)


def _with_columns(stored: Stored, columns: dict[str, str]) -> Table:
    """The stored table's Table reference with these columns in place of its own."""
    table = stored.table
    return _stored_table(table._name, columns, stored.partitioned_by, table._location,
                         table._stored_as)


def _add_columns(stored: Stored, added: dict[str, str]) -> None:
    """Add columns after a table's others and before its Partition's, as Hive does: each row it
    holds reads NULL in them."""
    old_columns = dict(stored.table._columns)
    already = [column for column in added if column.lower() in map(str.lower, old_columns)]
    if already:
        raise ValueError(f"Duplicate column name: {already[0]}")
    end = len(old_columns) - len(stored.partitioned_by)
    columns = list(old_columns.items())
    stored.table = _with_columns(stored, dict([*columns[:end], *added.items(),
                                               *columns[end:]]))
    stored.rows = [(*row[:end], *[None] * len(added), *row[end:]) for row in stored.rows]


def _change_column(stored: Stored, change: exp.AlterColumn) -> None:
    """Give a column the name and the type a CHANGE COLUMN names, in its place. Its values stay,
    as text once its type is string."""
    names = [column.lower() for column in stored.columns]
    changed = change.this.name.lower()
    if changed not in names or changed in map(str.lower, stored.partitioned_by):
        raise ValueError(f"Invalid column reference {change.this.name}")
    position = names.index(changed)
    columns = list(stored.table._columns.items())
    new_type = change.args["dtype"].sql(dialect="hive").lower()
    new_name = change.args.get("rename_to") or change.this
    columns[position] = (new_name.name, new_type)
    stored.table = _with_columns(stored, dict(columns))
    if new_type == "string":
        stored.rows = [(*row[:position], None if row[position] is None else str(row[position]),
                        *row[position + 1:]) for row in stored.rows]


def _static_partition(partition: exp.Expression | None) -> dict[str, object]:
    """The columns a PARTITION (...) gives a value, and each value: none for dt alone."""
    if partition is None:
        return {}
    values = {}
    for each in partition.expressions:
        if isinstance(each, exp.EQ):
            values[each.this.name] = each.expression.to_py()
    return values


class SavedWarehouse(Warehouse):
    """The stand-in, its tables kept in a JSON file between Python processes, as a warehouse
    keeps them between sessions: each table but the Example database's, with its columns,
    partitions, location, format and rows, saved after each execute. A Session setting holds
    for one process, as for one session. The usability loop's agents run each notebook and
    script in a process of its own, so their warehouse is this one."""

    def __init__(self, path: Path, database: str = "default") -> None:
        super().__init__(database)
        self.path = Path(path)
        if self.path.is_file():
            for name, kept in json.loads(self.path.read_text(encoding="utf-8")).items():
                table = _stored_table(name, kept["columns"], kept["partitioned_by"],
                                      kept.get("location"), kept.get("stored_as"))
                self.tables[name] = Stored(table, [tuple(row) for row in kept["rows"]])

    def execute(self, hive: str) -> None:
        """Run Hive that changes something, as Warehouse does, then save every table."""
        super().execute(hive)
        self.save()

    def save(self) -> None:
        """Write each table but the Example database's to the JSON file."""
        examples = {f"ops.{name}" for name in example_database._TABLES}
        kept = {}
        for name, stored in self.tables.items():
            if name in examples:
                continue
            rows = []
            for row in stored.rows:
                rows.append([_json_value(value) for value in row])
            kept[name] = {"columns": dict(stored.table._columns),
                          "partitioned_by": stored.partitioned_by,
                          "location": stored.table._location,
                          "stored_as": stored.table._stored_as, "rows": rows}
        self.path.write_text(json.dumps(kept, indent=1), encoding="utf-8")


def _value_of(node: exp.Expression) -> object:
    """A value typed in a SELECT, as Python holds it: a number, text or a boolean; refused for
    anything else, which this stand-in doesn't work out."""
    if isinstance(node, exp.Neg):
        return -_value_of(node.this)
    if isinstance(node, exp.Boolean):
        return node.this
    if not isinstance(node, exp.Literal):
        raise ValueError(f"The team's warehouse here answers a SELECT with no FROM only of "
                         f"values typed in, not {node.sql(dialect='hive')}")
    if node.is_string:
        return node.this
    if "." in node.this:
        return float(node.this)
    return int(node.this)


def _json_value(value: object) -> object:
    """A value as the JSON file keeps it: a number, text, True, False or None."""
    if hasattr(value, "item"):  # a numpy value
        return _json_value(value.item())
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def _with_static(row: tuple[object, ...], columns: list[str],
                 static: dict[str, object]) -> tuple[object, ...]:
    """A written row with each Partition column a PARTITION (...) gave put in its place."""
    values = list(row)
    for position, column in enumerate(columns):
        if column in static:
            values.insert(position, static[column])
    return tuple(values)


def _overwritten(stored: Stored, filled: list[tuple[object, ...]],
                 static: dict[str, object]) -> list[tuple[object, ...]]:
    """A partitioned table's rows once an INSERT OVERWRITE replaced each Partition it fills,
    or the one it names, which it empties when it writes no row."""
    replaced = {_partition_of(row, stored) for row in filled}
    if static and not filled:
        replaced = {tuple(static[column] for column in stored.partitioned_by)}
    kept = [row for row in stored.rows if _partition_of(row, stored) not in replaced]
    return kept + filled


def _partition_of(row: tuple[object, ...], stored: Stored) -> tuple[object, ...]:
    return tuple(row[stored.columns.index(column)] for column in stored.partitioned_by)


def _is_in_partition(row: tuple[object, ...], columns: list[str],
                     values: dict[str, object]) -> bool:
    return all(str(row[columns.index(column)]) == str(value)
               for column, value in values.items())
