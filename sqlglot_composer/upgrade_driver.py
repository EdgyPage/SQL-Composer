"""project.upgrade(): each step from the Project's version to the Toolbox's run in turn, the
tables checked at the end of the Upgrade to 9, and what says a Project is behind the Toolbox
copied in. The steps are in upgrades.py.
"""

from __future__ import annotations

import contextlib
import sys
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from . import unchecked, upgrade_tables, upgrades
from .core.refusals import (
    callers_frame, refuse, warn_newer_toolbox_needed, warn_upgrade_needed,
)
from .sql_builder.core.shared import in_words, split_table_name
from .core.tables import Table
from .notebooks import write_notebook
from .project_databases import DATABASES, DATABASES_TEXT
from .project_files import LOGIC_OF, table_notebook, working_folder
from .project_log import ROWS_FROM_BEFORE, logged_rows, project_on_either_layout
from .project_shared import ProjectReport, log_call, one_line_message, this_toolbox_version
from .running import warehouse_closed_for_upgrade
from .table_logic import run_logic
from .upgrade_files import SENT_HEADER
from .upgrade_notebooks import (
    ADMIN_NOTEBOOKS, WORKFLOW_PATH_LINES, admin_notebook_cells, notebook_cells, notebook_path,
)
from .upgrade_templates import TEMPLATES
from .upgrade_workflows import WORKFLOWS

# The folders and the file start() makes, which a Project has and a folder about to be one
# can't.
FOLDERS = ("admin", "references", "building_blocks", "tables", "scheduled_runs")

# The notebook an 8.x Project upgrades itself from; 9's layout has none.
UPGRADE_NOTEBOOK = Path("admin") / "workflows" / "upgrade" / "upgrade.ipynb"


def add_files_start_lacks(root: Path) -> list[str]:
    """Add each folder, Template and admin notebook start() makes that the Project at `root`
    lacks, writing over nothing: the paths added, such as references/ and
    admin/new_block.ipynb."""
    added = []
    for name in FOLDERS[1:]:
        if not (root / name).exists():
            (root / name).mkdir()
            added.append(f"{name}/")
    return added + add_admin_files(root)


def add_admin_files(root: Path) -> list[str]:
    """Write each Template into admin/templates/, then each admin notebook into admin/,
    where it isn't there already, writing over nothing: the files written, such as
    admin/new_block.ipynb."""
    templates = root / "admin" / "templates"
    templates.mkdir(exist_ok=True)
    added = []
    for name, text in TEMPLATES.items():
        path = templates / f"{name}.py"
        if not path.exists():
            path.write_text(text, encoding="utf-8")
            added.append(f"admin/templates/{name}.py")
    for name in ADMIN_NOTEBOOKS:
        path = root / "admin" / f"{name}.ipynb"
        if not path.exists():
            write_notebook(path, admin_notebook_cells(name))
            added.append(f"admin/{name}.ipynb")
    for workflow in WORKFLOWS:
        path = notebook_path(root, workflow)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            write_notebook(path, notebook_cells(workflow, WORKFLOW_PATH_LINES))
            added.append(path.relative_to(root).as_posix())
    for path, text in ((DATABASES, DATABASES_TEXT), (unchecked.SENT, SENT_HEADER)):
        if not (root / path).exists():
            (root / path).write_text(text, encoding="utf-8")
            added.append(path.as_posix())
    return added


