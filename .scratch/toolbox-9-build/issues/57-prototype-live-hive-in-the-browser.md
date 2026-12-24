# Prototype: live Hive in the browser

Type: prototype
Status: resolved
Blocked by: nothing
Size: M

## Question

Can the builder show the Hive of a drawing as it is drawn, ready to run, from pages opened from disk, with one set of rules? And which way?

## Settled

The user, 2026-12-23: "I don't want features to drift but an actual sql composer in the sql composer library would be pretty cool. Keep in
mind this has to run in a browser. ... it'd be empowering to have the sql be ready to run and explore in the databases. It is possible to have
another page that has sql conversion capabilities. It's also possible to have a small packet of html pages linked by an index file to have an
offline website that keeps the size of the pages down."

- **One converter, or no live Hive.** The user, 2026-12-23: "My primary concern with the builder is maintaining two versions of converter code.
  If we could solve the drift issue, I'd think the design is worth it." So way 1 is the design; way 2 is measured only if way 1 fails, and is
  built only if the user takes its drift knowingly. If neither will do, the builder stays as it is and the Hive is seen after convert.
- **The preview is a second version too, today:** the page works out formulas, filters, groups and joins on the pasted rows in JavaScript, 21
  functions and IF, apart from the Hive. With the Toolbox in the page, the preview is the drawing's own Hive run on those rows, by the executor
  the Workbook check uses (`workbooks/check.py`), and that JavaScript goes. The prototype says if it can: its rows, and its seconds.
- **No drift is the first test.** The Hive shown is the Toolbox's, or the page says it can't show it. No Hive rule is written by hand in
  JavaScript.
- **Ready to run:** real database and table names, asked once for each pasted table; a Copy button; a Copy with a LIMIT, to explore; and the
  Hive as it stands after any one shape, not only the last.
- **A small site:** `index.html`, the builder, and a page that shows the Hive, sharing files beside them, so a page that doesn't show Hive
  stays as small as today's (121 KB).

## What is known

Tried 2026-12-23 in Edge 159 and Chrome, headless, on pages opened by `file:///`. Planning 02 and ADR 0019 said such a page can't load a file
beside it and can't run wasm, which is not so:

| From disk | Result |
|---|---|
| a plain `<script src>` or stylesheet beside the page | loads |
| a link to another page, its `#...` part, and `localStorage` written by one page and read by the other | works |
| WebAssembly from bytes the page holds | runs |
| `fetch` of a file beside it, and `import` of a module beside it | refused |
| `import` and `fetch` of a `blob:` the page made from text or bytes it holds | works |

Firefox was not tried. sqlglot is Python alone, 2.9 MB of it, no compiled part. Pyodide, Python built for the browser, is MPL-2.0; its core
download, `pyodide-core-314.0.8.tar.bz2`, is 6.4 MB. Its docs only describe serving it, and its main file is a module, so it needs the `blob:`
way above.

## The two ways to try

1. **The Toolbox itself in the page.** Pyodide, sqlglot and `workbooks/` with what it needs of `core/`, held as plain script files beside the
   Hive page, each a file's bytes as text. The builder hands it the workbook it would save, and shows what `workbook_hive` gives. No
   rule is written twice, so nothing can drift.
2. **Templates the Toolbox generates.** For each shape and function, Python writes the Hive it gives, with places to fill, when the page is
   generated. The page fills them, a CTE for each shape. Small and quick, but it covers only what a template can.

## Done when

- A throwaway of way 1 runs from disk in Edge, Chrome and Firefox: its Hive equals `convert_workbook`'s, byte for byte, for each step in the
  builder's tests and each Copilot example workbook. Measured: the site's size, the seconds to the first Hive, the seconds for each change.
- If way 1 fails, or is too slow or large to use, a throwaway of way 2, with how many of the functions a template covers.
- The answer names what each way asks of `tools/offline_policy.py` and `tools/code_audit.py`: way 1 ships a large encoded file, which the
  audit is there to refuse, so it needs the user's OK by name.
- The user has opened it and chosen. The prototype stays on `prototype/toolbox-9-57`, and nothing of it is merged.

## Before it starts

The user's OK to download Pyodide's core from its GitHub release, into the prototype alone.

## Comments
- Coordinator, 2026-12-23: the user OK'd the download, and it is started beside 53, as it is throwaway and touches none of its files. The core's
  SHA-256 matches the one its GitHub release gives. 59 rests on its answer: way 1 would also read Hive and M in the page.
- **The user's go-ahead, 2026-12-23, overnight:** "you have permission to build out a builder and get it working so long as you don't need to
  download anything else or add anything to main that breaks the offline policy." So way 1, if the prototype holds, is built without waiting
  for a choice. Its limits:
  - Nothing more is downloaded. `main` is not exported or touched.
  - No entry is added to `ALLOWED` or `AUDITED` on this word: it names neither. What the site needs there is written down for the user.
  - Pyodide's files are not committed or pushed, as a push can't be taken back and the audit would need an entry. They stay on this computer, the
    build takes their folder as an argument, and without them the builder works as it does today and says what is missing.

## Answer

Way 1 works: the Toolbox itself runs in the page, so there is one converter. Pages opened by `file:///`, no server, in Edge 159, Chrome 159 and
Firefox 143, headless; built by one agent and checked by a second, which rebuilt it byte for byte.

- **No drift:** 117 of 117 places in 47 drawings, 25 of 25 workbooks, the 6 steps and the 18 test drawings gave the Hive `.venv`'s Python gives,
  byte for byte, in each browser.
- **Speed**, the computer nearly idle: 4.7 to 5.6 s to the first Hive (Firefox once 8.0), 0.32 to 0.37 s a change. With sqlglot and the Toolbox as
  source, not compiled, 12.7 to 13.4 s to start.
- **Size:** 11.5 MB on disk, 8.6 MB zipped: Pyodide's wasm 4.7, Python's library 3.4, sqlglot 2.4, the Toolbox 0.5.
- **Offline:** no page asked for a web address, with the network off too. The page's own security policy refuses a fetch.
- **What it asks of the lists,** for the user: `code_audit.py`, 5 script files of encoded text, about 11 MB no checker can read inside, and
  imports of base64 and gzip in the build; `offline_policy.py`, the page's script tags, `blob:` and `data:` addresses, and compile and marshal.
- **Found on the way:** rows handed from page to page through `localStorage` can be read by any HTML file on the computer; names typed for
  tables were not checked; Hive was shown where Save refuses the name.

Source: `prototype/toolbox-9-57`, b358e96c, not pushed. Way 2 was not needed.
