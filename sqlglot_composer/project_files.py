"""What an 8.x Project's files are named, the registry that lists them, files put back, and
which of a Project's files import which.

It isn't brought by `from sqlglot_composer import *`, and isn't for you to call: the Upgrade
and the Project actions use it. Each kind of thing 8.x made is one FileKind below, holding where
it lives in the Project and what a message calls it. A Building block and a Scheduled run live
there in a Project of Toolbox 9 too.

8.x's registry, admin/registry.csv, is read here and nowhere else, as a Registry.

FilesBefore keeps a Project's files as they are, and puts them back: a Project action that
refuses partway writes nothing (Toolbox 8.11, ticket 07).

modules_in_code, blocks_read and files_importing read what a table's file, a Building block or a
Scheduled run imports, for the Project actions and the Lineage state. Two follow a notebook's
Building blocks themselves: a column's change, which searches their text too, and the Lineage
state of an 8.x Project.

python_text reads a .py file in its own encoding, with a byte order mark or without. An action
that writes one back reads it with text_to_edit and writes what bytes_to_write gives.
"""

from __future__ import annotations

import ast
import contextlib
import csv
import datetime
import io
import keyword
import os
import re
import shutil
import tokenize
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import NamedTuple, TextIO

from .core.refusals import refuse
from .notebooks import read_cells_if_readable
from .sql_builder.core.shared import split_table_name

# A time as the logs and a Project's files show it, such as 2026-10-22 09:30:00, and as a
# file's name holds it, such as 20261022-093000.
TIME_SHOWN = "%Y-%m-%d %H:%M:%S"
TIME_IN_A_NAME = "%Y%m%d-%H%M%S"
# The longest field csv is told to read, for a log's Hive: Python 3.11 on Windows keeps it in
# 32 bits, and refuses sys.maxsize.
LONGEST_FIELD = 2**31 - 1
# The registry: the file a folder is a Project by, as start() writes it.
REGISTRY = Path("admin") / "registry.csv"
# The Project as it was before the Upgrade to 9 began, there only until that Upgrade ends.
UNFINISHED = Path("admin") / "upgrade_unfinished.zip"
# Where an archived Table folder, Table reference, Building block or Scheduled run goes, named
# by the time.
REMOVED = "admin/removed"
# The end of a Database module's first line: the Project actions know a file in references/ by
# it as one they wrote, theirs to write again or remove, and not a Table reference.
DATABASE_TITLE = " - a Database: written by the Project actions, never by hand."


class FileKind(NamedTuple):
    """One kind of thing a Project action makes, archives and lists in the registry."""

    # What the registry's kind column holds for it, such as "table_folder".
    kind: str
    # The Project's folder it is in, such as "tables".
    folder: str
    # True for a folder, such as a Table folder; False for a .py file.
    is_folder: bool

    def shown(self, stem: str) -> str:
        """Its path in the Project, as messages show it: tables/mart__daily_job_runs/, a folder,
        ends in /."""
        return f"{self.folder}/{stem}/" if self.is_folder else f"{self.folder}/{stem}.py"

    def path(self, root: Path, stem: str) -> Path:
        """Its path inside the Project at `root`."""
        return root / self.folder / (stem if self.is_folder else f"{stem}.py")

    def archive(self, root: Path, stem: str, when: datetime.datetime) -> str:
        """Move it into admin/removed/, named by `when`, such as
        admin/removed/20261021-093000-ops__jobs.py, and give that path, as messages show it.
        Number a second move of the same name in the same second to keep both copies."""
        source = self.path(root, stem)
        target = new_archive_path(root, source.name, when)
        target.parent.mkdir(exist_ok=True)
        shutil.move(str(source), str(target))
        return f"{REMOVED}/{target.name}{'/' if self.is_folder else ''}"

