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
- **Tests phase, 2026-12-24.** The seam in Python is `workbooks/builder_answers.py`'s `answer(workbook, asked)`, JSON out (`tests/test_builder_answers.py`,
  whose docstring gives its shape). The seam in the page is `askToolbox(workbook, asked)` and `workedOut()`, which `tests/builder_browser.py` lists with
  every element it reads; under node this Python answers `askToolbox` (`tests/test_builder_page.py`). `tools/builder_files.py`'s
  `write_pyodide(pyodide, builder_files)` is `tests/test_builder_files.py`'s. On disk: `tests/test_admin.py`, `test_project_check.py`, `test_upgrades.py`.
  - **Real browsers are opened by hand:** the offline hook refused a test that starts one (`subprocess.run` in `tests/builder_browser.py`), and no entry is
    added tonight. `tests/test_builder_in_browsers.py` writes `.venv/browser-test/admin/check.html` once `builder_files.py` is there, and reads what it saves in Edge, Chrome or
    Firefox. For the user: an entry for that call would let the test open Chrome itself, without a window. Tried on 57's site: Chrome took 8 s and closed itself; Edge ran it
    but never closed, so it needs a time limit.
  - Changed on purpose: the tests of the page's own preview went, with the JavaScript they tested; an Upgrade at 9.0 now writes an old page again, where a test held that
    it left it; `test_the_offline_policy_...` in `test_builder_page.py` lets through the page's own `builder_files/`, `blob:`, `data:text/javascript` and `import(` alone.
  - Lacking in the check's executor, for ticket 60: `TEXT([@dt],"yyyy-mm")` gives `2026-09strict`, a wrong value and not a ?.
  - `Shown.answer` reads `workedOut` only where the page has it, so the older tests ran before it was built: once it is there, take the `typeof` out.
- **Implement phase, 2026-12-24.** Built `workbooks/builder_answers.py` (`answer`, and with `{"open": true}` a workbook's steps to draw), the page with Python in a
  worker, `builder_page.builder_files()`, `tools/builder_files.py`, and what `start()`, `upgrade()` and `check()` do with the files. Opened in Edge, Chrome and Firefox,
  headless, with every host blocked, all 102 works give this Python's Hive and answers.
  - Seconds from opening the page to its first Hive, three runs or so each on a busy computer: from the text, Chrome 5.8 to 13, Edge 5.8 to 11, Firefox 4.2; with the
    compiled form kept (IndexedDB takes it from a page on disk in all three), Chrome 4.7, Edge 4.4, Firefox 3.6. A change: 0.1 at the median, 1.4 at most.
    Chrome gives every page on disk one store, so another page on disk could change that form; nothing pasted is in it.
  - Choices: a refused formula saves and shows as NULL with why, as the converter has it; a filter's value on a column a step made is read as typed, text in double quotes; a query's
    Table is saved with one row of ? where the Toolbox hasn't answered; `check()` is silent when the whole `builder_files/` is left out, as the page says it.
  - Before 60 merges, a date or a blank in a query's Table can still make the saved workbook convert otherwise than shown; tried with 60's converter, they agree. 60's
    `tests/test_one_copy.py` tests the JavaScript preview this ticket deletes, and must change in that merge.
  - The check's executor lacks, with 60 in: ADD_MONTHS, LAST_DAY, INITCAP, REPLACE, DAYOFWEEK, a CAST of text to a number, and CONCAT_WS of a number. Each shows ? with why. `check.py`'s
    `_run_over_the_workbook`, `_query_of`, `_column_types`, `_hive_value` and `_NotRun` are imported as they are: they want public names.
  - `tools/pyodide_LICENSE.txt` is the MPL-2.0 text, taken from the copy Firefox installs, as nothing may be downloaded.
  - **For the user, what each entry would say** (none is added): `admin/builder.html`, page reference: five `src=` ("loads the scripts beside it in builder_files/, which the Toolbox writes"),
    `data:text/javascript` ("starts Python in a worker made from the page's own text") and two `import(` ("loads Pyodide from what builder_files/ holds, by a blob address").
    `tools/builder_files.py`, encoded payload: `base64` and `gzip` ("packs Pyodide's files into scripts, as a page on disk loads nothing else; it decodes nothing"): the only
    two findings those checks give of the repo now, in `test_code_audit.py`. `sqlglot.js` holds sqlglot's own links and names (`https://` 304 times, `eval(`, `fetch(`), only as text, in a user's Project.
  - Left undone, outside Files: `tools/example_project.py`'s `_tidy` must take out `admin/builder_files/` (4 MB, and sqlglot's links in user-copied code) before the Example projects are
    written again; until then nine how-tos fail, as `project.check()` names their old `builder.html`, and
    `docs/main/how_to.html` isn't written again, as it would hold those lines: write it after them. `tools/workflows_page.py` still says the builder writes no Hive, and
    `docs/agents/standards.md`'s "Offline" that a page loads nothing beside it.
