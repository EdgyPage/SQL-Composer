"""What a notebook's controls show, as text a person reads in place, and which control a
person's words name (toolbox-9-build ticket 71).

The usability loop's agents have no eyes for a screen. `usability_notebook.py` is their hands in
a notebook, and this file their eyes: `screen_lines` gives what an ipywidgets widget shows, from
top to bottom, and nothing a screen wouldn't: a tab that isn't open shows its name alone, a
control that isn't shown isn't there, a folded part shows its one line, and no control is called
by a name it has inside. A picture is told box by box, in the order a person reads them, each
with the words in it, its colour, its edge and where its arrows go.

`control_named` finds a control by the words on it. One with no words, or whose words others in
sight have too, is told by its line: "Condition 1 > 2" is the second control of the line that
starts Condition 1, and "Total 2 > is" the one called is, of the line that starts Total 2.

It is copied into each run that has a notebook, so it needs only what the agents' Python has.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from xml.etree import ElementTree

# How much of a table, and of a field of many lines, is in sight at once: the rest scrolls.
ROWS_IN_SIGHT = 10
LINES_IN_SIGHT = 16
# The kinds of ipywidgets' controls told here. Any other is an error, never left out unsaid.
GROUPS = ("VBox", "HBox", "Box")
CONTROLS = ("Button", "FileUpload", "Checkbox", "Dropdown", "Text", "Textarea")
# A box's colour, by its class in the picture, and its edge, by its marks'.
COLOURS = {"table": "blue", "derived": "yellow", "output": "green"}
EDGES = {"chosen": "thick edge", "unfinished": "dashed edge"}
SVG = re.compile(r"<svg\b.*?</svg>", re.DOTALL)


class CannotDo(Exception):
    """What a person asked of the notebook that its screen doesn't let them do, and why."""


# --- HTML, as the text it shows ---------------------------------------------------------------


class _Page(HTMLParser):
    """HTML read into the lines it shows: `lines`, and `folds`, what each folded part holds, by
    the words it is folded under."""

    ENDS_A_LINE = ("p", "div", "h2", "h3", "h4", "li", "tr", "summary", "br", "pre", "table")

    def __init__(self, is_whole: bool) -> None:
        super().__init__(convert_charrefs=True)
        self.is_whole = is_whole
        self.lines: list[str] = []
        self.folds: dict[str, list[str]] = {}
        self._text = ""
        self._inside: list[str] = []  # each tag open now, outermost first
        self._fold = ""  # the words of the folded part being read, "" outside one
        self._cells: list[str] = []
        self._rows = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "br":
            self._end_line()
            return
        if tag in self.ENDS_A_LINE:
            self._end_line()
        if tag == "table":
            self._rows = 0
        if tag == "small":
            self._text += " ("
        if tag == "i" and "sw" in _classes(attrs):
            self._text += f"[{COLOURS[_classes(attrs)[1]]}] "
        self._inside.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "small":
            self._text += ")"
        if tag in ("td", "th"):
            self._cells.append(self._text.strip())
            self._text = ""
        if tag == "tr":
            self._end_row()
        elif tag == "summary":
            self._fold = self._text.strip()
            self.folds[self._fold] = []
            self._text = ""
            self.lines.append(f"▸ {self._fold}")
        elif tag in self.ENDS_A_LINE:
            self._end_line()
        if tag == "table" and not self.is_whole and self._rows > ROWS_IN_SIGHT + 1:
            self._show(f"(scroll for {self._rows - ROWS_IN_SIGHT - 1} more)")
        if tag == "details":
            self._fold = ""
        if tag in self._inside:
            self._inside.remove(tag)

    def handle_data(self, data: str) -> None:
        if "style" in self._inside:
            return
        if "pre" in self._inside:
            *whole, self._text = (self._text + data).split("\n")
            for line in whole:
                self._show(line)
            return
        self._text += re.sub(r"\s+", " ", data)

    def _end_line(self) -> None:
        if self._text.strip():
            self._show(self._text.rstrip() if "pre" in self._inside else self._text.strip())
        self._text = ""

    def _end_row(self) -> None:
        """A table's row, its cells side by side, where it is in sight."""
        self._rows += 1
        if self.is_whole or self._rows <= ROWS_IN_SIGHT + 1:
            self._show(" | ".join(self._cells))
        self._cells = []

    def _show(self, line: str) -> None:
        kept = self.folds[self._fold] if self._fold else self.lines
        kept.append(line)


