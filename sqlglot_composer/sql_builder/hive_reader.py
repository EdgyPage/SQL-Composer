"""SQL in, shapes out (toolbox-9-build tickets 59 and 69): someone's SQL as the drawing that
gives it, checked against it.

`read_drawing` is the one function other files call. It names the SQL's tables and columns
(`hive_names.py`), draws each SELECT (`hive_selects.py`), and holds the shapes to the SQL given:
the SQL the shapes give, the conversion's own as SQL Builder shows it, must give the same rows
as the text, on rows made up to tell them apart (`hive_check.py`). A SELECT whose shapes don't
is kept whole, as written, so nothing drawn is silently different; and where even that can't be
told, the drawing says it is unproven.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field, replace

from sqlglot import exp
from sqlglot.errors import UnsupportedError

from .core.writing import read_hive, sql_text
from .workbooks import builder_answers
from .drawing import CannotDraw, Drawing, Line, is_line_name
from .hive_check import CannotTell, gives_the_same_rows
from .hive_formulas import is_same_value, with_reserved_names_quoted
from .hive_names import NamedQuery, named_query, same_sql
from .hive_rows import DrawnRows
from .hive_selects import (
    WHY_BLANKS, WHY_COLUMN, Choices, Drawer, has_joined_table_first,
)
from .pasted import PastedTable, pasted_text, unused_name

# The name of the last line, where the SQL gives the table it writes no name.
RESULT = "result"
# The database every table is in while its SQL is checked: a table read after it is the table
# itself, and none of a WITH's of its name.
STAND_IN = "here"
# The one column of a table whose columns the SQL never names, as in SELECT COUNT(*): a table
# has one at least.
ANY_COLUMN = "any_column"
# A formula that reads a column of its row, as [@mins]*2 does.
COLUMN_IN_A_FORMULA = re.compile(r"\[@")


@dataclass
class ReadDrawing:
    """The drawing of someone's SQL: `tables`, the columns the SQL names of each table, by its
    name in the drawing; `names`, each table's real {"database", "table"}; `lines`, each after
    those it reads, and `result`, the last one's name; `left_out`, what of the SQL isn't in it;
    `is_proven`, whether its SQL was seen to give the rows of the SQL given, and if not,
    `why_unproven`; `sql`, the SQL its shapes give; `taken_for`, a line for each column that
    could be of two queries; and `changed_by_blanks`, each New column whose SQL a blank in
    its table's rows would change."""

    tables: dict[str, list[str]]
    names: dict[str, dict[str, str]]
    lines: list[Line]
    result: str
    left_out: list[str] = field(default_factory=list)
    is_proven: bool = True
    why_unproven: str = ""
    sql: str = ""
    taken_for: list[str] = field(default_factory=list)
    changed_by_blanks: list[str] = field(default_factory=list)

    def as_written(self) -> list[str]:
        """Each part kept as written: its line and shape, why, and its SQL."""
        said = []
        for line in self.lines:
            for number, shape in enumerate(line.shapes, start=1):
                if shape.kind == "as_written":
                    said.append(f"{line.name}, step {number}: {shape.answers['why']}: "
                                f"{shape.answers['written']}")
        return said


def read_drawing(text: str, known: dict[str, PastedTable] | None = None, called: str = RESULT
                 ) -> ReadDrawing:
    """The drawing of the one SELECT in `text`. `known` holds each table whose columns are
    known, by its name, such as ops.jobs or jobs, with the rows it has here, if any; `called` is
    what to call its last line where the SQL names no table it writes. Refused
    (CannotDraw), with what to do, where there is no SELECT, or where it takes a table's columns
    to tell what the SQL means."""
    known = known or {}
    try:
        return _drawing_read(named_query(text, known), known, called)
    except CannotDraw:
        raise
    except UnsupportedError as error:
        raise CannotDraw(f"SQL Builder can read this SQL but not write it again: {error}"
                         ) from error
    except Exception as error:  # whatever else stops it, a press must say something
        raise CannotDraw("SQL Builder can't draw this SQL: something in it stops the reader. "
                         "Paste a smaller part of it, such as one query of its WITH, to find "
                         "which.") from error


def _drawing_read(named: NamedQuery, known: dict[str, PastedTable], called: str
                  ) -> ReadDrawing:
    """The drawing of a query already named, checked."""
    given = _whole_query(named.tree, list(named.bodies.items()))
    [saved, *_] = [*named.lines_said[-1:], ""]
    [result, *_] = [name for name in (named.target, saved, called, RESULT)
                    if is_line_name(name)]
    result = unused_name(result, [*named.tables, *named.bodies])
    reader = _Reader(named, known, given, result)
    lines, sql, why = reader.checked()
    names = {name: {"database": table.database, "table": table.table}
             for name, table in named.tables.items()}
    columns = {name: list(table.columns) for name, table in named.tables.items()}
    changed = []
    for line in lines:
        changed += [shape.answers["name"] for shape in line.shapes if shape.kind == "new_column"
                    and shape.answers["formula"] in reader.changed_by_blanks]
    shown = sql_text(_with_real_names(sql, named), pretty=True)
    return ReadDrawing(columns, names, lines, result, named.left_out, not why, why, shown,
                       list(dict.fromkeys(named.taken_for)), changed)


