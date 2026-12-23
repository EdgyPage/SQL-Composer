"""What the docs say about converting again, `OVERWRITE`, the `columns` Decision and
Convertible Hive (Toolbox 8.12, ticket 06).

Since 8.12, convert run again stops before it writes over any file, lists every one at once,
and ends with an `OVERWRITE = {...}` to paste: each file `"overwrite"`, the old one moved to
admin/removed/, or `"keep"`. It writes no fresh copy, and `overwrite=True` only warns. A
column Hive gives no name, `_c0`, is a Decision, since 9 the line `COLUMN_1_NAME` in the
table's file. These tests read the docs a user
reads for each: the convert how-to, the Workflows overview, the README, `CONTEXT.md` and
`CHANGES.md`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import ROOT
from markdown_sections import context_entry, markdown_section
from test_workflows_page import part

HOW_TOS = ROOT / "worked_examples" / "how_to"
CONVERT_HOW_TO = HOW_TOS / "09_convert_someone_elses_hive.py"
README = ROOT / "docs" / "clean-branch-readme.md"
CHANGES = ROOT / "CHANGES.md"
# How-to 28 tells what each Upgrade step did, the 8.11 and 8.12 steps' archiving of the fresh
# copies convert once wrote among them, so it may name them.
TELLS_THE_UPGRADES = HOW_TOS / "28_upgrade_your_project_to_a_new_toolbox_version.py"
# What convert did before 8.12: a fresh copy beside a file you changed, and one switch for all.
RETIRED = re.compile(r"fresh/|fresh cop(?:y|ies)|overwrite=True")


def convert_how_to() -> str:
    return CONVERT_HOW_TO.read_text(encoding="utf-8")


def check_says_how_a_run_again_stops(text: str) -> None:
    """The text says convert stops, names `OVERWRITE`, both its answers and admin/removed/."""
    assert "OVERWRITE" in text
    assert re.search(r"\bstops?\b", text)
    assert '"overwrite"' in text
    assert '"keep"' in text
    assert "admin/removed/" in text


def test_the_convert_how_to_says_how_a_run_again_stops_and_how_to_answer_it() -> None:
    check_says_how_a_run_again_stops(convert_how_to())


def test_the_convert_how_to_shows_a_column_with_no_name_answered() -> None:
    assert re.search(r'\bCOLUMN_\d+_NAME = "\w+"', convert_how_to())


def test_the_workflows_overview_says_how_convert_run_again_stops() -> None:
    check_says_how_a_run_again_stops(part("convert"))


@pytest.mark.parametrize(
    "path",
    [README, ROOT / "docs" / "workflows.md",
     *sorted(path for path in HOW_TOS.glob("*.py") if path != TELLS_THE_UPGRADES)],
    ids=lambda path: path.name)
def test_no_doc_names_a_fresh_copy_or_overwrite_true(path: Path) -> None:
    found = RETIRED.findall(path.read_text(encoding="utf-8"))
    assert not found, f"{path.name} still names {found}"


def test_the_overview_names_no_fresh_copy_or_overwrite_true() -> None:
    found = RETIRED.findall(part("convert"))
    assert not found, f"the convert part still names {found}"


def test_the_readme_names_the_decision_line_of_a_column_with_no_name() -> None:
    assert re.search(r"\bCOLUMN_\d+_NAME\b", README.read_text(encoding="utf-8"))


def test_the_readme_says_how_convert_run_again_stops() -> None:
    check_says_how_a_run_again_stops(README.read_text(encoding="utf-8"))


def test_context_s_decision_entry_names_a_column_with_no_name() -> None:
    assert "no name" in context_entry("Decision")


def test_context_defines_convertible_hive() -> None:
    assert "final SELECT" in context_entry("Convertible Hive")


def test_changes_8_12_names_each_change() -> None:
    section = markdown_section(CHANGES, "8.12")
    assert "OVERWRITE" in section
    assert '"columns"' in section
    assert "Convertible Hive" in section


# --- overwrite=True dropped (Toolbox 8.13, ticket 03) ----------------------------------------
# No Copilot file, Example project, page in main's docs or convert's own docstring names
# overwrite=True, which 8.13 refuses.
SAYS_OVERWRITE_TRUE = re.compile(r"overwrite=True")
READ_FOR_OVERWRITE_TRUE = [
    *sorted(path for folder in (ROOT / "copilot", ROOT / "tools" / "copilot_sources")
            for path in folder.rglob("*") if path.suffix in {".txt", ".md", ".py"}),
    *sorted(path for path in (ROOT / "example_projects").rglob("*")
            if path.suffix in {".py", ".ipynb", ".md", ".hql", ".sql"}),
    *sorted((ROOT / "docs" / "main").glob("*.html")),
]


@pytest.mark.parametrize("path", READ_FOR_OVERWRITE_TRUE,
                         ids=lambda path: path.relative_to(ROOT).as_posix())
def test_no_copilot_file_example_project_or_page_names_overwrite_true(path: Path) -> None:
    found = SAYS_OVERWRITE_TRUE.findall(path.read_text(encoding="utf-8"))
    assert not found, f"{path.relative_to(ROOT).as_posix()} still names overwrite=True"


def test_converts_docstring_names_no_overwrite_true() -> None:
    from sqlglot_composer import onboarding

    assert "overwrite=True" not in (onboarding.convert.__doc__ or "")
