# A fresh start

Type: task
Status: resolved
Blocked by: -
Size: M

## Question

The user: "reset partial implementations and delete bad tables and their references for a
'fresh start'", and keep `project.check()` relevant. Today `remove_reference` refuses while
the Table folder is there, `remove_conversion` leaves everything the batch made, and a removed
name left in a Workflow notebook's cells likely comes back in `check()`.

## Settled

The map's Q2 to Q4 and Q14 to Q17:

- **`remove_table`** takes the table's Table reference too, by default, keeping it, and naming
  it, where another table's logic or a Building block reads it.
- **`remove_conversion`** takes every Table folder and Table reference the batch made, by
  default, keeping, and naming, any that something outside the batch reads.
- Each prints the `admin.drop_table` Statement for each removed table created in the Dev
  Database (admin/sent.csv's create), never one in prod, for the user to run; nothing calls
  the warehouse.
- Each removed name is taken out of every Workflow notebook's names and decisions cells.
- Archived to `admin/removed/`, never deleted.
- One name or many, as every remover; `admin/remove.ipynb`'s text says so.

## Done when

- **Tests**: a fresh-start journey on the stand-in warehouse: convert a batch, give it up,
  `remove_conversion`, and `project.check()` names nothing of it; `remove_table` with its
  reference, and one kept because another reads it; the drop Statements printed for dev and
  none for prod; a promoted table's prod copy untouched.

## Answer

Built 2026-12-03, on branch `claude/t06-fresh-start-9c5af8` from 4d50566c, beside ticket 07
(which also touches project.py: this ticket's changes there are the removers and their
helpers, and one line of `_convert_batch`). No version raise: 8.10 stays until ticket 10.

- **`project.remove_table(name)`** archives the Table folder and then the Table reference
  (Q2), each into `admin/removed/<time>-<stem>...`, their registry rows marked removed, and
  writes the Database modules again. The reference is kept, and named in a "Kept
  references/x.py: <files> read(s) t. Remove it with project.remove_reference("t") once
  nothing does." line, while another Table notebook or its Hive, a Building block, or a
  Scheduled run or its Hive reads it (`_readers_of`, over 8.11 ticket 04's
  `_files_reading`, reading only a notebook's code cells, so a prod copy's markdown naming
  its dev table reads nothing). A list of names is order-free: each name's readers leave out
  the Table folders of every name in the call, so `remove_table(["a", "b"])`, where b reads
  a, takes both references either way.
- **`project.remove_conversion(name)`** archives the batch's folder (from `finished/` too)
  and, for each table the batch made (`written.json`'s tables), its Table folder and Table
  reference (Q3). A table something outside the batch reads is kept, Table folder and
  reference both, and named, with `project.remove_table(...)` for later; a table a kept one
  reads is kept too (`_kept_of_the_batch`, until a pass keeps none more). The Table
  references convert added for the tables the batch reads (Q15's "Table references
  added for you") are recorded from now on in `written.json`'s `references_added`
  (`_BatchFiles.note_references`) and archived with it, or kept and named when another
  file reads them; without that, `check()` named them as unread after the batch went. A
  batch written before 8.11 has no such record, so its added references stay: ticket 10's
  Upgrade may fill it in, or they are removed by hand with `remove_reference`.
- **The drop** (Q4): for each removed table in the Dev Database (`databases.py`'s DEV) whose
  create `admin/sent.csv` records, the report says it stays in the warehouse, as nothing
  here calls it, and prints `admin.drop_table`'s Hive, `DROP TABLE IF EXISTS ...;`, to send
  in Hue or Beeline (`_drop_lines`). Never one for the Prod Database, a table never created,
  or a Table reference with no `location=`. A table whose reference is kept gets no drop:
  something still reads it.
- **Names taken out** (Q16): every remover (tables, references, conversions, Scheduled runs)
  takes the removed name out of each Workflow notebook's names cell (TABLES, TABLE, QUERIES'
  key by the table's short name, convert's NAME and FILES, schedule's NAME) and decisions
  cell (`DECISIONS`), by `workflows.take_names_out`, which edits the cell's source in place
  (by byte offset from `ast`) so every other line and comment stays as typed; a string
  becomes `''`, a list or dict loses the item, its comma, and its line when it held only
  that. The report says which notebooks, and to reload one open in Jupyter before saving it,
  or saving puts the name back. `project.check()` then names nothing removed.
- **Archived, never deleted** (Q17): everything goes to `admin/removed/`; one the registry
  lists but that was deleted by hand only has its row marked.
- **One or many** (Q14): each remover takes a list, as before; `admin/remove.ipynb`'s text
  says so and says what each takes with it. Its new text waits for ticket 10's Upgrade step
  (`AWAITING_ITS_STEP` in `tests/test_upgrades.py`).
- **remove_reference**'s refusal while the Table folder is there now names
  `remove_table`, "which takes the Table reference with it".
- **Tests**: `tests/test_fresh_start.py`. On the stand-in warehouse: a batch converted and
  given up at its Decisions, removed whole, and `check()` names nothing of it; a batch
  created in dev, its drops printed and then sent to the warehouse, which no longer holds
  them; a batch's name taken out of a list; a table of a batch read from outside kept and
  named; a promoted table's prod copy left byte for byte, registry rows included, with no
  prod drop. remove_table: the reference taken, kept for another table's logic, kept for a
  Building block, two tables in either order, the drop for dev and none for prod. The names
  and decisions cells of every Workflow, with comments kept; a removed Scheduled run out of
  the schedule notebook. Existing tests of the removers follow the new defaults
  (`tests/test_project.py`, `tests/test_conversions.py`, the journeys' intermediate
  fixture). How-to 08 shows remove_table taking its reference; the how-to page, the Example
  gallery, the Example projects' `remove.ipynb` and their page are written again; both
  snapshots written again from whole-suite runs, at the pin and at 30.34.0.

### Code review (Sonnet, `review-standards` and `review-spec`, the working tree against 4d50566c)

Spec: three partial or missing, two past the spec, two that looked wrong. Settled:

- **Fixed**: `remove_table` of a list kept a reference only because a later name's folder
  was still there, so the result hung on the order (`_readers_of` takes the call's names).
- **Fixed**: the prod-copy test compared only the paths; it compares each file's bytes and
  the registry rows naming the prod table.
- **Answered, not changed**: no drop for a table whose reference is kept, as above. Names
  taken out for remove_reference and remove_scheduled_run as well: Q16 says every Workflow
  notebook's cells, and a name left there comes back in `check()` whatever removed it. A
  table a kept one reads kept too: removing it would leave the kept table's logic reading a
  reference that's gone. `remove_conversion` writing the Database modules every time is
  harmless (written only where they differ). Older batches' added references: above, for
  ticket 10.

Standards: no hard breach; seven findings on the documented names and expressions, six
smells. Settled:

- **Fixed**: `said, done` are `report_line, log_line`; `_need_there_or_listed` is
  `_check_there_or_listed`, `_code_names` `_is_named_in_code`, `_naming` `_naming_pattern`,
  the private `_take_name_out` `_take_out_of_workflows`; the tests' `typed`, `created`,
  `with_logic` are `type_into`, `record_create`, `new_table_with_logic`. The there-or-listed
  test is one `_is_there_or_listed`; the "kept X, which Y read" log text one `_kept_log`
  over `_readers_read`. `_kept_of_the_batch` is a plain pass repeated until it keeps none
  more, with its comment. `_drop_lines` checks in two `if`s and names its Table. `_readers_of`
  takes one table. `take_names_out` skips a markdown cell first.
- **Answered, not changed**: `workflows.without_names` is public as every function one
  Toolbox file offers another is, and is not in `__all__`; it is the tested seam of the cell
  edit. `t._location` is read as admin.py reads it, inside the package. `note_references`
  records the references convert added and keeps the batch's `source_references` with them,
  which its docstring says. `_taken_out_lines` gathers the names in a loop: one
  comprehension over both would be the standard's dense comprehension.

### Beginner reader (newest Opus)

Its report: [reports/06-beginner-reader.md](../reports/06-beginner-reader.md), 13 stops.
Fixed here, as clearly wrong:

- "nothing is deleted" beside the example's "Removed references/mart_dev.py" lines:
  remove_conversion's docstring and remove.ipynb say "Nothing you wrote is deleted", and
  the docstring says a Database module goes once no Table reference names its Database.
- the batch-named `mart_dev.spare`: the docstring says a query alone made one Saved table
  in the Dev Database named for the batch.
- remove_table's "stays, named": "stays ..., and the report names what does".
- remove.ipynb's lists: CONVERSIONS takes "the name you gave convert"; REFERENCES has an
  example.

Left for the user (ticket 08's docs may take some):

- `query=query` in the docstring examples, as every convert example has it, and
  `database="ops"` unexplained;
- Conversion, the action, against batch, the thing `remove_conversion` and CONVERSIONS take;
- what a names cell is, and why saving an open notebook puts a name back;
- no reason given for never printing a prod drop;
- the printed DROP "to send where you run Hive" against how-to 08's `run_execute`, and step
  10 not saying a remover prints one;
- how-to 08's story table mart.daily_job_runs, and `Removed references/mart.py` shown in one
  step and not another;
- "Remove it with ..." after "Kept tables/x/ and references/x.py", where "it" is two files.
