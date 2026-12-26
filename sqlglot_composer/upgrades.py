"""Upgrades: a Project's files carried from the Toolbox version that last wrote them to this
one.

project.upgrade() runs, in order, each version's step from the Project's version, which
admin/project_version.txt holds, to the Toolbox's, which its version.txt holds. A step makes
the changes that need no judgement, copying each file it rewrites into admin/removed/ first, and
marks each change that needs you: a `# UPGRADE <version>: <what to change>` comment at the
line, and a box in admin/upgrade_<version>.md. project.check() lists every mark still in the
Project. An Upgrade changes files only: it never sends anything to the warehouse, and it never
moves, renames or takes out a file under scheduled_runs/, since a scheduler may find each
Scheduled run by its path. It changes an import from references/ in one, adds a line where 9's
star import would take the place of a name of yours, and no more. It marks nothing there: what
waits on you is a box in the checklist alone (ADR 0022).

An Upgrade starts at the version in admin/project_version.txt, from 8.10 on.

The Upgrade to 9 first copies the Project into admin/upgrade_unfinished.zip, and deletes it as
its last act. A file of that name says an Upgrade was stopped partway: the next
project.upgrade() or project.check() puts the Project back from it before anything else.
"""

from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import json
import re
import tokenize
import zipfile
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from .notebooks import (read_cells, read_cells_if_readable,
                        write_cell_text, write_notebook)
from .project_templates import CONNECT_LINES, CONNECT_PLACEHOLDER
from .core.refusals import refuse
from .sql_builder.core.shared import (
    counted, in_words, singular_or_plural, split_table_name,
)
from .project_files import (
    BUILDING_BLOCK, COPY_FOLDERS, PROJECT_PARTS, REFERENCE, REGISTRY, SCHEDULED_RUN,
    TABLE_FOLDER, UNFINISHED, FilesBefore, PythonFile, Registry, code_files, files_under,
    project_log, python_text, read_python, table_name_of_stem, table_notebook,
    table_references, table_stem,
)
from .project_log import PROJECT_VERSION
from .project_shared import record_after_a_change
from .table_files import REFERENCE_SHEET
from .upgrade_files import (
    BATCHES, BATCH_RECORD, FINISHED, FRESH, PROMOTED, STATEMENT, content_hash, dev_code_hash,
    json_record, originals_converted, promoted_record, reference_hash,
)
from .upgrade_notebooks import (
    DECISIONS_CELL, WORKFLOW_PATH_LINES, admin_notebook_cells, given_inputs, input_line,
    inputs_cell, notebook_cells, notebook_path, step_name_of,
)
from .upgrade_tables import WRITE_COMMENT, WRITE_START, CannotCarry, References
from .upgrade_templates import TEMPLATES
from .upgrade_workflows import DECISIONS_NAME, WORKFLOWS, Workflow

if TYPE_CHECKING:  # upgrade_runs.py imports this file, so its name is for the hints alone
    from . import upgrade_runs

FIRST_UPGRADABLE = "8.10"
PROJECT_VERSION_TEXT = (
    "{version}\n"
    "# The Toolbox version that last wrote this Project: Project.start() and "
    "project.upgrade()\n"
    "# write it, so don't edit it.\n"
)
# A mark a step leaves for you, such as "# UPGRADE 8.13: change this Template".
MARK = "# UPGRADE {version}: {what}"
MARK_LINE = re.compile(r"#\s*UPGRADE (?P<version>\d+\.\d+): (?P<what>.+)")
# What isn't yours to mark or search: the Toolbox copied in, and what was archived.
NOT_SEARCHED = ("sqlglot_composer", "admin/removed")


def version_numbers(version: str) -> tuple[int, ...]:
    """A version as numbers to compare, such as (8, 10) for "8.10"."""
    return tuple(int(part) for part in version.split("."))


def is_older(version: str, *, than: str) -> bool:
    """Whether `version` comes before `than`, such as 8.9 before 8.10."""
    return version_numbers(version) < version_numbers(than)


def is_version(text: str) -> bool:
    """Whether `text` is written as a version is, such as "8.10"."""
    return re.fullmatch(r"\d+\.\d+", text) is not None


def is_upgradable(version: str) -> bool:
    """Whether `version` is a version, such as "8.10", an Upgrade can start from."""
    return (is_version(version)
            and not is_older(version, than=FIRST_UPGRADABLE))


def steps_between(start_from: str, to: str) -> list[str]:
    """The versions whose steps carry a Project from `start_from` to `to`, oldest first."""
    return [version for version in sorted(STEPS, key=version_numbers)
            if is_older(start_from, than=version) and not is_older(to, than=version)]


def project_version(root: Path) -> str | None:
    """The Toolbox version that last wrote the Project at `root`, or None if it records none."""
    path = root / PROJECT_VERSION
    if not path.is_file():
        return None
    # utf-8-sig, since an editor that saves a byte-order mark puts one at the start of line 1.
    lines = path.read_text(encoding="utf-8-sig").split("\n")
    return lines[0].strip() or None


def write_project_version(root: Path, version: str) -> None:
    """Record that `version` of the Toolbox last wrote the Project at `root`."""
    (root / PROJECT_VERSION).write_text(PROJECT_VERSION_TEXT.format(version=version),
                                        encoding="utf-8")


class Upgrade:
    """One version's step at work on a Project: what it changed, and what it marked for you.

    `add_what_start_lacks` adds to the Project at the root it is given what this Toolbox's
    project.start() makes that the Project lacks, writing over nothing, and gives each path it
    added.
    """

    def __init__(self, root: Path, version: str, archive: Path,
                 add_what_start_lacks: Callable[[Path], list[str]], *,
                 target: str = "") -> None:
        self.root = root
        self.version = version
        self.target = target or version
        self._archived: set[str] = set()
        self.archive = archive
        self.changed: list[str] = []
        # Each table the step to 9 made a file for, with the 8.x files it was made from.
        self.planned_tables: dict[str, list[str]] = {}
        # Each mark as [file, cell or None, the line the mark is on, what to change]: a later
        # mark above it in the same place moves it down.
        self._marks: list[list[str | int | None]] = []
        # Each table that couldn't be imported before the step to 9, which upgrade_driver finds.
        self.broken_before: set[str] = set()
        # The name each of them stopped at, where nothing in its # logic cell gave it.
        self.names_lacked: dict[str, str | None] = {}
        # Each table that didn't work in 8.x either, each Building block, by its path, and
        # each Table notebook whose Table reference 9 can't carry, by its path.
        self.never_worked: set[str] = set()
        # Each table whose create() and write() both stopped in 8.x too.
        self.never_built: set[str] = set()
        # Each table whose logic asked the closed warehouse as it was imported, which
        # upgrade_driver finds; and what stands in for its file while a table that reads it is
        # compared: the text the file would have without its logic, by the table's name.
        self.asks_on_import: set[str] = set()
        self.columns_alone: dict[str, str] = {}
        # Each table and each file the step to 9 left as it was, as nothing that works needs it.
        self.left: set[str] = set()
        # Each box of a file no mark is in, as the checklist lists it.
        self.boxes: list[str] = []
        # What the checklist says of the Scheduled runs as a whole.
        self.about_runs: list[str] = []
        self._add_what_start_lacks = add_what_start_lacks
        # How many Decision lines wait on you once the step to 9 is done.
        self.decisions_waiting = 0
        # What to say of the tables an older convert made that their scripts don't bear out, and
        # how many they are.
        self.tables_to_settle: list[str] = []
        self.settle_count = 0

    def add_what_start_makes(self) -> None:
        """Add each folder, admin notebook and Template project.start() makes that the Project
        lacks, writing over nothing."""
        self.changed += [f"added {path}" for path in self._add_what_start_lacks(self.root)]

    def add(self, relative: str, text: str) -> None:
        """Write a file the Project lacks, writing over nothing."""
        path = self.root / relative
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            self._archived.add(relative)  # no original to keep, should a mark go in it
            self.changed.append(f"added {relative}")

    def rewrite(self, relative: str, text: str, said: str = "", *,
                newline: str | None = None, encoding: str = "utf-8") -> None:
        """Write a file's new text, once the file as it was is kept in the archive; the
        checklist says `said` of it, or that it was rewritten."""
        self._archive_original(relative)
        (self.root / relative).write_text(text, encoding=encoding, newline=newline)
        self.changed.append(said or f"rewrote {relative}")

    def rewrite_notebook(self, relative: str, cells: list[tuple[str, str]],
                         said: str = "") -> None:
        """Write a notebook's new cells, once the notebook as it was is kept in the archive;
        the checklist says `said` of it, or that it was rewritten."""
        self._archive_original(relative)
        write_notebook(self.root / relative, cells)
        self.changed.append(said or f"rewrote {relative}")

    def rewrite_cells(self, relative: str, texts: dict[int, str], said: str) -> None:
        """Write the new text of each cell of a notebook `texts` holds, by its number counted
        from 1, every cell counted, once the notebook as it was is kept in the archive,
        leaving the rest of the notebook, a cell's tags and output too, as it is; the checklist
        says `said` of it."""
        self._archive_original(relative)
        for number, text in texts.items():
            write_cell_text(self.root / relative, number, text)
        self.changed.append(said)

    def mark(self, relative: str, line: int, what: str, cell: int | None = None) -> None:
        """Put `# UPGRADE <version>: <what>` above the whole statement that line `line` of a
        .py file, or of cell `cell` of a notebook, is in, at its indent, and list it for the
        checklist. Lines and cells count from 1, every cell counted, text cells too, as the
        file reads before this mark. A statement already marked so gets no second mark.
        The file as it was is kept in the archive first. A mark moves the lines below it down
        one, and the checklist follows each earlier mark it moves.

        A file in scheduled_runs/ is never marked: the line gets its box alone."""
        if relative.startswith(f"{SCHEDULED_RUN.folder}/"):
            self.add_box(relative, cell, line, what)
            return
        path = self.root / relative
        mark = MARK.format(version=self.version, what=what)
        if cell is None:
            file = read_python(path)
            if file is None:
                self.add_box(relative, cell, line, "Python can't read this file as it is "
                             f"saved, so it has no mark. If you still use it: {what}")
                return
            text = file.text
        else:
            _, text = read_cells(path)[cell - 1]
        self._archive_original(relative)
        line = _line_for_mark(text, line, mark,
                              relative if cell is None else f"{relative}, cell {cell}")
        if line > 1 and text.split("\n")[line - 2].strip() == mark:
            return
        marked = _text_with_mark(text, line, mark)
        if cell is not None:
            write_cell_text(path, cell, marked)
        else:
            path.write_text(marked, encoding=file.encoding, newline="")
        for earlier in self._marks:
            if earlier[:2] == [relative, cell] and earlier[2] >= line:
                earlier[2] += 1
        self._marks.append([relative, cell, line, what])

    @property
    def marks(self) -> list[str]:
        """Each mark this step left, as the checklist lists it, such as
        "references/ops__jobs.py, line 12: say which call this is"."""
        listed = []
        for relative, cell, line, what in self._marks:
            if cell is None:
                listed.append(f"{relative}, line {line}: {what}")
            else:
                listed.append(f"{relative}, cell {cell}, line {line}: {what}")
        return listed

    def add_box(self, relative: str, cell: int | None, line: int, what: str) -> None:
        """Give the checklist a box for a line of a file the Upgrade leaves as it is, its cell
        and line counted from 1, as mark counts them."""
        place = f"{relative}, line {line}"
        if cell is not None:
            place = f"{relative}, cell {cell}, line {line}"
        self.say(place, what)

    def say(self, relative: str, what: str) -> None:
        """Give the checklist a box for a whole file, or for a place in one."""
        self.boxes.append(f"{relative}: {what}")

    def retire(self, relative: str, why: str = "which this version no longer has") -> None:
        """Take a file this version no longer has out of the Project, once it is kept in the
        archive; the checklist says `why` after it."""
        self.archive_copy(relative)
        self.changed.append(f"archived {relative}, {why}")

    def archive_copy(self, relative: str) -> None:
        """Move a file into the archive, with nothing on the checklist."""
        self._archive_original(relative)
        (self.root / relative).unlink()

    def _archive_original(self, relative: str) -> None:
        """Copy the file as it is into the archive, unless this step did already."""
        archived = self.archive / relative
        if relative in self._archived:
            return
        _check_upgrade_destination(self.root / relative, self.root, allow_file=True)
        _check_upgrade_destination(archived, self.root)
        archived.parent.mkdir(parents=True, exist_ok=True)
        archived.write_bytes((self.root / relative).read_bytes())
        self._archived.add(relative)

    @property
    def checklist_path(self) -> str:
        """Where this step's checklist goes, such as admin/upgrade_8.13.md."""
        return f"admin/upgrade_{self.version}.md"

    def _records_version(self) -> bool:
        return self.target != "9.0" or self.version == self.target

    def finish(self, upgraded_from: str, when: str) -> None:
        """Keep the previous files, write the checklist and record a completed Upgrade.

        Only the last step of the Upgrade to 9 replaces the original version file.
        """
        if self.version == "9.0":
            self._archive_original(PROJECT_VERSION.as_posix())
        path = self.root / self.checklist_path
        if path.is_file():
            self._archive_original(self.checklist_path)
        path.write_text(self.checklist(upgraded_from, when), encoding="utf-8")
        if self._records_version():
            write_project_version(self.root, self.version)

    def report_line(self) -> str:
        """What project.upgrade() says of this step, once it has run."""
        if self.tables_to_settle:
            tables = counted(self.settle_count, "converted table")
            return (f"{self.version}: {tables} to check, as an older Toolbox converted "
                    f"{singular_or_plural(self.settle_count, 'it', 'them')}. Start "
                    f"with For you to do in {self.checklist_path}.")
        if self.boxes:
            boxes = counted(len(self.marks) + len(self.boxes), "thing")
            return (f"{self.version}: {boxes} for you to look at, each a box in "
                    f"{self.checklist_path}.")
        if not self.marks and self.decisions_waiting:
            waiting = singular_or_plural(self.decisions_waiting, "waits", "wait")
            return (f"{self.version}: {counted(self.decisions_waiting, 'Decision')} still "
                    f"{waiting} on you. List them with print(project.check()), as "
                    f"{self.checklist_path} says.")
        if not self.marks:
            return (f"{self.version}: nothing to change by hand. {self.checklist_path} lists "
                    "what it did.")
        if self.target == "9.0":
            marks = counted(len(self.marks), "mark")
            return f"{self.version}: {marks} to review in {self.checklist_path}."
        changes = counted(len(self.marks), "change")
        return (f"{self.version}: {changes} for you to make, each marked "
                f"`# UPGRADE {self.version}:`, and listed in {self.checklist_path}.")

    def checklist(self, upgraded_from: str, when: str) -> str:
        """admin/upgrade_<version>.md: what this step did, and a box for each mark it left."""
        lines = [f"# Upgrade to {self.version}", "",
                 f"project.upgrade() carried this Project from {upgraded_from} to "
                 f"{self.version} on {when}.", "", "## Done for you", ""]
        lines += [f"- {change}" for change in self.changed]
        if self._records_version():
            lines.append(f"- recorded {self.version} in {PROJECT_VERSION.as_posix()}")
        if self.archive.exists():
            lines += ["", f"Each file it changed or marked is kept as it was in "
                      f"{self.archive.relative_to(self.root).as_posix()}/."]
        if self.about_runs:
            lines += ["", "## Your Scheduled runs", ""]
            lines += [f"- {said}" for said in self.about_runs]
        lines += ["", "## For you to do", ""]
        if self.boxes:
            lines += ["No mark is in the files below: each is as it was, in its place or, "
                      "where its line says so, in admin/removed/. Count "
                      "notebook cells from 1, including text cells. Do what a line says, or "
                      "nothing if it is right as it is, then tick its box by writing [x] for "
                      "[ ].", ""]
            lines += [f"- [ ] {box}" for box in self.boxes]
            lines.append("")
        if self.tables_to_settle:
            lines += ["Each table below was converted by an older Toolbox, and its file "
                      "doesn't do what its script does, or couldn't be checked against it. "
                      "project.check() names each one until it is settled.", ""]
            lines += [f"- [ ] {line}" for line in self.tables_to_settle]
            lines.append("")
        if self.decisions_waiting:
            waiting = singular_or_plural(self.decisions_waiting, "waits", "wait")
            lines += [f"{counted(self.decisions_waiting, 'Decision')} still {waiting} on you. "
                      "Run print(project.check()) to list each line, then answer it in its "
                      "table's .py file.", ""]
        if self.marks:
            lines += [f"Look for `# UPGRADE {self.version}:`. Count notebook cells from 1, "
                      "including text cells.", ""]
            if self.target == "9.0" and self.version != "9.0":
                lines += ["If a mark is now only in admin/removed/, tick its box and leave "
                          "the archived file alone.", ""]
            lines += ["For each remaining item, make the change, delete the mark and tick "
                      "its box here by writing [x] for [ ]. Run project.check() to find "
                      "any marks left in your files.", ""]
            lines += [f"- [ ] {mark}" for mark in self.marks]
        elif not self.boxes and not self.decisions_waiting and not self.tables_to_settle:
            lines.append(f"Nothing: {self.version} needs nothing changed by hand.")
        return "\n".join(lines) + "\n"


