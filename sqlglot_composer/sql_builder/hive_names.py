"""SQL someone wrote, made ready to draw (toolbox-9-build ticket 59): the one SELECT in its
text, each table and each query of its WITH given one name, and each column said with whose it
is.

`named_query` does the three, for `hive_reader.py`. A name only the tables' own columns would
settle, as a `SELECT *` or a column that could be of two tables, is asked for and never guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlglot import exp
from sqlglot.errors import SqlglotError

from .core.shared import in_words, shortened
from .core.writing import (
    hive_name, read_hive, reason_in_plain_words, sql_text, star_reads, variable_in_a_name,
)
from .drawing import SETTINGS_NAMES, CannotDraw
from .hive_formulas import bare_sql
from .pasted import PastedTable, is_plain, name_among, plain_name_for, unused_name
from .saved_words import without_own_words

# The comments SQL Builder writes itself on top of the SQL it shows, to copy.
OWN_COMMENT = re.compile(r"Step \d+, .*: (?:In the rows you gave, "
                         r"|In condition [\d.]+, the quotes are read as part of the text\.).*")
# What a table, or a query in brackets, of a FROM may have for a drawing to say all of it.
SOURCE_PARTS = {"this", "db", "catalog", "alias", "with_"}
# The columns Hive gives any SELECT itself, which no table has: a GROUP BY's, and each row's.
GROUPING_ID = "GROUPING__ID"
HIVES_OWN_COLUMNS = (GROUPING_ID, "INPUT__FILE__NAME", "BLOCK__OFFSET__INSIDE__FILE")
# How many characters of a statement left out are shown.
SHOWN = 60


@dataclass
class SourceTable:
    """A table the SQL reads: its database, "" where the SQL gives none; its own name; its
    columns, in order; and whether those are all it has, as its CSV says, or only the ones the
    SQL names."""

    database: str
    table: str
    columns: list[str]
    is_known: bool

    @property
    def full_name(self) -> str:
        return f"{self.database}.{self.table}" if self.database else self.table


@dataclass
class NamedQuery:
    """The SELECT to draw. Each table and each query of a WITH has one name in all of it, and
    each column is after the alias of what it is read from: `tables`, by those names; `bodies`,
    each query of a WITH, taken out of the tree; `columns`, what each of those gives; `target`,
    the table the statement writes, or ""; `lines_said`, the lines of the drawing a comment of
    SQL Builder's own says it was, in order, the one saved last; `own_sql`, the SQL as given
    where SQL Builder made it, else ""; `left_out`, what of the text isn't in it; and
    `taken_for`, a line for each column of a query inside another that could be either's."""

    tree: exp.Query
    tables: dict[str, SourceTable] = field(default_factory=dict)
    bodies: dict[str, exp.Query] = field(default_factory=dict)
    columns: dict[str, list[str]] = field(default_factory=dict)
    target: str = ""
    lines_said: list[str] = field(default_factory=list)
    own_sql: str = ""
    left_out: list[str] = field(default_factory=list)
    taken_for: list[str] = field(default_factory=list)


def named_query(text: str, known: dict[str, PastedTable]) -> NamedQuery:
    """The SELECT in `text`, named. `known` holds each table whose columns are known, by its
    name, with or without its database; refused with what to do where there is no SELECT, or
    where a name can't be told."""
    named = _the_select(text)
    _name_sources(named.tree, {}, named, known)
    columns = _Columns(named)
    for name, body in named.bodies.items():
        named.columns[name] = columns.settle(body, [])
    outputs = columns.settle(named.tree, [])
    for given in [outputs, *named.columns.values(),
                  *[table.columns for table in named.tables.values()]]:
        for name in given:
            if not is_plain(name):
                raise CannotDraw(f"SQL Builder's columns are named with letters, digits and _ "
                                 f"alone, and this SQL has {name}. Give it such a name, then "
                                 "read the SQL again.")
    return named


# --- The one SELECT ---------------------------------------------------------------------------


