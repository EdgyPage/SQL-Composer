# One copy of the converter's rules

Read and run on the `toolbox-9` branch at commit 9e5c0747. Paths are under `sqlglot_composer/`. Nothing here was run on a real Hive: "the executor" is sqlglot's, as the Workbook check uses it, and where this report says what Hive 3 itself does, that is from knowledge of Hive and marked so.

## In short

- The page's JavaScript holds 32 things worth naming. 22 go when the page calls the Toolbox (about 1,080 lines; 20 of them copy a rule the Python holds), 2 are lists or name rules read from a generated table, and 8 are no second copy.
- The preview is not only shown. After a query step the page saves the rows it worked out, and the conversion reads those rows to decide the Hive. A `?` or a wrong blank there **changes the Hive that is saved**. This gives wrong Hive today.
- Of 1,295 cases, 1,119 ran on the executor: 947 agree and 172 differ. Most differences are the preview's.
- The executor is not ready to be the preview. It could not run 172 further cases, among them every INT, SQRT, MOD, and MIN or MAX of two cells, and any division by a zero.

## 1. The inventory

"Reaches" says how far a mistake goes. *Saved*: it can change the workbook, or stop it being saved. *Saved through the preview's rows*: it is worked out for the preview, but its rows are saved after a query step and read by the conversion. *Shown*: it can't leave the screen. Lines are counted by function, so they are close, not exact.

