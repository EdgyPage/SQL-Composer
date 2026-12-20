# The HTML builder's design fork

Type: research
Status: resolved
Blocked by: -
Findings: branch `research/toolbox-9-02`, `.scratch/toolbox-9/research/02-the-html-builders-fork.md`

## Question

An offline, graphical HTML page that takes a snippet of source data the user pastes and lets
them shape it, pick and compute columns, and combine sets (joins, unions, filters, groups), and
gives back valid Hive (Q4: the preferred path over an LLM). Which of these can work, held to
the repo's offline policy (no server, no network, no CDN; `tools/offline_policy.py`), and what
does each cost?

- (a) The page saves a recipe (JSON) the Toolbox reads and writes as Hive with sqlglot: one SQL
  writer, but the SQL is seen only after a Python step.
- (b) The page writes the SQL itself in JavaScript: instant, but a second SQL writer that may
  drift from the Toolbox's.
- (c) The page runs inside Jupyter and asks the kernel: the Toolbox writes it live.
- And: can the page show the result on the pasted rows (a small evaluator of the same
  recipe), and how is that held equal to what Hive would give?

Weigh the user's thought, "Maybe the html builder can work with our existing excel conversion
code": the Formula workbook path (`workbook_*.py`, ADR 0016) already turns a table of formulas
and Power Query steps into Hive in code; could the builder's recipe be that same shape, a
workbook the page writes, so one converter serves both? Read ADR 0016, `workbook_reader.py`,
`workbook_hive.py` and the Copilot files 11, 12, 20, 23 and 24. Name the pure-Python or
single-file JavaScript pieces each design needs and whether they are already in
`requirements.txt`. No decision: ticket 05 builds on the answer.

## Answer

Researched 2026-12-19 (a subagent, from the repo and public docs; nothing built).

- A page opened from disk can't load files beside it: no wasm, so no Python (Pyodide) or SQL
  engine (sql.js, DuckDB) in the page; inline JavaScript, the clipboard and a download work.
- **(a) A recipe the Toolbox writes as Hive** costs least and drifts least: if the recipe is a
  Formula workbook, the existing Excel conversion (ADR 0016) is the back end with about no new
  Python, the page about 1,000 to 1,500 lines of JavaScript with a small zip writer. sqlglot
  stays the one SQL writer, and the same workbook feeds the Copilot files: one reader for
  both paths (Q4's no drift). The SQL is seen after a Python step.
- **(b) SQL written in the page** is a second Hive writer, 1,500 to 3,000 lines, every change
  made twice: the most drift.
- **(c) A page inside Jupyter** needs ipywidgets or anywidget, not in `requirements.txt`, and a
  front-end package work may block.
- Every builder verb is already an Excel rule (pick and rename, compute, filter, group, join,
  union), so the builder can offer what those rules convert. A preview on the pasted rows is
  exact in Python through the existing executor; live in the page it needs a 400 to 800 line
  JavaScript evaluator, held equal to Python by a test.
