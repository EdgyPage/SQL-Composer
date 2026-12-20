"""An in-use 8.10 Project, as a fixture: `tests/in_use/8.10/`.

Toolbox 8.13's ticket 05. The frozen Example projects in tests/upgrade_from/ are clean,
generated Projects; the user's is not. `tests/in_use/8.10/` is a Project made and used by the
8.10 Toolbox exactly as main held it (main's 8.10 export, c40a01e6), anonymized, on the Example
database's tables so it runs offline, shaped like the user's at work: five Scheduled runs, every
one working, two to three dozen Table references and Tables, a convert batch left open and one
finished, a promoted table, and the rest of what a Project gathers in use.

`tools/in_use_project.py` drives 8.10's Toolbox in a scratch folder and writes it; the
committed fixture is its output. Its public names, which these tests read:

- `SCHEDULED_RUNS`: each Scheduled run's name, and the parameters a scheduler passes it, as
  text, by name;
- `toolbox_8_10(into)`: writes into `into` what a Python needs to run the fixture at 8.10, the
  8.10 Toolbox as main held it (`sqlglot_composer/`) and an Example database it runs on
  (`example_database/`), and gives back the folder to put first on sys.path;
- `main(["--into", folder])`, as the script runs: writes the fixture into a folder that is new
  or empty, giving back 0, and refuses one that holds anything, giving back 1.

The three acceptance tests (the Toolbox 9 build map's Notes) upgrade a copy to this Toolbox's
version: every table's Hive the same byte for byte, every Scheduled run the same rows, and
every file either where it was or in admin/removed/.
"""

from __future__ import annotations

import contextlib
import datetime
import importlib
import io
import json
import re
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import notebook_runner
import pytest
from conftest import forget_the_projects_modules, rewrite_what_awaits_its_step

import sqlglot_composer
from sqlglot_composer import project, set_admin_log

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "in_use" / "8.10"
VERSION = sqlglot_composer.TOOLBOX_VERSION
# The clock an Upgrade reads, pinned, as tests/test_upgrades.py pins it.
NOW = datetime.datetime(2026, 12, 19, 9, 30, 0)
# How many Table references and Tables the user's Project holds: two to three dozen of each.
DOZENS = range(24, 37)
# A Table notebook's code cells as its 8.10 Template wrote them: "# 1. ...", "# logic", and
# "# 3. ..." on; a cell starting otherwise is one the user added.
TEMPLATE_CELL = re.compile(r"# (\d+\.|logic)")
ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
# A script's CREATE TABLE ... AS: a Staging table, as a long script writes one.
STAGING_WRITE = re.compile(r"CREATE\s+(TEMPORARY\s+)?TABLE\s+[\w.]+\s+AS\b", re.IGNORECASE)
# The top-level modules a Project's notebook imports, beside the Project's own: the Toolbox and
# the Example database, which a run at 8.10 takes from the 8.10 Toolbox's folder.
TOOLBOX_MODULES = ("sqlglot_composer", "example_database")

# What a Scheduled run gave: what it printed, the error it stopped at, or None, and the rows of
# each SELECT in its results, by name, as (columns, rows), each value as text.
Ran = tuple[str, BaseException | None, dict[str, tuple[list[str], list[list[str]]]]]


def generator() -> ModuleType:
    """tools/in_use_project.py, imported."""
    return importlib.import_module("in_use_project")


def files_of(folder: Path) -> list[str]:
    """Each file of a Project, by its path from its folder, a __pycache__ left out."""
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts)


def scheduled_runs(root: Path) -> dict[str, Path]:
    """Each Scheduled run of the Project at `root`, by its name: its notebook."""
    return {folder.name: folder / f"{folder.name}.ipynb"
            for folder in sorted((root / "scheduled_runs").iterdir())
            if (folder / f"{folder.name}.ipynb").is_file()}


def table_folders(root: Path) -> list[Path]:
    """Each Table folder of the Project at `root` that holds its notebook."""
    return [folder for folder in sorted((root / "tables").iterdir())
            if (folder / f"{folder.name}.ipynb").is_file()]


