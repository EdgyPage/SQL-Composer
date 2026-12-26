"""The Upgrade to 9 checks its result, and survives being killed.

Toolbox 9's ticket 36. The user runs it once, on a real Project, so nothing may go missing
without a word: an Upgrade killed partway is put back first, each table is imported before 9.0
is recorded, and whatever code of the user's the Upgrade can't carry over is marked. Opened from
the wrong folder, or with no version it can read, it says so (ticket 93).
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import datetime
import io
import itertools
import os
import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest
import test_upgrades as upgrading
from conftest import project_on_the_path, toolbox_module, tree_state

import sqlglot_composer
from sqlglot_composer import project, to_hive, upgrade_driver

notebooks = toolbox_module("notebooks")
upgrade_admin = toolbox_module("upgrade_admin")
upgrades = toolbox_module("upgrades")
PROJECT_MODULES = upgrading.PROJECT_MODULES
MARK = "# UPGRADE 9.0: "
DAILY_NOTEBOOK = upgrading.DAILY_RUNS
TEAM_NOTEBOOK = Path("tables/mart__team_day/mart__team_day.ipynb")
LOGIC_CELL = 3
MY_RUN = Path("scheduled_runs/my_run/my_run.ipynb")
STARTER_TABLES = [
    "mart.alerts_per_job", "mart.alerts_per_severity", "mart.daily_job_runs", "mart.team_day",
    "ops.job_runs", "ops.jobs", "ops.run_alerts",
]
TOP_OF_A_RUN = ("import pathlib\nimport sys\n"
                "sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))\n"
                "from sqlglot_composer import project")


@pytest.fixture
def starter(tmp_path: Path) -> Path:
    """The starter Example project as 8.12 left it."""
    return shutil.copytree(upgrading.UPGRADE_FROM / "8.12" / "starter", tmp_path / "starter")


def add_to_logic(copy: Path, notebook: Path, code: str) -> None:
    """Add code of the user's under a Table notebook's logic."""
    _, logic = notebooks.read_cells(copy / notebook)[LOGIC_CELL - 1]
    notebooks.write_cell_text(copy / notebook, LOGIC_CELL, f"{logic.rstrip()}\n\n\n{code}\n")


def write_my_run(copy: Path, cells: list[str]) -> Path:
    """A Scheduled run of the user's, made of these code cells."""
    notebook = copy / MY_RUN
    notebook.parent.mkdir(parents=True)
    notebooks.write_notebook(notebook, [("code", cell) for cell in cells])
    return notebook


def text_of(path: Path) -> str:
    """A .py file's text, or a notebook's code cells as one text."""
    return "\n".join(text for _, kind, text in upgrades.texts_of(path) if kind == "code")


def checklist_of_9(copy: Path) -> str:
    return (copy / "admin/upgrade_9.0.md").read_text(encoding="utf-8")


def names_of_tables_that_open(copy: Path) -> list[str]:
    """Each table's name, once every table file of the Project is imported."""
    with project_on_the_path(copy, PROJECT_MODULES):
        return sorted(table._name for table in project.Project(copy).tables)


# --- Killed partway ---------------------------------------------------------------------------

# What copying a folder calls, as Python gives each.
REAL_CALLS = [(io, "open", io.open), (builtins, "open", builtins.open), (os, "mkdir", os.mkdir)]


def files_outside(copy: Path, *folders: str) -> dict[str, str]:
    """Each file and folder of the Project outside these folders and Python's own caches."""
    return {path: state for path, state in tree_state(copy).items()
            if "__pycache__" not in path
            and not any(path == folder or path.startswith(f"{folder}/") for folder in folders)}


def upgrade_counting_changes(copy: Path, monkeypatch: pytest.MonkeyPatch,
                             after_change: Callable[[int], None]) -> int:
    """Upgrade the Project, calling after_change(n) as soon as its nth change on disk is made,
    and return how many it made. A file opened to be written is still empty then, so the disk is
    just as it would be if the process were killed at that moment."""
    changes = []

    def counted_call(change: Callable, *args: object, **kwargs: object) -> object:
        result = change(*args, **kwargs)
        place = args[0]
        if isinstance(place, (str, Path)) and Path(place).is_relative_to(copy):
            changes.append(place)
            after_change(len(changes))
        return result

    def counted_open(file: object, mode: str = "r", *args: object, **kwargs: object) -> object:
        if set(mode) & set("wax+"):
            return counted_call(real_open, file, mode, *args, **kwargs)
        return real_open(file, mode, *args, **kwargs)

    def counting(change: Callable) -> Callable:
        return lambda *args, **kwargs: counted_call(change, *args, **kwargs)

    real_open = io.open
    with monkeypatch.context() as patched:
        patched.setattr(io, "open", counted_open)
        patched.setattr(builtins, "open", counted_open)
        patched.setattr(os, "unlink", counting(os.unlink))
        patched.setattr(os, "remove", counting(os.remove))
        patched.setattr(os, "mkdir", counting(os.mkdir))
        patched.setattr(os, "rmdir", counting(os.rmdir))
        patched.setattr(os, "rename", counting(os.rename))
        patched.setattr(os, "replace", counting(os.replace))
        upgrading._upgrade_with_9(copy, monkeypatch)
    return len(changes)


