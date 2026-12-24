# The builder runs the Toolbox

Type: task
Status: superseded by 64
Blocked by: nothing
Size: L

## Question

57 showed the Toolbox runs in the page. Build it: one copy of every rule, the Hive beside the drawing, ready to run.

## Settled

The user, 2026-12-23: "My primary concern with the builder is maintaining two versions of converter code. If we could solve the drift issue, I'd
think the design is worth it"; "it'd be empowering to have the sql be ready to run and explore in the databases"; "try to solve the code drift
issue"; and overnight, "you have permission to build out a builder and get it working so long as you don't need to download anything else or add
anything to main that breaks the offline policy". By the coordinator, from 57's answer and `reports/60-one-copy.md`:

- **One page.** `admin/builder.html` holds the drawing, and the Hive beside it. No second page and no `localStorage`: rows pasted stay in the page,
  as it says. The large parts are script files in a folder beside it, `admin/builder_files/`, loaded after the page is drawn, with a line that says
  Python is starting; the drawing can be worked on meanwhile.
- **The very Toolbox and sqlglot the user has.** `Project.start()` and `Project.upgrade()` write `builder_files/toolbox.js` and `sqlglot.js` from the
  folder and the package they run from, as plain text in a script file, so a reader can read them. The page shows both versions, and
  `project.check()` says when either differs from what is installed, and how to write them again. That is what stops drift between versions.
- **Pyodide's own files** are taken from a folder the build is given. They are on this computer only, in `.eval-local/pyodide/core`, and in no
  commit. A Project without them still draws and saves; where rows and Hive would be, the page says which files are missing. It works nothing
  out itself.
- **One call, in Python.** A module in `workbooks/` takes the workbook the page would save and gives, for the result and after each shape: the
  columns and types, the rows (its own Hive, run on the pasted rows by the executor the Workbook check uses), what is refused and why, and the
  Hive. The page's own formula, comparison, filter, group, join and type reading in JavaScript is deleted, with its reading of a workbook's
  XML and M: opening a workbook goes through `reader.py` and `m_reader.py`. What stays in JavaScript is drawing, the pasted text's cells, and
  writing the workbook.
- **Rows it can't work out** show ? with the reason, never a guess.
- **Ready to run:** each table's real database and name, one database for all to start with, checked as names, put in by the Toolbox, not by the page;
  Copy; Copy with LIMIT 100. Where a column was refused, or a name is still missing, the copy says so in a comment line on top.
- **Hive is shown only where Save would save**, and an unfinished shape is called that, not a refusal of the converter's.
- **The page's own security policy** lets it reach nothing, the builder's page included.
- **Fast enough:** the compiled form starts in 5 s and the source in 13. Ship the source, and let the page keep what it compiled for the next time if a
  page on disk can (IndexedDB, tried in each browser); if not, say what was tried.
- **The drawing comes first on the page.** 57's check: it was at the bottom, under the help, in tiny text. Tables and shapes at the side, the drawing and
  the Hive in the middle; plain words, no "file 11" or rule numbers in a message.
- ADR 0019 is amended. Licenses: Pyodide's MPL-2.0 and sqlglot's MIT texts go beside the files.

## Its limits tonight

- Nothing more is downloaded; `main` is not touched; nothing is pushed from this branch.
- **No entry is added to `ALLOWED` or `AUDITED`.** `tests/repo/test_offline_policy.py` and `test_code_audit.py` may fail on this branch for the
  page's script tags, `blob:`, `data:` and what the build imports. Never dodge a checker by writing a thing another way. List each finding in the
  Comments with the reason an entry would give, for the user. Any other failure is a fault.
- This branch isn't merged into toolbox-9 or dev until the user has read that list and chosen.

## Done when

- `tests/test_builder_page.py`: the page's Hive equals the Toolbox's, byte for byte, and its rows equal the check's, for each step, function, Copilot
  example and saved drawing, in a real browser where one and Pyodide's files are there, and skipped with the reason where not.
- A test that fails when the page's script holds a formula, a filter, a group or a join worked out in JavaScript again.
- Without `builder_files/` the page opens, draws, saves, and says what is missing.
- An 8.13 and a 9.0 Project upgrade to it; `check()` tells an old page.
- Seconds to start and for a change, measured in Edge, Chrome and Firefox, and written in the Answer.
- A beginner draws a query and copies its Hive from the page alone (the beginner reader).

## Files

- `sqlglot_composer/builder_page.py`, `builder_open.py`, `html_page.py`, `project*.py`, `upgrade_*.py`, a new module in `sqlglot_composer/workbooks/`
- `tools/` for the build with Pyodide's files, `tools/toolbox_registry.py`'s line for a new module; `tests/`, `tests/snapshot/` apart
- the README template, how-tos, `CHANGES.md`, `CONTEXT.md`, `docs/adr/0019-*`; what the tools under `tools/` write
- not `workbooks/check.py`, `formulas.py`, `power_query.py`, `reader.py`, `hive_executor.py`, which ticket 60 is changing now: read them, call them, and
  name in the Comments what they lack

## Comments

- The prototype: `prototype/toolbox-9-57`, commit b358e96c; read it with `git show b358e96c --stat`. Its ways round what a browser refuses are
  proven: take them. The site it built is in `.eval-local/builder-prototype/`.
- 2026-12-24: it worked, with one converter, in three browsers, but asked the offline policy for exceptions and brought 8 MB of Python. The user chose a notebook
  instead: everyone it is for can open the workspace. Never merged; the branch is kept until 64 lands.