def lf_bytes_of(path: Path) -> bytes:
    """The file's bytes with each CRLF turned to LF, as git may check either out."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def pinned_now() -> datetime.datetime:
    """The clock an upgrade reads, pinned to NOW."""
    return NOW


def code_of(path: Path) -> str:
    """Every code cell of a notebook, or a .py file's text."""
    if path.suffix == ".ipynb":
        return "\n".join(notebook_runner.code_cells(path))
    return path.read_text(encoding="utf-8")


def project_code(root: Path) -> str:
    """The code of every notebook and .py file of a Project, outside admin/removed/."""
    return "\n".join(code_of(path) for path in sorted(root.rglob("*"))
                     if path.suffix in (".py", ".ipynb") and "__pycache__" not in path.parts
                     and not path.relative_to(root).as_posix().startswith("admin/removed/"))


@contextlib.contextmanager
def use_toolbox_first(folder: Path | None) -> Iterator[None]:
    """Python's path and modules as a Python of its own starts them, with `folder`, when
    given, first on its path, so the Toolbox and the Example database are imported from it;
    each put back as it was after."""
    names = [name for name in sys.modules if name.split(".")[0] in TOOLBOX_MODULES]
    kept = {name: sys.modules[name] for name in names} if folder is not None else {}
    path = list(sys.path)
    forget_the_projects_modules()
    if folder is not None:
        for name in names:
            del sys.modules[name]
        sys.path.insert(0, str(folder))
    try:
        yield
    finally:
        forget_the_projects_modules()
        if folder is not None:
            for name in [name for name in sys.modules if name.split(".")[0] in TOOLBOX_MODULES]:
                del sys.modules[name]
            sys.modules.update(kept)
        sys.path[:] = path


def run_as_a_scheduler(notebook: Path, given: dict[str, str], toolbox: Path | None) -> Ran:
    """Run one Scheduled run as a scheduler runs it: each code cell top to bottom from its
    folder, the parameters given as text in a cell after the one tagged parameters, as
    papermill's -p puts one there, the Toolbox taken from `toolbox` when given."""
    cells = notebook_runner.code_cells(notebook)
    if given:
        cells.insert(notebook_runner.parameters_cell(notebook),
                     notebook_runner.parameters_text(given))
    namespace: dict[str, object] = {"__name__": "__main__"}
    printed = io.StringIO()
    error: BaseException | None = None
    with (use_toolbox_first(toolbox), contextlib.chdir(notebook.parent),
          contextlib.redirect_stdout(printed)):
        sys.path.insert(0, str(notebook.parent))
        try:
            for source in cells:
                notebook_runner.run_cell(source, namespace)
        except Exception as raised:  # the scheduler sees the notebook fail
            error = raised
    results = namespace.get("results") or {}
    assert isinstance(results, dict), results
    rows = {name: ([str(column) for column in frame.columns],
                   frame.astype(str).values.tolist())
            for name, frame in results.items()}
    return printed.getvalue(), error, rows


def run_every_scheduled_run(root: Path, toolbox: Path | None) -> dict[str, Ran]:
    """Each Scheduled run of the Project at `root`, run as a scheduler runs it, with the
    parameters SCHEDULED_RUNS gives it, by its name."""
    given = generator().SCHEDULED_RUNS
    return {name: run_as_a_scheduler(notebook, given.get(name, {}), toolbox)
            for name, notebook in scheduled_runs(root).items()}


def failures(ran: dict[str, Ran]) -> dict[str, str]:
    """Each Scheduled run that stopped at an error, by name: its error and the end of what it
    printed."""
    return {name: f"{error!r}\n{printed[-2000:]}"
            for name, (printed, error, _) in ran.items() if error is not None}


# --- The fixture is the generator's output ----------------------------------------------------


def test_the_fixture_is_a_project_8_10_wrote() -> None:
    version = (FIXTURE / "admin" / "project_version.txt").read_text(encoding="utf-8")
    assert version.splitlines()[0] == "8.10"


def test_the_committed_fixture_is_what_the_generator_writes(tmp_path: Path) -> None:
    into = tmp_path / "in_use"
    assert generator().main(["--into", str(into)]) == 0
    assert files_of(into) == files_of(FIXTURE)
    differing = [relative for relative in files_of(FIXTURE)
                 if lf_bytes_of(into / relative) != lf_bytes_of(FIXTURE / relative)]
    assert differing == []


def test_the_generator_refuses_a_folder_that_holds_anything(tmp_path: Path) -> None:
    (tmp_path / "kept.txt").write_text("the user's", encoding="utf-8")
    assert generator().main(["--into", str(tmp_path)]) == 1
    assert files_of(tmp_path) == ["kept.txt"]