def upgrade_in(root: Path, toolbox: str) -> ProjectReport:
    """Run the Project's steps. Through 8.13 each step stands on its own. In 9 the
    whole Upgrade is one Project action, including any steps through 8.13."""
    call = "project.upgrade()"
    put_back = upgrades.put_back_unfinished(root)
    start_from = _version_of_or_refuse(root, call, toolbox)
    versions = upgrades.steps_between(start_from, toolbox)
    if not versions:
        moved = _move_builder_page_out(root, toolbox)
        done = f"{moved} Nothing else to" if moved else "nothing to"
        return ProjectReport([f"The Project is at {toolbox} already, as this Toolbox is: "
                              f"{done} upgrade."])
    when = unchecked.now()
    lines = [] if put_back is None else [put_back]
    lines.append(f"Upgraded the Project from {start_from} to {toolbox}.")
    reports: list[str] = []
    to_9 = "9.0" in versions
    rollback = contextlib.nullcontext()
    if to_9:
        rollback = upgrades.put_back_unless_finished(root)
    with rollback:
        for upgraded_from, version in zip([start_from, *versions], versions):
            archive = root / "admin" / "removed" / (
                f"{when.strftime(unchecked.TIME_IN_A_NAME)}-upgrade_{version}")
            step = upgrades.Upgrade(root, version, archive, add_files_start_lacks,
                                    target=toolbox)
            if version == "9.0":
                broken_before = _tables_broken_before_9(root)
                step.broken_before = broken_before
            upgrades.STEPS[version](step)
            if version == "9.0":
                broken_lines = _broken_table_lines_or_refuse(step, broken_before)
                step.changed += broken_lines
                lines += broken_lines
                _record_upgrade_to_9(step, start_from)
                step.decisions_waiting = _decisions_waiting_count(root)
                step.tables_to_settle, step.settle_count = _older_conversion_lines(root)
            step.finish(upgraded_from, when.strftime(unchecked.TIME_SHOWN))
            if not to_9:
                marked = [f"marked {mark}" for mark in step.marks]
                wrote_version = f"wrote {upgrades.PROJECT_VERSION.as_posix()}: {version}"
                log_call(root, call, [],
                         [*step.changed, *marked, f"wrote {step.checklist_path}",
                          wrote_version], callers_frame())
            lines.append(step.report_line())
            reports.append(step.checklist_path)
    lines.append(_checklists_line(reports))
    return ProjectReport(lines)


def _move_builder_page_out(root: Path, toolbox: str) -> str:
    """Move the page an earlier Toolbox 9 drew queries in, the files beside it, and the
    drawings of tables only it read, into admin/removed/, in a Project already at this
    version, and say so; "" where there is none."""
    from . import project  # project imports this module

    if upgrades.is_older(toolbox, than="9.0"):
        return ""  # a Project of 8.x has no such page
    page_files = project.builder_page_files(root)
    if not page_files:
        return ""
    archive = root / "admin" / "removed" / (
        f"{unchecked.now().strftime(unchecked.TIME_IN_A_NAME)}-builder")
    step = upgrades.Upgrade(root, toolbox, archive, add_files_start_lacks, target=toolbox)
    for relative in page_files:
        step.retire(relative)
    beside = root / "admin" / "builder_files"
    for folder in [*sorted(beside.rglob("*"), reverse=True), beside]:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    moved_to = archive.relative_to(root).as_posix()
    project.log_action(root, "upgrade", "", f"moved {in_words(page_files)} to {moved_to}/")
    drawings = [relative for relative in page_files if relative.startswith("tables/")]
    said = []
    if len(drawings) < len(page_files):
        named = "admin/builder.html"
        if named not in page_files:
            named = "admin/builder_files/"
        said.append(f"moved {named} and any files beside it to {moved_to}/, as you now draw a "
                    "query in a notebook: run SQLBuilder() in a cell.")
    if drawings:
        said.append(f"moved {in_words(drawings)} to {moved_to}/, as nothing reads a "
                    ".drawing.json now: a table's lineage() shows its steps drawn.")
    return " Also ".join(said)


def _decisions_waiting_count(root: Path) -> int:
    """How many Decision lines of the upgraded Project's tables wait on you, as
    project.check() lists them."""
    from . import project

    waiting = 0
    for path in project.Project(root)._table_files():
        waiting += len(project.open_decision_lines(path, path.name))
    return waiting


def _older_conversion_lines(root: Path) -> tuple[list[str], int]:
    """What older_conversion_lines says of the upgraded Project's tables, with nothing sent."""
    from .lineage.project_lineage import table_files

    with warehouse_closed_for_upgrade():
        return older_conversion_lines(root, table_files(root).tables)


