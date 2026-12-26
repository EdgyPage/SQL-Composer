"""The admin module: changes to your own Saved tables, written and checked for you.

It isn't brought by `from sqlglot_composer import *`. Import it by name:

    from sqlglot_composer import admin

Each function makes an Admin statement, an ordinary Statement that run_execute(s, execute) sends
like any other; admin.move_to_own_folder makes a list of them, sent one at a time, and
admin.check_the_copy compares the counts through your query before it gives the steps that
finish the move. They are:

- drop_table and drop_partitions: drop a table, or some of its Partitions;
- add_columns and change_column: add the columns its Table reference gained, or rename a
  column or change its type;
- set_properties: set its table properties as its Table reference gives them;
- set_location: point a table with no Partitions at the folder its Table reference names;
- add_partitions: add Partitions to its list, each at its own folder;
- move_to_own_folder, then check_the_copy: move it to a folder of its own, copying its rows.

Any other change, such as a rename, TRUNCATE or a view, is Hive you write yourself and send with
unchecked_hive, which checks nothing in it.

show_hive prints, before an Admin statement's Hive, what it changes, what can't be undone, and
what to check first. Each refuses a table that isn't one of your Saved tables: a Table reference
with no location= is a table someone else owns, and the refusal says how to send the change
anyway, with unchecked_hive. Each run of one adds an entry to the Admin log
(help(set_admin_log)).
"""

from __future__ import annotations

import copy
import itertools
import re
import urllib.parse
from collections.abc import Callable
from typing import NoReturn

import pandas as pd

from .core import describe, kinds
from .sql_builder.core.hive_types import hive_type_name, is_type_change_allowed
from .core.clauses import Statement
from .unchecked import logged_run
from .upkeep import ddl_statement
from .core.conditions import Condition
from .sql_builder.core.writing import hive_statement, hive_text
from .core.refusals import (
    need_warehouse_call,
    refuse,
    refuse_removed_arguments,
    refuse_what_isnt_a_dataframe,
)
from .sql_builder.core.shared import (counted, escaped_literal, in_words, python_literal,
                                      singular_or_plural)
from .core.tables import (
    FILE_FORMATS,
    PURGE,
    ROWS_WITH_NO_VALUE,
    Table,
    column_definition,
    create_table,
    need_saved_table,
    partitions_named,
    property_pairs,
    python_text,
    readable,
    same_folder,
    table_node,
)
from .sql_builder.core.trees import Node, combined


# --- Pieces every Admin statement shares ------------------------------------------------------


def _admin_statement(call: str, about: list[str], ddl: Node, hive: str | None = None
                     ) -> Statement:
    """An Admin statement: `ddl` is its tree, or, for an ALTER TABLE, the table it changes,
    whose Hive is `hive`. `about` is what show_hive prints first, an item to a sentence or
    two."""
    s = ddl_statement(kinds.ADMIN, ddl)
    s._admin_hive = hive
    s._admin_call = call
    s._admin_about = about
    return s


def _hive_table_name(t: Table) -> str:
    """The table's name as the Hive writes it."""
    return hive_text(table_node(t._name))


def _hive_string(text: str) -> str:
    """A value in quotes, as the Hive writes it."""
    return hive_text(Node("Literal", this=text, is_string=True))


def _bracketed_lines(lines: list[str]) -> str:
    """Pieces in brackets, one to a line, as create_table writes its columns."""
    return "(\n" + ",\n".join(f"  {line}" for line in lines) + "\n)"


def _set_tblproperties(t: Table, pairs: list[tuple[str, str]]) -> str:
    """ALTER TABLE ... SET TBLPROPERTIES, each property a name and a value."""
    properties = [f"{_hive_string(name)}={_hive_string(value)}" for name, value in pairs]
    return (f"ALTER TABLE {_hive_table_name(t)} SET TBLPROPERTIES "
            + _bracketed_lines(properties))


def _purge_note(t: Table, whose: str) -> str:
    """What dropping does to the files, `whose` being "the table's" or "those Partitions'", by
    the Table reference's purge=."""
    if t._purge:
        return (f"Can't be undone when the table itself has {PURGE} true, as purge=True in its "
                f"Table reference asks: then {whose} files go too, and nothing brings them "
                "back.")
    if not t._partitioned_by:
        found_again = "A table made there again reads them back"
    else:
        found_again = ("The warehouse reads them again once repair_partitions(t) lists their "
                       "Partitions, even in a table made there again, and an INSERT_INTO of "
                       "one of those Partitions adds to its old rows")
    return (f"{whose[0].upper()}{whose[1:]} files stay in the table's folder, {t._location}, "
            f"unless the table itself has {PURGE} true: purge=True isn't in its Table "
            f"reference. {found_again}; only someone with access to the folder can delete "
            "them.")


def _purge_check_first(t: Table) -> str:
    """The Check first item of a drop: where to see whether the table's files go with it."""
    return (f"Check first: DESCRIBE FORMATTED {_hive_table_name(t)} shows, under Table "
            f"Parameters, whether {PURGE} is true in the table itself: that, not the Table "
            "reference, decides whether the files go.")


# --- Dropping ---------------------------------------------------------------------------------


def drop_table(t: Table) -> Statement:
    """Drop one of your Saved tables: the DROP TABLE IF EXISTS Statement.

    >>> from sqlglot_composer import admin
    >>> daily_runs = Table("mart.daily_runs", partitioned_by=["dt"],
    ...     columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    ...     location="/data/your_team/mart.db/daily_runs", purge=True)
    >>> text = show_hive(admin.drop_table(daily_runs))
    -- admin.drop_table(mart.daily_runs) drops the table mart.daily_runs: the warehouse forgets
    -- it, and every Statement that reads it fails until it is created again.
    -- Can't be undone when the table itself has external.table.purge true, as purge=True in its
    -- Table reference asks: then the table's files go too, and nothing brings them back.
    -- Check first: DESCRIBE FORMATTED mart.daily_runs shows, under Table Parameters, whether
    -- external.table.purge is true in the table itself: that, not the Table reference, decides
    -- whether the files go.
    DROP TABLE IF EXISTS mart.daily_runs;

    The warehouse forgets the table, and every Statement that reads it fails until it is
    created again. Whether its files go too is up to the table itself: they go, every
    Partition of it, when the table has external.table.purge true, which purge=True in its
    Table reference asks for. create_table writes it into the table it makes; for a table made
    before you gave its Table reference purge=True, send admin.set_properties(t) first.
    Otherwise the warehouse only forgets the table: its files stay in its folder, and a table
    created there again gets their Partitions back once repair_partitions(t) lists them, or
    adds to a Partition's old rows with INSERT_INTO; one with no partitioned_by= reads them
    back at once. It refuses a table that isn't one of your Saved tables, a Table reference
    with no location=, such as job_runs, which others fill.

    The usual reason is a change to a Saved table's columns that admin.add_columns and
    admin.change_column can't make, such as removing one: drop the table, create it again,
    and write its rows again, with purge=True set in the table first, or the old rows come
    back. IF EXISTS means that sending it for a table that isn't there does nothing, rather
    than failing.
    """
    t = need_saved_table(t, "admin.drop_table(...)")
    call = f"admin.drop_table({t._name})"
    about = [f"{call} drops the table {t._name}: the warehouse forgets it, and every Statement "
             "that reads it fails until it is created again.",
             _purge_note(t, "the table's"), _purge_check_first(t)]
    return _admin_statement(call, about, Node("Drop", target=table_node(t._name)))


def purging_drop_statements(t: Table, call: str) -> list[Statement]:
    """The Admin statements that drop `t` and purge its data with it: external.table.purge set
    true first, so the warehouse deletes the table's files too, then the DROP TABLE."""
    t = need_saved_table(t, call)
    purge_hive = _set_tblproperties(t, [(PURGE, "true")])
    purge_about = [f"{call} sets {PURGE} true on {t._name} first, so dropping it deletes its "
                   "files too."]
    drop_hive = f"DROP TABLE IF EXISTS {_hive_table_name(t)} PURGE"
    drop_about = [f"{call} drops {t._name}, its data and its definition in the warehouse. "
                  "It can't be undone: create the table again and write its rows again.",
                  _purge_check_first(t)]
    return [_admin_statement(call, purge_about, table_node(t._name), purge_hive),
            _admin_statement(call, drop_about, table_node(t._name), drop_hive)]


