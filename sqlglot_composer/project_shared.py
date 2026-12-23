"""What the Project, its tables, its runs and its lineage share: a Project action's report, an
error on one line, the Admin log's entry, a list of names done in turn, and a table's name.

It isn't for you to call. It imports no file that works on a Project, so each of them can
import it.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from types import FrameType

from . import unchecked
from .core.refusals import refuse
from .core.shared import in_words, python_literal, split_table_name
from .core.tables import TABLE_NAME
from .project_files import project_log, table_stem
from .unchecked import inline_code, script_line, write_entry


class ProjectReport:
    """What a Project action did, or what check() found: a line each, printed as it reads."""

    def __init__(self, lines: list[str]) -> None:
        self.lines = lines

    def __repr__(self) -> str:
        return "\n".join(self.lines)


def one_line_message(error: Exception) -> str:
    """An error's message on one line: for one of the Toolbox's four-part messages, only what
    happened, so it reads inside another."""
    text = str(error)
    happened = re.search(r"What happened:\s*(.+)", text)
    return happened.group(1).strip() if happened else " ".join(text.split())


def this_toolbox_version() -> str:
    """This Toolbox's version, as its version.txt says."""
    from . import TOOLBOX_VERSION  # __init__.py sets it before importing this module

    return TOOLBOX_VERSION


def is_a_table_name(given: object) -> bool:
    """Whether `given` is a table's name written as database.table, such as ops.job_runs."""
    return isinstance(given, str) and bool(TABLE_NAME.fullmatch(given)) and "." in given


def table_name_from_file(path: Path) -> str:
    """The table named by a file in tables/, as tables/ops/jobs.py names ops.jobs."""
    return f"{path.parent.name}.{path.stem}"


# A placeholder a Template leaves to fill in, such as <LOCATION>.
PLACEHOLDER = re.compile(r"<[A-Z][A-Z0-9_]*>")
# The first words of the line a Project action adds when its recording of the Lineage state
# failed, which no other line it prints starts with.
NOT_RECORDED = "Lineage state not recorded"


def record_after_a_change(root: Path, recorded_by: str, by_upgrade: bool = False) -> list[str]:
    """Record the Lineage state of the Project at `root`, as `recorded_by`, at the end of
    what changed a table or Table reference: the lines the recording gives; `by_upgrade` marks
    each change an Upgrade's recording finds the Toolbox's. A recording that fails, such as
    one whose admin/lineage/lineage_state.csv is open in Excel, never fails what called it: it
    gives one line saying so, and which call records."""
    # effective_logic reads this file's Table references, so both are imported here, when the
    # state is recorded, as export_project_lineage imports project_lineage.
    from .lineage import effective_logic, lineage_state

    try:
        return lineage_state.record(root, effective_logic.project_logic(root), recorded_by,
                                    by_upgrade=by_upgrade)
    # Whatever stops the recording, what called it is done, and stays done.
    except Exception as error:  # noqa: BLE001
        return [f"{NOT_RECORDED}: {type(error).__name__}: {one_line_message(error)}. Record "
                "it with project.record_lineage_state(), in admin/lineage.ipynb."]


def unrecorded_lines(root: Path, recorded_by: str) -> list[str]:
    """The line a Project action adds when the recording of the Lineage state at its end, as
    `recorded_by`, failed, in a list; none when it worked, since a recording that works adds
    nothing to what an action prints."""
    return [line for line in record_after_a_change(root, recorded_by)
            if line.startswith(NOT_RECORDED)]


