"""Running: turn a Statement into Hive, send it, and set the load limit on rows.

run_query(s, query) and run_execute(s, execute) are how a Statement reaches the warehouse,
through your own two functions: `query` takes a Hive string and gives back a DataFrame,
`execute` takes one and gives back nothing. You choose which by the one you call. Connection,
retries and saving CSVs stay in them. The Toolbox never imports them. show_hive prints the
Hive, and export_hive keeps it in a file: a Table notebook's, beside the notebook.
"""

from __future__ import annotations

import contextlib
import inspect
import shlex
import sys
import textwrap
from collections.abc import Callable, Iterator
from pathlib import Path
from types import FrameType, ModuleType
from typing import TYPE_CHECKING, NoReturn

import pandas as pd

from . import _FOLDER
from .core import kinds, writing
from .core.writing import NEW_ROWS
from .core.clauses import Clause, Statement, derived_tables, stack_steps
from .core.conditions import Condition
from .core.joins import HOW, anti_join_tests, broadcast
from .python_steps import PythonStep, python_step_text
from .core.refusals import (
    arguments_of,
    callers_frame,
    is_count,
    load_limit_rows,
    need_warehouse_call,
    refuse,
    refuse_removed_arguments,
    refuse_what_isnt_a_dataframe,
)
from .project_files import BUILDING_BLOCK, TABLE_FOLDER, project_folder
from .core.run_values import HIVEVAR_IN_HIVE, note_read, refuse_failed_run_values
from .core.shared import counted, in_words
from .core.stacking import STACK_HOW
from .core.tables import (
    Column,
    Table,
    is_unchecked,
    null_stand_in,
    python_text,
    source,
    table_node,
)
from .core.trees import Node, combined, number, unchecked_calls
from .unchecked import (
    SHIPPED,
    SessionSettings,
    UncheckedStatement,
    hive_settings,
    logged_in_its_project,
    logged_run,
    record_run_values,
    record_sent,
    settings_text,
    tables_read_and_written,
    unchecked_call,
    unchecked_text,
)
from .project_shared import ProjectReport, record_after_a_change
from .table_logic import TableLogic, load, writes_of

if TYPE_CHECKING:
    # tables_9.py imports this file.
    from . import tables_9

# The seam that ships switched off. set_load_limits(...) switches it on.
_limits = {"rows": None}


def set_load_limits(rows: int | None = None, **removed: object) -> dict[str, int | None]:
    """Switch on an automatic LIMIT for every Statement that reads; it starts off.

    >>> set_load_limits(rows=100000)
    {'rows': 100000}
    >>> set_load_limits()
    {'rows': None}

    Call it from your own notebook, since the Toolbox folder is replaced on each update.
    `rows` adds LIMIT rows to every Statement that has no LIMIT of its own, and run_query(...)
    refuses a result that fills it, since it was probably cut short. Left out, there is no
    limit, so set_load_limits() switches it off. It returns the limits now in force.
    """
    if "dates" in removed:
        refuse(
            what="set_load_limits was given dates=, which Toolbox 7.0 took out.",
            why="A table's Partitions are its own, of any kind, so there is no count of days "
            "to cap. A read of a partitioned table must still filter one of its partition "
            "columns.",
            fix=f"Leave dates= out: it takes {arguments_of(set_load_limits)}, and nothing "
            "else.",
        )
    refuse_removed_arguments("set_load_limits", removed, set_load_limits)
    if rows is not None and not is_count(rows):
        refuse(
            what=f"set_load_limits(rows={rows!r}): a limit must be a whole number, 1 or more, "
            "or None for no limit.",
            why="It is a count of rows.",
            fix="Write it like set_load_limits(rows=100000), or leave it out.",
            error=ValueError,
        )
    _limits["rows"] = rows
    return dict(_limits)


# --- Building the Hive -----------------------------------------------------------------------


def _select_entry(column: Column, name: str) -> Node:
    """One SELECT entry: the column as it is, or with AS name when the name differs."""
    if column._name == name and column._table is not None:
        return column._tree.copy()
    return Node("Alias", this=column._tree.copy(), alias=name)


def _join_tree(read: Clause) -> Node:
    """One join clause, as Hive writes it: an ANTI_JOIN as a LEFT JOIN."""
    return Node("Join", how=HOW[read._name], this=source(read.table),
                on=None if read.on is None else read.on._tree.copy())


def _all_of(conditions: list[Condition], more: list[Node] | None = None) -> Node | None:
    """The conditions of WHERE or HAVING, then any `more` trees, joined with AND, or None when
    there are none."""
    trees = [c._tree.copy() for c in conditions] + (more or [])
    return combined("And", trees) if trees else None


def _select_tree(s: Statement, order: list[str] | None = None) -> Node:
    """A Statement's SELECT, from FROM to LIMIT, without WITH. `order` puts its outputs in the
    order of those names, as a Stack puts each Statement's in its first one's order."""
    outputs = s._outputs
    if kinds.kind(s) == kinds.WRITE:
        # A write's own order wins over `order`: a write is never stacked.
        order = written_columns(s)
    if order is not None:
        outputs = sorted(outputs, key=lambda output: order.index(output[1]))
    return Node(
        "Select",
        outputs=[_select_entry(column, name) for column, name in outputs],
        # A New-rows write keeps each of its rows once, as SELECT_DISTINCT does.
        distinct=s._distinct or s._only_new_rows,
        broadcast=broadcast(s),
        source=source(s._reads[0].table),
        joins=[_join_tree(read) for read in s._reads[1:]],
        # Each ANTI_JOIN keeps the rows whose matched column is NULL.
        where=_all_of(s._where, anti_join_tests(s)),
        group_by=[c._tree.copy() for c in s._group_by],
        grouping_sets=_grouping_sets_trees(s),
        having=_all_of(s._having),
        order_by=[o.copy() for o in s._order_by],
        limit=s._limit,
    )


def _grouping_sets_trees(s: Statement) -> list[Node] | None:
    """Each grouping set of a Statement's GROUP_BY, as a Tuple of its columns, or None when
    it has none."""
    if s._grouping_sets is None:
        return None
    trees = []
    for each in s._grouping_sets:
        trees.append(Node("Tuple", expressions=[c._tree.copy() for c in each]))
    return trees


def _query_tree(s: Statement) -> Node:
    """A Statement that reads, without WITH: its SELECT, or a Stack of its Statements' SELECTs,
    each with its columns in the first one's order."""
    if s._stack is None:
        return _select_tree(s)
    call, branches = s._stack
    names = [name for _, name in s._outputs]
    return Node("Stack", how=STACK_HOW[call],
                branches=[_select_tree(b, names) for b in branches])


def _put_derived_tables_in_with(tree: Node, s: Statement) -> Node:
    """Put each Derived table the Statement reads at the top, as WITH name AS (...), before
    any CTE the tree holds already, as a Newest-version write's new_rows, which reads them."""
    own = tree.parts.get("derived_tables") or []
    tree.set("derived_tables", [*[Node("CTE", this=_derived_tree(table), alias=table._name)
                                  for table in derived_tables(s)], *own])
    return tree


def _derived_tree(table: Table) -> Node:
    """A Derived table's query: its Statement's, or an Unchecked derived table's text, noted
    with the call that made it."""
    if not is_unchecked(table):
        return _query_tree(table._statement)
    node = Node("UncheckedSelect", text=table._statement._text)
    node.meta["call"] = f"unchecked_derived({python_text(table._name)}, ...)"
    return node


def automatic_limit(s: Statement) -> int | None:
    """The automatic LIMIT this Statement gets when sent, if any."""
    if kinds.kind(s) == kinds.WRITE or s._limit is not None or s._returns_all_rows:
        return None
    return _limits["rows"]


