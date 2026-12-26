"""The Admin log, admin/log.csv: where it is, what adds a line to it, and what reads it back.

It isn't for you to call: the Project actions and each table's methods write the log. A line
says when, its kind, the table and what. The kind "sent" is a Statement sent to the warehouse,
its Hive in `what`. The kind "action" is a Project action, or says that the Statement sent
before it failed: "send: failed, with " and its error, so writes_that_reached_a_table leaves
that Statement out.

It also writes a day in place of Hive's own today, for a Statement sent as of a Run day.
"""

from __future__ import annotations

import csv
import datetime
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NamedTuple

from .core.refusals import refuse, warn_log_not_written
from .sql_builder.core.shared import QUOTED_OR_COMMENT, with_variables_filled_in
from .project_files import REGISTRY, UNFINISHED, open_csv_log

# The one log of a Project (B11).
LOG = Path("admin") / "log.csv"
LOG_COLUMNS = ["when", "kind", "table", "what"]
# The file that says which Toolbox version last wrote a Project.
PROJECT_VERSION = Path("admin") / "project_version.txt"
# What a line's kind is: a Project action, or a Statement sent to the warehouse.
ACTION = "action"
SENT = "sent"
# What convert adds to the line of a table it made again in place of one an older Toolbox's
# convert got wrong: project.check() reads it back.
ROWS_FROM_BEFORE = "The rows saved before are an older Toolbox's."
# How the "action" line a failed send adds starts.
FAILED = "send: failed, with "
# A send an Upgrade brought from 8.13's admin/sent.csv, as "write: daily.ipynb": its kind and
# its script, with no Hive. 8.13 counted these kinds as writes of a table's rows; the others,
# such as "create" and "admin", wrote none.
_WRITE_FROM_SENT_CSV = re.compile(r"(?:write|unchecked|seed): ")
# The words before a table whose rows a Statement writes, in what_it_does's capitals: INSERT,
# MERGE, LOAD DATA and CREATE TABLE ... AS SELECT. An ALTER or a CREATE alone writes no row.
_WRITES_ROWS = re.compile(
    r"\b(?:INSERT\s+(?:OVERWRITE|INTO)|MERGE\s+INTO|INPATH\s+''\s+(?:OVERWRITE\s+)?INTO)"
    r"(?:\s+TABLE)?\s+(?P<table>[\w.]+)"
    r"|\bCREATE\s+(?:\w+\s+)*?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<created>[\w.]+)"
    r"(?=.*\bAS\s+\(?\s*(?:SELECT|WITH)\b)", re.DOTALL)


# --- Writing the log --------------------------------------------------------------------------


def holds_a_project(folder: Path) -> bool:
    """Whether a folder is a Project in 9's layout. It holds admin/log.csv, or, where a
    scheduler's copy of the Project lacks the log, admin/project_version.txt. 8.x wrote that
    file too, beside admin/registry.csv, which the Upgrade takes out."""
    if (folder / LOG).is_file():
        return True
    return (folder / PROJECT_VERSION).is_file() and not (folder / REGISTRY).is_file()


def enclosing_project_folder(folder: Path) -> Path | None:
    """The Project of 9 `folder` is in, or is: the nearest one up."""
    for place in [folder, *folder.parents]:
        if holds_a_project(place):
            return place
    return None


# What a Project is known by, as a refusal says when it finds none.
KNOWN_BY = ("admin/log.csv or admin/project_version.txt, the files a Project is known by "
            "(before Toolbox 9, admin/registry.csv)")


# Which folder to give a Project, as project.check() and the refusal below both say it.
WHERE_A_PROJECT_IS = (
    "Give Project(...) the folder that holds admin/ and tables/: from a notebook in admin/, "
    'that is Project("..").')


def check_is_a_projects_folder(root: Path, holds: str = "tables") -> None:
    """Refuse a folder with no `holds` folder in it, before a Project action writes a file
    there: with admin/log.csv in it, admin/ itself would count as a Project from then on."""
    if not (root / holds).is_dir():
        refuse(what=f"{root.name}/ isn't a Project's folder, as it has no {holds}/ in it.",
               why="A Project action writes in the Project's own folders, and here it would "
               "start another Project by mistake.",
               fix=WHERE_A_PROJECT_IS, error=ValueError)


