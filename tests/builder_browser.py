"""Run the generated page's script, offline: under node for the suite, or in a real browser.

`run_page` runs the whole script under node, as tests/test_builder_page.py's tests do: BROWSER
stands in for the browser's page, its clicks and its XML reader, and `Shown` holds what the
user would see and the workbook they would save.

The same page can be checked by hand in a real browser, with the shipped Copilot examples.
From the repo root run .venv/Scripts/python -B -m tests.builder_browser. Open the printed
page in a browser. Save the resulting DOM as result.html (or use Chrome's --dump-dom with
--virtual-time-budget=5000). Run the command again with that file's path as its argument
to compare each saved workbook's Hive with the original's. No browser driver is needed.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, overload

import pytest

from sqlglot_composer.builder_page import builder_page
from sqlglot_composer.html_page import script_json
from sqlglot_composer.workbooks.hive import hive_texts, workbook_hive
from sqlglot_composer.workbooks.reader import read_workbook

EXAMPLES = Path("copilot/examples")
# A change a user can make to one formula in each. The corresponding Hive changes in 02's
# Total Row too, and stays exactly the same in 03's second final.
EDITS = {
    "01_formulas.xlsx": ("hours", "60", "120"),
    "02_summary_and_total_row.xlsx": ("failed", "FAILED", "SUCCESS"),
    "03_power_query.xlsx": ("hours", "60", "120"),
}

SCRIPT = """
async function checkBuilder() {
  const saved = {};
  const failures = [];
  async function save(name) {
    const pieces = workbookPieces(document.getElementById('final-name').value);
    const bytes = await zipped(workbookFiles(pieces)).arrayBuffer();
    saved[name] = [...new Uint8Array(bytes)];
    showWorkbook(await readWorkbook(bytes));
    redraw();
  }
  async function check(name, run) {
    try {
      await run();
    } catch (error) {
      failures.push(name + ' ' + error.message);
    }
  }
  function expectRefusal(word) {
    try {
      workbookPieces(document.getElementById('final-name').value);
    } catch (error) {
      if (error.message.includes(word)) {
        return;
      }
      throw error;
    }
    throw new Error('Expected the page to refuse an edit affecting ' + word);
  }
  const samples = state.sources;
  await check('Filter after reopening', async () => {
    state.shapes = [
      {kind: 'filter', answers: {column: 'status', comparison: '=', value: 'SUCCESS'}},
      {kind: 'new_column', answers: {name: 'hours', formula: '[@duration_mins]/60'}},
    ];
    await save('first');
    addShape('filter');
    state.shapes.at(-1).answers = {column: 'hours', comparison: '>', value: '0'};
    await save('filtered');
  });
  await check('Bare Table in a lookup', async () => {
    state.sources = samples;
    state.start = samples[0].name;
    state.shapes = [{kind: 'new_column', answers: {name: 'team',
      formula: 'VLOOKUP([@job_id],jobs,3,FALSE)'}}];
    await save('lookup');
  });
  await check('Edit one cell of an imported Table', async () => {
    const pieces = workbookPieces(document.getElementById('final-name').value);
    const first = pieces.tables[0].rows[0];
    first.run_id = '001';
    first.status = 'true';
    const bytes = await zipped(workbookFiles(pieces)).arrayBuffer();
    showWorkbook(await readWorkbook(bytes));
    const csv = document.querySelector('#sources textarea');
    csv.value = csv.value.replace(',12,', ',24,');
    csv.dispatchEvent(new Event('input'));
    await save('edited-source');
    const row = pastedTable('job_runs').rows[0];
    if (row.run_id !== '001' || row.status !== 'true' || row.duration_mins !== 24) {
      throw new Error('Changing minutes also changed a text ID or status.');
    }
  });
  for (const [name, input] of Object.entries(__EXAMPLES__)) {
    await check(name, async () => {
      showWorkbook(await readWorkbook(Uint8Array.from(input.bytes).buffer));
      redraw();
      await save(name);
      const [column, from, to] = input.edit;
      const number = state.shapes.findIndex(shape => shape.answers.name === column);
      showChosen(document.getElementById('box-' + number));
      const field = document.querySelector('#panel-box input[list=functions]');
      field.value = field.value.replace(from, to);
      field.dispatchEvent(new Event('input'));
      await save('edited-' + name);
      if (name.startsWith('01')) {
        const index = state.sources.findIndex(each => each.name === state.start);
        const csv = document.querySelectorAll('#sources textarea')[index];
        csv.value = csv.value.replace('103,', '999,');
        csv.dispatchEvent(new Event('input'));
        expectRefusal('typed over');
      }
      if (name.startsWith('02')) {
        state.shapes.splice(number, 1);
        expectRefusal('Total Row');
      }
      if (name.startsWith('03')) {
        const group = state.shapes.findIndex(shape => shape.kind === 'group');
        showChosen(document.getElementById('box-' + group));
        const choices = document.querySelectorAll('#panel-box select option');
        if ([...choices].some(option => option.value === 'hours')) {
          throw new Error('The query sees a formula added after it loaded.');
        }
      }
    });
  }
  const report = element('pre', {id: 'checked'}, failures.join('\\n') || 'Ready to check Hive');
  const data = element('pre', {id: 'saved', hidden: ''}, JSON.stringify(saved));
  document.body.prepend(report, data);
}
checkBuilder();
"""

# A stand-in for the browser, with only what the page's script reaches: elements that hold
# text, children and listeners, and a reader of the XML in an .xlsx file. WORK says what the
# user opens, pastes, draws and changes; then the Save button's click saves it. STAND_IN is
# the browser alone, for a script of its own, as tests/test_one_copy.py's.
STAND_IN = r"""
const fs = require('fs');
const [workPath, shownPath] = process.argv.slice(2);
const {script, data, work} = JSON.parse(fs.readFileSync(workPath, 'utf-8'));