def statements_within(s: Statement) -> list[Statement]:
    """Every step of `s` that reads tables: itself and each Derived table it reads, or, for a
    Stack, each Statement it stacks. An Unchecked derived table has no Statement: its text
    is Hive written by hand."""
    steps = [s]
    for table in derived_tables(s):
        if not is_unchecked(table):
            steps.append(table._statement)
    within = []
    for step in steps:
        within += stack_steps(step)
    return within


def tables_read_by(s: Statement) -> list[Table]:
    """Each table `s` reads that has a Table reference: of each of its steps, every read
    but a Derived table and an Unchecked derived table."""
    tables = []
    for step in statements_within(s):
        tables += [read.table for read in step._reads
                   if read.table._statement is None and not is_unchecked(read.table)]
    return tables


def written_columns(s: Statement) -> list[str]:
    """The columns a write gives, in the order Hive takes them: the Saved table's columns in
    its order, then the partition columns its rows fill, which Hive fills from the last
    columns; partition={...} gives the others their values, so the write leaves them out."""
    partitioned_by = s._write._partitioned_by
    later = [column for column in partitioned_by if column not in s._partitions.values]
    return [column for column in s._write._columns if column not in partitioned_by] + later


def _write_tree(s: Statement) -> Node:
    """INSERT OVERWRITE or INSERT INTO the Saved table, then its SELECT: into the Partitions
    its rows fill, and those partition={...} names, or the whole of a table that isn't
    partitioned. A New-rows write's SELECT keeps only its rows the table doesn't hold."""
    partition = s._partitions.tree
    if partition is not None:
        partition = partition.copy()
    target = table_node(s._write._name, partition=partition)
    select = _select_tree(s)
    if s._only_new_rows:
        select = _new_rows_tree(s, select)
    if s._newest_version is not None:
        return _newest_version_insert(s, target, select)
    return Node("Insert", target=target, select=select, overwrite=s._replaces_rows)


def _partition_column_match(column: str, held_as: str) -> Node:
    """A partition column of a New-rows write's rows matched to the rows held with =."""
    return Node("EQ", this=Node("Column", name=column, table=NEW_ROWS),
                expression=Node("Column", name=column, table=held_as))


def _null_safe_match(column: str, held_as: str, stand_in: Node) -> list[Node]:
    """Any other column matched as <=> would match it, NULL with NULL, but by two plain =
    (Toolbox 8.10, ticket 18): (new_rows.a IS NULL) = (held.a IS NULL), so a NULL matches only
    a NULL, and COALESCE(new_rows.a, v) = COALESCE(held.a, v), `stand_in` v, so two values
    match when they are equal. Hive 3.1 makes no dynamic partition pruning for a join with
    any <=> in it, and turns its cost-based optimizer off for the whole statement."""
    sides = [Node("Column", name=column, table=side) for side in (NEW_ROWS, held_as)]
    is_null = [Node("Paren", this=Node("Is", this=side.copy(), expression=Node("Null")))
               for side in sides]
    filled = [Node("Coalesce", this=side, expressions=[stand_in.copy()]) for side in sides]
    return [Node("EQ", this=is_null[0], expression=is_null[1]),
            Node("EQ", this=filled[0], expression=filled[1])]


# The column a New-rows write marks each row the table holds with, TRUE, so a row with no
# match is the one whose mark is NULL.
HELD = "held"


def _new_rows_tree(s: Statement, new_rows: Node) -> Node:
    """A New-rows write's SELECT (Toolbox 8.10): its rows, `new_rows`, a SELECT DISTINCT,
    LEFT JOINed on every column to each different row the Saved table holds, keeping those
    with no match. A partition column its rows fill is matched with =, so Hive can read only
    the Partitions they land in, by its dynamic partition pruning, where the join stays a
    shuffle join; every other column by _null_safe_match's two =, so NULL matches NULL. A
    Partition partition={...} names filters the rows held by its value. Each piece is read
    once."""
    table = s._write
    columns = written_columns(s)
    # The rows held are named for the table, and marked by a column called held, but where
    # either name is taken, by a table called new_rows or a column called held, as the Hive
    # would then read one name as two things.
    held_as = table._alias if table._alias != NEW_ROWS else f"{HELD}_rows"
    marker = HELD if HELD not in table._columns else f"{HELD}_row"
    # Each partition column partition={...} names, as PARTITION(...) holds it: dt = '...'.
    named = []
    if s._partitions.tree is not None:
        named = [each.copy() for each in s._partitions.tree.parts["expressions"]
                 if each.kind == "EQ"]
    outputs = [Node("Column", name=column) for column in columns]
    outputs.append(Node("Alias", this=Node("Boolean", this=True), alias=marker))
    held = Node("Select", outputs=outputs, distinct=True, source=table_node(table._name),
                where=combined("And", named) if named else None)
    filled = [column for column in table._partitioned_by if column in columns]
    others = [column for column in columns if column not in filled]
    matches = [_partition_column_match(column, held_as) for column in filled]
    for column in others:
        matches += _null_safe_match(column, held_as, null_stand_in(table._columns[column]))
    joined = Node("Join", how="LEFT JOIN", this=Node("Subquery", this=held, alias=held_as),
                  on=combined("And", matches))
    no_match = Node("Is", this=Node("Column", name=marker, table=held_as),
                    expression=Node("Null"))
    return Node("Select", outputs=[Node("Column", name="*", table=NEW_ROWS)],
                source=Node("Subquery", this=new_rows, alias=NEW_ROWS), joins=[joined],
                where=no_match)


# What a Newest-version write's Hive names its pieces (Toolbox 8.11, ticket 03): each row,
# new or held, as every_version; each marked new or not; each numbered within its Key and
# Partition, highest version first, as version_rank; and the Partitions the new rows land in.
EVERY_VERSION = "every_version"
IS_NEW = "is_new"
VERSION_RANK = "version_rank"
RANKED = "ranked"
LANDED = "landed"


def _newest_version_insert(s: Statement, target: Node, new_rows: Node) -> Node:
    """A Newest-version write (Toolbox 8.11, ticket 03): INSERT OVERWRITE of the Partitions
    its new rows land in, from those rows and the rows the table holds there, one row per Key
    and Partition, the one with the highest Version column, a tie to the new row:
    ROW_NUMBER() OVER (PARTITION BY <Key>, <partition> ORDER BY <version> DESC, is_new DESC)
    kept at 1. The table's own rows are a Self-read, of the rows held before this write. A
    Partition partition={...} names filters the rows held by its value, and each piece is read
    once. Filled from the rows, the new rows are a CTE, new_rows, read twice: once as rows, and
    once for the Partitions they land in, which the rows held are joined to, so Hive reads
    only those Partitions of the table, by its dynamic partition pruning."""
    table = s._write
    columns = written_columns(s)
    filled = [column for column in table._partitioned_by if column in columns]
    is_new = _name_not_in(IS_NEW, table._columns)
    rank = _name_not_in(VERSION_RANK, table._columns)
    held_as = table._alias
    if held_as in (NEW_ROWS, EVERY_VERSION, RANKED, LANDED):
        held_as = f"{held_as}_held"
    held = _versions_held(s, held_as, columns, is_new)
    new_outputs = [Node("Column", name="*", table=NEW_ROWS),
                   Node("Alias", this=number("1"), alias=is_new)]
    derived = []
    if filled:
        # The new rows read twice, as a CTE: as rows, and for the Partitions they land in.
        derived = [Node("CTE", this=new_rows, alias=NEW_ROWS)]
        new_source = table_node(NEW_ROWS)
        landed = Node("Select", distinct=True,
                      outputs=[Node("Column", name=column) for column in filled],
                      source=table_node(NEW_ROWS))
        matches = [Node("EQ", this=Node("Column", name=column, table=held_as),
                        expression=Node("Column", name=column, table=LANDED))
                   for column in filled]
        held.set("joins", [Node("Join", how="JOIN",
                                this=Node("Subquery", this=landed, alias=LANDED),
                                on=combined("And", matches))])
    else:
        new_source = Node("Subquery", this=new_rows, alias=NEW_ROWS)
    every = Node("Stack", how="UNION ALL",
                 branches=[Node("Select", outputs=new_outputs, source=new_source), held])
    key = [column for column in table._key if column not in s._partitions.values]
    by = list(dict.fromkeys([*key, *filled]))
    window = Node("Window", this=Node("RowNumber"),
                  partition_by=[Node("Column", name=column) for column in by],
                  order=Node("Order", expressions=[
                      Node("Ordered", this=Node("Column", name=s._newest_version), desc=True),
                      Node("Ordered", this=Node("Column", name=is_new), desc=True)]),
                  rows=None)
    ranked = Node("Select",
                  outputs=[*[Node("Column", name=column) for column in columns],
                           Node("Alias", this=window, alias=rank)],
                  source=Node("Subquery", this=every, alias=EVERY_VERSION))
    newest = Node("Select", outputs=[Node("Column", name=column) for column in columns],
                  source=Node("Subquery", this=ranked, alias=RANKED),
                  where=Node("EQ", this=Node("Column", name=rank, table=RANKED),
                             expression=number("1")))
    return Node("Insert", derived_tables=derived, target=target, select=newest,
                overwrite=True)


