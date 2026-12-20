# Beginner reader, ticket 08 (2026-12-19, Opus)

Read the uncommitted diff of ticket 08: the Warning `warn_run_values_not_recorded`, the
Upgrade's mark `JSON_DUMPS_PATCH_8_12`, CHANGES.md's 8.12 bullets, the README's 8.11-to-8.12
bullet and how-to 28's 8.12 sentence. Eight stops; each and what was done about it.

1. **"nothing to change by hand but one mark you may find" while the Upgrade prints "1 change
   for you to make"**, and "one mark" wrong with several files. Fixed: "unless you patched
   `json.dumps`", and "marks the line in each file that sets it, for you to take the patch out".
2. **The mark assumed the patch was in the Run cell, and didn't say what to delete or whether
   leaving it harms.** Fixed: "take out this json.dumps patch and the lines that set it up;
   where it wrapped built.run, keep just results = built.run(query, execute)... the patch does
   no harm until you take it out".
3. **The Warning named "its conversion/run_values.json" without its path, a cryptic reason,
   and "Delete" for an OSError.** Fixed: it names `tables/<table>/conversion/run_values.json`,
   says the convert Workflow's compare reads it, and gives a fix for each case (a file you can't
   open or write, a file that isn't JSON); the reason reads "it isn't a list of each Run
   value's function and its value".
4. **"a date from a Run value this write didn't give, such as today()" unclear, and why a new
   kernel matters.** Fixed: "when a Run value, such as `today()`, had given a date in an
   earlier write but wasn't called in this Python session, as in a scheduled run, which starts
   afresh each time".
5. **"check that table and run the rest" vague.** Fixed: "the statements after the table it
   named never ran: run them by setting `START_FROM` to what the stopped run printed, as a
   run that stops always says" (run_built prints that line on any failure).
6. **"8.10's" when an 8.11 user had it too, and "as a workaround ... did".** Fixed: "in 8.10 or
   8.11", and the sentence rewritten.
7. **The README bullet's long line, and the json.dumps sentence far from "one mark".** Fixed:
   rewrapped; the opening now says "unless you patched `json.dumps`".
8. **`to_8_12`'s "under scheduled_runs/ only marks lines" might worry a reader.** Fixed: "a
   mark is a comment, so a notebook runs as before".
