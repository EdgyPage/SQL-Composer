"""SQL Builder as a cell shows it: a notebook's own controls, ipywidgets', drawn from a
`Drawing` (toolbox-9-build ticket 64; ADR 0019).

Each control's handler changes the drawing, or asks the warehouse through your `query`, and then
`redraw()` shows the drawing as it stands: no control holds an answer of its own. Nothing is
sent to the warehouse until you press a button, and then only a DESCRIBE or a SELECT with a
LIMIT. Without ipywidgets, or in a notebook that shows no controls, one line says what to ask
for.
"""

from __future__ import annotations

import contextlib
import copy
import functools
import html
import io
import tempfile
from collections.abc import Callable
from pathlib import Path

import pandas as pd

try:
    import ipywidgets as widgets
except ImportError:  # a user may have none: SQLBuilder says what to ask for
    widgets = None

from ..core.shared import split_table_name
from ..project_log import enclosing_project_folder
from ..project_shared import is_a_table_name
from ..workbooks import builder_answers, formulas, power_query
from . import steps
from .drawing import CannotDraw, Drawing, new_condition, new_order
from .pasted import rows_read, unused_name
from .picture import (
    NO_TABLE, paragraph, picture_html, result_html, rows_html, said_html, shown_html,
    style_html,
)

ASK_FOR_IPYWIDGETS = (
    "SQL Builder needs this notebook to show controls, which the Python package ipywidgets "
    "gives: ask your workspace's owner to install ipywidgets and turn on notebook widgets.")
# How each slot's checkboxes are named, by the shape's kind and the slot, before the column.
TICKED = {("pick", "columns"): "Keep", ("group", "keys"): "Group by",
          ("join", "columns"): "Bring", ("keep", "keys"): "Group by",
          ("compare", "keys"): "Group by"}
MATCH_WORDS = {"all": "all of these are true (and)", "any": "any of these is true (or)"}
COMPARED_WORDS = {"value": "this value", "column": "the column"}
CONDITIONS_HELP = (
    "Type text as it is, with no quotes: FAILED. Only digits that are text, such as 007, take "
    "double quotes. Give one value to a condition: for FAILED or RETRY, add a condition for "
    "each and choose any. For a and (b or c), choose all, press “Add a group of conditions”, "
    "and put b and c in it. <> keeps the rows whose column is blank too: to leave those out, "
    "add a condition, is not blank.")
GONE = " (not there now)"  # after a chosen column that isn't among the choices any more
HELP = (
    "Paste a few rows of each table, as CSV or as copied from Excel, its column names on the "
    "first line. job_runs and jobs are samples: put your own names and rows in their place.",
    "Add a shape for each step, such as a Filter. Each reads the rows of the one before it. "
    "Choose a shape at Shape to answer its questions and to see its rows and its Hive.",
    "For the latest run of each job, add “Keep the first rows of each group”: tick job_id, "
    "order by the day, newest first, and keep 1 row. If a job can have two runs on one day, "
    "press “Add a column to order by” and choose run_id, so the same row is kept each time. "
    "Its Hive numbers each group's rows, as n, in a query in brackets, then keeps the first.",
    "“Compare with its group” keeps every row and adds a column: a running total, a rank, a "
    "row number or the group's total.",
    "Type the database your tables are in, then copy the Hive and run it. A line on top of it "
    "that starts with -- says what to put right first. A name after WITH, such as result_1 or "
    "one of your tables' own names, holds the rows up to one of your earlier shapes.",
    "The rows shown are what the Hive gives on the rows pasted. ? is a value SQL Builder can't "
    "work out, with why below the rows.",
    "Close the notebook, and what you haven't saved is gone. Save the Formula workbook to open "
    "it here again.",
)


