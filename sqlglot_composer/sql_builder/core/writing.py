"""How sqlglot Composer writes a Statement as Hive text, with the sqlglot package.

The other files build a Statement's parts. This file writes them out as Hive through sqlglot,
reads the Hive back to check it, and builds the few pieces sqlglot has to build itself: calls to
Hive's built-in functions, column types, and the commands that describe a table. sqlglot holds
what it writes as a tree of its own objects, a "sqlglot tree".
"""

from __future__ import annotations

import contextlib
import functools
import keyword
import logging
import re
from collections.abc import Iterator
from typing import NamedTuple

import sqlglot
import sqlglot.executor
from sqlglot import exp
from sqlglot.errors import ErrorLevel
from sqlglot.optimizer import optimize
from sqlglot.optimizer.annotate_types import annotate_types
from sqlglot.optimizer.qualify import qualify

from .engine import sort_array_class
from .. import _four_part_message as four_part_message
from .shared import (
    HIVE_VARIABLE, QUOTED_OR_COMMENT, number_read_from, singular_or_plural,
    unchecked_expression_text,
)
from .trees import (
    ARITHMETIC,
    CONNECTORS,
    HIVE_AGGREGATES,
    HIVE_ESCAPES,
    HIVE_RESERVED,
    Node,
    arguments_text,
    plain_name,
)


def _population_variance(args: list[exp.Expression]) -> exp.VariancePop:
    """Hive's VARIANCE(x), read: the population variance, which sqlglot calls VariancePop,
    marked to be written as VARIANCE again."""
    population = exp.VariancePop.from_arg_list(args)
    population.meta["hive_name"] = "VARIANCE"
    return population


def _sample_variance_hive(generator: sqlglot.Generator, variance: exp.Variance) -> str:
    """sqlglot's Variance, the sample variance, as Hive names it: VAR_SAMP(x)."""
    return generator.func("VAR_SAMP", variance.this)


def _population_variance_hive(generator: sqlglot.Generator,
                              variance: exp.VariancePop) -> str:
    """sqlglot's VariancePop, the population variance, as Hive names it: VAR_POP(x), or
    VARIANCE(x) where the Hive read held VARIANCE."""
    return generator.func(variance.meta_get("hive_name", "VAR_POP"), variance.this)


def _sort_array_hive(generator: sqlglot.Generator, sort: exp.Expression) -> str:
    """Hive's SORT_ARRAY on a sqlglot from 30.24.0, which reads it as ArraySort: a second
    argument written as the Hive held it, SORT_ARRAY(x, FALSE), as sqlglot up to 30.23.0 writes
    it, where sqlglot's own Hive refuses it; any other, a comparator among them, as sqlglot's
    own Hive writes it, or refuses it in its own words."""
    ascending = sort.args.get("asc")
    if ascending is None or sort.expression is not None:
        sqlglots_own = sqlglot.Dialect.get_or_raise("hive").generator_class.TRANSFORMS
        return sqlglots_own[exp.ArraySort](generator, sort)
    return generator.func("SORT_ARRAY", sort.this, ascending)


# The name a New-rows write's Hive gives its own rows, each once: FROM (...) AS new_rows.
NEW_ROWS = "new_rows"


def _null_safe_equals_hive(generator: sqlglot.Generator, equals: exp.NullSafeEQ) -> str:
    """sqlglot's NullSafeEQ as Hive writes it, a <=> b: sqlglot's Hive writes IS NOT
    DISTINCT FROM, which Hive reads only from 3.0."""
    return generator.binary(equals, "<=>")


def _whole_division_hive(generator: sqlglot.Generator, division: exp.IntDiv) -> str:
    """a DIV b with the brackets the tree holds and no others: from 30.38.0 sqlglot adds its
    own, which would change what an Unchecked piece written without them gives."""
    return generator.binary(division, "DIV")


# What marks a reserved word, in its meta, to be written with no backticks, as it was given.
_STAYS_BARE = "stays_bare"


def _name_hive(generator: sqlglot.Generator, name: exp.Identifier) -> str:
    """A name as it is quoted already, or in backticks where Hive reads it no other way,
    whatever made the tree."""
    if not name.quoted and _writer_adds_backticks(name):
        name = exp.to_identifier(name.name, quoted=True)
    return generator.identifier_sql(name)


def _writer_adds_backticks(name: exp.Identifier) -> bool:
    """Whether a name given with no backticks is written in them, as Hive reads it no other way:
    one that starts with an underscore, such as _c0, or a word Hive reserves, such as user.

    A reserved word stays bare as a SET line's own name, as in SET user=..., which never takes
    them; as a struct's field in a type, which is named as DESCRIBE names it; and where
    _hive_with_reserved_words_as_given writes it.
    """
    if name.name.startswith("_"):
        return True
    if name.name.upper() not in HIVE_RESERVED or name.meta_get(_STAYS_BARE):
        return False
    return name.find_ancestor(exp.Set, exp.DataType) is None


def _lateral_hive(generator: sqlglot.Generator, lateral: exp.Lateral) -> str:
    """A LATERAL VIEW with its alias in backticks where it needs them, such as `order` or `_t`:
    sqlglot writes the alias of one without the backticks it was read with."""
    text = generator.lateral_sql(lateral)
    alias = lateral.args.get("alias")
    if not lateral.args.get("view") or alias is None or not isinstance(alias.this,
                                                                       exp.Identifier):
        return text
    bare, written = f" {alias.name}", f" {_name_hive(generator, alias.this)}"
    columns = ""
    if alias.args.get("columns"):
        before, _, columns = text.rpartition(f"{bare} AS ")
        text, columns = f"{before}{bare}", f" AS {columns}"
    if not text.endswith(bare):
        return generator.lateral_sql(lateral)  # a sqlglot that quotes it itself
    return f"{text.removesuffix(bare)}{written}{columns}"


def _hive_with_hints() -> sqlglot.Dialect:
    """sqlglot's Hive, but writing a query's hint, such as /*+ MAPJOIN(jobs) */, which Hive
    reads and sqlglot's Hive leaves out. Only this copy of the dialect is changed.

    It also escapes a string value's characters by the Toolbox's table, trees.HIVE_ESCAPES,
    whatever sqlglot version runs; and keeps each variance's meaning and Hive's name for it.
    sqlglot's Hive writes VAR_SAMP as VARIANCE, which Hive reads as the population variance,
    and VAR_POP as VARIANCE_POP, which Hive hasn't got; and reads VARIANCE as the sample one.
    DIV gets no brackets of sqlglot's own. Where SORT_ARRAY reads as ArraySort, it writes
    SORT_ARRAY's second argument as given. A name that starts with an underscore, or is a word
    Hive reserves, is in backticks, and a LATERAL VIEW's alias keeps its own. CHAR(n) and
    VARCHAR(n) keep their lengths, as Hive cuts a value cast to one: sqlglot's Hive reads each
    as STRING, for Spark, which cuts nothing.
    """
    sorting = {}
    if sort_array_class() is exp.ArraySort:
        sorting = {exp.ArraySort: _sort_array_hive}
    hive = type(sqlglot.Dialect.get_or_raise("hive"))()
    hive.parser_class = type("HiveVariances", (hive.parser_class,), {
        "FUNCTIONS": {**hive.parser_class.FUNCTIONS, "VARIANCE": _population_variance},
        "_parse_types": sqlglot.Parser._parse_types})
    hive.generator_class = type("HiveWithHints", (hive.generator_class,), {
        "QUERY_HINTS": True,
        "TRANSFORMS": {
            **hive.generator_class.TRANSFORMS,
            exp.Variance: _sample_variance_hive,
            exp.VariancePop: _population_variance_hive,
            exp.NullSafeEQ: _null_safe_equals_hive,
            exp.IntDiv: _whole_division_hive,
            exp.Identifier: _name_hive,
            exp.Lateral: _lateral_hive,
            **sorting,
        },
    })
    # A string value's characters are escaped by the Toolbox's table, not sqlglot's own,
    # which changed within the supported range. The quote is left to sqlglot, which escapes it
    # as the table does.
    hive.ESCAPED_SEQUENCES = {character: escaped for character, escaped
                              in HIVE_ESCAPES.items() if character != "'"}
    return hive


