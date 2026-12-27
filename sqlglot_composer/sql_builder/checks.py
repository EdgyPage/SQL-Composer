"""The import self-check: the Toolbox's folder checks itself before any other file is trusted.

At work the Toolbox is one folder pasted beside your scripts. Its __init__.py runs these checks
before any other file is trusted, and so does SQL Builder's folder where it is copied out alone.
The folder's version.txt says which Toolbox and version it is, and, in a copy from the download,
lists every file with its hash. If a file is missing or extra, if version.txt is missing or
unreadable, or if this Python can't run the Toolbox, the import stops and says what happened,
why it matters and the usual fix. A file whose hash isn't the one listed, edited by hand or
pasted from another download, only warns. Every message is headed by the folder you imported,
`importing`, whichever folder it found the problem in.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
import warnings
from typing import NamedTuple, NoReturn

from . import _four_part_message, _stop
from .core.shared import singular_or_plural

_PYTHON_NEEDED = (3, 11)

VERSION_FILE = "version.txt"

# version.txt's first line, such as "sqlglot Composer 7.2": the Toolbox and its version.
_FIRST_LINE = re.compile(r"(?P<product>.+) (?P<version>\d+\.\d+)")
# Its export line, such as "exported 2026-10-26 14:05 from dev commit 768f7ce...", or, from a
# preview of a checkout, "... from dev commit 768f7ce... (a preview of the checkout)".
_EXPORTED = re.compile(r"exported (?P<when>\d{4}-\d\d-\d\d \d\d:\d\d) from dev commit .+")
# Each file's line: its git hash, two spaces, and its name.
_FILE_LINE = re.compile(r"(?P<hash>[0-9a-f]{40})  (?P<name>\S+)")

class VersionFile(NamedTuple):
    """What a folder's version.txt says: the Toolbox, its version, when it was exported (None on
    dev) and each file's hash (None on dev)."""

    product: str
    version: str
    exported: str | None
    hashes: dict[str, str] | None


def git_hash(data: bytes) -> str:
    """The hash `git hash-object` gives a file holding `data`, with its line endings as LF, so a
    copy saved with Windows line endings hashes the same."""
    data = data.replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def check_python(product: str, importing: str) -> None:
    """Stop if this Python is too old for the Toolbox."""
    if sys.version_info[:2] < _PYTHON_NEEDED:
        _stop(
            what=f"{product} needs Python 3.11 or newer, and this is Python "
            + ".".join(str(n) for n in sys.version_info[:3]) + ".",
            why=f"{product} is tested only on Python 3.11 and newer, and parts of it may not "
            "work on an older one.",
            fix="Choose a Python 3.11 or newer kernel (Kernel > Change Kernel in JupyterLab), "
            "or ask whoever looks after your environment to add one.",
            folder=importing,
        )


def read_version_file(here: str, product: str, importing: str) -> VersionFile:
    """The folder's version.txt, or a stop if it is missing, or its first line doesn't name this
    Toolbox and a version."""
    on_disk = os.path.basename(here)
    path = os.path.join(here, VERSION_FILE)
    if not os.path.isfile(path):
        _stop(
            what=f"{VERSION_FILE} is missing from the {on_disk} folder.",
            why=f"It says which version of {product} the folder is and lists its files, and "
            "the folder can't check itself without it.",
            fix=f"Delete the {on_disk} folder, then copy the whole folder in again from the "
            "download.",
            folder=importing,
        )
    # utf-8-sig, since an editor that saves a byte-order mark puts one at the start of line 1.
    with open(path, encoding="utf-8-sig", errors="replace") as file:
        lines = [line.strip() for line in file if line.strip() and not line.startswith("#")]
    first = _FIRST_LINE.fullmatch(lines[0]) if lines else None
    if first is None or first["product"] != product:
        _stop(
            what=f"{on_disk}/{VERSION_FILE} doesn't start with \"{product}\" and a version "
            "number, as the download's does.",
            why=f"The folder can't tell which version of {product} it is, so it can't check "
            "its files.",
            fix=f"Delete the {on_disk} folder, then copy the whole folder in again from the "
            "download.",
            folder=importing,
        )
    exported = None
    for line in lines[1:]:
        found = _EXPORTED.fullmatch(line)
        if found:
            exported = found["when"]
            break
    listed = [found for found in map(_FILE_LINE.fullmatch, lines[1:]) if found]
    hashes = {found["name"]: found["hash"] for found in listed} if listed else None
    return VersionFile(first["product"], first["version"], exported, hashes)


def version_text(product: str, version_file: VersionFile) -> str:
    """The full version: the product and version, and when this copy was exported."""
    if version_file.exported is None:
        return f"{product} {version_file.version}, not exported (dev)"
    return f"{product} {version_file.version}, exported {version_file.exported}"


