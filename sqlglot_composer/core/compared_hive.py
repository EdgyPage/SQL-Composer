"""Two queries compared: the columns and the lines of each, written one way, and the one query
that compares their rows.

compare_hive and compare_with_original, in comparisons.py, call it. It reads and writes Hive as
writing.py does, and stands apart from it as SQL Builder, whose folder holds writing.py,
compares no queries (toolbox-9-build ticket 65).
"""

from __future__ import annotations

from sqlglot import exp
from sqlglot.errors import SqlglotError, UnsupportedError
from sqlglot.optimizer.eliminate_subqueries import eliminate_subqueries
from sqlglot.optimizer.scope import Scope, traverse_scope

from ..sql_builder.core.trees import plain_name
from ..sql_builder.core.writing import (dotted_lower_name, name_in_hive, read_hive,
                                        reason_in_plain_words, sql_text)
from .refusals import refuse


def _is_a_set_line(tree: exp.Expression) -> bool:
    """Whether a statement is a SET line, such as SET hive.exec.parallel=true: one that sets
    the session, not the rows. One sqlglot can't look inside, such as SET hivevar:day=..., it
    reads as a Command."""
    return isinstance(tree, exp.Set) or (isinstance(tree, exp.Command)
                                         and str(tree.this).upper() == "SET")


def _query_to_compare(text: str, call: str, whose: str) -> exp.Expression:
    """The one query in Hive text, read by sqlglot: a SELECT, a Stack of them, or the SELECT of
    an INSERT, which is taken from it with its WITH. SET lines are passed over, as they set
    the session, not the rows. Anything else is refused, in the name of `call`, saying `whose`
    text it was, such as "the original"."""
    try:
        read = read_hive(text)
    except SqlglotError as error:
        refuse(
            what=f"{call}: sqlglot can't read {whose} as Hive: "
            f"{reason_in_plain_words(error)}.",
            why="It reads the Hive with sqlglot to compare it, as the Toolbox reads back its "
            "own.",
            fix="Check that it is the Hive that runs at work, pasted whole. If it runs there, "
            "sqlglot doesn't know a part of it: compare the two by eye, with "
            "print(to_hive(s)).",
            error=ValueError,
        )
    settings = [tree for tree in read if _is_a_set_line(tree)]
    read = [tree for tree in read if not _is_a_set_line(tree)]
    if len(read) != 1:
        besides = " besides its SET lines" if settings else ""
        refuse(
            what=f"{call}: {whose} holds {len(read)} statements{besides}, where one query "
            "goes.",
            why="It is compared as one query, whose rows are the ones to compare.",
            fix="Pass that query alone: any statement before or after it runs at work apart "
            "from it. SET lines may stay, as they set the session, not the rows.",
            error=ValueError,
        )
    tree = read[0]
    if isinstance(tree, exp.Insert):
        query, around = tree.expression, tree.args.get("with_")
        if around is not None and query.args.get("with_") is None:
            query.set("with_", around)
        tree = query
    while isinstance(tree, exp.Subquery):
        tree = tree.this
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        refuse(
            what=f"{call}: {whose} isn't a query that gives rows: it is a "
            f"{tree.key.upper()} statement.",
            why="It is compared by the rows it gives, and only a SELECT gives rows.",
            fix="Pass its SELECT, or an INSERT ... SELECT, whose SELECT is taken.",
            error=ValueError,
        )
    for node in tree.find_all(exp.Expression):
        node.comments = None
    return tree


def query_columns(text: str, call: str, whose: str,
                  columns_of: dict[str, list[str]] | None = None) -> list[str]:
    """The names of the columns a query gives, as Hive names them: an unnamed calculation is
    _c0, _c1 and so on by its place, and a * or t.* the columns it stands for, where
    _name_stars finds them, with `columns_of`; else it stays *."""
    tree = _query_to_compare(text, call, whose)
    _name_stars(tree, columns_of or {})
    return _names_given(tree)


def _names_given(query: exp.Expression) -> list[str]:
    """The names of the columns a query gives, as Hive names them: an unnamed calculation is
    _c0, _c1 and so on by its place, and a * or t.* is *. A Stack's columns are named by its
    first query."""
    while not isinstance(query, exp.Select):
        query = query.this
    return [(column.output_name or f"_c{place}") if not isinstance(column, exp.Star) else "*"
            for place, column in enumerate(query.expressions)]


