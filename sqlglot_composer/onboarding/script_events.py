"""What a Conversion's scripts do to each of their tables, step by step.

`ScriptEvents` reads the statements of a batch, in the order they run, as what happens to each
table: it is made, dropped or emptied, whole or one Partition at a time; written, each write
adding rows or replacing some; and read by another write. Everything a Conversion says of a
table comes from these events: which writes its one write() stacks and which it leaves out,
whether it replaces or adds, its KIND and WRITE, the lines convert prints of the rows write()
keeps, and each refusal.

A table's write() is one Statement, so a write that reads a table between two of its fills
can't read it in dev as its script does: `settle_reads` folds the rows the table held then into
that write, as a CTE, or refuses.
"""

from __future__ import annotations

import ast
import keyword
from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlglot import exp

from .. import admin
from ..core.conditions import at_least, at_most
from ..core.tables import Table
from ..running import to_hive
from ..sql_builder.core.hive_types import NUMBER_RANKS
from ..core.script_tags import is_filled_in_later, tag_name
from ..sql_builder.core.shared import (
    day_written,
    in_words, number_read_from, possessive, python_literal,
    singular_or_plural, split_table_name, unset_variables_in, with_article,
    with_variables_filled_in,
)
from ..sql_builder.core.writing import sql_text
from ..decision_types import TableKind, TableWrite
from . import converting
from .converting import (
    AS_IT_WAS, CREATE, CREATE_AS, DELETED, DROPPED, FOLDED, INSERT, MAKES, NOTHING, ONE_FROM,
    PARTITION_DROPPED, PROPERTIES_SET, QUERY, READ_AT, SETTING, SETTLED, TRUNCATED, WRITES,
    BatchStatement, ConversionRefused, insert_partitions, is_overwrite, names_given_by,
    selects_stacked, static_partition,
)

# --- The order the statements run in ---------------------------------------------------------


def in_batch_order(statements: list[BatchStatement]) -> list[BatchStatement]:
    """The statements in the order they run: each script whole, after those that write a table
    it reads and doesn't fill itself first, and otherwise in the order given. Where two scripts
    each read what the other writes, each statement comes after the writes it reads, and after
    those before it in its script that share a table with it. Two tables that read each other
    are refused, naming each."""
    scripts = list(dict.fromkeys(each.script for each in statements))
    waits_for = {script: set() for script in scripts}
    for reader, writer in _reads_across_scripts(statements):
        waits_for[statements[reader].script].add(statements[writer].script)
    ordered: list[str] = []
    while len(ordered) < len(scripts):
        ready = [script for script in scripts
                 if script not in ordered and waits_for[script] <= set(ordered)]
        if not ready:
            return _in_statement_order(statements)
        ordered.append(ready[0])
    # A sort keeps the order of those of one script.
    return sorted(statements, key=lambda each: ordered.index(each.script))


def _reads_across_scripts(statements: list[BatchStatement]) -> list[tuple[int, int]]:
    """Each write that reads a table another script writes, and that script's write of it, by
    their places. One whose own script writes the table before it reads that."""
    found = []
    for number, reader in enumerate(statements):
        for table in reader.reads if reader.kind in WRITES else []:
            writers = [place for place, each in enumerate(statements)
                       if each.kind in WRITES and each.table == table]
            own = [place for place in writers
                   if statements[place].script == reader.script and place < number]
            if not own:
                found += [(number, place) for place in writers
                          if statements[place].script != reader.script]
    return found


def _in_statement_order(statements: list[BatchStatement]) -> list[BatchStatement]:
    """The statements of scripts that read one another, each after those it follows."""
    after: list[set[int]] = [set() for _ in statements]
    for reader, writer in _reads_across_scripts(statements):
        after[reader].add(writer)
    for number, each in enumerate(statements):
        after[number] |= {place for place, earlier in enumerate(statements[:number])
                          if earlier.script == each.script and _must_follow(each, earlier)}
    ordered: list[int] = []
    while len(ordered) < len(statements):
        ready = [number for number in range(len(statements))
                 if number not in ordered and after[number] <= set(ordered)]
        if not ready:
            left = sorted({each.table for number, each in enumerate(statements)
                           if number not in ordered and each.table})
            _refuse_a_loop(left)
        ordered.append(ready[0])
    return [statements[number] for number in ordered]


def _must_follow(statement: BatchStatement, earlier: BatchStatement) -> bool:
    """Whether a statement keeps its place after an earlier one of its script: one of the two
    is a SET line, or changes a table the other names."""
    if SETTING in (statement.kind, earlier.kind):
        return True
    changed, changed_earlier = statement.table, earlier.table
    return (changed is not None and changed in (changed_earlier, *earlier.reads)
            or changed_earlier is not None and changed_earlier in statement.reads)


def _refuse_a_loop(tables: list[str]) -> None:
    raise ConversionRefused(
        f"{in_words(tables)} each read the other, so neither can be written first",
        what="can't order the writes of these scripts",
        fix="In a copy of the scripts, change the queries so one can run first. Then convert "
        "the copy")


def tables_in_order(ordered: list[BatchStatement]) -> list[str]:
    """Each table the batch makes, once, in the order of its first statement, but after each
    table its writes read that a statement before them makes: a CREATE of its columns may stand
    above those."""
    first_made: dict[str, int] = {}
    for number, statement in enumerate(ordered):
        if statement.kind in MAKES:
            first_made.setdefault(statement.table, number)
    placed: list[str] = []

    def place(table: str, waiting: tuple[str, ...]) -> None:
        if table in placed or table in waiting:
            return
        for number, each in enumerate(ordered):
            if each.kind in WRITES and each.table == table and not each.is_for_next_run:
                for read in each.reads:
                    is_made_before = first_made.get(read, number) < number
                    is_made_for_a_view = converting.is_a_view(each) and read in first_made
                    if is_made_before or is_made_for_a_view:
                        place(read, (*waiting, table))
        placed.append(table)

    for table in first_made:
        place(table, ())
    return placed


# --- Some of a table's Partitions ------------------------------------------------------------


@dataclass(frozen=True)
class PartitionValue:
    """A value a partition column is compared with, with no quotes: `text`, its SET values
    filled in; as the script writes it; and `by_variables`, the same with each variable of
    another's value written as that other one, so two written alike move together."""

    text: str
    written: str
    by_variables: str

    def moves(self) -> bool:
        """Whether another run may give it another value: it holds a variable or a tag."""
        return is_filled_in_later(self.written)

    def is_one_only_now(self, other: PartitionValue) -> bool:
        """Whether a comparison with another holds only while a SET line gives its value."""
        return (self.moves() or other.moves()) and self.by_variables != other.by_variables


@dataclass(frozen=True)
class Condition:
    """What one partition column is held to: how it compares, as sqlglot's class of it, or None
    where that can't be read; the values, or, where how is None, the condition as Hive; and the
    column's type, "" where nothing tells it."""

    column: str
    how: type[exp.Expression] | None
    values: tuple[PartitionValue, ...]
    kind: str

    def holds_for(self, value: PartitionValue) -> bool | None:
        """Whether a Partition with this value meets it, on this run and the next; None where
        the text doesn't tell, or it does only while a SET line gives the value it does."""
        if self.how is None:
            return None
        found = [self._holds_beside(value, other) for other in self.values]
        if True in found:
            return True
        return None if None in found else False

    def _holds_beside(self, value: PartitionValue, other: PartitionValue) -> bool | None:
        """The same, beside one of its values."""
        if self.how in (exp.EQ, exp.In) and value.text == other.text:
            return None if value.is_one_only_now(other) else True
        if is_filled_in_later(value.text) or is_filled_in_later(other.text):
            return None
        if self.how in (exp.EQ, exp.In):
            number = number_read_from(value.text)
            looks_alike = (not self.kind and number is not None
                           and number == number_read_from(other.text))
            return None if looks_alike else False
        holds = _compared_in_order(value.text, self.how, other.text, self.kind)
        return None if holds and value.is_one_only_now(other) else holds


_IN_ORDER = {exp.LT: "<", exp.LTE: "<=", exp.GT: ">", exp.GTE: ">="}
_TURNED_ROUND = {exp.EQ: exp.EQ, exp.LT: exp.GT, exp.LTE: exp.GTE, exp.GT: exp.LT,
                 exp.GTE: exp.LTE}


def _is_a_number(kind: str) -> bool:
    return kind.partition("(")[0] in NUMBER_RANKS


def _as_hive_keeps_it(text: str, kind: str) -> str:
    """A partition value as its column keeps it: with no quotes, and a number's written one
    way, 9 for '09'."""
    text = text.strip("'\"")
    number = number_read_from(text) if _is_a_number(kind) else None
    if number is None:
        return text
    return str(int(number)) if number == int(number) else str(number)


def _compared_in_order(value: str, how: type[exp.Expression], other: str,
                       kind: str) -> bool | None:
    """Whether value < other, or another comparison in order, holds: of numbers, or of text, as
    a string or a date is; None where the type doesn't tell which."""
    pair: tuple[object, object] = (value, other)
    if _is_a_number(kind):
        pair = (number_read_from(value), number_read_from(other))
        if None in pair:
            return None
    elif not kind and (day_written(value) is None or day_written(other) is None
                       or len(value) != len(other)):
        return None
    low, high = pair
    return {"<": low < high, "<=": low <= high, ">": low > high,
            ">=": low >= high}[_IN_ORDER[how]]


