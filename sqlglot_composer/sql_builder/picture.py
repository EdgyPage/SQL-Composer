"""What SQL Builder shows as HTML: the steps drawn as a picture, and rows as a table
(toolbox-9-build tickets 64 and 68). The boxes, their colours and their arrows are html_page's,
as the lineage pages', held to SQL Builder's own output so nothing else of the notebook changes.
No script is in it, and every text that comes from you or your tables is escaped.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from typing import NamedTuple

from .. import html_page
from ..core.shared import counted, shortened
from . import steps
from .drawing import Drawing, Line, Shape

# How many boxes stand in a row, and their sizes and the gaps between them, down and across, in
# pixels: so many that a row of several lines is whole in a notebook 1,360 pixels wide.
IN_A_ROW = 4
BOX_WIDTH = 190
BOX_HEIGHT = 52
LINE_HEIGHT = 14
GAP = 40
GAP_ACROSS = 24
MARGIN = 12
# Of several lines: how high a line's name is, how far apart the arrows between lines run down
# the left, and how far each stands from the boxes it passes.
NAME_HEIGHT = 20
LANE = 8
CLEAR = 10
# How much of several lines is in sight at once: the rest scrolls.
IN_SIGHT = 330
# How many rows of a table are shown.
ROWS_SHOWN = 50
# What a Join's or a Stack's table is called while none is chosen.
NO_TABLE = "no table chosen yet"
# What a shape does with the tables it brings in, by its kind.
BROUGHT = {"join": "joined in", "stack": "stacked in", "as_written": "read by its SQL"}
# The class SQL Builder's output has, which its CSS is held to.
SCOPE = "sql-builder"

CSS = """\
div{color:var(--ink);background:var(--page);font:14px system-ui,sans-serif;line-height:1.4}
svg{display:block;max-width:none} .drawn{overflow:auto;max-height:240px;padding:4px 0}
.rows{overflow:auto;max-height:280px}
.from-below{stroke-dasharray:4 3}
.between{stroke:var(--box-edge)} .line-name{font-weight:600;fill:var(--ink)}
.line-name.shown{text-decoration:underline} .several{max-height:330px}
.from-its-end{display:flex;flex-direction:column-reverse;align-items:flex-start}
.from-its-end svg{flex:none}
.unfinished rect{stroke:var(--ink);stroke-width:2;stroke-dasharray:4 3}
.chosen rect{stroke:var(--lit);stroke-width:3}
table{border-collapse:collapse;font-size:12px;margin:6px 0}
td,th{border:1px solid var(--rule);padding:3px 8px;text-align:left}
small{display:block;font-weight:normal;color:var(--muted)}
pre{background:var(--code);padding:8px;overflow:auto} .problem{font-weight:600}
.done,.refused{padding:4px 8px;border-left:5px solid var(--output)}
.done{background:var(--output-group)}
.refused{border-color:var(--unchecked);background:var(--code)}
.muted{color:var(--muted)} h2{font-size:16px;margin:12px 0 4px}
h3{font-size:14px;margin:8px 0 2px}
p{margin:4px 0}"""


class _Box(NamedTuple):
    """One box: its kind, its lines, its place, the row it stands in, and any more classes."""

    kind: str
    lines: list[str]
    x: int
    y: int
    row: int
    marks: str = ""


def style_html() -> str:
    """The CSS of what SQL Builder shows, held to it."""
    return html_page.scoped_style(CSS, f".{SCOPE}")


def shown_html(*pieces: str) -> str:
    """Pieces of HTML as one part of SQL Builder's output."""
    return f'<div class="{SCOPE}"><div>{"".join(pieces)}</div></div>'


def paragraph(text: str, kind: str = "") -> str:
    """A line of text, of the class `kind`: "problem" for what stops something, or "muted"."""
    return f'<p class="{kind}">{html.escape(text)}</p>'


def said_html(lines: list[str], is_done: bool) -> str:
    """What the last thing asked has to say: good news, or why it wasn't done, told apart by
    the word in front and by colour."""
    kind, word = ("done", "Done.") if is_done else ("refused", "Not done.")
    said = "<br>".join(html.escape(line) for line in lines)
    return shown_html(f'<p class="{kind}"><strong>{word}</strong> {said}</p>')


# --- The steps, drawn -------------------------------------------------------------------------