def project_on_either_layout(folder: Path) -> Path | None:
    """The Project `folder` is in, or is, whichever Toolbox last wrote it: the nearest folder
    up that is a Project of 9, or holds 8.x's admin/registry.csv or the copy an Upgrade stopped
    partway left to put the Project back from."""
    for place in [folder, *folder.parents]:
        if (holds_a_project(place) or (place / REGISTRY).is_file()
                or (place / UNFINISHED).is_file()):
            return place
    return None


def log_action(root: str | Path, action: str, table: str, detail: str) -> None:
    """Add a line to the Project's admin/log.csv for a Project action: when, the kind
    "action", the table it was on ("" for the whole Project), and what it did, as
    "<action>: <detail>". log_action(".", "change", "mart_dev.job_totals", "added the column
    minutes") writes "change: added the column minutes" in the line's what."""
    _log_line(Path(root), ACTION, table, f"{action}: {detail}")


def logged_sends(table_file: Path, table: str, send: Callable[[str], object]
                 ) -> Callable[[str], object]:
    """Give back your query or execute, `send`, adding a "sent" line to admin/log.csv for each
    Statement it sends for `table`, whose file is `table_file`, then giving back what `send`
    gives. A table outside a started Project logs nothing."""
    root = enclosing_project_folder(table_file.resolve().parent)
    if root is None:
        return send

    return LoggedSend(root, table, send)


class LoggedSend:
    """A query or execute in a started Project. Log each send before it reaches Hive, and one
    that fails again after it, as "send: failed, with RuntimeError: the reason". Given a
    `run_day`, send and log that day in place of Hive's own today, and given `variables`,
    each one's value where the Hive reads it.

    A log that can't be written stops no send: a Scheduled run's account may have no right to
    write in admin/. It warns once instead."""

    def __init__(self, root: Path, table: str, send: Callable[[str], object],
                 run_day: datetime.date | None = None,
                 variables: Mapping[str, str] | None = None) -> None:
        self.root = root
        self.table = table
        self.send = send
        self.run_day = run_day
        self.variables = variables or {}

    def __call__(self, hive: str) -> object:
        if self.run_day is not None:
            hive = with_today(hive, self.run_day)
        if self.variables:
            hive = with_variables_filled_in(hive, self.variables)
        _log_send(self.root, SENT, self.table, hive)
        try:
            return self.send(hive)
        # A KeyboardInterrupt too: nothing says the Statement finished.
        except BaseException as error:
            why = " ".join(f"{type(error).__name__}: {error}".split())
            _log_send(self.root, ACTION, self.table, f"{FAILED}{why}")
            raise


# Hive's own today, by either name, with or without its brackets, and not the end of another
# name, as in t.current_date. Quoted text and comments are matched first, to be kept.
_HIVES_TODAY = re.compile(
    rf"{QUOTED_OR_COMMENT.pattern}"
    r"|(?<![\w.:])current_(?P<gives>date|timestamp)\b(?:\s*\(\s*\))?",
    re.IGNORECASE)


def with_today(hive: str, day: datetime.date) -> str:
    """Hive with each CURRENT_DATE in it written as DATE '2026-09-25', for `day`, and each
    CURRENT_TIMESTAMP as TIMESTAMP '2026-09-25 00:00:00', the start of that day. Each keeps its
    type, so Hive compares it as it did. Quoted text and comments stay as they were."""
    def in_place(piece: re.Match[str]) -> str:
        if piece["gives"] is None:
            return piece.group()
        if piece["gives"].lower() == "date":
            return f"DATE '{day.isoformat()}'"
        return f"TIMESTAMP '{day.isoformat()} 00:00:00'"

    return _HIVES_TODAY.sub(in_place, hive)


def sends_as_of(day: datetime.date | None, send: Callable[[str], object]
                ) -> Callable[[str], object]:
    """Give back your query or execute, `send`, sending each Statement with `day` in place of
    Hive's own today; as it is when `day` is None, outside a Scheduled run's Loop."""
    if day is None:
        return send
    if isinstance(send, LoggedSend):
        # Still a LoggedSend, which is how a send says the Project's log has its line already.
        return LoggedSend(send.root, send.table, send.send, day, send.variables)

    def send_as_of_day(hive: str) -> object:
        return send(with_today(hive, day))

    return send_as_of_day


def sends_filled_in(variables: Mapping[str, str], send: Callable[[str], object]
                    ) -> Callable[[str], object]:
    """Give back your query, `send`, sending each Statement with the value SET lines give each
    of `variables` in place of it: a query gives back rows, so no SET line goes before it. As
    it is when they give none."""
    if not variables:
        return send
    if isinstance(send, LoggedSend):
        return LoggedSend(send.root, send.table, send.send, send.run_day, variables)

    def send_filled_in(hive: str) -> object:
        return send(with_variables_filled_in(hive, variables))

    return send_filled_in


