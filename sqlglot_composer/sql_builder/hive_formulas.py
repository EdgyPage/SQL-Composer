"""A column's SQL, or a condition's, as SQL Builder's own answers write it (toolbox-9-build
ticket 59): an Excel formula of a New column, and a condition of a Filter.

Each gives None for SQL it doesn't know, which `hive_reader.py` then keeps as it is written. A
formula is a guess until the conversion gives the same SQL of it: `is_same_value` compares the
two.
"""

from __future__ import annotations

import re

from sqlglot import exp

from ..core.trees import plain_name
from ..core.writing import sql_text
from .pasted import cell_value

# SQL's comparisons and arithmetic, by the sign a formula or a condition writes.
COMPARISON_SIGNS = {exp.EQ: "=", exp.NEQ: "<>", exp.GT: ">", exp.GTE: ">=", exp.LT: "<",
                    exp.LTE: "<="}
ARITHMETIC_SIGNS = {exp.Add: "+", exp.Sub: "-", exp.Mul: "*", exp.Div: "/"}
# Each comparison read from its other side, as 5 < a is a > 5.
TURNED = {"=": "=", "<>": "<>", ">": "<", ">=": "<=", "<": ">", "<=": ">="}
# SQL's functions of one value, by Excel's name for each.
FUNCTIONS = {exp.Upper: "UPPER", exp.Lower: "LOWER", exp.Length: "LEN", exp.Year: "YEAR",
             exp.Month: "MONTH", exp.Day: "DAY", exp.Abs: "ABS"}
# SQL's totals, by the start of Excel's names for each, SUM and SUMIFS.
TOTAL_FUNCTIONS = {exp.Sum: "SUM", exp.Avg: "AVERAGE", exp.Max: "MAX", exp.Min: "MIN"}


def with_reserved_names_quoted(tree: exp.Expression) -> exp.Expression:
    """A copy of some SQL, each name in it that is one of Hive's own words, such as date, in
    backticks, without which Hive refuses it."""
    tree = tree.copy()
    for name in tree.find_all(exp.Identifier):
        if not plain_name(name.name):
            name.set("quoted", True)
    return tree


# --- A formula --------------------------------------------------------------------------------


def formula_of(value: exp.Expression) -> str | None:
    """The formula that may give a value of a row, each column in it [@x], or None."""
    value = _if_of(value)
    if isinstance(value, exp.Paren):
        inside = formula_of(value.this)
        return None if inside is None else f"({inside})"
    if isinstance(value, exp.Column):
        return f"[@{value.name}]"
    if isinstance(value, exp.Literal):
        return '"' + value.name.replace('"', '""') + '"' if value.is_string else value.name
    signs = COMPARISON_SIGNS | ARITHMETIC_SIGNS
    if isinstance(value, exp.Neg):
        return _joined("-", [value.this], before=True)
    if type(value) in signs or isinstance(value, exp.Concat):
        sides = value.expressions or [value.this, value.expression]
        return _joined(signs.get(type(value), "&"), sides)
    return _call_of(value)


def _joined(sign: str, parts: list[exp.Expression], before: bool = False) -> str | None:
    """Parts with a sign between them, or before the one there is."""
    written = [formula_of(part) for part in parts]
    if None in written:
        return None
    return sign + written[0] if before else sign.join(written)


def _call_of(value: exp.Expression) -> str | None:
    """A function's formula, where Excel has one the conversion writes as that function."""
    is_from_the_first = isinstance(value, exp.Substring) and value.args.get(
        "start") == exp.Literal.number(1)
    name, parts = FUNCTIONS.get(type(value), ""), [value.this]
    if isinstance(value, (exp.And, exp.Or)):
        name = "AND" if isinstance(value, exp.And) else "OR"
        parts = [part.unnest() for part in value.flatten()]
    elif isinstance(value, exp.If) and value.args.get("false") is not None:
        name, parts = "IF", [value.this.unnest(), value.args["true"], value.args["false"]]
    elif isinstance(value, exp.Round):
        decimals = value.args.get("decimals")
        name = "ROUND"
        parts.append(exp.Literal.number(0) if decimals is None else decimals)
    elif is_from_the_first and value.args.get("length") is not None:
        name, parts = "LEFT", [value.this, value.args["length"]]
    elif isinstance(value, exp.Coalesce) and len(value.expressions) == 1 and isinstance(
            value.this, exp.Div):
        name, parts = "IFERROR", [value.this, value.expressions[0]]
    return _call(name, parts) if name else None