@dataclass
class _LineDrawn:
    """One line of the drawing: the box it starts from, a box for each shape, the box of each
    table or line a Join or a Stack brings in, by its shape's number, and the arrows between
    them."""

    start: _Box
    shapes: list[_Box]
    brought: dict[int, _Box]
    arrows: list[str]

    @property
    def boxes(self) -> list[_Box]:
        return [self.start, *self.shapes, *self.brought.values()]

    @property
    def bottom(self) -> int:
        return max(box.y for box in self.boxes) + BOX_HEIGHT


def picture_html(drawing: Drawing, chosen: int | None) -> str:
    """The steps, drawn, each line below those it reads: the table or the line it starts from, a
    box for each shape, in rows read from left to right, and each table or line a Join or a
    Stack brings in, below its shape. The box of the shape chosen, of the line shown, has a
    thick edge. Of several lines, each has its name above it, that of the line shown underlined,
    and an arrow goes from a line's end to each place that reads it."""
    has_several = len(drawing.lines) > 1
    left = MARGIN + (LANE * len(drawing.lines) + CLEAR if has_several else 0)
    lines: dict[str, _LineDrawn] = {}
    names, arrows, boxes, top = [], [], [], MARGIN
    for line in drawing.lines:
        if has_several:
            mark = " shown" if line.name == drawing.shown else ""
            names.append(f'<text class="line-name{mark}" x="{left}" y="{top + CLEAR}">'
                         f"{html.escape(line.name)}</text>")
            top += NAME_HEIGHT
        drawn = _line_drawn(drawing.on_line(line.name), left, top,
                            chosen if line.name == drawing.shown else None)
        arrows += [*drawn.arrows, *_arrows_from_lines(line, drawn, lines)]
        boxes += drawn.boxes
        lines[line.name] = drawn
        top = drawn.bottom + 2 * CLEAR + MARGIN
    width = max(box.x for box in boxes) + BOX_WIDTH + MARGIN
    height = max(box.y for box in boxes) + BOX_HEIGHT + MARGIN
    kind = "drawn several" if has_several else "drawn"
    if has_several and lines[drawing.shown].bottom > IN_SIGHT:
        # Scrolled to its end, so the line worked on is in sight.
        kind += " from-its-end"
    legend = html_page.legend([("table", "a table you gave"), ("derived", "a step"),
                               ("output", "the last step, the table you save")])
    return shown_html(
        legend, f'<div class="{kind}"><svg width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">{"".join(names)}{"".join(arrows)}'
        f'{"".join(_box_svg(box) for box in boxes)}</svg></div>')


def _line_drawn(drawing: Drawing, left: int, top: int, chosen: int | None) -> _LineDrawn:
    """The line `drawing` shows, its first box at `left` and `top`."""
    kind, called = "table", "the table you start from"
    if drawing.is_line(drawing.start):
        kind, called = "derived", "the line you start from"
        there = drawing.on_line(drawing.start)
        rows = _result_in_words(there, len(there.shapes) - 1)
    else:
        rows = counted(len(drawing.table(drawing.start).rows), "row")
    start = _Box(kind, [drawing.start, called, rows], left, top, 0)
    tops = _tops_of_rows(drawing.shapes, top)
    boxes = [_shape_box(drawing, number, left, tops, chosen)
             for number in range(len(drawing.shapes))]
    arrows, brought = [], {}
    for number, (shape, box) in enumerate(zip(drawing.shapes, boxes)):
        read = drawing.reads_shape(number)
        arrows.append(_arrow_svg(start if read is None else boxes[read], box))
        others = steps.others_of(shape.answers)
        if others:
            is_line = any(drawing.is_line(other) for other in others)
            side = brought[number] = _Box(
                "derived" if is_line else "table",
                [", ".join(others) or NO_TABLE, BROUGHT[shape.kind]],
                box.x, tops[box.row] + BOX_HEIGHT + GAP, box.row)
            middle = box.x + BOX_WIDTH // 2
            arrows.append(f'<path class="e from-below" d="M{middle},{side.y} '
                          f'L{middle},{box.y + BOX_HEIGHT}"/>')
    return _LineDrawn(start, boxes, brought, arrows)