class _Reader:
    """Draws a named query, and draws it again with less of it in shapes until its SQL gives
    the rows of `given`, the query as it came."""

    def __init__(self, named: NamedQuery, known: dict[str, PastedTable], given: exp.Query,
                 result: str) -> None:
        self.named, self.given, self.result = named, given, result
        self.changed_by_blanks: set[str] = set()  # the formulas a blank changes the SQL of
        self.rows = {}
        for name, table in named.tables.items():
            for each, pasted in known.items():
                if each.lower() in (table.full_name.lower(), table.table.lower()):
                    self.rows[name] = pasted

    def checked(self) -> tuple[list[Line], exp.Query, str]:
        """The lines, the SQL they give, and why it isn't proven, or "". SQL that SQL Builder
        saved is drawn as whatever gives that very SQL again, where something does."""
        drawer, sql, why = self._tried(Choices())
        if not why:
            lines, sql = self._without_idle_picks(drawer, sql)
            if self.named.own_sql and not self._is_own(sql):
                lines, sql = self._as_it_was_saved() or (lines, sql)
            return lines, sql, ""
        selects = range(drawer.selects_drawn)
        attempts = [Choices(has_no_formulas=True), *[Choices({number}) for number in selects],
                    Choices(set(selects), has_no_formulas=True)]
        for choices in attempts:
            again, its_sql, its_why = self._tried(choices)
            if not its_why:
                return *self._without_idle_picks(again, its_sql), ""
        return drawer.lines, sql, why

    def _is_own(self, sql: exp.Query) -> bool:
        return sql_text(_with_real_names(sql, self.named)) == self.named.own_sql

    def _as_it_was_saved(self) -> tuple[list[Line], exp.Query] | None:
        """The lines that give the SQL of SQL Builder's own just as it is, or None where none of
        these do: a Pick where each SELECT ends, and none before a value worked out; a formula
        that reads another table, whose rows are here, for a join; and a Join of kind
        RightOuter."""
        is_known = all(table.is_known for table in self.named.tables.values())
        formulas = ("none", "totals", "every") if is_known else ("none",)
        turns = (False, True) if has_joined_table_first(self.given) else (False,)
        both = (False, True)
        for turned, read, in_each, first in itertools.product(turns, formulas, both, both):
            drawer, sql, why = self._tried(Choices(
                picks_in_each=in_each, picks_first=first, turns_joins=turned,
                in_formulas=read))
            if why:
                continue
            lines, sql = self._without_idle_picks(drawer, sql)
            if self._is_own(sql):
                return lines, sql
        return None

    def _without_idle_picks(self, drawer: Drawer, sql: exp.Query
                            ) -> tuple[list[Line], exp.Query]:
        """The lines drawn, and their SQL, without each Pick that ends a line another reads and
        makes the SQL no shorter: it leaves out what no line reads anyway. A line whose table
        may have columns the SQL doesn't name keeps its own."""
        if not all(table.is_known for table in self.named.tables.values()):
            return drawer.lines, sql
        for line in drawer.lines[:-1]:
            last = line.shapes[-1]
            if last.kind != "pick" or last.answers["renames"] or len(line.shapes) == 1:
                continue
            choices = replace(drawer.choices, unpicked={*drawer.choices.unpicked, line.name})
            again, its_sql, why = self._tried(choices)
            if not why and len(sql_text(its_sql)) <= len(sql_text(sql)):
                drawer, sql = again, its_sql
        return drawer.lines, sql

    def _tried(self, choices: Choices) -> tuple[Drawer, exp.Query, str]:
        """The query drawn with these choices, its SQL, and what the check says against it."""
        drawer = Drawer(self.named, choices, self._why_not_given)
        drawer.draw(self.result)
        try:
            sql = self._sql_of(drawer.lines)
        except CannotDraw as why:
            return drawer, self.given, str(why)
        tables = {name: table.columns for name, table in self.named.tables.items()}
        try:
            is_same = same_sql(self.given, sql, self.named.tables) or gives_the_same_rows(
                self.given, sql, tables)
        except CannotTell as why:
            return drawer, sql, str(why)
        return drawer, sql, "" if is_same else "it gives other rows than the SQL you gave"

    # --- The SQL of the lines -----------------------------------------------------------------

    def _drawing_of(self, lines: list[Line]) -> Drawing:
        """These lines as a drawing, the last one saved, with the tables of the SQL."""
        drawing = Drawing()
        for name, table in self.named.tables.items():
            if name in self.rows:
                drawing.sources[name] = pasted_text(self.rows[name])
            else:
                drawing.sources[name] = ",".join(table.columns or [ANY_COLUMN])
        drawing.lines = lines
        drawing.result = drawing.shown = lines[-1].name
        return drawing

    def _sql_of(self, lines: list[Line]) -> exp.Query:
        """The SQL the lines give, as SQL Builder saves it, each table of the SQL given after
        STAND_IN, and nothing else after a database."""
        tree = _sql_given(self._drawing_of(lines))
        for column in tree.find_all(exp.Column):
            if column.name == ANY_COLUMN:
                raise CannotDraw("This SQL reads every column of a table, and names none "
                                 "of them. Put the table's CSV in inputs/, tick it at "
                                 "Tables, then read the SQL again.")
        return tree

    def _why_not_given(self, kind: str, answers: dict[str, object], value: exp.Expression,
                       rows: DrawnRows, lines: list[Line]) -> str:
        """Why the conversion doesn't give a column that a shape of `kind` would draw after
        these rows the SQL it is drawn from, or "": over the rows a table has here, and, where
        it has none yet, over rows with a blank, as the table's CSV may bring. `lines` are those
        drawn so far."""
        name = rows.new_name("tried")
        after = DrawnRows(rows.start, list(rows.columns), list(rows.shapes))
        after.add(kind, answers | {"name": name})
        tried = Line(unused_name("tried_line", [*self.named.tables, *[each.name for each
                                                                       in lines]]),
                     rows.start, after.shapes)
        drawing = self._drawing_of([*lines, tried])
        if not _is_column_given(drawing, name, value):
            return WHY_COLUMN
        formula = str(answers.get("formula", ""))
        if formula and not COLUMN_IN_A_FORMULA.search(formula):
            return ""
        # Nothing says what a column with no rows holds, but for one added up, a number.
        for sample in ("a", 1) if formula else (1,):
            each = self._drawing_of([*lines, tried])
            _add_blanks(each, sample, [table for table in each.sources
                                       if not each.table(table).rows])
            if not _is_column_given(each, name, value):
                return WHY_BLANKS
        _add_blanks(drawing, 1, list(drawing.sources))
        if formula and not _is_column_given(drawing, name, value):
            self.changed_by_blanks.add(formula)
        return ""


