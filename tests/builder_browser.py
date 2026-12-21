"""Exercise the generated page in a browser, offline, with the shipped Copilot examples.

From the repo root run .venv/Scripts/python -B -m tests.builder_browser. Open the printed
page in a browser. Save the resulting DOM as result.html (or use Chrome's --dump-dom with
--virtual-time-budget=5000). Run the command again with that file's path as its argument
to compare each saved workbook's Hive with the original's. No browser driver is needed.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from sqlglot_composer.builder_page import builder_page
from sqlglot_composer.html_page import script_json
from sqlglot_composer.workbook_hive import hive_texts, workbook_hive
from sqlglot_composer.workbook_reader import read_workbook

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
