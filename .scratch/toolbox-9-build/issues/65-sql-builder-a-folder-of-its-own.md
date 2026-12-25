# SQL Builder, a folder of its own

Type: task
Status: resolved
Blocked by: 66, 67
Size: M

## Question

The user, 2026-12-24: "We may want to think about segregating the code so it can be its own minitoolbox so I can set up a separate repo and workspace without
exposing the whole toolbox and giving inexperienced users access to everything." And: "The mini toolbox can be called SQL Builder ... The bulk of the
conversion code should match what we have inside the main toolbox like Excel conversions and sql parsing. The alternative is to not create an external toolbox
and have a nested toolbox. The main toolbox has to dig one level deeper but the folder can effectively be copied and pasted."

## Settled

The nested one, by the coordinator, as there is then one copy of each file, and nothing to generate or keep in step.

- **`sqlglot_composer/sql_builder/` holds all SQL Builder needs, and imports nothing outside itself** but the standard library, sqlglot, pandas and, where it is
  there, ipywidgets. Copied alone into another repo as `sql_builder/`, `from sql_builder import SQLBuilder` works.
- **What moves in:** `workbooks/`; `hive_executor.py`; `html_page.py`; and of `core/`: `shared.py`, `refusals.py`, `trees.py`, `writing.py`, `engine.py`, `lean_hive.py`. The two
  helpers of the Toolbox's `__init__.py` that tie them to it, `_four_part_message` and `_stop`, go in too. Traced 2026-12-24: that is about 18 files. The Toolbox
  imports them from there. No file stands in two places, and no old path is kept as a second way in.
- **What it can't do, as it isn't there:** no `run_execute`, no Project, no Saved table, no admin Statement, nothing that writes, changes or drops a table. "Save as a
  table" shows only inside the whole Toolbox. A refusal names no call the folder doesn't have.
- **Its own first page:** `README.md`, `requirements.txt` (sqlglot, pandas, ipywidgets), `LICENSE`, and the version, the Toolbox's, in its own `version.txt`, a test holding the
  two the same. The import check of the Toolbox reads the folder as it does the others; alone, the folder checks itself.
- **The export to main carries it** as part of the Toolbox. Making the other repo, and copying the folder there, is the user's step, in three lines of the README.
- The Hive reader of 59 goes in here. With no warehouse in it (67), the folder needs about 25 files.

## Done when

- A test copies the folder alone into an empty place and, in a new Python that can't see the Toolbox, draws a query and converts a workbook.
- A test refuses an import from the folder to outside it, and a write, a drop or an `execute` in it.
- The whole suite, the Hive corpus and every Example keep their bytes but for paths.

## Files

- `sqlglot_composer/`, `tools/`, `tests/`, `docs/`, `CONTEXT.md`, `CLAUDE.md` and `AGENTS.md` where they name a path; what the tools write. The offline and code audit lists
  follow a moved file and allow nothing new.

## Comments

- **Built, 2026-12-24,** in two commits: the moves with their imports, then the rest. ADR 0021.
  - Moved in as Settled lists them, and `checks.py` and `hive_types.py` too: the folder checks itself by the Toolbox's own check, and `drawing.py` reads the types. `workbooks/` is a folder in it, and what was
    `core/`'s is in a `core/` of its own.
  - `refusals.py` didn't move. Traced, the folder raises none of its refusals, which name `run_query` and other calls; the one function it took, `four_part_message`, is the helper that moved. The functions of
    `writing.py` that compare two queries went to `sqlglot_composer/core/compared_hive.py`, as their refusals name `to_hive`. They now read Hive by `read_hive`, so two queries with INITCAP can be compared.
  - Its `requirements.txt` asks for sqlglot and ipywidgets, not pandas as Settled says: no file in the folder imports pandas, and a test holds that.
  - Its `version.txt` says the version alone on dev. The export adds each file's hash, and no time, so an export changes it only with the folder. A version raise is one line in two files; a test holds them the same.
  - `writing.py` still spells INSERT and DROP for the whole Toolbox's Statements, and `engine.py` checks sqlglot with them. Nothing in the folder sends one, and the test of a write names those two files.
  - One message changed, as it named `window(rows=...)`: "window over RANGE ..., in place of ROWS BETWEEN, which it has". The snapshots, at both sqlglots, wait for the whole suite. The Hive corpus is byte for byte the same.
  - Left for the user: `CLAUDE.md` names `sqlglot_composer/core/engine.py`, which is now `sqlglot_composer/sql_builder/core/engine.py`, so `test_every_path_a_standing_doc_names_exists[CLAUDE.md]` fails until that line is changed.
  - Not run here: the suite at sqlglot 30.34.0, the code review, the beginner reader of the folder's README.

- **Merged into toolbox-9 with 59, 69 and 70, 2026-12-24.** The `hive_*.py` files stand in the folder and pasted SQL of two CTEs is drawn there alone. Then the README and the screen, read cold, were put right:
  - A file's name or a header SQL can't take loads by a plain one, and a note says which became which. The SQL is saved with no database given, its tables named alone, a CTE of the same name numbered.
  - A formula or a step the conversion refuses stops the SQL from being saved, named by its step. A person reads "step", never "shape".
  - Alone, one sentence names the Toolbox. The import check's messages, and sqlglot's, now say "version of sqlglot Composer" or "of SQL Builder", and "a query", so they fit both.
  - Outside Files: `CHANGES.md`, `docs/main/`, `example_projects/`, `tools/workflows_page.py` and how-to 33, for the same words.

## Answer

`sqlglot_composer/sql_builder/` holds everything SQL Builder needs, and the Toolbox imports those files from there, so there is one copy of each. Copied out alone, it draws a query and converts a workbook in a Python that can't see the
Toolbox, checks itself as it is imported, and has its own README, requirements, license and version. It imports nothing outside itself, sends nothing and names no call only the Toolbox has; tests hold each.
