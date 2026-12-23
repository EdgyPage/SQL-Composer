"""No text of Toolbox 9 asks for a restart that changes nothing (toolbox-9-build ticket 52).

The rule is `restart_words.py`'s. The tests read every text the Toolbox's modules hold, which
are its printouts, refusals, docstrings and notebook cells, then the README, the how-tos and the
Copilot sources.
"""

from __future__ import annotations

import re
from pathlib import Path

import how_to_page
import pytest
from conftest import ROOT
from markdown_sections import markdown_section
from restart_words import needless_restarts, texts_in
from test_how_tos import HOW_TOS

TOOLBOX = ROOT / "sqlglot_composer"
# 8.x's shell, which ticket 28 deletes, and the 8.x notebook an older Upgrade step writes.
OF_THE_OLD_SHELL = {"project.py", "workflows.py", "upgrade_workflows.py"}
MODULES = [path for path in sorted(TOOLBOX.rglob("*.py"))
           if path.relative_to(TOOLBOX).as_posix() not in OF_THE_OLD_SHELL]
README = ROOT / "docs" / "clean-branch-readme.md"
COPILOT_SOURCES = sorted((ROOT / "tools" / "copilot_sources").glob("*.txt"))
TEACH_THE_RULE = [path for path in COPILOT_SOURCES if path.name[:2] in ("01", "09", "25")]


@pytest.mark.parametrize(("text", "is_needless"), [
    ("Save it. Then restart the notebook's kernel, so Python reads the file again.", True),
    ("Restart the kernel first, if you edited it since the notebook imported it.", True),
    ("Restart the kernel only before project.check(query), if you imported it.", True),
    ("Start a fresh\nsession in admin/workbench.ipynb.", True),
    ("from sqlglot_composer import Table\n\nThen restart the kernel and check again.", True),
    ("Restart the kernel only:\n\n- to use, in a cell, a name you imported.", False),
    ("Copy sqlglot_composer in, then restart the kernel.", False),
    ("Restart the kernel only to use, in a cell, a name you imported.", False),
    ("An edit needs no restart.", False),
])
def test_a_restart_is_needless_unless_the_text_gives_a_reason_the_rule_allows(
        text: str, is_needless: bool) -> None:
    assert bool(needless_restarts(text)) is is_needless


def test_no_text_of_the_toolbox_asks_for_a_needless_restart() -> None:
    found = [f"{path.relative_to(TOOLBOX).as_posix()}: {sentence}" for path in MODULES
             for text in texts_in(path.read_text(encoding="utf-8"))
             for sentence in needless_restarts(text)]
    assert found == []


def test_the_readme_asks_for_no_needless_restart() -> None:
    # Its Update section is about a new Toolbox throughout, so each restart there is needed.
    text = README.read_text(encoding="utf-8").replace(markdown_section(README, "Update"), "")
    assert needless_restarts(text) == []


def test_no_how_to_asks_for_a_needless_restart() -> None:
    assert [f"{path.stem}: {sentence}" for path in HOW_TOS
            for sentence in needless_restarts(how_to_page.docstring_of(path))] == []


def test_no_how_to_drops_an_import_to_have_a_file_read_again() -> None:
    assert [path.stem for path in HOW_TOS
            if "del sys.modules" in path.read_text(encoding="utf-8")] == []


def test_no_copilot_source_asks_for_a_needless_restart() -> None:
    assert [f"{path.name}: {sentence}" for path in COPILOT_SOURCES
            for sentence in needless_restarts(path.read_text(encoding="utf-8"))] == []


@pytest.mark.parametrize("path", TEACH_THE_RULE, ids=lambda path: path.stem)
def test_a_copilot_source_says_a_file_is_read_as_it_was_last_saved(path: Path) -> None:
    flat = " ".join(path.read_text(encoding="utf-8").split())
    assert re.search(r"\blast saved\b|\bon disk\b", flat)
