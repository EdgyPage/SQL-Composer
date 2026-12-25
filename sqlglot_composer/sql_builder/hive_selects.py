"""Each SELECT of someone's SQL drawn as shapes (toolbox-9-build ticket 59).

`Drawer` reads a `NamedQuery` and draws its lines, by the SELECT's own order: its FROM, each
join, its WHERE, its groups and HAVING, its windows and columns, its DISTINCT, its ORDER BY and
LIMIT. A part no shape says is a shape "as written", which holds its SQL and why. Which SELECTs
are kept whole, as written, `hive_reader.py` says, once it has checked what is drawn.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlglot import exp

from ..core.writing import sql_text
from ..workbooks import builder_answers
from ..workbooks.power_query import JOIN_KINDS, ROWS_BEFORE
from .drawing import CannotDraw, Line
from .hive_formulas import filter_conditions, formula_of, totals_as_formulas
from .hive_names import HIVES_OWN_COLUMNS, NamedQuery, own_parts, own_queries
from .hive_rows import DrawnRows, compare_answers, every_row
from .pasted import name_among, unused_name

# The parts of a SELECT the shapes are drawn from, or a query as written takes; a SELECT with
# another, such as a TABLESAMPLE, is kept whole.
PARTS_READ = {"expressions", "from_", "joins", "laterals", "where", "group", "having",
              "distinct", "order", "limit", "sort", "distribute", "cluster"}
# What a UNION, an INTERSECT or an EXCEPT may have.
SET_PARTS = {"this", "expression", "distinct", "order", "limit", "sort", "distribute",
             "cluster"}
# The totals of a Group, by SQL's own.
TOTALS = {exp.Sum: "List.Sum", exp.Max: "List.Max", exp.Min: "List.Min",
          exp.Avg: "List.Average", exp.StddevSamp: "List.StandardDeviation"}
# A join's kind, by its side and its kind in SQL.
JOINS = {"": "Inner", "INNER": "Inner", "LEFT": "LeftOuter", "RIGHT": "RightOuter",
         "FULL": "FullOuter", "LEFT ANTI": "LeftAnti"}
# Why each part is kept as written.
WHY_COLUMN = "no New column or Compare with its group gives this"
WHY_BLANKS = ("no New column gives this once a row has a blank, which one takes as 0 or as "
              "empty text")
WHY_FILTER = "a Filter compares a column with a value or another column alone"
WHY_GROUP = "a Group and total has no such total or group"
WHY_JOIN = "a Join matches columns that are equal alone"
WHY_LATERAL = "no shape makes several rows of one"
WHY_ORDER = "no shape puts the whole result in order or limits its rows"
WHY_SELECT = "the shapes drawn of this SELECT didn't give its rows"
WHY_SET = "no shape takes the rows of one query out of another's"


@dataclass
class Choices:
    """How to draw. What the check found the shapes don't give right: `whole`, the SELECTs to
    keep whole as written, by their number, and `has_no_formulas`, whether every value worked
    out is. And what SQL Builder's own SQL may have been: `unpicked`, the lines, by name, that
    keep each column, as the SQL leaves out those nothing reads with no Pick; `picks_in_each`,
    whether each SELECT inside another ends with a Pick, not the last one alone; `picks_first`,
    whether a Pick stands before the values worked out from its columns; `in_formulas`, which
    joins are a New column's formula that reads another table: "none", those of "totals", or
    "every" one; and `turns_joins`, whether a LEFT JOIN is the Join of kind RightOuter whose
    rows the SQL reads first."""

    whole: set[int] = field(default_factory=set)
    has_no_formulas: bool = False
    unpicked: set[str] = field(default_factory=set)
    picks_in_each: bool = False
    picks_first: bool = True
    in_formulas: str = "none"
    turns_joins: bool = False


@dataclass
class _Scope:
    """What each column the SELECT names is, among the columns drawn: by its alias and its own
    name, both in lower case."""

    columns: dict[tuple[str, str], str] = field(default_factory=dict)

    def add(self, alias: str, names: dict[str, str]) -> None:
        for name, column in names.items():
            self.columns[alias, name.lower()] = column

    def rename(self, renames: dict[str, str]) -> None:
        for key, column in self.columns.items():
            self.columns[key] = renames.get(column, column)

    def of(self, column: exp.Column) -> str | None:
        return self.columns.get((column.table.lower(), column.name.lower()))


class Drawer:
    """Draws the lines of a query. `lines` holds each line drawn, after those it reads, and
    `line_columns` the columns of each. `why_column_not_given` says why the conversion doesn't
    give a column, drawn as a shape of this kind with these answers after these rows, which may
    read these lines, the SQL it is drawn from, or ""."""

    def __init__(self, named: NamedQuery, choices: Choices,
                 why_column_not_given: Callable[
                     [str, dict[str, object], exp.Expression, DrawnRows, list[Line]], str]
                 ) -> None:
        self.named, self.choices = named, choices
        self._why_column_not_given = why_column_not_given
        self.lines: list[Line] = []
        self.line_columns: dict[str, list[str]] = {}
        self.selects_drawn = 0
        # How often each query of a WITH is read: one read once goes on in its reader's line.
        self._reads: dict[str, int] = {}
        for tree in [named.tree, *named.bodies.values()]:
            for table in tree.find_all(exp.Table):
                self._reads[table.name] = self._reads.get(table.name, 0) + 1

    def draw(self, result: str) -> None:
        """Draw the whole query, its last line named `result`, the others in the order a drawing
        of SQL Builder's says it had."""
        self._add_line(result, self._query_rows(self.named.tree))
        said = self.named.lines_said
        if sorted(said) == sorted(line.name for line in self.lines):
            self.lines.sort(key=lambda line: said.index(line.name))

    def why_not_given(self, kind: str, answers: dict[str, object], value: exp.Expression,
                      rows: DrawnRows) -> str:
        """Why the conversion doesn't give a column drawn after these rows as the SQL `value`,
        or ""."""
        return self._why_column_not_given(kind, answers, value, rows, self.lines)

    # --- Lines --------------------------------------------------------------------------------

    def _add_line(self, name: str, rows: DrawnRows) -> None:
        if name in self.choices.unpicked:
            rows.shown = {column: column for column in rows.columns}
        rows.finish()
        self.lines.append(Line(name, rows.start, rows.shapes))
        self.line_columns[name] = list(rows.columns)

    def _line_name(self, name: str) -> str:
        return unused_name(name, [*self.named.tables, *self.named.bodies, *self.line_columns])

    def _named_source(self, node: exp.Expression) -> tuple[str, dict[str, str]]:
        """The table or line a join, or a query inside a condition, reads as a whole, and what
        its columns are there: a line of its own for a query."""
        if isinstance(node, exp.Table) and node.name in self.named.tables:
            return node.name, {name: name for name in self.named.tables[node.name].columns}
        if isinstance(node, exp.Table):
            if node.name not in self.line_columns:
                self._add_line(node.name, self._query_rows(self.named.bodies[node.name]))
            name = node.name
        else:
            name = self._line_name(node.alias)
            self._add_line(name, self._query_rows(node.this))
        return name, {column: column for column in self.line_columns[name]}

    def _source_rows(self, node: exp.Expression) -> DrawnRows:
        """The rows a FROM reads first: a table's, a line's, or a query's own shapes, which go
        on in this line."""
        if isinstance(node, exp.Subquery):
            return self._inner_rows(node.this)
        name = node.name
        if (name in self.named.bodies and self._reads[name] == 1
                and name not in self.named.lines_said):
            return self._inner_rows(self.named.bodies[name])
        name, columns = self._named_source(node)
        is_unknown = name in self.named.tables and not self.named.tables[name].is_known
        return DrawnRows(name, list(columns), [], columns, is_unknown)

    def _inner_rows(self, query_tree: exp.Expression) -> DrawnRows:
        """The rows of a query that goes on in its reader's line."""
        rows = self._query_rows(query_tree)
        if self.choices.picks_in_each:
            rows.finish(is_whole_line=False)
        return rows

    # --- A query ------------------------------------------------------------------------------

    def _query_rows(self, query_tree: exp.Expression) -> DrawnRows:
        if isinstance(query_tree, exp.Subquery):
            return self._query_rows(query_tree.this)
        if isinstance(query_tree, exp.SetOperation):
            return self._stacked_rows(query_tree)
        number = self.selects_drawn
        self.selects_drawn += 1
        if query_tree.args.get("from_") is None:
            raise CannotDraw("This SQL has a SELECT that reads no table, "
                             f"{sql_text(query_tree)}. SQL Builder draws what is done to a "
                             "table's rows.")
        given = {name for name, value in query_tree.args.items() if value}
        reads_hives_own = any(column.name.upper() in HIVES_OWN_COLUMNS
                              for column in own_parts(query_tree, exp.Column))
        if number in self.choices.whole or reads_hives_own or not given <= PARTS_READ:
            return self._select_as_written(query_tree)
        if self.choices.turns_joins and _reads_joined_table_first(query_tree):
            query_tree = _joined_the_other_way(query_tree)
        rows = _SelectDrawer(self, query_tree).rows
        rows.leave_number_out()
        return rows

    def _stacked_rows(self, query_tree: exp.SetOperation) -> DrawnRows:
        """A UNION's rows: the first query's, with a Stack of the second, the same columns in
        the same order; each kept once where it isn't UNION ALL."""
        more = {name for name, value in query_tree.args.items() if value} - SET_PARTS
        if more:
            raise CannotDraw(f"SQL Builder can't draw the {', '.join(sorted(more))} of a "
                             f"{type(query_tree).__name__.upper()} in this SQL.")
        rows = self._query_rows(query_tree.left)
        rows.finish(is_whole_line=False)
        other = self._stacked_with(query_tree.right, rows)
        if isinstance(query_tree, exp.Union):
            rows.add("stack", {"other": other})
            if query_tree.args.get("distinct"):
                rows.keep_different()
        else:
            # Each column by its name: the table may have others the SQL doesn't say.
            joined = type(query_tree)(
                this=exp.select(*rows.columns).from_(ROWS_BEFORE),
                expression=exp.select(*rows.columns).from_(other),
                distinct=query_tree.args.get("distinct"))
            rows.write_query(joined, list(rows.columns), {other: other}, WHY_SET)
        order_rows(rows, query_tree)
        return rows

    def _stacked_with(self, query_tree: exp.Expression, first: DrawnRows) -> str:
        """The table or line stacked under `first`, its columns named as those are."""
        reads = None
        if isinstance(query_tree, exp.Select) and query_tree.args.get("from_") is not None:
            reads = query_tree.args["from_"].this.name
        rows = self._query_rows(query_tree)
        names = list(first.columns)
        if len(rows.shown) != len(names):
            raise CannotDraw("The queries of a UNION in this SQL don't give as many columns as "
                             "each other. Hive needs the same number from each.")
        shown = dict(zip(names, rows.shown.values()))
        is_whole = list(shown.values()) == rows.columns and names == rows.columns
        if not rows.shapes and is_whole and not rows.may_have_more:
            return rows.start
        repeated = [column for at, column in enumerate(shown.values())
                    if column in list(shown.values())[:at]]
        if repeated:
            for name in [name for name, column in shown.items() if column in repeated][1:]:
                column = rows.new_name(name)
                copied = {"formula": f"[@{shown[name]}]"}
                value = exp.column(shown[name])
                why = self.why_not_given("new_column", copied, value, rows)
                if why:
                    rows.write_column(column, value, {}, why)
                else:
                    rows.add("new_column", {"name": column, **copied})
                shown[name] = column
        rows.shown = shown
        name = self._line_name("stacked")
        if reads in self.named.bodies and reads not in self.line_columns:
            name = reads  # its shapes are this line's
        self._add_line(name, rows)
        return name

    # --- A SELECT kept whole ------------------------------------------------------------------

    def _select_as_written(self, select: exp.Select) -> DrawnRows:
        """A SELECT as one shape "as written", over the rows its FROM reads first."""
        source = select.args["from_"].this
        rows = self._source_rows(source)
        scope = _Scope()
        scope.add(source.alias.lower(), rows.shown | {
            name: name for name in HIVES_OWN_COLUMNS})
        written, others = select.copy(), {}
        written.args["from_"].set("this", exp.to_table(ROWS_BEFORE))
        for join, kept in zip(select.args.get("joins") or [], written.args.get("joins") or []):
            other, _ = self._named_source(join.this)
            others[other] = other
            kept.set("this", exp.alias_(exp.to_table(other), join.this.alias, table=True))
        self.name_tables_in(written, others)
        has_one_source = not written.args.get("joins") and not written.args.get("laterals")
        put_rows_columns_in(written, scope, "" if has_one_source else ROWS_BEFORE)
        columns = [each.alias for each in select.expressions]
        for each in list(written.expressions):
            if isinstance(each.this, exp.Column) and each.this.name == each.alias:
                each.replace(each.this)
        rows.write_query(written, columns, others, WHY_SELECT)
        rows.shown = {column: column for column in columns}
        return rows

    def name_tables_in(self, tree: exp.Expression, others: dict[str, str]) -> None:
        """Name each table a query inside `tree` reads as the drawing does, a line of its own
        for a query of the WITH, and add it to `others`."""
        for table in tree.find_all(exp.Table):
            if table.name == ROWS_BEFORE or table.name in others:
                continue
            name, _ = self._named_source(table)
            others[name] = name


