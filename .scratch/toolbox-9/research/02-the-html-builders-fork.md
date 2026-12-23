# The HTML builder's design fork

Research for Toolbox 9 ticket 02, 2026-12-19, on dev at b6da8d79. Local claims are read from
the repo at that commit. Web claims are read from the primary sources listed under Sources.
Nothing was built or run. This file makes no decision: ticket 05 builds on it.

## Sources

Local, relative to the repo:

- **[L1]** `docs/adr/0016-a-formula-workbook-converts-in-code-beside-the-copilot-files.md`: two
  equal paths, each Copilot rule tied to a test that the code gives the same Hive.
- **[L2]** `sqlglot_composer/workbook_reader.py`: `read_workbook(source: Path | bytes) -> Workbook`
  (L429). It uses the standard library only (`zipfile`, `xml.etree`). A workbook with no
  DataMashup gets its queries from a Power Query sheet, a cell "Query <name>:" with the M in the
  cell below (module docstring; `_take_sheet_queries`, L1601). The Order comes from the private
  `_pieces_read` and `_in_order` (L1716, L1751).
- **[L3]** `sqlglot_composer/workbook_hive.py`: `workbook_hive(workbook: Workbook, database, ...)`
  (L155) takes the `Workbook` dataclass, not the file. Each final is a sqlglot tree, leaned by
  `lean_ctes`.
- **[L4]** `sqlglot_composer/workbook_power_query.py` and `tools/copilot_sources/12_excel_power_query.txt`:
  the M steps that convert. Q2 Table.SelectRows to WHERE/HAVING, Q5 select, remove, rename,
  reorder, Q6 Table.AddColumn, G1 Table.Group, G2 NestedJoin+Expand to JOIN kinds, G4
  Table.Combine to UNION ALL, G5 unpivot, S1/S2 sort+FirstN/index. Any other step is refused (X1).
- **[L5]** `sqlglot_composer/workbook_formulas.py` and file 11: Table formula columns (F, I, V, M
  rules). Files 20, 23 and 24 add PivotTables, totals and Pivot filters. A builder needs none
  of these three.
- **[L6]** `sqlglot_composer/workbook_check.py` L390-405: a formula column with no stored result
  (a workbook a tool wrote and Excel never opened) is listed as unstored, not as a difference.
- **[L7]** `sqlglot_composer/hive_executor.py`: `run_on_executor(tree, schema, rows, functions)`
  runs Hive on sqlglot's executor over rows held in memory, in Hive's way (text against number,
  windows, GROUPING SETS). It raises `MissingPart` and never guesses.
- **[L8]** `sqlglot_composer/workbook_conversion.py`: `project.convert(..., files=["x.xlsx"])`
  already takes a workbook. A source becomes a "sources" Decision. Where DESCRIBE finds no table,
  the Table reference is written from the source's own rows.
- **[L9]** `tools/offline_policy.py` `PAGE_REFERENCE` (L135-144): a page may not hold `src=`,
  `<link`, `fetch(`, `import(`, `XMLHttpRequest`, `WebSocket`, `<iframe`, `<form`, a `data:` URI,
  `eval(`, `new Function(`, or any URL. Inline `<script>` is allowed, and `html_page.py`'s
  DRAWING_SCRIPT is one. `docs/offline-audit.md` ("Pages"): the one browser call that leaves a
  page is `navigator.clipboard.writeText`. Workbooks: a DataMashup part counts as network (L452-457).
- **[L10]** `tools/code_audit.py` `ENCODED` (L88): a run of 200 or more base64 characters is an
  "encoded payload" finding.
- **[L11]** `requirements.txt`: pandas, numpy, python-dateutil, tzdata, six, pytz, sqlglot. It
  has no ipywidgets, anywidget, openpyxl or any JavaScript. `tools/toolbox_registry.py`
  `WORKBOOK_READER` holds the reader to the standard library.