def killed_copies(copy: Path, monkeypatch: pytest.MonkeyPatch, into: Path,
                  points: list[int]) -> dict[int, Path]:
    """The Project as a kill right after each of these changes would leave it."""
    copies = {}

    def keep_a_copy(change: int) -> None:
        if change in points:
            copies[change] = into / f"killed_at_{change}"
            with monkeypatch.context() as patched:
                # Copying the Project is no change of the Upgrade's.
                for module, name, real in REAL_CALLS:
                    patched.setattr(module, name, real)
                shutil.copytree(copy, copies[change],
                                ignore=shutil.ignore_patterns("__pycache__"))

    upgrade_counting_changes(copy, monkeypatch, keep_a_copy)
    assert sorted(copies) == sorted(set(points))
    return copies


@pytest.fixture
def an_8_10_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The starter as 8.10 left it, with a Scheduled run, and a clock that moves on."""
    copy = shutil.copytree(upgrading.UPGRADE_FROM / "8.10" / "starter", tmp_path / "project")
    write_my_run(copy, [TOP_OF_A_RUN, "daily = project.load('mart.daily_job_runs')"])
    minutes = itertools.count()
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: upgrading.NOW
                        + datetime.timedelta(minutes=next(minutes)))
    return copy


def another(copy: Path, name: str) -> Path:
    return shutil.copytree(copy, copy.parent / name)


def test_an_upgrade_killed_at_any_point_is_put_back_then_run_whole(
        an_8_10_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    whole = another(an_8_10_project, "whole")
    total = upgrade_counting_changes(whole, monkeypatch, lambda change: None)
    partway = [total // 4, total // 2, 3 * total // 4]
    copies = killed_copies(an_8_10_project, monkeypatch, tmp_path,
                           [1, *partway, total - 1, total])
    for change, killed in copies.items():
        said = upgrading._upgrade_with_9(killed, monkeypatch)
        at = f"killed after change {change} of {total}: {said}"
        if change in partway:
            assert "put the project back" in said.lower().split("upgraded the project")[0], at
        assert upgrades.project_version(killed) == "9.0", at
        assert files_outside(killed, "admin") == files_outside(whole, "admin"), at
        assert names_of_tables_that_open(killed) == STARTER_TABLES, at


def test_check_puts_back_a_killed_upgrade_before_anything_else(
        an_8_10_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = files_outside(an_8_10_project, "admin/removed")
    whole = another(an_8_10_project, "whole")
    total = upgrade_counting_changes(whole, monkeypatch, lambda change: None)
    copies = killed_copies(an_8_10_project, monkeypatch, tmp_path,
                           [total // 4, total // 2, 3 * total // 4])
    for change, killed in copies.items():
        verdict = project.Project(killed).check()
        at = f"killed after change {change} of {total}: {verdict!r}"
        assert "put the project back" in verdict.lines[0].lower(), at
        assert not verdict.ok, at
        assert files_outside(killed, "admin/removed") == before, at


def test_an_upgrade_killed_again_while_it_is_put_back_still_loses_nothing(
        an_8_10_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    whole = another(an_8_10_project, "whole")
    total = upgrade_counting_changes(whole, monkeypatch, lambda change: None)
    once = killed_copies(an_8_10_project, monkeypatch, tmp_path / "once", [total // 2])
    [killed] = once.values()
    twice = killed_copies(killed, monkeypatch, tmp_path / "twice", [5, 20])
    for change, copy in twice.items():
        said = upgrading._upgrade_with_9(copy, monkeypatch)
        at = f"killed again after change {change}: {said}"
        assert files_outside(copy, "admin") == files_outside(whole, "admin"), at
        assert names_of_tables_that_open(copy) == STARTER_TABLES, at


def test_putting_back_a_killed_upgrade_keeps_what_a_scheduled_run_did_since(
        an_8_10_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_log = MY_RUN.with_name("run_log.csv")
    (an_8_10_project / run_log).write_text("day,result\n2026-09-01,ok\n", encoding="utf-8")
    runs_before = files_outside(an_8_10_project / "scheduled_runs")
    whole = another(an_8_10_project, "whole")
    total = upgrade_counting_changes(whole, monkeypatch, lambda change: None)
    [killed] = killed_copies(an_8_10_project, monkeypatch, tmp_path, [total - 1]).values()
    sent = "2026-09-03T04:00:00,sent,mart.daily_job_runs,INSERT after the kill\r\n"
    for path, added in [(run_log, "2026-09-02,ok\n"), (Path("admin/log.csv"), sent)]:
        with open(killed / path, "a", encoding="utf-8", newline="") as log:
            log.write(added)
    other_log = killed / "scheduled_runs/other/run_log.csv"
    other_log.parent.mkdir()
    other_log.write_text("day,result\n", encoding="utf-8")
    moved = []

    def watched(move: Callable) -> Callable:
        def moving(source: object, target: object, **kwargs: object) -> object:
            if Path(source).is_relative_to(killed / "scheduled_runs"):
                moved.append(source)
            return move(source, target, **kwargs)
        return moving

    with monkeypatch.context() as patched:
        patched.setattr(os, "replace", watched(os.replace))
        patched.setattr(os, "rename", watched(os.rename))
        project.Project(killed).check()
    assert moved == []
    assert (killed / run_log).read_text(encoding="utf-8").splitlines() == [
        "day,result", "2026-09-01,ok", "2026-09-02,ok"]
    assert other_log.is_file()
    runs_now = files_outside(killed / "scheduled_runs", "other")
    assert {path for path in runs_now if runs_now[path] != runs_before.get(path)} == {
        run_log.relative_to("scheduled_runs").as_posix()}
    assert (killed / "admin/log.csv").read_bytes().decode() == f"when,kind,table,what\r\n{sent}"
    upgrading._upgrade_with_9(killed, monkeypatch)
    assert (killed / "admin/log.csv").read_text(encoding="utf-8").count("after the kill") == 1


@pytest.mark.parametrize("name", ["sent.csv", "admin_log.md"])
def test_putting_back_a_killed_upgrade_keeps_the_later_lines_of_an_8_x_log(
        an_8_10_project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        name: str) -> None:
    [killed] = killed_copies(an_8_10_project, monkeypatch, tmp_path, [3]).values()
    log = killed / "admin" / name
    with open(log, "a", encoding="utf-8", newline="") as lines:
        lines.write("a later line\n")
    grown = log.read_bytes()
    assert upgrades.put_back_unfinished(killed) is not None
    assert log.read_bytes() == grown


# --- An installed package named tables --------------------------------------------------------


def test_putting_back_a_killed_upgrade_is_quick_beside_a_year_of_sends(tmp_path: Path) -> None:
    # 10,000 sends took 15 s and 20,000 took a minute, with nothing printed meanwhile.
    start = datetime.datetime(2025, 12, 1)
    times = [start + datetime.timedelta(minutes=45 * number) for number in range(10_000)]
    sends = [(f"{when}", "write", f"mart.table_{number % 55}", "daily.ipynb")
             for number, when in enumerate(times)]
    (tmp_path / "admin").mkdir()
    (tmp_path / "admin/sent.csv").write_text("time,kind,tables,script\n" + "".join(
        f"{','.join(send)}\n" for send in sends), encoding="utf-8")
    copied = [f"{when},sent,{table},write: {script}" for when, _, table, script in sends]
    later = "2026-12-24 06:00:00,sent,mart.job_day,INSERT OVERWRITE TABLE mart.job_day"
    log = "\n".join(["when,kind,table,what", *copied, later, ""]).encode("utf-8")

    began = time.perf_counter()
    kept = upgrade_admin.log_with_sends_since(tmp_path, None, log)

    assert time.perf_counter() - began < 5
    assert kept.decode("utf-8").splitlines() == ["when,kind,table,what", later]


@pytest.fixture
def installed_tables(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An installed package imported as `tables`, as PyTables is, last on Python's path."""
    package = tmp_path / "site" / "tables"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(sys, "path", [*sys.path, str(package.parent)])