def has_joined_table_first(query_tree: exp.Query) -> bool:
    """Whether a SELECT in a query may be a Join of kind RightOuter."""
    return any(map(_reads_joined_table_first, query_tree.find_all(exp.Select)))


def _reads_joined_table_first(select: exp.Select) -> bool:
    """Whether a SELECT has one LEFT JOIN, and its FROM the alias SQL Builder's SQL gives the
    table a Join brings in, as a Join of kind RightOuter is written."""
    joins = select.args.get("joins") or []
    return (len(joins) == 1 and joins[0].side == "LEFT" and joins[0].kind in ("", "OUTER")
            and select.args.get("from_") is not None
            and re.fullmatch(r"j\d*", select.args["from_"].this.alias) is not None)


def _joined_the_other_way(select: exp.Select) -> exp.Select:
    """A copy of a SELECT whose one LEFT JOIN is the RIGHT JOIN of the same rows."""
    select = select.copy()
    source, [join] = select.args["from_"], select.args["joins"]
    first, joined = source.this.copy(), join.this.copy()
    source.set("this", joined)
    join.set("this", first)
    join.set("side", "RIGHT")
    return select


def put_rows_columns_in(tree: exp.Expression, scope: _Scope, owner: str) -> None:
    """Name each column of the rows before in Hive to be kept as written: after `owner` where it
    stands beside others, or in a query inside it, after ROWS_BEFORE."""
    outside = {id(column) for column in own_parts(tree, exp.Column)}
    if isinstance(tree, exp.Column):
        outside.add(id(tree))
    for column in list(tree.find_all(exp.Column)):
        name = scope.of(column)
        if name is None:
            continue
        column.set("this", exp.to_identifier(name))
        after = owner if id(column) in outside else ROWS_BEFORE
        column.set("table", exp.to_identifier(after) if after else None)
    inside = own_queries(tree) if isinstance(tree, exp.Select) else tree.find_all(exp.Select)
    for query_tree in inside:
        _write_plainly(query_tree)


