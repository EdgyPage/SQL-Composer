Beginner reader, ticket 37 (the builder saves only what is true)

Scope: the changed help, "still needs" lines, status messages, docstrings and Workbook check line, in .claude/worktrees/t9-37-true. I ran the generated page under node on small pasted tables to see each message as a user gets it. I did not reread the unchanged cheat sheet or a Worked example. No docs/, copilot/ or CONTEXT.md text changed. I edited nothing.

STOPS

1. sqlglot_composer/workbook_check.py:241 and :108. The report said:
   "mart_dev.result, from Excel Table "result": not checked: the builder worked its rows out as a preview, so they aren't Excel's results. To compare it by hand, run its table's preview() on your warehouse and look for the same rows in the workbook, though the warehouse's rows may have moved on."
   Expected: what to do so the table can be checked, or that nothing is wrong. Confused: the first sentence says the workbook's rows aren't to be trusted, and the next sends me to compare with those same rows. An unknown value is also saved as an empty cell, so a hand compare would show false differences. "preview" also means two things here: the builder's rows, and the table's preview(). The fixed ending (BY_HAND) fits the other "not checked" reasons but not this one.
   Held: stuck.

2. sqlglot_composer/builder_page.py:1895. "The table runs still needs a change to its column names: the line below its rows says which." and, at 1592, the Filter box says "still needs: the rows before".
   Expected: the box I drew to say what is wrong. Confused: "still needs: the rows before" isn't something I can do, and I had pasted rows. "Below its rows" is ambiguous: rows show in the paste box, in the drawing's first box and in the side panel. The line is under the paste box. The first box of the drawing carries no hint. "the line under the box you pasted runs into" would be quicker.
   Held: a reread, then a search of the page.

3. sqlglot_composer/builder_page.py:144-145. "They are a preview: ? is a value this page can't work out."
   Expected: to learn whether ? means I made a mistake. Confused: it doesn't say whether the Hive will still work it out. Three cases show the same ?: a date plus 1 or IFERROR, which the page can't do; 60/0, which has no answer; and text times 2, which is wrong. The script's own comment says "the Hive does", but the user never sees that. The formula field's note (line 1801) says to check the formula on converting, which is the nearest help.
   Held: a reread.

4. A Filter on an unknown value, builder_page.py:815-826. With next = [@dt]+1 and a filter next > 2026-09-01, every cell of every row became ?, even job_id, status and dt.
   Expected: the row with ? only under next. Confused: it looked as though my data was lost. Nothing on the page says ? across a whole row means "this row may or may not be kept".
   Held: stuck until I read the script's comment at 778.

5. builder_page.py:138-140. "Each column's type is read from its rows. Digits with a leading zero or in quotes stay text."
   Expected: "mins" with 12, n/a, 40 to stay numbers with one blank. Confused: one text cell makes the whole column text (the comment at 414 says so, the help doesn't), so mins > 10 is compared as text, with no warning; only "mins: text" under the paste box shows it. The preview kept 12, n/a and 40. Also not said: digits too long for a number stay text too.
   Held: a reread.

6. builder_page.py:303. Pick, with run_id renamed to Job_ID: "choose another name for job_id: there is a column Job_ID already".
   Expected: it to name the one I had just typed, Job_ID. Confused: it blames job_id, the column I hadn't touched, because the later of the two is named. It also never says that upper and lower case count as the same name, so "Job_ID" and "job_id" look like two names. The pasted header id,ID gives the same puzzle: "choose another name for ID: there is a column id already". A few words, "(case doesn't count)", would settle it.
   Held: a reread.

7. builder_page.py:1024. "change the column names of jobs as the line below its rows says", shown on a Join's box and in its side panel.
   Expected: "its rows" to be the rows in the side panel. Confused: the sentence is hard to parse ("as the line ... says"), and in the panel there is no such line.
   Held: a reread.

8. builder_page.py:465. "rename run-id in the first line with letters, digits and _ alone, such as run_id".
   Clear for run-id and 2026 total. Two odd results: a header in Japanese suggests "such as _", and pasting run-id beside run_id suggests run_id, which is taken, so following it earns a second refusal. "alone" for "only" took a second look.
   Held: a moment.

9. builder_page.py:462. "Still needs: name each column", for a first line of id,,mins.
   Expected: which one. It gives no position, though the other lines name the column. An extra comma at the end of the line would be hard to spot.
   Held: a moment.

10. workbook_check.py:87. "Rows worked out by the builder, not by Excel: result", a line on the saved workbook's Power Query sheet.
   Expected: a note to me. Confused: "the builder" isn't in CONTEXT.md as a page (it appears only as a word to avoid for Statement), and the line doesn't say it must stay. If I tidied it away, the check would compare the preview as Excel's results.
   Held: a moment.

11. workbook_check.py:31-33, module docstring. "A line of the page's own in the workbook, which starts with PAGE_ROWS_LABEL, names each."
   Confused: "names each" lost its noun (each Table), and the bullet doesn't say the Table's Total Row is skipped too. This bullet also stands alone after a blank line, unlike those above it.
   Held: a reread.

12. builder_page.py:1-6, module docstring. "one HTML page ... where ? is a value the page can't work out".
   The preview sentence is clear, but the first sentence starts with ticket and planning numbers I can't look up.
   Held: a moment. The opening is older than this ticket.

READ WITHOUT A STOP
- "as CSV or as copied from Excel": tabs just worked, with "Smith, Jo" kept whole.
- "MINS is a column already: leave it out" on a Join.
- "A table's name must be letters, digits and _, and not another table's name."
- The Hive in the tests read as I expected: ok = TRUE, code = '001', and the table named Source joined as ops.Source AS j.

THE THREE THAT COST THE MOST
1. Stop 1: the Workbook check says the builder's rows aren't Excel's, then tells me to compare by hand with those rows.
2. Stop 4: a filter on an unknown value turns every cell of the row into ?, with no words on the page saying why.
3. Stop 2: a header to rename shows on my shape as "still needs: the rows before", and "the line below its rows" doesn't say where to look.