def _call(name: str, parts: list[exp.Expression]) -> str | None:
    written = [formula_of(part) for part in parts]
    return None if None in written else f"{name}({', '.join(written)})"


def is_same_value(one: exp.Expression, other: exp.Expression) -> bool:
    """Whether two values are the same SQL but for their brackets, and a CASE written as IFs."""
    return bare_sql(one.transform(_without_its_source)) == bare_sql(
        other.transform(_without_its_source))


def _without_its_source(node: exp.Expression) -> exp.Expression:
    return exp.column(node.name) if isinstance(node, exp.Column) else node


def bare_sql(value: exp.Expression) -> str:
    """SQL with none of its brackets, and each CASE as IFs, to compare with another's."""
    def written(node: exp.Expression) -> exp.Expression:
        node = _if_of(node)
        if isinstance(node, exp.Paren):
            return node.this
        if isinstance(node, exp.Column):
            return exp.column(node.name.lower(), table=node.table or None)
        if isinstance(node, (exp.Binary, exp.Neg)) and not isinstance(node, exp.Dot):
            # Brackets round each side say how it is joined, once the SQL's own are gone.
            for side in ("this", "expression"):
                part = node.args.get(side)
                if isinstance(part, (exp.Binary, exp.Neg)):
                    node.set(side, exp.Anonymous(this="joined", expressions=[part.copy()]))
        return node
    return sql_text(value.unalias().transform(written))


def _if_of(value: exp.Expression) -> exp.Expression:
    """A CASE as the IF it is, one inside another where it has several, and `a IN (1, 2)` as
    `(a = 1 OR a = 2)`; any other value as it is."""
    if isinstance(value, exp.In) and value.expressions:
        return exp.paren(exp.or_(*[exp.EQ(this=value.this.copy(), expression=each.copy())
                                   for each in value.expressions]))
    if not isinstance(value, exp.Case):
        return value
    given = value.args.get("default")
    for each in reversed(value.args["ifs"]):
        condition = each.this.copy()
        if value.this is not None:
            condition = exp.EQ(this=value.this.copy(), expression=condition)
        given = exp.If(this=condition, true=each.args["true"].copy(),
                       false=given.copy() if given is not None else None)
    return given


# --- A formula that reads another table -------------------------------------------------------


def totals_as_formulas(select: exp.Select, table: str, matched: dict[str, str]
                       ) -> dict[str, str] | None:
    """Each total of a SELECT that groups `table` alone, by its name, as the formula of a New
    column that gives it: SUMIFS(table[mins], table[job_id], [@job_id]), or SUM(table[mins]).
    `matched` holds the column of the row that each column it groups by must equal. None where
    no formula says all of it."""
    parts = {name for name, value in select.args.items() if value}
    if parts - {"expressions", "from_", "where", "group"}:
        return None
    group = select.args.get("group")
    keys = [key.name for key in group.expressions] if group is not None else []
    criteria: list[str | None] = []
    if sorted(keys) != sorted(matched):
        return None
    for key in keys:
        criteria += [f"{table}[{key}]", f"[@{matched[key]}]"]
    if select.args.get("where") is not None:
        for item in condition_items(select.args["where"].this) or [{}]:
            criteria += [f"{table}[{item.get('column')}]", _criterion(item)]
    if None in criteria:
        return None
    formulas = {each.alias_or_name: _total_formula(each.unalias(), table, criteria)
                for each in select.expressions if each.alias_or_name not in keys}
    return None if None in formulas.values() else formulas