def check_folder(here: str, product: str, version_file: VersionFile, importing: str) -> None:
    """Stop if a pasted Toolbox folder is missing a file or has an extra one, and warn about a
    file whose hash isn't the one version.txt lists.

    `here` is the folder on disk, `product` what the messages call it, `version_file` its
    version.txt, read, and `importing` the folder you imported. On dev version.txt lists no
    files, and nothing is checked.
    """
    if version_file.hashes is None:
        return
    on_disk = os.path.basename(here)
    present = file_paths_in(here)
    # Only a commit needs the folder's .gitignore, and a copy may leave out hidden files.
    hashes = {name: listed for name, listed in version_file.hashes.items()
              if not name.startswith(".")}
    files = sorted([*hashes, VERSION_FILE])
    extra = [name for name in present if name not in files]
    if extra:
        _stop_for_extra_files(extra, on_disk, product, version_file.version, importing)
    missing = [name for name in files if name not in present]
    if missing:
        _stop_for_missing_files(missing, on_disk, product, version_file.version, importing)
    without_init = [folder for folder in _subfolders_in(present)
                    if f"{folder}/__init__.py" not in present]
    if without_init:
        _stop_for_subfolders_without_init(without_init, on_disk, product, version_file.version,
                                          importing)
    changed = []
    for name, listed in hashes.items():
        with open(os.path.join(here, *name.split("/")), "rb") as file:
            if git_hash(file.read()) != listed:
                changed.append(name)
    if changed:
        _warn_of_changed_files(changed, on_disk, product, version_file.version, importing)


def file_paths_in(here: str) -> list[str]:
    """Each file in the folder, by its posix path in it, such as "public.py" or
    "schedule/days.py": its own files, and those of every subfolder, however deep."""
    paths = []
    for name in _entries_in(here):
        inner = os.path.join(here, name)
        if os.path.isdir(inner):
            paths += [f"{name}/{path}" for path in file_paths_in(inner)]
        else:
            paths.append(name)
    return sorted(paths)


def _subfolders_in(paths: list[str]) -> list[str]:
    """Each subfolder that holds one of `paths`, by its posix path, such as "schedule" and
    "schedule/inner"."""
    folders = set()
    for path in paths:
        parts = path.split("/")[:-1]
        folders.update("/".join(parts[:end]) for end in range(1, len(parts) + 1))
    return sorted(folders)


def _entries_in(folder: str) -> list[str]:
    """The names in `folder`, but for Python's __pycache__ and hidden names such as ".git"."""
    return [name for name in os.listdir(folder)
            if name != "__pycache__" and not name.startswith(".")]


def _stop_for_extra_files(extra: list[str], on_disk: str, product: str, number: str,
                          importing: str) -> NoReturn:
    """Stop for files in the folder, named `on_disk`, that version.txt doesn't list."""
    _stop(
        what=f"{', '.join(extra)} {singular_or_plural(len(extra), 'is', 'are')} in the "
        f"{on_disk} folder, but not part of {product} {number}.",
        why=f"A file left over from an earlier version of {product} can still be imported, "
        "and would quietly run old code. A script of your own inside the folder would "
        "be deleted with it at the next update.",
        fix=f"Move any of your own scripts out first: they sit beside the {on_disk} "
        f"folder, never inside it. Then delete the {on_disk} folder, and copy the "
        f"whole folder in again from the {number} download.",
        folder=importing,
    )


def _stop_for_missing_files(missing: list[str], on_disk: str, product: str, number: str,
                            importing: str) -> NoReturn:
    """Stop for files version.txt lists that the folder, named `on_disk`, doesn't hold."""
    _stop(
        what=f"{', '.join(missing)} "
        f"{singular_or_plural(len(missing), 'is', 'are')} missing "
        f"from the {on_disk} folder.",
        why=f"Every file of {product} {number} is needed: a missing .py file would make a "
        "part of it fail later, far from the cause.",
        fix=f"Delete the {on_disk} folder, then copy the whole folder in again from "
        f"the {number} download. "
        f"{left_out_of_a_clone([f'{on_disk}/{name}' for name in missing])}",
        folder=importing,
    )


def left_out_of_a_clone(paths: list[str]) -> str:
    """What to do where a clone lacks these files, as Git never had them."""
    return ("If this is a clone, a line of your .gitignore may have left "
            f"{singular_or_plural(len(paths), 'it', 'them')} out of the commit. In the folder "
            f"you committed from, run this, commit and push, then pull here: git add -f "
            f"{' '.join(paths)}")


def _stop_for_subfolders_without_init(folders: list[str], on_disk: str, product: str,
                                      number: str, importing: str) -> NoReturn:
    """Stop for subfolders of the folder, named `on_disk`, that have no __init__.py."""
    _stop(
        what=f"{', '.join(f'{folder}/' for folder in folders)} in the {on_disk} folder "
        f"{singular_or_plural(len(folders), 'has', 'have')} no __init__.py.",
        why=f"Every subfolder of {product} {number} holds an __init__.py, which lets Python "
        f"import the files in it as part of {product}.",
        fix=f"Delete the {on_disk} folder, then copy the whole folder in again from "
        f"the {number} download.",
        folder=importing,
    )


def _warn_of_changed_files(changed: list[str], on_disk: str, product: str, number: str,
                           importing: str) -> None:
    """Warn about files of the folder, named `on_disk`, whose hash isn't the one version.txt
    lists: it only warns, since a change made on purpose may be one you need."""
    warnings.warn(
        f"{importing} on import:" + _four_part_message(
            what=f"{', '.join(changed)} "
            f"{singular_or_plural(len(changed), 'differs', 'differ')} "
            f"from the {singular_or_plural(len(changed), 'file', 'files')} "
            f"the {product} {number} "
            f"download holds, which {VERSION_FILE} lists.",
            why="A file edited by hand, or pasted from another download, may not work with "
            "the rest of the folder, so the SQL could fail or come out wrong. It only "
            "warns, since a change you made on purpose may be one you need.",
            fix=f"Delete the {on_disk} folder and copy the whole folder in again from the "
            f"{number} download. If you changed a file on purpose, keep that change in a "
            f"script of your own beside the {on_disk} folder instead: this shows at every "
            "import until the folder matches its download.",
            opt_out=None),
        UserWarning, stacklevel=4)