def _parsed(text: str) -> ast.Module | None:
    """A cell's or file's code, or None for text Python can't read."""
    try:
        return ast.parse(without_magics(text))
    except (SyntaxError, ValueError):
        return None


def _line_for_mark(text: str, line: int, mark: str, file: str) -> int:
    """The first line of the statement line `line` is in, or the nearest line above it where
    a mark leaves the code as Python read it: never inside a string or after a backslash."""
    from .upgrade_tables import first_line_of  # it imports what imports this file

    tree = _parsed(text)
    written = text.split("\n")[line - 1].strip()
    if tree is None or not written or written.startswith("#"):
        return line
    around = [node for node in ast.walk(tree) if isinstance(node, ast.stmt)
              and first_line_of(node) <= line <= node.end_lineno]
    if around:
        line = max(first_line_of(node) for node in around)
    before = ast.dump(tree)
    for above in range(line, 0, -1):
        marked = _parsed(_text_with_mark(text, above, mark))
        if marked is not None and ast.dump(marked) == before:
            return above
    refuse(what=f"project.upgrade() found no line for a mark above line {line} of "
           f"{file}.",
           why="A mark is an # UPGRADE comment, and here it would change what the code does.",
           fix=f"Put the statement at that line on lines of its own: {written}",
           error=ValueError)


def _text_with_mark(text: str, line: int, mark: str) -> str:
    """`text` with `mark` put above its line `line`, counted from 1, at that line's indent."""
    lines = text.split("\n")
    marked = lines[line - 1]
    if "\r\n" in text:
        mark += "\r"
    lines.insert(line - 1, marked[:len(marked) - len(marked.lstrip())] + mark)
    return "\n".join(lines)


def marks_in(root: Path, pattern: re.Pattern[str]) -> list[str]:
    """Each line of the Project's .py files and notebooks' cells that `pattern` matches, as
    "<file>, line <n>: <the line>", or "<file>, cell <c>, line <n>: ...", outside the Toolbox's
    folder and admin/removed/. A notebook Jupyter couldn't open is passed over."""
    found = []
    for path in _searched_files(root):
        relative = path.relative_to(root).as_posix()
        for place, text in _searched_texts(path):
            for number, line in enumerate(text.split("\n"), 1):
                if pattern.search(line):
                    found.append(f"{relative}{place}, line {number}: {line.strip()}")
    return found


def _searched_files(root: Path) -> list[Path]:
    """The Project's own .py files and notebooks, which marks_in searches."""
    return [path for path in code_files(root)
            if _is_searched(path.relative_to(root).as_posix())]


def upgrade_parts(root: Path) -> tuple[str, ...]:
    """Also restore marks 8.12 or 8.13 left on scripts outside the usual Project folders."""
    others = []
    for path in _searched_files(root):
        relative = path.relative_to(root)
        if relative.parts[0] not in PROJECT_PARTS:
            others.append(relative.as_posix())
    return (*PROJECT_PARTS, *others)


@contextlib.contextmanager
def put_back_unless_finished(root: Path) -> Iterator[None]:
    """Run the Upgrade to 9 in the block. If it raises, put the Project back as it was, as
    put_back_if_refused does. If the process is killed, UNFINISHED stays, and
    put_back_unfinished puts the Project back from it."""
    before = FilesBefore(root, upgrade_parts(root))
    kept = root / UNFINISHED
    try:
        _write_unfinished(root, before.bytes_by_path)
        # put_back takes out each file it doesn't know, and this one must go last.
        before.bytes_by_path[kept] = kept.read_bytes()
        yield
    except BaseException:
        before.put_back()
        kept.unlink(missing_ok=True)
        raise
    kept.unlink()


def _write_unfinished(root: Path, bytes_by_path: dict[Path, bytes | None]) -> None:
    """Copy each file and folder into UNFINISHED but those in admin/removed/, which an Upgrade
    only adds to. It gets its name once it is whole, so one killed here changed nothing."""
    writing = (root / UNFINISHED).with_suffix(".partial")
    with zipfile.ZipFile(writing, "w", zipfile.ZIP_DEFLATED) as kept:
        for path, content in bytes_by_path.items():
            relative = path.relative_to(root).as_posix()
            if not _is_put_back(relative):
                continue
            if content is None:
                kept.writestr(f"{relative}/", b"")
            else:
                kept.writestr(relative, content)
    writing.replace(root / UNFINISHED)


def _is_put_back(relative: str) -> bool:
    """Whether put_back_unfinished puts back a path in the Project: all but admin/removed/ and
    the copy itself."""
    if relative in (UNFINISHED.as_posix(), UNFINISHED.with_suffix(".partial").as_posix()):
        return False
    return relative != "admin/removed" and not relative.startswith("admin/removed/")


def _read_unfinished(root: Path) -> dict[Path, bytes | None]:
    """Each file UNFINISHED holds, by its path, with its bytes, and each folder, with None."""
    try:
        with zipfile.ZipFile(root / UNFINISHED) as kept:
            return {root / name: None if name.endswith("/") else kept.read(name)
                    for name in kept.namelist()}
    except zipfile.BadZipFile:
        refuse(what=f"{UNFINISHED.as_posix()} can't be read.",
               why="It holds the Project as it was before an Upgrade that was stopped partway.",
               fix="Restore the Project from a backup of yours, without that file. Then run "
               "project.upgrade() again.",
               error=ValueError)


def put_back_unfinished(root: Path) -> str | None:
    """Put the Project back as it was before an Upgrade that was killed partway, and say so;
    None when none was. Nothing is deleted: each file written or changed since goes to a folder
    in admin/removed/. A Scheduled run's file never leaves its path, and what was logged since
    stays logged. Killed itself, it starts again at the next call: UNFINISHED goes last."""
    from . import project, upgrade_admin  # they import what imports this file

    if not (root / UNFINISHED).is_file():
        return None
    before = _read_unfinished(root)
    scripts = [path.relative_to(root) for path in before
               if path.relative_to(root).parts[0] not in PROJECT_PARTS]
    parts = (*PROJECT_PARTS, *(path.as_posix() for path in scripts))
    now = {path: content for path, content in FilesBefore(root, parts).bytes_by_path.items()
           if _is_put_back(path.relative_to(root).as_posix())}
    kept = {path for path, content in now.items() if content is not None
            and _is_kept_since(path.relative_to(root), before.get(path), content)}
    log = root / project.LOG
    changed = [path for path, content in now.items() if content is not None
               and before.get(path) != content and path not in kept]
    aside = _set_aside(root, changed, stays=log)
    _remove_new_empty_folders(before, now)
    for path in sorted(before, key=lambda path: len(path.parts)):
        content = before[path]
        if content is None:
            path.mkdir(parents=True, exist_ok=True)
        elif now.get(path) != content and path not in kept and path != log:
            _write_whole(root, path, content)
    if log in changed:
        # Last, since the 8.x logs put back above tell the Upgrade's rows from the later ones.
        content = upgrade_admin.log_with_sends_since(root, before.get(log), now[log])
        if content is None:
            log.unlink()
        else:
            _write_whole(root, log, content)
    elif log in before and log not in now:
        _write_whole(root, log, before[log])
    (root / UNFINISHED).unlink()
    said = ("An Upgrade was stopped partway, so the Toolbox has put the Project back as it was "
            "before that Upgrade.")
    if aside is not None:
        said += (" What the Upgrade had written, and anything you changed since, is in "
                 f"{aside.relative_to(root).as_posix()}/.")
    return said


def _is_kept_since(relative: Path, before: bytes | None, now: bytes) -> bool:
    """Whether a file stays as it is now when a killed Upgrade is put back. In scheduled_runs/
    an Upgrade only rewrites the notebooks and .py files it found, so any other, such as a
    run_log.csv, is a Scheduled run's own. An 8.x log that only grew has later lines."""
    from . import unchecked  # it imports what imports this file

    if relative.parts[0] == "scheduled_runs":
        return before is None or relative.suffix not in (".ipynb", ".py")
    if relative in (unchecked.SENT, project_log(Path())):
        return before is not None and now.startswith(before)
    return False