def older_conversion_lines(root: Path, tables: list[Table],
                           query: Callable[[str], pd.DataFrame] | None = None
                           ) -> tuple[list[str], int]:
    """What to say of these tables that a Toolbox before 9 converted into something else than
    their scripts, or that can't be checked against them, until you settle each, and how many
    they are. Given `query`, it asks for what no script says, the order of a table's columns.
    Only a Project this Upgrade carried to 9 holds what they were converted from, or a log
    that says one was made again."""
    if (not any((root / "admin" / "removed").glob("*-upgrade_9.0"))
            and not any(ROWS_FROM_BEFORE in row["what"] for row in logged_rows(root))):
        return [], 0
    # onboarding/ imports the Project, which imports this file.
    from .onboarding.older_conversions import lines_to_settle

    return lines_to_settle(root, tables, query)


def _error_line(error: Exception) -> str:
    """An error on one line, after its type, such as "FileNotFoundError: ..."."""
    return f"{type(error).__name__}: {one_line_message(error)}"


def _tables_broken_before_9(root: Path) -> set[str]:
    """Each table whose Table reference or logic already stops when Python runs it, so the
    Upgrade can tell those from a table it would break itself."""
    broken = set()
    names = upgrade_tables.reference_names(root)
    with warehouse_closed_for_upgrade():
        for stem, name in names.items():
            table = split_table_name(name)[1]
            notebook = root / table_notebook(stem)
            try:
                run_logic(root, f"from references.{stem} import {table}", "upgrade")
                if notebook.is_file():
                    logic = upgrade_tables.notebook_logic(notebook)
                    run_logic(root, logic, f"{LOGIC_OF}{name}")
            # Whatever stops the table, it stopped before this Upgrade.
            except Exception:  # noqa: BLE001
                broken.add(name)
    return broken


def _file_that_stopped(root: Path, error: Exception, file: str) -> str:
    """The Project's own file the error comes from, the last it passed through after `file`,
    the one being imported."""
    traceback = error.__traceback__
    while traceback is not None:
        path = Path(traceback.tb_frame.f_code.co_filename)
        if path.is_relative_to(root) and not path.is_relative_to(root / "sqlglot_composer"):
            file = path.relative_to(root).as_posix()
        traceback = traceback.tb_next
    if isinstance(error, SyntaxError) and error.filename:
        path = Path(error.filename)
        if path.is_relative_to(root):
            file = path.relative_to(root).as_posix()
    return file


def _stopped_in(error: Exception, function: Callable[..., object]) -> bool:
    """Whether an error was raised in a function, or in what it called."""
    traceback = error.__traceback__
    while traceback is not None:
        if traceback.tb_frame.f_code is function.__code__:
            return True
        traceback = traceback.tb_next
    return False


def _broken_table_lines_or_refuse(step: upgrades.Upgrade,
                                  broken_before: set[str]) -> list[str]:
    """A line for each table that was broken before the Upgrade, once each table it made a file
    for is imported. Refuse if one that worked before is missing or stops now, even one that
    stops because it reads a table that was broken: only that table's reference was read. One
    that uses the warehouse as it is imported may well work, so it gets a line too."""
    from . import project
    from .lineage.project_lineage import table_files

    root = step.root
    with warehouse_closed_for_upgrade():
        # The stand-in that refuses each call to the warehouse during the Upgrade.
        closed_query = sys.modules["warehouse"].query
        found = table_files(root)
    imported = {table._name for table in found.tables}
    made_from = {project.table_file_path(name): in_words(files)
                 for name, files in step.planned_tables.items()}
    lines = []
    stopped = []
    for name in step.planned_tables:
        if name in imported:
            continue
        file = project.table_file_path(name)
        error = found.not_imported.get(name)
        if error is None:
            stopped.append(f"{file}: no table named {name}")
            continue
        from_file = _file_that_stopped(root, error, file)
        problem = f"{from_file}: {_error_line(error)}"
        if _stopped_in(error, closed_query):
            lines.append(f"{name} wasn't checked, since importing it uses the warehouse, "
                         "which an Upgrade keeps closed. It may well work: import it once "
                         f"in admin/workbench.ipynb to see. {problem}")
        elif name in broken_before:
            lines.append(f"{name} didn't work before the Upgrade either, so it is "
                         f"yours to fix. {problem}")
        else:
            table_file = from_file if from_file in made_from else file
            whose = "" if from_file == file else f"{name} can't be imported: "
            stopped.append(f"{whose}{problem} (the Upgrade made {table_file} from "
                           f"{made_from[table_file]})")
    if stopped:
        refuse(what="project.upgrade() stopped, since a table that worked before can't be "
               f"imported in Toolbox 9. {'; '.join(dict.fromkeys(stopped))}.",
               why="The Upgrade imports each table before it finishes, so no table is lost. "
               "The Project is as it was before this call.",
               fix="Change the code the error names. A file in tables/ named above is gone "
               "again, so make the change in the files it was made from; change a Building "
               "block in its own file. Then run project.upgrade() again.",
               error=ValueError)
    return lines


