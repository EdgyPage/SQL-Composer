"""The Levels of the user's own scripts, checked on the Worked examples in `worked_examples/`
and on each Example project in `example_projects/`.

A script imports only from lower Levels and from the Toolbox, never from a higher or equal
Level. Level 0 is `tables/`, Level 1 `building_blocks/` and Level 2 `statements/`, the
Worked examples' scripts, which play a Saved table's file. Each Example project is a Project,
whose Levels are its own: Level 0 is each source table's file, such as `tables/ops/jobs.py`,
with `warehouse.py`; Level 1 `building_blocks/`; and Level 2 each Saved table's file, in
`tables/mart_dev/` and `tables/mart_prod/`. A Saved table's file may also import another table's
file, the table it reads.

Most Worked examples read the Example database's Table references, beside the Toolbox and dev's
alone since 8.7, which are Level 0 as `tables/` is; `tables/` holds the file
of the Saved table they write. Besides the Levels, a script may import the standard library,
what the Toolbox may import (pandas and numpy, from
`tools/toolbox_registry.py`), and the Toolbox only from its top level, as
`from sqlglot_composer import ...`.

Each Statement script's module docstring gives a title and one sentence on why, which the
Example gallery shows, and so does every script of an Example project, but a converted table's,
which names what it was converted from.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

from toolbox_registry import SHARED_IMPORTS

ROOT = Path(__file__).resolve().parents[2]
WORKED_EXAMPLES = ROOT / "worked_examples"
EXAMPLE_PROJECTS = ROOT / "example_projects"
LEVELS = {"tables": 0, "building_blocks": 1, "statements": 2}
# A script that runs the Statements of every Level in order sits above them all.
ABOVE_THE_LEVELS = 3
# Each name a script imports its Level's scripts by, with that Level.
# The Example database's Table references are Level 0, as tables/ is.
IMPORTED_LEVELS = {**LEVELS, "example_database": 0}
# A Project's Levels, by the name each is imported by. A Saved table's file is imported from
# tables/ too: whatever reads the table does.
PROJECT_LEVELS = {"tables": 0, "warehouse": 0, "building_blocks": 1}
SAVED_TABLE_LEVEL = 2
# The Example projects' Dev and Prod Databases, whose folders in tables/ hold Saved tables.
SAVED_IN = ("mart_dev", "mart_prod")
# Where a script imports the Toolbox from: its top level alone, a table's file too.
TOOLBOX_IMPORTS = ("sqlglot_composer",)
# The seven demonstrations decided in "What does the Example database demonstrate?".
DEMONSTRATIONS = [
    "repeated_rows", "regrouping", "left_join_then_where", "none_in_equals", "nan_in_a_list",
    "not_equals_drops_null", "latest_and_top_n",
]
PANDAS_LABEL = "computed in pandas, not by running this Hive"


def scripts(folder: str) -> list[Path]:
    return sorted((WORKED_EXAMPLES / folder).rglob("*.py"))


def every_script() -> list[Path]:
    return [path for folder in LEVELS for path in scripts(folder)]


def projects() -> list[Path]:
    return sorted(path for path in EXAMPLE_PROJECTS.iterdir() if path.is_dir())


def project_scripts() -> list[tuple[Path, int]]:
    """Every script of every Example project, its tables' files, its Building blocks, prod's
    copies among them, and its warehouse.py, with its Level. admin/templates/ holds Templates,
    not scripts, and tables/__init__.py nothing but a note."""
    found = []
    for project in projects():
        found += [(path, SAVED_TABLE_LEVEL if path.parent.name in SAVED_IN else 0)
                  for path in sorted((project / "tables").glob("*/*.py"))]
        found += [(path, PROJECT_LEVELS["building_blocks"])
                  for path in sorted((project / "building_blocks").rglob("*.py"))]
        found.append((project / "warehouse.py", 0))
    return found


def _project_id(script: tuple[Path, int]) -> str:
    return script[0].relative_to(EXAMPLE_PROJECTS).as_posix()


def _imported(node: ast.AST) -> list[str] | None:
    """The module names an import statement reads, or None if it isn't one."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        return ["." * node.level + (node.module or "")]
    return None


