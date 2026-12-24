# SQL Builder, in a notebook

Type: task
Status: open
Blocked by: nothing
Size: L

## Question

The user, 2026-12-24: "I want to replicate the functionality of the builder to work in a notebook. This solves the drift issue because it would have access
to the code directly. And it would not violate our offline policy." Everyone it is for can open the managed workspace, so it takes the page's place.

## Settled

- **Called SQL Builder.** `from sqlglot_composer import SQLBuilder`, then `SQLBuilder()` in a cell, or `SQLBuilder(query=query)`.
- **Made of the notebook's own controls** (`ipywidgets`), in Python, calling the Toolbox directly. No page, no JavaScript of ours, no Pyodide: one converter, and
  no new entry in `ALLOWED` or `AUDITED`.
- **It does what the page of 54 to 56 and 58 does** (branch `claude/t9-58-builder`, which this branch starts from): tables, pasted; the six shapes, "Keep the
  first rows of each group" and "Compare with its group"; put in anywhere, moved, taken out, Undo and Redo; filters with and/or and one group inside; several
  totals; each step's rows and Hive; each table's real database and name; the Hive to copy, whole or with LIMIT 100; a workbook opened and saved. The steps
  are drawn as a picture above the controls, by `html_page`'s drawing, with no script in it.
- **With `query`,** and only when the user presses a button: a table's columns and a few rows are read in place of pasting, and the result is run and shown,
  with a LIMIT. It reads only: a SELECT, `DESCRIBE` and `SHOW`. In a Project, "Save as a table" writes the Saved table's file by `convert_workbook`'s way.
- **One module holds a drawing's state** and what may follow what, and knows no controls; another draws the controls from it. Tests drive the first, and the
  controls' own handlers.
- **`ipywidgets` is optional:** the Toolbox imports without it, `requirements.txt` doesn't ask for it, `requirements-dev.txt` pins it. Missing, or its buttons not
  shown: one line says so and what to ask the workspace's owner for.
- **The page goes:** `builder_page.py`, `builder_open.py`, `admin/builder.html`, `builder_files/`, `tools/builder_files.py`, the `.drawing.json` files only it
  read, and their tests. `start()` writes none of it, and `upgrade()` moves an old one to `admin/removed/`. `builder_answers.py` keeps what the notebook calls.
  ADR 0019 says why it went: a page needs Python in the browser or a second converter.
- The reviews of 54 to 58 (`r25/findings.json` in the build's scratch folder) are met here where they touch what stays: a tie is said beside the Hive and in a
  comment on top of what is copied; text needs no quotes and quotes typed are said; each unfinished condition is named by its place; no "file 11" in a message;
  a Filter after a Group with no keys gives a sub-query, not a HAVING with no GROUP BY; the prose of a refusal isn't matched by regexes.

## Done when

- Each drawing of the page's tests, drawn through the controls' handlers, gives the Hive `convert_workbook` gives, byte for byte, and its rows.
- The offline policy, the code audit and the export pass with no new entry.
- Seen in a real JupyterLab, driven in a headless browser on this computer: add a table, filter, join, latest row, copy.
- A beginner draws the latest run of each job from the notebook alone (the beginner reader).

## Files

- `sqlglot_composer/sql_builder/`, new, for its two modules; 65 brings the rest of the folder in
- `sqlglot_composer/`, `tests/` but `tests/snapshot/`, `tools/`, `requirements-dev.txt`, `worked_examples/`, `docs/`, `CHANGES.md`, `CONTEXT.md`, `AGENTS.md`; what the
  tools write; not `sqlglot_composer/onboarding/` beyond a call to it, which 63 is changing

## Comments