def test_the_8_10_toolbox_is_the_one_main_held(tmp_path: Path) -> None:
    first = generator().toolbox_8_10(tmp_path / "at_8_10")
    version = (first / "sqlglot_composer" / "version.txt").read_text(encoding="utf-8")
    assert version.split() == ["sqlglot", "Composer", "8.10"]
    assert (first / "example_database" / "__init__.py").is_file()


# --- What it holds ----------------------------------------------------------------------------


def test_it_holds_five_scheduled_runs_each_given_its_parameters() -> None:
    runs = scheduled_runs(FIXTURE)
    assert len(runs) == 5
    assert sorted(generator().SCHEDULED_RUNS) == sorted(runs)


def test_it_holds_two_to_three_dozen_table_references_and_tables() -> None:
    references = [path for path in (FIXTURE / "references").glob("*.py")
                  if path.name != "__init__.py"]
    assert len(references) in DOZENS
    assert len(table_folders(FIXTURE)) in DOZENS


def test_its_tables_read_building_blocks() -> None:
    blocks = [path.stem for path in (FIXTURE / "building_blocks").glob("*.py")
              if path.name != "__init__.py"]
    assert blocks
    logic = "\n".join(code_of(folder / f"{folder.name}.ipynb")
                      for folder in table_folders(FIXTURE))
    assert [block for block in blocks if f"building_blocks.{block}" in logic]


def test_one_scheduled_run_carries_the_json_dumps_workaround() -> None:
    # 8.12 ticket 08's report: the user's Run cell, replaced whole, patching json.dumps for
    # a date Run value.
    carrying = [name for name, notebook in scheduled_runs(FIXTURE).items()
                if "json.dumps = dumps_with_dates" in code_of(notebook)]
    assert len(carrying) == 1


def test_one_scheduled_run_gives_a_run_value_a_date() -> None:
    given = generator().SCHEDULED_RUNS
    dated = [name for name, notebook in scheduled_runs(FIXTURE).items()
             if re.search(r"run_values=\{\s*[^}\s]", code_of(notebook))
             and any(ISO_DAY.fullmatch(value) for value in given.get(name, {}).values())]
    assert dated


def test_a_convert_batch_of_six_staging_tables() -> None:
    # The 8.12 map's Q3: a script of six Staging tables with no aliases, as the user met it.
    convert = FIXTURE / "admin" / "workflows" / "convert"
    scripts = [path for path in sorted(convert.rglob("scripts/*.hql"))
               if len(STAGING_WRITE.findall(path.read_text(encoding="utf-8"))) >= 6]
    assert scripts


def test_a_batch_left_open_and_one_finished() -> None:
    convert = FIXTURE / "admin" / "workflows" / "convert"
    assert list((convert / "finished").glob("*/batch.md"))
    assert list(convert.glob("*/batch.md"))


def test_decisions_are_answered_in_the_convert_notebook() -> None:
    cells = notebook_runner.code_cells(
        FIXTURE / "admin" / "workflows" / "convert" / "convert.ipynb")
    decisions = [cell for cell in cells if cell.startswith("DECISIONS =")]
    assert decisions and not decisions[0].startswith("DECISIONS = {}")


def test_a_table_is_promoted_into_the_prod_database() -> None:
    promoted = json.loads((FIXTURE / "admin" / "workflows" / "promote" / "promoted.json")
                          .read_text(encoding="utf-8"))
    assert promoted


def test_something_is_in_admin_removed() -> None:
    assert files_of(FIXTURE / "admin" / "removed")


def test_the_user_added_cells_to_table_notebooks() -> None:
    added = [folder.name for folder in table_folders(FIXTURE)
             if any(not TEMPLATE_CELL.match(cell)
                    for cell in notebook_runner.code_cells(folder / f"{folder.name}.ipynb"))]
    assert added


def test_it_holds_unchecked_statements_and_hivevars_with_defaults() -> None:
    code = project_code(FIXTURE)
    assert "unchecked_hive(" in code
    assert re.search(r"hivevar\([^)]*default=", code)