def _classes(attrs: list[tuple[str, str | None]]) -> list[str]:
    return (dict(attrs).get("class") or "").split()


def _page(markup: str, is_whole: bool = True) -> _Page:
    page = _Page(is_whole)
    page.feed(markup)
    page.close()
    page._end_line()
    return page


def html_lines(markup: str, is_whole: bool = True) -> list[str]:
    """What HTML shows, a line for each piece, each picture in its place told as text."""
    lines, start = [], 0
    for found in SVG.finditer(markup):
        # A tag the picture stands in, left open here, shows nothing.
        lines += _page(markup[start:found.start()], is_whole).lines
        lines += picture_lines(found[0])
        start = found.end()
    return [*lines, *_page(markup[start:], is_whole).lines]


# --- The picture ------------------------------------------------------------------------------


@dataclass
class _Box:
    """One box of the picture: the words in it, what pointing at it shows, its colour and edge,
    and its place."""

    words: list[str]
    pointed_at: str
    look: str
    left: int
    top: int
    right: int
    bottom: int

    def touches(self, x: float, y: float) -> bool:
        return self.left <= x <= self.right and self.top <= y <= self.bottom


def _box_of(group: ElementTree.Element) -> _Box:
    left, top = (int(number) for number in re.findall(r"-?\d+", group.get("transform", "")))
    rect = group.find("rect")
    classes = group.get("class", "").split()
    look = [COLOURS[each] for each in classes if each in COLOURS]
    look += [edge for mark, edge in EDGES.items() if mark in classes]
    return _Box([text.text or "" for text in group.findall("text")],
                group.findtext("title") or "", ", ".join(look), left, top,
                left + int(rect.get("width", 0)), top + int(rect.get("height", 0)))


def _boxes(svg: ElementTree.Element) -> list[_Box]:
    """Each box, from left to right and top to bottom."""
    found = [_box_of(group) for group in svg.findall("g")]
    return sorted(found, key=lambda box: (box.top, box.left))


def _ends_of(path: str) -> tuple[tuple[float, float], tuple[float, float]]:
    """Where an arrow starts and where its line ends, its head drawn round that point."""
    x = y = 0.0
    points = []
    for letter, numbers in re.findall(r"([MLHVhlm])([-\d., ]*)", path):
        given = [float(number) for number in re.findall(r"-?[\d.]+", numbers)]
        if letter in "ML":
            x, y = given
        elif letter == "H":
            x = given[0]
        elif letter == "V":
            y = given[0]
        elif letter == "h":
            x += given[0]
        else:
            x, y = x + given[0], y + given[1]
        if letter not in "lm":
            points.append((x, y))
    return points[0], points[-1]


def picture_lines(svg: str) -> list[str]:
    """The picture as text: each line's name and each box, in the order a person reads them,
    each box with where its arrow goes, by the first words of the box it points to."""
    drawn = ElementTree.fromstring(svg)
    boxes = _boxes(drawn)
    goes_to: dict[int, list[str]] = {}
    for path in drawn.findall("path"):
        start, end = _ends_of(path.get("d", ""))
        for number, source in enumerate(boxes):
            if source.touches(*start):
                goes_to.setdefault(number, []).extend(
                    target.words[0] for target in boxes
                    if target is not source and target.touches(*end))
    told = []
    for text in drawn.findall("text"):
        is_underlined = "shown" in text.get("class", "").split()
        told.append((float(text.get("y", 0)), float(text.get("x", 0)),
                     f"{text.text}{' (underlined)' if is_underlined else ''}:"))
    for number, box in enumerate(boxes):
        arrow = f" --> {', '.join(goes_to[number])}" if number in goes_to else ""
        told.append((box.top, box.left, f"[{' / '.join(box.words)}] ({box.look}){arrow}"))
    return ["The picture:", *(f"  {line}" for _, _, line in sorted(told))]


