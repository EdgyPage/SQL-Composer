"""The how-tos, and the page the Toolbox ships them on, `how_to.html`.

`tools/how_to_page.py` writes the page from the how-tos in `worked_examples/how_to/`, running
each step on the Example database. The page is committed and ships with the Toolbox, so these
tests read the committed copy, and one fails if writing it again would change it. Each how-to
also runs as a doctest, as one fresh notebook in a folder of its own, with today pinned.
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import doctest
import html
import json
import os
import re
import shutil
import subprocess
import textwrap
from collections.abc import Sequence
from pathlib import Path

import pytest

import example_gallery
import generated_memo
import how_to_page
import example_database
import sqlglot_composer
from offline_policy import external_references
from conftest import FOLDER, PRODUCT, docs_folder, gallery_sections, page_text
from test_example_gallery import TagCounter

ROOT = Path(__file__).resolve().parent.parent
PAGE = docs_folder() / "how_to.html"
HOW_TOS = how_to_page.how_to_paths()
SLUGS = [how_to_page.slug_of(path) for path in HOW_TOS]
PUBLIC = set(sqlglot_composer.__all__)
# Names a how-to may use without defining them: what a notebook at work has (the query API or
# database cursor a query or execute calls, and the Project's warehouse.py, which holds them,
# named in prose as `warehouse.py`), the Example database's database, the Toolbox's folders,
# and the Project a notebook opens, which a how-to may name in prose, as `project.check()`.
OUTSIDE_NAMES = {"my_api", "cursor", "ops", FOLDER, "project", "warehouse", "query", "execute",
                 # what the page gives the steps, as main holds neither (Toolbox 8.7).
                 "conn", "example_project", "example_workbook",
                 # warehouse.py's own, which how-to 01's query written over a cursor calls.
                 "_check_connected", "_connection",
                 # The parameter a run of the reader's own may take its day in (how-to 31).
                 "RUN_DATE"}


def page() -> str:
    return PAGE.read_text(encoding="utf-8")


def page_sections() -> dict[str, str]:
    """Each how-to on the committed page, by its id: its HTML."""
    return dict(re.findall(r'<section class="entry" id="([^"]+)">(.*?)</section>', page(),
                           re.DOTALL))


def test_the_committed_page_is_what_the_tool_writes() -> None:
    # Locally only when an input changed since it last passed; on CI, always.
    memo = generated_memo.Memo("how_to_page")
    if memo.is_unchanged():
        return
    committed = page() if PAGE.exists() else ""
    assert how_to_page.how_to_page() == committed, (
        f"{PAGE.relative_to(ROOT).as_posix()} is out of date: run python tools/how_to_page.py"
    )
    memo.keep()


def test_there_is_a_how_to_and_how_to_1_starts_a_project() -> None:
    assert SLUGS[:1] == ["start_a_project"]
    assert HOW_TOS[0].stem.startswith("01_")


def test_the_how_tos_are_numbered_from_1_getting_started_first() -> None:
    how_tos = [how_to_page.read_how_to(path) for path in HOW_TOS]
    how_to_page.check_numbering(how_tos)
    assert how_tos[0].group == how_to_page.GROUPS[0].name == "Getting started"


# --- Each how-to's source --------------------------------------------------------------------


@pytest.mark.parametrize("path", HOW_TOS, ids=lambda path: path.stem)
def test_each_how_to_runs_as_a_doctest(
        path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Each file the how-to shows after an edit is written where it stands, out of sight.
    monkeypatch.chdir(tmp_path)
    failures, report = how_to_page.run_as_doctest(path)
    assert failures == 0, report


@pytest.mark.parametrize("path", HOW_TOS, ids=lambda path: path.stem)
def test_a_how_to_has_its_title_its_group_and_its_headings_in_order(path: Path) -> None:
    doc = how_to_page.docstring_of(path)
    lines = doc.splitlines()
    assert lines[0].strip() and lines[1] == "" and lines[3] == ""
    group = re.fullmatch(r"For: (.+)", lines[2]).group(1)
    assert group in how_to_page.GROUP_NAMED
    assert re.findall(r"^## (.+)$", doc, re.MULTILINE) == list(how_to_page.HEADINGS)


def section_of(path: Path, heading: str) -> str:
    return dict(how_to_page.sections(how_to_page.read_how_to(path)))[heading]


@pytest.mark.parametrize("path", HOW_TOS, ids=lambda path: path.stem)
def test_a_how_to_s_steps_are_numbered_each_with_its_goal_and_when_it_is_done(
        path: Path) -> None:
    """docs/agents/instruction-rules.md: a step says its goal, its action, and the check that
    says it is done and which step comes next. What the steps refer to may follow them, under
    headings not numbered."""
    parts = re.split(r"^### (.+)\n", section_of(path, "Steps"), flags=re.MULTILINE)
    headings = parts[1::2]
    numbered = [heading for heading in headings if re.match(r"\d+\. ", heading)]
    assert numbered and headings[:len(numbered)] == numbered, headings
    assert [int(heading.split(".")[0]) for heading in numbered] == list(
        range(1, len(numbered) + 1)), numbered
    for number, text in enumerate(parts[2::2][:len(numbered)], 1):
        then = (f"Then step {number + 1}." if number < len(numbered)
                else "Then check it worked, below.")
        assert re.search(r"^Goal: ", text, re.MULTILINE), f"step {number} says no Goal"
        assert "Done when " in text and then in " ".join(text.split()), (
            f"step {number} doesn't say when it is done, then {then!r}")


@pytest.mark.parametrize("path", HOW_TOS, ids=lambda path: path.stem)
def test_a_how_to_says_when_to_use_it_as_ifs_and_closes_with_what_to_see(path: Path) -> None:
    assert re.search(r"^- If ", section_of(path, "When you'd use it"), re.MULTILINE)
    assert re.search(r"^- ", section_of(path, "Check it worked"), re.MULTILINE)
    # What a step shows, such as a Lineage's Markdown, may hold more than ASCII.
    prose = [paragraph for piece in how_to_page.with_file_blocks(how_to_page.docstring_of(path))
             if isinstance(piece, str)
             for part in doctest.DocTestParser().parse(piece) if isinstance(part, str)
             for paragraph in example_gallery.paragraphs(part)
             if not example_gallery.is_code(paragraph)]
    assert all(paragraph.isascii() for paragraph in prose)


def file_blocks(path: Path) -> list[how_to_page.FileBlock]:
    """The files a how-to shows as they are after an edit, or as a Project action wrote them."""
    return [part for part in how_to_page.with_file_blocks(how_to_page.docstring_of(path))
            if isinstance(part, how_to_page.FileBlock)]


def code_and_prose(path: Path) -> tuple[list[str], list[str]]:
    """A how-to's code, its >>> steps and indented code, and its `backticked` spans of prose.

    A file it shows after an edit is neither: see
    test_each_python_file_a_how_to_shows_names_only_what_it_defines_or_imports."""
    code, spans = [], []
    for piece in how_to_page.with_file_blocks(how_to_page.docstring_of(path)):
        if isinstance(piece, how_to_page.FileBlock):
            continue
        for part in doctest.DocTestParser().parse(piece):
            if not isinstance(part, str):
                code.append(part.source)
                continue
            for paragraph in example_gallery.paragraphs(part):
                if example_gallery.is_code(paragraph):
                    code.append(paragraph)
                else:
                    spans += re.findall(r"`([^`]+)`", paragraph)
    return [textwrap.dedent(block) for block in code], spans


def names_of(tree: ast.AST) -> tuple[set[str], set[str]]:
    """The names a piece of code defines, and those it reads."""
    defined, read = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            (read if isinstance(node.ctx, ast.Load) else defined).add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
        elif isinstance(node, ast.ExceptHandler) and node.name:  # except ... as name:
            defined.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            defined |= {(alias.asname or alias.name).split(".")[0] for alias in node.names}
            if any(alias.name == "*" for alias in node.names):
                defined |= PUBLIC
    return defined, read


@pytest.mark.parametrize("path", HOW_TOS, ids=lambda path: path.stem)
def test_every_name_a_how_to_uses_exists(path: Path) -> None:
    code, spans = code_and_prose(path)
    trees = [ast.parse(block) for block in code]
    defined = set(dir(builtins)) | OUTSIDE_NAMES
    for tree in trees:
        defined |= names_of(tree)[0]
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == FOLDER:
                # These modules are imported by name: the star import leaves them out.
                imported = {alias.name for alias in node.names} - {"*"}
                modules = {"admin", "lineage", "onboarding"}
                assert imported <= PUBLIC | modules, ast.unparse(node)
            if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                    and node.value.id == "example_database"):
                assert hasattr(example_database, node.attr), ast.unparse(node)
    read = {name for tree in trees for name in names_of(tree)[1]}
    for span in spans:
        with contextlib.suppress(SyntaxError):
            read |= names_of(ast.parse(span))[1]
    assert read - defined == set(), (
        "These names are neither Toolbox names, nor made in the how-to, nor Python's own")


@pytest.mark.parametrize("path", HOW_TOS, ids=lambda path: path.stem)
def test_each_python_file_a_how_to_shows_names_only_what_it_defines_or_imports(
        path: Path) -> None:
    """A file of the Project, or a notebook's cells, runs on its own, so it imports what it
    uses."""
    for block in file_blocks(path):
        # A file as a Project action wrote it still holds its <...> placeholders.
        if Path(block.path).suffix not in (".py", ".ipynb") or block.written_by:
            continue
        defined, read = names_of(ast.parse(block.text))
        assert read - defined - set(dir(builtins)) - {"__file__"} == set(), block.path


def link_targets(path: Path) -> set[str]:
    return {target for _, target in how_to_page.LINK.findall(how_to_page.docstring_of(path))}


@pytest.mark.parametrize("path", HOW_TOS, ids=lambda path: path.stem)
def test_each_link_goes_to_a_how_to_or_a_gallery_entry_that_exists(path: Path) -> None:
    for target in link_targets(path):
        page_name, _, place = target.partition("#")
        if page_name == "":
            assert place in SLUGS, f"no how-to {place}"
        else:
            assert page_name == "examples.html", f"{target} is neither a how-to nor the gallery"
            assert not place or place in gallery_sections(docs_folder()), (
                f"no entry {place} on the Example gallery")


def test_every_link_on_the_page_lands() -> None:
    ids = set(re.findall(r'\bid="([^"]+)"', page()))
    for target in re.findall(r'href="([^"]*)"', page()):
        page_name, _, place = target.partition("#")
        if page_name == "":
            assert place in ids, target
        elif target == how_to_page.EXAMPLE_PROJECTS_PAGE:
            assert (docs_folder() / target).is_file(), target
        else:
            assert page_name == "examples.html", target
            assert not place or place in gallery_sections(docs_folder()), target


# --- The tables each how-to reads (Toolbox 8.7, ticket 13) -----------------------------------


def without_tables(html_text: str) -> str:
    """A how-to's HTML without the tables it reads, which hold result tables of their own."""
    return re.sub(r'<div class="tables">.*?\n</div>|<div class="tables">.*?</div>', "",
                  html_text, flags=re.DOTALL)


