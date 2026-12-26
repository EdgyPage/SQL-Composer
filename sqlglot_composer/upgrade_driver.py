"""project.upgrade(): each step from the Project's version to the Toolbox's run in turn, the
tables checked at the end of the Upgrade to 9, and what says a Project is behind the Toolbox
copied in. The steps are in upgrades.py.
"""

from __future__ import annotations

import datetime
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple, NoReturn

import pandas as pd

from . import unchecked, upgrade_proof, upgrade_tables, upgrades
from .core.conditions import today
from .core.refusals import (
    callers_frame, refuse, warn_newer_toolbox_needed, warn_upgrade_needed,
)
from .sql_builder.core.shared import counted, in_words, shortened, singular_or_plural
from .core.tables import Table
from .notebooks import write_notebook
from .project_databases import DATABASES, DATABASES_TEXT
from .project_files import REGISTRY, file_text, working_folder
from .project_log import (
    ROWS_FROM_BEFORE, check_is_a_projects_folder, logged_rows, project_on_either_layout,
)
from .project_shared import ProjectReport, log_call, this_toolbox_version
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
    lines = [] if put_back is None else [put_back]
    lines.append(f"Upgraded the Project from {start_from} to {toolbox}.")
    if "9.0" not in versions:
        return _run_the_steps(root, call, start_from, versions, lines)
    day = today()
    moving: set[tuple[str, str]] = set()
    while True:
        before: dict[str, upgrade_proof.TableGiven] = {}
        try:
            with upgrades.put_back_unless_finished(root):
                before = upgrade_proof.given_before(root, day)
                check = _TableCheck(before, day, moving)
                return _run_the_steps(root, call, start_from, versions, list(lines), check)
        except upgrade_proof.TablesChanged as changed:
            # The files are the old ones again. What they give otherwise by themselves, such as
            # the time now, is no fault of the Upgrade's: leave it out, and start again.
            again = upgrade_proof.given_before(root, day)
            moved = upgrade_proof.moving_parts(changed.changes, before, again)
            if {(change.table, change.part) for change in changed.changes} - moved:
                upgrade_proof.refuse_changes(changed, moved, root)
            moving |= moved


class _TableCheck(NamedTuple):
    """What the end of the Upgrade to 9 compares each table and Building block with: what the
    old files gave, on which day, and the parts that move of themselves, each its table and its
    name."""

    before: dict[str, upgrade_proof.TableGiven]
    day: datetime.date
    moving: set[tuple[str, str]]