def drop_partitions(t: Table, *, where: Condition | list[Condition]) -> Statement:
    """Drop some of a Saved table's Partitions: an ALTER TABLE Statement.

    >>> from sqlglot_composer import admin
    >>> daily_runs = Table("mart.daily_runs", partitioned_by=["dt"],
    ...     columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    ...     location="/data/your_team/mart.db/daily_runs", purge=True)
    >>> text = show_hive(admin.drop_partitions(daily_runs,
    ...     where=less_than(daily_runs.dt, "2025-10-01")))
    -- admin.drop_partitions(mart.daily_runs, where=less_than(daily_runs.dt, "2025-10-01")) drops
    -- each Partition of mart.daily_runs where dt < '2025-10-01', every row of it, so no
    -- Statement reads it again.
    -- Can't be undone when the table itself has external.table.purge true, as purge=True in its
    -- Table reference asks: then those Partitions' files go too, and nothing brings them back.
    -- Check first: SHOW PARTITIONS mart.daily_runs lists its Partitions: the ones where dt <
    -- '2025-10-01' go.
    ALTER TABLE mart.daily_runs DROP IF EXISTS PARTITION (dt < '2025-10-01');

    Each Partition of the table that `where` picks goes: every row of it, so no Statement
    reads it again. It is how a Saved table keeps only so many Partitions, and does the job
    TRUNCATE can't: Hive refuses TRUNCATE on an external table, a table whose files are in a
    folder you give, and every table create_table makes is one. The Partitions' files go too
    when the table has external.table.purge true, which purge=True in its Table reference asks
    for (help(admin.drop_table)); otherwise they stay in the table's folder.

    `where` picks Partitions by the table's partition columns, as WHERE(...) picks rows: a
    condition, or a list of conditions that must all hold, each comparing a partition column
    with a value: equals, not_equals, at_least, at_most, more_than, less_than or between, or
    all_of(...) of them. Hive takes these in DROP PARTITION, so one Statement drops every
    Partition they pick. It refuses what DROP PARTITION can't take: any_of(...), a column that
    isn't one of the table's partition columns, a comparison with another column or a
    calculation, and any other condition. It refuses a table with no partitioned_by=, and one
    that isn't one of your Saved tables. The Example database, which is never written to,
    doesn't run it.

    DROP PARTITION has no BETWEEN, so between(...) becomes its two ends; a list's conditions
    are all written in the brackets, each of which must hold:

    >>> print(to_hive(admin.drop_partitions(daily_runs,
    ...     where=between(daily_runs.dt, "2025-01-01", "2025-01-31"))))
    ALTER TABLE mart.daily_runs DROP IF EXISTS PARTITION (dt >= '2025-01-01', dt <= '2025-01-31')
    >>> print(to_hive(admin.drop_partitions(daily_runs,
    ...     where=[at_least(daily_runs.dt, "2025-01-01"),
    ...            less_than(daily_runs.dt, "2025-02-01")])))
    ALTER TABLE mart.daily_runs DROP IF EXISTS PARTITION (dt >= '2025-01-01', dt < '2025-02-01')
    """  # noqa: E501 - its examples' Hive and show_hive's lines are as the Toolbox writes them
    t = need_saved_table(t, "admin.drop_partitions(...)")
    _check_has_partitions(t, "drop_partitions")
    conditions = _checked_conditions(t, where, "drop_partitions")
    call = f"admin.drop_partitions({t._name}, where={python_text(where)})"
    comparisons = []
    for condition in conditions:
        comparisons += _dropped(t, condition._tree, call)
    spec = [hive_text(comparison) for comparison in comparisons]
    table = _hive_table_name(t)
    hive = f"ALTER TABLE {table} DROP IF EXISTS PARTITION ({', '.join(spec)})"
    picked = " and ".join(spec)
    about = [f"{call} drops each Partition of {t._name} where {picked}, every row of it, so no "
             "Statement reads it again.",
             _purge_note(t, "those Partitions'"),
             f"Check first: SHOW PARTITIONS {table} lists its Partitions: the ones where "
             f"{picked} go."]
    return _admin_statement(call, about, table_node(t._name), hive)


def _check_has_partitions(t: Table, function: str) -> None:
    """Refuse a table with no partitioned_by=, which has no Partitions to drop or add, for
    admin.<function>, drop_partitions or add_partitions."""
    if t._partitioned_by:
        return
    if function == "drop_partitions":
        why = "It drops whole Partitions, and a table with no partitioned_by= has none."
        fix = (f"To keep fewer rows, write the table again with INSERT_OVERWRITE({t._alias}), "
               "which replaces all its rows with the ones its Statement gives. To empty it, "
               f"drop it with admin.drop_table({t._alias}) and create it again, after "
               f"admin.set_properties({t._alias}) with purge=True in its Table reference, so "
               "its files go too.")
    else:
        why = ("It adds Partitions, and a table with no partitioned_by= has none: it reads "
               "every file in its folder.")
        fix = (f"To have it read the files of another folder, give its Table reference that "
               f"location= and send admin.set_location({t._alias}).")
    refuse(
        what=f"admin.{function}(...) was given {t._name}, whose Table reference has no "
        "partitioned_by=.",
        why=why,
        fix=fix,
        error=ValueError,
    )


def _checked_conditions(t: Table, where: object, function: str) -> list[Condition]:
    """The conditions of a where= that picks Partitions, admin.<function>'s, drop_partitions'
    or add_partitions', one or a list, refused when it holds what isn't a condition, or
    none."""
    call = f"admin.{function}({t._name}, where=...)"
    if isinstance(where, tuple):
        refuse(
            what=f"{call} was given a tuple in where=.",
            why="where= is a condition, or a list of conditions that must all hold.",
            fix="Write the conditions in square brackets, as a list: where=[..., ...].",
            error=ValueError,
        )
    if isinstance(where, list):
        conditions = list(where)
    else:
        conditions = [where]
    example = f"where=less_than({t._alias}.{t._partitioned_by[0]}, ...)"
    for condition in conditions:
        if not isinstance(condition, Condition):
            refuse(
                what=f"{call} was given {condition!r} in where=, which isn't a condition.",
                why="where= picks Partitions with conditions, as WHERE(...) picks rows.",
                fix=f"Pass a condition, such as {example}.",
            )
    if not conditions:
        refuse(
            what=f"{call} was given no conditions in where=.",
            why="where= says which Partitions it picks.",
            fix=f"Pass at least one, such as {example}.",
        )
    return conditions


# The clauses of ALTER TABLE that name Partitions, as the refusals name them.
_DROP_CLAUSE, _ADD_CLAUSE = "DROP PARTITION", "ADD PARTITION"
# The comparisons DROP PARTITION takes, by the kind of Node a condition holds.
_DROPPED_BY = ("EQ", "NEQ", "LT", "LTE", "GT", "GTE")


def _dropped(t: Table, tree: Node, call: str) -> list[Node]:
    """The comparisons of DROP PARTITION's brackets a condition's tree makes, each a partition
    column of `t`, named alone, against a value; refused where DROP PARTITION can't take it."""
    tree = tree.unnest()
    if tree.kind == "And":
        comparisons = []
        for side in tree.flatten():
            comparisons += _dropped(t, side, call)
        return comparisons
    if tree.kind == "Between":
        name = _partition_compared(t, tree.parts["this"], call, _DROP_CLAUSE)
        low = _value_compared(t, tree.parts["low"], name, call, _DROP_CLAUSE)
        high = _value_compared(t, tree.parts["high"], name, call, _DROP_CLAUSE)
        return [Node("GTE", this=Node("Column", name=name), expression=low),
                Node("LTE", this=Node("Column", name=name), expression=high)]
    if tree.kind in _DROPPED_BY:
        name = _partition_compared(t, tree.parts["this"], call, _DROP_CLAUSE)
        value = _value_compared(t, tree.parts["expression"], name, call, _DROP_CLAUSE)
        return [Node(tree.kind, this=Node("Column", name=name), expression=value)]
    if tree.kind == "Or":
        refuse(
            what=f"{call}: where= holds any_of(...).",
            why="DROP PARTITION drops the Partitions where every comparison it is given holds, "
            "and has no OR.",
            fix="Drop each part with a Statement of its own: one admin.drop_partitions(...) "
            "for each condition any_of(...) joined.",
            error=ValueError,
        )
    refuse(
        what=f"{call}: where= holds {readable(tree)}, which DROP PARTITION can't take.",
        why="DROP PARTITION takes only comparisons of a partition column with a value: =, <>, "
        "<, <=, > and >=.",
        fix="Write the Partitions to drop with equals, not_equals, at_least, at_most, "
        "more_than, less_than or between, each of a partition column and a value.",
        error=ValueError,
    )