def new_archive_path(root: Path, name: str, when: datetime.datetime) -> Path:
    """The path in admin/removed/ to move the file or folder `name` to, not made yet, named by
    `when`, such as admin/removed/20260925-143000-mart_dev.job_days. A second one in the same
    second gets a number, so it never mixes with the first."""
    stamp = when.strftime(TIME_IN_A_NAME)
    path = root / REMOVED / f"{stamp}-{name}"
    number = 2
    while path.exists():
        path = root / REMOVED / f"{stamp}-{number}-{name}"
        number += 1
    return path


TABLE_FOLDER = FileKind(
    kind="table_folder", folder="tables", is_folder=True)
REFERENCE = FileKind(
    kind="reference", folder="references", is_folder=False)
BUILDING_BLOCK = FileKind(
    kind="building_block", folder="building_blocks", is_folder=False)
# A Scheduled run's folder, holding the notebook an outside scheduler runs (Toolbox 8.6), named
# as the run is, such as scheduled_runs/weekly/ holding weekly.ipynb.
SCHEDULED_RUN = FileKind(
    kind="scheduled_run", folder="scheduled_runs", is_folder=True)


# The folders of copies that aren't yours to edit: Jupyter's, of each file you save in it, and
# Python's, of each file it imports.
COPY_FOLDERS = {".ipynb_checkpoints", "__pycache__"}


def files_under(folder: Path, pattern: str = "*") -> list[Path]:
    """Each file under `folder`, at any depth, whose name `pattern` matches, such as "*.py",
    sorted, but for the copies Jupyter and Python keep in COPY_FOLDERS."""
    return sorted(path for path in folder.rglob(pattern) if path.is_file()
                  and COPY_FOLDERS.isdisjoint(path.relative_to(folder).parts))


def _is_other_code(folder: Path) -> bool:
    """Whether a folder holds code that isn't the Project's own: a hidden one, a Python
    environment, the libraries installed in one, or a Toolbox, whatever the folder's name."""
    if folder.name.startswith(".") or folder.name in ("site-packages", *COPY_FOLDERS):
        return True
    version = folder / "version.txt"
    return (folder / "pyvenv.cfg").is_file() or (
        version.is_file() and version.read_bytes().startswith(b"sqlglot Composer "))


def code_files(root: Path) -> list[Path]:
    """Each .py file and notebook of the Project's own, sorted: _is_other_code's folders are
    never opened, as an environment kept in the Project can hold thousands of files."""
    found = []
    for place, folders, files in os.walk(root):
        folders[:] = [name for name in folders if not _is_other_code(Path(place, name))]
        found += [Path(place, name) for name in files if name.endswith((".py", ".ipynb"))]
    return sorted(found)


# How each file a Saved table can have beside the others ends, in tables/<db>/ (Toolbox 9):
# its Python file, the Hive and Hivevars export() writes, the original convert read, and
# compare's report. remove() moves them all, and convert those a new conversion replaces.
TABLE_FILE_ENDS = (".py", ".hql", ".hivevars", ".original.hql", ".compare.md")


# The first line of an .original.hql whose names have no Database: which one they are in. The
# Database travels with the original, even when the user keeps the old Python file.
ORIGINAL_DATABASE = "-- sqlglot_composer original database = "


def table_stem(name: str) -> str:
    """A table's name as its files and folders are named, mart__daily_runs for
    mart.daily_runs."""
    return name.replace(".", "__", 1)


def table_name_of_stem(stem: str) -> str:
    """The table a file's or a folder's name says it holds: mart.daily_runs for
    mart__daily_runs."""
    return stem.replace("__", ".", 1)


def is_importable(name: str) -> bool:
    """Whether Python can import a table by its name: not raw.global, whose table is one of
    Python's own words, nor ops.2024_runs, which starts with a digit."""
    return all(part.isidentifier() and not keyword.iskeyword(part)
               and not (part.startswith("__") and part.endswith("__"))
               for part in split_table_name(name))


def view_to_make(name: str) -> tuple[str, str]:
    """For someone else's table whose name Python can't import: a view's name in its place,
    raw.t_global for raw.global, and the Hive that makes the view."""
    database, table = split_table_name(name)
    holds_the_view = database if is_importable(f"{database}.t_{table}") else "<database>"
    view = f"{holds_the_view}.t_{table}"
    return view, f"CREATE VIEW {view} AS SELECT * FROM `{database}`.`{table}`;"


