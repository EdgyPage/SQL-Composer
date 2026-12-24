"""The HTML standard's rules a test can hold, and the one page module every lineage page comes
from: Toolbox 8.7, ticket 04 (docs/agents/standards.md, "HTML pages"); and its bold colours,
ticket 05.

export_lineage, a Saved table's lineage() and lineage.export_project_lineage each write an HTML
page and its Markdown twin, and so, since Toolbox 8.8, does
lineage.export_lineage_difference. Each page is built from
`sqlglot_composer/sql_builder/html_page.py`, which holds the colour tokens, each written once,
the base CSS, the legend, the drawing's script and the side panel's. The tests read the pages
the four exports write, and the Toolbox's own files: no colour is written outside the token
table, no page has an inline style, every page loads nothing from outside itself, and every page
comes from the one module. Since ticket 06, a click on a box opens a panel, and each line of a
page's Markdown twin is on its HTML page too.
"""

from __future__ import annotations

import ast
import datetime
import html
import json
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
from conftest import project_on_the_path, toolbox_folder, toolbox_module
from offline_policy import external_references
from test_build_run import IMPORTS, NOW, TABLE_FILES, write_table_files
from test_lineage import BY_HAND, runs_per_team
from test_lineage_state import FIRST_TIME, chain, make_the_folders

from sqlglot_composer import Project, export_lineage, lineage, to_hive, unchecked_hive
from sqlglot_composer.notebooks import read_cells, write_cell_text

