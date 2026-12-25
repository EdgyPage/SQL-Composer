"""Your hands and eyes in a notebook, where JupyterLab can't open.

Run it as: python notebook.py <what you do> <its words>

    open folder/book.ipynb          open a notebook, made new in that folder if there is none
    cell "print(1)"                 type this in a new cell, and run it
    rerun 1                         run cell 1 again
    restart                         restart the kernel: what ran is forgotten
    look                            the whole screen, scrolled through to its end
    tab "Two"                       open a tab
    press "Go"                      press a button
    tick "Large"                    tick a box; untick takes the tick away
    choose "Colour" "red"           choose from a list
    list "Colour"                   open a list to read what it offers, and close it again
    type "Your name" "Sam"          type in a field, in place of what is there
    paste "Notes" notes.txt         copy all of a text file into a field
    upload "Send a file" a.csv      press a button that takes a file, and choose the file
    unfold "How it works"           read what is folded under a line that starts with ▸
    point "Start"                   hold the mouse over a box of a picture, or over a control
    sheets book.xlsx                look at a workbook, or a CSV file, as Excel opens it

After each, the screen is told as text: [Words] is a button, [x] a box to tick, <red v> a list
with what is chosen, and |Sam| a field with what is typed. Name each control by the words on
it. One with no words is told by its line: "Size 1 > 2" is the second control of the line that
starts Size 1. For text of several lines, write - in its place, and give it as the input.
"""

# The usability loop (toolbox-9-build ticket 71) copies this file into a run's folder as
# notebook.py; what stands above is all an agent is told of it. It works no control but through
# the control's own handlers, in the notebook's own folder. No kernel stays running between two
# commands, as that would take a process or a connection: `_loop/notebook/` keeps what was done
# since the kernel started, with the notebook's inputs/ and outputs/ as they stood before each,
# and each command does it all again, out of sight, before its own.

from __future__ import annotations

import contextlib
import csv
import datetime
import importlib.metadata
import io
import json
import re
import shutil
import sys
import tempfile
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LOOP = HERE / "_loop"
sys.path.append(str(LOOP))

import notebook_runner  # noqa: E402
import usability_screen as screen  # noqa: E402
from usability_screen import CannotDo  # noqa: E402

KEPT = LOOP / "notebook"
ACTS, HISTORY, ERRORS = "acts.json", "history.json", "errors.txt"
# The folders beside the notebook that what a person does there writes to.
WRITTEN_TO = ("inputs", "outputs")
WIDGET = "application/vnd.jupyter.widget-view+json"
INSTALL = re.compile(r"[%!]\s*pip install (?:-r|--requirement) (\S+)")
ROWS_OF_A_SHEET = 40