# sqlglot's Hive as the Toolbox reads and writes it: every read and write here goes through it.
_DIALECT = _hive_with_hints()


def sql_text(tree: exp.Expression, pretty: bool = False) -> str:
    """Write a sqlglot tree as Hive. Nothing else in the Toolbox calls `.sql()`."""
    return tree.sql(dialect=_DIALECT, pretty=pretty, unsupported_level=ErrorLevel.RAISE)


def _hive_with_reserved_words_as_given(tree: exp.Expression) -> str:
    """A sqlglot tree as Hive, each word Hive reserves in backticks only where the tree has it
    so, where sql_text adds them."""
    tree = tree.copy()
    for name in tree.find_all(exp.Identifier):
        if not name.quoted:
            name.meta[_STAYS_BARE] = True
    return sql_text(tree)


def read_hive(text: str) -> list[exp.Expression]:
    """Hive someone wrote, read by sqlglot: each statement in it, in order, empty ones left out.
    A Conversion reads the Hive it converts with it; sqlglot's ParseError says what it can't
    read. sqlglot reads INITCAP(x) with default delimiters of its own, which it then refuses
    to write; Hive's INITCAP takes x alone, so they are dropped."""
    trees = [tree for tree in sqlglot.parse(text, read=_DIALECT) if tree is not None]
    for tree in trees:
        for initcap in tree.find_all(exp.Initcap):
            initcap.set("expression", None)
    return trees


@contextlib.contextmanager
def without_sqlglots_warning() -> Iterator[None]:
    """While the block runs, sqlglot doesn't warn of a statement it keeps as a Command, such as
    SET hivevar:day=...: what reads such a statement tells it another way."""

    def is_shown(record: logging.LogRecord) -> bool:
        return "contains unsupported syntax" not in record.getMessage()

    logger = logging.getLogger("sqlglot")
    logger.addFilter(is_shown)
    try:
        yield
    finally:
        logger.removeFilter(is_shown)


def typed_hive(query: exp.Expression,
               schema: dict[str, dict[str, dict[str, str]]]) -> exp.Expression:
    """A query read from Hive, its columns qualified and each output's type worked out by
    sqlglot from `schema`, each table's columns and types by database and table. It raises
    what sqlglot raises on Hive it can't work through."""
    return annotate_types(qualify(query, schema=schema, dialect=_DIALECT,
                                  validate_qualify_columns=False),
                          schema=schema, dialect=_DIALECT)


def qualified_hive(query: exp.Expression,
                   schema: dict[str, dict[str, dict[str, str]]]) -> exp.Expression:
    """A query with each `*` written as its columns and each column named with its table, by
    sqlglot from `schema`, as sqlglot's executor reads it (`hive_executor.py`)."""
    return qualify(query, schema=schema, dialect=_DIALECT)


def optimized_hive(query: exp.Expression,
                   schema: dict[str, dict[str, dict[str, str]]]) -> exp.Expression:
    """A query written out in full by sqlglot's optimizer from `schema`, each table kept apart,
    as sqlglot's executor writes it before it runs it (`hive_executor.py`)."""
    return optimize(query, schema, leave_tables_isolated=True, dialect=_DIALECT)


def executed_hive(query: str | exp.Expression,
                  schema: dict[str, dict[str, dict[str, str]]] | None,
                  tables: dict[str, object]) -> sqlglot.executor.table.Table:
    """A query run on sqlglot's own executor, over `tables`, each table's rows by its
    database and name, their types in `schema`, or worked out from the rows where it is None:
    what the executor gives back (`hive_executor.py`). Through its module, each call, so a test
    can stand another executor in."""
    return sqlglot.executor.execute(query, schema=schema, tables=tables, dialect=_DIALECT)


def replace_text_in_arithmetic(tree: exp.Expression) -> exp.Expression:
    """Write each text in a +, -, *, / or % of `tree` as the number Hive 3 reads it as, a
    double, or as NULL where it reads as none (GenericUDFBaseNumeric): '1' + '2' is 3.0 in
    Hive, where sqlglot's optimizer, and Python, would join the two into '12'. It changes
    `tree`, and gives it back."""
    for calculation in list(tree.find_all(exp.Add, exp.Sub, exp.Mul, exp.Div, exp.Mod)):
        for side in (calculation.this, calculation.expression):
            if isinstance(side, exp.Literal) and side.is_string:
                read = number_read_from(side.this)
                side.replace(exp.Null() if read is None else exp.Literal.number(read))
    return tree


def hive_text(node: Node) -> str:
    """A part of a Statement, held in the Toolbox's own tree (trees.py), as Hive on one line.

    A reserved word an Unchecked expression names with no backticks stays as the user wrote it,
    as the Lineage state recorded it. In a whole Statement's Hive, hive_statement adds them.
    """
    return _hive_with_reserved_words_as_given(to_sqlglot(node))


def readable_text(node: Node) -> str:
    """A part of a Statement as Hive on one line, for the lineage to show how it was written.

    Here it is just its Hive.
    """
    return hive_text(node)


def hive_statement(node: Node) -> str:
    """A whole Statement's tree as the Hive to_hive gives: laid out over several lines."""
    return sql_text(to_sqlglot(node), pretty=True)


def read_back(text: str) -> str:
    """The Hive read back and written again. to_hive compares the two, to check its own Hive.

    sqlglot reads Hive's PRIMARY KEY (...) DISABLE NOVALIDATE, a Key Hive never checks, only
    once its parser is told that DISABLE NOVALIDATE may end a Key, as it is here, for this read.
    EXPLAIN, MSCK REPAIR TABLE and ANALYZE TABLE are read back through the parts sqlglot reads
    (_upkeep_read_back).
    """
    if text.startswith(_UPKEEP):
        return _upkeep_read_back(text)
    dialect = sqlglot.Dialect.get_or_raise(_DIALECT)
    parser = dialect.parser()
    parser.KEY_CONSTRAINT_OPTIONS = {**parser.KEY_CONSTRAINT_OPTIONS,
                                     "DISABLE": ("NOVALIDATE",)}
    return sql_text(parser.parse(dialect.tokenize(text), text)[0], pretty=True)


