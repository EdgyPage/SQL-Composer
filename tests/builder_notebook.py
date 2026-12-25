"""Use SQL Builder as a person does in a notebook, with no notebook open (toolbox-9-build
tickets 64, 67 and 68): its controls are set and pressed here, and each control's own handler
does the rest.

`run_work` pastes tables, draws shapes, changes them, reads what is shown and saves the
workbook; `Shown` holds what the user would see. The seam is this:

- `sqlglot_composer.SQLBuilder()` holds a `drawing`, and the boxes a person sees, each an
  ipywidgets widget: `whole`, all of it; `picture`, the steps drawn; `tables`, the tables, from
  files or pasted; `panel`, the chosen shape's questions, its rows and its SQL; `hive`, the SQL
  of the result and its rows; and `note`, what the last thing pressed or opened has to say, or
  nothing. `redraw()` shows the drawing as it stands. It starts with the samples job_runs and
  jobs, which go when the first file is loaded and nothing is drawn on them.
- The picture, Undo and Redo stay on top, above the parts "Tables", "Steps", "SQL and rows" and
  "Save", each a tab's title or a heading.
- Each CSV of the Inputs folder, `inputs/` beside the notebook, has a checkbox named as the
  file: ticked, its table is loaded; unticked, it is taken off. "Folder of CSV files" is
  another folder to list, "Read the folder again" a button, and "Upload a CSV" puts a file in
  `inputs/`.
- "Save SQL", "Save as text", "Save as Excel" and "Save all" write to the Outputs folder,
  `outputs/`. Where a file is there already, one button shown, "Replace <each file's name>",
  replaces it; what is done in between takes that button away.
- `sqlglot_composer/sql_builder/drawing.py`'s `Drawing` is the state, and knows no controls:
  `sources`, each table's pasted text by its name; `lines`, each with its `name`, `start` and
  `shapes`; `start` and `shapes`, those of the line `shown`, a shape with its `kind` and
  `answers`; `database`; `names`, a table's real {"database", "table"}; `result`, the name of
  the line saved;
  `add_table(name, rows)`; `change_rows(name, rows)`; `put_in(kind, at=None)`;
  `answer(number, answers)`, which changes those answers of a shape; `workbook()`, the
  workbook's bytes; and `answered()`, what `builder_answers.answer` gives of the line shown, or
  None.
- "Table" chooses which pasted table "Its name", "Its rows" and the rest are of, "Add a table"
  chooses the one it adds, and "Shape" chooses a shape by its number, from 0, as a shape just
  added is chosen.
- A control is found by its name: its description, or its tooltip where its description says
  less, such as a checkbox "job_id" whose tooltip is "Group by job_id". `fill` and `run_work`
  hold every name.
"""

from __future__ import annotations

import contextlib
import copy
import datetime
import html
import re
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlglot_composer.sql_builder.workbooks.hive import hive_texts, workbook_hive
from sqlglot_composer.sql_builder.workbooks.reader import read_workbook

# A change a user can make to one formula in each. The corresponding Hive changes in 02's
# Total Row too, and stays exactly the same in 03's second final.
EDITS = {
    "01_formulas.xlsx": ("hours", "60", "120"),
    "02_summary_and_total_row.xlsx": ("failed", "FAILED", "SUCCESS"),
    "03_power_query.xlsx": ("hours", "60", "120"),
}

# Each shape's button, by its kind.
LABELS = {
    "pick": "Pick and rename", "new_column": "New column", "filter": "Filter",
    "group": "Group and total", "join": "Join", "stack": "Stack",
    "keep": "Keep the first rows of each group", "compare": "Compare with its group",
}
SAMPLES = ("job_runs", "jobs")
BLANK_TESTS = ("is blank", "is not blank")
COUNT_ROWS = "Count rows"
END_OF_A_LINE = re.compile(r"</(?:p|li|h\d|div|tr|pre|title)>|<br\s*/?>", re.IGNORECASE)


# --- Finding a control, and reading what is shown ---------------------------------------------


def shown_widgets(widget: Any) -> Iterator[Any]:
    """`widget` and each one inside it, but those that aren't shown."""
    if getattr(getattr(widget, "layout", None), "display", None) == "none":
        return
    yield widget
    for child in getattr(widget, "children", ()):
        yield from shown_widgets(child)


def names_of(widget: Any) -> list[str]:
    """What a control is called: its description and its tooltip."""
    return [name for name in (getattr(widget, "description", ""),
                              getattr(widget, "tooltip", "")) if name]


def controls(builder: Any, name: str) -> list[Any]:
    """Each control shown that is called `name`."""
    return [widget for widget in shown_widgets(builder.whole) if name in names_of(widget)]