def _versions_held(s: Statement, held_as: str, columns: list[str], is_new: str) -> Node:
    """The rows a Newest-version write's table holds, each marked 0 as not new, read as
    `held_as`: in the Partition its partition={...} names, if it names one."""
    outputs = [Node("Column", name=column, table=held_as) for column in columns]
    outputs.append(Node("Alias", this=number("0"), alias=is_new))
    named = []
    if s._partitions.tree is not None:
        named = [each.copy() for each in s._partitions.tree.parts["expressions"]
                 if each.kind == "EQ"]
        for each in named:
            each.parts["this"].set("table", held_as)
    return Node("Select", outputs=outputs, source=table_node(s._write._name, alias=held_as),
                where=combined("And", named) if named else None)

def _name_not_in(name: str, columns: dict[str, str]) -> str:
    """`name`, or, where the table has a column of that name, the name with _row added, so the
    Hive never reads one name as two things."""
    return name if name not in columns else f"{name}_row"


def statement_tree(s: Statement) -> Node:
    """The whole tree to_hive writes: CREATE or DROP, a write, or a SELECT."""
    if not kinds.is_a_query(s):
        return s._ddl.copy()
    if kinds.kind(s) == kinds.WRITE:
        return _put_derived_tables_in_with(_write_tree(s), s)
    tree = _query_tree(s)
    limit = automatic_limit(s)
    if limit is not None:
        tree.set("limit", limit)
    return _put_derived_tables_in_with(tree, s)


def _self_check(text: str) -> None:
    """The Hive must read back as the same text (writing.read_back), or nothing is sent."""
    again = writing.read_back(text)
    if again != text:
        raise RuntimeError(
            f"{_FOLDER} wrote Hive that doesn't read back the same. This is a bug in the "
            "Toolbox, not in your Statement: nothing was sent. Please report it with the "
            f"Statement that caused it.\n\nWritten:\n{text}\n\nRead back:\n{again}"
        )


def to_hive(s: Statement | SessionSettings | UncheckedStatement | PythonStep) -> str:
    """The Hive string for a Statement, ready to send.

    >>> print(to_hive(statement(
    ...     SELECT(job_runs.run_id),
    ...     FROM(job_runs),
    ...     WHERE(equals(job_runs.dt, "2026-09-24")),
    ... )))
    SELECT
      job_runs.run_id
    FROM ops.job_runs AS job_runs
    WHERE
      job_runs.dt = '2026-09-24'

    It checks itself by reading the string back. An Admin statement, from the admin module, is
    checked by the function that made it instead: an ALTER TABLE it writes isn't read back.
    The Hive may write a function
    differently from how you would by hand, for example DATE_SUB(dt, 7) as
    DATE_ADD(dt, 7 * -1), which means the same. Given Session settings, it gives their SET
    lines, one to a line; given an Unchecked statement, its text as you wrote it. A Python
    step has no Hive, so it is refused: show_hive prints comment lines saying what it is.
    """
    if kinds.kind(s) == kinds.SETTINGS:
        return "\n".join(s._lines)
    if kinds.kind(s) == kinds.UNCHECKED:
        return s._text
    if kinds.kind(s) == kinds.PYTHON:
        _refuse_a_python_step("to_hive", "It writes the Hive a Statement sends, and a "
                              "Python step has none")
    need_statement(s, "to_hive", inspect.currentframe().f_back,
                    why="to_hive writes the Hive of one Statement made by statement(...).")
    if s._admin_hive is not None:
        # An ALTER TABLE, which the admin module writes from pieces writing.py wrote and
        # checked: not a tree writing.py reads back.
        return s._admin_hive
    text = writing.hive_statement(statement_tree(s))
    _self_check(text)
    return text


def hive_without_automatic_limit(s: Statement) -> str:
    """to_hive's Hive for a read or a write, without the automatic LIMIT that
    set_load_limits(rows=...) adds when it is sent: the rows the Statement itself gives."""
    if automatic_limit(s) is None:
        return to_hive(s)
    text = writing.hive_statement(_put_derived_tables_in_with(_query_tree(s), s))
    _self_check(text)
    return text


def need_statement(s: object, call: str, frame: FrameType | None, why: str,
                    more: str = "") -> None:
    """Refuse what isn't a Statement, in the name of `call`, the function it was given to.

    `frame` is the caller's, so the usual fix can name their own variable: a Derived table is
    wrapped in a Statement that reads it, and a list is sent one Statement at a time, or, to
    export_hive, which names each file for its variable, one variable at a time. `more`
    is what the fix's call takes after the Statement, such as ", query=...". run_execute sends
    only what changes something, so its fixes write the rows into a Saved table instead.
    """
    if isinstance(s, Statement):
        return
    name = name_in(frame, s) if frame is not None else None
    writes = call == "run_execute"
    if isinstance(s, Table) and s._statement is not None:
        d = name or "d"
        if writes:
            wrapped = f"statement(INSERT_OVERWRITE(t), SELECT(all_columns({d})), FROM({d}))"
            does = "writes its rows"
        else:
            wrapped = f"statement(SELECT(all_columns({d})), FROM({d}))"
            does = "reads it"
        fix = (f"A Derived table is a step for another Statement to read, so wrap it in the "
               f"smallest Statement that {does}: {call}({wrapped}{more})"
               + _derived_table_fix_ending(name is None, writes))
    elif isinstance(s, (list, tuple)) and call == "export_hive":
        # export_hive names each file for the variable it is given, so a loop's one variable
        # would write every Statement to the same file, each over the one before.
        fix = ("Put each Statement in a variable of its own and pass each in a call of its "
               "own, such as export_hive(daily) then export_hive(weekly), which write "
               "daily.hql and weekly.hql. Don't pass them with a loop: each file is named for "
               "the variable passed, so for step in steps: export_hive(step) writes every one "
               "to step.hql, each over the one before.")
    elif isinstance(s, (list, tuple)):
        fix = (f"Pass its Statements one at a time, with a loop: for step in "
               f"{name or 'steps'}: {call}(step{more}).")
    elif isinstance(s, str):
        fix = (f"Pass the Statement itself, made by statement(...): {call} writes its Hive "
               "for you.")
    elif writes:
        fix = ("Pass a Statement that writes, such as statement(INSERT_OVERWRITE(t), "
               "SELECT(...), FROM(...)).")
    else:
        fix = "Pass statement(SELECT(...), FROM(...), ...)."
    refuse(what=f"{call} was given {s!r}, which isn't a Statement.", why=why, fix=fix,
           given=s, call=call)