# MSCK REPAIR TABLE and EXPLAIN, which sqlglot reads only as a Command, text it doesn't look
# inside, saying so in a log message; and ANALYZE TABLE, which the Toolbox writes as a Command
# too (_sqlglot_analyze). Each is read back by its own words.
_UPKEEP = ("EXPLAIN ", "MSCK REPAIR TABLE ", "ANALYZE TABLE ")
_ANALYZE = re.compile(r"ANALYZE TABLE (.+?) COMPUTE STATISTICS(?: FOR COLUMNS (.+))?", re.S)


def _upkeep_read_back(text: str) -> str:
    """MSCK REPAIR TABLE, ANALYZE TABLE or EXPLAIN read back: the Statement after EXPLAIN,
    or the table, its PARTITION(...) and the columns after MSCK REPAIR TABLE or ANALYZE TABLE,
    each read by sqlglot and written again around the command's own words. Text that doesn't
    read back comes back marked, so to_hive sends nothing."""
    if text.startswith("EXPLAIN "):
        return "EXPLAIN " + read_back(text.removeprefix("EXPLAIN "))
    try:
        if text.startswith("MSCK REPAIR TABLE "):
            table = text.removeprefix("MSCK REPAIR TABLE ")
            return "MSCK REPAIR TABLE " + _table_read_back(table)
        found = _ANALYZE.fullmatch(text)
        if found is not None:
            table, columns = found.groups()
            read = f"ANALYZE TABLE {_table_read_back(table)} COMPUTE STATISTICS"
            if columns is None:
                return read
            # The Toolbox's own Hive, read back: no value of the user's is pasted in here.
            listed = sqlglot.parse_one("SELECT " + columns, read=_DIALECT).expressions
            return f"{read} FOR COLUMNS {', '.join(sql_text(column) for column in listed)}"
    except sqlglot.errors.SqlglotError as error:
        return f"(the Hive doesn't read back: {error})"
    return f"(the Hive doesn't read back: {text})"


def _table_read_back(text: str) -> str:
    """A table's name, and the PARTITION(...) after it if any, read back as a write's target."""
    write = sqlglot.parse_one("INSERT OVERWRITE TABLE " + text + " SELECT 1", read=_DIALECT)
    if not isinstance(write, exp.Insert):
        raise sqlglot.errors.ParseError(text + " isn't a table")
    return sql_text(write.this)


def check_writable_call(name: str, args: list[Node], call: str) -> None:
    """Refuse a hive_function call sqlglot can't build from its arguments.

    calculations.py has checked the call against the list in trees.py already. sqlglot
    knows more functions than that list, and builds some of them only from certain arguments.
    """
    try:
        _hive_function_tree(name, [to_sqlglot(arg) for arg in args])
    except (ValueError, TypeError, KeyError, IndexError, sqlglot.errors.SqlglotError) as error:
        raise TypeError(
            four_part_message(
                what=f"{call} gives {name} {arguments_text(len(args), len(args))}, and sqlglot "
                f"can't write {name} with {singular_or_plural(len(args), 'it', 'them')}.",
                why="sqlglot knows this Hive function and couldn't build it from these "
                "arguments.",
                fix=f"Check {name}'s arguments in Hive's documentation.",
                opt_out=None,
            )
        ) from error


# Each hive_function call read back, by its Hive, so that writing it again doesn't read it
# again.
_READ_BACK = {}


def _hive_function_tree(name: str, arguments: list[exp.Expression]) -> exp.Expression:
    """hive_function's call as sqlglot builds it, then read back as to_hive's self-check will.

    A function may come back in sqlglot's own form, which is then stable. Each name comes back
    as it was given, for hive_text to write so.
    """
    text = _hive_with_reserved_words_as_given(exp.func(name, *arguments, dialect=_DIALECT))
    if text not in _READ_BACK:
        _READ_BACK[text] = sqlglot.parse_one(text, read=_DIALECT)
    return _READ_BACK[text].copy()


def hive_type_tree(text: str) -> exp.DataType:
    """A type, for a column of CREATE TABLE or a CAST, as sqlglot reads it. create_table has
    checked a column's against HIVE_TYPES in trees.py already."""
    return exp.DataType.build(text, dialect=_DIALECT)


# --- Names ---------------------------------------------------------------------------------


def name_in_hive(name: str) -> exp.Identifier:
    """A name as Hive needs it: in backticks only when it isn't a plain word."""
    return exp.to_identifier(name, quoted=not plain_name(name))


def _hive_table(name: str, database: str | None = None,
                partition: exp.Expression | None = None) -> exp.Table:
    """A table's name as sqlglot holds it: the table job_runs in the database ops.

    A write passes the PARTITION(...) it fills, which Hive writes after the name.
    """
    return exp.Table(this=name_in_hive(name), db=name_in_hive(database) if database else None,
                     partition=partition)


# --- Hive someone else wrote, read to compare with a Statement's -----------------------------


def dotted_lower_name(table: exp.Table) -> str:
    """A table's name as database.name in lower case, or its name alone where it has no
    database. A Hive variable in it is written as it is spelled: ${hivevar:DB}.jobs."""
    names = []
    for part in table.parts:
        if isinstance(part, exp.Parameter):
            names.append(sql_text(part))
        elif isinstance(part, exp.Identifier):
            names.append(part.name.lower())
    return ".".join(names)


def reason_in_plain_words(error: sqlglot.errors.SqlglotError) -> str:
    """sqlglot's reason, its first line, in plain words: where it stopped as "at line 1,
    column 17", sqlglot's own name for a word it read, "<Token token_type: ..., text: WHERE,
    ...>", as the word, WHERE, and no full stop, as a message adds its own after."""
    reason = (str(error).strip().splitlines() or [type(error).__name__])[0]
    reason = re.sub(r"<Token token_type: [^,]*, text: (.*?), line: .*?>", r"\1", reason)
    reason = re.sub(r"\. Line (\d+), Col: (\d+)\.?$", r", at line \1, column \2", reason)
    return reason.rstrip(".")


# --- The Toolbox's own tree, as a sqlglot tree ---------------------------------------------


def to_sqlglot(node: Node) -> exp.Expression:
    """The sqlglot tree for a Node, built by the calls sqlglot Composer has always made.

    Built the same way, the tree is the same, so sqlglot writes the same Hive.
    """
    return _REPLAY[node.kind](node)


def _built(node: Node, part: str) -> exp.Expression:
    """The sqlglot tree of one part of a Node, a Node itself."""
    return to_sqlglot(node.parts[part])


def _all_built(node: Node, part: str) -> list[exp.Expression]:
    """The sqlglot trees of one part of a Node, a list of Nodes."""
    return [to_sqlglot(item) for item in node.parts[part]]


def _sqlglot_column(node: Node) -> exp.Column:
    """A column, by its name, and its table's when it is named with one; "*", every column
    of that table, as in new_rows.*."""
    if node.name == "*":
        return exp.Column(this=exp.Star(), table=name_in_hive(node.table))
    if node.table:
        return exp.column(name_in_hive(node.name), table=name_in_hive(node.table))
    return exp.column(name_in_hive(node.name))


def _sqlglot_literal(node: Node) -> exp.Expression:
    """A value: a string in quotes, or a number."""
    if node.parts.get("is_string"):
        return exp.Literal.string(node.parts["this"])
    return exp.Literal.number(node.parts["this"])


