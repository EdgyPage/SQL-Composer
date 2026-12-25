"""The Workflows overview, `workflows.html`: one drawing of each Workflow of Toolbox 9, an arrow
for each hand-off, and, for each, the one call that does it and its common tripping points
(Toolbox 8.7, ticket 07; toolbox-9-build ticket 30).

In 9 a Workflow is one action the user calls, so the page draws the actions the README's
"The Workflows" lists, and SQL Builder, which draws a table for one of them. The page is
written by `tools/workflows_page.py`, built with the page module,
`sqlglot_composer/sql_builder/html_page.py`. It is committed and ships beside the how-to page,
so these tests read the committed copy, and one fails if writing it again would change it.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
import toolbox_registry
import workflows_page
from conftest import docs_folder, page_text, toolbox_module
from markdown_sections import markdown_section
from offline_policy import external_references
from test_example_gallery import TagCounter
from test_html_page import COLOUR_FUNCTION, HEX, STYLE_ATTRIBUTE, TOKEN_BLOCK, TOKEN_USE
from words_of_8_x import check_teaches_nothing_of_8_x

from sqlglot_composer import SavedTable, onboarding

ROOT = Path(__file__).resolve().parent.parent
PAGE = docs_folder() / "workflows.html"
README = ROOT / "docs" / "clean-branch-readme.md"
# Each box the page draws, with what its part gives to call, or to open.
ACTIONS = {
    "add_table": "onboarding.add_table(",
    "builder": "SQLBuilder(",
    "convert": "onboarding.convert(",
    "convert_workbook": "onboarding.convert_workbook(",
    "compare": "onboarding.compare(",
    "promote": ".promote()",
    "change": ".change(execute",
    "change_column": "project.change_column(",
    "new_scheduled_run": "project.new_scheduled_run(",
    "upgrade": "project.upgrade()",
}
# A box of the drawing: an SVG group of class "n", its id "box_" and the action's name.
BOX = re.compile(r'<g class="n [^"]*" id="box_(\w+)"')
# An arrow of the drawing, by the boxes at its two ends.
ARROW = re.compile(r'<path class="e" data-a="box_(\w+)" data-b="box_(\w+)"')
# A call of a table's own, such as table.promote() or team_days.change(execute, ...).
TABLE_CALL = re.compile(r"\b(?:table|team_days)\.(\w+)\(")


def page() -> str:
    return PAGE.read_text(encoding="utf-8")


def part(name: str) -> str:
    """The part of the side panel about `name`: an action, "builder" or "every"."""
    found = re.search(rf'<section id="{name}">(.*?)</section>', page(), re.DOTALL)
    assert found, f"the panel has no part for {name}"
    return found.group(1)


def test_the_committed_page_is_what_the_tool_writes() -> None:
    committed = page() if PAGE.exists() else ""
    assert workflows_page.page_text() == committed, (
        f"{PAGE.relative_to(ROOT).as_posix()} is out of date: run python "
        "tools/workflows_page.py")


def test_each_action_and_the_builder_is_a_box_of_the_drawing() -> None:
    assert sorted(BOX.findall(page())) == sorted(ACTIONS)


@pytest.mark.parametrize("name", ACTIONS)
def test_each_part_gives_the_call_to_make(name: str) -> None:
    assert ACTIONS[name] in page_text(part(name))


def test_the_page_draws_each_action_the_readme_lists() -> None:
    rows = re.findall(r"^\| [^|]+ \| `([^`]+)` \|", markdown_section(README, "The Workflows"),
                      re.MULTILINE)
    assert len(rows) >= 10
    shown = page_text(page())
    assert [row for row in rows if row.split("(")[0] + "(" not in shown] == []


def test_the_page_teaches_nothing_of_8_x() -> None:
    check_teaches_nothing_of_8_x(page_text(page()))


def test_the_page_names_only_calls_9_has() -> None:
    shown = page_text(page())
    named = set(re.findall(r"\bonboarding\.(\w+)\(", shown))
    assert named == set(onboarding.__all__)
    calls = set(TABLE_CALL.findall(shown))
    assert calls and sorted(name for name in calls if not hasattr(SavedTable, name)) == []


def test_the_page_is_written_without_the_old_workflows() -> None:
    """The tool reads neither the old drawing's tool nor 8.x's list of steps, and that tool and
    the page it wrote are gone."""
    names = {name for node in ast.walk(ast.parse(Path(workflows_page.__file__).read_text(
                 encoding="utf-8")))
             if isinstance(node, (ast.Import, ast.ImportFrom))
             for name in [getattr(node, "module", None) or "",
                          *(alias.name for alias in node.names)]}
    assert sorted(name for name in names
                  if name.split(".")[-1] in ("workflow_graph", "workflows")) == []
    assert [path for path in ("tools/workflow_graph.py", "docs/workflows.md")
            if (ROOT / path).exists()] == []


def test_each_hand_off_is_an_arrow_between_two_boxes_and_said_on_both_parts() -> None:
    arrows = set(ARROW.findall(page()))
    assert arrows == {(hand_off.source, hand_off.target)
                      for hand_off in workflows_page.HAND_OFFS}
    for source, target in arrows:
        assert f'On to <a class="go" href="#{target}">' in part(source)
        assert f'From <a class="go" href="#{source}">' in part(target)


def test_the_arrows_lead_from_a_table_to_its_scheduled_run() -> None:
    assert {("add_table", "convert"), ("builder", "convert_workbook"), ("convert", "compare"),
            ("convert_workbook", "compare"), ("compare", "promote"),
            ("promote", "new_scheduled_run")} <= set(ARROW.findall(page()))


@pytest.mark.parametrize("name", ACTIONS)
def test_each_box_has_its_tripping_points(name: str) -> None:
    found = re.search(r"<h3>Common tripping points</h3><ul>(.*?)</ul>", part(name), re.DOTALL)
    assert found and found.group(1).count("<li>") >= 2


def test_every_tripping_point_is_for_a_box_or_for_every_workflow() -> None:
    assert set(workflows_page.TRIPPING_POINTS) == {*ACTIONS, "every"}


def test_the_part_for_every_workflow_says_where_a_decision_waits() -> None:
    words = page_text(part("every"))
    assert "Decision line" in words and "project.check()" in words


def test_each_part_links_a_how_to_that_is_there() -> None:
    slugs = {path.stem[3:] for path in (ROOT / "worked_examples" / "how_to").glob("*.py")}
    for name in ACTIONS:
        linked = re.findall(r'href="how_to\.html#(\w+)"', part(name))
        assert linked, f"{name}'s part links no how-to"
        assert [slug for slug in linked if slug not in slugs] == []


def test_each_link_inside_the_page_lands_on_a_part() -> None:
    for name in re.findall(r'href="#(\w+)"', page()):
        part(name)


def test_the_page_is_built_by_the_page_module_and_holds_to_the_html_standard() -> None:
    html_page = toolbox_module("html_page")
    text = page()
    assert text.startswith('<!doctype html>\n<html><head><meta charset="utf-8">')
    assert html_page.BASE_CSS in text and html_page.DRAWING_CSS in text
    assert html_page.DRAWING_SCRIPT in text
    assert external_references(text) == []
    assert not STYLE_ATTRIBUTE.search(text)
    outside_tokens = TOKEN_BLOCK.sub("", text)
    assert HEX.findall(outside_tokens) == [] and not COLOUR_FUNCTION.search(outside_tokens)
    assert set(TOKEN_USE.findall(text)) <= set(html_page.COLOURS)


def test_without_its_script_every_part_shows() -> None:
    """The script hides every part but the one shown; without it, each shows, in turn."""
    assert ".scripted .panel section:not(.shown){display:none}" in page()
    assert " hidden" not in page()


def test_every_tag_on_the_page_is_closed() -> None:
    parser = TagCounter()
    parser.feed(page())
    assert parser.problems == [] and parser.open == []


def test_the_readme_links_the_page_from_the_workflows() -> None:
    assert f"](../{toolbox_registry.DOCS}/workflows.html)" in markdown_section(
        README, "The Workflows")


def test_the_page_ships_in_mains_docs() -> None:
    assert "workflows.html" in toolbox_registry.PAGES
