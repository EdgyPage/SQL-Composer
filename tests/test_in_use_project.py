"""An in-use 8.10 Project, as a fixture: `tests/in_use/8.10/`.

Toolbox 8.13's ticket 05. The frozen Example projects in tests/upgrade_from/ are clean,
generated Projects; the user's is not. `tests/in_use/8.10/` is a Project made and used by the
8.10 Toolbox exactly as main held it (main's 8.10 export, c40a01e6), anonymized, on the Example
database's tables so it runs offline, shaped like the user's at work: five Scheduled runs, every
one working, two to three dozen Table references and Tables, a convert batch left open and one
finished, a promoted table, and the rest of what a Project gathers in use.

`tools/in_use_project.py <toolbox_folder> <out_folder>` wrote it, once, on dev, with 8.10's
`sqlglot_composer/` and `example_database/` in `<toolbox_folder>`; the fixture is frozen, as
tests/upgrade_from/ is, and no test writes it again. These tests read its `main(arguments)`,
which gives back 1 and writes nothing for an `<out_folder>` that holds anything, and run on CI
with no 8.10 at hand.

What 8.10 gave is recorded beside the fixture, outside it, in `tests/in_use/8.10.expected.json`:

    {"tables": {<table folder>: <its Hive, as export_hive wrote it>},
     "scheduled_runs": {<name>: {"parameters": {<name>: <text a scheduler passes>},
                                 "rows": {<result>: {"columns": [...], "rows": [[...]]}}}}}

each value of a row as text. The three acceptance tests (the Toolbox 9 build map's Notes)
upgrade a copy to this Toolbox's version and compare it with that record: every table's Hive
the same byte for byte, every Scheduled run the same rows, and every file either where it was
or in admin/removed/.
"""

from __future__ import annotations

import ast
import datetime
import importlib
import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import notebook_runner
import pytest
from conftest import rewrite_what_awaits_its_step

import sqlglot_composer
from sqlglot_composer import project, set_admin_log

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "in_use" / "8.10"
EXPECTED = ROOT / "tests" / "in_use" / "8.10.expected.json"
GENERATOR = "tools/in_use_project.py"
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
# A table a script reads given an alias: FROM or JOIN, its name, then a word that starts no
# clause, with AS or without.
ALIASED = re.compile(r"\b(?:FROM|JOIN)\s+[\w.]+(?:\s+AS)?\s+"
                     r"(?!(?:ON|WHERE|GROUP|ORDER|LEFT|RIGHT|INNER|FULL|CROSS|JOIN|LIMIT|UNION)\b)"
                     r"\w+", re.IGNORECASE)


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


def expected() -> dict:
    """What 8.10 gave, as tests/in_use/8.10.expected.json records it."""
    return json.loads(EXPECTED.read_text(encoding="utf-8"))


def run_every_scheduled_run(root: Path) -> dict[str, tuple[
        str, BaseException | None, dict[str, dict[str, list[str] | list[list[str]]]]]]:
    """Each Scheduled run of the Project at `root`, run as a scheduler runs it, by the
    generator's run_as_a_scheduler, the one that recorded 8.10's rows, with the parameters 8.10
    was given, as recorded, by its name."""
    recorded = expected()["scheduled_runs"]
    return {name: generator().run_as_a_scheduler(
                notebook, recorded.get(name, {}).get("parameters", {}))
            for name, notebook in scheduled_runs(root).items()}


def failures(ran: dict[str, tuple[
        str, BaseException | None, dict[str, dict[str, list[str] | list[list[str]]]]]]
             ) -> dict[str, str]:
    """Each Scheduled run that stopped at an error, by name: its error and the end of what it
    printed."""
    return {name: f"{error!r}\n{printed[-2000:]}"
            for name, (printed, error, _) in ran.items() if error is not None}


# --- The fixture, frozen, and its generator ---------------------------------------------------


def test_the_fixture_is_a_project_8_10_wrote() -> None:
    version = (FIXTURE / "admin" / "project_version.txt").read_text(encoding="utf-8")
    assert version.splitlines()[0] == "8.10"


def test_what_8_10_gave_is_recorded_outside_the_project_folder() -> None:
    assert EXPECTED.is_file()
    assert FIXTURE not in EXPECTED.parents


def test_the_generator_refuses_a_folder_that_holds_anything(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "kept.txt").write_text("the user's", encoding="utf-8")
    assert generator().main([str(tmp_path / "toolbox_8_10"), str(out)]) == 1
    assert files_of(out) == ["kept.txt"]


def test_the_generator_runs_no_git_and_reaches_nothing_new() -> None:
    # No subprocess (so no git), and no reviewed site in either reader's list.
    tools = importlib.import_module("offline_policy"), importlib.import_module("code_audit")
    assert (ROOT / GENERATOR).is_file()
    assert "subprocess" not in (ROOT / GENERATOR).read_text(encoding="utf-8")
    assert [entry for entry in tools[0].ALLOWED if entry.file == GENERATOR] == []
    assert [entry for entry in tools[1].AUDITED if entry.file == GENERATOR] == []


# --- What it holds ----------------------------------------------------------------------------


def test_it_holds_five_scheduled_runs_each_recorded_with_its_rows() -> None:
    runs = scheduled_runs(FIXTURE)
    assert len(runs) == 5
    recorded = expected()["scheduled_runs"]
    assert sorted(recorded) == sorted(runs)
    assert [name for name, run in recorded.items() if not run["rows"]] == []


