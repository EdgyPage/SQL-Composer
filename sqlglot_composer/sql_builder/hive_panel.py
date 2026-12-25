"""The part of SQL Builder that reads SQL, or any Formula workbook (toolbox-9-build tickets 59
and 69): paste SQL, or open a .hql, .txt or .xlsx file, see the drawing it gives beside your
own, and put it in your own's place with a press.

`controls.py` makes one `ReadPanel` and shows its `box`. What is read is `hive_taken.py`'s and
`hive_reader.py`'s: nothing here works anything out.
"""

from __future__ import annotations

import functools
import html
from collections.abc import Callable
from pathlib import Path

try:
    import ipywidgets as widgets
except ImportError:  # controls.py then makes no panel
    widgets = None

from .drawing import CannotDraw, Drawing
from .hive_reader import RESULT, read_drawing
from .hive_taken import (
    WorkbookResult,
    drawing_of,
    said_of,
    tables_known,
    take,
    workbook_results,
)
from .picture import paragraph, picture_html, shown_html

SQL_ENDS = (".hql", ".txt", ".sql")
WORKBOOK_END = ".xlsx"
WHAT_IT_DOES = (
    "Paste a query, or open one saved as a .hql or .txt file, and press Draw this SQL: SQL "
    "Builder shows it as steps. Open a Formula workbook, an .xlsx, to see the SQL of each of "
    "its results. Your own drawing stays as it is until you press Put it in my drawing.")
# Over the picture of what was read, as your own drawing's stands above the tabs.
NOT_IN_YET = "<h3>What you gave, drawn. It isn't in your drawing yet.</h3>"


class ReadPanel:
    """The panel: `box`, the widget that shows it. `drawing` is the work it puts a drawing in,
    `do` runs what a press asks and shows the drawing after it, and `say_done` says what was
    done."""

    def __init__(self, drawing: Drawing, do: Callable[..., None],
                 say_done: Callable[[str], None]) -> None:
        self.drawing, self._do, self._say_done = drawing, do, say_done
        self._taken: Drawing | None = None  # what was read, as a drawing to put in
        self._results: list[WorkbookResult] = []
        self._is_showing = False
        style = {"description_width": "initial"}
        self.sql = widgets.Textarea(
            description="SQL to draw", style=style, layout=widgets.Layout(width="95%",
                                                                          height="150px"))
        self._file = widgets.FileUpload(
            accept=",".join([*SQL_ENDS, WORKBOOK_END]), description="Open SQL or a workbook",
            layout=widgets.Layout(width="auto"))
        self._result = widgets.Dropdown(description="Result", style=style)
        self._read = widgets.Button(description="Draw this SQL",
                                    layout=widgets.Layout(width="auto"))
        self._put_in = widgets.Button(description="Put it in my drawing",
                                      layout=widgets.Layout(width="auto"))
        self.shown = widgets.HTML()
        self._read.on_click(functools.partial(self._pressed, self._read_sql))
        self._put_in.on_click(functools.partial(self._pressed, self._put_it_in))
        self._file.observe(self._file_chosen, names="value")
        self._result.observe(self._result_chosen, names="value")
        self.box = widgets.VBox([
            widgets.HTML(shown_html(paragraph(WHAT_IT_DOES, "muted"))), self.sql,
            widgets.HBox([self._read, self._file, self._result, self._put_in],
                         layout=widgets.Layout(flex_flow="row wrap", align_items="center")),
            self.shown])
        self._show([], "")

    # --- What each control does ---------------------------------------------------------------

    def _pressed(self, act: Callable[[], None], button: widgets.Button) -> None:
        self._do(act)

    def _file_chosen(self, change: dict[str, object]) -> None:
        if change["new"]:
            [file] = change["new"]
            self._do(self._open, str(file["name"]), bytes(file["content"]))
            self._file.value = ()

    def _result_chosen(self, change: dict[str, object]) -> None:
        if change["new"] is not None and not self._is_showing:
            self._do(self._show_result, change["new"])

    def _forget(self) -> None:
        """Show nothing read: what comes next may be refused."""
        self._results = []
        self._show([], "")

    def _read_sql(self, called: str = RESULT) -> None:
        """Draw the SQL in the box, its last line named `called` where the SQL gives no name."""
        self._forget()
        read = read_drawing(self.sql.value, tables_known(self.drawing), called)
        self._show(said_of(read), read.sql, functools.partial(drawing_of, read, self.drawing))

    def _open(self, name: str, content: bytes) -> None:
        """Read a file: a workbook, or the SQL in any other."""
        self._forget()
        if Path(name).suffix.lower() == WORKBOOK_END:
            self._open_workbook(name, content)
            return
        try:
            self.sql.value = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise CannotDraw(f"Could not read {name}, as it isn't text. Open a .hql or .txt "
                             "file of SQL, or a workbook saved as .xlsx.") from error
        self._read_sql(Path(name).stem)

    def _open_workbook(self, name: str, content: bytes) -> None:
        """Draw a workbook's own steps where SQL Builder draws them all; else show each result's
        SQL, and its drawing where shapes say it."""
        taken = Drawing()
        try:
            notice = taken.open_workbook(content)
        except CannotDraw:
            self._results = workbook_results(content, self.drawing.database)
            self._show_result(0)
            return
        self._show([f"{name} opens as the steps it holds. {notice}"], taken.hive_to_copy(),
                   functools.partial(_as_it_is, taken))

    def _show_result(self, number: int) -> None:
        """Show one result of the workbook opened."""
        result = self._results[number]
        lines = list(result.said)
        if result.drawing is None:
            lines.insert(0, f"This result is shown as its SQL alone: {result.why_not_drawn}.")
            self._show(lines, result.sql, None, number)
            return
        self._show([*said_of(result.drawing), *lines], result.sql,
                   functools.partial(drawing_of, result.drawing, self.drawing), number)

    def _put_it_in(self) -> None:
        if self._taken is None:
            raise CannotDraw("There is nothing read to put in. Press Draw this SQL first.")
        take(self.drawing, self._taken)
        self._forget()
        self._say_done("Your drawing is now the one that was read. Undo brings back yours.")

    # --- What is shown ------------------------------------------------------------------------

    def _show(self, lines: list[str], sql: str, drawn: Callable[[], Drawing] | None = None,
              number: int | None = None) -> None:
        """Show what was read: its drawing, what to say of it, and its SQL, with the button that
        puts it in where there is a drawing to put."""
        self._taken, picture = None, ""
        if drawn is not None:
            try:
                self._taken = drawn()
                picture = shown_html(NOT_IN_YET) + picture_html(self._taken, None)
            except CannotDraw as why:
                lines = [str(why), *lines]
        written = f"<h3>Its SQL</h3><pre>{html.escape(sql)}</pre>" if sql else ""
        self.shown.value = picture + shown_html(*[paragraph(line) for line in lines], written)
        self._put_in.layout.display = "none" if self._taken is None else ""
        self._is_showing = True
        try:
            self._result.options = [(result.name, at) for at, result
                                    in enumerate(self._results)]
            self._result.value = number
        finally:
            self._is_showing = False
        self._result.layout.display = "none" if len(self._results) < 2 else ""


def _as_it_is(taken: Drawing) -> Drawing:
    return taken