def _partition_compared(t: Table, column: Node, call: str, clause: str) -> str:
    """The name of the partition column of `t` a comparison tests, refused when it tests
    anything else, as `clause`, DROP PARTITION or ADD PARTITION, can't."""
    is_own_column = column.kind == "Column" and column.table == t._alias
    if is_own_column and column.name in t._partitioned_by:
        return column.name
    if is_own_column and column.name in t._columns:
        what = f"{t._alias}.{column.name} isn't one of {t._name}'s partition columns"
    elif column.kind == "Column":
        named = f"{column.table}.{column.name}" if column.table else column.name
        what = f"{named} isn't a column of {t._alias}"
    else:
        what = "it compares a calculation, not a partition column"
    refuse(
        what=f"{call}: {what}.",
        why=f"{clause} picks whole Partitions, by the values of the columns the table is "
        "partitioned by, and can't test any other column.",
        fix=f"Compare {t._alias}'s partition columns: {', '.join(t._partitioned_by)}.",
        error=ValueError,
    )


def _value_compared(t: Table, value: Node, name: str, call: str, clause: str) -> Node:
    """The value a partition column is compared with, refused when it isn't a value, which
    `clause`, DROP PARTITION or ADD PARTITION, needs."""
    if value.kind in ("Literal", "Boolean"):
        return value.copy()
    compared = "less_than" if clause == _DROP_CLAUSE else "equals"
    refuse(
        what=f"{call}: {name} is compared with {readable(value)}, which isn't a value.",
        why=f"{clause} compares a partition column with a value written out, such as "
        "'2025-10-01', never with another column or a calculation.",
        fix=f"Compare {name} with a value, such as {compared}({t._alias}.{name}, "
        '"2025-10-01").',
        error=ValueError,
    )


# --- Adding columns ---------------------------------------------------------------------------


def add_columns(t: Table, *, query: Callable[[str], pd.DataFrame] | None = None,
                **removed: object) -> Statement:
    """Add the new columns of a Saved table's Table reference to the table itself.

    >>> import pandas as pd
    >>> from sqlglot_composer import admin
    >>> # the warehouse's answer to DESCRIBE mart.daily_runs
    >>> def query_at_work(hive: str) -> pd.DataFrame:
    ...     return pd.DataFrame([
    ...         ("job_id", "bigint", ""), ("runs", "bigint", ""),
    ...         ("# Partition Information", None, None), ("dt", "string", ""),
    ...     ], columns=["col_name", "data_type", "comment"])
    >>> daily_runs = Table("mart.daily_runs", partitioned_by=["dt"],
    ...     columns={"job_id": "bigint", "runs": "bigint", "fails": "bigint", "dt": "string"},
    ...     location="/data/your_team/mart.db/daily_runs")
    >>> text = show_hive(admin.add_columns(daily_runs, query=query_at_work))
    -- admin.add_columns(mart.daily_runs, query=...) adds the column fails to mart.daily_runs,
    -- after its other columns. The rows already there read NULL in it until they are written
    -- again.
    -- CASCADE adds it to each Partition already in the table too, so a Partition written again
    -- keeps its values.
    -- Hard to undo: Hive drops a column only when every other column is listed again by hand,
    -- with ALTER TABLE ... REPLACE COLUMNS.
    -- Check first: DESCRIBE mart.daily_runs lists the table's columns now.
    ALTER TABLE mart.daily_runs ADD COLUMNS (
      fails BIGINT
    ) CASCADE;

    It sends DESCRIBE through your `query` as it is made, and adds each column of the Table
    reference that the table doesn't have yet. So you add a column by adding its line to the
    Table reference first, after the table's other columns (the lines of its partition
    columns may stay last, as they aren't among them): Hive adds new columns after the table's
    own, and a write fills a table's columns in their order. Then run the Statement it gives,
    with your execute. The rows already in the table read NULL in a new column until they are
    written again. For a table with partitioned_by= it writes CASCADE: each Partition already
    there gets the new columns too. Without it, each of those Partitions would keep its old
    list of columns, and a Partition written again would lose the new columns' values.

    It refuses a table that isn't one of your Saved tables, a Table reference with no new
    column, a new column that isn't after the table's own, and a new partition column, which a
    table can't gain: create a new table with it, and copy the rows in.

    It reads a Project's table file again, so a line you saved in it since you imported the
    table counts.
    """
    refuse_removed_arguments("add_columns", removed, add_columns)
    need_warehouse_call("admin.add_columns", "query", query, "It sends DESCRIBE through your "
                        "query, to see which columns the table has.")
    t = _as_its_file_has_it(need_saved_table(t, "admin.add_columns(...)"))
    call = f"admin.add_columns({t._name}, query=...)"
    described = describe.describe_table(t._name, query, "admin.add_columns(...)")
    new = _new_columns(t, {name.lower() for name in described.columns}, call)
    named = f"{singular_or_plural(len(new), 'the column', 'the columns')} {in_words(new)}"
    them = singular_or_plural(len(new), "it", "them")
    its = singular_or_plural(len(new), "its", "their")
    about = [f"{call} adds {named} to {t._name}, after its other columns. The rows already "
             f"there read NULL in {them} until they are written again."]
    if t._partitioned_by:
        about.append(f"CASCADE adds {them} to each Partition already in the table too, so a "
                     f"Partition written again keeps {its} values.")
    about += ["Hard to undo: Hive drops a column only when every other column is listed again "
              "by hand, with ALTER TABLE ... REPLACE COLUMNS.",
              f"Check first: DESCRIBE {_hive_table_name(t)} lists the table's columns now."]
    return add_columns_statement(t, new, call, about)


def add_columns_statement(t: Table, names: list[str], call: str, about: list[str]
                          ) -> Statement:
    """ALTER TABLE ... ADD COLUMNS for the columns of `t` it names, each with the type `t` gives
    it, with CASCADE in a table with partitioned_by=."""
    return _columns_statement(t, "ADD", names, call, about)


def replace_columns_statement(t: Table, names: list[str], call: str, about: list[str]
                              ) -> Statement:
    """ALTER TABLE ... REPLACE COLUMNS, which leaves `t` the columns it names and drops each
    other, but the partition columns, with CASCADE in a table with partitioned_by=."""
    return _columns_statement(t, "REPLACE", names, call, about)


def _columns_statement(t: Table, verb: str, names: list[str], call: str, about: list[str]
                       ) -> Statement:
    """ALTER TABLE ... ADD COLUMNS or REPLACE COLUMNS, as `verb` says."""
    definitions = [hive_text(column_definition(t, column, call)) for column in names]
    hive = (f"ALTER TABLE {_hive_table_name(t)} {verb} COLUMNS "
            f"{_bracketed_lines(definitions)}")
    if t._partitioned_by:
        hive += " CASCADE"
    return _admin_statement(call, about, table_node(t._name), hive)


def _as_its_file_has_it(t: Table) -> Table:
    """A Project's Saved table as its file on disk gives it now, as its own calls read it; any
    other table as it is."""
    from . import saved_tables  # saved_tables.py imports this file

    if not isinstance(t, saved_tables.SavedTable):
        return t
    with saved_tables.table_read_afresh(t, "admin.add_columns(...)") as table:
        return table


