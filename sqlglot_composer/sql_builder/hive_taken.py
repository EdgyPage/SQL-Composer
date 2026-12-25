"""SQL read as shapes, taken into a drawing, and a workbook's results as SQL (toolbox-9-build
tickets 59 and 69). `hive_panel.py` shows both.

A table of the drawing keeps its rows where the SQL reads it; any other has its column names
alone, those the SQL names, and says which CSV would fill it.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field

from .core.shared import counted, in_words
from .workbooks import builder_answers
from .workbooks.power_query import ROWS_BEFORE
from . import steps
from .drawing import WHAT_ROWS_BEFORE_IS, WORK, CannotDraw, Drawing, dotted
from .hive_reader import ANY_COLUMN, ReadDrawing, read_drawing
from .pasted import PastedTable, unused_name


def tables_known(drawing: Drawing) -> dict[str, PastedTable]:
    """Each table of a drawing whose columns are its own, by its real name, such as ops.jobs:
    the samples SQL Builder starts with are no one's."""
    samples = dict(steps.SAMPLES)
    known = {}
    for name, rows in drawing.sources.items():
        if (name in drawing.files or samples.get(name) != rows) and (
                not drawing.table_problems(name)):
            known[drawing.real_name(name)] = drawing.table(name)
    return known


def _real_name_read(read: ReadDrawing, name: str) -> str:
    return dotted(read.names[name]["database"], read.names[name]["table"])


def drawing_of(read: ReadDrawing, drawing: Drawing) -> Drawing:
    """The drawing as it would be with the lines read in place of its own: a new one."""
    taken = Drawing()
    databases = {real["database"] for real in read.names.values()}
    only_one = databases.pop() if len(databases) == 1 else ""
    taken.database = only_one or drawing.database
    whole_names = {drawing.real_name(name).lower(): name for name in drawing.sources}
    known = tables_known(drawing)
    for name, columns in read.tables.items():
        whole = _real_name_read(read, name)
        old_name = whole_names.get(whole.lower()) or whole_names.get(
            whole.rpartition(".")[2].lower())
        if old_name is not None and drawing.real_name(old_name) in known:
            _keep_table(drawing, old_name, taken, name)
        else:
            taken.sources[name] = ",".join(columns or [ANY_COLUMN])
        real = read.names[name]
        taken.names[name] = {}
        if real["database"] not in ("", taken.database):
            taken.names[name]["database"] = real["database"]
        if real["table"] != name:
            taken.names[name]["table"] = real["table"]
    taken.lines, taken.result = copy.deepcopy(read.lines), read.result
    taken.shown = read.result
    names_taken = {taken.real_name(name).lower() for name in taken.sources}
    for name in drawing.sources:
        whole = drawing.real_name(name)
        if whole in known and whole.lower() not in names_taken:
            # The SQL doesn't read it: it stays, to use.
            unused = unused_name(name, [*taken.sources, *(line.name for line in taken.lines)])
            _keep_table(drawing, name, taken, unused)
            if unused != name:
                taken.names[unused] = {"table": name} | taken.names.get(unused, {})
    return taken


def _keep_table(drawing: Drawing, old_name: str, taken: Drawing, name: str) -> None:
    """Give `taken` the table `old_name` of a drawing, with its rows, as `name`."""
    taken.sources[name] = drawing.sources[old_name]
    for by_name in ("opened", "names", "files"):
        if old_name in getattr(drawing, by_name):
            getattr(taken, by_name)[name] = copy.copy(getattr(drawing, by_name)[old_name])


def take(drawing: Drawing, taken: Drawing) -> None:
    """Put `taken`, a drawing `drawing_of` or `open_workbook` gave, in place of the work here:
    one change, which Undo takes back."""
    for name in WORK:
        setattr(drawing, name, getattr(taken, name))
    drawing.shown = taken.shown
    drawing.remember()