def _write_plainly(query_tree: exp.Query) -> None:
    """Take out the aliases a query inside Hive as written doesn't need: those of its one table,
    where it reads no column of the rows before."""
    if not isinstance(query_tree, exp.Select) or query_tree.args.get("joins") or (
            query_tree.args.get("laterals")) or query_tree.args.get("from_") is None:
        return
    source = query_tree.args["from_"].this
    columns = own_parts(query_tree, exp.Column)
    if not isinstance(source, exp.Table) or own_queries(query_tree) or any(
            column.table != source.alias.lower() for column in columns):
        return
    for column in columns:
        column.set("table", None)
    source.set("alias", None)


def order_rows(rows: DrawnRows, query_tree: exp.Query) -> None:
    """Draw a query's ORDER BY, LIMIT and their like, as written, on the rows it shows. An ORDER
    BY or a LIMIT goes under the SELECT before it; the rest are a SELECT of their own, which
    says each column, as the table may have more."""
    names = ("distribute", "cluster", "sort", "order", "limit")
    clauses = {name: query_tree.args[name] for name in names if query_tree.args.get(name)}
    if not clauses:
        return
    rows.finish(is_whole_line=False)
    ordered = every_row()
    if clauses.keys() & {"distribute", "cluster", "sort"}:
        ordered.set("expressions", [exp.column(name) for name in rows.columns])
    for name, clause in clauses.items():
        ordered.set(name, clause.copy())
    for column in ordered.find_all(exp.Column):
        column.set("table", None)
    rows.write_query(ordered, list(rows.columns), {}, WHY_ORDER)