- **[L12]** `tools/workbook_fixtures.py`: dev writes workbooks with `zipfile`, with queries on a
  Power Query sheet, "so they save no connection the offline policy refuses".

Web:

- **[W1]** MDN, "Reason: CORS request not HTTP": `fetch` of a `file:///` URL fails, and Chrome and
  Firefox give local files opaque origins. So a file:// page can't load sibling files, and that
  covers module scripts and `.wasm` files.
  https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS/Errors/CORSRequestNotHttp
- **[W2]** MDN, Secure contexts: a `file:` URL is a secure context, so `navigator.clipboard` and
  Blob downloads work in a file:// page.
  https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts
- **[W3]** Pyodide, "Downloading and deploying": you serve the files yourself over HTTP
  ("correctly sets the WASM MIME type and CORS headers"), and the full distribution is
  "200+ megabytes". https://pyodide.org/en/stable/usage/downloading-and-deploying.html
- **[W4]** sql.js README: SQLite compiled to WebAssembly. It fetches its `.wasm` through
  `locateFile`. Its `sql-wasm-inline.js` build embeds the binary in the JS.
  https://github.com/sql-js/sql.js/blob/master/README.md
- **[W5]** ipywidgets, installation: `ipywidgets` goes in each kernel's environment, and
  `jupyterlab_widgets` or `widgetsnbextension` in the environment that runs Jupyter.
  https://ipywidgets.readthedocs.io/en/stable/user_install.html
- **[W6]** anywidget, getting started: state is synced through traitlets
  (`model.get`/`model.set`/`save_changes`), installed with pip. https://anywidget.dev/en/getting-started/
- **[W7]** JupyterLab, notebooks: JavaScript and HTML in a notebook from another machine are
  untrusted and sanitized until the user runs "Trust Notebook". Output the current user made is
  trusted. https://jupyterlab.readthedocs.io/en/stable/user/notebook.html

## What any design can and can't do in a file:// page

- One self-contained `.html` file with inline `<script>` and `<style>` works offline and passes
  [L9]. It can read pasted text from a textarea or the clipboard. It can hand work back through
  `navigator.clipboard.writeText` [W2], which the how-to pages already use [L9], or through a
  Blob download (`URL.createObjectURL`, then an `<a download>` whose `href` is set in script). The
  download is not on the policy's list, but it is a new kind of call and would need a line in
  the audit.
- It can't load anything beside itself: no `fetch`, no module file, no `.wasm` file [W1]. Any
  library has to be pasted inline. A WebAssembly engine inlined as base64 is a 200+ character run,
  so it trips `code_audit.py` [L10] and needs an `AUDITED` entry and the user's OK. It is also
  third-party code vendored into a user-copied file.
- **Pyodide (sqlglot in the browser) is out.** It needs HTTP serving and is large [W3]. A
  loopback server is a socket in user-copied code, which ADR 0004 refuses.
- **sql.js, DuckDB-wasm and the like are out for the preview.** They run SQLite's or DuckDB's
  semantics, not Hive's. Integer division, text-number compares and NULL ordering all differ, so
  the preview would be a third semantics to hold equal. They also need the inline-wasm exception
  above [W4].

## The three designs

### (a) The page saves a recipe; the Toolbox writes the Hive

The user sees the Hive only after a Python step. There is one SQL writer, sqlglot.

The recipe can take three shapes, from least new code to most:

- **(a1) The recipe is a Formula workbook.** The page writes a minimal `.xlsx`. It has a sheet
  per pasted source as an Excel Table of typed rows, formula columns for computed columns (file
  11), and a Power Query sheet whose cells hold the M of each shaping step (file 12).
  - **What already exists.** The reader already reads this form [L2]. `project.convert(files=...)`
    already converts it [L8], and the Workbook check already lets unstored formula columns pass
    [L6]. The builder's verbs map onto rules that already exist [L4]:
    - pick, rename: Q5;
    - compute: Q6, or an F-rule formula;
    - filter: Q2 to Q4;
    - group: G1;
    - join: G2;
    - union: G4.
  - **Python cost: about zero.** This is the user's "work with our existing excel conversion
    code" taken literally.
  - **Page cost.**
    - A paste parser with type guessing.
    - The step UI.
    - An M and formula text writer.
    - A stored-only zip writer with CRC32: zip's "stored" method needs no deflate, and dev's
      `tools/workbook_fixtures.py` writes workbooks the same way with `zipfile` [L12].
    - The xlsx parts: content types, workbook, sheets, table parts, inline strings.

    My estimate, not measured: 1,000 to 1,500 lines of JS.
  - **Drift.** The same `.xlsx` feeds both Q4 paths. `copilot/workbook_text.py` loads the same
    reader for a Copilot chat [L2], so the builder and Copilot read one artifact. The page's own
    risk is writing M or a formula that file 11 or 12 refuses, or writes differently from what
    the user meant. A dev test can hold that: run each step kind's output (from `node`, which
    dev's tests already run, per `offline_policy.ALLOWED`) through `read_workbook` and
    `workbook_hive`, and expect no refusal and the expected Hive.
  - **Side benefit.** The file opens in Excel, so a person can look at it.
  - **Downside.** Seeing the SQL takes a save, a convert and reading the batch. The Conversion's
    Decisions (source names, a final's name) come with it, for better and worse.
- **(a2) The recipe is JSON shaped as the `Workbook` dataclass.** `workbook_hive` takes the
  dataclass, not the file [L3]. The page writes JSON, and a short Python adapter builds a
  `Workbook`.
  - **Python cost.** The adapter, about 100 to 200 lines, plus making the reader's `_pieces_read`
    and `_in_order` public, which touches the `WORKBOOK_READER` registry entry.
  - **Page cost.** Simpler JS, with no zip writer.
  - **Drift.** Copilot can't read the JSON unless `workbook_text.py` gets the same adapter. It
    is a second entry beside "the one reader of a workbook".
- **(a3) A builder-specific recipe**, with its own Python writer onto the Toolbox's Statement API.
  - **Cost.** The most new Python: a new converter beside the workbook path, with its own tests.
  - **Drift.** It is a third description of the same operations, besides files 11 and 12 and
    the workbook code, and the Copilot files would need a twin of it.

### (b) The page writes the Hive in JavaScript

This gives instant SQL, from a second SQL writer.

- **Cost.** A JS Hive writer for the builder's verbs, re-creating what sqlglot and the Toolbox
  add: quoting, CTE order, `lean_ctes`' column pruning (the "Hive stays small" rule), file 12's
  folding of steps into one SELECT where rows allow, and the refusals. The Python side to match
  covers about 5,000 lines (`workbook_power_query.py` 1,390, `workbook_formulas.py` 1,892, plus
  `lean_hive.py` and `writing.py`). A JS re-creation of only the builder's subset is my estimate
  of 1,500 to 3,000 lines.
- **Drift: the highest.** Every Toolbox change to how Hive is written (8.10's SORT_ARRAY, 8.12's
  Convertible Hive, the lean rules) must be made twice. A golden test can hold the two writers
  to the same text: run each recipe through node and through Python and compare the strings. It
  catches drift, but someone still pays for each fix twice. It also makes three writers in all,
  counting Copilot.
- **sqlglot can't move into the page.** Pyodide is ruled out [W3], so the Toolbox's writer
  can't be reused there.

### (c) The page runs inside Jupyter and asks the kernel

The Toolbox writes the SQL live.

- **Needs** a comm channel: ipywidgets [W5] or anywidget [W6]. Neither is in
  `requirements.txt` [L11]. ipywidgets also needs a frontend package in the environment that
  runs Jupyter [W5], which a work machine may not let the user install. That is a dependency
  outside the Toolbox's control, the opposite of "fewer moving parts". Without widgets, plain
  HTML output with JS runs only in a trusted notebook [W7], and JupyterLab has no supported
  global kernel handle for raw output JS. (I found no primary page saying so outright; the
  JupyterLab docs describe only the trust model.)
- **Cost.**
  - The widget class.
  - Python handlers that call `workbook_hive`, or the Statement API, and `run_on_executor` on
    each change.
  - The same page UI as (a).
  - Tests for the frontend and kernel round trip, which the suite can't run headless today.
- **Drift.** It is as low as (a), with one writer. The live preview comes from
  `run_on_executor` [L7], so it is Hive's semantics, not a copy.
- **Not checked.** Whether VS Code's or other front ends load widget JavaScript from a CDN. Each
  front end the user runs needs checking against the offline rule before (c) is chosen.

## The preview on the pasted rows

- **In (a) and (c), the preview is free and exact on the Python side.** `run_on_executor` already
  runs Hive over in-memory rows [L7], which is how the Workbook check works. In (a) it shows only
  after the save. A notebook cell beside the convert could print the final's rows, since the
  check already runs them.
- **A live preview in the page itself needs a JS evaluator of the recipe.** That is a small third
  semantics: filter, compute, group, join and union over arrays, my estimate 400 to 800 lines.
  - **Holding it equal.** A dev test runs the same recipes and rows through the page's evaluator
    (under node) and through `workbook_hive` plus `run_on_executor`, and compares with the
    Workbook check's own match rules: relative 1e-9, a blank as NULL, a day as its date [L6].
    The evaluator has to follow Hive's semantics as the executor gives them (text against number,
    integer and NULL rules), not Excel's. File 11's M1 to M5 marks are exactly where the two
    differ.
  - **What breaks it.** A function the evaluator lacks has to say so, as `MissingPart` does,
    never guess.
