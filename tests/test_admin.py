"""admin/ in 9 (toolbox-9-build ticket 08, B9, B11, B14 and planning 07 Q5).

`project.start()` makes a Project on 9's layout in the folder you're working in: `tables/`,
`building_blocks/`, `scheduled_runs/` and `admin/`, which keeps only `databases.py`, the
version file, `removed/`, `lineage/`, `templates/`, `log.csv` and
`workbench.ipynb`. The workbench is the one daily notebook (B9) where you connect, name a table,
see its Hive, its rows and its lineage, and export it.
`admin/log.csv` is the one log (B11), `when`, `kind`, `table`, `what`:
a line for each Project action, written by `project.log_action(...)` (B14), and a line for
each Statement a table sends. The tests start a Project on disk, as a user does from a
notebook in its folder, and read back what the user sees.
"""

from __future__ import annotations

import ast
import contextlib
import csv
import datetime
import importlib
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest

from sqlglot_composer import (
    TOOLBOX_VERSION, admin, project, project_log, run_execute, run_query,
    unchecked_hive, upgrades,
)
from sqlglot_composer.notebooks import read_cells
from sqlglot_composer.project import Project

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer.saved_tables import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint"},
    key=["event_id"],
)
'''

JOB_TOTALS_FILE = '''"""mart_dev.job_totals - one row per job."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.saved_tables import SavedTable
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


# project.start(): 9's layout


def test_start_makes_the_four_folders_of_a_project(root: Path) -> None:
    project.start()
    for folder in ["tables", "building_blocks", "scheduled_runs", "admin"]:
        assert (root / folder).is_dir(), folder


def test_start_makes_what_admin_keeps(root: Path) -> None:
    project.start()
    admin = root / "admin"
    for folder in ["removed", "lineage", "templates"]:
        assert (admin / folder).is_dir(), folder
    for file in ["databases.py", "project_version.txt", "log.csv", "workbench.ipynb"]:
        assert (admin / file).is_file(), file


def test_start_writes_no_builder_page_as_sql_builder_is_a_notebooks(root: Path) -> None:
    said = str(project.start())
    assert not [path for path in root.rglob("*") if "builder" in path.name]
    assert "SQLBuilder()" in said and "builder.html" not in said


def test_start_makes_nothing_9_cuts(root: Path) -> None:
    project.start()
    assert not (root / "references").exists()
    for cut in ["registry.csv", "sent.csv", "admin_log.md", "workflows", "check_project.ipynb",
                "remove.ipynb", "scheduled_runs.ipynb", "run_tables.ipynb", "new_block.ipynb",
                "check_references.ipynb", "refresh_reference_sheet.ipynb"]:
        assert not (root / "admin" / cut).exists(), cut


def test_the_version_file_holds_the_toolbox_version_that_made_the_project(root: Path) -> None:
    project.start()
    # The version as upgrade() reads it, such as "8.13", on the file's first line.
    assert upgrades.project_version(root) == TOOLBOX_VERSION


def test_databases_py_gives_placeholder_settings_until_you_fill_them_in(root: Path) -> None:
    project.start()
    assert Project(root).dev["database"] == "<DEV_DATABASE>"
    assert Project(root).prod["database"] == "<PROD_DATABASE>"


def test_start_run_again_writes_over_no_file_of_yours(root: Path) -> None:
    project.start()
    databases = root / "admin" / "databases.py"
    databases.write_text('DEV = "my_dev"\nPROD = "my_prod"\n', encoding="utf-8")
    log_before = (root / "admin" / "log.csv").read_bytes()
    # Whether start() refuses or completes the Project, what is there is kept.
    with contextlib.suppress(FileExistsError):
        project.start()
    assert databases.read_text(encoding="utf-8") == 'DEV = "my_dev"\nPROD = "my_prod"\n'
    assert (root / "admin" / "log.csv").read_bytes().startswith(log_before)


# The templates you may edit


def test_start_writes_a_saved_tables_file_template_in_b1s_layout(root: Path) -> None:
    project.start()
    text = (root / "admin" / "templates" / "saved_table.py").read_text(encoding="utf-8")
    assert "SavedTable(" in text
    for line in ["KIND = ", "WRITE = ", "def write("]:
        assert line in text, line
    # A table's file in 9 is a module, not a notebook.
    assert '"cells"' not in text


def test_start_writes_a_scheduled_run_template(root: Path) -> None:
    project.start()
    assert (root / "admin" / "templates" / "scheduled_run.py").read_text(encoding="utf-8")


def test_the_templates_are_no_notebooks(root: Path) -> None:
    project.start()
    assert not list((root / "admin" / "templates").glob("*.ipynb"))


# admin/workbench.ipynb, as B9


def _workbench_code(root: Path) -> str:
    cells = read_cells(root / "admin" / "workbench.ipynb")
    return "\n".join(text for kind, text in cells if kind == "code")


def test_the_workbench_is_a_notebook_whose_code_cells_are_python(root: Path) -> None:
    project.start()
    cells = read_cells(root / "admin" / "workbench.ipynb")
    code = [text for kind, text in cells if kind == "code"]
    assert code
    for text in code:
        ast.parse(text)


def test_the_workbench_connects(root: Path) -> None:
    project.start()
    assert "connect(" in _workbench_code(root)


def test_the_workbench_names_a_table_of_the_project(root: Path) -> None:
    project.start()
    assert ".table(" in _workbench_code(root)


@pytest.mark.parametrize("call", [".hive()", ".preview(", ".lineage()", ".export()"])
def test_the_workbench_shows_the_tables_hive_rows_and_lineage_and_exports(
        root: Path, call: str) -> None:
    project.start()
    assert call in _workbench_code(root)


# admin/log.csv, as B11


def test_the_log_has_its_four_columns(root: Path) -> None:
    project.start()
    with open(root / "admin" / "log.csv", encoding="utf-8", newline="") as rows:
        assert next(csv.reader(rows)) == ["when", "kind", "table", "what"]


def test_start_is_the_logs_first_action(root: Path) -> None:
    project.start()
    lines = _log(root)
    assert len(lines) == 1
    assert lines[0]["kind"] == "action"
    assert "start" in lines[0]["what"]


def test_log_action_adds_one_action_line_naming_its_table(root: Path) -> None:
    project.start()
    project.log_action(root, "change", "mart_dev.job_totals", "added the column minutes")
    line = _log(root)[-1]
    assert line["kind"] == "action"
    assert line["table"] == "mart_dev.job_totals"
    assert "change" in line["what"]
    assert "added the column minutes" in line["what"]


def test_log_action_says_when(root: Path) -> None:
    project.start()
    project.log_action(root, "change", "mart_dev.job_totals", "added the column minutes")
    when = datetime.datetime.fromisoformat(_log(root)[-1]["when"])
    assert abs(datetime.datetime.now() - when) < datetime.timedelta(minutes=5)


def test_log_action_appends_and_keeps_the_lines_before(root: Path) -> None:
    project.start()
    project.log_action(root, "change", "mart_dev.job_totals", "first")
    project.log_action(root, "remove", "mart_dev.job_totals", "second")
    lines = _log(root)
    assert "first" in lines[-2]["what"]
    assert "second" in lines[-1]["what"]
    assert len(lines) == 3


def test_a_write_adds_a_sent_line_for_each_statement_it_sends(root: Path) -> None:
    project.start()
    table = _with_a_table(root).table("mart_dev.job_totals")
    sent: list[str] = []
    table.write(sent.append)
    lines = [line for line in _log(root) if line["kind"] == "sent"]
    assert len(lines) == len(sent) == 1
    assert lines[0]["table"] == "mart_dev.job_totals"


def test_a_preview_adds_a_sent_line(root: Path) -> None:
    project.start()
    table = _with_a_table(root).table("mart_dev.job_totals")
    table.preview(lambda hive: pd.DataFrame({"job_id": [1]}))
    lines = [line for line in _log(root) if line["kind"] == "sent"]
    assert len(lines) == 1
    assert lines[0]["table"] == "mart_dev.job_totals"


@pytest.mark.parametrize("value", ["2026-09-24", " 2026-09-24 ", "2026-09-24 -- the day's"])
def test_a_preview_with_a_set_variable_logs_once_what_it_sent(root: Path, value: str) -> None:
    # Your query gives back rows, so the SET line isn't sent: its value stands in the Hive,
    # and the log's one line holds the Hive as sent, under the table's own name.
    project.start()
    in_file = JOB_TOTALS_FILE.replace(
        "from sqlglot_composer import FROM,",
        "from sqlglot_composer import unchecked_hive, hive_settings, FROM,").replace(
        "def preview() -> Statement:\n    return statement(SELECT(job_events.job_id), "
        "FROM(job_events))\n",
        "def session_settings():\n    return hive_settings('own', sets={'own': "
        f"{{'hivevar:day': {value!r}}}}})\n\n\ndef preview():\n    return "
        "unchecked_hive(\"SELECT job_id FROM ops.job_events WHERE dt = '${hivevar:day}'\")\n")
    assert "session_settings" in in_file
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_totals.py", in_file)
    sent: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return pd.DataFrame({"job_id": [1]})

    Project(root).table("mart_dev.job_totals").preview(query)
    lines = [line for line in _log(root) if line["kind"] == "sent"]
    assert [(line["table"], line["what"]) for line in lines] == [
        ("mart_dev.job_totals", sent[0])]
    assert "dt = '2026-09-24'" in sent[0]


def test_a_table_outside_a_started_project_sends_and_logs_nothing(root: Path) -> None:
    table = _with_a_table(root).table("mart_dev.job_totals")
    sent: list[str] = []
    table.write(sent.append)
    assert len(sent) == 1
    assert not (root / "admin" / "log.csv").exists()


def test_the_workbench_shows_how_to_create_the_table_in_the_warehouse(root: Path) -> None:
    project.start()
    code = _workbench_code(root)
    assert "table.create(execute)" in code
    assert re.search(r"(?m)^#? ?from warehouse import .*\bexecute\b", code)


# A Statement sent by itself, with no table's own call (ticket 43)

ALTER = "ALTER TABLE mart_dev.job_totals CONCATENATE"


def _sent(root: Path) -> list[dict[str, str]]:
    return [line for line in _log(root) if line["kind"] == "sent"]


# Making one that alters a table notes that no admin function does it yet, as it should.
@pytest.mark.filterwarnings("ignore::sqlglot_composer.unchecked.UncheckedNote")
@pytest.mark.parametrize("folder", [".", "admin"])
def test_a_bare_unchecked_send_is_one_line_of_the_log(
        root: Path, monkeypatch: pytest.MonkeyPatch, folder: str) -> None:
    project.start()
    monkeypatch.chdir(root / folder)
    sent: list[str] = []
    run_execute(unchecked_hive(ALTER), sent.append)
    assert sent == [ALTER]
    [line] = _sent(root)
    assert line["what"] == ALTER
    assert line["table"] == "mart_dev.job_totals"
    assert not list(root.rglob("admin_log.md"))


def test_a_bare_unchecked_query_is_one_line_of_the_log(root: Path) -> None:
    project.start()
    run_query(unchecked_hive("SELECT 1 AS one"), lambda hive: pd.DataFrame({"one": [1]}))
    assert [line["what"] for line in _sent(root)] == ["SELECT 1 AS one"]
    assert not list(root.rglob("admin_log.md"))


def test_a_bare_admin_statement_is_one_line_of_the_log(root: Path) -> None:
    project.start()
    table = _with_a_table(root).table("mart_dev.job_totals")
    sent: list[str] = []
    run_execute(admin.drop_table(table), sent.append)
    assert [line["what"] for line in _sent(root)] == sent
    assert len(sent) == 1
    assert not list(root.rglob("admin_log.md"))


def test_a_tables_own_write_and_a_bare_one_are_a_line_each(root: Path) -> None:
    project.start()
    table = _with_a_table(root).table("mart_dev.job_totals")
    sent: list[str] = []
    table.write(sent.append)
    assert len(_sent(root)) == 1
    run_execute(table.logic.write(), sent.append)
    assert [(line["table"], line["what"]) for line in _sent(root)] == [
        ("mart_dev.job_totals", hive) for hive in sent]
    assert len(sent) == 2


def test_a_bare_write_that_fails_is_logged_as_one_that_reached_no_table(root: Path) -> None:
    project.start()
    table = _with_a_table(root).table("mart_dev.job_totals")

    def refused(hive: str) -> None:
        raise RuntimeError("no permission")

    with pytest.raises(RuntimeError, match="no permission"):
        run_execute(table.logic.write(), refused)
    assert len(_sent(root)) == 1
    assert "failed, with RuntimeError: no permission" in _log(root)[-1]["what"]
    assert project_log.writes_that_reached_a_table(root) == []


@pytest.mark.parametrize("hive", [
    "/* the day's failed */ INSERT OVERWRITE TABLE mart.late SELECT 'x' AS status",
    "/* the day's\n failed */ INSERT INTO mart.late SELECT 'x' AS status",
    "INSERT /* the day's */ INTO/* rows */TABLE mart.late SELECT 'x' AS status",
    "-- the day's failed\nINSERT INTO mart.late SELECT 'x' AS status",
])
def test_a_write_after_a_comment_with_an_apostrophe_is_a_write(hive: str) -> None:
    assert project_log.tables_given_rows(hive) == ["mart.late"]


@pytest.mark.parametrize("comment", [
    "/* INSERT INTO mart.late SELECT 1 */", "/* was:\nINSERT INTO mart.late SELECT 1 */",
    "-- INSERT INTO mart.late SELECT 1\n", "/* INSERT INTO mart.late SELECT 1"])
def test_a_write_only_named_in_a_comment_is_none(comment: str) -> None:
    assert project_log.tables_given_rows(f"SELECT 'it\\'s' AS status {comment}") == []


# The notebooks


def test_the_workbench_has_a_cell_that_checks_the_project(root: Path) -> None:
    project.start()
    assert "project.check()" in _workbench_code(root)


def test_no_notebook_asks_for_a_cell_of_your_own(root: Path) -> None:
    project.start()
    asks = re.compile(r"\bnew\s+(?:workbench\s+)?cell\b")
    for notebook in sorted((root / "admin").glob("*.ipynb")):
        for _, text in read_cells(notebook):
            assert not asks.search(text), f"{notebook.name}: {text}"


@pytest.mark.parametrize("call", ["project.export_project_lineage()",
                                  "project.export_lineage_difference()"])
def test_the_workbench_shows_where_the_projects_lineage_is_exported(
        root: Path, call: str) -> None:
    project.start()
    assert call in _workbench_code(root)
    text = "\n".join(text for _, text in read_cells(root / "admin" / "workbench.ipynb"))
    assert "admin/lineage/" in text


def test_a_cell_jupyter_keeps_as_one_string_is_read_as_its_text(root: Path) -> None:
    path = _write(root, "one_string.ipynb", json.dumps(
        {"cells": [{"cell_type": "code", "source": "# Days\nx = 1"}]}))
    assert read_cells(path) == [("code", "# Days\nx = 1")]


# Where start() may run, and what it says


@pytest.mark.parametrize("part", ["admin", "tables", "building_blocks", "scheduled_runs",
                                  "warehouse.py"])
def test_start_refuses_a_folder_that_holds_a_part_of_a_project(root: Path, part: str) -> None:
    if part.endswith(".py"):
        (root / part).write_text("# mine\n", encoding="utf-8")
    else:
        (root / part).mkdir()
    with pytest.raises(FileExistsError, match="nothing was made") as refused:
        Project.start()
    assert part in str(refused.value)
    assert [path.name for path in root.iterdir()] == [part]


def test_start_refuses_a_folder_inside_a_project(
        root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    Project.start()
    inside = root / "notes"
    inside.mkdir()
    monkeypatch.chdir(inside)
    with pytest.raises(FileExistsError, match="run inside a Project"):
        Project.start()
    assert list(inside.iterdir()) == []


def test_start_run_again_names_what_it_added_and_no_other_file(root: Path) -> None:
    Project.start()
    (root / "admin" / "run_logs.ipynb").unlink()
    (root / "admin" / "templates" / "building_block.py").unlink()
    report = repr(Project.start())
    added = report.split("Added what it lacked: ")[1]
    assert sorted(re.findall(r"[\w/]+\.\w+", added)) == [
        "admin/run_logs.ipynb", "admin/templates/building_block.py"]


def test_start_run_again_in_a_whole_project_says_it_lacks_nothing(root: Path) -> None:
    Project.start()
    assert "lacks nothing" in repr(Project.start())


def test_start_says_which_notebook_to_open_and_to_connect(root: Path) -> None:
    said = repr(Project.start())
    for notebook in re.findall(r"admin/\w+\.\w+", said):
        assert (root / notebook).is_file(), notebook
    assert "admin/onboarding.ipynb" in said
    assert "connect(...)" in said


# The Building block Template


def test_the_building_block_template_lists_every_blank_its_code_holds(root: Path) -> None:
    Project.start()
    text = (root / "admin/templates/building_block.py").read_text(encoding="utf-8")
    docstring, code = text.split('"""', 2)[1:]
    blanks = set(re.findall(r"<[A-Z_]+>", code)) - {"<BLOCK>"}  # new_block fills in that one
    assert blanks
    assert [blank for blank in blanks if blank not in docstring] == []