# --- One SELECT -------------------------------------------------------------------------------


class _SelectDrawer:
    """Draws one SELECT into `rows`, in the order Hive works it out."""

    def __init__(self, drawer: Drawer, select: exp.Select) -> None:
        self.drawer = drawer
        self.select = select.copy()
        source = self.select.args["from_"].this
        self.rows = drawer._source_rows(source)
        self.scope = _Scope()
        self.scope.add(source.alias.lower(), self.rows.shown)
        self._conditions = self._where_parts()
        # The formula each column of a join drawn as New columns is, by its alias and its name.
        self._looked_up: dict[tuple[str, str], str] = {}
        for join in self.select.args.get("joins") or []:
            if not self._look_up(join):
                self._join(join)
        for lateral in self.select.args.get("laterals") or []:
            self._lateral(lateral)
        self._filter(self._conditions)
        self._group()
        self._show_columns()
        if self.select.args.get("distinct"):
            self.rows.keep_different()
        self._order()

    def _where_parts(self) -> list[exp.Expression]:
        where = self.select.args.get("where")
        if where is None:
            return []
        condition = where.this.unnest()
        return list(condition.flatten()) if isinstance(condition, exp.And) else [condition]

    # --- Joins --------------------------------------------------------------------------------

    def _join(self, join: exp.Join) -> None:
        """Draw a join: a Join where it matches equal columns, what else its ON says a Filter;
        else as written."""
        alias = join.this.alias.lower()
        other, columns = self.drawer._named_source(join.this)
        kind = JOINS.get(" ".join(part for part in (join.side, join.kind) if part
                                  and part not in ("OUTER", "INNER", "CROSS")))
        pairs, rest = self._matched(join, alias)
        needed = self._columns_needed(join, alias, columns)
        if kind == "LeftOuter" and pairs and not rest:
            kind = self._anti_kind(alias, pairs, kind)
            needed = self._columns_needed(join, alias, columns)
        if kind == "Inner" and pairs:
            for before, key in pairs:
                self.scope.add(alias, {key: before})
            needed = [name for name in needed if self.scope.columns.get(
                (alias, name.lower())) is None]
            rest_after, rest = rest, []
            self._conditions = rest_after + self._conditions
        if kind not in JOIN_KINDS or not pairs or rest:
            self._join_as_written(join, alias, other, needed)
            return
        renames = self.rows.rename_away(needed)
        self.scope.rename(renames)
        keys = [renames.get(before, before) for before, _ in pairs]
        self.rows.add("join", {"other": other, "keys": keys,
                               "other_keys": [key for _, key in pairs], "kind": kind,
                               "columns": needed})
        self.scope.add(alias, {name: name for name in needed})

    def _look_up(self, join: exp.Join) -> bool:
        """Take a join as what a New column's formula reads another table by, as SUMIFS and
        XLOOKUP do, where the choices say so; else give False."""
        choice = self.drawer.choices.in_formulas
        node, alias = join.this, join.this.alias.lower()
        matched: dict[str, str] = {}
        if choice == "none" or join.args.get("on") is None and join.kind != "CROSS":
            return False
        if join.kind != "CROSS":
            pairs, rest = self._matched(join, alias)
            matched = {key: before for before, key in pairs}
            if join.side != "LEFT" or join.kind not in ("", "OUTER") or rest:
                return False
        formulas = None
        if isinstance(node, exp.Subquery) and isinstance(node.this, exp.Select):
            source = node.this.args["from_"].this
            if self._is_table_or_line(source):
                name, _ = self.drawer._named_source(source)
                formulas = totals_as_formulas(node.this, name, matched)
        elif choice == "every" and len(matched) == 1 and self._is_table_or_line(node):
            name, columns = self.drawer._named_source(node)
            [(key, before)] = matched.items()
            formulas = {column: f"XLOOKUP([@{before}], {name}[{key}], {name}[{column}])"
                        for column in columns}
        for column, formula in (formulas or {}).items():
            self._looked_up[alias, column.lower()] = formula
        return formulas is not None

    def _is_table_or_line(self, node: exp.Expression) -> bool:
        """Whether a formula can name what a FROM reads."""
        return isinstance(node, exp.Table) and (
            node.name in self.drawer.named.tables or node.name in self.drawer.named.lines_said)

    def _formula_looking_up(self, value: exp.Expression) -> str | None:
        """The formula of a value that reads a column of `_looked_up`, or None."""
        found: list[str] = []

        def looked_up(node: exp.Expression) -> exp.Expression:
            column, otherwise = node, ""
            if isinstance(node, exp.Coalesce) and len(node.expressions) == 1:
                column, otherwise = node.this, formula_of(node.expressions[0]) or ""
            formula = None
            if isinstance(column, exp.Column):
                formula = self._looked_up.get((column.table.lower(), column.name.lower()))
            if formula is None:
                return node
            if formula.startswith("XLOOKUP") and otherwise:
                formula = f"{formula.removesuffix(')')}, {otherwise})"
            found.append(formula)
            placeholder = f"looked_up_{len(found)}"
            return exp.column(placeholder)

        written = formula_of(self._in_rows(value.copy().transform(looked_up)))
        if written is None or not found:
            return None
        for at, formula in enumerate(found, start=1):
            written = written.replace(f"[@looked_up_{at}]", formula)
        return written

    def _matched(self, join: exp.Join, alias: str
                 ) -> tuple[list[tuple[str, str]], list[exp.Expression]]:
        """The pairs of equal columns a join matches, one of the rows before with the other
        table's, and what else its condition says. A join with no ON takes the pairs its WHERE
        holds."""
        condition = join.args.get("on")
        parts = []
        if condition is not None:
            condition = condition.unnest()
            parts = list(condition.flatten()) if isinstance(condition, exp.And) else [condition]
        elif join.kind == "CROSS" or not join.side:
            parts = [part for part in self._conditions if self._pair_of(part, alias)]
            self._conditions = [part for part in self._conditions if part not in parts]
        pairs = [self._pair_of(part, alias) for part in parts]
        rest = [part for part, pair in zip(parts, pairs) if pair is None]
        return [pair for pair in pairs if pair is not None], rest

    def _pair_of(self, part: exp.Expression, alias: str) -> tuple[str, str] | None:
        part = part.unnest()
        if not isinstance(part, exp.EQ):
            return None
        for one, other in ((part.this, part.expression), (part.expression, part.this)):
            if (isinstance(one, exp.Column) and isinstance(other, exp.Column)
                    and other.table == alias and self.scope.of(one) is not None):
                return self.scope.of(one), other.name
        return None

    def _columns_needed(self, join: exp.Join, alias: str, columns: dict[str, str]) -> list[str]:
        """The other table's columns the SELECT reads outside this join's own condition."""
        inside = set()
        if join.args.get("on") is not None:
            inside = {id(column) for column in join.args["on"].find_all(exp.Column)}
        read = [column.name for column in self.select.find_all(exp.Column)
                if column.table == alias and id(column) not in inside]
        for condition in self._conditions:
            read += [column.name for column in condition.find_all(exp.Column)
                     if column.table == alias]
        moved = []
        if join.args.get("on") is not None and join.kind in ("", "INNER") and not join.side:
            pairs, rest = self._matched(join, alias)
            moved = rest if pairs else []  # to a Filter, as `_join` does
        for condition in moved:
            read += [column.name for column in condition.find_all(exp.Column)
                     if column.table == alias]
        return [name for name in columns if name_among(read, name) is not None]

    def _anti_kind(self, alias: str, pairs: list[tuple[str, str]], kind: str) -> str:
        """LeftAnti for a LEFT JOIN whose WHERE keeps the rows that match none, and which is
        read nowhere else: that condition is then the join's."""
        read = [column for column in self.select.find_all(exp.Column) if column.table == alias
                and column.find_ancestor(exp.Join) is None]
        for condition in self._conditions:
            tested = condition.unnest()
            if (isinstance(tested, exp.Is) and isinstance(tested.expression, exp.Null)
                    and isinstance(tested.this, exp.Column) and tested.this.table == alias
                    and tested.this.name in [key for _, key in pairs] and len(read) == 1):
                # What the SQL says before it, of the rows before alone, is a Filter before.
                at = [each is condition for each in self._conditions].index(True)
                first = list(filter(self._reads_the_rows_alone, self._conditions[:at]))
                self._filter(first)
                drawn = {id(each) for each in [condition, *first]}
                self._conditions = [each for each in self._conditions if id(each) not in drawn]
                self.select.args["where"].this.replace(exp.true())
                return "LeftAnti"
        return kind

    def _reads_the_rows_alone(self, condition: exp.Expression) -> bool:
        """Whether a condition reads columns of the rows drawn so far alone."""
        return all(self.scope.of(column) is not None
                   for column in condition.find_all(exp.Column))

    def _join_as_written(self, join: exp.Join, alias: str, other: str, needed: list[str]
                         ) -> None:
        """A join no Join draws, over the rows before."""
        given = {name: self.rows.new_name(name) for name in needed}
        written = join.copy()
        written.set("this", exp.alias_(exp.to_table(other), alias, table=True))
        others = {other: other}
        self.drawer.name_tables_in(written, others)
        self._write_beside(alias, given, {"joins": [written]}, others, WHY_JOIN)

    def _lateral(self, lateral: exp.Lateral) -> None:
        """A LATERAL VIEW, as written, over the rows before."""
        alias = lateral.alias.lower()
        names = [column.name for column in lateral.args["alias"].columns] or ["col"]
        given = {name: self.rows.new_name(name) for name in names}
        self._write_beside(alias, given, {"laterals": [lateral.copy()]}, {}, WHY_LATERAL)

    def _write_beside(self, alias: str, given: dict[str, str],
                      clause: dict[str, list[exp.Expression]], others: dict[str, str],
                      why: str) -> None:
        """A query as written that keeps every column of the rows before and adds those of
        `given`, each by its new name, that `clause`, a join or a LATERAL VIEW, brings."""
        kept = [exp.column(name, table=ROWS_BEFORE) for name in self.rows.columns]
        added = [exp.alias_(exp.column(name, table=alias), column)
                 for name, column in given.items()]
        query_tree = exp.select(*kept, *added).from_(exp.to_table(ROWS_BEFORE))
        for name, parts in clause.items():
            query_tree.set(name, parts)
        put_rows_columns_in(query_tree, self.scope, ROWS_BEFORE)
        self.rows.write_query(query_tree, [*self.rows.columns, *given.values()], others, why)
        self.scope.add(alias, given)

    # --- Filters ------------------------------------------------------------------------------

    def _in_rows(self, value: exp.Expression) -> exp.Expression:
        """A value of the SELECT's over the rows drawn: each column by its name there, with no
        brackets round one alone, as a total has once it is one."""
        whole = exp.Paren(this=value.copy())
        put_rows_columns_in(whole, self.scope, "")
        for brackets in list(whole.this.find_all(exp.Paren)):
            if isinstance(brackets.unnest(), exp.Column):
                brackets.replace(brackets.unnest().copy())
        return whole.this.copy()

    def _filter(self, conditions: list[exp.Expression]) -> None:
        """Draw conditions that all hold: one Filter of those it says, then each other as
        written."""
        conditions = [self._in_rows(condition) for condition in conditions]
        said = [each for each in conditions if filter_conditions(each) is not None]
        if said and not self.rows.keep_where(said):
            for condition in said:  # each alone, as a group of one stands among no others
                self.rows.keep_where([condition])
        for condition in conditions:
            if condition not in said:
                others: dict[str, str] = {}
                self.drawer.name_tables_in(condition, others)
                self.rows.write_filter(condition, others, WHY_FILTER)

    # --- Groups -------------------------------------------------------------------------------

    def _group(self) -> None:
        """Draw a GROUP BY, or totals of the whole table, then the HAVING. What the SELECT says
        of them after it reads the group's own columns."""
        group = self.select.args.get("group")
        totals = [each for each in own_parts(self.select, exp.AggFunc)
                  if not _is_the_windows(each)]
        if group is None and not totals:
            return
        keys = self._group_keys(group)
        by_text: dict[str, exp.Expression] = {}
        for total in totals:
            by_text.setdefault(sql_text(total), total)
        has_only_columns = group is None or not any(
            value for name, value in group.args.items() if name != "expressions")
        names = {text: self._total_name(total, [*keys.values()], at)
                 for at, (text, total) in enumerate(by_text.items())}
        for text, name in list(names.items()):
            names[text] = unused_name(name, [*keys.values(), *[
                other for each, other in names.items() if each != text]])
        drawn = {names[text]: self._total_answers(total) for text, total in by_text.items()}
        if has_only_columns and drawn and None not in drawn.values():
            self._draw_group(list(keys.values()), drawn)
        elif has_only_columns and not drawn:
            self.rows.shown = {column: column for column in keys.values()}
            self.rows.keep_different()
        else:
            self._group_as_written(keys, {names[text]: total
                                          for text, total in by_text.items()}, group)
        self._read_the_group(keys, names)
        having = self.select.args.get("having")
        if having is not None:
            condition = having.this.unnest()
            parts = list(condition.flatten()) if isinstance(condition, exp.And) else [condition]
            self._filter([self._without_aliases(part) for part in parts])

    def _without_aliases(self, condition: exp.Expression) -> exp.Expression:
        """A HAVING's condition, each name the SELECT gives a column as what it stands for."""
        named = {each.alias.lower(): each.this for each in self.select.expressions}

        def written_out(node: exp.Expression) -> exp.Expression:
            if isinstance(node, exp.Column) and not node.table and node.name.lower() in named:
                return named[node.name.lower()].copy()
            return node
        return condition.transform(written_out)

    def _group_keys(self, group: exp.Group | None) -> dict[str, str]:
        """Each key's SQL with its column in the rows, one worked out first where it is no
        column: named as the SELECT names it."""
        keys = {}
        for at, key in enumerate(group.expressions if group is not None else [], start=1):
            if isinstance(key, exp.Literal) and key.name.isdigit():
                key = self.select.expressions[int(key.name) - 1].this
            text = sql_text(key)
            name = f"key_{at}"
            for each in self.select.expressions:
                if sql_text(each.this) == text:
                    name = each.alias
            keys[text] = self._column_of(key, name)
        return keys

    def _column_of(self, value: exp.Expression, name: str) -> str:
        """The column of the rows a value is, drawn first where it is none yet."""
        if isinstance(value, exp.Column) and self.scope.of(value) is not None:
            return self.scope.of(value)
        name = self.rows.new_name(name)
        self._add_value(name, value)
        return name

    def _total_name(self, total: exp.Expression, taken: list[str], at: int) -> str:
        """A total's name: the SELECT's own where a column is that total alone."""
        for each in self.select.expressions:
            if each.this == total and name_among(taken, each.alias) is None:
                return each.alias
        return f"total_{at + 1}"

    def _total_answers(self, total: exp.Expression) -> dict[str, object] | None:
        """A Group's total: its kind, and the value it is of, or None where there is none
        such."""
        value = total.this
        if isinstance(total, exp.Count):
            if isinstance(value, exp.Distinct) and len(value.expressions) == 1:
                return {"kind": builder_answers.COUNT_DIFFERENT, "of": value.expressions[0]}
            is_every_row = isinstance(value, (exp.Star, exp.Literal)) and not total.expressions
            return {"kind": builder_answers.COUNT_ROWS, "of": None} if is_every_row else None
        if type(total) not in TOTALS or isinstance(value, exp.Distinct):
            return None
        return {"kind": TOTALS[type(total)], "of": value}

    def _draw_group(self, keys: list[str], totals: dict[str, dict[str, object]]) -> None:
        answers = []
        for name, total in totals.items():
            column = ""
            if total["of"] is not None:
                column = self._column_of(total["of"], f"{name}_value")
            answers.append({"name": name, "kind": total["kind"], "column": column})
        self.rows.add("group", {"keys": keys, "totals": answers})

    def _group_as_written(self, keys: dict[str, str], totals: dict[str, exp.Expression],
                          group: exp.Group | None) -> None:
        """A GROUP BY no Group draws, over the rows before."""
        others: dict[str, str] = {}
        given = [exp.alias_(self._in_rows(total), name) for name, total in totals.items()]
        query_tree = exp.select(*[exp.column(name) for name in keys.values()], *given).from_(
            exp.to_table(ROWS_BEFORE))
        if group is not None:
            whole = self._in_rows(group)
            whole.set("expressions", [exp.column(name) for name in keys.values()])
            query_tree.set("group", whole)
        for each in given:
            self.drawer.name_tables_in(each, others)
        self.rows.write_query(query_tree, [*keys.values(), *totals], others, WHY_GROUP)

    def _read_the_group(self, keys: dict[str, str], names: dict[str, str]) -> None:
        """Have the SELECT's columns and HAVING read the group's keys and totals."""
        group_alias = "the group"
        self.scope.columns = {place: column for place, column in self.scope.columns.items()
                              if column in keys.values()}
        self.scope.add(group_alias, {name: name for name in [*keys.values(), *names.values()]})

        def read(node: exp.Expression) -> exp.Expression:
            text = sql_text(node) if isinstance(node, (exp.Condition, exp.Func)) else ""
            name = names.get(text) if isinstance(node, exp.AggFunc) else keys.get(text)
            if name is None or _is_the_windows(node):
                return node
            return exp.column(name, table=group_alias)

        self.select.set("expressions", [each.transform(read) for each in
                                        self.select.expressions])
        if self.select.args.get("having") is not None:
            self.select.set("having", self.select.args["having"].transform(read))
        if self.select.args.get("order") is not None:
            self.select.set("order", self.select.args["order"].transform(read))

    # --- Columns ------------------------------------------------------------------------------

    def _show_columns(self) -> None:
        """Draw each column of the SELECT that isn't one of the rows, and show them all."""
        if self.drawer.choices.picks_first:
            self._pick_first()
        shown: dict[str, str] = {}
        for each in self.select.expressions:
            name, value = each.alias, each.this
            column = self._column_of(value, name)
            if column in shown.values():
                column = self.rows.new_name(name)
                self._add_value(column, value)
            shown[name] = column
        self.rows.shown = shown

    def _pick_first(self) -> None:
        """Draw a Pick of the columns the SELECT starts with where all else it says reads those
        alone: after the values it works out, a Pick would take a query more in the SQL."""
        named = [each.alias for each in self.select.expressions]
        columns = [self.scope.of(each.this) if isinstance(each.this, exp.Column) else None
                   for each in self.select.expressions]
        plain = columns[:columns.index(None)] if None in columns else []
        read = {self.scope.of(column) for column in self.select.find_all(exp.Column)
                if column.find_ancestor(exp.Join, exp.Where, exp.Having) is None}
        if plain and named[:len(plain)] == plain and set(plain) < set(self.rows.columns) and (
                read <= {*plain, None} and not any(columns[len(plain):])):
            self.rows.add("pick", {"columns": plain, "renames": {}})

    def _add_value(self, name: str, value: exp.Expression) -> None:
        """Draw a value of each row as a new column: a Compare, a New column, or as written."""
        looking_up = self._formula_looking_up(value) if self._looked_up else None
        if looking_up is not None:
            self.rows.add("new_column", {"name": name, "formula": looking_up})
            return
        given = self._in_rows(value)
        if self._compare(name, given):
            return
        formula = None if self.drawer.choices.has_no_formulas else formula_of(given)
        why = WHY_COLUMN
        if formula is not None:
            why = self.drawer.why_not_given("new_column", {"formula": formula}, given,
                                            self.rows)
        if not why:
            self.rows.add("new_column", {"name": name, "formula": formula})
            return
        others: dict[str, str] = {}
        self.drawer.name_tables_in(given, others)
        self.rows.write_column(name, given, others, why)

    def _compare(self, name: str, value: exp.Expression) -> bool:
        """Draw a window a Compare with its group gives, or give False."""
        total_of_group = isinstance(value, exp.Coalesce) and value.expressions == [
            exp.Literal.number(0)]
        window = value.this if total_of_group else value
        if not isinstance(window, exp.Window) or not all(
                isinstance(key, exp.Column) for key in window.args.get("partition_by") or []):
            return False
        keys = [key.name for key in window.args.get("partition_by") or []]
        order = _order_answers(window.args.get("order"))
        if order is None or len(set(keys)) < len(keys):
            return False
        inside = window.this
        is_sum = isinstance(inside, exp.Sum) and isinstance(inside.this, exp.Column)
        frame = window.args.get("spec")
        if isinstance(inside, exp.RowNumber) and order and frame is None:
            self.rows.add("compare", {"name": name, **compare_answers(
                builder_answers.ROW_NUMBER, keys, "", order)})
        elif isinstance(inside, exp.Rank) and len(order) == 1 and frame is None:
            self.rows.add("compare", {"name": name, **compare_answers(
                builder_answers.RANK, keys, "", order)})
        elif is_sum and not order and frame is None:
            total = compare_answers(builder_answers.GROUP_TOTAL, keys, inside.this.name, [])
            if self.drawer.why_not_given("compare", total, value, self.rows):
                return False
            self.rows.add("compare", {"name": name, **total})
        elif is_sum and not total_of_group and len(order) == 1 and _is_up_to_this_row(frame):
            self.rows.add("compare", {"name": name, **compare_answers(
                builder_answers.RUNNING_TOTAL, keys, inside.this.name, order)})
        else:
            return False
        return True

    # --- The end ------------------------------------------------------------------------------

    def _order(self) -> None:
        """Draw the ORDER BY and LIMIT, as written, each column by the name it shows, or, where
        the SELECT doesn't show it, before the others are left out."""
        order = self.select.args.get("order")
        shown = {column: name for name, column in self.rows.shown.items()}
        columns = list(order.find_all(exp.Column)) if order is not None else []
        by_name = {}
        for column in columns:
            drawn = self.scope.of(column)
            if drawn is not None:
                by_name[id(column)] = drawn
        if all(drawn in shown for drawn in by_name.values()):
            for column in columns:
                if id(column) in by_name:
                    column.replace(exp.column(shown[by_name[id(column)]]))
            order_rows(self.rows, self.select)
            return
        shown_after = dict(self.rows.shown)
        self.rows.shown = {column: column for column in self.rows.columns}
        for column in columns:
            name = by_name.get(id(column)) or shown_after.get(column.name, column.name)
            column.replace(exp.column(name))
        order_rows(self.rows, self.select)
        self.rows.shown = shown_after


