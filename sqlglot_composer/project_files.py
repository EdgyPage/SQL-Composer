"""The registry, and the kinds it lists: a Table folder, a Table reference, a Building block,
a Scheduled run, a Building block's prod copy, and a Conversion folder.

It isn't brought by `from sqlglot_composer import *`, and isn't for you to call: the Project
actions use it. Each kind is one FileKind below, holding where it lives in the
Project, what a message calls it, the Project action that archives it, and how its name maps to
its file or folder: a table's are named for the table, mart__daily_job_runs for
mart.daily_job_runs, and a Building block's for its own name, such as runs_per_job. A new kind
would be one more entry in KINDS.

The registry, admin/registry.csv, is read here and nowhere else: a Project action reads it once,
as a Registry, asks it what it lists, and has the rows it adds, or marks removed, written at
once.

FilesBefore keeps a Project's files as they are, and puts them back: a Project action that
refuses partway writes nothing (Toolbox 8.11, ticket 07).
"""

from __future__ import annotations

import contextlib
import csv
import datetime
import shutil
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import NamedTuple, TextIO

from .core.refusals import refuse

# A time as the logs and a Project's files show it, such as 2026-10-22 09:30:00, and as a
# file's name holds it, such as 20261022-093000.
TIME_SHOWN = "%Y-%m-%d %H:%M:%S"
TIME_IN_A_NAME = "%Y%m%d-%H%M%S"
# The longest field csv is told to read, for a log's Hive: Python 3.11 on Windows keeps it in
# 32 bits, and refuses sys.maxsize.
LONGEST_FIELD = 2**31 - 1
# The registry: the file a folder is a Project by, as start() writes it.
REGISTRY = Path("admin") / "registry.csv"
# The registry's columns: what a Project action made (a Table folder, a Table reference, a
# Building block or a Scheduled run), the table (or the Building block's or the Scheduled run's
# own name, such as runs_per_job), when it was made, and when it was archived, empty while it
# is in use.
REGISTRY_COLUMNS = ["kind", "table", "created_at", "removed_at"]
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
    # What a message calls it, such as "Table folder".
    label: str
    # The Project's folder it is in, such as "tables".
    folder: str
    # True for a folder, such as a Table folder; False for a .py file.
    is_folder: bool
    # True when it is named for a table, such as "ops.jobs"; False for a name of its own.
    by_table: bool
    # The Project action that archives it, or marks its registry row removed.
    remover: str
    # How its files are named, as a refusal to archive one that isn't there says.
    named_as: str
    # True when adding or archiving one writes the Database modules again.
    writes_databases: bool

    def stem(self, name: str) -> str:
        """Its file or folder's name, without .py, for `name`: mart__daily_job_runs for the
        table mart.daily_job_runs, runs_per_job for that Building block."""
        return table_stem(name) if self.by_table else name

    def name_of(self, stem: str) -> str:
        """The name a file or folder of this kind is registered by, read from its stem at its
        first __: a Database whose name holds __, or ends in _, comes back as another name."""
        return stem.replace("__", ".", 1) if self.by_table else stem

    def shown(self, stem: str) -> str:
        """Its path in the Project, as messages show it: tables/mart__daily_job_runs/, a folder,
        ends in /."""
        return f"{self.folder}/{stem}/" if self.is_folder else f"{self.folder}/{stem}.py"

    def path(self, root: Path, stem: str) -> Path:
        """Its path inside the Project at `root`."""
        return root / self.folder / (stem if self.is_folder else f"{stem}.py")

    def found(self, root: Path) -> list[str]:
        """The stem of each one of this kind on disk in the Project at `root`, in order: each
        folder in its folder, or each .py file but __init__.py, and in references/ but the
        Database modules. A Project from before its folder was made, as scheduled_runs/ was in
        8.6, has none."""
        if not (root / self.folder).is_dir():
            return []
        if self.is_folder:
            return sorted(path.name for path in (root / self.folder).iterdir()
                          if path.is_dir())
        if self is REFERENCE:
            return [path.stem for path in table_references(root)]
        return sorted(path.stem for path in (root / self.folder).glob("*.py")
                      if path.name != "__init__.py")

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


# How a table's files are named, as a refusal says when there is none to archive.
_TABLE_FILES = "the files in references/ are named <db>__<table>.py"

TABLE_FOLDER = FileKind(
    kind="table_folder", label="Table folder", folder="tables", is_folder=True, by_table=True,
    remover="remove_table", named_as=_TABLE_FILES, writes_databases=False)
REFERENCE = FileKind(
    kind="reference", label="Table reference", folder="references", is_folder=False,
    by_table=True, remover="remove_reference", named_as=_TABLE_FILES, writes_databases=True)
BUILDING_BLOCK = FileKind(
    kind="building_block", label="Building block", folder="building_blocks", is_folder=False,
    by_table=False, remover="remove_block",
    named_as="the files in building_blocks/ are named as the Building block is, such as "
    "runs_per_job.py", writes_databases=False)
