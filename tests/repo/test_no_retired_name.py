"""No page a user reads names a call or a path Toolbox 8.0 took out (Toolbox 8.0, ticket 19), or
a call or a button SQL Builder no longer has (toolbox-9-build ticket 67).

8.0 replaced 7.2's one-action admin notebooks with the Workflow notebooks in admin/workflows/,
made every Conversion a batch whose index is admin/workflows/convert/<name>/, and took out
finish_conversion and conversion_notebook. CHANGES.md and the frozen 7.2
Example projects name them on purpose, to say what changed, and are not read here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
# Every page a user reads: the README template, the glossary, the how-tos and Worked examples,
# the Copilot files, both Example projects, the Toolbox's docstrings and refusals, and the
# pages generated from them.
READ = [ROOT / "docs" / "clean-branch-readme.md", ROOT / "CONTEXT.md",
        *sorted((ROOT / "worked_examples").rglob("*.py")),
        *sorted((ROOT / "copilot").glob("*.txt")),
        *sorted((ROOT / "example_projects").rglob("*.md")),
        *sorted((ROOT / "example_projects").rglob("*.ipynb")),
        *[path for path in sorted((ROOT / "sqlglot_composer").rglob("*.py"))
          if path.name != "upgrades.py"],
        *sorted((ROOT / "docs" / "main").glob("*.html"))]
# The one-action admin notebooks 7.2's start() wrote, which 8.0's Workflow notebooks, in
# admin/workflows/, and admin/remove.ipynb take the place of.
RETIRED_IN_8_0 = ("new_table", "remove_table", "add_references", "change_a_saved_table",
                  "convert", "upgrade")
RETIRED = [
    *[f"admin/{name}.ipynb" for name in RETIRED_IN_8_0],
    "admin/conversions/", "finish_conversion", "conversion_notebook",
]
# What SQL Builder had while it could read a warehouse; ADR 0020 says why it can't.
RETIRED_FROM_SQL_BUILDER = (
    "SQLBuilder(query", "Run the Hive", "Read this table", "Table to read", "Save as a table",
    "Save the Formula workbook", "from rows you paste", "a few rows you paste",
    # What it called a step, and the button that opens a drawing, until its folder's README.
    "Open a Formula workbook", "at **Shape**", "Add a shape for", "add a shape for",
)


@pytest.mark.parametrize("path", READ, ids=lambda path: path.relative_to(ROOT).as_posix())
def test_no_page_names_a_retired_call_or_path(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    named = [retired for retired in RETIRED if re.search(re.escape(retired), text)]
    assert named == [], f"{path.relative_to(ROOT).as_posix()} names what 8.0 took out"


@pytest.mark.parametrize("path", [*READ, ROOT / "CHANGES.md"],
                         ids=lambda path: path.relative_to(ROOT).as_posix())
def test_no_page_teaches_what_sql_builder_no_longer_has(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".ipynb":
        cells = json.loads(text)["cells"]
        text = "\n".join("".join(cell["source"]) for cell in cells)
    # A line of prose may break inside a button's name.
    text = " ".join(text.split())
    assert [each for each in RETIRED_FROM_SQL_BUILDER if each in text] == []