def test_a_history_table_is_seeded() -> None:
    history = [path.stem for path in (FIXTURE / "references").glob("*.py")
               if re.search(r'^KIND = "history"', path.read_text(encoding="utf-8"),
                            re.MULTILINE)]
    assert history
    sent_csv = (FIXTURE / "admin" / "sent.csv").read_text(encoding="utf-8")
    assert [stem for stem in history if stem.replace("__", ".", 1) in sent_csv]


# --- Every Scheduled run runs at 8.10 ---------------------------------------------------------


@pytest.fixture(scope="module")
def scheduled_runs_at_8_10(
        tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Ran]]:
    """Each Scheduled run of a copy of the fixture, run at 8.10 as a scheduler runs it. The
    tests using it run on one worker (tests/workers.py)."""
    folder = tmp_path_factory.mktemp("in_use_at_8_10")
    copy = folder / "project"
    shutil.copytree(FIXTURE, copy)
    toolbox = generator().toolbox_8_10(folder / "toolbox")
    yield run_every_scheduled_run(copy, toolbox)
    shutil.rmtree(folder, ignore_errors=True)


def test_every_scheduled_run_runs_at_8_10(scheduled_runs_at_8_10: dict[str, Ran]) -> None:
    assert len(scheduled_runs_at_8_10) == 5
    assert failures(scheduled_runs_at_8_10) == {}
    assert [name for name, (_, _, rows) in scheduled_runs_at_8_10.items() if not rows] == []


# --- Upgraded to this version -----------------------------------------------------------------


@pytest.fixture(scope="module")
def upgraded_copy(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """A copy of the fixture, upgraded to this Toolbox's version by project.upgrade(), its
    clock pinned. The tests using it run on one worker (tests/workers.py)."""
    folder = tmp_path_factory.mktemp("in_use_upgraded")
    copy = folder / "project"
    shutil.copytree(FIXTURE, copy)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(importlib.import_module("sqlglot_composer.unchecked"), "now",
                      pinned_now)
        set_admin_log()
        patch.chdir(copy)
        project.upgrade()
    rewrite_what_awaits_its_step(copy)
    yield copy
    shutil.rmtree(folder, ignore_errors=True)


def test_the_upgrade_brings_it_to_this_version(upgraded_copy: Path) -> None:
    version = (upgraded_copy / "admin" / "project_version.txt").read_text(encoding="utf-8")
    assert version.splitlines()[0] == VERSION


def test_upgraded_every_file_is_where_it_was_or_in_admin_removed(upgraded_copy: Path) -> None:
    # admin/removed/<when>-upgrade_<version>/<its path>, as each Upgrade step keeps a file.
    removed = upgraded_copy / "admin" / "removed"
    kept = {path.relative_to(removed).as_posix().split("/", 1)[-1]
            for path in removed.rglob("*") if path.is_file()}
    lost = [relative for relative in files_of(FIXTURE)
            if not (upgraded_copy / relative).is_file() and relative not in kept]
    assert lost == []


def test_upgraded_every_tables_hive_is_the_same_byte_for_byte(upgraded_copy: Path) -> None:
    differing = []
    for folder in table_folders(upgraded_copy):
        notebook = folder / f"{folder.name}.ipynb"
        code = notebook_runner.code_cells(notebook)
        # Numbered from 1, as the runner counts code cells: the Project's, the logic and the
        # one that writes the Hive.
        numbered = list(enumerate(code, 1))
        logic = next(number for number, text in numbered if text.startswith("# logic"))
        hive = next(number for number, text in numbered if "export_hive(" in text)
        with use_toolbox_first(None):
            assert notebook_runner.run_notebook(notebook, {1, logic, hive}) == 0, folder.name
        hql = f"{folder.name}.hql"
        committed_hive = lf_bytes_of(FIXTURE / "tables" / folder.name / hql)
        if lf_bytes_of(folder / hql) != committed_hive:
            differing.append(folder.name)
    assert differing == []


def test_upgraded_every_scheduled_run_gives_the_same_rows(
        upgraded_copy: Path, scheduled_runs_at_8_10: dict[str, Ran]) -> None:
    after = run_every_scheduled_run(upgraded_copy, None)
    assert sorted(after) == sorted(scheduled_runs_at_8_10)
    assert failures(after) == {}
    assert ({name: rows for name, (_, _, rows) in after.items()}
            == {name: rows for name, (_, _, rows) in scheduled_runs_at_8_10.items()})
