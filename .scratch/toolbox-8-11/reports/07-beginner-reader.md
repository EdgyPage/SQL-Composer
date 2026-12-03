# Ticket 07, Nothing left behind: the beginner reader

Run 2026-12-03 on Opus, over the uncommitted change on top of dev 4d50566c (`git diff dev`),
before the wording fixes the ticket's Answer lists. It ran scratch Projects in `<scratchpad>`:
check() with a reference written by hand, a stray batch folder and a fresh/ copy; the two
remove calls check() names, which both worked; and new_table refused inside a list.

## Stops

1. `sqlglot_composer/project.py` (check()'s docstring): "Not registered, made by hand or left
   behind." Left behind by what? A refused action now "leaves your files as they were", and
   only a private docstring says the strays come from before 8.11. CONTEXT.md's Registry
   entry still says "made by hand". A reread and a lookup.
2. The refusal "Nothing was written: a Project action that stops leaves your files as they
   were." For `new_table(["mart_dev.a", "mart_dev.b"], queries=...)` with b's DESCRIBE
   failing, the note under it says "Done before it, and kept: mart_dev.a", and its fix, "run
   this again", is then refused for mart_dev.a with FileExistsError. Stuck.
3. check()'s fresh-copy section: "A fresh copy convert wrote" read as one noun; "With
   overwrite=True, that takes each copy": does the copy replace my file? What goes in the
   `...` of `project.convert("other", ...)`? Stuck.
4. One folder named twice: under "a Conversion folder left behind ...
   project.remove_conversion" and its fresh copy under `project.convert`, with nothing saying
   which first. A reread.
5. new_table's docstring: "any refusal once its Table references are added takes them back:
   a table refused leaves nothing written": "once" meant "after", and it seems to clash with
   "which were done before it, which stay done". A moment.
6. convert's docstring: "for you to compare, first moving the fresh copies of the run before
   into admin/removed/": "the run before", and the steps told backwards. A reread.
7. How-to 08: "with the call that mends it:", over output with two calls joined by "or". A
   moment.
8. check()'s docstring and the how-tos wrap lines that repr(project.check()) prints whole. A
   moment.
9. check()'s docstring: one sentence of five clauses joined by "and each". A reread.
10. "archive it with its remove call": archive, but the call says remove. A moment.

## The three costliest

1. Stop 2: "Nothing was written", then a note that mart_dev.a was done and kept, and "run
   this again" refused.
2. Stop 3: the fresh-copy section: what the `...` holds, and what "takes each copy" does.
3. Stop 1: "left behind" explained nowhere a user sees; the glossary says only "made by hand".
