"""What SQL Builder shows as HTML: the steps drawn as a picture, and rows as a table
(toolbox-9-build ticket 64). The boxes, their colours and their arrows are html_page's, as the
lineage pages', held to SQL Builder's own output so nothing else of the notebook changes. No
script is in it, and every text that comes from you or your tables is escaped.
"""

from __future__ import annotations

import html
from typing import NamedTuple

from .. import html_page
from ..core.shared import counted
from . import steps
from .drawing import Drawing, Shape

# How many boxes stand in a row, and their sizes and the gaps between them, in pixels.
IN_A_ROW = 4
BOX_WIDTH = 190
BOX_HEIGHT = 52
LINE_HEIGHT = 14
GAP = 40
MARGIN = 12
# How many rows of a table are shown.
ROWS_SHOWN = 50
# What a Join's or a Stack's table is called while none is chosen.
NO_TABLE = "no table chosen yet"
# The class SQL Builder's output has, which its CSS is held to.
SCOPE = "sql-builder"

CSS = """\
div{color:var(--ink);background:var(--page);font:14px system-ui,sans-serif;line-height:1.4}
svg{display:block;max-width:none} .drawn{overflow:auto;max-height:240px;padding:4px 0}
.rows{overflow:auto;max-height:280px}
.from-below{stroke-dasharray:4 3}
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


def picture_html(drawing: Drawing, chosen: int | None) -> str:
    """The steps, drawn: the table they start from, a box for each shape, in rows read from left
    to right, and each table a Join or a Stack brings in, below its shape. The box of the shape
    chosen has a thick edge."""
    start = _Box("table", [drawing.start, "the table you start from",
                           counted(len(drawing.table(drawing.start).rows), "row")],
                 MARGIN, MARGIN, 0)
    tops = _tops_of_rows(drawing.shapes)
    boxes = [_shape_box(drawing, number, tops, chosen) for number in range(len(drawing.shapes))]
    drawn, arrows = [start, *boxes], []
    for number, (shape, box) in enumerate(zip(drawing.shapes, boxes)):
        read = drawing.reads_shape(number)
        arrows.append(_arrow_svg(start if read is None else boxes[read], box))
        if "other" in shape.answers:
            brought = "joined in" if shape.kind == "join" else "stacked in"
            side = _Box("table", [str(shape.answers["other"]) or NO_TABLE, brought], box.x,
                        tops[box.row] + BOX_HEIGHT + GAP, box.row)
            drawn.append(side)
            middle = box.x + BOX_WIDTH // 2
            arrows.append(f'<path class="e from-below" d="M{middle},{side.y} '
                          f'L{middle},{box.y + BOX_HEIGHT}"/>')
    width = max(box.x for box in drawn) + BOX_WIDTH + MARGIN
    height = max(box.y for box in drawn) + BOX_HEIGHT + MARGIN
    legend = html_page.legend([("table", "a table you gave"), ("derived", "a step"),
                               ("output", "the last step, the table you save")])
    return shown_html(
        legend, f'<div class="drawn"><svg width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">{"".join(arrows)}'
        f'{"".join(_box_svg(box) for box in drawn)}</svg></div>')


def _tops_of_rows(shapes: list[Shape]) -> list[int]:
    """How far down each row of boxes stands: further below a row with a box below its line, a
    table brought in or a New column beside the line."""
    tops = [MARGIN]
    for row in range(len(shapes) // IN_A_ROW):
        in_the_row = shapes[max(row * IN_A_ROW - 1, 0):(row + 1) * IN_A_ROW - 1]
        has_lower_box = any("other" in shape.answers or shape.is_beside for shape in in_the_row)
        tops.append(tops[row] + (BOX_HEIGHT + GAP) * (2 if has_lower_box else 1))
    return tops


def _shape_box(drawing: Drawing, number: int, tops: list[int], chosen: int | None) -> _Box:
    shape, problems = drawing.shapes[number], drawing.problems(number)
    row, place = divmod(number + 1, IN_A_ROW)
    after = [each.is_beside for each in drawing.shapes[number + 1:]]
    is_last = not after or (shape.is_beside and not after[0])
    counted_rows = f"still needs: {problems[0]}" if problems else _result_in_words(
        drawing, number)
    marks = (" unfinished" if problems else "") + (" chosen" if number == chosen else "")
    label = f"{number + 1}. {steps.STEP_OF[shape.kind].label}"
    return _Box("output" if is_last else "derived",
                [label, summary(shape), counted_rows], MARGIN + place * (BOX_WIDTH + GAP),
                tops[row] + (BOX_HEIGHT + GAP if shape.is_beside else 0), row, marks)


def _result_in_words(drawing: Drawing, number: int) -> str:
    """What a finished shape's box says of its result: how many rows it gives, or that it needs
    a change to be converted; "" where no row can be worked out."""
    answer = drawing.result()
    shapes = answer["shapes"] if answer is not None else []
    if number >= len(shapes):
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
                     f"{html.escape(_cut_short(line, longest))}</text>")
    return (f'<g class="n {box.kind}{box.marks}" transform="translate({box.x},{box.y})">'
            f'<rect width="{BOX_WIDTH}" height="{BOX_HEIGHT}" rx="4"/>{"".join(lines)}'
            f"<title>{html.escape(': '.join(box.lines))}</title></g>")


def _cut_short(text: str, most: int) -> str:
    """Text of at most `most` characters, ending in … where it was cut."""
    return text if len(text) <= most else text[:most - 1] + "…"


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