def _sqlglot_case(node: Node) -> exp.Case:
    """CASE WHEN ... END, or CASE column WHEN value ... END when it has a column to look up;
    ELSE only when it has a default."""
    parts = {"ifs": _all_built(node, "ifs")}
    for part in ("this", "default"):
        if node.parts.get(part) is not None:
            parts[part] = _built(node, part)
    return exp.Case(**parts)


def _sqlglot_window(node: Node) -> exp.Window:
    """A calculation OVER (PARTITION BY ... ORDER BY ... ROWS BETWEEN ... AND ...), each part
    only when the window has it."""
    order = node.parts.get("order")
    rows = node.parts.get("rows")
    spec = None
    if rows is not None:
        (start, start_side), (end, end_side) = (_rows_end(rows[0], "PRECEDING"),
                                                _rows_end(rows[1], "FOLLOWING"))
        spec = exp.WindowSpec(kind="ROWS", start=start, start_side=start_side, end=end,
                              end_side=end_side)
    return exp.Window(this=_built(node, "this"), partition_by=_all_built(node, "partition_by"),
                      order=None if order is None else to_sqlglot(order), spec=spec)


def _rows_end(count: int | None, unbounded_side: str) -> tuple[str, str | None]:
    """One end of a window's ROWS, as sqlglot's WindowSpec holds it: the number of rows from
    the row itself and which way, CURRENT ROW, or UNBOUNDED for every row that way."""
    if count is None:
        return "UNBOUNDED", unbounded_side
    if count == 0:
        return "CURRENT ROW", None
    return str(abs(count)), "PRECEDING" if count < 0 else "FOLLOWING"


def _sqlglot_window_call(node: Node) -> exp.Expression:
    """A function that works only over a window, such as LAG(column, 1), written as named."""
    return exp.Anonymous(this=node.name.upper(), expressions=_all_built(node, "args"))


def _sqlglot_table(node: Node) -> exp.Expression:
    """A table by its name, its PARTITION(...) and the name FROM gives it, each where it has
    one."""
    partition = node.parts.get("partition")
    table = _hive_table(node.name, node.parts.get("db"),
                        partition=None if partition is None else to_sqlglot(partition))
    alias = node.parts.get("alias")
    return table if alias is None else exp.alias_(table, name_in_hive(alias), table=True)


# How sqlglot holds each join the Toolbox writes: its side and its kind.
_JOINS = {
    "JOIN": {},
    "LEFT JOIN": {"side": "LEFT"},
    "CROSS JOIN": {"kind": "CROSS"},
    "LEFT SEMI JOIN": {"side": "LEFT", "kind": "SEMI"},
    "FULL JOIN": {"side": "FULL"},
}


def _sqlglot_join(node: Node) -> exp.Join:
    """A join: its side and kind, the table it joins, and ON when it has a condition."""
    parts = {"this": _built(node, "this"), **_JOINS[node.parts["how"]]}
    if node.parts.get("on") is not None:
        parts["on"] = _built(node, "on")
    return exp.Join(**parts)


def _sqlglot_select(node: Node) -> exp.Select:
    """A SELECT, each clause only when the Statement has it."""
    tree = exp.Select(expressions=_all_built(node, "outputs"))
    if node.parts.get("broadcast"):
        broadcast = [name_in_hive(name) for name in node.parts["broadcast"]]
        tree.set("hint", exp.Hint(expressions=[exp.Anonymous(this="MAPJOIN",
                                                             expressions=broadcast)]))
    if node.parts.get("distinct"):
        tree.set("distinct", exp.Distinct())
    tree.set("from_", exp.From(this=_built(node, "source")))
    if node.parts.get("joins"):
        tree.set("joins", _all_built(node, "joins"))
    if node.parts.get("where") is not None:
        tree.set("where", exp.Where(this=_built(node, "where")))
    if node.parts.get("group_by"):
        group = exp.Group(expressions=_all_built(node, "group_by"))
        if node.parts.get("grouping_sets"):
            sets = _all_built(node, "grouping_sets")
            group.set("grouping_sets", [exp.GroupingSets(expressions=sets)])
        tree.set("group", group)
    if node.parts.get("having") is not None:
        tree.set("having", exp.Having(this=_built(node, "having")))
    if node.parts.get("order_by"):
        tree.set("order", exp.Order(expressions=_all_built(node, "order_by")))
    if node.parts.get("limit") is not None:
        tree.set("limit", exp.Limit(expression=exp.Literal.number(node.parts["limit"])))
    return _add_derived_tables(tree, node)


def _sqlglot_grouping_set(node: Node) -> exp.Expression:
    """One set of GROUPING SETS: a lone column as it is, since sqlglot reads (a) back as a
    bracketed a and lays it out differently, else its columns in brackets."""
    columns = _all_built(node, "expressions")
    return columns[0] if len(columns) == 1 else exp.Tuple(expressions=columns)


# How each kind of Stack is built: the sqlglot class, and whether it keeps each different row
# once.
_STACKS = {"UNION ALL": (exp.Union, False), "UNION": (exp.Union, True),
           "INTERSECT": (exp.Intersect, True), "EXCEPT": (exp.Except, True)}


def _sqlglot_stack(node: Node) -> exp.Expression:
    """Statements stacked one after another, each joined to those before it, as sqlglot holds
    A UNION ALL B UNION ALL C: (A UNION ALL B) UNION ALL C."""
    kind, distinct = _STACKS[node.parts["how"]]
    branches = _all_built(node, "branches")
    tree = branches[0]
    for branch in branches[1:]:
        tree = kind(this=tree, expression=branch, distinct=distinct)
    if node.parts.get("limit") is not None:
        tree.set("limit", exp.Limit(expression=exp.Literal.number(node.parts["limit"])))
    return _add_derived_tables(tree, node)


def _add_derived_tables(tree: exp.Expression, node: Node) -> exp.Expression:
    """Put the Derived tables a query or write reads at its top, as WITH name AS (...)."""
    tables = [to_sqlglot(table) for table in node.parts.get("derived_tables") or []]
    if tables:
        tree.set("with_", exp.With(expressions=tables))
    return tree


def _sqlglot_insert(node: Node) -> exp.Insert:
    """INSERT OVERWRITE or INSERT INTO, its table, then its SELECT."""
    tree = exp.Insert(this=_built(node, "target"), expression=_built(node, "select"),
                      overwrite=node.parts["overwrite"])
    return _add_derived_tables(tree, node)