def _add_blanks(drawing: Drawing, sample: str | int, names: list[str]) -> None:
    """Give each of these tables of a drawing one more row, all of it blank, after a row of
    `sample` where it has none."""
    for name in names:
        table = drawing.table(name)
        given = table.rows or [dict.fromkeys(table.columns, sample)]
        blank: dict[str, str | int | float | bool | None] = dict.fromkeys(table.columns)
        drawing.opened[name] = PastedTable(table.columns, [*given, blank])
        drawing.sources[name] = pasted_text(drawing.opened[name])


def _is_column_given(drawing: Drawing, name: str, value: exp.Expression) -> bool:
    """Whether the conversion gives the column `name` of a drawing's last line as the SQL
    `value`."""
    try:
        tree = _sql_given(drawing)
    except CannotDraw:
        return False
    [given] = [each for each in tree.selects if each.alias_or_name == name]
    return is_same_value(given, value)


def _sql_given(drawing: Drawing) -> exp.Query:
    """The query the conversion gives a drawing; refused where it gives none, or not all."""
    why = drawing.why_no_sql()
    if why:
        raise CannotDraw(why)
    sql, refused = builder_answers.sql_of_final(drawing.workbook_to_convert(), drawing.result,
                                                STAND_IN)
    if refused or not sql:
        raise CannotDraw(" ".join(refused) or "a step can't be converted")
    [tree] = read_hive(sql)
    return tree


def _with_real_names(sql: exp.Query, named: NamedQuery) -> exp.Query:
    """A copy of the SQL lines give, each table after STAND_IN by its real name, and each of
    Hive's own words in backticks: as SQL Builder saves it, so a query of its WITH named as a
    table with no database is numbered."""
    sql = sql.copy()
    tables = list(sql.find_all(exp.Table))
    steps_read = [table for table in tables if not table.db]
    alone = []
    for table in [table for table in tables if table.db == STAND_IN]:
        real = named.tables[table.name]
        table.set("db", exp.to_identifier(real.database) if real.database else None)
        table.set("this", exp.to_identifier(real.table))
        if not real.database:
            alone.append(real.table)
    builder_answers.rename_steps_named_as(alone, sql, steps_read)
    return with_reserved_names_quoted(sql)


def _whole_query(tree: exp.Query, ctes: list[tuple[str, exp.Query]]) -> exp.Query:
    """A copy of a query, after its CTEs, each by its name."""
    whole = tree.copy()
    if ctes:
        whole.set("with_", exp.With(expressions=[
            exp.CTE(this=body.copy(), alias=exp.TableAlias(this=exp.to_identifier(name)))
            for name, body in ctes]))
    return whole