def normalised_query(text: str, call: str, whose: str,
                     columns_of: dict[str, list[str]] | None = None) -> list[str]:
    """A query's lines, read by sqlglot and written out one way, so that only what changes the
    query differs between two of them: not spacing, case, backticks, comments, a ;, brackets
    that change nothing, INNER or OUTER, AS, ASC, the short name a table is called by, a
    query in brackets in FROM or JOIN in place of the Derived table in WITH that the Toolbox
    writes, nor a * in place of the columns it stands for, where _name_stars finds them,
    with `columns_of`."""
    tree = _query_to_compare(text, call, whose)
    _write_words_one_way(tree)
    tree = eliminate_subqueries(tree)
    _name_stars(tree, columns_of or {})
    _write_words_one_way(tree)
    _call_tables_by_their_names(tree)
    for named in list(tree.find_all(exp.Alias)):
        if isinstance(named.this, exp.Column) and named.alias == named.this.name:
            named.replace(named.this)
    for table in tree.find_all(exp.Table):
        if table.alias == table.name:
            table.set("alias", None)
    for ordered in tree.find_all(exp.Ordered):
        if not ordered.args.get("desc"):
            # ASC written out, as the Toolbox writes it, is the default.
            ordered.set("desc", False)
    _take_out_needless_brackets(tree)
    return _written_back(tree, call, whose).splitlines()


def _name_stars(tree: exp.Expression, columns_of: dict[str, list[str]]) -> None:
    """Write each * and t.* a query gives as the columns it stands for, each with the name of
    what it reads, where it finds them: a Derived table's or a query's in brackets, or a
    table's that `columns_of` lists, by its database.name in lower case, as Hive gives them,
    its partition columns last. A * over anything else is left as it is."""
    try:
        scopes = list(traverse_scope(tree))  # each query inside another before it
    except SqlglotError:
        return
    for scope in scopes:
        query = scope.expression
        if not isinstance(query, exp.Select):
            continue
        reads = [read for read in [query.args.get("from_")] + (query.args.get("joins") or [])
                 if read is not None]
        named = [read.this.alias_or_name for read in reads]
        given = []
        for one in query.expressions:
            if isinstance(one, exp.Star):
                found = [_columns_under_name(scope, name, columns_of) for name in named]
                if found and None not in found:
                    for columns in found:
                        given += columns
                else:
                    given.append(one)
            elif isinstance(one, exp.Column) and isinstance(one.this, exp.Star):
                given += _columns_under_name(scope, one.table, columns_of) or [one]
            else:
                given.append(one)
        query.set("expressions", given)


def _columns_under_name(scope: Scope, name: str, columns_of: dict[str, list[str]]
                        ) -> list[exp.Column] | None:
    """The columns of what a query reads under `name`, as a * gives them, each with that name
    before it: a Derived table's or a query's in brackets, or a table's `columns_of` lists;
    None where they can't be told."""
    read = scope.selected_sources.get(name)
    if read is None:
        return None
    node, source = read
    if not isinstance(source, Scope):
        names = columns_of.get(dotted_lower_name(node))
        return None if names is None else [exp.column(column, table=name) for column in names]
    names = _names_given(source.expression)
    return None if "*" in names else [exp.column(column, table=name) for column in names]


def _written_back(tree: exp.Expression, call: str, whose: str) -> str:
    """Hive someone else wrote, read by sqlglot, written out again; refused where sqlglot reads
    a part of it that it can't write back as Hive."""
    try:
        return sql_text(tree, pretty=True)
    except UnsupportedError as error:
        refuse(
            what=f"{call}: sqlglot reads {whose}, but can't write it back as Hive: "
            f"{reason_in_plain_words(error)}.",
            why="It compares the Hive as sqlglot writes it out, and sends nothing it can't "
            "write.",
            fix="Compare that part by eye, with print(to_hive(s)); the rest of the Toolbox "
            "works as usual.",
            error=ValueError,
        )


def _write_words_one_way(tree: exp.Expression) -> None:
    """Each name in lower case, in backticks only where Hive needs them; each function Hive
    has that sqlglot doesn't know in upper case, as sqlglot writes those it knows; and a join
    without INNER or OUTER, which change nothing."""
    for name in tree.find_all(exp.Identifier):
        lower = name.name.lower()  # Hive reads a name whatever its case
        name.set("this", lower)
        name.set("quoted", not plain_name(lower))
    for function in tree.find_all(exp.Anonymous):
        if isinstance(function.this, str):
            function.set("this", function.this.upper())
    for join in tree.find_all(exp.Join):
        if (join.args.get("kind") or "").upper() in ("INNER", "OUTER"):
            join.set("kind", None)


