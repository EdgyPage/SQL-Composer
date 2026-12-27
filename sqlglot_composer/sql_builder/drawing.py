"""A drawing of SQL Builder's: the tables pasted, the shapes drawn from them, what may follow
what, and what each shape still needs (toolbox-9-build tickets 54 to 56, 58, 64, 67 and 68;
ADR 0019).

`Drawing` knows no controls: `controls.py` draws them from it and calls it. It works out neither
the Hive nor the rows: `workbook()` is the Formula workbook of the shapes, and `answered()` what
the conversion answers of a line, by `workbooks/builder_answers.py`'s one call.

Shapes stand in a line, which has a name and starts from a table or from another line. A drawing
holds one line or more, each after those it reads. The controls work on one line at a time,
`shown`, and so do `Drawing`'s `start` and `shapes` and what takes a shape's number;
`on_line(name)` is the drawing with another line shown. In the workbook each line ends with a
query of its name, and another line reads the Table that query fills.

A New column is a formula on the Table the shapes before it give, and a
run of other shapes makes one Power Query, which ends at the next formula. A workbook you open
may have New columns that stand beside the line: they are on the Table a query fills, and the
next query reads the query itself, without them.
"""

from __future__ import annotations

import copy
import functools
import itertools
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace

from .core.hive_types import NUMBER_RANKS, hive_type_name
from .core.shared import counted, in_words, singular_or_plural
from .workbooks import builder_answers
from .workbooks.formula_reader import (
    Name,
    Refused,
    TablePart,
    ThisRow,
    WholeColumn,
    WholeTable,
    parts_of,
    read_formula,
)
from .workbooks.formulas import COMPARISONS, KEYS, PARAMETERS
from .workbooks.power_query import JOIN_KINDS, ROWS_BEFORE
from . import steps
from .hive_formulas import typed_text
from .pasted import (
    PastedTable,
    Rows,
    header_problems,
    is_plain,
    name_among,
    pasted_table,
    pasted_text,
    repeated_name_problems,
    renames_said,
    unused_name,
    whole_if_whole,
    with_plain_header,
)
from .saved_words import as_comments, words_of_sql, words_of_workbook
from .workbook_file import FormulaColumn, WorkbookQuery, WorkbookTable, workbook_file

# What an opened workbook says of its queries: which shape starts one, what that one reads, and
# at its last shape its name and whether it fills no Table. These stay where they are in the
# line when its shapes move, so each query keeps its name.
QUERY_START = {"starts_query": False, "reads_query": ""}
QUERY_END = {"query_name": "", "fills_no_table": False}
# What a change to a drawing may change, which Undo brings back.
WORK = ("sources", "opened", "lines", "database", "names", "result", "keys",
        "tables_to_keep", "files", "left_without_rows")
# The name of each kind of shape's M step in its Power Query, numbered when it repeats.
STEP_NAMES = {"pick": "Picked", "filter": "Filtered", "group": "Grouped", "join": "Joined",
              "stack": "Stacked", "keep": "Kept", "compare": "Numbered",
              "as_written": "Written"}
A_NAME = "a name of letters, digits and _"
# What the conversion reads as a workbook's settings, never as rows.
SETTINGS_NAMES = (KEYS, PARAMETERS)
NO_ROW_MEETS = "No row meets this filter"
# What to say where SQL kept as it was written names rows_before, which no one wrote.
WHAT_ROWS_BEFORE_IS = f"In it, {ROWS_BEFORE} is the rows of the step before it."
KEPT_NAMES = f"{KEYS} or {PARAMETERS}, two names SQL Builder keeps for itself"


class CannotDraw(Exception):
    """Why something asked of a drawing can't be done, with what to do about it. The drawing
    stays as it was."""


@dataclass
class Shape:
    """One shape: its kind and its answers, as steps.py's STEPS asks for them. The rest is what
    a workbook opened says of it: the query it starts or ends, if any; whether it is a New
    column beside the line; and, of a formula column, the values typed over its formula, by
    their row from 0, with the Table it was on and its name there."""

    kind: str
    answers: dict[str, object]
    starts_query: bool = False
    reads_query: str = ""
    query_name: str = ""
    fills_no_table: bool = False
    is_beside: bool = False
    typed_over: dict[int, object] = field(default_factory=dict)
    opened_on: str = ""
    opened_as: str = ""

    @property
    def is_query_step(self) -> bool:
        return steps.is_query_step(self.kind, self.answers)


@dataclass
class Line:
    """One line of shapes: its name; `start`, the name of the pasted table or of the other line
    whose rows its first shape reads; and its shapes, in order. A Join's or a Stack's answer
    "other" names a table or a line too."""

    name: str
    start: str
    shapes: list[Shape] = field(default_factory=list)


@dataclass(frozen=True)
class SampleFile:
    """The CSV a table's rows came from: its path, the database its name gives, "" for none,
    the table it is of, whether the file has more rows than were read, whether the table has
    another name than the file, and each column's plain name by the one the file gives, where
    that is another."""

    path: str
    database: str
    table: str
    is_cut: bool = False
    is_renamed: bool = False
    columns_renamed: dict[str, str] = field(default_factory=dict)


@dataclass
class KeptTable:
    """A table of the workbook opened that a save must keep: its name, its columns and rows as
    opened, its Total Row's cells, and the formula columns with values typed over them."""

    name: str
    table: PastedTable
    totals: dict[str, dict[str, object]]
    typed_over: list[str]


@functools.lru_cache(maxsize=64)
def _answered(workbook: bytes, asked: str) -> str:
    """What the conversion answers of a workbook, kept for the drawing's next look at it."""
    return builder_answers.answer(workbook, asked)