| # | Rule | JavaScript | Lines | The Python that owns it | Reaches | Cure |
|---|---|---|---|---|---|---|
| 1 | A formula cut into pieces; the functions and Tables it names | builder_page.py:487-530 | 38 | workbooks/formula_reader.py:161, 333 | saved | call the Toolbox |
| 2 | A formula's grammar: which operator goes first | builder_page.py:596-736 | 123 | workbooks/formula_reader.py:220 | saved through the preview's rows | call the Toolbox |
| 3 | The 22 previewed functions (IF among them) | builder_page.py:534-561, 725 | 27 | workbooks/formulas.py:922, 941-1058; hive_executor.py | saved through the preview's rows | call the Toolbox |
| 4 | A blank in a formula: 0, or empty text | builder_page.py:564-582 | 14 | workbooks/formulas.py:556 (rule M1) | saved through the preview's rows | call the Toolbox |
| 5 | Comparisons, and text beside a number | builder_page.py:586-593 | 8 | workbooks/formulas.py:68; hive_executor.py:112-170 | saved through the preview's rows | call the Toolbox |
| 6 | A filter on a blank: <> alone keeps it | builder_page.py:808-824 | 17 | workbooks/power_query.py:599-622 | saved through the preview's rows | call the Toolbox |
| 7 | A filter's value: a number, TRUE, or text in quotes | builder_page.py:1080-1087 | 8 | none for this choice; the nearest is workbooks/check.py `_column_types` | saved | call the Toolbox |
| 8 | Totals of a group | builder_page.py:740-773 | 29 | workbooks/power_query.py:99, 972 | saved through the preview's rows | call the Toolbox |
| 9 | Group by, a blank key among them | builder_page.py:855-875 | 21 | workbooks/power_query.py:930 | saved through the preview's rows | call the Toolbox |
| 10 | Joins, six kinds | builder_page.py:878-934 | 51 | workbooks/power_query.py:1039-1106 | saved through the preview's rows | call the Toolbox |
| 11 | Stack | builder_page.py:832-840 | 9 | workbooks/power_query.py:1143-1181 | saved through the preview's rows | call the Toolbox |
| 12 | Pick and rename | builder_page.py:789-799, 844-851 | 19 | workbooks/power_query.py:756, 791 | saved through the preview's rows | call the Toolbox |
| 13 | A ? carried from step to step | builder_page.py:776-783 | 6 | none: it goes with the preview | saved through the preview's rows | call the Toolbox |
| 14 | A column's type, as shown under its name | builder_page.py:423-444 | 19 | workbooks/check.py `_column_types`; workbooks/formulas.py:66, 849 | shown | call the Toolbox |
| 15 | A pasted cell's value: number, TRUE, text, blank | builder_page.py:355-420 | 54 | none: only the page reads pasted text | saved | no second copy |
| 16 | Pasted text cut into cells, and written back | builder_page.py:310-352; builder_open.py:653-670 | 58 | none | saved | no second copy |
| 17 | Which names are allowed, and which are the same | builder_page.py:280-304, 455-471, 1146-1152 | 42 | workbooks/formulas.py:64 (read already), 248-257; workbooks/m_reader.py:32 | saved | read a generated table |
| 18 | What a step still needs, or is refused for | builder_page.py:965-1068 | 96 | each `Refused` in workbooks/formulas.py and power_query.py | saved | call the Toolbox |
| 19 | A step written as M | builder_page.py:1073-1136, 1222-1244 | 65 | the STEPS templates (Python, read already); workbooks/m_reader.py reads it | saved | no second copy |
| 20 | [@x] written as Excel's file holds it | builder_page.py:1139-1143 | 5 | workbooks/formula_reader.py:333 reads it | saved | no second copy |
| 21 | Which steps make one query, and which Tables are saved | builder_page.py:955-962, 1154-1218 | 68 | workbooks/hive.py:100 reads it | saved | no second copy |
| 22 | The .xlsx file written | builder_page.py:1250-1459 | 173 | none: the Toolbox writes no workbook | saved | no second copy |
| 23 | The .xlsx file unzipped, its parts found | builder_open.py:127-225 | 94 | workbooks/reader.py:511-547 | saved | call the Toolbox |
| 24 | Cells, dates and shared formulas read | builder_open.py:229-341 | 85 | workbooks/reader.py:558-646 | saved | call the Toolbox |
| 25 | Excel Tables, Total Rows and sheet queries read | builder_open.py:343-478 | 134 | workbooks/reader.py:659-810, 1601 | saved | call the Toolbox |
| 26 | Excel's stored formula turned back into [@x] | builder_open.py:312-332 | 21 | workbooks/formula_reader.py:18, 333 | saved | call the Toolbox |
| 27 | M read back into steps | builder_open.py:484-649 | 162 | workbooks/m_reader.py:157-420 | saved | call the Toolbox |
| 28 | What reads what, in an opened workbook | builder_open.py:672-730 | 59 | workbooks/hive.py:100; workbooks/reader.py:1716-1773 | saved | call the Toolbox |
| 29 | Keys, Total Rows and typed-over values kept | builder_open.py:734-775 | 42 | workbooks/formulas.py:597-640; workbooks/totals.py | saved | call the Toolbox |
| 30 | The lists offered: steps, functions, comparisons, totals, join kinds, date letters and formats | builder_page.py:153-173 (Python) | - | already read from the conversion when the page is generated | saved | read a generated table |
| 31 | What each join kind keeps, in words | builder_page.py:124 (Python) | - | words beside workbooks/power_query.py:105 | shown | no second copy |
| 32 | Values, boxes, arrows, panels, questions, a read-only drawing | builder_page.py:1464-1955; builder_open.py:11-122 | - | none: how it looks | shown | no second copy |

By cure and reach:

| Cure | Saved | Saved through the preview's rows | Shown | All |
|---|---|---|---|---|
| Call the Toolbox | 10 | 11 | 1 | 22 |
| Read a generated table | 2 | 0 | 0 | 2 |
| No second copy | 6 | 0 | 2 | 8 |
| All | 18 | 11 | 3 | 32 |

The six saved rules with no second copy are the page's own work: reading pasted text, writing M, writing `[@x]` as the file holds it, choosing which steps make one query, and writing the `.xlsx`. The Toolbox has no code that writes any of these. They are the other half of a reader, so a round trip through the Toolbox's reader is what holds them.

## 2. The drift there is now

### How it was measured

`preview_against_hive.py` runs the page's own script under node, on the stand-in browser of `tests/builder_browser.py`. It saves each case's workbook, converts it, reads the Hive back from its text as the Workbook check does, and runs it with the check's own function over the workbook's rows. It compares typed values, not shown text. A `?` matches anything.