def control(builder: Any, name: str) -> Any:
    """The one control shown that is called `name`."""
    found = controls(builder, name)
    known = sorted({each for widget in shown_widgets(builder.whole)
                    for each in names_of(widget)})
    assert len(found) == 1, f"{len(found)} controls are called {name!r}, of {known}"
    return found[0]


def set_to(builder: Any, name: str, value: object) -> None:
    """Type or choose `value` in the control called `name`."""
    found = control(builder, name)
    assert not getattr(found, "disabled", False), f"{name} is turned off"
    found.value = value


def press(builder: Any, name: str) -> None:
    button = control(builder, name)
    assert not button.disabled, f"{name} is turned off"
    button.click()


def words_of(widget: Any) -> str:
    """The text a person reads in `widget`, a line for each piece."""
    lines = []
    for each in shown_widgets(widget):
        lines.append(getattr(each, "description", "") or "")
        value = getattr(each, "value", "")
        if isinstance(value, str):
            is_markup = type(each).__name__.startswith("HTML")
            lines.append(plain_words(value) if is_markup else value)
    return "\n".join(line for line in lines if line)


def plain_words(markup: str) -> str:
    text = re.sub(r"<style.*?</style>", "", markup, flags=re.DOTALL | re.IGNORECASE)
    return html.unescape(re.sub(r"<[^>]+>", "", END_OF_A_LINE.sub("\n", text)))


def note_of(builder: Any) -> str:
    return words_of(builder.note).strip()


def markup_of(builder: Any) -> str:
    """The HTML of all that is shown, as the notebook is given it."""
    return "\n".join(widget.value for widget in shown_widgets(builder.whole)
                     if type(widget).__name__.startswith("HTML"))


# --- What a person does -----------------------------------------------------------------------


def new_builder(tables: dict[str, str]) -> Any:
    """SQL Builder with `tables` pasted in place of its samples, the first the start."""
    from sqlglot_composer import SQLBuilder

    builder = SQLBuilder()
    first, second = SAMPLES
    take_table_off(builder, second)
    (name, rows), *others = tables.items()
    rename_table(builder, first, name)
    paste(builder, name, rows)
    for name, rows in others:
        press(builder, "Add a table")
        set_to(builder, "Its name", name)
        set_to(builder, "Its rows", rows)
    return builder


def rename_table(builder: Any, name: str, renamed: str) -> None:
    set_to(builder, "Table", name)
    set_to(builder, "Its name", renamed)


def paste(builder: Any, name: str, rows: str) -> None:
    set_to(builder, "Table", name)
    set_to(builder, "Its rows", rows)


def take_table_off(builder: Any, name: str) -> None:
    set_to(builder, "Table", name)
    press(builder, "Take this table off")


def open_workbook(builder: Any, workbook: bytes) -> None:
    give_file(builder, "Open a Formula workbook", "opened.xlsx", workbook)


def give_file(builder: Any, name: str, file: str, content: bytes) -> None:
    """Choose a file on this computer in the upload control called `name`."""
    control(builder, name).value = ({
        "name": file, "type": "", "size": len(content), "content": memoryview(content),
        "last_modified": datetime.datetime(2026, 9, 24, tzinfo=datetime.UTC)},)


def choose_shape(builder: Any, number: int) -> None:
    set_to(builder, "Shape", number)


def put_in(builder: Any, at: int, label: str) -> None:
    """Add a shape before shape `at`, or at the end where that is how many there are."""
    set_to(builder, "Where it goes", at)
    press(builder, label)


def tick(builder: Any, starting: str, columns: list[str]) -> None:
    """Tick `columns` alone, in this order, of the checkboxes "<starting> <column>"."""
    ticked = [name for widget in shown_widgets(builder.panel)
              if getattr(widget, "value", None) is True
              for name in names_of(widget) if name.startswith(f"{starting} ")]
    for name in ticked:
        set_to(builder, name, False)
    for column in columns:
        set_to(builder, f"{starting} {column}", True)


def fill(builder: Any, kind: str, answers: dict[str, Any]) -> None:
    """Answer each question of the chosen shape, new and unchanged, in its panel."""
    FILL[kind](builder, answers)


def fill_pick(builder: Any, answers: dict[str, Any]) -> None:
    tick(builder, "Keep", answers["columns"])
    for column, name in answers["renames"].items():
        set_to(builder, f"New name of {column}", name)


def fill_new_column(builder: Any, answers: dict[str, Any]) -> None:
    set_to(builder, "The new column's name", answers["name"])
    set_to(builder, "Its formula", answers["formula"])