# --- The controls -----------------------------------------------------------------------------


@dataclass
class Control:
    """A control in sight: its widget, the words on it, and its line's first words with its
    place in that line, from 1."""

    widget: Any
    words: str
    line: str = ""
    place: int = 1

    @property
    def full_name(self) -> str:
        """What names it among others of the same words, or with none."""
        return f"{self.line} > {self.words or self.place}" if self.line else self.words


def kind_of(widget: Any) -> str:
    return type(widget).__name__


def _is_shown(widget: Any) -> bool:
    return getattr(widget.layout, "display", None) != "none"


def _parts_in_sight(widget: Any) -> list[Any]:
    """What stands in a group and is in sight: of tabs, the open one's alone."""
    children = list(widget.children)
    if kind_of(widget) == "Tab":
        children = [children[widget.selected_index]]
    return [child for child in children if _is_shown(child)]


def controls_in_sight(widget: Any) -> list[Control]:
    """Each control a person could use now, from top to bottom."""
    if kind_of(widget) in CONTROLS:
        return [Control(widget, widget.description)]
    if kind_of(widget) not in (*GROUPS, "Tab"):
        return []
    parts, found = _parts_in_sight(widget), []
    for part in parts:
        found += controls_in_sight(part)
    if kind_of(widget) == "HBox" and _stand_in_a_line(parts):
        line = [each.words for each in found if each.words][:1]
        for place, each in enumerate(found, start=1):
            if line:
                each.line, each.place = line[0], place
    return found


def _stand_in_a_line(parts: list[Any]) -> bool:
    """Whether what stands in a group is controls side by side, not columns of them."""
    return bool(parts) and all(kind_of(part) in (*CONTROLS, "HBox", "HTML") for part in parts)


def control_named(widget: Any, name: str, kinds: tuple[str, ...]) -> Control:
    """The one control in sight that the words `name` tell, of these kinds: the words on it, or
    its line's and its own, with " #2" after them for the second such from the top."""
    words, _, which = name.partition(" #")
    if not which.isdigit():
        words, which = name, ""
    in_sight = [each for each in controls_in_sight(widget) if kind_of(each.widget) in kinds]
    found = [each for each in in_sight if words in (each.words, f"{each.words} (0)")]
    if not found:
        found = [each for each in in_sight if each.line and words in (
            each.full_name, f"{each.line} > {each.place}")]
    if which:
        found = found[int(which) - 1:int(which)]
    if not found:
        raise CannotDo(f"There is no {_kinds_in_words(kinds)} that says {name!r} in sight.")
    if len(found) > 1:
        raise CannotDo(f"{len(found)} here say {name!r}. Say which: {_told_apart(found)}.")
    if getattr(found[0].widget, "disabled", False):
        raise CannotDo(f"{name!r} is greyed out: it can't be used now.")
    return found[0]


def _told_apart(controls: list[Control]) -> str:
    """The name of each of several controls of the same words: by its line where that tells
    them apart, else by its number from the top."""
    names = [each.full_name for each in controls]
    if len(set(names)) < len(names):
        names = [f"{controls[0].full_name} #{number}" for number in range(1, len(names) + 1)]
    return ", ".join(repr(name) for name in names)


def _kinds_in_words(kinds: tuple[str, ...]) -> str:
    words = {"Button": "button", "FileUpload": "button that takes a file",
             "Checkbox": "box to tick", "Dropdown": "list", "Text": "field",
             "Textarea": "field"}
    return " or ".join(dict.fromkeys(words[kind] for kind in kinds))


def choices_of(control: Control) -> list[str]:
    """The words of each choice a list offers, once it is opened."""
    return [words for words, _ in _options(control.widget)]


def _options(dropdown: Any) -> list[tuple[str, object]]:
    return [each if isinstance(each, tuple) else (str(each), each) for each in dropdown.options]


