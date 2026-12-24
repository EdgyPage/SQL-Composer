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

import re
from dataclasses import dataclass, field

from sqlglot import exp
from sqlglot.errors import UnsupportedError

from ..core.writing import read_hive, sql_text
from ..workbooks import builder_answers
from . import steps
from .drawing import CannotDraw, Drawing
from .hive_check import CannotTell, gives_the_same_rows
from .hive_formulas import is_same_value, with_reserved_names_quoted
from .hive_names import NamedQuery, named_query, same_sql
from .hive_rows import DrawnRows, Line
from .hive_selects import WHY_BLANKS, WHY_COLUMN, Choices, Drawer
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
                    said.append(f"{line.name}, shape {number}: {shape.answers['why']}: "
                                f"{shape.answers['written']}")
        return said


def read_drawing(text: str, known: dict[str, PastedTable] | None = None) -> ReadDrawing:
    """The drawing of the one SELECT in `text`. `known` holds each table whose columns are
    known, by its name, such as ops.jobs or jobs, with the rows it has here, if any. Refused
    (CannotDraw), with what to do, where there is no SELECT, or where it takes a table's columns
    to tell what the SQL means."""
    known = known or {}
    try:
        return _drawing_read(named_query(text, known), known)
    except CannotDraw:
        raise
    except UnsupportedError as error:
        raise CannotDraw(f"SQL Builder can read this SQL but not write it again: {error}"
                         ) from error
    except Exception as error:  # whatever else stops it, a press must say something
        raise CannotDraw("SQL Builder can't draw this SQL: something in it stops the reader. "
                         "Paste a smaller part of it, such as one query of its WITH, to find "
                         "which.") from error