def tables_shown(section: str) -> list[str]:
    """The Example database's tables a how-to's entry shows, in order."""
    return re.findall(r'<details class="table" data-table="([^"]+)">', section)


def test_each_how_to_shows_its_tables_under_its_title() -> None:
    """Under the title, before Goal: each table it reads, or a line saying it reads none."""
    for slug, section in page_sections().items():
        top = section.split("<h4>Goal</h4>", 1)[0]
        assert '<div class="tables">' in top, slug
        assert tables_shown(top) == tables_shown(section), slug


def test_each_how_to_that_runs_on_the_example_database_shows_a_table() -> None:
    for slug, section in page_sections().items():
        if "Result on the Example database" in section:
            assert tables_shown(section), slug


def test_each_table_shown_has_its_columns_types_and_first_rows() -> None:
    for slug, section in page_sections().items():
        for table in tables_shown(section):
            shown = re.search(rf'<details class="table" data-table="{re.escape(table)}">'
                              r"(.*?)</details>", section, re.DOTALL).group(1)
            described = example_database.query(f"DESCRIBE {table}")
            columns = list(described["col_name"])
            columns = columns[:columns.index("")] if "" in columns else columns
            for column in columns:
                kind = described[described["col_name"] == column]["data_type"].iloc[0]
                assert f"<tr><td>{column}</td><td>{kind}</td>" in shown, (slug, table, column)
            first = example_database.query(f"SELECT * FROM {table} LIMIT 1")
            first_row = "".join(f"<td>{example_gallery.cell_html(value)}</td>"
                                for value in first.iloc[0])
            assert first_row in shown, (slug, table)
            assert re.search(r"Its first \d+ rows of \d+", shown), (slug, table)