def fill_filter(builder: Any, answers: dict[str, Any]) -> None:
    fill_conditions(builder, answers["conditions"])


def fill_group(builder: Any, answers: dict[str, Any]) -> None:
    tick(builder, "Group by", answers["keys"])
    for number, total in enumerate(answers["totals"], start=1):
        if number > 1:
            press(builder, "Add a total")
        set_to(builder, f"Total {number}: kind", total["kind"])
        if total["kind"] != COUNT_ROWS:
            set_to(builder, f"Total {number}: column", total["column"])
        set_to(builder, f"Total {number}: name", total["name"])


def fill_join(builder: Any, answers: dict[str, Any]) -> None:
    set_to(builder, "Join the table", answers["other"])
    for number, (key, other_key) in enumerate(
            zip(answers["keys"], answers["other_keys"], strict=True), start=1):
        if number > 1:
            press(builder, "Add a pair to match")
        set_to(builder, f"Match {number}: column before", key)
        set_to(builder, f"Match {number}: other table's column", other_key)
    set_to(builder, "Keeping", answers["kind"])
    tick(builder, "Bring", answers["columns"])


def fill_stack(builder: Any, answers: dict[str, Any]) -> None:
    set_to(builder, "Stack the rows of the table", answers["other"])


def fill_keep(builder: Any, answers: dict[str, Any]) -> None:
    tick(builder, "Group by", answers["keys"])
    fill_order(builder, answers["order"])
    set_to(builder, "How many rows", answers["count"])
    if answers["number"]["keeps"]:
        set_to(builder, "Add this column", True)
        set_to(builder, "The row number's name", answers["number"]["name"])


def fill_compare(builder: Any, answers: dict[str, Any]) -> None:
    comparison = answers["comparison"]
    set_to(builder, "What it holds", comparison)
    set_to(builder, "The new column's name", answers["name"])
    tick(builder, "Group by", answers["keys"])
    if comparison in ("running total", "group's total"):
        set_to(builder, "Add up the column", answers["column"])
    if comparison != "group's total":
        fill_order(builder, answers["order"])


FILL = {"pick": fill_pick, "new_column": fill_new_column, "filter": fill_filter,
        "group": fill_group, "join": fill_join, "stack": fill_stack, "keep": fill_keep,
        "compare": fill_compare}


def fill_order(builder: Any, order: list[dict[str, str]]) -> None:
    for number, each in enumerate(order, start=1):
        if number > 1:
            press(builder, "Add a column to order by")
        set_to(builder, f"Order {number}: column", each["column"])
        set_to(builder, f"Order {number}: direction", each["direction"])


def fill_conditions(builder: Any, conditions: dict[str, Any]) -> None:
    """A new Filter has condition 1, and a new group two: 2.1 and 2.2 in group 2. The first
    item drawn is a condition."""
    set_to(builder, "Which conditions", conditions["match"])
    for number, item in enumerate(conditions["items"], start=1):
        if "items" not in item:
            if number > 1:
                press(builder, "Add a condition")
            fill_condition(builder, str(number), item)
            continue
        press(builder, "Add a group of conditions")
        for place, condition in enumerate(item["items"], start=1):
            if place > 2:
                press(builder, f"Add a condition to group {number}")
            fill_condition(builder, f"{number}.{place}", condition)


def fill_condition(builder: Any, place: str, condition: dict[str, str]) -> None:
    set_to(builder, f"Condition {place}: column", condition["column"])
    set_to(builder, f"Condition {place}: comparison", condition["comparison"])
    if condition["comparison"] in BLANK_TESTS:
        return
    set_to(builder, f"Condition {place}: compare with", condition["with"])
    if condition["with"] == "value":
        set_to(builder, f"Condition {place}: value", condition["value"])
    else:
        set_to(builder, f"Condition {place}: other column", condition["other"])


# --- A whole piece of work, and what is shown after it ----------------------------------------


@dataclass
class Shown:
    """What SQL Builder shows once the user has saved, and the workbook it saved."""

    message: str  # what it said to the save
    renamed: str  # what it said to a table's new name
    opened: str  # what it said of the file opened
    final: str  # the name of the table to save
    tables: list[str]  # each pasted table's name
    stays: dict[str, str]  # why each table to take off stays, or "" where it went
    shapes: list[dict[str, Any]]  # each shape's answers
    kinds: list[str]  # each shape's kind
    said: list[str]  # why each act couldn't be done, or "" where it was
    picture: str  # the steps drawn, as HTML
    needs: list[str]  # each line saying what a table or a shape still needs
    hive: str  # what is shown beside the Hive of the result, or why there is none
    panels: list[str]  # what the panel shows of each shape, its rows among it
    copied: tuple[str, str]  # the Hive to copy, and the same with LIMIT 100
    answer: dict[str, Any] | None  # the Toolbox's answer it shows, or None for none
    saved: bytes | None = field(repr=False)  # the workbook's file, or None if none was saved

    @property
    def workbook(self) -> bytes:
        """The workbook's file, which must have been saved."""
        assert self.saved is not None, [self.message, self.opened, *self.needs]
        return self.saved