def _the_select(text: str) -> NamedQuery:
    """The last SELECT of the text, alone or as an INSERT or a CREATE TABLE writes it, with
    what it leaves out."""
    own = without_own_words(text)
    if not own.text.strip():
        raise CannotDraw("There is no SQL here yet. Paste a SELECT, or choose a file.")
    try:
        statements = read_hive(own.text)
    except SqlglotError as error:
        variable = variable_in_a_name(own.text)
        if variable is not None:
            raise _variable_in_a_name_error(variable) from error
        raise CannotDraw("SQL Builder can't read this SQL, as something in it isn't SQL it "
                         f"knows: {reason_in_plain_words(error)}.") from error
    queries = [_query_of(statement) for statement in statements]
    places = [at for at, query_tree in enumerate(queries) if query_tree is not None]
    if not places and any(isinstance(statement, exp.MultitableInserts)
                          for statement in statements):
        raise CannotDraw("This SQL starts with its FROM, and writes each of its tables from "
                         "it. SQL Builder draws one query. Paste the SQL of one table, with "
                         "the FROM after its columns: SELECT .. FROM .. WHERE ..")
    if not places:
        raise CannotDraw("There is no SELECT ... FROM in this SQL, so there is nothing to "
                         "draw. Paste the SQL of one query.")
    at = places[-1]
    _check_names_are_real(queries[at], own.text)
    named = NamedQuery(queries[at], lines_said=own.lines_said)
    for other, statement in enumerate(statements):
        if other != at:
            named.left_out.append(f"the statement {shortened(sql_text(statement), SHOWN)}")
    if isinstance(statements[at], (exp.Insert, exp.Create)):
        _say_what_it_writes(statements[at], named)
    _read_comments(statements[at], named)
    if own.is_a_drawing:
        named.own_sql = sql_text(named.tree)
    return named


def _check_names_are_real(query_tree: exp.Query, text: str) -> None:
    """Refuse a query of `text` with a table or a column a variable names, whole or in part, as
    ${hivevar:src}.runs and runs_${day}. sqlglot reads the variable as the database, or as an
    alias, which no shape keeps: the drawing would read another table, and be called checked."""
    for variable in query_tree.find_all(exp.Parameter):
        written, holder = sql_text(variable), variable.parent
        is_a_name = isinstance(holder, (exp.Table, exp.TableAlias))
        if isinstance(holder, exp.Column):
            # r.${kind}, which a shape keeps as it is, but for a column with no other name.
            column, holder = holder, holder.parent
            is_a_name = isinstance(holder, exp.Select) and column.arg_key == "expressions"
        if isinstance(holder, exp.Alias):
            # job_${kind} is read as job_ AS ${kind}, and ${kind}_id as ${kind} AS _id.
            is_a_name = variable.arg_key == "alias" or f"{written}{holder.alias}" in text
        if is_a_name:
            raise _variable_in_a_name_error(written)


def _variable_in_a_name_error(variable: str) -> CannotDraw:
    """The error for SQL with a variable where a table's or a column's name goes."""
    return CannotDraw(f"The variable {variable} is in the place of a name, or part of one, so "
                      "SQL Builder can't tell which table or column is meant. Write what it "
                      "stands for in its place, such as the table's real name, then read the "
                      "SQL again.")


def _say_what_it_writes(statement: exp.Insert | exp.Create, named: NamedQuery) -> None:
    """Name the table a statement writes, or its folder, and say the drawing leaves it out."""
    target = statement.this.find(exp.Table)
    if target is None:
        writes = f"files in the folder {sql_text(statement.this.this)}"
    else:
        writes = f"the table {sql_text(target)}"
        if isinstance(target.this, exp.Identifier):
            named.target = target.name
    named.left_out.append(f"that it writes {writes}: this gives its rows alone")


def _read_comments(statement: exp.Expression, named: NamedQuery) -> None:
    """Take the comments out of a statement: SQL Builder's own, on top of the SQL it shows, and
    the rest, which the drawing leaves out."""
    comments = []
    for node in statement.walk():
        comments += node.comments or []
        node.comments = None
    for comment in [comment.strip() for comment in comments]:
        if comment and not OWN_COMMENT.match(comment):
            named.left_out.append(f"the comment “{comment}”")


