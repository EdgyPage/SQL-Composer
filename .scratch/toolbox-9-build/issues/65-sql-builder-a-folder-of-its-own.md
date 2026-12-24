# SQL Builder, a folder of its own

Type: task
Status: open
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
