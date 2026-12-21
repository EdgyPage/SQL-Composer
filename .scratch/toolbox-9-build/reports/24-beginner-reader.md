# Ticket 24 beginner reading

The changed user-facing text. Paths below are relative to `sqlglot_composer/`.

1. **Stuck** — `upgrade_admin.py:121` “The entry at {when} needs a heading and a Call line.” The sample in `tests/test_upgrades.py:1739` already has both. I expected the message to identify what was missing after `project.start()`. I would keep checking the two lines I already had.
2. **Stuck** — `upgrades.py:975–976` “The Upgrade needs a folder in the Project at that path.” “Check that folder before running the Upgrade again.” A link opens like a folder on my computer. I couldn’t tell what to change. The separate occupied-file message at lines 987–988 gives a clear next action.
3. **Stuck** — `upgrade_admin.py:80–81,103` “Restore the missing or damaged entry” and “The first row needs the columns {in_words(columns)}.” If `admin/log.csv` is my unrelated spreadsheet, there’s no damaged entry to restore. I couldn’t tell whether to move my file or change its headings.
4. **A reread** — `upgrades.py:177,1068,1110` “which this version no longer has” and “added {path}”. Seeing `admin/log.csv` archived and then added under the same name made me wonder whether the new log started empty. I expected the checklist to say where my earlier entries went.
5. **A reread** — `project_9.py:73` “when”, “kind”, “table”, “what” and `upgrade_admin.py:132,172` “action”, “sent”. I expected one table per row. Several names share a cell, and a table mentioned in an action might only have been read. I looked up “Admin log” in `CONTEXT.md:563–568` and still needed to work out which rows show writes.
6. **A moment** — `upgrade_admin.py:150` “The Hive needs a line with {fence} at its end.” I initially thought the backticks belonged in my SQL. They close the log’s code block.

**Costliest first** — 1, 2, 3.