def _call_tables_by_their_names(tree: exp.Expression) -> None:
    """Call each table by its own name, as `FROM ops.job_runs r` becomes `FROM ops.job_runs`,
    and a Derived table by its name in WITH, where nothing else read beside it is called
    that; and where a query reads one table
    alone, its columns by their names alone, as `r.run_id` becomes `run_id`. A column in
    ORDER BY keeps its table's name, as it may stand for a column the query names."""
    try:
        scopes = list(traverse_scope(tree))
    except SqlglotError:
        return  # left as it is: two queries differ where they would otherwise match
    for scope in scopes:
        sources = scope.selected_sources
        for name, (read, _) in list(sources.items()):
            # A table's own name, or a Derived table's from WITH; a query in brackets in FROM
            # has only the name it is given.
            own = read.name if isinstance(read, exp.Table) else name
            if own != name and own not in sources:
                read.set("alias", exp.TableAlias(this=name_in_hive(own)))
                for column in scope.columns:
                    if column.table == name:
                        column.set("table", name_in_hive(own))
        if len(sources) == 1:
            renamed = _renamed_outputs(scope.expression)
            for column in scope.columns:
                if column.table and not (column.find_ancestor(exp.Order)
                                         and column.name in renamed):
                    column.set("table", None)


def _renamed_outputs(query: exp.Expression) -> set[str]:
    """The names a query gives to anything but the column of that name, as `x` in
    `SELECT a + 1 AS x`: in ORDER BY, x alone means that, and t.x the table's own column."""
    if not isinstance(query, exp.Select):
        return set()
    return {output.alias for output in query.expressions if isinstance(output, exp.Alias)
            and not (isinstance(output.this, exp.Column) and output.this.name == output.alias)}


def rows_compared(call: str, statement_hive: str, original: str, columns: list[str],
                  kept: list[tuple[str, str]], bounded: list[tuple[str, str, str]],
                  shown: int) -> str:
    """The one query that compares the rows of a Statement's Hive with an original's, whose
    columns are `columns`, both: each side's count of rows, how many are in one and not the
    other, then up to `shown` such rows of each side, numbered column_1, column_2 and so on.

    Each side's rows are stacked with UNION ALL and counted by GROUP BY on every column, which
    matches NULL with NULL and counts a row as many times as it comes. `kept` is each column
    and its value as Hive, to keep only the rows of both sides that hold it. `bounded` is each
    partitioned table, as database.name, with a partition column and its value as Hive: every
    read of that table, on both sides, reads only the rows that hold it (_bound_reads). Hive
    takes no WITH inside another, so each side's Derived tables are moved up into the one WITH,
    their names starting statement_ or original_. `call` names the function asking, for a
    refusal.
    """
    ours, around_ours = _hoisted(_bound_reads(
        _query_to_compare(statement_hive, call, "the Statement's Hive"), bounded), "statement")
    theirs, around_theirs = _hoisted(_bound_reads(
        _query_to_compare(original, call, "the original"), bounded), "original")
    numbered = [f"column_{place}" for place in range(1, len(columns) + 1)]
    listed = ", ".join(numbered)

    def side(name: str, in_statement: int, in_original: int) -> str:
        picked = ", ".join(f"{name}.{sql_text(name_in_hive(column))} AS {number}"
                           for column, number in zip(columns, numbered))
        where = " AND ".join(f"{name}.{sql_text(name_in_hive(column))} = {value}"
                             for column, value in kept)
        return (f"SELECT {picked}, {in_statement} AS in_statement, {in_original} AS "
                f"in_original FROM {name}" + (f" WHERE {where}" if where else ""))

    def more(one: str, other: str) -> str:
        return f"SUM(CASE WHEN {one} > {other} THEN {one} - {other} ELSE 0 END)"

    def differing(name: str, one: str, other: str) -> str:
        return (f"{name} AS (SELECT {listed}, in_statement, in_original FROM compared "
                f"WHERE {one} > {other} LIMIT {shown})")

    text = (
        f"WITH both_sides AS ({side('from_statement', 1, 0)} UNION ALL "
        f"{side('from_original', 0, 1)}), "
        f"compared AS (SELECT {listed}, SUM(in_statement) AS in_statement, SUM(in_original) AS "
        f"in_original FROM both_sides GROUP BY {listed}), "
        f"totals AS (SELECT 1 AS joined, SUM(in_statement) AS statement_rows, SUM(in_original) "
        f"AS original_rows, {more('in_statement', 'in_original')} AS only_in_statement, "
        f"{more('in_original', 'in_statement')} AS only_in_original FROM compared), "
        f"{differing('statement_sample', 'in_statement', 'in_original')}, "
        f"{differing('original_sample', 'in_original', 'in_statement')}, "
        f"differing AS (SELECT 1 AS joined, {listed}, in_statement, in_original FROM "
        f"statement_sample UNION ALL SELECT 1 AS joined, {listed}, in_statement, in_original "
        f"FROM original_sample) "
        f"SELECT totals.statement_rows, totals.original_rows, totals.only_in_statement, "
        f"totals.only_in_original, {', '.join(f'differing.{n}' for n in numbered)}, "
        f"differing.in_statement, differing.in_original "
        f"FROM totals LEFT JOIN differing ON totals.joined = differing.joined"
    )
    [tree] = read_hive(text)
    sides = [exp.CTE(this=ours, alias=exp.TableAlias(this=name_in_hive("from_statement"))),
             exp.CTE(this=theirs, alias=exp.TableAlias(this=name_in_hive("from_original")))]
    with_ = tree.args.get("with_")
    with_.set("expressions", around_ours + around_theirs + sides + with_.expressions)
    return _written_back(tree, call, "the original")