class Notebook:
    """One notebook open, its kernel, and what its last cell shows. Each command in ACTS is a
    method, given its words."""

    def __init__(self) -> None:
        self.path: Path | None = None
        self.cells: list[str] = []
        self.shown: Any = None  # the controls a cell shows, or None
        self.printed = ""  # what a cell printed, or its error
        self.kernel: dict[str, object] = {"__name__": "__main__"}

    # --- The notebook, its cells and its kernel -----------------------------------------------

    def open(self, name: str) -> None:
        self.path = _file(name, is_new=True)
        if self.path.suffix != ".ipynb":
            raise CannotDo("A notebook's name ends in .ipynb.")
        if not self.path.parent.is_dir():
            raise CannotDo(f"There is no folder {name.rpartition('/')[0]}.")
        self.cells = notebook_runner.code_cells(self.path) if self.path.is_file() else []
        self._save_cells()
        self.restart()

    def restart(self) -> None:
        self._folder()
        self.shown, self.printed = None, ""
        self.kernel = {"__name__": "__main__"}
        here = str(self._folder())
        for name, module in list(sys.modules.items()):
            if (getattr(module, "__file__", None) or "").startswith(here):
                del sys.modules[name]
        if here in sys.path:
            sys.path.remove(here)
        # A kernel started in the notebook's folder imports what sits beside it.
        sys.path.insert(0, here)

    def cell(self, code: str) -> None:
        self._folder()
        self.cells.append(code)
        self._save_cells()
        self._run(code)

    def rerun(self, number: str) -> None:
        self._folder()
        if not number.isdigit() or not 1 <= int(number) <= len(self.cells):
            raise CannotDo(f"There is no cell {number}: the notebook has {len(self.cells)}.")
        self._run(self.cells[int(number) - 1])

    def _run(self, code: str) -> None:
        self.shown, value = None, None
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            wanted = INSTALL.fullmatch(code.strip())
            if wanted:
                _install(Path(wanted[1]))
            else:
                try:
                    value = notebook_runner.run_cell(code, self.kernel)
                except Exception:
                    traceback.print_exc()
        self.printed = printed.getvalue()
        bundle = getattr(value, "_repr_mimebundle_", None)
        shown = bundle() if bundle is not None else {}
        if WIDGET in shown:
            from ipywidgets.widgets import widget

            self.shown = widget._instances[shown[WIDGET]["model_id"]]
            # What Python shows of it where there are no controls, which a notebook leaves out.
            self.printed = self.printed.removesuffix(f"{value!r}\n")

    def _folder(self) -> Path:
        if self.path is None:
            raise CannotDo("No notebook is open. Open one first.")
        return self.path.parent

    def _save_cells(self) -> None:
        cells = [{"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
                  "source": code.splitlines(keepends=True)} for code in self.cells]
        self.path.write_text(json.dumps({
            "cells": cells, "metadata": {}, "nbformat": 4, "nbformat_minor": 4}, indent=1),
            encoding="utf-8")

    # --- Its controls -------------------------------------------------------------------------

    def _control(self, words: str, *kinds: str) -> Any:
        if self.shown is None:
            raise CannotDo("The notebook shows no controls. Run the cell that shows them.")
        return screen.control_named(self.shown, words, kinds)

    def tab(self, title: str) -> None:
        for tabs in _tabs(self.shown):
            if title in tabs.titles:
                tabs.selected_index = list(tabs.titles).index(title)
                return
        raise CannotDo(f"There is no tab {title!r}.")

    def press(self, words: str) -> None:
        self._control(words, "Button").widget.click()

    def tick(self, words: str) -> None:
        self._control(words, "Checkbox").widget.value = True

    def untick(self, words: str) -> None:
        self._control(words, "Checkbox").widget.value = False

    def choose(self, words: str, choice: str) -> None:
        control = self._control(words, "Dropdown")
        choices = screen.choices_of(control)
        if choice not in choices:
            raise CannotDo(f"The list {words!r} offers: {'; '.join(choices)}.")
        control.widget.index = choices.index(choice)

    def type(self, words: str, text: str) -> None:
        field = self._control(words, "Text", "Textarea").widget
        if screen.kind_of(field) == "Text":
            text = " ".join(text.splitlines())
        field.value = text

    def upload(self, words: str, name: str, kept: str) -> None:
        """`kept` is the file's copy, taken when it was chosen."""
        content = Path(kept).read_bytes()
        self._control(words, "FileUpload").widget.value = ({
            "name": name, "type": "", "size": len(content), "content": memoryview(content),
            "last_modified": datetime.datetime.now(datetime.UTC)},)

    # --- What it shows ------------------------------------------------------------------------

    def lines(self, is_whole: bool) -> list[str]:
        """The screen: the notebook's cells while no controls stand, then what they show."""
        if self.path is None:
            return ["No notebook is open."]
        lines = [self.path.name]
        if is_whole or self.shown is None:
            for number, code in enumerate(self.cells, start=1):
                first, *rest = code.splitlines() or [""]
                lines += [f"[{number}]: {first}", *(f"     {line}" for line in rest)]
        lines += self.printed.splitlines()
        if self.shown is not None:
            lines += screen.screen_lines(self.shown, is_whole)
        return lines


# What a person does that changes something, each a method of Notebook, and with how many words.
ACTS_ARE = {"open": 1, "restart": 0, "cell": 1, "rerun": 1, "tab": 1, "press": 1, "tick": 1,
            "untick": 1, "choose": 2, "type": 2, "upload": 2, "paste": 2}
LOOKS_ARE = {"look": 0, "list": 1, "unfold": 1, "point": 1, "sheets": 1}