def test_a_new_projects_tables_open_beside_an_installed_package_named_tables(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, installed_tables: None) -> None:
    here = tmp_path / "new"
    here.mkdir()
    monkeypatch.chdir(here)
    project.start()
    file = here / "tables/ops/jobs.py"
    file.parent.mkdir(parents=True)
    file.write_text('from sqlglot_composer import Table\n\n'
                    'jobs = Table("ops.jobs", columns={"job_id": "bigint"})\n',
                    encoding="utf-8")
    assert names_of_tables_that_open(here) == ["ops.jobs"]
    assert (here / "tables/__init__.py").is_file()
    with project_on_the_path(here, PROJECT_MODULES):
        assert "1 table checked" in repr(project.Project(here).check())


def test_an_upgraded_projects_tables_open_beside_an_installed_package_named_tables(
        starter: Path, monkeypatch: pytest.MonkeyPatch, installed_tables: None) -> None:
    upgrading._upgrade_with_9(starter, monkeypatch)
    assert names_of_tables_that_open(starter) == STARTER_TABLES
    assert (starter / "tables/__init__.py").is_file()


# --- Each table imported before 9.0 is recorded -----------------------------------------------


def test_a_table_that_stops_importing_stops_the_upgrade_and_names_its_file(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A file the Table reference reads from beside itself: the table's new file isn't there.
    (starter / "references/days_kept.txt").write_text("30", encoding="utf-8")
    reference = starter / "references/ops__job_runs.py"
    reference.write_text(
        reference.read_text(encoding="utf-8") + "\nfrom pathlib import Path\n"
        'DAYS_KEPT = Path(__file__).with_name("days_kept.txt").read_text(encoding="utf-8")\n',
        encoding="utf-8")
    before = files_outside(starter)
    with pytest.raises(ValueError, match="days_kept.txt") as error:
        upgrading._upgrade_with_9(starter, monkeypatch)
    assert "job_runs.py" in str(error.value)
    assert "FileNotFoundError" in str(error.value)
    assert files_outside(starter) == before


def test_a_table_already_broken_before_the_upgrade_is_named_in_what_it_prints(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_to_logic(starter, TEAM_NOTEBOOK, "import a_library_you_took_out")
    said = upgrading._upgrade_with_9(starter, monkeypatch)
    assert upgrades.project_version(starter) == "9.0"
    assert "mart.team_day" in said or "tables/mart/team_day.py" in said
    assert "a_library_you_took_out" in said


def test_a_table_that_stops_since_it_reads_a_broken_one_stops_the_upgrade(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # In 8.x mart.team_day reads the other table's reference alone, so it still imports.
    add_to_logic(starter, TEAM_NOTEBOOK,
                 "from references.mart__daily_job_runs import daily_job_runs")
    add_to_logic(starter, DAILY_NOTEBOOK, "import a_library_you_took_out")
    before = files_outside(starter)
    with pytest.raises(ValueError, match="a_library_you_took_out") as error:
        upgrading._upgrade_with_9(starter, monkeypatch)
    assert "mart.team_day" in str(error.value)
    assert DAILY_NOTEBOOK.name in str(error.value)
    assert files_outside(starter) == before


# --- Code of the user's the tables' move would break ------------------------------------------


JOB_ROWS = '''from sqlglot_composer import project


def job_rows() -> Statement:
    return project.load("mart.daily_job_runs").preview()'''


def test_a_load_in_a_tables_logic_still_gives_the_table(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_to_logic(starter, TEAM_NOTEBOOK, JOB_ROWS)
    upgrading._upgrade_with_9(starter, monkeypatch)
    with project_on_the_path(starter, PROJECT_MODULES):
        from tables.mart.daily_job_runs import preview
        from tables.mart.team_day import job_rows

        assert to_hive(job_rows()) == to_hive(preview())


@pytest.mark.parametrize("imports", [
    "from sqlglot_composer import Statement\nfrom sqlglot_composer import project",
    "from sqlglot_composer import Statement, project",
    "from sqlglot_composer import (\n    Statement,\n    project,\n)",
])
def test_a_load_in_a_building_block_still_gives_the_table(
        starter: Path, monkeypatch: pytest.MonkeyPatch, imports: str) -> None:
    rows = JOB_ROWS.removeprefix("from sqlglot_composer import project")
    (starter / "building_blocks/quick_look.py").write_text(
        f'"""quick_look - one day of jobs."""\n{imports}\n{rows}\n', encoding="utf-8")
    upgrading._upgrade_with_9(starter, monkeypatch)
    with project_on_the_path(starter, PROJECT_MODULES):
        from building_blocks.quick_look import job_rows
        from tables.mart.daily_job_runs import preview

        assert to_hive(job_rows()) == to_hive(preview())


@pytest.mark.parametrize("load", [
    pytest.param("project.load(name)", id="a name the Upgrade can't read"),
    pytest.param('project.load("mart.team_day")', id="a table that reads this one"),
])
def test_a_load_in_a_tables_logic_still_gives_the_other_table(
        starter: Path, monkeypatch: pytest.MonkeyPatch, load: str) -> None:
    add_to_logic(starter, DAILY_NOTEBOOK, "from sqlglot_composer import project\n\n\n"
                 f"def other_rows(name: str) -> Statement:\n    return {load}.preview()")
    upgrading._upgrade_with_9(starter, monkeypatch)
    assert MARK not in (starter / upgrading.RUNS_FILE).read_text(encoding="utf-8")
    assert names_of_tables_that_open(starter) == STARTER_TABLES
    monkeypatch.chdir(starter)
    with project_on_the_path(starter, PROJECT_MODULES):
        from tables.mart.daily_job_runs import other_rows
        from tables.mart.team_day import preview

        assert to_hive(other_rows("mart.team_day")) == to_hive(preview())


@pytest.mark.parametrize("relative", ["analysis.py", "admin/mine.ipynb"])
@pytest.mark.parametrize(("line", "names"), [
    ("from references.ops__job_runs import job_runs", "tables.ops.job_runs"),
    ("import references.ops__job_runs as runs", "tables.ops.job_runs"),
    ('project.new_block("days")', "new_block"),
])
def test_your_own_script_that_needs_8_is_marked_at_its_line(
        starter: Path, monkeypatch: pytest.MonkeyPatch, relative: str, line: str,
        names: str) -> None:
    code = f"from sqlglot_composer import project\n\n{line}"
    unrelated = starter / "other_tool.py"
    unrelated.write_text("from another_package import project\nproject.load('a')\n",
                         encoding="utf-8")
    before = unrelated.read_bytes()
    path = starter / relative
    if path.suffix == ".py":
        path.write_text(code + "\n", encoding="utf-8")
    else:
        notebooks.write_notebook(path, [("code", code)])
    upgrading._upgrade_with_9(starter, monkeypatch)
    lines = text_of(path).splitlines()
    mark = lines[lines.index(line) - 1]
    assert mark.startswith(MARK)
    assert names in mark
    assert relative in checklist_of_9(starter)
    with project_on_the_path(starter, PROJECT_MODULES):
        assert mark in repr(project.Project(starter).check())
    assert unrelated.read_bytes() == before


def test_a_scheduled_runs_project_call_that_9_lacks_gets_a_box_and_no_mark(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    notebook = write_my_run(starter, [
        TOP_OF_A_RUN, "project.check()\nproject.check_references(query)"])
    before = notebooks.read_cells(notebook)
    upgrading._upgrade_with_9(starter, monkeypatch)
    assert notebooks.read_cells(notebook) == before
    [box] = [line for line in checklist_of_9(starter).splitlines()
             if line.startswith(f"- [ ] {MY_RUN.as_posix()}, cell 2, ")]
    assert "line 2: Toolbox 9's Project has no check_references" in box


# --- Where a mark goes ------------------------------------------------------------------------


@pytest.mark.parametrize("code", [
    "made = \\\n    project.promote(name)",
    "made = (\n    project.promote(name)\n)",
    "def promoted(name):\n    return \\\n        project.promote(name)",
], ids=["backslash", "brackets", "in a function"])
def test_a_mark_goes_above_the_whole_statement(
        starter: Path, monkeypatch: pytest.MonkeyPatch, code: str) -> None:
    script = starter / "promote_all.py"
    top = "from sqlglot_composer import project"
    script.write_text(f"{top}\n{code}\n", encoding="utf-8")
    upgrading._upgrade_with_9(starter, monkeypatch)
    marked = script.read_text(encoding="utf-8")
    ast.parse(marked)
    lines = marked.splitlines()
    [at] = [number for number, line in enumerate(lines) if line.lstrip().startswith(MARK)]
    assert lines[:at] + lines[at + 1:] == [top, *code.splitlines()]
    assert lines[at + 1].lstrip().startswith(("made = ", "return "))


def test_a_mark_on_overwrite_true_goes_above_the_whole_statement(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 9's own mark, as 8.13's gave an answer 9 refuses (ticket 86).
    code = 'report = \\\n    project.convert("daily", overwrite=True)'
    script = starter / "convert_daily.py"
    top = "from sqlglot_composer import project"
    script.write_text(f"{top}\n{code}\n", encoding="utf-8")
    upgrading._upgrade_with_9(starter, monkeypatch)
    first, mark, *kept = script.read_text(encoding="utf-8").splitlines()
    assert first == top
    assert mark.startswith(MARK)
    assert kept == code.splitlines()


# --- One name, one meaning --------------------------------------------------------------------


@pytest.mark.parametrize(("again", "load"), [
    ("from sqlglot_composer import project", "project.load"),
    ("from sqlglot_composer.project import load\nfrom sqlglot_composer.project import load",
     "load"),
])
def test_a_scheduled_run_may_import_the_same_thing_twice(
        starter: Path, monkeypatch: pytest.MonkeyPatch, again: str, load: str) -> None:
    notebook = write_my_run(starter, [
        TOP_OF_A_RUN, again, f"rows = {load}('mart.daily_job_runs').preview()"])
    upgrading._upgrade_with_9(starter, monkeypatch)
    names = upgrading._run_cells_in_order(notebook, monkeypatch)
    assert "ops.job_runs" in to_hive(names["rows"])


@pytest.mark.parametrize(("in_reference", "in_logic", "name"), [
    ("from datetime import date\nSTART = date(2026, 1, 1)",
     "from datetime import datetime as date", "date"),
    ("DAYS_KEPT = 7", "DAYS_KEPT = 30", "DAYS_KEPT"),
    ("", "def daily_job_runs():\n    return rows()", "daily_job_runs"),
], ids=["imports", "values", "the table's own name"])
def test_a_name_with_two_meanings_in_a_table_is_refused_by_name(
        starter: Path, monkeypatch: pytest.MonkeyPatch, in_reference: str, in_logic: str,
        name: str) -> None:
    reference = starter / "references/mart__daily_job_runs.py"
    text = reference.read_text(encoding="utf-8")
    reference.write_text(f"{text}\n{in_reference}\n", encoding="utf-8")
    if name == "daily_job_runs":
        _, logic = notebooks.read_cells(starter / DAILY_NOTEBOOK)[LOGIC_CELL - 1]
        logic = logic.replace("import daily_job_runs\n", "import daily_job_runs as target\n")
        logic = logic.replace("(daily_job_runs", "(target")
        notebooks.write_cell_text(starter / DAILY_NOTEBOOK, LOGIC_CELL, logic)
    add_to_logic(starter, DAILY_NOTEBOOK, in_logic)
    before = files_outside(starter)
    with pytest.raises(ValueError, match=rf"\b{name}\b.*two meanings") as error:
        upgrading._upgrade_with_9(starter, monkeypatch)
    assert DAILY_NOTEBOOK.name in str(error.value)
    assert files_outside(starter) == before


# --- Files of the user's ----------------------------------------------------------------------


def test_your_file_in_an_old_table_folder_is_no_table_and_is_in_the_checklist(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    notes = DAILY_NOTEBOOK.with_name("notes.py")
    (starter / notes).write_text("LATEST = 'checked in May'\n", encoding="utf-8")
    upgrading._upgrade_with_9(starter, monkeypatch)
    assert names_of_tables_that_open(starter) == STARTER_TABLES
    boxes = [line for line in checklist_of_9(starter).splitlines() if line.startswith("- [ ] ")]
    assert any(notes.as_posix() in box for box in boxes)
    assert "mart__daily_job_runs.notes" not in checklist_of_9(starter)
    with project_on_the_path(starter, PROJECT_MODULES):
        assert "notes.py doesn't import" not in repr(project.Project(starter).check())
    kept = [path.read_text(encoding="utf-8") for path in starter.rglob("notes.py")]
    assert "LATEST = 'checked in May'\n" in kept


def test_a_building_block_with_a_byte_order_mark_upgrades_and_keeps_it(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    block = starter / "building_blocks/runs_per_job.py"
    block.write_bytes(b"\xef\xbb\xbf" + block.read_bytes())
    upgrading._upgrade_with_9(starter, monkeypatch)
    written = block.read_bytes()
    assert written.startswith(b"\xef\xbb\xbf")
    assert written.count(b"\xef\xbb\xbf") == 1
    assert b"tables.ops.job_runs" in written
    assert names_of_tables_that_open(starter) == STARTER_TABLES


# --- A Project from before 8.10 ---------------------------------------------------------------


@pytest.fixture
def an_8_9_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Project whose recorded version is 8.9: no frozen one is kept from before 8.10."""
    copy = shutil.copytree(upgrading.UPGRADE_FROM / "8.10" / "starter", tmp_path / "older")
    upgrades.write_project_version(copy, "8.9")
    monkeypatch.chdir(copy)
    return copy


def test_the_import_warns_in_a_project_from_before_8_10(an_8_9_project: Path) -> None:
    with pytest.warns(UserWarning, match="First copy in Toolbox 8.10"):
        upgrade_driver.warn_if_another_version_wrote_it()


def test_check_says_how_a_project_from_before_8_10_gets_to_9(an_8_9_project: Path) -> None:
    said = repr(sqlglot_composer.Project(an_8_9_project).check())
    assert "8.9" in said
    assert "First copy in Toolbox 8.10" in said


def test_the_upgrade_of_a_project_from_before_8_10_says_both_runs(an_8_9_project: Path
                                                                  ) -> None:
    with pytest.raises(ValueError, match="First copy in Toolbox 8.10") as refused:
        sqlglot_composer.Project(an_8_9_project).upgrade()
    said = str(refused.value)
    assert "from sqlglot_composer import project'" in said
    assert "from sqlglot_composer import Project'" in said
    assert "backup" not in said


def test_the_import_warning_says_nothing_of_a_project_made_before_8_0(
        starter: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(starter)
    with pytest.warns(UserWarning) as caught:
        upgrade_driver.warn_if_another_version_wrote_it()
    said = str(caught[0].message)
    assert "last written by Toolbox 8.12" in said
    assert "before 8.0" not in said


# --- A Project behind this Toolbox (ticket 43) ------------------------------------------------


@pytest.fixture
def a_project_of_9_behind(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Project on 9's layout, which an older Toolbox last wrote."""
    root = tmp_path / "behind"
    root.mkdir()
    monkeypatch.chdir(root)
    project.start()
    upgrades.write_project_version(root, "8.11")
    return root


def test_the_import_warns_in_a_project_of_9_that_is_behind(
        a_project_of_9_behind: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(a_project_of_9_behind / "admin")
    with pytest.warns(UserWarning) as caught:
        upgrade_driver.warn_if_another_version_wrote_it()
    said = str(caught[0].message)
    assert "last written by Toolbox 8.11" in said
    assert "project.upgrade()" in said
    # Only an 8.x Project has the Workflow's notebook.
    assert "upgrade.ipynb" not in said


def test_check_says_a_project_of_9_is_behind_and_names_the_upgrade(
        a_project_of_9_behind: Path) -> None:
    report = project.Project(a_project_of_9_behind).check()
    assert not report.ok
    assert "8.11" in str(report)
    assert "project.upgrade()" in str(report)


@pytest.mark.parametrize("version", ["8.10", "8.13"])
def test_check_says_a_project_not_upgraded_to_9_yet_is_behind(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: str) -> None:
    copy = shutil.copytree(upgrading.UPGRADE_FROM / version / "starter", tmp_path / "older")
    monkeypatch.setattr(sqlglot_composer, "TOOLBOX_VERSION", "9.0")
    monkeypatch.setattr(project, "TOOLBOX_VERSION", "9.0")
    report = project.Project(copy).check()
    assert not report.ok
    assert version in str(report)
    assert "project.upgrade()" in str(report)


# What is left of admin/project_version.txt, after a slip or a merge in Git; None for no file.
VERSIONS_IT_CANT_READ = {
    "missing": None, "empty": "", "mistyped": "v8.10\n",
    "a Git conflict": f"<<<<<<< HEAD\n8.10\n=======\n8.11\n{'>' * 7} dana\n",
}


@pytest.mark.parametrize("text", VERSIONS_IT_CANT_READ.values(), ids=VERSIONS_IT_CANT_READ)
def test_check_says_a_project_of_8_with_no_version_it_can_read_needs_one(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str | None) -> None:
    copy = shutil.copytree(upgrading.UPGRADE_FROM / "8.10" / "starter", tmp_path / "older")
    version_file = copy / "admin/project_version.txt"
    whole = version_file.read_bytes()
    version_file.unlink()
    if text is not None:
        version_file.write_text(text, encoding="utf-8")

    report = project.Project(copy).check()

    assert not report.ok
    said = str(report)
    assert "Nothing to do" not in said
    [line] = [line for line in report.lines if "admin/project_version.txt" in line]
    assert "8.x" in line
    assert "project.upgrade()" in line
    # Where to find the version to write. A guessed one could make the Upgrade skip a step.
    assert "admin/admin_log.md" in line
    # The refusal, which a hurried user meets first, says the same.
    monkeypatch.chdir(copy)
    with pytest.raises(ValueError, match=r"admin/admin_log\.md[\s\S]*Don't guess"):
        project.upgrade()

    version_file.write_bytes(whole)
    upgrading._upgrade_with_9(copy, monkeypatch)
    assert names_of_tables_that_open(copy) == STARTER_TABLES


def test_check_asks_no_version_of_a_project_9_made(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    project.start()
    (tmp_path / "admin/project_version.txt").unlink()
    assert project.Project(tmp_path).check().ok


# --- Opened from the wrong folder (ticket 93) -------------------------------------------------


def test_an_upgrade_of_a_folder_that_is_no_projects_says_which_to_open(
        an_8_10_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The change notes' own cell, Project("."), in a notebook in admin/.
    monkeypatch.chdir(an_8_10_project / "admin")
    before = files_outside(an_8_10_project)
    with pytest.raises(ValueError, match="isn't a Project's folder") as refused:
        sqlglot_composer.Project(".").upgrade()
    assert 'Project("..")' in str(refused.value)
    assert "backup" not in str(refused.value)
    assert files_outside(an_8_10_project) == before

    monkeypatch.setattr(sys, "path", list(sys.path))
    with project_on_the_path(an_8_10_project.parent, PROJECT_MODULES):
        sqlglot_composer.Project("..").upgrade()
    assert upgrades.project_version(an_8_10_project) == "9.0"


def test_a_project_with_no_saved_table_and_no_tables_folder_still_upgrades(
        an_8_10_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Git keeps no empty folder, so a clone of a Project that only reads tables has no tables/.
    shutil.rmtree(an_8_10_project / "tables")
    shutil.rmtree(an_8_10_project / "scheduled_runs")
    for reference in an_8_10_project.glob("references/mart*.py"):
        reference.unlink()
    upgrading._upgrade_with_9(an_8_10_project, monkeypatch)
    assert upgrades.project_version(an_8_10_project) == "9.0"


def test_the_upgrade_notebook_of_8_10_upgrades_its_project_to_9(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Its first cells run from its own folder, as Jupyter runs them: the last one calls
    upgrade() on the project module they import."""
    copy = shutil.copytree(upgrading.UPGRADE_FROM / "8.10" / "starter", tmp_path / "older")
    folder = copy / "admin" / "workflows" / "upgrade"
    code = [text for kind, text in notebooks.read_cells(folder / "upgrade.ipynb")
            if kind == "code"]
    last = [text.strip() for text in code].index("project.upgrade()")
    monkeypatch.setattr(sqlglot_composer, "TOOLBOX_VERSION", "9.0")
    monkeypatch.setattr(project, "TOOLBOX_VERSION", "9.0")
    monkeypatch.setattr(sys, "path", list(sys.path))
    cells = tmp_path / "upgrade_cells.py"  # not in the folder, which the Upgrade archives
    cells.write_text("\n\n".join(code[:last + 1]) + "\n", encoding="utf-8")
    with project_on_the_path(copy.parent, (*PROJECT_MODULES, cells.stem)), \
            contextlib.chdir(folder):
        import upgrade_cells  # noqa: F401  runs the cells, in order
    assert upgrades.project_version(copy) == "9.0"
    assert names_of_tables_that_open(copy) == STARTER_TABLES


# --- The project module an 8.x notebook imports (ticket 28) -----------------------------------


@pytest.fixture
def a_started_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Project the project module's own start() made, worked in from its folder."""
    root = tmp_path / "started"
    root.mkdir()
    monkeypatch.chdir(root)
    project.start()
    return root


def test_the_project_modules_start_makes_a_project_of_9(a_started_project: Path) -> None:
    assert (a_started_project / "admin/workbench.ipynb").is_file()
    assert not (a_started_project / "references").exists()
    assert sqlglot_composer.Project(a_started_project).check().ok


@pytest.mark.parametrize("folder", [".", "admin", "tables"])
def test_the_project_modules_upgrade_finds_the_project_from_any_folder_in_it(
        a_started_project: Path, monkeypatch: pytest.MonkeyPatch, folder: str) -> None:
    monkeypatch.chdir(a_started_project / folder)
    assert "nothing to upgrade" in repr(project.upgrade())


def test_the_project_modules_upgrade_outside_a_project_is_refused(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError, match="outside a Project") as refused:
        project.upgrade()
    # Its way out: 9's own call to make one, in place of 8.x's admin notebook.
    assert "Project.start()" in str(refused.value)
    assert "check_project.ipynb" not in str(refused.value)
    assert list(tmp_path.iterdir()) == []