def _derived_table_fix_ending(unnamed: bool, writes: bool) -> str:
    """The end of a Derived table's fix: what its d and t stand for, if anything."""
    meant = []
    if unnamed:
        meant.append("d is the Derived table")
    if writes:
        meant.append("t is the Saved table to write")
    if not meant:
        return "."
    return f", where {in_words(meant)}."


def _refuse_a_python_step(call: str, why: str) -> NoReturn:
    """Refuse a Python step given to `call`, which sends or writes Hive: it has none."""
    refuse(
        what=f"{call} was given a Python step, which sends nothing.",
        why=f"{why}: python_step(...) declares a change you make in Python and save with your "
        "own call, or, given rows=, that a Scheduled run's built.run saves, so Lineage can "
        "show it.",
        fix="Save the rows with your own call, as you do now, and pass the step to "
        "export_lineage(...) with your Statements; or give it rows= and send it in a "
        "Scheduled run. show_hive(step) prints comment lines saying what it is, and in a "
        "Table notebook's write() project.run_tables passes over it.",
    )


def name_in(frame: FrameType, value: object) -> str | None:
    """The caller's variable name for `value`, found by identity, or None if it has none."""
    for scope in (frame.f_locals, frame.f_globals):
        for name, named_value in scope.items():
            if named_value is value and not name.startswith("_"):
                return name
    return None


def settings_needed(s: Statement) -> list[str]:
    """The lines show_hive prints ahead of a Statement: a note and the SET lines of the
    Session setting it needs, or none. A write that fills a partition column from its rows,
    one partition={...} doesn't name, needs Hive's dynamic partitioning, the shipped set
    "dynamic_partitions", which the user sends with
    run_execute(hive_settings("dynamic_partitions"), execute). run_execute sends the Statement
    alone."""
    if kinds.kind(s) != kinds.WRITE:
        return []
    filled = ", ".join(column for column in s._write._partitioned_by
                       if column not in s._partitions.values)
    if not filled:
        return []
    return [f'-- The Session setting "dynamic_partitions": this write fills {filled} from its '
            "rows."] + [f"SET {name}={value};"
                        for name, value in SHIPPED["dynamic_partitions"].items()]


def hivevar_values(s: Statement | UncheckedStatement) -> dict[str, str]:
    """Each Hivevar a hivevar(...) answer put in a Statement's Hive, by its NAME, in the order
    the Hive holds them, with the value the Toolbox sends for it: as the Statement's tree notes
    it, where script_tag wrote it, else as it was last worked out when the Statement was made,
    where tag_text wrote it in a string. A ${hivevar:NAME} written by hand, as a text answer,
    is left to you."""
    if kinds.kind(s) in (kinds.SETTINGS, kinds.PYTHON):
        return {}
    if kinds.kind(s) == kinds.UNCHECKED:
        text, tree = s._text, Node("Null")
    else:
        text = to_hive(s)
        tree = statement_tree(s) if kinds.is_a_query(s) else Node("Null")
    names = list(dict.fromkeys(HIVEVAR_IN_HIVE.findall(text)))
    noted = {node.meta["hivevar"]: node.meta["hivevar_value"] for node in tree.walk()
             if "hivevar" in node.meta}
    values = {**s._hivevar_values, **noted}
    return {name: values[name] for name in names if name in values}


def hivevar_lines(s: Statement | UncheckedStatement) -> list[str]:
    """The lines show_hive prints ahead of a Statement holding a Hivevar: a note naming each
    and saying how it is sent, then its SET hivevar line; none for one with no Hivevar."""
    values = hivevar_values(s)
    if not values:
        return []
    names = in_words(list(values))
    if kinds.sent_by(s) == kinds.QUERY:
        note = (f"-- Hivevars {names}: run_query writes each value in its place; elsewhere, "
                "send these SET lines first")
    else:
        note = (f"-- Hivevars {names}: run_execute sends each SET line first, in a call of its "
                "own")
    return [note] + [f"SET hivevar:{name}={value};" for name, value in values.items()]


def send_hivevars(s: Statement | UncheckedStatement, execute: Callable[[str], None]) -> None:
    """Send the SET hivevar line of each Hivevar a Statement holds through your execute, one
    at a time, before the Statement, so the warehouse fills each in; nothing for one with no
    Hivevar. A Statement holding a Run value that failed is refused first."""
    if kinds.is_a_query(s):
        refuse_failed_run_values(statement_tree(s))
    for name, value in hivevar_values(s).items():
        execute(f"SET hivevar:{name}={value}")


def with_hivevar_values(s: Statement | UncheckedStatement, text: str) -> str:
    """`text`, the Hive sent for a Statement through your query, with each Hivevar a
    hivevar(...) answer put there written as its value: your query gives back rows, and a SET
    line gives none."""
    for name, value in hivevar_values(s).items():
        text = text.replace(f"${{hivevar:{name}}}", value)
    return text


def admin_notes(s: Statement) -> list[str]:
    """The comment lines show_hive prints ahead of an Admin statement: what it changes, what
    can't be undone, and what to check first, each item wrapped on lines starting --."""
    lines = []
    for item in s._admin_about:
        lines += ["-- " + line for line in textwrap.wrap(item, width=_NOTE_WIDTH)]
    return lines


# How wide an Admin statement's notes are, after the -- that starts each line.
_NOTE_WIDTH = 90


class HiveText(str):
    """The Hive show_hive printed, kept as text. In a notebook it isn't shown a second time."""

    def _ipython_display_(self) -> None:
        pass  # show_hive has printed it already


class HivePlan(str):
    """The plan run_query(explain(s), query) gives back, as text. In a notebook it is printed,
    line by line, rather than shown as one string."""

    def _ipython_display_(self) -> None:
        print(self)


def _plan(result: object) -> HivePlan:
    """The plan an EXPLAIN's query gave back, as one text: Hive gives each line of it as a row,
    in the DataFrame's only column."""
    refuse_what_isnt_a_dataframe(result)
    lines = [str(line) for line in result.iloc[:, 0]] if len(result.columns) else []
    return HivePlan("\n".join(lines).rstrip())


