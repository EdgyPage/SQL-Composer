"""Ticket 17, B10. Run just the chosen cell of admin/onboarding.ipynb, from admin/."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import ModuleType

import example_database
import pytest
import test_builder_page as builder
from conftest import project_on_the_path, run_admin_notebook
from formula_workbook import saved
from standing_in import stand_in_query
from test_compare_9 import ONE_RUN, report
from test_project_9 import DATABASES_FILE

from sqlglot_composer import onboarding, project_9
from sqlglot_composer.notebooks import read_cells, write_cell_text
from sqlglot_composer.project_templates import CONNECT_PLACEHOLDER


@pytest.fixture
def notebook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    project_9.start()
    admin = tmp_path / "admin"
    (admin / "databases.py").write_text(DATABASES_FILE, encoding="utf-8")
    # The Example database with one converted table already filled for comparison.
    connection = ModuleType("team_connection")
    connection.query = stand_in_query({"ops.job_events": ["dt=2026-09-24"]},
                                      {"mart_dev.checked_run": ONE_RUN})
    connection.execute = pytest.fail
    monkeypatch.setitem(sys.modules, "team_connection", connection)
    return admin / "onboarding.ipynb"


def action_cell(notebook: Path, action: str) -> str:
    [cell] = [text for kind, text in read_cells(notebook)
              if kind == "code" and f"{action}(" in text]
    return cell.replace(CONNECT_PLACEHOLDER, "import team_connection\nconnect(team_connection)")


def run_alone(notebook: Path, cell: str) -> None:
    # Forget previous tables. The cell itself must put the Project on Python's path.
    with project_on_the_path(notebook.parent, ("tables",)):
        run_admin_notebook(notebook, cells=[cell])


def test_start_restores_a_missing_notebook_and_keeps_my_edits(notebook: Path) -> None:
    original = read_cells(notebook)
    notebook.unlink()
    project_9.start()
    assert read_cells(notebook) == original

    write_cell_text(notebook, 1, "# My notes")
    edited = notebook.read_bytes()
    project_9.start()
    assert notebook.read_bytes() == edited


def test_the_add_table_cell_reads_the_source_columns(notebook: Path, tmp_path: Path) -> None:
    run_alone(notebook, action_cell(notebook, "add_table"))
    source = tmp_path / "tables/ops/job_events.py"
    assert "event_id" in source.read_text(encoding="utf-8")


def test_the_hive_cell_takes_one_overwrite_answer_per_file(
        notebook: Path, tmp_path: Path) -> None:
    cell = action_cell(notebook, "convert")
    drawing_path = "tables/mart_dev/slow.drawing.json"
    hive_path = "tables/mart_dev/slow.hql"
    (tmp_path / drawing_path).parent.mkdir()
    (tmp_path / drawing_path).write_bytes(b"{}\r\n")
    (tmp_path / hive_path).write_bytes(b"-- My old Hive\r\n")
    with pytest.raises(FileExistsError) as stopped:
        run_alone(notebook, cell)
    assert drawing_path in str(stopped.value) and hive_path in str(stopped.value)

    answers = {drawing_path: "keep", hive_path: "overwrite"}
    run_alone(notebook, cell.replace("OVERWRITE = {}", f"OVERWRITE = {answers!r}"))
    assert (tmp_path / drawing_path).read_bytes() == b"{}\r\n"
    assert (tmp_path / "tables/mart_dev/slow.py").is_file()
    assert "FROM ops.job_events" in (tmp_path / hive_path).read_text(encoding="utf-8")


def test_the_builder_link_and_the_builder_or_copilot_workbook_cell(
        notebook: Path, tmp_path: Path) -> None:
    text = "\n".join(text for kind, text in read_cells(notebook) if kind == "markdown")
    assert "Copilot" in text
    assert re.search(r"\[[^\]\n]+\]\((?:\./)?builder\.html\)", text)
    page = notebook.with_name("builder.html").read_text(encoding="utf-8")
    step = builder.steps_of(page)["pick"]
    workbook = saved(builder.workbook_of("pick", step))
    notebook.with_name("drawing.xlsx").write_bytes(workbook)

    run_alone(notebook, action_cell(notebook, "convert_workbook"))
    hive = tmp_path / "tables/mart_dev/result.hql"
    assert "duration_mins AS mins" in hive.read_text(encoding="utf-8")


def test_the_compare_cell_opens_a_table_converted_earlier(
        notebook: Path, tmp_path: Path) -> None:
    cell = action_cell(notebook, "compare")
    hive = "SELECT run_id, job_id FROM ops.job_runs WHERE run_id = 102"
    with project_on_the_path(tmp_path, ("tables",)):
        onboarding.convert("checked_run", hive, query=example_database.query)

    run_alone(notebook, cell.replace("mart_dev.slow", "mart_dev.checked_run"))
    assert "give the same rows: 1 row each" in report(tmp_path, "checked_run")


def test_the_notebook_says_when_to_create_the_table_and_no_cell_writes_to_the_warehouse(
        notebook: Path) -> None:
    cells = read_cells(notebook)
    text = "\n".join(text for kind, text in cells if kind == "markdown")
    assert "table.create(execute)" in text
    assert "no action to create it" not in " ".join(text.split())
    code = "\n".join(text for kind, text in cells if kind == "code")
    assert "execute" not in code and ".create(" not in code