def _is_the_windows(node: exp.Expression) -> bool:
    """Whether a function is what a window works out, as the SUM of SUM(x) OVER ()."""
    if isinstance(node.parent, (exp.IgnoreNulls, exp.RespectNulls)):
        node = node.parent
    return isinstance(node.parent, exp.Window) and node.arg_key == "this"


def _order_answers(order: exp.Order | None) -> list[dict[str, str]] | None:
    """What a window's rows are in order of, or None where it is more than columns, or puts the
    blanks where Hive doesn't."""
    answers = []
    for each in order.expressions if order is not None else []:
        is_descending = bool(each.args.get("desc"))
        if not isinstance(each.this, exp.Column) or bool(
                each.args.get("nulls_first")) == is_descending:
            return None
        answers.append({"column": each.this.name,
                        "direction": "descending" if is_descending else "ascending"})
    return answers


def _is_up_to_this_row(frame: exp.WindowSpec | None) -> bool:
    """Whether a window's frame is Hive's own for an ORDER BY: every row up to this one, and
    those that tie with it."""
    if frame is None:
        return True
    return (frame.args.get("kind") == "RANGE" and frame.args.get("start") == "UNBOUNDED"
            and frame.args.get("start_side") == "PRECEDING"
            and frame.args.get("end") in ("CURRENT ROW", None))