def _sqlglot_create(node: Node) -> exp.Create:
    """CREATE EXTERNAL TABLE, its parts in the order Hive writes them: Partitions, Buckets,
    the file format, the folder, then the table properties."""
    properties = [exp.ExternalProperty()]
    if node.parts["partitioned_by"]:
        partition = exp.Schema(expressions=_all_built(node, "partitioned_by"))
        properties.append(exp.PartitionedByProperty(this=partition))
    if node.parts["bucketed_by"]:
        sorted_by = [exp.column(name_in_hive(name)) for name in node.parts["sorted_by"]]
        properties.append(exp.ClusteredByProperty(
            expressions=[exp.column(name_in_hive(name)) for name in node.parts["bucketed_by"]],
            sorted_by=sorted_by or None, buckets=exp.Literal.number(node.parts["buckets"])))
    properties.append(exp.FileFormatProperty(this=exp.Var(this=node.parts["stored_as"])))
    properties.append(exp.LocationProperty(this=exp.Literal.string(node.parts["location"])))
    properties += [exp.Property(this=exp.Literal.string(name), value=exp.Literal.string(value))
                   for name, value in node.parts["properties"]]
    columns = _all_built(node, "columns")
    if node.parts["key"]:
        # The Key, which DISABLE NOVALIDATE has Hive keep without ever checking it.
        key = [name_in_hive(name) for name in node.parts["key"]]
        columns.append(exp.PrimaryKey(expressions=key, options=["DISABLE NOVALIDATE"]))
    schema = exp.Schema(this=_built(node, "target"), expressions=columns)
    return exp.Create(kind="TABLE", this=schema,
                      properties=exp.Properties(expressions=properties),
                      exists=node.parts["exists"])


def _sqlglot_drop(node: Node) -> exp.Drop:
    """DROP TABLE IF EXISTS, its table in the DROP's `tables`."""
    return exp.Drop(kind="TABLE", tables=[_built(node, "target")], exists=True)


def _sqlglot_repair(node: Node) -> exp.Command:
    """MSCK REPAIR TABLE, which sqlglot holds as a Command, text it writes as given. The
    table's name in it, as in ANALYZE TABLE's, is written by sqlglot, never pasted in."""
    table = sql_text(_built(node, "target"))
    return exp.Command(this="MSCK", expression="REPAIR TABLE " + table)


def _sqlglot_analyze(node: Node) -> exp.Command:
    """ANALYZE TABLE ... COMPUTE STATISTICS, held as a Command, text sqlglot writes as given."""
    sql = f"TABLE {sql_text(_built(node, 'target'))} COMPUTE STATISTICS"
    if node.parts["columns"]:
        sql += " FOR COLUMNS " + ", ".join(sql_text(name_in_hive(name))
                                           for name in node.parts["columns"])
    return exp.Command(this="ANALYZE", expression=sql)


def _sqlglot_explain(node: Node) -> exp.Command:
    """EXPLAIN, then the Statement laid out as to_hive lays it out, held as a Command."""
    return exp.Command(this="EXPLAIN", expression=hive_statement(node.parts["this"]))


# --- Unchecked expressions and Unchecked derived tables ------------------------------------
# Their Hive is the user's own text, which sqlglot reads here: to write it into the Statement,
# and, when it is made, to tell the Toolbox what it holds. The refusals that follow are built
# in unchecked.py, from refusals.py.

# The kinds of Node an Unchecked expression's placeholder writes in round brackets, so that
# "{minutes} * 2" filled with duration_mins + 1 is (duration_mins + 1) * 2.
_BRACKETED = ARITHMETIC | CONNECTORS | {"EQ", "NEQ", "GT", "GTE", "LT", "LTE", "Like", "Is",
                                         "Not", "Between", "In", "Unchecked"}

# Each text read so far, by its text, so writing a Statement again doesn't read it again.
_READ = {}


def _parsed_statements(text: str) -> list[exp.Expression]:
    """The statements sqlglot reads Hive text as, read once and kept."""
    if text not in _READ:
        _READ[text] = sqlglot.parse(text, read=_DIALECT)
    return [tree.copy() for tree in _READ[text]]


# A date written with no quotes, which Hive reads as a subtraction: 2026-10-31 is 1985.
_BARE_DATE = re.compile(r"[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}")
# The kinds of value a program puts where a bare Script tag stood: text or a date in quotes,
# a number, TRUE, FALSE or NULL; a negative number and a Hive variable are checked apart.
_TAG_VALUES = (exp.Literal, exp.Boolean, exp.Null)


def tag_value_problem(text: str) -> str | None:
    """Why a bare Script tag's answer can't stand where the tag stood, or None when it can: it
    must be one value of a kind a program puts there, text or a date in quotes, a number,
    TRUE, FALSE, NULL or a Hive variable such as ${hivevar:period_end}, with no comment, so
    that Hive reads it alone whatever stands beside the tag."""
    if _BARE_DATE.fullmatch(text.strip()):
        return (f"a date needs its own quotes, or Hive reads it as a subtraction: answer "
                f"\"'{text.strip()}'\"")
    value = _one_selected_value(text)
    if value is None or not _is_tag_value(value, text):
        return ("the answer must be one value of a kind a program puts there: text or a date "
                "in quotes, a number, TRUE, FALSE, NULL or a Hive variable such as "
                "${hivevar:period_end}")
    return None


def _one_selected_value(text: str) -> exp.Expression | None:
    """The one value SELECT followed by `text` reads as, or None when sqlglot can't read it,
    or reads more than one value or anything after it."""
    try:
        read = _parsed_statements("SELECT " + text)
    except sqlglot.errors.SqlglotError:
        return None
    select = read[0] if len(read) == 1 else None
    if not isinstance(select, exp.Select) or len(select.expressions) != 1:
        return None
    if any(value for part, value in select.args.items() if part != "expressions"):
        return None
    return select.expressions[0]


def _is_tag_value(value: exp.Expression, text: str) -> bool:
    """Whether a value sqlglot read from `text` is one a bare Script tag may stand for."""
    if any(node.comments for node in value.walk()):
        return False
    if isinstance(value, exp.Neg):
        return isinstance(value.this, exp.Literal) and value.this.is_number
    if isinstance(value, exp.Parameter):
        return text.strip().startswith("${")
    return isinstance(value, _TAG_VALUES)


def filled_text(node: Node) -> str:
    """An Unchecked expression's text, each {name} filled with its column's Hive."""
    filled = {}
    for name, column in zip(node.parts["names"], node.parts["columns"]):
        text = hive_text(column)
        filled[name] = f"({text})" if column.kind in _BRACKETED else text
    return node.parts["text"].format(**filled)


def _sqlglot_unchecked(node: Node) -> exp.Expression:
    """An Unchecked expression, as sqlglot reads its text with its columns filled in."""
    return _parsed_statements("SELECT " + filled_text(node))[0].expressions[0]


# A column's name that stands for an Unchecked expression, to find what stands beside it.
_THE_PIECE = "unchecked_piece"
# The operators that chain: however brackets group a + b + c, or a AND b AND c, it gives the
# same. Each has the kind of chain it is part of and the sign of the value after it.
_CHAINS = {exp.And: ("and", ""), exp.Or: ("or", ""), exp.Add: ("sum", "+"),
           exp.Sub: ("sum", "-"), exp.Mul: ("product", "*"), exp.Div: ("product", "/")}
_FIRST_SIGN = {"and": "", "or": "", "sum": "+", "product": "*"}
# The sign a - or a / before brackets gives each value in them: a - (b - c) has -b and +c.
_TURNED = {"+": "-", "-": "+", "*": "/", "/": "*"}


