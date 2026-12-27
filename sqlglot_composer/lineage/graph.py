"""Lineage: draw where each column comes from, as an HTML page and as Markdown.

export_lineage(s) writes two files. The HTML page draws every step as its own group of boxes,
from the table columns through each Derived table to the Statement's outputs, with controls
to expand, collapse or hide each table; a click on a box opens a panel beside the drawing,
holding its Statement's section. The Markdown twin is the sections alone, text with no
drawing: each Statement, what it reads and writes, its Hive as submitted, and where each of
its columns comes from. Pass several Statements
and the drawing continues through each Saved table one writes and another reads. An
Unchecked statement is drawn as one step its columns can't be followed through, linked to the
tables its text names, and so is a Python step, linked to the columns it read and the table
it wrote.
"""

from __future__ import annotations

import datetime
import html
import inspect
import itertools
import os
import re
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from types import FrameType
from typing import NamedTuple, NoReturn

# unchecked.now is read through its module, never imported, so patching it pins every clock.
from .. import unchecked
from ..sql_builder import html_page
from ..core import kinds
from ..core.clauses import Statement, derived_tables
from ..core.conditions import Condition
from ..core.keys import Keys, statement_keys, wanted_key, why_key_unproven
from ..python_steps import PythonStep, step_about, step_line, step_place, step_tables_read
from ..core.refusals import refuse
from ..running import (hivevar_values, name_in, settings_needed, statement_tree,
                       statements_within, to_hive)
from ..sql_builder.core.shared import in_words, possessive, shortened, singular_or_plural
from ..core.stacking import STACK_HOW, nth
from ..core.tables import Table, is_unchecked, readable
from ..sql_builder.core.trees import Node, rows_text, unchecked_calls
from ..unchecked import (SessionSettings, UncheckedStatement, hive_settings, inline_code,
                         is_a_drop_or_truncate, tables_changed_in_place,
                         tables_read_and_written)
from ..core.windows import call_of
from ..sql_builder.core.writing import hive_text
from ..project_files import project_folder, table_stem


# --- What a box shows ------------------------------------------------------------------------
# The HTML page's boxes read box_lines, so a line added there shows on each box.


def formula_line(box: dict[str, object]) -> str:
    """A table column's type; for anything else, how it was written."""
    if box["kind"] == "table":
        return box["type"] or ""
    return box["formula"]


def box_lines(box: dict[str, object]) -> list[str]:
    """The lines of text a box shows: its name, then its formula line unless that is empty,
    then "in the Key" for a column that is part of its table's or its step's Key, then, for a
    partition column a write fills with one value, what it writes, such as
    "writes region = 'EU'"; for a Python step, the line its function starts on; for a column
    a Self-read reads, that its rows are those held before this write."""
    key = KEY_LINE if box.get("in_key") else ""
    lines = [box["name"], formula_line(box), key, box.get("static", ""), box.get("line", ""),
             box.get("before", "")]
    return [line for line in lines if line]


# The line a column that is part of a Key shows under its name and formula.
KEY_LINE = "in the Key"
# What a report says above its list of Keys.
KEYS_ABOUT = ("The columns that tell each step's rows apart, as the Toolbox works them out. "
              'A column in one is marked "in the Key" on its box in the drawing.')


# --- The graph -------------------------------------------------------------------------------


class Graph:
    """Boxes and arrows. A box is a table column, a Derived table column, an output or a
    condition. An arrow is "value" (the value flows along it) or "rows" (it decides which
    rows count)."""

    def __init__(self) -> None:
        self.boxes: dict[str, dict[str, object]] = {}
        # Each arrow as (source, target, kind).
        self.arrows: list[tuple[str, str, str]] = []
        # The Saved table the Statement being added writes, while its reads are added: a read
        # of it is a Self-read, of the rows it held before this write, drawn in boxes of their
        # own, so its write's arrows never lead back into what it reads.
        self.writing: str | None = None

    def add(self, key: str, **facts: object) -> str:
        """Add a box and return its key. A box already added keeps its first facts."""
        self.boxes.setdefault(key, facts)
        return key

    def arrow(self, source: str | None, target: str, kind: str) -> None:
        """Add an arrow once. A source of None (a column that names no box) adds nothing."""
        if source is not None and (source, target, kind) not in self.arrows:
            self.arrows.append((source, target, kind))

    def parents(self, key: str, kind: str | None = None) -> list[str]:
        """The boxes with an arrow into `key`: only arrows of `kind`, unless it is None."""
        return [source for source, target, arrow_kind in self.arrows
                if target == key and kind in (None, arrow_kind)]

    def upstream(self, key: str) -> list[str]:
        """Every box with a path of arrows into `key`."""
        seen, todo = [], [key]
        while todo:
            for parent in self.parents(todo.pop()):
                if parent not in seen:
                    seen.append(parent)
                    todo.append(parent)
        return seen


def _box_key(kind: str, *parts: int | str) -> str:
    """The key a box is kept under in the graph: its kind, then the parts that tell it apart,
    joined by ":", such as "output:0:runs"."""
    return ":".join([kind] + [str(part) for part in parts])


# What a Self-read's group is called after its table's name, such as "mart.daily, before this
# write"; the line each of its boxes shows; and what its full name, which the text trees, the
# copied columns and the hover title show, says after the column's.
SELF_READ_GROUP = "before this write"
SELF_READ_LINE = "rows held before this write"
SELF_READ_FULL = "held before this write"


def _table_box(graph: Graph, table: Table, column: str, written: bool = False) -> str:
    """The key of a table column's box, added the first time the column is read or written:
    one `written` by the Statement being added, or read; a read of the table that Statement
    writes, a Self-read, is of the rows held before this write, in a box of its own."""
    name = f"{table._name}.{column}"
    if not written and table._name == graph.writing:
        return graph.add(_box_key("table", name, SELF_READ_GROUP), kind="table",
                         group=f"{table._name}, {SELF_READ_GROUP}", name=name,
                         full=f"{name}, {SELF_READ_FULL}",
                         type=table._columns.get(column), formula="", calculated=False,
                         in_key=column in (table._key or []), before=SELF_READ_LINE)
    return graph.add(_box_key("table", name), kind="table", group=table._name, name=name,
                     full=name, type=table._columns.get(column), formula="",
                     calculated=False, in_key=column in (table._key or []))



# The group a Run value's box is drawn in, as a table's column is: where a value comes from.
RUN_VALUES = "Run values"


def _run_value_boxes(graph: Graph, tree: Node) -> list[str]:
    """The key of the box of each Run value a calculation or condition holds, a value a
    function of yours gave as the Statement was built, run_value's or a Script tag's: its
    function, what it was given, the tag it answers and what it gave, with an arrow into it
    from each table, or column, the Toolbox read for it while it ran. A Hivevar is drawn as a
    value too: its NAME and default, and the SET line the Toolbox sends for it."""
    keys = []
    for node in tree.walk():
        traced = node.meta.get("traced")
        hivevar = node.meta.get("hivevar")
        if traced is None and hivevar is None:
            continue
        shown, gave = _run_value_words(node)
        key =graph.add(_box_key("runvalue", shown), kind="table", group=RUN_VALUES,
                        name=shown, full=f"{RUN_VALUES}.{shown}", type=gave, formula="",
                        calculated=False, in_key=False)
        reads = traced.reads if traced is not None else []
        for read in reads:
            if read.table is not None and read.column is not None:
                box = _table_box(graph, read.table, read.column)
            else:
                box = _whole_table_box(graph, read.name)
            graph.arrow(box, key, "value")
        keys.append(key)
    return keys


def _run_value_words(node: Node) -> tuple[str, str]:
    """How a Run value's box names it, from its node: its function and what it was given,
    after the Script tag it answers, if any; then what it gave, or that it failed. A
    Hivevar's: its NAME and default, then the SET line the Toolbox sends for it."""
    hivevar = node.meta.get("hivevar")
    if hivevar is not None:
        return (f"hivevar {hivevar}, default {node.meta['hivevar_default']}",
                f"SET hivevar:{hivevar}={node.meta['hivevar_value']}")
    traced = node.meta["traced"]
    shown = f"{traced.function}({traced.arguments})"
    if traced.tag:
        shown = f"{traced.tag} = {shown}"
    gave = f"gave {node.meta['value']}" if "value" in node.meta else "failed"
    return shown, gave


def run_values_of(s: Statement | UncheckedStatement | PythonStep) -> list[str]:
    """Each Run value a Statement holds, as its panel and its Markdown list it, such as
    "Run value: first_job() gave 1", each once; none for an Unchecked statement or a Python
    step, whose Hive the Toolbox doesn't build."""
    if kinds.kind(s) not in (kinds.READ, kinds.WRITE):
        return []
    found = [" ".join(_run_value_words(node)) for node in statement_tree(s).walk()
             if "traced" in node.meta]
    return [f"Run value: {words}" for words in dict.fromkeys(found)]


def settings_lines(s: Statement | UncheckedStatement | PythonStep,
                   settings: list[SessionSettings]) -> list[str]:
    """The Session settings sent before a Statement, as its panel and its Markdown list them,
    a line each: `settings`, then "dynamic_partitions" for a write that fills a partition
    column from its rows, which needs it."""
    sent = list(settings)
    if kinds.kind(s) == kinds.WRITE and settings_needed(s):
        sent.append(hive_settings("dynamic_partitions"))
    lines = [f"Session settings {' and '.join(each._names)}, sent before it: "
             f"{'; '.join(each._lines)}" for each in sent]
    hivevars = hivevar_values(s) if kinds.kind(s) != kinds.PYTHON else {}
    if hivevars:
        lines.append(f"Hivevars {in_words(list(hivevars))}, sent before it: "
                     + "; ".join(f"SET hivevar:{name}={value}"
                                 for name, value in hivevars.items()))
    return lines


def _resolver(graph: Graph, step: Statement, index: int) -> Callable[[Node], str | None]:
    """A function from a column in `step` to the key of the box it reads."""
    tables = {read.table._alias: read.table for read in step._reads}

    def resolve(column: Node) -> str | None:
        table = tables.get(column.table)
        if table is None:
            return None  # an output name, as in ORDER BY "runs"
        if table._statement is not None:
            return _box_key("derived", index, f"{table._name}.{column.name}")
        return _table_box(graph, table, column.name)

    return resolve


# What a join's ON= does, said after its name, where JOIN's own words don't say it.
_JOIN_DOES = {
    "SEMI_JOIN": " (keeps each row with a match, once)",
    "ANTI_JOIN": " (keeps the rows with no match)",
    "FULL_JOIN": " (keeps the rows of both sides, matched or not)",
}


def _conditions_of(step: Statement
                   ) -> list[tuple[str, Condition | None, Node, str, str | None]]:
    """Each condition that decides which rows `step` keeps:
    (clause, condition, tree, then, kept).

    `then` is text written after the tree: a LIMIT's count, after its ORDER BY. `kept` is the
    alias of a LEFT JOIN's table, whose rows decide only the columns read from it: the join
    keeps every row before it. It is None for any other condition, and for a LEFT JOIN with
    many_matches=True, where each row can match, and so count, several times.
    """
    found = [("WHERE", c, c._tree, "", None) for c in step._where]
    for read in step._reads:
        if read.on is None:
            continue
        clause = f"{read._name.replace('_', ' ')} ON{_JOIN_DOES.get(read._name, '')}"
        kept = None
        if read._name == "LEFT_JOIN" and not read.many_matches:
            kept = read.table._alias
        found.append((clause, read.on, read.on._tree, "", kept))
    found += [("HAVING", c, c._tree, "", None) for c in step._having]
    if step._limit is not None:
        order = Node("Order", expressions=[o.copy() for o in step._order_by])
        found.append(("LIMIT", None, order, f"LIMIT {step._limit}", None))
    return found


def _condition_text(tree: Node, then: str) -> tuple[str, str]:
    """A condition's Hive and how it was written, with `then` after each."""
    if tree.kind == "Order" and not tree.parts["expressions"]:
        return then, then  # a LIMIT with no ORDER BY
    sql = " ".join(part for part in (hive_text(tree).strip(), then) if part)
    formula = " ".join(part for part in (readable(tree).strip(), then) if part)
    return sql, formula


def _add_step(graph: Graph, step: Statement, index: int, kind: str, group: str,
              table: str | None = None) -> None:
    """The boxes one step makes (a Derived table, or the Statement): outputs, then conditions.

    `index` is the Statement's place in the order, and `kind` is "derived" or "output".
    `group` is the group the output boxes are drawn in; a condition's box goes in "filters on"
    that group. `table` is the Derived table's own name, given only when kind is "derived".
    """
    if step._stack is not None:
        _add_stack(graph, step, index, kind, group, table)
        return
    resolve = _resolver(graph, step, index)
    made = []
    in_key = _step_key(step)
    for column, name in step._outputs:
        tree = column._tree
        sources = [resolve(used) for used in tree.find_all("Column")]
        sources += _run_value_boxes(graph, tree)
        key, shown = _output_box(index, kind, group, table, name)
        group_by = []
        if column._aggregate:
            group_by = [readable(c._tree) for c in step._group_by]
        graph.add(key, kind=kind, group=group, name=_badged(shown, tree),
                  full=f"{group}.{name}", type=column._type, sql=hive_text(tree),
                  formula=readable(tree), calculated=tree.kind != "Column",
                  group_by=group_by, statement=index, reads=_aliases_read(tree),
                  in_key=name in in_key, windows=_window_rows(tree),
                  unchecked=_has_unchecked(tree))
        for source in sources:
            graph.arrow(source, key, "value")
        made.append(key)
    for number, (clause, _, tree, then, kept) in enumerate(_conditions_of(step)):
        sql, formula = _condition_text(tree, then)
        # `joined`: the boxes of the LEFT JOIN's table this condition reads, where the rows
        # that count stop; `kept`: that table's alias (see _deciding). Both are looked up
        # once the condition's box is added, so that it comes before the table boxes it reads.
        joined = []
        _add_condition(graph, index, group, number, _badged(clause, tree), sql, formula, made,
                       itertools.chain((resolve(used) for used in tree.find_all("Column")),
                                       _run_value_boxes(graph, tree)),
                       joined=joined, kept=kept, reads=_aliases_read(tree),
                       logic=ConditionLogic(clause, step, tree, then))
        if kept is not None:
            joined += [resolve(used) for used in tree.find_all("Column") if used.table == kept]


