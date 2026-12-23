"""Each Run day in a Scheduled run's Run log, and every Run log collated in admin/."""

from __future__ import annotations

import csv
import datetime
import inspect
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import FrameType

from ..core import conditions
from ..core.conditions import as_of
from ..core.refusals import refuse
from ..core.run_values import as_day
from ..core.shared import counted, python_literal, singular_or_plural
from ..lineage.graph import caller_folder, calling_file
from ..project_files import REGISTRY, SCHEDULED_RUN
from ..project_log import LOG
from ..unchecked import TIME_SHOWN

# A Scheduled run's Run log, beside its notebook, as run_log() writes it (Toolbox 8.13): a line
# per Run day, its columns when the run started, the Run day, ok or failed, and the error's
# type and first line, blank on a day that ran. collate_run_logs writes every one into
# COLLATED_RUN_LOG, each line naming its Scheduled run first.
RUN_LOG = "run_log.csv"
RUN_LOG_COLUMNS = ["run_started", "run_day", "result", "error_type", "error"]
COLLATED_RUN_LOG = "admin/run_log.csv"


def scheduled_run_notebook(frame: FrameType, call: str, why: str,
                           project_root: Path | None = None) -> tuple[Path, Path]:
    """The notebook of the Scheduled run `call` runs in, and its Project's folder: the
    calling notebook's folder, or else the folder you're working in, where a scheduler runs a
    notebook. Refused when neither is a Scheduled run's folder holding its notebook, `why`
    saying why the call needs one."""
    for folder in dict.fromkeys([caller_folder(calling_file(frame)).resolve(),
                                 Path.cwd().resolve()]):
        root = folder.parent.parent
        if project_root is not None and root != project_root:
            continue
        if not (root / LOG).is_file() and not (root / REGISTRY).is_file():
            continue
        is_a_run_folder = folder.parent == root / SCHEDULED_RUN.folder
        notebook = folder / f"{folder.name}.ipynb"
        if is_a_run_folder and notebook.is_file():
            return notebook, root
    refuse(
        what=f"{call} was run outside a Scheduled run: neither your notebook's folder nor the "
        "folder you're working in is a Scheduled run's folder of a Project, such as "
        "scheduled_runs/weekly/.",
        why=why,
        fix="Make one with project.new_scheduled_run(\"weekly\"), and run its cells from its "
        "folder, as Jupyter does, or as a scheduler does from the notebook's folder, such as "
        "papermill with --cwd scheduled_runs/weekly.",
        error=FileNotFoundError,
    )


def collate_run_logs(root: Path) -> None:
    """Write each run's lines in Run day order and print the days that failed."""
    rows = []
    runs = set()
    for log in sorted((root / SCHEDULED_RUN.folder).glob(f"*/{RUN_LOG}")):
        run = log.parent.name
        runs.add(run)
        with open(log, encoding="utf-8", newline="") as text:
            for row in csv.DictReader(text):
                row["scheduled_run"] = run
                rows.append(row)
    rows.sort(key=lambda row: (row["run_day"], row["scheduled_run"], row["run_started"]))
    with open(root / COLLATED_RUN_LOG, "w", encoding="utf-8", newline="") as collated:
        writer = csv.DictWriter(collated, fieldnames=["scheduled_run", *RUN_LOG_COLUMNS])
        writer.writeheader()
        writer.writerows(rows)
    failed = [row for row in rows if row["result"] == "failed"]
    wrote = (f"Wrote {COLLATED_RUN_LOG}: {counted(len(rows), 'line')}, from "
             f"{counted(len(runs), 'Scheduled run')}; {len(failed)} failed")
    if not failed:
        print(f"{wrote}.")
        return
    print(f"{wrote}:")
    for row in failed:
        print(f"  {failed_run_day(row)} (the run started {row['run_started']})")


def failed_run_day(row: dict[str, str], about: str = "") -> str:
    """The line a failed Run day prints, from its line of a Run log, as log.day prints it
    and collate_run_logs lists it: "Scheduled run daily, Run day 2026-09-24, failed:
    RuntimeError: The warehouse lost a node." An error with no text gives its type alone.
    `about` is what ran the day when no Scheduled run did, such as "Column change of status".
    """
    if not about:
        about = f"Scheduled run {row['scheduled_run']}"
    line = f"{about}, Run day {row['run_day']}, failed: {row['error_type']}"
    if row["error"]:
        line += f": {row['error']}"
    return line


# The Run days whose `with log.day(day):` block is running: inside one, a failed run prints
# no START_FROM, as log.done()'s days = [...] is the one way to run the day again.
RUN_DAYS_OPEN: list[datetime.date] = []