def pieces_without_their_brackets(node: Node) -> list[tuple[Node, str]]:
    """Each Unchecked expression of a Statement's tree whose text has an operator at its top
    that Hive reads with what stands beside it, as 60 * {x} DIV 60 is read as (60 * x) DIV 60,
    with the Hive around it, as it is sent."""
    found = []
    for place, piece in enumerate(node.find_all("Unchecked")):
        text = filled_text(piece)
        as_read = _parsed_statements("SELECT " + text)[0].expressions[0]
        if not is_an_operator(as_read):
            continue
        marked = node.copy()
        in_marked = list(marked.find_all("Unchecked"))[place]
        for part, value in (("text", _THE_PIECE), ("names", []), ("columns", [])):
            in_marked.set(part, value)
        stands_at = [each for each in to_sqlglot(marked).find_all(exp.Column)
                     if each.name == _THE_PIECE]
        if not stands_at:
            continue
        around = stands_at[0]
        while is_an_operator(around.parent):
            around = around.parent
        if around is stands_at[0]:
            continue  # Nothing beside it to be read with.
        meant = sql_text(around).replace(_THE_PIECE, f"({text})")
        stands_at[0].replace(as_read)  # As it is sent: sqlglot writes a %'s brackets itself.
        sent = sql_text(around)
        if _how_hive_groups(sent) != _how_hive_groups(meant):
            found.append((piece, sent))
    return found


def is_an_operator(node: exp.Expression | None) -> bool:
    """Whether a part of a calculation or a condition is an operator, whose sides brackets may
    group otherwise."""
    return (isinstance(node, (exp.Binary, exp.Unary, exp.Between, exp.In))
            and not isinstance(node, (exp.Paren, exp.Dot)))


def _how_hive_groups(hive: str) -> object:
    """How Hive groups a calculation or a condition, to compare with another's."""
    return _grouping_of(_parsed_statements("SELECT " + hive)[0].expressions[0])


def _grouping_of(node: exp.Expression) -> object:
    node = node.unnest()
    if type(node) in _CHAINS:
        kind, _ = _CHAINS[type(node)]
        return kind, tuple(_chained(node, kind, _FIRST_SIGN[kind]))
    if is_an_operator(node):
        return node.key, tuple(map(_grouping_of, node.iter_expressions()))
    return sql_text(node)


def _chained(node: exp.Expression, kind: str, sign: str) -> Iterator[tuple[str, object]]:
    """Each value of a chain of one `kind`, with its own sign, `sign` that of the whole."""
    node = node.unnest()
    of_kind, after = _CHAINS.get(type(node), ("", ""))
    if of_kind != kind:
        yield sign, _grouping_of(node)
        return
    yield from _chained(node.this, kind, sign)
    if after in ("-", "/"):
        sign = _TURNED[sign]
    yield from _chained(node.expression, kind, sign)


def _sqlglot_script_tag(node: Node) -> exp.Expression:
    """What a Script tag stands for, its text as sqlglot reads it, so that to_hive writes it
    as it writes any value: true as TRUE."""
    return _parsed_statements("SELECT " + node.parts["text"])[0].expressions[0]


def _sqlglot_unchecked_select(node: Node) -> exp.Expression:
    """An Unchecked derived table's SELECT, as sqlglot reads its text."""
    return _parsed_statements(node.parts["text"])[0]


class ExpressionFacts(NamedTuple):
    """What an Unchecked expression's text holds, read with each placeholder filled with a
    stand-in column name: what read_unchecked_expression gives back."""

    # Why sqlglot can't read it, in its own words, or None when it can.
    unreadable: str | None
    # How many expressions it holds, side by side, as "a, b" holds 2.
    count: int
    # Whether it names itself, as "upper(x) AS y" does.
    named: bool
    # Whether it reads a table of its own: a sub-query, or a FROM after the expression.
    reads_a_table: bool
    # Each column it names itself, as written, rather than through a placeholder.
    columns: list[str]
    # The stand-ins it reads as columns: one that isn't among them sits inside quotes.
    found: list[str]
    # Whether it adds rows up, outside a window, as percentile(x, 0.5) does.
    aggregate: bool
    # Whether it looks across rows through a window, OVER (...).
    window: bool
    # Why sqlglot, which reads it, can't write it back as Hive, or None when it can: braces,
    # say, which sqlglot reads as a struct, and Hive has no such value.
    unwritable: str | None = None


def read_unchecked_expression(text: str, stand_ins: list[str]) -> ExpressionFacts:
    """What an Unchecked expression's text holds. `text` has each placeholder filled with
    its stand-in, a column name of its own, from `stand_ins`."""
    try:
        read = _parsed_statements("SELECT " + text)
    except sqlglot.errors.SqlglotError as error:
        return ExpressionFacts(_unreadable_reason(error), 0, False, False, [], [], False, False)
    select = read[0] if len(read) == 1 else None
    if not isinstance(select, exp.Select):
        return ExpressionFacts("it isn't one expression", 0, False, True, [], [], False, False)
    unwritable = _unwritable(select)
    others = [part for part, value in select.args.items() if value and part != "expressions"]
    named, columns, found = False, [], []
    for expression in select.expressions:
        named = named or isinstance(expression, exp.Alias)
        for column in expression.find_all(exp.Column):
            names = [part.name for part in column.parts]
            found += [stand_in for stand_in in stand_ins if stand_in in names]
            if not set(names) & set(stand_ins):
                columns.append(_hive_with_reserved_words_as_given(column))
    return ExpressionFacts(
        unreadable=None, count=len(select.expressions), named=named,
        reads_a_table=bool(others) or select.find(exp.Subquery, exp.Table) is not None,
        columns=list(dict.fromkeys(columns)), found=found,
        aggregate=any(_adds_rows_up(node) for node in select.walk()),
        window=select.find(exp.Window) is not None, unwritable=unwritable)


def _unwritable(tree: exp.Expression) -> str | None:
    """Why sqlglot can't write a tree it read back as Hive, in its own words, or None when it
    can: written once here, as to_hive will write it, so a refusal comes at the call."""
    try:
        sql_text(tree)
    except sqlglot.errors.UnsupportedError as error:
        return reason_in_plain_words(error)
    return None


# Stand-ins for the placeholders with_placeholders adds, one for each column the text names.
_ADDED = "unchecked_added_placeholder_"


def with_placeholders(text: str, stand_ins: dict[str, str]
                      ) -> tuple[str, list[tuple[str, str, str]]]:
    """An Unchecked expression's text with each column it names itself made a placeholder,
    as sqlglot writes it. `text` has each placeholder filled with its stand-in, and
    `stand_ins` gives each stand-in's placeholder name. Gives back the text, a brace meant as
    a brace doubled and a Hive variable as it is, and for each placeholder added, its name,
    the column's table as written (or "" for none) and the column's name.

    A placeholder is named by its column's plain name, without backticks, made a name Python
    takes as an argument, and numbered where that name is taken already: {status_2}. A
    column named twice is one placeholder. Text in quotes is left as it is."""
    expression = _parsed_statements("SELECT " + text)[0].expressions[0]
    taken, added, by_column = set(stand_ins.values()), [], {}
    for column in list(expression.find_all(exp.Column)):
        if {part.name for part in column.parts} & set(stand_ins):
            continue
        seen = (column.table.lower(), column.name.lower())
        if seen not in by_column:
            base = re.sub(r"\W", "_", column.name)
            if not base or base[0].isdigit() or keyword.iskeyword(base):
                base = f"column_{base}"
            name, number = base, 2
            while name in taken:
                name, number = f"{base}_{number}", number + 1
            taken.add(name)
            by_column[seen] = f"{_ADDED}{len(by_column)}"
            added.append((name, column.table, column.name))
        column.replace(exp.column(by_column[seen]))
    names = dict(stand_ins)
    for stand_in, (name, _, _) in zip(by_column.values(), added):
        names[stand_in] = name
    written = unchecked_expression_text(sql_text(expression))
    pattern = "|".join(re.escape(stand_in) for stand_in in sorted(names, key=len, reverse=True))

    def placeholder(found: re.Match[str]) -> str:
        return "{" + names[found.group()] + "}"

    return re.sub(pattern, placeholder, written), added