def _has_unchecked(tree: Node) -> bool:
    """Whether a calculation or condition holds an Unchecked expression."""
    for _ in tree.find_all("Unchecked"):
        return True
    return False


def _badged(name: str, tree: Node) -> str:
    """A box's name, after the Unchecked statement's badge when its tree holds an Unchecked
    expression: Lineage traces its columns, but nothing checked what its Hive does."""
    return f"{UNCHECKED} {name}" if _has_unchecked(tree) else name


def _add_stack(graph: Graph, s: Statement, index: int, kind: str, group: str,
               table: str | None) -> None:
    """A Stack's boxes: each Statement it stacks as a step of its own, then its columns.

    UNION_ALL and UNION feed each column from that column of every Statement. INTERSECT and
    EXCEPT keep rows of the first Statement, so its columns feed theirs, and the others' columns
    feed a condition box, such as "EXCEPT in <group>", that decides which of its rows are kept.
    """
    call, branches = s._stack
    prefix = table or ""
    for number, branch in enumerate(branches, start=1):
        _add_step(graph, branch, index, "derived", f"{group}, {nth(number)} Statement",
                  table=f"{prefix}[{number}]")
    in_key = _step_key(s)
    feeding = branches if call in ("UNION_ALL", "UNION") else branches[:1]
    made = []
    for column, name in s._outputs:
        key, shown = _output_box(index, kind, group, table, name)
        graph.add(key, kind=kind, group=group, name=shown, full=f"{group}.{name}",
                  type=column._type, sql=STACK_HOW[call], formula=f"{call}(...)",
                  calculated=True,
                  group_by=[], statement=index, reads=set(), in_key=name in in_key)
        for number in range(1, len(feeding) + 1):
            graph.arrow(_box_key("derived", index, f"{prefix}[{number}].{name}"), key, "value")
        made.append(key)
    if call in ("INTERSECT", "EXCEPT"):
        what = ("keeps only the rows every other Statement returns too" if call == "INTERSECT"
                else "leaves out the rows another Statement returns")
        others = []
        for number in range(2, len(branches) + 1):
            for _, name in s._outputs:
                others.append(_box_key("derived", index, f"{prefix}[{number}].{name}"))
        _add_condition(graph, index, group, "stack", call, call, f"{call}(...) {what}", made,
                       others, joined=[], kept=None, reads=set(),
                       logic=ConditionLogic(call, s, None, ""))


def _output_box(index: int, kind: str, group: str, table: str | None,
                name: str) -> tuple[str, str]:
    """An output box's key and the name it shows: the Statement's column by its own name, a
    Derived table's as <group>.<name>."""
    if kind == "output":
        return _box_key("output", index, name), name
    return _box_key("derived", index, f"{table}.{name}"), f"{group}.{name}"


def _add_condition(graph: Graph, index: int, group: str, number: int | str, clause: str,
                   sql: str, formula: str, made: list[str], sources: Iterable[str | None], *,
                   joined: list[str | None], kept: str | None, reads: set[str],
                   logic: ConditionLogic) -> None:
    """A condition's box, "<clause> in <group>", with an arrow into it from each of the
    boxes `sources` gives, read once the box is added, then an arrow from it into each box in
    `made`, whose rows it decides. `joined` and `kept` are as _add_step says; `logic` is what
    the Lineage state reads of it."""
    key = graph.add(_box_key("condition", index, group, number), kind="condition",
                    group=group, name=f"{clause} in {group}", full=f"{clause} in {group}",
                    type=None, sql=sql, formula=formula, calculated=False, statement=index,
                    joined=joined, kept=kept, reads=reads, logic=logic)
    for source in sources:
        graph.arrow(source, key, "rows")
    for target in made:
        graph.arrow(key, target, "rows")


class ConditionLogic(NamedTuple):
    """What the Lineage state reads of a condition's box (Toolbox 8.8, ticket 01): its clause,
    such as "WHERE" or "LEFT JOIN ON"; the step it is a condition of, whose tables its columns
    name; its tree, or None for a Stack's own INTERSECT or EXCEPT, whose clause is its call;
    and the text after its tree, a LIMIT's count."""

    clause: str
    step: Statement
    tree: Node | None
    then: str


def deciding_boxes(graph: Graph, key: str) -> list[str]:
    """Every box upstream of `key` whose value reaches it or that decides its rows, as the
    report's "Rows that count" reads them, for the Lineage state (Toolbox 8.8, ticket 01)."""
    return _deciding(graph, key)


def _window_rows(tree: Node) -> list[dict[str, str]]:
    """The PARTITION BY and ORDER BY of each Window a calculation is worked out over, for its
    "Rows that count": they decide which rows each row's value is worked out from."""
    found = []
    for window in tree.find_all("Window"):
        call, groups = call_of(window), window.parts["partition_by"]
        order, rows = window.parts.get("order"), window.parts.get("rows")
        if groups:
            found.append({
                "name": f"Window of {call}, its groups",
                "formula": "PARTITION_BY=" + ", ".join(readable(g) for g in groups),
                "sql": "PARTITION BY " + ", ".join(hive_text(g) for g in groups)})
        if order is not None:
            found.append(_window_order_rows(call, order.parts["expressions"], rows))
    return found


def _window_order_rows(call: str, sorts: list[Node],
                  rows: tuple[int | None, int | None] | None) -> dict[str, str]:
    """A Window's ORDER BY, and its rows= when it has one, for its "Rows that count"."""
    written = []
    for sort in sorts:
        if sort.parts["desc"]:
            written.append(f"descending({readable(sort.parts['this'])})")
        else:
            written.append(readable(sort.parts["this"]))
    name = f"Window of {call}, its order"
    formula = "ORDER_BY=" + ", ".join(written)
    sql = "ORDER BY " + ", ".join(hive_text(sort) for sort in sorts)
    if rows:
        name += " and rows"
        formula += f", rows={rows!r}"
        sql += f" {rows_text(rows)}"
    return {"name": name, "formula": formula, "sql": sql}


def _step_keys(step: Statement) -> Keys:
    """A step's Keys, worked out as a write's check does; for a write, the ones that show its
    Saved table's Key first."""
    keys = statement_keys(step)
    table = step._write
    if table is None or not table._key:
        return keys
    wanted = set(wanted_key(table))
    return keys._replace(found=sorted(keys.found,
                                      key=lambda found: not set(found.names) <= wanted))


def _step_key(step: Statement) -> list[str]:
    """The output names of the first Key the Toolbox sees for a step, or [] for none."""
    found = _step_keys(step).found
    return found[0].names if found else []


def _key_line(name: str, step: Statement) -> str:
    """One line of a report's Keys: which columns tell a step's rows apart, or where it lost
    its Key."""
    keys = _step_keys(step)
    if not keys.found:
        return f"{name}: no Key the Toolbox can see, since {keys.lost}."
    if not keys.found[0].names:
        return f"{name}: one row, so it needs no Key: {keys.found[0].why}."
    each = [f"Key ({', '.join(found.names)}), since {found.why}" for found in keys.found]
    return f"{name}: " + "; or ".join(each) + "."


def _write_key_line(s: Statement) -> str | None:
    """What a report says of the Key of the Saved table a Statement writes, if it writes one."""
    table = s._write
    if table is None:
        return None
    if not table._key:
        return f"{table._name} declares no Key, so its rows aren't checked."
    key, why = ", ".join(table._key), why_key_unproven(s)
    if why is not None:
        return (f"{possessive(table._name)} Key ({key}) isn't shown to hold, since {why}: "
                "the write says unproven_key=True.")
    return f"{possessive(table._name)} Key ({key}) holds: each row written has its own."


def _unchecked_key_line(table: Table) -> str:
    """What a report's Keys say of an Unchecked derived table: the Key its key=[...] names,
    which the Toolbox takes on trust, or that it has none the Toolbox can see."""
    called = f"unchecked_derived({table._name!r}, ...)"
    if table._key:
        return (f"{called}: Key ({', '.join(table._key)}), as its key=[...] says: the Toolbox "
                "can't look inside its Hive to check it.")
    return f"{called}: no Key the Toolbox can see, since {table._keys.lost}."


def keys_report(s: Statement, name: str) -> list[str]:
    """The lines of a report's Keys: each Derived table's, the Statement's, and its write's."""
    lines = []
    for table in derived_tables(s):
        if is_unchecked(table):
            lines.append(_unchecked_key_line(table))
        else:
            lines.append(_key_line(f"derived({table._name!r}, ...)", table._statement))
    lines.append(_key_line(name, s))
    written = _write_key_line(s)
    if written is not None:
        lines.append(written)
    return lines


def _aliases_read(tree: Node) -> set[str]:
    """The alias of each table whose columns a tree reads."""
    return {used.table for used in tree.find_all("Column") if used.table}


# The badge an Unchecked statement's step and section are marked with.
UNCHECKED = "\u26a0"


def _whole_table_box(graph: Graph, name: str) -> str:
    """The key of a box standing for a whole table, which an Unchecked statement's text names:
    the Toolbox can't tell which of its columns the text reads or writes. Read by the Statement
    that writes it, a Self-read, it is the rows held before this write, in a box of its own."""
    if name == graph.writing:
        return graph.add(_box_key("whole", name, SELF_READ_GROUP), kind="table",
                         group=f"{name}, {SELF_READ_GROUP}", name=name,
                         full=f"{name}, {SELF_READ_FULL}",
                         type="(the whole table)", formula="", calculated=False,
                         before=SELF_READ_LINE)
    return graph.add(_box_key("whole", name), kind="table", group=name, name=name, full=name,
                     type="(the whole table)", formula="", calculated=False)


def _add_unchecked(graph: Graph, s: UncheckedStatement, index: int, name: str) -> list[str]:
    """An Unchecked statement's one step, with an arrow in from each table its text reads and
    out to each it writes or changes. It returns the boxes that end there."""
    first = s._text.splitlines()[0]
    key = graph.add(_box_key("unchecked", index), kind="unchecked", group=name,
                    name=f"{UNCHECKED} Unchecked statement",
                    full=f"{name}: Unchecked statement", type=None, sql=s._text,
                    formula=first, calculated=False, statement=index, reads=set())
    for table in sorted(tables_read(s)):
        graph.arrow(_whole_table_box(graph, table), key, "value")
    written = [_whole_table_box(graph, table) for table in tables_written(s)]
    for target in written:
        graph.arrow(key, target, "value")
    return [key, *written]


def _add_unchecked_derived(graph: Graph, table: Table, index: int, group: str) -> None:
    """An Unchecked derived table: one box Lineage can't see inside, with an arrow in from
    each table its text reads, and out to a box for each column it declares."""
    text = table._statement._text
    key = graph.add(_box_key("unchecked", index, table._name), kind="unchecked", derived=True,
                    group=group, name=f"{UNCHECKED} Unchecked derived table",
                    full=f"{group}: Unchecked derived table", type=None, sql=text,
                    formula=text.splitlines()[0], calculated=False, statement=index,
                    reads=set())
    for name in sorted(table._statement._tables):
        graph.arrow(_whole_table_box(graph, name), key, "value")
    for column, kind in table._columns.items():
        box, shown = _output_box(index, "derived", group, table._name, column)
        graph.add(box, kind="derived", group=group, name=shown, full=f"{group}.{column}",
                  type=kind, sql="", formula="", calculated=False, group_by=[],
                  statement=index, reads=set(), in_key=False)
        graph.arrow(key, box, "value")


def _link_whole_tables(graph: Graph) -> None:
    """Join each whole-table box to the boxes of that table's own columns that Statements read
    or write, so a path runs through it: from the whole table to its columns when an
    Unchecked statement writes it, else from its columns to the whole table."""
    for whole, box in list(graph.boxes.items()):
        if not whole.startswith("whole:"):
            continue
        written = any(graph.boxes[source]["kind"] == "unchecked"
                      for source in graph.parents(whole))
        for key, column in list(graph.boxes.items()):
            if not key.startswith("table:") or column["group"] != box["group"]:
                continue
            if written:
                graph.arrow(whole, key, "value")
            else:
                graph.arrow(key, whole, "value")


def changed_in_python(step: PythonStep) -> str:
    """What Lineage says of a Python step: where the function that made the change lives."""
    return f"changed in Python by `{step_place(step)}`, {step_line(step)}"


def _add_python_step(graph: Graph, step: PythonStep, index: int, name: str) -> list[str]:
    """A Python step's one box, naming its function and where it lives, with an arrow in from
    each column it read and out to each column of the table it wrote. It returns the boxes
    that end there."""
    key = graph.add(_box_key("python", index), kind="python", group=name,
                    name="Python step", full=f"{name}: Python step",
                    type=None, sql=changed_in_python(step).replace("`", ""),
                    formula=step_place(step), line=step_line(step), calculated=False,
                    statement=index, reads=set())
    for table, column in step._reads:
        graph.arrow(_table_box(graph, table, column), key, "value")
    written = [_table_box(graph, step._writes, column) for column in step._writes._columns]
    for target in written:
        graph.arrow(key, target, "value")
    return [key, *written]


def _add_write(graph: Graph, s: Statement, index: int) -> list[str]:
    """Arrows from a write's outputs into its Saved table, and a box for each partition column
    it fills with one value, which says what it writes, such as "writes region = 'EU'", with
    an arrow into it from each Run value that value is."""
    table, written = s._write, []
    for _, name in s._outputs:
        target = _table_box(graph, table, name, written=True)
        graph.arrow(_box_key("output", index, name), target, "value")
        written.append(target)
    named = {}
    if s._partitions.tree is not None:
        named = {part.parts["this"].parts["name"]: part.parts["expression"]
                 for part in s._partitions.tree.parts["expressions"] if part.kind == "EQ"}
    for column, value in s._partitions.values.items():
        target = _table_box(graph, table, column, written=True)
        graph.boxes[target]["static"] = f"writes {column} = {value}"
        for key in _run_value_boxes(graph, named[column]):
            graph.arrow(key, target, "value")
        written.append(target)
    return written