def _criterion(item: dict[str, object]) -> str | None:
    """What a formula ending in IFS writes for a condition on a value, such as "FAILED", 5 or
    ">5"; None for any other."""
    value = str(item.get("value", ""))
    if item.get("with") != "value" or not value or value[0] == '"' or (
            re.search(r"[*?~]", value) or "blank" in str(item["comparison"])):
        return None
    sign = "" if item["comparison"] == "=" else item["comparison"]
    if not sign and not isinstance(cell_value(value), str):
        return value
    return f'"{sign}{value}"'


def _total_formula(total: exp.Expression, table: str, criteria: list[str]) -> str | None:
    if isinstance(total, exp.Count) and isinstance(total.this, exp.Star):
        return f"COUNTIFS({', '.join(criteria)})" if criteria else None
    if not isinstance(total.this, exp.Column):
        return None
    of = f"{table}[{total.this.name}]"
    if isinstance(total, exp.Count):
        return None if criteria else f"COUNTA({of})"
    name = TOTAL_FUNCTIONS.get(type(total))
    if name is None:
        return None
    return f"{name}IFS({', '.join([of, *criteria])})" if criteria else f"{name}({of})"


# --- A condition ------------------------------------------------------------------------------


def filter_conditions(condition: exp.Expression) -> dict[str, object] | None:
    """A Filter's conditions, all of which or any of which keep a row, or None where it has no
    such form of `condition`."""
    items = condition_items(condition)
    if items is not None and len(items) == 1 and "items" in items[0]:
        return {"match": "any", "items": items[0]["items"]}
    if items is not None:
        return {"match": "all", "items": items}
    if not isinstance(condition.unnest(), exp.Or):
        return None
    listed: list[dict[str, object]] = []
    for part in condition.unnest().flatten():
        found = condition_items(part)
        if found is None or (len(found) > 1 and any("items" in item for item in found)):
            return None
        if len(found) > 1:
            listed.append({"items": found})
        else:
            listed += found[0].get("items", found)
    return {"match": "any", "items": listed}


def condition_items(condition: exp.Expression) -> list[dict[str, object]] | None:
    """What a Filter that keeps the rows all of its items are true for holds for a condition,
    or None. A <> of SQL's leaves a blank out, and SQL Builder's keeps one, so one takes "is
    not blank" beside it."""
    condition = condition.unnest()
    if isinstance(condition, exp.And):
        return _all_of([part.unnest() for part in condition.flatten()])
    if isinstance(condition, exp.Or):
        return _any_of([part.unnest() for part in condition.flatten()])
    if isinstance(condition, exp.Between):
        low, high = condition.args["low"], condition.args["high"]
        return _all_or_none([_compared(condition.this, ">=", low),
                             _compared(condition.this, "<=", high)])
    if isinstance(condition, exp.Not):
        return _not_items(condition.this.unnest())
    if isinstance(condition, exp.In) and len(condition.expressions) > 1:
        given = _all_or_none([_compared(condition.this, "=", each)
                              for each in condition.expressions])
        return None if given is None else [{"items": given}]
    return _single_items(condition)


def _all_of(parts: list[exp.Expression]) -> list[dict[str, object]] | None:
    items: list[dict[str, object]] = []
    for part in parts:
        found = condition_items(part)
        if found is None:
            return None
        items += found
    return items


def _any_of(parts: list[exp.Expression]) -> list[dict[str, object]] | None:
    """An OR of comparisons, as a group any of which may be true: `a <> 'x' OR a IS NULL` is
    SQL Builder's own <>."""
    if len(parts) == 2:
        for one, other in (parts, parts[::-1]):
            own = _own_of_blanks(one, other.unnest())
            if own is not None:
                return own
    listed = []
    for part in parts:
        items = condition_items(part)
        if items is None or len(items) != 1:
            return None
        listed += items[0].get("items", items)
    return [{"items": listed}]


