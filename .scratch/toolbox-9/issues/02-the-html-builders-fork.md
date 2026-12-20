# The HTML builder's design fork

Type: research
Status: claimed
Blocked by: -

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