def build_graph(ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]]
                ) -> Graph:
    """Every box and arrow of the Statements, writers first, keeping what reaches an output."""
    graph, ends = Graph(), []
    groups = _derived_group_names(ordered)
    for index, (s, name) in enumerate(ordered):
        if kinds.kind(s) == kinds.UNCHECKED:
            ends += _add_unchecked(graph, s, index, name)
            continue
        if kinds.kind(s) == kinds.PYTHON:
            ends += _add_python_step(graph, s, index, name)
            continue
        # Its reads of the table it writes, a Self-read, are of the rows held before it.
        graph.writing = s._write._name if kinds.kind(s) == kinds.WRITE else None
        for table in derived_tables(s):
            if is_unchecked(table):
                _add_unchecked_derived(graph, table, index, groups[(index, table._name)])
                continue
            _add_step(graph, table._statement, index=index, kind="derived",
                      group=groups[(index, table._name)], table=table._name)
        _add_step(graph, s, index=index, kind="output", group=name)
        ends += [_box_key("output", index, output) for _, output in s._outputs]
        if kinds.kind(s) == kinds.WRITE:
            ends += _add_write(graph, s, index)
        graph.writing = None
    _link_whole_tables(graph)
    keep = set(ends)
    for key in ends:
        keep.update(graph.upstream(key))
    graph.boxes = {k: v for k, v in graph.boxes.items() if k in keep}
    graph.arrows = [(source, target, kind) for source, target, kind in graph.arrows
                    if source in keep and target in keep]
    return graph


def _derived_group_names(ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]]
                         ) -> dict[tuple[int, str], str]:
    """Each Derived table's group name: its own, plus "in <Statement>" when that name is
    taken by another passed Statement's Derived table, by a Statement or by a table."""
    places, taken = {}, {name for _, name in ordered}
    for index, (s, _) in enumerate(ordered):
        taken |= tables_read(s)
        for table in _derived_tables_of(s):
            places.setdefault(table._name, []).append(index)
    group_names = {}
    for name, indexes in places.items():
        for index in indexes:
            if len(indexes) == 1 and name not in taken:
                group_names[(index, name)] = name
            else:
                group_names[(index, name)] = f"{name} in {ordered[index][1]}"
    return group_names


# --- Putting the Statements in order ----------------------------------------------------------


def tables_read(s: Statement | UncheckedStatement | PythonStep, *, as_before_9: bool = False
                ) -> set[str]:
    """The names of the real tables a Statement reads, itself or through its Derived tables,
    an Unchecked derived table's text among them, that an Unchecked statement's text reads,
    or that a Python step read. `as_before_9` reads an Unchecked statement's text as 8.10
    did."""
    if kinds.kind(s) == kinds.UNCHECKED:
        named = tables_read_and_written(s._text, as_before_9=as_before_9)
        return {name for name, how in named if how == "reads"}
    if kinds.kind(s) == kinds.PYTHON:
        return step_tables_read(s)
    found = set()
    for table in derived_tables(s):
        if is_unchecked(table):
            found.update(table._statement._tables)
    for step in statements_within(s):
        for read in step._reads:
            if read.table._statement is None:
                found.add(read.table._name)
    return found


def tables_written(s: Statement | UncheckedStatement | PythonStep, *, as_before_9: bool = False
                   ) -> list[str]:
    """The Saved table a Statement writes, each table an Unchecked statement's text writes
    or changes, or the table a Python step wrote. `as_before_9` reads an Unchecked statement's
    text as 8.10 did."""
    if kinds.kind(s) == kinds.UNCHECKED:
        named = tables_read_and_written(s._text, as_before_9=as_before_9)
        return list(dict.fromkeys(name for name, how in named if how == "writes"))
    if kinds.kind(s) == kinds.PYTHON:
        return [s._writes._name]
    return [s._write._name] if kinds.kind(s) == kinds.WRITE else []


def _derived_tables_of(s: Statement | UncheckedStatement | PythonStep) -> list[Table]:
    """The Derived tables a Statement reads; an Unchecked statement and a Python step have
    none the Toolbox knows of."""
    return [] if kinds.kind(s) in (kinds.UNCHECKED, kinds.PYTHON) else derived_tables(s)


def in_order(named: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
             call: str | None = None, leave_one_out_with: str = "tables=[...]", *,
             lists: list[str] | None = None, as_before_9: bool = False
             ) -> list[tuple[Statement | UncheckedStatement | PythonStep, str]]:
    """The Statements with every writer before the Statements that read what it writes. A
    Self-read, a write reading the table it writes, is never a loop: it reads the rows held
    before this write, so it waits on a write of its own table passed before it in the list,
    never on itself or a later one. An Unchecked statement or a Python step that reads a
    table it changes, as many do, waits only on others. A DROP TABLE or TRUNCATE TABLE that
    clears a table once it is read comes after the Statements passed before it that read it.
    A DELETE or UPDATE written by hand keeps its place beside each other write of its table in
    the list the two were given in: `lists` names each Statement's list, and left out, all are
    in one. `as_before_9` reads the text of what is written by hand as 8.10 did, for a run made
    before 9 (ADR 0022). `call`, given by project.build_run, names it in the refusal of a loop,
    which says to leave one out with `leave_one_out_with`."""
    needs = _needs(named, as_before_9)
    placed = _placed(needs)
    if len(placed) < len(named):
        reads = [_tables_waited_on(s, as_before_9) for s, _ in named]
        _refuse_loop(named, reads, _in_the_loop(needs, placed), call, leave_one_out_with)
    return [named[i] for i in _placed_as_given(needs, _earlier_to_stay_after(named, lists))]


# How the one line a run made before 9 prints on what a run made in 9 would do starts.
KEPT_FROM_BEFORE = "Kept from before Toolbox 9: "


def tables_or_name(s: Statement | UncheckedStatement | PythonStep, name: str) -> str:
    """What a line calls a Statement: the tables it writes, or its name where it writes none."""
    return in_words(tables_written(s)) or name


def reads_or_read(s: Statement | UncheckedStatement | PythonStep) -> str:
    """The verb after tables_or_name's words for a Statement: "read" after several tables."""
    return singular_or_plural(max(len(tables_written(s)), 1), "reads", "read")


def kept_order_note(named: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
                    lists: list[str]) -> str:
    """What a run made before 9 prints where it sends these in another order than a run made in
    9 would, or where that one would refuse them as a loop: one line, naming the tables. "" when
    both send the same order."""
    named_by_tables = [(s, tables_or_name(s, name)) for s, name in named]
    loop = names_in_a_loop(named_by_tables)
    if loop:
        return (f"{KEPT_FROM_BEFORE}{in_words(loop)} read each other, and this run sends them "
                "as it did before. A run made in 9 would refuse them as a loop.")
    stays_after = _earlier_to_stay_after(named, lists)
    sent = _placed_as_given(_needs(named, as_before_9=True), stays_after)
    sent_in_9 = _placed_as_given(_needs(named), stays_after)
    turned_round = [(i, j) for i, j in itertools.combinations(sent, 2)
                    if sent_in_9.index(j) < sent_in_9.index(i)]
    if not turned_round:
        return ""
    i, j = turned_round[0]
    reason = ""
    # Two that one table joins say why; any others only moved with them.
    for one, other in turned_round:
        reason = _why_one_is_first(named_by_tables[one], named_by_tables[other])
        if reason:
            i, j = one, other
            break
    first = f"{sent.index(i) + 1} of {len(sent)} ({named_by_tables[i][1]})"
    second = f"{sent.index(j) + 1} of {len(sent)} ({named_by_tables[j][1]})"
    return (f"{KEPT_FROM_BEFORE}this run sends {first} before {second}. A run made in 9 would "
            f"send {second} first{reason}.")


def _why_one_is_first(one: tuple[Statement | UncheckedStatement | PythonStep, str],
                      other: tuple[Statement | UncheckedStatement | PythonStep, str]) -> str:
    """Why 9 puts one of two Statements first: a table one of them reads and the other writes;
    "" when there is none."""
    for (reader, name), (writer, _) in ((one, other), (other, one)):
        shared = sorted(tables_read(reader) & set(tables_written(writer)))
        if shared:
            return f", because {name} {reads_or_read(reader)} {in_words(shared)}"
    return ""


def names_in_a_loop(named: list[tuple[Statement | UncheckedStatement | PythonStep, str]]
                    ) -> list[str]:
    """The name of each Statement that goes round in a loop, as in_order would refuse them,
    each once, in the order given; [] when none does. project.check and
    project.export_project_lineage report a loop with it, refusing nothing (Toolbox 8.6)."""
    needs = _needs(named)
    placed = _placed(needs)
    if len(placed) == len(named):
        return []
    stuck = _in_the_loop(needs, placed)
    return list(dict.fromkeys(named[i][1] for i in sorted(stuck)))


def tables_in_a_loop(reads: Mapping[str, set[str]]) -> list[str]:
    """The tables that go round in a loop, by the tables each one reads, in the order given;
    [] when none does. A table that reads itself is no loop."""
    names = list(reads)
    place = {name: i for i, name in enumerate(names)}
    needs: list[set[int]] = []
    for name in names:
        others = reads[name] & place.keys() - {name}
        needs.append({place[other] for other in others})
    return [names[i] for i in _in_the_loop(needs, _placed(needs))]


def _tables_waited_on(s: Statement | UncheckedStatement | PythonStep, as_before_9: bool
                      ) -> set[str]:
    """The tables a Statement reads whose every writer it waits on: each it reads, less, for
    a Statement that writes, the Saved table it writes, a Self-read, which reads the rows held
    before this write."""
    if kinds.kind(s) == kinds.WRITE:
        return tables_read(s) - set(tables_written(s))
    return tables_read(s, as_before_9=as_before_9)


def _needs(named: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
           as_before_9: bool = False) -> list[set[int]]:
    """For each Statement, by its place, the place of each other Statement it waits on: one
    that writes a table it reads, but, for a Self-read, only a write of its table passed
    before it in the list, whose rows are among those held before this write. An Unchecked
    statement or a Python step that changes a table it reads waits only on others. Where a DROP
    TABLE or TRUNCATE TABLE clears the rows it reads (_place_cleared), it waits on no write of
    the table from there on: the clearing waits on it, and each later write on the clearing.
    8.10 knew no clearing, so `as_before_9` doesn't either."""
    written = [set(tables_written(s, as_before_9=as_before_9)) for s, _ in named]
    needs: list[set[int]] = [set() for _ in named]
    for i, (s, _) in enumerate(named):
        waited_on = _tables_waited_on(s, as_before_9)
        for table in tables_read(s, as_before_9=as_before_9):
            writers = [j for j, tables in enumerate(written) if table in tables and j != i]
            cleared = None if as_before_9 else _place_cleared(named, writers, i)
            if cleared is not None:
                needs[cleared].add(i)
                for j in writers:
                    if j > cleared:
                        needs[j].add(cleared)
                writers = [j for j in writers if j < cleared]
            needs[i].update(j for j in writers if table in waited_on or j < i)
    return needs


def _place_cleared(named: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
                   writers: list[int], reader: int) -> int | None:
    """The place of the DROP TABLE or TRUNCATE TABLE written by hand that clears the rows the
    Statement at `reader` reads of a table, by the places of what else writes the table; None
    where none does. It is the first one after the Statement, as a script clears its staging
    table once it has read it: unless the table is filled only after that, when the Statement
    reads those rows."""
    clearings = [j for j in writers if kinds.kind(named[j][0]) == kinds.UNCHECKED
                 and is_a_drop_or_truncate(named[j][0]._text)]
    after = [j for j in clearings if j > reader]
    if not after:
        return None
    fills = [j for j in writers if j not in clearings]
    emptied_before = max((j for j in clearings if j < reader), default=-1)
    is_filled_before = any(emptied_before < j < reader for j in fills)
    is_filled_again = any(j > after[0] for j in fills)
    return after[0] if is_filled_before or not is_filled_again else None


def _earlier_to_stay_after(named: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
                           lists: list[str] | None) -> list[set[int]]:
    """For each Statement, by its place, the place of each one it stays after: one given before
    it in the same list, where both change one table and either is a DELETE or an UPDATE written
    by hand. A MERGE's table counts, in a run made before 9 too."""
    in_lists = lists or [""] * len(named)
    # For each Statement, the tables a DELETE or UPDATE changes, and every table it changes.
    edited_tables: list[set[str]] = []
    changed_tables: list[set[str]] = []
    for s, _ in named:
        is_by_hand = kinds.kind(s) == kinds.UNCHECKED
        edited_tables.append(set(tables_changed_in_place(s._text)) if is_by_hand else set())
        changed_tables.append(edited_tables[-1] | set(tables_written(s)))
    stays_after: list[set[int]] = [set() for _ in named]
    for i, j in itertools.combinations(range(len(named)), 2):
        is_tied_by_a_table = bool(edited_tables[i] & changed_tables[j]
                                  or changed_tables[i] & edited_tables[j])
        if is_tied_by_a_table and in_lists[i] == in_lists[j]:
            stays_after[j].add(i)
    return stays_after


def _placed_as_given(needs: list[set[int]], stays_after: list[set[int]]) -> list[int]:
    """The places of the Statements in order, each after those it needs and after those it
    stays after, which wait on it no more, as a DELETE that reads its table did. `needs` alone
    has no loop. Where the two together make one, as an INSERT that reads the table a DELETE and
    a later INSERT change does, the first of them goes where it was given."""
    waits = [set(needed) for needed in needs]
    for i, earlier in enumerate(stays_after):
        for j in earlier:
            waits[j].discard(i)
        waits[i] |= earlier
    placed = _placed(waits)
    while len(placed) < len(waits):
        first = _in_the_loop(waits, placed)[0]
        waits[first] &= set(placed)
        placed = _placed(waits)
    return placed


def _placed(needs: list[set[int]]) -> list[int]:
    """The places of the Statements in order, each after those it needs, as many as can be:
    fewer than all when some go round in a loop."""
    placed: list[int] = []
    while len(placed) < len(needs):
        ready = [i for i in range(len(needs)) if i not in placed and needs[i] <= set(placed)]
        if not ready:
            return placed
        placed.append(ready[0])
    return placed


