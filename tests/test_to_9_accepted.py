"""The Upgrade to 9, accepted: a Project "converts nicely" (the Toolbox 9 build map's Notes).

Ticket 27's three acceptance tests, each on five Projects upgraded whole to 9 by
Project.upgrade(): both Example projects as 8.10 left them, both as 8.13 left them, and the
in-use 8.10 Project, `tests/in_use/8.10/`.

- Every table's Hive is the same byte for byte: the .hql the old Toolbox exported is carried
  as it was, and the table's file of 9 exports the same create() and the same writes. A
  converted table's script and compare's report are carried beside it (ticket 86).
- Every Scheduled run, run as a scheduler runs it, gives the same rows. An Example project's
  runs write to one stand-in warehouse, and each table they wrote holds the same rows. The
  in-use Project's run on the Example database, as they did when 8.10's rows were recorded in
  `tests/in_use/8.10.expected.json`, and send the same writes: one of its Unchecked statements
  is Hive the stand-in can't run.
- Every file is in 9's layout or in admin/removed/, and none of the user's is lost.

What each Scheduled run gave before is in `tests/fixtures/to_9_scheduled_runs.json`, recorded
once by the 8.10 and 8.13 Toolboxes themselves, on the same stand-in, so no test here needs
8.x's shell. By Project, then by Scheduled run:

    {"parameters": {<name>: <text a scheduler passes>},
     "results": {<Run day, or "" for a run with no loop>: {<name>: <its columns and rows>}},
     "written": {<table>: <its columns and rows>}}

and for the in-use Project `{"sent": [<each Hive execute was given>]}`.
"""

from __future__ import annotations

import contextlib
import importlib
import json
import re
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import example_database
import in_use_project
import notebook_runner
import pandas as pd
import pytest
import test_one_import
import test_upgrades
from conftest import ROOT, project_on_the_path, toolbox_module
from workflow_warehouse import Warehouse

from sqlglot_composer import project, set_admin_log
from sqlglot_composer.project_files import ORIGINAL_DATABASE
from sqlglot_composer.saved_tables import SavedTable

IN_USE = "in_use/8.10"
# Each Project the Upgrade must convert, by its name in the record: its frozen folder.
FROZEN = {
    "8.10/starter": ROOT / "tests" / "upgrade_from" / "8.10" / "starter",
    "8.10/intermediate": ROOT / "tests" / "upgrade_from" / "8.10" / "intermediate",
    "8.13/starter": ROOT / "tests" / "upgrade_from" / "8.13" / "starter",
    "8.13/intermediate": ROOT / "tests" / "upgrade_from" / "8.13" / "intermediate",
    IN_USE: ROOT / "tests" / "in_use" / "8.10",
}
RECORD = ROOT / "tests" / "fixtures" / "to_9_scheduled_runs.json"
# The line above each step in a .hql, such as "-- 1 of 2: create()": what is above the first is
# the header, which names the file and the call that wrote it, so 9 words it its own way.
STEP_LINE = re.compile(r"^-- \d+ of \d+: .*\n", re.MULTILINE)
# Where 9 keeps a file that project.start() doesn't make.
LAYOUT_OF_9 = re.compile(
    r"README\.md"
    r"|tables/\w+/\w+\.(py|hql|hivevars|original\.hql|compare\.md)|tables/reference_sheet\.csv"
    r"|building_blocks/(prod/)?\w+\.py"
    r"|scheduled_runs/(\w+)/\3\.(ipynb|hql)"
    r"|admin/lineage/lineage_state\.csv"
    r"|admin/upgrade_(8\.11|8\.12|8\.13|9\.0)\.md"
    r"|admin/removed/.+")
LINEAGE_STATE = "admin/lineage/lineage_state.csv"