class SQLBuilder:
    """Draw a query as steps in a notebook, and copy its Hive.

    In a cell of its own, run

    >>> SQLBuilder()
    <SQL Builder: a notebook shows its controls here>

    Paste a few rows of each table, add a shape for each step, such as a Filter, a Join or a
    Group and total, and answer its questions. After each step you see its rows, worked out on
    the rows you pasted, and its Hive. Copy the Hive from the box The Hive. With the database
    ops typed, a Group and total of the sample job_runs, by job_id, gives:

        SELECT
          job_id,
          SUM(duration_mins) AS total
        FROM ops.job_runs
        GROUP BY
          job_id

    Give it your query function, which warehouse.py holds in a Project, and it can read a table
    for you and run the result:

    >>> SQLBuilder(query=query)
    <SQL Builder: a notebook shows its controls here>

    It calls query only when you press a button, and only to read: a DESCRIBE, or a SELECT with
    a LIMIT. In a Project's notebook, "Save as a table" writes the drawing as a Saved table's
    files, as onboarding.convert_workbook does.

    The controls are the notebook's own, from the package ipywidgets. Without it, the cell shows
    one line that says what to ask for.
    """

    def __init__(self, query: Callable[[str], pd.DataFrame] | None = None) -> None:
        self.drawing = Drawing()
        for name, rows in steps.SAMPLES:
            self.drawing.add_table(name, rows)
        self.drawing.forget_changes()
        self._query = query
        self._table_shown = ""  # the pasted table whose fields are shown
        self._project = enclosing_project_folder(Path.cwd())
        self._chosen: int | None = None  # the shape whose panel is open
        self._goes_at: int | None = None  # where a shape added goes, or None for the end
        self._last_run: tuple[str, str] = ("", "")  # the Hive last run, and its rows as HTML
        # The bytes of each workbook saved here, by its path, so no other file is written over.
        self._saved: dict[Path, bytes] = {}
        self._is_showing = False
        if widgets is not None:
            self._make_controls()
            self.redraw()

    def __repr__(self) -> str:
        """What Python shows where no notebook does: the same text on each run."""
        return "<SQL Builder: a notebook shows its controls here>"

    def _repr_mimebundle_(self, **kwargs: object) -> dict[str, object]:
        """What a cell shows: the controls, or, where it can't show them, what to ask for."""
        shown = {} if widgets is None else dict(self.whole._repr_mimebundle_(**kwargs))
        return shown | {"text/plain": ASK_FOR_IPYWIDGETS}

    # --- The controls that stay ---------------------------------------------------------------

    def _make_controls(self) -> None:
        self.note, self.picture = widgets.HTML(), widgets.HTML()
        self._make_table_controls()
        self._make_shape_controls()
        self._make_hive_controls()
        opener = widgets.FileUpload(accept=".xlsx", description="Open a Formula workbook",
                                    layout=widgets.Layout(width="auto"))
        self._on_change(opener, self._open_workbook)
        final = [self._final, self._button("Save the Formula workbook", self._save)]
        if self._project is not None:
            final.append(self._button("Save as a table", self._save_as_a_table))
        # The one note stands in each part, so it is seen where the button pressed is.
        self.whole = widgets.VBox([
            widgets.HTML(style_html() + shown_html("<h2>SQL Builder</h2>", _help_html())),
            self.picture, widgets.HBox([
                self._button("Undo", self.drawing.undo),
                self._button("Redo", self.drawing.redo)]), self.note,
            _heading("1. Your tables"), self.tables,
            _heading("2. Your steps"), self._start, self._goes, self._add_buttons,
            self.note, self._shape, self.panel,
            _heading("3. The Hive"), self.hive,
            _heading("4. Keep it"), _line(final), self.note,
            widgets.HTML(shown_html(paragraph(
                "Opening a workbook replaces the tables and shapes here. Undo brings them "
                "back.", "muted"))), _line([opener])])

    def _make_table_controls(self) -> None:
        """The tables pasted: one database for all, then the chosen table's fields."""
        self._database = self._text("The database they are in", self._set_database,
                                    placeholder="such as ops")
        self._table = self._choice("Table", self._choose_table)
        self._table_name = self._text("Its name", self._rename_table)
        self._table_rows = widgets.Textarea(
            description="Its rows", continuous_update=False, style=_label_style(),
            layout=widgets.Layout(width="95%", height="130px"))
        self._on_change(self._table_rows, self._change_rows)
        self._table_needs = widgets.HTML()
        self._real_database = self._text(
            "Its database, if another", functools.partial(self._set_real_name, "database"))
        self._real_name = self._text(
            "Its name there, if another", functools.partial(self._set_real_name, "table"))
        buttons = [self._button("Take this table off", self._take_table_off),
                   self._button("Add a table", self._add_table)]
        reading = []
        if self._query is not None:
            self._to_read = widgets.Text(
                description="Table to read", placeholder="ops.job_runs", style=_label_style(),
                continuous_update=False)
            reading = [_line([self._to_read,
                              self._button("Read this table", self._read_table)])]
        self.tables = widgets.VBox([
            self._database, *reading, _line([self._table, *buttons]), self._table_name,
            self._table_rows, self._table_needs,
            _line([self._real_database, self._real_name])])

    def _make_shape_controls(self) -> None:
        self._start = self._choice("Start from", self.drawing.start_from)
        self._goes = self._choice("Where it goes", self._choose_place)
        self._add_buttons = _line([
            self._button(step.label, functools.partial(self._put_in, step.kind))
            for step in steps.STEPS])
        self._shape = self._choice("Shape", self._choose_shape)
        self._heading = widgets.HTML()
        self._questions = widgets.VBox([])
        self._up = self._button("Move up", functools.partial(self._move, -1))
        self._down = self._button("Move down", functools.partial(self._move, 1))
        self._moves = _line([
            self._up, self._down, self._button("Take this shape out", self._take_out)])
        self._after = widgets.HTML()
        self.panel = widgets.VBox([self._heading, self._questions, self._moves, self._after])

    def _make_hive_controls(self) -> None:
        self._limited = widgets.Checkbox(
            description=f"With LIMIT {builder_answers.ROWS_TO_EXPLORE}", indent=False)
        self._on_change(self._limited, _nothing_more)
        self._hive_text = widgets.Textarea(
            description="The Hive", style=_label_style(),
            layout=widgets.Layout(width="95%", height="260px"))
        self._hive_rows = widgets.HTML()
        self._final = self._text("The table you save is called", self._name_final)
        shown = [self._limited, self._hive_text, self._hive_rows]
        if self._query is not None:
            self._last_run_rows = widgets.HTML()
            shown += [self._button("Run the Hive", self._run), self._last_run_rows]
        self.hive = widgets.VBox(shown)

    # --- Making a control ---------------------------------------------------------------------

    def _do(self, act: Callable[..., None], *given: object) -> None:
        """Do what a control asks, say why where it can't be done, and show the drawing."""
        if self._is_showing:
            return  # redraw() set the control, not the user
        self.note.value = ""
        try:
            act(*given)
        except CannotDraw as why:
            self._say_not_done(str(why))
        self.redraw()

    def _say_done(self, text: str) -> None:
        """Say what the last thing pressed did."""
        self.note.value = said_html(_lines_said(text), is_done=True)

    def _say_not_done(self, *texts: str) -> None:
        """Say why the last thing pressed or typed wasn't done."""
        self.note.value = said_html(_lines_said(*texts), is_done=False)

    def _on_change(self, control: widgets.Widget, act: Callable[[object], None]) -> None:
        def changed(change: dict[str, object]) -> None:
            self._do(act, change["new"])
        control.observe(changed, names="value")

    def _button(self, label: str, act: Callable[[], None]) -> widgets.Button:
        def pressed(button: widgets.Button) -> None:
            self._do(act)
        button = widgets.Button(description=label, layout=widgets.Layout(width="auto"))
        button.on_click(pressed)
        return button

    def _text(self, label: str, act: Callable[[str], None], value: str = "", tooltip: str = "",
              placeholder: str = "", width: str = "360px") -> widgets.Text:
        """A field to type in, called `label`, or `tooltip` where the label says less."""
        field = widgets.Text(value=value, description=label, placeholder=placeholder,
                             tooltip=tooltip or label, continuous_update=False,
                             style=_label_style(), layout=widgets.Layout(width=width))
        self._on_change(field, act)
        return field

    def _choice(self, label: str, act: Callable[..., None],
                choices: list[tuple[str, object]] | None = None, chosen: object = None,
                tooltip: str = "") -> widgets.Dropdown:
        """A list to choose from, each choice its words and its value. A value chosen that is no
        choice any more is shown, and said to be gone."""
        choices = list(choices or [])
        offered = [value for _, value in choices]
        if chosen == "" and "" not in offered:
            chosen = None
        if chosen is not None and chosen not in offered:
            choices.append((f"{chosen}{GONE}", chosen))
        field = widgets.Dropdown(options=choices, value=chosen, description=label,
                                 tooltip=tooltip or label, style=_label_style(),
                                 layout=widgets.Layout(width="max-content", max_width="100%"))
        self._on_change(field, act)
        return field

    # --- What each control does ---------------------------------------------------------------

    def _set_database(self, typed: str) -> None:
        self.drawing.database = typed.strip()
        self.drawing.remember("the database")

    def _name_final(self, typed: str) -> None:
        self.drawing.final = typed.strip()
        self.drawing.remember("the table saved")

    def _choose_table(self, name: str) -> None:
        self._table_shown = name

    def _rename_table(self, typed: str) -> None:
        name, renamed = self._table_shown, typed.strip()
        if renamed != name:
            self.drawing.rename_table(name, renamed)
            self._table_shown = renamed

    def _change_rows(self, rows: str) -> None:
        self.drawing.change_rows(self._table_shown, rows)

    def _set_real_name(self, part: str, typed: str) -> None:
        self.drawing.set_real_name(self._table_shown, part, typed.strip())

    def _take_table_off(self) -> None:
        self.drawing.take_table_off(self._table_shown)

    def _add_table(self) -> None:
        name = f"table_{len(self.drawing.sources) + 1}"
        self._table_shown = unused_name(name, self.drawing.sources)
        self.drawing.add_table(self._table_shown, "column_a,column_b\n")

    def _choose_place(self, at: int) -> None:
        self._goes_at = at

    def _put_in(self, kind: str) -> None:
        at = self._goes.value
        self.drawing.put_in(kind, at)
        self._chosen, self._goes_at = at, None

    def _choose_shape(self, number: int) -> None:
        self._chosen = number

    def _move(self, step: int) -> None:
        self._chosen = self.drawing.move(self._chosen, step)

    def _take_out(self) -> None:
        self.drawing.take_out(self._chosen)
        self._chosen = self._goes_at = None

    def _answer(self, slot: str, field: str, value: object) -> None:
        """Answer a question of the chosen shape; `field` names the field typed in, if any."""
        self.drawing.answer(self._chosen, {slot: value}, typed_in=field)

    def _answer_part(self, slot: str, path: tuple[str | int, ...], field: str, value: object
                     ) -> None:
        """Answer one part of a slot of several, such as ("items", 0, "value") of a Filter's
        conditions."""
        answer = copy.deepcopy(self.drawing.shapes[self._chosen].answers[slot])
        part = answer
        for step in path[:-1]:
            part = part[step]
        part[path[-1]] = value
        self._answer(slot, field, answer)

    def _add_part(self, slot: str, path: tuple[str | int, ...], added: object) -> None:
        """Add an item to a slot, at the list `path` leads to in it."""
        answer = copy.deepcopy(self.drawing.shapes[self._chosen].answers[slot])
        part = answer
        for step in path:
            part = part[step]
        part.append(copy.deepcopy(added))
        self._answer(slot, "", answer)

    def _take_part_out(self, slot: str, number: int) -> None:
        """Take an item out of a slot that is a list."""
        items = list(self.drawing.shapes[self._chosen].answers[slot])
        del items[number]
        self._answer(slot, "", items)

    def _take_condition_out(self, item: int, inside: int | None) -> None:
        """Take a condition out of a Filter. A group goes with its last condition."""
        conditions = copy.deepcopy(self.drawing.shapes[self._chosen].answers["conditions"])
        items = conditions["items"]
        if inside is not None:
            del items[item]["items"][inside]
        if inside is None or not items[item]["items"]:
            del items[item]
        self._answer("conditions", "", conditions)

    # --- Files, and the warehouse -------------------------------------------------------------

    def _open_workbook(self, files: tuple[dict[str, object], ...]) -> None:
        if not files:
            return
        [file] = files
        try:
            notice = self.drawing.open_workbook(bytes(file["content"]))
        except CannotDraw as why:
            self._say_not_done(f"Could not open {file['name']}. {why} Your work is still "
                               "here.")
            return
        self._chosen = self._goes_at = None
        self._say_done(f"Opened {file['name']}. Choose a shape to change it. Saving builds a "
                       "new workbook from these steps and the Tables they use: it leaves out "
                       f"formatting, notes and unused sheets, so keep the original. {notice}")

    def _save(self) -> None:
        path = self._save_workbook()
        self._say_done(f"Saved {path.name} in this notebook's folder. Open it here again, or "
                       "convert it with onboarding.convert_workbook, as any Formula workbook.")

    def _save_workbook(self) -> Path:
        """Save the drawing in the notebook's folder, over no file but one saved here."""
        workbook = self.drawing.workbook()
        path = Path.cwd() / f"{self.drawing.final}.xlsx"
        if path.exists() and path.read_bytes() != self._saved.get(path):
            raise CannotDraw(f"{path.name} is in this folder already, and isn't as SQL Builder "
                             "saved it here, so it was left as it is. Give your table another "
                             "name, or move that file, then save again.")
        path.write_bytes(workbook)
        self._saved[path] = workbook
        return path

    def _save_as_a_table(self) -> None:
        """Write the drawing's Saved table into the Project, by convert_workbook, from the
        workbook as it stands."""
        # Not at the top: onboarding/ imports the Project's modules, which are read before this.
        from ..onboarding import convert_workbook

        workbook = self.drawing.workbook()
        self._check_ready_to_run()
        printed = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"{self.drawing.final}.xlsx"
            path.write_bytes(workbook)
            try:
                with contextlib.redirect_stdout(printed):
                    convert_workbook(path, database=self.drawing.database or "default",
                                     sources=self._real_sources(), query=self._query)
            except Exception as error:  # a refusal, or what the warehouse says: shown whole
                self._say_not_done(str(error))
                return
        self._say_done(printed.getvalue())

    def _real_sources(self) -> dict[str, str]:
        """Each table the drawing reads under another name in the database, as convert_workbook
        takes it: {"ops.runs": "raw.job_runs"}."""
        database = self.drawing.database or "default"
        sources = {}
        for name in self.drawing.tables_read():
            given = self.drawing.names.get(name, {})
            proposed = f"{database}.{name}".lower()
            real = f"{given.get('database') or database}.{given.get('table') or name}".lower()
            if real != proposed:
                sources[proposed] = real
        return sources

    def _check_ready_to_run(self) -> None:
        """Refuse to go on while the Hive still needs a name, such as its database."""
        why = self.drawing.why_not_saved()
        lines = []
        for result in self.drawing.finals().values():
            lines += result["to_put_right"]
        if why or lines:
            raise CannotDraw(why or " ".join(dict.fromkeys(lines)))
        if not self.drawing.finals():
            raise CannotDraw("There is no Hive yet: a shape needs a change first.")

    def _read_table(self) -> None:
        """Read a table's columns and first rows, in place of pasting them."""
        name = self._to_read.value.strip()
        if not is_a_table_name(name):
            raise CannotDraw("Type the table to read as database.table, such as ops.job_runs.")
        try:
            rows = rows_read(name, self._query)
        except Exception as error:  # whatever the warehouse says, the user sees it
            self._say_not_done(f"{name} couldn't be read.", str(error))
            return
        database, table = split_table_name(name)
        shown = unused_name(table, self.drawing.sources)
        self.drawing.add_table_read(shown, rows, {"database": database, "table": table})
        self._table_shown = shown
        self._say_done(f"Read {name}: its columns and first rows are here as {shown}.")

    def _run(self) -> None:
        """Run the Hive with a LIMIT, and show its rows."""
        self._check_ready_to_run()
        shown = []
        try:
            for name, result in self.drawing.finals().items():
                frame = self._query(result["limited"])
                columns = [[str(column), ""] for column in frame.columns]
                rows = [list(row) for row in frame.itertuples(index=False, name=None)]
                shown += [f"<h3>{html.escape(name)}, from your warehouse</h3>",
                          rows_html(columns, rows)]
        except Exception as error:  # whatever the warehouse says, the user sees it
            self._say_not_done("The Hive couldn't be run.", str(error))
            return
        self._last_run = (self.drawing.hive_to_copy(), shown_html(*shown))

    # --- Showing the drawing ------------------------------------------------------------------

    def redraw(self) -> None:
        """Show the drawing as it stands."""
        if widgets is None:
            return
        self.drawing.remember()
        if self._chosen is not None and self._chosen >= len(self.drawing.shapes):
            self._chosen = None
        self._is_showing = True
        try:
            self._show_tables()
            self._show_steps()
            self._show_panel()
            self._show_hive()
        finally:
            self._is_showing = False

    def _show_tables(self) -> None:
        drawing = self.drawing
        if self._table_shown not in drawing.sources:
            self._table_shown = list(drawing.sources)[0]
        name = self._table_shown
        _set_choices(self._table, [(each, each) for each in drawing.sources], name)
        self._table_name.value, self._table_rows.value = name, drawing.sources[name]
        real = drawing.names.get(name, {})
        self._real_database.value = real.get("database", "")
        self._real_database.placeholder = drawing.database or "the one above"
        self._real_name.value = real.get("table", "")
        self._real_name.placeholder = name
        self._database.value = drawing.database
        lines = [paragraph(f"Columns: {', '.join(drawing.table(name).columns)}", "muted")]
        lines += [paragraph(f"Still needs: {problem}", "problem")
                  for problem in drawing.table_problems(name)]
        self._table_needs.value = shown_html(*lines)

    def _show_steps(self) -> None:
        drawing = self.drawing
        numbers = range(len(drawing.shapes))
        self.picture.value = picture_html(drawing, self._chosen)
        _set_choices(self._start, [(name, name) for name in drawing.sources], drawing.start)
        places = [(f"Before {drawing.shape_in_words(at)}", at) for at in numbers]
        if self._goes_at is None or self._goes_at > len(numbers):
            self._goes_at = None
        _set_choices(self._goes, [*places, ("At the end", len(numbers))],
                     len(numbers) if self._goes_at is None else self._goes_at)
        _set_choices(self._shape, [(drawing.shape_in_words(at), at) for at in numbers],
                     self._chosen)

    def _show_panel(self) -> None:
        """The chosen shape's questions, asked again only where they changed, so a field typed
        in keeps its place; then what stands after it."""
        number = self._chosen
        self._moves.layout.display = "none" if number is None else ""
        if number is None:
            words = "Choose a shape to see its questions, its rows and its Hive."
            self._heading.value = shown_html(paragraph(words, "muted"))
            self._questions.children, self._after.value = (), ""
            return
        self._heading.value = shown_html(f"<h3>{self.drawing.shape_in_words(number)}</h3>")
        questions = self._shape_questions(number)
        if _visible_parts(questions) != _visible_parts(self._questions.children):
            self._questions.children = questions
        self._up.disabled = self.drawing.neighbour_of(number, -1) is None
        self._down.disabled = self.drawing.neighbour_of(number, 1) is None
        self._after.value = shown_html(*self._after_html(number))

    def _after_html(self, number: int) -> list[str]:
        """What stands after a shape: what it still needs, its rows, and the Hive up to there,
        which for the last shape is the Hive below."""
        drawing = self.drawing
        shown = [paragraph(line) for line in drawing.notes(number)]
        shown += [paragraph(f"Still needs: {problem}", "problem")
                  for problem in drawing.problems(number)]
        answer = drawing.result()
        shapes = answer["shapes"] if answer is not None else []
        if number < len(shapes):
            shown += ["<h3>The rows here</h3>", result_html(shapes[number])]
            if number < len(drawing.shapes) - 1 and not drawing.why_not_saved():
                shown += ["<h3>The Hive up to here</h3>", _block(shapes[number]["copy"])]
        written = drawing.written_in_workbook(number)
        if written:
            shown.append("<details><summary>What it writes into the workbook</summary>"
                         f"{_block(written)}</details>")
        return shown

    def _show_hive(self) -> None:
        drawing = self.drawing
        self._final.value = drawing.final
        self._hive_text.value = drawing.hive_to_copy(self._limited.value)
        why, shown = drawing.why_not_saved(), []
        if why:
            shown.append(paragraph(why))
        else:
            shown += [paragraph(line, "problem") for line in drawing.ties()]
            finals = drawing.finals()
            for name, result in finals.items():
                if len(finals) > 1:
                    shown.append(f"<h3>{html.escape(name)}</h3>")
                shown.append(result_html(result))
            if not finals:
                shown += [paragraph(line, "problem") for line in drawing.result()["refused"]]
        self._hive_rows.value = shown_html(*shown)
        if self._query is not None:
            hive, rows = self._last_run
            self._last_run_rows.value = rows if hive == drawing.hive_to_copy() else ""

    # --- A shape's questions ------------------------------------------------------------------

    def _shape_questions(self, number: int) -> list[widgets.Widget]:
        """The chosen shape's questions: one for each slot its step asks, its words above it."""
        shape, columns = self.drawing.shapes[number], self.drawing.columns_before(number)
        shown = []
        for slot, (asked, words) in steps.STEP_OF[shape.kind].slots.items():
            is_not_a_question = asked in (steps.ROWS_BEFORE, steps.OTHER_KEYS, steps.FILLED_IN)
            if is_not_a_question or not steps.is_slot_asked(shape.kind, shape.answers, slot):
                continue
            shown += [widgets.HTML(shown_html(paragraph(words, "muted"))),
                      *self._question_controls(asked, slot, columns)]
        return shown

    def _question_controls(self, asked: str, slot: str, columns: list[str]
                           ) -> list[widgets.Widget]:
        """One question's controls, by how its slot is asked."""
        shape = self.drawing.shapes[self._chosen]
        if asked in (steps.COLUMNS, steps.OTHER_COLUMNS):
            if asked == steps.OTHER_COLUMNS:
                columns = self.drawing.table(shape.answers["other"]).columns
            return self._checkboxes(slot, columns)
        questions = {
            steps.KEY_PAIRS: self._pair_controls,
            steps.CONDITIONS: self._condition_controls, steps.TOTALS: self._total_controls,
            steps.ORDER: self._order_controls, steps.NUMBER: self._number_controls,
            steps.RENAMES: self._rename_controls, steps.FORMULA: self._formula_controls}
        if asked in questions:
            return questions[asked](columns)
        if asked in (steps.NAME, steps.COUNT):
            name = "The new column's name" if asked == steps.NAME else "How many rows"
            return [self._text(name, functools.partial(self._answer, slot, name),
                               str(shape.answers[slot]))]
        tables = [(each, each) for each in self.drawing.sources]
        if shape.answers.get("other") == "":
            tables.insert(0, (NO_TABLE, ""))
        name, choices = {
            steps.OTHER_TABLE: ("Join the table" if shape.kind == "join"
                                else "Stack the rows of the table", tables),
            steps.JOIN_KIND: ("Keeping", [
                _words_first(kind, steps.JOIN_KIND_WORDS.get(kind, ""))
                for kind in power_query.JOIN_KINDS]),
            steps.COMPARISON: ("What it holds", [_worded(each.kind, each.words)
                                                 for each in steps.COMPARES]),
            steps.NUMBER_COLUMN: ("Add up the column", [(each, each) for each in columns]),
        }[asked]
        return [self._choice(name, functools.partial(self._answer, slot, ""), choices,
                             shape.answers[slot])]

    def _pair_controls(self, columns: list[str]) -> list[widgets.Widget]:
        """The columns a Join matches, a pair on each line: a column of the rows before, and the
        other table's that it equals. One pair always stays."""
        answers = self.drawing.shapes[self._chosen].answers
        others = self.drawing.table(answers["other"]).columns
        pairs = steps.key_pairs(answers)
        shown = []
        for at, (key, other_key) in enumerate(pairs):
            name = f"Match {at + 1}"
            line = [self._choice("then" if at else "where",
                                 functools.partial(self._answer_pair, at, 0),
                                 [(column, column) for column in columns], key,
                                 f"{name}: column before"),
                    self._choice("=", functools.partial(self._answer_pair, at, 1),
                                 [(column, column) for column in others], other_key,
                                 f"{name}: other table's column")]
            if at:
                line.append(self._button(f"Move match {at + 1} up",
                                         functools.partial(self._move_pair_up, at)))
            if len(pairs) > 1:
                line.append(self._button(f"Take match {at + 1} out",
                                         functools.partial(self._take_pair_out, at)))
            shown.append(_line(line))
        return [*shown, _line([self._button("Add a pair to match", self._add_pair)])]

    def _chosen_pairs(self) -> list[tuple[str, str]]:
        return steps.key_pairs(self.drawing.shapes[self._chosen].answers)

    def _answer_pairs(self, pairs: list[tuple[str, str]]) -> None:
        self.drawing.answer(self._chosen, {"keys": [key for key, _ in pairs],
                                           "other_keys": [other_key for _, other_key in pairs]})

    def _answer_pair(self, at: int, side: int, column: str) -> None:
        """Choose one side of pair `at`: 0 for the rows before, 1 for the other table."""
        pairs = self._chosen_pairs()
        key, other_key = pairs[at]
        pairs[at] = (key, column) if side else (column, other_key)
        self._answer_pairs(pairs)

    def _add_pair(self) -> None:
        self._answer_pairs([*self._chosen_pairs(), ("", "")])

    def _move_pair_up(self, at: int) -> None:
        pairs = self._chosen_pairs()
        pairs[at - 1], pairs[at] = pairs[at], pairs[at - 1]
        self._answer_pairs(pairs)

    def _take_pair_out(self, at: int) -> None:
        pairs = self._chosen_pairs()
        del pairs[at]
        self._answer_pairs(pairs)

    def _checkboxes(self, slot: str, columns: list[str]) -> list[widgets.Widget]:
        """A checkbox for each column, the answer the ones ticked, in the order ticked. One
        ticked that isn't there any more keeps its box, to be unticked."""
        shape = self.drawing.shapes[self._chosen]
        ticked = shape.answers[slot]
        boxes = []
        for column in dict.fromkeys([*columns, *ticked]):
            box = widgets.Checkbox(
                value=column in ticked, indent=False,
                description=column + ("" if column in columns else GONE),
                tooltip=f"{TICKED[shape.kind, slot]} {column}",
                layout=widgets.Layout(width="auto", margin="0 14px 0 0"))
            self._on_change(box, functools.partial(self._tick, slot, column))
            boxes.append(box)
        return [_line(boxes)]

    def _tick(self, slot: str, column: str, is_ticked: bool) -> None:
        ticked = [each for each in self.drawing.shapes[self._chosen].answers[slot]
                  if each != column]
        self._answer(slot, "", [*ticked, column] if is_ticked else ticked)

    def _rename_controls(self, columns: list[str]) -> list[widgets.Widget]:
        """A field for each column a Pick keeps, its new name, blank to keep its name."""
        answers = self.drawing.shapes[self._chosen].answers
        return [self._text(f"{column} as", functools.partial(self._rename_column, column),
                           answers["renames"].get(column, ""), f"New name of {column}", column)
                for column in answers["columns"]]

    def _rename_column(self, column: str, typed: str) -> None:
        renames = dict(self.drawing.shapes[self._chosen].answers["renames"])
        renames.pop(column, None)
        if typed.strip():
            renames[column] = typed.strip()
        self._answer("renames", f"New name of {column}", renames)

    def _formula_controls(self, columns: list[str]) -> list[widgets.Widget]:
        """A New column's formula, with what the conversion reads of Excel's, read now."""
        letters = ", ".join(excel for excel, _ in formulas.DATE_LETTERS)
        listed = paragraph(f"Of Excel's functions, {', '.join(sorted(formulas.FUNCTIONS))} "
                           "are converted. A date written as text takes the codes "
                           f"{letters} alone.")
        formula = self.drawing.shapes[self._chosen].answers["formula"]
        return [self._text("Its formula", functools.partial(self._answer, "formula",
                                                            "Its formula"),
                           str(formula), placeholder="[@duration_mins]/60", width="95%"),
                widgets.HTML(shown_html("<details><summary>What a formula may use: </summary>"
                                        f"{listed}</details>"))]

    def _condition_controls(self, columns: list[str]) -> list[widgets.Widget]:
        """A Filter's conditions, a line each, those of a group set in, with what adds one and
        takes one out. One condition always stays."""
        filtered = self.drawing.shapes[self._chosen].answers["conditions"]
        is_only_one = len(steps.conditions_of(filtered)) == 1
        added = functools.partial(self._add_part, "conditions")
        shown = [self._choice(
            "Which conditions", functools.partial(self._answer_part, "conditions", ("match",),
                                                  ""),
            [(words, match) for match, words in MATCH_WORDS.items()], filtered["match"])]
        for at, item in enumerate(filtered["items"]):
            if "items" not in item:
                shown.append(self._condition_line(item, columns, (at,), is_only_one))
                continue
            joined = MATCH_WORDS[steps.other_match(filtered["match"])]
            lines = [self._condition_line(each, columns, (at, inside), is_only_one)
                     for inside, each in enumerate(item["items"])]
            shown.append(widgets.VBox([
                widgets.HTML(shown_html(paragraph(f"Group {at + 1}: {joined}", "muted"))),
                *lines, _line([self._button(
                    f"Add a condition to group {at + 1}", functools.partial(
                        added, ("items", at, "items"), new_condition(columns)))])],
                layout=widgets.Layout(border_left="3px solid", padding="0 0 0 10px")))
        group = {"items": [new_condition(columns), new_condition(columns)]}
        return [*shown, _line([
            self._button("Add a condition", functools.partial(
                added, ("items",), new_condition(columns))),
            self._button("Add a group of conditions", functools.partial(
                added, ("items",), group))]),
            widgets.HTML(shown_html(paragraph(CONDITIONS_HELP, "muted")))]

    def _condition_line(self, condition: dict[str, str], columns: list[str],
                        at: tuple[int, ...], is_only_one: bool) -> widgets.Widget:
        """One condition's controls: its column, its comparison, and the value or the other
        column. `at` is its number, from 0, or its group's and its own in it."""
        place = f"Condition {'.'.join(str(number + 1) for number in at)}"
        path = ("items", at[0]) if len(at) == 1 else ("items", at[0], "items", at[1])

        def choice(part: str, choices: list[tuple[str, object]], words: str) -> widgets.Widget:
            return self._choice(
                place if part == "column" else "",
                functools.partial(self._answer_part, "conditions", (*path, part), ""), choices,
                condition[part], f"{place}: {words}")

        listed = [(column, column) for column in columns]
        tests = [*formulas.COMPARISONS, *builder_answers.BLANK_TESTS]
        shown = [choice("column", listed, "column"),
                 choice("comparison", [(test, test) for test in tests], "comparison")]
        if not steps.is_blank_test(condition):
            shown.append(choice("with", [(words, value) for value, words
                                         in COMPARED_WORDS.items()], "compare with"))
        if not steps.is_blank_test(condition) and condition["with"] == "column":
            shown.append(choice("other", listed, "other column"))
        elif not steps.is_blank_test(condition):
            shown.append(self._text(
                "", functools.partial(self._answer_part, "conditions", (*path, "value"),
                                      f"{place}: value"),
                condition["value"], f"{place}: value", width="160px"))
        if not is_only_one:
            inside = at[1] if len(at) > 1 else None
            shown.append(self._button(f"Take {place.lower()} out", functools.partial(
                self._take_condition_out, at[0], inside)))
        return _line(shown)

    def _total_controls(self, columns: list[str]) -> list[widgets.Widget]:
        """A Group's totals, a line each: its name, its kind and, but for a count of rows, its
        column."""
        totals = self.drawing.shapes[self._chosen].answers["totals"]
        offered = steps.totals_offered()
        shown = []
        for at, total in enumerate(totals):
            name = f"Total {at + 1}"
            part = functools.partial(self._answer_part, "totals")
            line = [self._text(name, functools.partial(part, (at, "name"), f"{name}: name"),
                               total["name"], f"{name}: name", width="220px"),
                    self._choice("is", functools.partial(part, (at, "kind"), ""),
                                 [_worded(each.kind, each.words)
                                  if each.kind in steps.COUNTS
                                  else _words_first(each.kind, each.words)
                                  for each in offered.values()],
                                 total["kind"], f"{name}: kind")]
            if offered[total["kind"]].reads_a_column:
                line.append(self._choice("of", functools.partial(part, (at, "column"), ""),
                                         [(column, column) for column in columns],
                                         total["column"], f"{name}: column"))
            if len(totals) > 1:
                line.append(self._button(f"Take total {at + 1} out", functools.partial(
                    self._take_part_out, "totals", at)))
            shown.append(_line(line))
        taken = [*columns, *(total["name"] for total in totals)]
        # A count of rows, which needs no answer.
        added = {"name": unused_name("total", taken), "kind": builder_answers.COUNT_ROWS,
                 "column": ""}
        return [*shown, _line([self._button("Add a total", functools.partial(
            self._add_part, "totals", (), added))])]

    def _order_controls(self, columns: list[str]) -> list[widgets.Widget]:
        """What orders the rows of a group: each column with its direction. A shape that takes
        several has a button for the next, which orders the rows that tie on those before
        it."""
        shape = self.drawing.shapes[self._chosen]
        shown = []
        for at, order in enumerate(steps.orders_of(shape.kind, shape.answers)):
            name = f"Order {at + 1}"
            part = functools.partial(self._answer_part, "order")
            line = [self._choice("then, for rows that tie, by" if at else "by",
                                 functools.partial(part, (at, "column"), ""),
                                 [(column, column) for column in columns], order["column"],
                                 f"{name}: column"),
                    self._choice("", functools.partial(part, (at, "direction"), ""),
                                 [(words, direction) for direction, words
                                  in steps.ORDER_WORDS.items()], order["direction"],
                                 f"{name}: direction")]
            if at:
                line.append(self._button(f"Take order {at + 1} out", functools.partial(
                    self._take_part_out, "order", at)))
            shown.append(_line(line))
        note = (f"A blank comes last with {steps.ORDER_WORDS['descending']}, and first with "
                f"{steps.ORDER_WORDS['ascending']}.")
        if steps.has_several_orders(shape.kind, shape.answers):
            shown.append(_line([self._button("Add a column to order by", functools.partial(
                self._add_part, "order", (), new_order()))]))
        if shape.kind == "compare":
            note = f"{note} {steps.COMPARE_OF[shape.answers['comparison']].note}"
        return [*shown, widgets.HTML(shown_html(paragraph(note, "muted")))]

    def _number_controls(self, columns: list[str]) -> list[widgets.Widget]:
        """A Keep's row number: taken out of the rows after it, unless its box is ticked, and
        its name."""
        number = self.drawing.shapes[self._chosen].answers["number"]
        box = widgets.Checkbox(value=number["keeps"], description="Add this column",
                               indent=False, layout=widgets.Layout(width="auto"))
        self._on_change(box, functools.partial(self._keep_number, columns))
        if not number["keeps"]:
            return [box]
        name = "The row number's name"
        return [box, self._text(name, functools.partial(
            self._answer_part, "number", ("name",), name), number["name"])]

    def _keep_number(self, columns: list[str], keeps: bool) -> None:
        name = unused_name("row_number", columns) if keeps else "n"
        self._answer("number", "", {"name": name, "keeps": keeps})