| | Cases | Agree | Differ | Executor can't run it | Not converted, or the page refuses |
|---|---|---|---|---|---|
| Formulas | 820 | 520 | 152 | 144 | 4 |
| Filters | 174 | 164 | 2 | 8 | 0 |
| Groups | 180 | 162 | 0 | 18 | 0 |
| Joins | 84 | 78 | 6 | 0 | 0 |
| Stacks | 28 | 17 | 9 | 2 | 0 |
| Picks and empty tables | 9 | 6 | 3 | 0 | 0 |
| All | 1,295 | 947 | 172 | 172 | 4 |

178 cases showed a `?` somewhere. The cases were chosen to find trouble, so 172 is not a rate a user would meet.

To say whose fault each difference is, the script also runs the Hive with a third opinion: 17 function names written out as Hive 3 is known to work (`KNOWN_OF_HIVE`). Of the 172 differences: the preview alone is wrong in 125, the preview and the executor in 21, the executor alone in 11, and 15 come from empty tables. That sorting is the script's; the notes in the table below correct it where the converter is the cause.

### Every kind of difference

`results.json` lists each case with its input, both answers and its Hive. This table covers all 172.

| Cases | Input | Preview | Toolbox's Hive on the executor | Right for Hive | Whose fault |
|---|---|---|---|---|---|
| 45 | A blank read as 0 or "": `[@n]=0`, `[@n]&"!"`, `IF([@t]="","blank","full")`, `IF([@n]>0,[@m],[@d])` with d blank | FALSE, `!`, `full`, NULL | TRUE, `0!`, `blank`, 0 | The Hive: it writes COALESCE (rule M1) | Preview |
| 32 | A number compared with text: `[@n]="12"` where n is 12; `[@n]<>"abc"` | FALSE; TRUE | TRUE; NULL | The Hive | Preview |
| 29 | A text function of a blank: `UPPER([@t])`, `LEFT([@t],2)`, `RIGHT([@t])` | `NULL`, `nu`, `l`: the word "null" | empty text | The Hive | Preview |
| 15 | An empty table in any step | no row | one row of NULLs | No row | The saved file: an Excel Table needs a row, so the page writes a blank one, and the check runs it |
| 10 | `RIGHT([@u],0)` | the whole text | empty text | By knowledge of Hive, `SUBSTR(x, -0)` gives the whole text; Excel gives none | Converter and executor; the preview is right for Hive by luck, but for its blanks and TRUE |
| 8 | `ROUND(2.5,0)`, `ROUND([@d],1)` of 1.25, `ROUND([@n],-1)` of 5 | 3, 1.3, 10 | 2, 1.2, 0 | 3, 1.3, 10: Hive rounds a half away from zero | Executor |
| 7 | Blank text in arithmetic: `[@t]+1`, `[@t]%` | 1, 0 | NULL | NULL | Preview |
| 7 | TRUE joined to text: `[@b]&"!"` | `true!` | `True!` | `TRUE!`, by knowledge of Hive | Both |
| 5 | A place past the end of a text: `RIGHT("data",5)`, `MID("data",0,2)`, `LEFT(x,-1)` | `data`, `a`, `dat` | `a`, empty, empty | By knowledge of Hive: empty, `da`, empty. Excel gives `data` for the first | All three. The converter's `SUBSTR(x, -n)` loses a text shorter than n |
| 4 | TRUE compared with a number: `[@b]=0` | FALSE | TRUE | Not known here | Not judged |
| 3 | A division joined to text: `[@w]/2&" half"` | `5 half` | `5.0 half` | `5.0 half` | Preview against Hive, though Excel gives `5 half` |
| 2 | A filter `n <> abc` on a numeric column | every row kept | only blanks kept | The Hive | Preview |
| 2 | `AND([@n])`, `OR([@n])` | TRUE | 5 | By knowledge, Hive refuses a number as a condition | Converter |
| 1 | `LEN(TRIM([@t]))` with two spaces inside the text | 10 | 11 | The Hive as written; Excel's TRIM joins inner spaces | Converter: it writes Hive's TRIM, and its code adds no mark |
| 1 | `0.1+0.2=0.3` | FALSE | TRUE | TRUE | Preview |
| 1 | `LEN` of one emoji | 2 | 1 | 1 | Preview |

Two more TRIM cases with inner spaces are counted among the 29.