def table_notebook(stem: str) -> str:
    """A Table folder's notebook, as messages show it, such as
    tables/mart__daily_job_runs/mart__daily_job_runs.ipynb."""
    return f"{TABLE_FOLDER.shown(stem)}{stem}.ipynb"


def is_database_module(path: Path) -> bool:
    """Whether a file in references/ is a Database module the Project actions wrote, by its
    first line."""
    with open(path, encoding="utf-8", errors="replace") as file:
        first = file.readline().rstrip("\n")
    return first.startswith('"""') and first.endswith(DATABASE_TITLE)


def table_references(root: Path) -> list[Path]:
    """Every .py file in references/ but __init__.py and the Database modules: the Table
    references, and any other file of yours there."""
    return sorted(path for path in (root / REFERENCE.folder).glob("*.py")
                  if path.name != "__init__.py" and not is_database_module(path))


# --- The registry -----------------------------------------------------------------------------


@contextlib.contextmanager
def open_csv_log(path: Path, errors: str = "strict") -> Iterator[TextIO]:
    """Read a CSV log whose Hive can exceed the CSV reader's limit for one field. `errors` is
    what to do with a byte that isn't UTF-8, as open() takes it."""
    with path.open(encoding="utf-8-sig", errors=errors, newline="") as log:
        previous = csv.field_size_limit(LONGEST_FIELD)
        try:
            yield log
        finally:
            csv.field_size_limit(previous)


class Registry:
    """The registry of the Project at `root`, read once: its rows, oldest first, each a dict
    of its columns: the kind of thing 8.x made, the table or its own name, when it was made,
    and when it was archived, empty while it is in use."""

    def __init__(self, root: Path) -> None:
        self.root = root
        with open_csv_log(root / REGISTRY, errors="replace") as registry:
            # A line Git left around a conflict has no such columns.
            self.rows = [row for row in csv.DictReader(registry)
                         if row.get("kind") and row.get("table")]

    def in_force(self, kind: FileKind) -> list[str]:
        """The names it lists for `kind`, not marked removed, oldest first."""
        return [row["table"] for row in self.rows
                if row["kind"] == kind.kind and not row.get("removed_at")]

    def listed(self, kind: FileKind, name: str) -> bool:
        """Whether it lists `kind` for `name`, not marked removed."""
        return name in self.in_force(kind)


# --- Nothing left behind (Toolbox 8.11, ticket 07) --------------------------------------------

# A Project's own parts, from its top: every file a Project action writes is in one of them.
PROJECT_PARTS = ("admin", "references", "building_blocks", "tables", "scheduled_runs",
                 "warehouse.py")


class FilesBefore:
    """Each file and folder in `parts` of the Project at `root`, each part a path from the
    Project's top, such as "references", as they are when it is made: put_back() makes them so
    again, byte for byte."""

    def __init__(self, root: Path, parts: tuple[str, ...] = PROJECT_PARTS) -> None:
        self.root = root
        self.parts = parts
        self.bytes_by_path = _files_and_folders(root, parts)

    def put_back(self) -> None:
        """Take out each file and folder made in the parts since, the deepest first, then write
        back each folder and file changed or taken out since, the highest first."""
        now = _files_and_folders(self.root, self.parts)
        made = sorted(now.keys() - self.bytes_by_path.keys(), key=lambda path: len(path.parts),
                      reverse=True)
        for path in made:
            if path.is_dir():
                path.rmdir()
            else:
                path.unlink()
        for path in sorted(self.bytes_by_path, key=lambda path: len(path.parts)):
            content = self.bytes_by_path[path]
            if content is None:
                path.mkdir(exist_ok=True)
            elif now.get(path) != content:
                path.write_bytes(content)