def _record_upgrade_to_9(step: upgrades.Upgrade, start_from: str) -> None:
    """Record once from the new table files. Never build the old notebooks."""
    from . import lineage, project  # project imports this module

    call = upgrades.RECORDED_BY.format(version=step.version)
    with warehouse_closed_for_upgrade():
        recorded = lineage.record_lineage_state(step.root, call, by_upgrade=True)
    step.changed += recorded
    project.log_action(step.root, "upgrade", "", f"from {start_from} to {step.version}")


def _checklists_line(reports: list[str]) -> str:
    """project.upgrade()'s last line: each step's admin/upgrade_<version>.md, in order."""
    if len(reports) == 1:
        return f"Read the step's checklist: {reports[0]}."
    return f"Read each step's checklist, in order: {in_words(reports)}."


def _version_of_or_refuse(root: Path, call: str, toolbox: str) -> str:
    """The recorded version, if this Toolbox can carry the Project on from there."""
    have = upgrades.project_version(root)
    if have is None:
        refuse(
            what=f"{call}: {upgrades.PROJECT_VERSION.as_posix()} gives no Toolbox version.",
            why=f"An Upgrade needs a recorded version from {upgrades.FIRST_UPGRADABLE} on "
            "to know which steps to run.",
            fix="Restore the version file from a backup of this Project. If it records a "
            "version before 8.10, use Toolbox 8.10 to bring the Project to 8.10 first.",
            error=ValueError,
        )
    if not upgrades.is_upgradable(have):
        fix = "Restore the version file from a backup of this Project."
        if is_before_the_first_upgradable(have):
            fix = _advice_before_8_10(toolbox)
        refuse(
            what=f"{call}: {upgrades.PROJECT_VERSION.as_posix()} says {have!r}, which isn't a "
            f"version an Upgrade starts from.",
            why=f"An Upgrade carries a Project from {upgrades.FIRST_UPGRADABLE} on, and reads "
            "where to start from that file.",
            fix=fix,
            error=ValueError,
        )
    if upgrades.is_older(toolbox, than=have):
        refuse(
            what=f"{call}: the Project was last written by Toolbox {have}, and this Toolbox is "
            f"{toolbox}.",
            why="An Upgrade only carries a Project forward; an older Toolbox may not read "
            "files a newer one wrote.",
            fix=f"Copy in the {have} download of sqlglot_composer, or a newer one, and restart "
            "the kernel.",
            error=ValueError,
        )
    if have != upgrades.FIRST_UPGRADABLE and have not in upgrades.STEPS:
        refuse(
            what=f"{call}: the Project records an unsupported Toolbox version, {have!r}.",
            why="Each Upgrade starts from a version the Toolbox knows how to read.",
            fix="Check which Toolbox last wrote this Project and restore "
            f"{upgrades.PROJECT_VERSION.as_posix()} from a backup of the Project.",
            error=ValueError,
        )
    return have


def is_before_the_first_upgradable(have: str | None) -> bool:
    """Whether a recorded version is one from before 8.10, which no Upgrade starts from."""
    return (have is not None and upgrades.is_version(have)
            and upgrades.is_older(have, than=upgrades.FIRST_UPGRADABLE))