### Where both agree and both are wrong

A comparison can't see these. They were found by the third opinion or by hand.

- `ROUND(1.005,2)`: both 1; Hive and Excel 1.01.
- `RIGHT` of a text shorter than n, `RIGHT("7",2)`: both `7`; Hive, by knowledge, gives empty text. This is the converter's fault, and the likeliest of these to reach a user's table.
- A join of numbers held as text to numbers, `"7"` to `7`: neither matches them. Hive does. The executor's module says it compares text and numbers as Hive does, and it does in a filter; its joins look keys up without that rule. The converter's Hive is right.

### What the executor can't run

172 cases: 144 formulas, 18 groups, 8 filters and 2 stacks.

- It has no FLOOR (INT), SQRT, PMOD (MOD), LEAST or GREATEST (MIN and MAX of two cells).
- A division by zero stops the whole query. Hive gives NULL for that row. So one zero in a pasted column would blank every row of a preview run this way.
- A text function of a number, such as `LEN([@n])`, stops it, as do ABS, ROUND and minus on text.
- STDDEV of text, and TRUE compared with text by order.

The third opinion ran 127 of the 172: the preview was right in 90 and wrong in 37, by the same faults as above.

35 formulas of the functions the page doesn't preview were tried too (`other_functions.py`): 24 ran. PROPER, SUBSTITUTE, VALUE, EOMONTH, EDATE, `EOMONTH(d,-1)+1`, TEXTJOIN with a number, and one SUMPRODUCT did not. One WEEKDAY form is refused by the converter, and the page refused the last two, below.

These same gaps limit the Workbook check today: a final using INT or MIN is reported "not checked".

### The preview changing the saved Hive

From `preview_into_hive.py`. The conversion looks at a Table's saved cells to see if a column has a blank, or holds dates. The page writes a `?` as a blank cell.

| Drawing | Hive saved | What is wrong |
|---|---|---|
| `next = [@dt]+1`, then a Pick, then `after = [@next]+1` | `COALESCE(r.next, 0) + 1 AS after` | **NULL in every row.** Without the Pick it is `DATE_ADD(DATE_ADD(dt, 1), 1)`, which is right |
| `e = EOMONTH([@dt],0)`, a Pick, then `[@e]-[@dt]` | `COALESCE(r.e, 0) - r.dt` | A DATEDIFF is lost |
| `p = PROPER([@t])`, a Pick, then `[@p]&"!"` | `CONCAT(COALESCE(r.p, 0), '!')` | A blank would read as 0, not empty text |
| `y = YEAR([@dt])`, a Pick, then `[@y]+1` | `COALESCE(r.y, 0) + 1` | No blank is there: Hive that isn't needed |
| A filter that keeps none of the pasted rows, then `[@n]+1` | `COALESCE(r.n, 0) + 1` | The same, only because the sample was empty |
| The same filter, then `[@dt]+1` | `COALESCE(r.dt, 0) + 1` | The date is no longer seen as one |
| `y = TEXT([@dt],"yyyy")`, then keep y = 2026 | `y = 2026` | With `LEFT([@dt],4)`, which the preview can work out, it is `y = '2026'` |

The page shows `?` in the first four, and says nothing about the Hive.

### What is refused wrongly, or let through

From `names.py` and `page_refuses.py`.

- **The page refuses what the converter reads:** `INDEX(jobs[v],MATCH(..))`, `RANK([@n],[n])`, `SUM([n])/2`, `1E3+1`, `.5+1`, `_xlfn.CONCAT(..)`. INDEX is on the page's own list, but MATCH isn't, so the usual INDEX and MATCH can't be drawn, and the message says the conversion doesn't read MATCH. The page lists `formulas.FUNCTIONS`; the conversion uses `workbooks/hive.py` `_functions()`, which has the whole-column totals too.
- **The page saves what the converter refuses:** `ROUND([@d])`, `MIN([@n])`, `ABS([@n],2)` and `LEN([@t],1)` preview a value and convert to NULL. `LEFT()` previews `u`, from the word "undefined". An unfinished `[@n]+` shows `?` and saves.
- **Names:** a joined table called `2024_jobs`, `each`, `in` or `type` saves a workbook that converts to no Hive at all. A column called `in` or `from` gives Hive that sqlglot can't read back.
- **Read, not run:** the page reads a workbook's 1904 date setting and `workbooks/reader.py` doesn't, so the page is right and the Toolbox is out by four years in such a file.