def _query_of(statement: exp.Expression) -> exp.Query | None:
    """The query a statement is, or writes a table from, if it reads a table. It keeps its
    brackets where something is written outside them, as a LIMIT, for that to be refused."""
    query_tree = statement
    if isinstance(statement, (exp.Insert, exp.Create)):
        query_tree = statement.args.get("expression")
        before = statement.args.get("with_")
        if isinstance(query_tree, exp.Query) and before is not None:
            query_tree.set("with_", before)
    while isinstance(query_tree, exp.Subquery) and not any(
            value for name, value in query_tree.args.items() if name not in ("this", "alias")):
        query_tree = query_tree.this
    reads_a_table = isinstance(query_tree, exp.Query) and query_tree.find(exp.From) is not None
    return query_tree if reads_a_table else None


# --- One name for each source -----------------------------------------------------------------


def _name_sources(node: exp.Expression, visible: dict[str, str], named: NamedQuery,
                  known: dict[str, PastedTable]) -> None:
    """Name each table under `node`, and take out each WITH, its queries into `bodies`.
    `visible` holds the name given to each query of a WITH that can be read here."""
    if isinstance(node, (exp.Table, exp.Subquery)):
        _check_nothing_is_lost(node)
    if isinstance(node, exp.Table):
        _name_table(node, visible, named, known)
    if isinstance(node, exp.Select) and node.args.get("hint") is not None:
        named.left_out.append(f"the hint {sql_text(node.args['hint']).strip()}, which changes "
                              "how the query is run and no row")
        node.set("hint", None)
    before = node.args.get("with_") if isinstance(node, exp.Query) else None
    if before is not None:
        if before.args.get("recursive"):
            raise CannotDraw("SQL Builder can't draw a WITH RECURSIVE.")
        visible = dict(visible)
        for cte in before.expressions:
            _name_sources(cte.this, visible, named, known)
            name = _unused_plain_name(cte.alias, named)
            _rename_outputs(cte)
            named.bodies[name] = cte.this
            visible[cte.alias.lower()] = name
        node.set("with_", None)
    for child in list(node.iter_expressions()):
        _name_sources(child, visible, named, known)


def _check_nothing_is_lost(node: exp.Table | exp.Subquery) -> None:
    """Refuse a source with more to it than its name, such as a TABLESAMPLE, which no shape
    says and the rows made to check a drawing wouldn't show the lack of."""
    for name, value in node.args.items():
        if value and name not in SOURCE_PARTS:
            raise CannotDraw(f"SQL Builder can't draw what follows {node.name or 'a query'} in "
                             f"{shortened(sql_text(node), SHOWN)}. Take it out, then read the "
                             "SQL again.")


def _rename_outputs(cte: exp.CTE) -> None:
    """Give a WITH's query the column names in the brackets after its name, as x(a, b)."""
    table = cte.args["alias"]
    if table.columns and isinstance(cte.this, exp.Select):
        cte.this.set("expressions", [
            exp.alias_(each.unalias(), column.name)
            for each, column in zip(cte.this.expressions, table.columns)])


def _name_table(node: exp.Table, visible: dict[str, str], named: NamedQuery,
                known: dict[str, PastedTable]) -> None:
    alias = node.alias_or_name
    if not node.db and node.name.lower() in visible:
        name = visible[node.name.lower()]
    else:
        name = _table_name(node, named, known)
    node.set("this", exp.to_identifier(name))
    node.set("db", None)
    node.set("catalog", None)
    node.set("alias", exp.TableAlias(this=exp.to_identifier(alias)))


def _table_name(node: exp.Table, named: NamedQuery, known: dict[str, PastedTable]) -> str:
    """The name of a table read, the one it has already where it was read before."""
    if not all(isinstance(part, exp.Identifier) for part in node.parts):
        raise CannotDraw(f"SQL Builder can't draw {sql_text(node)}, which is no table.")
    if node.catalog:
        raise CannotDraw(f"SQL Builder can't draw {sql_text(node)}, as a table here is its "
                         "database and its own name alone, such as ops.runs. Write it so, then "
                         "read the SQL again.")
    found = SourceTable(node.db, node.name, [], False)
    for name, table in named.tables.items():
        if table.full_name.lower() == found.full_name.lower():
            return name
    for name, table in known.items():
        if name.lower() in (found.full_name.lower(), found.table.lower()):
            found.columns, found.is_known = list(table.columns), True
    name = _unused_plain_name(node.name, named)
    named.tables[name] = found
    return name