def _adds_rows_up(node: exp.Expression) -> bool:
    """Whether a part of sqlglot's tree adds rows up, outside a window: a function sqlglot
    knows as one, or one hive_function's list knows by name."""
    if not isinstance(node, exp.Func) or node.find_ancestor(exp.Window) is not None:
        return False
    if isinstance(node, exp.AggFunc):
        return True
    name = node.name if isinstance(node, exp.Anonymous) else node.sql_name()
    return name.lower() in HIVE_AGGREGATES


def _unreadable_reason(error: sqlglot.errors.SqlglotError) -> str:
    """sqlglot's reason it can't read a text, without where it stopped, which counts the
    characters of the text with its stand-ins in it. A part missing, which sqlglot names by
    its own class, as "Required keyword: 'expression' missing for <class ...Add>", is said in
    plain words."""
    reason = str(error).splitlines()[0].split(". Line ")[0].rstrip(".")
    if reason.startswith("Required keyword"):
        return ("a part of it is missing, as where an operator such as + or AND has nothing "
                "after it")
    return reason


def own_name(item: exp.Expression) -> str:
    """The name a value of a SELECT gives its column, as Hive takes it: its AS, or the name of
    the column or the struct's field it is, such as the owner of tags[0].owner, brackets
    aside. "" for any other, such as a CAST, which Hive names by its place (hive_name)."""
    item = item.unnest()
    if isinstance(item, (exp.Alias, exp.Subquery)):
        return item.alias
    # ops.minutes_of(x), a function of a Database's own, is a Dot too.
    is_a_field = isinstance(item, exp.Dot) and isinstance(item.expression, exp.Identifier)
    return item.name if is_a_field or isinstance(item, exp.Column) else ""


def hive_name(item: exp.Expression, place: int) -> str:
    """The name Hive gives the column a value of a SELECT gives: its own (own_name), or _c and
    its place in the SELECT where it has none, _c0 for the first."""
    return own_name(item) or f"_c{place}"


def output_names(query: exp.Expression) -> list[str]:
    """The name Hive gives each column of a query (hive_name). A * or t.* is "*", as it stands
    for several. A UNION's columns are its first SELECT's."""
    while isinstance(query, (exp.SetOperation, exp.Subquery)):
        query = query.this
    names = []
    for place, item in enumerate(query.expressions):
        if isinstance(item, exp.Star):
            names.append("*")
        elif isinstance(item, exp.Aliases):  # EXPLODE(sizes) AS (size, runs)
            names += [each.name for each in item.aliases]
        else:
            names.append(hive_name(item, place))
    return names


def star_reads(select: exp.Select) -> list[exp.Expression]:
    """What the * of a SELECT gives the columns of, in order: its FROM and each JOIN, but not
    the right side of a LEFT SEMI or LEFT ANTI JOIN, which Hive only looks for a match in."""
    reads = [select.args["from_"].this] if select.args.get("from_") else []
    reads += [join.this for join in select.args.get("joins") or []
              if join.kind not in ("SEMI", "ANTI")]
    return reads


class SelectFacts(NamedTuple):
    """What an Unchecked derived table's text holds: what read_unchecked_select gives back."""

    # Why it isn't one SELECT: sqlglot's reason it can't read it, or what it is instead; or
    # None when it is one.
    not_a_select: str | None
    # The names of the columns it gives, as sqlglot tells them, which leaves out a calculation
    # with none and calls a CAST by the column it reads; None when it can't tell them all, as
    # from a *.
    outputs: list[str] | None
    # The tables it reads, as database.name, in small letters; not the names its own WITH
    # gives.
    tables: list[str]
    # Why sqlglot, which reads it, can't write it back as Hive, or None when it can.
    unwritable: str | None = None
    # The name Hive gives each of those columns (output_names), or None from a *.
    names_in_hive: list[str] | None = None