# --- What the controls are made of ------------------------------------------------------------


def _lines_said(*texts: str) -> list[str]:
    """Each line of these texts that says something."""
    return [line for line in "\n".join(texts).split("\n") if line.strip()]


def _nothing_more(value: object) -> None:
    """What a control does that only changes how the drawing is shown: redraw() reads it."""


def _label_style() -> dict[str, str]:
    """The style that shows a control's label whole."""
    return {"description_width": "initial"}


def _heading(words: str) -> widgets.HTML:
    return widgets.HTML(shown_html(f"<h2>{words}</h2>"))


def _line(controls: list[widgets.Widget]) -> widgets.HBox:
    """Controls side by side, going on below where there is no more room."""
    return widgets.HBox(controls, layout=widgets.Layout(flex_flow="row wrap",
                                                        align_items="center"))


def _worded(value: str, words: str) -> tuple[str, str]:
    """A choice of a list: its name with what it gives, and its value."""
    return (f"{value}: {words}" if words else value, value)


def _words_first(value: str, words: str) -> tuple[str, str]:
    """A choice whose name is Power Query's: what it gives, then the name, and its value."""
    return (f"{words} ({value})" if words else value, value)


def _set_choices(field: widgets.Dropdown, choices: list[tuple[str, object]], chosen: object
                 ) -> None:
    """Give a list its choices, where they changed, and the one chosen."""
    if list(field.options) != choices:
        field.options = choices
    if field.value != chosen:
        field.value = chosen


def _visible_parts(controls: list[widgets.Widget] | tuple[widgets.Widget, ...]
                   ) -> list[tuple[object, ...]]:
    """What a person sees of these controls, and of those inside them: the same twice where
    nothing was asked, or answered, otherwise."""
    seen = []
    for each in controls:
        seen.append((type(each).__name__, getattr(each, "description", ""),
                     getattr(each, "tooltip", ""), getattr(each, "options", ()),
                     getattr(each, "value", None), getattr(each, "placeholder", "")))
        seen += _visible_parts(getattr(each, "children", ()))
    return seen


def _block(text: str) -> str:
    """Text kept as it is written, such as Hive."""
    return f"<pre>{html.escape(text)}</pre>"


def _help_html() -> str:
    lines = "".join(paragraph(line) for line in HELP)
    return f"<details><summary>How SQL Builder works</summary>{lines}</details>"
