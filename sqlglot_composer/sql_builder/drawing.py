"""A drawing of SQL Builder's: the tables pasted, the shapes drawn from them, what may follow
what, and what each shape still needs (toolbox-9-build tickets 54 to 56, 58, 64 and 67;
ADR 0019).

`Drawing` knows no controls: `controls.py` draws them from it and calls it. It works out neither
the Hive nor the rows: `workbook()` is the Formula workbook of the shapes, and `result()` what
the conversion answers of it, by `workbooks/builder_answers.py`'s one call.

Shapes stand in a line. A New column is a formula on the Table the shapes before it give, and a
run of other shapes makes one Power Query, which ends at the next formula. A workbook you open
may have New columns that stand beside the line: they are on the Table a query fills, and the
next query reads the query itself, without them.
"""

from __future__ import annotations

import copy
import functools
import json
import re
from dataclasses import dataclass, field

from ..core.hive_types import NUMBER_RANKS, hive_type_name
from ..core.shared import counted, in_words, singular_or_plural
from ..workbooks import builder_answers
from ..workbooks.formula_reader import (
    Name,
    Refused,
    TablePart,
    ThisRow,
    WholeColumn,
    WholeTable,
    parts_of,
    read_formula,
)
from ..workbooks.formulas import COMPARISONS
from ..workbooks.power_query import JOIN_KINDS
from . import steps
from .pasted import (
    PastedTable,
    Rows,
    header_problems,
    is_plain,
    name_among,
    pasted_table,
    pasted_text,
    repeated_name_problems,
    unused_name,
    whole_if_whole,
)
from .workbook_file import FormulaColumn, WorkbookQuery, WorkbookTable, workbook_file

# What an opened workbook says of its queries: which shape starts one, what that one reads, and
# at its last shape its name and whether it fills no Table. These stay where they are in the
# line when its shapes move, so each query keeps its name.
QUERY_START = {"starts_query": False, "reads_query": ""}
QUERY_END = {"query_name": "", "fills_no_table": False}
# What a change to a drawing may change, which Undo brings back.
WORK = ("sources", "opened", "start", "shapes", "database", "names", "final", "keys",
        "tables_to_keep", "files", "left_without_rows")
# The name of each kind of shape's M step in its Power Query, numbered when it repeats.
STEP_NAMES = {"pick": "Picked", "filter": "Filtered", "group": "Grouped", "join": "Joined",
              "stack": "Stacked", "keep": "Kept", "compare": "Numbered"}
A_NAME = "a name of letters, digits and _"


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