def _files_and_folders(root: Path, parts: tuple[str, ...]) -> dict[Path, bytes | None]:
    """Each file in `parts` of the Project at `root`, by its path, with its bytes, and each
    folder, the parts' own included, with None."""
    found: dict[Path, bytes | None] = {}
    for part in parts:
        top = root / part
        paths = [top]
        if top.is_dir():
            paths += top.rglob("*")
        for path in paths:
            if path.is_file():
                found[path] = path.read_bytes()
            elif path.is_dir():
                found[path] = None
    return found


@contextlib.contextmanager
def put_back_if_refused(root: Path, parts: tuple[str, ...] = PROJECT_PARTS) -> Iterator[None]:
    """Run the block; if it raises, as a Project action does when it is refused partway, put
    the Project at `root` back as it was before the block, byte for byte, then raise it again:
    a Project action that refuses writes nothing."""
    before = FilesBefore(root, parts)
    try:
        yield
    # Any exception, a KeyboardInterrupt too, puts the files back, then goes on as it was.
    except BaseException:
        before.put_back()
        raise


class PythonFile(NamedTuple):
    """A .py file's text, its lines ended as the file ends them, and its encoding."""

    text: str
    encoding: str


def _file_as_python_reads_it(path: Path) -> PythonFile:
    """A .py file in the encoding its first lines name, or UTF-8, without a byte order mark.
    Raises SyntaxError or UnicodeDecodeError for one Python can't read."""
    data = path.read_bytes()
    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    return PythonFile(data.decode(encoding), encoding)


def read_python(path: Path) -> PythonFile | None:
    """A .py file as Python reads it, in the encoding its first lines name, or UTF-8; None
    for one Python can't read, such as one saved in another encoding that it doesn't name."""
    try:
        return _file_as_python_reads_it(path)
    except (SyntaxError, UnicodeDecodeError):
        return None


def python_text(path: Path) -> str:
    """A .py file's text, its lines ended \\n, or nothing where it isn't there or Python can't
    read it."""
    file = read_python(path) if path.is_file() else None
    return "" if file is None else file.text.replace("\r\n", "\n").replace("\r", "\n")


def text_to_edit(path: Path) -> str:
    """A .py file's text for an action that edits it and writes it back: its lines ended as the
    file ends them, without a byte order mark, which Python doesn't need. Raises SyntaxError or
    UnicodeDecodeError for a file Python can't read."""
    return _file_as_python_reads_it(path).text


def bytes_to_write(text: str) -> bytes:
    """The bytes of a .py file holding `text`, in the encoding its first lines name, or UTF-8.
    A text with a letter that encoding lacks is written in UTF-8, without the comment."""
    encoding, _ = tokenize.detect_encoding(io.BytesIO(text.encode("utf-8")).readline)
    try:
        return text.encode(encoding)
    except UnicodeEncodeError:
        return without_encoding_comment(text).encode("utf-8")


def without_encoding_comment(text: str) -> str:
    """A .py file's text for a file written in UTF-8: without the comment that names another
    encoding, as Python would read the file in that one."""
    data = text.encode("utf-8")
    encoding, lines_read = tokenize.detect_encoding(io.BytesIO(data).readline)
    if encoding == "utf-8":
        return text
    # Python stops reading at the line that names the encoding, the first or the second.
    after = data[len(b"".join(lines_read)):]
    return b"".join([*lines_read[:-1], after]).decode("utf-8")


def replace_file(path: Path, data: bytes) -> None:
    """Write a file in place of the old one, which stays whole if the write fails. Keep its
    permissions, as another account may run the Scheduled runs that import it."""
    replacement = path.with_name(f"{path.name}.new")
    replacement.write_bytes(data)
    if path.exists():
        shutil.copymode(path, replacement)
    replacement.replace(path)


def file_text(path: Path) -> str:
    """A file's text, or nothing when it isn't there."""
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


# --- What a file imports ----------------------------------------------------------------------

# The package of Building blocks' prod copies, in building_blocks/ (Toolbox 8.5).
PROD_BLOCKS_PACKAGE = "prod"
# An import, from its first word to its line's end, but none after a #. Its names may go on over
# the lines below, in brackets or after a \.
_IMPORT = re.compile(
    r"^[^#\n]*?\b((?:from[ \t]+[\w.]+[ \t]+)?import\b[ \t]*(?:\((?:#[^\n]*\n|[^#)])*\))?"
    r"(?:\\\n|[^\n])*)", re.MULTILINE)