def show_hive(*statements: Statement | SessionSettings | UncheckedStatement | PythonStep
              | list[Statement]) -> str:
    """Print the Hive that runs, ready to paste into another program, and return it.

    >>> failed_runs = statement(
    ...     SELECT(job_runs.run_id),
    ...     FROM(job_runs),
    ...     WHERE(equals(job_runs.dt, "2026-09-24"), equals(job_runs.status, "FAILED")),
    ... )
    >>> text = show_hive(failed_runs)
    SELECT
      job_runs.run_id
    FROM ops.job_runs AS job_runs
    WHERE
      job_runs.dt = '2026-09-24' AND job_runs.status = 'FAILED';

    Each Statement's Hive is exactly what to_hive gives and run_query or run_execute sends, with
    a ; added at the end, which a program such as Hue, Beeline or DBeaver needs between
    Statements; they send it without one. Pass several Statements, or a list of them, and each
    is headed by a comment: its number, and the name of the variable it is in, such as
    -- 1 of 2: failed_runs, or, for one in a list, steps[0]. It refuses whatever to_hive would.
    A write that fills Partitions from its rows, into a table with partitioned_by=, is printed
    after the Session setting it needs: a line saying so, then its SET lines, which run_execute
    doesn't send with it: send them first with run_execute(hive_settings("dynamic_partitions"),
    execute). A Statement holding a Hivevar (help(hivevar)) is printed after a line naming
    each and saying how it is sent, then its SET hivevar line: run_execute sends that line
    first, and run_query writes the value in the Hivevar's place instead. An Admin statement,
    from the admin module, is printed after comment lines saying what it changes, what can't
    be undone, and what to check first. A Python step has no Hive:
    it is printed as comment lines saying where its function lives, what it read and wrote, and
    that nothing is sent for it.

    It returns the same text, so `text = show_hive(...)` keeps it to use or save. In a
    notebook, show_hive(...) on its own shows the Hive once. Given two Statements, it heads
    each with its number and its variable's name:

    >>> every_run = statement(
    ...     SELECT(job_runs.run_id),
    ...     FROM(job_runs),
    ...     WHERE(equals(job_runs.dt, "2026-09-24")),
    ... )
    >>> text = show_hive(failed_runs, every_run)
    -- 1 of 2: failed_runs
    SELECT
      job_runs.run_id
    FROM ops.job_runs AS job_runs
    WHERE
      job_runs.dt = '2026-09-24' AND job_runs.status = 'FAILED';
    <BLANKLINE>
    -- 2 of 2: every_run
    SELECT
      job_runs.run_id
    FROM ops.job_runs AS job_runs
    WHERE
      job_runs.dt = '2026-09-24';
    """
    frame = inspect.currentframe().f_back
    named = []
    for given in statements:
        if not isinstance(given, list):
            named.append((name_in(frame, given), given))
            continue
        list_name = name_in(frame, given)
        for index, s in enumerate(given):
            if isinstance(s, list):
                refuse(
                    what="show_hive was given a list inside a list.",
                    why="It takes Statements, or lists of them.",
                    fix="Pass the inner lists one by one, as show_hive(first, second), or put "
                    "their Statements in one list.",
                )
            own = name_in(frame, s)
            if own is None and list_name:
                own = f"{list_name}[{index}]"
            named.append((own, s))
    if not named:
        refuse(
            what="show_hive() was given no Statement.",
            why="It prints the Hive of the Statements it is given.",
            fix="Pass one or more Statements, such as show_hive(weekly), or a list of them.",
        )
    texts = []
    for position, (name, s) in enumerate(named, start=1):
        hive = hive_to_show(s, frame)
        if len(named) > 1:
            heading = f"-- {position} of {len(named)}"
            if name:
                heading += f": {name}"
            hive = f"{heading}\n{hive}"
        texts.append(hive)
    text = "\n\n".join(texts)
    print(text)
    return HiveText(text)


def hive_to_show(s: object, frame: FrameType | None, *, with_hivevars: bool = True) -> str:
    """What show_hive prints for one of the things it is given, or the refusal of what isn't
    one: `frame` is its caller's, or None when the Toolbox gives it a Statement it built, as
    a Scheduled run's build does. With with_hivevars=False, as an export writes it, a
    Statement's SET hivevar lines are left out."""
    if kinds.kind(s) == kinds.SETTINGS:
        return settings_text(s)
    if kinds.kind(s) == kinds.UNCHECKED:
        shown = hivevar_lines(s) if with_hivevars else []
        return "\n".join([*shown, unchecked_text(s)])
    if kinds.kind(s) == kinds.PYTHON:
        return python_step_text(s)
    need_statement(s, "show_hive", frame,
                    why="show_hive prints the Hive of Statements made by statement(...).")
    return "\n".join([*settings_needed(s), statement_text(s, with_hivevars=with_hivevars)])


def statement_text(s: Statement, *, with_hivevars: bool = True) -> str:
    """A Statement's Hive as show_hive prints it, less the Session setting it needs: the SET
    line of each Hivevar it holds, but with with_hivevars=False, its Admin notes, then its
    Hive. A Scheduled run's build prints a write's so, as built.run sends "dynamic_partitions"
    once, before the first write that needs it."""
    shown = hivevar_lines(s) if with_hivevars else []
    return "\n".join([*shown, *admin_notes(s), to_hive(s) + ";"])


# --- Hive kept in a file ---------------------------------------------------------------------

# The end of the name of each file export_hive writes, such as mart__daily_job_runs.hql.
_HIVE_FILE_END = ".hql"
# The end of the name of the file beside it that holds the value of each Hivevar in its Hive.
_HIVEVARS_FILE_END = ".hivevars"
# How wide the lines starting a Table notebook's Hive file are, after the -- that starts each.
_HEADER_WIDTH = 86


def export_hive(s: Statement | SessionSettings | UncheckedStatement | PythonStep | None = None
                ) -> ProjectReport:
    """Write a Table notebook's Hive, or one Statement's, into a .hql file to read.

    Given nothing, in a cell of a Table notebook, it writes the Hive of the table's steps into
    <db>__<table>.hql in the notebook's own folder, such as
    tables/mart__daily_job_runs/mart__daily_job_runs.hql. Save the notebook first (Ctrl+S in
    Jupyter): it reads the notebook as last saved, as project.load does, so a change you
    haven't saved isn't in the file. The file holds each step the logic defines, in the order
    they are sent, each headed by its number and its step:

    1. create(), which a Workflow sends, to make the table;
    2. hive_settings("dynamic_partitions"), then seed(), which a Workflow sends once, before
       the table's first write, when the logic has a seed();
    3. session_settings(), which project.run_tables sends before the table's writes;
    4. write(), which project.run_tables sends: each of several by its place, write()[0]
       first.

    Each step's Hive is show_hive's, less each SET hivevar line, so a write that fills
    Partitions from its rows has the SET lines it needs above it, and a Python step in write()
    shows as comment lines saying what it is, since nothing is sent for it. The file starts
    with lines saying it is generated: to change it, edit the notebook's logic, save the
    notebook and run the cell again, which writes the file again, the same text when nothing
    changed. Then it records the Project's Lineage state, as each Project action that changes
    a table does, and prints what changed since the last recording
    (help(project.record_lineage_state)): run it after each change to the logic, so
    project.export_lineage_difference() shows when it was made. The file is to read and to
    commit, not to run top to bottom: send its steps as
    the Toolbox does, create() and seed() from the Workflow's notebook and the rest with
    project.run_tables. A seed() is sent once; sent again, as running the file would, it fills
    the table again from what the seed reads, over the rows written since. Here a short
    Template stands in for a notebook of yours, and os.chdir for opening it, since Jupyter
    runs a notebook in its own folder:

    >>> import os
    >>> from pathlib import Path
    >>> from sqlglot_composer import project
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> _ = Path("admin/templates/short.py").write_text(
    ...     "# %%\\n# logic\\n"
    ...     "from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Table, statement\\n"
    ...     "jobs = Table('ops.jobs', columns={'job_id': 'bigint', 'team': 'string'})\\n"
    ...     "names = Table('mart.job_teams', columns={'job_id': 'bigint', 'team': 'string'},\\n"
    ...     "              location='/data/your_team/mart.db/job_teams')\\n"
    ...     "def write():\\n"
    ...     "    return statement(INSERT_OVERWRITE(names), SELECT(jobs.job_id, jobs.team),\\n"
    ...     "                     FROM(jobs))\\n")
    >>> _ = project.new_table("mart.job_teams", template="short")
    >>> os.chdir("tables/mart__job_teams")
    >>> export_hive()
    Wrote mart__job_teams.hql beside its notebook, the Hive of 1 step: write().
    Lineage state: no change since the last recording.
    >>> print(Path("mart__job_teams.hql").read_text())
    -- The Hive of mart.job_teams, generated by export_hive() from the logic cell of
    -- mart__job_teams.ipynb, beside this file. Edit the logic there, not this file: each
    -- export_hive() writes it again, from the notebook as last saved. It holds 1 step:
    -- write().
    <BLANKLINE>
    -- 1 of 1: write()
    INSERT OVERWRITE TABLE mart.job_teams
    SELECT
      jobs.job_id,
      jobs.team
    FROM ops.jobs AS jobs;
    <BLANKLINE>

    Given a Statement, it writes its Hive, as show_hive shows it, into a file named for its
    variable, in the folder of the notebook or script that calls it: a notebook's own folder,
    or a script's. When Python can't tell which file called it, the folder is the one you're
    working in, Path.cwd(), where Jupyter starts a notebook. It takes what show_hive takes,
    one at a time: Session settings, an Unchecked statement, or a Python step too.

    >>> failed_runs = statement(
    ...     SELECT(job_runs.run_id),
    ...     FROM(job_runs),
    ...     WHERE(equals(job_runs.dt, "2026-09-24"), equals(job_runs.status, "FAILED")),
    ... )
    >>> export_hive(failed_runs)
    Wrote failed_runs.hql, beside your notebook or script: the Hive of failed_runs, as
    show_hive shows it.

    Put each Statement in a variable of its own and pass each in a call of its own:
    export_hive(daily), then export_hive(weekly), writes daily.hql and weekly.hql. One in no
    variable is written to statement.hql, over the one before. A list is refused, since a loop
    would write every Statement to the file of its one variable, each over the one before.

    A Hivevar (help(hivevar)) has no SET line in the file, since Hive lets a SET in a script
    beat a value given on the command line: each one's value, as worked out now, goes in a
    file beside it of the same name, ending .hivevars, such as daily.hivevars, as
    --hivevar PERIOD_END=2026-09-24, one to a line, for your scheduler to pass to Hive with
    the .hql. A Table notebook's .hql is not run whole: a scheduler may run its write() steps'
    Hive outside the Toolbox, passing those lines to Hive, never its create() or seed(). With
    no Hivevar, a .hivevars file an export before wrote is deleted.

    Outside a Table notebook, export_hive() is refused: pass the Statement instead. Its write()
    is refused as project.run_tables refuses it, such as one that gives a read.
    """
    frame = inspect.currentframe().f_back
    # lineage imports this file, so it is read here, when the file is written.
    from .lineage.graph import caller_folder, calling_file

    here = caller_folder(calling_file(frame))
    if s is None:
        return _export_table_hive(here, frame)
    if kinds.kind(s) is None:
        need_statement(s, "export_hive", frame,
                        why="export_hive writes the Hive of one Statement made by "
                        "statement(...), as show_hive shows it, or, given nothing in a Table "
                        "notebook, the Hive of its table.")
    name = name_in(frame, s)
    path = here / f"{name or 'statement'}{_HIVE_FILE_END}"
    # \n line endings on every computer, so a file written again matches the one committed.
    path.write_text(hive_to_show(s, frame, with_hivevars=False) + "\n", encoding="utf-8",
                    newline="\n")
    values = hivevar_values(s)
    # The first Hivevar's NAME, in the header's example; with none, no header is written.
    first = list(values)[0] if values else ""
    use = (f"{_values_worked_out(path)} Pass each line below to Hive with it, as in "
           f"hive --hivevar {first}=... -f {path.name}. {_CHANGE_A_VALUE}")
    hivevars_said = write_hivevars_file(path, values, f"export_hive({name or '...'})", use=use,
                                        said="for your scheduler to pass to Hive.")
    if name is None:
        return ProjectReport([f"Wrote {path.name}, beside your notebook or script: the Hive "
                              "you passed, as show_hive shows it. It is in no variable, so "
                              "the next one in no variable is written over it.",
                              *hivevars_said])
    return ProjectReport([f"Wrote {path.name}, beside your notebook or script: the Hive of "
                          f"{name}, as show_hive shows it.", *hivevars_said])