@dataclass(frozen=True)
class Region:
    """Some of a table's Partitions: those that meet each condition, or all, with none."""

    conditions: tuple[Condition, ...] = ()

    def values(self) -> dict[str, PartitionValue]:
        """The value of each column held to one."""
        return {each.column: each.values[0] for each in self.conditions if each.how is exp.EQ}

    def is_within(self, other: Region) -> bool:
        """Whether each of these Partitions is surely one of the other's."""
        values = self.values()
        return all(each.column in values and each.holds_for(values[each.column]) is True
                   for each in other.conditions)

    def is_apart(self, other: Region) -> bool:
        """Whether no Partition can be one of both."""
        return self._misses(other) or other._misses(self)

    def _misses(self, other: Region) -> bool:
        values = self.values()
        return any(each.column in values and each.holds_for(values[each.column]) is False
                   for each in other.conditions)

    def is_one_only_now(self, other: Region) -> bool:
        """Whether these are the other's Partitions on this run alone, by a SET value."""
        values, others = self.values(), other.values()
        return (values.keys() == others.keys()
                and all(value.text == others[column].text for column, value in values.items())
                and any(value.is_one_only_now(others[column])
                        for column, value in values.items()))

    def in_words(self) -> str:
        signs = {**_IN_ORDER, exp.EQ: "="}
        parts = []
        for each in self.conditions:
            if each.how is None:
                parts.append(each.values[0].written)
                continue
            values = ", ".join(f"'{value.written}'" for value in each.values)
            parts.append(f"{each.column} {signs.get(each.how, 'IN')} {values}".rstrip())
        return ", ".join(parts)


def _is_a_value(node: exp.Expression) -> bool:
    """Whether Hive is a plain value, a variable or a Script tag."""
    return (isinstance(node, (exp.Literal, exp.Parameter))
            or isinstance(node, exp.Column) and tag_name(node.name) is not None)


@dataclass
class SetValues:
    """What the SET lines before a statement give each variable, by its namespace and name: its
    value, as converting.values_set_before gives it, and that value with each variable it holds
    left in it, or else the variable."""

    values: dict[str, str]
    by_variables: dict[str, str] = field(default_factory=dict)

    def add_by_variables(self, setting: str) -> None:
        """Take in what a SET line's value is by the variables it holds."""
        name, value = converting.variable_set(setting)
        by_variables = f"${{{name}}}"
        if is_filled_in_later(value):
            by_variables = with_variables_filled_in(value, self.by_variables)
        self.by_variables[name] = by_variables

    def partition_value(self, hive: str, kind: str) -> PartitionValue:
        """A partition column's value, as the statement writes it."""
        return PartitionValue(
            _as_hive_keeps_it(with_variables_filled_in(hive, self.values), kind),
            _as_hive_keeps_it(hive, kind),
            _as_hive_keeps_it(with_variables_filled_in(hive, self.by_variables), kind))


def _conditions_of(node: exp.Expression, kinds: dict[str, str], given: SetValues,
                   called: str = "") -> list[Condition]:
    """What a comparison of a column with plain values holds it to; a BETWEEN's two. [] for any
    other, or for a column of another table than the one `called` so."""

    def condition(column: exp.Expression, how: type[exp.Expression],
                  values: list[exp.Expression]) -> list[Condition]:
        if not isinstance(column, exp.Column) or column.table.lower() not in ("", called):
            return []
        if not all(_is_a_value(each) for each in values):
            return []
        name = column.name.lower()
        kind = kinds.get(name, "")
        return [Condition(name, how, tuple(given.partition_value(sql_text(each), kind)
                                           for each in values), kind)]

    if isinstance(node, exp.Between):
        return [*condition(node.this, exp.GTE, [node.args["low"]]),
                *condition(node.this, exp.LTE, [node.args["high"]])]
    if isinstance(node, exp.In) and node.expressions:
        return condition(node.this, exp.In, node.expressions)
    if type(node) not in _TURNED_ROUND:
        return []
    if _is_a_value(node.this):
        return condition(node.expression, _TURNED_ROUND[type(node)], [node.this])
    return condition(node.this, type(node), [node.expression])


# --- A table's rows, event by event ----------------------------------------------------------


@dataclass
class Fill:
    """A write whose rows a table holds: the Partitions its PARTITION(...) names, those its
    rows are sure to be in, and whether they are beside rows held before the run."""

    write: BatchStatement
    region: Region
    rows: Region
    adds: bool = False


@dataclass
class Emptying:
    """A statement that takes out every row of some Partitions, or of the table."""

    by: BatchStatement
    region: Region

    def is_whole(self) -> bool:
        return not self.region.conditions


@dataclass
class TableState:
    """What a table holds at one point of the scripts: its fills; what was emptied of the rows
    held before the run; each emptying that may have taken rows of a fill, where the script
    doesn't show; each write taken out, with what did; and why no one write gives its fills."""

    fills: list[Fill] = field(default_factory=list)
    emptied: list[Emptying] = field(default_factory=list)
    unsure: list[Emptying] = field(default_factory=list)
    taken_out: list[tuple[BatchStatement, BatchStatement]] = field(default_factory=list)
    refusal: ConversionRefused | None = None

    def empty(self, emptying: Emptying) -> None:
        """Take out what a DROP, a TRUNCATE or a write of the whole table does."""
        if emptying.is_whole():
            self.taken_out += [(each.write, emptying.by) for each in self.fills]
            # A DROP or a TRUNCATE before a write of the whole table still says why it is new.
            if emptying.by.kind in WRITES and self.emptied:
                before = self.emptied[0]
                if before.is_whole() and before.by.kind not in WRITES:
                    emptying = before
            self.emptied = [emptying]
            self.fills, self.unsure, self.refusal = [], [], None
            return
        gone = [each for each in self.fills if each.rows.is_within(emptying.region)]
        self.taken_out += [(each.write, emptying.by) for each in gone]
        self.fills = [each for each in self.fills if each not in gone]
        if all(each.rows.is_apart(emptying.region) for each in self.fills):
            self.emptied.append(emptying)
        else:
            self.unsure.append(emptying)

    def replace(self, fill: Fill) -> None:
        """Take out what an INSERT OVERWRITE of some Partitions does."""
        kept = []
        is_fixed = _fills_one_partition(fill.write)
        for each in self.fills:
            if is_fixed and each.region.is_within(fill.region):
                self.taken_out.append((each.write, fill.write))
                continue
            kept.append(each)
            are_named = is_fixed and _fills_one_partition(each.write)
            is_sure = are_named and each.region.is_apart(fill.region)
            if is_sure or self.refusal is not None:
                continue
            why = (f"{fill.write.where()} may replace rows {each.write.where()} writes, and "
                   "the script doesn't show whether it does")
            fix = _fix_by_joining_or_taking_out(each.write, fill.write)
            if are_named and each.region.is_one_only_now(fill.region):
                why = (f"On this run, {each.region.in_words()} and "
                       f"{fill.region.in_words()} are one Partition, but on another run "
                       "they can be two")
                fix = f"{_fix_by_one_value(each.region, fill.region)}. Or, {fix}"
            self.refusal = _refusal_to_stack(each.write, fill.write, why, fix)
        self.fills = kept
        if is_fixed:
            self.emptied.append(Emptying(fill.write, fill.region))

    def add(self, fill: Fill) -> None:
        for each in self.unsure:
            if not each.region.is_apart(fill.rows) and self.refusal is None:
                self.refusal = _refusal_to_stack(
                    each.by, fill.write, f"{each.by.where()} empties Partitions, and the "
                    "script doesn't show which rows written before it they hold",
                    "give each INSERT's Partition its value, as in PARTITION (dt='...')")
        self.fills.append(fill)

    def is_cleared(self, region: Region) -> bool:
        """Whether these Partitions hold no row from before the run."""
        return any(region.is_within(each.region) for each in self.emptied)

    def is_refilled(self, region: Region) -> bool:
        """Whether a fill's write replaces these Partitions: they are in the one it names, or
        the one its rows fall in, which it leaves as it was only where it has no rows."""
        return any(_fills_one_partition(each.write) and region.is_within(each.region)
                   or _is_one_partition(each) and region.is_within(each.rows)
                   for each in self.fills)

    def always_has_rows(self, region: Region) -> bool:
        """Whether a fill gives these Partitions a row whatever its SELECT reads."""
        return any(region.is_within(each.rows) and _is_one_partition(each)
                   and any(map(converting.always_gives_a_row,
                               selects_stacked(converting.query_of(each.write))))
                   for each in self.fills)

    def fills_in(self, region: Region) -> list[Fill]:
        """The fills whose rows may be in these Partitions."""
        return [each for each in self.fills if not each.rows.is_apart(region)]


@dataclass
class TableEffect:
    """What the scripts do to a table in all: the state its write() gives, the statement that
    empties it after its last write, if one does, and whether write() replaces what each
    Partition it fills held, or adds to it."""

    state: TableState
    emptied_last: Emptying | None
    replaces: bool

    def pieces(self) -> list[BatchStatement]:
        return [each.write for each in self.state.fills]


def _fills_one_partition(write: BatchStatement) -> bool:
    """Whether a write's PARTITION(...) gives every partition column its value."""
    return set(insert_partitions(write)) == set(static_partition(write))


def _is_one_partition(fill: Fill) -> bool:
    """Whether all of a fill's rows are sure to be in one Partition."""
    return set(insert_partitions(fill.write)) == set(fill.rows.values())


