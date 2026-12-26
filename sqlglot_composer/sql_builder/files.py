"""The files SQL Builder reads and writes (toolbox-9-build ticket 67; ADR 0020): the CSVs a
person's sample rows come from, in the Inputs folder, `inputs/` beside the notebook, or in
another; and what it saves, in the Outputs folder, `outputs/`.

A CSV is named as its table: `ops.job_runs.csv` is ops.job_runs, and `job_runs.csv` says no
database. Any other name gives a plain one, as `Sales 2026.csv` gives sales_2026. A file that
can't be read, or written, is refused with why, in words and never as Python's error.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from pathlib import Path
from typing import TextIO

from .core.shared import in_words, singular_or_plural
from .core.trees import simple_name
from .drawing import CannotDraw, SampleFile
from .pasted import plain_name_for, separator_of, with_plain_header

INPUTS = Path("inputs")
OUTPUTS = Path("outputs")
CSV_END = ".csv"
# How many rows of a CSV are read: enough for a Join's rows to meet, and few enough that each
# change is worked out at once.
ROWS_READ = 500


# --- Sample rows in ---------------------------------------------------------------------------


def csv_files(folder: Path) -> list[Path]:
    """The CSVs in a folder, by name; refused, with what to do, where there is none."""
    where = f"{folder.as_posix()}/"
    if not folder.is_dir() and folder != INPUTS:
        raise CannotDraw(f"There is no folder {folder.as_posix()}. Type the path of one that "
                         "holds your CSV files, or inputs.")
    found = []
    if folder.is_dir():
        try:
            found = [path for path in folder.iterdir() if path.suffix.lower() == CSV_END]
        except OSError as error:
            raise CannotDraw(f"Could not read {where}: {_reason(error)}.") from error
    if not found:
        raise CannotDraw(f"There is no CSV file in {where} yet. Put one there for each table, "
                         "named as the table is, such as ops.job_runs.csv, then press Read the "
                         "folder again. inputs/ is the folder beside this notebook, where "
                         "Upload a CSV puts a file.")
    return sorted(found, key=lambda path: path.name.lower())


def table_named_by(file: str) -> tuple[str, str]:
    """The database and the table a CSV's name gives, the database "" where it gives none. A
    table's name SQL can't take as it is gives a plain one: orders_1 for orders (1).csv. What
    stands before a dot is a database only where a name of a table's follows it."""
    database, dot, table = file[:-len(CSV_END)].partition(".")
    if not (dot and simple_name(database) and table and not table[0].isdigit()
            and "." not in table):
        database, table = "", file[:-len(CSV_END)]
    if simple_name(table):
        return database, table
    plain = plain_name_for(table)
    return database, plain if simple_name(plain) else f"table_{plain or 1}"


def sample_file_and_rows(path: Path) -> tuple[SampleFile, str]:
    """A CSV's table, and its first rows as pasted text; refused, with why, where it can't be
    read."""
    database, table = table_named_by(path.name)
    try:
        # utf-8-sig, as Excel's "CSV UTF-8" starts a file with a mark no one sees.
        with path.open(encoding="utf-8-sig", newline="") as file:
            text, is_cut = _first_rows(file)
    except UnicodeDecodeError as error:
        raise _not_loaded(path, "it isn't text SQL Builder can read. In Excel, save it as CSV "
                          "UTF-8 (Comma delimited)") from error
    except csv.Error as error:
        raise _not_loaded(path, "one of its cells is too long. A double quote that is never "
                          "closed may be why") from error
    except FileNotFoundError as error:
        raise _not_loaded(path, "it isn't there any more. Press Read the folder "
                          "again") from error
    except OSError as error:
        raise _not_loaded(path, _reason(error)) from error
    if "\0" in text:
        raise _not_loaded(path, "it isn't text. In Excel, save it as CSV UTF-8 (Comma "
                          "delimited)")
    if not text.strip():
        raise _not_loaded(path, "it is empty. Its first line must hold its column names")
    text, renamed = with_plain_header(text, [])
    is_renamed = table not in path.name[:-len(CSV_END)].split(".")
    return SampleFile(path.as_posix(), database, table, is_cut, is_renamed, renamed), text


def _not_loaded(path: Path, why: str) -> CannotDraw:
    return CannotDraw(f"Could not load {path.name}: {why}.")


def _first_rows(file: TextIO) -> tuple[str, bool]:
    """The text of a CSV's header and first rows, as it is written, and whether the file has
    more. The rest of a large file isn't read."""
    header = ""
    while not header.strip():
        header = file.readline()
        if not header:
            return "", False
    file.seek(0)
    lines: list[str] = []

    def lines_read() -> Iterator[str]:
        for line in file:
            lines.append(line)
            yield line

    # A record may go on over several lines.
    records = csv.reader(lines_read(), delimiter=separator_of(header))
    count = last_line = 0
    for record in records:
        if not any(cell.strip() for cell in record):
            continue
        if count == ROWS_READ + 1:  # the header, and the rows
            return "".join(lines[:last_line]), True
        count, last_line = count + 1, records.line_num
    return "".join(lines), False


def path_for_upload(name: str) -> Path:
    """Where an uploaded CSV goes: in the Inputs folder, by its own name, never a path in it."""
    file = name.replace("\\", "/").rpartition("/")[2]
    if not file.lower().endswith(CSV_END):
        raise CannotDraw(f"{file} isn't a CSV file. In Excel, save it as CSV UTF-8 (Comma "
                         "delimited), then upload that.")
    return INPUTS / file


# --- Files out --------------------------------------------------------------------------------


def write_files(files: dict[Path, bytes]) -> None:
    """Write each file, its folder made if it isn't there; refused, with why, at the first that
    can't be written."""
    written: list[str] = []
    for path, content in files.items():
        try:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(content)
        except OSError as error:
            why = _reason(error)
            if path.parent.exists() and not path.parent.is_dir():
                why = (f"{path.parent.name} is a file here, where the folder "
                       f"{path.parent.name}/ goes. Rename that file")
            were = singular_or_plural(len(written), "was", "were")
            saved = f" {in_words(written)} {were} saved." if written else ""
            raise CannotDraw(f"Could not save {path.as_posix()}: {why}.{saved}") from error
        written.append(path.as_posix())


def _reason(error: OSError) -> str:
    """Why the computer the notebook runs on refused a file, in words."""
    if isinstance(error, PermissionError):
        return ("the computer this notebook runs on doesn't allow it. The file may be open in "
                "another program, such as Excel, or the folder may not be yours to use")
    said = error.strerror or "it could not be done"
    return f"the computer this notebook runs on says: {said}"