@dataclass
class Work:
    """What the user does: opens a workbook, or pastes tables and draws shapes; then changes
    formulas, cells and tables' names."""

    sources: dict[str, str] = field(default_factory=dict)  # each table's pasted rows
    shapes: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    final: str = "result"
    opened: bytes | None = None
    # A New column's or a pasted table's name, the text to find in its formula or its rows, and
    # the text typed in its place.
    formulas: list[tuple[str, str, str]] = field(default_factory=list)
    cells: list[tuple[str, str, str]] = field(default_factory=list)
    renames: dict[str, str] = field(default_factory=dict)  # a table's new name
    database: str = "ops"  # the one database typed for every table to start with
    # A pasted table's real database and name, where they are typed: {"database", "table"}.
    names: dict[str, dict[str, str]] = field(default_factory=dict)
    taken_off: list[str] = field(default_factory=list)  # each table taken off, if it can be
    added: list[str] = field(default_factory=list)  # the kind of each shape added at the end
    # What the user does after that, each as `act` names it, such as ("move", 1, "Move up").
    acts: list[tuple[Any, ...]] = field(default_factory=list)
    # Whether each shape is drawn in its panel, question by question. Otherwise the drawing is
    # given the shapes' answers whole, as most tests ask only what comes of them.
    by_hand: bool = False


# What each piece of work showed, so none is done twice.
DONE: dict[str, Shown] = {}


def run_work(work: Work) -> Shown:
    """Do `work`, save it, and give what is shown."""
    key = repr(work)
    if key not in DONE:
        with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
            DONE[key] = shown_after(work, Path(folder))
    return copy.deepcopy(DONE[key])


def shown_after(work: Work, folder: Path) -> Shown:
    if work.opened:
        from sqlglot_composer import SQLBuilder

        builder = SQLBuilder()
        open_workbook(builder, work.opened)
    else:
        builder = new_builder(work.sources)
        draw(builder, work)
        set_to(builder, "The table you save is called", work.final)
    opened = note_of(builder)
    drawing = builder.drawing
    for name, old, new in work.formulas:
        number = next(number for number, shape in enumerate(drawing.shapes)
                      if shape.answers.get("name") == name)
        formula = drawing.shapes[number].answers["formula"].replace(old, new)
        drawing.answer(number, {"formula": formula})
    for name, old, new in work.cells:
        drawing.change_rows(name, drawing.sources[name].replace(old, new))
    builder.redraw()
    set_to(builder, "The database they are in", work.database)
    for name, real in work.names.items():
        set_to(builder, "Table", name)
        set_to(builder, "Its database, if another", real.get("database", ""))
        set_to(builder, "Its name there, if another", real.get("table", ""))
    renamed = ""
    for name, new_name in work.renames.items():
        rename_table(builder, name, new_name)
        renamed = note_of(builder)
    stays = {}
    for name in work.taken_off:
        take_table_off(builder, name)
        stays[name] = note_of(builder)
    for kind in work.added:
        press(builder, LABELS[kind])
    said = []
    for each in work.acts:
        act(builder, *each)
        said.append(note_of(builder))
    return what_is_shown(builder, folder, opened=opened, renamed=renamed, stays=stays,
                         said=said)


def draw(builder: Any, work: Work) -> None:
    for number, (kind, answers) in enumerate(work.shapes):
        if work.by_hand:
            press(builder, LABELS[kind])
            choose_shape(builder, number)
            fill(builder, kind, answers)
        else:
            builder.drawing.put_in(kind)
            builder.drawing.answer(number, copy.deepcopy(answers))
    builder.redraw()


def act(builder: Any, does: str, *details: Any) -> None:
    """One act of the user's, each but "answer" by a control. ACTS names those of the whole
    drawing; each other is of a shape, chosen first: "press", a button of its panel, such as
    "Move up"; "set", an answer chosen or typed at once; "type", one typed a letter at a
    time; and "out", the shape taken out."""
    if does in ACTS:
        ACTS[does](builder, *details)
        return
    number, *asked = details
    choose_shape(builder, number)
    if does == "type":
        name, text = asked
        for length in range(1, len(text) + 1):
            set_to(builder, name, text[:length])
        return
    of_a_shape = {"press": press, "set": set_to, "out": take_shape_out}
    of_a_shape[does](builder, *asked)


