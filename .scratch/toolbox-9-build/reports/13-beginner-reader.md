# Ticket 13 beginner read

I read the conversion changes and `worked_examples/statements/saved_table.py`.
Paths below start in `sqlglot_composer/`.

1. `onboarding/conversion.py:31` — “editable Saved tables in your Dev Database.”
   **A reread.** I expected warehouse changes, especially after looking up Saved table.
   Lines 36–37 finally ruled them out.
2. `onboarding/conversion.py:40–43` — “A script's last query takes the name you gave”
   and “pass database="ops".” **A reread.** I had to distinguish the final SELECT from an
   INSERT ending in SELECT, then work out that database qualifies input names while DEV
   controls output.
3. `onboarding/conversion.py:43` — “folding it into the queries.” **A reread.** I looked up
   Staging table to see why a temporary table might leave no file.
4. `onboarding/conversion.py:46–47` — “original Hive and drawing.” **A reread.** I expected
   a verbatim script and a picture. The original can contain a rewritten WITH query, and
   I didn’t know where to open `.drawing.json`.
5. `onboarding/conversion.py:48–49` — “change "overwrite" to "keep" for each file.”
   **Stuck.** If I keep my edited `.py` and replace `.hql`, which query wins?
   Only the test at `tests/test_convert_9.py:312–324` showed the edited Python wins.
6. `converting.py:346` — “as the original's INSERT did.” **A reread.** My original was a
   SELECT alone. I wondered why the generated write says INSERT OVERWRITE.
7. `onboarding/conversion.py:391–393` — “Until you answer, the table uses "string".”
   **Stuck.** I expected a sample Hive type and instructions for refreshing the `.hql`
   after correcting it.
8. `onboarding/conversion.py:410` — “How should this table add rows?” **Stuck.** Even after
   looking up History table, I didn't know which strings were valid or whether changing
   WRITE also changes write().
9. `project.py:4941` — “can't convert the batch.” **A moment.** I gave one query. Looking up
   Batch sent me looking for a Workflow folder.

## Most costly, in order

1. Answering WRITE.
2. Choosing mixed keep and overwrite answers.
3. Correcting a guessed type.