def _control_text(widget: Any) -> str:
    """One control as it looks: a button [Words], a box [x] words, a list words <chosen v>, and
    a field words |typed|."""
    kind, words = kind_of(widget), widget.description
    if kind == "Button":
        return f"[{words}{', greyed out' if widget.disabled else ''}]"
    if kind == "FileUpload":
        return f"[{words} ({len(widget.value)})]"
    if kind == "Checkbox":
        return f"[{'x' if widget.value else ' '}] {words}"
    if kind == "Dropdown":
        chosen = ""
        if widget.index is not None:
            chosen = choices_of(Control(widget, words))[widget.index]
        return f"{words} <{chosen} v>".strip()
    if widget.value:
        return f"{words} |{widget.value}|".strip()
    grey = f" (in grey: {widget.placeholder})" if widget.placeholder else ""
    return f"{words} |    |{grey}".strip()


def _field_lines(field: Any, is_whole: bool) -> list[str]:
    """A field of many lines: its words, then what is in it."""
    typed = field.value.split("\n")
    in_sight = typed if is_whole else typed[:LINES_IN_SIGHT]
    lines = [field.description, *(f"  | {line}" for line in in_sight)]
    if len(in_sight) < len(typed):
        lines.append(f"  (scroll for {len(typed) - len(in_sight)} more lines)")
    return lines


def _group_lines(widget: Any, is_whole: bool) -> list[str]:
    parts, lines, beside = _parts_in_sight(widget), [], []
    if kind_of(widget) != "HBox" or not _stand_in_a_line(parts):
        for part in parts:
            lines += screen_lines(part, is_whole)
        return lines
    for part in _in_a_line(parts):
        if kind_of(part) == "HTML":
            lines += [*_side_by_side(beside), *screen_lines(part, is_whole)]
            beside = []
        else:
            beside.append(part)
    return [*lines, *_side_by_side(beside)]


def _in_a_line(parts: list[Any]) -> Iterator[Any]:
    """The controls of a line, those of a line inside it among them."""
    for part in parts:
        if kind_of(part) == "HBox":
            yield from _in_a_line(_parts_in_sight(part))
        else:
            yield part


def _side_by_side(controls: list[Any]) -> list[str]:
    return ["   ".join(_control_text(each) for each in controls)] if controls else []


def screen_lines(widget: Any, is_whole: bool = True) -> list[str]:
    """What a widget shows, from top to bottom. Unless `is_whole`, a long table or field shows
    what is in sight before it is scrolled."""
    kind = kind_of(widget)
    if kind == "HTML":
        return html_lines(widget.value, is_whole)
    if kind == "Textarea":
        return _field_lines(widget, is_whole)
    if kind in CONTROLS:
        return [_control_text(widget)]
    if kind == "Tab":
        titles = [f"[{title}]" if at == widget.selected_index else title
                  for at, title in enumerate(widget.titles)]
        [part] = _parts_in_sight(widget)
        open_one = [f"  {line}" for line in screen_lines(part, is_whole)]
        return [f"Tabs: {' | '.join(titles)} (the one in brackets is open)", *open_one]
    if kind in GROUPS:
        return _group_lines(widget, is_whole)
    raise ValueError(f"usability_screen.py can't tell what a {kind} shows: teach it")


# --- What only pointing or unfolding shows ----------------------------------------------------


def _pages_in_sight(widget: Any) -> list[str]:
    if kind_of(widget) == "HTML":
        return [widget.value]
    if kind_of(widget) not in (*GROUPS, "Tab"):
        return []
    pages = []
    for part in _parts_in_sight(widget):
        pages += _pages_in_sight(part)
    return pages


def folded_lines(widget: Any, words: str) -> list[str]:
    """What a folded part in sight holds, by the words beside its ▸."""
    for page in _pages_in_sight(widget):
        folds = _page(SVG.sub("", page)).folds
        for fold, lines in folds.items():
            if words.strip(" :") == fold.strip(" :"):
                return lines
    raise CannotDo(f"There is no ▸ {words} in sight.")


def pointed_at(widget: Any, words: str) -> str:
    """What the mouse held over a box of a picture, by its first words, or over a control,
    shows."""
    for page in _pages_in_sight(widget):
        for svg in SVG.findall(page):
            for box in _boxes(ElementTree.fromstring(svg)):
                if words == box.words[0]:
                    return box.pointed_at
    return control_named(widget, words, CONTROLS).widget.tooltip or "Nothing more is shown."