TOOLBOX = toolbox_folder()
# The name lineage.export_project_lineage gives its page, at the time the tests pin.
STEM = "20261109-093000-project"
# A colour written as hex, #rgb to #rrggbbaa, but not an HTML character code such as &#9888;.
HEX = re.compile(r"(?<![&\w])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
# A colour written as a CSS function.
COLOUR_FUNCTION = re.compile(r"\b(?:rgba?|hsla?)\(")
# A style attribute, in markup or in markup a script writes.
STYLE_ATTRIBUTE = re.compile(r"\sstyle\s*=", re.IGNORECASE)
# The block of the page's CSS that defines each token, and a CSS line that names one.
TOKEN_BLOCK = re.compile(r":root\{[^}]*\}")
TOKEN_USE = re.compile(r"var\(--([\w-]+)\)")


def html_page() -> ModuleType:
    """The page module, sqlglot_composer/sql_builder/html_page.py."""
    return toolbox_module("html_page")


# mart.team_jobs's write, reading mart.teams, which reads it: a loop. It imports it inside
# write(), so both files import.
LOOPING = IMPORTS + '''
team_jobs = SavedTable("mart.team_jobs", columns={"job_id": "bigint", "team": "string"},
                       location="/data/your_team/mart.db/team_jobs")


def write():
    from tables.mart.teams import teams
    return statement(INSERT_OVERWRITE(team_jobs), SELECT(AS(teams.jobs, "job_id"), teams.team),
                     FROM(teams))
'''
# Two Scheduled runs' # scheduled cells: each build adds the writes of what it reads.
SCHEDULED = {
    "weekly": '''# scheduled
from tables.mart import teams


def statements():
    return {"busiest": teams.busiest()}
''',
    "daily": '''# scheduled
from tables.mart import team_count


def statements():
    return {"count": team_count.write()}
''',
}


@pytest.fixture
def pages(tmp_path: Path, monkeypatch: pytest.MonkeyPatch
          ) -> Iterator[dict[str, tuple[str, str]]]:
    """Each page the four exports write, by what wrote it: the HTML, then its Markdown twin.
    The Project's page is written twice, read as soon as it is written: with a loop, then with
    a table two Scheduled runs write. The Lineage difference's (Toolbox 8.8, ticket 06) is
    written from a Lineage state of its own."""
    html_file, _ = export_lineage(runs_per_team(), unchecked_hive(BY_HAND),
                                  to=tmp_path / "statements" / "lineage.html")
    read = {"export_lineage": texts(html_file)}
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    monkeypatch.chdir(root)
    Project.start()
    write_table_files(root, {**TABLE_FILES, "mart.team_jobs": LOOPING})
    with project_on_the_path(root, ("tables", "building_blocks", "warehouse")):
        lineage.export_project_lineage(root)
        read["export_project_lineage, a loop"] = texts(project_page(root))
        write_table_files(root, TABLE_FILES)
        project = Project(root)
        for name, scheduled in SCHEDULED.items():
            project.new_scheduled_run(name)
            notebook = root / "scheduled_runs" / name / f"{name}.ipynb"
            [number] = [number for number, (_, text) in enumerate(read_cells(notebook), start=1)
                        if text.startswith("# scheduled")]
            write_cell_text(notebook, number, scheduled)
        read["a table's lineage"] = texts(project.table("mart.teams").lineage()[0])
        lineage.export_project_lineage(root)
        read["export_project_lineage"] = texts(project_page(root))
        read["export_lineage_difference"] = difference_page(tmp_path / "difference",
                                                            monkeypatch)
        yield read


def difference_page(root: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    """The page lineage.export_lineage_difference writes, and its twin, for two recordings of
    three tables: one read, one changed at the table itself and one that reads it, a minute
    apart. The clock is put back at NOW after."""
    root.mkdir()
    make_the_folders(root)
    times = iter(FIRST_TIME + datetime.timedelta(minutes=n) for n in range(10))
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: next(times))
    state = toolbox_module("lineage_state")
    state.record(root, chain(), "first")
    state.record(root, chain(up_own="up-2", up_effective="up-e2", down_effective="down-e2"),
                 "changed")
    _, written = toolbox_module("lineage_difference").write_difference(
        root, "export_lineage_difference()", None, None, {})
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    return texts(root / written[0])


def project_page(root: Path) -> Path:
    """The page lineage.export_project_lineage writes, at the time the tests pin."""
    return root / "admin" / "lineage" / f"{STEM}.html"


def texts(html_file: Path) -> tuple[str, str]:
    """An HTML page and its Markdown twin, as text."""
    return (html_file.read_text(encoding="utf-8"),
            html_file.with_suffix(".md").read_text(encoding="utf-8"))


def toolbox_files() -> list[Path]:
    """Each Python file of the Toolbox, those of its subfolders too."""
    return sorted(TOOLBOX.rglob("*.py"))


def path_in_the_toolbox(path: Path) -> str:
    return path.relative_to(TOOLBOX).as_posix()


def token_table_lines() -> range:
    """The lines of html_page.py that the token table, COLOURS, takes up."""
    tree = ast.parse((TOOLBOX / "sql_builder" / "html_page.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.AnnAssign | ast.Assign) and "COLOURS" in ast.unparse(node):
            return range(node.lineno, node.end_lineno + 1)
    raise AssertionError("sql_builder/html_page.py has no COLOURS")


# --- The token table --------------------------------------------------------------------------


@pytest.mark.parametrize("path", toolbox_files(), ids=path_in_the_toolbox)
def test_no_colour_is_written_outside_the_token_table(path: Path) -> None:
    table = token_table_lines() if path.name == "html_page.py" else range(0)
    found = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        colours = HEX.findall(line) + COLOUR_FUNCTION.findall(line)
        if colours and number not in table:
            found.append(f"line {number}: {', '.join(colours)}")
    assert found == []


def test_each_token_is_a_colour_and_each_kind_names_tokens() -> None:
    module = html_page()
    assert all(HEX.fullmatch(value) for value in module.COLOURS.values())
    for kind in module.KINDS.values():
        assert {kind.fill, kind.edge} - {None} <= set(module.COLOURS)


def test_a_colour_changed_in_the_token_table_changes_the_page(
        pages: dict[str, tuple[str, str]], monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path) -> None:
    monkeypatch.setitem(html_page().COLOURS, "folder", "#123456")
    lineage.export_project_lineage(tmp_path / "project")
    page, _ = texts(project_page(tmp_path / "project"))
    assert "--folder:#123456" in TOKEN_BLOCK.search(page)[0]


# --- The rules each page keeps ----------------------------------------------------------------


def test_each_page_names_its_colours_only_through_the_tokens(
        pages: dict[str, tuple[str, str]]) -> None:
    tokens = html_page().COLOURS
    for made_by, (page, _) in pages.items():
        assert len(TOKEN_BLOCK.findall(page)) == 1, made_by
        rest = TOKEN_BLOCK.sub("", page)
        assert HEX.findall(rest) + COLOUR_FUNCTION.findall(rest) == [], made_by
        assert set(TOKEN_USE.findall(page)) <= set(tokens), made_by


def test_no_markdown_draws_or_colours(pages: dict[str, tuple[str, str]]) -> None:
    for made_by, (_, markdown) in pages.items():
        assert "```mermaid" not in markdown, made_by
        assert "classDef" not in markdown, made_by
        assert HEX.findall(markdown) == [], made_by


def test_no_page_has_an_inline_style(pages: dict[str, tuple[str, str]]) -> None:
    for made_by, (page, _) in pages.items():
        assert STYLE_ATTRIBUTE.findall(page) == [], made_by


def test_every_page_loads_nothing_from_outside_itself(
        pages: dict[str, tuple[str, str]]) -> None:
    for made_by, (page, _) in pages.items():
        assert external_references(page) == [], made_by


# --- One page module --------------------------------------------------------------------------


def test_every_page_comes_from_the_one_module(pages: dict[str, tuple[str, str]]) -> None:
    module = html_page()
    assert set(pages) >= {"export_lineage", "a table's lineage", "export_project_lineage",
                          "export_lineage_difference"}
    for made_by, (page, _) in pages.items():
        assert page.startswith("<!doctype html>\n<html><head><meta charset=\"utf-8\">"), made_by
        assert module.BASE_CSS in page, made_by
        assert '<div class="key">' in page, made_by


def test_the_drawings_and_the_panels_script_comes_from_the_module(
        pages: dict[str, tuple[str, str]]) -> None:
    module = html_page()
    for made_by, (page, _) in pages.items():
        for piece in (module.DRAWING_CSS, module.PANEL_CSS, module.DRAWING_SCRIPT,
                      module.PANEL_SCRIPT):
            assert piece in page, made_by


# --- The side panel and the Markdown: Toolbox 8.7, ticket 06 --------------------------------


def text_shown(page: str) -> str:
    """What a reader of an HTML page can read in it: its body, scripts left out, every tag
    taken away and every character code read."""
    body = page.split("<body>", 1)[1]
    body = re.sub(r"<script>.*?</script>", "", body, flags=re.DOTALL)
    return html.unescape(re.sub(r"<[^>]+>", "", body))


def markdown_text(line: str) -> str:
    """A line of Markdown as a reader reads it: its heading's #s, its list's "- ", its quote's
    "> ", its bold's ** and its inline code's backticks taken away."""
    line = re.sub(r"^(?:#+ |- |> )", "", line).replace("**", "")
    return re.sub(r"(`+) ?(.*?) ?\1", r"\2", line)


def markdown_lines(markdown: str) -> list[str]:
    """Each line of a Markdown page a reader reads, as markdown_text gives it: a fenced block's
    lines as they are, and no fence, rule or empty line."""
    lines, fenced = [], False
    for line in markdown.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif fenced:
            lines.append(line)
        elif line.strip() and line != "---":
            lines.append(markdown_text(line))
    return lines


def test_every_line_of_each_markdown_is_in_its_html_too(
        pages: dict[str, tuple[str, str]]) -> None:
    for made_by, (page, markdown) in pages.items():
        shown = text_shown(page)
        assert [line for line in markdown_lines(markdown) if line not in shown] == [], made_by


def test_each_page_has_a_panel_and_no_report(pages: dict[str, tuple[str, str]]) -> None:
    for made_by, (page, _) in pages.items():
        assert '<aside id="panel"' in page, made_by
        assert 'id="report"' not in page, made_by


def test_the_markdown_keeps_each_step_what_it_reads_and_writes_and_its_hive(
        pages: dict[str, tuple[str, str]]) -> None:
    markdown = pages["export_lineage"][1]
    assert "\n## statement_1\n" in markdown
    assert ("- Reads: ops.job_runs, ops.jobs\n- Writes: no table, its rows come back to you"
            in markdown)
    assert "### Hive as submitted\n\n```sql\nSELECT\n" in markdown
    project_markdown = pages["export_project_lineage"][1]
    assert "\n## `mart.teams`\n" in project_markdown
    assert "- Written by Scheduled runs: daily and weekly ⚠" in project_markdown
    assert "INSERT OVERWRITE TABLE mart.teams" in project_markdown


def boxes_of(page: str) -> list[str]:
    """Each box a page draws in Python, as its <g ...> tag."""
    return re.findall(r'<g class="n [^"]*"[^>]*>', page)


def test_each_project_box_is_reached_with_tab_and_opens_its_part(
        pages: dict[str, tuple[str, str]]) -> None:
    for made_by in ("export_project_lineage", "export_project_lineage, a loop"):
        page = pages[made_by][0]
        boxes = boxes_of(page)
        assert boxes, made_by
        for box in boxes:
            assert 'tabindex="0"' in box and 'role="button"' in box, box
            for part in re.search(r'data-parts="([^"]*)"', box)[1].split():
                assert f'<div class="part" id="{part}">' in page, box


def test_each_statement_box_opens_a_part_of_its_step(
        pages: dict[str, tuple[str, str]]) -> None:
    for made_by in ("export_lineage", "a table's lineage"):
        page = pages[made_by][0]
        data = json.loads(re.search(r"const graph = (\{.*\});\n", page)[1])
        for box in data["boxes"]:
            assert box["parts"], box
            for part in box["parts"]:
                assert f'<div class="part" id="{part}">' in page, box
            if box["entry"]:
                assert f'<div class="part" id="{box["entry"]}">' in page, box
        assert 'tabindex="0" role="button"' in page, made_by


def test_the_panel_shows_a_steps_hive_whole_with_a_copy_button(
        pages: dict[str, tuple[str, str]]) -> None:
    page = pages["export_lineage"][0]
    hive = html.escape(to_hive(runs_per_team()))
    button = '<button type="button" class="copy">Copy</button>'
    assert f'<div class="hive">{button}<pre>{hive}</pre>' in page
    assert "<li>Reads: ops.job_runs, ops.jobs</li>" in page


def test_the_project_panel_shows_each_table_its_runs_and_its_hive(
        pages: dict[str, tuple[str, str]]) -> None:
    page = pages["export_project_lineage"][0]
    team_jobs = page.split("<h2><code>mart.team_jobs</code></h2>", 1)[1].split("<h2>", 1)[0]
    assert "<li>Written by Scheduled runs: daily and weekly ⚠</li>" in team_jobs
    # Its value is a stand-in's, as the page is drawn without calling the function.
    assert "<li>Run value: tables.mart.team_jobs.first_job() gave " in team_jobs
    assert ("<h3>Hive as submitted by its table file, the Scheduled run daily and the "
            "Scheduled run weekly</h3>") in team_jobs
    assert '<button type="button" class="copy">Copy</button>' in team_jobs


# --- Bold colours (ticket 05) -----------------------------------------------------------------

def six_digits(colour: str) -> str:
    """A hex colour written #rrggbb in lower case, however the token table writes it."""
    digits = colour.lstrip("#").lower()
    if len(digits) == 3:
        digits = "".join(digit * 2 for digit in digits)
    return f"#{digits}"


def luminance(colour: str) -> float:
    """A colour's relative luminance, as WCAG 2 works it out from its sRGB value."""
    digits = six_digits(colour)[1:]
    channels = []
    for start in (0, 2, 4):
        value = int(digits[start:start + 2], 16) / 255
        channels.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    """WCAG 2's contrast ratio of two colours, from 1 to 21."""
    lighter, darker = sorted([luminance(one), luminance(other)], reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def page_kinds(made_by: str) -> list[str]:
    """The kinds of box the page made by `made_by` draws, as its legend names them."""
    builder = toolbox_module("graph")
    if "project" in made_by:
        builder = toolbox_module("project_lineage")
    elif "difference" in made_by:
        builder = toolbox_module("lineage_difference")
    return [kind for kind, _ in builder.LEGEND if kind is not None]


def kind_colour(name: str) -> str:
    """A kind's colour, the one that tells it apart: its fill, or its edge if it has none."""
    kind = html_page().KINDS[name]
    return six_digits(html_page().COLOURS[kind.fill or kind.edge])


def test_the_contrast_is_worked_out_as_wcag_says() -> None:
    assert contrast("#000", "#fff") == pytest.approx(21)
    assert contrast("#777", "#fff") == pytest.approx(4.48, abs=0.01)


def test_a_boxs_text_reads_on_every_kinds_fill() -> None:
    colours = html_page().COLOURS
    for name, kind in html_page().KINDS.items():
        if kind.fill is None:
            continue
        for text in ("ink", "box-text"):  # a box's first line, and its others
            assert contrast(colours[text], colours[kind.fill]) >= 4.5, (name, text)
    assert contrast(colours["loop-text"], colours["page"]) >= 4.5


def test_no_two_kinds_on_one_page_share_a_colour(pages: dict[str, tuple[str, str]]) -> None:
    for made_by in pages:
        colours = [kind_colour(name) for name in page_kinds(made_by)]
        assert len(colours) == len(set(colours)), made_by


def test_the_loops_red_is_used_for_nothing_else() -> None:
    colours = html_page().COLOURS
    red = six_digits(colours["loop"])
    assert [name for name, value in colours.items() if six_digits(value) == red] == ["loop"]


@pytest.mark.parametrize("path", toolbox_files(), ids=path_in_the_toolbox)
def test_only_the_page_module_starts_a_page_or_its_css(path: Path) -> None:
    if path.name == "html_page.py":
        return
    text = path.read_text(encoding="utf-8").lower()
    assert ("<!doctype" not in text and "<style" not in text and ":root{" not in text)


def test_the_legend_draws_each_kind_by_its_class() -> None:
    legend = html_page().legend([("table", "table column"), (None, "an <arrow> & a note")])
    assert legend == ('<div class="key">\n<span><i class="sw table"></i>table column</span>\n'
                      "<span>an &lt;arrow&gt; &amp; a note</span>\n</div>")