def _unused_plain_name(name: str, named: NamedQuery) -> str:
    """A name for a table or a query of a WITH that SQL Builder takes: `name`, or a plain one
    close to it, with a number where that is taken."""
    plain = name if is_plain(name) else plain_name_for(name) or "table"
    if plain[0].isdigit():
        plain = f"_{plain}"
    return unused_name(plain, [*named.tables, *named.bodies, *SETTINGS_NAMES])


# --- Whose each column is ---------------------------------------------------------------------


@dataclass
class _Source:
    """What one alias of a FROM gives: its columns, a table's own list, which grows as the SQL
    names more, and the table where not all of them are known."""

    columns: list[str]
    unknown: SourceTable | None = None
    alias: str = ""  # its own, or another where a query around this one has that alias too
    is_only_matched: bool = False  # whether a SEMI or ANTI JOIN reads it, for its ON alone


class _Columns:
    """Settles the columns of a query, inside first, and gives its outputs."""

    def __init__(self, named: NamedQuery) -> None:
        self.named = named

    def settle(self, query_tree: exp.Expression, outer: list[dict[str, _Source]],
               is_read_from: bool = True) -> list[str]:
        """The names of the columns a query gives, each column in it now after its source, and
        each of a SELECT's after AS its name. One in a condition gives a value alone, and keeps
        its columns as they are."""
        if isinstance(query_tree, exp.Subquery):
            return self.settle(query_tree.this, outer, is_read_from)
        if isinstance(query_tree, exp.SetOperation):
            given = self.settle(query_tree.left, outer, is_read_from)
            self.settle(query_tree.right, outer, is_read_from)
            return given
        if not isinstance(query_tree, exp.Select):
            raise CannotDraw("SQL Builder can't draw "
                             f"{shortened(sql_text(query_tree), SHOWN)}.")
        sources = self._sources(query_tree, outer)
        joined_twice = self._write_using_out(query_tree, sources)
        self._write_stars_out(query_tree, sources, joined_twice)
        for column in list(own_parts(query_tree, exp.Column)):
            self._settle_column(column, query_tree, [sources, *outer])
        for inside in own_queries(query_tree):
            self.settle(inside, [sources, *outer], is_read_from=False)
        return _name_outputs(query_tree) if is_read_from else []

    def _sources(self, select: exp.Select, outer: list[dict[str, _Source]]
                 ) -> dict[str, _Source]:
        """What each alias of a SELECT's FROM, joins and LATERAL VIEWs gives, in order."""
        sources = {}
        read = [select.args["from_"].this] if select.args.get("from_") else []
        read += [join.this for join in select.args.get("joins") or []]
        for node in read:
            if isinstance(node, exp.Table):
                sources[node.alias.lower()] = self._table_source(node.name)
            elif isinstance(node, exp.Subquery):
                if not node.alias:
                    node.set("alias", exp.TableAlias(this=exp.to_identifier(
                        unused_name("part", sources))))
                sources[node.alias.lower()] = _Source(self.settle(node.this, outer))
            else:
                raise CannotDraw("SQL Builder can't draw "
                                 f"{shortened(sql_text(node), SHOWN)} in a FROM.")
        for lateral in select.args.get("laterals") or []:
            names = [column.name for column in lateral.args["alias"].columns]
            sources[lateral.alias.lower()] = _Source(names or ["col"])
        taken = set()
        for scope in outer:
            taken |= {source.alias for source in scope.values()}
        ids_a_star_reads = {id(node) for node in star_reads(select)}
        ids_only_matched = {id(node) for node in read} - ids_a_star_reads
        for node in [*read, *(select.args.get("laterals") or [])]:
            source = sources[node.alias.lower()]
            source.is_only_matched = id(node) in ids_only_matched
            alias = node.alias
            if len(sources) == 1 and _names_a_variable(select) and self._has_its_own_name(node):
                # A table read alone is drawn with no alias: a.${kind} is runs.${kind} there.
                alias = node.name
            source.alias = unused_name(alias.lower(), taken)
            taken.add(source.alias)
            node.args["alias"].set("this", exp.to_identifier(source.alias))
        return sources

    def _has_its_own_name(self, node: exp.Expression) -> bool:
        """Whether a source is a table drawn by its own name, not one made for it, as runs_2."""
        table = self.named.tables.get(node.name)
        return (isinstance(node, exp.Table) and table is not None
                and table.table.lower() == node.name.lower())

    def _table_source(self, name: str) -> _Source:
        if name in self.named.columns:
            return _Source(self.named.columns[name])
        table = self.named.tables[name]
        return _Source(table.columns, None if table.is_known else table)

    def _write_using_out(self, select: exp.Select, sources: dict[str, _Source]
                         ) -> set[tuple[str, str]]:
        """Write each JOIN .. USING (k) as its ON, each k of the SELECT the one Hive gives, and
        give each second k, which a * leaves out, by its alias."""
        aliases = {source.alias: alias for alias, source in sources.items()}
        seen, left_out = [], set()
        if select.args.get("from_") is not None:
            seen.append(aliases[select.args["from_"].this.alias])
        for join in select.args.get("joins") or []:
            alias = aliases[join.this.alias]
            pairs = []
            for key in join.args.get("using") or []:
                before = self._whose(key.name, {each: sources[each] for each in seen})
                sides = [exp.column(key.name, table=before), exp.column(key.name, table=alias)]
                pairs.append(exp.EQ(this=sides[0].copy(), expression=sides[1].copy()))
                given = {"RIGHT": sides[1], "FULL": exp.Coalesce(
                    this=sides[0], expressions=[sides[1]])}.get(join.side, sides[0])
                for column in own_parts(select, exp.Column):
                    if not column.table and column.name.lower() == key.name.lower():
                        is_a_column = isinstance(column.parent, exp.Select)
                        column.replace(exp.alias_(given.copy(), key.name) if is_a_column
                                       else given.copy())
                left_out.add((alias, key.name.lower()))
            if pairs:
                join.set("using", None)
                join.set("on", exp.and_(*pairs, copy=False))
            seen.append(alias)
        return left_out

    def _write_stars_out(self, select: exp.Select, sources: dict[str, _Source],
                         joined_twice: set[tuple[str, str]]) -> None:
        """Write each * as the columns it stands for, `joined_twice` left out; asked for where
        a table's aren't known."""
        written = []
        for each in select.expressions:
            is_star = isinstance(each, exp.Star)
            if not is_star and not (isinstance(each, exp.Column)
                                    and isinstance(each.this, exp.Star)):
                written.append(each)
                continue
            for alias, source in sources.items():
                if is_star and source.is_only_matched:
                    continue
                if not is_star and alias != each.table.lower():
                    continue
                if source.unknown is not None:
                    raise CannotDraw(_ask_for([source.unknown], "SELECT * gives every column "
                                              f"of {source.unknown.full_name}"))
                written += [exp.column(column, table=alias) for column in source.columns
                            if not is_star or (alias, column.lower()) not in joined_twice]
        select.set("expressions", written)

    def _settle_column(self, column: exp.Column, select: exp.Select,
                       scopes: list[dict[str, _Source]]) -> None:
        """Put a column after the alias of its source, that alias in lower case."""
        if (not isinstance(column.this, exp.Identifier)
                or column.name.upper() in HIVES_OWN_COLUMNS):
            self._settle_hives_own(column, scopes)
            return
        for sources in scopes:
            if column.table and column.table.lower() in sources:
                self._read(column, column.table.lower(), sources)
                return
        if column.table:
            # A field of a struct, as details.owner.
            fields = [part.name for part in column.parts]
            whole = exp.column(fields[0])
            column.replace(exp.Dot.build([whole, *[exp.to_identifier(each)
                                                   for each in fields[1:]]]))
            self._settle_column(whole, select, scopes)
            return
        if _is_an_output(column, select):
            return
        is_in_a_join = column.find_ancestor(exp.Join, exp.Query)
        for sources in scopes:
            if not isinstance(is_in_a_join, exp.Join):
                sources = {alias: source for alias, source in sources.items()
                           if not source.is_only_matched}
            alias = self._whose(column.name, sources)
            if alias:
                self._say_what_it_is_taken_for(column.name, sources[alias], scopes)
                self._read(column, alias, sources)
                return
        raise CannotDraw(f"No table in this SQL has the column {column.name}. Correct its "
                         "name, or put each table's CSV in inputs/ and tick it at Tables.")

    def _settle_hives_own(self, column: exp.Column, scopes: list[dict[str, _Source]]) -> None:
        """Put a column Hive gives each row, or one a variable names, as r.${kind}, after the
        alias of its source, where that is told: it is among no table's columns."""
        named = [sources[column.table.lower()] for sources in scopes
                 if column.table.lower() in sources]
        if not named and not column.table and column.name.upper() != GROUPING_ID and (
                len(scopes[0]) == 1):
            named = list(scopes[0].values())
        if named:
            column.set("table", exp.to_identifier(named[0].alias))

    def _say_what_it_is_taken_for(self, name: str, source: _Source,
                                  scopes: list[dict[str, _Source]]) -> None:
        """Say which table a column of a query inside another is taken for, where neither its
        SQL nor that table's CSV tells, and a table of the query around it could have it."""
        if source.unknown is None or name_among(source.columns, name) is not None:
            return
        around = []
        for sources in scopes[1:]:
            around += [each for each in sources.values() if each is not source and (
                each.unknown is not None or name_among(each.columns, name) is not None)]
        if around:
            table = source.unknown.full_name
            self.named.taken_for.append(
                f"{name}, in the query inside this SQL, is taken for a column of {table}. If "
                f"{table} has none, it is one of the query around it: put {table}.csv in "
                "inputs/, tick it at Tables, then read the SQL again")

    def _whose(self, name: str, sources: dict[str, _Source]) -> str:
        """The alias a column with none is of, "" for none here: one known to have it, as Hive
        takes no name two of them have; else the one table whose columns aren't all known."""
        for alias, source in sources.items():
            if source.unknown is None and name_among(source.columns, name) is not None:
                return alias
        unknown = {alias: source.unknown for alias, source in sources.items()
                   if source.unknown is not None}
        if len(unknown) > 1:
            tables = list(unknown.values())
            listed = in_words([table.full_name for table in tables])
            raise CannotDraw(_ask_for(tables, f"The column {name} could be of {listed}"))
        return "".join(unknown)

    def _read(self, column: exp.Column, alias: str, sources: dict[str, _Source]) -> None:
        source = sources[alias]
        name = name_among(source.columns, column.name)
        if name is None and source.unknown is None:
            raise CannotDraw(f"{column.table or alias} has no column {column.name}: its "
                             f"columns are {in_words(source.columns)}.")
        if name is None:
            name = column.name
            source.columns.append(name)
        column.set("this", exp.to_identifier(name))
        column.set("table", exp.to_identifier(source.alias))
        column.set("db", None)