class ScriptEvents:
    """What a batch's statements, in the order they run, do to each table."""

    def __init__(self, ordered: list[BatchStatement], database: str) -> None:
        self.ordered = ordered
        self.database = database
        # Each statement's place; the INSERTs of one FROM share one, as all read the tables as
        # they were before the first.
        self._places: dict[int, int] = {}
        for number, each in enumerate(ordered):
            before = ordered[number - 1] if number else each
            is_of_one_from = (
                number > 0 and each.note == before.note == ONE_FROM
                and (each.script, each.line, each.text)
                == (before.script, before.line, before.text))
            self._places[id(each)] = self._places[id(before)] if is_of_one_from else number
        # The tables each view reads in its script, and the place they are read at: after their
        # last write, as whoever reads the view then finds those rows.
        self._read_by_view = {id(each): each.reads for each in ordered
                              if converting.is_a_view(each) and each.kind in WRITES}
        self._read_places = {id(each): self._place_after_its_tables(each) for each in ordered
                             if id(each) in self._read_by_view}
        self._by_id = {id(each): each for each in ordered}
        self._effects: dict[str, TableEffect] = {}
        self._kinds: dict[str, dict[str, str]] = {}
        # When the Partitions write() keeps are to be dropped, by table, for what reads them.
        self._dropped_when: dict[str, str] = {}
        # Each table whose write() keeps the newest row of each Key by its script's own query.
        self._keeps_newest_itself: set[str] = set()
        # What convert prints of each table `settle` found no write to read.
        self.unread_lines: list[str] = []

    def _place_after_its_tables(self, view: BatchStatement) -> int:
        """The place just after the last write of a table a view reads, itself or through
        another view, or its own where none comes later."""
        place, waiting, seen = self._places[id(view)], list(view.reads), {view.table}
        while waiting:
            table = waiting.pop()
            if table in seen:
                continue
            seen.add(table)
            for each in converting.writes_to(self.ordered, table):
                if converting.is_a_view(each):
                    waiting += each.reads
                elif not each.is_for_next_run:
                    place = max(place, self._places[id(each)] + 1)
        return place

    # --- What a statement does ---

    def _set_before(self, statement: BatchStatement) -> SetValues:
        """What the SET lines before a statement, in its script, give."""
        given = SetValues(self.values_set_before(statement))
        for each in converting.earlier_in_script(self.ordered, statement):
            if each.kind == SETTING and converting.variable_set(each.text) is not None:
                given.add_by_variables(each.text)
        return given

    def values_set_before(self, statement: BatchStatement) -> dict[str, str]:
        """The value each SET line before a statement, in its script, gives, by its namespace
        and name."""
        return converting.values_set_before(self.ordered, statement)

    def settings_before(self, statement: BatchStatement) -> str:
        """The SET lines before a statement in its script, each ending in a ; of its own line,
        as one may end in a comment."""
        return "".join(f"{each.text}\n;\n"
                       for each in converting.earlier_in_script(self.ordered, statement)
                       if each.kind == SETTING)

    def _kinds_of(self, table: str) -> dict[str, str]:
        """The type of each column of a table, as its CREATE or DESCRIBE gives it."""
        if table not in self._kinds:
            known = converting.known_table(self.ordered, table)
            self._kinds[table] = {} if known is None else known.columns
        return self._kinds[table]

    def _region_named(self, partition: exp.Expression, statement: BatchStatement) -> Region:
        """The Partitions a PARTITION(...) of a TRUNCATE or a DROP PARTITION names."""
        conditions = []
        for part in partition.expressions:
            conditions += self._held_to(part, statement)
        return Region(tuple(conditions))

    def _held_to(self, part: exp.Expression, statement: BatchStatement) -> list[Condition]:
        """What one condition on a statement's Partitions holds a column to, kept as Hive where
        it compares one with no plain value."""
        found = _conditions_of(part, self._kinds_of(statement.table),
                               self._set_before(statement))
        hive = sql_text(part)
        return found or [Condition(part.find(exp.Column).name.lower(), None,
                                   (PartitionValue(hive, hive, hive),), "")]

    def _regions_emptied(self, statement: BatchStatement) -> list[Region]:
        """The Partitions a statement that isn't a write empties: all of its table, for a DROP,
        a TRUNCATE, a DELETE with no WHERE or a CREATE TEMPORARY TABLE; none for any other."""
        if statement.kind == CREATE:
            is_new = converting.makes_a_temporary_table(statement.tree)
            return [Region()] if is_new else []
        if statement.kind != NOTHING:
            return []
        if statement.note == PARTITION_DROPPED:
            partitions = []
            for dropped in statement.tree.find_all(exp.DropPartition):
                partitions += dropped.expressions
            return [self._region_named(partition, statement) for partition in partitions]
        if statement.note == DELETED:
            conditions = []
            for each in _each_condition(statement.tree.args.get("where")):
                conditions += self._held_to(each, statement)
            return [Region(tuple(conditions))]
        partition = statement.tree.args.get("partition")
        if statement.note == TRUNCATED and partition is not None:
            return [self._region_named(partition, statement)]
        return [Region()] if statement.note in (DROPPED, TRUNCATED) else []

    def _region_written(self, write: BatchStatement) -> Region:
        """The Partitions a write's PARTITION(...) gives a value."""
        kinds, given = self._kinds_of(write.table), self._set_before(write)
        return Region(tuple(
            Condition(name, exp.EQ, (given.partition_value(value, kinds.get(name, "")),),
                      kinds.get(name, ""))
            for name, value in static_partition(write).items()))

    def _region_of_rows(self, write: BatchStatement) -> Region:
        """The Partitions a write's rows are sure to be in: those it names, and each one its
        SELECT gives its rows, as a value or as a column its WHERE holds to one."""
        named = self._region_written(write)
        from_rows = []
        query = converting.query_of(write)
        for column in insert_partitions(write):
            if column in static_partition(write):
                continue
            kind = self._kinds_of(write.table).get(column, "")
            values = [self._value_given(select, column, kind, write)
                      for select in selects_stacked(query)]
            if values and None not in values:
                how = exp.EQ if len(set(values)) == 1 else exp.In
                from_rows.append(Condition(column, how, tuple(dict.fromkeys(values)), kind))
        return Region((*named.conditions, *from_rows))

    def _value_given(self, select: exp.Select, column: str, kind: str,
                     write: BatchStatement) -> PartitionValue | None:
        """The one value a SELECT gives a column, of a type `kind`, in every row, or None."""
        items = [item.unalias() for item, name
                 in zip(select.expressions, names_given_by(select), strict=True)
                 if name.lower() == column]
        if len(items) != 1:
            return None
        given = self._set_before(write)
        [item] = items
        if isinstance(item, exp.Literal):
            return given.partition_value(sql_text(item), kind)
        if not isinstance(item, exp.Column):
            return None
        for each in _each_condition(select.args.get("where")):
            if isinstance(each, exp.EQ) and each.this == item:
                found = _conditions_of(each, {item.name.lower(): kind}, given,
                                       item.table.lower())
                return found[0].values[0] if found else None
        return None

    # --- A table's states ---

    def _events_of(self, table: str) -> list[BatchStatement]:
        """The statements that write or empty a table, but a write only the next run reads."""
        return [each for each in self.ordered
                if each.table == table and not each.is_for_next_run
                and (each.kind in WRITES or self._regions_emptied(each))]

    def _last_drop(self, table: str) -> BatchStatement | None:
        """The DROP of a table no statement makes again after it."""
        own = [each for each in self.ordered if each.table == table
               and (each.kind in MAKES or each.note == DROPPED)]
        return own[-1] if own and own[-1].note == DROPPED else None

    def is_gone_at_the_end(self, table: str) -> bool:
        """Whether a table is gone when its script ends: a temporary one, or one it drops."""
        return self._last_drop(table) is not None or any(
            each.kind in (CREATE, CREATE_AS) and converting.makes_a_temporary_table(each.tree)
            for each in self.ordered if each.table == table)

    def _state_after(self, table: str, events: Iterable[BatchStatement]) -> TableState:
        state = TableState()
        dropped = self._last_drop(table)
        if dropped is not None:
            # Dropped at the end, it isn't there when the next run starts.
            state.emptied.append(Emptying(dropped, Region()))
        for each in events:
            for region in self._regions_emptied(each):
                state.empty(Emptying(each, region))
            if each.kind in WRITES:
                self._write(state, each)
        return state

    def _write(self, state: TableState, write: BatchStatement) -> None:
        fill = Fill(write, self._region_written(write), self._region_of_rows(write))
        if write.kind != INSERT or is_overwrite(write) and not insert_partitions(write):
            state.empty(Emptying(write, Region()))
        elif is_overwrite(write):
            state.replace(fill)
        else:
            fill.adds = not state.is_cleared(fill.rows)
        state.add(fill)

    def _state_before(self, table: str, at: BatchStatement) -> TableState:
        """What a table holds when a statement reads it."""
        return self._state_after(table, [each for each in self._events_of(table)
                                         if self._is_before(each, at)])

    def _is_before(self, statement: BatchStatement, reader: BatchStatement) -> bool:
        """Whether a statement runs before another reads its tables."""
        place = self._read_places.get(id(reader), self._places[id(reader)])
        return self._places[id(statement)] < place

    def _shows_the_same_rows(self, view: BatchStatement, at: BatchStatement) -> bool:
        """Whether a view's tables hold the same when a statement reads it as after their last
        write, when the view is written in dev."""
        for table in self._read_by_view[id(view)]:
            for each in self._events_of(table):
                if self._is_before(each, at) != self._is_before(each, view):
                    return False
                if id(each) in self._read_by_view and not self._shows_the_same_rows(each, at):
                    return False
        return True

    def effect_on(self, table: str) -> TableEffect:
        """What the scripts do to a table in all. Refused, naming both writes, where one write
        isn't sure to give the rows of them all, or to keep the days they keep."""
        if table not in self._effects:
            self._effects[table] = self._worked_out_effect(table)
        return self._effects[table]

    def _worked_out_effect(self, table: str) -> TableEffect:
        events = self._events_of(table)
        writes = [each for each in events if each.kind in WRITES]
        if not writes:
            return TableEffect(TableState(), None, replaces=False)
        last = events.index(writes[-1]) + 1
        state, emptied_last = self._state_after(table, events[:last]), None
        for number, each in enumerate(events[last:], last + 1):
            after = self._state_after(table, events[:number])
            if not after.fills:
                # What only clears up after the last write leaves the write as it is.
                [region, *_] = self._regions_emptied(each)
                emptied_last = Emptying(each, region)
                break
            state = after
        for each in state.fills:
            self._check_reads_no_fill(each.write)
        if state.refusal is not None:
            raise state.refusal
        adding = [each for each in state.fills if each.adds]
        replacing = [each for each in state.fills if not each.adds]
        if adding and replacing:
            self._refuse_to_replace_and_add(state, replacing[0], adding[0])
        return TableEffect(state, emptied_last, replaces=not adding)

    def pieces_of(self, table: str) -> list[BatchStatement]:
        """The writes to one table its Saved table's write stacks, in the order they run: each
        but those a later one, or a TRUNCATE before it, replaces whole."""
        return self.effect_on(table).pieces()

    def keep_the_history(self, table: str) -> bool:
        """Have each Newest-version write of a table read its own rows again, as its script
        does, where the Toolbox can't make that write; whether there was one. Its other reads
        are worked out as before."""
        pieces = self.pieces_of(table)
        newest = [each for each in pieces if each.newest is not None]
        if newest and len(pieces) == 1:
            self._keeps_newest_itself.add(table)
        for each in newest:
            converting.read_history_again(each, self.database)
        del self._effects[table]
        for each in newest:
            self._settle_write(each, {})
        return bool(newest)

    def keeps_newest_itself(self, table: str) -> bool:
        """Whether a table's write() keeps the newest row of each Key by its script's own query,
        and not by a Newest-version write."""
        return table in self._keeps_newest_itself

    def fills_one_partition(self, table: str) -> bool:
        """Whether every piece of a table's write names one and the same Partition."""
        fills = self.effect_on(table).state.fills
        return (all(_fills_one_partition(each.write) for each in fills)
                and len({_values_by_column(each.region) for each in fills}) == 1)

    # --- What write() is ---

    def write_of_pieces(self, table: str, names: dict[str, str]) -> str:
        """A table's write as its file is built from it: each piece with the names it reads in
        dev, stacked with UNION ALL when there are several; an INSERT OVERWRITE where it
        replaces what its Partitions held."""
        effect = self.effect_on(table)
        pieces = effect.pieces()
        first_values = self.values_set_before(pieces[0])
        texts = []
        for each in pieces:
            text = converting.insert_hive(
                each, converting.names_by_then(self.ordered, each, names), self.database,
                effect.replaces and each is pieces[0])
            texts.append(converting.with_own_values(
                text, each, pieces[0], self.values_set_before(each), first_values))
        if len(texts) == 1:
            return texts[0]
        return converting.stacked_hive(texts, self._partitions_in_order(table),
                                       one_partition=self.fills_one_partition(table))

    def write_in_own_words(self, table: str, names: dict[str, str]
                           ) -> converting.OwnWords | None:
        """What write_of_pieces gives, in the script's own words, where one statement alone
        writes the table and its words say all it does; else None."""
        effect = self.effect_on(table)
        pieces = effect.pieces()
        if len(pieces) != 1:
            return None
        return converting.insert_in_own_words(
            pieces[0], converting.names_by_then(self.ordered, pieces[0], names),
            self.database, effect.replaces)

    def _partitions_in_order(self, table: str) -> list[str]:
        """A table's partition columns in its own order, or, where nothing gives it, in that of
        the first PARTITION(...)."""
        known = converting.known_table(self.ordered, table)
        if known is not None:
            return known.partitioned_by
        return insert_partitions(converting.writes_to(self.ordered, table)[0])

    def unset_variables(self, table: str, hive: str) -> dict[str, str]:
        """Each hivevar and hiveconf in a table's Hive that no SET line of its script gives a
        value, by its namespace and name, and as written."""
        return unset_variables_in(hive, self.values_set_before(self.pieces_of(table)[0]))

    # --- What write() keeps, and leaves out ---

    def lines_of_left_out(self, table: str, names: dict[str, str], original: str) -> list[str]:
        """What convert prints of each write of a table its write() doesn't hold. `names` gives
        each table's new name."""
        name = names[table]
        still = f"{original} still has it."
        lines = [f"{name}: left out the write at {each.where()}, whose rows only the script's "
                 f"next run reads. {still}"
                 for each in converting.writes_to(self.ordered, table) if each.is_for_next_run]
        for write, by in self.effect_on(table).state.taken_out:
            readers = [names.get(each.table, each.table) for each in self.ordered
                       if write in each.folded]
            # The later INSERT OVERWRITE is the write() itself, so it needs no line named.
            replaces, out = "a later INSERT OVERWRITE replaces", ""
            if by.kind not in WRITES:
                replaces, out = f"the {_verb_of(by)} at {by.where()} takes", " out"
            if readers:
                lines.append(f"{name}: left out the query at {write.where()}. It is in the "
                             f"WITH of {in_words(list(dict.fromkeys(readers)))} instead, which "
                             f"reads its rows before {replaces} them{out}. {still}")
            else:
                lines.append(f"{name}: left out the write at {write.where()}, as {replaces} "
                             f"its rows{out}. {still}")
        return lines

    def _kept_though_emptied(self, table: str) -> list[Emptying]:
        """Each emptying of a table that write() doesn't do: of Partitions it doesn't fill."""
        state = self.effect_on(table).state
        if not state.fills or not insert_partitions(state.fills[0].write):
            return []
        kept = [each for each in state.emptied
                if each.is_whole()
                or each.by.kind not in WRITES and not state.is_refilled(each.region)]
        return [*kept, *state.unsure]

    def partitions_kept(self, table: str) -> list[Emptying]:
        """Each emptying of a table's Partitions that write() leaves as they were."""
        return self._kept_though_emptied(table)

    def lines_of_rows_kept(self, table: str, name: str, types: dict[str, str]) -> list[str]:
        """What convert prints of rows the script takes out and write() leaves there, and what
        gives the script's result. `types` gives the type of each column in the table's file."""
        effect = self.effect_on(table)
        partitions = {column: types.get(column, "")
                      for column in self._partitions_in_order(table)}
        lines = []
        kept = self._kept_though_emptied(table)
        unsure = effect.state.unsure
        at_first = [each for each in kept if each not in unsure]
        if at_first and at_first[0].is_whole():
            [whole, *_] = at_first
            drops, when = [_every_partition(partitions)], _BEFORE
            if drops[0][0].value != _YOURS_TO_WRITE:
                when = f"{_BEFORE}. Their where= holds for every Partition"
            if self._dropped_when.get(table) == "after":
                drops, when = [_all_but_filled(effect.state.fills, partitions)], _AFTER
            lines.append(f"{name}: your script {_empties_in_words(whole.by)} at "
                         f"{whole.by.where()}, but write() replaces only the Partitions it "
                         "fills and keeps the others. For your script's result, drop those "
                         f"{when}{_drop_calls(name, drops)}")
            at_first = []
        for some, when in ((at_first, self._dropped_when.get(table, "before")),
                           (unsure, "after")):
            if some:
                lines.append(self._line_of_some_kept(name, effect, some, partitions, when))
        if not (kept and kept[0].is_whole()):
            lines += self.lines_of_no_rows(table, name, partitions)
        if effect.emptied_last is not None and not self.is_gone_at_the_end(table):
            lines.append(self._line_of_last_emptying(name, effect, partitions))
        return lines

    def _line_of_some_kept(self, name: str, effect: TableEffect, kept: list[Emptying],
                           partitions: dict[str, str], when: str) -> str:
        """That write() keeps rows of the Partitions the script empties, and the call that
        drops them, before each write() or after."""
        emptied = in_words([f"{each.region.in_words()} at {each.by.where()}" for each in kept])
        drops = []
        for each in kept:
            # Dropped after the write, they would take its own rows with them.
            may_be_filled = (when == "after" and each not in effect.state.unsure
                             and bool(effect.state.fills_in(each.region)))
            drops.append(_one_by_one(partitions) if may_be_filled
                         else _drop_of(each.region, partitions))
        how = _AFTER if when == "after" else _BEFORE
        return (f"{name}: your script empties each Partition with {emptied}, and write() keeps "
                "the rows it doesn't replace there. For your script's result, drop them "
                f"{how}{_drop_calls(name, drops)}")

    def lines_of_no_rows(self, table: str, name: str, partitions: dict[str, str]) -> list[str]:
        """That a SELECT with no rows leaves its Partition as it was, where the script's own
        empties it: write() fills its Partitions from its rows. A SELECT that gives a row
        whatever it reads, such as a COUNT(*) alone, needs no line."""
        effect = self.effect_on(table)
        refilled = [each for each in effect.state.emptied
                    if each not in self._kept_though_emptied(table)
                    and not effect.state.always_has_rows(each.region)]
        if not refilled or not effect.replaces or self.fills_one_partition(table):
            return []
        pieces = effect.pieces()
        no_rows = singular_or_plural(len(pieces), "its SELECT", "one of its SELECTs")
        when = "just before each write()"
        if any(converting.reads_itself(each, self.database) for each in pieces):
            when = "after a write() that gave it no rows"
        calls = _drop_calls(name, [_drop_of(each.region, partitions) for each in refilled])
        return [f"{name}: if {no_rows} gives no rows, your script empties the Partition it "
                "fills, but write() leaves its old rows there. To empty it too, run these "
                "admin.drop_partitions lines in the notebook that runs table.write(execute), "
                f"{when}{calls}"]

    def _line_of_last_emptying(self, name: str, effect: TableEffect,
                               partitions: dict[str, str]) -> str:
        last = effect.emptied_last
        emptied = "it" if last.is_whole() else f"its Partition with {last.region.in_words()}"
        line = (f"{name}: your script empties {emptied} at {last.by.where()}, after it last "
                "writes the table, and write() doesn't do that.")
        if partitions:
            drops = [_drop_of(region, partitions) for region in self._regions_emptied(last.by)]
            return (f"{line} For your script's result, drop its Partitions "
                    f"{_AFTER}{_drop_calls(name, drops)}")
        if effect.replaces:
            return f"{line} The next write() replaces the rows left there."
        take_out = ""
        if any(converting.reads_itself(each, self.database) for each in effect.pieces()):
            take_out = ("take the read of the table itself out of its query, as it finds no "
                        "rows there, then ")
        return (f"{line} So each write() adds to the rows left there. To start each run with "
                f"none, as your script does, {take_out}change INSERT_INTO to INSERT_OVERWRITE "
                "in write() and in the import, or INSERT INTO to INSERT OVERWRITE where "
                'write() holds Hive, then set KIND = "rebuilt" and WRITE = None in the same '
                "file.")

    def originals_read_for_good(self, table: str) -> dict[str, BatchStatement]:
        """Each table a table's write reads in the original, as its script reads it before it
        writes it, though it has rows of its own in dev; with the statement that reads it."""
        found: dict[str, BatchStatement] = {}
        for write in self.pieces_of(table):
            for read in converting.tables_named(write.tree) if write.tree is not None else []:
                name = converting.full_table_name(read, self.database)
                if read.meta.get(AS_IT_WAS) and self.pieces_of(name):
                    at = self._by_id.get(read.meta.get(READ_AT, id(write)), write)
                    found.setdefault(name, at)
        return found

    def reads_through_others(self, table: str, wanted: str) -> bool:
        """Whether a table's write reads `wanted` in dev, itself or through others it reads."""
        waiting, seen = [table], set()
        while waiting:
            each = waiting.pop()
            if each in seen:
                continue
            seen.add(each)
            for write in self.pieces_of(each):
                waiting += [name for name, _ in self._reads_of(write, settled=True)]
        return wanted in seen

    def is_written_after(self, table: str, other: str) -> bool:
        """Whether a table must be written after another to get the rows its script gives it: it
        reads that one in dev, itself or through others, or one of those holds the rows another
        table had before its write."""
        writes = {each.table for each in self.ordered if each.kind in WRITES}
        reads_before = {each: self.originals_read_for_good(each) for each in writes}
        waiting, before = [table], set()
        while waiting:
            each = waiting.pop()
            if each in before:
                continue
            before.add(each)
            waiting += [name for name in writes if each in reads_before[name]]
            for write in self.pieces_of(each):
                waiting += [name for name, _ in self._reads_of(write, settled=True)]
        return other in before

    def properties_set(self, table: str) -> dict[str, tuple[str, BatchStatement]]:
        """Each table property the scripts' ALTERs set, with its last value and the ALTER."""
        found = {}
        for each in self.ordered:
            if each.table == table and each.note == PROPERTIES_SET:
                for name, value in converting.properties_set(each.tree).items():
                    found[name] = (value, each)
        return found

    # --- KIND and WRITE ---

    def proposed_kind(self, table: str) -> tuple[TableKind | None, str]:
        """The kind proposed for a table a batch writes, Rebuilt or History, from what its
        writes do to the rows already there, never from what its query computes, and why, in
        words; or None, and why nothing is proposed, where the write doesn't say (Toolbox
        8.10). `table` is named as the scripts name it.

        A write reading its own table, as an incremental INSERT does, is History, and so is a
        script's Final query (ticket 12). A DROP or a TRUNCATE of it before its first write, or
        a CREATE ... AS, or a query alone, is Rebuilt, but before INSERTs that each give their
        Partition's value it is History: write() replaces those Partitions alone; then by its
        first write: an INSERT INTO is History; an INSERT OVERWRITE with no PARTITION is
        Rebuilt; one giving each partition column its value, PARTITION (dt = ...), is History;
        one filling a Partition from its rows' own values, PARTITION (dt), has no proposal, as
        it may replace every Partition or only some."""
        effect = self.effect_on(table)
        writes = effect.pieces()
        if any(converting.reads_itself(each, self.database) for each in writes):
            return (TableKind.HISTORY,
                    "its write reads its own table, adding to the rows it holds")
        first = writes[0]
        emptied = [each.by for each in effect.state.emptied if each.is_whole()]
        # A DROP at the script's end only says that the next run starts with no rows.
        starts_empty = emptied and not self._is_before(emptied[0], first)
        if emptied and emptied[0] is not first and not (starts_empty and is_overwrite(first)):
            how = _EMPTIED_FIRST.get(emptied[0].note, "makes it new")
            if starts_empty:
                how = "drops it at its end"
            if insert_partitions(first):
                return _kind_after_an_emptying(writes, how)
            return TableKind.REBUILT, f"its script {how}{_THEN_WHOLE}"
        if converting.is_final_query(first):
            return TableKind.HISTORY, _STORED_OUTSIDE
        if first.kind in _WRITTEN_WHOLE:
            return TableKind.REBUILT, _WRITTEN_WHOLE[first.kind]
        return _kind_of_insert(first, replaces=effect.replaces)

    def proposed_write(self, table: str) -> tuple[TableWrite | None, str]:
        """How each write of a table a batch writes is proposed to add its rows, and why
        (Toolbox 8.10, ticket 12): a Newest-version write where its first piece keeps the
        newest row of each Key (8.11, ticket 03); a Final query's is a New-rows write; an
        INSERT INTO appends; an INSERT OVERWRITE with a PARTITION, a value given or filled from
        its rows, replaces each Partition it writes. None, and why, where none of them fits, as
        for an INSERT OVERWRITE of the whole table that reads it; None and "" for a table
        proposed Rebuilt, which has no write to decide, but for one whose write() keeps some
        Partitions, which says so."""
        effect = self.effect_on(table)
        first = effect.pieces()[0]
        if first.newest is not None:
            return TableWrite.NEWEST_VERSION, first.newest.why
        if self.proposed_kind(table)[0] == TableKind.REBUILT:
            keeps_some = bool(self._kept_though_emptied(table))
            return None, _NO_WRITE_TO_DECIDE if keeps_some else ""
        if converting.is_final_query(first):
            return TableWrite.NEW_ROWS, _STORED_OUTSIDE
        return _write_of_insert(first, effect)

    # --- What each write reads ---

    def _reads_of(self, write: BatchStatement, *, settled: bool = False
                  ) -> dict[tuple[str, int], list[exp.Table]]:
        """Each table of the batch a write reads, of those `settled` or not, with the statement
        that reads it, the write or one folded into it, by its id, and where its tree does."""
        found: dict[tuple[str, int], list[exp.Table]] = {}
        if write.tree is None:
            return found
        written = {each.table for each in self.ordered if each.kind in WRITES}
        target = converting.target_of(write.tree) if write.kind != QUERY else None
        for table in converting.tables_named(write.tree):
            name = converting.full_table_name(table, self.database)
            is_asked_for = (table.meta.get(SETTLED, False) == settled
                            and not table.meta.get(AS_IT_WAS))
            if table is not target and name in written and is_asked_for:
                key = (name, table.meta.get(READ_AT, id(write)))
                found.setdefault(key, []).append(table)
        return found

    def _region_read(self, read: exp.Table, at: BatchStatement, table: str) -> Region:
        """The Partitions of a table a read of it is held to, by the plain comparisons in its
        SELECT's WHERE or its own JOIN's ON."""
        select = read.find_ancestor(exp.Select)
        clauses = [select.args.get("where")] if select is not None else []
        join = read.parent
        if isinstance(join, exp.Join) and join.side not in ("RIGHT", "FULL"):
            clauses.append(join.args.get("on"))
        conditions, given = [], self._set_before(at)
        for clause in clauses:
            for each in _each_condition(clause):
                conditions += _conditions_of(each, self._kinds_of(table), given,
                                             read.alias_or_name.lower())
        return Region(tuple(conditions))

    def settle(self) -> None:
        """Have each write read the rows its script gives it: from the table in dev, where its
        write() leaves them, or else from a CTE of what filled it by then. Refused where
        neither does. A table gone at the script's end that no write reads in dev after that
        has nothing to make: `unread_lines` says so where no write has its rows either."""
        tables = list(dict.fromkeys(each.table for each in self.ordered
                                    if each.kind in WRITES))
        read_in_dev: dict[str, set[str]] = {}
        waiting = [table for table in tables if not self.is_gone_at_the_end(table)]
        done: list[str] = []
        while waiting:
            table = waiting.pop(0)
            done.append(table)
            for piece in self.pieces_of(table):
                self._settle_write(piece, read_in_dev)
            waiting += [read for read in sorted(read_in_dev.get(table, ()))
                        if read not in (*done, *waiting)]
        not_made = [table for table in tables if table not in done]
        # What a statement was is lost once it makes nothing.
        reasons = {table: self._line_of_unread(table) for table in not_made}
        for table in not_made:
            self._make_nothing(table)
        have_its_rows: set[str] = set()
        for each in self.ordered:
            if each.kind in WRITES:
                have_its_rows |= _tables_folded(each)
        self.unread_lines = [reasons[table] for table in not_made
                             if table not in have_its_rows]
        _check_no_loop(read_in_dev)

    def _line_of_unread(self, table: str) -> str:
        """What convert prints of a table gone when its script ends that no write reads: why no
        table was written for it, and what to take out of the script to keep it."""
        why, take_out = [], []
        for each in self.ordered:
            if (each.table == table and each.kind in (CREATE, CREATE_AS)
                    and converting.makes_a_temporary_table(each.tree)):
                why.append(f"makes it a temporary table at {each.where()}")
                take_out.append(f"TEMPORARY at {each.where()}")
        dropped = self._last_drop(table)
        if dropped is not None:
            why.append(f"drops it at {dropped.where()}")
            take_out.append(f"the DROP at {dropped.where()}")
        return (f"No table was written for {table}: your script {in_words(why)}, so it is gone "
                "when the script ends, and no table convert writes reads it. To keep its rows, "
                f"take out {in_words(take_out)} in a copy of the script, then convert the "
                "copy.")

    def _make_nothing(self, table: str) -> None:
        """Have the statements of a table nothing reads in dev any more make nothing."""
        readers = [each.table or "a query" for each in self.ordered
                   if table in _tables_folded(each)]
        for each in self.ordered:
            # Only a write left out still names it, and what that reads is no source.
            each.reads = [read for read in each.reads if read != table]
            if each.table == table and each.kind in (*MAKES, NOTHING):
                each.kind, each.reads = NOTHING, []
                each.note = FOLDED.format(readers=in_words(list(dict.fromkeys(readers))))

    def _settle_write(self, write: BatchStatement, read_in_dev: dict[str, set[str]]) -> None:
        """Work out each read of a write, then those of what was folded into it for them."""
        waiting = self._reads_of(write)
        while waiting:
            (table, at_id), nodes = waiting.popitem()
            at = self._by_id.get(at_id, write)
            regions = [self._region_read(node, at, table) for node in nodes]
            for node in nodes:
                node.meta[SETTLED] = True
            if table == write.table:
                self._check_own_read(write, at, regions)
            elif not self._is_changed_before(table, at):
                for node in nodes:
                    node.meta[AS_IT_WAS] = True
            elif (self._gives_the_same_rows(table, at, regions)
                  and all(self._note_when_to_drop(table, at, region) for region in regions)):
                read_in_dev.setdefault(write.table, set()).add(table)
            else:
                self._fold_rows(table, at, write, (nodes, regions))
                waiting = self._reads_of(write)

    def note_reads(self) -> None:
        """Work out again, for the reads `settle` left in dev, when what write() keeps is to be
        dropped, for the lines that say so."""
        for table in dict.fromkeys(each.table for each in self.ordered if each.kind in WRITES):
            for write in self.pieces_of(table):
                for (read, at_id), nodes in self._reads_of(write, settled=True).items():
                    at = self._by_id.get(at_id, write)
                    for node in nodes:
                        self._note_when_to_drop(read, at, self._region_read(node, at, read))

    def _is_changed_before(self, table: str, at: BatchStatement) -> bool:
        return any(self._is_before(each, at) for each in self._events_of(table))

    def _gives_the_same_rows(self, table: str, at: BatchStatement,
                             regions: list[Region]) -> bool:
        """Whether a table in dev, once its write() has run, holds the rows of these Partitions
        that a statement reads there, but for those convert says to drop."""
        try:
            effect = self.effect_on(table)
        except ConversionRefused:
            if not self.is_gone_at_the_end(table):
                raise
            return False
        state = self._state_before(table, at)
        for each in state.fills:
            is_a_view = id(each.write) in self._read_by_view
            if is_a_view and not self._shows_the_same_rows(each.write, at):
                return False
        for region in regions:
            held = [each.write for each in state.fills_in(region)]
            if held != [each.write for each in effect.state.fills_in(region)]:
                return False
            if any(not each.region.is_apart(region) for each in state.unsure):
                return False
        return True

    def _note_when_to_drop(self, table: str, at: BatchStatement, region: Region) -> bool:
        """Note whether Partitions convert says to drop are to be before each write() or after,
        for a statement that reads them. False where neither fits it and each read noted before
        it."""
        effect = self.effect_on(table)
        state = effect.state
        for each in self._kept_though_emptied(table):
            if each.region.is_apart(region) or state.is_refilled(region):
                continue
            starts_empty = (each.is_whole()
                            and not self._is_before(each.by, state.fills[0].write))
            when = "before" if starts_empty or self._is_before(each.by, at) else "after"
            is_emptied_last = (effect.emptied_last is not None
                               and not self.is_gone_at_the_end(table))
            if when == "before" and (state.unsure or is_emptied_last):
                return False
            if self._dropped_when.setdefault(table, when) != when:
                return False
        return True

    def _check_reads_no_fill(self, write: BatchStatement) -> None:
        """Refuse a write that may read what one before it wrote: one write of them all reads
        the table as it was before any."""
        table = write.table
        for is_settled in (True, False):
            for (read, at_id), nodes in self._reads_of(write, settled=is_settled).items():
                at = self._by_id.get(at_id, write)
                state = self._state_before(table, at)
                if read != table:
                    continue
                for node in nodes:
                    fills = state.fills_in(self._region_read(node, at, table))
                    if not fills:
                        continue
                    fix = self._fix_by_reading_both(state, fills, write)
                    raise _refusal_to_stack(
                        fills[0].write, write, f"{write.where()} may read the rows "
                        f"{fills[0].write.where()} writes, and one Statement reads the table "
                        "as it was before",
                        fix or self._fix_by_reading_its_query(fills[0], write))

    def _check_own_read(self, write: BatchStatement, at: BatchStatement,
                        regions: list[Region]) -> None:
        """Refuse a write that reads Partitions one before it emptied, unless dropping them, as
        convert says to, empties them for it too."""
        table = write.table
        state, final = self._state_before(table, at), self.effect_on(table).state
        for region in regions:
            emptied = [each for each in (*state.emptied, *state.unsure)
                       if not each.region.is_apart(region)]
            if emptied and (final.fills_in(region)
                            or not self._note_when_to_drop(table, at, region)):
                raise ConversionRefused(
                    f"{write.where()} reads Partitions of {table} that {emptied[0].by.where()} "
                    "empties, and one Statement reads the table as it was before",
                    what=f"can't give {write.where()} the rows it reads",
                    fix=f"In a copy of the script, take the read of {table} out of "
                    f"{write.where()}, as it finds no rows there. Then convert the copy")
            if not emptied and not self._note_when_to_drop(table, at, region):
                raise self._refusal_to_read(table, at, region)

    def _fold_rows(self, table: str, at: BatchStatement, reader: BatchStatement,
                   read: tuple[list[exp.Table], list[Region]]) -> None:
        """Make the rows a table holds when a statement reads it a CTE of the write that holds
        the read: the UNION ALL of its fills. Refused where rows from before the run are among
        them, or a fill reads the table itself."""
        nodes, regions = read
        state = self._state_before(table, at)
        read_there = []
        for region in regions:
            read_there += state.fills_in(region)
        fills = [each for each in state.fills if each in read_there]
        for region in regions:
            is_unsure = any(not each.region.is_apart(region) for each in state.unsure)
            if (not state.is_cleared(region) or is_unsure or state.refusal is not None
                    or not all(self._can_be_folded(each.write) for each in fills)
                    or not fills):
                raise self._refusal_to_read(table, at, region)
        readers_values = self.values_set_before(reader)
        known = converting.known_table(self.ordered, table)
        inserts = [converting.rows_folded_into(
            reader, each.write, self.values_set_before(each.write), readers_values, known)
            for each in fills]
        stacked = converting.stacked_insert(inserts, self._partitions_in_order(table),
                                            one_partition=False)
        converting.fold_rows_into(reader, nodes, stacked, self.database)
        reader.folded += [each.write for each in fills if each.write not in reader.folded]

    def _can_be_folded(self, write: BatchStatement) -> bool:
        """Whether a write's query, one sqlglot can write again, gives the rows it writes, each
        column named, what it reads of its own table being rows its script wrote there before
        it."""
        if (write.tree is None or write.newest is not None
                or not converting.can_be_written(write.tree)):
            return False
        if (converting.reads_itself(write, self.database)
                and not self._is_changed_before(write.table, write)):
            return False
        selects = selects_stacked(converting.query_of(write))
        return bool(selects) and all(names_given_by(selects[0]))

    # --- Refusals ---

    def _refusal_to_read(self, table: str, at: BatchStatement,
                         region: Region) -> ConversionRefused:
        """No dev table, and no CTE, has the rows a statement reads between two changes."""
        events = self._events_of(table)
        before = [each for each in events if self._is_before(each, at)]
        after = [each for each in events if not self._is_before(each, at)]
        state = self._state_before(table, at)
        fills = [each.write for each in state.fills_in(region)]
        first = at
        if fills:
            first = fills[-1]
        elif before:
            first = before[-1]
        last = after[-1] if after else first
        short = split_table_name(table)[1]
        ways = []
        changed = f"after {first.where()} changes it"
        if last is not first:
            changed = f"between {first.where()} and {last.where()}, which both change it"
        names = f"Give its columns the names {table} has"
        if fills:
            selects = singular_or_plural(len(fills), "the SELECT", "the SELECTs")
            joined = singular_or_plural(len(fills), "", ", joined with UNION ALL")
            ways.insert(0, f"if {at.where()} should read only the rows written to {table} by "
                        f"then, replace {table} there with {selects} at "
                        f"{in_words([each.where() for each in fills])}{joined}, in brackets, "
                        f"as in FROM (SELECT {_selected_with_partitions(fills[0])} FROM ...) "
                        f"{short}. {names}")
        elif state.is_cleared(region) and not state.unsure:
            # Any write of the table gives its columns.
            filled = next(each for each in (*after, *before) if each.kind in WRITES)
            query = f"(SELECT {_selected_with_partitions(filled)} FROM ...)"
            ways.insert(0, f"if {at.where()} should find no rows in {table}, as your script "
                        f"does now, replace {table} there with the SELECT at {filled.where()}, "
                        "in brackets and with a WHERE that keeps every row out, as in FROM "
                        f"(SELECT * FROM {query} n WHERE 1 = 0) {short}. That SELECT is there "
                        f"only to give the columns. {names}")
        filled_before = [each for each in before if each.kind in WRITES]
        if not fills and filled_before and before[-1].note in (TRUNCATED, DELETED):
            emptying = f"the {_verb_of(before[-1])} at {before[-1].where()}"
            ways.append(f"if {emptying} is in the wrong place, move it above "
                        f"{filled_before[0].where()}, so that {at.where()} reads the rows "
                        "written there")
        if after or not ways:
            ways.append(f"if {at.where()} should read every row the scripts leave in {table}, "
                        f"move that statement below {last.where()}")
        return ConversionRefused(
            f"{at.where()} reads {table} {changed}. {possessive(table)} write() is one "
            "Statement, so no other table can read what it holds in between",
            what=f"can't give {at.where()} the rows it reads",
            fix=f"In a copy of the script, {'. Or, '.join(ways)}. Then convert the copy")

    def _refuse_to_replace_and_add(self, state: TableState, replacing: Fill,
                                   adding: Fill) -> None:
        """Refuse a write that replaces what its Partitions held beside one that adds to its
        own."""
        replaces, by = "replaces the rows already in the Partitions it fills", None
        if not is_overwrite(replacing.write):
            [by, *_] = [each.by for each in state.emptied
                        if replacing.rows.is_within(each.region)]
            replaces = f"fills a Partition {with_article(_verb_of(by))} empties first"
        earlier, later = replacing.write, adding.write
        if self.ordered.index(later) < self.ordered.index(earlier):
            earlier, later = later, earlier
        fix = _fix_to_replace_or_add(replacing, adding, by)
        if replacing.region.is_one_only_now(adding.region):
            fix = f"{_fix_by_one_value(replacing.region, adding.region)}. Or, {fix}"
        raise _refusal_to_stack(
            earlier, later, f"{replacing.write.where()} {replaces}, and {adding.write.where()} "
            "adds to the rows already in the Partitions it fills. One Statement can't do both",
            fix)

    def _fix_by_reading_both(self, state: TableState, fills: list[Fill],
                             later: BatchStatement) -> str:
        """The way out where INSERT INTOs add rows to those a table held before the run, and a
        later write replaces them all with what it makes of both, as one that takes out the
        repeats does: one write that reads both. "" for any other writes."""
        region = self._region_written(later)
        if not is_overwrite(later) or any(
                is_overwrite(each.write) or state.is_cleared(each.rows)
                or not each.region.is_within(region) for each in fills):
            return ""
        first = fills[0].write
        known = converting.known_table(self.ordered, later.table)
        partitions = _dynamic_then_fixed(first)
        columns = ["*"]
        if known is not None:
            columns = [name for name in known.columns if name not in partitions] + partitions
        both = [f"SELECT {', '.join(columns)} FROM {later.table}",
                *(converting.select_with_partitions(each.write, partitions)
                  or f"SELECT {_selected_with_partitions(each.write, partitions)} FROM ..."
                  for each in fills)]
        where = in_words([each.write.where() for each in fills])
        its = singular_or_plural(len(fills), "its SELECT", "their SELECTs")
        return (f"take out the INSERT at {where}, and put {its} beside the table's own rows "
                f"where {later.where()} reads {later.table}, as in "
                f"FROM ({' UNION ALL '.join(both)}) m")

    def _fix_by_reading_its_query(self, earlier: Fill, later: BatchStatement) -> str:
        """The way out where a later write reads the rows of an earlier one, then what is left
        to do where no one write would match the two even so."""
        first = earlier.write
        query = f"(SELECT {_selected_with_partitions(first)} FROM ...)"
        read = (f"put the SELECT at {first.where()}, in brackets, where {later.where()} reads "
                f"{later.table}, as in FROM {query} m. Give its columns the names the table "
                f"has. That fits only if {later.where()} reads no other rows of the table")
        fill = Fill(later, self._region_written(later), self._region_of_rows(later))
        are_the_same = (_fills_one_partition(first) and _fills_one_partition(later)
                        and earlier.region.is_within(fill.region))
        if are_the_same or not (is_overwrite(first) or is_overwrite(later)):
            return read
        if is_overwrite(first) and not is_overwrite(later):
            return f"{read}. Then, {_fix_to_replace_or_add(earlier, fill, None)}"
        if is_overwrite(later) and not is_overwrite(first):
            return f"{read}. Then, {_fix_to_replace_or_add(fill, earlier, None)}"
        if earlier.region.is_apart(fill.region):
            return read
        return f"{read}. Then, {_fix_by_joining_or_taking_out(first, later)}"


