"""The Clean branch README's examples run."""

from __future__ import annotations

import doctest
import importlib
import re
from pathlib import Path

import pytest

import example_database
from conftest import project_on_the_path, toolbox_module

TEMPLATE = Path(__file__).resolve().parents[1] / "docs" / "clean-branch-readme.md"


def python_blocks(markdown: str) -> list[str]:
    return re.findall(r"^```python\n(.*?)^```$", markdown, re.MULTILINE | re.DOTALL)


BLOCKS = python_blocks(TEMPLATE.read_text(encoding="utf-8"))


def run_the_readme(folder: Path, blocks: list[str] = BLOCKS) -> tuple[int, str]:
    """Run the README's examples in `folder`, the folder you're working in, as from a notebook
    there: Project.start() makes a Project in it, and the notebook imports the Project's own
    files, such as warehouse.py, from it. Gives how many failed, and doctest's report."""
    # The steps write connect(conn): conn is the user's own connection, and here, as when the
    # README's outputs were made, the Example database's, which main doesn't hold.
    shared: dict = {"conn": example_database}
    runner = doctest.DocTestRunner(optionflags=doctest.NORMALIZE_WHITESPACE)
    report = []
    with project_on_the_path(folder, ("tables", "references", "building_blocks", "warehouse")):
        for block in blocks:
            # The block before may have made the files this one imports, such as warehouse.py.
            importlib.invalidate_caches()
            test = doctest.DocTestParser().get_doctest(block, shared, "README", None, 0)
            runner.run(test, out=report.append, clear_globs=False)
            shared = test.globs
    return runner.failures, "".join(report)


@pytest.mark.parametrize("number", range(len(BLOCKS)))
def test_the_readme_examples_run(
        number: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    failures, report = run_the_readme(tmp_path, BLOCKS[: number + 1])
    assert failures == 0, report


def test_the_readme_never_tells_you_to_import_the_example_database() -> None:
    """Main doesn't hold it (Toolbox 8.7, ticket 12): the steps are read, not run, and say once
    whose its tables are (ticket 13)."""
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "example_database" not in text
    assert "are that Example warehouse's, which the download doesn't hold" in " ".join(
        text.split())


def test_the_readme_counts_the_names_the_star_import_brings() -> None:
    # The README's counts are written by hand: each is checked here against the Toolbox.
    names = toolbox_module().__all__
    text = " ".join(TEMPLATE.read_text(encoding="utf-8").split())
    assert f"the {len(names)} names listed here" in text