def same_sql(one: exp.Query, other: exp.Query, tables: dict[str, SourceTable]) -> bool:
    """Whether two queries over `tables` are the same SQL, but for brackets, a CASE written as
    IFs, and what each source is called. A table read after its database is itself, and none of
    the WITH's of its name."""
    try:
        return _sql_with_its_sources_numbered(one, tables) == _sql_with_its_sources_numbered(
            other, tables)
    except CannotDraw:
        return False


def _sql_with_its_sources_numbered(query_tree: exp.Query, tables: dict[str, SourceTable]
                                   ) -> str:
    """A query's SQL, each source of a FROM called by its place, and each column after it."""
    named = NamedQuery(query_tree.copy())
    for name, table in tables.items():
        named.tables[name] = SourceTable("", name, list(table.columns), True)
    held = named.tree.args.get("with_")
    named.tree.set("with_", None)
    for table in named.tree.find_all(exp.Table):
        table.set("alias", exp.TableAlias(this=exp.to_identifier(table.alias_or_name)))
    for cte in reversed(held.expressions if held is not None else []):
        # Each query of the WITH in the place it is read.
        for table in cte.this.find_all(exp.Table):
            table.set("alias", exp.TableAlias(this=exp.to_identifier(table.alias_or_name)))
        for table in list(named.tree.find_all(exp.Table)):
            if table.name == cte.alias and not table.db:
                table.replace(exp.Subquery(this=cte.this.copy(),
                                           alias=table.args["alias"].copy()))
    for table in named.tree.find_all(exp.Table):
        table.set("db", None)
    _Columns(named).settle(named.tree, [])
    _number_sources(named.tree, {}, [])
    return bare_sql(named.tree)