def modules_imported(text: str, package: str = "") -> list[str]:
    """Each module a cell imports from, or imports, by its dotted name: from a.b import c gives
    a.b, and a.b.c too, since c may be a module; whether it is, its caller looks. Given the
    `package` a file is in, such as building_blocks, from .c import d gives
    building_blocks.c."""
    found = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level and package:
                # One dot is the file's own package, and each more the one above it.
                parents = package.split(".")
                parents = parents[:len(parents) - node.level + 1]
                module = ".".join([*parents, module]).strip(".")
            if module:
                found.append(module)
                found += [f"{module}.{alias.name}" for alias in node.names]
        elif isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
    return found


def modules_in_code(text: str, package: str = "") -> list[str]:
    """What modules_imported gives, from code Python can't read whole too, such as a cell with
    a %magic or a file with a <SOURCE_TABLE> to fill in."""
    try:
        return modules_imported(text, package)
    except SyntaxError:
        # Each import is read alone, a <...> as a name.
        statements = _IMPORT.findall(re.sub(r"<\w+>", "_", text))
    found = []
    for statement in statements:
        with contextlib.suppress(SyntaxError):  # only words, as in a string
            found += modules_imported(statement, package)
    return found


def code_texts(path: Path) -> list[str]:
    """The text of a .py file, or of each code cell of a notebook; none of a notebook Jupyter
    couldn't open."""
    if path.suffix == ".ipynb":
        return [text for kind, text in read_cells_if_readable(path) or [] if kind == "code"]
    return [python_text(path)]


def _modules_a_file_imports(root: Path, path: Path) -> list[str]:
    """Each module a .py file or a notebook of the Project at `root` imports."""
    # Its relative imports, such as from . import, start at the package it is in:
    # building_blocks for building_blocks/the_day.py.
    package = ".".join(path.relative_to(root).parent.parts)
    found = []
    for text in code_texts(path):
        found += modules_in_code(text, package)
    return found


def blocks_read(root: Path, file: Path, *, with_prod_copies: bool = False) -> list[Path]:
    """Each Building block file `file` imports, and each one that block imports, in the order
    found: the dev files below building_blocks/, and those in its prod/ too
    `with_prod_copies`."""
    found: list[Path] = []
    to_read = [file]
    while to_read:
        for module in _modules_a_file_imports(root, to_read.pop(0)):
            package, *names = module.split(".")
            if package != BUILDING_BLOCK.folder or not names:
                continue
            if names[0] == PROD_BLOCKS_PACKAGE and not with_prod_copies:
                continue
            path = _file_of_module(root, module)
            if path.is_file() and path not in found:
                found.append(path)
                to_read.append(path)
    return found


def _file_of_module(root: Path, module: str) -> Path:
    """The file a module of the Project is, if it is one: tables/ops/jobs.py for
    tables.ops.jobs."""
    return root.joinpath(*module.split(".")).with_suffix(".py")


def files_importing(root: Path, module: str) -> list[Path]:
    """Each table's file, Building block and file of a Scheduled run of the Project at `root`
    that imports `module`, such as tables.mart_dev.job_days, but not the module's own file."""
    paths = [*files_under(root / TABLE_FOLDER.folder, "*.py"),
             *files_under(root / BUILDING_BLOCK.folder, "*.py"),
             *_run_files(root)]
    own_file = _file_of_module(root, module)
    others = [path for path in paths if path != own_file]
    return [path for path in others if module in _modules_a_file_imports(root, path)]


def runs_loading(root: Path, table: str) -> list[Path]:
    """Each file of a Scheduled run of the Project at `root` that has the table's name in
    quotes, such as "mart_dev.job_days", as one made before 9 loads it by name (ADR 0022)."""
    quoted_name = quoted_name_pattern(table)
    return [path for path in _run_files(root)
            if quoted_name.search("\n".join(code_texts(path)))]


