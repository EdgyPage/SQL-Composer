"""One source of steps: each Workflow's steps, as `sqlglot_composer/workflows.py` lists them,
are the steps docs/workflows.md lists, in the same order (Toolbox 8.1, ticket 01).

Toolbox 9 has no Workflows: the README, the how-tos and the Copilot files no longer list their
steps (tickets 29 and 31), and tests/test_docs_on_9.py and tests/test_copilot_files_teach_9.py
hold what those call. This file goes with docs/workflows.md, in ticket 30.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import toolbox_module

ROOT = Path(__file__).resolve().parents[2]
workflows = toolbox_module("workflows")
# Each page that lists every Workflow's steps, written from workflows.py.
PAGES = ("docs/workflows.md",)


def _flat(text: str) -> str:
    """Text with each run of spaces and line breaks one space: a step's name may wrap."""
    return " ".join(text.split())


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("workflow", workflows.WORKFLOWS, ids=lambda workflow: workflow.name)
def test_each_page_lists_each_workflows_steps_in_order(page: str,
                                                       workflow: workflows.Workflow) -> None:
    _lists_its_steps_in_order(page, workflow)


def _lists_its_steps_in_order(page: str, workflow: workflows.Workflow) -> None:
    text = _flat((ROOT / page).read_text(encoding="utf-8"))
    start = text.find(f"1. {_flat(workflow.steps[0].name)}")
    assert start >= 0, f"{page} doesn't list {workflow.name}'s first step"
    for number, step in enumerate(workflow.steps, 1):
        found = text.find(f"{number}. {_flat(step.name)}", start)
        assert found >= 0, (f"{page} doesn't list {workflow.name}'s step {number}, "
                            f"{step.name}, after the step before it")
        start = found
