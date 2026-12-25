"""SQL Builder as a cell shows it: a notebook's own controls, ipywidgets', drawn from a
`Drawing` (toolbox-9-build tickets 64, 67 and 68; ADRs 0019 and 0020).

Each control's handler changes the drawing, or reads or writes a file, and then `redraw()` shows
the drawing as it stands: no control holds an answer of its own. It reads CSVs and workbooks, by
`files.py`, and writes to `inputs/` and `outputs/`, beside the notebook, alone, over no file
until a second press that names it. Nothing here reaches a warehouse or a Project. Without
ipywidgets, or in a notebook that shows no controls, one line says what to ask for.
"""

from __future__ import annotations

import copy
import functools
import html
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

try:
    import ipywidgets as widgets
except ImportError:  # a user may have none: SQLBuilder says what to ask for
    widgets = None

from .core.shared import counted, in_words, singular_or_plural
from .workbooks import builder_answers, formulas, power_query
from . import IS_ALONE, files, steps
from .drawing import CannotDraw, Drawing, new_condition, new_order
from .hive_panel import ReadPanel
from .hive_taken import WorkbookResult, take
from .pasted import is_plain, plain_name_for, renames_said, unused_name
from .saved_words import as_comments, words_of_result
from .picture import (
    NO_TABLE,
    paragraph,
    picture_html,
    result_html,
    said_html,
    shown_html,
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
    "At Tables, give a few rows of each table: tick a CSV file of the folder inputs, beside "
    "this notebook, or paste rows, as CSV or as copied from Excel, the column names on the "
    "first line. job_runs and jobs are samples, which go when you tick your first file.",
    "At Steps, add a step for each thing to do, such as a Filter. Each reads the rows of the "
    "one before it. Choose one at Step to answer its questions, with its rows beside them.",
    "For the latest run of each job, add “Keep the first rows of each group”: tick job_id, "
    "order by the day, newest first, and keep 1 row. If a job can have two runs on one day, "
    "press “Add a column to order by” and choose run_id, so the same row is kept each time. "
    "Its SQL numbers each group's rows, as n, in a query in brackets, then keeps the first.",
    "To work out two results and join them, press Add a line. Each line of steps has a name, "
    "and starts from a table or from another line; a Join or a Stack takes either. In the SQL "
    "a line is a query of its name after WITH. Choose the line to work on at Line, and the one "
    "to save at Save the line, under Save.",
    "“Compare with its group” keeps every row and adds a column: a running total, a rank, a "
    "row number or the group's total.",
    "At SQL and rows, read the whole query and its rows: the SQL is Hive's. A line on top of "
    "it that starts with -- says what to put right first. A name after WITH that is none of "
    "your lines', such as result_1 or one of your tables' own names, holds the rows up to one "
    "of your earlier steps.",
    "The rows shown are what the SQL gives on the rows you gave. ? is a value SQL Builder "
    "can't work out, with why below the rows.",
    "At Read SQL, paste a query, or open a file of SQL or an Excel workbook, to see it as "
    "steps. A step called As written holds SQL that no other step says, kept as it was: in it, "
    "rows_before is the rows of the step before.",
    "At Save, write your work to the folder outputs, beside this notebook. Close the notebook, "
    "and what you haven't saved is gone. Open the Excel file you saved to go on with it.",
)
# What each file saved is, by its end.
SQL_FILE, TEXT_FILE, WORKBOOK_FILE = ".hql", ".txt", ".xlsx"
# Who takes the SQL's tables for those of which database, once it is saved with none.
_WHERE_TO_SAY_IT = "onboarding.convert takes it as database=, such as database=\"ops\"."
if IS_ALONE:
    _WHERE_TO_SAY_IT = "If you know it, say it when you hand the file on."