def test_the_tables_shown_are_those_the_steps_hive_reads(tmp_path: Path) -> None:
    steps = (">>> from sqlglot_composer import *\n"
             ">>> jobs = conn.jobs  # conn is the Example database here\n"
             ">>> run_query(statement(SELECT(jobs.job_id), FROM(jobs)), conn.query)\n"
             "   job_id\n0       1\n1       2\n2       3\n3       4\n"
             ">>> runs = conn.job_runs\n"
             ">>> built = statement(SELECT(runs.run_id), FROM(runs),\n"
             '...                   WHERE(equals(runs.dt, "2026-09-23")))\n')
    shown = how_to_page.how_to_html(how_to_page.read_how_to(a_how_to(tmp_path, steps)))
    # ops.jobs, sent to query; ops.job_runs, only built: both are read.
    assert tables_shown(shown) == ["ops.jobs", "ops.job_runs"]


def test_a_how_to_that_reads_no_table_says_so(tmp_path: Path) -> None:
    shown = how_to_page.how_to_html(how_to_page.read_how_to(a_how_to(tmp_path, ">>> 1 + 1\n2")))
    assert "It reads none of the Example database's tables." in page_text(shown)


def test_no_how_to_tells_you_to_import_the_example_database() -> None:
    """Main doesn't hold it (Toolbox 8.7, ticket 12): the page gives the steps `conn`."""
    for path in HOW_TOS:
        assert "import example_database" not in how_to_page.docstring_of(path), path.name
    assert "import example_database" not in page()


# --- The page --------------------------------------------------------------------------------


def test_each_group_has_its_heading_and_contents_and_each_how_to_its_badge() -> None:
    text = page()
    how_tos = [how_to_page.read_how_to(path) for path in HOW_TOS]
    for group in how_to_page.GROUPS:
        assert f'<h2 id="{group.id}">{group.name}</h2>' in text
        contents = re.search(rf'<a href="#{group.id}">{group.name}</a>.*?</div>', text,
                             re.DOTALL)
        listed = re.findall(r'data-for="([^"]+)"', contents.group(0))
        in_group = [how_to for how_to in how_tos if how_to.group == group.name]
        assert listed == [how_to.slug for how_to in in_group]
        if not in_group:
            assert f'<p class="note">No {group.name.lower()} how-tos yet.</p>' in text
        for how_to in in_group:
            # A title is plain text on the page, so a ' in it, as in "a table's", is escaped.
            title = html.escape(how_to.title)
            assert (f'<h3>{how_to.number}. {title} <span class="badge {group.id}">'
                    f"{group.name}</span></h3>") in page_sections()[how_to.slug]
    # Getting started comes first.
    assert text.index('id="getting-started"') < text.index('id="intermediate"')


def test_every_how_to_is_on_the_page_in_number_order() -> None:
    assert list(page_sections()) == SLUGS


def test_the_top_of_the_page_shows_the_chain_of_types() -> None:
    header = page().split("</header>")[0]
    chain = re.search(r'<table class="chain">(.*?)</table>', header, re.DOTALL)
    gives = re.findall(r"<tr><td>.*?</td><td><code>(\w+)</code></td>", chain.group(1))
    assert gives == ["Table", "Column", "Condition", "Clause", "Statement", "str", "DataFrame"]
    for call in ("ops.jobs", "ops.jobs.job_id", "equals(...)", "SELECT(...)", "statement(...)",
                 "to_hive(...)", "run_query(..., query)"):
        assert f"<code>{html.escape(call)}</code>" in chain.group(1), call
    # Each type but the Hive's str and pandas' DataFrame is one of the Toolbox's public names.
    assert set(gives) - {"str", "DataFrame"} <= PUBLIC


