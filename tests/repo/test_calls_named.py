"""Every call a message, a docstring, a page or a notebook names exists in 9 (toolbox-9-build
ticket 50).

A user told to run a call that isn't there is stuck, so each text the Toolbox shows and each
page a user or an agent reads is read here as text, and each call in it looked up in the Toolbox
itself. `calls_named.py` says how a call is found. `CHANGES.md` isn't read here, as its older
sections say what those versions had: `tests/test_notes_on_9.py` reads its 9.0 section.
"""

from __future__ import annotations

import ast
import inspect
import re
from pathlib import Path

import pytest
from calls_named import (
    GONE, OF_A_TABLE, OWNERS, calls_9_lacks, members, strings_of, text_of,
)
from conftest import ROOT, toolbox_folder

import sqlglot_composer
from sqlglot_composer import (
    Project, admin, lineage, older_calls, onboarding, scheduled_runs,
)

TOOLBOX = toolbox_folder()
MODULES = sorted(path.relative_to(TOOLBOX).as_posix() for path in TOOLBOX.rglob("*.py"))
# The Upgrade reads and writes a Project of 8.x, so its modules hold 8.x's code and calls. The
# calls 9 keeps for code made then are in one more (ticket 84).
OF_THE_UPGRADE = [name for name in MODULES if name.startswith("upgrade")]
OF_THE_UPGRADE.append("older_calls.py")
OF_9 = [name for name in MODULES if name not in OF_THE_UPGRADE]
# Each call 8.13's `project` module had that a Project of 9 lacks and `calls_named.GONE`, which
# reads names alone, can't tell from another word.
PROJECT_CALLS_OF_8 = {"convert", "load", "promote", "record_lineage_state", "register",
                      "table_reference"}

# --- The reader -------------------------------------------------------------------------------


@pytest.mark.parametrize(("text", "lacks"), [
    ('Run project.load("mart_dev.team_days").', {"project.load()"}),
    ("Run project.check(), then table.export().", set()),
    ("Its export_hive() writes the file.", {"export_hive"}),
    ("Take it out with remove_table, or remove().", {"remove_table"}),
    ('onboarding.convert("a.hql", overwrite_all=True)', {"onboarding.convert(overwrite_all=)"}),
    ("from tables.ops.jobs import jobs\njobs.add_days(3)", {"jobs.add_days()"}),
    ("from sqlglot_composer import (\n    SavedTable,  # a table\n    seeding,\n)",
     {"import seeding"}),
    ("from sqlglot_composer import project", {"import project"}),
    ("See help(hivevar) and help(seed_days).", {"help(seed_days)"}),
    ("rows.append(1)", set()),
])
def test_a_call_9_lacks_is_found_however_the_text_names_it(text: str, lacks: set[str]) -> None:
    assert calls_9_lacks(text) == lacks


def test_an_f_string_is_read_with_its_values_as_a_table() -> None:
    [(_, text)] = strings_of('f"Run {name}.seed(execute), or {name}.{call}()."')
    assert {call.split(".")[-1] for call in calls_9_lacks(text)} == {"seed()"}


# --- What the Toolbox shows -------------------------------------------------------------------


def calls_lacked(module: str) -> list[tuple[int, str]]:
    """Each call 9 lacks that a string of the module names, with the string's line."""
    source = (TOOLBOX / module).read_text(encoding="utf-8")
    return sorted((line, call) for line, text in strings_of(source)
                  for call in calls_9_lacks(text))


# The `project` module itself serves an 8.10 Project's own upgrade.ipynb, as its docstring says.
SERVES_THE_UPGRADE = {"project.py": {"import project"}}


@pytest.mark.parametrize("module", OF_9)
def test_each_call_a_message_or_docstring_names_exists_in_9(module: str) -> None:
    allowed = SERVES_THE_UPGRADE.get(module, set())
    assert [found for found in calls_lacked(module) if found[1] not in allowed] == []


@pytest.mark.parametrize("module", OF_THE_UPGRADE)
def test_the_upgrade_names_no_call_that_neither_version_had(module: str) -> None:
    of_8 = {f"project.{name}()" for name in [*PROJECT_CALLS_OF_8, *older_calls.__all__]}
    of_8 |= {"import project", "import export_hive"}
    assert [(line, call) for line, call in calls_lacked(module)
            if call not in of_8 and not GONE.search(call)] == []


# --- What a user or an agent reads ------------------------------------------------------------

FOLDERS = ("docs/main", "docs/agents", "worked_examples", "copilot", "tools/copilot_sources",
           "example_projects", ".claude/agents")
PAGES = ("docs/clean-branch-readme.md", "docs/copilot-eval.md", "docs/usability-loop.md",
         "CONTEXT.md", "AGENTS.md")