class Drawing:
    """What is pasted and drawn: `sources`, each table's pasted text by its name; `lines`, in
    the order each can read the ones before; `result`, the name of the line that is saved, and
    of the table it gives; `shown`, the name of the line worked on, whose `start` and `shapes`
    are the drawing's; `database`, where every table is unless `names` gives its real
    {"database", "table"}; and `files`, the CSV of each table loaded from one, by the table's
    name."""

    def __init__(self) -> None:
        self.sources: dict[str, str] = {}
        # Each table of a workbook opened, as it was, whose unchanged cells keep their values.
        self.opened: dict[str, PastedTable] = {}
        self.lines = [Line("result", "")]
        self.result = self.shown = "result"
        self.database = ""
        self.names: dict[str, dict[str, str]] = {}
        self.files: dict[str, SampleFile] = {}
        self.left_without_rows = ""  # the only table, once its file was unticked
        self._written: list[str] = []  # the lines written together, while they are
        self.keys: tuple[str, PastedTable] | None = None  # an opened workbook's Keys
        self.tables_to_keep: list[KeptTable] = []
        # Each table as last read, with the rows and the opened table it was read from.
        self._read: dict[str, tuple[str, PastedTable | None, PastedTable]] = {}
        self.forget_changes()

    # --- The lines ----------------------------------------------------------------------------

    def line(self, name: str) -> Line:
        [found] = [line for line in self.lines if line.name == name]
        return found

    @property
    def start(self) -> str:
        """What the line shown starts from: a table or another line."""
        return self.line(self.shown).start

    @start.setter
    def start(self, name: str) -> None:
        self.line(self.shown).start = name

    @property
    def shapes(self) -> list[Shape]:
        """The shapes of the line shown."""
        return self.line(self.shown).shapes

    @shapes.setter
    def shapes(self, shapes: list[Shape]) -> None:
        self.line(self.shown).shapes = shapes

    def on_line(self, name: str) -> Drawing:
        """The same drawing, with the line `name` the one shown."""
        there = copy.copy(self)
        there.shown = name
        return there

    def is_line(self, name: str) -> bool:
        """Whether a start, or a Join's or a Stack's table, is a line, not a table. A workbook
        of formulas alone opens as one line named as its table, which no other line reads."""
        return name not in self.sources and name in [line.name for line in self.lines]

    def lines_read(self, name: str) -> list[str]:
        """The other lines that line `name` reads: at its start, in a Join or a Stack, or in a
        formula."""
        return [read for read in self.on_line(name)._names_read() if self.is_line(read)]

    def lines_behind(self, name: str) -> list[str]:
        """Each line whose rows the line `name` needs, at any depth, and itself, in order."""
        behind, waiting = {name}, [name]
        while waiting:
            read = set(self.lines_read(waiting.pop())) - behind
            behind |= read
            waiting += read
        return [line.name for line in self.lines if line.name in behind]

    def choose_line(self, name: str) -> None:
        """Show the line `name`, to work on it: no change to the drawing."""
        self.shown = self._now["shown"] = name

    def add_line(self) -> None:
        """Add a line with no shapes, which starts from a table, and show it. It is the one
        saved, unless one that isn't the last was chosen for that."""
        if len(self.lines) == 1:
            self._name_the_only_line()
        name = unused_name(f"line_{len(self.lines) + 1}", self._names_taken())
        start = self.start if self.start in self.sources else [*self.sources, ""][0]
        # A formula may name it already: then its line stands after this one.
        self._change_what_is_read(functools.partial(self._append_line, Line(name, start)))
        self.remember()

    def _append_line(self, line: Line) -> None:
        if self.result == self.lines[-1].name:
            self.result = line.name
        self.lines.append(line)
        self.shown = line.name

    def _name_the_only_line(self) -> None:
        """See that a line alone has a name that others can read it by."""
        [line] = self.lines
        if line.name in self.opened:  # a workbook of formulas alone
            line.name = self.result = self.shown = unused_name("result", self.sources)
        self._check_line_name(line.name, line.name)

    def _is_line_name(self, name: str, was: str) -> bool:
        """Whether the line `was` can have this name."""
        return is_line_name(name) and name_among(self._names_taken(but=was), name) is None

    def _names_taken(self, but: str = "") -> list[str]:
        """The names of the tables and the lines, without the line `but`."""
        return [*self.sources, *(line.name for line in self.lines if line.name != but)]

    def _check_line_name(self, name: str, was: str) -> None:
        if not self._is_line_name(name, was):
            raise CannotDraw("A line's name must be letters, digits and _, not start with a "
                             "digit, and not the name of a table at Tables or of another line, "
                             f"nor {KEPT_NAMES}.")

    def rename_line(self, name: str, renamed: str) -> None:
        """Rename a line, and wherever another line reads it. A name only one line has is
        checked when it is saved, as nothing reads it before."""
        if len(self.lines) > 1:
            self._check_line_name(renamed, name)
        if self.is_line(name):
            self._check_no_formula_names(name)
        try:
            self._change_what_is_read(functools.partial(self._give_line_name, name, renamed))
        except CannotDraw as why:  # a formula waits for a line of the new name
            raise CannotDraw(f"{why} Or give this line another name.") from None
        self.remember(f"the name of line {self.lines.index(self.line(renamed))}")

    def _check_no_formula_names(self, name: str) -> None:
        """Refuse a new name for a table or a line that a formula names, its own line's too."""
        for line in self.lines:
            for number, shape in enumerate(line.shapes):
                named = _tables_named(str(shape.answers.get("formula", "")))
                if name_among(named, name) is not None:
                    raise CannotDraw(f"The formula of {self._shape_of(line, number)}, names "
                                     f"{name}. Change that formula first.")

    def _give_line_name(self, name: str, renamed: str) -> None:
        for line in self.lines:
            line.start = renamed if self.is_line(name) and line.start == name else line.start
            for shape in line.shapes:
                if self.is_line(name):
                    steps.rename_other(shape.answers, name, renamed)
        self.result = renamed if self.result == name else self.result
        self.shown = renamed if self.shown == name else self.shown
        self.line(name).name = renamed

    def take_line_out(self, name: str) -> None:
        """Take out a line nothing reads."""
        if len(self.lines) == 1:
            raise CannotDraw("This is your only line. Take its steps out instead.")
        readers = [line.name for line in self.lines if name in self.lines_read(line.name)]
        if readers:
            read = singular_or_plural(len(readers), "reads", "read")
            raise CannotDraw(f"{in_words(readers)} {read} {name}. Have {in_words(readers)} "
                             "read a table or another line first.")
        self.lines = [line for line in self.lines if line.name != name]
        last = self.lines[-1].name
        self.result = last if self.result == name else self.result
        self.shown = last if self.shown == name else self.shown
        self.remember()

    def save_line(self, name: str) -> None:
        """Save the line `name`, in place of the one saved before."""
        self.result = name
        self.remember()

    def _change_what_is_read(self, change: Callable[[], None]) -> None:
        """Make a change to what a line reads or is called, and put each line after those it
        reads; refused, with nothing changed, where lines would read each other in a circle."""
        before = (copy.deepcopy(self.lines), self.result, self.shown)
        change()
        circles = [self._circle(line.name) for line in self.lines]
        [circle, *_] = [*filter(None, [self._circle(self.shown), *circles]), []]
        if circle:
            self.lines, self.result, self.shown = before
            links = in_words([f"{reader} would read {read}"
                              for reader, read in zip(circle, [*circle[1:], circle[0]])])
            raise CannotDraw(f"Lines can't read each other in a circle: {links}. Use a table, "
                             f"or a line that doesn't read {circle[0]}.")
        is_last_saved = self.result == self.lines[-1].name
        in_order: list[Line] = []
        while len(in_order) < len(self.lines):
            placed = [line.name for line in in_order]
            in_order.append([line for line in self.lines if line.name not in placed
                             and set(self.lines_read(line.name)) <= set(placed)][0])
        self.lines = in_order
        if is_last_saved:
            self.result = self.lines[-1].name

    def _circle(self, name: str) -> list[str]:
        """The lines from the line `name` back to itself, each read by the one before it, or
        none where no line it reads reads it."""
        paths = [[name]]
        seen: set[str] = set()
        while paths:
            path = paths.pop(0)
            for read in self.lines_read(path[-1]):
                if read == name:
                    return path
                if read not in seen:
                    seen.add(read)
                    paths.append([*path, read])
        return []

    # --- Undo and Redo ------------------------------------------------------------------------

    def _work(self) -> dict[str, object]:
        """The work as it stands, which no later change to it changes, and the line shown. A
        table opened is never changed, so it isn't copied."""
        work = {name: copy.copy(getattr(self, name)) for name in WORK}
        return work | {"lines": copy.deepcopy(self.lines), "names": copy.deepcopy(self.names),
                       "shown": self.shown}

    def forget_changes(self) -> None:
        """Make the work as it stands the one Undo goes back to at most."""
        self._before: list[dict[str, object]] = []
        self._undone: list[dict[str, object]] = []
        self._now = self._work()
        self._typed_in = ""

    def remember(self, typed_in: str = "") -> None:
        """Keep the work as it was before the newest change, if there is one: a new change ends
        what Redo can bring back. `typed_in` names the field it was typed in, if any: what is
        typed there one letter after another is one change."""
        work = self._work()
        if work == self._now | {"shown": self.shown}:
            return  # another line shown is no change
        if not typed_in or typed_in != self._typed_in:
            self._before.append(self._now)
        self._undone, self._now, self._typed_in = [], work, typed_in

    def undo(self) -> None:
        """Take back the last change."""
        self.remember()
        if not self._before:
            raise CannotDraw("There is no change to take back.")
        self._bring_back(self._before, self._undone)

    def redo(self) -> None:
        """Bring back the last change taken back."""
        self.remember()
        if not self._undone:
            raise CannotDraw("There is no change to bring back.")
        self._bring_back(self._undone, self._before)

    def _bring_back(self, taken_from: list[dict[str, object]],
                    kept_in: list[dict[str, object]]) -> None:
        kept_in.append(self._now)
        self._put_back(taken_from.pop())

    def _put_back(self, work: dict[str, object]) -> None:
        for name, value in work.items():
            setattr(self, name, value)
        self._now, self._typed_in = self._work(), ""

    # --- The tables ---------------------------------------------------------------------------

    def table(self, name: str) -> PastedTable:
        """The table pasted as `name`, read from its rows once for each change to them."""
        text, opened = self.sources[name], self.opened.get(name)
        read = self._read.get(name)
        if read is None or read[0] != text or read[1] is not opened:
            table = pasted_table(text, opened)
            if opened is not None and text == pasted_text(opened):
                table = opened
            read = self._read[name] = (text, opened, table)
        return read[2]

    def table_problems(self, name: str) -> list[str]:
        """What a pasted table's first line still needs."""
        return header_problems(self.table(name).columns)

    def add_table(self, name: str, rows: str) -> None:
        """Paste another table's rows."""
        self._check_table_name(name)
        self.sources[name] = rows
        self._start_where_nothing_is(name)
        self.remember()

    def _start_where_nothing_is(self, name: str) -> None:
        """Start from the table `name` each line that starts from none yet, or from one that is
        there no more."""
        for line in self.lines:
            if line.start not in self.sources and not self.is_line(line.start):
                line.start = name

    def load_file(self, file: SampleFile, rows: str) -> str:
        """Take a CSV's rows as if they were pasted, and give its table's name here. They fill
        a table of that name that has none, whatever its database where the file or the table
        says none, if it is the only one; else they are a new table, and the samples, with
        nothing drawn on them, make way for the first. Two files that say the same table are
        refused, but where either says it by the plain name it was given: those are two tables,
        and the later one is numbered."""
        database = file.database or self.database
        alike = [name for name in self.files if self._is_table(name, database, file.table)]
        for loaded in [self.files[name] for name in alike]:
            if not (file.is_renamed or loaded.is_renamed):
                raise CannotDraw(f"{loaded.path} and {file.path} are both rows of the table "
                                 f"{file.table}, and it takes one file. Untick {loaded.path} "
                                 "first to load the other.")
            file = replace(file, is_renamed=True)
        without_rows = [name for name in self.sources if not self.table(name).rows
                        and self._is_table(name, database, file.table)]
        if not (without_rows or alike):
            without_rows = self._only_one_without_rows(file)
        if without_rows and not alike:
            name = without_rows[0]
        else:
            self._make_way()
            real_tables = [self.real_name(each).rpartition(".")[2] for each in alike]
            name = self.unused_table_name(file.table, real_tables)
            if file.is_renamed:
                file = replace(file, table=name)
        real = dict(self.names.get(name, {}))
        if file.database:
            real["database"] = file.database
        if name != file.table:
            real["table"] = file.table
        self.names[name], self.files[name], self.sources[name] = real, file, rows
        self._start_where_nothing_is(name)
        self.remember()
        return name

    def _only_one_without_rows(self, file: SampleFile) -> list[str]:
        """The table named as a CSV's that has no rows and no file, if there is one alone, and
        the file's name or the drawing doesn't say its database."""
        named = [name for name in self.sources
                 if name not in self.files and not self.table(name).rows
                 and self.real_name(name).rpartition(".")[2].lower() == file.table.lower()
                 and not (file.database and "." in self.real_name(name))]
        return named if len(named) == 1 else []

    def _is_table(self, name: str, database: str, table: str) -> bool:
        """Whether the table here called `name` is `table` of `database`, in any case."""
        return self.real_name(name).lower() == dotted(database, table).lower()

    def real_name(self, name: str) -> str:
        """A table's own name, such as ops.job_runs, or job_runs while its database isn't
        known."""
        real = self.names.get(name, {})
        return dotted(real.get("database") or self.database, real.get("table") or name)

    def _make_way(self) -> None:
        """Take off what the first file loaded takes the place of, unless a shape is drawn: the
        samples SQL Builder starts with, but for rows that were changed, and the table left
        without rows when its file was unticked."""
        if any(line.shapes for line in self.lines):
            return
        going = [name for name, rows in steps.SAMPLES if self.sources.get(name) == rows]
        left = self.left_without_rows
        if left in self.sources and not self.table(left).rows:
            going.append(left)
        for name in going:
            if name not in self.files:
                del self.sources[name]
                self.names.pop(name, None)
        self._start_where_nothing_is([*self.sources, ""][0])

    def take_new_rows(self, new_rows: dict[str, tuple[SampleFile, str]]) -> None:
        """Take the rows now in the CSVs of these tables, by each table's name. Each stays the
        table it was, by the number it may have been given."""
        for name, (file, rows) in new_rows.items():
            loaded = self.files[name]
            self.files[name] = replace(file, table=loaded.table, is_renamed=loaded.is_renamed)
            self.sources[name] = rows
        self.remember()

    def file_notes(self) -> list[str]:
        """What to know of the files loaded: a database their names don't give, a file of one
        column, and two files for one table."""
        lines = []
        without_database = [name for name in self.files if "." not in self.real_name(name)]
        if without_database:
            have = singular_or_plural(len(without_database), "has", "have")
            lines.append(f"{in_words(without_database)} {have} no database yet. "
                         "You can save the SQL without it. If you know it, type it at “The "
                         "database they are in”: a file's name can say it too, as "
                         "ops.job_runs.csv does.")
        for name, file in self.files.items():
            columns = self.table(name).columns
            if len(columns) == 1:
                in_file = {given: own for own, given in file.columns_renamed.items()}
                column = in_file.get(columns[0], columns[0])
                lines.append(f"{file.path} gives one column, {column}. If it holds more, "
                             "put commas, semicolons or tabs between them: in Excel, save it "
                             "as CSV UTF-8 (Comma delimited).")
        by_table: dict[str, list[str]] = {}
        for name, file in self.files.items():
            by_table.setdefault(self.real_name(name).lower(), []).append(file.path)
        for table, paths in by_table.items():
            if len(paths) > 1:
                lines.append(f"{in_words(paths)} are both rows of the table {table}. Untick "
                             "one of them.")
        return lines

    def no_rows_note(self, name: str) -> str:
        """Which CSV would fill a table with no rows, or "" for a table that has some."""
        if self.table(name).rows:
            return ""
        if name in self.files:
            return (f"{name} has no rows, as {self.files[name].path} holds its column names "
                    "alone. Add rows to that file, then press Read the folder again.")
        return (f"{name} has no rows. To see some here, put them in a file named "
                f"{self.real_name(name)}.csv in inputs/, beside this notebook, and tick it at "
                "Tables, or paste them there.")

    def change_rows(self, name: str, rows: str) -> str:
        """Take the rows typed or pasted for a table, and give what to say of the columns that
        were given a plain name, if any was."""
        opened = self.opened[name].columns if name in self.opened else []
        self.sources[name], renamed = with_plain_header(rows, opened)
        self.remember(f"the rows of {name}")
        return renames_said(renamed)

    def _check_table_name(self, name: str, renamed: str = "") -> None:
        others = [each for each in self._names_beside_the_only_line() if each != renamed]
        if not is_plain(name) or name_among([*others, *SETTINGS_NAMES], name) is not None:
            or_line = " or a line's" if len(self.lines) > 1 else ""
            raise CannotDraw("A table's name must be letters, digits and _, and not another "
                             f"table's{or_line} name, nor {KEPT_NAMES}.")

    def unused_table_name(self, base: str, taken: Iterable[str] = ()) -> str:
        """`base`, or, where a table can't have that name or it is one of `taken`, `base` with
        a number."""
        return unused_name(base, [*self._names_beside_the_only_line(), *SETTINGS_NAMES,
                                  *taken])

    def _names_beside_the_only_line(self) -> list[str]:
        """The names a table can't have: the other tables', and the lines', but for a line
        alone, whose name is checked when it is saved."""
        return self._names_taken() if len(self.lines) > 1 else list(self.sources)

    def rename_table(self, name: str, renamed: str) -> None:
        """Rename a pasted table, and in each shape that joins or stacks it."""
        self._check_table_name(renamed, name)
        self._check_no_formula_names(name)
        if name in self.files and not self.names.get(name, {}).get("table"):
            # The file still says which table its rows are of.
            self.names[name] = {**self.names.get(name, {}), "table": name}
        for by_table in ("sources", "opened", "names", "files"):
            setattr(self, by_table, {renamed if each == name else each: value
                                     for each, value in getattr(self, by_table).items()})
        if self.left_without_rows == name:
            self.left_without_rows = renamed
        for line in self.lines:
            line.start = renamed if line.start == name else line.start
            for shape in line.shapes:
                steps.rename_other(shape.answers, name, renamed)
        self.remember()

    def set_real_name(self, name: str, part: str, typed: str) -> None:
        """Say where a pasted table's real one is: `part` is "database" or "table"."""
        self.names[name] = {**self.names.get(name, {}), part: typed}
        self.remember(f"{part} of {name}")

    def start_from(self, name: str) -> None:
        """Start the line shown from a table or another line."""
        self._change_what_is_read(functools.partial(setattr, self, "start", name))
        self.remember()

    def take_file_off(self, name: str) -> str:
        """Take off the table loaded from a file, and give what to say of it. The only table
        there is keeps its columns, so its shapes still work, and loses its rows."""
        if len(self.sources) > 1:
            self.take_table_off(name)
            return ""
        file = self.files.pop(name)
        self.sources[name] = pasted_text(PastedTable(self.table(name).columns, []))
        self.left_without_rows = name
        self.remember()
        return (f"Took off the rows of {file.path}. {name} is your only table, so its columns "
                "stay, and the drawing has no rows until you tick a file.")

    def take_table_off(self, name: str) -> None:
        """Take off a table no shape uses."""
        if len(self.sources) == 1:
            raise CannotDraw("This is your only table. Press Add a table, or load another "
                             "file, before you take it off.")
        for line in self.lines:
            for number, shape in enumerate(line.shapes):
                if name in [*steps.others_of(shape.answers), *self._formula_reads(shape)]:
                    raise CannotDraw(f"{self._shape_of(line, number)}, uses {name}. Take that "
                                     "step out, or have it use another table, first.")
            if line.shapes and line.start == name:
                raise CannotDraw(f"{self._shape_of(line, 0)}, starts from {name}. Choose "
                                 "another table at Start from, or take your steps out, first.")
        for by_table in (self.sources, self.opened, self.names, self.files):
            by_table.pop(name, None)
        self._start_where_nothing_is(list(self.sources)[0])
        self.remember()

    def _formula_reads(self, shape: Shape) -> list[str]:
        """The pasted tables and the lines a shape's formula reads, if it has one."""
        return self._tables_read(str(shape.answers.get("formula", "")))

    def _tables_read(self, formula: str) -> list[str]:
        """The pasted tables and the other lines a formula reads, such as jobs in jobs[team]:
        the workbook holds each one's rows."""
        named = _tables_named(formula)
        return [name for name in dict.fromkeys(self._names_taken(but=self.shown))
                if name_among(named, name) is not None]

    # --- Shapes put in, answered, moved and taken out -----------------------------------------

    def put_in(self, kind: str, at: int | None = None) -> None:
        """Add a shape of `kind` before shape `at`, or at the end, with its first answers. The
        others keep theirs."""
        if at is None:
            at = len(self.shapes)
        place = self._place_before(at)
        shape = Shape(kind, self._first_answers(kind, place, self._columns_along()[place]))
        shapes = [*self.shapes[:at], shape, *self.shapes[at:]]
        _check_order(shapes)
        _join_query(shape, shapes[at + 1:at + 2])
        self.shapes = shapes
        if shape.is_query_step and name_among(self.sources, self.shown) is not None:
            # A workbook of formulas alone was opened: a step makes its result a table of its
            # own.
            self.rename_line(self.shown, unused_name("result", self.sources))
        self.remember()

    def answer(self, number: int, answers: dict[str, object], typed_in: str = "") -> None:
        """Change these answers of shape `number`. `typed_in` names the field typed in."""
        shape = self.shapes[number]
        if "comparison" in answers:
            self._compare_by(number, str(answers["comparison"]), "name" in answers)
        if "other" in answers or "formula" in answers:
            self._change_what_is_read(functools.partial(shape.answers.update, answers))
        else:
            shape.answers.update(answers)
        self.remember(f"{typed_in} of {number} in {self.shown}" if typed_in else "")

    def _compare_by(self, number: int, comparison: str, is_named: bool) -> None:
        """Change what a Compare works out. A row number is a step of a query and the others are
        formulas, so a change from one to the other leaves a query, or joins one. A name you
        haven't changed yet follows it."""
        shape = self.shapes[number]
        was, was_query_step = str(shape.answers["comparison"]), shape.is_query_step
        shape.answers["comparison"] = comparison
        try:
            _check_order(self.shapes)
        except CannotDraw:
            shape.answers["comparison"] = was
            raise
        if was_query_step and not shape.is_query_step:
            _leave_query(shape, self.shapes[:number][-1:], self.shapes[number + 1:number + 2])
            _clear_query(shape)
        if not was_query_step:
            _join_query(shape, self.shapes[number + 1:number + 2])
        before = self._columns_along()[self._input_place(number)]
        columns = before.columns if before is not None else []
        if not is_named and shape.answers["name"] == unused_name(
                steps.COMPARE_OF[was].column, columns):
            shape.answers["name"] = unused_name(steps.COMPARE_OF[comparison].column, columns)

    def neighbour_of(self, number: int, step: int) -> int | None:
        """The shape that shape `number` changes places with, one step up (-1) or down (1), or
        None where it is the first or the last. One beside the line moves only among those
        beside it, and one on the line passes them by."""
        at = number + step
        while 0 <= at < len(self.shapes):
            if self.shapes[number].is_beside:
                return at if self.shapes[at].is_beside else None
            if not self.shapes[at].is_beside:
                return at
            at += step
        return None

    def move(self, number: int, step: int) -> int:
        """Move shape `number` one step up (-1) or down (1), and give its new number. Each shape
        keeps its answers."""
        at = self.neighbour_of(number, step)
        if at is None:
            return number
        shapes = list(self.shapes)
        shapes[number], shapes[at] = shapes[at], shapes[number]
        _check_order(shapes)
        one, other = shapes[number], shapes[at]
        if one.is_query_step and other.is_query_step:
            for name in QUERY_START | QUERY_END:
                value_of_one = getattr(one, name)
                setattr(one, name, getattr(other, name))
                setattr(other, name, value_of_one)
        self.shapes = shapes
        self.remember()
        return at

    def take_out(self, number: int) -> None:
        """Take shape `number` out. The others keep their answers."""
        out = self.shapes[number]
        shapes = [shape for shape in self.shapes if shape is not out]
        _check_order(shapes)
        _leave_query(out, shapes[:number][-1:], shapes[number:number + 1])
        # With no shape after them, New columns beside the line are its end.
        for shape in reversed(shapes):
            if not shape.is_beside:
                break
            shape.is_beside = False
        self.shapes = shapes
        self.remember()

    def _first_answers(self, kind: str, place: int, before: Rows | None) -> dict[str, object]:
        """A new shape's first answers: the first of each choice, and the first columns. A Join
        and a Stack start with no table: any one put in for you would look chosen. A Group
        starts with the last number column to total, and with none where there is none: a total
        of a date or a text is no number. `before` are the columns at `place`."""
        columns = before.columns if before is not None else []
        numbers = self._number_columns(place, before) if before is not None else []
        names = list(columns)
        for shape in self.shapes:
            names += _columns_made(shape)
        first_total = list(steps.totals_offered())[0]
        first_compare = steps.COMPARES[0]
        last_number = numbers[-1] if numbers else ""
        to_total = last_number
        if len(numbers) > 1 and last_number == columns[0]:
            to_total = numbers[-2]
        return {
            "pick": {"columns": list(columns), "renames": {}},
            "new_column": {"name": unused_name("new_column", names), "formula": ""},
            "filter": {"conditions": {"match": "all", "items": [new_condition(columns)]}},
            "group": {"keys": columns[:1], "totals": [
                {"name": "total", "kind": first_total, "column": to_total}]},
            "join": {"other": "", "keys": [], "other_keys": [],
                     "kind": list(JOIN_KINDS)[0], "columns": []},
            "stack": {"other": ""},
            "keep": {"keys": [], "order": [new_order()], "count": "1",
                     "number": {"name": "n", "keeps": False}},
            "compare": {"name": unused_name(first_compare.column, names),
                        "comparison": first_compare.kind, "keys": [],
                        "column": last_number,
                        "order": [{"column": "", "direction": "ascending"}]},
        }[kind]

    def _number_columns(self, place: int, before: Rows) -> list[str]:
        """The columns that hold numbers, of those at `place`: by the Hive types the conversion
        gave them, or, where it gave none, by the values pasted into them."""
        types = dict(self._typed_columns_at(place))
        numbers = []
        for column in before.columns:
            pasted = [value for value in before.values.get(column, []) if value is not None]
            if types.get(column):
                is_number = hive_type_name(types[column]).split("(")[0] in NUMBER_RANKS
            else:
                is_number = pasted != [] and all(
                    isinstance(value, (int, float)) and not isinstance(value, bool)
                    for value in pasted)
            if is_number:
                numbers.append(column)
        return numbers

    def _typed_columns_at(self, place: int) -> list[list[str]]:
        """The columns at `place` with the Hive types the conversion gave them; none where it
        gave none."""
        if place == 0 and self.is_line(self.start):
            there = self.on_line(self.start)
            return there._typed_columns_at(len(there.shapes))
        answer = self.answered()
        if answer is None:
            return []
        if place == 0:
            return answer["tables"].get(self.start, [])
        return answer["shapes"][place - 1]["columns"] if answer["shapes"] else []

    # --- Where each shape reads its rows ------------------------------------------------------

    def _place_before(self, at: int) -> int:
        """The place whose rows a step before shape `at` reads: 0 for the start, or n for those
        after the n-th shape, past any New columns that stand beside the line."""
        while at > 0 and self.shapes[at - 1].is_beside:
            at -= 1
        return at

    def _input_place(self, number: int) -> int:
        """The place whose rows shape `number` reads."""
        return number if self.shapes[number].is_beside else self._place_before(number)

    def reads_shape(self, number: int) -> int | None:
        """The shape whose rows shape `number` reads, or None for the start."""
        place = self._input_place(number)
        return place - 1 if place else None

    def _columns_along(self) -> list[Rows | None]:
        """The columns at each place: None at the start where its table's names need a change,
        or its line isn't finished, and after an unfinished shape."""
        along: list[Rows | None] = [self._rows_of(self.start)]
        for number, shape in enumerate(self.shapes):
            before = along[self._input_place(number)]
            after = None
            if before is not None and not self._shape_problems(number, along):
                after = self._rows_after(shape, before)
            along.append(after)
        return along

    def _rows_of(self, name: str) -> Rows | None:
        """The columns of a table or of a line, or None while one of them needs something."""
        if self.is_line(name):
            there = self.on_line(name)
            return there._columns_along()[-1] if there.shapes else None
        if not name or self.table_problems(name):
            return None
        table = self.table(name)
        return _pasted_values(table, table.columns)

    def _rows_after(self, shape: Shape, before: Rows) -> Rows:
        """The columns after a shape's step, each with the pasted values it can hold."""
        columns = builder_answers.columns_after(shape.kind, shape.answers, before.columns)
        values = {column: before.values[column] for column in before.values
                  if column in columns}
        if shape.kind == "pick":
            renames = steps.renames_of_kept(shape.answers)
            values = {renames.get(column, column): before.values.get(column, [])
                      for column in shape.answers["columns"]}
        elif shape.kind == "group":
            values = {key: before.values.get(key, []) for key in shape.answers["keys"]}
        elif shape.kind == "join":
            brought = self._rows_of(shape.answers["other"]).values
            values |= {column: brought.get(column, []) for column in shape.answers["columns"]}
        return Rows(columns, values)

    def columns_before(self, number: int) -> list[str]:
        """The columns shape `number` can choose from: those before it, though a shape there may
        be unfinished still."""
        return self._columns_at(self._input_place(number))

    def _columns_at(self, place: int) -> list[str]:
        """The columns at a place, as far as the shapes before it say."""
        if place == 0:
            return self.columns_of(self.start)
        shape = self.shapes[place - 1]
        columns = builder_answers.columns_after(
            shape.kind, shape.answers, self._columns_at(self._input_place(place - 1)))
        return [column for column in dict.fromkeys(columns) if column]

    def columns_of(self, name: str) -> list[str]:
        """The columns of a table or of a line, as far as its shapes say."""
        if self.is_line(name):
            there = self.on_line(name)
            return there._columns_at(len(there.shapes))
        return self.table(name).columns

    # --- What each shape still needs ----------------------------------------------------------

    def problems(self, number: int) -> list[str]:
        """What shape `number` still needs, in words; none when it is finished."""
        along = self._columns_along()
        if along[self._input_place(number)] is not None:
            return self._shape_problems(number, along)
        place = self._input_place(number)
        while place > 0 and along[self._input_place(place - 1)] is None:
            place = self._input_place(place - 1)
        if place:
            return [f"a fix to {self.shape_in_words(place - 1)}, first"]
        if self.is_line(self.start):
            return [f"a fix to the line {self.start}, first"]
        return [f"a fix to the column names of {self.start}, first"]

    def _shape_problems(self, number: int, along: list[Rows | None]) -> list[str]:
        """What shape `number` still needs, the columns before it known."""
        shape = self.shapes[number]
        before = along[self._input_place(number)]
        needs = {"pick": _pick_problems, "filter": _filter_problems, "group": _group_problems,
                 "keep": _keep_problems, "compare": _compare_problems}
        problems = []
        if shape.kind in needs:
            problems += needs[shape.kind](shape.answers, before.columns)
        elif shape.kind == "new_column":
            problems += self._new_column_problems(number, along)
        elif shape.kind == "as_written":
            problems += self._name_problems_of(steps.others_of(shape.answers))
        else:
            problems += self._other_table_problems(number, along)
        for column in _columns_read(shape):
            if column not in before.columns:
                problems.append(self._gone_column(column, number, along))
        return problems

    def _new_column_problems(self, number: int, along: list[Rows | None]) -> list[str]:
        """What a New column still needs before the Toolbox can read it. A column of its formula
        that no shape has is left to the Toolbox, which says what is near it; so is one a New
        column makes on the same rows, as Excel reads a Table's formulas in any order."""
        name, formula = [str(self.shapes[number].answers[slot]) for slot in ("name", "formula")]
        columns = along[self._input_place(number)].columns
        problems = [] if is_plain(name) else [f"give it {A_NAME}"]
        problems += repeated_name_problems([*columns, name] if name else columns)
        if not formula.strip():
            return [*problems, "write its formula"]
        problems += self._name_problems_of(self._tables_read(formula))
        if (self.shown not in self.sources and not self._is_on_the_last_table(number)
                and name_among(_tables_named(formula), self.shown) is not None):
            problems.append(f"take {self.shown} out of its formula, as {self.shown} is what "
                            "this line gives, made from this very column. For a total of the "
                            "rows here, add a Compare with its group in its place")
        for column in _columns_in_formula(formula):
            if (name_among(columns, column) is None
                    and self._maker_on_the_same_rows(column, number) is None
                    and self._who_had_column(column, number, along)):
                problems.append(self._gone_column(column, number, along))
        return problems

    def _is_on_the_last_table(self, number: int) -> bool:
        """Whether a New column stands on the Table of the line's own name, whose rows its
        formula may then total: with no step of a query after it, and one before it or a query
        that loads the start."""
        has_step_before = any(shape.is_query_step for shape in self.shapes[:number])
        has_step_after = any(shape.is_query_step for shape in self.shapes[number:])
        return not has_step_after and (has_step_before or self._is_start_shared())

    def _name_problems_of(self, tables: list[str]) -> list[str]:
        """What each of these pasted tables and lines needs before it can be read."""
        problems = [f"a fix to the line {name}, first" for name in tables
                    if self.is_line(name) and self._rows_of(name) is None]
        return problems + [
            f"change the column names of {name}: the line under the box you paste its rows "
            "into says which" for name in tables
            if name in self.sources and self.table_problems(name)]

    def _other_table_problems(self, number: int, along: list[Rows | None]) -> list[str]:
        """What a Join or a Stack still needs of the table it brings in."""
        shape = self.shapes[number]
        name = str(shape.answers["other"])
        if name not in self.sources and not self.is_line(name):
            return [f"choose the table to {shape.kind}, as none is chosen yet"]
        problems = self._name_problems_of([name])
        if problems and self.is_line(name):
            return problems
        before, other = along[self._input_place(number)].columns, self.columns_of(name)
        if shape.kind == "stack":
            if before != other:
                problems.append(f"{name}'s columns aren't those of the rows before, in order")
            return problems
        for place, pair in enumerate(steps.key_pairs(shape.answers), start=1):
            if "" in pair:
                problems.append(f"match {place}: choose both of its columns")
        for column in [*shape.answers["other_keys"], *shape.answers["columns"]]:
            if column and column not in other:
                problems.append(f"another column in place of {column}, which {name} doesn't "
                                "have")
        return problems + [f"{column} is a column already: leave it out"
                           for column in shape.answers["columns"]
                           if name_among(before, column) is not None]

    def _gone_column(self, column: str, number: int, along: list[Rows | None]) -> str:
        """What a shape needs where it reads a column the rows before it don't have."""
        what_to_do = self._who_had_column(column, number, along) or (
            "No step makes it now. Use another column, or press Undo if you have just taken "
            "it out.")
        return f"the column {column}, which the rows before it don't have. {what_to_do}"

    def _who_had_column(self, column: str, number: int, along: list[Rows | None]) -> str:
        """Which shape last had a column the rows before shape `number` don't have, or makes it
        later, and what to do; "" where none does."""
        place, dropped = self._input_place(number), -1
        while place > 0 and column not in along[place].columns:
            dropped = place - 1
            place = self._input_place(dropped)
        if column in along[place].columns:
            kind = "line" if self.is_line(self.start) else "table"
            had = f"{self.shape_in_words(place - 1)}," if place else f"The {kind} {self.start}"
            new_name = None
            if self.shapes[dropped].kind == "pick":
                new_name = steps.renames_of_kept(self.shapes[dropped].answers).get(column)
            does = f"calls it {new_name}" if new_name else "leaves it out"
            return (f"{had} had it last, and {self.shape_in_words(dropped)}, {does}. Change "
                    "that step, press Move up until this one comes before it, or use another "
                    "column.")
        maker = self._later_maker_of(column, number)
        if maker is None:
            return ""
        return (f"{self.shape_in_words(maker)}, makes it, and comes after this one. Press Move "
                "down until this one comes after it, or use another column.")

    def _later_maker_of(self, column: str, number: int) -> int | None:
        """The shape after shape `number` that makes `column`, or None."""
        for at in range(number + 1, len(self.shapes)):
            if name_among(_columns_made(self.shapes[at]), column) is not None:
                return at
        return None

    def _maker_on_the_same_rows(self, column: str, number: int) -> int | None:
        """The formula column at or after shape `number`, on the same rows, that makes
        `column`, or None."""
        for at in range(number, len(self.shapes)):
            if self.shapes[at].is_query_step:
                return None
            if name_among(_columns_made(self.shapes[at]), column) is not None:
                return at
        return None

    # --- What is said of a shape --------------------------------------------------------------

    def shape_in_words(self, number: int) -> str:
        """A shape in words, such as "Shape 2, Filter": its number, and what it does."""
        return f"Step {number + 1}, {steps.STEP_OF[self.shapes[number].kind].label}"

    def _shape_of(self, line: Line, number: int) -> str:
        """A shape of any line in words, with its line's name where there are several."""
        words = self.on_line(line.name).shape_in_words(number)
        return f"{words}, of the line {line.name}" if len(self.lines) > 1 else words

    def notes(self, number: int) -> list[str]:
        """What is worth knowing of a shape that isn't wrong: whose rows it reads, the values
        typed over its formula, the quotes typed around a value, and the columns of its formula
        made after it."""
        shape = self.shapes[number]
        lines = []
        read = self.reads_shape(number)
        if self._input_place(number) < number:
            whose = self.start if read is None else self.shape_in_words(read)
            lines.append(f"This step reads the rows of {whose}, without the New columns drawn "
                         "below it.")
        if shape.typed_over:
            rows = ", ".join(str(row + 1) for row in shape.typed_over)
            lines.append(f"Values typed over this formula stay in data rows {rows}.")
        if shape.kind == "filter":
            lines += [steps.quotes_note(place, condition) for place, condition
                      in steps.conditions_of(shape.answers["conditions"])]
        if shape.kind == "new_column":
            lines += self._notes_of_later_columns(number)
        if shape.kind == "as_written":
            lines += [f"Kept as it was written: {shape.answers['why']}",
                      shape.answers["written"]]
            if ROWS_BEFORE in shape.answers["written"]:
                lines.append(WHAT_ROWS_BEFORE_IS)
        lines.append(self._count_note(number))
        return [line for line in lines if line]

    def _count_note(self, number: int) -> str:
        """What a Filter or a Join did to the count of rows, where a person may not mean it: no
        row met, or every one; no row matched, or rows that match several. "" for any other, and
        where the rows aren't worked out."""
        shape = self.shapes[number]
        answer = self.answered()
        shapes = answer["shapes"] if answer is not None else []
        if shape.kind not in ("filter", "join") or number >= len(shapes):
            return ""
        result, before = shapes[number], _rows_that_hold(self._rows_given_to(number))
        if not before or result["refused"] or result["unknown"]:
            return ""
        if shape.kind == "filter":
            return _filter_note(len(before), len(result["rows"]))
        other = str(shape.answers["other"])
        there = self.on_line(other)._rows_at_its_end() if self.is_line(other) else (
            self.table(other).rows)
        return _join_note(shape.answers, before, there, len(result["rows"]))

    def _rows_given_to(self, number: int) -> list[dict[str, object]]:
        """The rows that go into a shape of the line shown, each a value by its column."""
        if not number:
            if self.is_line(self.start):
                return self.on_line(self.start)._rows_at_its_end()
            return self.table(self.start).rows
        return _by_column(self.answered()["shapes"][number - 1])

    def _rows_at_its_end(self) -> list[dict[str, object]]:
        """The rows the line shown gives; none where they aren't worked out."""
        if not self.shapes:
            return self._rows_given_to(0)
        answer = self.answered()
        shapes = answer["shapes"] if answer is not None else []
        return _by_column(shapes[-1]) if len(shapes) == len(self.shapes) else []

    def empty_filters(self) -> list[str]:
        """A sentence for each Filter the saved line needs that no row meets."""
        found = []
        for name in self.lines_behind(self.result):
            line, there = self.line(name), self.on_line(name)
            for number, shape in enumerate(line.shapes):
                note = there._count_note(number) if shape.kind == "filter" else ""
                if note.startswith(NO_ROW_MEETS):
                    found.append(f"{self._shape_of(line, number)}: {note}")
        return found

    def parts_as_written(self) -> list[str]:
        """A sentence for each part of the saved line kept as it was written."""
        found = []
        for name in self.lines_behind(self.result):
            line = self.line(name)
            found += [f"{self._shape_of(line, number)}: kept as it was written, as "
                      f"{shape.answers['why']}."
                      for number, shape in enumerate(line.shapes) if shape.kind == "as_written"]
        return found

    def quotes_kept(self, before: int | None = None) -> list[str]:
        """A sentence for each value typed in single quotes that the saved line's SQL compares
        with, quotes and all; or, given `before`, the SQL's up to that step of the line
        shown."""
        found = []
        last = self.result if before is None else self.shown
        for name in self.lines_behind(last):
            line = self.line(name)
            shapes = line.shapes[:before] if name == last else line.shapes
            for number, shape in enumerate(shapes):
                if shape.kind != "filter":
                    continue
                notes = [steps.quotes_kept_note(place, condition) for place, condition
                         in steps.conditions_of(shape.answers["conditions"])]
                found += [f"{self._shape_of(line, number)}: {note}" for note in notes if note]
        return found

    def _notes_of_later_columns(self, number: int) -> list[str]:
        before = self.columns_before(number)
        lines = []
        for column in _columns_in_formula(str(self.shapes[number].answers["formula"])):
            maker = self._maker_on_the_same_rows(column, number + 1)
            if name_among(before, column) is None and maker is not None:
                lines.append(f"{self.shape_in_words(maker)}, makes {column} on the same rows, "
                             "so the SQL has it. To see it in the rows here too, press Move "
                             "down until this step comes after that one.")
        return lines

    def written_in_workbook(self, number: int) -> str:
        """What a finished shape writes into the workbook: its formula, or its M step; "" for an
        unfinished one."""
        before = self._columns_along()[self._input_place(number)]
        shape = self.shapes[number]
        if before is None or self.problems(number):
            return ""
        if shape.is_query_step:
            return steps.shape_written(shape.kind, shape.answers, "the rows before", before)
        if shape.kind == "new_column":
            return f"={shape.answers['formula']}"
        return "=" + steps.formula_written(shape.kind, shape.answers, "this_table")

    # --- The workbook, and the conversion's answer --------------------------------------------

    def why_not_saved(self) -> str:
        """Why the drawing can't be saved as a workbook yet, or "" when it can."""
        return self._why_not_written([line.name for line in self.lines])

    def why_no_sql(self) -> str:
        """Why the saved line's SQL can't be shown yet, or "" when it can: it shows only where
        it can be saved. A line it doesn't read may still be unfinished."""
        return self._why_not_written(self.lines_behind(self.result))

    def why_not_worked_out(self) -> str:
        """Why the line shown can't be worked out whole yet, or "" when it can."""
        return self._why_not_written(self.lines_behind(self.shown))

    def _why_not_written(self, names: list[str]) -> str:
        """Why these lines can't be written into a workbook yet, or "" when they can."""
        for name in names:
            why = self.on_line(name)._why_unfinished()
            if why:
                return why
        [first, *_] = names
        is_named_as_opened = (name_among([self.start], first) is not None
                              and self.start in self.opened
                              and not any(shape.is_query_step for shape in self.shapes))
        if (len(self.lines) == 1 and not self._is_line_name(first, first)
                and not is_named_as_opened):
            return ("The name of the table you save must be letters, digits and _, not start "
                    "with a digit, and not the name of a table at Tables, nor "
                    f"{KEPT_NAMES}.")
        try:
            self._pieces(names)
        except CannotDraw as why:
            return str(why)
        return ""

    def _why_unfinished(self) -> str:
        """What the line shown still needs, with where to give it, or "" where it is
        finished."""
        has_several = len(self.lines) > 1
        if not self.shapes and has_several:
            return (f"The line {self.shown} has no step yet. Choose it at Line, under Steps, "
                    "to add one or to take the line out.")
        if not self.shapes:
            return "Add a step first: there is nothing to save yet."
        along = self._columns_along()
        if along[0] is None and self.is_line(self.start):
            return f"The line {self.shown} still needs a fix to the line {self.start}, first."
        if along[0] is None:
            return (f"The table {self.start} still needs a change to its column names: the "
                    "line under the box you paste its rows into says which.")
        for number in range(len(self.shapes)):
            if along[number + 1] is None:
                problem = self._shape_problems(number, along)[0].removesuffix(".")
                where = "it at Line, then at Step," if has_several else "it at Step"
                return (f"{self._shape_of(self.line(self.shown), number)}, is unfinished. "
                        f"Choose {where} to finish it. Still needs: {problem}.")
        return ""

    def workbook(self) -> bytes:
        """The Formula workbook of the drawing, as a file; refused while `why_not_saved` says
        why. Each Table a query loads holds the rows the conversion worked out, and its first
        sheet says what the file is."""
        why = self.why_not_saved()
        if why:
            raise CannotDraw(why)
        names = [line.name for line in self.lines]
        answers = {name: self.on_line(name).answered() for name in names}
        for answer in answers.values():
            if answer["problem"]:
                raise CannotDraw(answer["problem"])
        return workbook_file(*self._pieces(names, answers), names, self.result,
                             words_of_workbook(self))

    def answered(self) -> dict[str, object] | None:
        """What the conversion answers of the line shown, with those it reads, as
        `builder_answers.answer` gives it; while they can't be written, of its finished shapes
        alone, those before the first unfinished one; None where none is finished."""
        workbook = self._workbook_of_the_line()
        if workbook is None:
            return None
        asked = json.dumps({"database": self.database, "names": self.names})
        return json.loads(_answered(workbook, asked))

    def workbook_to_convert(self) -> bytes | None:
        """The workbook `answered` asks about, for one who needs its SQL and not its rows."""
        return self._workbook_of_the_line()

    def _workbook_of_the_line(self) -> bytes | None:
        """The workbook to ask the conversion about, its queries' Tables with no rows worked
        out: the Hive reads none of them. A Total Row and values typed over formulas are left
        out where the line can't be written, as they may be what stops it."""
        behind = self.lines_behind(self.shown)
        if not self._why_not_written(behind):
            return workbook_file(*self._pieces(behind), behind, self.shown)
        along = self._columns_along()
        finished = 0
        while finished < len(self.shapes) and along[finished + 1] is not None:
            finished += 1
        if along[0] is None or not finished:
            return None
        part = copy.copy(self)
        # Its own name where it can have it, as its formulas may read it.
        name = self.shown if self._is_line_name(self.shown, self.shown) else "result"
        cut = Line(unused_name(name, self._names_taken(but=self.shown)), self.start,
                   self.shapes[:finished])
        part.lines = [cut if line.name == self.shown else line for line in self.lines]
        part.shown, part.tables_to_keep, part.keys = cut.name, [], None
        behind = part.lines_behind(cut.name)
        return workbook_file(*part._pieces(behind), behind, cut.name)

    def open_workbook(self, workbook: bytes) -> str:
        """Draw a Formula workbook's steps in place of what is drawn, and give what to tell the
        person who opens it. One that can't be drawn leaves everything as it was."""
        answer = json.loads(_answered(workbook, json.dumps({"open": True})))
        if answer["problem"]:
            raise CannotDraw(answer["problem"])
        before = self._work()
        self._draw_opened(answer["drawing"])
        why = self._why_not_opened()
        if why:
            now, typed_in = self._now, self._typed_in
            self._put_back(before)
            self._now, self._typed_in = now, typed_in
            raise CannotDraw(why)
        self.remember()
        return str(answer["drawing"]["notice"])

    def _why_not_opened(self) -> str:
        """Why the drawing just opened can't be worked on, or "" where it can."""
        names = [line.name for line in self.lines]
        for name in names if len(names) > 1 else []:
            if not self._is_line_name(name, name):
                return (f"Give the query {name} a name of letters, digits and _ that doesn't "
                        f"start with a digit, isn't {KEPT_NAMES}, and that no Table and no "
                        "other query has.")
        for name in names:
            there = self.on_line(name)
            for number, after in enumerate(there._columns_along()[1:]):
                if after is None:
                    label = steps.STEP_OF[there.shapes[number].kind].label
                    return f"{label} needs a change. " + ". ".join(there.problems(number))
        return self.why_not_saved()

    def _draw_opened(self, drawing: dict[str, object]) -> None:
        """Take a workbook's drawing, as `builder_answers.answer` gives it, as this one."""
        self.lines = [_opened_line(line) for line in drawing["lines"]]
        self.result = self.shown = drawing["result"]
        self.opened = {table["name"]: _opened_table(table) for table in drawing["sources"]}
        self.sources = {name: pasted_text(table) for name, table in self.opened.items()}
        self.names, self.files = {}, {}
        self.keys = None
        if drawing["keys"] is not None:
            self.keys = (drawing["keys"]["name"], _opened_table(drawing["keys"]))
        self.tables_to_keep = []
        for table in drawing["tables_to_keep"]:
            typed_over = [shape.opened_as for shape in self._every_shape()
                          if shape.typed_over and shape.opened_on == table["name"]]
            self.tables_to_keep.append(KeptTable(table["name"], _opened_table(table),
                                                 table["totals"], typed_over))

    # --- What the drawing writes into the workbook --------------------------------------------

    def _pieces(self, names: list[str],
                answers: dict[str, dict[str, object] | None] | None = None
                ) -> tuple[list[WorkbookTable], list[WorkbookQuery]]:
        """The Tables and the Power Queries of these lines, all finished, and each after those
        it reads. `answers` gives, by line, the rows of each Table a query loads."""
        tables = self._source_tables(names)
        queries: list[WorkbookQuery] = []
        taken = {*self._names_taken(), *([self.keys[0]] if self.keys is not None else [])}
        for name in names:
            there = self.on_line(name)
            there._written = names
            there._write_line(tables, queries, taken, answers or {})
        self._keep_what_was_opened(tables, is_part=len(names) < len(self.lines))
        return tables, queries

    def _write_line(self, tables: list[WorkbookTable], queries: list[WorkbookQuery],
                    taken: set[str], answers: dict[str, dict[str, object] | None]) -> None:
        """Add the Tables and the Power Queries of the line shown. A New column goes on the
        Table before it. A run of other shapes makes one Power Query, ending at the next
        formula or at the start of another query of the workbook opened. The last has the
        line's name."""
        along = self._columns_along()
        count_before = len(queries)
        answer = answers.get(self.shown)
        steps_drawn = [at for at, shape in enumerate(self.shapes) if shape.is_query_step]
        [current] = [table for table in tables if table.name == self.start]
        is_loaded = not self.shapes[0].is_query_step and self._is_start_shared()
        if is_loaded:
            current = self._start_loaded(tables, queries, taken, answers)
        pending = []
        for number, shape in enumerate(self.shapes):
            columns = along[number + 1].columns
            if not shape.is_query_step:
                _add_formula(current, shape, columns)
                continue
            pending.append(number)
            if self._query_goes_on(number):
                continue
            name = self.shown
            if number != steps_drawn[-1]:
                name = self._name_between(pending, len(queries) - count_before + 1, taken)
            taken.add(name)
            queries.append(self._query_of(current.name, pending, name, along))
            current = WorkbookTable(name, list(columns), _rows_saved(answer, number, columns))
            if (not shape.fills_no_table or number + 1 == len(self.shapes)
                    or not self._reads_query_itself(number + 1)):
                tables.append(current)
            pending = []
        if not steps_drawn and not is_loaded and name_among([self.start], self.shown) is None:
            # New columns alone stand on the pasted Table: a query that loads it gives the
            # result the name you save it under.
            queries.append(_query_of_a_whole_table(self.shown, current.name))
            tables.append(WorkbookTable(self.shown, list(current.columns), _rows_saved(
                answer, len(self.shapes) - 1, current.columns)))

    def _name_between(self, numbers: list[int], count: int, taken: set[str]) -> str:
        """The name of the query of the shapes `numbers`, the line's query number `count`, which
        isn't its last: the one it had in the workbook opened, or the line's with the number."""
        opened = [self.shapes[at].query_name for at in numbers if self.shapes[at].query_name]
        return unused_name([f"{self.shown}_{count}", *opened][-1], taken)

    def _is_start_shared(self) -> bool:
        """Whether another line has or reads the Table the line shown starts from, so that New
        columns put on it would be that line's too: one written with it, so that its SQL is the
        same whatever else is drawn, or any, where a formula of its own names the line."""
        others = [line.name for line in self.lines if line.name != self.shown]
        names_itself = any(
            name_among(_tables_named(str(shape.answers.get("formula", ""))), self.shown)
            for shape in self.shapes)
        if self._written and not names_itself:
            others = [name for name in others if name in self._written]
        return self.is_line(self.start) or any(
            self.start in self.on_line(name)._names_read() for name in others)

    def _start_loaded(self, tables: list[WorkbookTable], queries: list[WorkbookQuery],
                      taken: set[str], answers: dict[str, dict[str, object] | None]
                      ) -> WorkbookTable:
        """Add a query that gives the rows the line shown starts from as they are, and the Table
        it fills, for the line's own New columns to stand on."""
        name = self.shown
        if any(shape.is_query_step for shape in self.shapes):
            name = unused_name(f"{self.shown}_1", taken)
        taken.add(name)
        columns = self.columns_of(self.start)
        if self.is_line(self.start):
            last = len(self.line(self.start).shapes) - 1
            rows = _rows_saved(answers.get(self.start), last, columns)
        else:
            rows = self.table(self.start).rows
        queries.append(_query_of_a_whole_table(name, self.start))
        tables.append(WorkbookTable(name, list(columns), rows))
        return tables[-1]

    def _query_goes_on(self, number: int) -> bool:
        """Whether the query of shape `number` goes on with the shape after it."""
        after = self.shapes[number + 1:number + 2]
        return after != [] and after[0].is_query_step and not after[0].starts_query

    def _reads_query_itself(self, number: int) -> bool:
        """Whether the query that starts at shape `number` reads the query before it, not the
        Table that one fills, which may have New columns beside the line."""
        if number == 0:
            return False
        before = self.shapes[number - 1]
        return before.is_beside or (
            self.shapes[number].reads_query != "" and before.is_query_step)

    def tables_read(self) -> list[str]:
        """The pasted tables the line shown needs, and those it reads, each line's start
        first."""
        return self._tables_of(self.lines_behind(self.shown))

    def count_of_rows(self, name: str) -> int:
        """How many rows were given for a table."""
        return len(_rows_that_hold(self.table(name).rows))

    def tables_behind(self, names: list[str]) -> list[str]:
        """The tables these lines need, and the lines they read."""
        behind = []
        for name in names:
            behind += self.lines_behind(name)
        return self._tables_of(list(dict.fromkeys(behind)))

    def _tables_of(self, lines: list[str]) -> list[str]:
        read = []
        for name in lines:
            read += [each for each in self.on_line(name)._names_read() if each in self.sources]
        return list(dict.fromkeys(read))

    def _names_read(self) -> list[str]:
        """The tables and the lines that the line shown reads, its start first, with those read
        only in formulas."""
        read = [self.start]
        for shape in self.shapes:
            read += steps.others_of(shape.answers)
            read += self._formula_reads(shape)
        return list(dict.fromkeys(read))

    def _source_tables(self, lines: list[str]) -> list[WorkbookTable]:
        """The Tables of the workbook that hold pasted rows."""
        tables = [(name, self.table(name)) for name in self._tables_of(lines)]
        return [WorkbookTable(name, list(table.columns), table.rows) for name, table in tables]

    def _query_of(self, source: str, numbers: list[int], name: str, along: list[Rows | None]
                  ) -> WorkbookQuery:
        """The Power Query of the shapes `numbers`, a step each, which reads `source`: a Table's
        loaded rows and their formulas, or a query itself, before those formulas."""
        shapes = [self.shapes[number] for number in numbers]
        brought = [steps.others_of(shape.answers) for shape in shapes]
        others = list(dict.fromkeys(itertools.chain.from_iterable(brought)))
        lines, before = [], source
        if not self._reads_query_itself(numbers[0]):
            before = unused_name("Source", others)
            lines.append(f"    {before} = {_table_in_m(source)}")
        lines += [f"    {steps.m_name(other)} = {_table_in_m(other)}" for other in others]
        used = [before, *others]
        for number, shape in zip(numbers, shapes):
            written = steps.shape_written(shape.kind, shape.answers, before,
                                          along[self._input_place(number)])
            before = unused_name(STEP_NAMES[shape.kind], used)
            used.append(before)
            lines.append(f"    {before} = {written}")
        listed = ",\n".join(lines)
        return WorkbookQuery(name, f"let\n{listed}\nin\n    {before}")

    def _keep_what_was_opened(self, tables: list[WorkbookTable], is_part: bool) -> None:
        """Keep the opened workbook's Total Rows, its Keys, and the values typed over formulas,
        each on the very row it was typed on; refused where a change moved what they are of. Of
        some lines of the drawing alone, its `tables` keep theirs."""
        named = {table.name: table for table in tables}
        for opened in self.tables_to_keep:
            table = named.get(opened.name)
            if table is None and is_part:
                continue
            if opened.totals:
                if table is None or not opened.totals.keys() <= set(table.columns):
                    raise CannotDraw(f"Keep {opened.name} and its columns for the Total Row.")
                table.totals = opened.totals
            for column in opened.typed_over:
                if not self._is_typed_over_as_opened(table, opened, column):
                    raise CannotDraw(
                        f"To keep values typed over formulas in {opened.name}, keep the column "
                        f"{column} and undo all changes to the source rows of {opened.name}, "
                        "even in other columns.")
        if self.keys is None:
            return
        name, keys = self.keys
        rows = [row for row in keys.rows if not is_part or name_among(
            named, str(row[keys.columns[0]] or "")) is not None]
        for row in rows:
            _check_keys_row([row[column] for column in keys.columns[:2]], tables)
        tables.append(WorkbookTable(name, list(keys.columns), rows))

    def _every_shape(self) -> list[Shape]:
        """The shapes of every line."""
        shapes: list[Shape] = []
        for line in self.lines:
            shapes += line.shapes
        return shapes

    def _is_typed_over_as_opened(self, table: WorkbookTable | None, opened: KeptTable,
                                 column: str) -> bool:
        """Whether an opened Table still has its formula column `column`, and its very rows."""
        shapes = [shape for shape in self._every_shape()
                  if (shape.opened_on, shape.opened_as) == (opened.name, column)]
        if table is None or not shapes or shapes[0].answers["name"] not in table.formulas:
            return False
        return (len(table.rows) == len(opened.table.rows)
                and all(row.items() >= before.items()
                        for row, before in zip(table.rows, opened.table.rows)))

    # --- The Hive -----------------------------------------------------------------------------

    def finals(self) -> dict[str, dict[str, object]]:
        """Each table the saved line makes, by name, with the conversion's result; none while
        it can't be saved."""
        answer = None
        if not self.why_no_sql():
            answer = self.on_line(self.result).answered()
        return {} if answer is None else answer["finals"]

    def lines_left_out(self) -> list[str]:
        """The lines the saved one doesn't read, which its SQL leaves out."""
        behind = self.lines_behind(self.result)
        return [line.name for line in self.lines if line.name not in behind]

    def tables_in_excel_file(self) -> list[str]:
        """Each table the conversion makes of the whole workbook: a line's that no other line
        reads. The one saved may not be among them."""
        read: set[str] = set()
        for line in self.lines:
            read.update(self.lines_read(line.name))
        made: list[str] = []
        for line in self.lines:
            if line.name not in read:
                made += self.on_line(line.name).answered()["finals"]
        return list(dict.fromkeys(made))

    def why_not_converted(self) -> list[str]:
        """What the conversion says where the saved line, finished, has no SQL."""
        answer = self.on_line(self.result).answered()
        if answer["problem"]:
            return [answer["problem"]]
        return self._refused_by_step() or answer["refused"]

    def _refused_by_step(self) -> list[str]:
        """What the conversion can't put into the saved line's SQL, each after the step it is
        of. After a step that gives no SQL at all, nothing else can be told."""
        told: list[str] = []
        said = []
        for name in self.lines_behind(self.result):
            answer = self.on_line(name).answered()
            for number, after in enumerate(answer["shapes"] if answer is not None else []):
                found = [each for each in after["refused"] if each not in told]
                told += found
                step = self._shape_of(self.line(name), number)
                said += [f"{step}: {each}" for each in found]
                if not after["hive_text"]:
                    return said
        return said

    def tables_without_database(self) -> list[str]:
        """The tables the saved line's SQL names alone, as no database was given for them."""
        named = []
        for result in self.finals().values():
            named += result["without_database"]
        return list(dict.fromkeys(named))

    def ties(self) -> list[str]:
        """A sentence for each shape the saved line needs where rows tie and Hive may keep or
        number either."""
        tied = []
        for name in self.lines_behind(self.result):
            answer = self.on_line(name).answered()
            shapes = answer["shapes"] if answer is not None else []
            tied += [f"{self._shape_of(self.line(name), number)}: {after['tied']}"
                     for number, after in enumerate(shapes) if after["tied"]]
        return tied

    def hive_to_copy(self, is_limited: bool = False) -> str:
        """The Hive to copy, whole or with a LIMIT, or "" while there is none. What to put right
        first, quotes that are part of a value, and where rows tie, are comments on top. Several
        tables are a query each, with its table's name above it."""
        part = "limited" if is_limited else "copy"
        finals = self.finals()
        texts = [result[part] for result in finals.values()]
        if len(finals) > 1:
            texts = [f"-- {name}\n{result[part]}\n;" for name, result in finals.items()]
        if not any(texts):
            return ""
        comments = [f"-- {line}" for line in [*self.quotes_kept(), *self.ties()]]
        return "\n".join([*comments, "\n\n".join(texts)])

    def sql_to_save(self) -> str:
        """The text of the .hql saved, which onboarding.convert reads: one SELECT, under the
        lines that say what it is (`saved_words.py`), and, where it holds several lines of the
        drawing, one that names them, by which Read SQL opens them again; refused while there
        is none, while a step or a formula can't be written in it, or while a name typed is
        none SQL takes."""
        why, finals = self.why_no_sql(), self.finals()
        if why:
            raise CannotDraw(why)
        if len(finals) > 1:
            raise CannotDraw(f"This drawing makes {counted(len(finals), 'table')}, "
                             f"{in_words(list(finals))}, and a .hql file holds the SQL of one. "
                             "Press Save as Excel to keep them all.")
        if not finals:
            raise CannotDraw(" ".join(["There is no SQL yet: a step needs a change first.",
                                       *self.why_not_converted()]))
        [result] = finals.values()
        if result["refused"]:
            raise CannotDraw("\n".join([
                "The SQL can't be saved yet, as a step needs a change first.",
                *(self._refused_by_step() or result["refused"]),
                "Save as Excel keeps the drawing as it is, to go on with later."]))
        if result["to_put_right"]:
            raise CannotDraw(" ".join(result["to_put_right"]))
        held = [name for name in self.lines_behind(self.result)
                if name in [*result["queries"], self.result]]
        words = as_comments(words_of_sql(self, held))
        return f"{words}{result['copy']};\n"