# A Scheduled run's folder, holding the notebook an outside scheduler runs (Toolbox 8.6), named
# as the run is, such as scheduled_runs/weekly/ holding weekly.ipynb.
SCHEDULED_RUN = FileKind(
    kind="scheduled_run", label="Scheduled run", folder="scheduled_runs", is_folder=True,
    by_table=False, remover="remove_scheduled_run",
    named_as="the folders in scheduled_runs/ are named as the Scheduled run is, such as "
    "weekly", writes_databases=False)
# Every kind, in the order check() and register() name them.
KINDS = (TABLE_FOLDER, REFERENCE, BUILDING_BLOCK, SCHEDULED_RUN)
# A Building block's prod copy, which only project.promote makes and archives, promoting it
# again (Toolbox 8.5), so register() never adopts one, as it never does a Conversion folder.
PROD_BLOCK = FileKind(
    kind="prod_building_block", label="prod Building block", folder="building_blocks/prod",
    is_folder=False, by_table=False, remover="promote",
    named_as="the files in building_blocks/prod/ are named as the Building block they copy is",
    writes_databases=False)
# A Conversion folder, a batch's index, which only project.convert makes, so register()
# never adopts one: the scripts as given, what each statement became, and what it wrote.
CONVERSION_FOLDER = FileKind(
    kind="conversion_folder", label="Conversion folder", folder="admin/workflows/convert",
    is_folder=True, by_table=False, remover="remove_conversion",
    named_as="the folders in admin/workflows/convert/ are named as the batch is, such as "
    "weekly", writes_databases=False)


# How each file a Saved table can have beside the others ends, in tables/<db>/ (Toolbox 9):
# its Python file, the Hive and Hivevars export() writes, the original convert read, compare's
# report and the drawing. remove() moves them all, and convert those a new conversion replaces.
TABLE_FILE_ENDS = (".py", ".hql", ".hivevars", ".original.hql", ".compare.md", ".drawing.json")


def table_stem(name: str) -> str:
    """A table's name as its files and folders are named, mart__daily_runs for
    mart.daily_runs."""
    return name.replace(".", "__", 1)


def kinds_named_by(name: str) -> tuple[FileKind, ...]:
    """The kinds a name given to register names: a table's, with a dot, such as "ops.jobs",
    names its Table folder and Table reference; one with no dot names a Building block and a
    Scheduled run."""
    return tuple(kind for kind in KINDS if kind.by_table == ("." in name))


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
def open_csv_log(path: Path) -> Iterator[TextIO]:
    """Read a CSV log whose Hive can exceed the CSV reader's limit for one field."""
    with path.open(encoding="utf-8-sig", newline="") as log:
        previous = csv.field_size_limit(LONGEST_FIELD)
        try:
            yield log
        finally:
            csv.field_size_limit(previous)


def start_registry(root: Path) -> None:
    """Write a new Project's registry, listing nothing yet."""
    _write_registry(root, [])


class Registry:
    """The registry of the Project at `root`, read once: its rows, oldest first, each a dict
    of the registry's columns. The rows it adds, or marks removed, are written at once."""

    def __init__(self, root: Path) -> None:
        self.root = root
        with open(root / REGISTRY, encoding="utf-8", newline="") as registry:
            self.rows = list(csv.DictReader(registry))

    def in_force(self, kind: FileKind) -> list[str]:
        """The names it lists for `kind`, not marked removed, oldest first."""
        return [row["table"] for row in self.rows
                if row["kind"] == kind.kind and not row["removed_at"]]

    def listed(self, kind: FileKind, name: str) -> bool:
        """Whether it lists `kind` for `name`, not marked removed."""
        return name in self.in_force(kind)

    def add(self, listed: list[tuple[FileKind, str]], when: datetime.datetime) -> None:
        """Add a row for each (kind, name) in `listed`, made at `when`, and write the
        registry once."""
        if not listed:
            return
        made = when.strftime(TIME_SHOWN)
        self.rows += [{"kind": kind.kind, "table": name, "created_at": made, "removed_at": ""}
                      for kind, name in listed]
        _write_registry(self.root, self.rows)

    def mark_removed(self, kind: FileKind, name: str, when: datetime.datetime) -> None:
        """Mark its row for `kind` of `name` archived at `when`, if it lists one, and write the
        registry."""
        for row in self.rows:
            if row["kind"] == kind.kind and row["table"] == name and not row["removed_at"]:
                row["removed_at"] = when.strftime(TIME_SHOWN)
        _write_registry(self.root, self.rows)


def _write_registry(root: Path, rows: list[dict[str, str]]) -> None:
    """Write the registry of the Project at `root`: its header, then `rows`."""
    with open(root / REGISTRY, "w", encoding="utf-8", newline="") as registry:
        writer = csv.DictWriter(registry, REGISTRY_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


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


def file_text(path: Path) -> str:
    """A file's text, or nothing when it isn't there."""
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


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
        fix="Run it from a notebook in the Project, such as admin/check_project.ipynb. If you "
        "have no Project yet, make one with project.start().")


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