def _problem(name: str, level: int, levels: dict[str, int] = IMPORTED_LEVELS) -> str | None:
    top = name.split(".")[0]
    if name.startswith("."):
        return f"{name} is a relative import; name the Level folder instead"
    if top == "sqlglot_composer":
        return None if name in TOOLBOX_IMPORTS else f"{name} reaches inside the Toolbox"
    if top == "composer_core":
        return f"{name} is the Toolbox's folder from before 6.0: import from sqlglot_composer"
    return _problem_outside_the_toolbox(name, top, level, levels)


def _problem_outside_the_toolbox(name: str, top: str, level: int,
                                 levels: dict[str, int]) -> str | None:
    """The problem with importing `name`, whose top folder `top` isn't the Toolbox's."""
    if top in levels:
        if levels[top] < level:
            return None
        return f"{name} is Level {levels[top]}, not below Level {level}"
    if top in sys.stdlib_module_names or top in SHARED_IMPORTS or top == "__future__":
        return None
    return f"{name} is neither a lower Level, the Toolbox, nor something the Toolbox may import"


def level_problems(source: str, level: int,
                   levels: dict[str, int] = IMPORTED_LEVELS) -> list[str]:
    """Every import in a Level `level` script that breaks the Levels rule."""
    problems = []
    for node in ast.walk(ast.parse(source)):
        for name in _imported(node) or []:
            problem = _problem(name, level, levels)
            if problem:
                problems.append(f"line {node.lineno}: {problem}")
    return problems


def test_the_worked_examples_have_tables_building_blocks_and_statements() -> None:
    assert scripts("tables"), "worked_examples/tables/ has no table's file"
    assert scripts("building_blocks"), "worked_examples/building_blocks/ has no script"
    names = {path.stem for path in scripts("statements")}
    assert set(DEMONSTRATIONS) <= names, set(DEMONSTRATIONS) - names


@pytest.mark.parametrize("path", every_script(), ids=lambda p: f"{p.parent.name}/{p.name}")
def test_imports_point_only_downward(path: Path) -> None:
    level = LEVELS[path.relative_to(WORKED_EXAMPLES).parts[0]]
    assert level_problems(path.read_text(encoding="utf-8"), level) == []


@pytest.mark.parametrize(
    ("source", "level", "problem"),
    [
        ("from statements.repeated_rows import fixed", 1, "Level 2, not below Level 1"),
        ("from building_blocks.jobs_per_day import jobs_per_day", 1,
         "Level 1, not below Level 1"),
        ("from sqlglot_composer.clauses import SELECT", 2, "reaches inside the Toolbox"),
        ("from sqlglot_composer.clauses import SELECT", 2, "reaches inside the Toolbox"),
        ("from . import jobs_per_day", 2, "relative import"),
        ("import requests", 2, "neither a lower Level"),
    ],
)
def test_the_levels_check_catches_a_wrong_import(source: str, level: int, problem: str) -> None:
    (found,) = level_problems(source, level)
    assert problem in found


def test_the_levels_check_lets_the_usual_imports_through() -> None:
    source = (
        "import datetime\n"
        "import pandas as pd\n"
        "from sqlglot_composer import FROM, SELECT\n"
        "from building_blocks.alerts_per_run import alerts_per_run\n"
    )
    assert level_problems(source, 2) == []


def check_title_and_why(path: Path, longest: int = 80) -> None:
    """Check that a script's docstring starts with a title, at most `longest` characters, and
    gives one sentence on why, or what it was converted from."""
    source = path.read_text(encoding="utf-8")
    doc = ast.get_docstring(ast.parse(source)) or ""
    lines = doc.splitlines()
    assert lines, f"{path.name} has no module docstring"
    title = lines[0]
    assert len(title) <= longest and title.endswith("."), f"{path.name}: title {title!r}"
    if "\n\nConverted from " in doc:
        return
    why = [line for line in doc.split("\n\n") if line.startswith("Why: ")]
    assert len(why) == 1, f"{path.name} needs one paragraph starting 'Why: '"
    sentence = " ".join(why[0].split())
    assert sentence.endswith(".") and ". " not in sentence.rstrip("."), (
        f"{path.name}: the why is more than one sentence"
    )