def _drawing_read(named: NamedQuery, known: dict[str, PastedTable]) -> ReadDrawing:
    """The drawing of a query already named, checked."""
    given = _whole_query(named.tree, list(named.bodies.items()))
    result = unused_name(named.target or RESULT, [*named.tables, *named.bodies])
    reader = _Reader(named, known, given, result)
    lines, sql, why = reader.checked()
    names = {name: {"database": table.database, "table": table.table}
             for name, table in named.tables.items()}
    for table in sql.find_all(exp.Table):
        if table.db == STAND_IN:
            real = names[table.name]
            table.set("db", exp.to_identifier(real["database"]) if real["database"] else None)
            table.set("this", exp.to_identifier(real["table"]))
    columns = {name: list(table.columns) for name, table in named.tables.items()}
    changed = []
    for line in lines:
        changed += [shape.answers["name"] for shape in line.shapes if shape.kind == "new_column"
                    and shape.answers["formula"] in reader.changed_by_blanks]
    shown = sql_text(with_reserved_names_quoted(sql), pretty=True)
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
        """The lines, the SQL they give, and why it isn't proven, or ""."""
        drawer, sql, why = self._tried(Choices())
        if not why:
            return drawer.lines, sql, ""
        selects = range(drawer.selects_drawn)
        attempts = [Choices(has_no_formulas=True), *[Choices({number}) for number in selects],
                    Choices(set(selects), has_no_formulas=True)]
        for choices in attempts:
            again, its_sql, its_why = self._tried(choices)
            if not its_why:
                return again.lines, its_sql, ""
        return drawer.lines, sql, why

    def _tried(self, choices: Choices) -> tuple[Drawer, exp.Query, str]:
        """The query drawn with these choices, its SQL, and what the check says against it."""
        drawer = Drawer(self.named, choices, self._why_not_given)
        drawer.draw(self.result)
        try:
            sql = self._sql_of(drawer.lines, drawer.line_columns)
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

    def _drawing_of(self, line: Line, columns: dict[str, list[str]]) -> Drawing:
        """One line as a drawing of its own: a line it reads is a table with no rows."""
        for name, table in self.named.tables.items():
            columns = columns | {name: table.columns}
        drawing = Drawing()
        read = [line.start]
        for shape in line.shapes:
            read += steps.others_of(shape.answers)
        for name in dict.fromkeys(read):
            if name in self.rows:
                drawing.sources[name] = pasted_text(self.rows[name])
            else:
                drawing.sources[name] = ",".join(columns[name] or [ANY_COLUMN])
        drawing.lines = [Line(line.name, line.start, line.shapes)]
        drawing.result = drawing.shown = line.name
        return drawing

    def _sql_of(self, lines: list[Line], columns: dict[str, list[str]]) -> exp.Query:
        """The SQL the lines give: the conversion's own of each, a CTE of its name but for the
        last. A table of the SQL given is read after STAND_IN, and nothing else is."""
        ctes: list[tuple[str, exp.Query]] = []
        for line in lines:
            tree = _line_sql(self._drawing_of(line, columns), line.name)
            for column in tree.find_all(exp.Column):
                if column.name == ANY_COLUMN:
                    raise CannotDraw("This SQL reads every column of a table, and names none "
                                     "of them. Put the table's CSV in inputs/, tick it at "
                                     "Tables, then read the SQL again.")
            before = tree.args.get("with_")
            tree.set("with_", None)
            own = before.expressions if before is not None else []
            taken = [name for name, _ in ctes] + [each.name for each in lines]
            renames = {}
            for cte in own:
                renames[cte.alias] = unused_name(cte.alias, taken)
                taken.append(renames[cte.alias])
            for each in [*[cte.this for cte in own], tree]:
                self._name_what_it_reads(each, renames)
            ctes += [(renames[cte.alias], cte.this) for cte in own]
            ctes.append((line.name, tree))
        _, last = ctes.pop()
        return _whole_query(last, ctes)

    def _name_what_it_reads(self, tree: exp.Query, renames: dict[str, str]) -> None:
        """Leave STAND_IN before the tables of the SQL given alone, and rename what is read of a
        line's own WITH: two lines may each have a query of one name there."""
        for table in tree.find_all(exp.Table):
            if table.db and table.name in self.named.tables:
                continue
            if not table.db and renames.get(table.name, table.name) != table.name:
                table.set("alias", exp.TableAlias(this=exp.to_identifier(table.alias_or_name)))
                table.set("this", exp.to_identifier(renames[table.name]))
            table.set("db", None)

    def _why_not_given(self, kind: str, answers: dict[str, object], value: exp.Expression,
                       rows: DrawnRows) -> str:
        """Why the conversion doesn't give a column that a shape of `kind` would draw after
        these rows the SQL it is drawn from, or "": over the rows a table has here, and, where
        it has none yet, over rows with a blank, as the table's CSV may bring."""
        name = rows.new_name("tried")
        line = Line("tried_line", rows.start, list(rows.shapes))
        after = DrawnRows(rows.start, list(rows.columns), line.shapes)
        after.add(kind, answers | {"name": name})
        columns = {rows.start: list(rows.columns)}
        for shape in line.shapes:
            for other in steps.others_of(shape.answers):
                columns.setdefault(other, list(shape.answers["columns"]))
        drawing = self._drawing_of(line, columns)
        if not _is_column_given(drawing, line.name, name, value):
            return WHY_COLUMN
        formula = str(answers.get("formula", ""))
        if formula and not COLUMN_IN_A_FORMULA.search(formula):
            return ""
        # Nothing says what a column with no rows holds, but for one added up, a number.
        for sample in ("a", 1) if formula else (1,):
            each = self._drawing_of(line, columns)
            _add_blanks(each, sample, [table for table in each.sources
                                       if not each.table(table).rows])
            if not _is_column_given(each, line.name, name, value):
                return WHY_BLANKS
        _add_blanks(drawing, 1, list(drawing.sources))
        if formula and not _is_column_given(drawing, line.name, name, value):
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


def _is_column_given(drawing: Drawing, final: str, name: str, value: exp.Expression) -> bool:
    """Whether the conversion gives a drawing's column `name` as the SQL `value`."""
    try:
        tree = _line_sql(drawing, final)
    except CannotDraw:
        return False
    [given] = [each for each in tree.selects if each.alias_or_name == name]
    return is_same_value(given, value)


def _line_sql(drawing: Drawing, name: str) -> exp.Query:
    """The query the conversion gives a drawing; refused where it gives none, or not all."""
    why = drawing.why_not_saved()
    if why:
        raise CannotDraw(why)
    sql, refused = builder_answers.sql_of_final(drawing.workbook_to_convert(), name, STAND_IN)
    if refused or not sql:
        raise CannotDraw(" ".join(refused) or "a shape can't be converted")
    [tree] = read_hive(sql)
    return tree


def _whole_query(tree: exp.Query, ctes: list[tuple[str, exp.Query]]) -> exp.Query:
    """A copy of a query, after its CTEs, each by its name."""
    whole = tree.copy()
    if ctes:
        whole.set("with_", exp.With(expressions=[
            exp.CTE(this=body.copy(), alias=exp.TableAlias(this=exp.to_identifier(name)))
            for name, body in ctes]))
    return whole