def _number_sources(query_tree: exp.Expression, outer: dict[str, str],
                    places: list[str]) -> None:
    """Call each source under `query` by its place, `outer` those of the queries around it."""
    if not isinstance(query_tree, exp.Select):
        for inside in (query_tree.this, query_tree.args.get("expression")):
            if isinstance(inside, exp.Query):
                _number_sources(inside, outer, places)
        return
    own = {}
    read = [query_tree.args["from_"].this] if query_tree.args.get("from_") else []
    read += [join.this for join in query_tree.args.get("joins") or []]
    for node in [*read, *(query_tree.args.get("laterals") or [])]:
        places.append(node.alias)
        own[node.alias] = f"source_{len(places)}"
        node.args["alias"].set("this", exp.to_identifier(own[node.alias]))
        if isinstance(node, exp.Subquery):
            _number_sources(node.this, outer, places)
    known = {**outer, **own}
    for column in own_parts(query_tree, exp.Column):
        if column.table in known:
            column.set("table", exp.to_identifier(known[column.table]))
    for inside in own_queries(query_tree):
        _number_sources(inside, known, places)


def _ask_for(tables: list[SourceTable], why: str) -> str:
    files = in_words([f"{table.full_name}.csv" for table in tables])
    return (f"{why}, and the SQL doesn't say which. Put {files} in inputs/, beside this "
            "notebook, tick it at Tables, then read the SQL again. Its first line, the column "
            "names, is enough.")