def _advice_before_8_10(toolbox: str) -> str:
    """How a Project from before 8.10 gets to this Toolbox."""
    first = upgrades.FIRST_UPGRADABLE
    return (f"First copy in Toolbox {first}, its sqlglot_composer folder into the Project in "
            "place of the old one, restart the kernel, and run "
            "'from sqlglot_composer import project' and project.upgrade(). Then copy in "
            f"Toolbox {toolbox} the same way, restart the kernel again, and run "
            "'from sqlglot_composer import Project', 'project = Project(\".\")' and "
            "project.upgrade().")


def before_8_10_line(root: Path) -> str | None:
    """What check() says of a Project last written before 8.10, or None for any other."""
    have = upgrades.project_version(root)
    if not is_before_the_first_upgradable(have):
        return None
    return (f"The Project was last written by Toolbox {have}, and an Upgrade starts from "
            f"{upgrades.FIRST_UPGRADABLE} on. {_advice_before_8_10(this_toolbox_version())}")


def put_back_unfinished_upgrade(root: Path) -> list[str]:
    """Put back a Project whose Upgrade was killed partway, and what check() says of it."""
    put_back = upgrades.put_back_unfinished(root)
    if put_back is None:
        return []
    return [f"{put_back} Run project.upgrade() again."]


def _versions_apart(root: Path) -> tuple[str, str] | None:
    """The version that last wrote the Project and this Toolbox's, when they differ, or None
    when they don't, or the Project's version can't be told."""
    have, toolbox = upgrades.project_version(root), this_toolbox_version()
    if have is None or not upgrades.is_version(have):
        return None
    if upgrades.version_numbers(have) == upgrades.version_numbers(toolbox):
        return None
    return have, toolbox


def _how_to_copy_in(have: str) -> str:
    """How a Project Toolbox `have` last wrote gets that Toolbox back, or a newer one."""
    return (f"In place of this sqlglot_composer folder, copy in the one from the Toolbox "
            f"{have} download, or from a newer one, and restart the kernel.")


def _how_to_upgrade(root: Path, have: str, toolbox: str) -> str:
    """The call that brings the Project at `root` from version `have` to the Toolbox's, and
    the notebook to run it in."""
    if is_before_the_first_upgradable(have):
        return _advice_before_8_10(toolbox)
    if (root / UPGRADE_NOTEBOOK).is_file():
        return (f"Run step 1's cell of {UPGRADE_NOTEBOOK.as_posix()}, project.upgrade(), "
                f"then work through the checklist it writes, admin/upgrade_{toolbox}.md.")
    return ("Restart the kernel of admin/workbench.ipynb, run its first code cell, then run "
            "project.upgrade() once and work through the checklist it writes, "
            f"admin/upgrade_{toolbox}.md.")


def other_version_line(root: Path) -> str | None:
    """What check() says of a Project another version of the Toolbox last wrote: after an
    older one, the call that upgrades it; after a newer one, which folder to copy in. None
    when the versions match, or the Project's can't be told."""
    apart = _versions_apart(root)
    if apart is None:
        return None
    have, toolbox = apart
    if upgrades.is_older(toolbox, than=have):
        return (f"The Project was last written by Toolbox {have}, newer than this Toolbox, "
                f"{toolbox}. {_how_to_copy_in(have)}")
    if is_before_the_first_upgradable(have):
        return before_8_10_line(root)
    return (f"The Project was last written by Toolbox {have}, and this Toolbox is {toolbox}. "
            f"{_how_to_upgrade(root, have, toolbox)}")


def warn_if_another_version_wrote_it() -> None:
    """Warn, when the Toolbox is imported inside a Project, that the Project needs an Upgrade,
    or, after a newer Toolbox last wrote it, that newer Toolbox.

    It only warns: a Statement run in a notebook harms nothing. The import calls it, and
    project.check() says the same.
    """
    root = project_on_either_layout(working_folder())
    if root is None:
        return
    apart = _versions_apart(root)
    if apart is None:
        return
    have, toolbox = apart
    if upgrades.is_older(toolbox, than=have):
        warn_newer_toolbox_needed(have, toolbox, _how_to_copy_in(have))
        return
    warn_upgrade_needed(have, toolbox, _how_to_upgrade(root, have, toolbox))