def is_line_name(name: str) -> bool:
    """Whether a line can have this name, if nothing else has it. Excel gives no Table a name
    that starts with a digit."""
    return is_plain(name) and not name[0].isdigit() and name_among(SETTINGS_NAMES, name) is None


def _by_column(result: dict[str, object]) -> list[dict[str, object]]:
    """The rows the conversion gives of a shape, each a value by its column."""
    names = [name for name, _ in result["columns"]]
    return [dict(zip(names, row)) for row in result["rows"]]


def _filter_note(before: int, after: int) -> str:
    """What to say of a Filter that no row meets, or that every row does."""
    rows = counted(before, "row")
    if not after:
        return (f"{NO_ROW_MEETS}, so none is left of the {rows} before it. Check each value: "
                "capitals, spaces and quotes count.")
    if after == before:
        return (f"Every row here meets this filter: it takes none out of the {rows}. Add a row "
                "it should take out, to see that it does.")
    return ""


def _rows_that_hold(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    """The rows with a value in them: an Excel file keeps a blank one for a table with none."""
    return [row for row in rows if set(row.values()) - {None}]


def _values_of(row: dict[str, object], columns: list[str]) -> list[str]:
    """A row's values in these columns, as text, as a Join may match text with a number."""
    return [str(row.get(column)) for column in columns]


def _join_note(answers: dict[str, object], before: list[dict[str, object]],
               there: list[dict[str, object]], after: int) -> str:
    """What to say of a Join whose rows find no match, or find several."""
    other = answers["other"]
    keys = [_values_of(row, answers["other_keys"]) for row in there]
    matched = [row for row in before if _values_of(row, answers["keys"]) in keys]
    if there and not matched and not str(answers["kind"]).endswith("Anti"):
        return (f"No row before matches a row of {other}. Check the columns you match on: "
                "their values must be written alike.")
    if after > len(before) and answers["kind"] in ("Inner", "LeftOuter"):
        return (f"The {counted(len(before), 'row')} before became {after}, as some match more "
                f"than one row of {other}. A total after this step counts those more than "
                "once.")
    return ""


def dotted(database: str, table: str) -> str:
    return f"{database}.{table}" if database else table


# --- A shape's answers ------------------------------------------------------------------------


def new_condition(columns: list[str]) -> dict[str, str]:
    """A condition new to a Filter: its first column, and a value still to give."""
    first = columns[0] if columns else ""
    return {"column": first, "comparison": list(COMPARISONS)[0], "with": "value",
            "value": "", "other": ""}


def new_order() -> dict[str, str]:
    """A column to order by, still to choose, the largest first."""
    return {"column": "", "direction": "descending"}


def _columns_made(shape: Shape) -> list[str]:
    """The columns a shape adds to the rows before it, or names anew."""
    answers = shape.answers
    if shape.kind == "pick":
        return list(steps.renames_of_kept(answers).values())
    if shape.kind == "group":
        return [total["name"] for total in answers["totals"]]
    if shape.kind == "join":
        return answers["columns"]
    if shape.kind == "keep":
        return [answers["number"]["name"]] if answers["number"]["keeps"] else []
    if shape.kind == "as_written":
        return answers["columns"] or [name for name in [answers["name"]] if name]
    return [answers["name"]] if shape.kind in ("new_column", "compare") else []


def _columns_read(shape: Shape) -> list[str]:
    """The columns of the rows before it that a shape's answers name, each once; a New column's
    are in its formula."""
    answers = shape.answers
    read: list[str] = []
    if shape.kind == "pick":
        read += answers["columns"]
    elif shape.kind == "filter":
        for _, condition in steps.conditions_of(answers["conditions"]):
            read.append(condition["column"])
            if condition["with"] == "column" and not steps.is_blank_test(condition):
                read.append(condition["other"])
    elif shape.kind == "group":
        offered = steps.totals_offered()
        read += [*answers["keys"], *(total["column"] for total in answers["totals"]
                                     if offered[total["kind"]].reads_a_column)]
    elif shape.kind in ("join", "keep", "compare"):
        for slot in ("keys", "column", "order"):
            if slot in answers and steps.is_slot_asked(shape.kind, answers, slot):
                read += _columns_in_slot(shape, slot)
    return [column for column in dict.fromkeys(read) if column]


def _columns_in_slot(shape: Shape, slot: str) -> list[str]:
    if slot == "keys":
        return shape.answers["keys"]
    if slot == "column":
        return [shape.answers["column"]]
    return [each["column"] for each in steps.orders_of(shape.kind, shape.answers)]


def _pick_problems(answers: dict[str, object], before: list[str]) -> list[str]:
    renames = steps.renames_of_kept(answers)
    problems = [] if answers["columns"] else ["choose a column to keep"]
    problems += [f"a new name is letters, digits and _: {name}" for name in renames.values()
                 if not is_plain(name)]
    return problems + repeated_name_problems([renames.get(column, column)
                                              for column in answers["columns"]])


def _filter_problems(answers: dict[str, object], before: list[str]) -> list[str]:
    """What each condition of a Filter still needs, named by its place."""
    problems = []
    for place, condition in steps.conditions_of(answers["conditions"]):
        column = condition["column"]
        if not column:
            problems.append(f"condition {place}: choose its column")
        elif steps.is_blank_test(condition):
            continue
        elif condition["with"] == "column" and not condition["other"]:
            problems.append(f"condition {place}: choose the column to compare {column} with")
        elif condition["with"] == "value" and not condition["value"].strip():
            problems.append(f"condition {place}: give the value to compare {column} with")
    return problems


def _group_problems(answers: dict[str, object], before: list[str]) -> list[str]:
    """What a Group's totals still need: each a name no other column of its result has, and a
    column where it is a total of one."""
    totals, offered = answers["totals"], steps.totals_offered()
    names = [total["name"] for total in totals]
    problems = []
    if not all(is_plain(name) for name in names):
        problems.append(f"give each total {A_NAME}")
    problems += [f"choose a column for the total {total['name']}" for total in totals
                 if offered[total["kind"]].reads_a_column and not total["column"]]
    given = [name for name in names if name]
    return problems + repeated_name_problems([*answers["keys"], *given])


def _keep_problems(answers: dict[str, object], before: list[str]) -> list[str]:
    """What a Keep still needs: a column to order by, how many rows, and a name for the row
    number it keeps."""
    number = answers["number"]
    problems = _order_problems("keep", answers)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", answers["count"].strip()):
        problems.append("say how many rows to keep: a whole number, 1 or more")
    if not number["keeps"]:
        return problems
    if not is_plain(number["name"]):
        problems.append(f"give the row number {A_NAME}")
    return problems + repeated_name_problems([*before, number["name"]])


def _compare_problems(answers: dict[str, object], before: list[str]) -> list[str]:
    """What a Compare with its group still needs: a name, and the columns it adds up and orders
    by."""
    problems = [] if is_plain(answers["name"]) else [f"give it {A_NAME}"]
    if steps.is_slot_asked("compare", answers, "column") and not answers["column"]:
        problems.append("choose the column to add up")
    if steps.is_slot_asked("compare", answers, "order"):
        problems += _order_problems("compare", answers)
    return problems + repeated_name_problems([*before, answers["name"]])


def _order_problems(kind: str, answers: dict[str, object]) -> list[str]:
    if all(each["column"] for each in steps.orders_of(kind, answers)):
        return []
    return ["choose the column that puts the rows in order"]


# --- A formula's parts ------------------------------------------------------------------------


def _formula_parts(formula: str) -> list[object]:
    """Each part of a formula, as the conversion reads it; none of one it can't read, which it
    refuses with why."""
    try:
        return list(parts_of(read_formula(formula)))
    except Refused:
        return []


def _tables_named(formula: str) -> list[str]:
    """Each name a formula reads as a table's, such as jobs in jobs[team]."""
    named = []
    for part in _formula_parts(formula):
        if isinstance(part, (WholeColumn, WholeTable, TablePart, ThisRow)):
            named.append(part.table)
        elif isinstance(part, Name):
            named.append(part.name)
    return named


def _columns_in_formula(formula: str) -> list[str]:
    """The columns of the same row a formula reads, each once."""
    return list(dict.fromkeys(part.column for part in _formula_parts(formula)
                              if isinstance(part, ThisRow)))


# --- The order of shapes, and the queries of an opened workbook -------------------------------


def _check_order(shapes: list[Shape]) -> None:
    """Refuse shapes that can't stand in this order. An opened workbook may have New columns
    beside the line: they stand on the Table a query fills, and the next query reads the query
    itself. So the shapes on either side of them must be steps of a query."""
    for number, shape in enumerate(shapes):
        if not shape.is_beside:
            continue
        name = shape.answers["name"]
        if shape.is_query_step:
            raise CannotDraw(f"A {shape.answers['comparison']} can't be drawn below the other "
                             f"steps, where {name} is. Take it out, and add it on the line.")
        beside = [*shapes[:number][-1:], *shapes[number + 1:number + 2]]
        if number == 0 or not all(each.is_beside or each.is_query_step for each in beside):
            raise CannotDraw(
                f"That can't be done while the new column {name} is drawn below the others: "
                "only the rows of a step that isn't a New column can have one below, and the "
                f"step after them can't be a New column either. Take {name} out first. Or, to "
                "add a New column here, add a Pick and rename here first, then the New column "
                "after it.")


def _hand_over(names: dict[str, object], giver: Shape, taker: Shape) -> None:
    """Hand what `giver` says of its query over to `taker`."""
    for name, none in names.items():
        setattr(taker, name, getattr(giver, name))
        setattr(giver, name, none)


def _clear_query(shape: Shape) -> None:
    for name, none in (QUERY_START | QUERY_END).items():
        setattr(shape, name, none)


def _leave_query(out: Shape, before: list[Shape], after: list[Shape]) -> None:
    """Hand what `out` says of the query it leaves to the shape `before` or `after` it, a list
    of one or none, if that one is in the same query."""
    if out.query_name and not out.starts_query and before and before[0].is_query_step:
        _hand_over(QUERY_END, out, before[0])
    if out.starts_query and after and after[0].is_query_step and not after[0].starts_query:
        _hand_over(QUERY_START, out, after[0])


def _join_query(shape: Shape, after: list[Shape]) -> None:
    """Hand the start of the query that the shape `after` starts to `shape`, now before it."""
    if shape.is_query_step and after and after[0].is_query_step and after[0].starts_query:
        _hand_over(QUERY_START, after[0], shape)


# --- Tables of the workbook -------------------------------------------------------------------


def _pasted_values(table: PastedTable, columns: list[str]) -> Rows:
    """These columns of a pasted table, with the values pasted into each."""
    values = {}
    for column in columns:
        values[column] = [row.get(column) for row in table.rows]
    return Rows(list(columns), values)


def _add_formula(table: WorkbookTable, shape: Shape, columns: list[str]) -> None:
    formula = steps.formula_written(shape.kind, shape.answers, table.name)
    table.formulas[shape.answers["name"]] = FormulaColumn(formula, shape.typed_over)
    table.columns = list(columns)


def _rows_saved(answer: dict[str, object] | None, number: int, columns: list[str]
                ) -> list[dict[str, str | int | float | bool | None]]:
    """The rows the Table after shape `number` is saved with: those the conversion worked out,
    or one row of ? while it hasn't. The Hive never reads them."""
    shapes = answer["shapes"] if answer is not None else []
    result = shapes[number] if number < len(shapes) else {"columns": [], "unknown_columns": []}
    if len(result["unknown_columns"]) == len(result["columns"]):
        return [dict.fromkeys(columns, builder_answers.UNKNOWN)]
    return [dict(zip(columns, row)) for row in result["rows"]]


def _query_of_a_whole_table(name: str, table: str) -> WorkbookQuery:
    """The query `name`, which gives the Table `table` as it is."""
    return WorkbookQuery(name, f"let\n    Source = {_table_in_m(table)}\nin\n    Source")


def _table_in_m(name: str) -> str:
    """M that reads the workbook's Table `name`."""
    return f"Excel.CurrentWorkbook(){{[Name={steps.m_text(name)}]}}[Content]"


def _check_keys_row(row: list[object], tables: list[WorkbookTable]) -> None:
    """Refuse a save that leaves out a Table, or a column of it, that a Keys row names."""
    name, listed = str(row[0] or ""), str(row[1]).split(",")
    if not name:
        return
    columns = []
    for table in tables:
        if table.name.lower() == name.lower():
            columns = table.columns
    if any(name_among(columns, column.strip()) is None for column in listed):
        raise CannotDraw(f"To save, keep {name} and its columns listed in Keys "
                         f"({', '.join(listed)}).")


# --- A workbook opened ------------------------------------------------------------------------


def _opened_shape(shape: dict[str, object]) -> Shape:
    """A shape as `builder_answers.py` gives it. A query's first shape says where the query
    starts, and its last holds the query's name."""
    if shape["kind"] == "filter":
        for _, condition in steps.conditions_of(shape["answers"]["conditions"]):
            text = condition.get("opened_text", "")
            if text != text.strip():
                # Quotes keep the spaces at a text's edge, which a value typed loses.
                del condition["opened_text"]
                condition["value"] = typed_text(text)
    opened = Shape(shape["kind"], shape["answers"], starts_query=shape["is_first"],
                   reads_query=shape["reads_query"], fills_no_table=shape["loads_no_table"],
                   query_name=shape["query"] if shape["is_last"] else "")
    if not shape["query"]:
        opened.typed_over = {row: whole_if_whole(value) for row, value in shape["typed_over"]}
        opened.opened_on, opened.opened_as = shape["table"], shape["answers"]["name"]
    return opened


def _opened_line(line: dict[str, object]) -> Line:
    """A line as `builder_answers.py` gives it. A query that reads the one before it, not the
    Table that one fills, leaves the New columns on that Table beside the line."""
    shapes = [_opened_shape(shape) for shape in line["shapes"]]
    for number, shape in enumerate(shapes):
        at = number - 1
        while shape.reads_query and at >= 0 and not shapes[at].is_query_step:
            shapes[at].is_beside = True
            at -= 1
    return Line(line["name"], line["start"], shapes)


def _opened_table(table: dict[str, object]) -> PastedTable:
    """A Table of the workbook, as `builder_answers.py` gives it, its whole numbers whole."""
    rows = []
    for values in table["rows"]:
        rows.append(dict(zip(table["columns"], [whole_if_whole(value) for value in values])))
    return PastedTable(table["columns"], rows)