def settle_reads(ordered: list[BatchStatement], database: str, kept: list[str]) -> list[str]:
    """Mark each write that only the script's next run reads, and have every other write read
    the rows its script gives it. `kept` names the staging tables the user keeps as tables:
    each is what its readers read, so a write after them all is the next run's. Gives the
    lines convert prints of each table nothing reads, for which it writes none."""
    mark_next_runs(ordered, kept)
    events = ScriptEvents(ordered, database)
    events.settle()
    return events.unread_lines


def mark_next_runs(ordered: list[BatchStatement], kept: list[str]) -> None:
    """Mark each write that only the script's next run reads, as settle_reads says."""
    for table in dict.fromkeys(each.table for each in ordered if each.kind in WRITES):
        for each in converting.writes_after_their_readers(ordered, table):
            if table in kept or _reads_back(ordered, each):
                each.is_for_next_run = True


def _reads_back(ordered: list[BatchStatement], write: BatchStatement) -> bool:
    """Whether a write's rows come from a table that read the one it writes: it fills that one
    again from its own reader, as a state-based script does for its next run."""
    earlier = [each for each in ordered[:ordered.index(write)] if each.kind in WRITES]
    waiting, seen = list(write.reads), set()
    while waiting:
        table = waiting.pop()
        if table in seen:
            continue
        seen.add(table)
        for each in earlier:
            if each.table == table:
                if write.table in each.reads:
                    return True
                waiting += each.reads
    return False


