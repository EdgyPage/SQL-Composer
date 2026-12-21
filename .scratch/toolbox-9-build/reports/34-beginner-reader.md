### Ticket 34 · Beginner reader

Paths below are relative to `sqlglot_composer/`. I followed the new calls and messages alongside `worked_examples/statements/saved_table.py`.

1. `project_9.py:307` “between from_table and to” — **moment**. I expected the middle tables. Do both named tables change too?
2. `project_9.py:310` “Leave out a table by name” — **reread**. Can I skip the only table connecting two others? The refusal at `column_changes.py:305–307` clarified that another path must exist.
3. `project_9.py:311` “only its local file changes” — **reread**. I looked up Table reference and Saved table. Does “only” apply to the source, or will the whole operation stay local?
4. `project_9.py:313` “each proposed file edit and ALTER” — **moment**. I looked up Admin statement to work out what ALTER changes.
5. `project_9.py:322` “edit the two SELECTs” — **stuck**. I looked up Decision. Neither cell contains a SELECT. Do I edit before calling `run()` or after it creates the Decision line?
6. `column_changes.py:756–760` “write the Run days” and “A Rebuilt table waits” — **reread**. I looked up both terms. Do two days replace the complete table twice?
7. `project_9.py:386`, `column_changes.py:57` “change = project.change_column” — **stuck**. The preceding note says “add” the dictionary entry (`core/tables.py:1908`). Should I do both? Editing first leads to “already has” at `column_changes.py:375`.
8. `column_changes.py:506` “In preview() and write(), {action}” — **stuck**. For a total, should I group by status, choose one status or calculate something? What am I confirming with `True`?
9. `schedule/backfill.py:64` “Check both SELECTs against columns=” — **reread**. The Worked example leaves `dt` out when `partition=` supplies it. Should I add it here?
10. `column_changes.py:815` “Later values can shift” — **reread**. Could yesterday’s values appear under the wrong headings? Does this warning apply to my file format?
11. `column_changes.py:823` “days=days” — **moment**. Copying the earlier example leaves no `days` variable.
12. `column_changes.py:145,585` “finish the ALTER” and “Check DESCRIBE first. Send this only if…” — **stuck**. Am I supposed to send SQL myself before repeating the two cells? I was worried about sending the same change twice.

**Most costly, in order** — 7, 12, 8.
