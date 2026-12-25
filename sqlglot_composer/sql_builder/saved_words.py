"""What a file SQL Builder saves says of itself, to a person who finds it with nothing else:
what it gives, what it reads, what to check first and what to do next (the review of
toolbox-9-build tickets 59 to 70).

A `.hql` or `.txt` file starts with these lines as comments, and an Excel file has them on its
first sheet, `READ_ME`. They hold no date and no path, so one drawing saves the
same bytes each time. `without_own_words` takes them out again, so Read SQL never doubles them
and never takes a person's own comment for one.
"""

from __future__ import annotations

import copy
import functools
import re
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from .core.shared import counted, in_words
from .workbooks.formulas import LINES_LABEL
from .workbooks.reader import MADE_WITH
from . import checks, steps

if TYPE_CHECKING:  # drawing.py puts these words on top of what it saves
    from .drawing import Drawing, Shape

PRODUCT = "SQL Builder"
# How each kind of line starts, by which it is known when the file is read again.
GIVES, READS, CHECK, NEXT = "It gives ", "It reads ", "Check first: ", "Next: "
A_LINE_GIVES = "The line "
_TO_THE_TOOLBOX = "give it to the person with the whole Toolbox"
_OWN_WORDS = re.compile(
    rf"^-- {MADE_WITH} [\w.]+(?P<workbook> from the workbook .*)?\.\r?\n"
    rf"(?P<said>(?:-- (?:{GIVES}|{READS}|{CHECK}|{NEXT}|{A_LINE_GIVES}"
    rf"|{re.escape(LINES_LABEL)}).*\r?\n)*)", re.MULTILINE)


# --- Taken out again --------------------------------------------------------------------------


class OwnWords(NamedTuple):
    """SQL with the lines SQL Builder put on top of it taken out: whether a drawing was saved as
    it, and the names of the drawing's lines, in order, where they say them."""

    text: str
    is_a_drawing: bool
    lines_said: list[str]


def without_own_words(text: str) -> OwnWords:
    """SQL without the lines a file of SQL Builder's starts with, wherever it was pasted."""
    is_a_drawing, lines_said = False, []
    for found in _OWN_WORDS.finditer(text):
        is_a_drawing = is_a_drawing or found["workbook"] is None
        for line in found["said"].splitlines():
            said = line.removeprefix("-- ")
            if said.startswith(LINES_LABEL):
                lines_said = said.removeprefix(LINES_LABEL).split(", ")
    return OwnWords(_OWN_WORDS.sub("", text), is_a_drawing, lines_said)


# --- What a drawing's file says ---------------------------------------------------------------


@functools.cache
def _version() -> str:
    here = str(Path(__file__).parent)
    return checks.read_version_file(here, PRODUCT, Path(here).name).version


def as_comments(lines: list[str]) -> str:
    """Lines on top of SQL. No ; stands in them, as some query tools end a statement at one."""
    return "".join(f"-- {' '.join(line.split()).replace(';', ',')}\n" for line in lines)


def words_of_sql(drawing: Drawing, lines: list[str]) -> list[str]:
    """What the SQL file of a drawing says, `lines` the names of those its SQL keeps apart."""
    named = [f"{LINES_LABEL}{', '.join(lines)}"] if len(lines) > 1 else []
    return [f"{MADE_WITH} {_version()}.", *named, *_words_of(drawing, lines),
            f"{NEXT}run it in your query tool. To change it, open this file at Read SQL in "
            f"{PRODUCT}. To save its rows as a table, {_TO_THE_TOOLBOX}."]


def words_of_workbook(drawing: Drawing) -> list[str]:
    """What the first sheet of a drawing's Excel file says."""
    lines = [line.name for line in drawing.lines]
    return [f"{MADE_WITH} {_version()}.", *_words_of(drawing, lines),
            f"{NEXT}to go on with the drawing, open this file at Save in {PRODUCT}. To save "
            f"its rows as a table, {_TO_THE_TOOLBOX}."]


def words_of_result(name: str, workbook: str, columns: list[str], tables: list[str],
                    to_check: list[str]) -> list[str]:
    """What the SQL file of one result of someone's workbook says."""
    reads = [f"{READS}{in_words(tables)}."] if tables else []
    return [f"{MADE_WITH} {_version()} from the workbook {workbook}.",
            f"{GIVES}{name}, with the columns {in_words(columns)}.", *reads,
            *[f"{CHECK}{line}" for line in to_check],
            f"{NEXT}run it in your query tool. To save its rows as a table, {_TO_THE_TOOLBOX}."]