def _tables_folded(statement: BatchStatement) -> set[str]:
    """The tables whose rows are a CTE of a statement."""
    return {each.table for each in statement.folded}


def _check_no_loop(read_in_dev: dict[str, set[str]]) -> None:
    """Refuse tables that read each other in dev, as neither could be written first."""
    left = dict(read_in_dev)
    while left:
        free = [table for table, reads in left.items() if not reads & left.keys()]
        if not free:
            _refuse_a_loop(sorted(left))
        for table in free:
            del left[table]


def _each_condition(clause: exp.Expression | None) -> list[exp.Expression]:
    """The conditions a WHERE or an ON holds every row to, each AND's two apart."""
    condition = clause.this if isinstance(clause, exp.Where) else clause
    if condition is None:
        return []
    return list(condition.flatten()) if isinstance(condition, exp.And) else [condition]


def _fix_by_one_value(region: Region, other: Region) -> str:
    """The way out where two writes' Partitions are one on this run and are meant to be on each:
    both by the variable of either."""
    others = other.values()
    named = [value if value.moves() else others[column]
             for column, value in region.values().items()]
    partition = ", ".join(f"{column}='{value.written}'"
                          for column, value in zip(region.values(), named, strict=True))
    return ("if the two always are one Partition, write the same value in both, as in "
            f"PARTITION ({partition})")


