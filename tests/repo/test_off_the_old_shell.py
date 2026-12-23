"""What isn't the Toolbox stands without the old shell (toolbox-9-build ticket 48).

Ticket 28 deleted `workflows.py`, `decisions.py`, `seeding.py` and 8.x's `project.py`, whose
name 9's own module has now. `tests/repo/test_toolbox_checks.py` holds the Toolbox's modules
off them. These read everything beside it that runs the Toolbox or shows how to: the dev
tools, the Worked examples, the docs, the Copilot files and the agents' files. An import is
read as text, so one in a string that holds a file's code, in a docstring or on a page counts
too.
"""

from __future__ import annotations

import ast
import html
import re
from pathlib import Path

import export_clean
import pytest
from test_toolbox_checks import OLD_SHELL

ROOT = Path(__file__).resolve().parents[2]
# .claude/'s own folders, one by one: it also holds each worktree, a checkout of its own.
FOLDERS = ("tools", "worked_examples", "docs", "copilot", ".claude/agents", ".claude/hooks",
           ".claude/workflows")
TEXT_FILES = {".py", ".md", ".txt", ".html", ".json", ".js", ".ipynb"}
# `from sqlglot_composer import a, b`, its names in brackets over several lines or not.
NAMES_IMPORTED = re.compile(r"\bfrom sqlglot_composer import\s+(\([^)]*\)|[^\n]*)")
# `sqlglot_composer.project`, as an import, a call or text for importlib.import_module.
MODULE_NAMED = re.compile(rf"\bsqlglot_composer\.({'|'.join(OLD_SHELL)})\b")
# The folders a user, or an agent on a user's behalf, reads: there 9's `project` is a Project,
# project = Project(".."), and never the module, which serves 8.x's upgrade.ipynb alone.
READ_BY_A_USER = ("worked_examples", "docs", "copilot", ".claude/agents")
# 8.x's own way to start a Project, project.start(), or its module by name in prose: 9's user
# calls Project.start().
TAUGHT = re.compile(r"\bproject\.start\(|(?:`|<code>)project(?:`|</code>) module")
# For ticket 50: the comment upgrades.py writes in admin/project_version.txt, which the frozen
# Projects of 8.13 hold too, and two how-tos' prose with the page made from it. Each line goes
# when its source changes.
STILL_TAUGHT = {"docs/main/example_projects.html": 2,
                "docs/main/how_to.html": 2,
                "worked_examples/how_to/16_check_data_quality.py": 1,
                "worked_examples/how_to/18_look_across_rows.py": 1}

IN_USE_PROJECT = ROOT / "tools" / "in_use_project.py"
# The tests that read it, each by the name it is imported as or given by.
READ_BY = ("tests/test_in_use_project.py", "tests/test_to_9_accepted.py")


def old_shell_named(text: str) -> list[str]:
    """Each old shell module the text imports or names as the Toolbox's, in its order."""
    found = MODULE_NAMED.findall(text)
    for names in NAMES_IMPORTED.findall(text):
        code = re.sub(r"#[^\n]*", "", names)
        found += [name for name in re.findall(r"\w+", code) if name in OLD_SHELL]
    return found


def files_beside_the_toolbox() -> list[str]:
    """Each text file in FOLDERS, by its path from the repo's top."""
    return [path.relative_to(ROOT).as_posix() for folder in FOLDERS
            for path in sorted((ROOT / folder).rglob("*"))
            if path.suffix in TEXT_FILES and "__pycache__" not in path.parts]


@pytest.mark.parametrize(("text", "named"), [
    ("from sqlglot_composer import admin, seeding  # noqa", ["seeding"]),
    ("from sqlglot_composer import (\n    admin,\n    workflows,\n)", ["workflows"]),
    ("from sqlglot_composer.decisions import FILL_IN", ["decisions"]),
    ("import_module('sqlglot_composer.seeding')", ["seeding"]),
    ("from sqlglot_composer import Project, project  # its decisions", []),
    ("from sqlglot_composer.project import Project", []),
])
def test_an_import_of_the_old_shell_is_read_however_it_is_written(
        text: str, named: list[str]) -> None:
    assert old_shell_named(text) == named


def test_no_file_beside_the_toolbox_imports_the_old_shell_or_shows_it() -> None:
    files = files_beside_the_toolbox()
    assert [folder for folder in FOLDERS
            if not any(path.startswith(f"{folder}/") for path in files)] == []
    found = {}
    for path in files:
        named = old_shell_named(html.unescape((ROOT / path).read_text(encoding="utf-8")))
        if named:
            found[path] = named
    assert found == {}


def test_no_page_a_user_reads_imports_the_project_module() -> None:
    found = []
    for path in files_beside_the_toolbox():
        text = html.unescape((ROOT / path).read_text(encoding="utf-8"))
        named = re.findall(r"\w+", " ".join(NAMES_IMPORTED.findall(text)))
        if path.startswith(READ_BY_A_USER) and "project" in named:
            found.append(path)
    assert found == []


def test_no_file_beside_the_toolbox_teaches_8_xs_project_start() -> None:
    found = {}
    for path in files_beside_the_toolbox():
        taught = TAUGHT.findall((ROOT / path).read_text(encoding="utf-8"))
        if taught:
            found[path] = len(taught)
    assert found == STILL_TAUGHT


def test_the_exports_cheat_sheet_lists_no_name_of_the_old_shell() -> None:
    # It takes each module from the Toolbox by name, which no search of its text would find.
    described = export_clean.describe_toolbox("sqlglot_composer")
    files = [group["file"] for group in described["groups"]]
    assert "admin.py" in files
    assert [f"{name}.py" for name in OLD_SHELL if f"{name}.py" in files] == []


# --- tools/in_use_project.py, cut -------------------------------------------------------------


def names_at_the_top(tree: ast.Module) -> dict[str, ast.stmt]:
    """Each function, class and constant a file defines at its top, by its name."""
    defined: dict[str, ast.stmt] = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.ClassDef):
            defined[node.name] = node
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            defined.update({target.id: node for target in targets
                            if isinstance(target, ast.Name)})
    return defined


def names_the_tests_read() -> set[str]:
    """Each name the tests take from in_use_project, as in_use_project.x or generator().x."""
    return {node.attr for path in READ_BY
            for node in ast.walk(ast.parse((ROOT / path).read_text(encoding="utf-8")))
            if isinstance(node, ast.Attribute)
            and ast.unparse(node.value) in ("in_use_project", "generator()")}


def test_in_use_project_holds_only_what_its_tests_call() -> None:
    # 8.10 wrote the frozen Project once, through project.py; the tests need only what runs
    # and reads it.
    defined = names_at_the_top(ast.parse(IN_USE_PROJECT.read_text(encoding="utf-8")))
    needed: set[str] = set()
    waiting = names_the_tests_read() & set(defined)
    assert waiting
    while waiting:
        name = waiting.pop()
        needed.add(name)
        waiting |= {node.id for node in ast.walk(defined[name])
                    if isinstance(node, ast.Name) and node.id in defined} - needed
    assert sorted(set(defined) - needed) == []