class StandIn {
  constructor(tag) {
    Object.assign(this, {tag, children: [], attributes: {}, listeners: {}, dataset: {},
      value: '', markup: '', classList: {add() {}, remove() {}, toggle() {}, contains() {}}});
  }
  get textContent() {
    return this.children.map(child => child.textContent ?? child).join('');
  }
  set textContent(text) { this.children = [String(text)]; }
  get innerHTML() { return this.markup; }
  set innerHTML(markup) { this.markup = markup; this.children = []; }
  setAttribute(name, value) {
    this.attributes[name] = String(value);
    if (name === 'value') { this.value = String(value); }
  }
  getAttribute(name) { return name === 'viewBox' ? '0 0 1 1' : this.attributes[name] ?? null; }
  removeAttribute(name) { delete this.attributes[name]; }
  append(...children) { this.children.push(...children); }
  appendChild(child) { this.children.push(child); return child; }
  prepend(...children) { this.children.unshift(...children); }
  replaceChildren(...children) { this.children = children; }
  addEventListener(kind, listener) { (this.listeners[kind] ||= []).push(listener); }
  dispatchEvent(event) {
    (this.listeners[event.type] || []).forEach(listener => listener({...event, target: this}));
  }
  click() { this.dispatchEvent({type: 'click'}); }
  querySelector() { return new StandIn('found'); }
  querySelectorAll() { return []; }
  closest() { return null; }
  focus() {}
  remove() {}
}

class XmlNode {
  constructor(name, attributes) { Object.assign(this, {name, attributes, children: []}); }
  get textContent() {
    return this.children.map(child => child.textContent ?? child).join('');
  }
  get documentElement() { return this.children.find(child => child.name); }
  getAttribute(name) { return this.attributes[name] ?? null; }
  getAttributeNS(_, name) {
    const found = Object.keys(this.attributes).find(key => key.endsWith(':' + name));
    return found ? this.attributes[found] : null;
  }
  getElementsByTagNameNS(_, name) {
    return this.children.filter(child => child.name).flatMap(child =>
      (child.name.split(':').pop() === name ? [child] : [])
        .concat(child.getElementsByTagNameNS(_, name)));
  }
}