def test_the_readme_gives_each_group_the_words_the_page_does() -> None:
    readme = " ".join((ROOT / "docs" / "clean-branch-readme.md").read_text(
        encoding="utf-8").split())
    for group in how_to_page.GROUPS:
        assert " ".join(group.for_what.split()) in readme, group.name


def test_the_example_gallery_beside_the_page_points_to_it() -> None:
    gallery = (docs_folder() / "examples.html").read_text(encoding="utf-8")
    header = gallery.split("</header>")[0]
    assert f'<a href="{PAGE.name}">how-tos</a>' in header


def test_the_page_needs_no_other_file() -> None:
    assert external_references(page()) == []


def test_without_its_script_the_page_is_plain_html() -> None:
    assert '<p id="filter" hidden>' in page()
    assert page().count(" hidden") == 1
    assert "<button" not in page()


def test_every_tag_on_the_page_is_closed() -> None:
    parser = TagCounter()
    parser.feed(page())
    assert parser.problems == [] and parser.open == []


def test_no_box_on_the_page_is_empty() -> None:
    assert not re.search(r"<pre[^>]*></pre>", page())


def test_the_page_names_no_folder_a_toolbox_user_does_not_have() -> None:
    assert "worked_examples" not in page()


def test_a_refusal_on_the_page_is_the_toolbox_s_own_message() -> None:
    """Common mistakes show the message the step really stops with, not text pasted in."""
    toolbox = sqlglot_composer
    job_runs = example_database.job_runs
    with pytest.raises(toolbox.LoadRefused) as refused:
        toolbox.statement(toolbox.SELECT(job_runs.run_id), toolbox.FROM(job_runs),
                          toolbox.WHERE(toolbox.equals(job_runs.status, "FAILED")))
    shown = re.findall(r'<pre class="refusal">.*?</pre>',
                       page_sections()["build_and_run_a_first_statement"], re.DOTALL)
    assert example_gallery.code_html(example_gallery.message_text(refused.value),
                                     "refusal") in shown


def test_the_query_mistake_shows_the_numbered_columns_it_gives() -> None:
    section = page_sections()["start_a_project"]
    assert "<tr><th>0</th><th>1</th><th>2</th></tr>" in section


def test_a_step_that_prints_hive_shows_it_as_hive_ready_to_paste() -> None:
    section = page_sections()["build_and_run_a_first_statement"]
    assert ('<p class="label">Hive, ready to paste</p><pre class="hive">SELECT' in section)
    assert "&#x27;2026-09-24&#x27;;</pre>" in section


def test_a_result_shows_as_a_table() -> None:
    cells = re.findall(r"<td>(.*?)</td>",
                       without_tables(page_sections()["build_and_run_a_first_statement"]))
    assert cells[:6] == ["97", "3", "2026-09-23", "102", "2", "2026-09-24"]


# --- The page's script -----------------------------------------------------------------------


def the_script() -> str:
    scripts = re.findall(r"<script>\n(.*?)</script>", page(), re.DOTALL)
    assert len(scripts) == 1
    return scripts[0]


def test_the_page_has_one_short_script() -> None:
    assert len(the_script().strip().splitlines()) <= 35


def test_the_script_is_the_example_gallery_s_filter_then_the_page_s_own_lines() -> None:
    gallery = (docs_folder() / "examples.html").read_text(encoding="utf-8")
    assert re.findall(r"<script>\n(.*?)</script>", gallery, re.DOTALL) == [
        example_gallery.FILTER_SCRIPT]
    assert the_script() == example_gallery.FILTER_SCRIPT + how_to_page.HOW_TO_SCRIPT


def test_every_element_the_script_reaches_is_on_the_page() -> None:
    """What the browser test below holds, as far as the page's text can hold it everywhere."""
    text = page()
    assert re.search(r'<p id="filter" hidden><label>[^<]*\n<input type="search"[^>]*></label>\n'
                     r'<span id="count"></span></p>', text)
    # Each how-to's line in the contents names it, which the script finds by its id.
    ids = re.findall(r'<section class="entry" id="([^"]+)">', text)
    assert re.findall(r'<li data-for="([^"]+)">', text) == ids
    assert len(set(re.findall(r'\bid="([^"]+)"', text))) == len(re.findall(r'\bid="', text))
    for selector in ('getElementById("filter")', 'querySelector("input")',
                     'querySelectorAll(".entry")', 'getElementById("count")',
                     'querySelectorAll("[data-for]")', "getElementById(item.dataset.for)",
                     'querySelectorAll("pre.python, pre.hive")'):
        assert selector in the_script()


