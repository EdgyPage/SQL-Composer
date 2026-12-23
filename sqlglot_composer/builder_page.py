"""The builder (Toolbox 9, tickets 20 and 21, planning 02, 05, 09 and 10, ADR 0019):
one HTML page, opened from disk, where you paste a few rows of each source table, as CSV or as
copied from Excel, and draw your logic as shapes joined by lines. Clicking a shape shows the
rows as they stand there: a preview, where ? is a value the page can't work out. The page saves
a Formula workbook, which the Toolbox's Excel conversion turns into Hive, as it does any Formula
workbook (ADR 0016): the Hive is the Toolbox's, never the page's.

It isn't brought by `from sqlglot_composer import *`, and isn't for you to call: each Project
holds the page as admin/builder.html. The script in builder_open reads a Formula workbook
back as editable shapes and opens a Saved table's drawing read-only beside its code.

What the page offers is written when it is generated, from the conversion's own tables
(planning 09 Q1), so it can't offer what the conversion can't convert: the steps, each with the
template it fills to write its step into the workbook, an M step of a Power Query (M is Power
Query's formula language) or a formula column's formula; the functions its formula field
takes, `workbook_formulas.FUNCTIONS`; and the comparisons, aggregates, join kinds and date
letters its fields offer. A new function the conversion learns reaches the page the next
time it is generated. A new step lands in the conversion first, then here, as a row of STEPS.

The page is drawn by html_page, as the lineage pages are, so its shapes, colours and side panel
are theirs (planning 05). Its own script, SCRIPT, reads the rows, previews each step on them,
and writes the workbook's file itself, as a zip of its parts, since a page from disk can load
nothing beside it.
"""

from __future__ import annotations

from typing import NamedTuple

from . import (
    builder_open,
    html_page,
    workbook_check,
    workbook_formulas,
    workbook_power_query,
    workbook_reader,
)

# What a step writes into the workbook.
QUERY = "query"  # an M step of a Power Query, which loads its result into a Table
FORMULA_COLUMN = "formula column"  # a column of a Table, worked out by a formula on each row

# How the page asks for each slot of a step's template, and how it writes the answer into the
# template. The rows before, and the other table, the page fills in itself.
ROWS_BEFORE = "rows before"  # the M step before this one
OTHER_TABLE = "other table"  # one of the pasted tables, chosen; its M step
COLUMNS = "columns"  # some of the columns before this step, chosen: an M list, {"a", "b"}
OTHER_COLUMNS = "other columns"  # some of the other table's columns: an M list
RENAMES = "renames"  # a new name for any chosen column: an M list of pairs, {{"a", "b"}}
COLUMN = "column"  # one of the columns before this step, its name as it is
COMPARISON = "comparison"  # one of the conversion's comparisons
VALUE = "value"  # a value typed, as the template gets it: a number as it is, text in the quotes
#                   the page adds
NAME = "name"  # a new column's name: letters, digits and _
AGGREGATE = "aggregate"  # one of the conversion's aggregates of a column
JOIN_KIND = "join kind"  # one of M's join kinds the conversion reads
FORMULA = "formula"  # a formula, as typed in Excel after its =


class Step(NamedTuple):
    """One step the page offers: its kind; what the page calls it; what it writes into the
    workbook, QUERY or FORMULA_COLUMN; the template the page fills to write it, each `{slot}`
    replaced by its answer; and, for each slot in order, how the page asks for it (ROWS_BEFORE,
    COLUMNS and the rest) and what it asks."""

    kind: str
    label: str
    writes: str
    template: str
    slots: dict[str, tuple[str, str]]


# A Pick can come from a query with no renaming step around it.
SELECT_COLUMNS = "Table.SelectColumns({source}, {columns})"

# Each step the page offers, in the order its buttons show them. Each template is the M or
# the formula the conversion reads, as file 12 (a Power Query) and file 11 (a formula) teach.
STEPS = (
    Step("pick", "Pick and rename", QUERY,
         "Table.RenameColumns(" + SELECT_COLUMNS + ", {renames})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "columns": (COLUMNS, "The columns to keep"),
          "renames": (RENAMES, "A new name for any of them, or leave it blank")}),
    Step("new_column", "New column", FORMULA_COLUMN, "={formula}",
         {"name": (NAME, "The new column's name"),
          "formula": (FORMULA, "Its formula, as you type it in Excel after the =, a column "
                               "of the same row written [@column]")}),
    Step("filter", "Filter", QUERY,
         "Table.SelectRows({source}, each [{column}] {comparison} {value})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "column": (COLUMN, "Keep the rows whose column"),
          "comparison": (COMPARISON, "is"),
          "value": (VALUE, "this value: a number, or text without quotes")}),
    Step("group", "Group and total", QUERY,
         'Table.Group({source}, {keys}, {{"{name}", each {aggregate}([{column}]), '
         "type number}})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "keys": (COLUMNS, "A row for each value of"),
          "name": (NAME, "The total's name"),
          "aggregate": (AGGREGATE, "The total"),
          "column": (COLUMN, "Of the column")}),
    Step("join", "Join", QUERY,
         "Table.ExpandTableColumn(Table.NestedJoin({source}, {keys}, {other}, {other_keys}, "
         '"joined", JoinKind.{kind}), "joined", {columns})',
         {"source": (ROWS_BEFORE, "The rows before"),
          "other": (OTHER_TABLE, "Join the table"),
          "keys": (COLUMNS, "Where these columns"),
          "other_keys": (OTHER_COLUMNS, "equal its columns, in the same order"),
          "kind": (JOIN_KIND, "Keeping"),
          "columns": (OTHER_COLUMNS, "Bringing its columns")}),
    Step("stack", "Stack", QUERY, "Table.Combine({{source}, {other}})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "other": (OTHER_TABLE, "Stack the rows of the table")}),
)

# What each of M's join kinds keeps, in the words the page shows beside it.
JOIN_KIND_WORDS = {
    "LeftOuter": "every row before, and the other's where they match",
    "Inner": "only the rows that match",
    "RightOuter": "every row of the other, and these where they match",
    "FullOuter": "every row of both",
    "LeftAnti": "the rows before that match none of the other's",
    "RightAnti": "the other's rows that match none of these",
}

# The rows the page starts with, to show what it does before you paste your own.
SAMPLES = (
    ("job_runs", "run_id,job_id,status,duration_mins,dt\n"
                 "1,10,SUCCESS,12,2026-09-24\n2,10,FAILED,3,2026-09-24\n"
                 "3,11,SUCCESS,40,2026-09-24\n4,12,RETRY,7,2026-09-25\n"
                 "5,11,SUCCESS,35,2026-09-25"),
    ("jobs", "job_id,job_name,team\n10,nightly_load,data\n11,billing_rollup,finance\n"
             "12,email_digest,growth"),
)

HELP = html_page.Part("builder-help", 2, "How the builder works", [
    html_page.Piece(html_page.ITEMS, [
        "Paste a few rows of each source table, as CSV or as copied from Excel, its column "
        "names on the first line. Each column's type is read from its rows: one text cell "
        "makes the whole column text. Digits with a leading zero, in quotes or too long for a "
        "number stay text.",
        "Add a shape for each step: pick and rename, a new column, filter, group and total, "
        "join, or stack. The drawing starts from one of your tables; another comes in only "
        "when a Join or Stack picks it, from below, on a dashed arrow.",
        "Click a shape to change it and to see the rows as they stand there. They are a "
        "preview: ? is a value this page can't work out, though the Hive may. After a filter, "
        "a row of ? alone is one the filter may or may not keep.",
        "Save the Formula workbook, then use the Toolbox to convert it to Hive.",
        "You can use this page offline without a warehouse connection.",
    ]),
])


def step_data(step: Step) -> dict[str, object]:
    """One step as the page's script reads it: its kind, label, template and slots, and how
    the page asks for each slot."""
    return {"kind": step.kind, "label": step.label, "writes": step.writes,
            "template": step.template, "slots": list(step.slots),
            "asks": {slot: list(asked) for slot, asked in step.slots.items()}}


def builder_data() -> dict[str, object]:
    """What the page offers, as its script reads it: each step, and the conversion's own
    functions, comparisons, aggregates, join kinds and date letters, read now."""
    return {
        "steps": [step_data(step) for step in STEPS],
        "select_columns": SELECT_COLUMNS,
        "functions": sorted(workbook_formulas.FUNCTIONS),
        "comparisons": list(workbook_formulas.COMPARISONS),
        "aggregates": list(workbook_power_query.LIST_AGGREGATES),
        "join_kinds": list(workbook_power_query.JOIN_KINDS),
        "join_kind_words": JOIN_KIND_WORDS,
        "date_letters": [excel for excel, _ in workbook_formulas.DATE_LETTERS],
        "date_formats": sorted(workbook_reader.DATE_FORMATS),
        "plain_name": workbook_formulas.PLAIN_NAME.pattern,
        "page_rows_label": workbook_check.PAGE_ROWS_LABEL,
        "box_kinds": list(html_page.KINDS),
        "samples": [{"name": name, "csv": rows} for name, rows in SAMPLES],
    }


def builder_page() -> str:
    """The builder's page, whole, as each Project holds it in admin/builder.html."""
    body = ("<header><h1>The builder</h1>"
            "<p>Paste rows, draw your logic as shapes, and save a Formula workbook the "
            "Toolbox converts into Hive. Nothing you paste leaves this page.</p>"
            + html_page.legend([("table", "a table you pasted"), ("derived", "a step"),
                                ("output", "the last step, the table you save")])
            + "</header>\n" + html_page.part_html(HELP) + CONTROLS + "\n<main>\n"
            "<noscript><p><b>Scripts are off, so the builder can't work.</b></p></noscript>\n"
            '<div class="wrap" id="drawing"></div>\n'
            f"{html_page.panel([])}\n</main>\n"
            '<script type="application/json" id="builder">'
            f"{html_page.script_json(builder_data())}</script>")
    return html_page.page("The builder", body,
                          [CSS, html_page.DRAWING_CSS, html_page.PANEL_CSS],
                          [html_page.DRAWING_SCRIPT, html_page.PANEL_SCRIPT,
                           html_page.COLUMN_NUMBERS_SCRIPT, builder_open.SCRIPT, SCRIPT])