@pytest.mark.parametrize("path", scripts("statements"), ids=lambda p: p.name)
def test_a_statement_script_gives_a_title_and_why(path: Path) -> None:
    check_title_and_why(path)


def test_there_are_both_example_projects_with_every_level() -> None:
    assert [project.name for project in projects()] == ["intermediate", "starter"]
    for project in projects():
        levels = {level for path, level in project_scripts() if project in path.parents}
        assert levels == {0, 1, SAVED_TABLE_LEVEL}, project.name
        for database in ("ops", *SAVED_IN):
            assert list((project / "tables" / database).glob("*.py")), (project.name, database)
        assert list((project / "building_blocks").glob("*.py")), project.name


@pytest.mark.parametrize("script", project_scripts(), ids=_project_id)
def test_an_example_projects_imports_point_only_downward(script: tuple[Path, int]) -> None:
    path, level = script
    assert level_problems(path.read_text(encoding="utf-8"), level, PROJECT_LEVELS) == []


@pytest.mark.parametrize(
    ("source", "level", "problem"),
    [
        # A source table's file reads no other table, no Building block and no connection.
        ("from tables.ops.jobs import jobs", 0, "Level 0, not below Level 0"),
        ("from building_blocks.runs import runs", 0, "Level 1, not below Level 0"),
        ("from warehouse import query", 0, "Level 0, not below Level 0"),
        # A Building block reads tables, and no other Building block.
        ("from tables.ops.jobs import jobs", 1, None),
        ("from building_blocks.runs import runs", 1, "Level 1, not below Level 1"),
        # A Saved table's file reads tables, Saved ones too, and Building blocks.
        ("from tables.mart_dev.daily_job_runs import daily_job_runs", SAVED_TABLE_LEVEL, None),
        ("from building_blocks.runs import runs", SAVED_TABLE_LEVEL, None),
        ("from sqlglot_composer import SavedTable", SAVED_TABLE_LEVEL, None),
        ("from sqlglot_composer.saved_tables import SavedTable", SAVED_TABLE_LEVEL,
         "reaches inside the Toolbox"),
        ("from references.ops__jobs import jobs", SAVED_TABLE_LEVEL, "neither a lower Level"),
    ],
)
def test_a_projects_levels_let_through_only_what_is_below(
        source: str, level: int, problem: str | None) -> None:
    found = level_problems(source, level, PROJECT_LEVELS)
    if problem is None:
        assert found == []
    else:
        assert len(found) == 1 and problem in found[0]


@pytest.mark.parametrize("script", project_scripts(), ids=_project_id)
def test_an_example_projects_script_gives_a_title_and_why(script: tuple[Path, int]) -> None:
    # A table's title starts with its full name, such as mart_prod.daily_job_runs.
    check_title_and_why(script[0], longest=90)


def test_a_projects_warehouse_sits_at_level_0() -> None:
    """warehouse.py is Level 0, so any notebook may import it, and it may import no Level."""
    assert (EXAMPLE_PROJECTS / "starter" / "warehouse.py", 0) in project_scripts()
    assert level_problems("from warehouse import query, execute\n", 1, PROJECT_LEVELS) == []
    (found,) = level_problems("from tables.ops.jobs import jobs\n", 0, PROJECT_LEVELS)
    assert "Level 0, not below Level 0" in found


def test_a_script_above_the_levels_may_import_from_any_of_them() -> None:
    source = (
        "from statements import example_1_daily_job_runs\n"
        "from building_blocks.runs_per_job_day import runs_per_job_day\n"
        "from tables.ops.jobs import jobs\n"
    )
    assert level_problems(source, ABOVE_THE_LEVELS) == []


@pytest.mark.parametrize("path", scripts("statements"), ids=lambda p: p.name)
def test_a_pandas_result_says_so_in_its_first_line(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for function in tree.body:
        if isinstance(function, ast.FunctionDef) and function.name.endswith("_in_pandas"):
            first = (ast.get_docstring(function) or "").splitlines()[:1]
            assert first and PANDAS_LABEL in first[0], f"{path.name}: {function.name}"