@dataclass(frozen=True)
class SampleFile:
    """The CSV a table's rows came from: its path, the database its name gives, "" for none,
    the table it is of, and whether the file has more rows than were read."""

    path: str
    database: str
    table: str
    is_cut: bool = False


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
    """What is pasted and drawn: `sources`, each table's pasted text by its name; `start`, the
    table the shapes start from; `shapes`; `database`, where every table is unless `names` gives
    its real {"database", "table"}; `files`, the CSV of each table loaded from one, by the
    table's name; and `final`, the name of the table the shapes give."""

    def __init__(self) -> None:
        self.sources: dict[str, str] = {}
        # Each table of a workbook opened, as it was, whose unchanged cells keep their values.
        self.opened: dict[str, PastedTable] = {}
        self.start = ""
        self.shapes: list[Shape] = []
        self.database = ""
        self.names: dict[str, dict[str, str]] = {}
        self.files: dict[str, SampleFile] = {}
        self.left_without_rows = ""  # the only table, once its file was unticked
        self.final = "result"
        self.keys: tuple[str, PastedTable] | None = None  # an opened workbook's Keys
        self.tables_to_keep: list[KeptTable] = []
        # Each table as last read, with the rows and the opened table it was read from.
        self._read: dict[str, tuple[str, PastedTable | None, PastedTable]] = {}
        self.forget_changes()

    # --- Undo and Redo ------------------------------------------------------------------------

    def _work(self) -> dict[str, object]:
        """The work as it stands, which no later change to it changes. A table opened is never
        changed, so it isn't copied."""
        work = {name: copy.copy(getattr(self, name)) for name in WORK}
        return work | {"shapes": copy.deepcopy(self.shapes), "names": copy.deepcopy(self.names)}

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
        if work == self._now:
            return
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
        opened = self.opened[name].columns if name in self.opened else []
        return header_problems(self.table(name).columns, opened)

    def add_table(self, name: str, rows: str) -> None:
        """Paste another table's rows."""
        self._check_table_name(name)
        self.sources[name] = rows
        self.start = self.start or name
        self.remember()

    def load_file(self, file: SampleFile, rows: str) -> str:
        """Take a CSV's rows as if they were pasted, and give its table's name here. They fill
        a table of that name that has none; else they are a new table, and the samples, with
        nothing drawn on them, make way for the first."""
        database = file.database or self.database
        for name, loaded in self.files.items():
            if self._is_table(name, database, file.table):
                raise CannotDraw(f"{loaded.path} and {file.path} are both rows of the table "
                                 f"{file.table}, and it takes one file. Untick {loaded.path} "
                                 "first to load the other.")
        without_rows = [name for name in self.sources if not self.table(name).rows
                        and self._is_table(name, database, file.table)]
        if without_rows:
            name = without_rows[0]
        else:
            self._make_way()
            name = unused_name(file.table, self.sources)
        real = dict(self.names.get(name, {}))
        if file.database:
            real["database"] = file.database
        if name != file.table:
            real["table"] = file.table
        self.names[name], self.files[name], self.sources[name] = real, file, rows
        self.start = self.start or name
        self.remember()
        return name

    def _is_table(self, name: str, database: str, table: str) -> bool:
        """Whether the table here called `name` is `table` of `database`, in any case."""
        return self._real_name(name).lower() == _dotted(database, table).lower()

    def _real_name(self, name: str) -> str:
        """A table's own name, such as ops.job_runs, or job_runs while its database isn't
        known."""
        real = self.names.get(name, {})
        return _dotted(real.get("database") or self.database, real.get("table") or name)

    def _make_way(self) -> None:
        """Take off what the first file loaded takes the place of, unless a shape is drawn: the
        samples SQL Builder starts with, but for rows that were changed, and the table left
        without rows when its file was unticked."""
        if self.shapes:
            return
        going = [name for name, rows in steps.SAMPLES if self.sources.get(name) == rows]
        left = self.left_without_rows
        if left in self.sources and not self.table(left).rows:
            going.append(left)
        for name in going:
            if name not in self.files:
                del self.sources[name]
                self.names.pop(name, None)
        if self.start not in self.sources:
            self.start = list(self.sources)[0] if self.sources else ""

    def take_new_rows(self, new_rows: dict[str, tuple[SampleFile, str]]) -> None:
        """Take the rows now in the CSVs of these tables, by each table's name."""
        for name, (file, rows) in new_rows.items():
            self.files[name], self.sources[name] = file, rows
        self.remember()

    def file_notes(self) -> list[str]:
        """What the files loaded still need: a database their names don't give, and one file
        alone for each table."""
        lines = []
        without_database = [name for name in self.files if "." not in self._real_name(name)]
        if without_database:
            are = singular_or_plural(len(without_database), "is", "are")
            lines.append(f"Type the database {in_words(without_database)} {are} in, at “The "
                         "database they are in”: a file's name can say it too, as "
                         "ops.job_runs.csv does.")
        for name, file in self.files.items():
            columns = self.table(name).columns
            if len(columns) == 1:
                lines.append(f"{file.path} gives one column, {columns[0]}. If it holds more, "
                             "put commas, semicolons or tabs between them: in Excel, save it "
                             "as CSV UTF-8 (Comma delimited).")
        by_table: dict[str, list[str]] = {}
        for name, file in self.files.items():
            by_table.setdefault(self._real_name(name).lower(), []).append(file.path)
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
                f"{self._real_name(name)}.csv in inputs/, beside this notebook, and tick it at "
                "Tables, or paste them there.")

    def change_rows(self, name: str, rows: str) -> None:
        self.sources[name] = rows
        self.remember(f"the rows of {name}")

    def _check_table_name(self, name: str, renamed: str = "") -> None:
        others = [each for each in self.sources if each != renamed]
        if not is_plain(name) or name_among(others, name) is not None:
            raise CannotDraw("A table's name must be letters, digits and _, and not another "
                             "table's name.")

    def rename_table(self, name: str, renamed: str) -> None:
        """Rename a pasted table, and in each shape that joins or stacks it."""
        self._check_table_name(renamed, name)
        if name in self.files and not self.names.get(name, {}).get("table"):
            # The file still says which table its rows are of.
            self.names[name] = {**self.names.get(name, {}), "table": name}
        for by_table in ("sources", "opened", "names", "files"):
            setattr(self, by_table, {renamed if each == name else each: value
                                     for each, value in getattr(self, by_table).items()})
        self.start = renamed if self.start == name else self.start
        if self.left_without_rows == name:
            self.left_without_rows = renamed
        for shape in self.shapes:
            if shape.answers.get("other") == name:
                shape.answers["other"] = renamed
        self.remember()

    def set_real_name(self, name: str, part: str, typed: str) -> None:
        """Say where a pasted table's real one is: `part` is "database" or "table"."""
        self.names[name] = {**self.names.get(name, {}), part: typed}
        self.remember(f"{part} of {name}")

    def start_from(self, name: str) -> None:
        self.start = name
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
        for number, shape in enumerate(self.shapes):
            formula = str(shape.answers.get("formula", ""))
            if shape.answers.get("other") == name or name in self._tables_read(formula):
                raise CannotDraw(f"{self.shape_in_words(number)}, uses {name}. Take that shape "
                                 "out, or have it use another table, first.")
        if self.shapes and self.start == name:
            raise CannotDraw(f"{self.shape_in_words(0)}, starts from {name}. Choose another "
                             "table at Start from, or take your shapes out, first.")
        for by_table in (self.sources, self.opened, self.names, self.files):
            by_table.pop(name, None)
        if self.start == name:
            self.start = list(self.sources)[0]
        self.remember()

    def _tables_read(self, formula: str) -> list[str]:
        """The pasted tables a formula reads, such as jobs in jobs[team]: the workbook holds
        each one's rows."""
        named = []
        for part in _formula_parts(formula):
            if isinstance(part, (WholeColumn, WholeTable, TablePart, ThisRow)):
                named.append(part.table)
            elif isinstance(part, Name):
                named.append(part.name)
        return [name for name in self.sources if name_among(named, name) is not None]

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
        if shape.is_query_step and name_among(self.sources, self.final) is not None:
            # A workbook of formulas alone was opened: a step makes its result a table of its
            # own.
            self.final = unused_name("result", self.sources)
        self.shapes = shapes
        self.remember()

    def answer(self, number: int, answers: dict[str, object], typed_in: str = "") -> None:
        """Change these answers of shape `number`. `typed_in` names the field typed in."""
        shape = self.shapes[number]
        if "comparison" in answers:
            self._compare_by(number, str(answers["comparison"]), "name" in answers)
        shape.answers.update(answers)
        self.remember(f"{typed_in} of {number}" if typed_in else "")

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
        answer = self.result()
        typed = []
        if answer is not None and place:
            typed = answer["shapes"][place - 1]["columns"] if answer["shapes"] else []
        elif answer is not None:
            typed = answer["tables"].get(self.start, [])
        types = dict(typed)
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
        """The shape whose rows shape `number` reads, or None for the table at the start."""
        place = self._input_place(number)
        return place - 1 if place else None

    def _columns_along(self) -> list[Rows | None]:
        """The columns at each place: None at the start where its table's names need a change,
        and after an unfinished shape."""
        along: list[Rows | None] = [None]
        if self.start and not self.table_problems(self.start):
            table = self.table(self.start)
            along = [_pasted_values(table, table.columns)]
        for number, shape in enumerate(self.shapes):
            before = along[self._input_place(number)]
            after = None
            if before is not None and not self._shape_problems(number, along):
                after = self._rows_after(shape, before)
            along.append(after)
        return along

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
            brought = _pasted_values(self.table(shape.answers["other"]),
                                     shape.answers["columns"])
            values |= brought.values
        return Rows(columns, values)

    def columns_before(self, number: int) -> list[str]:
        """The columns shape `number` can choose from: those before it, though a shape there may
        be unfinished still."""
        return self._columns_at(self._input_place(number))

    def _columns_at(self, place: int) -> list[str]:
        """The columns at a place, as far as the shapes before it say."""
        if place == 0:
            return self.table(self.start).columns
        shape = self.shapes[place - 1]
        columns = builder_answers.columns_after(
            shape.kind, shape.answers, self._columns_at(self._input_place(place - 1)))
        return [column for column in dict.fromkeys(columns) if column]

    # --- What each shape still needs ----------------------------------------------------------

    def problems(self, number: int) -> list[str]:
        """What shape `number` still needs, in words; none when it is finished."""
        along = self._columns_along()
        if along[self._input_place(number)] is not None:
            return self._shape_problems(number, along)
        place = self._input_place(number)
        while place > 0 and along[self._input_place(place - 1)] is None:
            place = self._input_place(place - 1)
        first = self.shape_in_words(place - 1) if place else f"the column names of {self.start}"
        return [f"a fix to {first}, first"]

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
        for column in _columns_in_formula(formula):
            if (name_among(columns, column) is None
                    and self._maker_on_the_same_rows(column, number) is None
                    and self._who_had_column(column, number, along)):
                problems.append(self._gone_column(column, number, along))
        return problems

    def _name_problems_of(self, tables: list[str]) -> list[str]:
        """A line for each of these pasted tables whose names need a change first."""
        return [f"change the column names of {name}: the line under the box you paste its rows "
                "into says which" for name in tables if self.table_problems(name)]

    def _other_table_problems(self, number: int, along: list[Rows | None]) -> list[str]:
        """What a Join or a Stack still needs of the table it brings in."""
        shape = self.shapes[number]
        name = str(shape.answers["other"])
        if name not in self.sources:
            return [f"choose the table to {shape.kind}, as none is chosen yet"]
        problems = self._name_problems_of([name])
        before, other = along[self._input_place(number)].columns, self.table(name).columns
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
            "No shape makes it now. Use another column, or press Undo if you have just taken "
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
            had = f"{self.shape_in_words(place - 1)}," if place else f"The table {self.start}"
            new_name = None
            if self.shapes[dropped].kind == "pick":
                new_name = steps.renames_of_kept(self.shapes[dropped].answers).get(column)
            does = f"calls it {new_name}" if new_name else "leaves it out"
            return (f"{had} had it last, and {self.shape_in_words(dropped)}, {does}. Change "
                    "that shape, press Move up until this one comes before it, or use another "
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
        return f"Shape {number + 1}, {steps.STEP_OF[self.shapes[number].kind].label}"

    def notes(self, number: int) -> list[str]:
        """What is worth knowing of a shape that isn't wrong: whose rows it reads, the values
        typed over its formula, the quotes typed around a value, and the columns of its formula
        made after it."""
        shape = self.shapes[number]
        lines = []
        read = self.reads_shape(number)
        if self._input_place(number) < number:
            whose = self.start if read is None else self.shape_in_words(read)
            lines.append(f"This shape reads the rows of {whose}, without the New columns drawn "
                         "below it.")
        if shape.typed_over:
            rows = ", ".join(str(row + 1) for row in shape.typed_over)
            lines.append(f"Values typed over this formula stay in data rows {rows}.")
        if shape.kind == "filter":
            lines += [steps.quotes_note(place, condition) for place, condition
                      in steps.conditions_of(shape.answers["conditions"])]
        if shape.kind == "new_column":
            lines += self._notes_of_later_columns(number)
        return [line for line in lines if line]

    def _notes_of_later_columns(self, number: int) -> list[str]:
        before = self.columns_before(number)
        lines = []
        for column in _columns_in_formula(str(self.shapes[number].answers["formula"])):
            maker = self._maker_on_the_same_rows(column, number + 1)
            if name_among(before, column) is None and maker is not None:
                lines.append(f"{self.shape_in_words(maker)}, makes {column} on the same rows, "
                             "so the SQL has it. To see it in the rows here too, press Move "
                             "down until this shape comes after that one.")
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
        """Why the drawing can't be saved yet, or "" when it can. The Hive shows only where it
        can."""
        if not self.shapes:
            return "Add a shape first: there is nothing to save yet."
        along = self._columns_along()
        if along[0] is None:
            return (f"The table {self.start} still needs a change to its column names: the "
                    "line under the box you paste its rows into says which.")
        for number in range(len(self.shapes)):
            if along[number + 1] is None:
                problem = self._shape_problems(number, along)[0].removesuffix(".")
                return (f"{self.shape_in_words(number)}, is unfinished. Choose it at Shape to "
                        f"finish it. Still needs: {problem}.")
        is_named_as_opened = (name_among([self.start], self.final) is not None
                              and self.start in self.opened
                              and not any(shape.is_query_step for shape in self.shapes))
        is_pasted = name_among(self.sources, self.final) is not None
        if not is_plain(self.final) or (is_pasted and not is_named_as_opened):
            return ("The name of the table you save must be letters, digits and _, and not "
                    "the name of a table at Tables.")
        try:
            self._pieces(self.final)
        except CannotDraw as why:
            return str(why)
        return ""

    def workbook(self) -> bytes:
        """The Formula workbook of the drawing, as a file; refused while `why_not_saved` says
        why. Each Table a query loads holds the rows the conversion worked out."""
        why = self.why_not_saved()
        if why:
            raise CannotDraw(why)
        return workbook_file(*self._pieces(self.final, self.result()))

    def result(self) -> dict[str, object] | None:
        """What the conversion answers of the drawing, as `builder_answers.answer` gives it;
        while the drawing can't be saved, of its finished shapes alone, those before the first
        unfinished one; None where none is finished."""
        workbook = self._workbook_of_the_finished_shapes()
        if workbook is None:
            return None
        asked = json.dumps({"database": self.database, "names": self.names})
        return json.loads(_answered(workbook, asked))

    def _workbook_of_the_finished_shapes(self) -> bytes | None:
        """The workbook to ask the conversion about, its queries' Tables with no rows worked
        out: the Hive reads none of them. A Total Row and values typed over formulas are left
        out where the drawing can't be saved, as they may be what stops it."""
        if not self.why_not_saved():
            return workbook_file(*self._pieces(self.final))
        along = self._columns_along()
        finished = 0
        while finished < len(self.shapes) and along[finished + 1] is not None:
            finished += 1
        if along[0] is None or not finished:
            return None
        part = copy.copy(self)
        part.shapes, part.tables_to_keep, part.keys = self.shapes[:finished], [], None
        return workbook_file(*part._pieces(unused_name("result", self.sources)))

    def open_workbook(self, workbook: bytes) -> str:
        """Draw a Formula workbook's steps in place of what is drawn, and give what to tell the
        person who opens it. One that can't be drawn leaves everything as it was."""
        answer = json.loads(_answered(workbook, json.dumps({"open": True})))
        if answer["problem"]:
            raise CannotDraw(answer["problem"])
        before = self._work()
        self._draw_opened(answer["drawing"])
        along = self._columns_along()
        unfinished = [number for number, after in enumerate(along[1:]) if after is None]
        why = self.why_not_saved()
        if unfinished or why:
            if unfinished:
                label = steps.STEP_OF[self.shapes[unfinished[0]].kind].label
                why = (f"{label} needs a change. "
                       + ". ".join(self.problems(unfinished[0])))
            now, typed_in = self._now, self._typed_in
            self._put_back(before)
            self._now, self._typed_in = now, typed_in
            raise CannotDraw(why)
        self.remember()
        return str(answer["drawing"]["notice"])

    def _draw_opened(self, drawing: dict[str, object]) -> None:
        """Take a workbook's drawing, as `builder_answers.answer` gives it, as this one."""
        self.shapes = [_opened_shape(shape) for shape in drawing["shapes"]]
        # A query that reads the one before it, not the Table that one fills, leaves the New
        # columns on that Table beside the line.
        for number, shape in enumerate(self.shapes):
            at = number - 1
            while shape.reads_query and at >= 0 and not self.shapes[at].is_query_step:
                self.shapes[at].is_beside = True
                at -= 1
        self.opened = {table["name"]: _opened_table(table) for table in drawing["sources"]}
        self.sources = {name: pasted_text(table) for name, table in self.opened.items()}
        self.start, self.names, self.files = drawing["start"], {}, {}
        self.final = drawing["final_name"]
        self.keys = None
        if drawing["keys"] is not None:
            self.keys = (drawing["keys"]["name"], _opened_table(drawing["keys"]))
        self.tables_to_keep = []
        for table in drawing["tables_to_keep"]:
            typed_over = [shape.opened_as for shape in self.shapes
                          if shape.typed_over and shape.opened_on == table["name"]]
            self.tables_to_keep.append(KeptTable(table["name"], _opened_table(table),
                                                 table["totals"], typed_over))

    # --- What the drawing writes into the workbook --------------------------------------------

    def _pieces(self, final: str, answer: dict[str, object] | None = None
                ) -> tuple[list[WorkbookTable], list[WorkbookQuery]]:
        """The Tables and the Power Queries of the finished shapes, which give the table
        `final`. A New column goes on the Table before it. A run of other shapes makes one Power
        Query, ending at the next formula or at the start of another query of the workbook
        opened. `answer` gives the rows of each Table a query loads."""
        along = self._columns_along()
        tables = self._source_tables()
        queries: list[WorkbookQuery] = []
        taken = {*self.sources, final, *([self.keys[0]] if self.keys is not None else [])}
        steps_drawn = [at for at, shape in enumerate(self.shapes) if shape.is_query_step]
        current, pending = tables[0], []
        for number, shape in enumerate(self.shapes):
            columns = along[number + 1].columns
            if not shape.is_query_step:
                _add_formula(current, shape, columns)
                continue
            pending.append(number)
            if self._query_goes_on(number):
                continue
            name = final
            if number != steps_drawn[-1]:
                opened = [self.shapes[at].query_name for at in pending
                          if self.shapes[at].query_name]
                name = unused_name([f"{final}_{len(queries) + 1}", *opened][-1], taken)
            taken.add(name)
            queries.append(self._query_of(current.name, pending, name, along))
            current = WorkbookTable(name, list(columns), _rows_saved(answer, number, columns))
            if (not shape.fills_no_table or number + 1 == len(self.shapes)
                    or not self._reads_query_itself(number + 1)):
                tables.append(current)
            pending = []
        if not steps_drawn and name_among([self.start], final) is None:
            # New columns alone stand on the pasted Table: a query that loads it gives the
            # result the name you save it under.
            queries.append(WorkbookQuery(
                final, f"let\n    Source = {_table_in_m(current.name)}\nin\n    Source"))
            tables.append(WorkbookTable(final, list(current.columns), _rows_saved(
                answer, len(self.shapes) - 1, current.columns)))
        self._keep_what_was_opened(tables)
        return tables, queries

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
        """The pasted tables the drawing needs, the start first, with those read only in
        formulas."""
        read = [self.start]
        for shape in self.shapes:
            if "other" in shape.answers:
                read.append(str(shape.answers["other"]))
            read += self._tables_read(str(shape.answers.get("formula", "")))
        return list(dict.fromkeys(read))

    def _source_tables(self) -> list[WorkbookTable]:
        """The Tables of the workbook that hold pasted rows."""
        tables = [(name, self.table(name)) for name in self.tables_read()]
        return [WorkbookTable(name, list(table.columns), table.rows) for name, table in tables]

    def _query_of(self, source: str, numbers: list[int], name: str, along: list[Rows | None]
                  ) -> WorkbookQuery:
        """The Power Query of the shapes `numbers`, a step each, which reads `source`: a Table's
        loaded rows and their formulas, or a query itself, before those formulas."""
        shapes = [self.shapes[number] for number in numbers]
        others = list(dict.fromkeys(str(shape.answers["other"]) for shape in shapes
                                    if "other" in shape.answers))
        lines, before = [], source
        if not self._reads_query_itself(numbers[0]):
            before = unused_name("Source", others)
            lines.append(f"    {before} = {_table_in_m(source)}")
        lines += [f"    {other} = {_table_in_m(other)}" for other in others]
        used = [before, *others]
        for number, shape in zip(numbers, shapes):
            written = steps.shape_written(shape.kind, shape.answers, before,
                                          along[self._input_place(number)])
            before = unused_name(STEP_NAMES[shape.kind], used)
            used.append(before)
            lines.append(f"    {before} = {written}")
        listed = ",\n".join(lines)
        return WorkbookQuery(name, f"let\n{listed}\nin\n    {before}")

    def _keep_what_was_opened(self, tables: list[WorkbookTable]) -> None:
        """Keep the opened workbook's Total Rows, its Keys, and the values typed over formulas,
        each on the very row it was typed on; refused where a change moved what they are of."""
        named = {table.name: table for table in tables}
        for opened in self.tables_to_keep:
            table = named.get(opened.name)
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
        for row in keys.rows:
            _check_keys_row([row[column] for column in keys.columns[:2]], tables)
        tables.append(WorkbookTable(name, list(keys.columns), keys.rows))

    def _is_typed_over_as_opened(self, table: WorkbookTable | None, opened: KeptTable,
                                 column: str) -> bool:
        """Whether an opened Table still has its formula column `column`, and its very rows."""
        shapes = [shape for shape in self.shapes
                  if (shape.opened_on, shape.opened_as) == (opened.name, column)]
        if table is None or not shapes or shapes[0].answers["name"] not in table.formulas:
            return False
        return (len(table.rows) == len(opened.table.rows)
                and all(row.items() >= before.items()
                        for row, before in zip(table.rows, opened.table.rows)))

    # --- The Hive -----------------------------------------------------------------------------

    def finals(self) -> dict[str, dict[str, object]]:
        """Each table the drawing makes, by name, with the conversion's result; none while the
        drawing can't be saved."""
        answer = None if self.why_not_saved() else self.result()
        return {} if answer is None else answer["finals"]

    def ties(self) -> list[str]:
        """A line for each shape where rows tie and Hive may keep or number either."""
        answer = self.result()
        if answer is None:
            return []
        return [f"{self.shape_in_words(number)}: {after['tied']}"
                for number, after in enumerate(answer["shapes"]) if after["tied"]]

    def hive_to_copy(self, is_limited: bool = False) -> str:
        """The Hive to copy, whole or with a LIMIT, or "" while there is none. What to put right
        first, and where rows tie, are comments on top. Several tables are a query each, with
        its table's name above it."""
        part = "limited" if is_limited else "copy"
        finals = self.finals()
        texts = [result[part] for result in finals.values()]
        if len(finals) > 1:
            texts = [f"-- {name}\n{result[part]}\n;" for name, result in finals.items()]
        if not any(texts):
            return ""
        return "\n".join([*(f"-- {line}" for line in self.ties()), "\n\n".join(texts)])

    def sql_to_save(self) -> str:
        """The text of the .hql saved, which onboarding.convert reads: one SELECT, under a line
        that says what made it; refused while there is none, or a name in it is still to be
        given."""
        why, finals = self.why_not_saved(), self.finals()
        if why:
            raise CannotDraw(why)
        if len(finals) > 1:
            raise CannotDraw(f"This drawing makes {counted(len(finals), 'table')}, "
                             f"{in_words(list(finals))}, and a .hql file holds the SQL of one. "
                             "Press Save as Excel to keep them all.")
        if not finals:
            raise CannotDraw(" ".join(["There is no SQL yet: a shape needs a change first.",
                                       *self.result()["refused"]]))
        [result] = finals.values()
        if result["to_put_right"]:
            raise CannotDraw(" ".join(result["to_put_right"]))
        return f"-- Made by SQL Builder.\n{self.hive_to_copy()};\n"


def _dotted(database: str, table: str) -> str:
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
                             f"shapes, where {name} is. Take it out, and add it on the line.")
        beside = [*shapes[:number][-1:], *shapes[number + 1:number + 2]]
        if number == 0 or not all(each.is_beside or each.is_query_step for each in beside):
            raise CannotDraw(
                f"That can't be done while the new column {name} is drawn below the others: "
                "only the rows of a shape that isn't a New column can have one below, and the "
                f"shape after them can't be a New column either. Take {name} out first. Or, to "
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
    opened = Shape(shape["kind"], shape["answers"], starts_query=shape["is_first"],
                   reads_query=shape["reads_query"], fills_no_table=shape["loads_no_table"],
                   query_name=shape["query"] if shape["is_last"] else "")
    if not shape["query"]:
        opened.typed_over = {row: whole_if_whole(value) for row, value in shape["typed_over"]}
        opened.opened_on, opened.opened_as = shape["table"], shape["answers"]["name"]
    return opened


def _opened_table(table: dict[str, object]) -> PastedTable:
    """A Table of the workbook, as `builder_answers.py` gives it, its whole numbers whole."""
    rows = []
    for values in table["rows"]:
        rows.append(dict(zip(table["columns"], [whole_if_whole(value) for value in values])))
    return PastedTable(table["columns"], rows)