def _in_the_loop(needs: list[set[int]], placed: list[int]) -> list[int]:
    """The Statements left unplaced that are part of a loop, not just waiting on one."""
    stuck = [i for i in range(len(needs)) if i not in placed]
    while True:
        needed = set()
        for i in stuck:
            needed |= needs[i]
        still_needed = [i for i in stuck if i in needed]
        if still_needed == stuck:
            return stuck
        stuck = still_needed


def _refuse_loop(named: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
                 reads: list[set[str]],
                 stuck: list[int], call: str | None = None,
                 leave_one_out_with: str = "tables=[...]") -> NoReturn:
    """Refuse Statements that go round in a loop, naming each write and who reads it: to
    export_lineage, or, with `call`, to project.build_run, whose
    keyword that leaves one out is `leave_one_out_with`."""
    links = []
    for i in stuck:
        s, name = named[i]
        written = in_words(tables_written(s))
        readers = [named[j][1] for j in stuck if set(tables_written(s)) & reads[j]]
        verb = singular_or_plural(len(readers), "reads", "read")
        links.append(f"{name} writes {written}, which {in_words(readers)} {verb}")
    if call is not None:
        refuse(
            what=f"{call} can't order these tables, because they go round in a loop: "
            + "; ".join(links) + ".",
            why="Each would have to be written before the other, so none can be first.",
            fix="Change one table's logic so it no longer reads the other, or leave one out "
            f"with {leave_one_out_with}.",
            error=ValueError,
        )
    refuse(
        what="export_lineage can't draw these Statements, because they go round in a "
        "loop: " + "; ".join(links) + ".",
        why="Each Statement's lineage would lead back into itself, so the drawing would "
        "have no start.",
        fix="Pass only the Statements on one path from the tables to the result, or "
        "export each one on its own.",
        error=ValueError,
    )


# --- The report ------------------------------------------------------------------------------


def _how(box: dict[str, object]) -> str:
    """How the report names a calculation: as written, then the Hive it became."""
    if box["formula"] != box["sql"]:
        return f"{inline_code(box['formula'])}, which is {inline_code(box['sql'])}"
    return inline_code(box["sql"])


def tree_lines(graph: Graph, key: str, prefix: str = "", last: bool = True,
               top: bool = True) -> list[str]:
    """A calculated column's text tree, back to the table columns it reads."""
    box = graph.boxes[key]
    text = box["full"]
    if box.get("calculated"):
        text += f" = {box['formula']}"
    elif box["kind"] == "table" and box["type"]:
        text += f"  ({box['type']})"
    # `inner` is the prefix of the lines below this one.
    if top:
        lines, inner = [text], ""
    elif last:
        lines, inner = [f"{prefix}└─ {text}"], f"{prefix}   "
    else:
        lines, inner = [f"{prefix}├─ {text}"], f"{prefix}│  "
    parents = graph.parents(key, "value")
    for number, parent in enumerate(parents):
        lines += tree_lines(graph, parent, inner, number == len(parents) - 1, False)
    if top and not parents:
        lines.append("└─ (no columns: it counts rows)")
    return lines


def _deciding(graph: Graph, key: str) -> list[str]:
    """Every box upstream of `key` that can decide its rows: as Graph.upstream, but not back
    from a LEFT JOIN's condition into the table it joins, nor to a LEFT JOIN's condition from
    a column that reads nothing of that table.

    A LEFT JOIN keeps every row before it, once each unless many_matches=True. So its ON=, and
    the conditions that decided the joined table's rows, decide only the columns read from that
    table, which reach `key` by their own arrows; unless a condition of the same step that can
    drop rows reads that table, as WHERE(is_null(...)) does to keep the rows with no match.
    Then the ON= decides every column of the step (see _decides).
    """
    seen, todo = [], [key]
    while todo:
        at = todo.pop()
        stop = graph.boxes[at].get("joined", [])
        for parent in graph.parents(at):
            if parent not in seen and parent not in stop and _decides(graph, parent, at):
                seen.append(parent)
                todo.append(parent)
    return seen


def _decides(graph: Graph, parent: str, at: str) -> bool:
    """Whether box `parent` can decide the rows of box `at`, one arrow away (see _deciding).

    A LEFT JOIN's ON= that keeps every row decides `at` when its table is among those `at`
    depends on: the tables `at` reads, and those every condition of its step that can drop
    rows reads, and, through each other such LEFT JOIN whose table is among them, the tables
    its ON= reads, as a second LEFT JOIN matching on the first one's columns does.
    """
    box = graph.boxes[parent]
    kept = box.get("kept")
    if kept is None:
        return True
    step = [other for other in graph.boxes.values() if other["kind"] == "condition"
            and (other["statement"], other["group"]) == (box["statement"], box["group"])]
    depends_on = set(graph.boxes[at].get("reads", ()))
    for other in step:
        if other.get("kept") is None:
            depends_on |= other["reads"]
    keeping = [other for other in step if other.get("kept") is not None]
    grown = True
    while grown:
        grown = False
        for other in keeping:
            if other["kept"] in depends_on and not other["reads"] <= depends_on:
                depends_on |= other["reads"]
                grown = True
    return kept in depends_on


def _rows_that_count(graph: Graph, key: str
                     ) -> list[tuple[dict[str, object], list[str]]]:
    """Each condition upstream of a box that decides its rows, with the table columns it
    reads."""
    upstream = _deciding(graph, key)
    return [(graph.boxes[condition], _tables_read_by(graph, condition))
            for condition in graph.boxes
            if condition in upstream and graph.boxes[condition]["kind"] == "condition"]


def _tables_read_by(graph: Graph, condition: str) -> list[str]:
    """The table columns a condition reads, through Derived tables but not past a table."""
    found, todo, seen = [], list(graph.parents(condition)), set()
    while todo:
        key = todo.pop()
        if key in seen:
            continue
        seen.add(key)
        if graph.boxes[key]["kind"] == "table":
            found.append(graph.boxes[key]["name"])
        else:
            todo += graph.parents(key, "value")
    return sorted(found)


def _copied_from(graph: Graph, key: str) -> list[str]:
    """The full names of the boxes a copied column comes from, nearest first.

    A box that is a calculation has " (calculated)" after its name. A Python step ends the
    chain, since which columns it copied can't be told: its own section lists what it read.
    """
    chain, at = [], key
    while graph.parents(at, "value"):
        at = graph.parents(at, "value")[0]
        box = graph.boxes[at]
        name = box["full"]
        if box.get("calculated"):
            name += " (calculated)"
        chain.append(name)
        if box["kind"] == "python":
            break
    return chain


def report(graph: Graph, ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
           settings: list[list[SessionSettings]]) -> list[html_page.Part]:
    """Each Statement's Part, writers first, as its panel shows it and the Markdown writes it:
    how it joins the others, what it reads and writes, its Run values and the Session
    settings sent before it, `settings` giving those of each; its Hive; then its calculated
    and copied columns and its Keys. An Unchecked statement's ends at its Hive, and a Python
    step's says where it lives in place of a Hive."""
    ids = box_ids(graph)
    parts = []
    for index, (s, name) in enumerate(ordered):
        pieces: list[html_page.Piece | html_page.Part] = []
        if kinds.kind(s) == kinds.UNCHECKED:
            about = _about_unchecked(s)
        elif kinds.kind(s) == kinds.PYTHON:
            about = _about_python_step(s)
        else:
            about = _about(s, index, ordered)
        if about:
            pieces.append(html_page.Piece(html_page.TEXT, [about]))
        pieces.append(html_page.Piece(html_page.ITEMS, _facts(s, settings[index])))
        if kinds.kind(s) == kinds.PYTHON:
            where = changed_in_python(s)
            pieces += [html_page.Piece(html_page.HEADING, ["Where it lives"]),
                       html_page.Piece(html_page.TEXT,
                                       [f"{where[0].upper()}{where[1:]}. {PYTHON_WHERE}"])]
        else:
            pieces += [html_page.Piece(html_page.HEADING, ["Hive as submitted"]),
                       html_page.Piece(html_page.HIVE, [hive_of(s)])]
        if kinds.kind(s) in (kinds.READ, kinds.WRITE):
            pieces += _column_pieces(graph, index, ids)
            pieces += [html_page.Piece(html_page.HEADING, ["Keys"]),
                       html_page.Piece(html_page.TEXT, [KEYS_ABOUT]),
                       html_page.Piece(html_page.ITEMS, keys_report(s, name))]
        parts.append(html_page.Part(step_key(index), 2, name, pieces))
    return parts


def step_key(index: int) -> str:
    """The id of a Statement's Part on the page, by its place in the order."""
    return f"step-{index}"


def hive_of(s: Statement | UncheckedStatement) -> str:
    """A Statement's Hive as submitted: the Toolbox's, or an Unchecked statement's text."""
    return s._text if kinds.kind(s) == kinds.UNCHECKED else to_hive(s)


def _facts(s: Statement | UncheckedStatement | PythonStep,
           settings: list[SessionSettings]) -> list[str]:
    """The list under a Statement's heading: the tables it reads and writes, each Run value it
    holds, and each of the Session settings sent before it."""
    reads = ", ".join(sorted(tables_read(s))) or "no table"
    written = ", ".join(tables_written(s))
    if not written:
        written = ("no table, its rows come back to you" if kinds.kind(s) == kinds.READ
                   else "no table")
    return [f"Reads: {reads}", f"Writes: {written}", *run_values_of(s),
            *settings_lines(s, settings)]


def _has_entry(box: dict[str, object]) -> bool:
    """Whether a box has an entry of its own under Calculated columns: a calculated column."""
    return box["kind"] in ("derived", "output") and bool(box["calculated"])


def _column_pieces(graph: Graph, index: int, ids: dict[str, str]
                   ) -> list[html_page.Piece | html_page.Part]:
    """A Statement's Calculated columns, each an entry its box opens, and its Copied columns."""
    entries, copied = [], []
    for key, box in graph.boxes.items():
        if box.get("statement") != index or box["kind"] not in ("derived", "output"):
            continue
        if _has_entry(box):
            entries.append(_entry(graph, key, ids[key]))
        elif box["kind"] == "output":
            copied.append(f"{inline_code(box['name'])} comes from "
                          f"{' ← '.join(_copied_from(graph, key))}")
    pieces: list[html_page.Piece | html_page.Part] = [
        html_page.Piece(html_page.HEADING, ["Calculated columns"]),
        html_page.Piece(html_page.TEXT, ["Every column that is calculated rather than copied, "
                                         "in the order it is calculated."])]
    pieces += entries or [html_page.Piece(html_page.TEXT, ["None: every column is copied."])]
    if copied:
        pieces += [html_page.Piece(html_page.HEADING, ["Copied columns"]),
                   html_page.Piece(html_page.ITEMS, copied)]
    return pieces


def _entry(graph: Graph, key: str, box_id: str) -> html_page.Part:
    """One calculated column's entry: how it is calculated, its tree back to the table
    columns, the rows that count and what one value stands for."""
    box = graph.boxes[key]
    pieces = [html_page.Piece(html_page.TEXT,
                              [f"Calculated in **{box['group']}** as {_how(box)}."]),
              html_page.Piece(html_page.BLOCK, ["\n".join(tree_lines(graph, key))])]
    conditions = [(rows, []) for rows in box.get("windows", [])] + _rows_that_count(graph, key)
    if conditions:
        items = []
        for condition, reads in conditions:
            item = f"{condition['name']}: {_how(condition)}"
            if reads:
                item += f" (reads {', '.join(reads)})"
            items.append(item)
        pieces += [html_page.Piece(html_page.TEXT, ["Rows that count:"]),
                   html_page.Piece(html_page.ITEMS, items)]
    if box["group_by"]:
        pieces.append(html_page.Piece(html_page.TEXT, [
            "One value for each different "
            + " and ".join(inline_code(g) for g in box["group_by"]) + "."]))
    return html_page.Part(f"entry-{box_id}", 4, inline_code(box["name"]), pieces)


def _about(s: Statement, index: int,
           ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]]) -> str:
    """One sentence on how a Statement joins the others through Saved tables."""
    parts = []
    for table in sorted(tables_read(s)):
        if table in tables_written(s):
            parts.append(f"It reads the rows that {table} held before this write: a "
                         "Self-read.")
            continue
        writers = [name for other, name in ordered[:index] if table in tables_written(other)]
        if writers:
            parts.append(f"It reads the Saved table {table}, written by "
                         f"{' and '.join(writers)} above.")
    table = s._write
    if table is not None:
        if not s._replaces_rows:
            written = f"It adds to the Saved table {table._name}."
        elif table._partitioned_by:
            written = (f"It writes the Saved table {table._name}, replacing each partition its "
                       "rows fill.")
        else:
            written = f"It writes the whole Saved table {table._name}."
        parts.append(written)
    by_hand = unchecked_calls(statement_tree(s)) if kinds.is_a_query(s) else []
    if by_hand:
        parts.append(f"{UNCHECKED} It holds Hive written by hand, which no Guard, Warning or "
                     f"Load limit looked inside: {'; '.join(by_hand)}.")
    return " ".join(parts)


def _about_unchecked(s: UncheckedStatement) -> str:
    """What an Unchecked statement's section says of it: that nothing inside it was checked,
    and the tables its text reads and writes."""
    text = (f"{UNCHECKED} An Unchecked statement: Hive written by hand, which no Guard, "
            "Warning or Load limit looked inside, so its columns can't be followed through it.")
    reads = sorted(tables_read(s))
    written = tables_written(s)
    if reads and written:
        text += (f" It reads {' and '.join(reads)}, and writes or changes "
                 f"{' and '.join(written)}.")
    elif reads:
        text += f" It reads {' and '.join(reads)}."
    elif written:
        text += f" It writes or changes {' and '.join(written)}."
    return text


def _about_python_step(s: PythonStep) -> str:
    """What a Python step's section says of it: that it is a change made in Python, which the
    Toolbox can't see inside, who saves it, and what it read and wrote."""
    return ("A Python step: a change made in Python, outside any Statement, and saved by your "
            "own call or, given rows=, by a Scheduled run. The Toolbox can't see inside it, so "
            f"its columns can't be followed through it. {step_about(s)}")


# What a Python step's section says under its heading, Where it lives, after where.
PYTHON_WHERE = "Open the function there to see what the change does."