def _new_columns(t: Table, held: set[str], call: str) -> list[str]:
    """The Table reference's columns the table doesn't have, whose own are `held`, in small
    letters: Hive reads a name whatever its capitals. Refused where they can't be added: none, a
    partition column, one without a type, or one before a column the table has."""
    if not held:
        refuse(
            what=f"{call}: DESCRIBE listed no columns for {t._name}.",
            why="It adds the Table reference's columns that the table doesn't have, and can't "
            "tell which those are.",
            fix="Check the table's name, and that your query returns what DESCRIBE prints.",
            error=ValueError,
        )
    partitions = t._partitioned_by
    missing = [column for column in partitions if column.lower() not in held]
    if missing:
        refuse(
            what=f"{call}: {missing[0]} is a partition column in the Table reference, but "
            "not in the table.",
            why="A table can't gain a partition column: each Partition is a folder, and the "
            "table's files are already laid out without it.",
            fix="Create a new table with it, and write its rows into it again; or, if the "
            "table's partition column has another name, correct the Table reference.",
            error=ValueError,
        )
    body = [column for column in t._columns if column not in partitions]
    new = [column for column in body if column.lower() not in held]
    if not new:
        refuse(
            what=f"{call}: {t._name} has every column of its Table reference already.",
            why="It adds the columns the Table reference has and the table doesn't.",
            fix="Add the new column's line to the Table reference first, with its type, after "
            "the other columns.",
            error=ValueError,
        )
    kept = [column for column in body if column.lower() in held]
    if kept and body.index(new[0]) < body.index(kept[-1]):
        refuse(
            what=f"{call}: the Table reference lists {new[0]} before {kept[-1]}, which the "
            "table has already.",
            why="Hive adds new columns after the table's own, and a write fills a table's "
            "columns in their order, so the Table reference lists them in the table's order.",
            fix=f"Move the line of {new[0]} after the line of {kept[-1]}.",
            error=ValueError,
        )
    untyped = [column for column in new if not t._columns[column]]
    if untyped:
        refuse(
            what=f"{call}: {untyped[0]} has no type: its line in the Table reference says "
            "None.",
            why="Hive needs each new column's type to add it.",
            fix=f'Give it its Hive type, such as {escaped_literal(untyped[0])}: "string".',
            error=ValueError,
        )
    return new


# --- Table properties -------------------------------------------------------------------------


def set_properties(t: Table) -> Statement:
    """Set a Saved table's properties as its Table reference gives them.

    >>> from sqlglot_composer import admin
    >>> daily_runs = Table("mart.daily_runs", partitioned_by=["dt"],
    ...     columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    ...     location="/data/your_team/mart.db/daily_runs", purge=True)
    >>> text = show_hive(admin.set_properties(daily_runs))
    -- admin.set_properties(mart.daily_runs) sets 1 table property of mart.daily_runs, as its
    -- Table reference says. Its other properties, and its rows, stay as they are.
    -- With external.table.purge true, dropping the table or its Partitions deletes their files
    -- too, from now on.
    -- Can be undone: change purge=, compression= or properties= in the Table reference back to
    -- what the table had, and send this again.
    -- Check first: DESCRIBE FORMATTED mart.daily_runs lists the table's properties now, under
    -- Table Parameters.
    ALTER TABLE mart.daily_runs SET TBLPROPERTIES (
      'external.table.purge'='true'
    );

    It sets the table's properties to its Table reference's: purge= as external.table.purge,
    compression= and properties=. Change the Table reference, then send this, and
    check_table_reference finds the two alike again. Properties the Table reference doesn't
    give stay as they are, and so do the rows. A compression applies to the files written
    from then on; the files already there keep theirs. It refuses a table that isn't one of
    your Saved tables, and a Table reference that gives none of the three.
    """
    t = need_saved_table(t, "admin.set_properties(...)")
    call = f"admin.set_properties({t._name})"
    pairs = property_pairs(t)
    if not pairs:
        refuse(
            what=f"{call}: its Table reference gives no purge=, compression= or properties=.",
            why="It sets the table's properties to what its Table reference gives.",
            fix="Add purge=, compression= or properties= to its Table(...) call, such as "
            "purge=True, then call it again.",
            error=ValueError,
        )
    hive = _set_tblproperties(t, pairs)
    count = counted(len(pairs), "table property", "table properties")
    about = [f"{call} sets {count} of {t._name}, as its Table reference says. Its other "
             "properties, and its rows, stay as they are."]
    if t._purge is not None:
        if t._purge:
            about.append(f"With {PURGE} true, dropping the table or its Partitions deletes "
                         "their files too, from now on.")
        else:
            about.append(f"With {PURGE} false, dropping the table or its Partitions leaves "
                         "their files in its folder, from now on.")
    if t._compression is not None:
        compression = FILE_FORMATS[t._stored_as][0]
        about.append(f"{compression} applies to the files written from now on; the files "
                     "already there keep theirs.")
    about += ["Can be undone: change purge=, compression= or properties= in the Table "
              "reference back to what the table had, and send this again.",
              f"Check first: DESCRIBE FORMATTED {_hive_table_name(t)} lists the table's "
              "properties now, under Table Parameters."]
    return _admin_statement(call, about, table_node(t._name), hive)


# --- Changing a column ------------------------------------------------------------------------


def change_column(t: Table, column: str, *, name: str | None = None,
                  type: str | None = None) -> Statement:  # noqa: A002 - Hive's own word
    """Rename a column of a Saved table, or change its type, or both.

    >>> from sqlglot_composer import admin
    >>> daily_runs = Table("mart.daily_runs", partitioned_by=["dt"],
    ...     columns={"job_id": "bigint", "runs": "int", "dt": "string"},
    ...     location="/data/your_team/mart.db/daily_runs")
    >>> print(to_hive(admin.change_column(daily_runs, "runs", name="run_count", type="bigint")))
    ALTER TABLE mart.daily_runs CHANGE COLUMN runs run_count BIGINT CASCADE

    `column` is the column's name now; name= is its new name, type= its new type, and
    whichever you leave out stays as it is. Hive changes only the table's definition: no file
    is written. For a table with partitioned_by= it writes CASCADE, so each Partition already
    there changes too, and reads the column as the table does.

    It doesn't edit your Python file. show_hive(...) of it also prints the column's line to
    write in the table's columns=, so your file and the warehouse's table match once you send
    it. In a Project, call the Saved table's own change() instead, as in
    daily_runs.change(execute, rename={"runs": "run_count"}): it sends this, writes the
    table's file and records the change. Change the old name by hand wherever else your code
    uses it, or its next run stops at it.

    By default Hive 3 takes only some new types
    (hive.metastore.disallow.incompatible.col.type.changes): the same type, a wider number
    (tinyint, smallint, int, bigint, decimal, float, double, in that order), or text, such as
    string, from any single value. change_column refuses every other new type before Hive
    does, and a decimal with fewer digits: drop the table, create it again with the new type
    and write its rows again. It refuses a
    partition column, which names the folder of each Partition; a column the table hasn't
    got; a new name another column has; and a table that isn't one of your Saved tables.
    """
    t = need_saved_table(t, "admin.change_column(...)")
    given = [t._name, python_literal(column)]
    if name is not None:
        given.append(f"name={python_literal(name)}")
    if type is not None:
        given.append(f"type={python_literal(type)}")
    call = f"admin.change_column({', '.join(given)})"
    _check_column_to_change(t, column, call)
    new_name = column if name is None else name
    new_type = t._columns[column] if type is None else type
    _check_new_name(t, column, name, type, call)
    # Built before the new type is checked, so a type Hive hasn't got is refused as one.
    change = change_column_statement(t, column, new_name, new_type, call)
    _check_new_type(t, column, new_name, new_type, call)
    line = f"{python_literal(new_name)}: {python_literal(new_type)}"
    change._admin_about.append(
        f"Change the column's line in the table's columns= to match: {line}.")
    return change


def change_column_statement(t: Table, column: str, new_name: str, new_type: str, call: str
                            ) -> Statement:
    """ALTER TABLE ... CHANGE COLUMN for `column`, given its new name and type, with CASCADE in
    a table with partitioned_by=. check_column_change refuses what Hive would."""
    changed = copy.copy(t)
    changed._columns = {**t._columns, new_name: new_type}
    definition = hive_text(column_definition(changed, new_name, call))
    hive = (f"ALTER TABLE {_hive_table_name(t)} CHANGE COLUMN "
            f"{hive_text(Node('Column', name=column))} {definition}")
    if t._partitioned_by:
        hive += " CASCADE"
    about = _change_notes(t, call, column, new_name, new_type)
    return _admin_statement(call, about, table_node(t._name), hive)


def check_column_change(t: Table, column: str, name: str | None, column_type: str | None,
                        call: str) -> None:
    """Refuse what change_column refuses: a column it can't change, a new name or a new type,
    each None where it isn't given."""
    _check_column_to_change(t, column, call)
    _check_new_name(t, column, name, column_type, call)
    _check_new_type(t, column, column if name is None else name,
                    t._columns[column] if column_type is None else column_type, call)


