# SQL in, shapes out

Type: task
Status: resolved
Blocked by: 65, 68
Size: L

## Question

The user, 2026-12-23: "I would love if the builder was bi-directional ie you can input sql (if possible) or power query and it returns a shape that would have built it." And on
2026-12-24, of this and 9.0: "comes first. I want 9.0 to be massive."

## Settled

- **In 9.0.** It is also how a saved drawing opens again, as SQL Builder saves Hive alone (67).
- **Paste SQL, or open a `.hql`, a `.txt` or a workbook.** The drawing appears beside the person's own, which stays until they take the new one.
- **Read by the Toolbox's own reader of Hive** (`read_hive`, sqlglot), in `sql_builder/`. A script of several statements, or an INSERT, gives its SELECT when there is one, and says what it left out.
- **Checked before it is shown.** The shapes' own Hive is compared with the Hive given: the same query once both are normalized, or the same rows on the executor over sample rows, made up where
  there are none. If neither holds, the page says so and marks the drawing unproven.
- **Nothing guessed.** A part no shape says (LATERAL VIEW, a regex, a subquery in a filter, LAG) is one shape, "as written", which holds its code and why. The rest stays editable, and the Hive keeps that
  code. A comment in the SQL that can't be kept is said.
- **No sample rows needed:** the tables and columns the SQL names are enough to draw. The rows stay empty and name the CSV that would fill them. A `SELECT *` or a column that
  could be of two tables asks for the CSV's header.
- **Counted, 2026-12-24,** over 300 queries of the evaluations, the tests and the last attack, all written here: 269 fit one line, and 11 more fit several (68).

## Done when

- Every drawing of the builder's tests, saved as `.hql` and opened, gives the same shapes, in the same order, with the same names, and saves the same bytes.
- Each of the 300 queries, and the Hive corpus's, gives shapes that pass the check, or "as written" parts that are named; none is silently different. The test says how many of each.
- A workbook's Power Query opens as before.
- A beginner pastes a query of theirs, changes one filter and saves the new Hive (the beginner reader).

## Files

- `sqlglot_composer/sql_builder/`, `tests/`, docs, `CHANGES.md`; what the tools write

## Comments