def about_lines(made_by: str) -> list[str]:
    """What both files say under their title: what made them, what each section holds, and
    the two files, with what a click on the page shows."""
    return [f"Made by `{made_by}`. Each Statement has a section: what it reads and writes, "
            "its Run values and the Session settings sent before it, its Hive, then where "
            "each of its columns comes from.",
            two_files("for a calculated column, the column first, then the section of the "
                      "Statement that makes it; for a table's column, the section of each "
                      "Statement that writes or reads it")]


def two_files(opens: str) -> str:
    """What both files of a lineage say of the two: the page draws it, the Markdown is its
    text alone, and a click on a box, or Enter, opens its panel, showing `opens`. It names
    neither file, so the Markdown of two exports compares line for line."""
    return ("Written as two files side by side, named alike: an HTML page, which draws the "
            "lineage, and a Markdown twin, the same sections as text, with no drawing. On the "
            "page, click a box, or press Tab until it is outlined and press Enter, to light "
            "up every box that feeds it and every box it feeds, and to open a panel on the "
            f"right: {opens}. Escape, or a click on empty space, closes it.")


# --- The Markdown twin -----------------------------------------------------------------------


def to_markdown(parts: list[html_page.Part], title: str, about: list[str], footer: str) -> str:
    """The Markdown twin, text alone: its title, `about`, each Statement's section, the
    footer. Its drawing is on the HTML page only."""
    lines = [f"# Lineage: {title}", ""]
    for line in about:
        lines += [line, ""]
    for part in parts:
        lines += html_page.part_markdown(part)
    return "\n".join(lines + ["---", "", footer, ""])


# --- The HTML page ---------------------------------------------------------------------------


def box_ids(graph: Graph) -> dict[str, str]:
    """Each box's id on the page, by its key: n0, n1 and so on, in the order they were added."""
    return {key: f"n{number}" for number, key in enumerate(graph.boxes)}


def _steps_of(graph: Graph, key: str) -> list[int]:
    """The places of the Statements a box's panel shows: its own, or, for a box no Statement
    made, such as a table's column or a Run value, those of the nearest boxes linked to it
    that one did, in order."""
    if "statement" in graph.boxes[key]:
        return [graph.boxes[key]["statement"]]
    seen, near = {key}, {key}
    while near:
        near = _linked_to(graph, near) - seen
        seen |= near
        found = {graph.boxes[other]["statement"] for other in near
                 if "statement" in graph.boxes[other]}
        if found:
            return sorted(found)
    return []


def _linked_to(graph: Graph, keys: set[str]) -> set[str]:
    """Each box with an arrow from or to one of `keys`."""
    linked = set()
    for source, target, _ in graph.arrows:
        if source in keys:
            linked.add(target)
        if target in keys:
            linked.add(source)
    return linked


def graph_data(graph: Graph) -> dict[str, list[dict[str, object]] | list[list[str]]]:
    """What the page's script draws from: the boxes with their lines, the Parts of the panel
    each opens and its own entry, if any; the arrows; the groups."""
    ids = box_ids(graph)
    boxes = []
    for key, box in graph.boxes.items():
        # The tooltip: the box's full name, then its Hive, or else its type.
        title = [line for line in (box["full"], box.get("sql") or box["type"]) if line]
        boxes.append({"id": ids[key], "kind": _drawn_kind(box), "group": box["group"],
                      "lines": box_lines(box), "title": "\n".join(title),
                      "parts": [step_key(index) for index in _steps_of(graph, key)],
                      "entry": f"entry-{ids[key]}" if _has_entry(box) else ""})
    groups = {}
    for box in graph.boxes.values():
        if box["kind"] != "condition":
            groups.setdefault(box["group"], _drawn_kind(box).split(" ")[0])
    return {"boxes": boxes,
            "arrows": [[ids[source], ids[target], kind]
                       for source, target, kind in graph.arrows],
            "groups": [{"name": name, "kind": kind} for name, kind in groups.items()]}


def _drawn_kind(box: dict[str, object]) -> str:
    """The kind the page's script draws a box as: an Unchecked statement's step and a Python
    step are drawn as an output, marked unchecked or python, and an Unchecked derived table
    as a Derived table, marked unchecked. A column worked out by an Unchecked expression is
    marked unchecked too."""
    if box["kind"] in ("unchecked", "python"):
        if box.get("derived"):
            return f"derived {box['kind']}"
        return f"output {box['kind']}"
    if box.get("unchecked"):
        return f"{box['kind']} unchecked"
    return box["kind"]


def to_html(graph: Graph, parts: list[html_page.Part], title: str, about: list[str],
            markdown_name: str, footer: str, drawing: TableDrawing | None = None) -> str:
    """The HTML page, built from the page module: the title, `about` and the legend, the
    controls, the drawing SCRIPT draws, then the table's `drawing` as shapes when there is
    one, the side panel holding each of `parts`, the footer."""
    drawings = '<div class="wrap" id="graph"></div>'
    css = [CSS, html_page.DRAWING_CSS, html_page.PANEL_CSS]
    scripts = [html_page.DRAWING_SCRIPT, html_page.PANEL_SCRIPT]
    if drawing is not None:
        drawings = f'<div class="drawings">{drawings}\n{table_drawing_html(drawing)}</div>'
        css.append(TABLE_DRAWING_CSS)
        scripts.append(TABLE_DRAWING_SCRIPT)
    intro = "".join(f"<p>{html_page.inline_html(line)}</p>" for line in about)
    body = (f"<header><h1>Lineage: {html.escape(title)}</h1>{intro}"
            f"{html_page.legend(LEGEND)}</header>\n{CONTROLS}\n<main>\n"
            "<noscript><p><b>Scripts are off, so the graph can't be drawn.</b> Each "
            "Statement's section is below, and in\n"
            f"<code>{html.escape(markdown_name)}</code>, written beside this file.</p>"
            "</noscript>\n"
            f"{drawings}\n{html_page.panel(parts)}\n</main>\n"
            f"<footer>{html.escape(footer)}</footer>")
    # SCRIPT's one marker, filled in once: everything to draw, as JSON.
    script = SCRIPT.replace("__DATA__", html_page.script_json(graph_data(graph)), 1)
    return html_page.page(f"Lineage: {title}", body, css, [*scripts, script])


# --- A table drawn as shapes ------------------------------------------------------------------
# Each Saved table's steps, drawn read-only as shapes. A
# shape is a dict, {"id", "kind", "name", "code"}, its kind a kind of box html_page.KINDS
# draws; an arrow, {"from", "to"}, two shapes' ids. The table's lineage page, from its
# lineage(), draws them, each shape opening its Hive in the page's side panel.

# The drawing's id on the lineage page, where its JSON is held.
TABLE_DRAWING_ID = "table-drawing"

# What each kind of shape is called in the side panel.
_SHAPE_WORDS = {"table": "Table", "derived": "Derived table", "join": "Join",
                "stack": "Stack", "output": "Saved", "unchecked": "Unchecked statement",
                "python": "Python step"}


class TableDrawing(NamedTuple):
    """A Saved table's steps as shapes: the table's name; its shapes, each
    {"id", "kind", "name", "code"}, with "sources" too for an Unchecked statement or a Python
    step, whose "code" says where it is, as it has no Hive, and "write" for each of several
    writes; and its arrows, each {"from", "to"}."""

    table: str
    shapes: list[dict[str, str | list[str]]]
    arrows: list[dict[str, str]]


class _Drawing:
    """A table's drawing as it is built: its shapes and arrows, and the shape already drawn
    for each table read and each Derived table, so each is drawn once."""

    def __init__(self, name: str) -> None:
        self.drawn = TableDrawing(name, [], [])
        self.tables: dict[str, str] = {}
        self.derived: list[tuple[Statement, str]] = []

    def add_shape(self, kind: str, name: str, hive: str,
                  **more: str | list[str]) -> str:
        """Add a shape of `kind`, named `name`, holding its own Hive and any `more` fields:
        the new shape's id."""
        shape_id = f"s{len(self.drawn.shapes)}"
        self.drawn.shapes.append({"id": shape_id, "kind": kind, "name": name, "code": hive,
                                  **more})
        return shape_id

    def add_arrow(self, start: str, end: str) -> None:
        """Add an arrow from the shape `start` to the shape `end`, once."""
        arrow = {"from": start, "to": end}
        if arrow not in self.drawn.arrows:
            self.drawn.arrows.append(arrow)


def table_drawing(name: str,
                  ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]]
                  ) -> TableDrawing:
    """The drawing of the Saved table `name`, from its writes in `ordered`, each with its
    name: each table read, each Derived table, each join and each stack a shape, and each
    write's output the last, joined by arrows. An Unchecked statement is one shape naming the
    tables its text reads, and so is a Python step: what happens inside either can't be
    drawn. With several writes, each shape a write makes names it in its "write" field."""
    drawing = _Drawing(name)
    for write, write_name in ordered:
        write_field: dict[str, str] = {}
        if len(ordered) > 1:
            write_field = {"write": write_name}
        if kinds.kind(write) == kinds.UNCHECKED:
            drawing.add_shape("unchecked", name, write._text,
                              sources=sorted(tables_read(write)), **write_field)
        elif kinds.kind(write) == kinds.PYTHON:
            drawing.add_shape("python", name, step_place(write),
                              sources=sorted(tables_read(write)), **write_field)
        else:
            output = drawing.add_shape("output", name, to_hive(write), **write_field)
            if kinds.kind(write) != kinds.CREATE:
                drawing.add_arrow(_draw_rows(drawing, write), output)
    return drawing.drawn


def _draw_rows(drawing: _Drawing, statement: Statement) -> str:
    """Draw where the rows of `statement` come from: the id of the last shape they pass, the
    stack of a Stack, or else the last join of its reads, or the table it reads FROM. A
    Statement that isn't a Stack reads FROM first, as statement(...) holds."""
    if statement._stack is not None:
        call, branches = statement._stack
        stack = drawing.add_shape("stack", STACK_HOW[call], STACK_HOW[call])
        for branch in branches:
            drawing.add_arrow(_draw_rows(drawing, branch), stack)
        return stack
    first, *joins = statement._reads
    rows = _draw_read(drawing, first.table)
    for read, hive in zip(joins, _joins_hive(statement)):
        join = drawing.add_shape("join", f"{read._name} {read.table._name}", hive)
        drawing.add_arrow(rows, join)
        drawing.add_arrow(_draw_read(drawing, read.table), join)
        rows = join
    return rows


def _joins_hive(statement: Statement) -> list[str]:
    """The Hive of each join clause of `statement`, on one line, in order, as to_hive writes
    them: the joins of the first SELECT its tree holds, which is its own, outside any Derived
    table's."""
    waiting = [statement_tree(statement)]
    while waiting:
        node = waiting.pop(0)
        if node.kind == "Select":
            return [hive_text(join) for join in node.parts.get("joins") or []]
        for part in node.parts.values():
            waiting += [each for each in (part if isinstance(part, list) else [part])
                        if isinstance(each, Node)]
    return []


def _draw_read(drawing: _Drawing, table: Table) -> str:
    """The shape of a table a Statement reads, drawn once: a table, or a Derived table with
    the shapes its rows come from before it."""
    if table._statement is None:
        return _draw_read_name(drawing, table._name)
    for statement, shape_id in drawing.derived:
        if statement is table._statement:
            return shape_id
    if is_unchecked(table):
        derived = drawing.add_shape("derived", table._name, table._statement._text)
        for read in sorted(table._statement._tables):
            drawing.add_arrow(_draw_read_name(drawing, read), derived)
    else:
        derived = drawing.add_shape("derived", table._name, to_hive(table._statement))
        drawing.add_arrow(_draw_rows(drawing, table._statement), derived)
    drawing.derived.append((table._statement, derived))
    return derived


def _draw_read_name(drawing: _Drawing, name: str) -> str:
    """The shape of the table called `name` that a Statement reads, drawn once."""
    if name not in drawing.tables:
        drawing.tables[name] = drawing.add_shape("table", name, "")
    return drawing.tables[name]


# Sizes in the table's drawing on its lineage page, in pixels.
_SHAPE_WIDTH = 190
_SHAPE_HEIGHT = 34
_SHAPE_COLUMN_GAP = 60
_SHAPE_ROW_GAP = 14
_SHAPE_MARGIN = 10

# The CSS of the table's drawing, after html_page's, whose BASE_CSS draws its shapes (.n),
# their names (.l), its arrows (.e) and its frame (.wrap): while the side panel is open, the
# lineage's drawing and the table's sit together beside it.
TABLE_DRAWING_CSS = "body.panel-open .drawings{flex:1 1 0;min-width:0}"

# The script of the table's drawing, after html_page.DRAWING_SCRIPT and html_page.PANEL_SCRIPT,
# whose functions it calls.
TABLE_DRAWING_SCRIPT = """\
// The table drawn as shapes: its shapes answer the mouse as the lineage's boxes do, and a
// click on one, or Enter on one reached with Tab, opens its Hive in the side panel.
const tableDrawing = JSON.parse(document.getElementById('""" + TABLE_DRAWING_ID + """')
  .textContent);
const tableShapes = document.getElementById('shapes');
addMouseHandlers(tableShapes.querySelector('svg'), {
  boxes: tableDrawing.shapes.map(shape => ({id: 'shape-' + shape.id, group: shape.id})),
  arrows: tableDrawing.arrows.map(arrow => ['shape-' + arrow.from, 'shape-' + arrow.to]),
});
addPanelHandlers(tableShapes);"""