def _check_column_to_change(t: Table, column: object, call: str) -> None:
    """Refuse a column change_column can't change: one the table hasn't got, a partition
    column, or one whose type the Table reference doesn't give."""
    if column not in t._columns:
        refuse(
            what=f"{call}: {t._name} has no column {column}.",
            why="It changes a column the table has, as its Table reference lists them.",
            fix=f"Name one of its columns: {in_words(list(t._columns))}.",
            error=ValueError,
        )
    if column in t._partitioned_by:
        refuse(
            what=f"{call}: {column} is one of {t._name}'s partition columns.",
            why="Each Partition is a folder named for its partition columns' values, such as "
            "dt=2026-09-24, so Hive can't rename or retype one in place.",
            fix="Create a new table with the column as you want it, copy the rows into it, and "
            f"drop this one with admin.drop_table({t._alias}).",
            error=ValueError,
        )
    if t._columns[column] is None:
        refuse(
            what=f"{call}: {column} has no type in the Table reference: its line says None.",
            why="CHANGE COLUMN writes the column's type, and whether Hive takes a new type "
            "depends on the old one.",
            fix=f"Give it the type DESCRIBE {_hive_table_name(t)} shows for it first, such as "
            f'{python_literal(column)}: "bigint".',
            error=ValueError,
        )


def _check_new_name(t: Table, column: str, name: object, column_type: object,
                    call: str) -> None:
    """Refuse change_column's name= and type= where it was given neither, or where name= isn't
    a column's name or is another column's."""
    if name is None and column_type is None:
        refuse(
            what=f"{call} was given neither name= nor type=.",
            why="It renames the column, changes its type, or both.",
            fix='Give name="..." for its new name, type="..." for its new type, or both.',
            error=ValueError,
        )
    new_name = column if name is None else name
    if not isinstance(new_name, str) or not re.fullmatch(r"[a-z_][a-z0-9_]*", new_name):
        refuse(
            what=f"{call}: {new_name!r} isn't a column's name.",
            why="Hive keeps a column's name in small letters, digits and _.",
            fix='Write it like "run_count".',
            error=ValueError,
        )
    if new_name != column and new_name in t._columns:
        refuse(
            what=f"{call}: {t._name} has a column {new_name} already.",
            why="Two columns of a table can't share a name.",
            fix="Give it a name no other column has.",
            error=ValueError,
        )


def _check_new_type(t: Table, column: str, new_name: str, new_type: str, call: str) -> None:
    """Refuse change_column's change where it would change nothing, or where Hive 3 refuses
    the new type by default."""
    old_type = t._columns[column]
    if new_name == column and hive_type_name(new_type) == hive_type_name(old_type):
        refuse(
            what=f"{call} would change nothing: {column} is {old_type} already.",
            why="It renames the column, changes its type, or both.",
            fix="Give the new name or the new type.",
            error=ValueError,
        )
    if not is_type_change_allowed(old_type, new_type):
        _refuse_type_change(t, column, old_type, new_type, call)


def _refuse_type_change(t: Table, column: str, old_type: str, new_type: str,
                        call: str) -> NoReturn:
    """Refuse a type Hive 3 refuses by default for a column of `old_type`."""
    refuse(
        what=f"{call}: {column} is {old_type}, and Hive 3 refuses to make it {new_type}.",
        why="With hive.metastore.disallow.incompatible.col.type.changes true, as Hive 3 sets "
        "it, a column's type changes only to one that holds every value of the old one: a "
        "wider number, or text. The files already written hold the old type's values.",
        fix=f"Give its Table reference purge=True and send admin.set_properties({t._alias}), "
        f"or its old files come back; drop it with admin.drop_table({t._alias}); give its "
        f"Table reference the new type; create it again with create_table({t._alias}); and "
        "write its rows again. "
        "If your warehouse sets that setting false, write the ALTER TABLE yourself and send "
        'it as unchecked_hive("..."), which checks nothing in it.',
        error=ValueError,
    )


def _change_notes(t: Table, call: str, column: str, new_name: str, new_type: str
                  ) -> list[str]:
    """What show_hive prints before change_column's Hive: what changes, what the rows read
    then, and what can't be undone."""
    old_type = t._columns[column]
    changes = []
    if new_name != column:
        changes.append(f"renames the column {column} of {t._name} to {new_name}")
    if hive_type_name(new_type) != hive_type_name(old_type):
        changes.append(f"makes the type of {column} {new_type}, from {old_type}")
    about = [f"{call} {' and '.join(changes)}. No file is written: Hive changes the table's "
             "definition alone."]
    if new_name != column:
        about.append("A file stored as ORC or Parquet names its columns inside it, so the "
                     f"rows written before may read NULL in {new_name}, by how your warehouse "
                     "matches a file's columns: check them after, and write them again if "
                     "they do.")
    if t._partitioned_by:
        about.append("CASCADE changes it in each Partition already in the table too, so each "
                     "reads it as the table does.")
    if new_name != column:
        about.append(f"A new name can be undone: change {new_name} back the same way.")
    if hive_type_name(new_type) != hive_type_name(old_type):
        about.append("A new type can't be undone: Hive 3 refuses to make it the old one again.")
    about += [f"Check first: DESCRIBE {_hive_table_name(t)} lists the table's columns and "
              "their types now."]
    return about


# --- Setting a location -----------------------------------------------------------------------


def set_location(t: Table) -> Statement:
    """Point a Saved table with no Partitions at the folder its Table reference names.

    >>> from sqlglot_composer import admin
    >>> job_teams = Table("mart.job_teams", columns={"job_id": "bigint", "team": "string"},
    ...     location="/data/your_team/mart.db/job_teams")
    >>> print(to_hive(admin.set_location(job_teams)))
    ALTER TABLE mart.job_teams SET LOCATION '/data/your_team/mart.db/job_teams'

    The table reads its files from its Table reference's location= from then on. No file
    moves: the files in its old folder stay there, and it reads none of them; it reads the
    rows of the files in its new folder, none if there are none. So copy the files there
    first, or write the table again after. To put it back, give location= its old folder,
    and send this again.

    It refuses a table with partitioned_by=: each Partition keeps the folder it was added
    at, so the table would go on reading its old Partitions where they are.
    admin.move_to_own_folder(t, query=query) moves such a table, copying its rows. It refuses
    a table that isn't one of your Saved tables, too.
    """
    t = need_saved_table(t, "admin.set_location(...)")
    if t._partitioned_by:
        refuse(
            what=f"admin.set_location(...) was given {t._name}, which has Partitions: its "
            "Table reference has partitioned_by=.",
            why="SET LOCATION changes the table's own folder alone. Each Partition keeps the "
            "folder it was added at, so the table would read its old Partitions where they "
            "are, and only new ones in its new folder.",
            fix=f"Move it with admin.move_to_own_folder({t._alias}, query=query), which "
            "copies its rows into a table at its own folder, then drops the old one.",
            error=ValueError,
        )
    call = f"admin.set_location({t._name})"
    table = _hive_table_name(t)
    hive = f"ALTER TABLE {table} SET LOCATION {_hive_string(t._location)}"
    about = [f"{call} makes {t._name} read its files from {t._location} from now on, the "
             "folder its Table reference's location= names.",
             "No file moves: the files in its old folder stay there, and it reads none of "
             "them. It reads the files in its new folder, none if there are none: copy them "
             "there first, or write the table again after.",
             "Can be undone: give location= its old folder again, and send this again.",
             f"Check first: DESCRIBE FORMATTED {table} shows its folder now, under Location."]
    return _admin_statement(call, about, table_node(t._name), hive)


# --- Adding Partitions ------------------------------------------------------------------------

# The characters Hive writes as %XX in a Partition's folder name, as dt=2026%2F09%2F24 for the
# value 2026/09/24 (FileUtils.escapePathName).
_ESCAPED_IN_A_FOLDER = frozenset('"#%\'*/:=?\\\x7f{[]^') | {chr(code) for code in range(1, 32)}


