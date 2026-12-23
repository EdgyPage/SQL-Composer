"""connect in warehouse.py: each notebook gives the Project its connection. 8.6's ticket 01.

Until 8.6, warehouse.py set `conn = example_database` when imported, so a notebook reached
whatever warehouse.py named. Now warehouse.py's connect(connection) sets the one connection its
query and execute pass each Hive string to, and each notebook connects at its top: each runs on
its own, and picks the account it runs as. Called before connect, query and execute refuse with
the Toolbox's four parts; connect refuses an object with no query or no execute.
"""

from __future__ import annotations

import ast
import importlib
import json
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pandas as pd
import pytest
from conftest import project_on_the_path, toolbox_module

import example_database
from sqlglot_composer import Project, notebooks, project_making

# The line each Toolbox notebook's setup cell holds for the user to fill in.
PLACEHOLDER = "# connect(your_connection)"
# A refusal's four parts, as the Toolbox writes every one.
FOUR_PARTS = re.compile(r"\n  What happened:  (.*)\n  Why it matters: (.*)"
                        r"\n  Usual fix:      (.*)\n  Opt-out:        (.*)", re.DOTALL)


@pytest.fixture
def warehouse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """A new Project's warehouse.py, imported as a notebook there imports it."""
    monkeypatch.chdir(tmp_path)
    Project.start()
    with project_on_the_path(tmp_path, ("warehouse",)):
        importlib.invalidate_caches()
        yield importlib.import_module("warehouse")