def read_unchecked_select(text: str) -> SelectFacts:
    """What an Unchecked derived table's text holds: one SELECT, its columns and its tables."""
    try:
        read = _parsed_statements(text)
    except sqlglot.errors.SqlglotError as error:
        return SelectFacts(_unreadable_reason(error), None, [])
    if len(read) != 1:
        return SelectFacts(f"it holds {len(read)} statements", None, [])
    query = read[0]
    if not isinstance(query, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        return SelectFacts(f"it is {query.key.upper()}, not SELECT", None, [])
    outputs = list(query.named_selects)
    if "*" in outputs or "" in outputs:
        outputs = None
    names_in_hive = output_names(query)
    if "*" in names_in_hive:
        names_in_hive = None
    own = {cte.alias_or_name.lower() for cte in query.find_all(exp.CTE)}
    tables = [dotted_lower_name(table) for table in query.find_all(exp.Table)]
    return SelectFacts(None, outputs,
                       list(dict.fromkeys(name for name in tables if name not in own)),
                       _unwritable(query), names_in_hive)


# A Hive variable that is part of a longer name, as in ops_${env}.jobs, where sqlglot can't read
# it; and the word that stands for it there, for sqlglot to read the rest.
_PART_OF_A_NAME = re.compile(
    rf"(?<=\w)(?:{HIVE_VARIABLE.pattern})|(?:{HIVE_VARIABLE.pattern})(?=\w)")
_VARIABLES_WORD = "hivevariablehere"
# The same, quotes and comments matched first, so a variable in one isn't taken for a name's.
_PART_OF_A_NAME_OUTSIDE_QUOTES = re.compile(
    rf"{QUOTED_OR_COMMENT.pattern}|(?P<in_a_name>{_PART_OF_A_NAME.pattern})")


def variable_in_a_name(text: str) -> str | None:
    """The first Hive variable that is part of a longer name, as in ops_${env}.jobs, in Hive
    sqlglot can't read for it; None where it can't read the rest either."""
    found = [match["in_a_name"] for match in _PART_OF_A_NAME_OUTSIDE_QUOTES.finditer(text)
             if match["in_a_name"]]
    if not found:
        return None
    try:
        read_hive(_PART_OF_A_NAME.sub(_VARIABLES_WORD, text))
    except sqlglot.errors.SqlglotError:
        return None
    return found[0]


@functools.lru_cache(maxsize=1000)
def tables_in_query(text: str) -> tuple[tuple[str, str], ...] | None:
    """Each table a query's text names, as (name, "reads" or "writes"), each time it names it,
    in the text's order: a SELECT, a UNION, an INSERT, a CREATE ... AS or a MERGE, or several
    of them. None for any other text, and for any sqlglot can't read. The last texts read are
    kept, as putting Statements in order asks for each one's tables many times."""
    try:
        with without_sqlglots_warning():
            read = sqlglot.parse(_PART_OF_A_NAME.sub(_VARIABLES_WORD, text), read=_DIALECT)
        statements = [tree for tree in read
                      if tree is not None and not isinstance(tree, exp.Semicolon)]
        if not statements or not all(_is_query(tree) for tree in statements):
            return None
        found = []
        for tree in statements:
            found += _tables_in_tree(tree)
    # The user's own text, which may be anything: whatever stops sqlglot, it can't read it.
    except Exception:  # noqa: BLE001
        return None
    return tuple((name, does) for _, name, does in sorted(found))


def _is_query(tree: exp.Expression) -> bool:
    """Whether a statement is a query, or writes what one gives: a SELECT, a UNION, an INSERT, a
    CREATE ... AS or a MERGE."""
    if isinstance(tree, exp.Create):
        return isinstance(tree.expression, exp.Query)
    return isinstance(tree, (exp.Query, exp.Insert, exp.MultitableInserts, exp.Merge))


def _tables_in_tree(tree: exp.Expression) -> list[tuple[int, str, str]]:
    """Each table a statement names, as where its name starts in the text, the name, and "reads"
    or "writes". A name its own WITH gives is left out. One that holds a Hive variable is known
    by what comes before it, as the words before a table tell it in text sqlglot can't read: a
    write of mart.runs_${env} and a read of it then name the same table, whichever way each is
    read, and ${db}.runs is left out."""
    own = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    written = []
    for write in tree.find_all(exp.Insert, exp.Create, exp.Merge):
        target = write.this
        if isinstance(target, exp.Schema):
            target = target.this
        written.append(target)
    found = []
    for table in tree.find_all(exp.Table):
        name = dotted_lower_name(table)
        does = "writes" if any(table is target for target in written) else "reads"
        if does == "reads" and name in own:
            continue
        name = re.split(rf"\$|{_VARIABLES_WORD}", name)[0]
        if name:
            found.append((table.parts[0].meta["start"], name, does))
    return found


# The kinds of Node whose parts are their sqlglot class's own, by the same names, and that
# class: Node("EQ", this=..., expression=...) is exp.EQ(this=..., expression=...).
_SAME_PARTS = {
    "Null": exp.Null, "Boolean": exp.Boolean, "Star": exp.Star, "Var": exp.Var,
    "RowNumber": exp.RowNumber, "EQ": exp.EQ, "NEQ": exp.NEQ, "GT": exp.GT, "GTE": exp.GTE,
    "LT": exp.LT, "LTE": exp.LTE, "Like": exp.Like, "Is": exp.Is, "Add": exp.Add,
    "Sub": exp.Sub, "Mul": exp.Mul, "Div": exp.Div, "And": exp.And, "Or": exp.Or,
    "Paren": exp.Paren, "Not": exp.Not, "Count": exp.Count, "Sum": exp.Sum, "Avg": exp.Avg,
    "Min": exp.Min, "Max": exp.Max, "Between": exp.Between, "In": exp.In, "If": exp.If,
    "Coalesce": exp.Coalesce, "Distinct": exp.Distinct, "Order": exp.Order,
    "Partition": exp.Partition,
}


def _sqlglot_same_parts(node: Node) -> exp.Expression:
    """The sqlglot tree of a Node of a kind _SAME_PARTS names: its class, given the Node's
    parts, each Node in them, or list of Nodes, built first, and each plain value, such as a
    Var's text, as it is."""
    parts = {}
    for name, value in node.parts.items():
        if isinstance(value, Node):
            value = to_sqlglot(value)
        elif isinstance(value, list):
            value = [to_sqlglot(item) for item in value]
        parts[name] = value
    return _SAME_PARTS[node.kind](**parts)


def _sqlglot_grouping(node: Node) -> exp.Expression:
    """GROUPING(column), which sqlglot builds with a class of its own."""
    return exp.func("grouping", _built(node, "this"), dialect=_DIALECT)


def _sqlglot_ordered(node: Node) -> exp.Ordered:
    """One column of an ORDER BY. Hive puts NULL first when sorting up and last when sorting
    down; telling sqlglot so keeps NULLS LAST and NULLS FIRST out of the Hive."""
    return exp.Ordered(this=_built(node, "this"), desc=node.parts["desc"],
                       nulls_first=not node.parts["desc"])


def _sqlglot_alias(node: Node) -> exp.Alias:
    """A value with the name AS gives it."""
    return exp.alias_(_built(node, "this"), name_in_hive(node.parts["alias"]))


def _sqlglot_cast(node: Node) -> exp.Cast:
    """CAST(... AS type)."""
    return exp.Cast(this=_built(node, "this"), to=hive_type_tree(node.parts["to"]))


def _sqlglot_call(node: Node) -> exp.Expression:
    """A call to one of Hive's date functions the Toolbox writes, such as next_day."""
    return exp.func(node.parts["name"], *_all_built(node, "args"), dialect=_DIALECT)


def _sqlglot_hive_function(node: Node) -> exp.Expression:
    """hive_function's call, as sqlglot builds it and reads it back."""
    return _hive_function_tree(node.parts["name"], _all_built(node, "args"))


def _sqlglot_subquery(node: Node) -> exp.Subquery:
    """A SELECT in brackets read as a table, AS its name."""
    return exp.Subquery(this=_built(node, "this"),
                        alias=exp.TableAlias(this=name_in_hive(node.parts["alias"])))


def _sqlglot_cte(node: Node) -> exp.CTE:
    """A Derived table, as WITH holds it: its name, then AS (...)."""
    return exp.CTE(this=_built(node, "this"),
                   alias=exp.TableAlias(this=name_in_hive(node.parts["alias"])))


def _sqlglot_column_def(node: Node) -> exp.ColumnDef:
    """A column of CREATE TABLE: its name and its type."""
    return exp.ColumnDef(this=name_in_hive(node.name), kind=hive_type_tree(node.parts["type"]))


_REPLAY = {
    # Each kind _SAME_PARTS names, built by _sqlglot_same_parts.
    **dict.fromkeys(_SAME_PARTS, _sqlglot_same_parts),
    "Column": _sqlglot_column,
    "Literal": _sqlglot_literal,
    "Grouping": _sqlglot_grouping,
    "Case": _sqlglot_case,
    "Window": _sqlglot_window,
    "WindowCall": _sqlglot_window_call,
    "Ordered": _sqlglot_ordered,
    "Alias": _sqlglot_alias,
    "Cast": _sqlglot_cast,
    "Call": _sqlglot_call,
    "HiveFunction": _sqlglot_hive_function,
    "Unchecked": _sqlglot_unchecked,
    "ScriptTag": _sqlglot_script_tag,
    "UncheckedSelect": _sqlglot_unchecked_select,
    "Select": _sqlglot_select,
    "Stack": _sqlglot_stack,
    "Tuple": _sqlglot_grouping_set,
    "Table": _sqlglot_table,
    "Join": _sqlglot_join,
    "CTE": _sqlglot_cte,
    "Subquery": _sqlglot_subquery,
    "Insert": _sqlglot_insert,
    "Create": _sqlglot_create,
    "ColumnDef": _sqlglot_column_def,
    "Drop": _sqlglot_drop,
    "Repair": _sqlglot_repair,
    "Analyze": _sqlglot_analyze,
    "Explain": _sqlglot_explain,
}