def add_partitions(t: Table, *, where: Condition | list[Condition],
                   location: str | None = None) -> Statement:
    """Add Partitions to a Saved table's list, each at its own folder, writing no file.

    >>> from sqlglot_composer import admin
    >>> daily_runs = Table("mart.daily_runs", partitioned_by=["dt"],
    ...     columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    ...     location="/data/your_team/mart.db/daily_runs")
    >>> print(to_hive(admin.add_partitions(daily_runs,
    ...     where=is_in(daily_runs.dt, ["2026-09-24", "2026-09-25"]))))
    ALTER TABLE mart.daily_runs ADD IF NOT EXISTS
      PARTITION(dt = '2026-09-24') LOCATION '/data/your_team/mart.db/daily_runs/dt=2026-09-24'
      PARTITION(dt = '2026-09-25') LOCATION '/data/your_team/mart.db/daily_runs/dt=2026-09-25'

    The warehouse keeps a list of each table's Partitions and reads only the folders on it.
    This adds the Partitions `where` names, each at the folder a write would put it in, inside
    the table's own, unless location= gives its folder. It writes and moves no file: the
    table reads the files already in each folder, none if it is empty. IF NOT EXISTS leaves a
    Partition already on the list as it is. repair_partitions(t) adds every folder it finds
    in the table's folder at once; this adds only those you name, at any folder.

    `where` names each Partition by its value, as WHERE(...) picks rows: a condition, or a
    list of conditions that must all hold, each giving every partition column a value, with
    equals, or several, with is_in, all_of(...) of them; each mix of values is one Partition.
    location= is one folder, so it takes one Partition. It refuses any other condition, a
    column named twice or not at all, a column that isn't one of the table's partition
    columns, a table with no partitioned_by=, and one that isn't one of your Saved tables.
    """
    t = need_saved_table(t, "admin.add_partitions(...)")
    _check_has_partitions(t, "add_partitions")
    conditions = _checked_conditions(t, where, "add_partitions")
    call = f"admin.add_partitions({t._name}, where={python_text(where)}"
    if location is not None:
        call += f", location={python_literal(location)}"
    call += ")"
    values = _values_added(t, conditions, call)
    partitions = list(itertools.product(*[values[column] for column in t._partitioned_by]))
    _check_location_given(location, len(partitions), call)
    lines, names = [], []
    for partition in partitions:
        pairs = list(zip(t._partitioned_by, partition, strict=True))
        spec = Node("Partition", expressions=[
            Node("EQ", this=Node("Column", name=column), expression=value.copy())
            for column, value in pairs])
        folder = "/".join(f"{column}={_folder_value(value)}" for column, value in pairs)
        folder_location = location
        if folder_location is None:
            folder_location = t._location.rstrip("/") + "/" + folder
        lines.append(f"  {hive_text(spec)} LOCATION {_hive_string(folder_location)}")
        names.append(folder)
    hive = f"ALTER TABLE {_hive_table_name(t)} ADD IF NOT EXISTS\n" + "\n".join(lines)
    about = _added_notes(t, call, names, location)
    return _admin_statement(call, about, table_node(t._name), hive)


def _values_added(t: Table, conditions: list[Condition], call: str) -> dict[str, list[Node]]:
    """Each partition column of `t` with the values add_partitions' where= gives it, refused
    where a column is given twice or not at all."""
    values: dict[str, list[Node]] = {}
    for condition in conditions:
        for column, given in _values_named(t, condition._tree, call):
            if column in values:
                refuse(
                    what=f"{call}: where= gives {column} twice.",
                    why="ADD PARTITION names each Partition by one value of each partition "
                    "column.",
                    fix=f"Give {column} once: its several values in one is_in(...).",
                    error=ValueError,
                )
            values[column] = given
    for column in t._partitioned_by:
        if column not in values:
            refuse(
                what=f"{call}: where= gives no value for {column}.",
                why="ADD PARTITION names a whole Partition: a value of each partition column, "
                f"{in_words(t._partitioned_by)}.",
                fix=f'Add equals({t._alias}.{column}, "...") to where=, in a list.',
                error=ValueError,
            )
    return values


def _values_named(t: Table, tree: Node, call: str) -> list[tuple[str, list[Node]]]:
    """Each partition column a condition's tree gives values, with them: equals gives one,
    is_in several, all_of(...) its parts'; refused where ADD PARTITION can't take it."""
    tree = tree.unnest()
    if tree.kind == "And":
        named = []
        for side in tree.flatten():
            named += _values_named(t, side, call)
        return named
    if tree.kind in ("EQ", "In"):
        column = _partition_compared(t, tree.parts["this"], call, _ADD_CLAUSE)
        if tree.kind == "In":
            given = tree.parts["expressions"]
        else:
            given = [tree.parts["expression"]]
        values = [_value_compared(t, value, column, call, _ADD_CLAUSE) for value in given]
        _check_no_empty_value(values, column, call)
        return [(column, values)]
    first = t._partitioned_by[0]
    refuse(
        what=f"{call}: where= holds {readable(tree)}, which ADD PARTITION can't take.",
        why="ADD PARTITION names each Partition by its value: one value of each partition "
        "column, as equals(...) gives, or several, as is_in(...) gives, never a range.",
        fix=f'Name the Partitions to add with equals or is_in, such as equals({t._alias}.'
        f'{first}, "2026-09-24").',
        error=ValueError,
    )


def _check_location_given(location: object, count: int, call: str) -> None:
    """Refuse a location= that isn't a folder's path, or one given for several Partitions."""
    if location is None:
        return
    if not isinstance(location, str) or not location.strip():
        refuse(
            what=f"{call}: location= is {location!r}, which isn't a folder.",
            why="location= is the folder of the Partition it adds.",
            fix='Give its path, such as location="/data/landed/2026-09-24", or leave it out '
            "for its own folder inside the table's.",
            error=ValueError,
        )
    if count > 1:
        refuse(
            what=f"{call}: location= is one folder, for one Partition, but where= names "
            f"{count}.",
            why="Two Partitions in one folder would each read the other's files.",
            fix="Add each with a Statement of its own, each with its folder; or leave "
            "location= out, for each its own folder inside the table's.",
            error=ValueError,
        )


def _check_no_empty_value(values: list[Node], column: str, call: str) -> None:
    """Refuse an empty value for a Partition to add, which Hive refuses in a Partition's
    spec."""
    if any(value.kind == "Literal" and not str(value.parts["this"]) for value in values):
        refuse(
            what=f'{call}: {column} is given the empty value "".',
            why="Hive refuses a Partition whose value is empty: a write puts rows with no "
            f"value in a partition column in the Partition {column}={ROWS_WITH_NO_VALUE}.",
            fix=f"Give {column} a value that isn't empty.",
            error=ValueError,
        )


def _folder_value(value: Node) -> str:
    """A Partition's value as its folder's name writes it: its characters Hive escapes as
    %XX, as Hive does."""
    text = str(value.parts["this"])
    if value.kind == "Boolean":
        text = text.lower()
    return "".join(f"%{ord(character):02X}" if character in _ESCAPED_IN_A_FOLDER
                   else character for character in text)


def _added_notes(t: Table, call: str, names: list[str], location: str | None) -> list[str]:
    """What show_hive prints before add_partitions' Hive."""
    partitions = singular_or_plural(len(names), "the Partition", "the Partitions")
    them = singular_or_plural(len(names), "it", "them")
    about = [f"{call} adds {partitions} {in_words(names)} to {t._name}: the warehouse lists "
             f"{them}, and reads the files in its folder, none if it is empty."]
    if location is not None:
        about.append(f"Its folder is {location}, which location= gives, in place of its own "
                     f"inside the table's folder, {t._location}.")
    else:
        about.append(f"Each is at its own folder inside the table's, {t._location}, where a "
                     "write would put it.")
    about += ["No file is written or moved, and a Partition already listed stays as it is.",
              "Can be undone: admin.drop_partitions(t, where=...) takes it off the list again; "
              f"with {PURGE} true in the table, that deletes the files in its folder too.",
              f"Check first: SHOW PARTITIONS {_hive_table_name(t)} lists the Partitions it "
              "has now."]
    return about


# --- Moving a table to its own folder ---------------------------------------------------------

# What the copy is called while the move runs: the table's name with this added.
_MOVING = "_moving"