# The controls above the drawing: the tables pasted, the shapes to add, and the save. The
# script fills each place.
CONTROLS = (
    '<section id="controls">'
    '<h2>Open a file</h2>'
    '<p><label>Choose a Formula workbook (.xlsx) to edit or a table’s drawing '
    '(.drawing.json) to see its code. A drawing is read-only. '
    '<input type="file" id="open-file" accept=".xlsx,.drawing.json,.json"></label></p>'
    '<p>Save your work first. Opening a workbook replaces the rows and shapes here.</p>'
    '<details><summary>Which workbooks can I edit?</summary>'
    '<p>A Formula workbook uses Excel Tables for sample rows and calculations. '
    'This page draws one set of steps starting from one Table. Put formula columns '
    'on that Table or a query result. Other Tables can supply rows for a lookup, '
    'a Join or a Stack.</p>'
    '<p>Write queries on the Power Query sheet. Each can read the previous query or '
    'the Table it fills. Reading the query skips formula columns added to that Table. '
    'For PivotTables or built-in connections, use the Toolbox to convert the original '
    'workbook directly.</p></details>'
    '<details><summary>Where do I find a drawing?</summary>'
    '<p>Look beside the Saved table’s Python file for a file ending in .drawing.json. '
    'To make one, run this in a notebook in your Project folder. Replace '
    'mart_dev.team_minutes with your database and table name.</p>'
    '<pre>from pathlib import Path\nfrom sqlglot_composer import lineage\n'
    'lineage.export_table_drawing(Path.cwd(), "mart_dev.team_minutes")</pre>'
    '<p>For this example, choose tables/mart_dev/team_minutes.drawing.json.</p></details>'
    '<button type="button" id="back" hidden>Back to my work</button>'
    '<p id="opened" role="status"></p>'
    '<div id="editor">'
    "<h2>Your tables</h2><div id=\"sources\"></div>"
    '<p><button type="button" id="add-source">Add a table</button> '
    '<label>Start from <select id="start"></select></label></p>'
    '<h2>Add a shape</h2><p id="new-shape"></p>'
    '<h2>Save</h2><p><label>The table you save is called '
    '<input id="final-name" value="result" size="20"></label> '
    '<button type="button" id="save">Save the Formula workbook</button></p>'
    '<p id="message" role="status"></p>'
    "</div></section>")

# The page's own CSS, after the module's: each colour a token's.
CSS = """\
#builder-help{padding:0 16px} #builder-help h2{font-size:14px;margin:10px 0 4px}
#controls{padding:8px 16px;border-bottom:1px solid var(--faint-rule)}
#controls h2{font-size:14px;margin:10px 0 4px}
.source{display:inline-block;vertical-align:top;margin:0 12px 8px 0}
.source textarea{display:block;width:340px;height:96px;font:12px ui-monospace,monospace}
.types{font-size:12px;color:var(--muted);max-width:340px}
#new-shape button{margin-right:6px}
#message:empty,#opened:empty{display:none} .problem{font-weight:600}
.rows{font-size:12px;margin:6px 0 12px} .rows th small{display:block;font-weight:normal;\
color:var(--muted)}
.ask{display:block;margin:8px 0 2px;color:var(--muted);font-size:12px}
.choices label{display:inline-block;margin-right:10px}
.ask-field input[type=text]{width:95%}
.e.from-below{stroke-dasharray:4 3}"""