# A stand-in for the browser: the page's elements the script reaches, its clipboard and its
# selection. It runs the script, then checks what it did, and prints "ok".
BROWSER = ("""
const script = __SCRIPT__;
function element(tag, more = {}) {
  return Object.assign({tag, hidden: false, textContent: "", className: "", children: [],
    append(...items) { this.children.push(...items); },
    replaceWith(other) { this.replacedBy = other; }}, more);
}
const input = element("input", {value: "", listeners: [],
  addEventListener(kind, listener) { if (kind === "input") this.listeners.push(listener); }});
function type(text) {
  input.value = text;
  input.oninput();
  for (const listener of input.listeners) listener();
}
const count = element("span");
const filter = element("p", {hidden: true, querySelector: () => input});
const entries = [element("section", {id: "start", textContent: "Start a notebook: send"}),
                 element("section", {id: "join", textContent: "Join tables safely"})];
const items = [element("li", {dataset: {for: "start"}}), """
"""element("li", {dataset: {for: "join"}})];
const blocks = [element("pre", {className: "python", textContent: "x = 1"}),
                element("pre", {className: "hive", textContent: "SELECT 1;"})];
const copied = [];
let selected = null;
globalThis.document = {
  getElementById: id => ({filter, count})[id] || entries.find(entry => entry.id === id),
  querySelectorAll: selector => ({".entry": entries, "[data-for]": items,
                                  "pre.python, pre.hive": blocks})[selector],
  createElement: tag => element(tag),
};
// Node has a navigator of its own, which a plain assignment can't replace.
const browserHas = (name, value) =>
  Object.defineProperty(globalThis, name, {value, configurable: true, writable: true});
browserHas("navigator", {clipboard: {writeText: async text => { copied.push(text); }}});
browserHas("window", {getSelection: () => ({selectAllChildren: node => { selected = node; }})});
function check(ok, what) { if (!ok) throw new Error(what); }
(async () => {
  new Function(script)();
  check(filter.hidden === false, "the search box shows");
  type("  notebook SEND ");
  check(!entries[0].hidden && entries[1].hidden, "only the how-to with every word shows");
  check(!items[0].hidden && items[1].hidden, "its contents line hides with it");
  check(count.textContent === "1 of 2 shown", "the count: " + count.textContent);
  type("");
  check(!entries[1].hidden && !items[1].hidden && count.textContent === "2 of 2 shown",
        "an empty box shows every how-to");
  for (const block of blocks) {
    const holder = block.replacedBy, button = holder && holder.children[1];
    check(holder && holder.className === "code" && holder.children[0] === block, "wrapped");
    check(button.tag === "button" && button.type === "button" && button.className === "copy"
          && button.textContent === "Copy", "a Copy button on each block");
  }
  await blocks[0].replacedBy.children[1].onclick();
  check(copied.join() === "x = 1", "Copy copies the block's own text: " + copied);
  check(blocks[0].replacedBy.children[1].textContent === "Copied", "it says it copied");
  browserHas("navigator", {});
  await blocks[1].replacedBy.children[1].onclick();
  check(selected === blocks[1], "without a clipboard, it selects the block");
  check(blocks[1].replacedBy.children[1].textContent === "Press Ctrl+C", "and says so");
  console.log("ok");
})().catch(error => { console.error(error.message); process.exit(1); });
""")