## 3. The steps

### If the Toolbox can run in the page

In order. Steps 1 and 2 are Python alone and worth doing whichever way ticket 57 ends.

1. **Stop the preview deciding the Hive.** The page already names, in the workbook, each Table whose rows it worked out. For those Tables the converter should take a column's type, and whether it can be blank, from the step that made it, not from the cells. This mends the table above. It also has to come first, because even a preview run by the Toolbox leaves a `?` wherever the executor can't run something.
2. **Make the executor fit to be the preview.** In `hive_executor.py`: the functions it lacks, NULL for a division by zero, ROUND of a half, text functions of a number, TRUE as text, and joins of text to numbers. The Workbook check gains the same. In the converter: `RIGHT` of a short text or of 0, a number used as a condition, and a mark for TRIM. Ask the user to run about eight one-line SELECTs on their Hive first, as this report's Hive facts were not run.
3. **One call for the preview.** The page hands over the workbook it would save; the Toolbox gives back, for each shape, its rows, its columns' types, what it refuses and its Hive. Then delete rules 2 to 6 and 8 to 14: about 340 lines. Show an error for the one shape or column it belongs to, not for the whole drawing.
4. **Refusals and names from the Toolbox** (rules 1, 17, 18). The page keeps only "this field is still empty". Until then, list the functions from `_functions()` with MATCH, and read M's reserved words from `m_reader.KEYWORDS`.
5. **Opening a file through the Toolbox** (rules 23 to 29): about 600 lines. `reader.py` and `m_reader.py` read it, and a small Python function gives the shapes. Ticket 59 needs that function too, so build it there once.
6. **The filter's value** (rule 7): the page sends what was typed, and Python chooses number or text from the column's type.
7. **Hold it.** One test that the page's Hive is the Toolbox's, byte for byte; one that every drawing saved opens as the same shapes; and one that fails if the script again holds a function named after an Excel function, a comparison of cell values, or an M reader.

**One thing to decide.** Ticket 57 says that without Pyodide's files the builder works as it does today. That keeps every JavaScript copy, so there would still be two. The one-copy answer is that without the files the page draws and saves but shows no rows, and can't open a workbook. Step 1 makes that safe, since saving would no longer need the worked-out rows. This needs the user's word.

### If it can't

1. Do steps 1 and 2 above.
2. Put the preview's faults right in JavaScript: blanks, a number beside text, blank text in arithmetic. Three places, `resultOfNumbers`, `compared` and the text functions, cause most of the 172.
3. Generate from Python what is only a list: each function's fewest and most arguments, the real function list, and M's reserved words. That ends the wrong refusals without a second rule.
4. Make `preview_against_hive.py` a test, with its known differences listed one by one with a reason. The test fails on a new difference and on a listed one that has gone.

**How long it takes:** 53 seconds for the 1,295 cases in one process at the lowest priority on this computer, 7 of them in node. That is about 35 ms a case after node, so 300 chosen cases should take about 15 seconds; that figure is worked out, not timed.

**What it would catch:** any change to a previewed function, comparison, blank, filter, group, join or stack on either side that changes a row; and a function the converter starts to refuse.

**What it would miss:** the 172 cases the executor can't run, until step 2; anything both sides get wrong; the executor being wrong about Hive; the page refusing a formula the converter reads, unless those are listed as cases; and the preview changing the saved Hive, which needs a second test that compares the Hive's text with and without the worked-out rows.

## The files beside this report

- `preview_against_hive.py`: the differential script. `--fast` leaves out the third opinion.
- `results.json`: every case, with both answers and its Hive. `causes.py` sorts the differences.
- `preview_into_hive.py`, `names.py`, `page_refuses.py`, `other_functions.py`: the smaller runs above.

The first `--fast` run wrote its results to a stray file named `--fast` at the top of the `toolbox-9` worktree. It was deleted at once, and `git status` is clean. The script no longer does this.