def _tabs(widget: Any) -> list[Any]:
    """Each set of tabs in sight."""
    if widget is None or not hasattr(widget, "children"):
        return []
    found = [widget] if screen.kind_of(widget) == "Tab" else []
    for part in widget.children:
        found += _tabs(part)
    return found


def _file(name: str, is_new: bool = False) -> Path:
    """The file a person names, from where they stand or from their work folder."""
    for place in (Path.cwd(), HERE):
        if (place / name).is_file():
            return (place / name).resolve()
    if not is_new:
        raise CannotDo(f"There is no file {name}.")
    here = Path.cwd() / name
    return here.resolve() if here.parent.is_dir() else (HERE / name).resolve()


def _install(requirements: Path) -> None:
    """What pip says of each library a requirements file asks for, where it is there already.
    Nothing can be fetched here."""
    if not requirements.is_file():
        print("ERROR: Could not open requirements file: [Errno 2] No such file or directory: "
              f"'{requirements}'")
        return
    for line in requirements.read_text(encoding="utf-8").splitlines():
        name, _, version = line.partition("==")
        if not version or line.startswith("#"):
            continue
        try:
            has = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            has = ""
        if has == version:
            print(f"Requirement already satisfied: {line} (from -r {requirements.as_posix()})")
        else:
            print(f"ERROR: No matching distribution found for {line}")
            return
    print("Note: you may need to restart the kernel to use updated packages.")


def _workbook_lines(path: Path) -> list[str]:
    """Each sheet of a workbook, or a CSV's one, its cells side by side, as Excel shows
    them."""
    import openpyxl

    if path.suffix.lower() == ".csv":
        book = openpyxl.Workbook()
        book.active.title = path.stem[:31]
        with path.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.reader(file):
                book.active.append(row)
    elif path.suffix.lower() in (".xlsx", ".xlsm"):
        book = openpyxl.load_workbook(path, data_only=True)
    else:
        raise CannotDo(f"Excel doesn't open {path.name} as sheets.")
    lines = []
    for sheet in book.worksheets:
        lines.append(f"Sheet {sheet.title}")
        for number, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            if number > ROWS_OF_A_SHEET:
                lines.append(f"  (scroll for {sheet.max_row - ROWS_OF_A_SHEET} more rows)")
                break
            lines.append(f"  {number}: "
                         + " | ".join("" if cell is None else str(cell) for cell in row))
    return lines


# --- What was done, kept from one command to the next -----------------------------------------


def _kept_json(name: str) -> list[Any]:
    path = KEPT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def _keep_json(name: str, held: list[Any]) -> None:
    (KEPT / name).write_text(json.dumps(held, indent=1), encoding="utf-8")


def _copy_folders(source: Path, target: Path) -> None:
    for name in WRITTEN_TO:
        if (source / name).is_dir():
            shutil.copytree(source / name, target / name)


def _take(act: list[str], number: int) -> list[str]:
    """An act as it is kept: the text pasted from a file typed, and a file chosen copied, as
    either file may change later."""
    does, *words = act
    if does == "paste":
        return ["type", words[0], _file(words[1]).read_text(encoding="utf-8-sig")]
    if does != "upload":
        return act
    path, kept = _file(words[1]), KEPT / "files" / str(number)
    kept.parent.mkdir(exist_ok=True)
    shutil.copyfile(path, kept)
    return [does, words[0], path.name, str(kept)]


def _do(notebook: Notebook, act: list[str]) -> None:
    """Do one act. What a control's own code raises shows nowhere on a notebook's screen, so it
    goes in the loop's file of errors."""
    does, *words = act
    method: Callable[..., None] = getattr(notebook, does)
    try:
        method(*words)
    except CannotDo:
        raise
    except Exception:
        with (KEPT / ERRORS).open("a", encoding="utf-8") as errors:
            errors.write(f"{act}\n{traceback.format_exc()}\n")