def _bound_reads(query: exp.Expression, bounded: list[tuple[str, str, str]]
                 ) -> exp.Expression:
    """The query with each read of a table `bounded` names, as `FROM ops.job_runs r`, made a
    read of only the rows that hold its values: `FROM (SELECT * FROM ops.job_runs WHERE dt =
    '2026-09-24') r`, which Hive reads as that Partition alone. A name its own WITH gives isn't
    a table, and is left as it is."""
    wanted = {}
    for table, column, value in bounded:
        wanted.setdefault(table.lower(), []).append((column, value))
    own = {cte.alias_or_name.lower() for cte in query.find_all(exp.CTE)}
    for read in list(query.find_all(exp.Table)):
        name = dotted_lower_name(read)
        if name not in wanted or name in own:
            continue
        # Each value is the Toolbox's own Hive, written by literal(), read back.
        where = exp.and_(*[exp.EQ(this=exp.Column(this=name_in_hive(column)),
                                  expression=read_hive(value)[0])
                           for column, value in wanted[name]])
        table = exp.Table(this=read.this.copy(), db=read.args["db"].copy() if read.db else None)
        inner = exp.Select(expressions=[exp.Star()])
        inner.set("from_", exp.From(this=table))
        inner.set("where", exp.Where(this=where))
        read.replace(exp.Subquery(this=inner, alias=exp.TableAlias(
            this=name_in_hive(read.alias or read.name))))
    return query


def _hoisted(query: exp.Expression, prefix: str) -> tuple[exp.Expression, list[exp.CTE]]:
    """A query without its WITH, and the Derived tables that WITH held, each renamed to
    start with `prefix`, as statement_day_runs, and read under that name. A read keeps the
    name it was called by, so its columns, as day_runs.run_id, still read it."""
    around = query.args.get("with_")
    query = query.copy()
    query.set("with_", None)
    renamed, moved = {}, []
    for derived_table in around.expressions if around is not None else []:
        body = derived_table.this.copy()
        _point_reads_at_new_names(body, renamed)
        name = derived_table.alias.lower()
        renamed[name] = f"{prefix}_{name}"
        moved.append(exp.CTE(this=body, alias=exp.TableAlias(this=name_in_hive(renamed[name]))))
    _point_reads_at_new_names(query, renamed)
    return query, moved


def _point_reads_at_new_names(query: exp.Expression, renamed: dict[str, str]) -> None:
    """Point each read of a Derived table `renamed` names at its new name, keeping the name it
    was called by. A table named with its database, as ops.jobs, is never a Derived table."""
    for table in query.find_all(exp.Table):
        name = table.name.lower()
        if table.args.get("db") is None and name in renamed:
            called = table.alias or table.name
            table.set("this", name_in_hive(renamed[name]))
            table.set("alias", exp.TableAlias(this=name_in_hive(called)))


# Where a bracket changes nothing whatever it holds: around a whole condition, a column to
# return, a bracket, and a value given to a function written as a call, not as an operator.
_WHOLE = (exp.Where, exp.Having, exp.Join, exp.Paren, exp.Alias, exp.Select, exp.Group,
          exp.Ordered, exp.Func)
# What a bracket changes nothing around wherever it stands, but for a function written as an
# operator, as Hive's DIV.
_ATOMS = (exp.Column, exp.Literal, exp.Null, exp.Boolean, exp.Func, exp.Paren, exp.Star)


def _take_out_needless_brackets(tree: exp.Expression) -> None:
    """Take out each bracket that changes nothing: around a column, a value or a call, around
    a whole condition or output, and around an AND inside an AND, or an OR inside an OR."""
    found = True
    while found:
        found = False
        for bracket in list(tree.find_all(exp.Paren)):
            inside, around = bracket.this, bracket.parent
            same_kind = isinstance(inside, (exp.And, exp.Or)) and type(inside) is type(around)
            if (isinstance(inside, _ATOMS) and not isinstance(inside, exp.Binary)) or (
                    isinstance(around, _WHOLE) and not isinstance(around, exp.Binary)
            ) or same_kind:
                bracket.replace(inside)
                found = True
                break