def _values_by_column(region: Region) -> tuple[tuple[str, str, str], ...]:
    """Each column a Region holds to one value, with it, as it is now and by what moves it, in
    the columns' order by name."""
    return tuple(sorted((column, value.text, value.by_variables)
                        for column, value in region.values().items()))


# --- The call that drops Partitions ----------------------------------------------------------

# When the lines convert shows are to run.
_BEFORE = ("with admin.drop_partitions just before each write(). Put these lines in the cell "
           "that runs table.write(execute), just above that call")
_AFTER = ("with admin.drop_partitions after each write(), once the tables that read it are "
          "written. Run these lines then, in the notebook that runs table.write(execute)")

_FUNCTIONS = {"=": "equals", "<>": "not_equals", "<": "less_than", "<=": "at_most",
              ">": "more_than", ">=": "at_least"}
_TEXT_TYPES = ("", "string", "varchar", "char")
# The largest value of each whole-number type, which each Partition's value is at most.
_LARGEST = {"tinyint": 127, "smallint": 32767, "int": 2147483647,
            "bigint": 9223372036854775807}
# What stands for a value only the user can give.
_YOURS_TO_WRITE = '"..."'


@dataclass(frozen=True)
class _Comparison:
    """One condition of a where= convert shows: its function, its partition column and its
    value as Python; and, where the value is "...", what the user is to write there."""

    function: str
    column: str
    value: str
    to_write: str = ""

    def as_python(self) -> str:
        column = f"table.{self.column}"
        if not self.column.isidentifier() or keyword.iskeyword(self.column):
            column = f"getattr(table, {python_literal(self.column)})"
        return f"{self.function}({column}, {self.value})"