def _write_whole(root: Path, path: Path, content: bytes) -> None:
    """Write a file in one step, so whatever reads its path finds the old file or the new."""
    writing = (root / UNFINISHED).with_suffix(".partial")
    writing.write_bytes(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    writing.replace(path)


def _set_aside(root: Path, changed: list[Path], *, stays: Path) -> Path | None:
    """Move each changed file to a new folder in admin/removed/, or copy it there when it is
    `stays` or a Scheduled run's, which a scheduler finds by its path. The new folder, if any
    file needed it."""
    from . import unchecked  # it imports what imports this file

    stamp = unchecked.now().strftime(unchecked.TIME_IN_A_NAME)
    aside = root / "admin" / "removed" / f"{stamp}-unfinished_upgrade"
    number = 2
    while aside.exists():
        aside = aside.with_name(f"{stamp}-{number}-unfinished_upgrade")
        number += 1
    for path in changed:
        if "__pycache__" in path.parts:
            path.unlink()  # Python's own, written again at the next import
            continue
        relative = path.relative_to(root)
        target = aside / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if path == stays or relative.parts[0] == "scheduled_runs":
            target.write_bytes(path.read_bytes())
        else:
            path.replace(target)
    return aside if aside.exists() else None


def _remove_new_empty_folders(before: dict[Path, bytes | None],
                              now: dict[Path, bytes | None]) -> None:
    """Take out each folder made since the Upgrade began that is empty."""
    here = Path.cwd().resolve()
    for path in sorted(now.keys() - before.keys(), reverse=True):
        if path.is_dir() and not any(path.iterdir()) and not here.is_relative_to(path):
            path.rmdir()


def files_in_use(root: Path) -> list[Path]:
    """The files _searched_files gives, but for the records papermill saved of past runs."""
    from . import upgrade_runs  # it imports this file

    return [path for path in _searched_files(root) if not (
        path.relative_to(root).parts[0] == SCHEDULED_RUN.folder
        and upgrade_runs.is_saved_output(path))]


def is_named_elsewhere(root: Path, block: str) -> bool:
    """Whether any other code of the Project names a Building block, by its path."""
    word = re.compile(rf"\b{re.escape(Path(block).stem)}\b")
    texts = []
    for path in files_in_use(root):
        relative = path.relative_to(root)
        if relative.as_posix() != block and relative.parts[0] != "admin":
            texts += [text for _, kind, text in texts_of(path) if kind == "code"]
    return any(word.search(text) for text in texts)


def _is_searched(relative: str) -> bool:
    """Whether marks_in searches a path in the Project: one outside the Toolbox's folder and
    admin/removed/."""
    for skipped in NOT_SEARCHED:
        if relative == skipped or relative.startswith(f"{skipped}/"):
            return False
    return True


def _searched_texts(path: Path) -> list[tuple[str, str]]:
    """The texts marks_in searches in a file, each after the words that name its place: a .py
    file's whole text, after "", or each notebook cell's, after ", cell <c>"."""
    return [("" if cell is None else f", cell {cell}", text)
            for cell, _, text in texts_of(path)]


def texts_of(path: Path) -> list[tuple[int | None, str, str]]:
    """A file's texts, each as (its cell, its kind, its text): a .py file's whole text, as
    (None, "code", ...), or each notebook cell's, counted from 1; none of a notebook Jupyter
    couldn't open."""
    if path.suffix == ".py":
        file = read_python(path)
        if file is not None:
            return [(None, "code", python_text(path))]
        # errors="replace": a stray byte in a file of yours never stops the search.
        return [(None, "code", path.read_text(encoding="utf-8", errors="replace"))]
    cells = read_cells_if_readable(path) or []
    return [(number, kind, text) for number, (kind, text) in enumerate(cells, 1)]


def is_other_language(text: str) -> bool:
    """A cell magic such as %%sql gives the whole body to another language.
    Magics like %%time still run the Python in the cell."""
    if not text.lstrip().startswith("%%"):
        return False
    return text.split()[0] not in ("%%time", "%%timeit", "%%capture", "%%prun", "%%debug")


# A line Jupyter runs itself: %magic, !command, or either one's result given to a name; and
# help, name? or ?name.
_JUPYTERS_LINE = re.compile(
    r"(?P<indent>\s*)(?:(?P<given>[\w., ]+?)\s*=\s*)?[%!].*|"
    r"(?P<before_help>\s*)(?:\?{1,2}[\w.%]+|[\w.%*]+\?{1,2})\s*")


def without_magics(text: str) -> str:
    """A cell's code as Python reads it, each line keeping its number: what Jupyter runs itself
    is written pass, or None for a name it gives. Text that is Python as it stands is left so,
    such as a call whose next line starts % day)."""
    if is_other_language(text):
        return ""
    try:
        ast.parse(text)
        return text
    except (SyntaxError, ValueError):
        pass
    lines = text.split("\n")
    goes_on = False
    for number, line in enumerate(lines):
        found = _JUPYTERS_LINE.fullmatch(line.rstrip("\r"))
        if goes_on:
            lines[number] = ""
        elif found is None or not _is_a_statements_start("\n".join(lines[:number])):
            continue
        else:
            given = found["given"]
            indent = found["indent"] or found["before_help"] or ""
            lines[number] = f"{indent}{given} = None" if given else f"{indent}pass"
        goes_on = line.rstrip().endswith("\\")
    return "\n".join(lines)


def _is_a_statements_start(above: str) -> bool:
    """Whether a new statement can start below the code `above`: not inside a bracket or a
    string, nor after a backslash."""
    try:
        list(tokenize.generate_tokens(io.StringIO(f"{above}\n").readline))
    except (tokenize.TokenError, SyntaxError):
        return False
    return not above.rstrip().endswith("\\")


def _write_templates_again(upgrade: Upgrade, before: dict[str, str], mark: str) -> None:
    """Write again each Template still as the version before wrote it, its hash in `before`,
    and mark each you changed with `mark`; one already as this Toolbox writes it is left as it
    is."""
    for name, digest in before.items():
        relative = f"admin/templates/{name}.py"
        path = upgrade.root / relative
        if not path.is_file():
            continue
        text = python_text(path)
        if text == TEMPLATES[name]:
            continue
        if hashlib.sha256(text.encode("utf-8")).hexdigest() == digest:
            upgrade.rewrite(relative, TEMPLATES[name])
        else:
            upgrade.mark(relative, 1, mark)


def _take_out(upgrade: Upgrade, folder: Path, why: str) -> None:
    """Archive each file in a folder, saying `why`, and take the folder out, deepest first, so
    each folder is empty when it goes."""
    for path in sorted(folder.rglob("*"), reverse=True):
        if path.is_file():
            upgrade.retire(path.relative_to(upgrade.root).as_posix(), why)
        else:
            path.rmdir()
    folder.rmdir()


def _workflow_cells_with_yours(root: Path, workflow: Workflow,
                               path_lines: list[str]) -> list[tuple[str, str]]:
    """A Workflow notebook's cells as this version writes them, with each name its names cell
    gave, and each step cell the user writes in, one whose call holds a ... to fill in."""
    given = given_inputs(root, workflow)
    path = notebook_path(root, workflow)
    written = _step_cells_written(path)
    marks = _marks_above(path, workflow)
    answered = _decisions_cell_answered(path)
    cells = []
    step = None
    for kind, text in notebook_cells(workflow, path_lines):
        if kind == "markdown":
            step = step_name_of(text) or step
        elif text == inputs_cell(workflow):
            text = _names_cell_with_given(workflow, given, marks)
        elif text == DECISIONS_CELL and answered is not None:
            text = answered
        elif step in written and "..." in text and _written_in(written[step], text):
            text = written[step]
        cells.append((kind, text))
    top = _marks_on_top(path)
    if top and cells:
        cells[0] = (cells[0][0], "\n".join([*top, cells[0][1]]))
    return cells


def _marks_on_top(path: Path) -> list[str]:
    """Each UPGRADE mark an earlier step left on a notebook's first lines, as 8.3's left on the
    convert notebook's, to keep above the first cell once it is written again."""
    cells = read_cells_if_readable(path) if path.is_file() else None
    if not cells:
        return []
    marks = []
    for line in cells[0][1].split("\n"):
        if not MARK_LINE.search(line):
            break
        marks.append(line)
    return marks


def _decisions_cell_answered(path: Path) -> str | None:
    """A Workflow notebook's decisions cell as you wrote it, to keep once the notebook is
    written again: one you answered in, or that imports a Run value's function; None when it
    is as the Toolbox writes it, DECISIONS = {} with its comment."""
    cells = read_cells_if_readable(path) if path.is_file() else None
    for kind, text in cells or []:
        lines = text.split("\n")
        decisions = f"{DECISIONS_NAME} ="
        if kind == "code" and any(line.startswith(decisions) for line in lines):
            if lines[0].startswith(f"{DECISIONS_NAME} = {{}}  #"):
                return None
            return text
    return None


# Each step cell an earlier version wrote that a later one writes otherwise, so one left as it
# was is written as this version writes it: the change_a_saved_table Workflow's step 1 as 8.2
# to 8.10 wrote it, which 8.11 writes importing unchecked_hive (ticket 05).
STEP_CELLS_BEFORE = (
    "from sqlglot_composer import between, equals  # where= takes a Condition\n"
    "table = project.table_reference(TABLE)\n"
    '# such as where=equals(table.dt, "2026-09-24"), or a range of days,\n'
    '# where=between(table.dt, "2026-09-01", "2026-09-30"), dt its partition column\n'
    "change = admin.drop_partitions(table, where=...)  # or another: help(admin)",
)
# Each step an earlier version named otherwise, by that name, with its name now, so the cell
# you wrote in under it is kept: the change_a_saved_table Workflow's step 1 as 8.0 to 8.10
# named it, which 8.11 names for any change (ticket 05).
STEPS_RENAMED = {"Write the Admin statement for the change": "Write the change"}


def _written_in(kept: str, fresh: str) -> bool:
    """Whether a step cell was written in, not left as an earlier version wrote it: a line of
    it is neither one of the cell this version writes, `fresh`, nor one of a step cell an
    earlier version wrote that this version writes otherwise, STEP_CELLS_BEFORE."""
    lines = set(fresh.split("\n")).union(*(cell.split("\n") for cell in STEP_CELLS_BEFORE))
    return any(line not in lines for line in kept.split("\n") if line.strip())


def _step_cells_written(path: Path) -> dict[str, str]:
    """Each step's code cell in a Workflow notebook, by the step's name as this version names
    it."""
    written = {}
    step = None
    for kind, text in read_cells(path):
        if kind == "markdown":
            step = step_name_of(text) or step
            if step is not None:
                step = STEPS_RENAMED.get(step, step)
        elif step is not None and step not in written:
            written[step] = text
    return written


def _marks_above(path: Path, workflow: Workflow) -> dict[str, list[str]]:
    """Each UPGRADE mark in a Workflow notebook's names cell, by the input whose line it is
    above, as an earlier version's step left it."""
    if not workflow.inputs:
        return {}
    first = f"{workflow.inputs[0].name} ="
    marks: dict[str, list[str]] = {}
    for kind, text in read_cells(path):
        if kind != "code" or first not in text:
            continue
        waiting: list[str] = []
        for line in text.split("\n"):
            if MARK_LINE.search(line):
                waiting.append(line)
            elif waiting and " = " in line:
                marks[line.split(" = ", 1)[0].strip()] = waiting
                waiting = []
    return marks


def _names_cell_with_given(workflow: Workflow, given: dict[str, object],
                           marks: dict[str, list[str]]) -> str:
    """A Workflow notebook's names cell, each input holding what the user gave, under each
    UPGRADE mark an earlier step left above it."""
    lines = []
    for each in workflow.inputs:
        lines += marks.get(each.name, [])
        lines.append(input_line(each, given.get(each.name, each.empty)))
    return "\n".join(lines)


def _write_workflow_notebooks_again(upgrade: Upgrade, why: str = "") -> None:
    """Write each Workflow notebook again as this version writes it, kept in admin/removed/
    first, each name its names cell gave and each step cell you wrote in kept, and the
    connection its setup cell gives in place of its line to fill in; the checklist says
    "rewrote <its path>", followed by ": <why>" where `why` is given."""
    for workflow in WORKFLOWS:
        written = _workflow_notebook_now(upgrade, workflow)
        if written is not None:
            relative, cells = written
            upgrade.rewrite_notebook(relative, cells,
                                     f"rewrote {relative}: {why}" if why else "")


def _workflow_notebook_now(upgrade: Upgrade, workflow: Workflow
                           ) -> tuple[str, list[tuple[str, str]]] | None:
    """The Workflow `workflow`'s notebook, as its path below the Project and its cells as this
    version writes them, each name its names cell gave and each step cell you wrote in kept,
    and the connection its setup cell gives in place of its line to fill in; None where the
    Project has no such notebook, or one Jupyter couldn't open."""
    path = notebook_path(upgrade.root, workflow)
    if not path.is_file() or read_cells_if_readable(path) is None:
        return None
    connection = _connection_given(path)
    path_lines = _filled("\n".join(WORKFLOW_PATH_LINES), connection).split("\n")
    cells = _workflow_cells_with_yours(upgrade.root, workflow, path_lines)
    return path.relative_to(upgrade.root).as_posix(), cells


# The comment above a setup cell's line to fill in, as 8.6 to 8.9 wrote it, its lines of code
# indented under their #, which 8.10 writes from their # (the beginner reader of W11's fixes).
CONNECT_COMMENT_8_6 = """
# Your connection to the warehouse. Each notebook runs on its own, so each connects here, at
# its top, before it calls query or execute: write yours in the line below and delete its #,
# such as connect(your_library.connect(...)). A connection kept in a file outside the Project,
# such as team_connection.py, is imported by these lines, written in that line's place:
#     sys.path.append("C:/work/connections")  # the folder team_connection.py is in
#     from team_connection import conn
#     connect(conn)
"""


def _connection_given(path: Path) -> str | None:
    """The lines a notebook's setup cell gives its connection with, in place of its line to
    fill in, under the comment 8.10 writes above it, or 8.6's: None where there is no such
    comment, or the line is still to fill in."""
    for above in (CONNECT_LINES.removesuffix(CONNECT_PLACEHOLDER), CONNECT_COMMENT_8_6):
        for kind, text in read_cells_if_readable(path) or []:
            if kind == "code" and above in text:
                lines = text.split(above, 1)[1].strip("\n")
                return None if lines in ("", CONNECT_PLACEHOLDER) else lines
    return None


def _filled(text: str, connection: str | None) -> str:
    """A cell's text with its line to fill in, # connect(your_connection), filled with
    `connection`, if given."""
    if connection is None:
        return text
    return "\n".join(connection if line == CONNECT_PLACEHOLDER else line
                     for line in text.split("\n"))


class _Record(NamedTuple):
    """A record of the files promote or convert wrote: its file; what it holds, as read; and
    each list of files in it, each file's hash by the file, a dict within what it holds."""

    path: Path
    content: object
    file_lists: list[dict[str, str]]


def _records(root: Path) -> list[_Record]:
    """Each record of the files promote or convert wrote, with their hashes: promoted.json, a
    list for each prod copy, and each open batch's written.json; one that isn't JSON is passed
    over."""
    records = []
    for path in [root / PROMOTED, *sorted((root / BATCHES).glob(f"*/{BATCH_RECORD}"))]:
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        # A batch's record is one entry; promoted.json holds an entry for each prod copy.
        entries = [content]
        if path.name != BATCH_RECORD and isinstance(content, dict):
            entries = list(content.values())
        file_lists = [entry["files"] for entry in entries
                      if isinstance(entry, dict) and isinstance(entry.get("files"), dict)]
        records.append(_Record(path, content, file_lists))
    return records


def _recorded_files(root: Path) -> dict[str, str]:
    """The hash of each file a record names that is still as promote or convert wrote it, by
    the file."""
    unchanged = {}
    for record in _records(root):
        for files in record.file_lists:
            for relative, recorded in files.items():
                path = root / relative
                if path.is_file() and content_hash(path.read_bytes()) == recorded:
                    unchanged[relative] = recorded
    return unchanged


def _rehash_records(upgrade: Upgrade, before: dict[str, str]) -> None:
    """Write each record again with the new hash of each file this step changed that was, before
    it, still as promote or convert wrote it, so check() and convert read the file as theirs."""
    for record in _records(upgrade.root):
        changed = False
        for files in record.file_lists:
            for relative, recorded in files.items():
                path = upgrade.root / relative
                if before.get(relative) == recorded and path.is_file():
                    files[relative] = content_hash(path.read_bytes())
                    changed = changed or files[relative] != recorded
        if changed:
            # As promote and convert write a record.
            upgrade.rewrite(record.path.relative_to(upgrade.root).as_posix(),
                            json.dumps(record.content, indent=1, sort_keys=True))


RECORDED_BY = "project.upgrade() to {version}"


def _write_admin_notebook_text(upgrade: Upgrade, relative: str, said: str) -> None:
    """Write the text cell of the admin notebook at `relative`, such as
    admin/check_references.ipynb, as this version writes it, its code cells as they are; the
    checklist says `said` after "wrote the text of <relative> again: "."""
    path = upgrade.root / relative
    cells = read_cells_if_readable(path) if path.is_file() else None
    if not cells or cells[0][0] != "markdown":
        return
    # Each admin notebook's file is named for its key in ADMIN_NOTEBOOKS.
    fresh = admin_notebook_cells(Path(relative).stem)[0]
    if cells[0] != fresh:
        upgrade.rewrite_cells(relative, {1: fresh[1]},
                              f"wrote the text of {relative} again: {said}")


def _record_the_lineage_state(upgrade: Upgrade) -> None:
    """Record the Project's Lineage state as the Upgrade's, as RECORDED_BY says: its first
    recording, every column first, where the Project has none, as an 8.7 Project has; where it
    has one, each change it finds marked the Toolbox's, never yours (ADR 0015). A recording
    that fails leaves the rest of the step done, and says which call records."""
    if upgrade.target == "9.0":
        # One recording after conversion, from the tables alone. The 8.x recording
        # would run the old Scheduled run cells to find the Statements they build.
        return
    lines = record_after_a_change(upgrade.root, RECORDED_BY.format(version=upgrade.version),
                                  by_upgrade=True)
    upgrade.changed.append(f"recorded the Lineage state: {' '.join(lines)}")


def _saved_tables_with_references(root: Path) -> list[str]:
    """Each Saved table of the Project that has its Table folder and its Table reference, by
    its name, such as mart.team_day, dev tables and prod copies alike."""
    names = []
    for folder in sorted((root / "tables").glob("*__*/")):
        if REFERENCE.path(root, folder.name).is_file():
            names.append(table_name_of_stem(folder.name))
    return names


CHECK_PROJECT = "admin/check_project.ipynb"


def _promoted_code_hashes(root: Path) -> dict[str, tuple[str, str]]:
    """Each prod copy's hashes of its Table reference and of its dev copy's code as they are
    now, by the prod copy, for a step that changes Table references, so its record follows."""

    hashes = {}
    for prod, entry in promoted_record(root).items():
        reference = REFERENCE.path(root, prod.replace(".", "__", 1))
        if reference.is_file() and isinstance(entry, dict) and "dev" in entry:
            hashes[prod] = (reference_hash(python_text(reference)),
                            dev_code_hash(root, str(entry["dev"])))
    return hashes


def _rehash_promoted_code(upgrade: Upgrade, before: dict[str, tuple[str, str]]) -> None:
    """Write promote's record again with each prod copy's new hash of its Table reference, and
    of its dev copy's code, where this step changed one that was, before it, still as promote
    recorded it, so check() reads neither as changed since the promote."""

    record = promoted_record(upgrade.root)
    changed = False
    for prod, (reference_before, code_before) in before.items():
        entry = record[prod]
        text = python_text(REFERENCE.path(upgrade.root, prod.replace(".", "__", 1)))
        now = {"reference": reference_hash(text),
               "dev_code": dev_code_hash(upgrade.root, str(entry["dev"]))}
        for key, hash_before in (("reference", reference_before), ("dev_code", code_before)):
            if entry.get(key) == hash_before and now[key] != hash_before:
                entry[key] = now[key]
                changed = True
    if changed:
        # As promote writes its record.
        upgrade.rewrite(PROMOTED.as_posix(), json.dumps(record, indent=1, sort_keys=True))


def to_8_11(upgrade: Upgrade) -> None:
    """8.10 to 8.11: a fresh start, and the change_a_saved_table Workflow taking any change.
    admin/remove.ipynb's text is 8.11's, as its removers take what goes with what they remove,
    and each list's comment in its names cell still as 8.10 wrote it is 8.11's, each name you
    gave kept. Each Workflow notebook is written again, each name given, each step cell you
    wrote in and an answered decisions cell kept: the change_a_saved_table Workflow's step 1
    sets `change` to an Admin statement, an Unchecked statement or a list, and its step 3
    sends each in turn; each decisions cell's comment names the Newest-version write.
    admin/check_project.ipynb's text cell is 8.11's, as project.check() names each file left
    behind, its code cells kept. Each Table reference's comment above its WRITE line still as
    8.10 wrote it is 8.11's, naming the Newest-version write, "newest_version"; its WRITE line
    and every other line are kept, and a comment you changed is left. A prod copy's record,
    and an open batch's, follow each file this step changed that was still as promote or
    convert wrote it. A batch finished before 8.11 that kept its fresh copies, in fresh/, has
    them archived, as finishing a batch now does; an open batch's stay, which project.check()
    names. Last, the Lineage state is recorded as the Upgrade's. It needs no connection and
    sends nothing."""
    hashes = _recorded_files(upgrade.root)
    promoted = _promoted_code_hashes(upgrade.root)
    for name in _saved_tables_with_references(upgrade.root):
        _write_comment_above_write_line(upgrade, name)
    _write_remove_as_8_11(upgrade)
    _write_workflow_notebooks_again(upgrade, WORKFLOW_NOTEBOOK_8_11)
    _write_admin_notebook_text(upgrade, CHECK_PROJECT,
                               "project.check() names each file left behind, "
                               "with the call that archives it")
    _rehash_records(upgrade, hashes)
    _rehash_promoted_code(upgrade, promoted)
    _archive_finished_fresh_copies(upgrade)
    _record_the_lineage_state(upgrade)


# What the checklist says after each fresh copy a finished batch kept, which 8.11 archives.
FINISHED_FRESH_8_11 = ("a fresh copy that a batch finished before 8.11 kept, which nothing "
                       "reads: since 8.11, finishing a batch archives its fresh copies")


def _archive_finished_fresh_copies(upgrade: Upgrade) -> None:
    """Archive the fresh copies each finished batch kept, its folder's fresh/, as finishing a
    batch does since 8.11 (ticket 07), each file kept in the Upgrade's folder in
    admin/removed/."""
    _archive_fresh_copies(upgrade, FINISHED_FRESH_8_11, finished_only=True)


# What the checklist says after each Workflow notebook 8.11 writes again.
WORKFLOW_NOTEBOOK_8_11 = ("each name, step cell and answered decisions cell you wrote kept; "
                          "its decisions cell's comment names the Newest-version write, and "
                          "the change_a_saved_table Workflow's change takes an Unchecked "
                          "statement or a list")
REMOVE = "admin/remove.ipynb"
# Each comment of remove's names cell as 8.6 to 8.10 wrote it, by its list, that 8.11 writes
# again: the removers take what goes with what they remove (ticket 06).
REMOVE_COMMENTS_8_10 = {
    "TABLES": '  # Table folders to archive, such as ["mart.daily_job_runs"]',
    "REFERENCES": "  # Table references to archive, by their tables' names",
    "CONVERSIONS": '  # Conversion folders to archive, such as ["weekly"]',
}


def _write_remove_as_8_11(upgrade: Upgrade) -> None:
    """Write admin/remove.ipynb's text cell as 8.11 does, and each comment of its names cell
    still as 8.10 wrote it, each list you gave, a comment you wrote and each other cell kept."""
    path = upgrade.root / REMOVE
    cells = read_cells_if_readable(path) if path.is_file() else None
    if not cells:
        return
    fresh = admin_notebook_cells("remove")
    comments = {line.split(" =")[0]: line[line.index("  # "):]
                for line in fresh[2][1].split("\n")}
    new_cells = list(cells)
    if new_cells[0][0] == "markdown":
        new_cells[0] = fresh[0]
    for number, (kind, text) in enumerate(new_cells):
        if kind == "code" and "\nTABLES =" in f"\n{text}":
            lines = []
            for line in text.split("\n"):
                name = line.split(" =")[0]
                comment_8_10 = REMOVE_COMMENTS_8_10.get(name)
                if comment_8_10 is not None and line.endswith(comment_8_10):
                    line = line.removesuffix(comment_8_10) + comments[name]
                lines.append(line)
            new_cells[number] = (kind, "\n".join(lines))
    if new_cells != cells:
        upgrade.rewrite_notebook(REMOVE, new_cells,
                                 f"wrote {REMOVE}'s text again: each remover now takes what "
                                 "goes with what it removes, and, when it removes a table "
                                 "created in your Dev Database, prints its admin.drop_table "
                                 "Hive, for you to send then")


# The comment above a History table's WRITE line as 8.10 wrote it, which 8.11 writes naming
# the Newest-version write (ticket 03).
WRITE_COMMENT_8_10 = (
    '# How each write adds its rows: "append" adds every row it gives; "replace_partition"',
    '# replaces each Partition its rows land in; "new_rows" adds only the rows the table',
    "# doesn't hold yet, leaving out a row identical to one it holds. The one proposed below",
    '# is kept unless you answer "write" in the decisions cell, which writes it into the',
    "# Table notebook's write() too. A Rebuilt table has none.",
)


def _write_comment_above_write_line(upgrade: Upgrade, name: str) -> None:
    """Write the comment above a Saved table's WRITE line as this version writes it, where it
    is as 8.10 wrote it, each other line of its Table reference kept."""

    path = REFERENCE.path(upgrade.root, name.replace(".", "__", 1))
    text = python_text(path)
    before = "\n".join([*WRITE_COMMENT_8_10, WRITE_START])
    if before not in text:
        return
    relative = path.relative_to(upgrade.root).as_posix()
    now = "\n".join([*WRITE_COMMENT, WRITE_START])
    upgrade.rewrite(relative, text.replace(before, now, 1),
                    f"wrote the comment above {name}'s WRITE line in {relative} again: it "
                    'names "newest_version", the Newest-version write',
                    encoding=read_python(path).encoding)


# What the checklist says after each Workflow notebook 8.12 writes again.
WORKFLOW_NOTEBOOK_8_12 = ("each name, step cell and answered decisions cell you wrote kept; "
                          "in convert.ipynb alone, the names cell gains OVERWRITE = {}, which "
                          "its step 1 hands to project.convert")
# What the checklist says after each fresh copy a batch kept, which 8.12 archives.
FRESH_COPY_ARCHIVED_8_12 = ("a fresh copy a batch kept before 8.12, which nothing reads: "
                            "since 8.12, convert stops before it writes over a file and asks "
                            "you in OVERWRITE")

# The mark 8.12 leaves on a line of yours that sets json.dumps, as the workaround for a write
# that stopped with "Object of type date is not JSON serializable" did (ticket 08).
JSON_DUMPS_PATCH_8_12 = ("take out this json.dumps patch and the lines that set it up; where "
                         "it wrapped built.run, keep just results = built.run(query, execute). "
                         "8.12 no longer stops with \"Object of type date is not JSON "
                         "serializable\", and the patch does no harm until you take it out")


def to_8_12(upgrade: Upgrade) -> None:
    """8.11 to 8.12: convert stops before it writes over a file, asking file by file in
    OVERWRITE. Each Workflow notebook is written again, each name you gave, each step cell you
    wrote in and an answered decisions cell kept: the convert notebook's names cell gains
    OVERWRITE = {}, and its step 1 hands it to project.convert.
    admin/check_project.ipynb's text cell is 8.12's, as project.check() names a batch that
    stopped, its code cells kept. Each batch's fresh copies, in fresh/, open or finished, are
    archived, as convert writes none any more. Where this step changed a file still as convert
    or promote wrote it, the record that batch or promote keeps of it is brought up to date, so
    project.check() doesn't call it changed by hand. A line of yours that sets json.dumps, as
    the workaround for 8.10's "Object of type date is not JSON serializable" did, is marked:
    8.12 no longer stops there. Last, the Lineage state is recorded as the Upgrade's. It needs
    no connection, sends nothing, and changes nothing under scheduled_runs/: a line there gets
    a box in the checklist, and no mark."""
    hashes = _recorded_files(upgrade.root)
    promoted = _promoted_code_hashes(upgrade.root)
    _write_workflow_notebooks_again(upgrade, WORKFLOW_NOTEBOOK_8_12)
    _write_admin_notebook_text(upgrade, CHECK_PROJECT,
                               "project.check() names a batch whose convert stopped before "
                               "writing over files, with the OVERWRITE to answer them")
    _rehash_records(upgrade, hashes)
    _rehash_promoted_code(upgrade, promoted)
    _archive_fresh_copies(upgrade, FRESH_COPY_ARCHIVED_8_12)
    _mark_json_dumps_patches(upgrade)
    _record_the_lineage_state(upgrade)


def _mark_json_dumps_patches(upgrade: Upgrade) -> None:
    """Mark the first line of each .py file or notebook code cell of yours that sets
    json.dumps: none in code Python can't read."""
    for path in _searched_files(upgrade.root):
        relative = path.relative_to(upgrade.root).as_posix()
        for cell, kind, text in texts_of(path):
            line = json_patch_line(text) if kind == "code" else None
            if line is not None:
                upgrade.mark(relative, line, JSON_DUMPS_PATCH_8_12, cell=cell)


def json_patch_line(text: str) -> int | None:
    """The first patch, unless an earlier Upgrade already marked it."""
    if any(mark["what"].strip() == JSON_DUMPS_PATCH_8_12 for mark in MARK_LINE.finditer(text)):
        return None
    lines = _lines_setting_json_dumps(text)
    return lines[0] if lines else None


def _lines_setting_json_dumps(text: str) -> list[int]:
    """Each line of code, counted from 1, that assigns to json.dumps; none in code Python
    can't read."""
    try:
        tree = ast.parse(without_magics(text))
    except SyntaxError:
        return []
    lines = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(map(_is_json_dumps, node.targets)):
            lines.add(node.lineno)
    return sorted(lines)


def _is_json_dumps(target: ast.expr) -> bool:
    """Whether an assignment's target is json.dumps."""
    if not isinstance(target, ast.Attribute) or target.attr != "dumps":
        return False
    return isinstance(target.value, ast.Name) and target.value.id == "json"


def _archive_fresh_copies(upgrade: Upgrade, why: str, *, finished_only: bool = False) -> None:
    """Archive the fresh copies each batch kept, its folder's fresh/, each file kept in the
    Upgrade's folder in admin/removed/ with `why` on the checklist: every batch's, open or
    finished, or only each finished batch's."""
    # Each of these imports this file, or what imports it, so each is read here.
    folder = upgrade.root / BATCHES
    found = [*folder.glob(f"{FINISHED}/*/{FRESH}")]
    if not finished_only:
        found += folder.glob(f"*/{FRESH}")
    for fresh in sorted(found):
        _take_out(upgrade, fresh, why)


# The Scheduled run Template as 8.10 to 8.12 wrote it, by its hash, which 8.13 writes again
# with the Days and Loop cells in place of the Build cell.
TEMPLATES_BEFORE_8_13 = {
    "scheduled_run": "a19d68d6c9469d2ef0cb9fada13964b1b4a55f0c4271e237b09fb4a3ea7eb4ca",
}
TEMPLATE_MARK_8_13 = ("8.13's Scheduled runs loop over their Run days: in place of this "
                      "Template's Build and Run cells, copy in the Days and Loop cells, and "
                      "the text above them, from 8.13's scheduled_run Template, which "
                      "project.start() writes in an empty folder's admin/templates/")
# The OVERWRITE that writes over every file, as overwrite=True did before 8.13.
OVERWRITE_FOR_TRUE = '{"all_files": "overwrite"}'
OVERWRITE_TRUE_8_13 = ("8.13 refuses overwrite=True, which OVERWRITE = True gives: write "
                       f"OVERWRITE = {OVERWRITE_FOR_TRUE} in its place, or "
                       f"overwrite={OVERWRITE_FOR_TRUE} "
                       "in a call, which writes over every file as True did")


def to_8_13(upgrade: Upgrade) -> None:
    """8.12 to 8.13: a Scheduled run loops over its Run days, keeping a Run log, and
    admin/run_logs.ipynb collates every Run log into one. The notebook is added, unless you made
    one; the Scheduled run Template is written again where it is still as 8.12 wrote it, and
    marked where you changed it; and admin/scheduled_runs.ipynb's text cell is 8.13's, its code
    cells kept. A Scheduled run made before 8.13 keeps every file as it is, its Build and Run
    cells too: your scheduler runs them as they are, and how-to 31 shows how to add the loop.
    Each line of yours giving overwrite=True, which 8.13 refuses, is marked with the OVERWRITE
    to give in its place, unless the Upgrade goes on to 9, which has another. Last, the Lineage
    state is recorded as the Upgrade's. It needs no connection and sends nothing."""
    upgrade.add_what_start_makes()
    _write_templates_again(upgrade, TEMPLATES_BEFORE_8_13, TEMPLATE_MARK_8_13)
    _write_admin_notebook_text(upgrade, "admin/scheduled_runs.ipynb",
                               "its text names a run's project.build_run(...) call where it "
                               "named the Build cell")
    if is_older(upgrade.target, than="9.0"):
        _mark_overwrite_true(upgrade)
    _record_the_lineage_state(upgrade)


def _mark_overwrite_true(upgrade: Upgrade) -> None:
    """Mark each line of each .py file or notebook code cell of yours outside scheduled_runs/
    that gives overwrite=True."""
    for path in _searched_files(upgrade.root):
        relative = path.relative_to(upgrade.root).as_posix()
        if relative.startswith("scheduled_runs/"):
            continue
        for cell, kind, text in texts_of(path):
            if kind != "code":
                continue
            # Bottom up, so each mark leaves the lines above it where they were.
            for line in reversed(_lines_giving_overwrite_true(text)):
                upgrade.mark(relative, line, OVERWRITE_TRUE_8_13, cell=cell)


def _lines_giving_overwrite_true(text: str) -> list[int]:
    """Each line of code, counted from 1, that assigns True to a name OVERWRITE, such as
    OVERWRITE = True, or passes overwrite=True; none in code Python can't read."""
    try:
        tree = ast.parse(without_magics(text))
    except SyntaxError:
        return []
    lines = {node.lineno for node in ast.walk(tree)
             if _sets_overwrite_true(node) or _passes_overwrite_true(node)}
    return sorted(lines)


def _sets_overwrite_true(node: ast.AST) -> bool:
    """Whether a node is an assignment of True with a name OVERWRITE among its targets."""
    return (isinstance(node, ast.Assign) and _is_true(node.value)
            and any(isinstance(target, ast.Name) and target.id == "OVERWRITE"
                    for target in node.targets))


def _passes_overwrite_true(node: ast.AST) -> bool:
    """Whether a node is the keyword argument overwrite=True."""
    return isinstance(node, ast.keyword) and node.arg == "overwrite" and _is_true(node.value)


def _is_true(value: ast.expr) -> bool:
    """Whether an expression is the constant True."""
    return isinstance(value, ast.Constant) and value.value is True


def _check_upgrade_folder(folder: Path, root: Path) -> None:
    if folder.is_symlink():
        why = "This path is a link. The Upgrade needs a folder in the Project here."
        fix = ("Check where the link leads and move the link to an unused path. If it leads "
               "to Project files, copy them into a folder here. Then run the Upgrade again.")
    elif folder.exists() and not folder.is_dir():
        why = "A file occupies the path the Upgrade needs for a folder."
        fix = "Move the file to an unused path, then run the Upgrade again."
    else:
        return
    relative = folder.relative_to(root).as_posix()
    refuse(what=f"project.upgrade() cannot use {relative}.",
           why=why, fix=fix, error=ValueError)


def _check_upgrade_destination(path: Path, root: Path, *, allow_file: bool = False) -> None:
    """Check every parent and refuse occupied destinations, except files we mean to keep."""
    relative = path.relative_to(root)
    for folder in relative.parents:
        _check_upgrade_folder(root / folder, root)
    if path.is_symlink() or (path.exists() and not (allow_file and path.is_file())):
        refuse(what=f"project.upgrade() found {relative.as_posix()} already there.",
               why="An Upgrade keeps every original file and needs an unused destination.",
               fix="Check what is at that path. Move it to an unused path where you can "
               "keep it, then run the Upgrade again.",
               error=ValueError)


def _is_seed_read(root: Path, logics: Iterable[str]) -> bool:
    """Whether any code reads a SEED line, which 9 gives no meaning: a table's logic, a
    Building block, a Scheduled run or a script of yours."""
    texts = list(logics)
    for path in files_in_use(root):
        if path.relative_to(root).parts[0] not in ("references", "tables", "admin"):
            texts += [text for _, kind, text in texts_of(path) if kind == "code"]
    return any(re.search(r"\bSEED\b", text) for text in texts)


def module_of(relative: str) -> str:
    """The module a .py file is, by its path in the Project: building_blocks.dates."""
    return ".".join(Path(relative).with_suffix("").parts)


def _plan_marks_for_your_own_code(planning: _Planning, blocks: dict[str, str]
                                  ) -> dict[str, list[tuple[int, int, str]]]:
    """The marks for each script or notebook of yours that reads what 9 has no place for, or a
    Database through a Building block, by its path, as (which text, line, mark): `blocks` hold
    each block's new text, which has none to hand on. What can't be carried is given each file
    that reads it. A Scheduled run that reads a Database so stops the Upgrade, since its next
    start would stop."""
    from . import upgrade_tables

    root, names = planning.root, planning.references.names
    marks: dict[str, list[tuple[int, int, str]]] = {}
    run_reads = []
    lines = set()
    for path in files_in_use(root):
        relative = path.relative_to(root).as_posix()
        if path.relative_to(root).parts[0] in ("references", "tables", "building_blocks"):
            continue
        code = [text.removeprefix("\ufeff") for _, kind, text in texts_of(path)
                if kind == "code"]
        for index, tree in enumerate(map(_parsed, code)):
            for line, stop in upgrade_tables.reads_not_carried(
                    tree or ast.Module([], []), module_of(relative), root, planning.references):
                stop.read_by.append(relative)
                marks.setdefault(relative, []).append((
                    index, line, f"{stop.problem} {stop.step_in_9}."))
        for index, line, name, block, import_line in upgrade_tables.reads_no_longer_given(
                code, module_of(relative), root, blocks):
            block_file = f"{block.replace('.', '/')}.py"
            in_its_place = upgrade_tables.new_import_for(import_line, names)
            if relative.startswith(f"{SCHEDULED_RUN.folder}/"):
                run_reads.append(f"{relative} reads {name} through {block_file}")
                lines.add(f"`{import_line}`")
            marks.setdefault(relative, []).append((
                index, line, f"In Toolbox 9, {block_file} gives no {name}, as there is no "
                f"references/. Write {in_its_place} here."))
    if run_reads:
        planning.stops.append(CannotCarry(
            "a Scheduled run", f"{in_words(run_reads)}.",
            f"Write {in_words(sorted(lines))} in each file named above, below its import of "
            "the Building block",
            "Toolbox 9 has no references/, so a Building block has no Database to hand on, and "
            "the run's next start would stop at that name."))
    return marks


class _TablesFor9(NamedTuple):
    names: dict[str, str]
    tables: dict[str, str]
    # Each Building block, and file of yours in references/, whose imports change.
    blocks: dict[str, PythonFile]
    exports: dict[str, str]
    # The new text of each file of `exports` that isn't copied as it is.
    export_texts: dict[str, bytes]
    originals: list[str]
    made_from: dict[str, list[str]]
    # What the checklist says of a file, by its path, and each table and file left as it was.
    box_texts: dict[str, str]
    left: set[str]
    # Each name a table's old setup cell gave a value, by the table's new file.
    setup_names: dict[str, set[str]]
    # The marks for your own code that read a Database through a Building block, by its path.
    handed_on: dict[str, list[tuple[int, int, str]]]
    # Each table 8.x's registry didn't list, which no Scheduled run wrote.
    not_listed: list[str]


# The end of the file of a table 8.x's registry didn't list. 8.x's runs read such a table and
# never wrote it.
READ_ONLY_FOR_RUNS = """
# 8.x's registry didn't list this table, so a Scheduled run that reads it never wrote it first.
# This line keeps that. Delete it to have such a run write it.
WRITTEN_BY_RUNS = False
"""


def _tables_the_registry_listed(root: Path) -> list[str] | None:
    """The tables a run of 8.x could write for what reads them, as admin/registry.csv lists
    them, or None in a Project without that file."""
    if not (root / REGISTRY).is_file():
        return None
    return Registry(root).in_force(TABLE_FOLDER)


def _tables_for_9(upgrade: Upgrade) -> _TablesFor9:
    """Plan each new table and collect only the outputs of its own old folder. Refuse, before
    anything is written, naming every file at once that a table or a Scheduled run that works
    needs and that can't be carried."""
    from . import project, upgrade_admin, upgrade_tables

    root = upgrade.root
    planning = _Planning(root, upgrade.never_worked, upgrade.never_built,
                         upgrade.archive.relative_to(root).as_posix(),
                         upgrade_tables.read_references(root), {}, [], set())
    names = planning.references.names
    _stop_for_one_file_of_two_tables(planning)
    _stop_for_tables_that_worked(planning)
    _read_logics(planning)
    texts = _plan_table_texts(planning, _is_seed_read(root, planning.logics.values()))
    blocks = _plan_block_texts(planning, texts)
    handed_on = _plan_marks_for_your_own_code(
        planning, {relative: file.text for relative, file in blocks.items()})
    if planning.stops:
        upgrade_tables.refuse_to_carry(planning.stops)
    originals = _leave_what_nothing_needs(planning)
    listed = _tables_the_registry_listed(root)
    not_listed = []
    tables, exports, export_texts, made_from, setup_names = {}, {}, {}, {}, {}
    scripts_write = originals_converted(root)
    for stem, name in names.items():
        reference, notebook = REFERENCE.shown(stem), root / table_notebook(stem)
        target = project.table_file_path(name)
        tables[target] = texts[stem]
        made_from[name] = [reference]
        originals.append(reference)
        if stem in planning.logics:
            originals.append(table_notebook(stem))
            setup_names[target] = upgrade_tables.names_the_setup_cell_made(notebook)
        if planning.logics.get(stem):
            made_from[name].append(table_notebook(stem))
            if listed is not None and name not in listed:
                not_listed.append(name)
                tables[target] += READ_ONLY_FOR_RUNS
        if stem in planning.logics or not notebook.is_file():
            found = upgrade_admin.files_to_carry(root, notebook, target)
            exports |= found
            for new, old in found.items():
                if old.endswith(f"/{STATEMENT}"):
                    export_texts[new] = upgrade_admin.original_text(
                        root / old, name, names.values(), scripts_write)
            originals += upgrade_admin.table_outputs(root, notebook.parent)
    if (root / REFERENCE_SHEET).is_file():
        exports[project.REFERENCE_SHEET.as_posix()] = REFERENCE_SHEET.as_posix()
    originals += exports.values()
    return _TablesFor9(names, tables, blocks, exports, export_texts,
                       list(dict.fromkeys(originals)), made_from, planning.references.box_texts,
                       planning.left, setup_names, handed_on, not_listed)


# --- What the step to 9 can carry, and what it leaves -----------------------------------------


class _Planning(NamedTuple):
    """The step to 9 while it is planned: each table that never worked in 8.x, and each whose
    create() and write() both stopped there; the folder of admin/removed/ it archives in; what
    references/ holds; each table's logic, by its Table reference's name; each file that stops
    the Upgrade; and each table and file it leaves as it is."""

    root: Path
    never_worked: set[str]
    never_built: set[str]
    archive: str
    references: References
    logics: dict[str, str]
    stops: list[CannotCarry]
    left: set[str]

    def leave(self, relative: str, box_text: str) -> None:
        """Leave a file as it is, with what the checklist says of it."""
        self.left.add(relative)
        self.references.box_texts[relative] = box_text


def _stop_for_one_file_of_two_tables(planning: _Planning) -> None:
    """Stop where two Table references name one Hive table, OPS.jobs and ops.jobs, as a disk
    that tells capitals apart can hold: both would be the one file, tables/ops/jobs.py."""
    from . import project

    stems: dict[str, str] = {}
    for stem, name in planning.references.names.items():
        file = project.table_file_path(name)
        first = stems.setdefault(file, stem)
        if first != stem:
            planning.stops.append(CannotCarry(
                REFERENCE.shown(stem), f"It names the table {REFERENCE.shown(first)} names, in "
                "other capitals.", "Keep one of the two files, and write its name in each "
                "import of the other", "A Database's folder is in small letters in 9, so both "
                f"tables would be {file}."))


def _stop_for_tables_that_worked(planning: _Planning) -> None:
    """Stop for each table whose logic 8.x could run and whose Table reference can't be carried.
    One whose name Python can't import stops the Upgrade only where something needs it: here,
    a run that writes every table, and later whatever reads it. Its step gives it another
    name."""
    from . import upgrade_tables

    not_carried = planning.references.not_carried
    writers = _runs_that_write_every_table(planning.root)
    for stem, stop in list(not_carried.items()):
        notebook = table_notebook(stem)
        if (stop.file != REFERENCE.shown(stem) or notebook in planning.never_worked
                or not (planning.root / notebook).is_file()):
            continue
        if not stop.table:
            planning.stops.append(stop)
            continue
        not_carried[stem] = upgrade_tables.saved_table_not_for_python(stop.file, stop.table)
        if writers:
            not_carried[stem].read_by += writers
            planning.stops.append(not_carried[stem])


def _runs_that_write_every_table(root: Path) -> list[str]:
    """admin/run_tables.ipynb and each Scheduled run, by its path, that calls run_tables with
    your execute."""
    writers = []
    for path in files_in_use(root):
        relative = path.relative_to(root).as_posix()
        is_a_run = relative == RUN_TABLES or relative.startswith(f"{SCHEDULED_RUN.folder}/")
        if is_a_run and _writes_the_tables(path):
            writers.append(relative)
    return writers


def _read_logics(planning: _Planning) -> None:
    """Read each table's logic. A notebook whose logic 8.x couldn't run either stays as it is,
    and its table's new file holds its columns alone, for what reads them; a table never filled
    in, columns and all, stays whole."""
    from . import project, upgrade_tables

    names = planning.references.names
    for stem, name in list(names.items()):
        shown, reference = table_notebook(stem), REFERENCE.shown(stem)
        if not (planning.root / shown).is_file():
            continue
        file = project.table_file_path(name)
        try:
            planning.logics[stem] = upgrade_tables.notebook_logic(planning.root / shown,
                                                                  planning.root)
        except CannotCarry as stop:
            if not stop.was_broken and name not in planning.never_worked:
                planning.stops.append(stop)
            elif upgrade_tables.has_blank_columns(python_text(planning.root / reference)):
                del names[stem]
                planning.left.add(name)
                planning.leave(shown, f"{stop.problem} It stays as it is, with its Table "
                               f"reference, {reference}. Delete both if you don't need them.")
                planning.leave(reference, "Its columns were never filled in, so 9 makes no "
                               "table of it. It stays as it is.")
            else:
                planning.leave(shown, f"{stop.problem} It stays as it is. {file} holds the "
                               f"columns of {name} alone, for the tables that read it. To "
                               "write the table from 9, mend the logic and put it in that "
                               "file, below a SavedTable in place of its Table.")
            continue
        count = upgrade_tables.logic_cell_count(planning.root / shown)
        if count > 1:
            planning.references.box_texts[shown] = (
                f"{count} of its cells start with # logic. 8.x ran the first alone, so {file} "
                "has that one. The others are in the notebook as it was, in admin/removed/.")


def _plan_table_texts(planning: _Planning, keeps_seed: bool) -> dict[str, str]:
    """The text of each table's new file, by its Table reference's name. What can't be carried
    of a table that never worked in 8.x is left, its logic first, and one whose create() and
    write() never worked gets no file: what works and reads it stops the Upgrade with its
    problem. The others are then read again, as one may have read what was left."""
    from . import upgrade_tables

    references = planning.references
    while True:
        texts: dict[str, str] = {}
        stops: list[CannotCarry] = []
        is_one_left = False
        for stem, name in list(references.names.items()):
            text = upgrade_tables.reference_text(REFERENCE.path(planning.root, stem))
            problems = _problems_of_a_table(planning, stem, text)
            if not problems:
                try:
                    texts[stem] = upgrade_tables.table_text(
                        text, planning.logics.get(stem, ""), name, references.names,
                        planning.root, keeps_seed)
                    continue
                except CannotCarry as stop:
                    # The text is of both the table's files, so what is wrong has no one file.
                    notebook = table_notebook(stem) if planning.logics.get(stem) else ""
                    problems = [stop if stop.file != name else stop.in_its_files(
                        REFERENCE.shown(stem), notebook)]
            if name in planning.never_worked:
                _leave_what_never_worked(planning, stem, name, problems[0])
                is_one_left = True
            elif name in planning.never_built:
                del references.names[stem]
                references.not_carried[stem] = problems[0]
                is_one_left = True
            else:
                stops += problems
        if not is_one_left:
            planning.stops.extend(stops)
            return texts


def _problems_of_a_table(planning: _Planning, stem: str, reference: str) -> list[CannotCarry]:
    """What a table's Table reference, given as its text, and its logic read that 9 has no
    place for."""
    return (_problems_of_code(planning, REFERENCE.shown(stem), f"references.{stem}", reference)
            + _problems_of_code(planning, table_notebook(stem), "",
                                planning.logics.get(stem, "")))


def _problems_of_code(planning: _Planning, file: str, module: str, text: str
                      ) -> list[CannotCarry]:
    """What a file's code reads that 9 has no place for, a table through a Building block too,
    each with the file that reads it."""
    from . import upgrade_tables

    tree = ast.parse(upgrade_tables.with_tables_named(text, module, file, planning.root))
    problems = upgrade_tables.reads_not_carried(tree, module, planning.root,
                                                planning.references)
    return [stop.for_reader(file) for _, stop in problems]


def _leave_what_never_worked(planning: _Planning, stem: str, name: str, stop: CannotCarry
                             ) -> None:
    """Leave the logic of a table 8.x couldn't run, and where that is left already, or there is
    none, its Table reference too."""
    from . import project

    never_worked = "It didn't work in 8.x either, so it stays as it is."
    notebook, reference = table_notebook(stem), REFERENCE.shown(stem)
    if stem in planning.logics:
        del planning.logics[stem]
        planning.leave(notebook, f"{stop.problem_in(notebook)} {never_worked} "
                       f"{project.table_file_path(name)} holds the columns of {name} alone. If "
                       f"you still want its logic: {stop.step_in_9}.")
        return
    del planning.references.names[stem]
    planning.left.add(name)
    planning.references.not_carried[stem] = stop
    planning.leave(reference, f"{stop.problem_in(reference)} {never_worked} If you still want "
                   f"it: {stop.step_in_9}.")


def _code_that_works(planning: _Planning) -> list[tuple[str, ast.Module]]:
    """The code of each table that worked in 8.x, and of each Scheduled run, each with its
    module's name."""
    from . import upgrade_runs

    code = [(module_of(relative), tree)
            for relative, tree in upgrade_runs.run_trees(planning.root)]
    for stem, name in planning.references.names.items():
        if name not in planning.never_worked:
            reference = python_text(REFERENCE.path(planning.root, stem))
            code += [(f"references.{stem}", ast.parse(reference)),
                     ("", ast.parse(planning.logics.get(stem, "")))]
    return code


def _plan_block_texts(planning: _Planning, texts: dict[str, str]) -> dict[str, PythonFile]:
    """Each Building block, and each file of yours in references/, whose imports change, by its
    path. `texts` are the tables' new files, by their Table references' names."""
    from . import project, upgrade_runs, upgrade_tables

    root, names = planning.root, planning.references.names
    needed = upgrade_tables.files_needed(_code_that_works(planning), root)
    for relative, tree in upgrade_runs.run_trees(root):
        planning.stops.extend(stop.for_reader(relative) for _, stop in
                              upgrade_tables.reads_not_carried(
                                  tree, module_of(relative), root, planning.references))
    files = [path for path in table_references(root)
             if path.stem not in names and path.stem not in planning.references.not_carried]
    files += files_under(root / BUILDING_BLOCK.folder, "*.py")
    carried = _sort_blocks(planning, files, needed)
    for relative in sorted(needed):
        if relative.split("/")[0] not in PROJECT_PARTS:
            planning.stops.extend(_problems_of_code(planning, relative, module_of(relative),
                                                    python_text(root / relative)))
    tables = {project.table_file_path(names[stem]): text for stem, text in texts.items()}
    loops: list[list[str]] = []
    # Where a table's file would import itself through a block that hands on its Database's
    # tables, each block keeps only the tables it reads: a table's file imports its own.
    for hands_on in (True, False):
        planned = tables.copy()
        blocks = {}
        for relative, file in carried.items():
            written = upgrade_tables.block_text(file.text, names, relative, root,
                                                hands_on=hands_on)
            planned[relative] = written
            if written != file.text:
                blocks[relative] = file._replace(text=written)
        loops = upgrade_tables.loops_of_imports(planned)
        if not loops:
            return blocks
    planning.stops.extend(upgrade_tables.stop_of_a_loop(loop, _files_of_a_loop(planning, loop))
                          for loop in loops)
    return {}


def _files_of_a_loop(planning: _Planning, loop: list[str]) -> list[str]:
    """For each module of a loop of imports, the user's file that imports the next: a Building
    block, or of a table its Table reference or the notebook with its # logic cell."""
    from . import upgrade_tables

    names = planning.references.names
    stems = {upgrade_tables.table_module(name): stem for stem, name in names.items()}
    files = []
    for module, imported in zip(loop, [*loop[1:], loop[0]], strict=True):
        if module not in stems:
            files.append(upgrade_tables.shown_in_a_loop(module))
            continue
        stem = stems[module]
        columns = _table_without_its_logic(planning.root, stem, names)
        is_in_the_reference = imported in upgrade_tables.modules_read(
            ast.parse(columns).body, module)
        files.append(REFERENCE.shown(stem) if is_in_the_reference else table_notebook(stem))
    return files


def _table_without_its_logic(root: Path, stem: str, names: dict[str, str]) -> str:
    """The text a table's new file would have with its columns alone, and no logic."""
    from . import upgrade_tables

    reference = upgrade_tables.reference_text(REFERENCE.path(root, stem))
    return upgrade_tables.table_text(reference, "", names[stem], names, root, keeps_seed=True)


def _sort_blocks(planning: _Planning, files: list[Path], needed: set[str]
                 ) -> dict[str, PythonFile]:
    """Leave or stop for each of these files the Upgrade can't carry, and give the others, by
    their paths. One Python can't read is left, and so is one that reads what 9 has no place
    for, unless something that works needs it."""
    from . import upgrade_tables

    carried = {}
    for path in files:
        relative = path.relative_to(planning.root).as_posix()
        unread = upgrade_tables.why_python_cant_read(path)
        if unread is not None:
            planning.leave(relative, planning.references.box_texts.get(
                relative, f"{unread} {upgrade_tables.STAYS_UNREAD}"))
            continue
        file = read_python(path)
        problems = _problems_of_code(planning, relative, module_of(relative), file.text)
        if not problems:
            try:
                upgrade_tables.block_text(file.text, planning.references.names, relative,
                                          planning.root)
                carried[relative] = file
                continue
            except CannotCarry as stop:
                problems = [stop]
        if relative in needed and relative not in planning.never_worked:
            planning.stops.extend(problems)
            continue
        [first, *_] = problems
        planning.leave(relative, f"{first.problem_in(relative)} Nothing that works needs "
                       "this file, so it stays as it is. If you still want it: "
                       f"{first.step_in_9}.")
    return carried


def _leave_what_nothing_needs(planning: _Planning) -> list[str]:
    """Leave each table that can't be carried, as no table and no Scheduled run that works
    needs it, and say so. The files of one whose name Python can't import, or whose create()
    and write() never worked, its Table reference and its Table folder, go to admin/removed/
    with the others, and are given back."""
    archived = _take_out_what_never_built(planning)
    for stem, stop in planning.references.not_carried.items():
        notebook = table_notebook(stem)
        if stop.file in planning.left or notebook in planning.left:
            continue
        has_a_notebook = notebook != stop.file and (planning.root / notebook).is_file()
        planning.left.add(notebook)
        step = f"To have it in 9: {stop.step_in_9}.{_line_of_your_readers(stop)}"
        if not stop.table:
            beside_it = f", and so does its notebook, {notebook}" if has_a_notebook else ""
            planning.leave(stop.file, f"{stop.problem} No table and no Scheduled run that "
                           f"works needs it, so it stays as it is{beside_it}. Delete it if "
                           f"you don't need it. {step}")
            continue
        archived.append(stop.file)
        where = "this one is in admin/removed/."
        if has_a_notebook:
            folder = Path(notebook).parent
            archived += [path.relative_to(planning.root).as_posix()
                         for path in files_under(planning.root / folder)]
            where = (f"this one and all of {folder.as_posix()}/ are in admin/removed/. The "
                     "table in your warehouse is as it was, and nothing in the Project writes "
                     "it now.")
        planning.references.box_texts[stop.file] = (
            f"{stop.problem} No other table and no Scheduled run that works reads it, so 9 has "
            f"no file for it: {where} {step}")
    return archived


def _take_out_what_never_built(planning: _Planning) -> list[str]:
    """The files of each table that can't be carried, whose create() and write() never worked
    in 8.x: they go to admin/removed/, with what the checklist says of them."""
    from . import project

    archived = []
    for name in sorted(planning.never_built):
        stem = table_stem(name)
        stop = planning.references.not_carried.get(stem)
        if stop is None:
            continue
        reference, notebook = REFERENCE.shown(stem), table_notebook(stem)
        folder = Path(notebook).parent.as_posix()
        archived += [reference, *(path.relative_to(planning.root).as_posix()
                                  for path in files_under(planning.root / folder))]
        script = f"{folder}/conversion/{STATEMENT}"
        table = split_table_name(name)[1]
        step = (f"make {project.table_file_path(name)}: the text of its Table reference, with "
                "SavedTable in place of Table, then its # logic cell, mended, with each import "
                "from references/ as one from tables/")
        if script in archived:
            step = ("convert its script again in admin/onboarding.ipynb: "
                    f'onboarding.convert("{table}", file="{planning.archive}/{script}", '
                    "query=query)")
        planning.left.update((name, notebook))
        planning.references.box_texts[notebook] = (
            f"{stop.problem_in(notebook)} The create() and write() of {name} didn't work in "
            "8.x either, and no table and no Scheduled run that works reads it, so 9 has no "
            f"file for it: {reference} and all of {folder}/ are in {planning.archive}/. If you "
            f"still want it, {step}.{_line_of_your_readers(stop)}")
    return archived


def _line_of_your_readers(stop: CannotCarry) -> str:
    """What the checklist adds where scripts or notebooks of yours read what can't be
    carried."""
    readers = list(dict.fromkeys(stop.read_by))
    if not readers:
        return ""
    reads, stops = ("reads", "stops") if len(readers) == 1 else ("read", "stop")
    return f" {in_words(readers)} {reads} it, and {stops} in 9 until you do that."


def _check_paths_for_9(upgrade: Upgrade, plan: _TablesFor9, originals: list[str],
                       start_files: list[Path]) -> None:
    from . import project  # project imports upgrades

    root = upgrade.root
    for folder in project.START_FOLDERS:
        _check_upgrade_folder(root / folder, root)
    for path in start_files:
        _check_upgrade_destination(root / path, root, allow_file=True)
    for target in [*plan.tables, *plan.exports]:
        _check_upgrade_destination(root / target, root)
    for original in [*originals, *plan.blocks]:
        _check_upgrade_destination(root / original, root, allow_file=True)
        _check_upgrade_destination(upgrade.archive / original, root)


def _copies_to_archive(root: Path, plan: _TablesFor9, originals: list[str]) -> list[str]:
    """The copies Jupyter kept in each old folder that would hold nothing else: Jupyter hides
    them, so the folder would look empty there. Python's own copies go with the folder."""
    copies = []
    stems = set(plan.names)
    stems |= {Path(original).parts[1] for original in originals
              if original.startswith("tables/")}
    for folder in [root / REFERENCE.folder, *(root / "tables" / stem for stem in stems)]:
        others = [path for path in folder.rglob("*") if path.is_file()
                  and path.relative_to(root).as_posix() not in originals]
        if any(COPY_FOLDERS.isdisjoint(path.parts) for path in others):
            continue  # a file of the user's is there too
        for path in others:
            if "__pycache__" in path.parts:
                path.unlink()
            else:
                copies.append(path.relative_to(root).as_posix())
    return sorted(copies)


def _retire_for_9(upgrade: Upgrade, plan: _TablesFor9, originals: list[str],
                  start_files: list[Path]) -> None:
    """Take out an old folder only when it holds nothing of the user's."""
    folders = {Path(original).parent / "__pycache__" for original in originals}
    for copy in _copies_to_archive(upgrade.root, plan, originals):
        upgrade.archive_copy(copy)
        folders.update(Path(copy).parents)
    for original in originals:
        path = Path(original)
        if path in start_files:
            upgrade.retire(original, "then replaced it with the Toolbox 9 version")
        else:
            upgrade.retire(original)
        if path.parts[0] == "tables" and path.suffix == ".ipynb":
            folders.add(path.parent / "lineage")
        folders.update(path.parents)
    # The Upgrade notebook can be running in admin/workflows/upgrade.
    here = Path.cwd().resolve()
    root = upgrade.root.resolve()
    for folder in sorted(folders, reverse=True):
        path = root / folder
        if here.is_relative_to(path):
            continue
        if folder.parts and path.is_dir() and not any(path.iterdir()):
            path.rmdir()


def _mark_code_for_8(upgrade: Upgrade, plan: _TablesFor9, moved: upgrade_runs.Moved) -> None:
    """Mark each line of yours, outside scheduled_runs/, that still reads references/, calls an
    8.x Project action or names a file that moved, in a table's file, a Building block or a
    script or notebook of your own. A table's file names none: its texts are the warehouse's."""
    from . import upgrade_runs
    from .upgrade_tables import (
        marks_for_9, marks_for_star_imports, marks_for_the_setup_cells_names,
    )

    for path in _searched_files(upgrade.root):
        relative = path.relative_to(upgrade.root).as_posix()
        if relative.startswith("scheduled_runs/") or relative in plan.left:
            continue
        cells = [(cell, text) for cell, kind, text in texts_of(path) if kind == "code"]
        code = [text.removeprefix("\ufeff") for _, text in cells]
        marks = marks_for_9(code, plan.names) + plan.handed_on.get(relative, [])
        for index, text in enumerate(code):
            marks += [(index, line, what) for line, what in upgrade_runs.imports_9_lacks(text)]
        marks += marks_for_star_imports(code, module_of(relative), upgrade.root)
        if relative in plan.setup_names:
            marks += [(0, line, what) for line, what in marks_for_the_setup_cells_names(
                code[0], plan.setup_names[relative])]
        if relative not in plan.tables:
            marks += upgrade_runs.lines_on_the_old_layout(relative, code, moved, upgrade.root)
        # Bottom up, so each mark leaves the lines above it where they were.
        for index, line, what in sorted(set(marks), reverse=True):
            if is_other_language(code[index]):  # a # line may be no comment there
                upgrade.add_box(relative, cells[index][0], line, what)
            else:
                upgrade.mark(relative, line, what, cell=cells[index][0])


def _list_files_left_in_table_folders(upgrade: Upgrade, plan: _TablesFor9) -> None:
    """Give each file of yours an old Table folder still holds a box, so none is overlooked. A
    folder whose notebook stays has the notebook's."""
    for stem in plan.names:
        folder = f"tables/{stem}/"
        files_left = files_under(upgrade.root / folder)
        if table_notebook(stem) in plan.left or not files_left:
            continue
        step = "so move the file wherever you like."
        readers = _files_that_name_a_folder(upgrade.root, stem)
        if readers:
            reads = singular_or_plural(len(readers), "reads", "read")
            lines = singular_or_plural(len(readers), "that line", "those lines")
            step = (f"but {in_words(readers)} {reads} {folder}: leave this file there, or "
                    f"change {lines} too.")
        for path in files_left:
            relative = path.relative_to(upgrade.root).as_posix()
            upgrade.boxes.append(f"kept {relative}, a file of yours. Toolbox 9 reads no table "
                                 f"from {folder}, its old folder, {step}")


def _files_that_name_a_folder(root: Path, stem: str) -> list[str]:
    """Each file of the Project, by its path, whose code names an old Table folder in a text or
    an import, but for the files in that folder itself."""
    from . import upgrade_runs

    readers = []
    for path in files_in_use(root):
        relative = path.relative_to(root).as_posix()
        code = [text for _, kind, text in texts_of(path) if kind == "code"]
        if not relative.startswith(f"tables/{stem}/") and any(
                upgrade_runs.names_a_table_folder(text, stem) for text in code):
            readers.append(relative)
    return readers


def _say_what_moved(upgrade: Upgrade, plan: _TablesFor9) -> None:
    """Give one box to all the Hive and Hivevars files that moved: what runs one by its path,
    such as a scheduler, finds nothing there now."""
    moved = [f"{old} is now {new}" for new, old in plan.exports.items()
             if Path(old).suffix in (".hql", ".hivevars") and new not in plan.export_texts]
    archive = upgrade.archive.relative_to(upgrade.root).as_posix()
    moved += [f"{old} is now {archive}/{old}" for old in plan.originals
              if Path(old).suffix in (".hql", ".hivevars") and old not in plan.exports.values()
              and Path(old).stem == Path(old).parent.name]
    if moved:
        upgrade.boxes.append(
            "If a scheduler, or a script outside the Project, runs or reads one of these files "
            f"by its path, change the path there: {'; '.join(moved)}. If it finds them by a "
            "pattern, such as tables/*/*.hql, keep each <table>.original.hql out of it: that "
            "one is someone else's script, and running it writes their table.")


def _say_what_wasnt_read(upgrade: Upgrade) -> None:
    """Give a box to each file of 8.x's admin folder that goes to admin/removed/ unread, as a
    Git conflict left in it stops anything from reading it."""
    for workflow in WORKFLOWS:
        path = notebook_path(upgrade.root, workflow)
        if path.is_file() and read_cells_if_readable(path) is None:
            upgrade.say(path.relative_to(upgrade.root).as_posix(),
                        "It isn't a notebook Jupyter can open, so the Upgrade read nothing in "
                        "it. 9 has no such notebook: it is as it was, in admin/removed/.")
    if (upgrade.root / PROMOTED).is_file() and json_record(upgrade.root / PROMOTED) is None:
        upgrade.say(PROMOTED.as_posix(),
                    "It can't be read, so the Upgrade doesn't know which prod tables promote "
                    "made, nor whether you changed one since. It is as it was, in "
                    "admin/removed/. Before you promote a table again, look whether its prod "
                    "copy has the same name and no change of its own.")


# The admin notebook that writes every table, which 8.x's how-to has a scheduler run.
RUN_TABLES = "admin/run_tables.ipynb"


def _writes_the_tables(notebook: Path) -> bool:
    """Whether a notebook calls run_tables with your execute, a call 8.x wrote as a comment."""
    from . import upgrade_runs  # it imports this file

    for _, kind, text in texts_of(notebook):
        tree = _parsed(text)
        if kind != "code" or tree is None:
            continue
        if any(map(upgrade_runs.runs_the_tables, ast.walk(tree))):
            return True
    return False


def _say_what_runs_do(upgrade: Upgrade, plan: _TablesFor9) -> None:
    """Say what the Scheduled runs do in 9, and which table no run writes for what reads it."""
    from . import project

    for name in plan.not_listed:
        upgrade.boxes.append(
            f"{project.table_file_path(name)}: 8.x's registry didn't list {name}, so "
            "your Scheduled runs read it and never wrote it. The last line of its file, "
            "WRITTEN_BY_RUNS = False, keeps that. If a run that reads it should write it "
            "first, delete that line")
    if not any((upgrade.root / SCHEDULED_RUN.folder).rglob("*.ipynb")):
        return
    upgrade.about_runs = [
        "They run as they are, but for each line a box below names. `from sqlglot_composer "
        "import project` still gives project.load, project.build_run and the other calls they "
        "make. The Upgrade changed "
        "only their imports from references/, as that folder is gone. Where a run imports a "
        "name of yours that `from sqlglot_composer import *` below it now gives too, such as "
        "run_log, the Upgrade added a line that imports yours again.",
        "A run that imports a table now runs the top of that table's file, and of each table "
        "it reads, so it needs the libraries, settings and rights those lines use.",
        "Commit admin/log.csv and admin/project_version.txt with your other files. Each run "
        "adds a line to the log for each Statement it sends. Without the log, or the right to "
        "write it, a run still sends, and warns once.",
        "The Project's folder now takes the module name tables, which PyTables has too. If "
        "PyTables is installed, as with Anaconda, put the Project first on the path with "
        "sys.path.insert(0, ...), and save .h5 files in a script that doesn't have the Project "
        "on its path.",
        "Keep Build and Run as they are. To add the loop, which can fill in days a run missed, "
        'follow how-to 31, "A run made before 8.13": your own project.build_run(...) line goes '
        "inside the loop, and a failed day no longer fails the notebook, so read run_log.csv.",
        *_lines_of_days_the_loop_cant_move(upgrade.root, plan),
        'Leave START_FROM as "": a run no longer starts partway.',
    ]


def _lines_of_days_the_loop_cant_move(root: Path, plan: _TablesFor9) -> list[str]:
    """What to say of the tables' files and Building blocks that ask Python itself for the day,
    which gives a loop's every Run day the same one; none where no file does."""
    from . import upgrade_tables

    texts = {path.relative_to(root).as_posix(): python_text(path)
             for path in files_under(root / BUILDING_BLOCK.folder, "*.py")
             if upgrade_tables.why_python_cant_read(path) is None}
    files = [file for file, text in (plan.tables | texts).items()
             if upgrade_tables.asks_python_for_the_day(text)]
    if not files:
        return []
    calls = singular_or_plural(len(files), "calls", "call")
    return [f"The loop moves only the Toolbox's today(). {in_words(files)} {calls} "
            "datetime.date.today() or datetime.now(), which gives every Run day of a loop the "
            "same day. Before you add the loop, change it there to today() from "
            "sqlglot_composer."]


def _files_to_retire(upgrade: Upgrade, plan: _TablesFor9) -> list[str]:
    """Each file of the 8.x Project that 9 has no use for, or writes anew, by its path."""
    from . import project, upgrade_admin, upgrade_runs

    originals = plan.originals + upgrade_admin.retired_files(upgrade.root)
    if RUN_TABLES in originals and upgrade_runs.cells_that_send(upgrade.root / RUN_TABLES):
        originals.remove(RUN_TABLES)
        upgrade.boxes.append(
            f"{RUN_TABLES} stays, as it writes your tables when it is run, and a scheduler may "
            "run it: it works as before. Delete it once nothing runs it")
    return originals + project.builder_page_files(upgrade.root)


# What the checklist says once the logs of 8.x are in admin/log.csv.
LOGS_CHECKLIST_LINES = [
    "combined the logs in admin/log.csv, oldest first, keeping any entries already there. The "
    "`table` column can list several names separated by semicolons.",
    "kept each call from admin_log.md as an `action` row. It can name tables the call only "
    "read. Check `what` to see whether the call worked.",
    "kept each send from sent.csv as a `sent` row. Its `table` column lists the tables written "
    "to the warehouse.",
]


def _tables_still_broken(upgrade: Upgrade, plan: _TablesFor9) -> set[str]:
    """Each table that couldn't be imported in 8.x and may not be in 9: not one whose # logic
    cell lacked only a name that its new file takes from another cell."""
    from . import project, upgrade_tables

    broken = set()
    for name in upgrade.broken_before.intersection(plan.names.values()):
        text = plan.tables[project.table_file_path(name)]
        given = set().union(*map(upgrade_tables.bound_names, ast.parse(text).body))
        if upgrade.names_lacked.get(name) not in given:
            broken.add(name)
    return broken


def _files_moved(upgrade: Upgrade, plan: _TablesFor9, originals: list[str],
                 start_files: list[Path]) -> upgrade_runs.Moved:
    """Where this step puts what your runs and scripts may name."""
    from . import project, upgrade_runs

    def file_of(name: str) -> str:
        """A table's file, given its name; a Building block's path is its file already."""
        return name if "/" in name else project.table_file_path(name)

    return upgrade_runs.Moved(
        tables=plan.names, table_texts=plan.tables,
        block_texts={path: file.text for path, file in plan.blocks.items()},
        carried={old: new for new, old in plan.exports.items()},
        archived=[path for path in originals if Path(path) not in start_files],
        broken=set(map(file_of, _tables_still_broken(upgrade, plan))),
        asks_on_import=set(map(file_of, upgrade.asks_on_import)))


def to_9(upgrade: Upgrade) -> None:
    """Carry the 8.13 tables and admin folder into 9 without running a Project's code.
    project.upgrade() imports each new table file after this step, before it records 9.0.

    Plan the whole step before writing. Archive originals, including edited Templates and
    notebooks, before adding anything start() makes in their place.
    """
    from . import project, project_files, upgrade_admin, upgrade_runs

    root = upgrade.root
    plan = _tables_for_9(upgrade)
    log = upgrade_admin.merged_log(root)
    copies = upgrade_admin.prod_copies(root)
    originals = _files_to_retire(upgrade, plan)
    is_log_rewritten = log.rows or project.LOG.as_posix() in log.box_texts
    if is_log_rewritten and (root / project.LOG).is_file():
        originals.append(project.LOG.as_posix())
    start_files = project.start_files()
    _check_paths_for_9(upgrade, plan, originals, start_files)
    upgrade.planned_tables = plan.made_from
    upgrade.left |= plan.left
    upgrade.columns_alone = {name: _table_without_its_logic(root, stem, plan.names)
                             for stem, name in plan.names.items()
                             if name in upgrade.asks_on_import}
    for relative, box_text in (plan.box_texts | log.box_texts).items():
        upgrade.say(relative, box_text)
    for copy in copies:
        box_text = upgrade_admin.box_of_another_name(copy)
        if box_text is not None:
            upgrade.boxes.append(box_text)
    _say_what_wasnt_read(upgrade)
    with project_files.put_back_if_refused(root, upgrade_parts(root)):
        moved = _files_moved(upgrade, plan, originals, start_files)
        upgrade_runs.carry_runs(upgrade, moved)
        upgrade_runs.say_which_table_notebooks_sent(upgrade, moved)
        _say_what_runs_do(upgrade, plan)
        for target, text in plan.tables.items():
            upgrade.add(target, text)
        for target, original in plan.exports.items():
            (root / target).parent.mkdir(parents=True, exist_ok=True)
            (root / target).write_bytes(plan.export_texts.get(target)
                                        or (root / original).read_bytes())
            upgrade.changed.append(f"carried {original} to {target}")
        for relative, file in plan.blocks.items():
            upgrade.rewrite(relative, file.text, newline="", encoding=file.encoding)
        _retire_for_9(upgrade, plan, originals, start_files)
        _mark_code_for_8(upgrade, plan, moved)
        _list_files_left_in_table_folders(upgrade, plan)
        _say_what_moved(upgrade, plan)
        added = project.add_what_start_makes(root, log.rows)
        upgrade.changed += [f"added {path}" for path in added if path not in originals]
        upgrade_admin.log_prod_copies(root, copies)
        if log.rows:
            upgrade.changed += LOGS_CHECKLIST_LINES


STEPS: dict[str, Callable[[Upgrade], None]] = {
    "8.11": to_8_11, "8.12": to_8_12, "8.13": to_8_13, "9.0": to_9,
}