class RunLog:
    """A Scheduled run's Run log, as run_log() gives it: log.day(day) runs one Run day, and
    log.done() prints the days that failed. A column change keeps one too, with `about`
    naming the change in a failed day's line."""

    def __init__(self, path: Path, run_started: str, *, show_fixes: bool = False,
                 about: str = "") -> None:
        self.path = path
        self.run_started = run_started
        self.show_fixes = show_fixes
        self.about = about
        self.failed_days: list[datetime.date] = []
        self.days_started = 0

    def __repr__(self) -> str:
        return f"<Run log {self.path.name}: {counted(self.days_started, 'Run day')} so far>"

    @contextmanager
    def day(self, day: datetime.date | int | str) -> Iterator[None]:
        """Used as `with log.day(day):`, its block runs as if today were that day: today(),
        today_in() and each Run value built on them give that day, as inside as_of(day).

        An error in the block is printed, the rest of the block skipped, and the loop goes on
        to the next day: the notebook itself doesn't fail, so read log.done()'s printout or
        the Run log for the days that did. Either way the day is a line of the Run log: ok, or
        failed with the error's type and its first line that isn't blank. The day may be a date,
        digits or text, as as_day reads it.
        """
        run_day = as_day(day)
        print(f"Run day {run_day.isoformat()}:")
        self.days_started += 1
        RUN_DAYS_OPEN.append(run_day)
        try:
            with as_of(run_day):
                yield
        except Exception as error:  # a failed day is logged, and the loop goes on
            self.failed_days.append(run_day)
            row = self._write_line(run_day, "failed", type(error).__name__,
                                   _first_line_of(error))
            # In 9 show the entire refusal in the Loop, keeping one line in the CSV.
            if self.show_fixes and row["error"].startswith("What happened:"):
                row["error"] = str(error).strip()
            print(failed_run_day(row, self.about))
            return
        finally:
            RUN_DAYS_OPEN.pop()
        print(f"Run day {run_day.isoformat()} ran.")
        self._write_line(run_day, "ok", "", "")

    def done(self) -> None:
        """Print the days that failed as a days = [...] line, to paste into the Days cell in
        place of its days line and run again, or say that none failed."""
        if not self.failed_days:
            print(f"No Run day failed: {counted(self.days_started, 'Run day')} ran.")
            return
        failed = len(self.failed_days)
        print(f"{counted(failed, 'Run day')} of {self.days_started} failed, as {RUN_LOG} "
              f"records. To run {singular_or_plural(failed, 'it', 'them')} again, paste "
              "this line into the Days cell in place of its days = line:")
        days = ", ".join(python_literal(day.isoformat()) for day in self.failed_days)
        print(f"days = [{days}]")

    def _write_line(self, run_day: datetime.date, result: str, error_type: str,
                    error: str) -> dict[str, str]:
        """Append one Run day's line to the Run log, its header first in a new file, and give
        the line back with its Scheduled run's name, as collate_run_logs reads it."""
        row = {"run_started": self.run_started, "run_day": run_day.isoformat(),
               "result": result, "error_type": error_type, "error": error}
        is_new = not self.path.is_file() or self.path.stat().st_size == 0
        with open(self.path, "a", encoding="utf-8", newline="") as log:
            writer = csv.DictWriter(log, fieldnames=RUN_LOG_COLUMNS)
            if is_new:
                writer.writeheader()
            writer.writerow(row)
        return {**row, "scheduled_run": self.path.parent.name}


def _first_line_of(error: Exception) -> str:
    """An error's first line with text, as the Run log keeps it, its spaces run together: a
    Toolbox refusal starts on a new line, so this is its "What happened:" line. "" when the
    error has no text."""
    for line in str(error).splitlines():
        if line.strip():
            return " ".join(line.split())
    return ""


def run_log() -> RunLog:
    """Record whether each Run day succeeded or failed in run_log.csv.

    Inside `with log.day(day):`, today() gives that Run day. If the block fails, the
    Loop prints the error, records the failure and continues with the next day. The
    scheduler can report success even then, so check log.done().

    >>> import os
    >>> from sqlglot_composer import project  # This example uses Toolbox 8.13.
    >>> project.start()
    Started a Project in the folder you're working in: admin/, references/, building_blocks/,
    tables/, scheduled_runs/ and warehouse.py.
    Next: at the top of each notebook, fill in connect(...) with your connection.
    >>> project.new_scheduled_run("daily")
    Made scheduled_runs/daily/: daily.ipynb, from admin/templates/scheduled_run.py.
    Fill in its <...>: its parameters, its connection and the Statements it runs.
    >>> os.chdir("scheduled_runs/daily")  # where the notebook runs
    >>> from sqlglot_composer import days_between, run_log, today
    >>> log = run_log()
    >>> for day in days_between("2026-09-23", "2026-09-24"):
    ...     with log.day(day):  # the Loop cell builds and sends here; this stands in for it
    ...         print("today() is", today())
    ...         if day.isoformat() == "2026-09-24":
    ...             raise RuntimeError("The warehouse lost a node.")
    Run day 2026-09-23:
    today() is 2026-09-23
    Run day 2026-09-23 ran.
    Run day 2026-09-24:
    today() is 2026-09-24
    Scheduled run daily, Run day 2026-09-24, failed: RuntimeError: The warehouse lost a node.
    >>> log.done()
    1 Run day of 2 failed, as run_log.csv records. To run it again, paste this line into the
    Days cell in place of its days = line:
    days = ["2026-09-24"]

    In 9, the Scheduled run's Setup cell creates the Project object for you. The Loop
    shows the whole Toolbox refusal, including the fix. In both versions, run_log.csv
    beside the notebook keeps one line per attempt with the run's start time in UTC,
    the Run day, ok or failed, and the error's type and first nonblank line.
    Before retrying a whole day, check which writes succeeded. An append can add the
    same rows again. admin/run_logs.ipynb collects every attempt across Scheduled runs.

    Refused outside a Scheduled run's notebook, or its folder, as project.build_run is.
    """
    notebook, root = scheduled_run_notebook(
        inspect.currentframe().f_back, "run_log()",
        "The Run log is written beside the Scheduled run's own notebook, as run_log.csv, so "
        "it runs in that notebook.")
    return RunLog(notebook.parent / RUN_LOG, conditions.utc_now().strftime(TIME_SHOWN),
                  show_fixes=(root / LOG).is_file())