def _run_the_steps(root: Path, call: str, start_from: str, versions: list[str],
                   lines: list[str], check: _TableCheck | None = None) -> ProjectReport:
    """Run each step in turn, and give the report, which starts with `lines`. `check` is there
    when the Upgrade ends at 9."""
    when = unchecked.now()
    toolbox = versions[-1]
    reports: list[str] = []
    for upgraded_from, version in zip([start_from, *versions], versions):
        archive = root / "admin" / "removed" / (
            f"{when.strftime(unchecked.TIME_IN_A_NAME)}-upgrade_{version}")
        step = upgrades.Upgrade(root, version, archive, add_files_start_lacks, target=toolbox)
        if check is not None:
            step.broken_before = {name for name, given in check.before.items()
                                  if given.stopped is not None}
            step.names_lacked = {name: given.stopped.name
                                 for name, given in check.before.items()
                                 if isinstance(given.stopped, NameError)}
            step.never_worked = {name for name, given in check.before.items()
                                 if upgrade_proof.was_broken(given.stopped)}
            step.never_built = {name for name, given in check.before.items()
                                if upgrade_proof.never_built(given)}
            step.asks_on_import = {name for name, given in check.before.items()
                                   if upgrade_proof.uses_the_warehouse(given.stopped)}
        upgrades.STEPS[version](step)
        if version == "9.0" and check is not None:
            lines += _check_the_tables(step, check)
            _record_upgrade_to_9(step, start_from)
            step.decisions_waiting = _decisions_waiting_count(root)
            step.tables_to_settle, step.settle_count = _older_conversion_lines(root)
        step.finish(upgraded_from, when.strftime(unchecked.TIME_SHOWN))
        if check is None:
            marked = [f"marked {mark}" for mark in step.marks]
            wrote_version = f"wrote {upgrades.PROJECT_VERSION.as_posix()}: {version}"
            log_call(root, call, [], [*step.changed, *marked, f"wrote {step.checklist_path}",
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

    with upgrade_proof.as_a_new_process(root):
        return older_conversion_lines(root, table_files(root).tables)


def older_conversion_lines(root: Path, tables: list[Table],
                           query: Callable[[str], pd.DataFrame] | None = None
                           ) -> tuple[list[str], int]:
    """What to say of these tables that a Toolbox before 9 converted into something else than
    their scripts, or that can't be checked against them, until you settle each, and how many
    they are. Given `query`, it asks for what no script says, such as the order and the types of
    a table's columns.
    Only a Project this Upgrade carried to 9 holds what they were converted from, or a log
    that says one was made again. In any other, `query` still says whether each converted
    table has its file's columns."""
    if (query is None and not any((root / "admin" / "removed").glob("*-upgrade_9.0"))
            and not any(ROWS_FROM_BEFORE in row["what"] for row in logged_rows(root))):
        return [], 0
    # onboarding/ imports the Project, which imports this file.
    from .onboarding.older_conversions import lines_to_settle

    return lines_to_settle(root, tables, query)


def _where_it_stopped(root: Path, error: BaseException, file: str) -> tuple[str, str]:
    """The Project's own file an error comes from, the last it passed through after `file`, the
    one being imported; and what to say of it: the error, and the code it stopped at."""
    code = ""
    for frame in traceback.extract_tb(error.__traceback__):
        path = Path(frame.filename)
        if (path.is_relative_to(root) and not path.is_relative_to(root / "sqlglot_composer")
                and "site-packages" not in path.parts):
            file, code = path.relative_to(root).as_posix(), frame.line or ""
    if isinstance(error, SyntaxError) and error.filename:
        path = Path(error.filename)
        if path.is_relative_to(root):
            file, code = path.relative_to(root).as_posix(), (error.text or "").strip()
    said = f"{file}: {upgrade_proof.error_line(error)}"
    return file, f"{said}, at `{shortened(code, 100)}`" if code else said


def _check_the_tables(step: upgrades.Upgrade, check: _TableCheck) -> list[str]:
    """A line for each table the Upgrade couldn't compare, once every other gives in its new
    file what it gave in its old ones, and so does each Building block. Refuse if one that
    worked before can't be imported, even one that stops because it reads a table that was
    broken: only that table's reference was read. Raise TablesChanged if one gives something
    else."""
    lines: list[str] = []
    stopped: dict[str, BaseException] = {}
    changes: list[upgrade_proof.Change] = []
    same = 0
    for name, before in check.before.items():
        if name in step.left:
            continue  # nothing that works needs it, and its box says so
        after = upgrade_proof.given_after(step.root, name, check.day, before,
                                          step.columns_alone)
        if after.stopped is not None or before.stopped is not None:
            line = _line_of_a_stop(step, name, before.stopped, after.stopped)
            if line is None:
                stopped[name] = after.stopped
            lines += [line] if line else []
            continue
        step.changed += upgrade_proof.lines_of_moving_values(name, check.moving)
        not_compared = upgrade_proof.lines_not_compared(name, before, after, check.moving)
        changed = [change for change in upgrade_proof.what_changed(name, before, after)
                   if (change.table, change.part) not in check.moving]
        changes += changed
        lines += not_compared
        same += bool(before.hive) and not not_compared and not changed
    if stopped:
        _refuse_stopped_tables(step, stopped)
    if changes:
        blocks = {name: [name] for name in check.before if name not in step.planned_tables}
        raise upgrade_proof.TablesChanged(changes, step.planned_tables | blocks)
    step.boxes += lines
    if same:
        step.changed.append(
            "built create(), session_settings() and write() of each table from its old files "
            f"and from its new one: {counted(same, 'table')} "
            f"{singular_or_plural(same, 'gives', 'give')} the same Hive")
    return lines


def _line_of_a_stop(step: upgrades.Upgrade, name: str, before: BaseException | None,
                    error: BaseException | None) -> str | None:
    """What to say of a table or a Building block that stopped as it was imported: its old
    files with `before`, its new one with `error`. None where that is the Upgrade's doing, and
    stops it; "" where there is nothing to say."""
    from . import project

    is_a_table = name in step.planned_tables
    is_the_upgrades = error is not None and upgrade_proof.is_the_upgrades(before, error)
    if not is_a_table and not is_the_upgrades:
        return ""
    if error is None:
        return (f"{name} wasn't compared with what it gave before, since its old files "
                f"stopped: {upgrade_proof.error_line(before)}. Read its Hive once: "
                f"{upgrade_proof.call_that_prints_hive(name)}.")
    file = project.table_file_path(name) if is_a_table else name
    _, problem = _where_it_stopped(step.root, error, file)
    if is_the_upgrades:
        if is_a_table or upgrades.is_named_elsewhere(step.root, name):
            return None
        return (f"Nothing names {name}, which stops in Toolbox 9. Mend it before you use it, "
                f"or delete it. {problem}")
    if upgrade_proof.uses_the_warehouse(error):
        hive_file = Path(file).with_suffix(".hql")
        compare = (f" Compare it with {hive_file.as_posix()}, the Hive 8.x last exported."
                   if (step.root / hive_file).is_file() else "")
        return (f"{name} wasn't checked, since importing it uses the warehouse, which an "
                "Upgrade keeps closed. Read its Hive once, in admin/workbench.ipynb, below the "
                f"cell that connects: {upgrade_proof.call_that_prints_hive(name)}.{compare} "
                f"{problem}")
    return (f"{name} couldn't be imported from the Project's folder, before the Upgrade or "
            "after, so its Hive wasn't compared. If its runs worked, they may still: run one "
            f"once. {problem}")


def _refuse_stopped_tables(step: upgrades.Upgrade, stopped: dict[str, BaseException]
                           ) -> NoReturn:
    """Refuse tables and Building blocks that worked before and can't be imported now."""
    from . import project

    made_from = {project.table_file_path(name): in_words(files)
                 for name, files in step.planned_tables.items()}
    # One file can stop every table that imports it, so each problem is said once.
    stops: dict[str, list[str]] = {}
    steps = []
    for name, error in stopped.items():
        file = project.table_file_path(name) if name in step.planned_tables else name
        from_file, problem = _where_it_stopped(step.root, error, file)
        if from_file in made_from:
            problem += f" (the Upgrade made {from_file} from {made_from[from_file]})"
            steps.append(_step_for(step.root, error, from_file, made_from[from_file]))
        else:
            steps.append(_step_for(step.root, error, from_file, from_file))
            # A file of your own, which the Upgrade marked: each mark says what to write.
            steps += [f"{mark.rstrip('.')}." for mark in step.marks
                      if mark.startswith(f"{from_file}, ")]
        stops.setdefault(problem, []).extend([] if from_file == file else [name])
    said = [f"{problem}{f', which stops {in_words(names)}' if names else ''}"
            for problem, names in stops.items()]
    refuse(what="project.upgrade() stopped, since code that worked before can't be "
           f"imported in Toolbox 9. {'; '.join(said)}.",
           why="The Upgrade imports each table before it finishes, so no table is lost. "
           "The Project is as it was before this call.",
           fix="Change the code the error names. A file in tables/ named above is gone "
           "again, so make the change in the files it was made from; change a Building "
           "block, or a file of your own, where it is. "
           f"{' '.join([*filter(None, dict.fromkeys(steps)), 'Then'])} run "
           "project.upgrade() again.",
           error=ValueError)


def _step_for(root: Path, error: BaseException, table_file: str, made_from: str) -> str:
    """What to change for an error the Upgrade knows the cause of, or ""."""
    from . import project

    if isinstance(error, AttributeError) and error.obj is project:
        return upgrade_tables.project_action_mark(error.name)
    if isinstance(error, ImportError) and (error.name or "").startswith("sqlglot_composer"):
        return (f"Toolbox 9 has no {error.name} as 8.x had it, and it was never a name for you "
                f"to import: take that import, and what uses it, out of {made_from}, or write "
                "what it did in a Building block of your own.")
    if isinstance(error, (ImportError, FileNotFoundError)) and (
            "__file__" in file_text(root / table_file)):
        return (f"That code works out a path from __file__, and {table_file} is one folder "
                f"deeper than {made_from}: move the code into a file in building_blocks/, "
                "which stays where it is, and import what it gives from there.")
    return ""


def _record_upgrade_to_9(step: upgrades.Upgrade, start_from: str) -> None:
    """Record once from the new table files. Never build the old notebooks."""
    from . import lineage, project  # project imports this module

    call = upgrades.RECORDED_BY.format(version=step.version)
    with upgrade_proof.as_a_new_process(step.root):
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
        check_is_a_projects_folder(root, holds="admin")
        refuse(
            what=f"{call}: {upgrades.PROJECT_VERSION.as_posix()} gives no Toolbox version.",
            why=f"An Upgrade needs a recorded version from {upgrades.FIRST_UPGRADABLE} on "
            "to know which steps to run.",
            fix=_how_to_give_its_version(root),
            error=ValueError,
        )
    if not upgrades.is_upgradable(have):
        fix = _how_to_give_its_version(root)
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
    older one, the call that upgrades it; after a newer one, which folder to copy in; and in a
    Project of 8.x whose version can't be told, where to find it. None when the versions match,
    or 9 made the Project and its version can't be told."""
    apart = _versions_apart(root)
    if apart is None:
        return _no_version_line(root)
    have, toolbox = apart
    if upgrades.is_older(toolbox, than=have):
        return (f"The Project was last written by Toolbox {have}, newer than this Toolbox, "
                f"{toolbox}. {_how_to_copy_in(have)}")
    if is_before_the_first_upgradable(have):
        return before_8_10_line(root)
    return (f"The Project was last written by Toolbox {have}, and this Toolbox is {toolbox}. "
            f"{_how_to_upgrade(root, have, toolbox)}")


def _no_version_line(root: Path) -> str | None:
    """What check() says of a Project of 8.x whose version file gives no version; None for any
    other."""
    have = upgrades.project_version(root)
    if not (root / REGISTRY).is_file() or (have is not None and upgrades.is_version(have)):
        return None
    return (f"An 8.x Toolbox wrote this Project, and {upgrades.PROJECT_VERSION.as_posix()} "
            "gives no Toolbox version, which project.upgrade() needs. "
            f"{_how_to_give_its_version(root)}")


def _how_to_give_its_version(root: Path) -> str:
    """What to do about a version file that gives no version: write it, from the log a Project
    of 8.x keeps, or, in any other Project, restore the file."""
    if not (root / REGISTRY).is_file():
        return ("Restore the version file from a backup of this Project. If it records a "
                "version before 8.10, use Toolbox 8.10 to bring the Project to 8.10 first.")
    return (f"Write on the first line of {upgrades.PROJECT_VERSION.as_posix()} the version the "
            "last project.upgrade() entry in admin/admin_log.md names, or, with none there, "
            "the one you started the Project with. Then run project.upgrade(). Don't guess: a "
            "guessed version could make the Upgrade skip a step.")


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