def take_shape_out(builder: Any) -> None:
    press(builder, "Take this shape out")


def answer_whole(builder: Any, number: int, answers: dict[str, Any]) -> None:
    builder.drawing.answer(number, copy.deepcopy(answers))
    builder.redraw()


ACTS = {"undo": lambda builder: press(builder, "Undo"),
        "redo": lambda builder: press(builder, "Redo"),
        "put": put_in, "paste": paste, "off": take_table_off, "answer": answer_whole}


def what_is_shown(builder: Any, folder: Path, **earlier: Any) -> Shown:
    drawing = builder.drawing
    panels = []
    for number in range(len(drawing.shapes)):
        choose_shape(builder, number)
        panels.append(words_of(builder.panel))
    needs = [html.unescape(title) for title in
             re.findall(r"<title>(.*?)</title>", builder.picture.value, re.DOTALL)]
    for name in drawing.sources:
        set_to(builder, "Table", name)
        needs += words_of(builder.tables).split("\n")
    hive_shown = words_of(builder.hive)
    copied = []
    for limited in (False, True):
        set_to(builder, "With LIMIT 100", limited)
        copied.append(control(builder, "The SQL").value)
    press(builder, "Save as Excel")
    files = list(folder.glob("outputs/*.xlsx"))
    assert len(files) <= 1, files
    return Shown(
        message=note_of(builder), final=drawing.result, tables=list(drawing.sources),
        shapes=[copy.deepcopy(shape.answers) for shape in drawing.shapes],
        kinds=[shape.kind for shape in drawing.shapes], picture=builder.picture.value,
        needs=[line for line in needs if "still needs" in line.lower()], hive=hive_shown,
        panels=panels, copied=(copied[0], copied[1]), answer=drawing.answered(),
        saved=files[0].read_bytes() if files else None, **earlier)


# --- Shapes, as the tests write them ----------------------------------------------------------


def with_value(column: str, comparison: str, value: str) -> dict[str, object]:
    """A Filter's condition of a column and a value typed."""
    return {"column": column, "comparison": comparison, "with": "value", "value": value,
            "other": ""}


def with_column(column: str, comparison: str, other: str) -> dict[str, object]:
    """A Filter's condition of two columns."""
    return {"column": column, "comparison": comparison, "with": "column", "value": "",
            "other": other}


def blank(column: str, is_blank: bool = True) -> dict[str, object]:
    """A Filter's condition that a column is blank, or isn't."""
    return with_value(column, "is blank" if is_blank else "is not blank", "")


def inside(*conditions: dict[str, object]) -> dict[str, object]:
    """A group of conditions inside a Filter's."""
    return {"items": list(conditions)}


def keeping(match: str, *items: dict[str, object]) -> tuple[str, dict[str, object]]:
    """A Filter that keeps the rows where "all" or "any" of its conditions are true."""
    return "filter", {"conditions": {"match": match, "items": list(items)}}


def grouped(keys: list[str], *totals: tuple[str, str, str]) -> tuple[str, dict[str, object]]:
    """A Group and total, each total its name, its kind and its column."""
    return "group", {"keys": keys, "totals": [
        {"name": name, "kind": kind, "column": column} for name, kind, column in totals]}


def ordered(*columns: tuple[str, str]) -> list[dict[str, str]]:
    """What orders the rows of a group: each column with "descending" or "ascending"."""
    return [{"column": column, "direction": direction} for column, direction in columns]


def keeping_first(count: int, keys: list[str], *order: tuple[str, str], number: str = ""
                  ) -> tuple[str, dict[str, object]]:
    """A Keep of each group's first `count` rows, each row's number a column where `number`
    names it."""
    return "keep", {"keys": keys, "order": ordered(*order), "count": str(count),
                    "number": {"name": number or "n", "keeps": number != ""}}


def compared(name: str, comparison: str, keys: list[str], *order: tuple[str, str],
             column: str = "") -> tuple[str, dict[str, object]]:
    """A Compare with its group, such as a "running total" of `column`."""
    return "compare", {"name": name, "comparison": comparison, "keys": keys, "column": column,
                       "order": ordered(*order) or ordered(("", "ascending"))}


def hive(data: bytes) -> dict[str, str]:
    """The conversion's Hive of each table a workbook makes."""
    return hive_texts(workbook_hive(read_workbook(data), database="ops"))
