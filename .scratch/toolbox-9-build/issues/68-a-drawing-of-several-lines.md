# A drawing of several named lines

Type: task
Status: resolved
Blocked by: 67
Size: M

## Question

A drawing is one line of shapes. Hive that makes two results and joins them can't be drawn. Of the 31 queries of ours, in 300, that don't fit one line, this alone stops 11.

## Settled

With the user, 2026-12-24: yes, simply.

- **A drawing holds one or more lines, each named.** A line starts from a table or from another line; a Join or a Stack may take either. The last one is the result, unless another is chosen.
  Lines that would read each other in a circle are refused, naming them.
- **In the Hive a line is a CTE,** named as the line is, by the way the conversion writes a workbook's queries that read each other. A CTE read once and simple enough goes into its reader, as
  the Toolbox's lean Hive rule has it. In the workbook a line is a query of its own.
- The picture shows each line as a row with its name, and an arrow where one feeds another. A line can be added, renamed, and taken out when nothing reads it. Undo covers it.

## Done when

- Two totals joined, one line stacked on another, and a line read twice each give the Hive expected, and rows equal to the executor's.
- A drawing of one line saves the bytes it did before.
- Save as Excel and open again gives the same lines.

## Files

- `sqlglot_composer/sql_builder/`, `sqlglot_composer/workbooks/`, `tests/`, docs, `CHANGES.md`; what the tools write

## Comments

- **Built, 2026-12-24.** `tests/test_sql_builder_lines.py`, new, draws through the controls: two totals joined, a line stacked on another and a line read twice, each its SQL, its rows by hand, and the same lines and bytes when opened
  again. 96 one-line saves of `test_sql_builder.py`'s drawings and Copilot's examples, new and opened again, have the bytes they had before. A script of 170 random drawings of one to four lines found none that opened differently.
  - The shape: `Line(name, start, shapes)`, `Drawing.lines`, `Drawing.result`. `Drawing.final` is gone, and the method `result()` is `answered()`. `shown` is the line worked on, whose `start` and `shapes` are the drawing's;
    `on_line(name)` is the drawing with another shown. `builder_answers.answer`'s `open` gives `lines` and `result`; its `shapes` are the saved line's.
  - Chosen here: a circle is refused at the choice that would make it; a line that comes to read a later one moves after it; an unfinished line stops only the SQL of those that read it, and the Excel file; Undo goes to the line it
    changes; the controls of several lines show once there are two; lines may be read in a formula too.
  - Two lines of text on the Power Query sheet name the lines and the one saved, as nothing else tells a line that starts another from one line of two queries. A workbook with neither opens as one line where it did before.
  - "A CTE read once and simple enough goes into its reader" is `lean_ctes` as it stands: a line that reads another and adds to it keeps the CTE.
  - Changed in the conversion, for every workbook: a step, a column or a field named as another query is no longer taken to read it, which made a needless CTE, or a loop that isn't there; and formula columns on a query that only
    loads a Table read that Table with no query in brackets.
  - The two lines of `controls.py` and `builder_answers.py` too long for ruff are changed as ticket 67's worktree changes them, so the two merge.
  - Seen in JupyterLab 4.7.0 at 1,360 by 900 and 1,000 wide: with several lines 330 pixels of the picture are in sight, scrolled to the end where the line worked on is low. A line in the middle of a very tall drawing may be out of sight.
  - `docs/main/examples.html` written again by its tool.
  - Left: the snapshots; the code review and the beginner reader; and how-to 33, which 67 left too, says nothing of lines.
- **Attacked, 2026-12-24: 8 faults, each real, each fixed, tests first.** The new tests are in `test_sql_builder_lines.py`, and `test_workbook_hive.py`'s `LEAN` for the last.
  1. A rename that makes a circle is refused by name, and nothing changes. A line added under a name a formula waits for stands before its reader.
  2. A formula that reads its own line before a later step is an unfinished shape that says so; `SUM(b[mins])` with no step after it works as before. A loop no control shows, through a Table between two queries, is said, and
     Save as Excel refuses it, as it does anything the conversion can't read.
  3. The note after Save as Excel names the tables `convert_workbook` makes, where they aren't the saved line alone, and points to the `.hql` for a line another reads. The conversion itself is unchanged: whether it should make the
     line saved alone is the user's to say.
  4. A line, one alone too, is refused `Keys`, `Parameters` and a name that starts with a digit, which Excel gives no Table. Words of M, such as `error`, now work, written `#"error"`; so do pasted tables of such names, and
     `2026_runs`. A pasted table is refused `Keys` and `Parameters`; a file `keys.csv` loads as `keys_2`.
  5. A line renamed, by a shape put in or by its name, keeps the shape chosen.
  6. A line its own formula names keeps its name. So does a table a formula names, the same fault in `rename_table`.
  7. `columns_read_after` matches a column to the CTE it is read from; a CTE only counted keeps one plain column. Two faults beside it are closed too: a CTE of one row of totals always keeps a total, and a column its own ORDER BY or
     HAVING reads by its alias stays.
  8. Add a table takes a name no table and no line has.
  - 650 random drawings, 626 of them saved: each opened again to the same bytes, no CTE carried an unread column, and 945 queries gave the same rows lean as before. The Hive of the Excel evaluation's tasks and the workbook
    fixtures is unchanged.