def test_it_holds_two_to_three_dozen_table_references_and_tables() -> None:
    # A Table reference's file is db__table.py; ops.py and its like index a Database's.
    references = list((FIXTURE / "references").glob("*__*.py"))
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
    recorded = expected()["scheduled_runs"]
    dated = [name for name, notebook in scheduled_runs(FIXTURE).items()
             if re.search(r"run_values=\{\s*[^}\s]", code_of(notebook))
             and any(ISO_DAY.fullmatch(value)
                     for value in recorded.get(name, {}).get("parameters", {}).values())]
    assert dated


def test_a_convert_batch_of_six_staging_tables() -> None:
    # The 8.12 map's Q3: a script of six Staging tables with no aliases, as the user met it.
    convert = FIXTURE / "admin" / "workflows" / "convert"
    scripts = [path.read_text(encoding="utf-8")
               for path in sorted(convert.rglob("scripts/*.hql"))]
    six = [script for script in scripts if len(STAGING_WRITE.findall(script)) >= 6]
    assert six
    assert [script for script in six if not ALIASED.search(script)]


def test_a_batch_left_open_and_one_finished() -> None:
    convert = FIXTURE / "admin" / "workflows" / "convert"
    assert list((convert / "finished").glob("*/batch.md"))
    assert list(convert.glob("*/batch.md"))


def test_decisions_are_answered_in_the_convert_notebook() -> None:
    cells = notebook_runner.code_cells(
        FIXTURE / "admin" / "workflows" / "convert" / "convert.ipynb")
    decisions = [cell for cell in cells if cell.startswith("DECISIONS =")]
    assert len(decisions) == 1
    assignment = ast.parse(decisions[0]).body[0]
    assert isinstance(assignment, ast.Assign)
    answered = ast.literal_eval(assignment.value)
    # Every table, then each of the six Staging tables and the one they feed, by its own name.
    assert "all_tables" in answered
    dev = generator().DEV["database"]
    assert len([name for name in answered if name.startswith(f"{dev}.")]) >= 6


def test_a_table_is_promoted_into_the_prod_database() -> None:
    promoted = json.loads((FIXTURE / "admin" / "workflows" / "promote" / "promoted.json")
                          .read_text(encoding="utf-8"))
    prod, dev = generator().PROD["database"], generator().DEV["database"]
    assert promoted
    assert [name for name in promoted if not name.startswith(f"{prod}.")] == []
    assert [run["dev"] for run in promoted.values()
            if not run["dev"].startswith(f"{dev}.")] == []
    folders = [folder.name for folder in table_folders(FIXTURE)]
    assert [name for name in promoted if generator().stem(name) not in folders] == []


def test_a_removed_tables_notebook_and_reference_are_in_admin_removed() -> None:
    removed = files_of(FIXTURE / "admin" / "removed")
    assert [path for path in removed if path.endswith(".ipynb")]
    assert [path for path in removed if path.count("/") == 0 and path.endswith(".py")]


def test_each_saved_tables_hive_is_recorded_as_8_10_wrote_it() -> None:
    hive = {folder.name: (folder / f"{folder.name}.hql").read_text(encoding="utf-8")
            for folder in table_folders(FIXTURE)}
    recorded = {name: text.replace("\r\n", "\n")
                for name, text in expected()["tables"].items()}
    assert recorded == {name: text.replace("\r\n", "\n") for name, text in hive.items()}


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
    assert [stem for stem in history if generator().table_name(stem) in sent_csv]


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


def test_the_upgrade_runs_8_13s_step_giving_it_admin_run_logs(upgraded_copy: Path) -> None:
    # Toolbox 8.13's ticket 06: its step adds the notebook that collates the Run logs.
    assert (upgraded_copy / "admin" / "upgrade_8.13.md").is_file()
    assert (upgraded_copy / "admin" / "run_logs.ipynb").is_file()


def test_upgraded_every_file_is_where_it_was_or_in_admin_removed(upgraded_copy: Path) -> None:
    # admin/removed/<when>-upgrade_<version>/<its path>, as each Upgrade step keeps a file.
    removed = upgraded_copy / "admin" / "removed"
    kept = {path.relative_to(removed).as_posix().split("/", 1)[-1]
            for path in removed.rglob("*") if path.is_file()}
    lost = [relative for relative in files_of(FIXTURE)
            if not (upgraded_copy / relative).is_file() and relative not in kept]
    assert lost == []


def test_upgraded_every_tables_hive_is_the_same_byte_for_byte(upgraded_copy: Path) -> None:
    tables = expected()["tables"]
    differing = []
    for folder in table_folders(upgraded_copy):
        notebook = folder / f"{folder.name}.ipynb"
        code = notebook_runner.code_cells(notebook)
        # Numbered from 1, as the runner counts code cells: the Project's, the logic and the
        # one that writes the Hive.
        numbered = list(enumerate(code, 1))
        logic = next(number for number, text in numbered if text.startswith("# logic"))
        hive = next(number for number, text in numbered if "export_hive(" in text)
        with generator().the_projects_modules_forgotten():
            assert notebook_runner.run_notebook(notebook, {1, logic, hive}) == 0, folder.name
        recorded = tables[folder.name].replace("\r\n", "\n").encode("utf-8")
        if lf_bytes_of(folder / f"{folder.name}.hql") != recorded:
            differing.append(folder.name)
    assert sorted(tables) == [folder.name for folder in table_folders(upgraded_copy)]
    assert differing == []


def test_upgraded_every_scheduled_run_gives_the_same_rows(upgraded_copy: Path) -> None:
    recorded = expected()["scheduled_runs"]
    after = run_every_scheduled_run(upgraded_copy)
    assert sorted(after) == sorted(recorded)
    assert failures(after) == {}
    assert ({name: rows for name, (_, _, rows) in after.items()}
            == {name: run["rows"] for name, run in recorded.items()})