def _arrows_from_lines(line: Line, drawn: _LineDrawn, above: dict[str, _LineDrawn]
                       ) -> list[str]:
    """An arrow into each box of a line that is one of the lines `above` it: from the right of
    that line's last box, below its boxes, down the left, each line in its own place there."""
    arrows = []
    names = list(above)
    into = [(line.start, drawn.start, None)]
    for number, box in drawn.brought.items():
        into += [(name, box, number) for name in steps.others_of(line.shapes[number].answers)]
    for name, box, number in into:
        if name not in above:
            continue
        source = above[name]
        last = [source.start, *source.shapes][-1]
        right = last.x + BOX_WIDTH
        down = MARGIN + LANE * names.index(name)
        path = (f"M{right},{last.y + BOX_HEIGHT // 2} h{LANE} V{source.bottom + CLEAR} "
                f"H{down} ")
        if number is None:
            # Into the left of the box the line starts from.
            path += f"V{box.y + BOX_HEIGHT // 2} H{box.x} l-5,-4 m5,4 l-5,4"
        else:
            # Into the top of a box brought in, beside the arrow from it to its shape.
            path += f"V{box.y - 2 * CLEAR} H{box.x + 2 * CLEAR} V{box.y} l-4,-5 m4,5 l4,-5"
        arrows.append(f'<path class="e between" d="{path}"/>')
    return arrows