def _export_table_hive(here: Path, frame: FrameType) -> ProjectReport:
    """export_hive() in a Table notebook: the table's Hive, step by step, into
    <db>__<table>.hql beside the notebook, `here` the notebook's folder, if it can be told."""
    folder = _notebooks_table_folder(here)
    name = TABLE_FOLDER.name_of(folder.name)
    steps = _steps_sent(name, load(name))
    path = folder / f"{folder.name}{_HIVE_FILE_END}"
    # Worked out first: a NAME given two values is refused before any file is written.
    values = hivevar_values_of_each([sent for _, _, sent in steps], "export_hive()")
    held = _steps_held(steps)
    header = (f"The Hive of {name}, generated by export_hive() from the logic cell of "
              f"{folder.name}.ipynb, beside this file. Edit the logic there, not this file: "
              "each export_hive() writes it again, from the notebook as last saved. It holds "
              f"{held}.")
    pieces_of_the_file = [hive_file_header(header)]
    for position, (_, heading, sent) in enumerate(steps, start=1):
        pieces_of_the_file.append(f"-- {position} of {len(steps)}: {heading}\n"
                                  f"{hive_to_show(sent, frame, with_hivevars=False)}")
    # \n line endings on every computer, so a file written again matches the one committed.
    path.write_text("\n\n".join(pieces_of_the_file) + "\n", encoding="utf-8", newline="\n")
    use = (f"{_values_worked_out(path)} {path.name} is never run whole: pass each line below "
           "to Hive when your scheduler runs its write() steps outside the Toolbox, never its "
           "create() or seed(), which a Workflow sends, a seed() once. " + _CHANGE_A_VALUE)
    said = ("for your scheduler to pass to Hive with its write() steps, never its create() or "
            "seed().")
    lines = [f"Wrote {path.name} beside its notebook, the Hive of {held}.",
             *write_hivevars_file(path, values, "export_hive()", use=use, said=said)]
    # Then the Project's Lineage state, as each Project action that changes a table records it.
    recorded_by = f"{TABLE_FOLDER.folder}/{folder.name}/{folder.name}.ipynb export_hive()"
    return ProjectReport([*lines, *record_after_a_change(project_folder(folder), recorded_by)])


def hivevar_values_of_each(sent: list[Statement | SessionSettings | UncheckedStatement
                                      | PythonStep], call: str) -> dict[str, str]:
    """The value of each Hivevar the Statements `sent` hold, by its NAME, in the order they
    hold them, for one .hivevars file. A NAME given two values is refused, since a scheduler
    gives Hive one value for each NAME."""
    values: dict[str, str] = {}
    for s in sent:
        for name, value in hivevar_values(s).items():
            if values.get(name, value) != value:
                refuse(
                    what=f"{call}: the Hivevar {name} is worked out as {values[name]!r} for "
                    f"one Statement and {value!r} for another.",
                    why="The .hivevars file gives Hive one value for each NAME, as a "
                    "scheduler passes it, for every Statement the .hql holds.",
                    fix=f"Give each Hivevar named {name} the same default, or give one a NAME "
                    "of its own, in its Table reference's TAGS.",
                    error=ValueError,
                )
            values[name] = value
    return values


# What a .hivevars file's header ends with when a scheduler passes its lines.
_CHANGE_A_VALUE = ("Change a value where your scheduler passes it, not in this file: each "
                   "export writes it again.")


def _values_worked_out(hql: Path) -> str:
    """What a .hivevars file's header says of its values, and why the .hql beside it, `hql`,
    holds no SET line, when a scheduler passes its lines to Hive with that .hql."""
    return ("Each one's value as it was worked out then, its default or what its Run value "
            f"gave. {hql.name} holds no SET line for them, since Hive lets a SET in the script "
            "beat a value given on its command line.")


def write_hivevars_file(hql: Path, values: dict[str, str], made_by: str, *, use: str,
                        said: str) -> list[str]:
    """Write the .hivevars file beside a .hql file the Toolbox wrote, `hql`: lines starting #
    saying what it is, made by the call `made_by`, then `use`, what the values are and how
    the lines are used; then --hivevar NAME=value for each of `values`, as a command line
    takes it. With no value, one an export wrote before is deleted. What the report says of
    it, a line or none, the line ending with `said`, what the values are for."""
    path = hql.with_suffix(_HIVEVARS_FILE_END)
    if not values:
        if not path.exists():
            return []
        path.unlink()
        return [f"Deleted {path.name}, which an export before this one wrote: the Hive holds "
                "no Hivevar now."]
    about = f"The Hivevars of {hql.name}, beside this file, generated by {made_by}. {use}"
    header = ["# " + line for line in textwrap.wrap(about, width=_HEADER_WIDTH)]
    lines = [f"--hivevar {name}={shlex.quote(value)}" for name, value in values.items()]
    # \n line endings on every computer, so a file written again matches the one committed.
    path.write_text("\n".join([*header, *lines]) + "\n", encoding="utf-8", newline="\n")
    return [f"Wrote {path.name} beside it, the value of each Hivevar its Hive holds, "
            f"{in_words(list(values))}, as worked out now, {said}"]