- **Built in one go, 2026-12-24,** on the snapshot of 67, beside 68. `sql_builder/hive_reader.py`'s `read_drawing(text, known)` gives a `ReadDrawing`; it stands on `hive_names.py`, `hive_selects.py`,
  `hive_rows.py`, `hive_formulas.py` and `hive_check.py`. `hive_taken.py` puts one in a `Drawing`, and `hive_panel.py` is the part "Read SQL", a fifth tab. The code came before its tests, which are `tests/sqlglot_checks/test_sqlglot_hive_reader.py`.
  - **To do at the merge with 68**, each marked `MERGE` in the code: `hive_rows.Line` gives way to `drawing.Line`, and `hive_taken.drawing_of`, which refuses SQL of several lines, sets `lines` and `result`. Until then
    the reader draws several lines and checks them, and the screen can't take them. The last sentence of "SQL in, shapes out" in `CHANGES.md` then goes.
  - **"As written" is a step of the workbook too,** `SQLBuilder.AsWritten(..)`, so its rows and SQL come the way every shape's do. It took edits in `workbooks/power_query.py` and `workbooks/builder_answers.py`, outside Files. Excel can't
    run it, and Copilot file 12 doesn't know it.
  - **Counted:** the 18 queries of the evaluations: 17 whole, 1 with parts as written. The 103 of the last attack, now `tests/fixtures/work_style_queries.hql`: 89, 7, and 7 ask for a CSV's header. The convert tests' 179: 121, 41,
    11 ask and 6 are refused (5 hold a STRUCT, which the Toolbox can't write again, 1 a TABLESAMPLE). The corpus's 389: 178, 210, 1 refused for a column named with a space. None is unproven.
  - **The check runs both SQLs over made-up rows,** which can miss a difference: with one thing changed in each of 183 queries, it told 175 apart, couldn't tell for 5, and missed 3. A function the executor hasn't got is stood in for.
  - **Same shapes:** of the 42 drawings of `test_sql_builder.py`'s `DRAWN`, all save the same bytes, and 38 give the same answers. The other 4 say the same thing another way: a text of digits, or true, in quotes, and a column's name in its table's own letters.
  - Outside Files too: `tools/toolbox_registry.py` (the new files, and two that may import ipywidgets), `docs/agents/standards.md`, `CONTEXT.md`, ADR 0020, and `nothing_shown` in `tests/snapshot_recorder.py`, so that the reader's working out over hundreds of queries stays out of the snapshot.
  - Not done: the code review, the beginner reader, the whole suite, and a look at the tab in JupyterLab.
- **The attack on it, 2026-12-24: 14 faults, each seen again here, each real, each fixed.** Each was run first on the commit before; the tests kept were written after the code, and run on that commit too. They run the SQL shown, the SQL saved and the rows shown against sqlite.
  - **The SQL shown** (1): only a table itself is given its real name, never a read of a WITH's query of that name. The same fault made two lines' WITHs share a name, and lost the backticks of Hive's own words, such as `date`, in what is kept as written: fixed too.
  - **The executor** (2, 6), older than this ticket: a HAVING is worked out as a filter over the grouped rows, and a LEFT ANTI JOIN as a NOT EXISTS. Any LEFT ANTI JOIN gave wrong rows, not only one with a second condition. So the Workbook check and the Example database had both faults; no committed page changed. A LEFT SEMI JOIN is still refused there, as the how-tos say, and shows ? in SQL Builder; the reader's own check runs it.
  - **Blanks** (3): the fix proposed, whose price is that a calculation read with no CSV is "as written", not a New column. Over rows with no blank it is a New column, and the tab names the columns a blank would change. In the counts: evaluations 16 whole and 2 with parts as written, the last attack's 87 and 9, PivotTables 17 and 16.
  - **A table's columns the SQL doesn't name** (4, 7, 8): one named by none has a stand-in column in its pasted text alone, never in the SQL. A Pick of the columns named comes before a shape that names a column, so a New column named as one of the table's (`UPPER(status) AS mins`) is safe too. CLUSTER, DISTRIBUTE and SORT BY name their columns, and the check's tables have one column more than the SQL names. An error no one foresaw is now said in the panel.
  - **A query as a column** (5) keeps its brackets. **GROUPING__ID**, INPUT__FILE__NAME and BLOCK__OFFSET__INSIDE__FILE (12) are no table's, and a SELECT with one is as written; FROM t INSERT .. is refused for what it is.
  - **Excel and back** (9, 10): text with a space at its edge comes back in quotes. The workbook reader now tells text that starts with = from a formula, which any workbook of a user's needed.
  - **Saved again** (11, 13): the leftover of a join's ON moves to a Filter only where a Join is drawn; a total has no brackets round it; a column inside a total of a HAVING is the table's.
  - **A column that could be the outer query's** (14): said, by name, with the CSV that would settle it, and not asked for, as most such queries mean the inner table.
  - **Read again,** over the 103 of the last attack, the convert tests' and all of the corpus's: wherever sqlite could run both, the SQL shown gives the rows of the SQL given; no saved SQL changed once CSVs with blanks and more columns were in, nor through Excel. Three queries, each showing one column twice or a RIGHT JOIN, save other SQL the first time they are saved again, and the same from then on.
  - The answer that holds the SQL of a shape as written is now `written`, not `hive`: `test_only_the_edition_files_read_hive_or_name_its_dialect` failed on the commit before. `tests/snapshot` isn't written.
- **Joined with 68, 2026-12-24.** `hive_rows.Line` is gone, and `drawing_of` sets every line and the result. The reader builds one drawing of all its lines, so the SQL it checks and shows is the one saved.
  - **Counted again**, each drawing put into SQL Builder, saved, and opened again. The evaluations' 18: 16 whole, 2 with parts as written. The last attack's 103: 87, 9, and 7 ask for a CSV's header. The convert
    tests', now 195: 134, 49, 11 ask, 1 refused (a TABLESAMPLE). The corpus's 390: 160, 229, 1 refused. In several lines: 0, 4, 10 and 19. None is unproven, and none is refused for its lines. So the lean CTE
    rule and the check disagree on none.
  - **A `.hql` of several lines names them in a comment**, the one the Excel file has. A file with one line is named as the file is. Of SQL Builder's own SQL the reader looks for the drawing that saves that very
    SQL: a New column that reads another table (SUMIFS, COUNTIFS, AVERAGEIFS, MAXIFS, SUM, COUNTA, XLOOKUP) and a RightOuter Join open as they were.
  - **What a `.hql` can't bring back.** Two drawings can give one SQL: a Pick before a Join or after it, or a Filter before an inner or a left Join or after it. It opens as one of them, and saves the same bytes. One of the
    52 drawings of the tests is such. A shape whose column nothing reads, and a line the saved one doesn't read, aren't in the SQL. Of 113 random drawings, 88 save the same bytes: 5 of the others hold a
    formula the Toolbox refuses, and most of the rest a shape nothing reads. The Excel file brings all of it back.
  - Changed beside it: the SQL of a line is the same whatever else is drawn; a Pick goes before a New column that needs no more, which saves a query in the SQL; a Pick that does nothing isn't drawn; four
    boxes fit across at 1,360 pixels; and what was read has a heading that says it isn't in your drawing yet.
  - **A name that starts with an underscore is in backticks**, `_c0`, everywhere: the one writer of Hive, `core/writing.py`, does it, so a tree read from someone's SQL is covered too. The Hive corpus didn't change.
    Two faults beside it: a LATERAL VIEW's alias lost its backticks, and a Python step's INSERT had none.
  - Copilot file 12 listed `AsWritten` as a function of Table; its tool now leaves it out. File 11's N1 says `_c0`.
  - Seen in JupyterLab 4.7.0 at 1,360 by 900: SQL of two lines read, put in, saved, and its `.hql` opened again.
  - **Open for one thing alone:** the beginner reader, the last line of Done when. The code review hasn't run either.
- **The review of tickets 59 to 70, 2026-12-24: resolved.** Its beginner reader pasted a query, changed one filter and saved the new Hive, the last line of Done when. What it stumbled on is fixed:
  - Quotes typed round a Filter's value are said beside the SQL, in a comment on top of it, and by each button that saves; a Filter no row meets says that none is left.
  - `sql_builder/README.md` has "A query you already have". **Put it in my drawing** opens Steps with the last step chosen. What is kept as written says what `rows_before` is.
  - A CSV ticked after the SQL was opened fills the table of its name, if it is the only one with no rows, whether or not its name says the database.
  - Each result of a workbook has **Save SQL** (69), which refuses what the Save tab refuses. The messages say SQL, not Hive (67), and sqlglot's error in plain words.
  - The corpus's test holds a floor of 30 drawn whole in each part. One finding, that a query of the WITH read once isn't named in the text, was judged no fault: its rows are said to be checked.
