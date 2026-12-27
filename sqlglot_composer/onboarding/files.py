"""The files add_table and convert write, and the user's answer for each file there already."""

from __future__ import annotations

import contextlib
import keyword
from collections.abc import Iterator
from pathlib import Path

from .. import project, saved_tables, unchecked
from ..core.refusals import refuse
from ..sql_builder.core.shared import in_words, python_literal, split_table_name
from ..core.tables import TABLE_NAME
from ..lineage import record_lineage_state
from ..lineage.lineage_state import STATE_FILE
from ..project_files import new_archive_path
from ..project_shared import one_line_message


def project_folder(call: str) -> Path:
    """The Project the notebook is in, with its log and Lineage state inside it."""
    root = project.enclosing_project_folder(Path.cwd())
    if root is None:
        refuse(what=f"{call} couldn't find a Project here.",
               why="A Project has an admin/log.csv where each Project action is recorded.",
               fix="Run the call from your Project, for example from its admin/ folder.",
               error=ValueError)
    project_file(root, project.LOG.as_posix())
    project_file(root, STATE_FILE.as_posix())
    return root


def given_file(root: Path, file: str | Path) -> Path:
    """The file an onboarding call names, from the folder you're working in or, when it isn't
    there, from the Project's top: a notebook in admin/ finds "jobs.hql" and
    "admin/jobs.hql" alike. The first of the two when neither is there."""
    here = Path.cwd() / file
    from_the_top = root / file
    if not here.is_file() and from_the_top.is_file():
        return from_the_top
    return here


def table_path(name: str) -> str:
    """The Project path of a table that Python can import by its Database and table names."""
    if not isinstance(name, str) or not TABLE_NAME.fullmatch(name):
        refuse(what=f"{name!r} isn't a Database and a table name.",
               why="The Database names the folder and the table names the file in it.",
               fix='Write the name as "ops.job_events", with letters, digits and underscores.',
               error=ValueError)
    relative = project.table_file_path(name)
    for part in split_table_name(name):
        if (not part.isidentifier() or keyword.iskeyword(part)
                or (part.startswith("__") and part.endswith("__"))):
            refuse(what=f"Python can't import {name} by the name {part!r}.",
                   why="Each part must be a Python name. Python keywords like 'class' "
                   "and names starting and ending with '__' are reserved.",
                   fix="Start each part with a letter or underscore and avoid reserved names, "
                   "as in ops.job_events.",
                   error=ValueError)
    return relative


def project_file(root: Path, relative: str) -> Path:
    """A file in this Project, reached by its own path, without following a link elsewhere."""
    path = root / relative
    if (bool(Path(relative).anchor) or not path.is_relative_to(root) or path.resolve() != path
            or (path.exists() and not path.is_file())):
        refuse(what=f"{relative} isn't a file path inside this Project.",
               why="A Project action writes only the Project's own files.",
               fix="Check the path and its folders for a link or a folder in a file's place.",
               error=ValueError)
    return path


def files_to_write(root: Path, paths: list[str], overwrite: dict[str, str] | None,
                   call: str) -> dict[str, str]:
    """Each file to write, marked 'new' or 'overwrite'. A 'keep' file drops out before any
    work, and every file still needing an answer is named in one stop."""
    if overwrite is None:
        overwrite = {}
    if not isinstance(overwrite, dict):
        refuse(what=f"{call} needs a dictionary for overwrite=.",
               why="You answer separately for each file that exists already.",
               fix="Leave out overwrite= first, then review the printed OVERWRITE choices.")
    existing = {path for path in paths if project_file(root, path).is_file()}
    for path, answer in overwrite.items():
        if path not in existing or answer not in ("keep", "overwrite"):
            refuse(what=f"{call} can't use the answer {answer!r} for {path!r}.",
                   why='Only an existing file this call would write takes an answer, '
                   '"keep" or "overwrite".',
                   fix="Run again without overwrite= to see which files need an answer.",
                   error=ValueError)
    waiting = sorted(existing - overwrite.keys())
    if waiting:
        lines = []
        for path in sorted(existing):
            answer = overwrite.get(path, "overwrite")
            lines.append(f"    {python_literal(path)}: {python_literal(answer)},")
        block = "\n".join(["OVERWRITE = {", *lines, "}"])
        why = ('The OVERWRITE dictionary below selects "overwrite" for each unanswered '
               'file. This moves the old file to admin/removed/ before replacing it.')
        if any(path.endswith(".hql") for path in paths):
            why += (" If you keep the .py and replace the .hql, convert exports the Hive "
                    "from the .py you kept. A new .original.hql comes from the input script.")
        refuse(what=f"{call} would write over {in_words(waiting)}. It wrote nothing.",
               why=why,
               fix='Copy the dictionary into your code before the call. Change "overwrite" '
               'to "keep" for each file you want to leave alone. Then run the call with '
               'overwrite=OVERWRITE.',
               opt_out="Skip this call to leave everything as it is.\n\n" + block,
               error=FileExistsError)
    return {path: overwrite.get(path, "new") for path in paths if overwrite.get(path) != "keep"}


