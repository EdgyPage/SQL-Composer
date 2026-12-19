# Beginner reader: ticket 07, the 8.12 raise (2026-12-19, Opus)

Read as a beginner on 8.10 or 8.11 upgrading: CHANGES.md's 8.12 section, the README
template's Update section, how-to 28, `project.upgrade`'s docstring, and `to_8_12` with its
checklist lines. Ten stops; the reader edited nothing.

1. How-to 28 step 4 said "here twelve" steps; the report above it now shows thirteen.
2. CHANGES.md said any Project since 7.1 upgrades "with nothing to change by hand", while
   how-to 28's own output shows 8.0 leaving two changes.
3. "A Project 8.10 or any older version since 7.1 last wrote upgrades straight to 8.12"
   misreads as "8.10 wrote upgrades"; 8.11's notes word it plainly.
4. "read 8.11's notes below too" covers only an 8.10 user; an older one needs each version's.
5. "which its step 1 passes" (CHANGES.md, the README, how-to 28, the checklist): "passes"
   reads as passing a check; nothing shows the call.
6. The checklist line after every Workflow notebook carries the convert-only note, so
   "step 1" under promote.ipynb reads as promote's step 1.
7. 8.12 archives an open batch's fresh copies, which 8.11 kept, with no word to finish
   comparing first or where to find them.
8. `to_8_12`'s docstring: "An open batch's record and a prod copy's follow each file this
   step changed ..." could not be parsed; "each name given" where the docs say "each name
   you gave".
9. CHANGES.md's "What the Upgrade does" left out that each notebook as it was is kept in
   `admin/removed/`, which 8.11's says.
10. `project.upgrade`'s docstring: no stop.

The three that cost the most: 6, 2 and 8.