def files_loading(root: Path, table: str) -> list[Path]:
    """Each file of the Project at `root` that loads a table by its name: a run's, as
    runs_loading finds them, and each other table's file and Building block that names it in a
    call such as project.table("mart_dev.job_days")."""
    from .upgrade_tables import tables_loaded  # it imports this file

    quoted_name = quoted_name_pattern(table)
    found = []
    for folder in (TABLE_FOLDER.folder, BUILDING_BLOCK.folder):
        for path in files_under(root / folder, "*.py"):
            text = python_text(path)
            loaded: list[tuple[str, int]] = []
            if quoted_name.search(text):
                with contextlib.suppress(SyntaxError):
                    loaded = tables_loaded(ast.parse(text))
            if table.lower() in [name.lower() for name, _ in loaded]:
                found.append(path)
    return [*found, *runs_loading(root, table)]


def quoted_name_pattern(table: str) -> re.Pattern[str]:
    """What finds a table's whole name in quotes, whatever its capitals, but not after a #."""
    return re.compile(rf"^[^#\n]*[\"']{re.escape(table)}[\"']", re.IGNORECASE | re.MULTILINE)


def _run_files(root: Path) -> list[Path]:
    """Each notebook of the Project's Scheduled runs and each .py file beside one, but not the
    notebooks papermill saved of past runs, which no scheduler runs again."""
    from .upgrade_runs import is_saved_output  # upgrade_runs.py imports this file

    folder = root / SCHEDULED_RUN.folder
    files = [*files_under(folder, "*.ipynb"), *files_under(folder, "*.py")]
    return sorted(path for path in files if not is_saved_output(path))


# What load names the module a logic cell runs as, before the table's name: a function the
# cell defines says it is from "logic of mart.daily_job_runs".
LOGIC_OF = "logic of "


def logic_notebook(module: str) -> str | None:
    """The Table notebook, from the Project's folder, whose logic cell load ran as `module`,
    such as tables/mart__daily_job_runs/mart__daily_job_runs.ipynb; None for any other module,
    and for the logic convert runs before its notebook is written."""
    if not module.startswith(LOGIC_OF):
        return None
    name = module.removeprefix(LOGIC_OF)
    if "." not in name:
        return None  # a Conversion's Statement, built before its notebook is written
    return table_notebook(table_stem(name))


def nearest_folder_holding(files: Sequence[Path], folder: Path) -> Path | None:
    """The nearest folder, from `folder` up, holding any of `files`; None when none does."""
    for place in [folder, *folder.parents]:
        if any((place / file).is_file() for file in files):
            return place
    return None


def project_folder(folder: Path) -> Path | None:
    """The 8.x Project `folder` is in, or is: the nearest folder up holding
    admin/registry.csv, or the copy an Upgrade stopped partway left to put the Project back
    from. Only what reads or writes 8.x's own files asks this: project_log's
    project_on_either_layout finds a Project of 9 too."""
    return nearest_folder_holding([REGISTRY, UNFINISHED], folder)


def project_log(project: Path) -> Path:
    """A Project's Admin log, where its Project actions and Admin statements are logged."""
    return project / "admin" / "admin_log.md"


def working_folder() -> Path:
    """The folder you're working in, Python's own: a notebook's is the notebook's folder."""
    return Path.cwd()


def project_root(call: str) -> Path:
    """The Project the caller works in; refused when it isn't in one."""
    return found_or_refused(
        project_folder(working_folder()), call, "admin/registry.csv",
        why="A Project action changes a Project's folders and logs it in the Project's admin/.",
        fix="Run it from a notebook in the Project, in its admin/.")


def found_or_refused(root: Path | None, call: str, known_by: str, *, why: str, fix: str
                     ) -> Path:
    """The Project a finder gave for the working folder; `call` is refused when it gave none,
    saying the file a Project is known by, `known_by`."""
    if root is None:
        refuse(
            what=f"{call} was run outside a Project: neither the folder you're working in "
            f"nor one above it holds {known_by}.",
            why=why, fix=fix, error=FileNotFoundError,
        )
    return root