def _every_partition(partitions: dict[str, str]) -> list[_Comparison]:
    """What holds for every Partition of a table, by the type of one partition column: all text
    is at least "", and each whole number at most its type's largest. A table with no such
    column is dropped one Partition at a time."""
    for column, kind in partitions.items():
        base = kind.partition("(")[0]
        if base in _TEXT_TYPES:
            return [_Comparison("at_least", column, '""')]
        if base == "date":
            return [_Comparison("at_least", column, '"0001-01-01"')]
        if base in _LARGEST:
            return [_Comparison("at_most", column, str(_LARGEST[base]))]
    return _one_by_one(partitions)


def lines_that_drop_every_partition(name: str, partitions: dict[str, str]) -> list[str]:
    """The lines to copy that drop every Partition of the table `name`; none where one
    comparison doesn't hold for them all, or it has no partition column."""
    if not partitions:
        return []
    drop = _every_partition(partitions)
    if any(each.value == _YOURS_TO_WRITE for each in drop):
        return []
    _, _, lines = _drop_calls(name, [drop]).partition(":\n")
    return [line.strip() for line in lines.splitlines()]


def hive_that_drops_every_partition(table: Table) -> str:
    """The Hive the lines of lines_that_drop_every_partition send; "" where it gives none."""
    kinds = {column: table._columns[column] or "" for column in table._partitioned_by}
    drop = _every_partition(kinds) if kinds else []
    if not drop or any(each.value == _YOURS_TO_WRITE for each in drop):
        return ""
    compare = {"at_least": at_least, "at_most": at_most}
    where = [compare[each.function](getattr(table, each.column), ast.literal_eval(each.value))
             for each in drop]
    return to_hive(admin.drop_partitions(table, where=where))


def _one_by_one(partitions: dict[str, str]) -> list[_Comparison]:
    """One Partition, its values left to write."""
    *others, last = partitions
    return [*[_Comparison("equals", column, _YOURS_TO_WRITE, f"the {column}")
              for column in others],
            _Comparison("equals", last, _YOURS_TO_WRITE,
                        f"the {last} of a Partition to drop, one run for each")]


def _all_but_filled(fills: list[Fill], partitions: dict[str, str]) -> list[_Comparison]:
    """Every Partition but those the write fills, where one column names each of them."""
    comparisons = []
    for each in fills:
        value = each.rows.values().get(next(iter(partitions)))
        if len(partitions) > 1 or value is None:
            return _one_by_one(partitions)
        [column] = partitions
        comparisons.append(_compared("<>", column, value, partitions))
    return list(dict.fromkeys(comparisons))