def move_to_own_folder(t: Table, *, query: Callable[[str], pd.DataFrame] | None = None,
                       **removed: object) -> list[Statement]:
    """Move a Saved table to a folder of its own: the move's first two Statements.

    >>> import pandas as pd
    >>> from sqlglot_composer import admin
    >>> # the warehouse's answer to DESCRIBE FORMATTED, with mart.daily_runs in a shared folder
    >>> def query_at_work(hive: str) -> pd.DataFrame:
    ...     return pd.DataFrame([
    ...         ("job_id", "bigint", ""), ("runs", "bigint", ""),
    ...         ("# Partition Information", None, None), ("dt", "string", ""),
    ...         ("# Detailed Table Information", None, None),
    ...         ("Location:", "hdfs://namenode:8020/data/your_team/tables", None),
    ...         ("Table Type:", "EXTERNAL_TABLE", None),
    ...     ], columns=["col_name", "data_type", "comment"])
    >>> daily_runs = Table("mart.daily_runs", partitioned_by=["dt"],
    ...     columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    ...     location="/data/your_team/mart.db/daily_runs")
    >>> moves = admin.move_to_own_folder(daily_runs, query=query_at_work)
    >>> len(moves)
    2
    >>> print(to_hive(moves[1]))
    INSERT OVERWRITE TABLE mart.daily_runs_moving PARTITION(dt)
    SELECT
      daily_runs.job_id,
      daily_runs.runs,
      daily_runs.dt
    FROM mart.daily_runs AS daily_runs

    A Saved table belongs in its own folder, the one its Table reference's location= names: in
    a folder it shares, two tables read each other's files, and an INSERT OVERWRITE of a
    Partition in one can delete the other's files for that Partition. This sends DESCRIBE
    FORMATTED through your `query` to find where the table is, and returns the first two
    Statements of the move, to send in order with run_execute, one at a time:

    - create a copy, named like the table with _moving added, at the folder the Table
      reference gives the table, its own, stored as the Table reference says;
    - copy the whole table into it with one INSERT OVERWRITE, which, for a table with
      partitioned_by=, fills each Partition from the rows' own values, as any write does, and
      needs the Session setting "dynamic_partitions" sent first.

    Then admin.check_the_copy(t, query=query) compares the rows in the two, Partition by
    Partition, and stops the move, before anything is dropped, if any Partition differs or is
    missing from the copy, such as one written since the copy. Once they match, it gives the
    Statements that finish the move:

    - set external.table.purge to false on the old table, whose folder may hold other
      tables' files, so that dropping it leaves them. A managed table, one whose files the
      warehouse keeps where it chooses, as create_table made them before 5.0, skips this
      step: its files are its own, and go with it;
    - drop the old table;
    - give the copy the table's name: its files stay at its own folder.

    So this gives two Statements, and admin.check_the_copy three more, or two for a managed
    table. Each can be sent again until the old table is dropped: if one fails, fix what it
    says, and send them again from the first. The drop comes only from admin.check_the_copy,
    once the copy holds every row. The rows are copied as the old table reads them, so where
    two tables shared a folder, each read the other's rows too: check them first, or write the
    table again from its source instead. It refuses a table that isn't one of your Saved
    tables, one already at its own folder, and one that lacks a column of its Table reference.
    The Example database is never written to, so it doesn't run the steps.

    show_hive(moves) prints both steps, and at work the move is sent in turn, after the
    Session setting the copy needs:

        run_execute(hive_settings("dynamic_partitions"), execute)
        for step in moves:
            run_execute(step, execute)
        for step in admin.check_the_copy(daily_runs, query=query):
            run_execute(step, execute)
    """
    refuse_removed_arguments("move_to_own_folder", removed, move_to_own_folder)
    need_warehouse_call("admin.move_to_own_folder", "query", query, "It sends DESCRIBE "
                        "FORMATTED through your query, to find the table's folder.")
    t = need_saved_table(t, "admin.move_to_own_folder(...)")
    call = f"admin.move_to_own_folder({t._name}, query=...)"
    described = describe.describe_table(t._name, query, "admin.move_to_own_folder(...)",
                                        formatted=True)
    _check_movable(t, described, call)
    copy_of = _copy_of(t)
    steps = [_create_step(t, copy_of, call, described.managed), _copy_step(t, copy_of)]
    return _numbered(call, steps)


def check_the_copy(t: Table, *, query: Callable[[str], pd.DataFrame] | None = None,
                   **removed: object) -> list[Statement]:
    """Compare a moving table's rows with its copy's, then give the move's last steps.

    >>> import pandas as pd
    >>> from sqlglot_composer import admin
    >>> # the warehouse's answers: DESCRIBE FORMATTED of mart.daily_runs, in a shared folder,
    >>> # then the comparison of the counts, which gives back no rows when they match
    >>> def query_at_work(hive: str) -> pd.DataFrame:
    ...     if not hive.startswith("DESCRIBE"):
    ...         return pd.DataFrame(columns=["dt", "old_rows", "copied_rows"])
    ...     return pd.DataFrame([
    ...         ("job_id", "bigint", ""), ("runs", "bigint", ""),
    ...         ("# Partition Information", None, None), ("dt", "string", ""),
    ...         ("# Detailed Table Information", None, None),
    ...         ("Location:", "hdfs://namenode:8020/data/your_team/tables", None),
    ...         ("Table Type:", "EXTERNAL_TABLE", None),
    ...     ], columns=["col_name", "data_type", "comment"])
    >>> daily_runs = Table("mart.daily_runs", partitioned_by=["dt"],
    ...     columns={"job_id": "bigint", "runs": "bigint", "dt": "string"},
    ...     location="/data/your_team/mart.db/daily_runs")
    >>> finish = admin.check_the_copy(daily_runs, query=query_at_work)
    >>> print(to_hive(finish[1]))
    DROP TABLE IF EXISTS mart.daily_runs

    The middle of admin.move_to_own_folder(t, query=...): send its two steps first, the copy's
    create and the copy of the rows. This sends, through your `query`, the comparison of the
    rows in the table and its copy, Partition by Partition, and stops the move, before anything
    is dropped, if any Partition differs or is missing from the copy, such as one written since
    the copy: send the copy step again, then call it again. Each comparison adds an entry to
    the Admin log. Once they match, it gives the Statements that finish the move, to send in
    order with run_execute:

    - set external.table.purge to false on the old table, whose folder may hold other tables'
      files, so that dropping it leaves them; a managed table skips this step, since its files
      are its own, and go with it;
    - drop the old table;
    - give the copy the table's name: its files stay at its own folder.

    It sends DESCRIBE FORMATTED of the table through your `query` too, to tell a managed table,
    and refuses what admin.move_to_own_folder refuses. The Example database is never written
    to, so it can't make the copy to compare.
    """
    refuse_removed_arguments("check_the_copy", removed, check_the_copy)
    need_warehouse_call("admin.check_the_copy", "query", query, "It compares the rows in the "
                        "table and its copy through your query, which gives back rows.")
    t = need_saved_table(t, "admin.check_the_copy(...)")
    call = f"admin.check_the_copy({t._name}, query=...)"
    described = describe.describe_table(t._name, query, "admin.check_the_copy(...)",
                                        formatted=True)
    _check_movable(t, described, call)
    copy_of = _copy_of(t)
    logged_run("Admin statement", call, hive_statement(_counts_tree(t, copy_of)),
               _query_comparing_counts(t, copy_of, query))
    steps = []
    if not described.managed:
        steps.append(_keep_files_step(t))
    steps += [_drop_step(t, described.managed), _rename_step(t, copy_of)]
    return _numbered(call, steps)


def _copy_of(t: Table) -> Table:
    """The copy a move writes the table into: its Table reference, named with _moving."""
    copy_of = copy.copy(t)
    copy_of._name, copy_of._alias = t._name + _MOVING, t._alias + _MOVING
    return copy_of


def _numbered(call: str, steps: list[Statement]) -> list[Statement]:
    """The steps, each an Admin statement the Admin log names by `call` and its place."""
    for number, step in enumerate(steps):
        step._kind = kinds.ADMIN  # the first step, made by create_table, was marked a create
        step._admin_call = f"{call}[{number}]"
    return steps


def _check_movable(t: Table, described: describe.Description, call: str) -> None:
    """Refuse a table the move can't, or needn't, move."""
    location = described.location
    if not location:
        refuse(
            what=f"{call}: DESCRIBE FORMATTED listed no Location for {t._name}.",
            why="It moves the table only when it isn't at its own folder already.",
            fix="Check that your query returns everything DESCRIBE FORMATTED prints.",
            error=ValueError,
        )
    managed = described.managed
    if not managed and not t._partitioned_by and _inside(t._location, location):
        refuse(
            what=f"{call}: {t._name}'s own folder, {t._location}, is inside the folder it is "
            f"in now, {location}.",
            why="A table with no partitioned_by= reads every file under its folder, the "
            "folders inside it too where the warehouse is set to, so the old table could read "
            "the copy's files as its own while the move runs.",
            fix="Give its Table reference a location= outside that folder, and move it there.",
            error=ValueError,
        )
    if not managed and same_folder(location, t._location):
        refuse(
            what=f"{call}: {t._name} is at its own folder already, {location}.",
            why="There is nothing to move.",
            fix="Leave it where it is; check_table_reference(t, query=...) says whether "
            "anything else differs.",
            error=ValueError,
        )
    lacking = [column for column in t._columns if column not in described.columns]
    if lacking:
        refuse(
            what=f"{call}: {t._name} has no column {lacking[0]}, which its Table reference "
            "lists.",
            why="The move copies the Table reference's columns from the table, so each must "
            "be there.",
            fix="Make the Table reference match the table first: "
            "check_table_reference(t, query=...) lists what differs.",
            error=ValueError,
        )