def _own_of_blanks(one: exp.Expression, blank: exp.Expression
                   ) -> list[dict[str, object]] | None:
    """The one condition SQL Builder writes as `a <> 'x' OR a IS NULL`, as `a = b OR (a IS NULL
    AND b IS NULL)`, or as `a <> b OR (a IS NULL) <> (b IS NULL)`."""
    if not isinstance(one, (exp.EQ, exp.NEQ)) or not isinstance(one.this, exp.Column):
        return None
    sides = [exp.Is(this=side.copy(), expression=exp.Null()) for side in (one.this,
                                                                          one.expression)]
    if isinstance(one.expression, exp.Column):
        own = exp.And(this=sides[0], expression=sides[1]) if isinstance(one, exp.EQ) else (
            exp.NEQ(this=exp.paren(sides[0]), expression=exp.paren(sides[1])))
    elif isinstance(one, exp.NEQ):
        own = sides[0]
    else:
        return None
    if blank != own:
        return None
    return _all_or_none([_compared(one.this, COMPARISON_SIGNS[type(one)], one.expression)])


def _not_items(condition: exp.Expression) -> list[dict[str, object]] | None:
    """What NOT of a condition is: `NOT a IS NULL`, and `NOT a IN ('x', 'y')`."""
    if isinstance(condition, exp.Is) and isinstance(condition.expression, exp.Null) and (
            isinstance(condition.this, exp.Column)):
        return [_condition(condition.this, "is not blank")]
    if isinstance(condition, exp.In) and condition.expressions and isinstance(
            condition.this, exp.Column):
        return _all_or_none([_compared(condition.this, "<>", each)
                             for each in condition.expressions]
                            + [_condition(condition.this, "is not blank")])
    return None


def _single_items(condition: exp.Expression) -> list[dict[str, object]] | None:
    """One comparison, and the "is not blank" SQL's own = and <> between columns need."""
    if isinstance(condition, exp.Is) and isinstance(condition.expression, exp.Null) and (
            isinstance(condition.this, exp.Column)):
        return [_condition(condition.this, "is blank")]
    if isinstance(condition, exp.In) and len(condition.expressions) == 1:
        condition = exp.EQ(this=condition.this, expression=condition.expressions[0])
    sign = COMPARISON_SIGNS.get(type(condition))
    if sign is None:
        return None
    one, other = condition.this.unnest(), condition.expression.unnest()
    if not isinstance(one, exp.Column):
        one, other, sign = other, one, TURNED[sign]
    items = [_compared(one, sign, other)]
    if sign == "<>" or (sign == "=" and isinstance(other, exp.Column)):
        items.append(_condition(one, "is not blank") if isinstance(one, exp.Column) else None)
    if sign == "<>" and isinstance(other, exp.Column):
        items.append(_condition(other, "is not blank"))
    return _all_or_none(items)


def _all_or_none(items: list[dict[str, object] | None]) -> list[dict[str, object]] | None:
    return None if None in items else items


def _condition(column: exp.Column, comparison: str) -> dict[str, object]:
    return {"column": column.name, "comparison": comparison, "with": "value", "value": "",
            "other": ""}


def _compared(one: exp.Expression, sign: str, other: exp.Expression
              ) -> dict[str, object] | None:
    """One comparison of a column with a value or another column, or None."""
    other = other.unnest()
    if not isinstance(one, exp.Column):
        return None
    if isinstance(other, exp.Column):
        return _condition(one, sign) | {"with": "column", "other": other.name}
    value = _typed_value(other)
    return None if value is None else _condition(one, sign) | {"value": value}


def _typed_value(constant: exp.Expression) -> str | None:
    """A constant as a person types it in a Filter, or None for what is none."""
    if isinstance(constant, exp.Boolean):
        return "true" if constant.this else "false"
    if isinstance(constant, exp.Literal) and constant.is_string:
        return typed_text(constant.name)
    sign = ""
    if isinstance(constant, exp.Neg):
        sign, constant = "-", constant.this
    if isinstance(constant, exp.Literal) and re.fullmatch(r"\d+(\.\d+)?", constant.name):
        return sign + constant.name
    return None


def typed_text(text: str) -> str:
    """A text as a person types it in a Filter: in double quotes only where it would be read
    as something else without them."""
    needs_quotes = (not text or text != text.strip() or text[0] in "\"'"
                    or not isinstance(cell_value(text), str))
    return '"' + text.replace('"', '""') + '"' if needs_quotes else text