def lines_about_sql_read(read: ReadDrawing) -> list[str]:
    """What to tell the person of SQL read: its tables, whether its drawing is proven, what is
    kept as it was written, and what is left out."""
    tables = [f"{_real_name_read(read, name)} ({counted(len(columns), 'column')})"
              for name, columns in read.tables.items()]
    lines = [f"It reads {in_words(tables)}."]
    if len(read.lines) > 1:
        names = in_words([line.name for line in read.lines])
        lines.append(f"It takes {len(read.lines)} lines of steps, {names}: one for each query "
                     "that another joins, stacks or reads twice.")
    if read.is_proven:
        lines.append("Checked: on rows made up to try it, the drawing gives the rows your SQL "
                     "gives.")
    else:
        lines.append(f"Not proven: {read.why_unproven}. Compare the two SQLs before you use "
                     "the drawing.")
    lines += [f"Kept as it was written, in {line}" for line in read.as_written()]
    if any(ROWS_BEFORE in line for line in read.as_written()):
        lines.append(WHAT_ROWS_BEFORE_IS)
    lines += [f"Left out: {each}." for each in read.left_out]
    lines += [f"{each}." for each in read.taken_for]
    if read.changed_by_blanks:
        columns = in_words(read.changed_by_blanks)
        lines.append("The rows you gave have no blank. A New column takes a blank as 0 or as "
                     "empty text, as Excel does, and your SQL doesn't. If rows you give later "
                     f"have one, the SQL of {columns} changes: it says COALESCE.")
    return lines


# --- A workbook's results ---------------------------------------------------------------------


@dataclass
class WorkbookResult:
    """One result of a Formula workbook: its name; its SQL, as the conversion gives it;
    `conversion_notes`, what the conversion refused or marks of it; its drawing, or why
    there is none; `to_put_right`, why its SQL can't be saved yet; `without_database`, the
    tables the SQL names alone; and the `columns` it gives and the `tables` it reads."""

    name: str
    sql: str
    conversion_notes: list[str] = field(default_factory=list)
    drawing: ReadDrawing | None = None
    why_not_drawn: str = ""
    to_put_right: list[str] = field(default_factory=list)
    without_database: list[str] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)


def _tables_named(sql: str, tables: dict[str, object]) -> list[str]:
    """Each of a workbook's tables that SQL reads, as the SQL names it, such as ops.jobs."""
    found = []
    for name in tables:
        named = re.search(rf"\b(?:FROM|JOIN) ((?:\w+\.)?{re.escape(name)})\b", sql)
        if named is not None:
            found.append(named[1])
    return found


def workbook_results(workbook: bytes, database: str) -> list[WorkbookResult]:
    """Each result of a workbook, its sources in `database`, "" for one still to be given.
    Refused where the file can't be read, or gives no result."""
    asked = json.dumps({"database": database, "names": {}})
    answer = json.loads(builder_answers.answer(workbook, asked))
    if answer["problem"]:
        raise CannotDraw(answer["problem"])
    if not answer["finals"]:
        raise CannotDraw(" ".join(["This workbook gives no result to show.",
                                   *answer["refused"]]))
    known = {}
    for name, columns in answer["tables"].items():
        known[name] = PastedTable([column for column, _ in columns], [])
    results = []
    for name, final in answer["finals"].items():
        result = WorkbookResult(name, final["hive_text"], final["said"],
                                why_not_drawn=final["why_sql_alone"],
                                to_put_right=[*final["refused"], *final["to_put_right"]],
                                without_database=final["without_database"],
                                columns=[column for column, _ in final["columns"]],
                                tables=_tables_named(final["hive_text"], answer["tables"]))
        if not result.why_not_drawn:
            try:
                sql = result.sql.replace(builder_answers.DATABASE + ".", "")
                result.drawing = read_drawing(sql, known, name)
            except CannotDraw as why:
                result.why_not_drawn = str(why)
        results.append(result)
    return results