class SQLBuilder:
    """Draw a query as steps in a notebook, and save its SQL.

    In a cell of its own, run

    >>> SQLBuilder()
    <SQL Builder: a notebook shows its controls here>

    At Tables, give a few rows of each table: tick a CSV file in the folder inputs, beside your
    notebook, or paste them. A file is named as its table, such as ops.job_runs.csv. At Steps,
    add a step for each thing to do, such as a Filter, a Join or a Group and total, and answer
    its questions: its rows, worked out on the rows you gave, stand beside them. To work out two
    results and join them, add a line there: a line starts from a table or another line. At SQL
    and rows is the whole query. The SQL is Hive's. With the database ops, a Group and total of
    the sample job_runs, with job_id alone ticked at Group by, gives:

        SELECT
          job_id,
          SUM(duration_mins) AS total
        FROM ops.job_runs
        GROUP BY
          job_id

    At Save, write it to the folder outputs, beside your notebook: the SQL as a .hql file, to
    make a table of, the same as a .txt file, and the drawing as an Excel file, which SQL
    Builder opens again. Once it is saved, a line says what to do with it.

    At Read SQL, paste a query you have, or open a file of SQL or an Excel workbook, to see it
    as steps and change it. A step called As written holds SQL that no other step says.

    It reads and writes those files alone: it never asks your warehouse for anything.

    The controls are the notebook's own, from the package ipywidgets. Without it, the cell shows
    one line that says what to ask for.
    """

    def __init__(self) -> None:
        self.drawing = Drawing()
        for name, rows in steps.SAMPLES:
            self.drawing.add_table(name, rows)
        self.drawing.forget_changes()
        self._table_shown = ""  # the table whose fields are shown
        self._line_shown = self.drawing.shown  # the line whose shapes the controls show
        self._chosen: int | None = None  # the shape of it whose panel is open
        self._goes_at: int | None = None  # where a shape added goes, or None for the end
        self._folder = files.INPUTS  # the folder whose CSVs are listed
        self._listed: list[Path] = []
        self._why_no_files = ""  # why there are none
        # What was asked for but would write over a file: the files, and what to do once they
        # are written. Any other thing pressed or typed forgets it.
        self._replace_on_offer: _Replacement | None = None
        # What was on offer when the last thing was pressed, which Replace writes.
        self._replace_pressed: _Replacement | None = None
        self._is_showing = False
        if widgets is not None:
            self._make_controls()
            self._list_files()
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
        self.note = widgets.HTML()
        self.picture = widgets.HTML(layout=widgets.Layout(overflow="auto"))
        self._replace = self._button("Replace", self._replace_files)
        self._make_file_controls()
        self._make_table_controls()
        self._make_shape_controls()
        self._make_sql_controls()
        parts = {
            "Tables": self.tables,
            "Steps": widgets.VBox([
                _line([self._lines_controls,
                       self._button("Add a line", self.drawing.add_line)]),
                _line([self._start, self._goes, self._shape]), self._add_buttons,
                self.panel]),
            "SQL and rows": self.hive, "Save": self._save_controls(),
            "Read SQL": ReadPanel(self.drawing, self._do, self._put_in_what_was_read,
                                  self._save_result, self._say_done).box}
        self._tabs = widgets.Tab(list(parts.values()))
        for at, title in enumerate(parts):
            self._tabs.set_title(at, title)
        self._place_of_steps = list(parts).index("Steps")
        # The picture and what was last said stay in sight above whichever part is open.
        self.whole = widgets.VBox([
            widgets.HTML(style_html() + shown_html("<h2>SQL Builder</h2>", _help_html())),
            self.picture,
            _line([self._button("Undo", self.drawing.undo),
                   self._button("Redo", self.drawing.redo), self.note, self._replace]),
            self._tabs])

    def _make_file_controls(self) -> None:
        """The CSVs of a folder, each with a box to tick, and what adds one."""
        self._folder_typed = self._text("Folder of CSV files", self._change_folder)
        self._boxes = _line([])
        self._files_notes_box = widgets.HTML()
        self._upload = widgets.FileUpload(accept=files.CSV_END, description="Upload a CSV",
                                          layout=widgets.Layout(width="auto"))
        self._on_change(self._upload, self._upload_file)

    def _make_table_controls(self) -> None:
        """The tables: the files, with one database for all, beside the chosen table's
        fields."""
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
        self.tables = _side_by_side(
            [self._folder_typed, self._boxes, self._files_notes_box,
             _line([self._button("Read the folder again", self._read_folder_again),
                    self._upload]), self._database],
            [_line([self._table, self._button("Take this table off", self._take_table_off),
                    self._button("Add a table", self._add_table)]),
             self._table_name, self._table_rows, self._table_needs, self._real_database,
             self._real_name])

    def _make_shape_controls(self) -> None:
        self._line = self._choice("Line", self.drawing.choose_line)
        self._line_name = self._text("The line's name", self._rename_line, width="260px")
        # Shown once there are several lines: a line alone is the table saved, named at Save.
        self._lines_controls = _line([
            self._line, self._line_name,
            self._button("Take this line out", self._take_line_out)])
        self._start = self._choice("Start from", self.drawing.start_from)
        self._goes = self._choice("Where it goes", self._choose_place)
        self._add_buttons = _line([
            self._button(step.label, functools.partial(self._put_in, step.kind))
            for step in steps.STEPS])
        self._shape = self._choice("Step", self._choose_shape)
        self._heading = widgets.HTML()
        self._questions = widgets.VBox([])
        self._up = self._button("Move up", functools.partial(self._move, -1))
        self._down = self._button("Move down", functools.partial(self._move, 1))
        self._moves = _line([
            self._up, self._down, self._button("Take this step out", self._take_out)])
        self._after = widgets.HTML()
        # Long questions scroll in their own column, none of them squeezed, so the picture
        # stays in sight.
        for part in (self._heading, self._questions, self._moves):
            part.layout.flex = "0 0 auto"
        self.panel = _side_by_side([self._heading, self._questions, self._moves],
                                   [self._after], max_height="380px")

    def _make_sql_controls(self) -> None:
        self._limited = widgets.Checkbox(
            description=f"With LIMIT {builder_answers.ROWS_TO_EXPLORE}", indent=False)
        self._on_change(self._limited, _nothing_more)
        self._sql_text = widgets.Textarea(
            description="The SQL", style=_label_style(),
            layout=widgets.Layout(width="95%", height="280px"))
        self._sql_rows = widgets.HTML()
        self.hive = _side_by_side([self._limited, self._sql_text], [self._sql_rows])

    def _save_controls(self) -> widgets.VBox:
        """What saves the drawing, and what opens one saved."""
        self._saved_line = self._choice("Save the line", self.drawing.save_line)
        self._final = self._text("The table you save is called", self._name_final)
        self._opener = widgets.FileUpload(
            accept=WORKBOOK_FILE, description="Open a saved Excel file",
            layout=widgets.Layout(width="auto"))
        self._on_change(self._opener, self._open_workbook)
        saves = {"Save SQL": (SQL_FILE,), "Save as text": (TEXT_FILE,),
                 "Save as Excel": (WORKBOOK_FILE,),
                 "Save all": (SQL_FILE, TEXT_FILE, WORKBOOK_FILE)}
        return widgets.VBox([
            _line([self._saved_line, self._final]),
            _line([self._button(label, functools.partial(self._save, ends))
                   for label, ends in saves.items()]),
            widgets.HTML(shown_html(paragraph(
                "Each goes in the folder outputs, beside this notebook: the SQL as a .hql "
                "file, which is plain text, the same SQL as a .txt file, for a computer that "
                "doesn't open .hql, and the drawing with its rows as an Excel file. Save all "
                "writes the three.", "muted"), paragraph(
                "Opening one you saved replaces the tables and steps here. Undo brings them "
                "back.", "muted"))),
            _line([self._opener])])

    # --- Making a control ---------------------------------------------------------------------

    def _do(self, act: Callable[..., None], *given: object) -> None:
        """Do what a control asks, say why where it can't be done, and show the drawing."""
        if self._is_showing:
            return  # redraw() set the control, not the user
        self.note.value = ""
        self._replace_pressed, self._replace_on_offer = self._replace_on_offer, None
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
                                 layout=widgets.Layout(width="max-content",
                                                       max_width="calc(100% - 4px)"))
        self._on_change(field, act)
        return field

    # --- What each control does ---------------------------------------------------------------

    def _set_database(self, typed: str) -> None:
        self.drawing.database = typed.strip()
        self.drawing.remember("the database")

    def _name_final(self, typed: str) -> None:
        self.drawing.rename_line(self.drawing.result, typed.strip())
        self._line_shown = self.drawing.shown  # the same line, whose chosen shape stays

    def _rename_line(self, typed: str) -> None:
        self.drawing.rename_line(self.drawing.shown, typed.strip())
        self._line_shown = self.drawing.shown

    def _take_line_out(self) -> None:
        self.drawing.take_line_out(self.drawing.shown)

    def _choose_table(self, name: str) -> None:
        self._table_shown = name

    def _rename_table(self, typed: str) -> None:
        name, renamed = self._table_shown, typed.strip()
        if renamed != name:
            self.drawing.rename_table(name, renamed)
            self._table_shown = renamed

    def _change_rows(self, rows: str) -> None:
        name = self._table_shown
        said = self.drawing.change_rows(name, rows)
        if self.drawing.table_problems(name):
            return  # what it still needs is said under the rows
        count = counted(len(self.drawing.table(name).rows), "row")
        self._say_done(f"{name} has {count} now. {self._after_loading()}\n{said}")

    def _set_real_name(self, part: str, typed: str) -> None:
        self.drawing.set_real_name(self._table_shown, part, typed.strip())

    def _take_table_off(self) -> None:
        self.drawing.take_table_off(self._table_shown)

    def _add_table(self) -> None:
        name = f"table_{len(self.drawing.sources) + 1}"
        self._table_shown = self.drawing.unused_table_name(name)
        self.drawing.add_table(self._table_shown, "column_a,column_b\n")

    def _choose_place(self, at: int) -> None:
        self._goes_at = at

    def _put_in(self, kind: str) -> None:
        at = self._goes.value
        self.drawing.put_in(kind, at)
        self._line_shown = self.drawing.shown  # the same line, which this may rename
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

    # --- Files in -----------------------------------------------------------------------------

    def _list_files(self) -> None:
        """Look again at which CSVs the folder holds."""
        self._listed, self._why_no_files = [], ""
        try:
            self._listed = files.csv_files(self._folder)
        except CannotDraw as why:
            self._why_no_files = str(why)

    def _change_folder(self, typed: str) -> None:
        # Windows' "Copy as path" puts a path in quotes.
        self._folder = Path(typed.strip().strip('"') or files.INPUTS)
        self._list_files()
        self._say_folder()

    def _tick_file(self, path: Path, is_ticked: bool) -> None:
        """Load a CSV's table, or take it off."""
        if not is_ticked:
            loaded = [name for name, file in self.drawing.files.items()
                      if file.path == path.as_posix()]
            for name in loaded:
                done = self.drawing.take_file_off(name)
                if done:
                    self._say_done(done)
            return
        self._table_shown = name = self.drawing.load_file(*files.sample_file_and_rows(path))
        file = self.drawing.files[name]
        rows = counted(len(self.drawing.table(name).rows), "row")
        lines = [f"Loaded {rows} of {name} from {path.name}. {self._after_loading()}"]
        if file.is_renamed:
            lines.append(f"The table of {path.name} is called {name} here, and in the SQL.")
        elif name != file.table:
            lines.append(f"It is called {name} here, as there is another table "
                         f"{file.table}.")
        lines += filter(None, [renames_said(file.columns_renamed)])
        self._say_done("\n".join(lines))

    def _after_loading(self) -> str:
        """What to do once a table's rows are in."""
        empty = [each for each in self.drawing.sources if not self.drawing.table(each).rows]
        if empty:
            return f"Still with no rows: {in_words(empty)}."
        if any(line.shapes for line in self.drawing.lines):
            return "The steps use its rows now."
        loaded = [file.path for file in self.drawing.files.values()]
        if any(path.as_posix() not in loaded for path in self._listed):
            return "Tick the file of each other table you need, then add a step at Steps."
        return "Next, add a step at Steps."

    def _say_folder(self) -> None:
        """What the folder holds, once it was read; nothing where it can't be."""
        if self._listed:
            count = counted(len(self._listed), "CSV file")
            self._say_done(f"{self._folder.as_posix()}/ holds {count}.")

    def _read_folder_again(self) -> None:
        """List the folder's CSVs again, and read those loaded from it again."""
        self._list_files()
        self._say_folder()
        listed = [path.as_posix() for path in self._listed]
        self._read_again([file.path for file in self.drawing.files.values()
                          if file.path in listed or Path(file.path).parent == self._folder])

    def _read_again(self, paths: list[str]) -> None:
        """Read these files again where a table is loaded from them, and say which. A file that
        can't be read any more leaves its table as it is."""
        read, refused = {}, []
        for name, file in self.drawing.files.items():
            if file.path not in paths:
                continue
            try:
                read[name] = files.sample_file_and_rows(Path(file.path))
            except CannotDraw as why:
                refused.append(f"{why} The rows of {name} stay as they were.")
        renamed = [renames_said(file.columns_renamed) for name, (file, _) in read.items()
                   if file.columns_renamed != self.drawing.files[name].columns_renamed]
        self.drawing.take_new_rows(read)
        if refused:
            self._say_not_done(*refused)
        elif read:
            self._say_done("\n".join([
                f"Read again: {in_words([file.path for file, _ in read.values()])}. "
                "Undo brings back the rows as they were.", *renamed]))

    def _upload_file(self, chosen: tuple[dict[str, object], ...]) -> None:
        """Put a CSV of the person's computer in the Inputs folder."""
        if not chosen:
            return
        [file] = chosen
        path = files.path_for_upload(str(file["name"]))
        self._write({path: bytes(file["content"])}, functools.partial(self._say_uploaded, path))

    def _say_uploaded(self, path: Path) -> None:
        self._folder = files.INPUTS
        self._list_files()
        if path.as_posix() in [file.path for file in self.drawing.files.values()]:
            self._read_again([path.as_posix()])
            return
        self._say_done(f"Saved {path.as_posix()}. Tick its box to load it.")

    def _open_workbook(self, chosen: tuple[dict[str, object], ...]) -> None:
        if not chosen:
            return
        [file] = chosen
        try:
            notice = self.drawing.open_workbook(bytes(file["content"]))
        except CannotDraw as why:
            self._say_not_done(f"Could not open {file['name']}. {why} Your work is still "
                               "here.")
            return
        self._chosen = self._goes_at = None
        self._say_done(f"Opened {file['name']}. Choose a step to change it. Saving builds a "
                       "new workbook from these steps and the Tables they use: it leaves out "
                       f"formatting, notes and unused sheets, so keep the original. {notice}")

    def _put_in_what_was_read(self, taken: Drawing) -> None:
        """Put a drawing read at Read SQL in place of the one here, and open its last step."""
        take(self.drawing, taken)
        self._line_shown = self.drawing.shown
        self._chosen, self._goes_at = len(self.drawing.shapes) - 1, None
        if not self.drawing.shapes:
            self._chosen = None
        self._tabs.selected_index = self._place_of_steps
        self._say_done("Your drawing is now the one that was read. To change it, answer the "
                       "last step's questions below, or choose another at Step. Undo brings "
                       "back yours.")

    # --- Files out ----------------------------------------------------------------------------

    def _save(self, ends: tuple[str, ...]) -> None:
        """Save the drawing in the Outputs folder, as a file for each of `ends`."""
        content = {}
        if WORKBOOK_FILE in ends:
            content[WORKBOOK_FILE] = self.drawing.workbook()
        if SQL_FILE in ends or TEXT_FILE in ends:
            content[SQL_FILE] = content[TEXT_FILE] = self.drawing.sql_to_save().encode("utf-8")
        name = self.drawing.result
        saved = {files.OUTPUTS / f"{name}{end}": content[end] for end in ends}
        self._write(saved, functools.partial(self._say_saved, list(saved)))

    def _save_result(self, result: WorkbookResult, workbook: str) -> None:
        """Save the SQL of a workbook's result, as Save SQL saves the drawing's."""
        if result.to_put_right:
            raise CannotDraw("\n".join(["The SQL can't be saved yet, as the workbook needs a "
                                        "change first.", *result.to_put_right]))
        name = result.name if is_plain(result.name) else plain_name_for(result.name) or "result"
        path = files.OUTPUTS / f"{name}{SQL_FILE}"
        lines = [f"Saved {path.as_posix()}.", _hand_over(path)]
        if result.without_database:
            lines.append(f"{_named_alone(result.without_database)} {_WHERE_TO_SAY_IT}")
        alone = [f"no database was given for {in_words(result.without_database)}."
                 ] if result.without_database else []
        words = words_of_result(result.name, workbook, result.columns, result.tables,
                                [*alone, *result.conversion_notes])
        self._write({path: f"{as_comments(words)}{result.sql}\n;\n".encode()},
                    functools.partial(self._say_done, "\n".join(lines)))

    def _say_saved(self, paths: list[Path]) -> None:
        lines = [f"Saved {in_words([path.as_posix() for path in paths])}.",
                 *self.drawing.quotes_kept()]
        ends = [path.suffix for path in paths]
        if SQL_FILE in ends:
            lines.append(_hand_over(paths[ends.index(SQL_FILE)]))
        tables_alone = self.drawing.tables_without_database()
        if (SQL_FILE in ends or TEXT_FILE in ends) and tables_alone:
            lines.append(f"{_named_alone(tables_alone)} {_WHERE_TO_SAY_IT}")
        if SQL_FILE in ends and WORKBOOK_FILE not in ends:
            lines.append("To go on with the drawing later, open the .hql file at Read SQL.")
        if WORKBOOK_FILE in ends:
            if self.drawing.lines_left_out():
                lines.append("The .xlsx file holds every line.")
            lines += self._tables_converted()
            lines.append("Open the .xlsx file here again to go on with the drawing. It "
                         "doesn't hold your tables' databases: type any you gave again.")
        self._say_done("\n".join(lines))

    def _tables_converted(self) -> list[str]:
        """Which tables the whole Toolbox makes of the Excel file, where the line saved isn't
        the only one: it makes each line no other line reads. Said inside the Toolbox alone."""
        saved, made = self.drawing.result, self.drawing.tables_in_excel_file()
        if IS_ALONE or len(self.drawing.lines) == 1 or made in ([], [saved]):
            return []
        lines = [f"With the whole Toolbox, onboarding.convert_workbook makes {in_words(made)} "
                 "from the .xlsx file: a table for each line no other line reads."]
        if saved not in made:
            lines.append(f"It doesn't make {saved}, which another line reads. For that table, "
                         "press Save SQL and give them the .hql file.")
        return lines

    def _write(self, content: dict[Path, bytes], then: Callable[[], None]) -> None:
        """Write these files, then do `then`. Where one is there already, write none, and ask
        for a second press first."""
        there = [path for path in content if path.exists()]
        if there:
            self._replace_on_offer = _Replacement(content, then, [path.name for path in there])
            listed = in_words([path.as_posix() for path in there])
            are = singular_or_plural(len(there), "is", "are")
            raise CannotDraw(f"{listed} {are} there already. Press "
                             f"{self._replace_on_offer.label} to write over what is there, "
                             "or use another name.")
        files.write_files(content)
        then()

    def _replace_files(self) -> None:
        """Write what waited for this second press."""
        if self._replace_pressed is not None:
            files.write_files(self._replace_pressed.content)
            self._replace_pressed.then()

    # --- Showing the drawing ------------------------------------------------------------------

    def redraw(self) -> None:
        """Show the drawing as it stands."""
        if widgets is None:
            return
        self.drawing.remember()
        if self._line_shown != self.drawing.shown:
            self._line_shown, self._chosen, self._goes_at = self.drawing.shown, None, None
        if self._chosen is not None and self._chosen >= len(self.drawing.shapes):
            self._chosen = None
        self._is_showing = True
        try:
            self._show_files()
            self._show_tables()
            self._show_steps()
            self._show_panel()
            self._show_sql()
            self._show_replace()
            # Emptied, so that the same file chosen again is a change.
            self._upload.value = self._opener.value = ()
        finally:
            self._is_showing = False

    def _show_replace(self) -> None:
        """The button that writes over files, shown only while it is on offer."""
        if self._replace_on_offer is None:
            label, display = "", "none"
        else:
            label, display = self._replace_on_offer.label, ""
        self._replace.description = label
        self._replace.tooltip = label
        self._replace.layout.display = display

    def _show_files(self) -> None:
        """The folder's CSVs, each ticked while its table is loaded, and what they need."""
        self._folder_typed.value = self._folder.as_posix()
        if [box.description for box in self._boxes.children] != [
                path.name for path in self._listed]:
            self._boxes.children = [widgets.Checkbox(
                description=path.name, indent=False,
                layout=widgets.Layout(width="auto", margin="0 14px 0 0"))
                for path in self._listed]
            for box, path in zip(self._boxes.children, self._listed):
                self._on_change(box, functools.partial(self._tick_file, path))
        loaded = [file.path for file in self.drawing.files.values()]
        for box, path in zip(self._boxes.children, self._listed):
            box.value = path.as_posix() in loaded
        lines = [paragraph("Tick each file whose rows you want.", "muted")]
        if self._why_no_files:
            lines = [paragraph(self._why_no_files)]
        lines += [paragraph(line, "problem") for line in self.drawing.file_notes()]
        lines += [paragraph(f"{name}: the first {files.ROWS_READ:,} rows of {file.path} alone, "
                            "as the file has more.")
                  for name, file in self.drawing.files.items() if file.is_cut]
        self._files_notes_box.value = shown_html(*lines)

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
        no_rows_note = drawing.no_rows_note(name)
        if no_rows_note:
            lines.append(paragraph(no_rows_note))
        self._table_needs.value = shown_html(*lines)

    def _show_steps(self) -> None:
        drawing = self.drawing
        numbers = range(len(drawing.shapes))
        self.picture.value = picture_html(drawing, self._chosen)
        names = [line.name for line in drawing.lines]
        for part in (self._lines_controls, self._saved_line):
            part.layout.display = "none" if len(names) == 1 else ""
        _set_choices(self._line, [(name, name) for name in names], drawing.shown)
        self._line_name.value = drawing.shown
        _set_choices(self._start, self._tables_and_lines(), drawing.start)
        places = [(f"Before {drawing.shape_in_words(at)}", at) for at in numbers]
        if self._goes_at is None or self._goes_at > len(numbers):
            self._goes_at = None
        _set_choices(self._goes, [*places, ("At the end", len(numbers))],
                     len(numbers) if self._goes_at is None else self._goes_at)
        _set_choices(self._shape, [(drawing.shape_in_words(at), at) for at in numbers],
                     self._chosen)

    def _tables_and_lines(self) -> list[tuple[str, str]]:
        """What the line shown may read: each table, then each other line."""
        drawing = self.drawing
        others = [line.name for line in drawing.lines if line.name != drawing.shown]
        return [*((name, name) for name in drawing.sources),
                *((f"{name} (a line)", name) for name in others)]

    def _show_panel(self) -> None:
        """The chosen shape's questions, asked again only where they changed, so a field typed
        in keeps its place; then what stands after it."""
        number = self._chosen
        self._moves.layout.display = "none" if number is None else ""
        if number is None:
            words = ("Press a step above to add it, or choose one at Step to see its "
                     "questions.")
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
        """What stands after a shape: what it still needs, its rows, and the SQL up to
        there, which for the last shape is the SQL and rows part's."""
        drawing = self.drawing
        shown = [paragraph(line) for line in drawing.notes(number)]
        shown += [paragraph(line, "problem") for line in drawing.quotes_kept(number)]
        shown += [paragraph(f"Still needs: {problem}", "problem")
                  for problem in drawing.problems(number)]
        without_rows = [drawing.no_rows_note(name) for name in drawing.tables_read()
                        if name in drawing.sources]
        shown += [paragraph(line) for line in without_rows if line]
        answer = drawing.answered()
        shapes = answer["shapes"] if answer is not None else []
        if number < len(shapes):
            shown += ["<h3>The rows here</h3>", result_html(shapes[number])]
            is_in_sql_part = (number == len(drawing.shapes) - 1
                              and drawing.shown == drawing.result)
            if not is_in_sql_part and not drawing.why_not_worked_out():
                shown += ["<h3>The SQL up to here</h3>", _block(shapes[number]["copy"])]
        written = drawing.written_in_workbook(number)
        if written:
            shown.append("<details><summary>The Excel formula or Power Query it writes into "
                         "the workbook</summary>"
                         f"{_block(written)}</details>")
        return shown

    def _show_sql(self) -> None:
        drawing = self.drawing
        self._final.value = drawing.result
        _set_choices(self._saved_line, [(line.name, line.name) for line in drawing.lines],
                     drawing.result)
        self._sql_text.value = drawing.hive_to_copy(self._limited.value)
        why, shown = drawing.why_no_sql(), []
        left_out = drawing.lines_left_out()
        if left_out:
            shown.append(paragraph(
                f"This is the SQL of the line {drawing.result}, which doesn't read "
                f"{in_words(left_out)}. To save another line, choose it at Save the line, "
                "under Save.", "muted"))
        if why:
            shown.append(paragraph(why))
        else:
            tables_alone = drawing.tables_without_database()
            if tables_alone:
                shown.append(paragraph(
                    f"{_named_alone(tables_alone)} If you know it, type it at “The database "
                    "they are in”, under Tables.", "muted"))
            finals = drawing.finals()
            for name, result in finals.items():
                if len(finals) > 1:
                    shown.append(f"<h3>{html.escape(name)}</h3>")
                shown.append(result_html(result))
            if not finals:
                shown += [paragraph(line, "problem") for line in drawing.why_not_converted()]
        self._sql_rows.value = shown_html(*shown)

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
                columns = self.drawing.columns_of(shape.answers["other"])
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
        tables = self._tables_and_lines()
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
        others = self.drawing.columns_of(answers["other"])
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


