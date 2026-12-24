# The Hive page, and the builder as a small site

Type: task
Status: open
Blocked by: 57, and the user's choice there
Size: L

## Question

The way 57 chose, built: an offline SQL composer in each Project.

## Settled

57's Settled, and what the user chooses there. By the coordinator:

- It is not held for 9.0: a Project of 9.0 gets it by an Upgrade, in the version the user names, unless they ask for it in 9.0.
- The Formula workbook stays what the builder saves, and `convert_workbook` what makes a table's file.
- One version of every rule: the page's own formula, group, join and M reading in JavaScript is deleted as the Toolbox's takes its place, and a test
  fails if the page holds a rule of its own again.
- ADR 0019 is amended: what a page from disk can do, and why.

## Done when

- A test holds the page's Hive equal to the Toolbox's, byte for byte, for every shape, every function and each Copilot example, in CI.
- A page from an older Toolbox than the Project's says so.
- The rest written when 57 is answered.

## Comments
- **The user's go-ahead, 2026-12-23, overnight:** "you have permission to build out a builder and get it working so long as you don't need to
  download anything else or add anything to main that breaks the offline policy." So way 1, if the prototype holds, is built without waiting
  for a choice. Its limits:
  - Nothing more is downloaded. `main` is not exported or touched.
  - No entry is added to `ALLOWED` or `AUDITED` on this word: it names neither. What the site needs there is written down for the user.
  - Pyodide's files are not committed or pushed, as a push can't be taken back and the audit would need an entry. They stay on this computer, the
    build takes their folder as an argument, and without them the builder works as it does today and says what is missing.
- **One copy, decided for the night (the coordinator, from `reports/60-one-copy.md`).** "Without them the builder works as it does today" would
  keep both copies. So 58 is built on its own branch with the Toolbox's as the only copy, and dev keeps today's page until the user OKs what
  the site needs in the audit lists and in git. The report's section 3 has the steps.
