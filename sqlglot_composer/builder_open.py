"""How the builder opens a file from disk (Toolbox 9, ticket 21, ADR 0019).

The page holds this script before builder_page.SCRIPT. A drawing gives the page boxes and
arrows only. A Formula workbook gives the same sources and shapes a person can edit, preview
and save from scratch. Only the page's own steps can be read back as editable shapes.
"""

SCRIPT = r"""
// --- Open a file without losing the current work on a failed read -----------------------

async function openFile(event) {
  const picker = event.target;
  const file = picker.files[0];
  if (!file) {
    return;
  }
  picker.disabled = true;
  try {
    if (/\.json$/i.test(file.name)) {
      const drawing = tableDrawing(JSON.parse(await file.text()));
      showFile(drawing, drawing.table + ' is read-only. Click a shape to see its code.');
    } else if (/\.xlsx$/i.test(file.name)) {
      const workbook = await readWorkbook(await file.arrayBuffer());
      showWorkbook(workbook);
      showFile(null, 'Opened ' + file.name + '. Click a shape to edit it. '
        + 'Saving builds a new workbook from these steps and the Tables they use. '
        + 'It leaves out formatting, notes and unused sheets. Keep the original. '
        + workbook.notice);
    } else {
      throw new Error('Choose a Formula workbook (.xlsx) or a drawing (.drawing.json).');
    }
  } catch (error) {
    const reason = error instanceof SyntaxError || error instanceof TypeError
      || error instanceof RangeError ? 'Check that the file is complete.' : error.message;
    document.getElementById('opened').textContent = 'Could not open ' + file.name + '. '
      + reason + ' Your work is still here.';
  } finally {
    picker.value = '';
    picker.disabled = false;
  }
}

function showFile(drawing, message) {
  document.querySelector('#panel .close').click();
  readOnlyDrawing = drawing;
  document.getElementById('editor').hidden = !!drawing;
  document.getElementById('back').hidden = !drawing;
  document.getElementById('opened').textContent = message;
  redraw();
  if (drawing) {
    const output = document.getElementById(drawing.first);
    output.dispatchEvent(new MouseEvent('click', {bubbles: true}));
  }
}

// --- A Saved table's drawing, with the code of the chosen shape beside it ----------------

// Only the page's own ids and box kinds go into the SVG markup. A shape's name, its code
// and the names of the tables it reads are text, even if they look like HTML.
function tableDrawing(file) {
  const invalid = new Error('Choose a table’s .drawing.json file from the Toolbox.');
  if (!file || typeof file.table !== 'string' || !Array.isArray(file.shapes)
      || !file.shapes.length || !Array.isArray(file.arrows)) {
    throw invalid;
  }
  const boxes = new Map();
  const shapes = new Map();
  let first = 'shape-0';
  file.shapes.forEach((shape, index) => {
    if (typeof shape.id !== 'string' || boxes.has(shape.id) || typeof shape.name !== 'string'
        || typeof shape.code !== 'string' || !BUILDER.box_kinds.includes(shape.kind)
        || (shape.sources !== undefined && (!Array.isArray(shape.sources)
          || !shape.sources.every(source => typeof source === 'string')))
        || (shape.write !== undefined && typeof shape.write !== 'string')) {
      throw invalid;
    }
    const id = 'shape-' + index;
    boxes.set(shape.id, {id, kind: shape.kind, lines: [shape.name, shape.kind], before: []});
    shapes.set(id, shape);
    if (shape.kind === 'output') {
      first = id;
    }
  });
  const arrows = file.arrows.map(arrow => {
    const from = boxes.get(arrow.from);
    const to = boxes.get(arrow.to);
    if (!from || !to) {
      throw invalid;
    }
    to.before.push(from.id);
    return [from.id, to.id];
  });
  const byId = indexBy([...boxes.values()], box => box.id);
  const columns = columnNumbers(Object.keys(byId), id => byId[id].before);
  const filled = [];
  boxes.forEach(box => {
    const column = columns[box.id];
    // Lineage can draw a loop. A table's steps have to start from sources.
    if (box.before.some(source => columns[source] >= column)) {
      throw invalid;
    }
    const row = filled[column] || 0;
    box.x = 20 + column * (BOX_WIDTH + GAP);
    box.y = 20 + row * (BOX_HEIGHT + GAP);
    filled[column] = row + 1;
  });
  return {table: file.table, shapes, first, drawn: drawnBoxes([...boxes.values()], arrows)};
}

function showDrawingCode(place, shape) {
  place.replaceChildren(element('h2', {}, shape.name), element('p', {}, 'Read-only'));
  if (shape.write) {
    place.append(element('p', {}, shape.write));
  }
  if (shape.sources && shape.sources.length) {
    place.append(element('p', {}, 'Reads ' + shape.sources.join(', ')));
  }
  if (shape.code) {
    place.append(element('h3', {}, 'Code'), element('pre', {}, shape.code));
  } else {
    place.append(element('p', {}, 'A source table. Click a step to see its code.'));
  }
}

// --- The parts of an .xlsx file, from the directory at the end of its zip ----------------

function workbookParts(buffer) {
  const data = new DataView(buffer);
  const short = at => data.getUint16(at, true);
  const word = at => data.getUint32(at, true);
  const invalid = new Error('Choose an unencrypted Excel workbook saved as .xlsx.');
  let end = buffer.byteLength - 22;
  while (end >= 0 && word(end) !== 0x06054b50) {
    end--;
  }
  if (end < 0) {
    throw invalid;
  }
  const parts = new Map();
  let at = word(end + 16);
  for (let left = short(end + 10); left > 0; left--) {
    if (word(at) !== 0x02014b50 || (short(at + 8) & 1)) {
      throw invalid;
    }
    const name = new TextDecoder().decode(new Uint8Array(buffer, at + 46, short(at + 28)));
    const local = word(at + 42);
    if (word(local) !== 0x04034b50 || parts.has(name)) {
      throw invalid;
    }
    const start = local + 30 + short(local + 26) + short(local + 28);
    parts.set(name, {bytes: new Uint8Array(buffer, start, word(at + 20)),
      method: short(at + 10), size: word(at + 24), checksum: word(at + 16)});
    at += 46 + short(at + 28) + short(at + 30) + short(at + 32);
  }
  return parts;
}

async function readXml(parts, path) {
  const part = parts.get(path);
  const invalid = new Error('Check ' + path + ' in the workbook or save it again in Excel.');
  if (!part) {
    throw invalid;
  }
  let bytes = part.bytes;
  if (part.method === 8) {
    if (typeof DecompressionStream === 'undefined') {
      throw new Error('Open this page in a browser that can unzip Excel files.');
    }
    const unzip = new DecompressionStream('deflate-raw');
    const stream = new Blob([bytes]).stream().pipeThrough(unzip);
    bytes = new Uint8Array(await new Response(stream).arrayBuffer());
  } else if (part.method !== 0) {
    throw new Error('Save the workbook as a standard .xlsx file in Excel.');
  }
  if (bytes.length !== part.size || crc32(bytes) !== part.checksum) {
    throw invalid;
  }
  const text = new TextDecoder().decode(bytes);
  // Excel parts have no document type or entity declarations.
  if (/<!\s*(DOCTYPE|ENTITY)\b/i.test(text)) {
    throw invalid;
  }
  const xml = new DOMParser().parseFromString(text, 'application/xml');
  if (tags(xml, 'parsererror').length) {
    throw invalid;
  }
  return xml;
}

function tags(xml, name) {
  return Array.from(xml.getElementsByTagNameNS('*', name));
}

// A sheet need not be sheet1.xml. Follow each link inside the zip, never an outside link.
async function linkedParts(parts, path, kind) {
  const slash = path.lastIndexOf('/') + 1;
  const folder = path.slice(0, slash);
  const links = await readXml(parts, folder + '_rels/' + path.slice(slash) + '.rels');
  const paths = new Map();
  for (const link of tags(links, 'Relationship')) {
    if (link.getAttribute('Type').endsWith('/' + kind)
        && link.getAttribute('TargetMode') !== 'External') {
      const target = link.getAttribute('Target');
      const steps = target.startsWith('/') ? target : folder + target;
      const names = [];
      steps.split('/').forEach(name => {
        if (name === '..') {
          names.pop();
        } else if (name && name !== '.') {
          names.push(name);
        }
      });
      paths.set(link.getAttribute('Id'), names.join('/'));
    }
  }
  return paths;
}

function linkedPath(paths, element) {
  const id = element.getAttributeNS(LINK_NAMES, 'id');
  if (!paths.has(id)) {
    throw new Error('A link to a sheet or Table is missing from this workbook.');
  }
  return paths.get(id);
}

// --- The values and formula columns of Excel Tables ------------------------------------

function cellText(item) {
  return tags(item, 't').map(node => node.textContent).join('');
}

async function dateStyles(parts) {
  const result = new Set();
  if (parts.has('xl/styles.xml')) {
    const styles = await readXml(parts, 'xl/styles.xml');
    const formats = new Set(BUILDER.date_formats);
    for (const format of tags(styles, 'numFmt')) {
      const code = format.getAttribute('formatCode').replace(/"[^"]*"|\[[^\]]*\]|\\./g, '');
      if (/[dy]/i.test(code)) {
        formats.add(Number(format.getAttribute('numFmtId')));
      }
    }
    for (const cells of tags(styles, 'cellXfs')) {
      tags(cells, 'xf').forEach((style, index) => {
        if (formats.has(Number(style.getAttribute('numFmtId')))) {
          result.add(index);
        }
      });
    }
  }
  return result;
}

function excelValue(cell, book) {
  const kind = cell.getAttribute('t');
  if (kind === 'inlineStr') {
    return cellText(cell);
  }
  const value = tags(cell, 'v')[0]?.textContent;
  if (!value) {
    return null;
  }
  if (kind === 's' && book.strings[Number(value)] !== undefined) {
    return book.strings[Number(value)];
  }
  if (kind === 'b') {
    return value === '1' || value === 'true';
  }
  if (kind === 'str' || kind === 'd') {
    return value;
  }
  const number = Number(value);
  if ((kind && kind !== 'n') || !Number.isFinite(number)) {
    throw new Error('Check the value in ' + cell.getAttribute('r') + ' in Excel.');
  }
  if (book.dates.has(Number(cell.getAttribute('s')))) {
    const iso = new Date(book.epoch + number * 86400000).toISOString();
    return iso.replace(/T00:00:00\.000Z$/, '');
  }
  return number;
}

// Each cell keeps its address. A missing cell between two values is a blank, not a shift.
function sheetCells(sheet, book) {
  const cells = new Map();
  const shared = new Map();
  for (const cell of tags(sheet, 'c')) {
    const ref = cell.getAttribute('r');
    const formula = tags(cell, 'f')[0];
    if (!formula) {
      cells.set(ref, {value: excelValue(cell, book)});
      continue;
    }
    let text = formula.textContent;
    if (formula.getAttribute('t') === 'shared') {
      const id = formula.getAttribute('si');
      if (text) {
        shared.set(id, text);
      }
      text = shared.get(id);
    }
    if (!text) {
      throw new Error('Check the formula in ' + ref + ' in Excel.');
    }
    cells.set(ref, {formula: text});
  }
  return cells;
}

// Excel saves [@x] as t[[#This Row],[x]]. Leave text in quotes exactly as typed.
function editableFormula(text, table) {
  const pieces = [/"(?:[^"]|"")*"/, /(?:_xlfn\.|_xlws\.)+(?=\w+\()/,
    /(\w*)\[\[#This Row\],\[([^\]]+)\]\]/, /(\w+)\[@/];
  const reference = new RegExp(pieces.map(piece => piece.source).join('|'), 'gi');
  return text.replace(/^=/, '').replace(reference, (token, owner, column, shortOwner) => {
    if (token.startsWith('"')) {
      return token;
    }
    if (owner && owner.toLowerCase() !== table.toLowerCase()
        || shortOwner && shortOwner.toLowerCase() !== table.toLowerCase()) {
      throw new Error('A formula in ' + table + ' reads the same row of another Table.');
    }
    if (shortOwner) {
      return '[@';
    }
    if (column) {
      return /^\w+$/.test(column) ? '[@' + column + ']' : '[@[' + column + ']]';
    }
    return '';
  });
}

function address(ref) {
  const [, letters, digits] = /^\$?([A-Z]+)\$?(\d+)$/.exec(ref);
  let column = 0;
  for (const letter of letters) {
    column = 26 * column + letter.charCodeAt(0) - 64;
  }
  return {column, row: Number(digits)};
}

function takeExcelTable(xml, cells) {
  const table = xml.documentElement;
  const name = table.getAttribute('displayName') || table.getAttribute('name');
  if (!name || !new RegExp('^' + BUILDER.plain_name + '$').test(name)) {
    throw new Error('Give each Table a name made of letters, digits and _.');
  }
  const hasTotals = Number(table.getAttribute('totalsRowCount')) === 1;
  if (Number(table.getAttribute('totalsRowCount')) > 1
      || table.getAttribute('headerRowCount') === '0') {
    throw new Error(name + ' needs a header row and at most one Total Row.');
  }
  const [start, end] = table.getAttribute('ref').split(':').map(address);
  const fields = tags(xml, 'tableColumn');
  if (end.column !== start.column + fields.length - 1 || end.row <= start.row
      || end.row > 1048576 || end.column > 16384) {
    throw new Error('Check the rows and columns of ' + name + ' in Excel.');
  }
  const columns = [];
  const formulas = [];
  const rows = [];
  const totals = new Map();
  const last = hasTotals ? end.row - 1 : end.row;
  for (let row = start.row + 1; row <= last; row++) {
    rows.push(Object.create(null));
  }
  fields.forEach((field, index) => {
    const header = field.getAttribute('name');
    const letters = columnLetters(start.column + index);
    // A header or value such as "Query sales:" inside a Table is ordinary data.
    cells.delete(letters + start.row);
    const saved = tags(field, 'calculatedColumnFormula')[0]?.textContent;
    let formula = saved ? editableFormula(saved, name) : '';
    const typedOver = new Map();
    if (hasTotals) {
      const cell = cells.get(letters + end.row);
      cells.delete(letters + end.row);
      totals.set(header, {cell, label: field.getAttribute('totalsRowLabel'),
        operation: field.getAttribute('totalsRowFunction'),
        formula: tags(field, 'totalsRowFormula')[0]?.textContent});
    }
    rows.forEach((row, at) => {
      const ref = letters + (start.row + at + 1);
      const cell = cells.get(ref);
      cells.delete(ref);
      if (cell?.formula) {
        const found = editableFormula(cell.formula, name);
        if (formula && formula !== found) {
          throw new Error(name + ' needs one formula for all of ' + header + '.');
        }
        formula = found;
      } else {
        typedOver.set(at, cell?.value ?? null);
      }
    });
    if (formula) {
      if (typedOver.size === rows.length) {
        throw new Error('Keep at least one formula in ' + name + '[' + header + '].');
      }
      formulas.push({kind: 'new_column', answers: {name: header, formula}, typedOver});
    } else {
      columns.push(header);
      typedOver.forEach((value, at) => { rows[at][header] = value; });
    }
  });
  return {name, columns, rows, formulas, totals};
}

async function readSheet(book, parts, path) {
  const sheet = await readXml(parts, path);
  const cells = sheetCells(sheet, book);
  const tables = tags(sheet, 'tablePart');
  if (tables.length) {
    const paths = await linkedParts(parts, path, 'table');
    for (const link of tables) {
      const xml = await readXml(parts, linkedPath(paths, link));
      const table = takeExcelTable(xml, cells);
      if (['keys', 'parameters'].includes(table.name.toLowerCase())) {
        if (table.formulas.length || table.totals.size) {
          throw new Error('Use typed values alone in ' + table.name + '.');
        }
        if (!table.rows.some(row => Object.values(row).some(value => value !== null))) {
          continue;
        }
      }
      if (book.tables.has(table.name)) {
        throw new Error('Two Tables are called ' + table.name + '. Give each its own name.');
      }
      book.tables.set(table.name, table);
    }
  }
  for (const [ref, cell] of cells) {
    if (cell.formula) {
      throw new Error('Move the formula in ' + ref + ' into an Excel Table first.');
    }
    const label = /^Query (.+):$/.exec(cell.value);
    if (label) {
      const {column, row} = address(ref);
      const m = cells.get(columnLetters(column) + (row + 1))?.value;
      if (!m || book.queries.has(label[1])) {
        throw new Error('Put one copy of the query directly below ' + label[0]);
      }
      book.queries.set(label[1], queryShapes(label[1], m));
    }
  }
}

async function readWorkbook(buffer) {
  const parts = workbookParts(buffer);
  for (const name of parts.keys()) {
    if (name.startsWith('xl/pivotTables/') || name === 'xl/connections.xml') {
      throw new Error('This page reads Power Query steps on a sheet. '
        + 'For PivotTables or built-in connections, convert the workbook with the Toolbox.');
    }
  }
  const path = 'xl/workbook.xml';
  const workbook = await readXml(parts, path);
  for (const defined of tags(workbook, 'definedName')) {
    const name = defined.getAttribute('name');
    if (!name.startsWith('_xlnm.')) {
      throw new Error('The page can’t draw the Excel name ' + name
        + '. Convert the original workbook with the Toolbox to keep it.');
    }
  }
  const sheets = await linkedParts(parts, path, 'worksheet');
  const strings = parts.has('xl/sharedStrings.xml')
    ? tags(await readXml(parts, 'xl/sharedStrings.xml'), 'si').map(cellText) : [];
  const from1904 = tags(workbook, 'workbookPr')[0]?.getAttribute('date1904');
  const epoch = ['1', 'true'].includes(from1904)
    ? Date.UTC(1904, 0, 1) : Date.UTC(1899, 11, 30);
  const book = {strings, epoch, dates: await dateStyles(parts),
    tables: new Map(), queries: new Map()};
  for (const sheet of tags(workbook, 'sheet')) {
    await readSheet(book, parts, linkedPath(sheets, sheet));
  }
  return editableWorkbook(book);
}

// --- A query written on a sheet, as a run of the page's editable steps -----------------

// Read the literals of each step from the very template used to save it. Lists and quoted
// text can contain commas, brackets and doubled quotes, so a comma alone can't split steps.
function mTokens(text) {
  return text.match(/#?"(?:[^"]|"")*"|@\w+|\w+|<>|<=|>=|\S/g) || [];
}

function mReader(text, name) {
  const tokens = mTokens(text);
  let at = 0;
  function check(ok) {
    if (!ok) {
      throw new Error('The page can’t draw the Power Query ' + name + ' near '
        + tokens.slice(Math.max(0, at - 1), at + 4).join(' ')
        + '. Use the steps below or convert the original workbook with the Toolbox.');
    }
  }
  function take(expected) {
    const token = tokens[at++];
    check(token !== undefined && (expected === undefined || token === expected));
    return token;
  }
  function literal() {
    const token = take();
    check(/^"(?:[^"]|"")*"$/.test(token));
    return token.slice(1, -1).replace(/""/g, '"');
  }
  function identifier() {
    const token = take();
    if (token.startsWith('#"')) {
      return token.slice(2, -1).replace(/""/g, '"');
    }
    check(/^\w+$/.test(token));
    return token;
  }
  function list(readItem) {
    const items = [];
    take('{');
    while (tokens[at] !== '}') {
      if (items.length) {
        take(',');
      }
      items.push(readItem());
    }
    take('}');
    return items;
  }
  return {take, check, literal, identifier, list, peek: () => tokens[at]};
}

function mAnswer(reader, asked) {
  const {take, check, literal, list} = reader;
  if (asked === 'columns' || asked === 'other columns') {
    return list(literal);
  }
  if (asked === 'renames') {
    const pairs = list(() => list(literal));
    check(pairs.every(pair => pair.length === 2));
    return Object.fromEntries(pairs);
  }
  if (asked === 'name') {
    return literal();
  }
  if (asked === 'comparison') {
    const comparison = take();
    check(BUILDER.comparisons.includes(comparison));
    return comparison;
  }
  if (asked === 'value') {
    if (reader.peek()?.startsWith('"')) {
      return literal();
    }
    if (['true', 'false'].includes(reader.peek())) {
      return take();
    }
    let number = reader.peek() === '-' ? take() + take() : take();
    if (reader.peek() === '.') {
      number += take() + take();
    }
    check(/^-?\d+(\.\d+)?$/.test(number));
    return number;
  }
  if (asked === 'aggregate') {
    const aggregate = take() + take('.') + take();
    check(BUILDER.aggregates.includes(aggregate));
    return aggregate;
  }
  const name = reader.identifier();
  if (asked === 'join kind') {
    check(BUILDER.join_kinds.includes(name));
  }
  return name;
}

function mShape(reader) {
  const call = reader.take('Table') + reader.take('.') + reader.take();
  const pickOnly = BUILDER.select_columns.startsWith(call + '(');
  const step = pickOnly ? STEPS.pick
    : BUILDER.steps.find(step => step.template.startsWith(call + '('));
  reader.check(step);
  const answers = pickOnly ? {renames: {}} : {};
  const written = pickOnly ? BUILDER.select_columns : step.template;
  const template = written.replace('"{name}"', '{name}').replace(/\{(\w+)\}/g, '@$1');
  let quotedValue;
  for (const token of mTokens(template).slice(3)) {
    if (token.startsWith('@')) {
      const slot = token.slice(1);
      const asked = step.asks[slot][0];
      const inQuotes = reader.peek()?.startsWith('"');
      answers[slot] = mAnswer(reader, asked);
      if (asked === 'value' && inQuotes) {
        quotedValue = answers[slot];
      }
    } else {
      reader.take(token);
    }
  }
  return {kind: step.kind, answers, quotedValue};
}

function queryShapes(name, text) {
  const reader = mReader(text, name);
  const {take, check, identifier} = reader;
  const sources = new Map();
  const shapes = [];
  let from = null;
  let previous = null;
  take('let');
  while (reader.peek() !== 'in') {
    if (sources.size || shapes.length) {
      take(',');
    }
    const step = identifier();
    take('=');
    if (reader.peek() === 'Excel') {
      for (const token of mTokens('Excel.CurrentWorkbook(){[Name=')) {
        take(token);
      }
      sources.set(step, reader.literal());
      for (const token of mTokens(']}[Content]')) {
        take(token);
      }
      continue;
    }
    const shape = mShape(reader);
    const answers = shape.answers;
    if (!shapes.length) {
      // A query can read another query directly, before its Table adds formula columns.
      from = sources.get(answers.source) || answers.source;
      shape.startsQuery = true;
      if (!sources.has(answers.source)) {
        shape.readsQuery = from;
      }
    } else {
      check(answers.source === previous);
    }
    delete answers.source;
    if (answers.other) {
      check(sources.has(answers.other));
      answers.other = sources.get(answers.other);
    }
    shapes.push(shape);
    previous = step;
  }
  take('in');
  check(previous && identifier() === previous && reader.peek() === undefined);
  shapes[shapes.length - 1].queryName = name;
  return {from, shapes};
}

// --- Join queries to formula columns by the Tables they read, not by sheet order --------

function sourceOf(table) {
  function csvLine(values) {
    return values.map(value => {
      const text = String(value ?? '');
      // Text that looks like a number, true or false goes in quotes, to be read back as text.
      const needsQuotesAsText = typeof value === 'string' && value !== ''
        && typeof cellValue(value) !== 'string';
      if (needsQuotesAsText || /[",\t\r\n]/.test(text)) {
        return '"' + text.replace(/"/g, '""') + '"';
      }
      return text;
    }).join(',');
  }
  const lines = [csvLine(table.columns)];
  table.rows.forEach(row => lines.push(csvLine(table.columns.map(column => row[column]))));
  // Keep the original Table to recognise unchanged cells when editing the CSV.
  return {name: table.name, table, csv: lines.join('\n')};
}

function editableWorkbook(book) {
  const {tables, queries} = book;
  const keys = [...tables.values()].find(table => table.name.toLowerCase() === 'keys');
  const inputs = [...tables.values()].filter(table =>
    !queries.has(table.name) && table !== keys);
  if (!inputs.length) {
    throw new Error('Put the source rows in an Excel Table with column names first.');
  }
  const steps = [];
  const single = new Error('Start with one Table. Each query must read the previous query '
    + 'or the Table it fills. Put formula columns on the starting Table or a query result.');
  const remaining = new Set(queries.keys());
  const queriesRead = new Set([...queries.values()].map(query => query.from));
  const finals = [...remaining].filter(name => !queriesRead.has(name));
  if (remaining.size && finals.length !== 1) {
    throw single;
  }
  let start = finals[0];
  while (remaining.delete(start)) {
    const query = queries.get(start);
    const loaded = tables.get(start);
    const first = query.shapes[0];
    if (first.readsQuery ? !queries.has(query.from) : !tables.has(query.from)) {
      throw single;
    }
    if (!loaded) {
      // Keep a query read directly by the next query without adding an extra final Table.
      query.shapes.at(-1).queryOnly = true;
    }
    steps.unshift(...query.shapes, ...(loaded?.formulas || []));
    start = query.from;
  }
  start = start || inputs.find(table => table.formulas.length)?.name || inputs[0].name;
  if (remaining.size || !inputs.some(table => table.name === start)
      || inputs.some(table => table.name !== start && table.formulas.length)) {
    throw single;
  }
  const shapes = tables.get(start).formulas.concat(steps);
  const finalName = finals[0] || unusedName('result', new Set(tables.keys()));
  const preserved = [...tables.values()].filter(table => table.totals.size
    || table.formulas.some(shape => shape.typedOver.size));
  const notices = [];
  for (const table of preserved) {
    if (table.totals.size) {
      notices.push('Saving keeps the Total Row of ' + table.name + '.');
    }
    if (table.formulas.some(shape => shape.typedOver.size)) {
      if (queries.has(table.name)) {
        throw new Error('The rows of ' + table.name + ' can change when its query changes. '
          + 'Convert the original with the Toolbox to keep values typed over formulas.');
      }
      notices.push('Someone typed values over formulas in ' + table.name
        + '. To save, keep those formula columns and leave every source cell in '
        + table.name + ' unchanged.');
    }
  }
  return {sources: inputs.map(sourceOf), shapes, start, finalName, keys, preserved,
    notice: notices.join(' ')};
}

// Keep values typed over formulas on the very rows where they were entered. In particular,
// a change to the pasted rows must never move an exception to a different key.
function keepExcelSettings(tables) {
  for (const original of state.preserved) {
    const table = tables.find(each => each.name === original.name);
    if (original.totals.size) {
      const columns = [...original.totals.keys()];
      if (!table || columns.some(column => !table.columns.includes(column))) {
        throw new Error('Keep ' + original.name + ' and its columns for the Total Row.');
      }
      table.totals = original.totals;
    }
    for (const shape of original.formulas) {
      if (!shape.typedOver.size) {
        continue;
      }
      if (!table || table.formulas[shape.answers.name] !== shape
          || table.rows.length !== original.rows.length
          || original.rows.some((row, at) => original.columns.some(column =>
            row[column] !== table.rows[at][column]))) {
        throw new Error('To keep values typed over formulas in ' + original.name
          + ', keep the column ' + shape.answers.name + ' and undo all changes to the '
          + 'source rows of ' + original.name + ', even in other columns.');
      }
    }
  }
  if (state.keys) {
    const keys = state.keys;
    for (const row of keys.rows) {
      const name = row[keys.columns[0]];
      if (!name) {
        continue;
      }
      const table = tables.find(each => each.name.toLowerCase() === String(name).toLowerCase());
      const columns = String(row[keys.columns[1]]).split(',');
      if (!table || columns.some(column => !table.columns.some(header =>
        header.toLowerCase() === column.trim().toLowerCase()))) {
        throw new Error('To save, keep ' + name + ' and its columns listed in Keys ('
          + columns.join(', ') + ').');
      }
    }
    tables.push(workbookTable(keys.name, keys));
  }
}

// Check the entire preview before replacing any field or panel, so a bad step leaves the
// previous workbook, including unsaved edits, available.
function showWorkbook(workbook) {
  const previous = {...state};
  const {sources, shapes, start, keys, preserved} = workbook;
  Object.assign(state, {sources, shapes, start, keys, preserved, chosen: null});
  try {
    const along = rowsAlong();
    const incomplete = workbook.shapes.findIndex((shape, number) => !along[number + 1]);
    if (incomplete >= 0) {
      const shape = workbook.shapes[incomplete];
      const problems = shapeProblems(shape, along[inputNumber(incomplete)]);
      throw new Error(STEPS[shape.kind].label + ' needs a change. ' + problems.join('. '));
    }
    if (keys || preserved.length) {
      workbookPieces(workbook.finalName);
    }
    drawingSvg(along);
  } catch (error) {
    Object.assign(state, previous);
    throw error;
  }
  showSources();
  document.getElementById('final-name').value = workbook.finalName;
  say('');
}
"""