def table_drawing_part(drawing: TableDrawing) -> html_page.Part:
    """The section of the table's drawing on its lineage page and in its Markdown twin: an
    entry for each shape, which the side panel shows when the shape is clicked."""
    entries: list[html_page.Piece | html_page.Part] = [html_page.Piece(html_page.TEXT, [
        "Each table it reads, each Derived table, each join and each stack, and below, the "
        "Hive of each. On the page, click a shape to see its Hive."])]
    for shape in drawing.shapes:
        pieces = []
        if shape["kind"] == "python":
            # A Python step has no Hive: its shape holds where the step is.
            pieces.append(html_page.Piece(html_page.TEXT,
                                          [f"Changed in Python: {shape['code']}"]))
        elif shape["code"]:
            pieces.append(html_page.Piece(html_page.HIVE, [str(shape["code"])]))
        else:
            pieces.append(html_page.Piece(html_page.TEXT,
                                          [f"`{shape['name']}`: a table it reads."]))
        if "sources" in shape:
            pieces.append(html_page.Piece(html_page.ITEMS, [
                f"reads `{source}`" for source in shape["sources"]]))
        # A join's name is its clause, such as "JOIN ops.jobs", which says it is a join.
        heading = (f"`{shape['name']}`" if shape["kind"] == "join"
                   else f"{_SHAPE_WORDS[str(shape['kind'])]}: `{shape['name']}`")
        if "write" in shape:
            heading += f", {shape['write']}"
        entries.append(html_page.Part(f"shape-entry-{shape['id']}", 3, heading, pieces))
    return html_page.Part("table-drawing-part", 2, f"Each shape of `{drawing.table}`",
                          entries)


def _shape_places(drawing: TableDrawing) -> dict[str, tuple[int, int]]:
    """Where each shape sits, by its id, as the top left corner of its box: in the column
    after the shapes that lead into it, under the shapes already in that column."""
    column: dict[str, int] = {}
    places = {}
    filled: dict[int, int] = {}
    for shape in drawing.shapes:
        shape_id = str(shape["id"])
        at = _shape_column(shape_id, drawing.arrows, column)
        row = filled.get(at, 0)
        filled[at] = row + 1
        places[shape_id] = (_SHAPE_MARGIN + at * (_SHAPE_WIDTH + _SHAPE_COLUMN_GAP),
                            _SHAPE_MARGIN + row * (_SHAPE_HEIGHT + _SHAPE_ROW_GAP))
    return places


def _shape_column(shape_id: str, arrows: list[dict[str, str]], column: dict[str, int]) -> int:
    """The column of the shape `shape_id`, kept in `column`: the first for a shape no arrow
    leads into, else the one after the last of the shapes that lead into it. A drawing has no
    loop, so this ends."""
    if shape_id not in column:
        before = [_shape_column(arrow["from"], arrows, column)
                  for arrow in arrows if arrow["to"] == shape_id]
        column[shape_id] = max(before, default=-1) + 1
    return column[shape_id]


def table_drawing_html(drawing: TableDrawing) -> str:
    """The table's drawing on its lineage page: a picture of its shapes, each a box as the
    lineage's are, which opens its entry in the side panel; and the drawing itself, held as
    JSON for a script to read."""
    places = _shape_places(drawing)
    pieces = []
    for arrow in drawing.arrows:
        (start_x, start_y), (end_x, end_y) = places[arrow["from"]], places[arrow["to"]]
        middle = _SHAPE_HEIGHT // 2
        pieces.append(f'<path class="e" data-a="shape-{arrow["from"]}" '
                      f'data-b="shape-{arrow["to"]}" d="M{start_x + _SHAPE_WIDTH},'
                      f'{start_y + middle} L{end_x},{end_y + middle}"/>')
    for shape in drawing.shapes:
        x, y = places[str(shape["id"])]
        kind = html.escape(str(shape["kind"]))
        pieces.append(f'<g class="n {kind}" id="shape-{shape["id"]}" tabindex="0" '
                      f'role="button" data-parts="" data-entry="shape-entry-{shape["id"]}">'
                      f'<rect x="{x}" y="{y}" width="{_SHAPE_WIDTH}" height="{_SHAPE_HEIGHT}" '
                      f'rx="4"/><text class="l" x="{x + 8}" y="{y + 21}">'
                      f"{html.escape(shortened(str(shape['name']), 26))}</text>"
                      f"<title>{html.escape(str(shape['name']))}</title></g>")
    width = max(x for x, _ in places.values()) + _SHAPE_WIDTH + _SHAPE_MARGIN
    height = max(y for _, y in places.values()) + _SHAPE_HEIGHT + _SHAPE_MARGIN
    return (f'<h2>{html.escape(drawing.table)} drawn as shapes</h2>'
            f'<div class="wrap" id="shapes"><svg viewBox="0 0 {width} {height}">'
            f'{"".join(pieces)}</svg></div>'
            f'<script type="application/json" id="{TABLE_DRAWING_ID}">'
            f"{html_page.script_json(drawing._asdict())}</script>")


# --- Naming and placing the files ------------------------------------------------------------


def scripts_commit(folder: Path) -> str:
    """The commit checked out in the git repository holding `folder`: your scripts' commit.

    It is read straight from the .git folder, so no git program is needed. Uncommitted edits
    don't show in it. It is "nogit" when the folder isn't in a repository.
    """
    try:
        for place in [folder, *folder.parents]:
            dot = place / ".git"
            if dot.is_dir() or dot.is_file():
                return _checked_out_commit(place, dot)
    except (OSError, IndexError):
        return "nogit"
    return "nogit"


def _checked_out_commit(place: Path, dot: Path) -> str:
    """The short commit checked out in the repository at `place`, whose .git is `dot`."""
    gitdir = dot
    if dot.is_file():  # a worktree or submodule: .git names the real folder
        gitdir = (place / dot.read_text(encoding="utf-8").split(":", 1)[1].strip()).resolve()
    head = (gitdir / "HEAD").read_text(encoding="utf-8").strip()
    if not head.startswith("ref:"):
        return head[:7]  # a detached HEAD is the commit itself
    ref = head[4:].strip()
    common = gitdir
    if (gitdir / "commondir").exists():
        common = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
    for base in (gitdir, common):
        if (base / ref).is_file():
            return (base / ref).read_text(encoding="utf-8").strip()[:7]
    packed = common / "packed-refs"
    if packed.exists():
        for line in packed.read_text(encoding="utf-8").splitlines():
            if line.endswith(" " + ref):
                return line[:7]
    return "nocommits"


def calling_file(frame: FrameType) -> Path | None:
    """The script or notebook that called export_lineage, if it can be told."""
    return file_of(frame.f_code.co_filename)


def file_of(filename: str) -> Path | None:
    """The script or notebook that Python code comes from, by the file name Python gives it:
    code run in a notebook's cell is named by the notebook, if it can be told."""
    if filename.startswith("<") or "ipykernel" in filename:
        notebook = os.environ.get("JPY_SESSION_NAME")
        return Path(notebook) if notebook else None
    return Path(filename)


def statement_names(statements: list[Statement | UncheckedStatement | PythonStep],
                    frame: FrameType) -> list[str]:
    """The caller's variable name for each Statement, found by identity: one with none is
    "statement", or "statement_2" by its place when several are passed."""
    names = []
    for position, s in enumerate(statements, start=1):
        name = name_in(frame, s)
        if not name:
            name = "statement" if len(statements) == 1 else f"statement_{position}"
        names.append(name)
    return names


def _lineage_name_part(text: str) -> str:
    """Text as a part of a lineage file's name: each character but a letter, digit, _ or -
    becomes _."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", text)


def default_path(caller: Path | None, commit: str, names: list[str],
                 when: datetime.datetime) -> Path:
    """lineage/{time}_{commit}_lineage_{file}_{names}.html, beside the calling file."""
    stem = caller.stem if caller is not None else "notebook"
    statements = "__".join(_lineage_name_part(name) for name in names)
    name = (f"{when.strftime(unchecked.TIME_IN_A_NAME)}_{commit}_lineage_"
            f"{_lineage_name_part(stem)}_{statements}.html")
    return caller_folder(caller) / "lineage" / name


def _table_folder_path(statements: list[Statement | UncheckedStatement | PythonStep],
                       caller: Path | None,
                       when: datetime.datetime) -> Path | None:
    """Inside a Project, the Table folder's lineage/{time}-{db}__{table}.html for the
    Statements, or None: the folder of the one Saved table they all write, or else of the
    table of the Table folder you're working in, when one of them writes it."""
    here = caller_folder(caller)
    project = project_folder(here) or project_folder(Path.cwd())
    if project is None:
        return None
    written = set()
    for s in statements:
        for name in tables_written(s):
            if "." in name:
                written.add(table_stem(name))
    if len(written) == 1:
        chosen = written
    else:
        working = {folder.name for folder in (here, Path.cwd())
                   if folder.parent == project / "tables"}
        chosen = working & written
    if len(chosen) != 1:
        return None
    stem = chosen.pop()
    folder = project / "tables" / stem
    if not folder.is_dir():
        return None
    return folder / "lineage" / f"{when.strftime(unchecked.TIME_IN_A_NAME)}-{stem}.html"


def caller_folder(caller: Path | None) -> Path:
    """The calling file's folder. A notebook's kernel starts in the notebook's own folder."""
    if caller is not None and caller.is_absolute():
        return caller.parent
    return Path.cwd()


def _statements_and_settings(statements: tuple[object, ...]
                             ) -> tuple[list[Statement | UncheckedStatement | PythonStep],
                                        list[SessionSettings]]:
    """The Statements passed to export_lineage, each once, and the Session settings passed
    with them; anything else is refused."""
    if not statements:
        refuse(
            what="export_lineage() was given no Statement.",
            why="It draws where each column of a Statement comes from.",
            fix="Pass one or more Statements, such as export_lineage(weekly).",
        )
    found, settings, admin = [], [], []
    for s in statements:
        if kinds.kind(s) == kinds.SETTINGS:
            settings.append(s)
            continue
        if kinds.kind(s) == kinds.ADMIN:
            # An Admin statement changes a table, or copies its rows whole: left out.
            admin.append(s)
            continue
        if kinds.kind(s) not in (kinds.READ, kinds.WRITE, kinds.UNCHECKED, kinds.PYTHON):
            refuse(
                what=f"export_lineage was given {s!r}, which isn't a Statement that reads a "
                "table.",
                why="It draws the lineage of Statements made by statement(...).",
                fix="Pass the Statement itself; for a derived(...) table, pass the Statement "
                "that reads it.",
                given=s, call="export_lineage",
            )
        if not any(s is seen for seen in found):
            found.append(s)
    if not found and admin:
        refuse(
            what="export_lineage was given only Admin statements, and no Statement that reads "
            "a table.",
            why="It draws where each column of a Statement comes from, and an Admin statement, "
            "from the admin module, changes a table's definition or its partitions, or, in the "
            "move, copies a table's rows whole into a copy of it, column for column, so it "
            "is left out: it makes no column from another.",
            fix="Pass the Statements that read and write your tables, such as a pipeline's "
            "steps; the Admin log keeps each Admin statement run.",
            error=ValueError,
        )
    if not found:
        refuse(
            what="export_lineage was given only Session settings, and no Statement.",
            why="It draws where each column of a Statement comes from, and Session settings "
            "move no data; it writes them at the foot of both its files, under the Statements.",
            fix='Pass them with the Statements they are sent before, as in '
            'export_lineage(hive_settings("map_joins"), weekly).',
        )
    return found, settings


def _html_path(to: str | os.PathLike[str]) -> Path:
    """The to= path, refused unless it names an .html file."""
    path = Path(to)
    if path.suffix.lower() != ".html":
        refuse(
            what=f"export_lineage(..., to={str(to)!r}): to= must name an .html file.",
            why="It names the HTML page; the Markdown twin goes beside it, ending in .md.",
            fix='Write it like to="lineage/weekly.html", or leave to= out for a generated '
            "name.",
            error=ValueError,
        )
    return path


def export_lineage(*statements: Statement | SessionSettings | UncheckedStatement | PythonStep,
                   to: str | Path | None = None) -> tuple[Path, Path]:
    """Write where each column comes from, as an HTML page and a Markdown twin.

    >>> runs_per_team = statement(
    ...     SELECT(jobs.team, AS(count_rows(), "runs")),
    ...     FROM(job_runs),
    ...     JOIN(jobs, ON=equals(jobs.job_id, job_runs.job_id)),
    ...     WHERE(last_n_days(job_runs.dt, 2)),
    ...     GROUP_BY(jobs.team),
    ... )
    >>> html_file, markdown_file = export_lineage(runs_per_team)
    >>> html_file.parent.name, html_file.name
    ('lineage', '..._lineage_notebook_runs_per_team.html')
    >>> markdown_file.name
    '..._lineage_notebook_runs_per_team.md'

    The HTML draws every step: the table columns, each Derived table and the outputs, with
    the conditions (WHERE, JOIN's ON=, HAVING, LIMIT) as dashed boxes. Click a box, or Tab
    to it and press Enter, to light up every box that feeds it and every box it feeds, and to
    open a panel on the right, holding its Statement's section: its Hive, whole, with a Copy
    button; the tables it reads and writes; its Run values and the Session settings sent
    before it; and, for a calculated column, how it is calculated and the rows that count.
    Escape, or a click on empty space, closes it. Controls expand, collapse or hide each
    table, and switch to a grouped flowchart. The Markdown file holds every Statement's
    section in turn, as text, with no drawing. Pass several Statements and
    the drawing follows each Saved table from the Statement that writes it to the ones that
    read it. An Unchecked statement and a Python step (help(python_step)) are each drawn as
    one step it can't see inside, with a section of their own.

    The files go in a lineage/ folder beside your script or notebook, named by the time,
    your scripts' git commit, the file and the Statement's variable, such as
    lineage/20260925-143000_1a2b3c4_lineage_weekly_report_runs_per_team.html. A
    Saved table's own lineage(), as job_days.lineage(), writes its page beside the table's
    file. to= names the HTML file instead. It returns the two paths, HTML first.
    """
    statements, settings = _statements_and_settings(statements)
    frame = inspect.currentframe().f_back
    when = unchecked.now()
    names = statement_names(statements, frame)
    caller = calling_file(frame)
    commit = scripts_commit(caller_folder(caller))
    if to is not None:
        html_path = _html_path(to)
    else:
        html_path = (_table_folder_path(statements, caller, when)
                     or default_path(caller, commit, names, when))
    ordered = in_order(list(zip(statements, names)))
    title = ", ".join(name for _, name in ordered)
    footer = lineage_footer(when, commit, settings)
    # The Session settings passed are sent before all the Statements, so before each.
    return write_lineage(ordered, title, html_path, footer, [settings] * len(ordered))