def hive_file_header(text: str) -> str:
    """Text as the comment lines a .hql file the Toolbox writes starts with: each line starts
    with -- and is at most _HEADER_WIDTH wide after it. export_hive and
    project.export_run_hive write them."""
    return "\n".join("-- " + line for line in textwrap.wrap(text, width=_HEADER_WIDTH))


def _notebooks_table_folder(here: Path) -> Path:
    """The Table folder of the notebook export_hive() runs in: the calling notebook's folder,
    or else the folder you're working in, where Jupyter starts a notebook. Refused when
    neither is a Project's Table folder holding its notebook."""
    for folder in dict.fromkeys([here.resolve(), Path.cwd().resolve()]):
        root = project_folder(folder)
        is_in_tables_folder = root is not None and folder.parent == root / TABLE_FOLDER.folder
        has_its_notebook = (folder / f"{folder.name}.ipynb").is_file()
        if is_in_tables_folder and has_its_notebook:
            return folder
    refuse(
        what="export_hive() was run outside a Table notebook: neither your notebook's folder "
        "nor the folder you're working in is a Table folder of a Project, such as "
        "tables/mart__daily_job_runs/.",
        why="Given nothing, it writes the Hive a Table notebook's logic sends, its create(), "
        "any seed(), its Session settings and its write(), into <db>__<table>.hql beside the "
        "notebook, so it runs in that notebook to know which table's it is.",
        fix="Open the Table notebook, such as "
        "tables/mart__daily_job_runs/mart__daily_job_runs.ipynb, save it, and run its "
        "export_hive() cell, the one after its lineage cell in a notebook made from the "
        "saved_table Template. For one Statement's Hive anywhere, pass it in a variable: "
        "export_hive(weekly) writes weekly.hql beside your notebook or script.",
        error=FileNotFoundError,
    )


def _steps_sent(name: str, logic: TableLogic | tables_9.Logic
                ) -> list[tuple[str, str, Statement | SessionSettings | UncheckedStatement
                                | PythonStep]]:
    """Each step of `name`'s logic in the order it is sent: its name, its heading in the file,
    and what is sent. create(), the Session setting a seed() needs and the seed() a Workflow
    sends, then the Session settings and write() project.run_tables sends, each of several
    writes named by its place, such as write()[0]."""
    steps = []
    if hasattr(logic, "create"):
        steps.append(("create()", "create()", logic.create()))
    if hasattr(logic, "seed"):
        setting = 'hive_settings("dynamic_partitions")'
        steps.append((setting, f"{setting}, sent before seed()",
                      hive_settings("dynamic_partitions")))
        steps.append(("seed()", "seed()", logic.seed()))
    session_settings = getattr(logic, "session_settings", None)
    if session_settings is not None:
        steps.append(("session_settings()", "session_settings()", session_settings()))
    writes = writes_of(name, logic, "export_hive()")
    if len(writes) == 1:
        steps.append(("write()", "write()", writes[0]))
    else:
        steps += [(f"write()[{index}]", f"write()[{index}]", write)
                  for index, write in enumerate(writes)]
    return steps


def _steps_held(steps: list[tuple[str, str, Statement | SessionSettings | UncheckedStatement
                                  | PythonStep]]) -> str:
    """The steps a Table notebook's Hive file holds, counted and named, such as
    "1 step: write()" or "2 steps, in the order they are sent: create() and write()"."""
    held = counted(len(steps), "step")
    if len(steps) > 1:
        held += ", in the order they are sent"
    return f"{held}: {in_words([step for step, _, _ in steps])}"


def _refuse_upgrade_send(*args: object, **kwargs: object) -> NoReturn:
    refuse(what="A table tried to use the warehouse during the Upgrade.",
           why="The Upgrade builds Statements to record Lineage without sending them.",
           fix="Keep warehouse calls out of the table file's imports and write(). "
           "If lookup() reads a value, pass the function to run_value(lookup) where "
           "the value goes. The Upgrade uses a stand-in without calling lookup().",
           error=ValueError)


# Even an import under another name gets these functions during the Upgrade.
_UPGRADE_WAREHOUSE = ModuleType("warehouse")
_UPGRADE_WAREHOUSE.connect = _refuse_upgrade_send
_UPGRADE_WAREHOUSE.query = _refuse_upgrade_send
_UPGRADE_WAREHOUSE.execute = _refuse_upgrade_send


@contextlib.contextmanager
def warehouse_closed_for_upgrade() -> Iterator[None]:
    """Read the new files with no connection. A Building block already in memory
    may still hold the real query or execute, so import those files afresh too.
    Put the notebook's modules back even if a file or the recording fails."""
    folders = ("warehouse", BUILDING_BLOCK.folder, TABLE_FOLDER.folder)

    def project_modules() -> list[str]:
        return [name for name in sys.modules if name.split(".")[0] in folders]

    before = {name: sys.modules.pop(name) for name in project_modules()}
    sys.modules["warehouse"] = _UPGRADE_WAREHOUSE
    try:
        yield
    finally:
        for name in project_modules():
            del sys.modules[name]
        sys.modules.update(before)


def run_query(s: Statement | UncheckedStatement,
              query: Callable[[str], pd.DataFrame] | None = None,
              **removed: object) -> pd.DataFrame | HivePlan:
    """Send a Statement's Hive through your query, and give back the rows it reads.

    >>> run_query(statement(
    ...     SELECT(job_runs.run_id, job_runs.job_id, job_runs.dt),
    ...     FROM(job_runs),
    ...     WHERE(equals(job_runs.status, "FAILED"), last_n_days(job_runs.dt, 2)),
    ... ), query)
       run_id  job_id          dt
    0      97       3  2026-09-23
    1     102       2  2026-09-24

    `query` is your own function, in your Project's warehouse.py: it sends Hive whose rows you
    want back and gives them back as a pandas DataFrame. At work it calls your query API; here
    it reads the Example database. You choose the call: run_query for a Statement that reads
    rows, run_execute(s, execute) for one that changes something.

    It takes a read, a statement(...) with no INSERT_OVERWRITE or INSERT_INTO, and gives back
    its rows, refusing a result that isn't a DataFrame, or that fills the row limit
    set_load_limits(rows=...) set, since it was probably cut short. Given explain(s), it gives
    back Hive's plan as text. Given an Unchecked statement, it sends your text as written,
    gives back its rows, and adds an entry to the Admin log (help(set_admin_log) says where).
    In a Project of Toolbox 9 that log is its admin/log.csv, which gets a line for every
    Statement sent.
    A Hivevar (help(hivevar)) is sent with its value written in its place, since your query
    gives back rows and a SET line gives back none.
    It refuses what changes something, a write, create_table(t), repair_partitions(t),
    compute_statistics(t), an Admin statement and hive_settings(...), saying to send it with
    run_execute; a Python step, which sends nothing; and your execute in query's place, which
    it knows by its name, before anything is sent.
    """
    _refuse_the_other_call("run_query", "execute", "run_execute", removed)
    refuse_removed_arguments("run_query", removed, run_query)
    _need_its_call(s, "run_query", kinds.QUERY, inspect.currentframe().f_back)
    need_warehouse_call("run_query", "query", query,
                        "run_query sends the Hive through your query, which gives back rows.")
    _refuse_a_swap("run_query", "query", query)
    query = logged_in_its_project(query)
    if kinds.kind(s) == kinds.UNCHECKED:
        # No row Load limit: the Toolbox adds no LIMIT to text you wrote, so a full result
        # is a result, not one cut short.
        for name, how in tables_read_and_written(s._text):
            if how == "reads":
                note_read(name)
        rows = logged_run("Unchecked statement", unchecked_call(s),
                          with_hivevar_values(s, s._text), query)
        refuse_what_isnt_a_dataframe(rows)
        return rows
    text = with_hivevar_values(s, to_hive(s))
    if kinds.kind(s) == kinds.PLAN:
        return _plan(query(text))
    for table in tables_read_by(s):
        note_read(table._name, table)
    result = send_logged(s, text, query)
    refuse_what_isnt_a_dataframe(result)
    limit = automatic_limit(s)
    if limit is not None:
        load_limit_rows(len(result), limit)
    return result


