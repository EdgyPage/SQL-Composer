# Beginner reader: ticket 01, convert stops before it overwrites

Run 2026-12-19 on the newest Opus, over the text a user sees: the stop's message, what
`project.check()` says after it, the report once answered, the refusal for an answer naming a
file convert doesn't write, the warning for `overwrite=True` (captured from a run of the
ticket's test scenario), the convert notebook's names cell and step 1, `project.convert`'s
docstring paragraph, and check_project's text. It advises only.

## Stops

1. **The stop's fix, "Then run step 1 again".** The notebook says to run "Run up to your
   Decisions" again, which runs step 1; and the stop never said to save the notebook after
   pasting, which the run cells need. Stuck. *Fixed:* "Save the notebook, then run "Run up to
   your Decisions" again, which runs step 1 with it".
2. **Every line proposed "overwrite", even a file you changed yourself.** Expected a file of
   your own to default to "keep". Reread. *For the user:* map Q27 settled each line as
   "overwrite" with its warning; changing it is a design choice.
3. **"as this batch last wrote it, from other Hive".** Why is a file still as the batch wrote
   it a conflict? Reread. *Fixed:* "as this batch last wrote it, and the scripts now give it
   other contents".
4. **Each comment said what "overwrite" does as a fact ("replaced, ...")**, wrong once the
   line is changed to "keep". A moment. *Fixed:* each says '"overwrite" replaces it, and moves
   ... to admin/removed/'.
5. **"Every file of the batch is listed here at once"** read as every file the batch writes.
   A moment. *Fixed:* "Every such file of the batch's scripts".
6. **Can "all_files" be mixed with single files?** Only the docstring said so. Reread.
   *Fixed:* 'A line "all_files": "overwrite", or "keep", answers every file no other line
   names.'
7. **batch.md moved to admin/removed/ though OVERWRITE never listed it**, against "never
   writes over a file without your answer". Reread and a look-up. *Fixed:* the stop's "Why"
   says the batch's own batch.md and scripts/, still as it last wrote them, are moved and
   written again without asking.
8. **The overwrite=True warning: "convert answers each file".** You answer, not convert. A
   moment. *Fixed:* "you answer each file convert would write over".
9. **Which path names a finished folder in OVERWRITE?** Only the stop's own block shows it. A
   moment. *Left:* the stop lists the folder's path itself, as every other line.
10. **The names cell's comment "left {}, step 1 stops ..."** read "left {}" as a value. A
    moment. *Fixed:* "while it is {}, step 1 stops ...".

Clean: check_project's text, the refusal for an answer naming a file convert doesn't write, and
step 1's call.

## The three costliest

1. Stop 1, which cell to run and that the notebook must be saved (fixed).
2. Stop 2, "overwrite" proposed for a file you changed (the user's call).
3. Stop 7, batch.md moved without being asked (fixed in the message).