def _tops_of_rows(shapes: list[Shape], top: int) -> list[int]:
    """How far down each row of a line's boxes stands, the first at `top`: further below a row
    with a box below its line, a table brought in or a New column beside the line."""
    tops = [top]
    for row in range(len(shapes) // IN_A_ROW):
        in_the_row = shapes[max(row * IN_A_ROW - 1, 0):(row + 1) * IN_A_ROW - 1]
        has_lower_box = any(steps.others_of(shape.answers) or shape.is_beside
                            for shape in in_the_row)
        tops.append(tops[row] + (BOX_HEIGHT + GAP) * (2 if has_lower_box else 1))
    return tops


def _shape_box(drawing: Drawing, number: int, left: int, tops: list[int], chosen: int | None
               ) -> _Box:
    shape, problems = drawing.shapes[number], drawing.problems(number)
    row, place = divmod(number + 1, IN_A_ROW)
    after = [each.is_beside for each in drawing.shapes[number + 1:]]
    is_last = not after or (shape.is_beside and not after[0])
    counted_rows = f"still needs: {problems[0]}" if problems else _result_in_words(
        drawing, number)
    marks = (" unfinished" if problems else "") + (" chosen" if number == chosen else "")
    label = f"{number + 1}. {steps.STEP_OF[shape.kind].label}"
    return _Box("output" if is_last and drawing.shown == drawing.result else "derived",
                [label, summary(shape), counted_rows], left + place * (BOX_WIDTH + GAP_ACROSS),
                tops[row] + (BOX_HEIGHT + GAP if shape.is_beside else 0), row, marks)


def _result_in_words(drawing: Drawing, number: int) -> str:
    """What a finished shape's box says of its result: how many rows it gives, or that it needs
    a change to be converted; "" where no row can be worked out."""
    answer = drawing.answered()
    shapes = answer["shapes"] if answer is not None else []
    if not 0 <= number < len(shapes):
        return ""
    result = shapes[number]
    if result["refused"]:
        return "needs a change: choose it to see"
    if len(result["unknown_columns"]) == len(result["columns"]):
        return ""
    return counted(len(result["rows"]), "row")


def summary(shape: Shape) -> str:
    """The words a shape's box says under its name."""
    answers = shape.answers
    by_group = "the whole table"
    if answers.get("keys"):
        by_group = f"by {', '.join(answers['keys'])}"
    if shape.kind == "group":
        return f"{by_group}: {', '.join(total['name'] for total in answers['totals'])}"
    if shape.kind == "keep":
        orders = [f", by {each['column']}, {steps.ORDER_WORDS[each['direction']]}"
                  for each in steps.orders_of(shape.kind, answers) if each["column"]]
        return f"{answers['count']} {by_group}{''.join(orders)}"
    if shape.kind == "compare":
        return f"{answers['name']} = {answers['comparison']}, {by_group}"
    if shape.kind == "as_written":
        return answers["written"]
    if shape.kind == "filter":
        return _conditions_in_words(answers["conditions"])
    words = {**answers, "columns": ", ".join(answers.get("columns", [])),
             "other": answers.get("other") or NO_TABLE}
    if shape.kind == "join":
        words["matched"] = _matches_in_words(answers)
    return {"pick": "keep {columns}", "new_column": "{name} = {formula}",
            "join": "{kind} {other}{matched}", "stack": "with {other}"}[shape.kind].format(
        **words)


def _matches_in_words(answers: dict[str, object]) -> str:
    """The columns a Join matches, in order, such as " on job_id = job_id, then dt = day"; ""
    while no pair has both its sides."""
    pairs = [f"{key} = {other_key}" for key, other_key in steps.key_pairs(answers)
             if key and other_key]
    return f" on {', then '.join(pairs)}" if pairs else ""


def _conditions_in_words(conditions: dict[str, object]) -> str:
    """A Filter's conditions, such as "mins > 10 and (team is blank or mins > limit)"."""
    joined = {"all": " and ", "any": " or "}
    words = []
    for item in conditions["items"]:
        if "items" in item:
            inside = joined[steps.other_match(conditions["match"])].join(
                _condition_in_words(each) for each in item["items"])
            words.append(f"({inside})")
        else:
            words.append(_condition_in_words(item))
    return joined[conditions["match"]].join(words)


def _condition_in_words(condition: dict[str, str]) -> str:
    tested = f"{condition['column']} {condition['comparison']}"
    if steps.is_blank_test(condition):
        return tested
    return f"{tested} {condition['other' if condition['with'] == 'column' else 'value']}"


def _box_svg(box: _Box) -> str:
    """One box, as the lineage pages draw theirs: its rectangle, its name in bold, and its
    lines; pointed at, all of them, whole."""
    lines = []
    for number, line in enumerate(box.lines):
        name, longest = (' class="l"', 26) if number == 0 else ("", 30)
        lines.append(f'<text x="8" y="{17 + number * LINE_HEIGHT}"{name}>'
                     f"{html.escape(shortened(line, longest))}</text>")
    return (f'<g class="n {box.kind}{box.marks}" transform="translate({box.x},{box.y})">'
            f'<rect width="{BOX_WIDTH}" height="{BOX_HEIGHT}" rx="4"/>{"".join(lines)}'
            f"<title>{html.escape(': '.join(box.lines))}</title></g>")


def _arrow_svg(source: _Box, target: _Box) -> str:
    """An arrow from one box to the next: from its right side, and round to the top of a box in
    a later row."""
    right, middle = source.x + BOX_WIDTH, source.y + BOX_HEIGHT // 2
    if source.row != target.row:
        return (f'<path class="e" d="M{right},{middle} H{right + MARGIN // 2} '
                f"V{target.y - GAP // 2} H{target.x + BOX_WIDTH // 2} V{target.y}\"/>")
    return (f'<path class="e" d="M{right},{middle} '
            f'L{target.x},{target.y + BOX_HEIGHT // 2}"/>')


# --- Rows and results -------------------------------------------------------------------------


def result_html(result: dict[str, object]) -> str:
    """What the conversion says of one table: where its rows tie, what it can't convert, its
    rows, and why any value is ?."""
    problems = [result.get("tied", ""), *result["refused"]]  # only a shape's result says ties
    shown = [paragraph(line, "problem") for line in problems if line]
    if result["columns"]:
        shown.append(rows_html(result["columns"], result["rows"]))
    if result["unknown"]:
        shown.append(paragraph(result["unknown"]))
    return "".join(shown)


def rows_html(columns: list[list[str]], rows: list[list[object]]) -> str:
    """Rows as a table: each column a [name, Hive type], and each row its values in order."""
    header = "".join(f"<th>{html.escape(name)}<small>{html.escape(hive_type)}</small></th>"
                     for name, hive_type in columns)
    lines = []
    for row in rows[:ROWS_SHOWN]:
        cells = "".join(f"<td>{html.escape(_shown_value(value))}</td>" for value in row)
        lines.append(f"<tr>{cells}</tr>")
    count = counted(len(rows), "row")
    if len(rows) > ROWS_SHOWN:
        count += f", the first {ROWS_SHOWN} shown"
    return (f'{paragraph(count, "muted")}'
            f'<div class="rows"><table><tr>{header}</tr>{"".join(lines)}</table></div>')


def _shown_value(value: object) -> str:
    """A value as a cell shows it: NULL for nothing, and a number to 12 digits, so a sum such as
    0.1 + 0.2 shows as 0.3."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)