# The page's own script, after the module's DRAWING_SCRIPT and PANEL_SCRIPT, whose
# indexBy, escapeHtml, shortened, addMouseHandlers and addPanelHandlers it calls. It is
# plain JavaScript, kept as a raw Python string, so each backslash is the script's own.
SCRIPT = r"""
// The builder's script: it reads the rows you paste, previews each shape's step on them, and
// writes the Formula workbook you save. It is plain JavaScript that any browser runs, with
// nothing to install or download, and it reaches nothing off your computer.

// What the page offers, written when it was generated from the Toolbox's Excel conversion.
let BUILDER = null;
// Each step the page offers, by its kind.
let STEPS = {};
// What you've pasted and drawn: the tables, the table the shapes start from, and the shapes,
// each its kind and the answers to its step's slots.
const state = {sources: [], start: '', shapes: [], chosen: null, keys: null, preserved: []};
// Opening a read-only drawing leaves the editable shapes in place for the return.
let readOnlyDrawing = null;

const BOX_WIDTH = 190;
const BOX_HEIGHT = 52;
const LINE_HEIGHT = 14;
const GAP = 56;
// How many rows a shape's panel shows.
const ROWS_SHOWN = 50;
// A value the preview can't work out, shown as ?; the Hive does. It is no text, so a ? you
// paste is never taken for one.
const UNWORKED = Object.freeze({toString: () => '?'});

// --- Names, which Excel and Hive compare without case ----------------------------------

function sameName(a, b) {
  return a.toLowerCase() === b.toLowerCase();
}

// The one of `names` that is `name`, whatever its case, or undefined.
function nameAmong(names, name) {
  return names.find(each => sameName(each, name));
}

function isPlainName(name) {
  return new RegExp('^(' + BUILDER.plain_name + ')$').test(name);
}

// A line for each of a table's columns named as one before it.
function repeatedNameProblems(columns) {
  const problems = [];
  columns.forEach((column, at) => {
    const first = nameAmong(columns.slice(0, at), column);
    if (first !== undefined) {
      problems.push('choose another name for ' + column + ': there is a column ' + first
        + ' already' + (first === column ? '' : ' (upper and lower case count as the same)'));
    }
  });
  return problems;
}

// --- The rows you paste ----------------------------------------------------------------

// The cells of pasted text, a list for each line, each cell its text and whether it was in
// double quotes: one in quotes may hold the separator, a line break or a doubled quote.
function separatedCells(text, separator) {
  const lines = [];
  let cells = [];
  let cell = {text: '', quoted: false};
  let inQuotes = false;
  const endCell = () => {
    cells.push(cell);
    cell = {text: '', quoted: false};
  };
  for (let at = 0; at < text.length; at++) {
    const character = text[at];
    if (inQuotes && character === '"' && text[at + 1] === '"') {
      cell.text += '"';
      at++;
    } else if (inQuotes && character === '"') {
      inQuotes = false;
    } else if (character === '"' && !cell.quoted && cell.text.trim() === '') {
      cell = {text: '', quoted: true};
      inQuotes = true;
    } else if (!inQuotes && character === separator) {
      endCell();
    } else if (!inQuotes && (character === '\n' || character === '\r')) {
      if (character === '\r' && text[at + 1] === '\n') {
        at++;
      }
      endCell();
      lines.push(cells);
      cells = [];
    } else {
      cell.text += character;
    }
  }
  endCell();
  lines.push(cells);
  return lines.filter(line => line.some(each => each.text.trim() !== ''));
}

// The cells of the rows you paste. Rows copied from Excel have tabs between their column
// names; CSV has commas.
function pastedCells(text) {
  const byTabs = separatedCells(text, '\t');
  return byTabs.length && byTabs[0].length > 1 ? byTabs : separatedCells(text, ',');
}

// Whether a number holds every digit of `digits`, such as 0.25: it rounds one that is too long.
function isHeldByANumber(digits) {
  const number = Number(digits);
  const [whole, decimals = ''] = digits.replace('-', '').split('.');
  // Zeros at the end add nothing, and toFixed writes at most 100 decimals.
  const written = decimals.replace(/0+$/, '');
  return Number.isSafeInteger(Math.trunc(number)) && written.length <= 100
    && Math.abs(number).toFixed(written.length) === (written ? whole + '.' + written : whole);
}

// A cell's value: nothing for an empty cell, a number for a number, true or false, or text.
// Digits with a leading zero, or too many for a number to hold, are text, such as an ID.
function cellValue(text) {
  const trimmed = text.trim();
  if (trimmed === '') {
    return null;
  }
  if (/^-?(0|[1-9]\d*)(\.\d+)?$/.test(trimmed) && isHeldByANumber(trimmed)) {
    return Number(trimmed);
  }
  if (/^(true|false)$/i.test(trimmed)) {
    return trimmed.toLowerCase() === 'true';
  }
  return trimmed;
}

// A pasted cell's value: text in quotes stays text.
function pastedValue(cell) {
  return cell.quoted ? cell.text.trim() || null : cellValue(cell.text);
}

// Whether a pasted cell still holds `value`, from the workbook opened. sourceOf puts text
// that looks like a number in quotes, so taking them off changes the cell.
function isUnchanged(cell, value) {
  if (cell.text !== String(value ?? '')) {
    return false;
  }
  if (typeof value !== 'string') {
    return !cell.quoted;
  }
  return value === '' || typeof pastedValue(cell) === 'string';
}

// A table read from the rows you paste: its columns, from the first line, and its rows, each
// an object holding each column's value. `original` is the workbook's Table they came from,
// if any, whose unchanged cells keep their values.
function tableOfRows(text, original) {
  const lines = pastedCells(text);
  if (!lines.length) {
    return {columns: [], rows: []};
  }
  const columns = lines[0].map(cell => cell.text.trim());
  const rows = lines.slice(1).map(() => Object.create(null));
  columns.forEach((column, number) => {
    const cells = lines.slice(1).map(line => line[number] || {text: '', quoted: false});
    const before = cells.map((_, at) => original?.rows[at]?.[column] ?? null);
    const values = cells.map((cell, at) => (isUnchanged(cell, before[at]) ? before[at]
      : pastedValue(cell)));
    // A column holds one type: one text ID, such as 001, makes each cell pasted text.
    const types = new Set(values.filter(value => value !== null).map(value => typeof value));
    cells.forEach((cell, at) => {
      const isText = types.size > 1 && values[at] !== null && !isUnchanged(cell, before[at]);
      rows[at][column] = isText ? cell.text.trim() : values[at];
    });
  });
  return {columns: columns, rows: rows};
}

// A column's values that are known: neither blank nor UNWORKED.
function knownValues(rows, column) {
  return rows.map(row => row[column]).filter(value => value !== null && value !== UNWORKED);
}

// A column's type, read from its values: whole number, decimal, true or false, date, text,
// or not known when the preview can't work out any of them.
function columnType(rows, column) {
  const values = knownValues(rows, column);
  if (!values.length) {
    return rows.some(row => row[column] === UNWORKED) ? 'not known' : 'text';
  }
  if (values.every(value => typeof value === 'number')) {
    return values.every(Number.isInteger) ? 'whole number' : 'decimal';
  }
  if (values.every(value => typeof value === 'boolean')) {
    return 'true or false';
  }
  if (values.every(value => /^\d{4}-\d{2}-\d{2}$/.test(String(value)))) {
    return 'date';
  }
  return 'text';
}

function sourceTable(source) {
  if (source.table && !source.edited) {
    return source.table;
  }
  return tableOfRows(source.csv, source.table);
}

// What a table's first line still needs: each column its own name, which Hive can write
// plainly. A workbook you open may have other names, which its conversion names.
function headerProblems(source) {
  const columns = sourceTable(source).columns;
  const opened = source.table ? source.table.columns : [];
  const unnamed = columns.indexOf('') < 0 ? []
    : ['name each column: column ' + (columns.indexOf('') + 1) + ' has no name'];
  const notPlain = columns.filter(column => column !== '' && !isPlainName(column)
    && !opened.includes(column));
  return unnamed.concat(notPlain.map(column => 'rename ' + column
    + ' in the first line with only letters, digits and _, such as ' + plainNameFor(column)),
  repeatedNameProblems(columns.filter(column => column !== '')));
}

// A plain name close to `name`: run_id for run-id, and duree for its French spelling.
function plainNameFor(name) {
  return name.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^A-Za-z0-9_]+/g, '_');
}

function sourceNamed(name) {
  return state.sources.find(each => sameName(each.name, name));
}

// The pasted table named `name`, or null.
function pastedTable(name) {
  const source = sourceNamed(name);
  return source ? sourceTable(source) : null;
}

// --- A formula, worked out on a row for the preview ------------------------------------

// The pieces of a formula: numbers, text in quotes, columns of the same row, names, and
// operators.
function formulaTokens(formula) {
  const pieces = [/\d+(?:\.\d+)?/, /"(?:[^"]|"")*"/, /\[@\[[^\]]+\]\]/, /\[@[^\]]+\]/,
    /[A-Za-z_][\w.]*\[[^\[\]]+\]/,
    /[A-Za-z_][\w.]*/, /<>|<=|>=/, /[-+*\/&=<>(),^%]/].map(piece => piece.source);
  const pattern = new RegExp('\\s*(' + pieces.join('|') + ')', 'g');
  const tokens = [];
  let end = 0;
  let found = pattern.exec(formula);
  while (found && found.index === end) {
    tokens.push(found[1]);
    end = pattern.lastIndex;
    found = pattern.exec(formula);
  }
  if (formula.slice(end).trim() !== '') {
    throw new Error('it can\'t be read past ' + formula.slice(end, end + 12));
  }
  return tokens;
}

// The column a token of the same row names, [@x] or [@[x y]], or null.
function rowColumn(token) {
  const found = /^\[@\[?([^\]]+?)\]?\]$/.exec(token);
  return found ? found[1] : null;
}

// Each function a formula calls, by its name in capitals.
function functionsCalled(tokens) {
  return tokens.filter((token, at) => /^[A-Za-z_]/.test(token) && tokens[at + 1] === '(')
    .map(token => token.toUpperCase());
}

// Tables in a formula include jobs[team] and a whole Table such as jobs in VLOOKUP.
function formulaTables(tokens) {
  const names = [];
  tokens.forEach((token, at) => {
    if (!/^[A-Za-z_]/.test(token) || tokens[at + 1] === '(' || /^(TRUE|FALSE)$/i.test(token)) {
      return;
    }
    const name = token.split('[')[0];
    const source = sourceNamed(name);
    names.push(source ? source.name : name);
  });
  return names;
}

// The functions the preview works out, as Excel does, each given its arguments' values.
// These read numbers alone.
const PREVIEWED_NUMBERS = {
  ABS: args => Math.abs(args[0]),
  // Excel rounds a half away from zero, and Math.round rounds it up.
  ROUND: args => Math.sign(args[0]) * Math.round(Math.abs(args[0]) * 10 ** (args[1] || 0))
    / 10 ** (args[1] || 0),
  INT: args => Math.floor(args[0]),
  MOD: args => args[0] - args[1] * Math.floor(args[0] / args[1]),
  POWER: args => args[0] ** args[1],
  SQRT: args => Math.sqrt(args[0]),
  MIN: args => Math.min(...args),
  MAX: args => Math.max(...args),
};
// These read any value. functionValue works IF out itself.
const PREVIEWED = {
  AND: args => args.every(Boolean),
  OR: args => args.some(Boolean),
  NOT: args => !args[0],
  ISBLANK: args => args[0] === null,
  UPPER: args => String(args[0]).toUpperCase(),
  LOWER: args => String(args[0]).toLowerCase(),
  TRIM: args => String(args[0]).trim().replace(/ +/g, ' '),
  LEN: args => String(args[0]).length,
  LEFT: args => String(args[0]).slice(0, args.length > 1 ? args[1] : 1),
  RIGHT: args => String(args[0]).slice(-(args.length > 1 ? args[1] : 1)),
  MID: args => String(args[0]).substr(args[1] - 1, args[2]),
  CONCAT: args => args.map(joinedText).join(''),
  CONCATENATE: args => args.map(joinedText).join(''),
};

// A value as text, as & joins it.
function joinedText(value) {
  return value === null ? '' : String(value);
}

// `work` done on a list of values, or UNWORKED when any of them is.
function resultOfKnown(values, work) {
  return values.includes(UNWORKED) ? UNWORKED : work(values);
}

// `work` done on a list of numbers, a blank being 0 as in Excel. It is UNWORKED on text, a
// date or true or false, and where the result is no number, as after a division by zero.
function resultOfNumbers(values, work) {
  const numbers = values.map(value => value ?? 0);
  if (numbers.some(value => typeof value !== 'number')) {
    return UNWORKED;
  }
  const result = work(numbers);
  return Number.isFinite(result) ? result : UNWORKED;
}

// Two values compared by one of the conversion's comparisons, text by its case as Hive
// compares it. Which of a number and a text comes first is UNWORKED.
function compared(a, comparison, b) {
  const ordered = !['=', '<>'].includes(comparison);
  if (ordered && a !== null && b !== null && typeof a !== typeof b) {
    return UNWORKED;
  }
  return resultOfKnown([a, b], () => ({'=': a === b, '<>': a !== b, '<': a < b, '>': a > b,
    '<=': a <= b, '>=': a >= b})[comparison]);
}

// The value of a formula on one row, or UNWORKED when the preview can't work it out.
function formulaValue(formula, row) {
  try {
    const tokens = formulaTokens(formula);
    const reader = {tokens: tokens, at: 0};
    const value = comparisonValue(reader, row);
    return reader.at === tokens.length ? value : UNWORKED;
  } catch (error) {
    return UNWORKED;
  }
}

// The formula's next comparison, or what it compares when it has none.
function comparisonValue(reader, row) {
  let value = joinedValue(reader, row);
  while (['=', '<>', '<', '>', '<=', '>='].includes(reader.tokens[reader.at])) {
    const comparison = reader.tokens[reader.at++];
    value = compared(value, comparison, joinedValue(reader, row));
  }
  return value;
}

// Text joined by &, or one sum.
function joinedValue(reader, row) {
  let value = sumValue(reader, row);
  while (reader.tokens[reader.at] === '&') {
    reader.at++;
    value = resultOfKnown([value, sumValue(reader, row)],
      ([before, after]) => joinedText(before) + joinedText(after));
  }
  return value;
}

// A sum or difference, or one product.
function sumValue(reader, row) {
  let value = productValue(reader, row);
  while (['+', '-'].includes(reader.tokens[reader.at])) {
    const operator = reader.tokens[reader.at++];
    const other = productValue(reader, row);
    value = resultOfNumbers([value, other], ([a, b]) => (operator === '+' ? a + b : a - b));
  }
  return value;
}

// A product or quotient, or one power.
function productValue(reader, row) {
  let value = powerValue(reader, row);
  while (['*', '/'].includes(reader.tokens[reader.at])) {
    const operator = reader.tokens[reader.at++];
    const other = powerValue(reader, row);
    value = resultOfNumbers([value, other], ([a, b]) => (operator === '*' ? a * b : a / b));
  }
  return value;
}

// A power, or one value. Excel works 2^3^2 out from the left.
function powerValue(reader, row) {
  let value = signedValue(reader, row);
  while (reader.tokens[reader.at] === '^') {
    reader.at++;
    value = resultOfNumbers([value, signedValue(reader, row)], ([a, b]) => a ** b);
  }
  return value;
}

// A value, a minus before it or a % after it. Excel takes both before a power.
function signedValue(reader, row) {
  if (reader.tokens[reader.at] === '-') {
    reader.at++;
    return resultOfNumbers([signedValue(reader, row)], ([number]) => -number);
  }
  const value = oneValue(reader, row);
  if (reader.tokens[reader.at] === '%') {
    reader.at++;
    return resultOfNumbers([value], ([percent]) => percent / 100);
  }
  return value;
}

// A number, text in quotes, a column of the same row, TRUE or FALSE, a function's value, or
// a formula in brackets.
function oneValue(reader, row) {
  const token = reader.tokens[reader.at++];
  if (token === undefined) {
    throw new Error('the formula ends too soon');
  }
  if (token === '(') {
    const value = comparisonValue(reader, row);
    reader.at++;  // the )
    return value;
  }
  if (/^\d/.test(token)) {
    return Number(token);
  }
  if (token.startsWith('"')) {
    return token.slice(1, -1).replace(/""/g, '"');
  }
  if (rowColumn(token) !== null) {
    const column = nameAmong(Object.keys(row), rowColumn(token));
    if (column === undefined) {
      throw new Error('no column ' + rowColumn(token));
    }
    return row[column];
  }
  if (reader.tokens[reader.at] !== '(') {
    if (/^(true|false)$/i.test(token)) {
      return token.toUpperCase() === 'TRUE';
    }
    throw new Error('a name the preview doesn\'t know');
  }
  return functionValue(token.toUpperCase(), reader, row);
}

// A function's value, its name read, its arguments next: UNWORKED for a function the preview
// doesn't work out. IF needs only the argument it gives.
function functionValue(name, reader, row) {
  reader.at++;  // the (
  const args = [];
  while (reader.tokens[reader.at] !== ')') {
    args.push(comparisonValue(reader, row));
    if (reader.tokens[reader.at] === ',') {
      reader.at++;
    } else if (reader.tokens[reader.at] !== ')') {
      throw new Error('a function\'s arguments end too soon');
    }
  }
  reader.at++;  // the )
  if (name === 'IF') {
    const [condition, whenTrue, whenFalse = false] = args;
    if (condition === UNWORKED || typeof condition === 'string') {
      return UNWORKED;
    }
    return condition ? whenTrue : whenFalse;
  }
  if (PREVIEWED_NUMBERS[name]) {
    return resultOfNumbers(args, PREVIEWED_NUMBERS[name]);
  }
  if (!PREVIEWED[name]) {
    return UNWORKED;
  }
  return resultOfKnown(args, PREVIEWED[name]);
}

// --- Each step, on the rows before it --------------------------------------------------

function sumOf(values) {
  return values.reduce((sum, value) => sum + value, 0);
}

// The total of a column's numbers, by each aggregate of numbers the conversion reads.
const NUMBER_TOTALS = {
  'List.Sum': sumOf,
  'List.Average': values => sumOf(values) / values.length,
  'List.StandardDeviation': values => {
    const mean = sumOf(values) / values.length;
    return Math.sqrt(sumOf(values.map(value => (value - mean) ** 2)) / (values.length - 1));
  },
};

// The total of a column's values, its blanks left out: UNWORKED when any value is, or when
// the preview can't work the aggregate out on them. Max and Min read dates and text too.
function totalOf(aggregate, column) {
  const values = column.filter(value => value !== null);
  if (values.includes(UNWORKED)) {
    return UNWORKED;
  }
  if (!values.length || (aggregate === 'List.StandardDeviation' && values.length < 2)) {
    return null;
  }
  if (NUMBER_TOTALS[aggregate]) {
    return resultOfNumbers(values, NUMBER_TOTALS[aggregate]);
  }
  if (!['List.Max', 'List.Min'].includes(aggregate)
      || values.some(value => typeof value !== typeof values[0])) {
    return UNWORKED;
  }
  const isBetter = aggregate === 'List.Max' ? (a, b) => a > b : (a, b) => a < b;
  return values.reduce((best, value) => (isBetter(value, best) ? value : best));
}

// A row the preview can't tell is there, or can't tell the values of: each value unknown.
function unknownRow(columns) {
  return Object.fromEntries(columns.map(column => [column, UNWORKED]));
}

// Whether the preview doesn't know a row's value in any of `columns`.
function hasUnknown(row, columns) {
  return columns.some(column => row[column] === UNWORKED);
}

// The rows a shape's step gives from the rows before it, `table`.
function rowsAfterStep(shape, table) {
  const answers = shape.answers;
  if (shape.kind === 'pick') {
    const renames = renamesOfChosenColumns(answers);
    const columns = answers.columns.map(column => renames[column] || column);
    const rows = table.rows.map(row => {
      const picked = {};
      answers.columns.forEach(column => {
        picked[renames[column] || column] = row[column];
      });
      return picked;
    });
    return {columns: columns, rows: rows};
  }
  if (shape.kind === 'new_column') {
    const columns = table.columns.filter(column => column !== answers.name);
    const rows = table.rows.map((row, at) => {
      const added = Object.assign({}, row);
      added[answers.name] = shape.typedOver?.has(at)
        ? shape.typedOver.get(at) : formulaValue(answers.formula, row);
      return added;
    });
    return {columns: columns.concat([answers.name]), rows: rows};
  }
  if (shape.kind === 'filter') {
    const value = comparedValue(shape, table);
    // As M compares, a row with no value is kept by <> alone.
    const comparisonResult = row => (row[answers.column] === null ? answers.comparison === '<>'
      : compared(row[answers.column], answers.comparison, value));
    const rows = [];
    table.rows.forEach(row => {
      const result = comparisonResult(row);
      if (result === UNWORKED) {
        rows.push(unknownRow(table.columns));
      } else if (result) {
        rows.push(row);
      }
    });
    return {columns: table.columns, rows: rows};
  }
  if (shape.kind === 'group') {
    return groupedRows(answers, table);
  }
  if (shape.kind === 'join') {
    return joinedRows(answers, table, pastedTable(answers.other));
  }
  const other = pastedTable(answers.other);
  const rows = other.rows.map(row => {
    const stacked = {};
    table.columns.forEach(column => {
      stacked[column] = column in row ? row[column] : null;
    });
    return stacked;
  });
  return {columns: table.columns, rows: table.rows.concat(rows)};
}

// A Pick's new names, of the columns it keeps alone, by each column's name.
function renamesOfChosenColumns(answers) {
  const kept = Object.create(null);
  Object.entries(answers.renames || {}).filter(([column]) => answers.columns.includes(column))
    .forEach(([column, name]) => {
      kept[column] = name;
    });
  return kept;
}

// The rows of a Group and total: a row for each value of its keys, with its total. A row whose
// key is unknown could be in any group, so then no total is known.
function groupedRows(answers, table) {
  const groups = new Map();
  table.rows.forEach(row => {
    const key = JSON.stringify(answers.keys.map(column => row[column]));
    if (!groups.has(key)) {
      groups.set(key, []);
    }
    groups.get(key).push(row);
  });
  const keysKnown = !table.rows.some(row => hasUnknown(row, answers.keys));
  const rows = [...groups.values()].map(rowsOfGroup => {
    const row = {};
    answers.keys.forEach(column => {
      row[column] = rowsOfGroup[0][column];
    });
    row[answers.name] = keysKnown
      ? totalOf(answers.aggregate, rowsOfGroup.map(each => each[answers.column])) : UNWORKED;
    return row;
  });
  return {columns: answers.keys.concat([answers.name]), rows: rows};
}

// Whether a row of the rows before matches a row of the other table, on the join's keys.
function rowsMatch(answers, row, otherRow) {
  return answers.keys.every((column, number) => row[column] !== null
    && row[column] === otherRow[answers.other_keys[number]]);
}

// The rows of a Join, by its kind: the rows before, with the other's columns it brings. A row
// before whose key is unknown could match any of the other's.
function joinedRows(answers, table, other) {
  const brought = answers.columns;
  const columns = table.columns.concat(brought);
  const kind = answers.kind;
  const anti = kind === 'LeftAnti' || kind === 'RightAnti';
  const keysKnown = !table.rows.some(row => hasUnknown(row, answers.keys));
  const rowOfUnmatched = otherRow => (keysKnown ? joinedRow(table, brought, null, otherRow)
    : unknownRow(columns));
  if (kind === 'RightAnti') {
    const unmatched = other.rows.filter(otherRow => !table.rows.some(
      row => rowsMatch(answers, row, otherRow)));
    return {columns: columns, rows: unmatched.map(rowOfUnmatched)};
  }
  const rows = [];
  const otherMatched = new Set();
  table.rows.forEach(row => {
    if (hasUnknown(row, answers.keys)) {
      rows.push(['LeftOuter', 'FullOuter'].includes(kind)
        ? joinedRow(table, brought, row, unknownRow(brought)) : unknownRow(columns));
      return;
    }
    const matches = other.rows.filter(otherRow => rowsMatch(answers, row, otherRow));
    matches.forEach(otherRow => otherMatched.add(otherRow));
    if (!anti) {
      matches.forEach(otherRow => rows.push(joinedRow(table, brought, row, otherRow)));
    }
    const keptAlone = ['LeftOuter', 'FullOuter', 'LeftAnti'].includes(kind);
    if (!matches.length && keptAlone) {
      rows.push(joinedRow(table, brought, row, null));
    }
  });
  if (kind === 'RightOuter' || kind === 'FullOuter') {
    other.rows.filter(otherRow => !otherMatched.has(otherRow))
      .forEach(otherRow => rows.push(rowOfUnmatched(otherRow)));
  }
  return {columns: columns, rows: rows};
}

// One joined row: the row before's columns, or nothing, and the columns it brings of the
// other's row, or nothing.
function joinedRow(table, brought, row, otherRow) {
  const values = {};
  table.columns.forEach(column => {
    values[column] = row ? row[column] : null;
  });
  brought.forEach(column => {
    values[column] = otherRow ? otherRow[column] : null;
  });
  return values;
}

// The rows at each place of the drawing: the table the shapes start from, then after each
// shape, a table each; null for a table whose names need a change, and after a shape that
// can't be worked out yet.
function rowsAlong() {
  const start = sourceNamed(state.start);
  const tables = [start && !headerProblems(start).length ? sourceTable(start) : null];
  state.shapes.forEach((shape, number) => {
    const before = tables[inputNumber(number)];
    let after = null;
    if (before && !shapeProblems(shape, before).length) {
      after = rowsAfterStep(shape, before);
    }
    tables.push(after);
  });
  return tables;
}

// A query reading another query takes that step's rows, skipping the formulas on its Table.
// The source is at position 0 in rowsAlong. A missing query has no input.
function inputNumber(number) {
  const name = state.shapes[number].readsQuery;
  if (!name) {
    return number;
  }
  const source = state.shapes.findIndex(shape => shape.queryName === name);
  return source >= 0 && source < number ? source + 1 : -1;
}

// What a shape still needs, in words, given the rows before it; none when it is complete.
function shapeProblems(shape, before) {
  const answers = shape.answers;
  const problems = [];
  const missing = columns => (columns || []).filter(column => !before.columns.includes(column));
  const other = answers.other ? pastedTable(answers.other) : null;
  if (shape.kind === 'pick' && !(answers.columns || []).length) {
    problems.push('choose a column to keep');
  }
  if (shape.kind === 'pick') {
    const renames = renamesOfChosenColumns(answers);
    Object.values(renames).filter(name => !isPlainName(name))
      .forEach(name => problems.push('a new name is letters, digits and _: ' + name));
    problems.push(...repeatedNameProblems((answers.columns || []).map(
      column => renames[column] || column)));
  }
  if (['new_column', 'group'].includes(shape.kind) && !isPlainName(answers.name || '')) {
    problems.push('give it a name of letters, digits and _');
  }
  if (shape.kind === 'new_column') {
    problems.push(...repeatedNameProblems(before.columns.concat(answers.name || [])));
    problems.push(...formulaProblems(answers.formula || '', before));
  }
  if (['filter', 'group'].includes(shape.kind) && !answers.column) {
    problems.push('choose a column');
  }
  if (shape.kind === 'filter' && (answers.value || '').trim() === '') {
    problems.push('give the value to compare with');
  }
  if (shape.kind === 'group' && !(answers.keys || []).length) {
    problems.push('choose a column to group by');
  }
  if (shape.kind === 'group') {
    problems.push(...repeatedNameProblems((answers.keys || []).concat(answers.name || [])));
  }
  if (['join', 'stack'].includes(shape.kind) && !other) {
    problems.push('choose the table to ' + shape.kind);
  }
  if (other) {
    problems.push(...columnNameProblems([answers.other]));
  }
  if (shape.kind === 'join' && other) {
    problems.push(...joinProblems(answers, before, other));
  }
  if (shape.kind === 'stack' && other
      && other.columns.join(',') !== before.columns.join(',')) {
    problems.push(answers.other + '\'s columns aren\'t those of the rows before, in order');
  }
  missing([answers.column, ...(answers.keys || []), ...(answers.columns || [])]
    .filter(column => column && shape.kind !== 'join'))
    .forEach(column => problems.push('the rows before have no column ' + column));
  return problems;
}

// A line for each of these pasted tables whose names need a change first.
function columnNameProblems(tables) {
  return tables.filter(name => headerProblems(sourceNamed(name)).length)
    .map(name => 'change the column names of ' + name
      + ': the line under the box you paste its rows into says which');
}

// What a New column's formula still needs: a function the conversion doesn't read, or a
// column the rows before don't have.
function formulaProblems(formula, before) {
  if (formula.trim() === '') {
    return ['write its formula'];
  }
  let tokens = [];
  try {
    tokens = formulaTokens(formula);
  } catch (error) {
    return ['its formula ' + error.message];
  }
  const problems = functionsCalled(tokens).filter(name => !BUILDER.functions.includes(name))
    .map(name => name + ' isn\'t a function the conversion reads');
  if (tokens.some((token, at) => /^[A-Z]{1,3}\d+$/i.test(token) && tokens[at + 1] !== '(')) {
    problems.push('write each cell on this row by its column name, such as [@minutes]');
  }
  const tables = formulaTables(tokens);
  tables.filter(name => !sourceNamed(name))
    .forEach(name => problems.push('there is no source Table called ' + name));
  problems.push(...columnNameProblems(tables.filter(sourceNamed)));
  tokens.map(rowColumn)
    .filter(column => column !== null && nameAmong(before.columns, column) === undefined)
    .forEach(column => problems.push('the rows before have no column ' + column));
  return problems;
}

// What a Join still needs: keys on both sides, as many on each, and columns to bring that
// the rows before don't have already.
function joinProblems(answers, before, other) {
  const problems = [];
  const keys = answers.keys || [];
  const otherKeys = answers.other_keys || [];
  if (!keys.length || keys.length !== otherKeys.length) {
    problems.push('choose as many columns to match on each side');
  }
  keys.filter(column => !before.columns.includes(column))
    .forEach(column => problems.push('the rows before have no column ' + column));
  otherKeys.concat(answers.columns || []).filter(column => !other.columns.includes(column))
    .forEach(column => problems.push(answers.other + ' has no column ' + column));
  (answers.columns || []).filter(column => nameAmong(before.columns, column) !== undefined)
    .forEach(column => problems.push(column + ' is a column already: leave it out'));
  return problems;
}

// --- What a shape writes into the workbook ---------------------------------------------

// A name in an M list, in its quotes.
function mTextLiteral(name) {
  return '"' + String(name).replace(/"/g, '""') + '"';
}

// The value a Filter compares its column with, read as the column's values are: a number for a
// column of numbers, true or false for one of those, and text for any other. A column with no
// value known takes any of them, but text a query you open has in quotes stays text.
function comparedValue(shape, before) {
  const {column, value: answer} = shape.answers;
  const value = cellValue(answer || '');
  const known = before ? knownValues(before.rows, column) : [];
  const isColumnType = known.length ? known.every(each => typeof each === typeof value)
    : shape.quotedValue !== answer;
  return isColumnType ? value : (answer || '').trim();
}

// The text a slot's answer is written as in its step's template, by how the slot is asked.
// `stepBefore` is the M step before this one, and `before` its rows.
function slotText(asked, answer, stepBefore, before, shape) {
  if (asked === 'rows before') {
    return stepBefore;
  }
  if (asked === 'columns' || asked === 'other columns') {
    return '{' + (answer || []).map(mTextLiteral).join(', ') + '}';
  }
  if (asked === 'renames') {
    const pairs = Object.entries(renamesOfChosenColumns(shape.answers)).map(
      ([from, to]) => '{' + mTextLiteral(from) + ', ' + mTextLiteral(to) + '}');
    return '{' + pairs.join(', ') + '}';
  }
  if (asked === 'value') {
    const value = comparedValue(shape, before);
    return typeof value === 'string' ? mTextLiteral(value) : String(value);
  }
  if (asked === 'column' && !/^[A-Za-z_]\w*$/.test(answer || '')) {
    return '#' + mTextLiteral(answer || '');
  }
  return String(answer || '');
}

// A shape's step, written: its template with each slot's answer in its place, `stepBefore`
// the M step before it and `before` its rows.
function shapeWritten(shape, stepBefore, before) {
  const step = STEPS[shape.kind];
  let written = step.template;
  if (shape.kind === 'pick' && !Object.keys(renamesOfChosenColumns(shape.answers)).length) {
    written = BUILDER.select_columns;
  }
  step.slots.forEach(slot => {
    const filled = slotText(step.asks[slot][0], shape.answers[slot], stepBefore, before,
      shape);
    written = written.split('{' + slot + '}').join(filled);
  });
  return written;
}

// The name of a shape's M step in its Power Query, by its kind, numbered when it repeats.
function stepName(shape, used) {
  const names = {pick: 'Picked', filter: 'Filtered', group: 'Grouped', join: 'Joined',
    stack: 'Stacked'};
  const name = unusedName(names[shape.kind], used);
  used.add(name);
  return name;
}

// A formula as the workbook's file holds it: [@x] of Table t written t[[#This Row],[x]].
function formulaWithThisRowColumns(formula, table) {
  return formula.replace(/"(?:[^"]|"")*"|\[@\[([^\]]+)\]\]|\[@([^\]\[]+)\]/g,
    (whole, bracketed, plain) => whole.startsWith('"') ? whole
      : table + '[[#This Row],[' + (bracketed || plain) + ']]');
}

// Keep the name a query already has where possible. Never give two Tables the same name.
function unusedName(base, taken) {
  let name = base;
  for (let n = 2; nameAmong([...taken], name) !== undefined; n++) {
    name = base + '_' + n;
  }
  return name;
}

function workbookTable(name, table) {
  return {name, columns: table.columns.slice(), rows: table.rows,
    formulas: Object.create(null)};
}

// The Tables the drawing needs, including those read only in formulas.
function sourceTables() {
  const reads = new Set([sourceNamed(state.start).name]);
  for (const shape of state.shapes) {
    if (shape.answers.other) {
      reads.add(sourceNamed(shape.answers.other).name);
    }
    if (shape.kind === 'new_column') {
      formulaTables(formulaTokens(shape.answers.formula)).forEach(name => reads.add(name));
    }
  }
  return [...reads].map(name => workbookTable(name, pastedTable(name)));
}

// A New column goes on the current Table. A run of other steps makes one Power Query,
// ending at the next formula or at the start of another query in the original workbook.
function workbookPieces(finalName) {
  const along = rowsAlong();
  const tables = sourceTables();
  const queries = [];
  const taken = new Set(state.sources.map(source => source.name));
  if (state.keys) {
    taken.add(state.keys.name);
  }
  taken.add(finalName);
  const last = state.shapes.findLastIndex(shape => shape.kind !== 'new_column');
  let current = tables[0];
  let pending = [];
  state.shapes.forEach((shape, number) => {
    const after = along[number + 1];
    if (shape.kind === 'new_column') {
      current.formulas[shape.answers.name] = shape;
      current.columns = after.columns.slice();
      current.rows = after.rows;
      return;
    }
    pending.push(number);
    const next = state.shapes[number + 1];
    if (next && next.kind !== 'new_column' && !next.startsQuery) {
      return;
    }
    let name = finalName;
    if (number !== last) {
      const wanted = shape.queryName || finalName + '_' + (queries.length + 1);
      name = unusedName(wanted, taken);
    }
    taken.add(name);
    queries.push(queryOf(current.name, pending, name, along));
    current = workbookTable(name, after);
    if (!shape.queryOnly || !next?.readsQuery) {
      tables.push(current);
    }
    pending = [];
  });
  keepExcelSettings(tables);
  // The page worked these Tables' rows out, so the Workbook check never takes them for Excel's.
  const pageRowsLines = tables.filter(table => queries.some(query => query.name === table.name))
    .map(table => BUILDER.page_rows_label + table.name);
  return {tables, queries, pageRowsLines};
}

// A Table reference reads the loaded rows and their formulas. A query reference reads
// the query itself, before those formulas. Both can have exactly the same name.
function queryOf(from, numbers, name, along) {
  const shapes = numbers.map(number => state.shapes[number]);
  const lines = [];
  const others = [...new Set(shapes.map(shape => shape.answers.other).filter(Boolean))];
  let before = from;
  if (!shapes[0].readsQuery) {
    before = unusedName('Source', new Set(others));
    lines.push('    ' + before + ' = ' + currentWorkbook(from));
  }
  others.forEach(other => lines.push('    ' + other + ' = ' + currentWorkbook(other)));
  const used = new Set([before].concat(others));
  shapes.forEach((shape, at) => {
    const written = shapeWritten(shape, before, along[inputNumber(numbers[at])]);
    before = stepName(shape, used);
    lines.push('    ' + before + ' = ' + written);
  });
  return {name: name, m: 'let\n' + lines.join(',\n') + '\nin\n    ' + before};
}

// M that reads the workbook's Table `name`.
function currentWorkbook(name) {
  return 'Excel.CurrentWorkbook(){[Name=' + mTextLiteral(name) + ']}[Content]';
}

// --- The workbook's file ---------------------------------------------------------------

// The names the Office file format gives its parts' kinds: names inside the file, never
// loaded. Each is written in two pieces only so the page holds no web address.
const OFFICE = 'http:' + '//schemas.openxmlformats.org/';
const SHEET_NAMES = OFFICE + 'spreadsheetml/2006/main';
const LINK_NAMES = OFFICE + 'officeDocument/2006/relationships';
const PART_LINKS = OFFICE + 'package/2006/relationships';
const PART_TYPES = OFFICE + 'package/2006/content-types';
const XML_START = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n';

// Text made safe inside the workbook's XML.
function xmlText(value) {
  return escapeHtml(String(value));
}

// A sheet's column letters for column `number`, counting from 1: A, B, ... Z, AA.
function columnLetters(number) {
  let letters = '';
  for (let left = number; left > 0; left = Math.floor((left - 1) / 26)) {
    letters = String.fromCharCode(65 + (left - 1) % 26) + letters;
  }
  return letters;
}

// One cell's XML: a formula, a number, true or false, text, or nothing, as for a value the
// preview can't work out.
function cellXml(where, value, formula) {
  if (formula) {
    return '<c r="' + where + '"><f>' + xmlText(formula) + '</f></c>';
  }
  if (value === null || value === undefined || value === UNWORKED
      || (typeof value === 'number' && !Number.isFinite(value))) {
    return '';
  }
  if (typeof value === 'number') {
    return '<c r="' + where + '"><v>' + value + '</v></c>';
  }
  if (typeof value === 'boolean') {
    return '<c r="' + where + '" t="b"><v>' + (value ? 1 : 0) + '</v></c>';
  }
  return '<c r="' + where + '" t="inlineStr"><is><t xml:space="preserve">' + xmlText(value)
    + '</t></is></c>';
}

// A sheet's XML: each row of `cells`, a list of [value, formula] for each column, and the
// Table on it, if any.
function sheetXml(cells, hasTable) {
  const rows = cells.map((row, number) => '<row r="' + (number + 1) + '">'
    + row.map(([value, formula], column) => cellXml(columnLetters(column + 1) + (number + 1),
      value, formula)).join('') + '</row>');
  const table = hasTable ? '<tableParts count="1"><tablePart r:id="rId1"/></tableParts>' : '';
  return XML_START + '<worksheet xmlns="' + SHEET_NAMES + '" xmlns:r="' + LINK_NAMES + '">'
    + '<sheetData>' + rows.join('') + '</sheetData>' + table + '</worksheet>';
}

// A Table's cells: its headers, then each row, a formula column's cell holding its formula.
function tableCells(table) {
  const rows = table.rows.length ? table.rows : [{}];
  const headers = table.columns.map(column => [column, null]);
  const cells = rows.map((row, at) => table.columns.map(column => {
    const shape = table.formulas[column];
    if (shape?.typedOver?.has(at)) {
      return [shape.typedOver.get(at), null];
    }
    return [row[column], shape ? formulaWithThisRowColumns(shape.answers.formula, table.name)
      : null];
  }));
  if (table.totals) {
    cells.push(table.columns.map(column => {
      const total = table.totals.get(column)?.cell;
      return [total?.value, total?.formula];
    }));
  }
  return [headers, ...cells];
}

// A Table's own XML part: its name, where it is on its sheet, its `rows` under its headers,
// and its columns.
function tableXml(table, number, rows) {
  const where = 'A1:' + columnLetters(table.columns.length) + (rows + 1);
  const filter = table.totals ? 'A1:' + columnLetters(table.columns.length) + rows : where;
  const count = table.totals ? ' totalsRowCount="1"' : '';
  const columns = table.columns.map((column, at) => {
    const formula = table.formulas[column]?.answers.formula;
    const calculated = formula ? '<calculatedColumnFormula>'
      + xmlText(formulaWithThisRowColumns(formula, table.name))
      + '</calculatedColumnFormula>' : '';
    const total = table.totals?.get(column);
    const label = total?.label ? ' totalsRowLabel="' + xmlText(total.label) + '"' : '';
    const operation = total?.operation ? ' totalsRowFunction="' + xmlText(total.operation)
      + '"' : '';
    const custom = total?.formula ? '<totalsRowFormula>' + xmlText(total.formula)
      + '</totalsRowFormula>' : '';
    return '<tableColumn id="' + (at + 1) + '" name="' + xmlText(column) + '"'
      + label + operation + '>' + calculated + custom + '</tableColumn>';
  });
  return XML_START + '<table xmlns="' + SHEET_NAMES + '" id="' + number + '" name="'
    + xmlText(table.name) + '" displayName="' + xmlText(table.name) + '" ref="' + where + '"'
    + count + '><autoFilter ref="' + filter + '"/><tableColumns count="' + columns.length + '">'
    + columns.join('') + '</tableColumns><tableStyleInfo name="TableStyleMedium2" '
    + 'showFirstColumn="0" showLastColumn="0" showRowStripes="1" showColumnStripes="0"/>'
    + '</table>';
}

// A part linking to others: each [id, kind, target].
function linksXml(links) {
  return XML_START + '<Relationships xmlns="' + PART_LINKS + '">' + links.map(
    ([id, kind, target]) => '<Relationship Id="' + id + '" Type="' + LINK_NAMES + '/' + kind
      + '" Target="' + target + '"/>').join('') + '</Relationships>';
}

// Each part of the workbook's file, by its path in the zip: a sheet with a Table for each
// table, and, when there is a Power Query, a Power Query sheet holding each one's M below
// "Query <its name>:", which the conversion reads as Excel's own queries, and a line for each
// Table whose rows the page worked out, which the Workbook check reads.
function workbookFiles(pieces) {
  const files = {};
  const sheets = [];
  const types = [];
  pieces.tables.forEach((table, at) => {
    const number = at + 1;
    const cells = tableCells(table);
    files['xl/worksheets/sheet' + number + '.xml'] = sheetXml(cells, true);
    files['xl/worksheets/_rels/sheet' + number + '.xml.rels'] = linksXml(
      [['rId1', 'table', '../tables/table' + number + '.xml']]);
    files['xl/tables/table' + number + '.xml'] = tableXml(table, number, cells.length - 1);
    sheets.push(table.name);
    types.push(['/xl/tables/table' + number + '.xml', 'table']);
  });
  if (pieces.queries.length) {
    const cells = [];
    pieces.queries.forEach(query => {
      cells.push([['Query ' + query.name + ':', null]], [[query.m, null]], []);
    });
    pieces.pageRowsLines.forEach(line => cells.push([[line, null]]));
    files['xl/worksheets/sheet' + (sheets.length + 1) + '.xml'] = sheetXml(cells, false);
    sheets.push('Power Query');
  }
  sheets.forEach((name, at) => types.push(['/xl/worksheets/sheet' + (at + 1) + '.xml',
    'worksheet']));
  files['xl/workbook.xml'] = XML_START + '<workbook xmlns="' + SHEET_NAMES + '" xmlns:r="'
    + LINK_NAMES + '"><sheets>' + sheets.map((name, at) => '<sheet name="' + xmlText(name)
      + '" sheetId="' + (at + 1) + '" r:id="rId' + (at + 1) + '"/>').join('')
    + '</sheets></workbook>';
  files['xl/_rels/workbook.xml.rels'] = linksXml(sheets.map((name, at) => ['rId' + (at + 1),
    'worksheet', 'worksheets/sheet' + (at + 1) + '.xml']));
  files['_rels/.rels'] = linksXml([['rId1', 'officeDocument', 'xl/workbook.xml']]);
  files['[Content_Types].xml'] = contentTypesXml(types);
  return files;
}

// The workbook's list of what kind of content each part holds.
function contentTypesXml(types) {
  const office = 'application/vnd.openxmlformats-officedocument.spreadsheetml.';
  const overrides = [['/xl/workbook.xml', 'sheet.main']].concat(types).map(
    ([part, kind]) => '<Override PartName="' + part + '" ContentType="' + office + kind
      + '+xml"/>');
  return XML_START + '<Types xmlns="' + PART_TYPES + '">'
    + '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
    + 'relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
    + overrides.join('') + '</Types>';
}

// The CRC-32 of some bytes, which a zip holds for each file.
function crc32(bytes) {
  let crc = -1;
  for (let at = 0; at < bytes.length; at++) {
    crc ^= bytes[at];
    for (let bit = 0; bit < 8; bit++) {
      crc = (crc >>> 1) ^ (0xEDB88320 & -(crc & 1));
    }
  }
  return (crc ^ -1) >>> 0;
}

// Numbers written as a zip writes them: each [value, how many bytes], low byte first.
function zipNumbers(numbers) {
  const bytes = [];
  numbers.forEach(([value, size]) => {
    for (let at = 0; at < size; at++) {
      bytes.push((value >>> (8 * at)) & 255);
    }
  });
  return bytes;
}

// A zip of `files`, each path's text, stored as it is: what an .xlsx file is.
function zipped(files) {
  const encoder = new TextEncoder();
  const chunks = [];
  const directory = [];
  let offset = 0;
  Object.entries(files).forEach(([path, content]) => {
    const name = encoder.encode(path);
    const data = encoder.encode(content);
    const crc = crc32(data);
    // Version 2.0, UTF-8 names, stored, at 1980-01-01 00:00.
    const shared = [[20, 2], [0x0800, 2], [0, 2], [0, 2], [0x21, 2], [crc, 4],
      [data.length, 4], [data.length, 4], [name.length, 2], [0, 2]];
    const local = zipNumbers([[0x04034b50, 4]].concat(shared));
    chunks.push(Uint8Array.from(local), name, data);
    directory.push(Uint8Array.from(zipNumbers([[0x02014b50, 4], [20, 2]].concat(shared,
      [[0, 2], [0, 2], [0, 2], [0, 4], [offset, 4]]))), name);
    offset += local.length + name.length + data.length;
  });
  const size = directory.reduce((sum, chunk) => sum + chunk.length, 0);
  const count = Object.keys(files).length;
  const end = Uint8Array.from(zipNumbers([[0x06054b50, 4], [0, 2], [0, 2], [count, 2],
    [count, 2], [size, 4], [offset, 4], [0, 2]]));
  return new Blob(chunks.concat(directory, [end]),
    {type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'});
}

// --- The page --------------------------------------------------------------------------

// An element of the page: its tag, its attributes, and what it holds, each text or an
// element.
function element(tag, attributes, ...children) {
  const made = document.createElement(tag);
  Object.entries(attributes || {}).forEach(([name, value]) => made.setAttribute(name, value));
  children.flat().forEach(child => made.append(child));
  return made;
}

// Say something under the save button, or nothing.
function say(words) {
  document.getElementById('message').textContent = words;
}

// A value as a cell of the page shows it: NULL for nothing, and a number to 12 digits, so a
// sum such as 0.1 + 0.2 shows as 0.3.
function shownValue(value) {
  if (value === null) {
    return 'NULL';
  }
  if (typeof value === 'number') {
    return String(Number(value.toPrecision(12)));
  }
  return String(value);
}

// The rows of a table, as a table of the page, each column's type under its name.
function rowsShown(table) {
  const header = element('tr', {}, table.columns.map(column => element('th', {}, column,
    element('small', {}, columnType(table.rows, column)))));
  const rows = table.rows.slice(0, ROWS_SHOWN).map(row => element('tr', {},
    table.columns.map(column => element('td', {}, shownValue(row[column])))));
  const count = table.rows.length + (table.rows.length === 1 ? ' row' : ' rows');
  return [element('p', {class: 'muted'}, count), element('table', {class: 'rows'}, header,
    rows)];
}

// The tables you've pasted: each one's name, its rows, its columns' types, and what its first
// line still needs.
function showSources() {
  const place = document.getElementById('sources');
  place.replaceChildren();
  state.sources.forEach(source => {
    const name = element('input', {value: source.name, size: 20,
      'aria-label': 'The table\'s name'});
    const csv = element('textarea', {'aria-label': 'Its rows, as CSV or copied from Excel'});
    csv.value = source.csv;
    const types = element('div', {class: 'types'});
    const needs = element('div', {class: 'types'});
    const showTypes = () => {
      const table = sourceTable(source);
      types.textContent = table.columns.map(column => column + ': '
        + columnType(table.rows, column)).join(', ');
      needs.replaceChildren(...headerProblems(source).map(problem => element('p',
        {class: 'problem'}, 'Still needs: ' + problem)));
    };
    name.addEventListener('change', () => renameSource(source, name.value.trim()));
    csv.addEventListener('input', () => {
      source.csv = csv.value;
      source.edited = true;
      showTypes();
      redraw();
    });
    showTypes();
    place.append(element('div', {class: 'source'}, name, csv, types, needs));
  });
  const start = document.getElementById('start');
  start.replaceChildren(...state.sources.map(source => element('option', {}, source.name)));
  start.value = state.start;
}

// Rename a pasted table, and every shape that reads it.
function renameSource(source, name) {
  if (name === source.name) {
    return;
  }
  if (!isPlainName(name)
      || state.sources.some(each => each !== source && sameName(each.name, name))) {
    say('A table\'s name must be letters, digits and _, and not another table\'s name.');
    showSources();
    return;
  }
  if (state.start === source.name) {
    state.start = name;
  }
  state.shapes.filter(shape => shape.answers.other === source.name).forEach(shape => {
    shape.answers.other = name;
  });
  source.name = name;
  say('');
  showSources();
  redraw();
}

// The words a shape's box says under its name.
function shapeSummary(shape) {
  const answers = shape.answers;
  const summaries = {
    pick: () => 'keep ' + (answers.columns || []).join(', '),
    new_column: () => (answers.name || '') + ' = ' + (answers.formula || ''),
    filter: () => [answers.column, answers.comparison, answers.value].join(' '),
    group: () => 'by ' + (answers.keys || []).join(', '),
    join: () => (answers.kind || '') + ' ' + (answers.other || ''),
    stack: () => 'with ' + (answers.other || ''),
  };
  return summaries[shape.kind]();
}

// The drawing's boxes and arrows, and the SVG of them.
function drawingSvg(along) {
  const boxes = [{id: 'box-start', kind: 'table',
    lines: [state.start, 'the table you start from', rowCount(along[0])], x: 20, y: 20}];
  const arrows = [];
  // Formulas added to a loaded Table sit below the query that reads its rows directly.
  const below = new Set();
  state.shapes.forEach((shape, number) => {
    const input = inputNumber(number);
    for (let at = input; at >= 0 && at < number; at++) {
      below.add(at);
    }
  });
  state.shapes.forEach((shape, number) => {
    const x = 20 + (number + 1) * (BOX_WIDTH + GAP);
    const y = below.has(number) ? 20 + BOX_HEIGHT + GAP : 20;
    const last = number === state.shapes.length - 1
      || (below.has(number) && !below.has(number + 1));
    const input = inputNumber(number);
    const before = along[input];
    const problems = before ? shapeProblems(shape, before)
      : ['what comes before it put right first'];
    let counted = rowCount(along[number + 1]);
    if (problems.length) {
      counted = 'still needs: ' + problems[0];
    }
    const label = STEPS[shape.kind].label + (shape.queryName ? ' ' + shape.queryName : '');
    boxes.push({id: 'box-' + number, kind: last ? 'output' : 'derived',
      lines: [label, shapeSummary(shape), counted], x, y});
    if (input >= 0) {
      arrows.push([input ? 'box-' + (input - 1) : 'box-start', 'box-' + number, '']);
    }
    if (shape.answers.other) {
      boxes.push({id: 'side-' + number, kind: 'table', lines: [shape.answers.other,
        shape.kind === 'join' ? 'joined in' : 'stacked in'], x: x, y: 20 + BOX_HEIGHT + GAP});
      arrows.push(['side-' + number, 'box-' + number, 'from-below']);
    }
  });
  return drawnBoxes(boxes, arrows);
}

// The same boxes, arrows and mouse controls for editable steps and read-only drawings.
function drawnBoxes(boxes, arrows) {
  const byId = indexBy(boxes, box => box.id);
  const paths = arrows.map(([from, to, kind]) => arrowPath(byId[from], byId[to], kind));
  const width = Math.max(...boxes.map(box => box.x)) + BOX_WIDTH + 20;
  const height = Math.max(...boxes.map(box => box.y)) + BOX_HEIGHT + 20;
  const svg = '<svg viewBox="0 0 ' + width + ' ' + height + '">' + paths.join('')
    + boxes.map(boxSvg).join('') + '</svg>';
  return {svg: svg, visible: {boxes: boxes.map(box => ({id: box.id, group: box.id})),
    arrows: arrows.map(([from, to]) => [from, to])}};
}

// How many rows a place of the drawing has, in words.
function rowCount(table) {
  if (!table) {
    return '';
  }
  return table.rows.length + (table.rows.length === 1 ? ' row' : ' rows');
}

// One box's SVG, as the lineage pages draw theirs: its rectangle, its name in bold, and its
// lines.
function boxSvg(box) {
  const lines = box.lines.map((line, number) => '<text x="8" y="' + (17 + number * LINE_HEIGHT)
    + '"' + (number ? '' : ' class="l"') + '>' + escapeHtml(shortened(String(line),
      number ? 30 : 26)) + '</text>');
  return '<g class="n ' + box.kind + '" id="' + box.id + '" tabindex="0" role="button" '
    + 'data-parts="" transform="translate(' + box.x + ',' + box.y + ')"><rect width="'
    + BOX_WIDTH + '" height="' + BOX_HEIGHT + '" rx="4"/>' + lines.join('') + '<title>'
    + escapeHtml(box.lines.join(': ')) + '</title></g>';
}

// An arrow from one box to the next: from its right side, or, for a table coming in from
// below, from its top.
function arrowPath(from, to, kind) {
  if (kind === 'from-below') {
    const x = from.x + BOX_WIDTH / 2;
    return '<path class="e from-below" data-a="' + from.id + '" data-b="' + to.id + '" d="M'
      + x + ',' + from.y + ' L' + x + ',' + (to.y + BOX_HEIGHT) + '"/>';
  }
  const y = from.y + BOX_HEIGHT / 2;
  return '<path class="e" data-a="' + from.id + '" data-b="' + to.id + '" d="M'
    + (from.x + BOX_WIDTH) + ',' + y + ' L' + to.x + ',' + (to.y + BOX_HEIGHT / 2) + '"/>';
}

// Draw the shapes again, after any change, and show the open shape's rows again.
function redraw() {
  const along = readOnlyDrawing ? [] : rowsAlong();
  const drawn = readOnlyDrawing ? readOnlyDrawing.drawn : drawingSvg(along);
  const place = document.getElementById('drawing');
  place.innerHTML = drawn.svg;
  addMouseHandlers(place.querySelector('svg'), drawn.visible);
  showChosenRows(along);
}

// The rows of the box whose panel is open, below its questions.
function showChosenRows(along) {
  const place = document.getElementById('chosen-rows');
  if (!place || state.chosen === null) {
    return;
  }
  place.replaceChildren();
  const before = along[inputNumber(state.chosen)];
  const table = along[state.chosen + 1];
  const shape = state.shapes[state.chosen];
  if (shape.readsQuery && inputNumber(state.chosen) < 0) {
    place.append(element('p', {class: 'problem'}, 'This step needs the missing query '
      + shape.readsQuery + '. Reopen the workbook to restore it.'));
  } else if (shape.readsQuery) {
    place.append(element('p', {}, 'This step reads the query ' + shape.readsQuery
      + ' before any formulas on its Table.'));
  }
  if (shape.typedOver?.size) {
    place.append(element('p', {}, 'Values typed over this formula stay in data rows '
      + [...shape.typedOver.keys()].map(at => at + 1).join(', ') + '.'));
  }
  const problems = before ? shapeProblems(state.shapes[state.chosen], before) : [];
  problems.forEach(problem => place.append(element('p', {class: 'problem'},
    'Still needs: ' + problem)));
  if (table) {
    place.append(element('h3', {}, 'The rows here'), ...rowsShown(table),
      element('h3', {}, 'What it writes into the workbook'),
      element('pre', {}, writtenInWorkbook(state.chosen)));
  }
}

// What shape `number` writes into the workbook, as text: its formula, or its M step.
function writtenInWorkbook(number) {
  const shape = state.shapes[number];
  const before = rowsAlong()[inputNumber(number)];
  if (STEPS[shape.kind].writes === 'formula column') {
    return shapeWritten(shape, '', before);
  }
  return shapeWritten(shape, 'the rows before', before);
}

// The panel of a box: a pasted table's rows, or a shape's questions and its rows.
function showChosen(box) {
  const place = document.getElementById('panel-box');
  state.chosen = null;
  if (!box) {
    return;
  }
  if (readOnlyDrawing) {
    showDrawingCode(place, readOnlyDrawing.shapes.get(box.id));
    return;
  }
  if (box.id === 'box-start' || box.id.startsWith('side-')) {
    const name = box.id === 'box-start' ? state.start
      : state.shapes[Number(box.id.slice('side-'.length))].answers.other;
    const table = pastedTable(name) || {columns: [], rows: []};
    place.replaceChildren(element('h2', {}, name), ...rowsShown(table));
    return;
  }
  state.chosen = Number(box.id.slice('box-'.length));
  const shape = state.shapes[state.chosen];
  const remove = element('button', {type: 'button'}, 'Take this shape out');
  remove.addEventListener('click', () => removeShape(state.chosen));
  place.replaceChildren(element('h2', {}, STEPS[shape.kind].label),
    questions(shape, rowsAlong()[inputNumber(state.chosen)]), remove,
    element('div', {id: 'chosen-rows'}));
  showChosenRows(rowsAlong());
}

// Take shape `number` out of the drawing.
function removeShape(number) {
  state.shapes.splice(number, 1);
  state.chosen = null;
  document.getElementById('panel').querySelector('.close').click();
  redraw();
}

// A shape's questions: one for each slot its step asks, each answer kept as it changes.
function questions(shape, before) {
  const step = STEPS[shape.kind];
  const columns = before ? before.columns : [];
  const fields = step.slots.filter(slot => step.asks[slot][0] !== 'rows before').map(slot => {
    const [asked, words] = step.asks[slot];
    const answer = () => shape.answers[slot];
    // A choice may change the questions after it, such as the other table's columns, so
    // they are asked again; typing in a field keeps its place.
    const keep = value => {
      shape.answers[slot] = value;
      redraw();
      if (!['name', 'value', 'formula', 'renames'].includes(asked)) {
        showChosen(document.getElementById('box-' + state.chosen));
      }
    };
    return element('div', {class: 'ask-field'}, element('span', {class: 'ask'}, words),
      question(asked, answer, keep, columns, shape));
  });
  return element('div', {}, fields);
}

// One question's field, by how its slot is asked.
function question(asked, answer, keep, columns, shape) {
  const other = () => (pastedTable(shape.answers.other) || {columns: []}).columns;
  if (asked === 'columns') {
    return checkboxes(columns, answer() || [], keep);
  }
  if (asked === 'other columns') {
    return checkboxes(other(), answer() || [], keep);
  }
  if (asked === 'renames') {
    return renameFields(shape, answer, keep);
  }
  const choices = {
    'column': columns,
    'other table': state.sources.map(source => source.name),
    'comparison': BUILDER.comparisons,
    'aggregate': BUILDER.aggregates,
    'join kind': BUILDER.join_kinds,
  };
  if (choices[asked]) {
    return choiceField(asked, choices[asked], answer(), keep);
  }
  const field = element('input', {type: 'text'});
  field.value = answer() || '';
  if (asked === 'formula') {
    field.setAttribute('list', 'functions');
  }
  field.addEventListener('input', () => keep(field.value));
  if (asked !== 'formula') {
    return field;
  }
  const functions = element('datalist', {id: 'functions'},
    BUILDER.functions.map(name => element('option', {value: name + '('})));
  const note = element('p', {class: 'muted'}, 'The functions the conversion reads: '
    + BUILDER.functions.join(', ') + '. The date codes TEXT takes: '
    + BUILDER.date_letters.join(', ') + '. A value the preview can\'t work out shows '
    + UNWORKED + '. Check the formula when you convert the workbook with the Toolbox.');
  return element('div', {}, field, functions, note);
}

// A drop-down of `choices`, the answer chosen; a join kind says what it keeps.
function choiceField(asked, choices, chosen, keep) {
  const field = element('select', {}, choices.map(choice => {
    const words = asked === 'join kind' ? choice + ': ' + BUILDER.join_kind_words[choice]
      : choice;
    return element('option', {value: choice}, words);
  }));
  field.value = chosen || '';
  field.addEventListener('change', () => keep(field.value));
  return field;
}

// A checkbox for each of `columns`, the answer the ones ticked, in the order ticked.
function checkboxes(columns, ticked, keep) {
  const chosen = ticked.slice();
  return element('div', {class: 'choices'}, columns.map(column => {
    const box = element('input', {type: 'checkbox'});
    box.checked = chosen.includes(column);
    box.addEventListener('change', () => {
      const at = chosen.indexOf(column);
      if (box.checked && at < 0) {
        chosen.push(column);
      }
      if (!box.checked && at >= 0) {
        chosen.splice(at, 1);
      }
      keep(chosen.slice());
    });
    return element('label', {}, box, ' ' + column);
  }));
}

// A field for each column a Pick keeps, its new name, blank to keep its name.
function renameFields(shape, answer, keep) {
  const place = element('div', {});
  const renames = Object.assign({}, answer() || {});
  (shape.answers.columns || []).forEach(column => {
    const field = element('input', {type: 'text', placeholder: column});
    field.value = renames[column] || '';
    field.addEventListener('input', () => {
      if (field.value.trim()) {
        renames[column] = field.value.trim();
      } else {
        delete renames[column];
      }
      keep(Object.assign({}, renames));
    });
    place.append(element('label', {}, column + ' as ', field));
  });
  return place;
}

// A new shape's first answers: the first of each choice, and the first columns.
function firstAnswers(kind, before) {
  const columns = before ? before.columns : [];
  const others = state.sources.map(source => source.name).filter(name => name !== state.start);
  const answers = {
    pick: {columns: columns.slice(), renames: {}},
    new_column: {name: 'new_column', formula: ''},
    filter: {column: columns[0], comparison: BUILDER.comparisons[0], value: ''},
    group: {keys: columns.slice(0, 1), name: 'total', aggregate: BUILDER.aggregates[0],
      column: columns[columns.length - 1]},
    join: {other: others[0] || state.start, keys: [], other_keys: [],
      kind: BUILDER.join_kinds[0], columns: []},
    stack: {other: state.start},
  };
  return answers[kind];
}

// Add a shape of `kind` at the end, and open its panel.
function addShape(kind) {
  const along = rowsAlong();
  const before = along[along.length - 1];
  state.shapes.push({kind: kind, answers: firstAnswers(kind, before)});
  redraw();
  const box = document.getElementById('box-' + (state.shapes.length - 1));
  box.dispatchEvent(new MouseEvent('click', {bubbles: true}));
}

// Save the drawing as a Formula workbook, if every shape is complete.
function saveWorkbook() {
  const along = rowsAlong();
  const finalName = document.getElementById('final-name').value.trim();
  const incomplete = state.shapes.findIndex((shape, number) => !along[number + 1]);
  if (!state.shapes.length) {
    say('Add a shape first: there is nothing to save yet.');
    return;
  }
  if (!along[0]) {
    say('The table ' + state.start + ' still needs a change to its column names: the line '
      + 'under the box you paste its rows into says which.');
    return;
  }
  if (incomplete >= 0) {
    say('Shape ' + (incomplete + 1) + ', ' + STEPS[state.shapes[incomplete].kind].label
      + ', still needs something: click it to see what.');
    return;
  }
  if (!isPlainName(finalName) || sourceNamed(finalName)) {
    say('The name of the table you save must be letters, digits and _, and not a pasted '
      + 'table\'s name.');
    return;
  }
  let workbook;
  try {
    workbook = zipped(workbookFiles(workbookPieces(finalName)));
  } catch (error) {
    say(error.message);
    return;
  }
  const link = element('a', {download: finalName + '.xlsx'});
  link.href = URL.createObjectURL(workbook);
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  say('Saved ' + finalName + '.xlsx. Convert it with the Toolbox, as any Formula workbook.');
}

// Start the page: read what it offers, show the sample tables, and answer each control.
function startBuilder() {
  BUILDER = JSON.parse(document.getElementById('builder').textContent);
  STEPS = indexBy(BUILDER.steps, step => step.kind);
  state.sources = BUILDER.samples.map(sample => ({name: sample.name, csv: sample.csv}));
  state.start = state.sources[0].name;
  showSources();
  document.getElementById('add-source').addEventListener('click', () => {
    let number = state.sources.length + 1;
    while (sourceNamed('table_' + number)) {
      number++;
    }
    state.sources.push({name: 'table_' + number, csv: 'column_a,column_b\n'});
    showSources();
  });
  document.getElementById('start').addEventListener('change', event => {
    state.start = event.target.value;
    redraw();
  });
  document.getElementById('new-shape').append(...BUILDER.steps.map(step => {
    const button = element('button', {type: 'button'}, step.label);
    button.addEventListener('click', () => addShape(step.kind));
    return button;
  }));
  document.getElementById('save').addEventListener('click', saveWorkbook);
  document.getElementById('open-file').addEventListener('change', openFile);
  document.getElementById('back').addEventListener('click', () => showFile(null, ''));
  const drawing = document.getElementById('drawing');
  redraw();
  addPanelHandlers(drawing);
  drawing.addEventListener('boxchosen', event => showChosen(event.detail));
}

if (typeof document !== 'undefined') {
  startBuilder();
}
"""