def write_lineage(ordered: list[tuple[Statement | UncheckedStatement | PythonStep, str]],
                  title: str, html_path: Path, footer: str,
                  settings: list[list[SessionSettings]],
                  made_by: str = "export_lineage") -> tuple[Path, Path]:
    """Write the lineage of Statements already in order, each with its name, as the HTML page
    at `html_path` and its Markdown twin beside it, ending in .md, each titled `title` and
    ending with `footer`: the two paths, HTML first. `settings` gives the Session settings
    sent before each Statement, in the same order. `made_by` names the call that writes with it:
    export_lineage, or a Saved table's lineage(). For lineage(), `title` is the table's name,
    and the page and its Markdown twin also show the table drawn as shapes, as
    table_drawing gives them."""
    markdown_path = html_path.with_suffix(".md")
    graph = build_graph(ordered)
    parts = report(graph, ordered, settings)
    drawing = None
    if _is_a_tables_lineage(made_by):
        drawing = table_drawing(title, ordered)
        parts.append(table_drawing_part(drawing))
    about = about_lines(made_by)
    markdown = to_markdown(parts, title, about, footer)
    page = to_html(graph, parts, title, about, markdown_path.name, footer, drawing)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")
    html_path.write_text(page, encoding="utf-8")
    return html_path, markdown_path


def _is_a_tables_lineage(made_by: str) -> bool:
    """Whether the lineage `made_by` names is a Saved table's own, from its file's lineage(),
    such as "team_minutes.lineage()": the one lineage of a single table's writes. A saved_tables
    SavedTable names itself so, and passes nothing else that says it."""
    return made_by.endswith(".lineage()")


def _version() -> str:
    """The Toolbox version a lineage's footer names."""
    from .. import VERSION

    return VERSION


def lineage_footer(when: datetime.datetime, commit: str, settings: list[SessionSettings],
                   made_by: str = "export_lineage") -> str:
    """The line both files end with: what made them and when, from which commit, with which
    Toolbox, and each Session settings passed with the Statements: its names, and the SET
    lines it sends."""
    text = (f"Made by {made_by} on {when:%Y-%m-%d %H:%M}, from your scripts at commit "
            f"{commit}, with {_version()}.")
    for each in settings:
        text += (f" Session settings sent before these Statements, one line at a time "
                 f"({' and '.join(each._names)}): {' | '.join(each._lines)}.")
    return text


# The HTML page, built by to_html from the page module, html_page.py, with these pieces of its
# own. Each is an ordinary Python string, so a backslash in it is written twice, and a
# backslash at a line's end joins it to the next: a long line is split here only.

# The page's own CSS, after the page module's: the controls, the Grouped flowchart's groups,
# the dotted arrows and what the page says under its title. A colour is named only by its
# token, as var(--name).
CSS = """\
#controls{display:none;padding:8px 16px;border-bottom:1px solid var(--faint-rule);gap:18px;\
flex-wrap:wrap;align-items:center}
#controls label{white-space:nowrap} #controls details{position:relative}
#groups{position:absolute;z-index:2;background:var(--page);border:1px solid var(--menu-edge);\
padding:8px 10px;box-shadow:0 2px 8px var(--shadow);min-width:260px}
#groups div{display:flex;justify-content:space-between;gap:10px;margin:3px 0}
.collapsed rect{stroke-width:2}
.grp rect{fill:var(--group);stroke:var(--group-edge)} .grp.table rect{fill:var(--table-group)}\
 .grp.derived rect{fill:var(--derived-group)} .grp.output rect{fill:var(--output-group)}
.grp.condition rect{fill:var(--condition-group);stroke-dasharray:5 4}\
 .grp text{font:600 12px system-ui,sans-serif;fill:var(--group-label)}
.e.filters{stroke:var(--filters-arrow)} .flabel{font-size:10px;fill:var(--filters-label)}
.e.rows{stroke-dasharray:3 3;stroke:var(--rows-arrow)}
summary{cursor:pointer}
header p{margin:0 0 8px;max-width:72em}"""

# The legend under the title: each kind of box, by its class in html_page.KINDS, then what the
# arrows mean and what the mouse does.
LEGEND = [
    ("table", "table column"),
    ("derived", "Derived table column"),
    ("output", "output column"),
    ("condition", "condition"),
    ("unchecked", f"{UNCHECKED} Unchecked statement: Hive written by hand, not checked"),
    ("python", "Python step: changed in Python, saved by your own call or, given rows=, by a "
               "Scheduled run"),
    (None, 'solid arrow: carries a value · dotted: a column read by a condition, or a '
           'condition deciding which rows count ("filters") · click a box, or Tab to it and '
           "press Enter, to light up what feeds it and what it feeds and open its panel · "
           "Escape closes it · scroll zooms, drag pans"),
]

# The controls above the drawing, hidden until the script shows them.
CONTROLS = """\
<div id="controls">
  <label>View <select id="view"><option value="graph">Graph</option><option value="flow">\
Grouped flowchart</option></select></label>
  <label>Tables <select data-kind="table"></select></label>
  <label>Derived tables <select data-kind="derived"></select></label>
  <label>Outputs <select data-kind="output"></select></label>
  <label><input type="checkbox" id="conditions" checked> Conditions</label>
  <details><summary>Each group</summary><div id="groups"></div></details>
</div>"""