def _do_again(notebook: Notebook, acts: list[dict[str, Any]]) -> None:
    """Do what was done since the kernel started, in a folder beside the notebook's own, which
    is gone afterwards: each act finds inputs/ and outputs/ as it found them then."""
    if not acts:
        return
    opened, *others = acts
    notebook.path = Path(opened["act"][1])
    notebook.cells = notebook_runner.code_cells(notebook.path)
    notebook.restart()
    with tempfile.TemporaryDirectory(dir=notebook.path.parent.parent, prefix=".") as place:
        for each in others:
            for name in WRITTEN_TO:
                shutil.rmtree(Path(place) / name, ignore_errors=True)
            _copy_folders(KEPT / "before" / str(each["number"]), Path(place))
            does, *words = each["act"]
            with contextlib.chdir(Path(place)):
                if does in ("cell", "rerun"):
                    notebook._run(words[0])
                else:
                    _do(notebook, each["act"])


class Desk:
    """A person at the notebook: what they do, kept, and what they see."""

    def __init__(self) -> None:
        KEPT.mkdir(parents=True, exist_ok=True)
        self.acts: list[dict[str, Any]] = _kept_json(ACTS)
        self.notebook = Notebook()

    def do(self, act: list[str]) -> None:
        """Do an act, and keep it with what it found."""
        history = _kept_json(HISTORY)
        number = len(history) + 1
        act = _take(act, number)
        notebook = self.notebook
        starts_afresh = act[0] in ("open", "restart")
        if not starts_afresh:
            before = KEPT / "before" / str(number)
            shutil.rmtree(before, ignore_errors=True)  # one left by an act that wasn't done
            before.mkdir(parents=True)
            _copy_folders(notebook._folder(), before)
        with contextlib.chdir(Path.cwd() if act[0] == "open" else notebook._folder()):
            _do(notebook, act)
        ran = ""
        if act[0] in ("cell", "rerun"):
            ran = notebook.cells[-1 if act[0] == "cell" else int(act[1]) - 1]
            act = [act[0], ran]
        if starts_afresh:
            self.acts = []
            act = ["open", str(notebook.path)]
        self.acts.append({"number": number, "act": act})
        _keep_json(ACTS, self.acts)
        _keep_json(HISTORY, [*history, {
            "act": act[0], "ran": ran, "notebook": notebook.path.name,
            "showed_controls": notebook.shown is not None}])

    def see(self, look: list[str]) -> list[str]:
        """What a look shows, which changes nothing."""
        does, *words = look
        if does == "sheets":
            return _workbook_lines(_file(words[0]))
        shown = self.notebook.shown
        if does == "look":
            return self.notebook.lines(is_whole=True)
        if shown is None:
            raise CannotDo("The notebook shows no controls. Run the cell that shows them.")
        if does == "list":
            return screen.choices_of(self.notebook._control(words[0], "Dropdown"))
        if does == "unfold":
            return screen.folded_lines(shown, words[0])
        return [screen.pointed_at(shown, words[0])]

    def told(self, asked: list[str]) -> list[str]:
        """Do or look, as `asked` says, and what is seen then."""
        does, *words = asked
        wanted = {**ACTS_ARE, **LOOKS_ARE}.get(does)
        if wanted is None:
            raise CannotDo(f"There is no {does!r}. Run it alone to read what there is.")
        if len(words) != wanted:
            raise CannotDo(f"{does} takes {wanted} words or texts, each in quotes.")
        if does in LOOKS_ARE:
            return self.see(asked)
        self.do(asked)
        return self.notebook.lines(is_whole=False)


def play(asked: list[list[str]]) -> list[str]:
    """Do each of `asked`, one after another in one Python, as main does each in its own; what
    is seen after the last. Dev's tests play a whole run so."""
    desk, seen = Desk(), []
    for each in asked:
        seen = desk.told(each)
    return seen


def main(arguments: list[str]) -> int:
    for stream in (sys.stdout, sys.stdin):
        stream.reconfigure(encoding="utf-8")
    if not arguments:
        print(__doc__)
        return 0
    desk = Desk()
    if arguments[0] not in ("open", "sheets"):
        _do_again(desk.notebook, desk.acts)
    if arguments[-1] == "-":
        arguments[-1] = sys.stdin.read().rstrip("\n")
    try:
        print("\n".join(desk.told(arguments)))
    except CannotDo as why:
        print(f"Not done. {why}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