- **A cheaper middle.** The page previews only what can't drift: the pasted columns, the guessed
  types, the picked or renamed columns and row filters. The notebook shows grouped and joined
  results.

## Can the Excel conversion code be the builder's back end?

Yes, as (a1) or (a2). Nearly every builder verb is already a file 12 M step or a file 11 formula
with a rule ID and a test [L4][L5]. The convert Workflow already takes a workbook, makes its
sources Decisions and writes Table references from the source rows [L8]. A Formula workbook as
the recipe (a1) also answers the map's "Not yet specified" item on keeping Copilot and the
builder in step: both consume one artifact through one reader, and ADR 0016's equal-path tests
already hold the Copilot files to the code [L1].

What it doesn't cover:

- the builder's own vocabulary, such as "union these two pastes". This becomes M text the page
  must write correctly, so it needs a test per step kind.
- anything outside files 11 and 12. Windows beyond S2's ROW_NUMBER, Table.Distinct with a
  column list and List.Median are refused today (file 12's X1). Table.Distinct alone is SELECT
  DISTINCT (G4). So the builder offers only what converts, or the rules grow (with the Copilot
  twin, per ADR 0016).
- a fast loop to see the SQL: a convert batch is heavier than one call. A thin
  `workbook_hive(read_workbook(bytes))` call in a cell would show the Hive without a batch, and
  the reader already accepts bytes [L2].

## Pieces each design needs, and whether they're present

| Piece | (a1) | (a2) | (b) | (c) |
|---|---|---|---|---|
| sqlglot (pinned) | yes, present | yes, present | not at run time | yes, present |
| workbook reader (stdlib) | yes, present | partly (order made public) | no | optional |
| JS zip writer + CRC32, inline | new, ~150 lines (estimate) | no | no | no |
| JS M/formula text writer | new | new (JSON instead) | no | no |
| JS Hive writer | no | no | new, large | no |
| JS preview evaluator | optional | optional | optional | no (kernel runs it) |
| ipywidgets or anywidget | no | no | no | new dependency, not in requirements.txt |
| WebAssembly engine | no | no | no | no (ruled out: [W1][W3][W4][L10]) |
| New offline-policy or audit entry | Blob download line in the audit | same | same | none in the page, but a front-end check |
