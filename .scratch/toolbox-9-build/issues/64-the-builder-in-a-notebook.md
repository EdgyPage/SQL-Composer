# The builder in a notebook

Type: task
Status: open
Blocked by: 54 to 56's reviews; the user's word on installing `ipywidgets` in dev's `.venv`
Size: L

## Question

The user, 2026-12-24: "I don't intend on the builder and environment talking to each other. I want to replicate the functionality of the builder to
work in a notebook. This solves the drift issue because it would have access to the code directly. And it would not violate our offline policy." It is
to run inside a managed workspace, for people with no Python of their own.

## Settled

- **Made of the notebook's own controls,** in Python, calling the Toolbox directly. No page, no JavaScript of ours, no Pyodide, no bridge from a page. So
  there is one converter, and nothing for the offline policy or the code audit to except.
- **What the page does, it does:** tables, the six shapes and 56's two, put in anywhere, moved, taken out, undone; filters with and/or, several totals;
  each step's rows and Hive; real table names; the Hive to copy, whole or with a LIMIT; an opened workbook. The drawing is shown as a picture by the module
  the lineage pages use, and the steps are changed by the controls under it.
- **What a notebook adds:** a table's columns and a few rows read with the Project's own `query`, when the user asks for them; the result run there; and
  the drawing saved as a Saved table's file. Pasted rows still work with no warehouse.
- **`ipywidgets` is optional.** The Toolbox imports without it, and `requirements.txt` doesn't ask for it. Where it is missing, or its buttons don't show, the
  builder says so in one line, and what to ask the workspace's owner for.
- The state of a drawing, and what may follow what, is in one module that knows no controls, taken from what `builder_answers.py` and the page do now.

## Done when

- Each drawing in the page's tests, drawn through the controls' own handlers with no browser, gives the Hive and rows the Toolbox gives.
- The offline policy, the code audit and the export pass with no new entry.
- It is seen working in a real JupyterLab, by a person or in a headless browser.
- A beginner draws the latest run of each job from the notebook alone (the beginner reader).

## To answer first

- Whether it takes the place of `admin/builder.html`, which the user decides: whether everyone it is for can open the workspace.

## Comments
