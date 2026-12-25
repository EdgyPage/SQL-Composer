# SQL Builder is a folder inside the Toolbox that works copied out alone

Status: accepted 2026-12-24, built by Toolbox 9 (toolbox-9-build ticket 65); adds to ADR 0020, by
which SQL Builder reaches no warehouse, and to ADR 0009 and ADR 0013

The user: "We may want to think about segregating the code so it can be its own minitoolbox so I
can set up a separate repo and workspace without exposing the whole toolbox and giving
inexperienced users access to everything." And: "The alternative is to not create an external
toolbox and have a nested toolbox. The main toolbox has to dig one level deeper but the folder can
effectively be copied and pasted."

So `sqlglot_composer/sql_builder/` holds everything SQL Builder needs, and the Toolbox imports
those files from there. Copied alone into another repo as `sql_builder/`,
`from sql_builder import SQLBuilder` works.

- **One copy of each file.** The folder's `workbooks/`, `hive_executor.py`, `html_page.py`,
  `checks.py` and its own `core/`, with `shared.py`, `trees.py`, `writing.py`, `engine.py`,
  `lean_hive.py` and `hive_types.py`, are the Toolbox's too. None has a second place or a second
  way in.
- **It imports nothing outside itself** but the standard library, sqlglot and, where it is there,
  ipywidgets: not even pandas. `tools/toolbox_registry.py`'s `imports_outside` refuses an import
  that leaves the folder, and the export runs it.
- **Its imports are relative**, so the folder's name and what is around it don't matter.
- **It has its own first page**: `README.md`, `requirements.txt`, `LICENSE` and `version.txt`, which
  holds the Toolbox's version under SQL Builder's name. On its own it checks itself as the Toolbox
  does, by the same `checks.py`; inside the Toolbox, the Toolbox checks it.

- **On its own it names nothing it hasn't got.** `IS_ALONE`, in its `__init__.py`, says which it is.
  There one sentence points outside: give the `.hql` file to the person with the whole Toolbox. In
  the Toolbox the same place gives the `onboarding.convert` call.

## What stays out

- **The Guards, the Load limits and `refuse`** stay in `sqlglot_composer/core/refusals.py`. SQL
  Builder raises none of them, and they name calls it doesn't have, such as `run_query`.
- **The comparison of two queries** went from `writing.py` to `sqlglot_composer/core/compared_hive.py`
  for the same reason: its refusals name `to_hive`, and SQL Builder compares no queries.

## Considered options

- **A second folder, generated from the Toolbox.** Rejected: something to write again and to keep
  in step, and a second place for a person to edit by mistake.
- **SQL Builder's own copies of the shared files.** Rejected: two converters that would drift, which
  ADR 0019 ended.

## Consequences

- `writing.py` still spells an INSERT or a DROP as text, for the whole Toolbox's Statements, and
  `engine.py` checks that sqlglot spells them right. Nothing in the folder sends one or offers one.
- What keeps a person from writing to a warehouse isn't this folder: a notebook runs any code. It
  is a login that can only read, as the folder's README tells the workspace's owner.
- A version raise is now one line in two files: `sqlglot_composer/version.txt` and
  `sqlglot_composer/sql_builder/version.txt`. A test holds them the same. The export writes each
  file's hash into both, and the time of the export into the Toolbox's alone.
- `tests/repo/test_sql_builder_alone.py` copies the folder alone, and draws a query and converts a
  workbook with it in a Python that can't see the Toolbox.