def _words_of(drawing: Drawing, lines: list[str]) -> list[str]:
    said = []
    for name in lines:
        starts = GIVES if len(lines) == 1 else f"{A_LINE_GIVES}{name} gives "
        said.append(f"{starts}{_sentence(drawing, name, lines)}.")
    tables = sorted(f"{drawing.real_name(name)} ({_rows_tried(drawing, name)})"
                    for name in drawing.tables_behind(lines))
    said.append(f"{READS}{in_words(tables)}.")
    return said + [f"{CHECK}{line}" for line in _to_check(drawing)]


def _rows_tried(drawing: Drawing, name: str) -> str:
    """Which rows stood for a table while its query was drawn."""
    count = drawing.count_of_rows(name)
    rows = counted(count, "row")
    file = drawing.files.get(name)
    if not count:
        return "no rows were given to try it on"
    if file is None:
        return f"tried on {rows} typed or pasted in"
    first = "the first " if file.is_cut else ""
    return f"tried on {first}{rows} of {Path(file.path).name}"


def _to_check(drawing: Drawing) -> list[str]:
    """What still needs a person before the rows are used."""
    alone = drawing.tables_without_database()
    lines = []
    if alone:
        lines.append(f"no database was given for {in_words(alone)}. If your query tool can't "
                     "find a table, write its database and a dot before its name.")
    return [*lines, *drawing.quotes_kept(), *drawing.empty_filters(), *drawing.ties(),
            *drawing.parts_as_written()]


# --- One sentence for a line of steps ---------------------------------------------------------


def _steps_of(drawing: Drawing, name: str, told: list[str]) -> tuple[str, list[Shape]]:
    """What a line starts from and its steps, after those of each line it starts from that has
    no sentence of its own, `told` naming those that have."""
    line = drawing.line(name)
    if not drawing.is_line(line.start) or line.start in told:
        return line.start, line.shapes
    start, shapes = _steps_of(drawing, line.start, told)
    return start, [*shapes, *line.shapes]


def _sentence(drawing: Drawing, name: str, told: list[str]) -> str:
    """What a line gives, as "minutes for each team, from ops.job_runs joined with ops.jobs on
    job_id, where status = SUCCESS". It names what is kept and worked out, in one order
    whatever that of the steps, as two orders can be one SQL; a Pick changes no row."""
    start, shapes = _steps_of(drawing, name, told)
    by_kind: dict[str, list[dict[str, object]]] = {}
    for shape in shapes:
        by_kind.setdefault(shape.kind, []).append(shape.answers)
    groups = by_kind.get("group", [])
    what = "rows"
    if groups:
        what = f"{in_words([total['name'] for total in groups[-1]['totals']])} "
        what += _for_each(groups[-1])
    parts = [f"{what}, from {_source(drawing, start)}{_joined(drawing, by_kind)}"]
    parts += [f"added up first {_for_each(answers)}" for answers in groups[:-1]]
    filters = [_conditions(answers["conditions"]) for answers in by_kind.get("filter", [])]
    if filters:
        parts.append(f"where {' and '.join(filters)}")
    for answers in by_kind.get("keep", []):
        orders = [f"{order['column']}, {steps.ORDER_WORDS[order['direction']]}"
                  for order in steps.orders_of("keep", answers)]
        parts.append(f"keeping the first {counted(int(answers['count']), 'row')} "
                     f"{_for_each(answers)}, by {', then '.join(orders)}")
    columns = [*by_kind.get("new_column", []), *by_kind.get("compare", [])]
    made = [answers["name"] for answers in columns]
    if made:
        parts.append(f"with {in_words(made)} worked out")
    return ", ".join(parts)


def _for_each(answers: dict[str, object]) -> str:
    keys = answers["keys"]
    return f"for each {in_words(keys)}" if keys else "of the whole table"


def _source(drawing: Drawing, name: str) -> str:
    return f"the line {name}" if drawing.is_line(name) else drawing.real_name(name)


def _joined(drawing: Drawing, by_kind: dict[str, list[dict[str, object]]]) -> str:
    """The tables and lines joined or stacked."""
    words = ""
    for answers in by_kind.get("join", []):
        pairs = [key if key == other else f"{key} = {other}"
                 for key, other in steps.key_pairs(answers)]
        how = "with no match in" if str(answers["kind"]).endswith("Anti") else "joined with"
        words += f" {how} {_source(drawing, answers['other'])} on {in_words(pairs)}"
    for answers in by_kind.get("stack", []):
        words += f" with the rows of {_source(drawing, answers['other'])} under them"
    return words


def _conditions(conditions: dict[str, object]) -> str:
    """A Filter's conditions in words, each value as it is read, whatever quotes were typed."""
    said = copy.deepcopy(conditions)
    for _, condition in steps.conditions_of(said):
        value = condition["value"].strip()
        if len(value) > 1 and value[0] == value[-1] == '"':
            value = value[1:-1].replace('""', '"') or '""'
        condition["value"] = value
    words = steps.conditions_in_words(said)
    several = len(said["items"]) > 1 and said["match"] == "any"
    return f"({words})" if several else words