READ = {".py", ".md", ".txt", ".html", ".ipynb"}
# Each page that says what the Upgrade makes of project.load(...), the one call of 8.x that a
# user's own code holds.
SAYS_WHAT_MOVED = {
    "docs/clean-branch-readme.md", "docs/main/how_to.html",
    "worked_examples/how_to/28_upgrade_your_project_to_a_new_toolbox_version.py"}


def pages() -> list[str]:
    """Each page, Worked example, Copilot file and Example project's file, by its path."""
    return [*PAGES, *(path.relative_to(ROOT).as_posix() for folder in FOLDERS
                      for path in sorted((ROOT / folder).rglob("*"))
                      if path.suffix in READ and "__pycache__" not in path.parts)]


def test_each_folder_of_pages_is_read() -> None:
    found = pages()
    assert [folder for folder in FOLDERS
            if not any(path.startswith(f"{folder}/") for path in found)] == []


def test_each_call_a_page_or_a_notebook_names_exists_in_9() -> None:
    lacked = {}
    for path in pages():
        moved = {"project.load()"} if path in SAYS_WHAT_MOVED else set()
        calls = calls_9_lacks(text_of(ROOT / path)) - moved
        if calls:
            lacked[path] = sorted(calls)
    assert lacked == {}


# --- What the messages and docstrings say of 8.x ----------------------------------------------

# A notebook, folder or word of 8.x that 9 has no more. "Table reference" isn't one: the
# engine's messages say it, and the README's Terms explain it.
PART_OF_8_X = re.compile(
    r"\b(?:Workflow|Table) notebooks?\b|\bTable folders?\b|\b(?:names|decisions) cell\b"
    r"|\bconvert notebook\b|(?<![\w}])references/|\badmin/check_\w+\.ipynb"
    r"|\bconvert Workflow\b|\brun_values\.json|\bthe registry\b")
# These read a Project of 8.x for the Upgrade, so what they refuse is a file of 8.x.
READS_8_X = ("table_logic.py", "project_files.py", "older_calls.py")
TWO_VERSIONS = re.compile(r"\bToolbox 9\b|\b[Ii]n 9\b|\b8\.\d+\b")
# The one docstring with a reason to name the version before.
SPEAKS_OF_THE_UPGRADE = {"Project.upgrade"}


def messages_of(module: str) -> list[tuple[int, str]]:
    """Each string of the module but its docstrings, with its line."""
    source = (TOOLBOX / module).read_text(encoding="utf-8")
    described = {ast.get_docstring(node, clean=False) for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef)}
    return [(line, text) for line, text in strings_of(source) if text not in described]


@pytest.mark.parametrize("module", [name for name in OF_9 if name not in READS_8_X])
def test_no_message_names_a_part_of_8_x(module: str) -> None:
    assert [(line, part) for line, text in messages_of(module)
            for part in PART_OF_8_X.findall(text)] == []


def docstrings() -> dict[str, str]:
    """What help() says of each public name and each public method, by its name."""
    documented = {name: getattr(sqlglot_composer, name) for name in sqlglot_composer.__all__
                  if name not in ("TOOLBOX_VERSION", "VERSION")}
    for owner, called in (("Project", OWNERS["Project"]), ("SavedTable", OF_A_TABLE),
                          ("BuiltRun", members(scheduled_runs.BuiltRun)),
                          ("admin", members(admin)), ("lineage", members(lineage)),
                          ("onboarding", members(onboarding))):
        documented |= {f"{owner}.{name}": call for name, call in called.items()}
    return {name: inspect.getdoc(value) or "" for name, value in documented.items()}


def test_no_help_names_a_part_of_8_x() -> None:
    found = {name: sorted(set(PART_OF_8_X.findall(text)))
             for name, text in docstrings().items() if PART_OF_8_X.search(text)}
    assert found == {}


def test_no_help_explains_two_versions_at_once() -> None:
    found = {name: sorted(set(TWO_VERSIONS.findall(text)))
             for name, text in docstrings().items()
             if name not in SPEAKS_OF_THE_UPGRADE and TWO_VERSIONS.search(text)}
    assert found == {}


def test_each_admin_notebook_a_message_names_is_one_a_project_starts_with(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    Project.start()
    started = {path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*.ipynb")}
    # An 8.10 Project's own, which the refusal outside a Project says is from before 9.
    started.add("admin/workflows/upgrade/upgrade.ipynb")
    named = {(module, notebook) for module in OF_9 for _, text in messages_of(module)
             for notebook in re.findall(r"\badmin/[\w/]+\.ipynb", text)}
    assert named, "no message names a notebook of a Project"
    assert sorted(pair for pair in named if pair[1] not in started) == []
