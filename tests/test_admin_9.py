"""admin/ in 9 (toolbox-9-build ticket 08, B9, B11, B14 and planning 07 Q5).

`project_9.start()` makes a Project on 9's layout in the folder you're working in: `tables/`,
`building_blocks/`, `scheduled_runs/` and `admin/`, which keeps only `databases.py`, the
version file, `removed/`, `lineage/`, `templates/`, `log.csv`, `builder.html` and
`workbench.ipynb`. The workbench is the one daily notebook (B9) where you connect, name a table,
see its Hive, its rows and its lineage, and export it.
`admin/log.csv` is the one log (B11), `when`, `kind`, `table`, `what`:
a line for each Project action, written by `project_9.log_action(...)` (B14), and a line for
each Statement a table sends. The tests start a Project on disk, as a user does from a
notebook in its folder, and read back what the user sees.
"""

from __future__ import annotations

import ast
import contextlib
import csv
import datetime
import importlib
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest

from sqlglot_composer import (
    TOOLBOX_VERSION, builder_page, project_9, upgrades, workbook_formulas,
)
from sqlglot_composer.notebooks import read_cells
from sqlglot_composer.project_9 import Project

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer.tables_9 import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint"},
    key=["event_id"],
)
'''

JOB_TOTALS_FILE = '''"""mart_dev.job_totals - one row per job."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.tables_9 import SavedTable
from tables.ops.job_events import job_events

job_totals = SavedTable(
    "mart_dev.job_totals",
    columns={"job_id": "bigint"},
    location="/data/team/dev/job_totals",
)

KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(job_totals, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(job_events.job_id), FROM(job_events))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_totals), SELECT(job_events.job_id), FROM(job_events))
'''


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A folder worked in and on Python's path, as a notebook in it has it; its `tables`
    package forgotten afterwards, so each test imports its own."""
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    yield tmp_path
    for name in [each for each in sys.modules if each.split(".")[0] == "tables"]:
        del sys.modules[name]


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return path


def _log(root: Path) -> list[dict[str, str]]:
    with open(root / "admin" / "log.csv", encoding="utf-8", newline="") as rows:
        return list(csv.DictReader(rows))


def _with_a_table(root: Path) -> Project:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_totals.py", JOB_TOTALS_FILE)
    return Project(root)


# project_9.start(): 9's layout


def test_start_makes_the_four_folders_of_a_project(root: Path) -> None:
    project_9.start()
    for folder in ["tables", "building_blocks", "scheduled_runs", "admin"]:
        assert (root / folder).is_dir(), folder


def test_start_makes_what_admin_keeps(root: Path) -> None:
    project_9.start()
    admin = root / "admin"
    for folder in ["removed", "lineage", "templates"]:
        assert (admin / folder).is_dir(), folder
    for file in ["databases.py", "project_version.txt", "log.csv", "workbench.ipynb"]:
        assert (admin / file).is_file(), file