# The page's own script, after html_page.DRAWING_SCRIPT and html_page.PANEL_SCRIPT, whose
# functions it calls. to_html fills in its one marker, __DATA__.
SCRIPT = """\
// This script draws the lineage as an SVG picture, and makes the controls and the mouse work.
// It is plain JavaScript that any browser runs, with nothing to install or download. The
// page module's drawing script, before it, zooms, pans and lights up a path, and its panel
// script opens the panel of the box clicked.

// Everything to draw, filled in by Python: the boxes, the arrows between them, and the groups
// the boxes sit in (a table, a Derived table or a Statement's outputs).
const graph = __DATA__;

// Sizes in the drawing, in pixels.
const BOX_WIDTH = 250;
const COLUMN_GAP = 80;  // between two columns of boxes
const BOX_GAP = 14;  // between two boxes in one column
const LINE_HEIGHT = 15;  // one line of text in a box
const GROUP_PADDING = 12;  // around the boxes inside a group, in the Grouped flowchart
const GROUP_HEADING = 26;  // room for a group's name above its boxes
const GROUP_GAP = 24;  // between two groups in one column

// How each kind of group can be shown. Outputs can be collapsed, but not hidden.
const MODES_BY_KIND = {
  table: ['expanded', 'collapsed', 'hidden'],
  derived: ['expanded', 'collapsed', 'hidden'],
  output: ['expanded', 'collapsed'],
};

// What the reader has chosen: the Graph or the Grouped flowchart ('graph' or 'flow'), each
// group's mode, and whether the conditions show.
const state = {view: 'graph', groupMode: {}, conditions: true};

// Each box, looked up by its id.
const boxById = indexBy(graph.boxes, box => box.id);

// Start from the settings saved in the page's address (after the ?), so a link opens the page
// as it was left. Any group the address doesn't mention starts expanded.
function readSettingsFromAddress() {
  graph.groups.forEach(group => {
    state.groupMode[group.name] = 'expanded';
  });
  const settings = new URLSearchParams(location.search);
  graph.groups.forEach(group => {
    const mode = settings.get('g:' + group.name);
    if (MODES_BY_KIND[group.kind].includes(mode)) {
      state.groupMode[group.name] = mode;
    }
  });
  if (settings.get('view') === 'flow') {
    state.view = 'flow';
  }
  if (settings.get('conditions') === 'off') {
    state.conditions = false;
  }
}

// Save the settings in the page's address, so reloading the page or sharing its link keeps
// them. Only settings that differ from where the page starts are written.
function saveSettingsInAddress() {
  const settings = new URLSearchParams();
  if (state.view !== 'graph') {
    settings.set('view', state.view);
  }
  Object.entries(state.groupMode).forEach(([name, mode]) => {
    if (mode !== 'expanded') {
      settings.set('g:' + name, mode);
    }
  });
  if (!state.conditions) {
    settings.set('conditions', 'off');
  }
  try {
    const address = settings.toString() ? '?' + settings.toString() : location.pathname;
    history.replaceState(null, '', address);
  } catch (error) {
    // A browser may refuse to change the address, as for some pages opened from a file. The
    // drawing still works; only the settings aren't kept.
  }
}

// --- Which boxes and arrows to draw -------------------------------------------------------

// The id of the box drawn in a box's place: its own id; its group's id when the group is
// collapsed; 'skip' when the group is hidden; or null for a condition while conditions are off.
function drawnAs(box) {
  if (box.kind === 'condition') {
    return state.conditions ? box.id : null;
  }
  const mode = state.groupMode[box.group];
  if (mode === 'expanded') {
    return box.id;
  }
  if (mode === 'collapsed') {
    return 'group:' + box.group;
  }
  return 'skip';
}

// The kind of the one arrow drawn for two arrows in a row, when the box between them is
// hidden: 'value' if both carry a value, otherwise 'rows'.
function joinedArrowKind(first, second) {
  if (first === 'value' && second === 'value') {
    return 'value';
  }
  return 'rows';
}

// The boxes and arrows to draw now, after collapsing, hiding and switching off conditions. A
// collapsed group is drawn as one box, and arrows through a hidden box are joined around it.
function visibleGraph() {
  // For each box, the arrows coming into it, as [source id, arrow kind].
  const arrowsInto = {};
  graph.arrows.forEach(([source, target, kind]) => {
    if (!arrowsInto[target]) {
      arrowsInto[target] = [];
    }
    arrowsInto[target].push([source, kind]);
  });

  // Where an arrow really starts, as a list of [box id, arrow kind]. When the box it starts
  // from is hidden, it goes on back through the arrows into that box, joining their kinds.
  // A condition switched off is returned as it is, and the caller leaves its arrow out.
  // `visited` holds the boxes already passed, so a loop of arrows can't go round forever.
  function drawnStarts(id, kind, visited) {
    if (visited.has(id)) {
      return [];
    }
    visited.add(id);
    if (drawnAs(boxById[id]) !== 'skip') {
      return [[id, kind]];
    }
    let starts = [];
    (arrowsInto[id] || []).forEach(([source, sourceKind]) => {
      starts = starts.concat(drawnStarts(source, joinedArrowKind(kind, sourceKind), visited));
    });
    return starts;
  }

  const drawnBoxes = {};
  graph.boxes.forEach(box => {
    const drawnId = drawnAs(box);
    if (!drawnId || drawnId === 'skip') {
      return;
    }
    if (drawnId === box.id) {
      drawnBoxes[drawnId] = {
        id: drawnId,
        kind: box.kind,
        group: box.kind === 'condition' ? 'filters on ' + box.group : box.group,
        lines: box.lines,
        title: box.title,
        parts: box.parts,
        entry: box.entry,
      };
    } else if (!drawnBoxes[drawnId]) {
      // The first box met in a collapsed group makes the one box that stands for the group.
      const columnCount = graph.boxes.filter(
        other => other.group === box.group && other.kind !== 'condition').length;
      drawnBoxes[drawnId] = {
        id: drawnId,
        kind: box.kind + ' collapsed',
        group: box.group,
        lines: [box.group, columnCount + ' columns, collapsed'],
        title: box.group,
        parts: box.parts,
        entry: '',
      };
    }
  });

  // One arrow for each pair of drawn boxes: the first one found, unless a later one carries a
  // value, which takes its place.
  const drawnArrows = new Map();
  graph.arrows.forEach(([source, target, kind]) => {
    const drawnTarget = drawnAs(boxById[target]);
    if (!drawnTarget || drawnTarget === 'skip') {
      return;
    }
    drawnStarts(source, kind, new Set()).forEach(([start, startKind]) => {
      const drawnSource = drawnAs(boxById[start]);
      if (!drawnSource || drawnSource === 'skip' || drawnSource === drawnTarget) {
        return;
      }
      const pair = drawnSource + '>' + drawnTarget;
      if (!drawnArrows.has(pair) || startKind === 'value') {
        drawnArrows.set(pair, [drawnSource, drawnTarget, startKind]);
      }
    });
  });
  return {boxes: Object.values(drawnBoxes), arrows: Array.from(drawnArrows.values())};
}

// --- Where each box goes ------------------------------------------------------------------

// A box's height: room for each of its lines of text, plus 10 pixels of padding.
function boxHeight(box) {
  return 10 + LINE_HEIGHT * box.lines.length;
}

// Each drawn box's height, looked up by its id.
function boxHeights(boxes) {
  const heights = {};
  boxes.forEach(box => {
    heights[box.id] = boxHeight(box);
  });
  return heights;
}

""" + html_page.COLUMN_NUMBERS_SCRIPT + """\
// Where each box goes in the Graph. Each box sits one column right of its furthest source,
// and an output that feeds nothing sits in the last column. Then the boxes in each column are
// reordered, to sit level with the boxes they are linked to, so fewer arrows cross.
function graphLayout(visible) {
  const neighbours = neighboursOf(visible);
  const boxIds = visible.boxes.map(box => box.id);
  const columnOf = columnNumbers(boxIds, id => neighbours.sources[id]);
  const lastColumn = Math.max(0, ...Object.values(columnOf));
  visible.boxes.forEach(box => {
    if (box.kind.startsWith('output') && !neighbours.targets[box.id].length) {
      columnOf[box.id] = lastColumn;
    }
  });

  // The ids in each column, from top to bottom.
  const columns = [];
  for (let number = 0; number <= lastColumn; number++) {
    columns.push(visible.boxes.filter(box => columnOf[box.id] === number).map(box => box.id));
  }

  // Make 8 sweeps across the columns, right, then left, and so on, reordering each column
  // but the first one a sweep starts from. Sweeping right, each box moves to the average
  // place of its sources; sweeping left, of its targets.
  for (let sweep = 0; sweep < 8; sweep++) {
    const sweepingRight = sweep % 2 === 0;
    const linked = sweepingRight ? neighbours.sources : neighbours.targets;
    const place = {};  // each box's place in its column, 0 at the top
    columns.forEach(ids => {
      ids.forEach((id, number) => {
        place[id] = number;
      });
    });
    // The average place of the boxes linked to a box, or its own place if there are none.
    const averagePlace = id => {
      if (!linked[id].length) {
        return place[id];
      }
      return linked[id].reduce((total, other) => total + place[other], 0) / linked[id].length;
    };
    const reorder = number => {
      columns[number].sort((a, b) => averagePlace(a) - averagePlace(b));
      columns[number].forEach((id, newPlace) => {
        place[id] = newPlace;
      });
    };
    if (sweepingRight) {
      for (let number = 1; number < columns.length; number++) {
        reorder(number);
      }
    } else {
      for (let number = columns.length - 2; number >= 0; number--) {
        reorder(number);
      }
    }
  }

  const heights = boxHeights(visible.boxes);
  const positions = {};  // each box's top-left corner, as [x, y]
  columns.forEach((ids, number) => {
    let y = 0;
    ids.forEach(id => {
      positions[id] = [number * (BOX_WIDTH + COLUMN_GAP), y];
      y += heights[id] + BOX_GAP;
    });
  });
  const columnHeights = columns.map(
    inColumn => inColumn.reduce((total, id) => total + heights[id] + BOX_GAP, 0));
  return {
    positions: positions,
    heights: heights,
    width: columns.length * (BOX_WIDTH + COLUMN_GAP) - COLUMN_GAP,
    height: Math.max(0, ...columnHeights),
  };
}

// Where each group and box goes in the Grouped flowchart. Each table, Derived table, Statement
// and its filters is a labelled group. A group sits one column right of the furthest group
// feeding it, and an output group that feeds nothing sits in the last column.
function flowchartLayout(visible) {
  const visibleBoxById = indexBy(visible.boxes, box => box.id);
  const heights = boxHeights(visible.boxes);
  const neighbours = neighboursOf(visible);

  // Each group, with the ids of its boxes.
  const groups = {};
  visible.boxes.forEach(box => {
    if (!groups[box.group]) {
      groups[box.group] = {name: box.group, kind: box.kind.split(' ')[0], boxes: []};
    }
    groups[box.group].boxes.push(box.id);
  });

  // For each group, the groups with an arrow into it, and the groups it has an arrow into.
  const groupsFeeding = {};
  const groupsFed = {};
  Object.keys(groups).forEach(name => {
    groupsFeeding[name] = new Set();
    groupsFed[name] = new Set();
  });
  visible.arrows.forEach(([source, target]) => {
    const sourceGroup = visibleBoxById[source].group;
    const targetGroup = visibleBoxById[target].group;
    if (sourceGroup !== targetGroup) {
      groupsFeeding[targetGroup].add(sourceGroup);
      groupsFed[sourceGroup].add(targetGroup);
    }
  });

  const columnOf = columnNumbers(Object.keys(groups), name => Array.from(groupsFeeding[name]));
  const lastColumn = Math.max(0, ...Object.values(columnOf));
  Object.values(groups).forEach(group => {
    if (group.kind === 'output' && !groupsFed[group.name].size) {
      columnOf[group.name] = lastColumn;
    }
  });

  // The average y (distance down the page) of the middles of the boxes in `ids` placed so
  // far. When none is placed yet it is far below everything (1e9), so those boxes sort last.
  function averageMiddle(ids, middles) {
    const placed = ids.map(id => middles[id]).filter(middle => middle !== undefined);
    if (!placed.length) {
      return 1e9;
    }
    return placed.reduce((total, middle) => total + middle, 0) / placed.length;
  }

  // Place every group and its boxes, column by column. In each column, a group's boxes are
  // sorted by where their sources sit, and the groups by where all their boxes' sources sit,
  // so each sits level with what feeds it. It returns each box's top-left corner, each
  // group's frame, and the y of each box's middle.
  function placeGroups() {
    const middles = {};
    const positions = {};
    const frames = [];
    for (let number = 0; number <= lastColumn; number++) {
      const inColumn = Object.values(groups).filter(group => columnOf[group.name] === number);
      inColumn.forEach(group => {
        group.boxes.sort((a, b) => averageMiddle(neighbours.sources[a], middles)
          - averageMiddle(neighbours.sources[b], middles));
        let allSources = [];
        group.boxes.forEach(id => {
          allSources = allSources.concat(neighbours.sources[id]);
        });
        group.sortKey = averageMiddle(allSources, middles);
      });
      inColumn.sort((a, b) => a.sortKey - b.sortKey);
      const x = number * (BOX_WIDTH + 2 * GROUP_PADDING + COLUMN_GAP);
      let top = 0;
      inColumn.forEach(group => {
        let y = top + GROUP_HEADING;
        group.boxes.forEach(id => {
          positions[id] = [x + GROUP_PADDING, y];
          middles[id] = y + heights[id] / 2;
          y += heights[id] + BOX_GAP;
        });
        frames.push({
          name: group.name,
          kind: group.kind,
          x: x,
          y: top,
          width: BOX_WIDTH + 2 * GROUP_PADDING,
          height: y - BOX_GAP + GROUP_PADDING - top,
        });
        top = y - BOX_GAP + GROUP_PADDING + GROUP_GAP;
      });
    }
    return {positions: positions, frames: frames, middles: middles};
  }

  let placed = placeGroups();
  // The first column has no sources to sort by, so sort its boxes by the boxes they feed, now
  // those are placed, and place everything again.
  Object.values(groups).filter(group => columnOf[group.name] === 0).forEach(group => {
    group.boxes.sort((a, b) => averageMiddle(neighbours.targets[a], placed.middles)
      - averageMiddle(neighbours.targets[b], placed.middles));
  });
  placed = placeGroups();
  return {
    positions: placed.positions,
    frames: placed.frames,
    heights: heights,
    width: (lastColumn + 1) * (BOX_WIDTH + 2 * GROUP_PADDING + COLUMN_GAP) - COLUMN_GAP,
    height: Math.max(0, ...placed.frames.map(frame => frame.y + frame.height)),
  };
}

// --- The SVG ------------------------------------------------------------------------------

// The SVG for one box: its rectangle, its lines of text (the first in bold), and a tooltip
// with its full name and its Hive or type. Tab reaches it, and data-parts and data-entry name
// what its panel shows.
function boxSvg(box, x, y, height) {
  const lines = box.lines.map((line, number) => {
    const bold = number ? '' : ' class="l"';
    // How many characters fit across the box: fewer on the first line, which is bold.
    const text = escapeHtml(shortened(line, number ? 38 : 34));
    // 8 pixels in from the box's left edge; the first line's baseline 17 pixels down.
    return `<text x="8" y="${17 + number * LINE_HEIGHT}"${bold}>${text}</text>`;
  });
  return `<g class="n ${box.kind}" id="${box.id}" tabindex="0" role="button" `
    + `data-parts="${box.parts.join(' ')}" data-entry="${box.entry}" `
    + `transform="translate(${x},${y})">`
    + `<rect width="${BOX_WIDTH}" height="${height}" rx="4"/>`
    + lines.join('')
    + `<title>${escapeHtml(box.title)}</title></g>`;
}

// An SVG path from (startX, startY) to (endX, endY) that bends smoothly, leaving and arriving
// level.
function curve(startX, startY, endX, endY) {
  const middleX = (startX + endX) / 2;
  return `M${startX},${startY} C${middleX},${startY} ${middleX},${endY} ${endX},${endY}`;
}

// The SVG for one arrow between two boxes. data-a and data-b hold the ids of the boxes at its
// two ends, for lighting up a path.
function arrowSvg(source, target, kind, startX, startY, endX, endY) {
  return `<path class="e ${kind}" data-a="${source}" data-b="${target}" `
    + `d="${curve(startX, startY, endX, endY)}"/>`;
}

// The SVG pieces of the Graph, and its size. An arrow leaves the middle of a box's right side
// and arrives at the middle of the next box's left side.
function renderGraph(visible) {
  const layout = graphLayout(visible);
  const parts = [];
  visible.arrows.forEach(([source, target, kind]) => {
    const [sourceX, sourceY] = layout.positions[source];
    const [targetX, targetY] = layout.positions[target];
    const startX = sourceX + BOX_WIDTH;
    const startY = sourceY + layout.heights[source] / 2;
    const endY = targetY + layout.heights[target] / 2;
    parts.push(arrowSvg(source, target, kind, startX, startY, targetX, endY));
  });
  visible.boxes.forEach(box => {
    const [x, y] = layout.positions[box.id];
    parts.push(boxSvg(box, x, y, layout.heights[box.id]));
  });
  return {parts: parts, width: layout.width, height: layout.height};
}

// The SVG pieces of the Grouped flowchart, and its size. A condition's arrow points once at
// the group it filters, not at each box in it.
function renderFlowchart(visible) {
  const layout = flowchartLayout(visible);
  const visibleBoxById = indexBy(visible.boxes, box => box.id);
  const parts = [];
  layout.frames.forEach(frame => {
    parts.push(`<g class="grp ${frame.kind}">`
      + `<rect x="${frame.x}" y="${frame.y}" `
      + `width="${frame.width}" height="${frame.height}" rx="8"/>`
      + `<text x="${frame.x + 10}" y="${frame.y + 17}">${escapeHtml(frame.name)}</text></g>`);
  });
  const frameByName = indexBy(layout.frames, frame => frame.name);
  const filterArrowsDrawn = new Set();  // "condition>group" for each filters arrow drawn
  visible.arrows.forEach(([source, target, kind]) => {
    const [sourceX, sourceY] = layout.positions[source];
    const startX = sourceX + BOX_WIDTH;
    const startY = sourceY + layout.heights[source] / 2;
    if (visibleBoxById[source].kind === 'condition') {
      const frame = frameByName[visibleBoxById[target].group];
      const drawnKey = source + '>' + frame.name;
      if (!filterArrowsDrawn.has(drawnKey)) {
        filterArrowsDrawn.add(drawnKey);
        const endY = frame.y + frame.height / 2;
        // data-g names the group at the arrow's end, for lighting up a path.
        const groupName = escapeHtml(frame.name);
        parts.push(`<path class="e rows filters" data-a="${source}" data-g="${groupName}" `
          + `d="${curve(startX, startY, frame.x, endY)}"/>`
          + `<text class="flabel" x="${frame.x - 44}" y="${endY - 4}">filters</text>`);
      }
    } else {
      const [targetX, targetY] = layout.positions[target];
      const endY = targetY + layout.heights[target] / 2;
      parts.push(arrowSvg(source, target, kind, startX, startY, targetX, endY));
    }
  });
  visible.boxes.forEach(box => {
    const [x, y] = layout.positions[box.id];
    parts.push(boxSvg(box, x, y, layout.heights[box.id]));
  });
  return {parts: parts, width: layout.width, height: layout.height};
}

// --- Drawing -----------------------------------------------------------------------------

// Draw the page again from `state`: the picture, the address and the controls. Every control
// calls this after it changes `state`.
function draw() {
  const visible = visibleGraph();
  const drawing = state.view === 'flow' ? renderFlowchart(visible) : renderGraph(visible);
  // A 10-pixel margin all round, and the picture never shrunk below 80% of its full size.
  const viewBox = `-10 -10 ${drawing.width + 20} ${drawing.height + 20}`;
  document.getElementById('graph').innerHTML = `<svg viewBox="${viewBox}">`
    + `${drawing.parts.join('')}</svg>`;
  const svg = document.querySelector('#graph svg');
  svg.style.minWidth = `${Math.round(drawing.width * 0.8)}px`;
  svg.style.aspectRatio = `${drawing.width + 20}/${drawing.height + 20}`;
  addMouseHandlers(svg, visible);
  saveSettingsInAddress();
  syncControls();
}

// --- The controls -------------------------------------------------------------------------

// The choices of a menu that sets how a group of this kind is shown.
function modeOptions(kind) {
  return MODES_BY_KIND[kind].map(mode => `<option value="${mode}">${mode}</option>`).join('');
}

// Fill in the controls, and say what each does when it changes. The Tables, Derived tables
// and Outputs menus set every group of their kind at once; "Each group" sets one at a time.
function setUpControls() {
  document.querySelectorAll('#controls select[data-kind]').forEach(menu => {
    const kind = menu.dataset.kind;
    if (!graph.groups.some(group => group.kind === kind)) {
      menu.parentElement.style.display = 'none';  // no group of this kind to set
    } else {
      // "mixed" shows when the groups of this kind are set differently; it can't be picked.
      menu.innerHTML = '<option value="mixed" disabled>mixed</option>' + modeOptions(kind);
      menu.onchange = () => {
        graph.groups.filter(group => group.kind === kind).forEach(group => {
          state.groupMode[group.name] = menu.value;
        });
        draw();
      };
    }
  });
  document.getElementById('groups').innerHTML = graph.groups.map(group => {
    const name = escapeHtml(group.name);
    const menu = `<select data-group="${name}">${modeOptions(group.kind)}</select>`;
    return `<div><span>${name}</span>${menu}</div>`;
  }).join('');
  document.querySelectorAll('#groups select').forEach(menu => {
    menu.onchange = () => {
      state.groupMode[menu.dataset.group] = menu.value;
      draw();
    };
  });
  document.getElementById('view').onchange = event => {
    state.view = event.target.value;
    draw();
  };
  document.getElementById('conditions').onchange = event => {
    state.conditions = event.target.checked;
    draw();
  };
}

// Make every control show the current settings.
function syncControls() {
  document.querySelectorAll('#controls select[data-kind]').forEach(menu => {
    const ofKind = graph.groups.filter(group => group.kind === menu.dataset.kind);
    const modes = new Set(ofKind.map(group => state.groupMode[group.name]));
    menu.value = modes.size === 1 ? Array.from(modes)[0] : 'mixed';
  });
  document.querySelectorAll('#groups select').forEach(menu => {
    menu.value = state.groupMode[menu.dataset.group];
  });
  document.getElementById('view').value = state.view;
  document.getElementById('conditions').checked = state.conditions;
}

// Start: read the settings, set up the controls, show them (they stay hidden when scripts
// are off), make the boxes open the panel, and draw. The panel's handlers sit on the
// drawing's frame, which stays as the picture inside it is drawn again.
readSettingsFromAddress();
setUpControls();
document.getElementById('controls').style.display = 'flex';
addPanelHandlers(document.getElementById('graph'));
draw();"""


__all__ = ["export_lineage"]