def run_execute(s: Statement | SessionSettings | UncheckedStatement,
                execute: Callable[[str], None] | None = None, **removed: object) -> None:
    """Send a Statement's Hive through your execute, which gives back nothing.

    >>> run_execute(hive_settings("dynamic_partitions"), execute)
    execute: SET hive.exec.dynamic.partition=true
    execute: SET hive.exec.dynamic.partition.mode=nonstrict

    `execute` is your own function, in your Project's warehouse.py: it sends Hive that changes
    something, and gives back nothing. At work it calls your API; here the Example database's
    execute stands in for it, printing the first line it is given and changing nothing. You
    choose the call: run_execute for a Statement that changes something, run_query(s, query)
    for one that reads rows.

    It takes a write, create_table(t), repair_partitions(t), compute_statistics(t), an Admin
    statement, hive_settings(...), each of whose SET lines it sends in a call of its own, and
    an Unchecked statement, sent as you wrote it. An Admin or Unchecked statement adds an entry
    to the Admin log: inside a Project, its admin/log.csv, which gets a line for every
    Statement sent (before Toolbox 9, its admin/admin_log.md); outside one, admin_log.md
    beside the script or notebook that sends it (help(set_admin_log)). It gives back None. A
    write that fills Partitions from its rows needs the Session setting "dynamic_partitions"
    sent first, as above, as show_hive prints and help(INSERT_OVERWRITE) explains: run_execute
    sends the write alone. A Statement holding a Hivevar (help(hivevar)) has the SET
    hivevar line of each sent first, one at a time, through your execute. It refuses a read
    and explain(s), whose rows come back only through run_query; a Python step, which sends
    nothing; and your query in execute's place, which it knows by its name, before anything
    is sent.
    """
    _refuse_the_other_call("run_execute", "query", "run_query", removed)
    refuse_removed_arguments("run_execute", removed, run_execute)
    _need_its_call(s, "run_execute", kinds.EXECUTE, inspect.currentframe().f_back)
    need_warehouse_call("run_execute", "execute", execute, "run_execute sends the Hive "
                        "through your execute, which changes something and gives back nothing.")
    _refuse_a_swap("run_execute", "execute", execute)
    execute = logged_in_its_project(execute)
    kind = kinds.kind(s)
    if kind == kinds.SETTINGS:
        for line in s._lines:  # Hive takes one SET per call
            execute(line)
        return
    send_hivevars(s, execute)
    if kind == kinds.UNCHECKED:
        sent = s._text
        logged_run("Unchecked statement", unchecked_call(s), sent, execute)
    elif kind == kinds.ADMIN:
        sent = to_hive(s)
        logged_run("Admin statement", s._admin_call, sent, execute)
    else:
        sent = to_hive(s)
        send_logged(s, sent, execute)
    record_sent(kind, sent, callers_frame())
    if kind == kinds.WRITE:
        record_run_values(sent, s._run_values_given, callers_frame())


def send_logged(s: Statement, text: str, warehouse_call: Callable[[str], object],
                sent_for: str | None = None) -> object:
    """Send a Statement's Hive through your query or execute. One holding an Unchecked
    expression or an Unchecked derived table adds an entry to the Admin log, as an Unchecked
    statement does: its Hive is partly written by hand. `sent_for` says, in its heading, why
    other Hive than the Statement's own was sent, as "compared with the original by
    compare_with_original"."""
    tree = statement_tree(s) if kinds.is_a_query(s) else Node("Null")
    refuse_failed_run_values(tree)
    calls = unchecked_calls(tree)
    if not calls:
        return warehouse_call(text)
    found = {node.kind for node in tree.find_all("Unchecked", "UncheckedSelect")}
    unchecked_pieces = []
    if "Unchecked" in found:
        unchecked_pieces.append("an Unchecked expression")
    if "UncheckedSelect" in found:
        unchecked_pieces.append("an Unchecked derived table")
    kind = f"Statement with {in_words(unchecked_pieces)}"
    if sent_for:
        kind += f", {sent_for}"
    return logged_run(kind, "; ".join(calls), text, warehouse_call)


def _refuse_the_other_call(call: str, other: str, instead: str,
                           removed: dict[str, object]) -> None:
    """Refuse `call` given the other of your two functions, `other`=, which `instead` takes."""
    if other in removed:
        own = "query" if other == "execute" else "execute"
        refuse(
            what=f"{call} was given {other}=, your other call.",
            why=f"{call} sends through your {own} only: you choose which of your two "
            "functions sends a Statement by the function you call.",
            fix=f"To send through your {other}, call {instead}(s, {other}) instead.",
        )


def _refuse_a_swap(call: str, own: str, given: Callable[[str], object]) -> None:
    """Refuse your other function given in `own`'s place, known by its name, such as your
    execute given to run_query: it would get Hive it isn't for."""
    if own == "query":
        other = "execute"
        instead = "run_execute"
        wrong = "a read whose rows it never gives back"
    else:
        other = "query"
        instead = "run_query"
        wrong = "a change sent as a query"
    if getattr(given, "__name__", "") != other:
        return
    refuse(
        what=f"{call} was given your {other} function where your {own} goes.",
        why=f"{call} sends through your {own}; your {other} would get Hive it isn't for, "
        f"{wrong}.",
        fix=f"Pass your {own}: {call}(s, {own}). To send through your {other}, call "
        f"{instead}(s, {other}).",
    )


def _need_its_call(s: object, call: str, through: str, frame: FrameType | None) -> None:
    """Refuse what `call` can't send: anything no maker made, a Python step, and the plain
    mix-up, a step that goes through your other call. `through` is the call it sends
    through."""
    # Also stop run_query and run_execute given the user's own callback.
    if sys.modules.get("warehouse") is _UPGRADE_WAREHOUSE:
        _refuse_upgrade_send()
    kind = kinds.kind(s)
    if kind == kinds.PYTHON:
        _refuse_a_python_step(call, "It sends Hive through your query or execute, and a "
                              "Python step has none")
    if kind is None:
        need_statement(s, call, frame, why=f"{call} writes the Hive of one Statement made by "
                        "statement(...) and sends it.",
                        more=", query" if through == kinds.QUERY else ", execute")
    if kinds.sent_by(s) in (through, kinds.EITHER):
        return
    name = name_in(frame, s) if frame is not None else None
    if through == kinds.QUERY:
        why = ("run_query sends through your query, which gives back rows, and this changes "
               "something and gives back none, so it goes through your execute.")
        fix = f"Send it with run_execute({name or 's'}, execute)."
    else:
        why = ("run_execute sends through your execute, which gives back nothing, and this "
               "reads rows, which come back only through your query.")
        fix = f"Send it with run_query({name or 's'}, query), which gives back its rows."
    refuse(what=f"{call} was given {kinds.WORDS[kind]}.", why=why, fix=fix,
           error=ValueError)


__all__ = ["to_hive", "run_query", "run_execute", "set_load_limits"]
