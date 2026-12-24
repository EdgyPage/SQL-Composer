"""Hive that stays small: a query's CTEs kept to what its rows need (Toolbox 8.9, ticket 05,
for ticket 17's rules).

Hive works a CTE out each time it is read, so a final's query should carry in each CTE only the
columns something after it reads, and read no CTE that only passes rows on. `lean_ctes` does
both to any query's tree, whatever wrote it: a Formula workbook's Table, Power Query, Total Row
or pivot (`workbooks/hive.py`, `workbooks/totals.py`). It changes no row: a column is left out
only where nothing after its CTE reads it, or may read it, from that CTE; and a CTE whose rows
its columns decide, a DISTINCT or a UNION, is kept whole.
"""

from __future__ import annotations

from sqlglot import exp

# What a SELECT may hold beyond its columns and its FROM, each of which changes its rows.
ROW_PARTS = ("joins", "where", "group", "having", "order", "limit", "distinct")


def lean_ctes(query: exp.Query, whole: tuple[str, ...] = ()) -> exp.Query:
    """A query with each CTE's columns that nothing after it reads left out, last CTE first,
    and a CTE that only passes its rows on to the query folded into it (`passed_through`); a
    DISTINCT or UNION CTE kept whole, and so is each CTE `whole` names. A CTE that is
    only counted keeps one column."""
    lean = passed_through(query.copy())
    held = lean.args.get("with_")
    if held is None:
        return lean
    ctes = list(held.expressions)
    for number in reversed(range(len(ctes))):
        cte = ctes[number]
        body = cte.this
        if cte.alias in whole or not isinstance(body, exp.Select) or body.args.get("distinct"):
            continue
        body.set("expressions", _columns_kept(body, columns_read_after(lean, cte)))
    return lean


def _columns_kept(body: exp.Select, read: set[str]) -> list[exp.Expression]:
    """The columns of a CTE's SELECT that its rows need: those `read` after it, those its own
    ORDER BY or HAVING reads by their alias, and, of one row of totals, a total, without which
    it would be a row for each row read. With none of these, one plain column, if it has one."""
    columns = body.expressions
    used = set(read)
    for part in ("order", "having"):
        if body.args.get(part) is not None:
            used |= {column.name for column in body.args[part].find_all(exp.Column)}
    kept = [each for each in columns if each.alias_or_name in read
            or (isinstance(each, exp.Alias) and each.alias in used)]
    totals = [each for each in columns if _is_a_total(each)]
    if totals and not body.args.get("group") and not any(each in kept for each in totals):
        kept = [each for each in columns if each in kept or each is totals[0]]
    if kept:
        return kept
    return [*(each for each in columns if isinstance(each, exp.Column)), *columns][:1]


def _is_a_total(column: exp.Expression) -> bool:
    """Whether a column holds a total of many rows, not one a window gives each row."""
    return any(not isinstance(total.parent, (exp.Window, exp.IgnoreNulls, exp.RespectNulls))
               for total in column.find_all(exp.AggFunc))


def passed_through(query: exp.Query) -> exp.Query:
    """A query that only reads its last CTE's every column, as it is, as a Table a query loads
    does (file 15's W2): that CTE's own query, after the CTEs before it."""
    held = query.args.get("with_")
    if held is None or not isinstance(query, exp.Select):
        return query
    last = held.expressions[-1]
    source = query.args.get("from_")
    if source is None or not isinstance(source.this, exp.Table) or (
            source.this.name != last.alias) or source.this.alias or any(
            query.args.get(part) for part in ROW_PARTS):
        return query
    if _plain_column_names(query) != last.this.named_selects:
        return query
    return with_ctes(last.this, list(held.expressions[:-1]))


def _plain_column_names(query: exp.Select) -> list[str | None]:
    """Each column `query` selects, by its name where it is a plain column of no table and
    no alias, else None."""
    names: list[str | None] = []
    for each in query.expressions:
        if isinstance(each, exp.Column) and not each.table:
            names.append(each.name)
        else:
            names.append(None)
    return names


def with_ctes(query: exp.Query, ctes: list[exp.CTE]) -> exp.Query:
    """A copy of `query` after `ctes`, each as it is, in their order; `query` alone where there
    are none."""
    written = query.copy()
    if ctes:
        written.set("with_", exp.With(expressions=[cte.copy() for cte in ctes]))
    return written


def columns_read_after(query: exp.Query, cte: exp.CTE) -> set[str]:
    """Every column's name the query reads, or may read, from `cte`, outside it and the CTEs
    before it."""
    held = query.args["with_"]
    [at] = [number for number, each in enumerate(held.expressions) if each is cte]
    body = query.copy()
    body.set("with_", None)
    read: set[str] = set()
    for part in [*(each.this for each in held.expressions[at + 1:]), body]:
        read |= {column.name for column in part.find_all(exp.Column)
                 if _may_read_from(column, cte.alias)}
    return read


def _may_read_from(column: exp.Column, cte: str) -> bool:
    """Whether a column may be of the CTE named `cte`: its table there is that CTE, or it names
    no table, or none that is found, and that CTE is among those it can be of."""
    is_beside = False
    for sources in _sources_in_reach(column):
        if column.table and column.table.lower() in sources:
            return sources[column.table.lower()] == cte.lower()
        is_beside = is_beside or cte.lower() in sources.values()
    return is_beside


def _sources_in_reach(column: exp.Column) -> list[dict[str, str]]:
    """What each SELECT around a column reads, the nearest first, as far out as the column can
    reach: each table by its alias, with its name, or "" for a subquery or a table of a
    database, which is no CTE. A subquery in a FROM or a JOIN sees nothing outside it."""
    in_reach: list[dict[str, str]] = []
    part: exp.Expression | None = column
    while part is not None:
        if isinstance(part, exp.Select):
            joined = [join.this for join in part.args.get("joins") or []]
            from_ = part.args.get("from_")
            sources = [*([from_.this] if from_ is not None else []), *joined]
            in_reach.append({
                source.alias_or_name.lower(): source.name.lower()
                if isinstance(source, exp.Table) and not source.db else ""
                for source in sources})
        is_a_source = isinstance(part.parent, (exp.From, exp.Join)) and part.arg_key == "this"
        if is_a_source and in_reach:
            return in_reach
        part = part.parent
    return in_reach