def _is_an_output(column: exp.Column, select: exp.Select) -> bool:
    """Whether a column of an ORDER BY, or a HAVING, is one the SELECT itself names. One inside
    a total, as the mins of HAVING SUM(mins) > 20, is a table's."""
    if name_among([each.alias for each in select.expressions if each.alias],
                  column.name) is None:
        return False
    above = column.parent
    while above is not None and above is not select and not isinstance(above, exp.AggFunc):
        if isinstance(above, (exp.Order, exp.Sort, exp.Distribute, exp.Cluster, exp.Having)):
            return not isinstance(above.parent, exp.Window)
        above = above.parent
    return False


def _names_a_variable(select: exp.Select) -> bool:
    """Whether a SELECT, or a query in it, reads a column a variable names, as a.${kind}."""
    return any(isinstance(column.this, exp.Parameter) for column in select.find_all(exp.Column))


def _name_outputs(select: exp.Select) -> list[str]:
    """Put each column of a SELECT after AS its name, one it has none of its own as Hive names
    it, _c0, and give the names."""
    names: list[str] = []
    written = []
    for at, each in enumerate(select.expressions):
        name = unused_name(hive_name(each, at), names)
        names.append(name)
        # A query as a column keeps its own brackets, inside the AS.
        written.append(exp.Alias(this=each.unalias(), alias=exp.to_identifier(name)))
    select.set("expressions", written)
    return names


def own_parts(select: exp.Expression, kind: type[exp.Expression]) -> list[exp.Expression]:
    """Each part of `kind` in a SELECT, but not those of a query inside it."""
    found = []
    waiting = list(select.iter_expressions())
    while waiting:
        node = waiting.pop(0)
        if isinstance(node, exp.Query):
            continue
        if isinstance(node, kind):
            found.append(node)
        waiting += node.iter_expressions()
    return found


def own_queries(select: exp.Select) -> list[exp.Query]:
    """Each query in a SELECT's conditions and columns, but not those its FROM reads."""
    found, waiting = [], []
    for name, value in select.args.items():
        if name != "from_":
            waiting += value if isinstance(value, list) else [value]
    while waiting:
        node = waiting.pop(0)
        if isinstance(node, exp.Join):
            waiting.append(node.args.get("on"))
        elif isinstance(node, exp.Query):
            found.append(node)
        elif isinstance(node, exp.Expression):
            waiting += node.iter_expressions()
    return found

