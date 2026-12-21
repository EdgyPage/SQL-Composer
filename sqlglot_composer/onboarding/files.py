"""The files add_table and convert write, and the user's answer for each file there already."""

from __future__ import annotations

import keyword
from pathlib import Path

from .. import project_9, tables_9, unchecked
from ..core.refusals import refuse
from ..core.shared import in_words, python_literal, split_table_name
from ..core.tables import TABLE_NAME
from ..lineage.lineage_state import STATE_FILE


def project_folder(call: str) -> Path:
    """The Project the notebook is in, with its log and Lineage state inside it."""
    root = project_9.enclosing_project_folder(Path.cwd())
    if root is None:
        refuse(what=f"{call} couldn't find a Project here.",
               why="A Project has an admin/log.csv where each Project action is recorded.",
               fix="Run the call from your Project, for example from its admin/ folder.",
               error=ValueError)
    project_file(root, project_9.LOG.as_posix())
    project_file(root, STATE_FILE.as_posix())
    return root


def table_path(name: str) -> str:
    """The Project path of a table that Python can import by its Database and table names."""
    if not isinstance(name, str) or not TABLE_NAME.fullmatch(name):
        refuse(what=f"{name!r} isn't a Database and a table name.",
               why="The Database names the folder and the table names the file in it.",
               fix='Write the name as "ops.job_events", with letters, digits and underscores.',
               error=ValueError)
    relative = project_9.table_file_path(name)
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


def archive_replaced(root: Path, choices: dict[str, str]) -> list[str]:
    """Move only files answered 'overwrite' into one new folder under admin/removed/.
    Call inside put_back_if_refused with the writes, log and Lineage state."""
    lines = []
    archive = None
    for relative, choice in choices.items():
        if choice != "overwrite":
            continue
        path = project_file(root, relative)
        if archive is None:
            archive = _create_archive_folder(root)
        old = archive / relative
        old.parent.mkdir(parents=True, exist_ok=True)
        path.rename(old)
        lines.append(f"Moved {relative} to {old.relative_to(root).as_posix()}.")
    return lines


def write_file(root: Path, relative: str, text: str) -> str:
    """Write one file in the Project once its overwrite choice has been applied."""
    path = project_file(root, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(text)
    if path.suffix == ".py":
        tables_9.forget_written_modules([path])
    return f"Wrote {relative}."


def _create_archive_folder(root: Path) -> Path:
    """Make a fresh folder even if two calls start in the same second."""
    when = unchecked.now().strftime(unchecked.TIME_IN_A_NAME)
    name = f"admin/removed/{when}-onboarding"
    relative = name
    number = 1
    while (root / relative).exists():
        number += 1
        relative = f"{name}-{number}"
    folder = project_file(root, relative)
    folder.mkdir(parents=True)
    return folder