def _inside(folder: str, other: str) -> bool:
    """Whether `folder` is inside `other`, compared without their storage's name."""
    path = urllib.parse.urlsplit(folder).path.rstrip("/")
    return path.startswith(urllib.parse.urlsplit(other).path.rstrip("/") + "/")


def _create_step(t: Table, copy_of: Table, call: str, managed: bool) -> Statement:
    """The move's first step: create the copy at the table's own folder."""
    folder = copy_of._location
    about = [f"{call} moves {t._name} to its own folder, {folder}. This first step creates "
             f"{copy_of._name} there, and the next copies the table's rows into it. Then "
             f"admin.check_the_copy compares the two and gives the steps that drop {t._name} "
             "and give the copy its name. Send them in order, one at a time."]
    if managed:
        about.append("The old table's files are dropped with it: it is managed, so its files "
                     "are its own.")
    else:
        about.append("The old table's files stay where they are, since its folder may hold "
                     "other tables' files too: ask whoever looks after the folder before "
                     "deleting any.")
    statement = create_table(copy_of, may_exist=True)
    statement._admin_about = about
    return statement


def _aliased_column(t: Table, column: str) -> Node:
    """A column of `t`, named by the table's alias, as job_runs.dt."""
    return Node("Column", name=column, table=t._alias)


def _copy_step(t: Table, copy_of: Table) -> Statement:
    """One INSERT OVERWRITE of the whole table into its copy, its Partitions filled from the
    rows, so the partition columns come last, in partitioned_by order."""
    partitions = t._partitioned_by
    columns = [column for column in t._columns if column not in partitions] + partitions
    # PARTITION(region, dt): none named, so each is filled from the rows.
    partition = partitions_named(t, None, "admin.move_to_own_folder",
                                 "then the copy fills each partition column from the rows").tree
    select = Node("Select", outputs=[_aliased_column(t, column) for column in columns],
                  source=table_node(t._name, alias=t._alias))
    tree = Node("Insert", target=table_node(copy_of._name, partition=partition), select=select,
                overwrite=True)
    about = [f"Copies all of {t._name}'s rows into {copy_of._name}."]
    if partitions:
        about.append(f"It fills {', '.join(partitions)} from the rows, which needs the Session "
                     'setting "dynamic_partitions": send run_execute(hive_settings('
                     '"dynamic_partitions"), execute) before it.')
    return _admin_statement("", about, tree)


def _partition_value(t: Table, column: str) -> Node:
    """A partition column's value as text, rows with none counted as Hive names their
    Partition, so that a comparison by = matches them too."""
    return Node("Coalesce", this=Node("Cast", this=_aliased_column(t, column), to="STRING"),
                expressions=[Node("Literal", this=ROWS_WITH_NO_VALUE, is_string=True)])


def _counts(t: Table, name: str) -> Node:
    """Each Partition's count of rows in a table, or the whole table's, as a Derived table
    named `name`."""
    counted = Node("Alias", this=Node("Count", this=Node("Star")), alias="row_count")
    source = table_node(t._name, alias=t._alias)
    partitions = t._partitioned_by
    if not partitions:
        select = Node("Select", outputs=[counted], source=source)
    else:
        values = [Node("Alias", this=_partition_value(t, column), alias=column)
                  for column in partitions]
        select = Node("Select", outputs=[*values, counted], source=source,
                      group_by=[_partition_value(t, column) for column in partitions])
    return Node("CTE", this=select, alias=name)


def _counts_tree(t: Table, copy_of: Table) -> Node:
    """The comparison: each Partition whose rows differ between the table and its copy."""
    old = Node("Column", name="row_count", table="old_counts")
    new = Node("Column", name="row_count", table="copied_counts")
    partitions = t._partitioned_by
    outputs = [Node("Column", name=column, table="old_counts") for column in partitions]
    outputs += [Node("Alias", this=old.copy(), alias="old_rows"),
                Node("Alias", this=new.copy(), alias="copied_rows")]
    if partitions:
        same_partition = []
        for column in partitions:
            same_partition.append(Node(
                "EQ", this=Node("Column", name=column, table="copied_counts"),
                expression=Node("Column", name=column, table="old_counts")))
        join = Node("Join", how="LEFT JOIN", this=table_node("copied_counts"),
                    on=combined("And", same_partition))
    else:
        join = Node("Join", how="CROSS JOIN", this=table_node("copied_counts"), on=None)
    differs = Node("Or", this=Node("Is", this=new.copy(), expression=Node("Null")),
                   expression=Node("NEQ", this=new.copy(), expression=old.copy()))
    return Node("Select",
                derived_tables=[_counts(t, "old_counts"), _counts(copy_of, "copied_counts")],
                outputs=outputs, source=table_node("old_counts"), joins=[join], where=differs)


def _query_comparing_counts(t: Table, copy_of: Table, query: Callable[[str], pd.DataFrame]
                     ) -> Callable[[str], pd.DataFrame]:
    """How check_the_copy sends the comparison: through `query`, refusing any Partition that
    differs. Rows with no value in a partition column are counted under ROWS_WITH_NO_VALUE, as
    Hive names their Partition."""
    def compare(hive: str) -> pd.DataFrame:
        result = query(hive)
        refuse_what_isnt_a_dataframe(result)
        if len(result) == 0:
            return result
        _refuse_differing_counts(t, copy_of, result)
    return compare


def _refuse_differing_counts(t: Table, copy_of: Table, differing: pd.DataFrame) -> NoReturn:
    """Stop the move: the comparison found Partitions whose rows differ, or are missing."""
    where = ""
    missing = ""
    if t._partitioned_by:
        where = f" in {counted(len(differing), 'Partition')}"
        missing = (" Where copied_rows is empty (NaN), that Partition is missing from the "
                   "copy: it was written since the copy was made.")
    refuse(
        what=f"The move of {t._name} stopped: its copy, {copy_of._name}, doesn't hold the "
        f"same number of rows{where}:\n" + differing.to_string(index=False),
        why="The old table is dropped only once all of it is copied, so nothing was "
        "dropped.",
        fix="Send the copy step again, moves[1], which copies the whole table as it is now, "
        "then call admin.check_the_copy again." + missing,
        error=ValueError,
    )


def _keep_files_step(t: Table) -> Statement:
    """The step that sets purge to false on the old table, so dropping it leaves its files."""
    hive = _set_tblproperties(t, [(PURGE, "false")])
    about = [f"Sets {PURGE} to false on {t._name}, so that dropping it next leaves the "
             "files in its folder, which other tables may read."]
    return _admin_statement("", about, table_node(t._name), hive)


def _drop_step(t: Table, managed: bool) -> Statement:
    """The step that drops the old table, once its copy holds every row."""
    if managed:
        gone = "its files go too, since it is managed"
    else:
        gone = "its files stay in the folder it shared"
    about = [f"Drops the old {t._name}: {gone}. Can't be undone: admin.check_the_copy gives "
             "it only once the copy holds every row."]
    return _admin_statement("", about, Node("Drop", target=table_node(t._name)))


def _rename_step(t: Table, copy_of: Table) -> Statement:
    """The move's last step: give the copy the table's name."""
    hive = f"ALTER TABLE {_hive_table_name(copy_of)} RENAME TO {_hive_table_name(t)}"
    about = [f"Gives {copy_of._name} the name {t._name}. Its files stay at its own folder, "
             f"{copy_of._location}. If this step fails, send it alone again."]
    return _admin_statement("", about, table_node(copy_of._name), hive)


__all__ = ["drop_table", "drop_partitions", "add_columns", "set_properties",
           "move_to_own_folder", "check_the_copy", "change_column", "set_location",
           "add_partitions"]
