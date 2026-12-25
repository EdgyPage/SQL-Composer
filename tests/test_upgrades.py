"""Upgrades: a Project's files carried from the Toolbox version that last wrote them to this
one.

Toolbox 7.2's ticket 02. project.upgrade() runs each version's step in turn, from
admin/project_version.txt's version to the Toolbox's. A step makes the changes that need no
judgement, keeping each file as it was in admin/removed/, and marks each one that needs you
with `# UPGRADE <version>:` at its line and a box in admin/upgrade_<version>.md. Every version
ships its step, and the Example projects as the version before left them, in
tests/upgrade_from/. A Project may skip versions from 8.10 on.
"""

from __future__ import annotations

import ast
import csv
import datetime
import json
import re
import shutil
import sys
import warnings
from pathlib import Path
from typing import NoReturn

import notebook_runner
import pytest
from conftest import (awaiting_its_rewrite, forget_the_projects_modules, project_on_the_path,
                      run_admin_notebook, toolbox_folder, toolbox_module, tree_state)

import sqlglot_composer
from sqlglot_composer import (
    column_changes, project, run_log, set_admin_log, upgrade_driver,
    upgrade_notebooks,
)
from sqlglot_composer.lineage import (
    lineage_difference, lineage_state, record_lineage_state,
)
from sqlglot_composer.saved_tables import SavedTable, Table

NOW = datetime.datetime(2026, 10, 26, 9, 30, 0)
VERSION = sqlglot_composer.TOOLBOX_VERSION
ROOT = Path(__file__).resolve().parents[1]
UPGRADE_FROM = ROOT / "tests" / "upgrade_from"
# A line an Upgrade step's mark holds in a file, as `# UPGRADE 8.5: ...`.
UPGRADE_MARK_LINE = re.compile(rb"^[ \t]*# UPGRADE \d+\.\d+: [^\n]*\n", re.MULTILINE)
# The same in a notebook's file, a line of a cell's source as Jupyter's JSON holds it, as
# `    "# UPGRADE 8.7: ...\n",`: a mark sits above a line, so it is never a cell's last.
UPGRADE_MARK_SOURCE_LINE = re.compile(rb'^[ \t]*"[ \t]*# UPGRADE \d+\.\d+: [^\n]*\\n",\n',
                                      re.MULTILINE)


# The files the intermediate Example project's daily_team adds by hand in 8.13 (ticket 04):
# the Scheduled run's folder, and the README, registry and schedule notebook that name it.
FILES_DAILY_TEAM_ADDS = (
    "README.md", "admin/registry.csv", "admin/workflows/schedule/schedule.ipynb",
    "scheduled_runs/daily_team/",
)

# What each Example project gained or changed by hand in a version, which no Upgrade makes, by
# the version and the Example project, such as {"8.13": {"starter": ("admin/notes.md",)}}: left
# out of the comparison of a Project upgraded from any version before it. Add a version's entry
# when its Example projects gain a file by hand, and keep it once the version ships, since an
# upgrade from before it still lacks the file.
GAINED_BY_HAND: dict[str, dict[str, tuple[str, ...]]] = {
    # 8.13's ticket 04: the intermediate's second Scheduled run, daily_team, made with the
    # loop by the schedule Workflow, which names it, and registered; and its README.
    "8.13": {"intermediate": FILES_DAILY_TEAM_ADDS},
}
# What a version's Upgrade leaves as the version before wrote it, on purpose, by the version,
# such as {"8.13": ("admin/check_project.ipynb",)}: left out the same way, and kept the same
# way.
LEFT_AS_IT_WAS: dict[str, tuple[str, ...]] = {
    # A batch finished before 8.11: its record keeps the hash each Table reference had when
    # the batch wrote it, before 8.11 wrote the comment above its WRITE line again; and the
    # fresh copies it kept, which 8.11's step archives.
    "8.11": ("admin/workflows/convert/finished/",),
    # And a Scheduled run made before 8.13: its notebook keeps its Build and Run cells, and
    # the Hive export_run_hive wrote from it its header, as the user's scheduler runs them
    # (map Notes); how-to 31 shows how to add the loop by hand.
    "8.13": ("scheduled_runs/weekly_team/",),
}
# What the coming version's tickets changed in the Example projects before its Upgrade step is
# written, left out of every comparison until it is, and emptied once its step makes them, as
# 8.6's ticket 12, 8.7's ticket 14, 8.8's ticket 10, 8.9's ticket 16, 8.10's ticket 08,
# 8.11's ticket 10, 8.12's ticket 07 and 8.13's ticket 06 emptied it.
AWAITING_ITS_STEP: tuple[str, ...] = ()
# The first version whose frozen Example projects are upgraded straight to this one.
CHAINS_START_AT = "8.10"
upgrades = toolbox_module("upgrades")
notebooks = toolbox_module("notebooks")
in_words = toolbox_module("shared").in_words


@pytest.fixture
def pinned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    set_admin_log()


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> Path:
    """A Project 8.13 wrote, worked in from its own folder: the starter Example project as that
    version left it, which no Toolbox but its own can start again."""
    root = shutil.copytree(UPGRADE_FROM / "8.13" / "starter", tmp_path / "project")
    monkeypatch.chdir(root)
    return root


# The last version whose Projects are laid out as 8.x's.
BEFORE_9 = "8.13"