class _Replacement(NamedTuple):
    """What waits for a second press, as a file is there already: what to write, by its path,
    what to do then, and the names of the files there."""

    content: dict[Path, bytes]
    then: Callable[[], None]
    names: list[str]

    @property
    def label(self) -> str:
        """What the button that writes over them says."""
        return f"Replace {in_words(self.names)}"


def _named_alone(tables: list[str]) -> str:
    """That the SQL names some tables with no database."""
    return f"The SQL names {in_words(tables)} with no database, as you gave none."


def _hand_over(path: Path) -> str:
    """How the SQL saved at `path` becomes a table. Copied out alone, SQL Builder's folder has
    no call to name."""
    said = "To make it a table, give the .hql file to the person with the whole Toolbox."
    if IS_ALONE:
        return said
    return (f"{said} With it beside their Project's notebook, onboarding.ipynb, they run "
            f'there: onboarding.convert("{path.stem}", file="{path.name}", query=query). If '
            "this is that notebook, leave the file where it is, and write "
            f'file="{path.as_posix()}".')


# --- What the controls are made of ------------------------------------------------------------


def _lines_said(*texts: str) -> list[str]:
    """Each line of these texts that says something."""
    return [line for line in "\n".join(texts).split("\n") if line.strip()]


def _nothing_more(value: object) -> None:
    """What a control does that only changes how the drawing is shown: redraw() reads it."""


def _label_style() -> dict[str, str]:
    """The style that shows a control's label whole."""
    return {"description_width": "initial"}


def _line(controls: list[widgets.Widget]) -> widgets.HBox:
    """Controls side by side, going on below where there is no more room."""
    return widgets.HBox(controls, layout=widgets.Layout(flex_flow="row wrap",
                                                        align_items="center"))


def _side_by_side(left: list[widgets.Widget], right: list[widgets.Widget],
                  max_height: str | None = None) -> widgets.HBox:
    """Two columns of controls, the right one below the left in a narrow window. One taller
    than `max_height` scrolls."""
    half = {"flex": "1 1 380px", "min_width": "0", "max_height": max_height,
            "overflow": "auto" if max_height else None}
    return widgets.HBox([widgets.VBox(left, layout=widgets.Layout(**half)),
                         widgets.VBox(right, layout=widgets.Layout(**half))],
                        layout=widgets.Layout(flex_flow="row wrap"))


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
    """Text kept as it is written, such as SQL."""
    return f"<pre>{html.escape(text)}</pre>"


def _help_html() -> str:
    lines = "".join(paragraph(line) for line in HELP)
    return f"<details><summary>How SQL Builder works</summary>{lines}</details>"