def test_start_installs_the_builder_from_the_projects_toolbox(
        root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    functions = workbook_formulas.FUNCTIONS
    monkeypatch.setitem(functions, "NEWLY_LEARNT", functions["ABS"])
    project_9.start()
    installed = root / "admin" / "builder.html"
    assert installed.is_file()
    assert installed.read_text(encoding="utf-8") == builder_page.builder_page()


def test_start_adds_a_missing_builder(root: Path) -> None:
    project_9.start()
    installed = root / "admin" / "builder.html"
    installed.unlink(missing_ok=True)

    project_9.start()
    assert installed.is_file()
    assert installed.read_text(encoding="utf-8") == builder_page.builder_page()
    assert "admin/builder.html" in _log(root)[-1]["what"]


def test_start_keeps_an_existing_builder(root: Path) -> None:
    project_9.start()
    installed = root / "admin" / "builder.html"
    installed.write_text("My own copy", encoding="utf-8")
    project_9.start()
    assert installed.read_text(encoding="utf-8") == "My own copy"


def test_start_makes_nothing_9_cuts(root: Path) -> None:
    project_9.start()
    assert not (root / "references").exists()
    for cut in ["registry.csv", "sent.csv", "admin_log.md", "workflows", "check_project.ipynb",
                "remove.ipynb", "scheduled_runs.ipynb", "run_tables.ipynb", "new_block.ipynb",
                "check_references.ipynb", "refresh_reference_sheet.ipynb"]:
        assert not (root / "admin" / cut).exists(), cut


def test_the_version_file_holds_the_toolbox_version_that_made_the_project(root: Path) -> None:
    project_9.start()
    # The version as upgrade() reads it, such as "8.13", on the file's first line.
    assert upgrades.project_version(root) == TOOLBOX_VERSION


def test_databases_py_gives_placeholder_settings_until_you_fill_them_in(root: Path) -> None:
    project_9.start()
    assert Project(root).dev["database"] == "<DEV_DATABASE>"
    assert Project(root).prod["database"] == "<PROD_DATABASE>"


def test_start_run_again_writes_over_no_file_of_yours(root: Path) -> None:
    project_9.start()
    databases = root / "admin" / "databases.py"
    databases.write_text('DEV = "my_dev"\nPROD = "my_prod"\n', encoding="utf-8")
    log_before = (root / "admin" / "log.csv").read_bytes()
    # Whether start() refuses or completes the Project, what is there is kept.
    with contextlib.suppress(FileExistsError):
        project_9.start()
    assert databases.read_text(encoding="utf-8") == 'DEV = "my_dev"\nPROD = "my_prod"\n'
    assert (root / "admin" / "log.csv").read_bytes().startswith(log_before)


# The templates you may edit


def test_start_writes_a_saved_tables_file_template_in_b1s_layout(root: Path) -> None:
    project_9.start()
    text = (root / "admin" / "templates" / "saved_table.py").read_text(encoding="utf-8")
    assert "SavedTable(" in text
    for line in ["KIND = ", "WRITE = ", "def write("]:
        assert line in text, line
    # A table's file in 9 is a module, not a notebook.
    assert '"cells"' not in text


def test_start_writes_a_scheduled_run_template(root: Path) -> None:
    project_9.start()
    assert (root / "admin" / "templates" / "scheduled_run.py").read_text(encoding="utf-8")


def test_the_templates_are_no_notebooks(root: Path) -> None:
    project_9.start()
    assert not list((root / "admin" / "templates").glob("*.ipynb"))


# admin/workbench.ipynb, as B9


def _workbench_code(root: Path) -> str:
    cells = read_cells(root / "admin" / "workbench.ipynb")
    return "\n".join(text for kind, text in cells if kind == "code")


def test_the_workbench_is_a_notebook_whose_code_cells_are_python(root: Path) -> None:
    project_9.start()
    cells = read_cells(root / "admin" / "workbench.ipynb")
    code = [text for kind, text in cells if kind == "code"]
    assert code
    for text in code:
        ast.parse(text)


def test_the_workbench_connects(root: Path) -> None:
    project_9.start()
    assert "connect(" in _workbench_code(root)


def test_the_workbench_names_a_table_of_the_project(root: Path) -> None:
    project_9.start()
    assert ".table(" in _workbench_code(root)


@pytest.mark.parametrize("call", [".hive()", ".preview(", ".lineage()", ".export()"])
def test_the_workbench_shows_the_tables_hive_rows_and_lineage_and_exports(
        root: Path, call: str) -> None:
    project_9.start()
    assert call in _workbench_code(root)


# admin/log.csv, as B11


def test_the_log_has_its_four_columns(root: Path) -> None:
    project_9.start()
    with open(root / "admin" / "log.csv", encoding="utf-8", newline="") as rows:
        assert next(csv.reader(rows)) == ["when", "kind", "table", "what"]


def test_start_is_the_logs_first_action(root: Path) -> None:
    project_9.start()
    lines = _log(root)
    assert len(lines) == 1
    assert lines[0]["kind"] == "action"
    assert "start" in lines[0]["what"]


def test_log_action_adds_one_action_line_naming_its_table(root: Path) -> None:
    project_9.start()
    project_9.log_action(root, "change", "mart_dev.job_totals", "added the column minutes")
    line = _log(root)[-1]
    assert line["kind"] == "action"
    assert line["table"] == "mart_dev.job_totals"
    assert "change" in line["what"]
    assert "added the column minutes" in line["what"]


def test_log_action_says_when(root: Path) -> None:
    project_9.start()
    project_9.log_action(root, "change", "mart_dev.job_totals", "added the column minutes")
    when = datetime.datetime.fromisoformat(_log(root)[-1]["when"])
    assert abs(datetime.datetime.now() - when) < datetime.timedelta(minutes=5)


def test_log_action_appends_and_keeps_the_lines_before(root: Path) -> None:
    project_9.start()
    project_9.log_action(root, "change", "mart_dev.job_totals", "first")
    project_9.log_action(root, "remove", "mart_dev.job_totals", "second")
    lines = _log(root)
    assert "first" in lines[-2]["what"]
    assert "second" in lines[-1]["what"]
    assert len(lines) == 3


def test_a_write_adds_a_sent_line_for_each_statement_it_sends(root: Path) -> None:
    project_9.start()
    table = _with_a_table(root).table("mart_dev.job_totals")
    sent: list[str] = []
    table.write(sent.append)
    lines = [line for line in _log(root) if line["kind"] == "sent"]
    assert len(lines) == len(sent) == 1
    assert lines[0]["table"] == "mart_dev.job_totals"


def test_a_preview_adds_a_sent_line(root: Path) -> None:
    project_9.start()
    table = _with_a_table(root).table("mart_dev.job_totals")
    table.preview(lambda hive: pd.DataFrame({"job_id": [1]}))
    lines = [line for line in _log(root) if line["kind"] == "sent"]
    assert len(lines) == 1
    assert lines[0]["table"] == "mart_dev.job_totals"


def test_a_table_outside_a_started_project_sends_and_logs_nothing(root: Path) -> None:
    table = _with_a_table(root).table("mart_dev.job_totals")
    sent: list[str] = []
    table.write(sent.append)
    assert len(sent) == 1
    assert not (root / "admin" / "log.csv").exists()


def test_the_workbench_shows_how_to_create_the_table_in_the_warehouse(root: Path) -> None:
    project_9.start()
    code = _workbench_code(root)
    assert "table.create(execute)" in code
    assert re.search(r"(?m)^#? ?from warehouse import .*\bexecute\b", code)