- **Fix phase, 2026-12-24.** Listed `check.py`'s five private names in `test_dead_code.py`'s `PRIVATE_SEAMS`, as `check.py` is closed to this ticket: public names there
  would take them out again. `test_export_clean.py`'s README test now knows the files `start()` writes in `builder_files/`, read from `builder_page.builder_files()`.
  - Blocked, on the user's OK: `test_the_repo_reads_clean` needs the two `AUDITED` entries above in `tools/code_audit.py`. The seven Example project and page tests need the Example
    projects written again. That needs entries for `admin/builder.html`'s own eight page references in each project, and either `_tidy` in `tools/example_project.py` taking out
    `builder_files/` (then `test_the_project_holds_each_file_start_makes` must leave that folder out) or entries for `sqlglot.js` too. Tried on `starter` in a scratch folder: the
    audit of it gave over 300 findings. So the Example projects weren't written again.
  - The snapshot errors left are new text alone. One must not go into the snapshot: `test_copilot_files.py`'s "admin/builder.html differs from what the Toolbox..." comes from the
    old Example project, and goes once that is written again.
- **Review fixes, 2026-12-24.** Fixed: finished shapes keep their rows while a later one is unfinished, or while Save refuses the table's name, with no Hive shown
  (`finishedWorkbook` in `builder_page.py`); the drawing's width set through `element.style`; `_write_builder_again`, `_with_known_functions`, `pieces_left` and
  `tables_to_keep` as names; `_columns_that_stop` gives back each reason and changes nothing it is given; the two expressions to unpick. The page's `workedOut` is now
  `showAnswer`, so the seam above is called that.
  - An opened workbook whose Keys sheet names a Table made after the unfinished shape still shows no rows until that shape is finished: Keys can change a shape's Hive.
  - Opened again in Edge, Chrome and Firefox, headless, with every host blocked: all 102 works give this Python's Hive and answers. Seconds to the first Hive: 5.6, 5.8 and
    4.5; a change 0.07, 0.08 and 0.16 at the median, 0.7, 0.9 and 1.1 at most.
  - Declined, the browser check opened by hand: the offline policy lets no test start a browser, and no entry is added tonight. The equality in a real browser is tested by
    `test_builder_in_browsers.py`, on what the browsers save; it skips, with why, where that isn't there.
  - Declined, the Example projects and how-to page: they wait on the user's entries and on `tools/example_project.py`, outside Files, as the fix phase says.
  - Declined, outside Files, each for the maintainer: `docs/agents/standards.md`'s "Offline" and "No build step" should state the builder's exception (it loads only the scripts
    beside it in `builder_files/`, ADR 0019), and its "Type hints" list should name `workbooks/builder_answers.py`; `tools/workflows_page.py`'s "It writes no Hive.".
  - Declined for this phase, the Answer's seconds and the beginner reader: the Answer is the finish phase's, with the seconds above, and the reader has its own phase.