function plainText(text) {
  const named = {amp: '&', lt: '<', gt: '>', quot: '"', apos: "'"};
  return text.replace(/&(?:#x([0-9a-f]+)|#(\d+)|(\w+));/gi, (_, hex, number, name) =>
    name ? named[name] : String.fromCodePoint(hex ? parseInt(hex, 16) : Number(number)));
}

class XmlReader {
  parseFromString(text) {
    const top = new XmlNode('', {});
    const open = [top];
    for (const [piece] of text.matchAll(/<\?[^]*?\?>|<!--[^]*?-->|<[^>]+>|[^<]+/g)) {
      if (/^<[?!]/.test(piece)) { continue; }
      if (piece.startsWith('</')) { open.pop(); continue; }
      if (!piece.startsWith('<')) { open.at(-1).children.push(plainText(piece)); continue; }
      const attributes = {};
      for (const [, name, , value] of piece.matchAll(/([\w:.-]+)\s*=\s*(["'])([^]*?)\2/g)) {
        attributes[name] = plainText(value);
      }
      const node = new XmlNode(/^<([^\s\/>]+)/.exec(piece)[1], attributes);
      open.at(-1).children.push(node);
      if (!piece.endsWith('/>')) { open.push(node); }
    }
    return top;
  }
}

const elements = {};
const byId = id => (elements[id] ||= new StandIn(id));
byId('builder').textContent = data;
const page = new StandIn('document');
let saved = null;
Object.assign(page, {getElementById: byId, createElement: tag => new StandIn(tag),
  body: new StandIn('body'), querySelector: () => new StandIn('found')});
Object.assign(globalThis, {document: page, window: globalThis, DOMParser: XmlReader,
  MouseEvent: class { constructor(type) { this.type = type; } },
  CustomEvent: class { constructor(type, more) { Object.assign(this, {type}, more); } }});
URL.createObjectURL = blob => { saved = blob; return 'blob:saved'; };
"""
BROWSER = STAND_IN + r"""
const USER = String.raw`
return (async () => {
  if (work.open) {
    const bytes = Uint8Array.from(work.open);
    await openFile({target: {files: [{name: 'opened.xlsx',
      arrayBuffer: async () => bytes.buffer}]}});
  } else {
    state.sources = work.sources.map(([name, csv]) => ({name, csv}));
    state.start = work.start;
    state.shapes = work.shapes.map(([kind, answers]) => ({kind, answers}));
    document.getElementById('final-name').value = work.final;
  }
  for (const [name, from, to] of work.formulas) {
    const answers = state.shapes.find(shape => shape.answers.name === name).answers;
    answers.formula = answers.formula.replace(from, to);
  }
  for (const [name, from, to] of work.cells) {
    const source = state.sources.find(each => each.name === name);
    source.csv = source.csv.replace(from, to);
    source.edited = true;
  }
  showSources();
  for (const [name, renamed] of Object.entries(work.renames)) {
    renameSource(state.sources.find(source => source.name === name), renamed);
  }
  const renamed = document.getElementById('message').textContent;
  redraw();
  document.getElementById('save').click();
  const steps = rowsAlong().map(table => table && {columns: table.columns,
    rows: table.rows.map(row => table.columns.map(column => shownValue(row[column])))});
  return {steps, renamed, tables: state.sources.map(source => source.name),
    drawing: document.getElementById('drawing').innerHTML};
})();
`;

// Each line of text the page shows below \`place\`.
function linesOf(place) {
  const nested = place.children.filter(child => child instanceof StandIn);
  return nested.length ? nested.flatMap(linesOf) : [place.textContent];
}

new Function('work', script + USER)(work).then(async shown => {
  Object.assign(shown, {sources: linesOf(byId('sources')), opened: byId('opened').textContent,
    message: byId('message').textContent, final: byId('final-name').value,
    saved: saved && [...new Uint8Array(await saved.arrayBuffer())]});
  fs.writeFileSync(shownPath, JSON.stringify(shown));
  process.exit(0);
}).catch(error => { console.error(error); process.exit(1); });
"""


@dataclass
class Shown:
    """What the page shows once the user has clicked Save, and the workbook it saved."""

    message: str  # under the save button
    renamed: str  # what the page said to a table's new name
    opened: str  # what the page said of the file opened
    final: str  # the name of the table to save
    tables: list[str]  # each pasted table's name
    needs: list[str]  # each line saying what a table or a shape still needs
    # The rows of the table the shapes start from, then those after each shape, or None after
    # a shape that isn't complete: the columns, then each row's cells as the page shows them.
    steps: list[tuple[list[str], list[list[str]]] | None]
    saved: bytes | None = field(repr=False)  # the workbook's file, or None if none was saved

    @property
    def rows(self) -> list[list[str]]:
        """The rows after the last shape."""
        last = self.steps[-1]
        assert last is not None, self.needs
        return last[1]

    @property
    def workbook(self) -> bytes:
        """The workbook's file, which the page must have saved."""
        assert self.saved is not None, [self.message, self.opened, *self.needs]
        return self.saved


@dataclass
class Work:
    """What the user does on the page: opens a workbook, or pastes tables and draws shapes;
    then changes formulas, cells and tables' names."""

    sources: dict[str, str] = field(default_factory=dict)  # each table's pasted rows
    shapes: list[tuple[str, dict[str, object]]] = field(default_factory=list)
    final: str = "result"
    opened: bytes | None = None
    # A New column's or a pasted table's name, the text to find in its formula or its rows, and
    # the text typed in its place.
    formulas: list[tuple[str, str, str]] = field(default_factory=list)
    cells: list[tuple[str, str, str]] = field(default_factory=list)
    renames: dict[str, str] = field(default_factory=dict)  # a table's new name


def node_program() -> str:
    """Node's path. The test skips where it isn't installed, and fails in CI, which has it."""
    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("node isn't installed on this CI runner, so the page's script can't be "
                        "run: add actions/setup-node to .github/workflows/dev.yml")
        pytest.skip("node isn't installed, so the page's script can't be run here")
    return node


def asked_of(work: Work) -> dict[str, object]:
    """`work` as BROWSER reads it."""
    return {"open": list(work.opened) if work.opened else None,
            "sources": list(work.sources.items()), "start": next(iter(work.sources), ""),
            "shapes": work.shapes, "final": work.final, "formulas": work.formulas,
            "cells": work.cells, "renames": work.renames}


def shown_of(shown: dict[str, Any]) -> Shown:
    """What BROWSER wrote, as a Shown."""
    titles = [html.unescape(title) for title in
              re.findall(r"<title>(.*?)</title>", shown["drawing"], re.DOTALL)]
    return Shown(
        message=shown["message"], renamed=shown["renamed"], opened=shown["opened"],
        final=shown["final"], tables=shown["tables"],
        needs=[line for line in titles + shown["sources"] if "still needs" in line.lower()],
        steps=[step and (step["columns"], step["rows"]) for step in shown["steps"]],
        saved=bytes(shown["saved"]) if shown["saved"] else None)


@overload
def run_page(page: str, work: Work) -> Shown: ...
@overload
def run_page(page: str, work: list[dict[str, object]], browser_script: str
             ) -> list[dict[str, Any]]: ...
def run_page(page: str, work: Work | list[dict[str, object]], browser_script: str = BROWSER
             ) -> Shown | list[dict[str, Any]]:
    """Do `work` on the page under node, click Save, and give what the page shows.

    Another script on the same stand-in, STAND_IN and its own lines, is `browser_script`: its
    `work` is a list as JSON holds it, one item a drawing, and so is what it gives back."""
    node = node_program()
    script = page.split("<script>", 1)[1].rsplit("</script>", 1)[0]
    data = re.search(r'id="builder">(.*?)</script>', page, re.DOTALL)
    assert data is not None
    asked_for = asked_of(work) if isinstance(work, Work) else work
    page_input = {"script": script, "data": data[1], "work": asked_for}
    with tempfile.TemporaryDirectory() as folder:
        browser, asked, answered = (Path(folder) / name for name in
                                    ("browser.js", "work.json", "shown.json"))
        browser.write_text(browser_script, encoding="utf-8")
        asked.write_text(json.dumps(page_input), encoding="utf-8")
        node_run = subprocess.run([node, str(browser), str(asked), str(answered)],
                                  capture_output=True, text=True, encoding="utf-8")
        assert node_run.returncode == 0, node_run.stderr
        shown = json.loads(answered.read_text(encoding="utf-8"))
    if isinstance(work, Work):
        return shown_of(shown)
    return shown


def check_page() -> str:
    examples = {}
    for name, edit in EDITS.items():
        examples[name] = {"bytes": list((EXAMPLES / name).read_bytes()), "edit": edit}
    script = SCRIPT.replace("__EXAMPLES__", script_json(examples))
    return builder_page().replace("</body>", f"<script>{script}</script></body>")


def hive(data: bytes) -> dict[str, str]:
    return hive_texts(workbook_hive(read_workbook(data), database="ops"))


def check_saved(page: str) -> None:
    report = re.search(r'<pre id="checked">(.*?)</pre>', page, re.DOTALL)
    assert report, "The page has not finished. Give the browser more time."
    assert report[1] == "Ready to check Hive", report[1]
    found = re.search(r'<pre id="saved"[^>]*>(.*?)</pre>', page)
    assert found
    saved = json.loads(found[1])
    for name, (_, old, new) in EDITS.items():
        original = hive((EXAMPLES / name).read_bytes())
        assert hive(bytes(saved[name])) == original, name
        edited = {final: sql.replace(old, new) for final, sql in original.items()}
        assert edited != original and hive(bytes(saved["edited-" + name])) == edited, name
    assert "JOIN ops.jobs" in hive(bytes(saved["lookup"]))["job_runs"]
    filtered = hive(bytes(saved["filtered"]))
    assert len(filtered) == 1 and "hours > 0" in next(iter(filtered.values()))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        path = Path(".venv/browser-test/check.html")
        path.parent.mkdir(exist_ok=True)
        path.write_text(check_page(), encoding="utf-8")
        print(path)
    else:
        check_saved(Path(sys.argv[1]).read_text(encoding="utf-8"))
        print("The builder kept the Hive and saved the edits.")