def log_call(project: Path, call: str, tables: list[str], files: list[str], frame: FrameType,
             skipped: tuple[str, ...] | list[str] = (), result: str = "worked") -> None:
    """Add a Project action's entry to the Project's Admin log: when, the call, the tables it
    names, what it did to which files, what it skipped and why, the script and its commit, and
    whether it worked. An action refused before it changes anything isn't logged;
    add_references logs what it wrote and skipped, then refuses."""
    from .lineage.graph import calling_file  # lineage imports what imports this

    when = unchecked.now().strftime(unchecked.TIME_SHOWN)
    lines = ["", f"## {when}, Project action", "", f"- Call: {inline_code(call)}"]
    if tables:
        lines.append(f"- Tables named: {', '.join(tables)}")
    lines.append(f"- Files: {'; '.join(files) or 'none changed'}")
    if skipped:
        lines.append(f"- Skipped: {'; '.join(skipped)}")
    lines += [script_line(calling_file(frame)), f"- Result: {result}", ""]
    write_entry(project_log(project), lines)


def names_in_list(names: object, call: str) -> list[str]:
    """The names in a list or tuple a Project action was given, each text; refused when one
    isn't, or when the list is empty."""
    if not names:
        refuse(
            what=f"{call} was given an empty list, where a name or a list of names goes.",
            why="It does its job for each name, in turn: one name as text, or several in a "
            "list.",
            fix=f"Give {call} one name, as text in quotes, or a list of names in square "
            "brackets, each in quotes.",
            given=names, call=call,
        )
    for name in names:
        if not isinstance(name, str):
            refuse(
                what=f"{call} was given a list holding {name!r}, where each item is a name.",
                why="It does its job for each name, in turn, and a name is text.",
                fix="Write each name in the list as text, in quotes.",
                given=name, call=call,
            )
    return list(names)


def run_for_each_name(names: object, call: str, action: Callable[..., ProjectReport],
                      *fixed: object, more: str = "") -> ProjectReport:
    """Run `action` for one name, or for each of a list of them in turn, with the `fixed`
    arguments after it, and give one report: each line once, in the order first given. A name
    refused stops the rest: the refusal gains a note naming the names done before it, which
    stay done, and the call that runs the rest, `more` (the call's other arguments) included.
    Anything but a list or tuple goes to `action` as it is, which refuses what isn't a name in
    its own words."""
    if not isinstance(names, (list, tuple)):
        return action(names, *fixed)
    listed = names_in_list(names, call)
    lines: list[str] = []
    for number, name in enumerate(listed):
        try:
            report = action(name, *fixed)
        except Exception as error:
            error.add_note(_stopped_batch_note(call, listed[:number], listed[number:], more))
            raise
        lines += report.lines
    return ProjectReport(list(dict.fromkeys(lines)))


def _stopped_batch_note(call: str, done: list[str], rest: list[str], more: str) -> str:
    """What a refusal in the middle of a batch adds: what was done before it, and the call that
    runs the rest once its fix is made."""
    if done:
        kept = f"Done before it, and kept: {in_words(done)}."
    else:
        kept = "Nothing was done before it."
    remaining = ", ".join(python_literal(name) for name in rest)
    return (f"{call} stopped at {python_literal(rest[0])}. {kept} Run the rest: "
            f"{call}([{remaining}]{more})")


def project_action_call(function: str, name: object, more: str = "") -> str:
    """A Project action's call, as its notebook writes it, such as
    project.remove_table("mart.daily_job_runs")."""
    return f"project.{function}({python_literal(name)}{more})"


def table_name_parts(name: object, call: str) -> tuple[str, str, str]:
    """The database, the table, and the two as one name for files, such as mart__daily_runs."""
    if not is_a_table_name(name):
        refuse(
            what=f"{call}: {name!r} isn't a table's name with its database.",
            why="Its files and folders are named for the database and the table, such as "
            "mart__daily_job_runs.",
            fix='Write it like "mart.daily_job_runs".',
            error=ValueError,
        )
    database, table = split_table_name(name)
    return database, table, table_stem(name)


def filled_template(text: str, fills: dict[str, str]) -> str:
    """A Template's text with each placeholder `fills` names replaced."""
    for placeholder, value in fills.items():
        text = text.replace(placeholder, value)
    return text