- **Wording phase, 2026-12-24.** The beginner reader's report: [reports/58-beginner-reader.md](../reports/58-beginner-reader.md), as given but for one path, written
  from the repo's top. Reworded: stops 2, 3, 4, 8, 9, 11 (the order of the refusal), 12, 13, 14, 15, 16, 17, 18 and 19; in stop 1, what the missing files are; in stop 6,
  plain words beside each total, as the joins have (`AGGREGATE_WORDS`).
  - Left for the user: where a user gets Python's files for the page (1); the name typed under Save, not used where only New columns are drawn (5); a count among the
    totals (6); a new Group starting as the sum of the last column, a date in the sample (7); `2026-09strict` (10, ticket 60's executor); a mistyped column called
    something the Toolbox can't convert, and what to do after a refusal (11); a way to take a table off the page (4).
- **Merge and the coordinator's list, 2026-12-24.** The merge of toolbox-9 (53, 60, 61) is resolved, staged and not committed.
  - **One copy.** `tests/test_one_copy.py` keeps its Hive facts, its converter cases and its workbook values. Its differential now holds the Toolbox's answer to the page
    against the third opinion, and found one fault: NaN and Infinity were shown as NULL. They show as Hive writes them.
  - **Nothing stored.** The compiled form kept in IndexedDB is out, and ADR 0019 says why.
  - **The reader's stops.** 4: a table has "Take this table off", refused by the name of the shape that uses it. 5: New columns alone are saved with a query that loads
    their Table under the name typed; the Hive is the same. An opened workbook of formulas alone keeps its Table's name until a query's step is added. 7: a new Group totals the
    last number column, or none. 11: a refusal is a whole sentence that ends in what to change; a mistyped column is said to be no column of its table, with the nearest name.
    Left: 1 (the user's), 6 (ticket 55's).
  - **The drawing** goes on in a row below, as many boxes to a row as fit beside an open panel, so a click moves none. Seen at 1,360 by 900 in Edge: six shapes and a joined
    table whole, no sideways scroll. **The Hive** isn't shown again in the last shape's panel.
  - `check.py`'s five names are public (`query_of`, `run_over_the_workbook`, `column_types`, `hive_value`, `NotRun`), their `PRIVATE_SEAMS` lines gone; nothing else there changed.
  - **Outside Files:** `tools/example_project.py`'s `_tidy` takes out `admin/builder_files/`; `tools/how_to_page.py`'s `example_project` gives a how-to's copy those files, as a
    Project has them; `tools/workflows_page.py` and `docs/agents/standards.md` say what is now true. `example_projects/`, `docs/main/` and `copilot/` were written by their tools.
  - Still wrong, in `hive_executor.py`, ticket 62's: `TEXT([@dt],"yyyy-mm")` gives `2026-09strict`, shown as if it were right.
  - **In real browsers,** headless, every host blocked, nothing kept from before: all 102 works give this Python's Hive and answers in Edge, Chrome and Firefox. Seconds to the first
    Hive 6.2, 5.9 and 4.9; a change 0.09, 0.09 and 0.12 at the median, 0.9, 0.9 and 1.3 at most.
- **Merge of toolbox-9 (62, 53), 2026-12-24.** `tests/test_one_copy.py` lost what compared the JavaScript preview, `THE_PREVIEW_DIFFERS` with it, and kept every converter test, the
  random chains and the page's answers against the third opinion. `TEXT([@dt],"yyyy-mm")` now gives `2026-09` in the page, by 62's executor.
  - `day_read_from` is in `core/shared.py`, with its row in `docs/agents/standards.md` (62's review finding).
  - A blank number read as text is no text: `[@n]&"!"` is `CONCAT(COALESCE(CAST(n AS STRING), ''), '!')`, so `!`, and the same in `LEFT`, `UPPER` and the other text functions
    (`text_operand_hive`). `LEN` and `TRIM` keep their Hive, and are now marked M1 beside F5. File 11's M1 says so.
  - Not done: `TEXTJOIN(",",TRUE,..)` leaves out a blank in Excel, where `CONCAT_WS` with `''` keeps its comma; it did before for a text, and a blank number now does the same.
  - `tests/snapshot/` doesn't know the new Hive and messages: the whole-suite run writes it.

### What the user is asked

No entry was added to `ALLOWED` or `AUDITED`. Until each finding below has one, these fail: `test_the_repo_reads_clean` in `test_offline_policy.py` (32 findings) and in
`test_code_audit.py` (2), `test_the_page_comes_from_the_page_module_and_keeps_the_html_standard` in `test_example_projects_page.py`, and `test_export_clean.py`, as the export to
main refuses. With these findings alone left out, in a scratch run, all 150 tests of `test_export_clean.py` pass.

The Example projects are read as code a user copies, where `offline_policy.py` counts every finding, whatever `ALLOWED` holds (`_not_allowed`). So 1 below needs that rule changed
for the builder page too, not entries alone.

1. **The builder page, `admin/builder.html`**, 8 findings, once in each Example project (16). Each reason is what its entry would say.
   - `<script src="builder_files/...">`, five times (`toolbox.js`, `sqlglot.js`, `pyodide.js`, `pyodide_wasm.js`, `python_library.js`): it loads the scripts beside it, on this
     computer, which the Toolbox and `tools/builder_files.py` write.
   - `new Worker('data:text/javascript;...')`: it starts Python in a worker made from the page's own text, as Edge and Chrome refuse a module worker from a `blob:` on disk.
   - `await import(...)`, twice (`pyodide.mjs`, `pyodide.asm.mjs`): it runs Pyodide from what `builder_files/` holds, by a `blob:` address the page itself made.
2. **`docs/main/example_projects.html`**, the same 8 for each of the two Example projects (16): the page shows the text of every file of an Example project, the builder's too,
   escaped, so none of it runs. This one goes to main. Either it gets entries (it shows the builder's text and runs none of it), or the page names `builder.html` without showing its
   4,800 lines for the two, which nobody reads there. That second way takes the findings off the page, so it is the user's to choose, not done here.
3. **`tools/builder_files.py`**, 2 findings, `import base64` and `import gzip`: it packs Pyodide's files into scripts, as a page on disk can load a script and nothing else; it decodes
   nothing.
4. **A browser started by a test**, not built: an entry for `subprocess.run` in `tests/builder_browser.py` would let `test_builder_in_browsers.py` open Edge, Chrome and Firefox itself.
   Without one a person opens the page, as that file's docstring says.
5. **Not findings, but to know.** `sqlglot.js`, in a user's Project only, holds sqlglot's own text: `https://` 304 times and `eval(` 6 times, none of it called by the page. The page
   writes the Office file format's names as `'http:' + '//...'`, two pieces, since ticket 20, so that it holds no web address (ADR 0019 says so): written whole they would each be a
   finding, with the reason "a name inside the .xlsx file, never loaded". Should they be written whole, with entries?
6. **Where a user gets Python's files for the page** (the reader's stop 1): Pyodide's files are in no commit, so a new Project shows no Hive until someone gives it a
   `builder_files/` that has them.
- 2026-12-24: it worked, with one converter, in three browsers, but asked the offline policy for exceptions and brought 8 MB of Python. The user chose a notebook
  instead: everyone it is for can open the workspace. Never merged; the branch is kept until 64 lands.