def _drop_of(region: Region, partitions: dict[str, str]) -> list[_Comparison]:
    """What holds for the Partitions of a Region."""
    if not region.conditions:
        return _every_partition(partitions)
    signs = {**_IN_ORDER, exp.EQ: "="}
    comparisons = []
    for each in region.conditions:
        if each.how in signs:
            comparisons.append(_compared(signs[each.how], each.column, each.values[0],
                                         partitions))
            continue
        # A condition that can't be read is kept as Hive: dt < DATE_ADD(CURRENT_DATE, -30).
        _, sign, value = f"{each.values[0].written}  ".split(" ", 2)
        if sign not in _FUNCTIONS:
            return _one_by_one(partitions)
        comparisons.append(_Comparison(_FUNCTIONS[sign], each.column, _YOURS_TO_WRITE,
                                       f"the value {value.strip()} gives"))
    return comparisons


def _compared(sign: str, column: str, value: PartitionValue, partitions: dict[str, str]
              ) -> _Comparison:
    """A partition column beside a value of its script: one a SET line or a tag gives is left
    to write, as the lines are copied once and it is another on another run."""
    if value.moves():
        return _Comparison(_FUNCTIONS[sign], column, _YOURS_TO_WRITE,
                           f"the value {value.written} has on the run you are doing")
    if _is_a_number(partitions.get(column, "")) and number_read_from(value.text) is not None:
        return _Comparison(_FUNCTIONS[sign], column, value.text)
    return _Comparison(_FUNCTIONS[sign], column, python_literal(value.text))


def _drop_calls(name: str, drops: list[list[_Comparison]]) -> str:
    """The lines to copy that drop Partitions of the table `name`, each of `drops` with a call
    of its own, after what the user is to write in them, if anything."""
    calls, functions, to_write = [], set(), []
    for comparisons in dict.fromkeys(map(tuple, drops)):
        where = ", ".join(each.as_python() for each in comparisons)
        if len(comparisons) > 1:
            where = f"[{where}]"
        calls.append(f"run_execute(admin.drop_partitions(table, where={where}), execute)")
        functions |= {each.function for each in comparisons}
        to_write += [each.to_write for each in comparisons if each.to_write]
    fill_in = ""
    if len(set(to_write)) == 1:
        fill_in = f'. In place of "...", write {to_write[0]}'
    elif to_write:
        fill_in = ('. In place of "...", write, from the first to the last, '
                   f"{in_words(to_write)}")
    imports = ", ".join(["admin", *sorted(functions), "run_execute"])
    lines = ["from sqlglot_composer import " + imports,
             f"table = project.table({python_literal(name)})", *calls]
    return f"{fill_in}:\n" + "\n".join(f"    {line}" for line in lines)



# --- In words --------------------------------------------------------------------------------

# Why a Final query's table is proposed a History table with a New-rows write (Toolbox 8.10).
_STORED_OUTSIDE = "a Final query's rows are stored outside the script, as a table that grows"
# How a script empties a table before its first write, by its statement's note, for the reason
# it is proposed Rebuilt; and the reason when that write is a CREATE ... AS or a query alone.
_EMPTIED_FIRST = {DROPPED: "drops it first", TRUNCATED: "empties it first",
                  DELETED: "empties it first"}
_NO_WRITE_TO_DECIDE = "nothing to answer: only a History table has a WRITE"
_THEN_WHOLE = ", then writes it whole"
_WRITTEN_WHOLE = {CREATE_AS: "its CREATE ... AS writes it whole",
                  QUERY: "it is a query alone, which each write writes whole"}


def _verb_of(statement: BatchStatement) -> str:
    """A statement as its script names it: TRUNCATE, INSERT OVERWRITE."""
    if statement.note == PARTITION_DROPPED:
        return "ALTER TABLE ... DROP PARTITION"
    names = {DROPPED: "DROP TABLE", TRUNCATED: "TRUNCATE", DELETED: "DELETE"}
    if statement.kind == INSERT:
        return "INSERT OVERWRITE"
    return names.get(statement.note, "CREATE TABLE")


def _empties_in_words(statement: BatchStatement) -> str:
    if statement.note in (TRUNCATED, DELETED):
        return "empties the whole table"
    if statement.note == DROPPED:
        return "drops the whole table"
    return "makes the table a temporary one, which empties it,"


def _kind_after_an_emptying(writes: list[BatchStatement], how: str) -> tuple[TableKind, str]:
    """The kind proposed for a table with Partitions its script empties whole first, and why:
    write() replaces only the Partitions it fills, which its script names, or its rows do."""
    if all(_fills_one_partition(each) for each in writes):
        if how == _EMPTIED_FIRST[TRUNCATED]:
            how = "empties the whole table"
        return TableKind.HISTORY, (f"its script {how.replace(' it ', ' the table ')}, but "
                                   "write() replaces only the Partitions it fills")
    return TableKind.REBUILT, (f"its script {how}, so its query gives the whole table; write() "
                               "still keeps a Partition the query doesn't fill")


def _kind_of_insert(insert: BatchStatement, *, replaces: bool) -> tuple[TableKind | None, str]:
    """The kind proposed for a table from its first write, an INSERT, and why, as
    proposed_kind says; `replaces` says its write replaces what a Partition held."""
    if not replaces:
        return TableKind.HISTORY, "its INSERT INTO adds rows to the ones it holds"
    named = insert_partitions(insert)
    if not named:
        return (TableKind.REBUILT,
                "its INSERT OVERWRITE names no Partition, so it replaces the whole table")
    filled = [column for column in named if column not in static_partition(insert)]
    written = "its INSERT OVERWRITE" if is_overwrite(insert) else "write()"
    if not filled:
        return (TableKind.HISTORY,
                f"{written} replaces each Partition it writes, keeping the others")
    return None, (f"{written} fills {in_words(filled)} from its rows' own values, "
                  f"PARTITION ({', '.join(named)}), so it may replace every Partition or only "
                  "some")


def _write_of_insert(insert: BatchStatement, effect: TableEffect
                     ) -> tuple[TableWrite | None, str]:
    """The write proposed for a table from its first write, and why, as proposed_write says."""
    if insert.kind != INSERT:
        return None, "its write makes the table, so nothing says how a later write adds rows"
    if not effect.replaces:
        return TableWrite.APPEND, "its INSERT INTO adds every row it gives"
    if insert_partitions(insert):
        written = "its INSERT OVERWRITE" if is_overwrite(insert) else "write()"
        return (TableWrite.REPLACE_PARTITION,
                f"{written} replaces each Partition it writes, keeping the others")
    return None, "its INSERT OVERWRITE writes the whole table again, from the rows it holds"


def _refusal_to_stack(earlier: BatchStatement, later: BatchStatement, why: str,
                      fix: str) -> ConversionRefused:
    """Two writes of one table no one write is sure to match, with the way out, `fix`."""
    return ConversionRefused(
        f"A table's write() is one Statement. {why}",
        what=f"can't turn the writes of {earlier.table} at {earlier.where()} and "
             f"{later.where()} into one",
        fix=f"In a copy of the script, {fix}. Then convert the copy")


def _fix_to_replace_or_add(replacing: Fill, adding: Fill,
                           emptied_by: BatchStatement | None) -> str:
    """The user's choice where one of two writes replaces rows and the other adds them."""
    replace, add = "make both INSERT OVERWRITE", "make both INSERT INTO"
    if not replacing.region.is_apart(adding.region):
        joined = _joined(replacing.write, adding.write)
        replace = f"join them in one INSERT OVERWRITE with UNION ALL{joined}"
    if emptied_by is not None:
        add = f"take out the {_verb_of(emptied_by)}"
    return (f"if each run should replace the Partitions the two fill, {replace}. Or, if each "
            f"run should add rows, {add}")


def _fix_by_joining_or_taking_out(earlier: BatchStatement, later: BatchStatement) -> str:
    """The ways out of two writes where the later may replace the earlier's rows."""
    joined = f"join them in one INSERT with UNION ALL{_joined(earlier, later)}"
    first = f"if the two fill different Partitions, {joined}"
    if not is_overwrite(earlier):
        # Joined, both replace: an INSERT INTO's rows no longer add to its Partition's.
        first = (f"if the two fill different Partitions and each run should replace them, "
                 f"{joined}. Or, if each run should add rows, make both INSERT INTO")
    return (f"{first}. Or, if {later.where()} replaces every row {earlier.where()} writes, "
            f"take out the write at {earlier.where()}")


def _joined(earlier: BatchStatement, later: BatchStatement) -> str:
    """How to join two INSERTs of one table in one INSERT OVERWRITE with UNION ALL, by their own
    Partitions: each partition column named with no value, and last in each SELECT."""
    partitions = list(dict.fromkeys([*insert_partitions(earlier), *insert_partitions(later)]))
    if not partitions:
        return ""
    selects = [f"SELECT {_selected_with_partitions(each, partitions)} FROM ..."
               for each in (earlier, later)]
    return (f", such as INSERT OVERWRITE TABLE {earlier.table} "
            f"PARTITION ({', '.join(partitions)}) {' UNION ALL '.join(selects)}, "
            f"with {in_words(partitions)} last in each SELECT")


def _dynamic_then_fixed(write: BatchStatement) -> list[str]:
    """An INSERT's partition columns, those its rows give before those it gives a value: the
    order they stand in once each value is put after its SELECT's own columns."""
    fixed = static_partition(write)
    return sorted(insert_partitions(write), key=lambda column: column in fixed)


def _selected_with_partitions(write: BatchStatement,
                              partitions: list[str] | None = None) -> str:
    """What a write's SELECT gives, its own columns as "...", then each partition column: its
    fixed value, or its name where the rows give it."""
    fixed = static_partition(write)
    selected = ["..."]
    for column in partitions or insert_partitions(write):
        selected.append(f"{fixed[column]} AS {column}" if column in fixed else column)
    return ", ".join(selected)