def pretend_to_be_8_13(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make this Toolbox 8.13's by its version, so a test of what an Upgrade does with any step
    keeps 8.x's layout: 9's own first makes sure it can read each table there."""
    monkeypatch.setattr(sqlglot_composer, "TOOLBOX_VERSION", BEFORE_9)
    monkeypatch.setattr(project, "TOOLBOX_VERSION", BEFORE_9)


def previous_version() -> str:
    """The version before this one that a step starts from: the step before this version's,
    or the first version an Upgrade starts from."""
    earlier = [version for version in upgrades.STEPS
               if upgrades.version_numbers(version) < upgrades.version_numbers(VERSION)]
    return max(earlier, key=upgrades.version_numbers, default=upgrades.FIRST_UPGRADABLE)


# --- The version a Project records ------------------------------------------------------------


def test_start_records_this_toolboxs_version(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    monkeypatch.chdir(tmp_path)
    sqlglot_composer.Project.start()
    text = (tmp_path / "admin" / "project_version.txt").read_text(encoding="utf-8")
    assert text.splitlines()[0] == VERSION
    assert upgrades.project_version(tmp_path) == VERSION


def test_a_project_at_this_version_has_nothing_to_upgrade(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    monkeypatch.chdir(tmp_path)
    sqlglot_composer.Project.start()
    assert repr(project.upgrade()) == (
        f"The Project is at {VERSION} already, as this Toolbox is: nothing to upgrade.")


# --- Every version ships its step -------------------------------------------------------------


def test_the_newest_upgrade_step_is_this_versions() -> None:
    assert max(upgrades.STEPS, key=upgrades.version_numbers) == VERSION
    assert all(upgrades.version_numbers(version)
               > upgrades.version_numbers(upgrades.FIRST_UPGRADABLE)
               for version in upgrades.STEPS)


def test_the_example_projects_of_the_version_before_are_kept_frozen() -> None:
    """They are what this version's Upgrade starts from."""
    frozen = UPGRADE_FROM / previous_version()
    names = sorted(path.name for path in frozen.iterdir())
    assert names == sorted(path.name for path in (ROOT / "example_projects").iterdir())
    assert {upgrades.project_version(frozen / name) for name in names} == {previous_version()}


def test_the_example_projects_are_at_this_version() -> None:
    examples = ROOT / "example_projects"
    assert {path.name: upgrades.project_version(path) for path in examples.iterdir()} == {
        path.name: VERSION for path in examples.iterdir()}


def files_of(folder: Path, left_out: tuple[str, ...] = ()) -> dict[str, bytes]:
    """Each file of a Project, by its path, leaving out the history an Upgrade keeps as it was
    or adds to: Lineage pages, the Admin log and the Upgrade's own checklists; and each path
    starting with one of `left_out`. Each UPGRADE mark's line is left out too: what a mark
    asks is the user's to do, and the rest of the file is what the Upgrade wrote."""
    def kept(relative: str) -> bool:
        return not ("/lineage/" in f"/{relative}"
                    or relative in ("admin/admin_log.md", "admin/log.csv")
                    or relative.startswith(("admin/upgrade_", "admin/removed/", *left_out)))

    return {path.relative_to(folder).as_posix():
            awaiting_its_rewrite(UPGRADE_MARK_SOURCE_LINE.sub(b"", UPGRADE_MARK_LINE.sub(
                b"", path.read_bytes().replace(b"\r\n", b"\n"))))
            for path in sorted(folder.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts
            and kept(path.relative_to(folder).as_posix())}


def left_out_since(start_from: str, name: str) -> tuple[str, ...]:
    """What the comparison leaves out of the Example project `name` upgraded from `start_from`:
    what it gained by hand in each later version, GAINED_BY_HAND, and what each later version's
    Upgrade left as it was, LEFT_AS_IT_WAS."""
    left_out: list[str] = list(AWAITING_ITS_STEP)
    for version in upgrades.steps_between(start_from, VERSION):
        left_out += GAINED_BY_HAND.get(version, {}).get(name, ())
        left_out += LEFT_AS_IT_WAS.get(version, ())
    return tuple(left_out)


def upgraded_to_this_one() -> list[tuple[str, str]]:
    """Each frozen Example project upgraded straight to this version, as (its version, its
    name), from the first supported version through the one before this Toolbox."""
    versions = {previous_version()}
    for folder in UPGRADE_FROM.iterdir():
        if (not upgrades.is_older(folder.name, than=CHAINS_START_AT)
                and upgrades.is_older(folder.name, than=VERSION)):
            versions.add(folder.name)
    names = sorted(path.name for path in (UPGRADE_FROM / previous_version()).iterdir())
    pairs = []
    for version in sorted(versions, key=upgrades.version_numbers):
        pairs += [(version, name) for name in names]
    return pairs


UPGRADED_TO_THIS_ONE = upgraded_to_this_one()


@pytest.fixture(scope="module")
def from_the_version_before(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Each Example project the version before left, upgraded to this one, by its name.
    `test_to_9_accepted.py` holds what that Upgrade makes of it: the Example projects of 9 are
    made on a mart_dev and a mart_prod, which no Upgrade makes, so they can't."""
    folder = tmp_path_factory.mktemp("from_the_version_before")
    copies = {}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
        set_admin_log()
        for frozen in sorted((UPGRADE_FROM / previous_version()).iterdir()):
            copies[frozen.name] = shutil.copytree(frozen, folder / frozen.name)
            upgrade_whole(copies[frozen.name], patch)
    return copies


@pytest.mark.parametrize(("start_from", "name"), UPGRADED_TO_THIS_ONE,
                         ids=[f"{version}-{name}" for version, name in UPGRADED_TO_THIS_ONE])
def test_the_example_projects_of_each_version_since_8_10_upgrade_straight_into_this_ones(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None,
        from_the_version_before: dict[str, Path], start_from: str, name: str) -> None:
    """A Project may skip versions: one any version from 8.10 on wrote upgrades straight to this
    one, each step in turn. So an Upgrade step may not assume the Project was written by the
    version just before it, only that each earlier step ran: it reads the files as the steps
    before it left them, never as one version's start() wrote them. Each is compared with
    the one the version before left, upgraded the same way."""
    copy = tmp_path / name
    shutil.copytree(UPGRADE_FROM / start_from / name, copy)
    said = upgrade_whole(copy, monkeypatch).splitlines()
    left_out = left_out_since(start_from, name)
    upgraded = files_of(copy, left_out)
    current = files_of(from_the_version_before[name], left_out)
    assert sorted(upgraded) == sorted(current)
    assert [path for path in upgraded if upgraded[path] != current[path]] == []
    steps = upgrades.steps_between(start_from, VERSION)
    assert [line.split(":")[0] for line in said[1:-1]] == steps
    reports = [f"admin/upgrade_{version}.md" for version in steps]
    assert [report for report in reports if not (copy / report).is_file()] == []
    assert said[-1].endswith(f"{in_words(reports)}.")
    # Each table convert made of an Example project's scripts does what its script does.
    assert "RIGHT_AS_IT_IS" not in (copy / reports[-1]).read_text(encoding="utf-8")


def upgrade_whole(copy: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Upgrade the Project at `copy` to this version from its own folder, as its upgrade.ipynb
    does, and give back what the Upgrade says."""
    with monkeypatch.context() as patch, project_on_the_path(copy.parent, PROJECT_MODULES):
        patch.chdir(copy)
        return repr(project.upgrade())


WITH_SCHEDULED_RUNS = [(version, name) for version, name in UPGRADED_TO_THIS_ONE
                       if any((UPGRADE_FROM / version / name / "scheduled_runs").rglob("*.*"))]


@pytest.mark.parametrize(("start_from", "name"), WITH_SCHEDULED_RUNS,
                         ids=[f"{version}-{name}" for version, name in WITH_SCHEDULED_RUNS])
def test_an_upgrade_keeps_every_scheduled_run_file_at_its_path(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None, start_from: str,
        name: str) -> None:
    """A team's scheduler finds each Scheduled run by its path, scheduled_runs/<name>/, and
    builds its container from the commit: an Upgrade may rewrite or mark a line inside a
    Scheduled run's files, but never moves, renames or takes one out (the user, 2026-11-14)."""
    copy = tmp_path / name
    shutil.copytree(UPGRADE_FROM / start_from / name, copy)
    before = sorted(path.relative_to(copy).as_posix()
                    for path in (copy / "scheduled_runs").rglob("*") if path.is_file())
    monkeypatch.chdir(copy)
    project.upgrade()
    assert [path for path in before if not (copy / path).is_file()] == []


# --- An Upgrade from 8.10 --------------------------------------------------------------------


def test_8_10_is_the_first_supported_version() -> None:
    assert upgrades.FIRST_UPGRADABLE == "8.10"
    assert upgrades.steps_between("8.10", "8.13") == ["8.11", "8.12", "8.13"]


def test_an_8_10_project_gets_each_checklist_and_is_told_what_was_added(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_10(tmp_path)
    monkeypatch.chdir(copy)
    assert not (copy / "admin/run_logs.ipynb").exists()
    try:
        said = repr(project.upgrade()).splitlines()
    finally:
        forget_the_projects_modules()
    assert said[0] == f"Upgraded the Project from 8.10 to {VERSION}."
    assert [line.split(":")[0] for line in said[1:4]] == ["8.11", "8.12", "8.13"]
    assert said[-1].startswith("Read each step's checklist, in order: admin/upgrade_8.11.md, ")
    assert upgrades.project_version(copy) == VERSION
    assert (copy / "admin/run_logs.ipynb").is_file()
    assert "added admin/run_logs.ipynb" in _checklist(copy, "8.13")


def test_an_upgrade_is_logged_as_a_project_action(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pretend_to_be_8_13(monkeypatch)
    upgrades.write_project_version(started, "8.12")
    (started / "admin/run_logs.ipynb").unlink()
    project.upgrade()
    log = (started / "admin" / "admin_log.md").read_text(encoding="utf-8")
    entry = log.split("## 2026-10-26 09:30:00, Project action")[-1]
    assert "- Call: `project.upgrade()`" in entry
    assert "added admin/run_logs.ipynb" in log
    assert (f"wrote admin/upgrade_{BEFORE_9}.md; wrote admin/project_version.txt: {BEFORE_9}"
            in entry)


def test_an_upgrade_run_again_does_nothing(started: Path) -> None:
    upgrades.write_project_version(started, "8.10")
    project.upgrade()
    before = files_of(started)
    assert "nothing to upgrade" in repr(project.upgrade())
    assert files_of(started) == before


# --- What an Upgrade refuses ------------------------------------------------------------------


@pytest.mark.parametrize("version", ["7.1", "8.9", "", None])
def test_upgrade_needs_a_recorded_version_from_8_10_on(
        started: Path, version: str | None) -> None:
    path = started / "admin/project_version.txt"
    if version is None:
        path.unlink()
    else:
        path.write_text(version + "\n", encoding="utf-8")
    before = tree_state(started)
    with pytest.raises(ValueError, match=r"8\.10"):
        project.upgrade()
    assert tree_state(started) == before
    if not version:
        assert "last written by Toolbox" not in repr(sqlglot_composer.Project(started).check())


@pytest.mark.parametrize("has_send", [True, False])
def test_a_project_with_no_version_and_no_warehouse_py_is_refused(
        started: Path, has_send: bool) -> None:
    (started / "admin/project_version.txt").unlink()
    if has_send:
        (started / "warehouse.py").rename(started / "send.py")
    else:
        (started / "warehouse.py").unlink()
    with pytest.raises(ValueError, match=r"8\.10"):
        project.upgrade()
    assert "last written by Toolbox" not in repr(sqlglot_composer.Project(started).check())


def test_each_step_is_logged_and_recorded_as_it_runs(started: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """Two steps, 8.11 then 8.12, as a Toolbox two versions on would run them."""
    monkeypatch.setattr(sqlglot_composer, "TOOLBOX_VERSION", "8.12")
    monkeypatch.setattr(upgrades, "STEPS", {"8.11": lambda step: None,
                                            "8.12": lambda step: None})
    upgrades.write_project_version(started, "8.10")
    assert repr(project.upgrade()).splitlines() == [
        "Upgraded the Project from 8.10 to 8.12.",
        "8.11: nothing to change by hand. admin/upgrade_8.11.md lists what it did.",
        "8.12: nothing to change by hand. admin/upgrade_8.12.md lists what it did.",
        "Read each step's checklist, in order: admin/upgrade_8.11.md and "
        "admin/upgrade_8.12.md."]
    log = (started / "admin" / "admin_log.md").read_text(encoding="utf-8")
    assert log.count("- Call: `project.upgrade()`") == 2
    assert "wrote admin/project_version.txt: 8.11" in log
    assert upgrades.project_version(started) == "8.12"
    assert "from 8.11 to 8.12" in (started / "admin" / "upgrade_8.12.md").read_text(
        encoding="utf-8")


def test_each_step_keeps_its_own_report_and_archive(started: Path,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """Two steps, 8.11 then 8.12, each rewriting warehouse.py: each keeps it as it found it."""
    monkeypatch.setattr(sqlglot_composer, "TOOLBOX_VERSION", "8.12")
    monkeypatch.setattr(upgrades, "STEPS", {
        "8.11": lambda step: step.rewrite("warehouse.py", "# 8.11\n"),
        "8.12": lambda step: step.rewrite("warehouse.py", "# 8.12\n")})
    upgrades.write_project_version(started, "8.10")
    project.upgrade()
    removed = started / "admin" / "removed"
    assert (removed / "20261026-093000-upgrade_8.11" / "warehouse.py").read_text(
        encoding="utf-8").startswith('"""warehouse')
    assert (removed / "20261026-093000-upgrade_8.12" / "warehouse.py").read_text(
        encoding="utf-8") == "# 8.11\n"
    admin = started / "admin"
    assert "from 8.10 to 8.11" in (admin / "upgrade_8.11.md").read_text(encoding="utf-8")
    assert "from 8.11 to 8.12" in (admin / "upgrade_8.12.md").read_text(encoding="utf-8")


def test_an_upgrade_of_one_step_names_its_report_last(started: Path,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sqlglot_composer, "TOOLBOX_VERSION", "8.11")
    monkeypatch.setattr(upgrades, "STEPS", {"8.11": lambda step: None})
    upgrades.write_project_version(started, "8.10")
    assert repr(project.upgrade()).splitlines()[-1] == (
        "Read the step's checklist: admin/upgrade_8.11.md.")


def test_a_failed_step_leaves_the_version_and_checklist_of_the_last_completed_step(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pretend_to_be_8_13(monkeypatch)

    def stop(upgrade: upgrades.Upgrade) -> NoReturn:
        raise ValueError("Stop before changing anything")

    upgrades.write_project_version(started, "8.10")
    monkeypatch.setattr(upgrades, "STEPS", {"8.11": lambda step: None, "8.12": stop})
    with pytest.raises(ValueError, match="Stop before changing anything"):
        project.upgrade()
    assert upgrades.project_version(started) == "8.11"
    assert (started / "admin/upgrade_8.11.md").is_file()
    assert not (started / "admin/upgrade_8.12.md").exists()


def test_a_project_a_newer_toolbox_wrote_is_refused(started: Path) -> None:
    upgrades.write_project_version(started, "99.0")
    with pytest.raises(ValueError, match=f"last written by Toolbox 99.0, and this Toolbox is "
                       f"{VERSION}"):
        project.upgrade()


def test_a_project_version_that_isnt_one_is_refused(started: Path) -> None:
    (started / "admin" / "project_version.txt").write_text("seven\n", encoding="utf-8")
    with pytest.raises(ValueError, match="says 'seven', which isn't a version an Upgrade "
                       "starts from"):
        project.upgrade()


# --- Marks: what a step leaves for you --------------------------------------------------------


def marking_step(upgrade: upgrades.Upgrade) -> None:
    """A step that changes one file plainly and marks two lines it can't decide."""
    upgrade.rewrite("warehouse.py", "# rewritten\n")
    upgrade.mark("references/ops__jobs.py", 2, "say which call this is")
    upgrade.mark("admin/run_tables.ipynb", 1, "pick query or execute", cell=3)


@pytest.fixture
def marked(started: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (started / "references" / "ops__jobs.py").write_text("x = 1\n    y = run(s)\n",
                                                         encoding="utf-8")
    pretend_to_be_8_13(monkeypatch)
    upgrades.write_project_version(started, "8.10")
    monkeypatch.setattr(upgrades, "STEPS", {BEFORE_9: marking_step})
    project.upgrade()
    return started


def test_a_mark_sits_above_its_line_at_its_indent(marked: Path) -> None:
    assert (marked / "references" / "ops__jobs.py").read_text(encoding="utf-8") == (
        f"x = 1\n    # UPGRADE {BEFORE_9}: say which call this is\n    y = run(s)\n")


def test_a_mark_in_a_notebook_sits_in_its_cell(marked: Path) -> None:
    notebook = json.loads((marked / "admin" / "run_tables.ipynb").read_text(encoding="utf-8"))
    source = notebook["cells"][2]["source"]
    assert source[0] == f"# UPGRADE {BEFORE_9}: pick query or execute\n"
    # Its cell 3, since 8.6, imports execute and connects, before the run_tables cells.
    assert source[1].startswith("from warehouse import connect, execute")


def test_each_file_a_step_changes_is_kept_as_it_was(marked: Path) -> None:
    kept = marked / "admin" / "removed" / f"20261026-093000-upgrade_{BEFORE_9}"
    assert (kept / "warehouse.py").read_text(encoding="utf-8").startswith('"""warehouse')
    assert (kept / "references" / "ops__jobs.py").read_text(encoding="utf-8") == (
        "x = 1\n    y = run(s)\n")
    assert (kept / "admin" / "run_tables.ipynb").is_file()


def test_the_checklist_has_a_box_for_each_mark(marked: Path) -> None:
    checklist = (marked / "admin" / f"upgrade_{BEFORE_9}.md").read_text(encoding="utf-8")
    assert "- rewrote warehouse.py\n" in checklist
    assert "- [ ] references/ops__jobs.py, line 2: say which call this is\n" in checklist
    assert "- [ ] admin/run_tables.ipynb, cell 3, line 1: pick query or execute\n" in checklist


def test_check_lists_each_mark_left(marked: Path) -> None:
    said = repr(sqlglot_composer.Project(marked).check())
    assert (f"references/ops__jobs.py, line 2: # UPGRADE {BEFORE_9}: say which call this is"
            in said)
    assert (f"admin/run_tables.ipynb, cell 3, line 1: # UPGRADE {BEFORE_9}: pick query or "
            "execute") in said
    assert "removed/" not in said


def test_the_report_counts_the_marks(started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (started / "references" / "ops__jobs.py").write_text("a\nb\n", encoding="utf-8")
    pretend_to_be_8_13(monkeypatch)
    upgrades.write_project_version(started, "8.10")
    monkeypatch.setattr(upgrades, "STEPS", {BEFORE_9: marking_step})
    assert repr(project.upgrade()).splitlines()[1] == (
        f"{BEFORE_9}: 2 changes for you to make, each marked `# UPGRADE {BEFORE_9}:`, and "
        f"listed in admin/upgrade_{BEFORE_9}.md.")


# --- A Project behind its Toolbox only warns --------------------------------------------------


def test_check_says_a_project_behind_its_toolbox_needs_an_upgrade(started: Path) -> None:
    upgrades.write_project_version(started, "8.10")
    said = repr(sqlglot_composer.Project(started).check())
    assert f"last written by Toolbox 8.10, and this Toolbox is {VERSION}" in said
    assert "project.upgrade()" in said


def test_check_says_a_newer_toolbox_last_wrote_the_project(started: Path) -> None:
    upgrades.write_project_version(started, "99.0")
    lines = repr(sqlglot_composer.Project(started).check()).splitlines()
    assert [line.removeprefix("  - ") for line in lines if "99.0" in line] == [
        f"The Project was last written by Toolbox 99.0, newer than this Toolbox, {VERSION}. In "
        "place of this sqlglot_composer folder, copy in the one from the Toolbox 99.0 "
        "download, or from a newer one, and restart the kernel."]


def test_a_later_mark_above_an_earlier_one_moves_it_down_in_the_checklist(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def two_marks(upgrade: upgrades.Upgrade) -> None:
        upgrade.mark("references/ops__jobs.py", 3, "the later line")
        upgrade.mark("references/ops__jobs.py", 1, "the first line")

    (started / "references" / "ops__jobs.py").write_text("a\nb\nc\n", encoding="utf-8")
    pretend_to_be_8_13(monkeypatch)
    upgrades.write_project_version(started, "8.10")
    monkeypatch.setattr(upgrades, "STEPS", {BEFORE_9: two_marks})
    project.upgrade()
    checklist = (started / "admin" / f"upgrade_{BEFORE_9}.md").read_text(encoding="utf-8")
    assert "- [ ] references/ops__jobs.py, line 4: the later line\n" in checklist
    assert "- [ ] references/ops__jobs.py, line 1: the first line\n" in checklist
    listed = repr(sqlglot_composer.Project(started).check())
    assert "references/ops__jobs.py, line 4: # UPGRADE" in listed
    assert "references/ops__jobs.py, line 1: # UPGRADE" in listed


def test_the_import_warns_in_a_project_behind_it(started: Path,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    """__init__.py calls warn_if_another_version_wrote_it() once it has imported it."""
    package = (toolbox_folder() / "__init__.py").read_text(encoding="utf-8")
    assert "\nwarn_if_another_version_wrote_it()\n" in package
    upgrades.write_project_version(started, "8.10")
    monkeypatch.chdir(started / "tables")
    with pytest.warns(UserWarning) as caught:
        upgrade_driver.warn_if_another_version_wrote_it()
    said = str(caught[0].message)
    assert said.startswith("sqlglot_composer on import:")
    assert ("What happened:  The Project was last written by Toolbox 8.10, "
            f"and this Toolbox is {VERSION}.") in said
    assert "Opt-out:        none" in said


def test_the_import_warns_in_a_project_a_newer_toolbox_wrote(
        started: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    upgrades.write_project_version(started, "99.0")
    monkeypatch.chdir(started / "tables")
    with pytest.warns(UserWarning) as caught:
        upgrade_driver.warn_if_another_version_wrote_it()
    said = " ".join(str(caught[0].message).split())
    assert said.startswith("sqlglot_composer on import:")
    assert ("What happened: The Project was last written by Toolbox 99.0, newer than this "
            f"Toolbox, {VERSION}.") in said
    assert "Usual fix: In place of this sqlglot_composer folder, copy in the one" in said
    assert "project.upgrade()" not in said


@pytest.mark.parametrize("where", ["outside a Project", "in a Project at this version"])
def test_the_import_says_nothing_otherwise(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                           pinned: None, where: str) -> None:
    monkeypatch.chdir(tmp_path)
    if where != "outside a Project":
        sqlglot_composer.Project.start()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        upgrade_driver.warn_if_another_version_wrote_it()


def names_cell(root: Path) -> str:
    """The convert Workflow notebook's third cell, its names cell."""
    notebook = root / "admin" / "workflows" / "convert" / "convert.ipynb"
    return "".join(json.loads(notebook.read_text(encoding="utf-8"))["cells"][2]["source"])


def _code(notebook: Path) -> str:
    """A notebook's code cells, as one text."""
    return "\n".join(text for kind, text in notebooks.read_cells(notebook) if kind == "code")


def _upgraded(copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Upgrade the Project at `copy` as far as 8.13, as if this Toolbox were 8.13's, so a test
    of an 8.x step reads what it wrote before 9's step moves it."""
    monkeypatch.chdir(copy)
    with monkeypatch.context() as steps:
        pretend_to_be_8_13(steps)
        steps.setattr(upgrades, "STEPS", {
            each: step for each, step in upgrades.STEPS.items()
            if not upgrades.is_older(BEFORE_9, than=each)})
        try:
            project.upgrade()
        finally:
            forget_the_projects_modules()


STEP_8_10 = "8.10"
CONVERT_NOTEBOOK = Path("admin") / "workflows" / "convert" / "convert.ipynb"


def _checklist(copy: Path, step: str) -> str:
    """The checklist an Upgrade step wrote in a copy's admin folder."""
    return (copy / "admin" / f"upgrade_{step}.md").read_text(encoding="utf-8")


# --- 8.11: a fresh start, and change_a_saved_table taking any change -------------------------


STEP_8_11 = "8.11"


def _copy_of_8_10(tmp_path: Path, name: str = "starter") -> Path:
    """An Example project as 8.10 left it, to upgrade."""
    copy = tmp_path / name
    shutil.copytree(UPGRADE_FROM / STEP_8_10 / name, copy)
    return copy


def test_8_11_writes_remove_again_keeping_each_name_you_gave(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # remove.ipynb's removers take what goes with what they remove since 8.11 (ticket 06): its
    # text and its lists' comments say so. A name you gave stays, and so does a comment you
    # wrote yourself.
    copy = _copy_of_8_10(tmp_path)
    notebook = copy / "admin" / "remove.ipynb"
    cells = notebooks.read_cells(notebook)
    notebooks.write_notebook(notebook, [
        (kind, text.replace('TABLES = []', 'TABLES = ["mart.team_day"]')
         .replace('BLOCKS = []  # Building blocks to archive, such as ["runs_per_job"]',
                  'BLOCKS = ["runs_per_job"]  # mine'))
        for kind, text in cells])
    _upgraded(copy, monkeypatch)
    text, names = (text for kind, text in notebooks.read_cells(notebook)[:3]
                   if text.startswith(("# Remove", "TABLES")))
    assert text.startswith("# Remove\n\nA fresh start: ")
    assert names.split("\n") == [
        'TABLES = ["mart.team_day"]  # tables to archive, each with its Table reference, such '
        'as ["mart.daily_job_runs"]',
        "REFERENCES = []  # Table references alone, by their tables' names, such as "
        '["ops.jobs"]',
        'BLOCKS = ["runs_per_job"]  # mine',
        "CONVERSIONS = []  # batches to archive, by the name you gave convert, each with what "
        'it made, such as ["weekly"]',
        'SCHEDULED_RUNS = []  # Scheduled runs to archive, such as ["weekly"]']
    assert ("- wrote admin/remove.ipynb's text again: each remover now takes what goes with "
            "what it removes" in _checklist(copy, STEP_8_11))


def test_8_11_writes_change_a_saved_table_again_keeping_the_change_you_wrote(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # The change_a_saved_table Workflow takes an Unchecked statement or a list since 8.11
    # (ticket 05): its notebook is written again, the name and the change you wrote kept; and
    # each other Workflow notebook's decisions cell names the Newest-version write (ticket 03).
    copy = _copy_of_8_10(tmp_path)
    notebook = copy / "admin" / "workflows" / "change_a_saved_table" / (
        "change_a_saved_table.ipynb")
    yours = 'change = admin.drop_partitions(table, where=equals(table.dt, "2026-09-24"))'
    notebooks.write_notebook(notebook, [
        (kind, text.replace("TABLE = ''", "TABLE = 'mart.team_day'")
         .replace("change = admin.drop_partitions(table, where=...)  # or another: help(admin)",
                  yours))
        for kind, text in notebooks.read_cells(notebook)])
    _upgraded(copy, monkeypatch)
    code = _code(notebook)
    assert "TABLE = 'mart.team_day'" in code
    assert yours in code
    assert "for each in change if isinstance(change, list) else [change]:" in code
    assert any(text.startswith("## 1. Write the change")
               for kind, text in notebooks.read_cells(notebook) if kind == "markdown")
    convert = _code(copy / CONVERT_NOTEBOOK)
    assert '# "newest_version", for each Key, only the row with the highest Version' in convert
    checklist = _checklist(copy, STEP_8_11)
    assert ("- rewrote admin/workflows/change_a_saved_table/change_a_saved_table.ipynb: each "
            "name, step cell and answered decisions cell you wrote kept; " in checklist)
    assert f"- rewrote {CONVERT_NOTEBOOK.as_posix()}: each name, " in checklist


def test_8_11_writes_check_projects_text_again_keeping_its_code_cells(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # project.check() names each stray file since 8.11 (ticket 07): a file no registry row
    # lists, with its register and remove calls, a Conversion folder no batch lists, and a
    # fresh copy convert left. check_project's text says so; its code cells, yours, stay.
    copy = _copy_of_8_10(tmp_path)
    notebook = copy / "admin" / "check_project.ipynb"
    cells = notebooks.read_cells(notebook)
    mine = [(kind, text.replace('# project.register("mart.your_table")',
                                'project.register("mart.team_day")'))
            for kind, text in cells]
    notebooks.write_notebook(notebook, mine)
    _upgraded(copy, monkeypatch)
    after = notebooks.read_cells(notebook)
    assert after[1:] == mine[1:]
    assert after[0][1].startswith("# Check the Project\n\n")
    assert "a Conversion folder no batch lists" in after[0][1]
    # Since 8.12 (ticket 01) the text names a batch stopped before writing over files.
    assert "a batch whose convert stopped before writing over files" in after[0][1]
    assert ("- wrote the text of admin/check_project.ipynb again: project.check() names each "
            "file left behind" in _checklist(copy, STEP_8_11))


def test_8_11_writes_each_write_comment_as_8_10_wrote_it_again_and_leaves_one_you_changed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # A History table's WRITE line has a fourth answer since 8.11, "newest_version" (ticket
    # 03): the comment above it, as 8.10 wrote it, is written again naming it; the WRITE line
    # and every other line stay, and a comment you changed is left.
    copy = _copy_of_8_10(tmp_path, "intermediate")
    as_8_10 = copy / "references" / "mart__budget_overruns.py"
    yours = copy / "references" / "mart__job_day_facts.py"
    before = as_8_10.read_text(encoding="utf-8")
    yours.write_text(yours.read_text(encoding="utf-8").replace(
        '# How each write adds its rows: "append"', '# How each write adds rows: "append"'),
        encoding="utf-8")
    yours_before = yours.read_bytes()
    _upgraded(copy, monkeypatch)
    after = as_8_10.read_text(encoding="utf-8")
    assert "\n".join(toolbox_module("upgrade_tables").WRITE_COMMENT) in after
    assert '"newest_version"' not in before
    assert ([line for line in after.split("\n") if not line.startswith("#")]
            == [line for line in before.split("\n") if not line.startswith("#")])
    assert yours.read_bytes() == yours_before
    assert ("- wrote the comment above mart.budget_overruns's WRITE line in "
            "references/mart__budget_overruns.py again: it names \"newest_version\""
            in _checklist(copy, STEP_8_11))


def test_8_11_archives_a_finished_batchs_fresh_copies(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # Since 8.11 finishing a batch moves its fresh/ to admin/removed/ (ticket 07): one finished
    # before 8.11 is archived by 8.11's step, kept in admin/removed/. (An open batch's goes in
    # 8.12's step, below.)
    copy = _copy_of_8_10(tmp_path, "intermediate")
    convert = copy / "admin" / "workflows" / "convert"
    finished = convert / "finished" / "team_failures" / "fresh" / "references"
    finished.mkdir(parents=True)
    (finished / "mart__team_failures.py").write_text("# a fresh copy\n", encoding="utf-8")
    _upgraded(copy, monkeypatch)
    assert not (convert / "finished" / "team_failures" / "fresh").exists()
    archived = (copy / "admin" / "removed" / f"{NOW:%Y%m%d-%H%M%S}-upgrade_{STEP_8_11}"
                / "admin" / "workflows" / "convert" / "finished" / "team_failures" / "fresh"
                / "references" / "mart__team_failures.py")
    assert archived.read_text(encoding="utf-8") == "# a fresh copy\n"
    assert ("- archived admin/workflows/convert/finished/team_failures/fresh/references/"
            "mart__team_failures.py, a fresh copy that a batch finished before 8.11 kept, "
            "which nothing reads" in _checklist(copy, STEP_8_11))



def test_8_11_records_the_lineage_state_and_keeps_a_prod_copys_record_as_promote_wrote_it(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # A prod copy, mart.budget_overruns, promoted from mart.job_day_facts, as far as its
    # record reads: 8.11 writes the WRITE comment of both Table references again, and the
    # record follows each hash still as promote wrote it, so check() calls neither changed.
    upgrade_files = toolbox_module("upgrade_files")
    copy = _copy_of_8_10(tmp_path, "intermediate")
    monkeypatch.chdir(copy)
    reference = copy / "references" / "mart__budget_overruns.py"
    record = copy / "admin" / "workflows" / "promote" / "promoted.json"
    record.write_text(json.dumps({"mart.budget_overruns": {
        "dev": "mart.job_day_facts", "seeded": False, "files": {},
        "reference": upgrade_files.reference_hash(reference.read_text(encoding="utf-8")),
        "dev_code": upgrade_files.dev_code_hash(copy, "mart.job_day_facts")}}),
        encoding="utf-8")
    _upgraded(copy, monkeypatch)
    entry = json.loads(record.read_text(encoding="utf-8"))["mart.budget_overruns"]
    assert entry["reference"] == upgrade_files.reference_hash(
        reference.read_text(encoding="utf-8"))
    assert entry["dev_code"] == upgrade_files.dev_code_hash(copy, "mart.job_day_facts")
    assert "- recorded the Lineage state: " in _checklist(copy, STEP_8_11)


# --- 8.12: convert stops before it writes over a file ----------------------------------------


STEP_8_12 = "8.12"


def _copy_of_8_11(tmp_path: Path, name: str = "starter") -> Path:
    """An Example project as 8.11 left it, to upgrade."""
    copy = tmp_path / name
    shutil.copytree(UPGRADE_FROM / STEP_8_11 / name, copy)
    return copy


def _code_cells(path: Path) -> list[str]:
    return [text for kind, text in notebooks.read_cells(path) if kind == "code"]


def test_8_12_gives_the_convert_notebook_overwrite_keeping_each_name_you_gave(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # The names cell gains OVERWRITE = {}, each name given kept, and step 1 passes it.
    copy = _copy_of_8_11(tmp_path)
    path = copy / CONVERT_NOTEBOOK
    cells = notebooks.read_cells(path)
    cells = [(kind, text.replace("NAME = ''", "NAME = 'weekly'", 1)) for kind, text in cells]
    notebooks.write_notebook(path, cells)
    _upgraded(copy, monkeypatch)
    code = "\n".join(_code_cells(path))
    assert "NAME = 'weekly'" in code
    assert "\nOVERWRITE = {}  # while it is {}, step 1 stops" in code
    assert "rename=RENAME, staging=STAGING, overwrite=OVERWRITE)" in code
    assert f"- rewrote {CONVERT_NOTEBOOK.as_posix()}: " in _checklist(copy, STEP_8_12)


def test_8_12_archives_an_open_batchs_fresh_copies(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # convert writes no fresh copy since 8.12 (ticket 01), so 8.12's step archives an open
    # batch's too, kept in admin/removed/ (map Q23).
    copy = _copy_of_8_11(tmp_path, "intermediate")
    still_open = copy / "admin" / "workflows" / "convert" / "weekly" / "fresh" / "references"
    still_open.mkdir(parents=True)
    (still_open / "mart__weekly.py").write_text("# a fresh copy\n", encoding="utf-8")
    _upgraded(copy, monkeypatch)
    assert not still_open.parent.exists()
    archived = (copy / "admin" / "removed" / f"{NOW:%Y%m%d-%H%M%S}-upgrade_{STEP_8_12}"
                / "admin" / "workflows" / "convert" / "weekly" / "fresh" / "references"
                / "mart__weekly.py")
    assert archived.read_text(encoding="utf-8") == "# a fresh copy\n"
    assert ("- archived admin/workflows/convert/weekly/fresh/references/mart__weekly.py, a "
            "fresh copy a batch kept before 8.12, which nothing reads"
            in _checklist(copy, STEP_8_12))


def test_8_12_writes_check_projects_text_again_keeping_its_code_cells(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_11(tmp_path)
    path = copy / "admin" / "check_project.ipynb"
    before = _code_cells(path)
    _upgraded(copy, monkeypatch)
    [(kind, text), *_] = notebooks.read_cells(path)
    assert kind == "markdown"
    assert "a batch whose convert stopped before writing over files" in text
    assert "a fresh copy" not in text
    assert _code_cells(path) == before


def test_8_12_leaves_every_scheduled_run_file_where_it_is(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_11(tmp_path, "intermediate")
    runs = copy / "scheduled_runs"
    before = {path.relative_to(runs): path.read_bytes()
              for path in sorted(runs.rglob("*")) if path.is_file()}
    _upgraded(copy, monkeypatch)
    after = {path.relative_to(runs): path.read_bytes()
             for path in sorted(runs.rglob("*")) if path.is_file()}
    assert after == before


# The Run cell an 8.10 or 8.11 user wrote to get past "Object of type date is not JSON
# serializable" (ticket 08), as their report gave it.
JSON_DUMPS_WORKAROUND = '''\
# Run: temporarily serialize Python date/datetime values in run metadata.
import datetime
import json

original_dumps = json.dumps

def dumps_with_dates(obj, *args, **kwargs):
    def serialize(value):
        if isinstance(value, (datetime.date, datetime.datetime)):
            return value.isoformat()
        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")

    kwargs.setdefault("default", serialize)
    return original_dumps(obj, *args, **kwargs)

try:
    json.dumps = dumps_with_dates
    results = built.run(query, execute)
finally:
    json.dumps = original_dumps'''


def test_8_12_marks_a_scheduled_runs_json_dumps_workaround_keeping_it_where_it_is(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_11(tmp_path, "intermediate")
    runs = copy / "scheduled_runs"
    notebook = runs / "weekly_team" / "weekly_team.ipynb"
    cells = notebooks.read_cells(notebook)
    [run_cell] = [number for number, (kind, text) in enumerate(cells, 1)
                  if kind == "code" and "built.run(query, execute)" in text]
    notebooks.write_cell_text(notebook, run_cell, JSON_DUMPS_WORKAROUND)
    paths = sorted(path.relative_to(runs) for path in runs.rglob("*") if path.is_file())
    _upgraded(copy, monkeypatch)
    _, marked = notebooks.read_cells(notebook)[run_cell - 1]
    lines = marked.split("\n")
    # The first line setting json.dumps is marked, at its indent; the rest is as written.
    at = lines.index("    json.dumps = dumps_with_dates")
    assert lines[at - 1].startswith("    # UPGRADE 8.12: take out this json.dumps patch")
    assert "keep just results = built.run(query, execute)" in lines[at - 1]
    unmarked = [line for line in lines if "UPGRADE" not in line]
    assert unmarked == JSON_DUMPS_WORKAROUND.split("\n")
    assert (f"scheduled_runs/weekly_team/weekly_team.ipynb, cell {run_cell}, line {at}: take "
            "out this json.dumps patch") in _checklist(copy, STEP_8_12)
    assert sorted(path.relative_to(runs) for path in runs.rglob("*") if path.is_file()) == paths


# --- 8.13: the catch-up loop and the Run log -------------------------------------------------


STEP_8_13 = "8.13"
RUN_LOGS_NOTEBOOK = Path("admin") / "run_logs.ipynb"
SCHEDULED_RUNS_NOTEBOOK = Path("admin") / "scheduled_runs.ipynb"
SCHEDULED_RUN_TEMPLATE = Path("admin") / "templates" / "scheduled_run.py"
# The OVERWRITE 8.13 takes in place of overwrite=True (ticket 03): every file overwritten.
OVERWRITE_TO_USE = 'OVERWRITE = {"all_files": "overwrite"}'


def _copy_of_8_12(tmp_path: Path, name: str = "starter") -> Path:
    """An Example project as 8.12 left it, to upgrade."""
    copy = tmp_path / name
    shutil.copytree(UPGRADE_FROM / STEP_8_12 / name, copy)
    return copy


def test_8_13_adds_admin_run_logs_notebook(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_12(tmp_path)
    assert not (copy / RUN_LOGS_NOTEBOOK).exists()
    _upgraded(copy, monkeypatch)
    assert (notebooks.read_cells(copy / RUN_LOGS_NOTEBOOK)
            == upgrade_notebooks.admin_notebook_cells("run_logs"))


def test_8_13_leaves_a_run_logs_notebook_you_made(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_12(tmp_path)
    notebooks.write_notebook(copy / RUN_LOGS_NOTEBOOK, [("code", "# my own")])
    _upgraded(copy, monkeypatch)
    assert notebooks.read_cells(copy / RUN_LOGS_NOTEBOOK) == [("code", "# my own")]


def test_8_13_writes_the_scheduled_run_template_as_8_12_wrote_it_again(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    templates = toolbox_module("upgrade_templates").TEMPLATES
    copy = _copy_of_8_12(tmp_path)
    _upgraded(copy, monkeypatch)
    assert ((copy / SCHEDULED_RUN_TEMPLATE).read_text(encoding="utf-8")
            == templates["scheduled_run"])


def test_8_13_marks_a_scheduled_run_template_you_changed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_12(tmp_path)
    path = copy / SCHEDULED_RUN_TEMPLATE
    path.write_text(path.read_text(encoding="utf-8") + "# mine\n", encoding="utf-8")
    _upgraded(copy, monkeypatch)
    text = path.read_text(encoding="utf-8")
    assert text.startswith(f"# UPGRADE {STEP_8_13}: ")
    assert text.endswith("# mine\n")
    assert SCHEDULED_RUN_TEMPLATE.as_posix() in _checklist(copy, STEP_8_13)


def test_8_13_writes_scheduled_runs_text_again_keeping_its_code_cells(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # Its first cell names a run's project.build_run(...) call in place of its Build cell.
    copy = _copy_of_8_12(tmp_path)
    path = copy / SCHEDULED_RUNS_NOTEBOOK
    before = _code_cells(path)
    _upgraded(copy, monkeypatch)
    [(kind, text), *_] = notebooks.read_cells(path)
    assert kind == "markdown"
    assert "as its project.build_run(...) call does, as of today" in text
    assert "Build cell" not in text
    assert _code_cells(path) == before


def test_8_13_leaves_every_scheduled_run_file_as_it_was(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # A Scheduled run made before 8.13 keeps its Build and Run cells, and its Hive's header:
    # the loop is in new ones (map Notes).
    copy = _copy_of_8_12(tmp_path, "intermediate")
    runs = copy / "scheduled_runs"
    before = {path.relative_to(runs): path.read_bytes()
              for path in sorted(runs.rglob("*")) if path.is_file()}
    _upgraded(copy, monkeypatch)
    after = {path.relative_to(runs): path.read_bytes()
             for path in sorted(runs.rglob("*")) if path.is_file()}
    assert after == before
    assert (copy / "admin" / f"upgrade_{STEP_8_13}.md").is_file()


def test_8_13_marks_overwrite_true_in_the_convert_notebook_with_the_overwrite_to_use(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    # 8.13 refuses overwrite=True (ticket 03): its line kept, marked with what to write.
    copy = _copy_of_8_12(tmp_path)
    path = copy / CONVERT_NOTEBOOK
    cells = notebooks.read_cells(path)
    [names_cell] = [number for number, (kind, text) in enumerate(cells, 1)
                    if kind == "code" and "\nOVERWRITE = {}" in text]
    _, text = cells[names_cell - 1]
    given = re.sub(r"(?m)^OVERWRITE = \{\}.*$", "OVERWRITE = True", text)
    notebooks.write_cell_text(path, names_cell, given)
    _upgraded(copy, monkeypatch)
    _, marked = notebooks.read_cells(path)[names_cell - 1]
    lines = marked.split("\n")
    overwrite_line = lines.index("OVERWRITE = True")
    assert lines[overwrite_line - 1].startswith(f"# UPGRADE {STEP_8_13}: ")
    assert OVERWRITE_TO_USE in lines[overwrite_line - 1]
    assert [line for line in lines if "UPGRADE" not in line] == given.split("\n")
    assert (f"{CONVERT_NOTEBOOK.as_posix()}, cell {names_cell}, line {overwrite_line}: "
            in _checklist(copy, STEP_8_13))
    assert OVERWRITE_TO_USE in _checklist(copy, STEP_8_13)


def test_8_13_leaves_a_convert_notebook_with_no_overwrite_true_unmarked(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_12(tmp_path)
    path = copy / CONVERT_NOTEBOOK
    before = path.read_bytes()
    _upgraded(copy, monkeypatch)
    assert path.read_bytes() == before
    assert CONVERT_NOTEBOOK.as_posix() not in _checklist(copy, STEP_8_13)


# --- 9: the tables of a Project after the steps through 8.13 ---------------------------------


DAILY_RUNS = Path("tables/mart__daily_job_runs/mart__daily_job_runs.ipynb")
DATABASE_IMPORTS = [
    ("from references import ops", "ops"),
    ("from references import ops as src", "src"),
    ("import references.ops", "references.ops"),
]
RUNS_FILE = Path("tables/mart/daily_job_runs.py")
PROJECT_MODULES = ("tables", "references", "building_blocks", "warehouse")


@pytest.fixture
def starter_at_8_13(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> Path:
    copy = _copy_of_8_12(tmp_path)
    _upgraded(copy, monkeypatch)
    assert upgrades.project_version(copy) == "8.13"
    return copy


def _run_to_9(copy: Path) -> upgrades.Upgrade:
    """Run the new step by itself. Only project.upgrade() records a completed version."""
    archive = copy / "admin/removed/upgrade_9.0"

    def nothing_to_add(root: Path) -> list[str]:
        return []

    step = upgrades.Upgrade(copy, "9.0", archive, nothing_to_add)
    with project_on_the_path(copy, PROJECT_MODULES):
        upgrades.to_9(step)
    assert upgrades.project_version(copy) == "8.13"
    return step


def test_to_9_carries_the_source_its_aliases_and_the_saved_tables_logic(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    source = Path("references/ops__job_runs.py")
    saved = Path("references/mart__daily_job_runs.py")
    block = Path("building_blocks/runs_per_job.py")
    export = DAILY_RUNS.with_suffix(".hql")
    export_bytes = (copy / export).read_bytes().rstrip() + b"\r\n-- kept verbatim\r\n"
    (copy / export).write_bytes(export_bytes)
    paths = (source, saved, DAILY_RUNS, block, export)
    originals = {path: (copy / path).read_bytes() for path in paths}
    logic = _code_cells(copy / DAILY_RUNS)[1]
    functions = logic[logic.index("def create()"):].rstrip()

    step = _run_to_9(copy)

    for path in originals:
        assert (step.archive / path).read_bytes() == originals[path]
    for path in (source, saved, DAILY_RUNS):
        assert not (copy / path).exists()
    assert (copy / RUNS_FILE.with_suffix(".hql")).read_bytes() == export_bytes
    assert step.changed
    code = (copy / RUNS_FILE).read_text(encoding="utf-8")
    description = ast.get_docstring(ast.parse(code))
    assert description and description.startswith("mart.daily_job_runs - one row per job")
    assert functions in code
    assert code.index("SavedTable(") < code.index("KIND =") < code.index(functions)
    with project_on_the_path(copy, PROJECT_MODULES):
        from tables.ops.job_runs import job_runs
        from tables.mart.daily_job_runs import daily_job_runs

        opened = project.Project(copy)
        assert opened.table("ops.job_runs") is job_runs
        assert isinstance(job_runs, Table) and not isinstance(job_runs, SavedTable)
        assert opened.table("mart.daily_job_runs") is daily_job_runs
        assert isinstance(daily_job_runs, SavedTable)
        hive = daily_job_runs.hive()
        assert "CREATE EXTERNAL TABLE IF NOT EXISTS mart.daily_job_runs" in hive
        assert "INSERT OVERWRITE TABLE mart.daily_job_runs PARTITION(dt)" in hive
        assert "SUM(job_runs.duration_mins)" in hive
        assert "job_runs.status = 'FAILED'" in hive
        assert "FROM mart.daily_job_runs" in opened.table("mart.team_day").hive()


def test_to_9_carries_only_the_other_cells_needed_by_the_logic(starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    notebook = copy / DAILY_RUNS
    cells = notebooks.read_cells(notebook)
    helper = "def report_day() -> str:\n    return chosen_day  # the day I picked"
    unused = 'from pathlib import Path\nPath("unused_cell_ran").touch()'
    for number, (kind, text) in enumerate(cells):
        if text.startswith("# logic"):
            logic = text.replace("import job_runs", "import job_runs as runs")
            logic = logic.replace('equals(job_runs.dt, "2026-09-24")',
                                  "equals(runs.dt, report_day())")
            cells[number:number + 1] = [
                ("code", 'chosen_day = "2026-09-25"'), ("code", unused),
                ("code", helper), (kind, logic),
                ("code", 'chosen_day = query("a trial after the logic")')]
            break
    notebooks.write_notebook(notebook, cells)
    original = notebook.read_bytes()
    # A call to any of the Project's warehouse functions leaves evidence even if caught.
    (copy / "warehouse.py").write_text(
        'from pathlib import Path\n\ndef connect(*args):\n'
        '    Path("warehouse_called").touch()\n\nquery = execute = connect\n', encoding="utf-8")

    step = _run_to_9(copy)

    assert (step.archive / DAILY_RUNS).read_bytes() == original
    code = (copy / RUNS_FILE).read_text(encoding="utf-8")
    assert helper in code
    assert "unused_cell_ran" not in code
    assert "a trial after the logic" not in code
    with project_on_the_path(copy, PROJECT_MODULES):
        from tables.mart.daily_job_runs import daily_job_runs

        assert "job_runs.dt = '2026-09-25'" in daily_job_runs.hive()
    assert not (copy / "unused_cell_ran").exists()
    assert not (copy / "warehouse_called").exists()


@pytest.mark.parametrize("change", [
    'days.append("2026-09-25")',
    'days[-1] = "2026-09-25"',
    'days += ["2026-09-25"]',
    'if use_today:\n    days = ["2026-09-25"]',
])
def test_to_9_refuses_a_partial_helper_value_before_writing(
        starter_at_8_13: Path, change: str) -> None:
    copy = starter_at_8_13
    notebook = copy / DAILY_RUNS
    cells = notebooks.read_cells(notebook)
    for number, (kind, text) in enumerate(cells):
        if text.startswith("# logic"):
            logic = text.replace('"2026-09-24"', "days[-1]")
            cells[number:number + 1] = [
                ("code", 'days = ["2026-09-24"]'), ("code", change), (kind, logic)]
            break
    notebooks.write_notebook(notebook, cells)
    before = tree_state(copy)
    with pytest.raises(ValueError) as stopped:
        _run_to_9(copy)
    assert DAILY_RUNS.name in str(stopped.value)
    assert "days" in str(stopped.value)
    assert tree_state(copy) == before


def test_to_9_keeps_a_function_defined_after_the_logic(starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    notebook = copy / DAILY_RUNS
    cells = notebooks.read_cells(notebook)
    for number, (kind, text) in enumerate(cells):
        if text.startswith("# logic"):
            logic = text.replace("may_exist=True)", "may_exist=allow_existing())")
            cells[number] = (kind, logic)
    cells.append(("code", "def allow_existing() -> bool:\n    return True"))
    notebooks.write_notebook(notebook, cells)

    _run_to_9(copy)

    with project_on_the_path(copy, PROJECT_MODULES):
        from tables.mart.daily_job_runs import daily_job_runs

        hive = daily_job_runs.hive()
        assert "CREATE EXTERNAL TABLE IF NOT EXISTS mart.daily_job_runs" in hive


def test_to_9_keeps_a_script_tag_imported_with_the_table_as_an_editable_decision(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    reference = copy / "references/mart__daily_job_runs.py"
    with reference.open("a", encoding="utf-8") as file:
        file.write("\nTAGS = {\n    \"RUN_DAY\": \"'2026-09-24'\",\n}\n")
    notebook = copy / DAILY_RUNS
    cells = notebooks.read_cells(notebook)
    for number, (kind, text) in enumerate(cells):
        if text.startswith("# logic"):
            logic = text.replace("import daily_job_runs", "import TAGS, daily_job_runs")
            logic = logic.replace("equals, statement,", "equals, script_tag, statement,")
            logic = logic.replace('"2026-09-24"', 'script_tag(TAGS["RUN_DAY"])')
            cells[number] = (kind, logic)
    notebooks.write_notebook(notebook, cells)

    _run_to_9(copy)

    opened = project.Project(copy)
    with project_on_the_path(copy, PROJECT_MODULES):
        assert "job_runs.dt = '2026-09-24'" in opened.table("mart.daily_job_runs").hive()
    opened.write_decision("mart.daily_job_runs", "RUN_DAY", "'2026-10-01 00:00:00'")
    with project_on_the_path(copy, PROJECT_MODULES):
        hive = opened.table("mart.daily_job_runs").hive()
        assert "job_runs.dt = '2026-10-01 00:00:00'" in hive


def test_to_9_keeps_the_in_use_projects_databases_history_and_late_run_value(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = shutil.copytree(ROOT / "tests/in_use/8.10", tmp_path / "in_use")
    _upgraded(copy, monkeypatch)
    runs = copy / "scheduled_runs"
    paths = [path for path in runs.rglob("*") if path.is_file()]
    state = copy / "admin/lineage/lineage_state.csv"
    history = state.read_bytes()
    seed = Path("references/mart_dev__daily_failures.py")
    original = (copy / seed).read_bytes()
    assert b"SEED =" in original
    # Make the Run value give a different answer each day, with no warehouse.
    block = copy / "building_blocks/run_values.py"
    text = block.read_text(encoding="utf-8")
    block.write_text(text.replace("return latest_partition(job_runs.dt, query)",
                                  "from sqlglot_composer import today\n    return today()"),
                     encoding="utf-8")

    step = _run_to_9(copy)

    assert paths and all(path.is_file() for path in paths)
    assert state.read_bytes().startswith(history)
    assert (step.archive / seed).read_bytes() == original
    with project_on_the_path(copy, PROJECT_MODULES):
        from tables.mart_dev.daily_failures import KIND, WRITE, daily_failures
        from tables.mart_dev.period_runs import period_runs

        assert KIND == "history" and WRITE == "replace_partition"
        saved = (copy / "tables/mart_dev/daily_failures.py").read_text(encoding="utf-8")
        assert "SEED =" not in saved
        promoted = (copy / "tables/mart/jobs_per_team.py").read_text(encoding="utf-8")
        assert "location= and SEED" not in promoted
        assert "from references." not in promoted
        assert "FROM ops.job_runs AS r" in daily_failures.hive()
        opened = project.Project(copy)
        for name in ("mart.jobs_per_team", "mart_dev.jobs_per_team"):
            assert f"INSERT OVERWRITE TABLE {name}" in opened.table(name).hive()
        period = (copy / "tables/mart_dev/period_runs.py").read_text(encoding="utf-8")
        assert "PERIOD_END = run_value(period_end)" in period
        monkeypatch.chdir(runs / "period_close")
        for day in ("2026-09-24", "2026-09-25"):
            with run_log().day(day):
                assert f"job_runs.dt <= '{day}'" in period_runs.hive()


@pytest.mark.parametrize("destination", [
    "tables/ops/job_runs.py", "tables/mart/team_day.hql",
    "admin/removed/upgrade_9.0/references/ops__job_runs.py",
])
def test_to_9_refuses_a_collision_before_changing_any_file(
        starter_at_8_13: Path, destination: str) -> None:
    copy = starter_at_8_13
    existing = copy / destination
    existing.parent.mkdir(parents=True, exist_ok=True)
    existing.write_bytes(b"# my own file\r\n")
    before = tree_state(copy)
    with pytest.raises(ValueError, match=re.escape(existing.name)):
        _run_to_9(copy)
    assert tree_state(copy) == before


def test_to_9_restores_the_in_use_project_when_an_original_file_cannot_be_removed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = shutil.copytree(ROOT / "tests/in_use/8.10", tmp_path / "in_use")
    _upgraded(copy, monkeypatch)
    before = tree_state(copy)
    unlink = Path.unlink
    originals = 0

    def refuse_one_removal(path: Path, missing_ok: bool = False) -> None:
        nonlocal originals
        if path.is_relative_to(copy) and path.relative_to(copy).as_posix() in before:
            originals += 1
            if originals == 20:
                raise PermissionError("file still open")
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", refuse_one_removal)
    with pytest.raises(PermissionError, match="file still open"):
        _run_to_9(copy)
    assert tree_state(copy) == before


@pytest.mark.parametrize("future", ["", "from __future__ import annotations\n"])
def test_to_9_keeps_the_logic_cells_table_type_and_future_import_first(
        starter_at_8_13: Path, future: str) -> None:
    copy = starter_at_8_13
    notebook = copy / DAILY_RUNS
    cells = notebooks.read_cells(notebook)
    for number, (kind, text) in enumerate(cells):
        if text.startswith("# logic"):
            extra = (future + "from sqlglot_composer import Table\n\n"
                     "def identity(table: Table) -> Table:\n    return table\n\n")
            cells[number] = (kind, text.replace("# logic\n", "# logic\n" + extra))
    notebooks.write_notebook(notebook, cells)

    _run_to_9(copy)

    with project_on_the_path(copy, PROJECT_MODULES):
        from tables.mart.daily_job_runs import daily_job_runs, identity

        assert identity(daily_job_runs) is daily_job_runs


def test_to_9_refuses_an_import_named_for_the_destination_before_writing(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    notebook = copy / DAILY_RUNS
    cells = notebooks.read_cells(notebook)
    for number, (kind, text) in enumerate(cells):
        if text.startswith("# logic"):
            logic = text.replace("(daily_job_runs", "(output")
            logic = logic.replace("import daily_job_runs", "import daily_job_runs as output")
            logic = logic.replace("import job_runs", "import job_runs as daily_job_runs")
            logic = logic.replace("equals(job_runs.dt", "equals(daily_job_runs.dt")
            cells[number] = (kind, logic)
    notebooks.write_notebook(notebook, cells)
    before = tree_state(copy)
    with pytest.raises(ValueError) as stopped:
        _run_to_9(copy)
    assert "mart.daily_job_runs" in str(stopped.value)
    assert "import daily_job_runs as other_name" in str(stopped.value)
    assert tree_state(copy) == before


@pytest.mark.parametrize("indirect", [False, True])
def test_to_9_refuses_a_building_block_import_cycle_before_writing(
        starter_at_8_13: Path, indirect: bool) -> None:
    copy = starter_at_8_13
    block = copy / "building_blocks/runs_per_job.py"
    statement = "from references.mart__daily_job_runs import daily_job_runs"
    if indirect:
        block.with_name("daily.py").write_text(statement, encoding="utf-8")
        statement = "from building_blocks.daily import daily_job_runs"
    text = block.read_text(encoding="utf-8")
    block.write_text(text + "\n" + statement + "\n", encoding="utf-8")
    before = tree_state(copy)
    with pytest.raises(ValueError) as stopped:
        _run_to_9(copy)
    assert "mart.daily_job_runs" in str(stopped.value)
    assert "runs_per_job" in str(stopped.value)
    assert tree_state(copy) == before


def test_to_9_keeps_the_tables_exported_by_a_database_star_import(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    database = copy / "references/ops.py"
    # A newly added reference might not be listed in the Database yet.
    text = database.read_text(encoding="utf-8")
    database.write_text(text.replace('["job_runs", "jobs", "run_alerts"]',
                                     '["job_runs", "jobs"]'), encoding="utf-8")
    block = copy / "building_blocks/reads_jobs.py"
    block.write_text("from references.ops import *\n", encoding="utf-8")

    _run_to_9(copy)

    with project_on_the_path(copy, PROJECT_MODULES):
        from building_blocks import reads_jobs
        from tables.ops.jobs import jobs
        from tables.ops.job_runs import job_runs

        assert reads_jobs.jobs is jobs
        assert reads_jobs.job_runs is job_runs
        assert not hasattr(reads_jobs, "run_alerts")


def test_to_9_keeps_a_whole_reference_import_distinct_from_a_parameter(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    block = copy / "building_blocks/reads_jobs.py"
    block.write_text("import references.ops__jobs\nfrom sqlglot_composer import Table\n\n"
                     "def read_jobs(ops__jobs: str) -> tuple[Table, str]:\n"
                     "    return references.ops__jobs.jobs, ops__jobs\n", encoding="utf-8")

    _run_to_9(copy)

    with project_on_the_path(copy, PROJECT_MODULES):
        from building_blocks.reads_jobs import read_jobs
        from tables.ops.jobs import jobs

        source, value = read_jobs("today")
        assert source is jobs and value == "today"


def test_to_9_refuses_an_ambiguous_database_name_before_rewriting_a_local_name(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    block = copy / "building_blocks/reads_jobs.py"
    block.write_text("from references import ops\n\njobs = ops.jobs\n\n"
                     "def helper(ops: object) -> object:\n    return ops.jobs\n",
                     encoding="utf-8")
    before = tree_state(copy)
    with pytest.raises(ValueError, match="ops names both"):
        _run_to_9(copy)
    assert tree_state(copy) == before


@pytest.mark.parametrize(("statement", "database"), DATABASE_IMPORTS)
def test_to_9_keeps_the_table_distinct_from_a_parameter_and_a_loop_variable(
        starter_at_8_13: Path, statement: str, database: str) -> None:
    copy = starter_at_8_13
    block = copy / "building_blocks/reads_jobs.py"
    block.write_text(f"{statement}\nfrom sqlglot_composer import Table\n\n"
                     "def join_jobs(jobs: str) -> list[tuple[Table, str, Table, str]]:\n"
                     f"    return [({database}.jobs, jobs, {database}.job_runs, job_runs)\n"
                     "            for job_runs in ['first']]\n", encoding="utf-8")

    _run_to_9(copy)

    with project_on_the_path(copy, PROJECT_MODULES):
        from building_blocks.reads_jobs import join_jobs
        from tables.ops.jobs import jobs
        from tables.ops.job_runs import job_runs

        [(source, argument, runs, item)] = join_jobs("today")
        assert source is jobs and argument == "today"
        assert runs is job_runs and item == "first"


@pytest.mark.parametrize(("statement", "database"), DATABASE_IMPORTS)
def test_to_9_refuses_a_database_read_without_a_table_name_before_writing(
        starter_at_8_13: Path, statement: str, database: str) -> None:
    copy = starter_at_8_13
    block = copy / "building_blocks/reads_jobs.py"
    block.write_text(f"{statement}\n\n"
                     "def get_table() -> object:\n"
                     f"    return getattr({database}, 'jobs')\n", encoding="utf-8")
    before = tree_state(copy)
    with pytest.raises(ValueError) as stopped:
        _run_to_9(copy)
    message = str(stopped.value)
    assert "building_blocks/reads_jobs.py" in message
    assert f"{database}.jobs" in message
    assert tree_state(copy) == before


# --- 9: the admin folder of a Project at 8.13 -------------------------------------------------


def test_to_9_can_run_from_the_old_upgrade_notebook(
        starter_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = starter_at_8_13
    notebook = Path("admin/workflows/upgrade/upgrade.ipynb")
    original = (copy / notebook).read_bytes()
    monkeypatch.chdir((copy / notebook).parent)

    step = _run_to_9(copy)

    assert Path.cwd() == (copy / notebook).parent
    assert not (copy / notebook).exists()
    assert (step.archive / notebook).read_bytes() == original
    assert (copy / "admin/workbench.ipynb").is_file()


def test_to_9_archives_the_old_admin_files_even_when_edited(starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    admin = copy / "admin"
    for notebook in (Path("admin/check_project.ipynb"), CONVERT_NOTEBOOK, RUN_LOGS_NOTEBOOK):
        notebooks.write_cell_text(copy / notebook, 1, "# My notes on this notebook")
    with (copy / SCHEDULED_RUN_TEMPLATE).open("ab") as template:
        template.write(b"\r\n# My connection settings\r\n")
    originals = [*admin.glob("*.ipynb"), *admin.glob("templates/*.py"),
                 *admin.glob("workflows/*/*.ipynb"), admin / "registry.csv",
                 admin / "sent.csv", admin / "admin_log.md",
                 copy / "references/ops.py", copy / "references/mart.py"]
    before = {path.relative_to(copy): path.read_bytes() for path in originals}
    earlier = tree_state(admin / "removed")
    assert earlier

    step = _run_to_9(copy)

    replaced = {RUN_LOGS_NOTEBOOK, SCHEDULED_RUN_TEMPLATE,
                Path("admin/templates/saved_table.py"),
                Path("admin/templates/building_block.py")}
    checklist = step.checklist("8.13", str(NOW))
    for path in replaced:
        assert f"archived {path.as_posix()}, then replaced it" in checklist
        assert f"added {path.as_posix()}" not in checklist
    assert "added admin/workbench.ipynb" in checklist
    for path, content in before.items():
        assert (step.archive / path).read_bytes() == content
        if path not in replaced:
            assert not (copy / path).exists(), path
    assert earlier.items() <= tree_state(admin / "removed").items()


def test_to_9_keeps_user_files_and_existing_new_notebooks_without_using_the_warehouse(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    admin = copy / "admin"
    warehouse = copy / "warehouse.py"
    warehouse.write_bytes(b'raise AssertionError("Upgrade imported warehouse")\r\n')
    for name in ("my_notes", "workbench", "onboarding"):
        notebooks.write_notebook(admin / f"{name}.ipynb", [("markdown", "# My notes")])
    custom = [admin / "templates/mine.py", copy / "references/helpers.py",
              copy / DAILY_RUNS.parent / "notes.py",
              copy / "tables/my__notes/lineage/page.html"]
    for path in custom:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"# Mine\r\n")
    paths = [warehouse, admin / "databases.py", admin / "my_notes.ipynb",
             admin / "workbench.ipynb", admin / "onboarding.ipynb", *custom]
    before = {path: path.read_bytes() for path in paths}

    _run_to_9(copy)

    assert {path: path.read_bytes() for path in paths} == before
    assert (admin / "log.csv").is_file()


def test_a_recording_before_the_upgrade_says_what_records_a_table_gone(
        starter_at_8_13: Path) -> None:
    [*_, reference] = sorted((starter_at_8_13 / "references").glob("*__*.py"))
    table = reference.stem.replace("__", ".")
    record_lineage_state(starter_at_8_13, "by hand")
    reference.unlink()

    said = record_lineage_state(starter_at_8_13, "by hand")

    [line] = [line for line in said if f"{table} isn't in the Project" in line]
    assert "run project.upgrade(), which records it as removed" in line


def test_to_9_moves_a_builder_page_out_of_admin_and_keeps_it(starter_at_8_13: Path) -> None:
    builder = starter_at_8_13 / "admin/builder.html"
    older = b"<title>An older builder</title>\r\n"
    builder.write_bytes(older)

    step = _run_to_9(starter_at_8_13)

    assert not builder.exists()
    assert (step.archive / "admin/builder.html").read_bytes() == older
    assert "admin/builder.html" in step.checklist("8.13", str(NOW))


def test_an_upgrade_of_a_project_at_9_moves_its_builder_page_to_removed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "at_9"
    root.mkdir()
    monkeypatch.chdir(root)
    project.start()
    page = {"builder.html": b"The page", "builder_files/toolbox.js": b"// the Toolbox",
            "builder_files/pyodide.js": b"// Python for the page"}
    for name, data in page.items():
        path = root / "admin" / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    drawing = root / "tables/mart_dev/slow.drawing.json"
    drawing.parent.mkdir(parents=True)
    drawing.write_bytes(b"its steps")

    said = str(project.upgrade())

    assert not drawing.exists()
    [moved] = (root / "admin/removed").glob("*/tables/mart_dev/slow.drawing.json")
    assert moved.read_bytes() == b"its steps"
    assert "tables/mart_dev/slow.drawing.json" in said
    assert "admin/builder.html" in said and "SQLBuilder()" in said
    assert not (root / "admin/builder.html").exists()
    assert not (root / "admin/builder_files").exists()
    kept = [path.read_bytes() for path in (root / "admin/removed").rglob("*") if path.is_file()]
    assert set(page.values()) <= set(kept)
    before = tree_state(root)
    project.upgrade()
    assert tree_state(root) == before


def test_an_upgrade_of_a_project_at_9_moves_drawings_with_no_page_beside_them(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "at_9"
    root.mkdir()
    monkeypatch.chdir(root)
    project.start()
    drawing = root / "tables/mart_dev/slow.drawing.json"
    drawing.parent.mkdir(parents=True)
    drawing.write_bytes(b"its steps")

    said = str(project.upgrade())

    assert not drawing.exists()
    assert "tables/mart_dev/slow.drawing.json" in said and "builder.html" not in said


@pytest.fixture
def intermediate_at_8_13(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> Path:
    copy = _copy_of_8_12(tmp_path, "intermediate")
    _upgraded(copy, monkeypatch)
    return copy


def test_to_9_archives_only_the_workflow_inputs_named_in_a_batch(
        intermediate_at_8_13: Path) -> None:
    copy = intermediate_at_8_13
    folder = CONVERT_NOTEBOOK.parent
    inputs = [folder / "job_hours.xlsx", folder / "team_failures.hql"]
    before = {path: (copy / path).read_bytes() for path in inputs}
    mine = [folder / "team_failures.xlsx", folder / "job_hours.hql"]
    for path in mine:
        (copy / path).write_bytes(b"An unrelated file")

    step = _run_to_9(copy)

    for path, content in before.items():
        assert (step.archive / path).read_bytes() == content
        assert not (copy / path).exists()
    for path in mine:
        assert (copy / path).read_bytes() == b"An unrelated file"


def test_to_9_archives_a_named_sql_input_and_leaves_other_files(starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    folder = CONVERT_NOTEBOOK.parent
    script = folder / "daily.sql"
    (copy / script).write_bytes(b"SELECT 1;\r\n")
    batch = copy / folder / "daily"
    batch.mkdir()
    (batch / "batch.md").write_text(
        f"# Batch daily\n\n1 script, each read where it is: {script.as_posix()}. "
        "Each table they write is a Saved table.\n\n## Tables\n\n"
        f"{folder.as_posix()}/notes.sql. My notes.\n", encoding="utf-8")
    for name in ("daily.sql.bak", "notes.sql"):
        (copy / folder / name).write_bytes(b"Mine")

    step = _run_to_9(copy)

    assert (step.archive / script).read_bytes() == b"SELECT 1;\r\n"
    assert not (copy / script).exists()
    assert (copy / folder / "daily.sql.bak").read_bytes() == b"Mine"
    assert (copy / folder / "notes.sql").read_bytes() == b"Mine"


def _check_edited_notebook(original: Path, notebook: Path) -> None:
    """Keep the notebook except for imports, loads and marks in these six-cell runs."""
    before = json.loads(original.read_text(encoding="utf-8"))
    after = json.loads(notebook.read_text(encoding="utf-8"))
    for number in (3, 4, 5, 6):
        cell = before["cells"][number - 1]
        old = "".join(cell["source"]).splitlines()
        cell["source"] = after["cells"][number - 1]["source"]
        new = "".join(cell["source"]).splitlines()
        if number in (5, 6):  # Build and Run
            kept = [line for line in new if not line.lstrip().startswith("# UPGRADE 9.0:")]
            assert kept == old
        else:  # Setup and scheduled
            remaining = iter(new)
            for line in old:
                if line.startswith("from references.") or "import Statement, project" in line:
                    continue
                if "project.load(" in line and not line.lstrip().startswith("#"):
                    continue
                assert line in remaining, line
    assert after == before
    code = ast.parse(_code(notebook))
    assert "tables." in ast.unparse(code)
    assert "project.load" not in [ast.unparse(node.func) for node in ast.walk(code)
                                  if isinstance(node, ast.Call)]


def _check_scheduled_files(copy: Path, before: dict[str, str], archive: Path) -> None:
    """Only a notebook's bytes may change here, with the exact original kept in the archive."""
    after = tree_state(copy / "scheduled_runs")
    assert after.keys() == before.keys()
    archived = tree_state(archive / "scheduled_runs")
    for path, digest in before.items():
        if after[path] != digest:
            assert path.endswith(".ipynb")
            assert archived[path] == digest
            _check_edited_notebook(archive / "scheduled_runs" / path,
                                   copy / "scheduled_runs" / path)


def test_to_9_installs_the_current_start_files_and_can_collate_run_logs(
        intermediate_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = intermediate_at_8_13
    monkeypatch.chdir(copy / "scheduled_runs/weekly_team")
    with run_log().day("2026-10-24"):
        pass
    runs = tree_state(copy / "scheduled_runs")
    fresh = copy.parent / "fresh"
    fresh.mkdir()
    monkeypatch.chdir(fresh)
    project.start()
    monkeypatch.chdir(copy)

    step = _run_to_9(copy)

    _check_scheduled_files(copy, runs, step.archive)
    for relative in ("workbench.ipynb", "onboarding.ipynb", "run_logs.ipynb",
                     "templates/saved_table.py", "templates/scheduled_run.py",
                     "templates/building_block.py"):
        expected = (fresh / "admin" / relative).read_bytes()
        assert (copy / "admin" / relative).read_bytes() == expected, relative
    before = tree_state(copy)
    project.start()
    assert tree_state(copy) == before
    run_admin_notebook(copy / RUN_LOGS_NOTEBOOK)
    with (copy / "admin/run_log.csv").open(encoding="utf-8", newline="") as log:
        [attempt] = csv.DictReader(log)
    assert attempt["scheduled_run"] == "weekly_team"
    assert attempt["run_day"] == "2026-10-24"
    assert attempt["result"] == "ok"


def _log_of_9(copy: Path) -> list[dict[str, str]]:
    with (copy / "admin/log.csv").open(encoding="utf-8", newline="") as log:
        rows = csv.DictReader(log, strict=True)
        assert rows.fieldnames == ["when", "kind", "table", "what"]
        return list(rows)


def test_to_9_archives_workflows_batches_and_table_outputs_and_carries_hivevars(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = shutil.copytree(ROOT / "tests/in_use/8.10", tmp_path / "in_use")
    _upgraded(copy, monkeypatch)
    workflows = copy / "admin/workflows"
    assert (workflows / "convert/finished/daily_failures/scripts/hive.hql").is_file()
    assert (workflows / "convert/team_day/written.json").is_file()
    assert (workflows / "promote/promoted.json").is_file()
    old_table = Path("tables/mart_dev__day_report")
    hivevars = old_table / "mart_dev__day_report.hivevars"
    values = (copy / hivevars).read_bytes()
    page = copy / old_table / "lineage/20260925-143000-mart_dev__day_report.html"
    page.parent.mkdir(exist_ok=True)
    page.write_bytes(b"<title>day_report</title>\r\n")
    conversions = list((copy / "tables").glob("*/conversion/**/*"))
    assert conversions
    originals = [*workflows.rglob("*"), *conversions, page, copy / hivevars]
    before = {path.relative_to(copy): path.read_bytes() for path in originals if path.is_file()}
    runs = tree_state(copy / "scheduled_runs")
    lineage = tree_state(copy / "admin/lineage")

    step = _run_to_9(copy)

    _check_scheduled_files(copy, runs, step.archive)
    assert tree_state(copy / "admin/lineage") == lineage
    assert (copy / "tables/mart_dev/day_report.hivevars").read_bytes() == values
    for path, content in before.items():
        assert (step.archive / path).read_bytes() == content
        assert not (copy / path).exists(), path


def test_to_9_archives_exported_lineage_and_leaves_user_notes(starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    folder = DAILY_RUNS.parent / "lineage"
    (copy / folder).mkdir(exist_ok=True)
    files = []
    for stem in ("20260925-143000_nogit_lineage_notebook_preview",
                 "20260925-143001_abc0123_lineage_daily_report__preview"):
        for suffix in (".html", ".md"):
            path = folder / (stem + suffix)
            (copy / path).write_bytes(path.name.encode())
            files.append(path)
    notes = [folder / f"planning-review-{DAILY_RUNS.stem}.md",
             folder / "20260925-143000_my_lineage_notebook_preview.md"]
    for note in notes:
        (copy / note).write_bytes(b"Mine")

    step = _run_to_9(copy)

    for path in files:
        assert (step.archive / path).read_bytes() == path.name.encode()
        assert not (copy / path).exists()
    for note in notes:
        assert (copy / note).read_bytes() == b"Mine"


def test_to_9_carries_the_reference_sheet_verbatim(starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    old = Path("references/reference_sheet.csv")
    before = (copy / old).read_bytes()

    step = _run_to_9(copy)

    assert (copy / "tables/reference_sheet.csv").read_bytes() == before
    assert (step.archive / old).read_bytes() == before
    assert not (copy / old).exists()


def test_to_9_keeps_the_old_send_that_dates_a_lineage_change(
        intermediate_at_8_13: Path) -> None:
    copy = intermediate_at_8_13
    rows = lineage_state.read_rows(copy)
    sent = lineage_difference.read_sent(copy)
    before = lineage_difference.difference(rows, since="2026-09-25 06:30", sent=sent)
    assert any(table.table == "mart.job_day_facts" and table.first_written is not None
               for table in before.tables)

    _run_to_9(copy)

    after = lineage_difference.difference(
        lineage_state.read_rows(copy), since="2026-09-25 06:30",
        sent=lineage_difference.read_log_sent(copy))
    assert after.written_from == "admin/log.csv"
    [facts] = [table for table in after.tables if table.table == "mart.job_day_facts"]
    assert facts.first_written is not None
    assert datetime.datetime.fromisoformat(facts.first_written) == datetime.datetime(
        2026, 9, 25, 8, 0)


def test_to_9_combines_the_logs_in_time_order_keeping_repeats_and_existing_rows(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    admin = copy / "admin"
    admin_log_text = (admin / "admin_log.md").read_text(encoding="utf-8")
    calls = re.findall(r"^- Call: `(.*)`$", admin_log_text, re.MULTILINE)
    assert calls[0] == "project.start()"
    tables = "mart.daily_job_runs;mart.team_day"
    scripts = ("first, run.py", "retry.py", "retry.py")
    with (admin / "sent.csv").open("a", encoding="utf-8", newline="") as log:
        writer = csv.writer(log)
        for script in scripts:
            writer.writerow(["2026-09-25 08:00:00", "write", tables, script])
    existing = ["2026-09-25T07:00:00", "action", "ops.jobs", "my notes, with\na second line"]
    with (admin / "log.csv").open("w", encoding="utf-8", newline="") as log:
        csv.writer(log).writerows([["when", "kind", "table", "what"], existing])

    step = _run_to_9(copy)

    checklist = step.checklist("8.13", str(NOW))
    assert "archived admin/log.csv, then replaced it" in checklist
    assert "combined the logs in admin/log.csv, oldest first, keeping any entries" in checklist
    assert "several names separated by semicolons" in checklist
    assert "each call from admin_log.md as an `action`" in checklist
    assert "tables the call only read" in checklist
    assert "each send from sent.csv as a `sent` row" in checklist
    assert "tables written to the warehouse" in checklist
    rows = _log_of_9(copy)
    assert len(rows) == len(calls) + 4
    times = [datetime.datetime.fromisoformat(row["when"]) for row in rows]
    assert times == sorted(times)
    assert [list(row.values()) for row in rows].count(existing) == 1
    actions = [row for row in rows if row["kind"] == "action" and row["what"] != existing[3]]
    for call, row in zip(calls, actions, strict=True):
        assert call in row["what"]
    [added] = [row for row in actions if "project.add_references(" in row["what"]]
    for table in ("ops.jobs", "ops.job_runs", "ops.run_alerts"):
        assert table in added["table"]
    for detail in ("created references/ops__jobs.py", "a notebook", "nogit", "worked"):
        assert detail in added["what"]
    sends = [row for row in rows if row["kind"] == "sent"]
    for row, script in zip(sends, scripts, strict=True):
        assert row["table"] == tables
        assert "write" in row["what"] and script in row["what"]
        assert datetime.datetime.fromisoformat(row["when"]) == datetime.datetime(2026, 9, 25, 8)


@pytest.mark.parametrize("source", ["admin_log.md", "log.csv"])
def test_to_9_keeps_long_hive_and_lineage_can_still_read_sends(
        starter_at_8_13: Path, source: str) -> None:
    copy = starter_at_8_13
    admin = copy / "admin"
    hive = "SELECT '" + "x" * 150_000 + "' FROM ops.jobs"
    if source == "admin_log.md":
        executed: list[str] = []
        sqlglot_composer.run_execute(sqlglot_composer.unchecked_hive(hive), executed.append)
        assert executed == [hive]
    else:
        with (admin / source).open("w", encoding="utf-8", newline="") as log:
            csv.writer(log).writerows([["when", "kind", "table", "what"],
                                       ["2026-09-25T07:00:00", "action", "ops.jobs", hive]])
    with (admin / "sent.csv").open("a", encoding="utf-8", newline="") as log:
        csv.writer(log).writerow(["2026-09-25 08:00:00", "write", "mart.team_day", "daily.py"])

    previous = csv.field_size_limit(32_768)
    try:
        _run_to_9(copy)
        assert csv.field_size_limit() == 32_768
        assert hive in (admin / "log.csv").read_text(encoding="utf-8")
        sent = lineage_difference.read_log_sent(copy)
        assert {"time": "2026-09-25 08:00:00", "tables": "mart.team_day"} in sent.rows
        assert csv.field_size_limit() == 32_768
    finally:
        csv.field_size_limit(previous)


def test_to_9_keeps_multiline_hive_and_its_failed_call_in_one_log_entry(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    hive = ("INSERT OVERWRITE TABLE mart.daily_job_runs\n"
            "/* A comment with ``` inside it\n## 2026-09-25 07:00:00, Project action\n*/\n"
            "SELECT job_id, 'a,b' FROM ops.job_runs")

    def execute(text: str) -> NoReturn:
        raise RuntimeError("The table was busy")

    with pytest.raises(RuntimeError, match="table was busy"):
        sqlglot_composer.run_execute(sqlglot_composer.unchecked_hive(hive), execute)
    admin_log_text = (copy / "admin/admin_log.md").read_text(encoding="utf-8")
    assert hive in admin_log_text
    assert "- Tables named: mart.daily_job_runs, ops.job_runs" in admin_log_text

    _run_to_9(copy)

    rows = _log_of_9(copy)
    assert len(rows) == admin_log_text.count("\n- Call: ")
    [entry] = [row for row in rows if "unchecked_hive(" in row["what"]]
    assert hive in entry["what"].replace("\r\n", "\n")
    assert "mart.daily_job_runs" in entry["table"] and "ops.job_runs" in entry["table"]
    assert "test_upgrades.py" in entry["what"]
    assert "failed, with RuntimeError: The table was busy" in entry["what"]
    assert datetime.datetime.fromisoformat(entry["when"]) == NOW


@pytest.mark.parametrize(("name", "bad_entry", "reason"), [
    ("sent.csv", "2026-09-25 08:00:00,write,mart.team_day\n", "is incomplete"),
    ("sent.csv", "no time,write,mart.team_day,first.py\n", "local day and time"),
    ("admin_log.md", "\n## 2026-09-25 08:00:00, Project action\n\n- Call: `project.start()`\n",
     "a Script line followed by a Result line"),
    ("log.csv", "when,kind,table,what\n2026-09-25T08:00:00,action,ops.jobs\n", "is incomplete"),
    ("log.csv", "my,own,unrelated,columns\n", "when, kind, table and what in that order"),
    ("admin_log.md", "\n````sql\nSELECT 1\n",
     "log needs ```` on a line of its own after the Hive"),
], ids=["missing-script", "bad-time", "incomplete-call", "missing-what", "wrong-header",
        "unclosed-code-block"])
def test_to_9_refuses_a_damaged_log_before_changing_the_project(
        starter_at_8_13: Path, name: str, bad_entry: str, reason: str) -> None:
    copy = starter_at_8_13
    with (copy / "admin" / name).open("a", encoding="utf-8") as log:
        log.write(bad_entry)
    before = tree_state(copy)
    limit = csv.field_size_limit()
    with pytest.raises(ValueError, match=re.escape(name)) as refused:
        _run_to_9(copy)
    assert reason in str(refused.value)
    assert "unrelated file, move it to an unused path" in str(refused.value)
    assert "compare it with a backup" in str(refused.value)
    assert tree_state(copy) == before
    assert csv.field_size_limit() == limit


def test_to_9_explains_how_to_keep_files_behind_a_link(
        starter_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = starter_at_8_13
    link = copy / "admin/templates"
    is_symlink = Path.is_symlink

    def linked_templates(path: Path) -> bool:
        return path == link or is_symlink(path)

    monkeypatch.setattr(Path, "is_symlink", linked_templates)
    before = tree_state(copy)
    with pytest.raises(ValueError, match="admin/templates") as refused:
        _run_to_9(copy)
    assert "move the link to an unused path" in str(refused.value)
    assert "copy them into a folder here" in str(refused.value)
    assert tree_state(copy) == before


@pytest.mark.parametrize("destination", [
    "admin/removed/upgrade_9.0/admin/templates/scheduled_run.py",
    "tables/reference_sheet.csv", "tables/mart/daily_job_runs.hivevars",
])
def test_to_9_refuses_a_collision_for_an_old_template_sheet_or_hivevars(
        starter_at_8_13: Path, destination: str) -> None:
    copy = starter_at_8_13
    (copy / DAILY_RUNS.with_suffix(".hivevars")).write_bytes(b"--hivevar region=eu\r\n")
    existing = copy / destination
    existing.parent.mkdir(parents=True, exist_ok=True)
    existing.write_bytes(b"# An earlier copy\r\n")
    before = tree_state(copy)
    with pytest.raises(ValueError, match=re.escape(existing.name)):
        _run_to_9(copy)
    assert tree_state(copy) == before


def test_to_9_restores_tables_and_admin_when_an_old_log_cannot_be_removed(
        starter_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = starter_at_8_13
    before = tree_state(copy)
    unlink = Path.unlink

    def refuse_log_removal(path: Path, missing_ok: bool = False) -> None:
        if path == copy / "admin/sent.csv":
            raise PermissionError("The log is still open")
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", refuse_log_removal)
    with pytest.raises(PermissionError, match="The log is still open"):
        _run_to_9(copy)
    assert tree_state(copy) == before


# --- 9: one Upgrade through the Scheduled runs ----------------------------------------------


WEEKLY = Path("scheduled_runs/weekly_team/weekly_team.ipynb")
PERIOD = Path("scheduled_runs/period_close/period_close.ipynb")


def _upgrade_with_9(copy: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Run the Project action as Toolbox 9.0, whatever version the test set before."""
    with monkeypatch.context() as target:
        target.setattr(sqlglot_composer, "TOOLBOX_VERSION", "9.0")
        target.setattr(project, "TOOLBOX_VERSION", "9.0")
        target.setattr(sys, "path", list(sys.path))
        with project_on_the_path(copy.parent, PROJECT_MODULES):
            return repr(project.Project(copy).upgrade())


@pytest.mark.parametrize("version", [None, "", "8.9", "8.14", "8.99", "9.1"])
def test_upgrade_to_9_needs_a_supported_recorded_version(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: str | None) -> None:
    copy = _copy_of_8_12(tmp_path)
    if version is None:
        (copy / "admin/project_version.txt").unlink()
    else:
        upgrades.write_project_version(copy, version)
    before = tree_state(copy)
    with pytest.raises(ValueError, match=r"version|Toolbox") as error:
        _upgrade_with_9(copy, monkeypatch)
    if version in ("8.14", "8.99"):
        assert "admin/project_version.txt" in str(error.value)
    assert tree_state(copy) == before


TEAM_DAY = "mart.team_day"
KIND_START = "KIND = None  # TODO: nothing proposed: "


def _lines_waiting(copy: Path, decision: str) -> list[str]:
    """What check() says of one Decision line of the upgraded mart.team_day."""
    return [line for line in project.Project(copy).check().lines
            if line.startswith(f"tables/mart/team_day.py: its Decision line {decision} waits")]


@pytest.mark.parametrize("decision, line, answer", [
    ("KIND", "", "history"),
    ("WRITE", "WRITE = None  # TODO: nothing proposed: its write makes the table", "append"),
    ("VERSION", "VERSION = None  # TODO: nothing proposed: no column looks like it", "run_id"),
])
def test_an_answer_closes_a_decision_the_upgrade_to_9_carried_open(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None,
        decision: str, line: str, answer: str) -> None:
    copy = _copy_of_8_10(tmp_path)
    reference = copy / "references/mart__team_day.py"
    text = reference.read_text(encoding="utf-8")
    assert KIND_START in text
    if line:
        text = text.replace(KIND_START, f"{line}\n{KIND_START}")
        reference.write_text(text, encoding="utf-8")
    _upgrade_with_9(copy, monkeypatch)
    [waiting] = _lines_waiting(copy, decision)
    assert "Edit that line." in waiting and "TODO" not in waiting
    if decision == "KIND":
        assert ('KIND = None  # Decision: Choose "rebuilt" or "history" because its INSERT '
                "OVERWRITE fills dt") in waiting
    if decision == "WRITE":
        assert ('Choose "append", "replace_partition", "new_rows" or "newest_version".'
                in waiting)

    project.Project(copy).write_decision(TEAM_DAY, decision, answer)

    assert _lines_waiting(copy, decision) == []


@pytest.mark.parametrize("decision, lines", [
    ("KIND", ['KIND = "history"  # TODO: proposed history: its INSERT OVERWRITE replaces '
              "each Partition it writes"]),
    ("COLUMN_NAMES", ["COLUMN_NAMES = {",
                      '    "_c1": "mins",  # TODO: proposed for SUM(r.duration_mins)',
                      '    "_c2": "runs",  # TODO: proposed for COUNT(*)', "}"]),
])
def test_a_proposal_the_upgrade_to_9_carried_is_accepted_as_check_says(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None,
        decision: str, lines: list[str]) -> None:
    copy = _copy_of_8_10(tmp_path)
    reference = copy / "references/mart__team_day.py"
    kept = [line for line in reference.read_text(encoding="utf-8").split("\n")
            if not line.startswith(KIND_START)]
    at = kept.index("# --- Aliases " + "-" * 78)
    reference.write_text("\n".join([*kept[:at], *lines, "", *kept[at:]]), encoding="utf-8")
    _upgrade_with_9(copy, monkeypatch)
    [waiting] = _lines_waiting(copy, decision)
    assert "To accept its value, delete each # TODO: comment on it." in waiting

    written = copy / "tables/mart/team_day.py"
    text = written.read_text(encoding="utf-8")
    written.write_text(re.sub(r"  # TODO: proposed .*", "", text), encoding="utf-8")

    assert _lines_waiting(copy, decision) == []


def test_to_9_says_a_scheduled_runs_own_comments_are_of_8(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_12(tmp_path, "intermediate")
    _upgrade_with_9(copy, monkeypatch)
    [said] = [line for line in _checklist(copy, "9.0").splitlines()
              if "comments and steps inside each Scheduled run" in line]
    assert "admin/templates/scheduled_run.py" in said
    assert "from tables.<db>.<table> import <table>" in said
    assert 'START_FROM as ""' in said


def test_to_9_says_nothing_of_scheduled_runs_where_there_are_none(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_12(tmp_path)
    assert not (copy / "scheduled_runs").exists()
    _upgrade_with_9(copy, monkeypatch)
    assert "inside each Scheduled run" not in _checklist(copy, "9.0")


def test_check_in_9_lists_upgrade_marks_after_unfinished_column_changes(tmp_path: Path) -> None:
    # check() reads a folder as a Project only when it holds tables/.
    (tmp_path / "tables").mkdir()
    current = project.Project(tmp_path)
    notebook = tmp_path / "scheduled_runs/weekly/weekly.ipynb"
    notebook.parent.mkdir(parents=True)
    build = "built = project.build_run(statements)"
    run = "results = built.run(query, execute)"
    notebooks.write_notebook(notebook, [("code", f"# UPGRADE 9.0: review Build\n{build}"),
                                        ("code", f"# UPGRADE 9.0: review Run\n{run}")])
    archive = tmp_path / "admin/removed/old"
    archive.mkdir(parents=True)
    shutil.copyfile(notebook, archive / notebook.name)
    pending = tmp_path / "admin/change_column/pending.json"
    pending.parent.mkdir()
    request = column_changes.Request("team", "STRING", "ops.jobs", ["mart.days"], [])
    column_changes.Progress(request, [], [], {}).save(tmp_path)

    verdict = current.check()
    assert verdict.lines[0].startswith("Column team still waits.")
    assert "weekly.ipynb, cell 1, line 1: # UPGRADE 9.0: review Build" in repr(verdict)
    assert "weekly.ipynb, cell 2, line 1: # UPGRADE 9.0: review Run" in repr(verdict)
    assert "admin/removed" not in repr(verdict)

    pending.unlink()
    assert not current.check().ok
    notebooks.write_notebook(notebook, [("code", build), ("code", run)])
    assert current.check().ok


def _check_build_and_run(copy: Path, notebook: Path, before: list[str]) -> None:
    """Both cells stay, with a mark for the loop at the place its checklist names."""
    checklist = _checklist(copy, "9.0")
    assert "delete both marks and tick both boxes" in checklist
    cells = notebooks.read_cells(copy / notebook)
    for number, original in zip((5, 6), before, strict=True):
        kind, source = cells[number - 1]
        assert kind == "code"
        lines = source.splitlines()
        kept = [line for line in lines if not line.lstrip().startswith("# UPGRADE ")]
        assert kept == original.splitlines()
        [mark] = [line for line in lines if "# UPGRADE 9.0:" in line and "loop" in line.lower()]
        assert "Keep Build and Run without a Days cell" in mark
        line_number = lines.index(mark) + 1
        assert f"- [ ] {notebook.as_posix()}, cell {number}, line {line_number}:" in checklist


def _run_cells_in_order(notebook: Path, monkeypatch: pytest.MonkeyPatch,
                        *, build_only: bool = False) -> dict[str, object]:
    """Run from the notebook's own folder. The Setup cell puts the Project on the path."""
    monkeypatch.chdir(notebook.parent)
    monkeypatch.setattr(sys, "path", list(sys.path))
    namespace: dict[str, object] = {"__name__": "__main__"}
    cells = notebook_runner.code_cells(notebook)
    if build_only:
        cells = cells[:4]  # parameters, Setup, scheduled, Build
    with project_on_the_path(notebook.parent, PROJECT_MODULES):
        for source in cells:
            notebook_runner.run_cell(source, namespace)
    return namespace


def test_upgrade_to_9_runs_the_same_period_on_the_example_database(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = shutil.copytree(ROOT / "tests/in_use/8.10", tmp_path / "in_use")
    runs = copy / "scheduled_runs"
    originals = {path: path.read_bytes() for path in runs.rglob("*.ipynb")}
    old_cells = {path: _code_cells(path)[-2:] for path in originals}
    paths = tree_state(runs).keys()
    check = copy / "admin/check_project.ipynb"
    notebooks.write_cell_text(check, 1, "# My Project checks")
    first_check = check.read_bytes()

    _upgrade_with_9(copy, monkeypatch)

    assert upgrades.project_version(copy) == "9.0"
    for version in ("8.11", "8.12", "8.13", "9.0"):
        assert _checklist(copy, version)
    assert tree_state(runs).keys() == paths
    checks = (copy / "admin/removed").glob("*-upgrade_*/admin/check_project.ipynb")
    assert first_check in [path.read_bytes() for path in checks]
    for path, original in originals.items():
        relative = path.relative_to(copy)
        code = ast.unparse(ast.parse(_code(path)))
        assert "project.load(" not in code and "from references" not in code
        assert "tables.mart_dev" in code
        _check_build_and_run(copy, relative, old_cells[path])
        archived = (copy / "admin/removed").glob(f"*-upgrade_*/{relative.as_posix()}")
        assert original in [file.read_bytes() for file in archived]
    run = _code_cells(copy / PERIOD)[-1]
    assert run.count("take out this json.dumps patch") == 1
    assert "# UPGRADE 8.12: take out this json.dumps patch" in run
    assert "Build and Run" not in _checklist(copy, "8.12")
    assert "take out this json.dumps patch" not in _checklist(copy, "9.0")
    before = tree_state(copy)
    assert "nothing to upgrade" in _upgrade_with_9(copy, monkeypatch).lower()
    assert tree_state(copy) == before

    names = _run_cells_in_order(copy / PERIOD, monkeypatch)
    assert isinstance(names["project"], project.Project)
    assert names["project"].root == copy
    rows = names["results"]["period"]
    assert rows["run_id"].tolist() == [95, 96, 97, 98, 99, 101, 102, 103, 104]
    assert rows["job_id"].tolist() == [1, 2, 3, 2, 1, 1, 2, 3, 1]
    assert rows["status"].fillna("").tolist() == [
        "SUCCESS", "SUCCESS", "FAILED", "", "TEST", "SUCCESS", "FAILED", "SUCCESS", "SUCCESS"]


def test_upgrade_to_9_keeps_the_notebook_and_support_files_and_builds_the_tables_own_logic(
        intermediate_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = intermediate_at_8_13
    notebook = copy / WEEKLY
    support = notebook.parent / "support"
    support.mkdir()
    notebooks.write_notebook(support / "notes.ipynb", [("markdown", "# My notes")])
    (support / "helper.py").write_bytes(b"# project.load('notes')\r\n")
    (support / "params.json").write_bytes(b'{"run": 1}\r\n')
    (notebook.parent / "team.csv").write_bytes(b"team\r\nA\r\n")
    old = json.loads(notebook.read_text(encoding="utf-8"))
    old["metadata"]["owner"] = "weekly"
    scheduled = old["cells"][3]
    scheduled["metadata"]["tags"] = ["keep"]
    scheduled["execution_count"] = 14
    scheduled["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["ok\n"]}]
    old["cells"].append({"cell_type": "code", "metadata": {}, "execution_count": None,
                         "outputs": [], "source": ['note = "project.load() in a string"']})
    notebook.write_text(json.dumps(old), encoding="utf-8")
    before = tree_state(copy / "scheduled_runs")
    old_archives = tree_state(copy / "admin/removed")
    monkeypatch.chdir(copy.parent)

    _upgrade_with_9(copy, monkeypatch)

    [archive] = (copy / "admin/removed").glob("*-upgrade_9.0")
    _check_scheduled_files(copy, before, archive)
    assert old_archives.items() <= tree_state(copy / "admin/removed").items()
    code = ast.unparse(ast.parse(_code(notebook)))
    assert "tables.ops" in code and "tables.mart" in code
    assert "from references" not in code
    assert "week_totals(" in code
    _check_build_and_run(copy, WEEKLY, ["".join(c["source"]) for c in old["cells"][4:6]])
    # Stop at Build. The read in Run needs mart.team_days in a writable warehouse.
    names = _run_cells_in_order(notebook, monkeypatch, build_only=True)
    assert names["built"].steps[-1].name == "week_totals"
    assert names["built"].project_root == copy


@pytest.mark.parametrize(("version", "marked_by"), [("8.11", "8.12"), ("8.12", "9.0")])
def test_upgrade_to_9_marks_the_json_patch_once_and_keeps_the_first_original(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None,
        version: str, marked_by: str) -> None:
    copy = shutil.copytree(UPGRADE_FROM / version / "intermediate", tmp_path / "intermediate")
    notebook = copy / WEEKLY
    notebooks.write_cell_text(notebook, 6, JSON_DUMPS_WORKAROUND)
    original = notebook.read_bytes()
    before = _code_cells(notebook)[-2:]

    _upgrade_with_9(copy, monkeypatch)

    assert upgrades.project_version(copy) == "9.0"
    [archive] = (copy / "admin/removed").glob(f"*-upgrade_{marked_by}")
    assert (archive / WEEKLY).read_bytes() == original
    _check_build_and_run(copy, WEEKLY, before)
    run = _code_cells(notebook)[-1]
    assert run.count("take out this json.dumps patch") == 1
    assert f"    # UPGRADE {marked_by}: take out this json.dumps patch" in run
    assert "keep just results = built.run(query, execute)" in run
    assert _checklist(copy, marked_by).count("take out this json.dumps patch") == 1


def test_upgrade_to_9_records_one_action_and_one_lineage_change_without_running_cells(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = shutil.copytree(ROOT / "tests/in_use/8.10", tmp_path / "in_use")
    admin = copy / "admin"
    actions = (admin / "admin_log.md").read_text(encoding="utf-8").count("\n## ")
    prior = ["2026-09-23T06:00:00", "action", "ops.jobs", "earlier change"]
    with (admin / "log.csv").open("w", encoding="utf-8", newline="") as log:
        csv.writer(log).writerows([["when", "kind", "table", "what"], prior])
    with (admin / "sent.csv").open(encoding="utf-8", newline="") as log:
        sends = list(csv.DictReader(log))
    history = lineage_state.read_rows(copy)
    state = admin / "lineage/lineage_state.csv"
    old_state = state.read_bytes()
    version = admin / "project_version.txt"
    version.write_bytes(b"8.10\r\n# My version file.\r\n")
    old_version = version.read_bytes()
    # Give the recording a real change to find in a table whose Run value calls query.
    table = copy / "tables/mart_dev__period_runs/mart_dev__period_runs.ipynb"
    logic = notebooks.read_cells(table)[2][1].replace("FROM, INSERT", "AS, FROM, INSERT")
    logic = logic.replace("job_runs.job_id,", 'AS(job_runs.run_id, "job_id"),')
    notebooks.write_cell_text(table, 3, logic)
    # Leave evidence even when a recording swallows an error from an experiment or Run value.
    (copy / "warehouse.py").write_text(
        'from pathlib import Path\n\ndef query(*args):\n'
        '    Path(__file__).with_name("warehouse_called").touch()\n'
        '    raise AssertionError("No connection")\n\nconnect = execute = query\n',
        encoding="utf-8")
    experiment = 'from warehouse import query\nquery("an experiment")\n'
    notebooks.write_cell_text(table, 4, experiment)
    run = copy / PERIOD
    scheduled = notebooks.read_cells(run)[3][1]
    notebooks.write_cell_text(run, 4, scheduled.replace("# scheduled\n",
                                                        "# scheduled\n" + experiment))

    _upgrade_with_9(copy, monkeypatch)

    assert not (copy / "warehouse_called").exists()
    rows = _log_of_9(copy)
    assert len([r for r in rows if r["kind"] == "sent"]) == len(sends)
    calls = [r for r in rows if r["kind"] == "action"]
    assert list(calls[0].values()) == prior
    assert len(calls) == actions + 2
    assert "upgrade" in calls[-1]["what"].lower()
    [archive] = (admin / "removed").glob("*-upgrade_9.0")
    assert (archive / "admin/project_version.txt").read_bytes() == old_version
    assert state.read_bytes().startswith(old_state)
    recorded = lineage_state.read_rows(copy)
    assert recorded[:len(history)] == history
    changes = recorded[len(history):]
    assert ("mart_dev.period_runs", "job_id") in {(r["table"], r["column"]) for r in changes}
    assert len({r["recorded_at"] for r in changes}) == 1
    # The Unchecked write still has each of its Saved table's columns.
    columns = lineage_state.columns_at(recorded)
    assert {name for table, name in columns if table == "mart_dev.team_day_ops_reports"} == {
        "team", "runs", "minutes", "alerts", "events"}
    assert all("upgrade" in r["recorded_by"].lower() for r in changes)
    assert all(r["change"] == "toolbox" and r["toolbox_version"] == "9.0" for r in changes)


def test_upgrade_to_9_keeps_a_saved_tables_rows_when_its_write_cannot_build(
        starter_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = starter_at_8_13
    history = lineage_state.read_rows(copy)
    prior = [row for row in history if row["table"] == "mart.daily_job_runs"]
    assert prior
    logic = notebooks.read_cells(copy / DAILY_RUNS)[2][1]
    logic = logic.replace("def write() -> Statement:",
                          'def write() -> Statement:\n    raise ValueError("unfinished")')
    notebooks.write_cell_text(copy / DAILY_RUNS, 3, logic)

    _upgrade_with_9(copy, monkeypatch)

    rows = lineage_state.read_rows(copy)
    assert [row for row in rows if row["table"] == "mart.daily_job_runs"] == prior
    assert "mart.daily_job_runs: unfinished" in _checklist(copy, "9.0")


def test_upgrade_to_9_refuses_to_overwrite_an_earlier_version_backup(
        starter_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = starter_at_8_13
    archived = copy / "admin/removed/20261026-093000-upgrade_9.0/admin/project_version.txt"
    archived.parent.mkdir(parents=True)
    archived.write_bytes(b"Previous backup")
    before = tree_state(copy)
    with pytest.raises(ValueError, match="project_version.txt"):
        _upgrade_with_9(copy, monkeypatch)
    assert tree_state(copy) == before


def test_upgrade_to_9_restores_the_whole_project_if_recording_the_version_fails(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    copy = _copy_of_8_10(tmp_path, "intermediate")
    before = tree_state(copy)
    original = (copy / WEEKLY).read_bytes()
    write_text = Path.write_text

    def refuse_last_write(path: Path, data: str, *args: object, **kwargs: object) -> int:
        if path == copy / "admin/project_version.txt" and data.startswith("9.0"):
            assert (copy / WEEKLY).read_bytes() != original
            raise PermissionError("Version file locked")
        return write_text(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", refuse_last_write)
    with pytest.raises(PermissionError, match="Version file locked"):
        _upgrade_with_9(copy, monkeypatch)
    assert tree_state(copy) == before


def test_upgrade_to_9_keeps_aliases_across_cells_and_in_a_python_helper(
        intermediate_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = intermediate_at_8_13
    notebook = copy / WEEKLY
    helper = notebook.parent / "team_helper.py"
    source = (
        "from sqlglot_composer.project import load as fetch\r\n"
        "from references import ops as source\r\n"
        "# Keep this comment and its newline.\r\n"
        "def events():\r\n"
        "    return source.job_events\r\n"
        "def totals(first, last):\r\n"
        "    mart_team_days = fetch(name='mart.team_days')\r\n"
        "    return mart_team_days.week_totals(first, last)\r\n"
    ).encode("utf-8-sig")
    helper.write_bytes(source)
    setup, scheduled, build = _code_cells(notebook)[1:4]
    setup = setup.replace("Statement, project,", "Statement, project as work,")
    helper_import = "from team_helper import events, totals\njob_events = events()"
    scheduled = scheduled.replace("from references.ops__job_events import job_events",
                                  helper_import)
    scheduled = scheduled.replace('    team_days = project.load("mart.team_days")',
                                  "    # project.load stays in this comment")
    scheduled = scheduled.replace("team_days.week_totals(", "totals(")
    notebooks.write_cell_text(notebook, 3, setup)
    notebooks.write_cell_text(notebook, 4, scheduled)
    notebooks.write_cell_text(notebook, 5, build.replace("project.build_run", "work.build_run"))

    step = _run_to_9(copy)

    assert (step.archive / helper.relative_to(copy)).read_bytes() == source
    changed = helper.read_bytes()
    assert changed.startswith(b"\xef\xbb\xbf")
    assert b"# Keep this comment and its newline.\r\n" in changed
    assert b"\n" not in changed.replace(b"\r\n", b"")
    assert "project.load stays in this comment" in _code(notebook)
    with project_on_the_path(notebook.parent, ("team_helper",)):
        names = _run_cells_in_order(notebook, monkeypatch, build_only=True)
    assert names["work"].root == copy
    assert names["built"].steps[-1].name == "week_totals"


def test_to_9_leaves_non_toolbox_project_names_in_scheduled_run_helpers_alone(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    folder = copy / "scheduled_runs/my_run"
    folder.mkdir()
    (folder / "helper.py").write_bytes(
        b"def table(project):\r\n    return project.load('mart.daily_job_runs')\r\n")
    (folder / "other.py").write_bytes(
        b"from another_package import project\njob = project.load('mart.daily_job_runs')\n")
    before = tree_state(folder)

    _run_to_9(copy)

    assert tree_state(folder) == before


def test_to_9_marks_both_calls_at_their_lines_when_build_and_run_share_a_cell(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    notebook = copy / "scheduled_runs/my_run/my_run.ipynb"
    notebook.parent.mkdir()
    code = ("import sqlglot_composer as toolbox\n"
            "work = toolbox.project\n"
            "built = work.build_run(statements)\n"
            "import json\n"
            "json.dumps = my_dumps\n"
            "results = built.run(query, execute)")
    notebooks.write_notebook(notebook, [("code", code)])

    step = _run_to_9(copy)

    lines = _code(notebook).splitlines()
    assert "loop" in lines[lines.index("built = work.build_run(statements)") - 1]
    patch = lines.index("json.dumps = my_dumps")
    assert "take out this json.dumps patch" in lines[patch - 1]
    assert any(f"cell 1, line {patch}: take out this json.dumps patch" in mark
               for mark in step.marks)


@pytest.mark.parametrize("code", [
    "from sqlglot_composer.project import load\ntables = list(map(load, names))",
    "from sqlglot_composer import project as work\ntables = list(map(work.load, names))",
    "import sqlglot_composer.project as work\ntable = work.load(table_name)",
])
def test_to_9_refuses_an_indirect_load_without_changing_any_file(
        intermediate_at_8_13: Path, code: str) -> None:
    copy = intermediate_at_8_13
    helper = (copy / WEEKLY).parent / "work.py"
    helper.write_text(code, encoding="utf-8")
    before = tree_state(copy)

    with pytest.raises(ValueError, match="work.py"):
        _run_to_9(copy)

    assert tree_state(copy) == before


@pytest.mark.parametrize(("place", "code"), [
    ("logic", "from warehouse import query as get\nget('SELECT 1')"),
    ("write", "import warehouse as db\nsend = db.execute\nsend('a write')"),
    ("write", "from sqlglot_composer import run_query as get\nget(preview(), send)"),
    ("write", "from sqlglot_composer import run_execute as put\nput(create(), send)"),
    ("block", "from warehouse import query as get\nget('SELECT 1')"),
    ("cached", "from building_blocks.saved import get\nget('SELECT 1')"),
])
def test_upgrade_to_9_stops_sends_even_in_a_tables_logic(
        starter_at_8_13: Path, monkeypatch: pytest.MonkeyPatch, place: str, code: str) -> None:
    copy = starter_at_8_13
    sentinel = ("from pathlib import Path\n\n"
                "def send(text: str) -> None:\n"
                "    Path('warehouse_called').touch()\n"
                "    raise AssertionError('No connection')\n")
    (copy / "warehouse.py").write_text(sentinel + "query = execute = send\n", encoding="utf-8")
    block = copy / "building_blocks/saved.py"
    block.write_text("from warehouse import query as get\n", encoding="utf-8")
    table = copy / DAILY_RUNS
    logic = notebooks.read_cells(table)[2][1]
    if place == "write":
        code = code.replace("\n", "\n    ")
        logic = logic.replace("def write() -> Statement:",
                              f"{sentinel}\ndef write() -> Statement:\n    {code}")
    elif place == "block":
        block.write_text(code, encoding="utf-8")
        logic += "\nimport building_blocks.saved\n"
    else:
        logic += f"\n{code}\n"
    notebooks.write_cell_text(table, 3, logic)
    monkeypatch.chdir(copy)
    monkeypatch.setattr(sqlglot_composer, "TOOLBOX_VERSION", "9.0")
    monkeypatch.setattr(project, "TOOLBOX_VERSION", "9.0")
    with project_on_the_path(copy, PROJECT_MODULES):
        import warehouse

        if place == "cached":
            from building_blocks import saved
        project.Project(copy).upgrade()
        assert not Path("warehouse_called").exists()
        assert sys.modules["warehouse"] is warehouse
        if place == "cached":
            assert sys.modules["building_blocks.saved"] is saved
            assert saved.get is warehouse.query
        assert "mart.daily_job_runs" in _checklist(copy, "9.0")
        assert "warehouse" in _checklist(copy, "9.0")


def test_upgrade_to_9_restores_the_warehouse_when_recording_fails(
        starter_at_8_13: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy = starter_at_8_13
    (copy / "warehouse.py").write_text("def query(text: str) -> str: return text\n",
                                       encoding="utf-8")
    before = tree_state(copy)

    def fail_recording(*args: object, **kwargs: object) -> NoReturn:
        raise PermissionError("Lineage state locked")

    monkeypatch.setattr(lineage_state, "record", fail_recording)
    monkeypatch.setattr(sqlglot_composer, "TOOLBOX_VERSION", "9.0")
    monkeypatch.setattr(project, "TOOLBOX_VERSION", "9.0")
    with project_on_the_path(copy, PROJECT_MODULES):
        import warehouse

        with pytest.raises(PermissionError, match="Lineage state locked"):
            project.Project(copy).upgrade()
        assert sys.modules["warehouse"] is warehouse
        assert warehouse.query("still connected") == "still connected"
    assert tree_state(copy) == before


@pytest.mark.parametrize("load", [
    "project.load('mart.team_days')", "team_days", "fetch('mart.team_days')",
])
def test_upgrade_to_9_keeps_a_list_select_named_for_its_function(
        intermediate_at_8_13: Path, monkeypatch: pytest.MonkeyPatch, load: str) -> None:
    copy = intermediate_at_8_13
    notebook = copy / WEEKLY
    scheduled = notebooks.read_cells(notebook)[3][1].split("def statements()")[0]
    scheduled += "def statements() -> list[Statement]:\n"
    if load == "team_days":
        scheduled += "    team_days = project.load('mart.team_days')\n"
    if load.startswith("fetch("):
        scheduled += "    fetch: object = project.load\n"
    scheduled += (f"    return [{load}.week_totals(run_value(week_first_day), "
                  "run_value(week_last_day))]\n")
    notebooks.write_cell_text(notebook, 4, scheduled)

    _upgrade_with_9(copy, monkeypatch)

    names = _run_cells_in_order(notebook, monkeypatch, build_only=True)
    assert names["built"].steps[-1].name == "week_totals"


@pytest.mark.parametrize("imports", [
    "from sqlglot_composer.project import load as fetch",
    "from sqlglot_composer import project\nfetch = project.load",
    "from sqlglot_composer.project import load\nfetch: object = load",
])
def test_to_9_refuses_a_load_name_used_for_something_else(
        starter_at_8_13: Path, imports: str) -> None:
    copy = starter_at_8_13
    notebook = copy / "scheduled_runs/my_run/my_run.ipynb"
    notebook.parent.mkdir()
    other = "def other(fetch):\n    return fetch('mart.daily_job_runs')"
    notebooks.write_notebook(notebook, [("code", imports), ("code", other)])
    before = tree_state(copy)

    with pytest.raises(ValueError, match="fetch") as error:
        _run_to_9(copy)

    assert "cell 2" in str(error.value)
    assert "into tables/" not in str(error.value)
    assert tree_state(copy) == before


def test_to_9_keeps_unrelated_cells_and_changes_the_python_around_them(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    notebook = copy / "scheduled_runs/my_run/my_run.ipynb"
    notebook.parent.mkdir()
    sql = ("code", "%%sql\nSELECT * FROM references.jobs")
    notes = notebook.with_name("notes.ipynb")
    notebooks.write_notebook(notes, [sql, ("code", "%%bash\necho done")])
    before = notes.read_bytes()
    notebooks.write_notebook(notebook, [
        ("code", "from sqlglot_composer import project"), sql,
        ("code", "table = project.load('mart.daily_job_runs')")])

    _run_to_9(copy)

    assert notes.read_bytes() == before
    cells = notebooks.read_cells(notebook)
    assert cells[1] == sql
    assert "import tables.mart.daily_job_runs" in cells[2][1]


def test_to_9_marks_the_run_of_an_annotated_build_in_another_cell(
        starter_at_8_13: Path) -> None:
    copy = starter_at_8_13
    notebook = copy / "scheduled_runs/my_run/my_run.ipynb"
    notebook.parent.mkdir()
    notebooks.write_notebook(notebook, [
        ("code", "from sqlglot_composer import project"),
        ("code", "built: object = project.build_run(statements)"),
        ("code", "results = built.run(query, execute)")])

    step = _run_to_9(copy)

    for number in (2, 3):
        assert any(f"cell {number}, line 1:" in mark and "loop" in mark for mark in step.marks)


@pytest.mark.parametrize(("source", "fix"), [
    ("from sqlglot_composer.project import start", "Import only load or build_run"),
    ('from sqlglot_composer import project\njobs = project.load("missing.jobs")',
     "references/ops__jobs.py"),
    ("import sqlglot_composer.project as work, references.ops__jobs as jobs", "separate"),
    ("from sqlglot_composer import project\njobs = project.load(name)", "quotes"),
    ("from sqlglot_composer import project\ndef other(project): return project", "different"),
])
def test_to_9_run_refusal_names_the_cell_and_what_to_fix(
        starter_at_8_13: Path, source: str, fix: str) -> None:
    copy = starter_at_8_13
    notebook = copy / "scheduled_runs/my_run/my_run.ipynb"
    notebook.parent.mkdir()
    notebooks.write_notebook(notebook, [("markdown", "# Notes"), ("code", source)])

    with pytest.raises(ValueError, match="my_run.ipynb") as error:
        _run_to_9(copy)

    message = str(error.value)
    assert "cell 2, line " in message
    assert "into tables/" not in message
    assert fix in message
    if "import start" in source:
        assert "from sqlglot_composer import project" in message
        assert "creates the Project for you" in message
    assert ("quotes" in message) == (fix == "quotes")


# --- 9: the copies Jupyter keeps of what you save (ticket 72) --------------------------------


JUPYTERS_COPIES = ".ipynb_checkpoints"


def _jupyters_copy_of(path: Path) -> Path:
    """Where Jupyter keeps its copy of a file you save: in a hidden folder beside it."""
    return path.parent / JUPYTERS_COPIES / f"{path.stem}-checkpoint{path.suffix}"


def _add_jupyters_copies(root: Path) -> None:
    """Keep a copy of each notebook and .py file of the Project, as Jupyter does."""
    for path in [*root.rglob("*.ipynb"), *root.rglob("*.py")]:
        if not path.is_relative_to(root / "admin/removed"):
            kept = _jupyters_copy_of(path)
            kept.parent.mkdir(exist_ok=True)
            shutil.copyfile(path, kept)


def _your_files_and_jupyters_copies(root: Path) -> tuple[dict[str, str], dict[str, str]]:
    """The hash of each file of the Project, by its path: yours, then Jupyter's copies."""
    yours, copies = {}, {}
    for relative, digest in tree_state(root).items():
        if JUPYTERS_COPIES in Path(relative).parts:
            copies[relative] = digest
        elif digest != "folder" and "__pycache__" not in Path(relative).parts:
            yours[relative] = digest
    return yours, copies


def test_upgrade_to_9_leaves_jupyters_copies_alone_and_marks_none(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None) -> None:
    upgraded = {}
    for name in ("without", "with_copies"):
        root = tmp_path / name / "intermediate"
        shutil.copytree(UPGRADE_FROM / "8.13/intermediate", root)
        # A notebook of your own, whose load the Upgrade marks, and files it leaves behind.
        notebooks.write_notebook(root / "mine.ipynb", [
            ("code", "from sqlglot_composer import project"),
            ("code", "team_days = project.load('mart.team_days')")])
        for file in ("tables/mart__team_days/notes.py", "admin/templates/mine.py"):
            (root / file).write_text("NOTES = 1\n", encoding="utf-8")
        upgraded[name] = root
    _add_jupyters_copies(upgraded["with_copies"])
    _, copies_before = _your_files_and_jupyters_copies(upgraded["with_copies"])

    said = {name: _upgrade_with_9(root, monkeypatch) for name, root in upgraded.items()}

    checklist = _checklist(upgraded["without"], "9.0")
    assert "- [ ] mine.ipynb, cell 2, line 1:" in checklist
    assert "kept tables/mart__team_days/notes.py, a file of yours" in checklist
    assert _checklist(upgraded["with_copies"], "9.0") == checklist
    assert said["with_copies"] == said["without"]
    logs = {name: [row["what"] for row in _log_of_9(root)] for name, root in upgraded.items()}
    assert logs["with_copies"] == logs["without"]
    yours, copies = _your_files_and_jupyters_copies(upgraded["with_copies"])
    expected, _ = _your_files_and_jupyters_copies(upgraded["without"])
    # The log's last row holds the second each Upgrade ran in.
    del yours["admin/log.csv"], expected["admin/log.csv"]
    assert yours == expected
    assert copies == copies_before


# Saved partway through a line, in a file that reads the Project's tables.
HALF_TYPED = ("from references.mart__team_days import team_days\n"
              "def costs_per_job(:\n")


@pytest.mark.parametrize(("file", "text"), [
    ("building_blocks/costs_per_job.py", "from references.mart_dev__gone import gone\n"),
    ("building_blocks/costs_per_job.py", HALF_TYPED),
    ("scheduled_runs/weekly_team/weekly_team.ipynb", HALF_TYPED),
    ("scheduled_runs/weekly_team/helpers.py", HALF_TYPED),
], ids=["stale block", "half-typed block", "half-typed run", "half-typed run helper"])
def test_upgrade_to_9_reads_no_copy_jupyter_keeps(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: None, file: str, text: str
        ) -> None:
    root = shutil.copytree(UPGRADE_FROM / "8.13/intermediate", tmp_path / "intermediate")
    kept = _jupyters_copy_of(root / file)
    kept.parent.mkdir()
    if kept.suffix == ".ipynb":
        notebooks.write_notebook(kept, [("code", text)])
    else:
        kept.write_text(text, encoding="utf-8")
    before = kept.read_bytes()

    _upgrade_with_9(root, monkeypatch)

    assert upgrades.project_version(root) == "9.0"
    assert kept.read_bytes() == before


def test_check_lists_no_mark_in_a_copy_jupyter_keeps(tmp_path: Path) -> None:
    # Jupyter's copy still holds the mark after you delete it from the notebook.
    (tmp_path / "tables").mkdir()
    notebook = tmp_path / "scheduled_runs/weekly/weekly.ipynb"
    kept = _jupyters_copy_of(notebook)
    kept.parent.mkdir(parents=True)
    build = "built = project.build_run(statements)"
    notebooks.write_notebook(notebook, [("code", build)])
    notebooks.write_notebook(kept, [("code", f"# UPGRADE 9.0: review Build\n{build}")])

    assert project.Project(tmp_path).check().ok