class Recording:
    """A connection that keeps each Hive string it is given, and gives back one row."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def query(self, hive: str) -> pd.DataFrame:
        self.sent.append(("query", hive))
        return pd.DataFrame({"one": [1]})

    def execute(self, hive: str) -> str:
        self.sent.append(("execute", hive))
        return "dropped"


class QueryOnly:
    def query(self, hive: str) -> pd.DataFrame:
        return pd.DataFrame()


class ExecuteOnly:
    def execute(self, hive: str) -> None:
        return None


def parts_of(message: str) -> tuple[str, ...]:
    """A refusal's what, why, fix and opt-out, checked to be written as the Toolbox writes
    them."""
    found = FOUR_PARTS.fullmatch(message)
    assert found, message
    what, why, fix, opt_out = found.groups()
    written = toolbox_module()._four_part_message(what=what, why=why, fix=fix, opt_out=None)
    assert message == written
    return what, why, fix, opt_out


def test_warehouse_py_holds_connect_query_and_execute(warehouse: ModuleType) -> None:
    text = Path(warehouse.__file__).read_text(encoding="utf-8")
    assert text == project_making.WAREHOUSE_TEXT
    defined = {node.name: node for node in ast.parse(text).body
               if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")}
    assert sorted(defined) == ["connect", "execute", "query"]
    assert ast.unparse(defined["connect"].returns) == "None"
    assert ast.unparse(defined["query"].returns) == "pd.DataFrame"
    assert ast.unparse(defined["execute"].returns) == "None"
    assert "conn = " not in text and "example_database" not in text


def test_query_and_execute_pass_each_hive_string_to_the_connection(
        warehouse: ModuleType) -> None:
    connection = Recording()
    warehouse.connect(connection)
    assert list(warehouse.query("SELECT 1 AS one")["one"]) == [1]
    assert warehouse.execute("DROP TABLE mart.gone") is None  # what it gives back is dropped
    assert connection.sent == [("query", "SELECT 1 AS one"),
                               ("execute", "DROP TABLE mart.gone")]


def test_connect_again_replaces_the_connection(warehouse: ModuleType) -> None:
    first, second = Recording(), Recording()
    warehouse.connect(first)
    warehouse.connect(second)
    warehouse.query("SELECT 1 AS one")
    assert first.sent == [] and len(second.sent) == 1


def test_the_example_database_is_a_connection(warehouse: ModuleType) -> None:
    warehouse.connect(example_database)
    assert list(warehouse.query("SELECT 1 AS one")["one"]) == [1]


@pytest.mark.parametrize("call", ["query", "execute"])
def test_before_connect_each_call_refuses(warehouse: ModuleType, call: str) -> None:
    with pytest.raises(RuntimeError) as refused:
        getattr(warehouse, call)("SELECT 1 AS one")
    what, why, fix, opt_out = parts_of(str(refused.value))
    assert what.startswith("No connection: call connect(...) first.")
    assert f"{call}(...)" in what
    assert "Each notebook runs on its own" in why
    assert "setup cell" in fix and "connect(conn)" in fix
    assert opt_out == "none - this one can't be switched off."


@pytest.mark.parametrize(("given", "missing"), [
    (QueryOnly(), "execute(sql)"), (ExecuteOnly(), "query(sql)"),
    (None, "query(sql) or execute(sql)"), ("text", "query(sql) or execute(sql)")])
def test_connect_refuses_a_connection_lacking_a_call(warehouse: ModuleType, given: object,
                                                     missing: str) -> None:
    with pytest.raises(TypeError) as refused:
        warehouse.connect(given)
    what, _, fix, _ = parts_of(str(refused.value))
    # Each call it lacks is named, both when it lacks both.
    assert f"has no {missing} to call" in what
    assert type(given).__name__ in what
    assert "connect(conn)" in fix
    assert "functions in your Project's warehouse.py" in fix
    # Nothing was connected: query still refuses.
    with pytest.raises(RuntimeError, match="No connection"):
        warehouse.query("SELECT 1 AS one")


def test_warehouse_py_imports_nothing_of_the_project(warehouse: ModuleType) -> None:
    tree = ast.parse(Path(warehouse.__file__).read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
        elif isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
    # Not even the Toolbox: it is the user's own file, which any script of theirs can import.
    assert imported == {"typing", "pandas"}


def warehouse_notebooks(root: Path) -> list[Path]:
    """Each notebook start() wrote that imports from warehouse."""
    return [path for path in sorted(root.rglob("*.ipynb"))
            if "from warehouse import" in path.read_text(encoding="utf-8")]


def setup_line(cell: str) -> str:
    """The line of a cell that imports from warehouse as it runs, not one commented out."""
    return next((line for line in cell.split("\n")
                 if line.startswith("from warehouse import")), "")


def test_each_notebook_that_reaches_the_warehouse_connects_at_its_top(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    Project.start()
    Project(tmp_path).new_scheduled_run("weekly")
    found = {path.stem: path for path in warehouse_notebooks(tmp_path)}
    assert set(found) == {"workbench", "onboarding", "weekly"}
    for name, path in found.items():
        code = [text for kind, text in notebooks.read_cells(path) if kind == "code"]
        connecting = [text for text in code if setup_line(text)]
        # Each onboarding cell runs alone, so each that reaches the warehouse connects itself.
        if name != "onboarding":
            assert len(connecting) == 1, path
            assert "team_connection" in connecting[0], path
            # The cell connecting is before any other cell that reaches the warehouse.
            assert code.index(connecting[0]) <= 1, path
        for text in connecting:
            assert "connect" in setup_line(text), path
            assert PLACEHOLDER in text.split("\n"), path


def test_each_setup_cell_the_toolbox_writes_ends_in_a_newline(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Usability run W11 (2026-11-28): the convert notebook's setup cell ended in its last
    # comment line with no newline, so the line the user pasted under it joined the comment,
    # and the notebook never connected. Each setup cell, the code cell importing from
    # warehouse, ends in a newline, in every notebook start and new_scheduled_run write, so a
    # line written at its end is a line of its own.
    monkeypatch.chdir(tmp_path)
    Project.start()
    Project(tmp_path).new_scheduled_run("weekly")
    found = warehouse_notebooks(tmp_path)
    assert {path.stem for path in found} == {"workbench", "onboarding", "weekly"}
    for path in found:
        cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        setup = [cell["source"] for cell in cells if cell["cell_type"] == "code"
                 and setup_line("".join(cell["source"]))]
        assert setup, path
        for source in setup:
            assert source[-1].endswith("\n"), (path, source[-1])
            # The user's lines, written at its end as the README says, each a line of its own.
            pasted = "".join([*source, "from team_connection import conn\n", "connect(conn)\n"])
            assert "connect(conn)" in pasted.split("\n"), path


def test_each_line_the_setup_cells_comment_offers_runs_once_its_hash_is_deleted() -> None:
    # The beginner reader of W11's fixes (2026-11-28): the team_connection lines were written
    # "#     sys.path.append(...)", so a line whose # alone was deleted was indented, and Python
    # refused it. Each line of code the comment offers starts at its #, with no space after.
    templates = toolbox_module("project_templates")
    lines = templates.CONNECT_LINES.split("\n")
    offered = [line.removeprefix("#") for line in lines if re.match(r"#\S", line)]
    assert offered == [
        'sys.path.append("C:/work/connections")  # the folder team_connection.py is in',
        "from team_connection import conn", "connect(conn)"]
    ast.parse("\n".join(offered))  # an indented line would raise IndentationError here
    assert not [line for line in lines if re.match(r"#\s{2,}\S", line)]
    # And it says why each line of yours goes on a line of its own.
    said = " ".join(line.removeprefix("# ") for line in lines if line.startswith("# "))
    assert ("a line pasted at the end of a line that starts with # is part of that comment, "
            "and never runs.") in said


# --- Goes with the old shell: ticket 28 deletes from here down --------------------------------

from sqlglot_composer import project  # noqa: E402  the old shell


def test_each_table_notebook_template_connects_at_its_top() -> None:
    templates = toolbox_module("project_templates")
    for name, text in templates.TEMPLATES.items():
        # A Scheduled run's Template isn't a Table notebook's: its parameters cell comes first,
        # and test_new_scheduled_run holds its setup cell to the same line.
        if "# %%" not in text or name == "scheduled_run":
            continue
        first = text.split("# %%\n")[1]
        assert "from warehouse import connect, query" in first, name
        assert PLACEHOLDER in first.split("\n"), name


def test_start_says_to_connect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    said = repr(project.start())
    assert said.split("\n")[-1].startswith("Next: ")
    assert "connect(...)" in said.split("\n")[-1]
    assert "conn," not in said