class WrittenFiles:
    """The files one Project action writes or moves. If the action stops, only those go back
    to how they were: never one that you or another run saved meanwhile."""

    def __init__(self, root: Path) -> None:
        self.root = root
        # Each file written or moved, in order, with what was there before: its bytes, None
        # for no file, or the path in admin/removed/ the file was moved to.
        self.earlier_files: list[tuple[Path, bytes | Path | None]] = []
        self.new_folders: list[Path] = []
        # The table and what was done to it, for a line each in admin/log.csv once all is done.
        self.log_lines: list[tuple[str, str]] = []

    def keep(self, path: Path) -> None:
        """Keep what `path` holds now. Call it just before writing over the file."""
        self.make_folder(path.parent)
        self.earlier_files.append((path, path.read_bytes() if path.is_file() else None))

    def write_new(self, path: Path, text: str) -> None:
        """Write a file that isn't there yet. One saved there meanwhile is left alone."""
        self.make_folder(path.parent)
        with path.open("x", encoding="utf-8", newline="\n") as file:
            self.earlier_files.append((path, None))
            file.write(text)

    def move(self, path: Path, to: Path) -> None:
        """Move a file, such as one a new file replaces."""
        self.make_folder(to.parent)
        path.rename(to)
        self.earlier_files.append((path, to))

    def moved_to(self, path: Path) -> Path | None:
        """Where a file was moved to, None for one that wasn't."""
        moves = dict(each for each in self.earlier_files if isinstance(each[1], Path))
        return moves.get(path)

    def make_folder(self, folder: Path) -> None:
        """Make a folder, noting each one that is new. Python adds __pycache__ to it when it
        imports a table's file."""
        missing = [each for each in (folder / "__pycache__", folder, *folder.parents)
                   if not each.exists()]
        self.new_folders += reversed(missing)
        folder.mkdir(parents=True, exist_ok=True)

    def put_back_files(self, paths: list[Path]) -> None:
        """Undo each write and move of `paths` alone, the newest first, as for a table a
        Conversion leaves out while it writes the others."""
        for path, earlier_file in reversed(self.earlier_files):
            if path not in paths:
                continue
            if earlier_file is None:
                path.unlink(missing_ok=True)
            elif isinstance(earlier_file, Path):
                earlier_file.rename(path)
            else:
                path.write_bytes(earlier_file)
        self.earlier_files = [each for each in self.earlier_files if each[0] not in paths]
        saved_tables.forget_written_modules(path for path in paths if path.suffix == ".py")

    def put_back(self) -> None:
        """Undo each write and move, the newest first, then take out the new folders left
        empty."""
        self.put_back_files([path for path, _ in self.earlier_files])
        for folder in reversed(self.new_folders):
            # A folder that isn't empty holds someone else's file.
            with contextlib.suppress(OSError):
                folder.rmdir()


@contextlib.contextmanager
def put_back_written_files(root: Path, action: str, table: str) -> Iterator[WrittenFiles]:
    """Run a Project action's block, which writes through the WrittenFiles it is given, then
    log what it did. If anything stops it, put its files back and log that it failed. The lines
    of admin/log.csv for what was already sent to the warehouse stay.

    project_files.put_back_if_refused puts back the whole Project, so it would also undo a
    file you or another run saved while a slow DESCRIBE was running. This one can't."""
    files = WrittenFiles(root)
    try:
        yield files
        for name, detail in files.log_lines:
            project.log_action(root, action, name, detail)
    # A KeyboardInterrupt too, as when you stop the notebook's cell.
    except BaseException as error:
        files.put_back()
        why = f"{type(error).__name__}: {one_line_message(error)}".rstrip(": .")
        # The error that stopped the action is the one to show, even if the log takes no line.
        with contextlib.suppress(OSError):
            project.log_action(root, action, table,
                                 f"failed with {why}. The files it changed are as they were "
                                 "before.")
        raise


def archive_replaced(files: WrittenFiles, replaced: list[str]) -> list[str]:
    """Move each file in `replaced` into one new folder under admin/removed/, and give a line
    for each."""
    root = files.root
    archive = new_archive_path(root, "onboarding", unchecked.now())
    lines = []
    for relative in replaced:
        path = project_file(root, relative)
        old = project_file(root, (archive / relative).relative_to(root).as_posix())
        files.move(path, old)
        lines.append(f"Moved {relative} to {old.relative_to(root).as_posix()}.")
    return lines


def files_answered_overwrite(choices: dict[str, str]) -> list[str]:
    """The files the user chose to replace."""
    return [relative for relative, choice in choices.items() if choice == "overwrite"]


def write_file(files: WrittenFiles, relative: str, text: str) -> str:
    """Write one file in the Project once its overwrite choice has been applied."""
    path = project_file(files.root, relative)
    files.write_new(path, text)
    if path.suffix == ".py":
        saved_tables.forget_written_modules([path])
    return f"Wrote {relative}."


def record_lineage(files: WrittenFiles, recorded_by: str) -> list[str]:
    """Record the Project's Lineage state, the last thing an action does."""
    files.keep(files.root / STATE_FILE)
    return record_lineage_state(files.root, recorded_by)