@pytest.fixture(scope="module", params=list(FROZEN))
def upgraded(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
             ) -> Iterator[tuple[str, Path]]:
    """Each Project by its name, and a copy of it upgraded to 9. The tests only read it."""
    folder = tmp_path_factory.mktemp("to_9")
    copy = shutil.copytree(FROZEN[request.param], folder / "project",
                           ignore=shutil.ignore_patterns("__pycache__"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(toolbox_module("unchecked"), "now", lambda: test_upgrades.NOW)
        set_admin_log()
        test_upgrades._upgrade_with_9(copy, patch)
    yield request.param, copy
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture
def name(upgraded: tuple[str, Path]) -> str:
    """The Project's name in the record."""
    return upgraded[0]


@pytest.fixture
def copy(upgraded: tuple[str, Path], tmp_path: Path) -> Path:
    """The upgraded Project, copied again for a test that writes in it."""
    return shutil.copytree(upgraded[1], tmp_path / "project",
                           ignore=shutil.ignore_patterns("__pycache__"))


def files_of(folder: Path) -> dict[str, bytes]:
    """Each file of a Project by its path, a __pycache__ left out."""
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in folder.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts}


def hive_files_before(name: str) -> dict[str, Path]:
    """The .hql the old Toolbox exported for each table, by the table's name."""
    found = {path.stem.replace("__", ".", 1): path
             for path in FROZEN[name].glob("tables/*/*.hql")}
    assert found
    return found


def conversion_files_before(name: str) -> dict[str, bytes]:
    """What 8.x kept of each converted table, its script and compare's report, by where 9 keeps
    it: beside the table's file (ticket 86)."""
    return {carried_to(path.parts[-3].replace("__", ".", 1), end): path.read_bytes()
            for file, end in (("statement.hql", ".original.hql"), ("compare.md", ".compare.md"))
            for path in FROZEN[name].glob(f"tables/*/conversion/{file}")}


def without_its_database(script: bytes) -> bytes:
    """An .original.hql without the first line the Upgrade adds where its script names tables
    with no Database."""
    first, _, rest = script.partition(b"\n")
    return rest if first.startswith(ORIGINAL_DATABASE.encode()) else script


def carried_to(table: str, end: str) -> str:
    """Where 9 keeps a table's file: tables/mart/team_days.py for "mart.team_days", ".py"."""
    return f"tables/{table.replace('.', '/')}{end}"


def hive_of(hql: bytes) -> str:
    """A .hql file's text from its first step on, without its header."""
    text = hql.replace(b"\r\n", b"\n").decode("utf-8")
    first = STEP_LINE.search(text)
    assert first, text
    return text[first.start():]


# --- Every table's Hive -----------------------------------------------------------------------


def test_every_tables_exported_hive_is_carried_byte_for_byte(
        upgraded: tuple[str, Path]) -> None:
    name, copy = upgraded
    after = files_of(copy)
    before = {carried_to(table, ".hql"): path.read_bytes()
              for table, path in hive_files_before(name).items()}
    assert {path: hive for path, hive in after.items()
            if path.startswith("tables/") and path.endswith(".hql")
            and not path.endswith(".original.hql")} == before
    assert {path: without_its_database(content) for path, content in after.items()
            if path.startswith("tables/") and path.endswith((".original.hql", ".compare.md"))
            } == conversion_files_before(name)


def test_every_table_exports_the_same_create_and_writes(name: str, copy: Path) -> None:
    before = {table: hive_of(path.read_bytes())
              for table, path in hive_files_before(name).items()}
    with project_on_the_path(copy, test_upgrades.PROJECT_MODULES):
        # A Run value may read the warehouse, as the workbench would have connected it.
        importlib.import_module("warehouse").connect(example_database)
        saved = {str(table._name): table for table in project.Project(copy).tables
                 if isinstance(table, SavedTable)}
        assert sorted(saved) == sorted(before)
        for table in saved.values():
            SavedTable.export(table)
    after = {table: hive_of((copy / carried_to(table, ".hql")).read_bytes())
             for table in before}
    assert after == before


def test_every_file_the_upgrade_leaves_imports_from_the_toolbox_itself(
        upgraded: tuple[str, Path]) -> None:
    """No file holds a working name of 9's or imports from a file inside the Toolbox."""
    assert test_one_import.wrong_imports(upgraded[1]) == []


# --- Every Scheduled run ----------------------------------------------------------------------


def run_as_a_scheduler(notebook: Path, parameters: dict[str, str]
                       ) -> dict[str, dict[str, dict[str, object]]]:
    """Run a Scheduled run's cells top to bottom from its folder, its parameters given as text
    after the cell tagged parameters: each result as text, by Run day and name, the Run day ""
    for a run with no loop."""
    cells = notebook_runner.code_cells(notebook)
    if parameters:
        tagged = notebook_runner.parameters_cell(notebook)
        assert tagged is not None
        cells.insert(tagged, notebook_runner.parameters_text(parameters))
    namespace: dict[str, object] = {"__name__": "__main__"}
    with (project_on_the_path(notebook.parent, test_upgrades.PROJECT_MODULES),
          contextlib.chdir(notebook.parent)):
        for source in cells:
            notebook_runner.run_cell(source, namespace)
    results = namespace["results"]
    assert isinstance(results, dict)
    if any(isinstance(rows, pd.DataFrame) for rows in results.values()):
        results = {"": results}
    return {str(day): {name: in_use_project.as_text(rows) for name, rows in of_the_day.items()}
            for day, of_the_day in results.items()}


def scheduled_runs_of(name: str) -> list[str]:
    """The Scheduled runs the frozen Project holds."""
    return sorted(path.parent.name for path in FROZEN[name].glob("scheduled_runs/*/*.ipynb"))


@pytest.mark.parametrize("upgraded", ["8.10/intermediate", "8.13/intermediate"], indirect=True)
def test_every_scheduled_run_gives_and_writes_the_same_rows(
        name: str, copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = json.loads(RECORD.read_text(encoding="utf-8"))[name]
    after = {}
    for run in scheduled_runs_of(name):
        warehouse = Warehouse(database="ops")
        examples = set(warehouse.tables)
        # Each table is made first, by the create() the old Toolbox exported.
        for path in hive_files_before(name).values():
            create = STEP_LINE.split(hive_of(path.read_bytes()))[1]
            warehouse.execute(create)
        monkeypatch.setattr(example_database, "query", warehouse.query)
        monkeypatch.setattr(example_database, "execute", warehouse.execute)
        parameters = before[run]["parameters"]
        results = run_as_a_scheduler(copy / "scheduled_runs" / run / f"{run}.ipynb",
                                     parameters)
        written = {}
        for table in sorted(set(warehouse.tables) - examples):
            rows = in_use_project.as_text(warehouse.rows_of(table))
            if rows["rows"]:
                written[table] = {**rows, "rows": sorted(rows["rows"])}
        after[run] = {"parameters": parameters, "results": results, "written": written}
    assert after == before


@pytest.mark.parametrize("upgraded", [IN_USE], indirect=True)
def test_every_in_use_scheduled_run_gives_the_same_rows_and_sends_the_same_writes(
        name: str, copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    recorded = json.loads((ROOT / "tests" / "in_use" / "8.10.expected.json")
                          .read_text(encoding="utf-8"))["scheduled_runs"]
    sent_before = json.loads(RECORD.read_text(encoding="utf-8"))[name]
    before = {run: {"results": {"": each["rows"]}, "sent": sent_before[run]["sent"]}
              for run, each in recorded.items()}
    execute = example_database.execute
    after = {}
    for run in scheduled_runs_of(name):
        sent: list[str] = []

        def keep_and_execute(hive: str, sent: list[str] = sent) -> None:
            sent.append(hive)
            execute(hive)

        monkeypatch.setattr(example_database, "execute", keep_and_execute)
        results = run_as_a_scheduler(copy / "scheduled_runs" / run / f"{run}.ipynb",
                                     recorded[run]["parameters"])
        after[run] = {"results": results, "sent": sent}
    assert after == before


def sends_kept(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Each Hive the Example database is sent from now on, through query or execute."""
    sent: list[str] = []
    for name in ("query", "execute"):
        send = getattr(example_database, name)

        def keep_and_send(hive: str, send: Callable[[str], object] = send) -> object:
            sent.append(hive)
            return send(hive)

        monkeypatch.setattr(example_database, name, keep_and_send)
    return sent


@pytest.mark.parametrize("upgraded", [IN_USE], indirect=True)
def test_an_upgraded_run_passes_over_an_empty_start_from(
        copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """8.x's parameters cell has START_FROM, which 9 has no use for: "" sends the whole run."""
    sent = sends_kept(monkeypatch)
    notebook = copy / "scheduled_runs" / "team_costs" / "team_costs.ipynb"
    without = run_as_a_scheduler(notebook, {})
    whole = list(sent)
    sent.clear()
    assert run_as_a_scheduler(notebook, {"START_FROM": ""}) == without
    assert whole
    assert sent == whole


@pytest.mark.parametrize("given_by", ["the scheduler", "the parameters cell"])
@pytest.mark.parametrize("upgraded", [IN_USE], indirect=True)
def test_an_upgraded_run_given_a_start_from_is_refused_before_anything_is_sent(
        copy: Path, given_by: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """In 8.x it left out the writes before the table it names. Sent whole, an append before
    it would add its rows again."""
    sent = sends_kept(monkeypatch)
    notebook = copy / "scheduled_runs" / "team_costs" / "team_costs.ipynb"
    parameters = {"START_FROM": "mart_dev.budgets_per_job"}
    if given_by == "the parameters cell":
        text = notebook.read_text(encoding="utf-8")
        empty = 'START_FROM: str = \\"\\"'
        assert text.count(empty) == 1
        notebook.write_text(
            text.replace(empty, 'START_FROM: str = \\"mart_dev.budgets_per_job\\"'),
            encoding="utf-8")
        parameters = {}
    with pytest.raises(ValueError, match="START_FROM") as refused:
        run_as_a_scheduler(notebook, parameters)
    assert sent == []
    said = str(refused.value)
    assert "mart_dev.budgets_per_job" in said
    assert "log.done()" in said
    assert "days = [" in said


# --- Every file -------------------------------------------------------------------------------


def test_every_file_is_in_9s_layout_or_in_admin_removed(
        upgraded: tuple[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, copy = upgraded
    monkeypatch.chdir(tmp_path)
    project.start()
    started = files_of(tmp_path)
    assert [path for path in files_of(copy)
            if path not in started and not LAYOUT_OF_9.fullmatch(path)] == []


def test_every_table_and_source_has_its_one_file(upgraded: tuple[str, Path]) -> None:
    name, copy = upgraded
    tables = [path.stem.replace("__", ".", 1)
              for path in FROZEN[name].glob("references/*__*.py") if path.stem != "__init__"]
    assert tables
    assert (sorted(path for path in files_of(copy) if re.fullmatch(r"tables/\w+/\w+\.py", path))
            == sorted(carried_to(table, ".py") for table in tables))


def test_every_file_you_had_is_kept_as_it_was(upgraded: tuple[str, Path]) -> None:
    name, copy = upgraded
    after = files_of(copy)
    # admin/removed/<when>-upgrade_<version>/<its path>, as each step keeps a file.
    archived = {(path.split("/", 3)[-1], content) for path, content in after.items()
                if re.match(r"admin/removed/[^/]+-upgrade_[\d.]+/", path)}
    lost = []
    for path, content in files_of(FROZEN[name]).items():
        stays = after.get(path) == content
        # The Upgrade adds what it recorded under the rows the Lineage state held.
        added_to = path == LINEAGE_STATE and after[path].startswith(content)
        if not (stays or added_to or (path, content) in archived):
            lost.append(path)
    assert lost == []


def test_the_checklist_gives_no_box_to_code_that_works_as_it_did(
        upgraded: tuple[str, Path]) -> None:
    """No Scheduled run, Table notebook or script here finds tables by their folders or sends a
    write of its own, so none is named, however much of the user's code there is."""
    root = upgraded[1]
    to_do = (root / "admin/upgrade_9.0.md").read_text(encoding="utf-8").split(
        "## For you to do")[1]
    boxes = [line for line in to_do.splitlines() if line.startswith("- [ ] ")]
    assert boxes
    code = re.compile(r"scheduled_runs/|tables/\w+/\w+\.ipynb")
    assert [box for box in boxes if code.search(box)] == []
    assert "# UPGRADE 9.0:" not in to_do


def test_the_checklist_names_how_many_decisions_still_wait(copy: Path) -> None:
    """Its "For you to do" says it when any wait, as project.check() lists them."""
    with project_on_the_path(copy, test_upgrades.PROJECT_MODULES):
        checked = project.Project(copy).check().lines
    waiting = len([line for line in checked
                   if "its Decision line" in line and "waits on" in line])
    checklist = (copy / "admin/upgrade_9.0.md").read_text(encoding="utf-8")
    to_do = checklist.split("## For you to do")[1]

    named = re.search(r"\b(\d+) Decisions?\b", to_do)
    assert int(named[1] if named else 0) == waiting
    assert not (waiting and "nothing changed by hand" in to_do)