def _log_line(root: Path, kind: str, table: str, what: str) -> None:
    """Append one line to the log of the Project at `root`, stamped with the time now, its
    heading first in a new file."""
    when = datetime.datetime.now().isoformat(timespec="seconds")
    is_new = not (root / LOG).exists()
    with open(root / LOG, "a", encoding="utf-8", newline="") as log:
        if is_new:
            csv.writer(log).writerow(LOG_COLUMNS)
        csv.writer(log).writerow([when, kind, table, what])


# Each Project a Warning has said has no log, or one that can't be written, since the import.
WARNED_ABOUT: set[Path] = set()


def _log_send(root: Path, kind: str, table: str, what: str) -> None:
    """Add a send's line to the log, or warn, once for each Project, that it can't be. Warn
    too where the log is missing and this starts a new one."""
    problem = ""
    if not (root / LOG).exists():
        problem = "admin/log.csv wasn't there, so this send started a new one."
    try:
        _log_line(root, kind, table, what)
    except OSError as error:
        problem = f"admin/log.csv can't be written: {type(error).__name__}."
    if problem and root not in WARNED_ABOUT:
        WARNED_ABOUT.add(root)
        warn_log_not_written(problem)


# --- Reading it back --------------------------------------------------------------------------


class LoggedWrite(NamedTuple):
    """One write that reached a table: the number of its line in the log, which tells apart two
    in the same second, its time as the log gives it, and the table."""

    number: int
    when: str
    table: str


class LoggedStatement(NamedTuple):
    """One Statement that reached Hive: the number of its line in the log, its time, the table
    the line names, and its Hive."""

    number: int
    when: str
    table: str
    hive: str


def logged_rows(root: Path) -> list[dict[str, str]]:
    """Every line of the log of the Project at `root`, oldest first, or none without the
    file."""
    if not (root / LOG).is_file():
        return []
    with open_csv_log(root / LOG) as log:
        return list(csv.DictReader(log))


def writes_that_reached_a_table(root: Path) -> list[LoggedWrite]:
    """Each write of a table's rows the log of the Project at `root` holds, oldest first, a
    line for each table written. A read such as a preview, a SET line, an ALTER and a Statement
    that failed are none of them."""
    found = []
    for sent in statements_that_reached_hive(root):
        found += [LoggedWrite(sent.number, sent.when, table) for table in tables_written(sent)]
    return found


def statements_that_reached_hive(root: Path) -> list[LoggedStatement]:
    """Each Statement the log of the Project at `root` holds, oldest first, but for those that
    failed."""
    sends: list[LoggedStatement] = []
    for number, row in enumerate(logged_rows(root), start=1):
        if row["kind"] == SENT:
            sends.append(LoggedStatement(number, row["when"], row["table"], row["what"]))
        elif row["what"].startswith(FAILED):
            _drop_the_last_send(sends, row["table"])
    return sends


def _drop_the_last_send(sends: list[LoggedStatement], table: str) -> None:
    """Take out the newest send logged for `table`, the one a failed line is about."""
    for index in reversed(range(len(sends))):
        if sends[index].table == table:
            del sends[index]
            return


def tables_written(sent: LoggedStatement) -> list[str]:
    """The tables whose rows a Statement wrote: its line's own as the line spells it, any other
    in small letters."""
    if _WRITE_FROM_SENT_CSV.match(sent.hive):
        return [table for table in sent.table.split(";") if table]
    return [sent.table if table == sent.table.lower() else table
            for table in tables_given_rows(sent.hive)]


def tables_given_rows(hive: str) -> list[str]:
    """The tables whose rows Hive text writes, in small letters, each once, in order."""
    return list(dict.fromkeys((match["table"] or match["created"]).lower()
                              for match in _WRITES_ROWS.finditer(what_it_does(hive))))


def what_it_does(text: str) -> str:
    """The text in capitals with its strings and comments blanked out, and names in backticks
    kept without them, so a keyword is found only where it is one."""
    def blank(found: re.Match[str]) -> str:
        piece = found.group()
        if piece.startswith("`"):
            return piece[1:-1].replace("``", "`")
        if found["comment"] is not None:
            return " "  # As Hive reads it: a comment keeps the words around it apart.
        return "''"
    return QUOTED_OR_COMMENT.sub(blank, text).upper()