def test_the_script_filters_the_how_tos_and_puts_a_copy_button_on_each_block(
        tmp_path: Path) -> None:
    node = shutil.which("node")
    if node is None:
        # GitHub's ubuntu-latest runners come with node, so CI always runs this test.
        if os.environ.get("CI"):
            pytest.fail("node isn't installed on this CI runner, so the page's script can't be "
                        "run: add actions/setup-node to .github/workflows/dev.yml")
        pytest.skip("node isn't installed, so the page's script can't be run here")
    harness = tmp_path / "browser.js"
    harness.write_text(BROWSER.replace("__SCRIPT__", json.dumps(the_script())),
                       encoding="utf-8")
    ran = subprocess.run([node, str(harness)], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout.strip() == "ok", ran.stderr


def test_the_script_gives_every_block_of_python_and_hive_a_copy_button_and_nothing_else(
) -> None:
    assert 'querySelectorAll("pre.python, pre.hive")' in the_script()
    kinds = set(re.findall(r'<pre class="([a-z]+)">', page()))
    assert {"python", "hive"} <= kinds
    assert kinds <= {"python", "hive", "output", "refusal", "file", "chart"}


# --- What the tool shows, and refuses --------------------------------------------------------


def a_how_to(tmp_path: Path, steps: str, name: str = "01_try_it.py",
             group: str = "Getting started", headings: Sequence[str] = how_to_page.HEADINGS,
             stand_ins: str = "") -> Path:
    """A how-to's file with `steps` under Steps, a line of prose under each other heading, and
    `stand_ins` after its docstring."""
    body = "".join(f"## {heading}\n\n" + (steps if heading == "Steps" else "Some words.")
                   + "\n\n" for heading in headings)
    path = tmp_path / name
    path.write_text(f'"""Try it\n\nFor: {group}\n\n{body}"""\n{stand_ins}', encoding="utf-8")
    return path


def test_a_warning_a_step_gives_is_shown_with_its_message(tmp_path: Path) -> None:
    """Common mistakes show the repeated-rows Warning as the step really gives it."""
    path = a_how_to(tmp_path, """>>> from sqlglot_composer import *
>>> import example_database
>>> job_runs = example_database.job_runs
>>> run_alerts = example_database.run_alerts
>>> alerts = statement(
...     SELECT(job_runs.run_id, run_alerts.alert_id),
...     FROM(job_runs),
...     JOIN(run_alerts, ON=equals(run_alerts.run_id, job_runs.run_id)),
...     WHERE(equals(job_runs.dt, "2026-09-24"), equals(run_alerts.dt, "2026-09-24")),
... )""")
    shown = how_to_page.how_to_html(how_to_page.read_how_to(path))
    assert '<p class="label">It builds, with a Warning</p>' in shown
    assert ("JOIN(run_alerts) matches on run_id, but a run_alerts row is told apart only by "
            "its Key (alert_id).") in page_text(shown)


def test_a_file_a_step_writes_is_shown_in_full_or_by_name(tmp_path: Path) -> None:
    path = a_how_to(tmp_path, """>>> from sqlglot_composer import *
>>> import example_database
>>> from pathlib import Path
>>> size = Path("ops_run_alerts.py").write_text("from sqlglot_composer import Table" + chr(10))
>>> job_runs = example_database.job_runs
>>> failed = statement(
...     SELECT(job_runs.run_id),
...     FROM(job_runs),
...     WHERE(equals(job_runs.dt, "2026-09-24"), equals(job_runs.status, "FAILED")),
... )
>>> html_file, markdown_file = export_lineage(failed)""")
    shown = how_to_page.how_to_html(how_to_page.read_how_to(path))
    assert ('<p class="label">It writes ops_run_alerts.py</p>\n<pre class="python">'
            'from sqlglot_composer import Table</pre>') in shown
    stem = "lineage/20260925-090000_1a2b3c4_lineage_notebook_failed"
    markdown = re.search(rf'<p class="label">It writes {stem}.md</p>\n<pre class="file">(.*?)'
                         "</pre>", shown, re.DOTALL)
    assert (f"Made by export_lineage on 2026-09-25 09:00, from your scripts at commit 1a2b3c4, "
            f"with {PRODUCT} {sqlglot_composer.TOOLBOX_VERSION}.") in page_text(
                markdown.group(1))
    assert (f'<p class="note">It writes <code>{stem}.html</code> too, a page to open in your '
            "browser.</p>") in shown
    assert str(tmp_path) not in shown


def test_a_long_file_a_step_writes_is_folded_and_a_file_shown_before_is_not_shown_again(
        tmp_path: Path) -> None:
    lines = how_to_page.FOLD_AFTER + 1
    path = a_how_to(tmp_path, f""">>> from pathlib import Path
>>> long_text = "".join(f"line {{number}}" + chr(10) for number in range({lines}))
>>> size = Path("short.md").write_text("A short file." + chr(10))
>>> size = Path("long.md").write_text(long_text)
>>> size = Path("again.md").write_text(long_text)""")
    shown = how_to_page.how_to_html(how_to_page.read_how_to(path))
    assert ('<p class="label">It writes short.md</p>\n<pre class="file">A short file.</pre>'
            in shown)
    assert (f'<p class="label">It writes long.md</p>\n<details><summary>Show its '
            f'{lines} lines</summary>\n<pre class="file">line 0\n') in shown
    assert shown.count("line 0\n") == 1
    assert ('<p class="note">It writes <code>again.md</code> too, line for line the same as '
            "<code>long.md</code> above.</p>") in shown


def test_a_step_that_writes_many_files_names_them_in_one_list(tmp_path: Path) -> None:
    path = a_how_to(tmp_path, """>>> from sqlglot_composer import Project
>>> Project.start()
Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
scheduled_runs/ and warehouse.py.
Open admin/onboarding.ipynb to add a source table. In the add_table cell,
fill in connect(...) and the table name, then run that cell.
To draw a query from CSV files or pasted rows, run its SQLBuilder() cell.
To preview rows, fill in connect(...) in admin/workbench.ipynb.""")
    shown = how_to_page.how_to_html(how_to_page.read_how_to(path))
    files = re.search(r'<p class="label">It writes (\d+) files</p>\n<pre class="file">(.*?)'
                      "</pre>", shown, re.DOTALL)
    assert int(files.group(1)) > how_to_page.LIST_AFTER
    assert page_text(files.group(2)).split()[-1] == "warehouse.py"
    assert "admin/templates/saved_table.py" in page_text(files.group(2))
    assert "It writes warehouse.py" not in shown


def test_a_warning_a_clause_gives_is_shown_with_its_message(tmp_path: Path) -> None:
    path = a_how_to(tmp_path, """>>> from sqlglot_composer import *
>>> import example_database
>>> job_runs = example_database.job_runs
>>> run_alerts = example_database.run_alerts
>>> joined = JOIN(run_alerts, ON=equals(run_alerts.run_id, job_runs.run_id))""")
    shown = how_to_page.how_to_html(how_to_page.read_how_to(path))
    warned = re.search(r'<p class="label">It builds, with a Warning</p>\n?'
                       r'<pre class="refusal">(.*?)</pre>', shown, re.DOTALL)
    assert page_text(warned.group(1)).startswith(
        "RepeatedRowsWarning: What happened: JOIN(run_alerts) matches on run_id")


# A Statement the Example database can't run: its executor has no TRUNC, which month_start
# writes.
MONTHS = """>>> from sqlglot_composer import *
>>> import example_database
>>> job_runs = example_database.job_runs
>>> months = statement(
...     SELECT_DISTINCT(job_runs.dt, AS(month_start(job_runs.dt), "month")),
...     FROM(job_runs),
...     WHERE(between(job_runs.dt, "2026-09-23", "2026-09-24")),
... )
>>> run_query(months, example_database.query)"""
MONTHS_IN_PANDAS = '''
import pandas as pd


def months_in_pandas():
    return pd.DataFrame({"dt": ["2026-09-23", "2026-09-24"], "month": ["stand", "in"]})
'''


def test_a_pandas_stand_in_gives_what_the_example_database_cannot(tmp_path: Path) -> None:
    path = a_how_to(tmp_path, MONTHS, stand_ins=MONTHS_IN_PANDAS)
    shown = how_to_page.how_to_html(how_to_page.read_how_to(path))
    cells = re.findall(r"<td>(.*?)</td>", without_tables(shown))
    assert f'<p class="label">Result, {example_gallery.PANDAS_LABEL}</p>' in shown
    assert cells == ["2026-09-23", "stand", "2026-09-24", "in"]
    assert "stops" not in shown


def test_without_its_stand_in_the_statement_shows_why_it_cannot_run(tmp_path: Path) -> None:
    shown = how_to_page.how_to_html(how_to_page.read_how_to(a_how_to(tmp_path, MONTHS)))
    assert "The Example database can&#x27;t run this Hive" in shown


def test_a_stand_in_for_no_statement_is_refused(tmp_path: Path) -> None:
    path = a_how_to(tmp_path, ">>> months = 1", stand_ins=MONTHS_IN_PANDAS)
    with pytest.raises(how_to_page.HowToRefused, match="makes a Statement months"):
        how_to_page.how_to_html(how_to_page.read_how_to(path))



def test_a_stand_in_the_example_database_doesnt_need_is_refused(tmp_path: Path) -> None:
    """A stand-in left after the Example database learns to run its Statement would leave the
    how-to saying, wrongly, that it can't."""
    runs = MONTHS.replace("AS(month_start(job_runs.dt), \"month\")", "job_runs.status")
    path = a_how_to(tmp_path, runs, stand_ins=MONTHS_IN_PANDAS)
    with pytest.raises(how_to_page.HowToRefused, match="the Example database runs months"):
        how_to_page.how_to_html(how_to_page.read_how_to(path))

def test_a_how_to_without_the_fixed_headings_in_order_is_refused(tmp_path: Path) -> None:
    headings = list(how_to_page.HEADINGS)
    headings[0], headings[1] = headings[1], headings[0]
    path = a_how_to(tmp_path, "Words.", headings=headings)
    with pytest.raises(how_to_page.HowToRefused, match="must have the headings ## Goal"):
        how_to_page.sections(how_to_page.read_how_to(path))


def test_a_how_to_s_for_line_must_name_a_group(tmp_path: Path) -> None:
    with pytest.raises(how_to_page.HowToRefused, match="says `For: Advanced`"):
        how_to_page.read_how_to(a_how_to(tmp_path, "Words.", group="Advanced"))


def numbered(*groups: str) -> list[how_to_page.HowTo]:
    """How-tos 1, 2, 3 and on, in `groups`, one each."""
    return [how_to_page.HowTo(number, f"try_{number}", "Try it", group, "")
            for number, group in enumerate(groups, start=1)]


def test_how_tos_numbered_1_to_n_getting_started_first_are_taken() -> None:
    how_to_page.check_numbering(numbered("Getting started", "Getting started", "Intermediate"))
    how_to_page.check_numbering(numbered("Intermediate"))


@pytest.mark.parametrize(("how_tos", "says"), [
    (numbered("Getting started", "Getting started")[1:], "numbered 2: number them 1, 2, 3"),
    (numbered("Getting started", "Getting started")[::-1], "numbered 2, 1"),
    (numbered("Getting started") * 2, "numbered 1, 1"),
    (numbered("Getting started", "Intermediate", "Getting started"),
     "03_try_3.py is Getting started, after 02_try_2.py, which is Intermediate: number every "
     "Getting started how-to before every Intermediate how-to."),
])
def test_how_tos_out_of_their_order_are_refused(how_tos: list[how_to_page.HowTo],
                                                says: str) -> None:
    with pytest.raises(how_to_page.HowToRefused, match=re.escape(says)):
        how_to_page.check_numbering(how_tos)


# A how-to that edits files: a Table reference, a notebook and a note, each shown as it is
# after the edit, and steps that read each.
EDITS = r""">>> from pathlib import Path
>>> Path("references").exists()
False

The file `references/ops__little.py`, after you write it:

    \"\"\"ops.little - a made-up Table reference.\"\"\"
    from sqlglot_composer import Table

    little = Table("ops.little", columns={"n": "bigint"})

>>> text = Path("references/ops__little.py").read_text(encoding="utf-8")
>>> text.splitlines()[0].startswith(chr(34) * 3 + "ops.little - a made-up")
True
>>> exec(text, {})

The file `tables/ops__little/ops__little.ipynb`, after you fill it in:

    # %% [markdown]
    # # ops.little

    # %%
    # logic
    WRITES = "ops.little"

>>> from sqlglot_composer import notebooks
>>> cells = notebooks.read_cells(Path("tables/ops__little/ops__little.ipynb"))
>>> [kind for kind, _ in cells]
['markdown', 'code']
>>> print(cells[1][1])
# logic
WRITES = "ops.little"

    The file `notes.md`, after you add a line:

        A note.

        >>> not a step

>>> Path("notes.md").read_text().splitlines()
['A note.', '', '>>> not a step']"""


def test_a_file_shown_after_an_edit_is_written_where_it_stands(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = a_how_to(tmp_path, EDITS)
    parts = how_to_page.with_file_blocks(how_to_page.docstring_of(path))
    blocks = [part for part in parts if isinstance(part, how_to_page.FileBlock)]
    assert [(block.path, block.what) for block in blocks] == [
        ("references/ops__little.py", "write it"),
        ("tables/ops__little/ops__little.ipynb", "fill it in"), ("notes.md", "add a line")]
    assert blocks[0].text.startswith('"""ops.little - a made-up Table reference."""\nfrom ')
    assert blocks[0].text.endswith('columns={"n": "bigint"})\n')
    # The steps around the files are still steps, and none comes from inside a file.
    steps = [example.source for piece in parts if isinstance(piece, str)
             for example in doctest.DocTestParser().get_examples(piece)]
    assert "not a step\n" not in steps and "exec(text, {})\n" in steps
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    failures, report = how_to_page.run_as_doctest(path)
    assert failures == 0, report


def test_the_page_shows_a_file_after_an_edit_in_a_box_headed_by_its_path(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = a_how_to(tmp_path, EDITS)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    shown = how_to_page.how_to_html(how_to_page.read_how_to(path))
    box = re.search(r'<p class="label">The file <code>references/ops__little.py</code>, after '
                    r'you write it</p>\n<pre class="python">(.*?)</pre>', shown, re.DOTALL)
    assert page_text(box.group(1)).startswith('"""ops.little - a made-up Table reference."""')
    assert ('<p class="label">The file <code>tables/ops__little/ops__little.ipynb</code>, '
            'after you fill it in</p>\n<pre class="python"># %% [markdown]') in shown
    assert ('<p class="label">The file <code>notes.md</code>, after you add a line</p>\n'
            '<pre class="file">A note.') in shown
    # The steps read what the files hold, and none is shown as written by a step.
    assert "It writes" not in shown and '<p class="label">Python shows</p>' in shown
    assert "The file `" not in page_text(shown)


WRITTEN = """>>> from sqlglot_composer import Project
>>> Project.start()
Started a Project in the folder you're working in: admin/, tables/, building_blocks/,
scheduled_runs/ and warehouse.py.
Open admin/onboarding.ipynb to add a source table. In the add_table cell,
fill in connect(...) and the table name, then run that cell.
To draw a query from CSV files or pasted rows, run its SQLBuilder() cell.
To preview rows, fill in connect(...) in admin/workbench.ipynb.
>>> from pathlib import Path
>>> notebook = Path("scheduled_runs/little/little.ipynb")
>>> notebook.parent.mkdir(parents=True)
>>> from sqlglot_composer import notebooks
>>> notebooks.write_notebook(notebook, [("markdown", "# little"),
...                                     ("code", "DAYS = <DAYS>")])

The file `scheduled_runs/little/little.ipynb`, as project.new_scheduled_run wrote it:

    # %% [markdown]
    # # little

    # %%
    DAYS = <DAYS>
"""


def test_a_file_shown_as_a_project_action_wrote_it_is_checked_not_written(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = a_how_to(tmp_path, WRITTEN)
    [block] = file_blocks(path)
    assert (block.path, block.what, block.written_by) == (
        "scheduled_runs/little/little.ipynb", "", "project.new_scheduled_run")
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    failures, report = how_to_page.run_as_doctest(path)
    assert failures == 0, report
    again = tmp_path / "again"
    again.mkdir()
    monkeypatch.chdir(again)
    shown = how_to_page.how_to_html(how_to_page.read_how_to(path))
    assert ('<p class="label">The file <code>scheduled_runs/little/little.ipynb</code>, '
            'as <code>project.new_scheduled_run</code> wrote it</p>\n'
            '<pre class="python">') in shown


def test_a_file_shown_as_a_project_action_wrote_it_but_not_so_is_refused(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = a_how_to(tmp_path, WRITTEN.replace("    DAYS = <DAYS>", "    READS = 1"))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(how_to_page.HowToRefused, match="isn't what the folder holds there"):
        how_to_page.run_as_doctest(path)


@pytest.mark.parametrize(("steps", "says"), [
    ("The file `a.py`, after you write it:\n    x = 1", "must be followed by a blank line"),
    ("The file `a.py`, after you write it:\n\nx = 1", "must be followed by a blank line"),
    ("The file `../a.py`, after you write it:\n\n    x = 1", "a path inside the Project"),
    ("The file `a.ipynb`, after you write it:\n\n    x = 1", "starting at a `# %%` line"),
])
def test_a_file_shown_after_an_edit_but_not_laid_out_so_is_refused(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, steps: str, says: str) -> None:
    path = a_how_to(tmp_path, steps)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(how_to_page.HowToRefused, match=re.escape(says)):
        how_to_page.run_as_doctest(path)


def test_a_numbered_list_is_shown_numbered_from_its_first_item() -> None:
    shown = how_to_page.numbered_prose_html("Its steps:\n\n3. Write `x`.\n4. Run it,\n"
                                            "  then look.\n\n    x = 1\n\n5. **Check** it.")
    assert shown == ('<p>Its steps:</p>\n<ol start="3"><li>Write <code>x</code>.</li>'
                     '<li>Run it, then look.</li></ol>\n<pre class="python">x = 1</pre>\n'
                     '<ol start="5"><li><strong>Check</strong> it.</li></ol>')


def test_a_step_that_shows_the_folder_it_ran_in_is_refused(tmp_path: Path) -> None:
    path = a_how_to(tmp_path, ">>> import os\n>>> os.getcwd()")
    with pytest.raises(how_to_page.HowToRefused, match="differs from one computer to another"):
        how_to_page.how_to_html(how_to_page.read_how_to(path))


@pytest.mark.parametrize("target", ["https://example.com", "#no_such_how_to",
                                    "examples.html#no_such_entry", "README.md"])
def test_a_link_that_lands_nowhere_is_refused(target: str) -> None:
    with pytest.raises(how_to_page.HowToRefused, match="neither a how-to nor an entry"):
        how_to_page.check_links(f'<p id="here"><a href="{target}">there</a></p>')
