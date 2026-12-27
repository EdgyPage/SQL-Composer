# Changes

What changed in each Toolbox version, in plain words. The newest version comes first.

## 9.0

9.0 has fewer parts. Each table is one Python file, each Workflow is one call you make, and
two notebooks take the place of all the others but `admin/run_logs.ipynb`. A new
tool for a notebook, `SQLBuilder()`, draws a table's logic from a few sample rows. The code of your tables'
logic, its `statement(...)`, `SELECT(...)` and `WHERE(...)`, stays as you wrote it.

### To update from 8.10, 8.11, 8.12 or 8.13

- **Save your Project first**: commit it, or copy its folder.
- If a scheduler runs your Scheduled runs or a table's `.hql`, pause it before you delete the old
  folder. Start it again only when each box is ticked, each run has run once by hand, and the
  upgraded Project is committed. A run fails without the folder, and a box can name a line that
  stops one.
- **Delete the old `sqlglot_composer` folder, copy in 9.0's**, as the README's Update says, and
  **restart your notebook's kernel**.
- **Run `project.upgrade()` once**, in a new notebook in the Project's folder:

  ```python
  from sqlglot_composer import Project

  project = Project(".")
  project.upgrade()
  ```

  It runs each step from your version to 9.0. A Project older than 8.10 goes to 8.10 first, with
  Toolbox 8.10.
- **Read each checklist it names, oldest first; from 8.10 there are four, the last
  `admin/upgrade_9.0.md`.** Each says what its step did, and has a box for each change left to
  you. Outside `scheduled_runs/` the line is marked too, such as `# UPGRADE 9.0:`, and
  `project.check()` lists the marks left.
- **Tables an older `convert` got wrong are named there too.** Through 8.13, `convert` turned some
  scripts into a `write()` that did something else: it added rows where the script replaces them, put a
  value in another column, kept Partitions the script empties, read the original table for good,
  changed a SET value, or misread a piece of the Hive, as the next point lists. The Upgrade reads
  each script again, from `admin/removed/`, and names each table that still does so, with what goes wrong and the call that makes it again. It also names each table it
  couldn't check. Hive fills columns by position, so a table whose script has no CREATE TABLE waits
  for their order: one line names all of these, and `project.check(query)`, with your query, sends
  DESCRIBE for each and settles it, with nothing for you to run or compare. Making a table again mends its
  code alone: the rows it saved stay as they are until they are written again. Where a script was
  moved since, the line says where to put it back, so the table can be checked. Once `convert` has
  made the table again, it prints the code that writes its rows again. Run that in
  `admin/workbench.ipynb`. A Rebuilt table is right after its next `write()`, any extra rows gone
  with it.
  A History table is started afresh from the original's rows. `project.check()` repeats the line
  until the table is made again and the Project's log holds what puts its rows right: any write of
  a Rebuilt table, but for a History table the copy of the original the line gives, as a daily
  `write()` leaves its past days as they are, or, where the script named no original, the emptying
  the line gives and then a write. `RIGHT_AS_IT_IS = True` in its file ends the line too.
- **Hive that `convert` misread, with nothing said, through 8.13.** Each of these now gives the
  script's rows, and a table an older Toolbox made of one is named, with the call that makes it again:
  - `CAST(x AS VARCHAR(10))` and `CHAR(n)`, sent as a CAST to STRING, which cuts nothing. A
    compare sent your query the same way, so a wrong table passed it. A cast that can't cut, such as a
    bigint's to VARCHAR(20), isn't named.
  - brackets round a piece kept as Hive, as in `60 * (x DIV 60)`, sent as `60 * x DIV 60`;
  - `NULLS FIRST` and `NULLS LAST`, left out, so another row could be kept;
  - `LAST_VALUE(x) OVER (... ORDER BY y)` with no ROWS, which gave the whole group's last value;
  - a number worked out in the script, such as `amount * (1 - 0.07)`, a cent off now and then, and
    a decimal of more than 15 digits, rounded;
  - a column a `CREATE TABLE ... AS` works out from decimals you typed, such as `CASE region WHEN 'N'
    THEN 0.015 ...`, saved as a double, so a table that multiplied by it was a cent off. It has Hive's
    own decimal now, such as `decimal(3,3)`, worked out from the digits you typed. So does what is
    made with a decimal, such as `price / 2` and `ROUND(price * 1.07, 2)`, whose type a Decision asked
    for. For a table made earlier, `project.check(query)` asks your warehouse and names it only if it is wrong;
  - several INSERTs into one table, which one `write()` stacks with UNION ALL. Hive gives a column of
    a UNION ALL one type, so a count beside a rate such as `0.0125` was NULL. Each value is cast to the
    table's own type now, as its INSERT did;
  - a column of a UNION ALL whose two SELECTs give other types, such as a `decimal(10,2)` and
    `0.0125`, which got the first one's and cut the other;
  - a CASE that names one value twice, which gave what its last WHEN says, where Hive takes the
    first;
  - `EXCEPT ALL` and `INTERSECT ALL`, sent without their ALL.
- **Write brackets round an Unchecked piece with an operator in it.** Hive reads its text with
  whatever stands beside it: `60 * unchecked_column("{x} DIV 60", x=...)` multiplies first, and an
  `unchecked_condition` with an OR lets rows past the rest of its WHERE. Your tables keep the Hive they
  give today. `project.check()` names each one that needs the brackets, shows the Hive it sends and
  says where they go: `"({x} DIV 60)"`.
- **`convert` carries over what you recorded in a file it replaces.** Your `key=`,
  `does_not_add_up=`, `compression=` and the table's other settings, and your answers to its
  Decisions, are copied into the new file where they still apply. It prints what it copied, what it
  couldn't and why, and where the old file is. It never copies a change to the logic: it says
  that the new `write()` doesn't have the old one's logic, so that you can copy it yourself.
- **`project.check()` no longer calls a `.hql` old for its date alone.** Git sets a file's time
  when it writes it, so after a pull it could name tables whose Hive hadn't changed. It now names
  one only when `export()` would write something else.
- **`rename=` takes the full name too**, such as `mart_dev.my_jobs`, in `convert` and
  `convert_workbook`. It was refused as `mart_dev.mart_dev.my_jobs`.
- **The Upgrade leaves alone the copies Jupyter keeps.** Jupyter keeps a copy of each file you
  save, in a hidden folder, `.ipynb_checkpoints/`. The Upgrade read those copies as files of
  yours: it rewrote them, put marks for you in them, and an old or half-typed copy could stop
  the whole Upgrade. It now passes over them, and each stays as it was.
- **An old folder of `tables/` that holds only those copies goes with its notebook**, to
  `admin/removed/`: Jupyter shows nothing in it, so it would look empty.
- **The Upgrade stops only for what a table or a Scheduled run needs.** A copy, a Template nobody
  filled in, a file in another encoding or a log with a Git conflict in it used to stop it, one at
  each try. Each now stays, or is kept in `admin/removed/`, with a box that says why. Where it must
  stop, as where a table reads one named `raw.global`, which Python can't import, it names every
  such file at once, with what to do. It leaves other libraries' code in the Project alone, and
  carries what 8.x knew: a converted table's script and compare report, a prod copy's other name,
  and one you edited by hand.
- **A table of yours whose name Python can't import, such as `mart.2024_fails`, stays behind**
  where nothing that works reads it: its files go to `admin/removed/`, nothing in 9 writes it, and
  a box says how to have it in 9 under another name. The table in your warehouse is as it was.
- **A converted table that never worked stops nothing.** Where 8.10's `convert` gave one name two
  meanings, so that `create()` and `write()` were both refused, and nothing that works reads the
  table, its files go to `admin/removed/`, with a box that says how to have it in 9.0.
- **A Database's folder is in small letters**, and so is each import of it: a table you typed as
  `OPS.jobs` is `tables/ops/jobs.py`, beside `ops`'s others. The name in `Table("OPS.jobs", ...)`
  stays as you wrote it, and so does your Hive.
- **A file of yours kept beside an old Table notebook** gets a box that names what still reads it:
  leave it there, or change that line too.
- **The Project's folder now takes the module name `tables`**, which is PyTables' own too. If PyTables
  is installed, as with Anaconda, put the Project first with `sys.path.insert(0, ...)` in each run,
  and save `.h5` files in a script that doesn't have the Project on its path. A run that saves one
  gets a box.
- **If a scheduler runs a table's `.hql` by its path, change the path there.** Each is beside its
  table's file now. One box in the checklist lists every old path with its new one. If it finds
  them by a pattern, such as `tables/*/*.hql`, keep each `<table>.original.hql` out of it. A
  converted table has one there now: it is someone else's script, and running it writes their table.
- **If a scheduler runs a Table notebook by its path, it finds nothing there**, as 9.0 has no Table
  notebooks. One box lists each that has a cell of yours that sends or saves something, such as
  `run_execute(write(), execute)`, with what to run in its place.
- **Code that finds your tables by their old folders gets one box a file**, such as
  `glob("tables/mart_dev__*")` or a listing of `tables/`: it would find none, and write nothing. The
  box gives the line that names each table in 9.0.
- **`export()` and `project.check()` pass over those copies too.** `export()` no longer records
  the copy of a Building block as a new one, and `project.check()` no longer lists an `#
  UPGRADE` mark that is left only in a copy. If your Lineage state already has a row for a copy,
  the next recording marks it removed, once.
- **What the Upgrade does**: it moves each table into its one file, its Hive unchanged, and
  writes the two notebooks. What 9.0 has no use for goes to `admin/removed/`, in
  a folder named for the Upgrade: nothing is deleted. It sends nothing to the warehouse. If a
  step fails, it puts your files back as they were.
- **The Upgrade proves that each table gives the Hive it gave.** It builds each table's `create()`,
  `session_settings()` and `write()` twice, from its old files and from its new one. If one line
  differs, it stops, names the table, shows the line as it was and as it would be, and puts your
  files back. Each table it couldn't compare, such as one whose `write()` asks the warehouse or
  holds the time now, gets a box that says what to do, such as the call that shows its Hive.
- **Code written in a hurry gives what it gave**: an import below a constant of the same name, a
  trial cell above `# logic`, tables a Building block hands on to each table that imports it, your
  own `days_between` beside the one 9.0 adds, Windows line ends in a cell. A `seed()` an older
  `convert` wrote goes, as 9.0 has no Seed. A connection your setup cell opened is not copied into
  a table's file: the function that used it gets a mark.
- **Your Scheduled runs run as they are**, at the same paths. `project.load(...)`,
  `project.build_run(...)`, `project.run_tables(...)` and the other calls they make work as before,
  in a helper or a script of yours too, in a Building block, or in a function of a table's logic.
  The Upgrade changes only a run's
  imports from `references/`, as that folder is gone, and adds one line where 9.0's `from
  sqlglot_composer import *` gives a name the run imports above it, such as your own
  `days_between`: your import again, below it. A cell it can't read, or a line that names a file
  that moved, gets a box and stays as it was. A run that imports a table now runs the top of that
  table's file, and of each table it reads, so it needs the libraries, settings and rights those
  lines use.
- **A run stops where it would write nothing.** In a Project that has 9.0's folder and no Upgrade
  yet, each call of `project` in a run that needs your tables stops and names
  `project.upgrade()`.
  `project.run_tables(execute=execute)` stops where it finds no table to write.
- **To add the loop to a run made before 8.13, follow how-to 31**, "A run made before 8.13". Your own
  `project.build_run(...)` line goes inside the loop, with its `leave_out=`, and its `run_values=`
  given the loop's day where they held one fixed day. The loop
  moves only the Toolbox's `today()`: the checklist names each table's file and Building block that
  calls `datetime.date.today()` or `datetime.now()`, to change first.
- **An action on a folder that isn't a Project's writes nothing there.** After `Project(".")` in a
  notebook in `admin/`, each action that writes a file stops, and names `Project("..")`.
- **`project.check()` says so where `admin/project_version.txt` gives no version**, in a Project 8.x
  wrote. It said that there was nothing to do.
- **A line of your `.gitignore`, such as `*.xlsx`, leaves no file of the Toolbox out of a commit.**
  `sqlglot_composer/` has a `.gitignore` of its own that sees to it, so copy the folder in whole, that
  file too.
- **Commit `admin/log.csv`** and `admin/project_version.txt`. A run adds a line to the log for each
  Statement it sends. Without the log, or the right to write it, it still sends, and warns once.
- **A table folder `admin/registry.csv` didn't list is still only read by your runs.** Its file ends
  in `WRITTEN_BY_RUNS = False`. Delete that line to have a run that reads it write it first.
- **`admin/run_tables.ipynb` stays** if it holds `project.run_tables(execute=execute)`, or a cell of
  yours that sends with `run_execute(...)` or `execute(...)`, since your scheduler may run it.
- **Copy in the new Copilot files**, the `copilot/` folder, so Copilot writes 9.0's code.

### Where each file went

| In 8.13 | In 9.0 |
|---|---|
| `references/ops__jobs.py`, a table you read | `tables/ops/jobs.py` |
| `references/mart_dev__team_days.py`, a table you write | `tables/mart_dev/team_days.py`, with its logic |
| `references/ops.py`, and `from references import ops` | gone: import each table, `from tables.ops.jobs import jobs` |
| A Table notebook's logic cell | the same functions, in the table's file, `tables/mart_dev/team_days.py` |
| A Table notebook's other cells | `admin/workbench.ipynb`: name any table, and see its Hive, rows and lineage |
| A Table notebook's `.hql` | beside the table's file, `tables/mart_dev/team_days.hql` |
| The Workflow notebooks in `admin/workflows/` that brought tables in | `admin/onboarding.ipynb`, a cell for each |
| The other Workflow notebooks in `admin/workflows/` | one call each, in the next table |
| The other notebooks in `admin/`, such as `admin/run_tables.ipynb` | one call each, in the next table; `admin/run_logs.ipynb` stays |
| `DECISIONS`, the answers in a Workflow notebook | a Decision line in the table's file, such as `KIND = "history"` |
| `admin/sent.csv` | `admin/log.csv` |
| `admin/admin_log.md` | `admin/log.csv` |
| `admin/registry.csv` | gone, the old one kept in `admin/removed/`: the files in `tables/` are the list |
| `run_values.json`, in a converted table's folder | gone: a Run value is named in the table's file, `run_value(period_end)` |
| `references/reference_sheet.csv` | `tables/reference_sheet.csv` |

### What each call is now

`from sqlglot_composer import project` is now
`from sqlglot_composer import Project, SavedTable, Table`. Then `project = Project(".")` opens
your Project, and `table = project.table("mart_dev.team_days")` one of its tables. The calls
that bring a table in come from `from sqlglot_composer import onboarding`. The table below is for new
code: your Scheduled runs, and the helpers and scripts beside them, keep the calls they have.

| In 8.13 | In 9.0 |
|---|---|
| `from sqlglot_composer import project` | `from sqlglot_composer import Project, SavedTable, Table` |
| `project.start()` | `Project.start()` |
| `project.load("mart_dev.team_days")` | `from tables.mart_dev.team_days import team_days` |
| `project.table_reference("ops.jobs")` | `from tables.ops.jobs import jobs`, or `project.table("ops.jobs")` |
| `project.add_references(...)` | `onboarding.add_table("ops.jobs", query)` |
| `write_table_reference(...)` | `onboarding.add_table("ops.jobs", query)` |
| `project.new_table(...)` | `onboarding.add_table("mart_dev.team_days")` |
| `project.reference_from_logic(...)` | gone: you write the table's columns in its file, above its logic |
| `project.convert(...)` | `onboarding.convert(...)`, or `onboarding.convert_workbook(...)` for a workbook |
| `project.scan_hive(...)` | gone: `onboarding.convert(...)` sends no change, and says what it made and left out |
| `project.compare_batch(...)` | `onboarding.compare(table, query=query)`, a table at a time |
| `project.batch_tables(...)` | gone: convert keeps no batch, and names each file it wrote |
| `project.remove_conversion(...)` | `table.remove()`, for each table it made |
| `project.write_decisions(...)` | type the answer on its Decision line, or `project.write_decision(...)` for a fixed value, such as `"history"` |
| `project.do_next(...)` | `project.check()`, which names what waits on you |
| `project.run_workflow(...)` | gone: each Workflow is one call |
| `project.promote(...)` | `table.promote()` |
| `project.promoted_tables(...)` | gone: the files in `tables/mart_prod/` are the list |
| `project.run_tables(...)` | `table.write(execute)`, or a Scheduled run for several in order |
| `project.seed_tables(...)` | a Scheduled run, given every past day in its Days cell |
| `seed_copy(...)` | gone: a Scheduled run writes a table's past days |
| `project.remove_table(...)`, `project.remove_reference(...)` | `table.remove()`; for a source table, move its file to `admin/removed/` yourself |
| `project.rename_table(...)` | gone: add a table with the new name, and move the logic into its file |
| `project.new_run_value(...)` | write a function in the table's file, and name it: `run_value(period_end)` |
| `project.register(...)` | gone: a file you put in `tables/`, `building_blocks/` or `scheduled_runs/` is found |
| `project.remove_scheduled_run(...)` | gone: delete the run's folder, once your scheduler no longer runs it |
| `export_hive()` | `table.export()` |
| `project.export_run_hive(...)` | gone: `project.build_run(...)` prints a run's Hive |
| `project.export_run_lineage(...)` | gone: `project.export_project_lineage()` draws each run beside the tables it writes |
| `project.export_project_lineage()` | the same call, on your Project |
| `project.export_lineage_difference(...)` | the same call, on your Project |
| `project.record_lineage_state()` | `table.export()` records it, or `lineage.record_lineage_state(project.root, "by hand")` |
| `project.describe_logic(...)` | gone: give Copilot the table's file |

`lineage` is `from sqlglot_composer import lineage`. `project.new_block(...)`,
`project.remove_block(...)`, `project.new_scheduled_run(...)`, `project.build_run(...)`,
`project.collate_run_logs()` and `project.refresh_reference_sheet()` are called as before, on the `project` you opened.

### What's new

- **`hivevars=` fills a variable you wrote by hand too**, such as `${hivevar:run_dt}` in a converted
  script: `project.build_run(statements, hivevars={"run_dt": RUN_DATE})` sends its SET line before the
  write. The refusal of a variable nothing sets now says so.
- **A table is one file.** `tables/mart_dev/team_days.py` holds the table's columns, its Decision
  lines and its logic, and its `.hql` is beside it. Another table imports it in one line.
- **What you do with a table is on the table**: `table.hive()`, `table.preview(query)`,
  `table.create(execute)`, `table.write(execute)`, `table.lineage()`, `table.export()`,
  `table.change(execute, ...)`, `table.promote()` and `table.remove()`.
- **An edit needs no restart.** Each of those, `project.check()` and `onboarding.compare`
  read a table's file, and the files it imports, as you last saved them. `project.check()` also
  names a blank left in a Building block a table imports. `project.export_project_lineage()` and
  `project.export_lineage_difference()` write the Project's lineage pages, as in 8.13.
- **Nothing in use is moved away unseen.** `project.remove_block(...)` moved a Building block to
  `admin/removed/` while another imported it with a dot, as `from .first_block import DAY` does, and
  the tables that needed it no longer imported. It now stops and names that file. It,
  `table.remove()` and `table.promote()` see an import however it is written, such as
  `from tables.mart_dev import job_days`; the last two also name a Scheduled run that calls
  `project.load("mart_dev.job_days")`. All three read a `.py` file you keep beside a Scheduled run's
  notebook too, such as `scheduled_runs/weekly/helper.py`, and name it. All three pass over the copies
  Jupyter keeps, and the notebooks papermill saved of past runs. A Building block
  in another encoding, which its first line names, no longer stops `project.remove_block(...)`,
  `table.remove()` or `project.check()`. The Lineage difference now names a Building block that
  another one imports with a dot, where a change in it changed a table.
- **Two notebooks.** `admin/onboarding.ipynb` adds, converts and compares tables, and
  `admin/workbench.ipynb` works on any table.
- **Decision lines.** What only you can decide waits in the table's file, as
  `COLUMN_1_NAME = None`. Type your answer over the `None`. `project.check()` names each one
  that waits, and the file it is in.
- **SQL in, steps out.** At **Read SQL**, SQL Builder draws a query you paste, or one in a
  `.hql` or `.txt` file, as steps. The drawing stands beside your own, which stays until you press
  **Put it in my drawing**. It needs no rows: the tables and columns the SQL names are enough, and
  a `SELECT *` asks for the CSV whose header says the rest. What no step says, such as a LATERAL
  VIEW or a LAG, is one called **As written**, which holds that SQL and why. Each drawing is
  checked first: its SQL must give the rows yours gives, on rows made up to try both, or it says
  it isn't proven. A calculation, such as `mins + cost`, is a New column only over rows you gave:
  a New column takes a blank as 0 or as empty text, and your SQL doesn't, so with no rows it is
  kept as written. SQL of several queries, such as two totals joined or a `WITH` query read
  twice, is a drawing of several lines, each named as its query. A `.hql` SQL Builder saved opens
  as the lines it was, which a comment on top of it names. A CSV you tick after opening the SQL
  fills the table of its name, whether or not its name says the database.
- **A file SQL Builder saves says what it is.** The `.hql` and `.txt` start with a few comments, and
  the Excel file has the same on its first sheet, **Read me**: what the query gives, in a sentence;
  the tables it reads, and the CSV each was tried on; what to check first, such as a database not
  given, a tie, a Filter no row meets or a part kept as written; and what to do next. `convert`
  keeps none of it, and Read SQL makes it afresh.
- **SQL Builder says what each press did, and what is next**: the rows a file gave, the CSVs a folder
  holds, the steps drawn from your SQL. A Join that repeats rows or matches none says so beside its
  rows, and so does a Filter that keeps every row or none.
- **SQL Builder says when quotes are part of a value.** Type `'FAILED'` in a Filter, quotes and all,
  and a line says so on top of the SQL and when you save.
- **The Workbook check keeps the right groups.** A `HAVING` with a total and a grouped column,
  such as `HAVING SUM(cost) > 12 AND owner <> 'ann'`, and a `LEFT ANTI JOIN`, gave wrong rows in
  the check and in the rows SQL Builder shows. The Hive written was right.
- **The SQL of any Formula workbook.** Read SQL opens an `.xlsx` too, and shows the SQL of each
  result with what the conversion refused or marked, and **Save SQL** beside it, which saves it in
  `outputs/`. A PivotTable is drawn where the steps say
  it; for bins, a Top 10, a calculated item or a base item it shows the SQL alone, and why.
- **A name that starts with an underscore is in backticks.** Hive refuses `SELECT _c0`, its own name
  for a column with none, and reads `` `_c0` ``. Each Statement, conversion and SQL Builder's SQL now
  writes such a name so. A LATERAL VIEW's alias in backticks, such as `` `order` ``, keeps them, and
  a Python step saves rows to a table or column named as one of Hive's own words.
- **A name that is one of Hive's own words, such as `user` or `date`, is in backticks in the Hive
  the Toolbox sends or exports.** A query that `convert` kept as Hive, for a table called `user`,
  was written with `` CREATE ... mart_dev.`user` `` and then
  `INSERT OVERWRITE TABLE mart_dev.user`, which Hive refuses. A partition column called `date`,
  and such a name you write without backticks in the text of `unchecked_column` or
  `unchecked_derived`, now have them too. A message, a printed column or a lineage page may still
  show such a name without them. A field inside a type, such as `struct<user:string>`, and every
  other name are written as before.
- **SQL Builder, in a notebook.** Run `SQLBuilder()` in a cell, give a few rows of each table,
  and draw the logic as steps with the notebook's own controls. The rows come from CSV files in
  the folder `inputs/` beside your notebook, each named as its table, such as
  `ops.job_runs.csv`, its cells separated by commas, semicolons or tabs, or you paste them. A
  name Hive can't take, such as `Sales 2026.csv` or a column `Order ID`, becomes `sales_2026` or
  `order_id`, and a note says so. The drawing stays on top, over five tabs: Tables, Steps, SQL
  and rows, Save, and Read SQL. Each step shows its rows beside its questions, and the SQL up to
  it: the Toolbox works them out from the rows you gave. Put a step in between two others, move
  one up or down, or take one out: the others keep your answers, and one that reads a column no
  longer there says which step had it. Undo and Redo go through every change. A **Filter** takes
  several conditions, all or any of them, with groups inside, such as a and (b or c). A **Group
  and total** gives any number of totals, for each key or the whole table. A **Join** shows the
  columns it matches as pairs, in an order you can change. **Add a line** works out a second
  result: each line of steps has a name, and starts from a table or from another line, and a
  Join or a Stack takes either, so you can join two totals. In the SQL a line is a query of its
  name after `WITH`. **Keep the first rows of each group** gives, say, the latest run of each
  job, and says beside the SQL, and in a comment on top of it, where rows tie. **Compare with
  its group** adds a running total, a rank, a row number or the group's total to every row.
  **Save all** writes to the folder `outputs/`: the SQL as a `.hql` file, which
  `onboarding.convert("job_teams", file="outputs/job_teams.hql", query=query)` makes a table of;
  the same as text; and the drawing as an Excel file, a Formula workbook, which it opens again.
  The SQL can be saved with no database: `onboarding.convert` takes it as `database="ops"`. A
  formula or a step that can't be written as Hive stops the SQL from being saved, by its number
  and with what to change. It writes over a file only after a second press that names it. It
  never reads your warehouse, so a person with no connection can use it. To give a person SQL
  Builder and nothing else, copy its folder alone, `sqlglot_composer/sql_builder/`, into a repo
  of its own: its `README.md` says how, and there `from sql_builder import SQLBuilder` brings
  it. It needs the package `ipywidgets`, which nothing else in the Toolbox does: without it, the
  cell says what to ask your workspace's owner for. If your Project has `admin/builder.html`,
  the page an earlier 9.0 drew in, or a `.drawing.json` beside a table's file,
  `project.upgrade()` moves it to `admin/removed/`.
- **A step or a column named as another query is no longer read as that query.** In a Formula
  workbook, a Power Query with a step, a column or a field named as another query, such as
  `[mins]` beside a query `mins`, was taken to read that query: its Hive had a query it didn't
  need, or the workbook was refused as a loop.
- **A Formula workbook's Hive carries fewer columns.** A query after `WITH` kept a column where
  another table's column of the same name was read, and every column where its rows were only
  counted. It now keeps those read from it, or one column to count.
- **Formula columns on a query that only loads a table read that table straight.** Their Hive had a
  query in brackets around it that changed nothing.
- **A filter of one total of a whole table runs.** In a Formula workbook, a filter after a
  Table.Group with no key was a HAVING with no GROUP BY, which Hive may refuse. It is now a
  WHERE on the group, in brackets.
- **A window over another window's column converts to Hive that runs.** In a Formula workbook, a
  rank of a running total, say, reads that total from a query in brackets, as Hive takes no
  window inside another, nor one in a join's ON.
- **A workbook's Hive is closer to Excel.** `RIGHT` gives the whole of a text shorter than it
  asks for, `TRIM` joins two spaces together where your rows hold them and is marked where they
  don't, a number in `AND`, `OR` or `IF` is compared with 0, and an empty Table is read as no
  row. What a query's column holds comes from the query's steps, never from the rows in the
  Table it loads. `SUMPRODUCT` comparing a column with this row's cell, as a rank in a group
  does, no longer compares the column with itself; a Table or column named by a word Hive
  reserves, such as `group`, is in backticks; `LEN` or `TRIM` of a number reads it as text,
  marked; and a total in a column named like the one it matches in another Table is no longer 0.
  A date or a number beside `""`, as `IF([@late]="",[@dt],[@late])` gives, stays a date or a
  number that may be blank; `AND`, `OR`, `MIN` and `MAX` leave out a blank cell; and a running
  total is marked, not refused, where a query's step only might leave a blank. A blank number
  joined to a text, as `[@n]&"!"` joins one, is no text, as in Excel, where it was a 0.
  The Workbook check now runs `INT`, `SQRT`, `MOD` and `MIN` or `MAX` of cells,
  and rounds, divides and writes a date's month as Hive does.
- **Each table drawn on its lineage page.** The page `table.lineage()` writes also shows the
  table's logic as shapes, each table it reads, join and stack a box, with arrows to the table
  it makes. Click a box to read its part.
- **`project.check()` finds more**: an open Decision line, a blank left in a file, a file that
  doesn't import, a `.hql` older than its `.py`, a prod copy edited by hand, tables that read
  each other in a loop, and a column change left half done. `project.check(query)` also
  compares each source table and each Saved table with the warehouse.
- **An older Toolbox in a newer Project warns.** Import a Toolbox older than the one that last wrote
  the Project, and it names both versions and which `sqlglot_composer` folder to copy in.
  `project.check()` says so too.
- **A new column carried down.** `project.change_column(...)` shows each file and each ALTER
  between a source table and the tables that need the column. Its `run(...)` then applies
  them, and writes the past days again. It stops where only you can choose, and goes on from
  there. `project.cancel_column_change()` gives the change up.
- **A table changed in one call.** `table.change(execute, add_columns={"region": "string"})`
  sends the ALTER and writes the column into the table's file. So do `rename=` and `retype=`.
- **Making a table is a call of its own**, `table.create(execute)`, logged as every send is.
- **Every Scheduled run is a loop.** 8.13's Days cell and Loop cell are now how a table's past
  days are loaded too: list them all the first time. `START_FROM` is gone: run a failed day again
  whole, with the `days = [...]` line `log.done()` prints. The build warns when the table's
  write is an `"append"`, which would add that day's rows twice.
- **`CURRENT_DATE` follows the Run day.** In a Loop cell, `CURRENT_DATE` and
  `CURRENT_TIMESTAMP` in a table's Hive give the day being run, as `today()` does.
- **Conversions say what they did.** Each names every write it left out, every calculation that
  may give other rows, and the columns that look like the Key. Hive the Toolbox can't write, such
  as a NAMED_STRUCT or `grouping__id`, is kept in your script's own words, for you to read and answer
  `REVIEWED = True`, and the tables beside it convert. Where it can't be kept, its table is left out
  and named, with its file and line.
- **convert fills a table by position, not by name, as Hive does.** Where an INSERT's SELECT
  names its columns in another order than the table's, each value goes where your script put it,
  and convert says which went where. Several INSERTs into one table become one write only where it
  leaves the same rows. Otherwise convert stops, names the two lines and says what to change. The
  exception is a Partition the script empties and gives no rows: write() leaves its old rows there,
  and convert prints that it may.
- **convert follows what a script does to each table, step by step.** A table it drops, empties or
  makes for one session starts each run with no rows, so its write() replaces them. A Partition it
  empties, then adds to, is replaced. Where write() keeps rows the script takes out, convert
  prints the lines that take them out too. A temporary or dropped table nothing reads gets no
  file, and convert says so.
- **A table filled twice, with a query reading it in between.** Each query gets the rows the table
  held when it read them, where convert can put them in that query's `WITH`. Where it can't, as
  when the first fill adds to rows already there, convert stops and names the lines. In a copy of
  the script, put the first fill's SELECT, in brackets, where the query reads the table, or, if
  the query should read every row, move it below the last fill. Then convert the copy. For a script
  that adds rows and then takes out the repeats, convert prints what to read in the table's place:
  its own rows and the new ones, joined with UNION ALL.
- **A Scheduled run no longer empties a table for a variable nothing sets.** A `write()` you import
  from a table's file is checked as `table.logic.write()` is: a `${hivevar:d}` with no value stops
  the build. A run made before 9 prints a warning. `project.check()` also names each run that needs
  a table whose file is gone.
- **convert takes more of a script as it is.** A DELETE of whole Partitions, a table built under
  another name and then renamed, a Database named by a variable, as in `${hivevar:src}.orders`,
  and a view made before its table is filled all convert. It reads past ADD JAR, CREATE DATABASE
  and DESCRIBE. A property the script sets with ALTER TABLE goes in `properties=`. A write that
  keeps the newest row of each Key keeps the rows the table holds, whatever type its version is.
- **Fewer lines from convert, and code to copy that is right whichever day you run it.** The
  opt-outs it adds are one count, with the files to check, and each `# CONVERSION:` line there says
  what to check. In the code you copy, a value a SET line or a Script tag gives is `"..."`, and
  convert names the value to write there. If a table reads an original your script writes later,
  as a backup does, convert shows the import that reads yours, and says which of the two to write
  first.
- **`remove()` refuses a table that another table's file or a Building block loads by name**, in
  `project.load(...)`, as it does one they import.
- **An unanswered Script tag is never sent.** `table.create(execute)`, `table.write(execute)` and
  a Scheduled run refuse it, and name its line. A write() also refuses a `${name}`,
  `${hivevar:name}` or `${hiveconf:name}` that no SET line gives a value. `table.preview(query)`
  and `onboarding.compare` write the value the table's own SET lines give in its place.
- **ORC or PARQUET, as you choose.** `stored_as="ORC"` or `stored_as="PARQUET"` in a table's file
  says how it is stored, and a script's own choice is kept when you convert it.
- **One log.** `admin/log.csv` has a line for each action and each Statement sent, those that
  failed too.
- **Fixed: a Loop's day is no longer lost after an apostrophe in a comment.** In a table kept as
  Hive, a comment such as `/* the day's failed */` left `CURRENT_DATE` as it was, so a catch-up
  run loaded today's rows for every day, with no message. Each day now reads as its own. If a
  table of yours has such a comment and reads `CURRENT_DATE` or `CURRENT_TIMESTAMP`, write its
  past days again.
- **Fixed: the log knows a write that comes after a comment with an apostrophe**, and no longer
  counts an `INSERT` that is only named inside `/* */`.
- **Fixed: `convert` keeps a SET value with `--` inside its quotes whole.** `SET
  hivevar:label='late -- check';` became `'late`, with its quote left open.
- **Fixed: a file format only named in a comment is not taken for the table's.** `convert` read
  `/* was STORED AS ORC */` as the format.
- **Fixed: `write()` no longer refuses for a Hive variable that is only named in a comment**,
  such as a filter someone commented out.
- **Fixed: `preview(query)` fills in a SET value as Hive reads it**, with no blanks around it
  and no `--` comment after it.
- **Fixed: a product, sum or difference of decimals gets the type Hive gives it.** `convert`
  gave `price * rate`, of two `decimal(10,2)` columns, a `decimal(10,2)`, which rounds the
  amounts. It is now a `decimal(21,4)`, and `price + rate` a `decimal(11,2)`, as Hive 3 makes
  them.
- **Fixed: `convert` asks for a type it can't tell.** One date less another was a `date`, and is now
  a Decision line. One decimal divided by another was a `decimal` of the first one's size, and has
  the one Hive gives it now, such as `decimal(23,13)` for two `decimal(10,2)`. `COALESCE(SUM(price), 0)` of a decimal was an `int`, which drops the cents.
- **Table files already written keep their types.** If a table you converted before holds a
  product, a sum or a difference of decimals, or a `COALESCE(SUM(...), 0)` of one, look at that
  column's type in its file. `table.change(execute, retype=...)` changes it; then write the
  table's rows again.
- **A column change works out a Building block's day for each Run day.** With a day such as `DAY
  = today().isoformat()` at the top of a Building block, `change.run(...)` wrote every day in
  `days=` with the rows of one day, and said that no Run day failed. With `DAY =
  run_value(today)` there, it could replace a Rebuilt table with no rows. Each Run day, and each
  Rebuilt table's write, now reads your tables and Building blocks from their files again.
- **A Building block you edit while a column change waits is read as it is now.** The two cells
  were refused until you restarted the notebook, if it had already imported the table. Days already
  written with the old block kept the rows it gave, and nothing said so. The Project now shows your
  edit, as it does for a table's file. It writes those days again, in each table that reads the
  block and each table that reads one of those. If you edit a block while `change.run(...)` runs,
  the days left wait for the two cells.
- **A file Notepad saved as "UTF-8 with BOM" is read like any other.** That puts a byte order mark,
  which you can't see, at the start of the file. `project.check()` then said "Nothing to do" of a table
  whose Decision line waited on you, `project.refresh_reference_sheet()` left the table out, and
  `table.promote()`, `table.change(...)` and `project.change_column(...)` stopped with a `SyntaxError`.
  `project.write_decision(...)` could write its answer in the wrong place. All of them now read the
  file, and one that edits it saves it without the mark. A file whose first line names another
  encoding, such as `# -*- coding: cp1252 -*-`, is read in that one, and an edit keeps it.
  `table.promote()` writes the prod copy in UTF-8, without that line.
- **A column change no longer refuses a table whose `write()` imports its day from a Building
  block.** It said the write had no condition on the Run day.
- **Read SQL asks for a name a variable stands for.** SQL Builder read `${hivevar:src}.runs` as
  `runs`, and `runs_${day}` as `runs_`, and said the SQL was checked. It now names the variable
  and asks you to write the real name in its place. A variable that is a value, as in `dt =
  '${hivevar:day}'`, is drawn as before.
- **Read SQL loses nothing around a query in brackets.** `(SELECT ...)` was said to write the
  table it reads, and the LIMIT of `(SELECT ...) LIMIT 5` was dropped without a word. The first
  is now read as the query it is, and the second is refused, saying what to take out. A table
  named in three parts, such as `hive.ops.runs`, is refused too: it lost its first part.
- **A workbook with a header such as `_c0` or `run__id` converts.** `convert_workbook` stopped
  with "runs has no column '_c0'" when it took a table's columns from the workbook's cells, as
  it named that column `c0`. It now names each column as the workbook's Hive reads it.
- **`database_settings` finds your Database in capitals or not.** With `MART_DEV` in
  `admin/databases.py`, `database_settings("mart_dev.job_days")` was refused.
- **Fixed: a table listed after a comma in Hive you wrote by hand is seen.** For `FROM ops.jobs
  j, mart_dev.teams t`, in `unchecked_hive(...)` or a table kept as Hive, the Toolbox saw only
  `ops.jobs`. A Scheduled run could then read yesterday's `mart_dev.teams`, with no message. It
  now sends that table's write first, as it does for a `JOIN`, and adds it if the table is in
  your Project and the run doesn't write it.
- **A run you make in 9.0 may be ordered otherwise than 8.10 would.** Print its build once and
  read the order. It may send a write earlier, add a table's write, or refuse a loop it didn't
  see before. A run made before 9.0 keeps the order it had, and prints one line where a new one
  would do otherwise. The one exception is `project.run_tables()` with no `tables=`: its order came
  from `admin/registry.csv`, which is gone, so it sends each table after every table it reads. For
  the old order, name the tables in `tables=[...]` as the copy of that file in `admin/removed/`
  lists them.
- **Fixed: a hand-written `DELETE` or `UPDATE` keeps its place.** Given `DELETE FROM` a table and
  then an `INSERT` into it, a run could send the `INSERT` first, and the `DELETE` then took out
  the new rows. What `statements()` gives after it is now sent after it, and what it gives before
  it stays before, for each write of that table. This holds in a run made before 9.0 too, and
  `export_lineage` and `table.lineage()` draw the two in the order you gave them.
- **Fixed: a hand-written `MERGE`, and a view or temporary table made with `CREATE ... AS`,
  count as writing their table.** What reads the table is sent after them. A run that has a
  `MERGE` of a table no longer adds that table's own write, as with an `INSERT`: give that write
  in `statements()` too if you want both. A view that reads a table your run then writes from
  that view is refused as a loop: make the view once, outside the run.
- **Fixed: a staging table is cleared after it is read.** A `DROP TABLE` or `TRUNCATE TABLE`
  given after the Statement that reads the table stays after it. Before, a run could send it
  first, and the Statement found no rows or no table.
- **Fixed: the Lineage page and the log no longer name a column as a table.** `EXTRACT(YEAR FROM
  dt)` made `dt` a table. The Lineage state records the right tables the next time you export,
  so the Lineage difference may show that change once.
- **Fixed: the code `project.check()` prints to refill a History table with a Key no longer
  empties it.** It dropped every Partition, then stopped. All that can stop now stands above the
  first line that takes a row out.
- **A table made again with other columns is dropped and made again in the warehouse first.**
  Hive fills a table by position, so a write into the old columns put each value where it was
  before, and the check called it settled. The code printed now has `table.change(execute,
  drop_table=True)` and `table.create(execute)` before the write. While a Decision line of that
  file waits on you, it says so and gives no code yet.
- **What to run for a table's saved rows is printed by the `convert` call that makes it again**,
  and by `project.check()` after it, no longer by the line that names the table.
- **`project.check(query)` names a converted table whose column type cuts a value.** An older
  `convert` gave `COALESCE(ROUND(amount * 1.07, 2), 0)` an `int`, which drops the cents, and
  `year(...)` a `tinyint`, which can't hold 2026. It asks your warehouse for the original's
  columns with DESCRIBE. It also names a column your INSERT doesn't list and the table lacks.
- **`project.check(query)` compares each converted table in the warehouse with its file**, in a
  Project an older Toolbox made, and says what to run where the columns, their order, their
  types or the Partitions differ.
- **It compares every other Saved table's columns too.** `table.promote()` writes files alone, so
  a column you added, renamed or gave a wider type in dev is still missing from the prod table, and
  its next write can fail. The check gives the lines to run, such as
  `run_execute(admin.add_columns(...), execute)`, and says to drop a table only where no ALTER
  would do.
- **`admin.add_columns` reads the table's file again**, so a column you saved in it since you
  imported the table counts. It compares names whatever their capitals, as Hive does.
- **A `.hql` left behind is named.** After you edit a Building block, `project.check()` names the
  `.hql` of each table that reads it. `table.promote()` says when the prod copy's `.hql` still
  holds the Hive from before. Both give the `export()` to run.
- **`table.promote()` reads your Scheduled runs more closely.** It passes over a table a run names
  in `leave_out=`, and says of one it takes with `table_reference(...)` that the run still reads it.
- **Fixed: `convert` reads a table whose file has capitals**, such as `tables/ops/Job_Runs.py`. It
  stopped with a `ModuleNotFoundError`.
- **The check says where a day with no rows keeps its old ones.** For a script that fills
  several fixed days, it gives the lines to run before each `write()`. It also says where a
  `SUM(CASE WHEN ... THEN 1 END)` became a count, which gives 0 in place of NULL.
- **Fixed: a right table is no longer called wrong** when its script is a `CREATE TABLE ...
  PARTITIONED BY ... AS SELECT`, and a query that reads a temporary table is no longer said to
  have changed since it was converted.
- **`convert` says when the file it replaces gave the table other columns**, with what to run if
  you had created that table.
- **Fixed: a query `convert` keeps whole as Hive gets the types Hive gives it.** A text plus 1
  was an `int`, one date less another a `date`, and a UNION ALL's column had its first SELECT's
  type, so an `int` stacked on a `double` lost its fractions. What can't be told is a Decision
  line.
- **`convert` tells the type of a SUM or an average of a decimal**: a SUM of a `decimal(10,2)`
  is a `decimal(20,2)`, and its average a `decimal(14,6)`.
- **Fixed: a variable a script sets twice keeps the value it had when another read it.** After
  `SET hivevar:a=1; SET hivevar:b=${hivevar:a}; SET hivevar:a=2;`, `b` was 2 where Hive had 1,
  so the wrong rows were read with no message. A staging table folded into the table that reads
  it keeps the value it was filled with too: two temporary tables, filled for two days of one
  variable, both held the last day. `project.check()` names a table an older `convert` made so.
- **Fixed: rows folded into a WITH are cut as their staging table cut them.** A `BIGINT` column
  makes 3.75 a 3, and the table that read it was given 3.75. `convert` now writes a `CAST` there,
  only where the value isn't of the column's type already.
- **Fixed: a type that waits on you is told to no later table.** A table that read a column whose
  type `convert` asked for was given `string` with no message, so its `MAX` went by text, and 9
  beat 10. It now has a Decision line of its own, or the type DESCRIBE gives.
- **Fixed: `convert` no longer guesses the type of a `TRUNC` of a number, or of a decimal beside
  a number typed with a point.** It gave `TRUNC(price, 1)` a `string` in a query kept whole, and
  `COALESCE(total, 0.0)` a `double`, which cuts a large total: Hive reads 0.0 as a decimal. The first
  is now a Decision line, and the second the total's own `decimal`. In code you write, `fill_null`,
  `if_else` and `first_match` tell no type there. A
  `CAST(... AS DECIMAL)` in a query kept whole is a `decimal(10,0)`, where `convert` stopped.
- **Fixed: `convert` reads SET lines as Hive does.** `SET hive.exec.parallel;`, which only shows
  a value, no longer empties it, and a folder such as `/data/*/part` no longer stops `convert`.
- **Fixed: a write kept as Hive that fills several days runs in Hive's strict mode.** Its file's
  `session_settings()` now has the two SET lines it needs.
- **Fixed: `convert` gives each column with no name its own type.** In a query it kept whole as
  Hive, `CAST(note AS STRING), CAST(note AS INT)` gave the text column the type `int`, so its
  text was saved as NULL, with no message. If a table you converted before has two such columns,
  look at their types in its file. `table.change(execute, retype=...)` changes one; then write
  the table's rows again.
- **Fixed: a `SELECT *` over a LEFT SEMI or LEFT ANTI JOIN is the first table's columns**, as in
  Hive. `convert` made a table with one column called `*`, and Read SQL showed the second table's
  columns too. Where `convert` can't tell a `*`'s columns, or it gives one name twice, it now
  stops and asks you to list the columns in its place.
- **A struct's field keeps its name when you convert.** `tags[0].owner` is the column `owner`,
  and `(mins)` is `mins`, as Hive names them, so `convert` asks for no name there. A query that
  read such a field from its WITH stopped with "c has no column 'owner'".
- **`compare_with_original` names a CAST with no `AS` as Hive does**, `_c1` for the second
  column. It took it for the column the CAST reads, and sent SQL that Hive refuses. Give it a
  name with `AS`.
- **`unchecked_derived` takes the name Hive gives a column with no `AS`.** Declare the
  `SUM(mins)` of `SELECT job_id, SUM(mins)` as `_c1`, which was refused. `CAST(mins AS INT)` is
  `_c1` there too: a Statement that reads it as `mins`, which Hive refuses, now stops before
  anything is sent. A table file that declares `mins` and doesn't read it runs as before.
- **`convert_workbook` takes a header that starts with two underscores**, such as `__mins`. It
  stopped with `AttributeError: __mins`.
- **Read SQL keeps a column a variable names in its table.** `A.${kind}`, of `FROM ops.runs A`,
  lost its table where the alias is in capitals. A variable in a name before an alias, as in
  `ops.runs_${day} r`, is now named in the message that asks for the real name.
- **An Unchecked piece with `DIV` in it builds on sqlglot 30.38.0 and later.** There sqlglot
  writes brackets of its own round `DIV`, so `60 * unchecked_column("{x} DIV 60", x=...)` stopped
  with "wrote Hive that doesn't read back the same". It gives the Hive it gives on 30.23.0.

### Gone, with nothing to do

- Batches, their index and `finished/`: a converted table stands on its own.
- The Seed, and the `SEED` line in a table's description. The Upgrade keeps each old line in
  `admin/removed/`.
- A Scheduled run's own lineage page and its `.hql`.

## 8.13

8.13 gives each new Scheduled run a catch-up loop: its Days cell says which days it runs, such
as every day a table holds up to today, and its Loop cell runs its Statements once for each,
as of that day. Catch up on a wide range first, then run daily. A day that fails doesn't stop the
rest, and each run's Run log says which did.

`project.upgrade()` needs a supported version in `admin/project_version.txt`.
If the file is missing or damaged, restore it from a backup. For a Project older
than 8.10, first use Toolbox 8.10 to bring it up to 8.10.

### To update from 8.12

- **Copy in 8.13's `sqlglot_composer` folder**, as the README's Update says, **restart your
  notebook's kernel**, then **run `project.upgrade()`**, step 1's cell of
  `admin/workflows/upgrade/upgrade.ipynb`, and read `admin/upgrade_8.13.md`.
- **What the Upgrade does, from 8.12**: it adds `admin/run_logs.ipynb` and writes the
  scheduled_run Template again, so a Scheduled run you make from now on has the Days and Loop
  cells; if you changed that Template, it marks it, `# UPGRADE 8.13:`, for you to copy in the
  new cells by hand. It writes the text of `admin/scheduled_runs.ipynb` again, keeping its
  code cells. Each Scheduled run you made before stays as it is, and runs as before: how-to
  31, "Schedule a run", shows how to add the loop to one by hand. Each line of yours still
  passing `overwrite=True`, or setting `OVERWRITE = True`, such as in the convert notebook, is
  marked with the `OVERWRITE` line to use in its place, a change for you to make. It sends
  nothing, and records the Lineage state.
- **`project.convert(..., overwrite=True)` is refused**, as 8.12 said: leave `overwrite=` out
  and answer each file in `OVERWRITE`. The refusal gives the `OVERWRITE = {...}` to paste.
- **Copy in the new Copilot files**, the `copilot/` folder, so Copilot writes the Days and Loop
  cells.

### What's new

- **A loop in each new Scheduled run.** Its Days cell lists its Run days,
  `days = days_between(first_day, last_day)`, and its Loop cell runs
  `with log.day(day):` for each, building and sending the run's Statements as of that day:
  `today()`, `today_in(...)` and each Run value built on them give the Run day. Its first run
  catches up, with `first_day = earliest_partition(job_events.dt, query)`; then
  `first_day = last_day` runs it daily.
- **Helpers that get the days right.** `earliest_partition`, beside `latest_partition`, gives
  a table's oldest Partition; `as_day` reads a day written as 20260924 or "2026-09-24";
  `today_in("America/Chicago")` gives today on that zone's own clock, right across each change
  of clocks; `days_between` lists the days from one to another; and `as_of(day)` runs a block
  as of a day.
- **A failed day doesn't stop the run.** Its error is printed and logged, the rest of that day
  skipped, and the next day run; `log.done()` prints the days that failed as a
  `days = [...]` line to paste into the Days cell. The notebook ends as a success for the
  scheduler, so read the Run log for the days that failed.
- **A Run log.** `run_log()` gives the run's Run log, `run_log.csv` beside its notebook, a
  line for each Run day: ok, or failed and why. `project.collate_run_logs()`, which the new
  `admin/run_logs.ipynb` runs, collates every run's Run log into `admin/run_log.csv`, sorted.
- **`overwrite=True` is gone** from `project.convert`, as 8.12 said.
- The Intermediate Example project has a second Scheduled run, `daily_team`, made with the
  loop.

## 8.12

8.12 makes converting again safe and Copilot's Hive ready to convert. convert run again stops
before it writes over any file and asks you, file by file, in `OVERWRITE`; a column the Hive
gives no name is a Decision you answer; and Copilot writes Convertible Hive unless you ask
for plain Hive.

### To update from 8.11

- **Copy in 8.12's `sqlglot_composer` folder**, as the README's Update says, **restart your
  notebook's kernel**, then **run `project.upgrade()`**, step 1's cell of
  `admin/workflows/upgrade/upgrade.ipynb`, and read `admin/upgrade_8.12.md`. A Project any
  older version last wrote, from 7.1 on, upgrades straight to 8.12 the same way, each
  version's step in turn: read the notes of each version after yours, below, and each step's
  checklist.
- **What the Upgrade does, from 8.11**, with nothing for you to change by hand unless you
  patched `json.dumps`: it writes each Workflow notebook again, each notebook as it was kept in
  `admin/removed/`, keeping each name you gave, each step cell you wrote in and your answered
  decisions cell; the convert notebook's names cell gains `OVERWRITE = {}`, which its step 1
  hands to convert, `project.convert(..., overwrite=OVERWRITE)`. It writes the text of
  `admin/check_project.ipynb` again. It moves every batch's fresh copies, in a folder named
  fresh, to `admin/removed/`, as convert writes none any more: an open batch's too, so finish
  comparing those first, or find them in the Upgrade's folder there. If you patched
  `json.dumps` to get past "Object of type date is not JSON serializable" in 8.10 or 8.11, it
  marks the line in each file that sets it, for you to take the patch out. It sends nothing,
  and records the Lineage state.
- **`project.convert(..., overwrite=True)` still works, with a warning**: it is read as
  `overwrite={"all_files": "overwrite"}`; Toolbox 8.13 takes it away. Leave `overwrite=` out
  and answer each file in `OVERWRITE` instead.
- **Copy in the new Copilot files**, the `copilot/` folder, so Copilot writes Convertible
  Hive.

### What's new

- **convert run again stops before it writes over a file.** Any file it would write that is
  there already holding something else, a Table notebook you edited, a file another batch
  wrote, or the batch of the same name already compared (in `finished/`), stops it: it writes nothing, lists every such
  file of the batch at once, and ends with an `OVERWRITE = {...}` to paste into the convert
  notebook's names cell. Answer each file `"overwrite"`, which moves the old one to
  `admin/removed/` and writes the new one, or `"keep"`, which leaves it as it is;
  `"all_files"` answers the rest. `project.check()` names a batch that stopped, with its
  `OVERWRITE`. convert writes no copy in `fresh/` any more.
- **A column with no name is a Decision.** A calculation the Hive gives no `AS`, such as
  `SUM(r.duration_mins)`, which Hive names by its place in the SELECT (`_c0` for the first
  column, `_c1` for the second, and so on), is listed under
  `"columns"` in the decisions cell with a name proposed, such as `sum_duration_mins`:
  answer `{"columns": {"_c1": "total_mins"}}`, or `"proposed"`. The name is written
  everywhere convert wrote the column, and the compare still pairs it with the original's
  `_c1`. Before, `_c1` spread into every file and the table's write was refused.
- **Copilot writes Convertible Hive**: every column it outputs, in each staging table and in
  the final SELECT, has a name of its own, and a write into a table lists that table's
  columns in the table's own order, so convert takes it without a guess. Ask Copilot for
  "plain Hive" for Hive with no such rules. A
  Metric request, Copilot file 19, asks your chatbot for Convertible Hive too.
- **Copilot changes only what you ask, briefly, and keeps what worked.** Every Copilot file
  but 00 says so: it gives back each cell or script it touched whole, renames or reorders
  nothing else, follows the file's Output with at most three sentences besides the steps, and
  on a refusal or a correction changes only what you named.
- **Fixed: Hive's INITCAP converts.** A script with `INITCAP(x)`, such as the Hive Copilot
  writes for Excel's PROPER or Power Query's Text.Proper, was refused by convert; it now
  converts to `hive_function("initcap", x)`.
- **Fixed: a write no longer stops with "Object of type date is not JSON serializable".**
  In 8.10 and 8.11, writing a converted table could stop with that error after the table was
  written, so the statements after it never ran. It happened when a Run value, such as
  `today()`, had given a date in an earlier write but wasn't called in this Python session, as
  in a scheduled run, which starts afresh each time. Now the Toolbox keeps that date, and if it
  ever can't record a write's Run values, a Warning says so and the run goes on. If a Scheduled
  run of yours stopped so, the statements after the table it named never ran: run them by
  setting `START_FROM` to what the stopped run printed, as a run that stops always says. If you
  patched `json.dumps` in a Run cell to get past it, the Upgrade marks the patch for you to
  take out.

## 8.11

8.11 changes and cleans up your own Saved tables: new Admin statements rename a column or
change its type, set a table's folder and add Partitions, `project.rename_table` renames a
table, and the change_a_saved_table Workflow takes any change, Hive of your own too. A fresh
start archives a table or a whole Conversion with what it made, and a Project action that
refuses writes nothing. And a state-based script converts: a table reading its own rows is
never a loop, and a History table may keep only the newest version of each row.

### To update from 8.10

- **Copy in 8.11's `sqlglot_composer` folder**, as the README's Update says, **restart your
  notebook's kernel**, so Python reads the new folder, then **run `project.upgrade()`**, step
  1's cell of `admin/workflows/upgrade/upgrade.ipynb`, and read `admin/upgrade_8.11.md`. A
  Project any older version last wrote, from 7.1 on, upgrades straight to 8.11 the same way,
  each step in turn.
- **Notebooks are written again**, each name and cell you wrote kept, and each notebook as it
  was is kept in `admin/removed/`: `admin/remove.ipynb`, whose removers now take what goes
  with what they remove; every Workflow notebook, the change_a_saved_table Workflow's
  `change` taking any Admin statement, an Unchecked statement or a list, and each decisions
  cell's comment naming the Newest-version write; and `admin/check_project.ipynb`'s text,
  which says what `project.check()` now names.
- **Your tables don't change, and nor does any answer in your Table references.** Only a
  comment does: the one above each History table's `WRITE` line, where it is as 8.10 wrote
  it, is written again to name `"newest_version"`, an answer it can now take; your `WRITE`
  line is kept. A batch finished before 8.11 may have kept fresh copies: in its `fresh/`,
  convert wrote one beside each file of its that you had changed, for you to compare, and
  nothing reads them. The Upgrade moves them to `admin/removed/`, as finishing a batch now
  does. It needs nothing changed by hand, sends nothing, records the Lineage state (recorded
  by `project.upgrade()`), and moves, renames, deletes and rewrites nothing under
  `scheduled_runs/`.
- **A batch converted before 8.11** doesn't record the Table references convert added for the
  tables it reads, so `project.remove_conversion` leaves those in place: archive one you no
  longer need with `project.remove_reference`.

### What's new

- **Admin statements for the ALTERs that had none**, each for your own Saved tables, the
  ones whose Table reference has `location=`: `admin.change_column(t, "old", name="new",
  type="bigint")` renames a column or changes its type, writing its line in the Table
  reference again and naming each notebook whose logic names the old column, a type Hive 3
  refuses refused; `admin.set_location(t)` points a table with no Partitions at the folder its
  Table reference names, moving no file; and `admin.add_partitions(t, where=...)` lists
  Partitions, each at its own folder unless `location=` gives another.
- **`project.rename_table("mart.a", "mart.b")`** renames a table's Table folder, Table
  reference, Database module and each notebook that imports it, keeping the old files in
  `admin/removed/`, and gives back the `ALTER TABLE ... RENAME TO` to send.
- **`unchecked_hive` where no admin function does the job.** Merging a Partition's files,
  making a view, or a table that isn't yours: Hive you write yourself, sent as written. Every
  admin function's refusal of a table that isn't yours names it, and an Unchecked statement
  that alters a table warns you as you build it, naming the admin function that does that
  job, where one does.
- **The change_a_saved_table Workflow takes any change**: an Admin statement, an Unchecked
  statement, or a list of them, each sent in turn; moving a table to its own folder is two rounds of its steps.
- **A fresh start.** `project.remove_table` takes the table's Table reference with it, and
  `project.remove_conversion` every Table folder and Table reference its batch made, and those
  convert added for it, each kept and named while something outside reads it. Every remover
  takes the name out of each Workflow notebook's names and decisions cells, so
  `project.check()` names nothing removed, and prints the `admin.drop_table` Hive of each
  table created in your Dev Database, for you to send: removing sends nothing. Nothing is
  deleted: `admin/removed/` keeps each file, for you to empty.
- **Nothing left behind.** A Project action that refuses partway, such as `project.convert`,
  `project.write_decisions`, `project.new_table` or `project.new_run_value`, puts back each
  file it wrote. `project.check()` names each file no registry row lists, with the call that
  registers it and the one that removes it, each Conversion folder no batch lists, and each
  fresh copy a convert run left; convert moves a batch's old `fresh/` copy to `admin/removed/`
  before it writes a new one.
- **A Self-read is never a loop.** A table's write that reads its own rows reads the rows the
  table held before that write, so the table waits on no write of itself, in `run_tables`, a
  Scheduled run's build, `project.check()` and the Project lineage.
- **A table written, read, then written again** keeps as its logic the write its readers saw;
  each write after it, such as a staging table filled again for the next run, is noted in
  `batch.md` and the table's checklist as the state the next run reads.
- **The Newest-version write.** A History table's fourth way to write,
  `{"write": "newest_version", "version": "version_n"}`, keeps for each Key the row with the
  highest Version column, of its new rows and the rows held in the Partitions they land in,
  a tie going to the new row; `INSERT_OVERWRITE(t, partition=..., newest_version=t.version_n)`
  in a logic cell. convert proposes it where a script keeps one row per Key by the highest of
  a column, and folds the staging table and the view the script kept that state in. A view
  is now a Staging table, proposed folded.
- **Copilot file 25**, changing and cleaning up a Saved table, takes the upkeep that file 10
  held, with every admin function, `project.rename_table`, `unchecked_hive` where none does
  the job, and the removers; file 13 gives the Newest-version write. The how-to "Change and
  clean up a Saved table" shows each change, and "Convert someone else's Hive" a state-based
  script and giving up a batch.
- **Copilot says when it leaves a Workflow.** Before a step its file doesn't have, Copilot
  writes "Off the Workflow: ..." with the reason and the supported way, if there is one, and
  asks before giving the code. It still proposes a step of its own where one is needed, and
  lists every step in order, each marked [Toolbox], [by hand] or [Copilot's own, off the
  Workflow]; it ends "Shall I write it?". File 00 explains the marks in its Terms and step 4,
  and sends a few more requests to the right file. Files 00 to 17 are reworded shorter to
  make room.

## 8.10

8.10 asks of each table whether it is a Rebuilt table or a History table, and loads a History
table's past days once, before its first write, so a new copy of it is usable from its first
day. A script's last query becomes a Saved table of its own, and a History table's write may
add only the rows it doesn't hold yet. Workflows add a Table reference you lack for you, a
compare never stops you, and the Toolbox works on sqlglot 30.24.0 and later.

### To update from 8.9

- **Copy in 8.10's `sqlglot_composer` folder**, as the README's Update says, **restart your
  notebook's kernel**, so Python reads the new folder, then **run `project.upgrade()`**, step
  1's cell of `admin/workflows/upgrade/upgrade.ipynb`, and read `admin/upgrade_8.10.md`. A
  Project any older version last wrote, from 7.1 on, upgrades straight to 8.10 the same way,
  each step in turn, as how-to "Upgrade your Project to a new Toolbox version" shows from 7.2.
- **Each table gets its kind.** Each Table reference of a Saved table gains a `KIND` line,
  its kind proposed from what its `write()` does to the rows already there and written in as
  answered, since the table is written already: `"rebuilt"` where each write replaces the
  whole table, `"history"` where it replaces one Partition or adds rows. Where nothing is
  proposed, as for a write that fills `dt` from its rows' own values, `PARTITION (dt)`, the
  kind is left open, `KIND = None`, and `admin/upgrade_8.10.md` and `project.check()` name
  the table. Before you promote it, answer `"kind"` for it, `"rebuilt"` or `"history"`, by
  the dev table's name: in `admin/check_project.ipynb`, with
  `project.write_decisions({"mart.x": {"kind": "history"}})`, or in the decisions cell of the
  next Workflow notebook you run on the table, as promote refuses a table whose kind is open.
  promote's own decisions cell names prod copies, so it is no place for it.
- **Each History table gets its write.** Each History table's Table reference gains a
  `WRITE` line after its `KIND`, how each write adds its rows, proposed from its `write()` and
  written in as answered, since `write()` does it already: `"append"` for an `INSERT INTO`,
  `"replace_partition"` for a Partition overwrite. Where nothing is proposed, as for a logic
  that raises an error when it's built, or a `write()` that replaces the whole table though
  its kind says History, it is left open, `WRITE = None`, and `admin/upgrade_8.10.md` and
  `project.check()` name the table: answer `"write"` for it the same way as `"kind"`. A
  Rebuilt table, or one whose kind is left open, gets none.
- **No Seed runs, and every `seed()` and `SEED` is kept.** Your tables hold their Partitions
  already, so the Upgrade loads nothing, and sends nothing. A History table whose Table
  reference has no `SEED`, as one written before 8.10, converted or made with new_table,
  whose write doesn't read itself, is
  asked for one: its `SEED` is an open Decision, `SEED = {}  # TODO: nothing proposed`, since
  the months form needs a partition column whose every value is a date and the Upgrade reads
  no Partitions to find one. `admin/upgrade_8.10.md` and `project.check()` name the table.
  Answer `"seed"` for it the same way, before you promote it, as promote waits on it:
  `{"months": 1}` where a partition column holds dates, or `{}` for every Partition, which
  you may also answer by keeping the `{}` and deleting its TODO, as the line says.
- **A single seed limit that isn't a date is that value alone.** Before 8.10, `{"region":
  "US"}` or `{"batch_no": 400}` loaded that value or later, as text or numbers sort; now it
  loads that value alone, as a list of one does, and only a date, `{"dt": "2026-09-01"}`,
  loads that day or later. A `SEED` you answered is kept as it is: to load a number or later,
  write `{"batch_no": {"from": 400}}`. It matters only to a History table not seeded yet.
- **Every Workflow notebook is written again**, each name you gave, each step cell you wrote
  in and your answered decisions cell kept, the notebook as it was kept in `admin/removed/`:
  their write steps run the Seed, new_table's first step and convert's decisions step add a
  Table reference a table reads that you lack, and their text says no compare stops you.
  Each converted table's `checklist.md` is written again, its kind among its Decisions.
- **`admin/check_project.ipynb` connects**, with the connection your Workflow notebooks give,
  and runs `project.check(query=query)`, which warns of each History table short of the days
  its Seed loads. A Warning stops nothing.
- **Each setup cell ends in an empty line, and the lines its comment offers run once you
  delete their `#`.** A notebook's setup cell is its first
  code cell, the one with `from warehouse import ...` and the line `connect(...)` you fill
  in. Your `connect(...)` line, and each other line of yours in the cell, is kept as it is.
  Two things change. The cell ends in an empty line, so a line you add at its end starts a
  line of its own: one added at the end of a line starting with `#` would be part of that
  comment, and never run. And the comment's lines for a connection kept in a file, such as
  `#from team_connection import conn`, start right after their `#`, so deleting the `#`
  leaves a line Python runs, with no space before it. The same comment in each Template in
  `admin/templates/` changes the same way. As with each file the Upgrade changes, a copy of
  the notebook as it was is kept in `admin/removed/`, for you to compare; nothing reads it.
- **Your Scheduled runs keep their paths.** The Upgrade moves, renames, deletes and rewrites
  nothing under `scheduled_runs/`, so a Scheduled run's setup cell stays as it was.
- **The Upgrade records the Lineage state**, as `project.upgrade()`, each change it finds
  marked `toolbox`. It needs no `connect(...)` and sends nothing.

### What's new

- **Rebuilt and History tables.** Each table convert and new_table write has a kind, a
  Decision proposed from its write: a Rebuilt table, which each write replaces whole, such as
  a DROP and CREATE or an `INSERT OVERWRITE` with no `PARTITION`, or a History table, which
  each write keeps, such as an `INSERT OVERWRITE ... PARTITION (dt = ...)` or an `INSERT
  INTO`. Accept it with `"kind": "proposed"` in the decisions cell, or answer `"rebuilt"` or
  `"history"`; a dynamic `PARTITION (dt)` gets no proposal.
- **The Seed, widened.** Every History table loads its past rows once, before its first
  write, in the step that writes it: copied from its original, or, for a table with none, by
  running its own write as of each past day, oldest first, so each day writes the Partition
  folder a scheduled write writes. `"seed": {"months": N}` limits it to N calendar months
  back from the newest Partition, both ends included, proposed as 1; the value, range and list forms stay. Its report
  lists the days loaded, each run of days in a row as one range, each day not loaded, with
  the warehouse's error, and each with no rows, and a rerun
  loads nothing twice. A Seed run as of each past day never runs as of today: that run is the
  table's first write, which follows it, so no day is written twice. A write that reads no
  today, such as one reading a day typed in, has no Seed of that kind. In prod, a table with
  no original copies the days you checked in dev. `project.check(query=query)` warns while a
  History table with a Seed lacks days its Seed loads, and `project.check()` names each kind
  and Seed left open, which promote waits on. The how-to "Load a History table's past days"
  shows it.
- **A script's Final query is a Saved table.** A long script that ends in a SELECT, with
  only DROPs and SET lines after it, as one whose rows the system that runs it stores
  elsewhere, makes that query, its Final query, a Saved table, named for the batch, or for its
  file in a batch of several; a Staging table it reads is folded into it. In 8.9 it was listed
  as Hive. `{"keep": False}` in the convert notebook's decisions cell leaves it out, and
  `{"original": "ops.job_history"}` names the table its rows are stored in, its Original,
  checked by its DESCRIBE, which its Seed copies and the compare step compares it with.
  `{"partition": "dt"}`, or a list of columns in order, partitions its table on any column the
  query gives, before it is created in dev: dt moves last in its columns, its `write()` fills
  each Partition from its rows, and its SEED is proposed again from it, `{"months": 1}` for a
  column of dates. An Original partitioned by columns the query gives proposes them, marked
  `# proposed`, which `"partition": "proposed"` accepts, in the same cell as `"original"` or
  after it, so the dev table's columns come in the Original's order. A day typed into the
  script stays as typed, each write reading it again: how-to "Convert someone else's Hive"
  shows how to make it move each run.
- **How a History table's write adds its rows.** Each History table has a `"write"`
  Decision, proposed from its write: `"append"` adds every row, `"replace_partition"`
  replaces each Partition its rows land in, and `"new_rows"`, the New-rows write, adds only
  the rows the table doesn't hold yet, a row identical to one it holds left out, NULLs
  matching NULLs. A Final query's table is proposed `"new_rows"`, with every column its Key.
  `"append"` and `"replace_partition"` save every row a write gives, so they are refused where
  the Toolbox can't see that no row comes twice, saying to answer `"new_rows"`; a
  `"replace_partition"` answered with the `"partition"` or `"original"` that gives the table
  its Partition, in the same cell, is accepted. An answer is written into the
  Table notebook's `write()`, as
  `INSERT_INTO(..., only_new_rows=True)` for a New-rows write. Its Hive matches a partition
  column with one plain `=`, and each other column with two, `(a IS NULL) = (b IS NULL)` and
  `COALESCE(a, v) = COALESCE(b, v)`, `v` a value of the column's type, so a NULL matches a
  NULL, as Hive 3.1 skips no Partition for a join with `<=>`; a column with no type, or an
  array, a map or a struct, is refused. On a table with no Partition, as a Final query's, a
  New-rows write reads the whole table each time, and a Warning says so: partition the
  table by a column its rows give, such as dt, which ends the Warning, as a Final query's
  `"partition"` answer does and how-to "Convert someone else's Hive" shows. Hive can then
  read only the Partitions the rows land in, by its dynamic partition pruning, unless it
  makes the join a map join, which it does when the rows held are few enough to keep in
  memory: those few are then read whole. `explain` shows the pruning as a Dynamic
  Partitioning Event Operator on the partition column; a row whose partition column is NULL
  is added again by each write. Or write
  `INSERT_INTO(..., only_new_rows=True, reads_whole_table=True)` to say you mean it, which
  silences the Warning.
- **Table references added for you.** new_table with `QUERIES`, `project.new_run_value(...)`
  and the `"sources"` Decision add the Table reference of a table they read that has none,
  from its DESCRIBE through your query, as convert does, saying what they added, where 8.9
  sent you to the references Workflow first. Each has its Key proposed, to accept, convert's
  too; a dry run of `project.run_workflow` says the DESCRIBE it would send, and writes
  nothing.
- **Compares that never stop you.** A query alone with Script tags, Hivevars or Run values is
  compared once each is filled with the value its dev table was written with; one whose value
  only your program knows is listed as not compared, and why. No compare result stops the
  batch, or promote: `compare.md` says each failed or skipped table first, in plain words, and
  promote names each table it promotes that didn't pass, as promoting is your call.

### Fixed

- **A notebook that hasn't connected yet is told so at once.** Five Project actions send a
  table's DESCRIBE to add a Table reference you lack: `project.convert(...)`,
  `project.add_references(...)`, `project.new_run_value(...)`, `project.new_table(...)` given
  its `queries=`, and `project.write_decisions(...)` given a `"sources"` answer, the Decision
  that names the warehouse table a workbook's Table read its rows from (how-to "Convert an
  Excel workbook" shows it). Run in a notebook whose setup cell hasn't connected yet, each
  now stops before it writes any file, with one message that starts "... wrote nothing: this
  notebook hasn't connected to the warehouse yet" and says how to fill in `connect(...)`.
  Before, convert went on, skipping each table its scripts read as "DESCRIBE failed".
- **A batch that wrote none of its tables converts again.** When convert writes none of a
  batch's tables, as when the DESCRIBE of a table its scripts read fails, the batch isn't
  converted yet: mend what its report's Skipped line says, then run the convert notebook's
  "Run up to your Decisions" again, which converts the batch again. Before, the notebook went
  on to step 2, with no table to answer.
- **A line you write at a setup cell's end is a line of its own.** Each setup cell the
  Toolbox writes ends in an empty line, so a line you add at its end starts a line of its own.
  Before, one pasted at the end of its last line, `# connect(your_connection)`, was part of
  that comment, and never ran. And the comment's lines of code for a connection kept in a
  file, such as `#from team_connection import conn`, start right after their `#`, so deleting
  the `#` leaves a line Python runs. Before, spaces were left before it, which Python refused.
- **SORT_ARRAY on sqlglot 30.24.0 and later.** sqlglot 30.24.0 merged its `SortArray` into
  `ArraySort`, so every Conversion stopped with an error there. 8.10 reads both: `SORT_ARRAY(x,
  TRUE)` loses its `TRUE`, `SORT_ARRAY(x, FALSE)` is kept as written with its finding, and
  Spark's `ARRAY_SORT(x)` becomes `SORT_ARRAY(x)`, on 30.23.0 and on 30.34.0 alike, which CI
  now tests too.
- **A number and a string compared as Hive 3 compares them.** Hive 3 reads text beside a
  number as a number, so `job_id = '3'` matches job 3, and `status = 1` the rows whose text
  reads as the number 1. 8.9 refused both, in `equals(job_runs.job_id, "3")` and in a
  Conversion of Hive you already run, which stopped the convert Workflow. 8.10 takes them, and
  writes the value as you gave it. Text that reads as no number, such as `"one"` beside a
  number column, is still refused, as Hive 3 reads it as NULL, which matches no row. So is
  text with spaces around a number, such as `" 3"`, beside a whole-number column in
  `equals`: Hive 3 makes that = false.
- **Hive 3's other conversions, as Hive 3 makes them.** The Toolbox writes Hive for Hive 3,
  and now runs what Hive 3 runs, types a result as Hive 3 types it, and refuses only what
  Hive 3 refuses at the warehouse's default settings, as read from Hive 3.1.3's own code. An
  older Hive may differ. The bullets below say what changed.
- **A CASE of a number and text is a string column.** In `first_match`, in `mapped` and in a
  Conversion, Hive 3 turns the number into text, so the column is text from then on, and
  sorts as text. `CASE job_id WHEN '3' ... WHEN 4` converts too. 8.9 refused both.
- **`fill_null`, COALESCE and NVL get Hive 3's type.** `COALESCE(job_id, 'x')` is a string,
  and `NVL(job_id, 2.5)` a double. 8.9 typed both bigint, so the table a Conversion made in
  your Dev Database turned `'x'` into NULL, and 2.5 into 2.
- **Stacked columns get Hive 3's type.** With `UNION_ALL`, an int stacked on a bigint is a
  bigint, and a date stacked on a timestamp a timestamp, which 8.9 refused.
- **Text in arithmetic is a double.** `job_runs.job_id + "1"` builds, and so does a
  Conversion of `job_id + '1'`; SUM and AVG of a string column are doubles too. A Conversion
  of `'3' + 1` no longer stops with a Python error, and `job_id = '1' + '2'` compares with
  3.0, as Hive 3 adds them, never with `'12'`.
- **A number names a Partition of a string partition column.** A Conversion of
  `INSERT ... PARTITION (dt=20260924)`, with `dt` a string, now writes the table, as Hive 3
  does, where 8.9 refused it.
- **The compares Hive 3 refuses as unsafe are refused.** Hive 3 compares a bigint and text it
  can't turn into a whole number as doubles, which can change a bigint's last digits, so it
  refuses them. The Toolbox now does too, with Hive 3's own words, "Unsafe compares between
  different types are disabled": a bigint column beside text such as `"2.5"` or `"3.0"`, a
  bigint column beside a string column, and a string column beside a whole number bigger than
  an int holds, such as 10000000000. Each refusal says the fix. The refusal of `"2.5"` is for
  a bigint column only: beside an int column, a double holds every value exactly, so Hive 3
  runs the compare, and so does the Toolbox.

## 8.9

8.9 converts an Excel workbook full of formulas, Power Query and PivotTables into Saved tables,
either in code, by naming the workbook to the convert Workflow, or through Copilot, with its
Excel files. Before you send anything, the Workbook check runs the new Hive on this computer
over the workbook's own tables and compares it with what Excel shows.

### To update from 8.8

- **Copy in 8.9's `sqlglot_composer` folder**, as the README's Update says, **restart your
  notebook's kernel**, so Python reads the new folder, then **run `project.upgrade()`**, step
  1's cell of `admin/workflows/upgrade/upgrade.ipynb`, and read `admin/upgrade_8.9.md`. A
  Project last written at 8.3 to 8.7 upgrades straight to 8.9 the same way, each step in turn.
- **Nothing for you to change by hand.** The convert Workflow's notebook,
  `admin/workflows/convert/convert.ipynb`, is written again, saying its `FILES` may name a
  workbook; each name you gave it, each step cell you wrote in and your answered decisions
  cell are kept, and the notebook as it was is kept in `admin/removed/`. No Template and no
  other notebook changes.
- **Your Scheduled runs keep their paths.** The Upgrade moves, renames, deletes and rewrites
  nothing under `scheduled_runs/`.
- **Check each variance column: its numbers may change.** 8.9 writes the variance functions
  under Hive's own names (see What's new). Search your Project's `tables/` and
  `building_blocks/` for `var_samp`, `var_pop` and `variance`, such as
  `hive_function("var_samp", ...)`:
  - `var_samp`: 8.8 wrote it as Hive's `VARIANCE`, the population variance. 8.9 writes
    `VAR_SAMP`, the sample variance, so the column's values change, to the right ones, the
    next time its table is written. Check the new values, and tell whoever reads the table.
  - `var_pop`: 8.8 wrote it as `VARIANCE_POP`, which Hive hasn't got, so the write failed.
    8.9 writes `VAR_POP`, and the write works.
  - `variance`: written as before, Hive's population variance. If you meant a sample
    variance, write `var_samp` in its place.
- **The Upgrade records the Lineage state**, as `project.upgrade()`. A column whose Hive 8.9
  writes differently, such as one using `var_samp`, gets a row marked `toolbox` in the
  `change` column of `admin/lineage/lineage_state.csv`, and the Lineage difference, written
  from `admin/lineage.ipynb`, shows it apart from your own changes: your logic didn't change,
  though the values above may. The recording needs no `connect(...)` and sends nothing.

### What's new

- **Convert an Excel workbook.** In the convert Workflow, name the workbook in `FILES`, such
  as `["runs.xlsx"]`, beside your `.hql` scripts or alone. Each calculation of the workbook
  that nothing else in it reads becomes a Saved table: a Table's formulas, Power Query's steps,
  a Total Row, and each PivotTable, as one table at its finest grain, its Row and Column fields
  the `GROUP BY`. A pivot's grand totals and subtotals are left out of its table, and its
  checklist names each one. Each table's checklist says how each part was read and which
  Copilot file explains it. A PivotTable still called PivotTable1, and a calculation named as
  a table it reads, get a proposed name for you to accept or change, its `"name"` Decision.
- **Each source a workbook's table reads is a Decision, proposed from its name**, so a Table
  needn't be renamed: `Table1` is proposed as `ops.table1`, and you answer `"sources"` with the
  warehouse table its rows came from, such as `{"ops.table1": "ops.job_runs"}`, in any database.
- **Or through Copilot.** Copilot files 15, 11, 12, 20, 23 and 24 turn a workbook into Hive,
  step by step: 15 the steps, 11 its formulas, 12 its Power Query, 20 its PivotTables, 23 its
  whole-column totals and Total Rows, and 24 a PivotTable's Pivot filters. File 21 grows a
  table converted from a pivot (Show Values As, a Calculated Field, a grouping, a Column field
  written wide), and file 22 answers Pivot filters at scale. Hive Copilot writes is converted the same way.
- **The Pivot filter Decision.** Each Report filter, slicer or timeline on a PivotTable is a
  Decision in the convert notebook's `PIVOT_FILTERS`: `"keep"` the filter as it was saved
  (proposed), `"fold"` it into the rows, like dragging the field from Filters to Rows,
  `"batch"` it, one Partition per value, or write `"tables"`, one table per value, like Show
  Report Filter Pages. Each answer says how many rows or tables it makes, and which to pick.
- **The Workbook check.** A workbook's convert ends by running each table's Hive on this
  computer, over the workbook's own tables, and comparing its rows with the values Excel last
  saved. Each difference is one line in convert's report and in `batch.md`, an Excel error
  such as `#N/A` listed apart. It never reads the warehouse.
- **Hive that stays small.** The how-tos and Copilot files now say what a CTE costs in Hive,
  which works one out again each time it is read: read each step once, keep only the columns
  read after it, and filter before you join. The how-to "Keep reads and joins fast" shows how,
  and every piece of SQL in the docs follows it.
- **`VAR_SAMP` and `VAR_POP` written right.** Hive's `VARIANCE` is the population variance,
  so a sample variance written as `VARIANCE` silently gave the population one. 8.9 writes
  `VAR_SAMP` and `VAR_POP` under Hive's own names, and reads someone else's `VARIANCE` as the
  population variance it is.

## 8.8

8.8 finds what changed a column when its own Statement didn't: a filter, a calculation or a
Building block changed in a table it reads, a table or two up. The Project keeps a Lineage
state, a CSV recorded each time a table or Table reference changes, and the Lineage difference
draws what changed between two points of it, each change traced to where it began and to when
it reached your tables.

### To update from 8.7

- **Copy in 8.8's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`**, step 1's cell of `admin/workflows/upgrade/upgrade.ipynb`, and work
  through `admin/upgrade_8.8.md`. A Project 8.3 to 8.6 last wrote upgrades straight to 8.8 the
  same way, each step in turn.
- **Your Scheduled runs keep their paths.** The Upgrade moves, renames, deletes and rewrites
  nothing under `scheduled_runs/`.
- **The Upgrade makes the Project's first Lineage state**, `admin/lineage/lineage_state.csv`,
  every column marked `first`, recorded by `project.upgrade() to 8.8`. It works out each
  table's logic from your files alone: it needs no `connect(...)`, sends nothing and calls no
  Run value's function. A table whose logic doesn't build yet, such as one with a `<...>` left,
  isn't recorded: the next recording adds it.
- **Cell 5 of each Table notebook**, `export_hive()`, now records the Lineage state too. Its
  comment is written again where it is as 8.7 wrote it, and so is each Template still as 8.7
  wrote it; a Template you changed is marked, and a comment you changed is left, as the cell
  records all the same. A Table notebook with no `export_hive()` cell is marked: add one, or it
  records nothing when its logic changes.
- **`admin/check_references.ipynb`'s text** says its refresh records the Lineage state, and the
  `change_a_saved_table` Workflow's notebook is written again, each name and step cell of yours
  kept, its last step recording after the change is sent.

### What's new

- **The Lineage state, `admin/lineage/lineage_state.csv`.** A row for each column whose logic,
  or Effective logic, changed since the last recording: each Saved table's write(), each
  Scheduled run's Statements and each Table reference's columns for the tables your Project
  doesn't write. Effective logic is a column's own logic and the rows that count for it,
  followed through every Saved table it reads. A row says when, at which commit, from which
  call, and what changed: `own`, `inherited` (only something up its chain changed, named in
  its `because` column), `retyped`, `added`, `removed` or `opaque` (an Unchecked statement or
  Python step that writes it). A Run value counts as its function and what it was given, never
  its value, so a daily build is no change. Open it in Excel, or read it with
  `pandas.read_csv`.
- **Recorded as you work.** Each Project action that changes a table or Table reference
  records it at its end: `new_table`, `remove_table`, `new_scheduled_run`,
  `remove_scheduled_run`, `add_references`, `register`, `convert`, `promote` and
  `refresh_reference_sheet`, and each Table notebook's cell 5, `export_hive()`, which prints
  what changed. `project.record_lineage_state()` records by hand. A Scheduled run never
  records. A recording that fails never fails the action it ends.
- **The Lineage difference.** `project.export_lineage_difference(since=None, tables=None)`
  writes `admin/lineage/<time>-difference.html` and its Markdown twin: each table with an own
  change, before and after, and each with only an inherited change, with its chain down to
  the change it comes from, such as `mart.team_days.runs` ← `mart.job_day_facts.runs`, and
  when `admin/sent.csv` shows it was next written. The page draws your tables, an own change in
  orange, an inherited one in sky blue; click one for its columns in the side panel.
  `since=` takes a time or a commit; `tables=` one table or a list, and their chains.
- **`project.check()` says when the Lineage state is behind**: a logic cell edited and written,
  but not exported with cell 5, names its tables and the cell that records them.
- **`admin/lineage.ipynb`**, a new admin notebook beside `check_project.ipynb`: a cell that
  records the Lineage state, and one that writes the Lineage difference, its `SINCE` and
  `TABLES` to fill in. It needs no connection. The Upgrade adds it.

## 8.7

8.7 takes the Example database out of the Toolbox, so the folder holds nothing but what your
Projects run, and moves the pages you read into the download's `docs` folder: the how-tos, the
Example gallery, a new Workflows overview and a new Example projects page. The lineage pages
gain bold colours and a side panel, a new schedule Workflow makes a Scheduled run, a Script
tag can be answered with a Hivevar, and Copilot file 19 turns a vague metric into a Metric
request.

### To update from 8.6

- **Copy in 8.7's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`**, step 1's cell of `admin/workflows/upgrade/upgrade.ipynb`, and work
  through `admin/upgrade_8.7.md`. A Project 8.3, 8.4 or 8.5 last wrote upgrades straight to
  8.7 the same way, each step in turn.
- **Your Scheduled runs keep their paths.** The Upgrade moves, renames and deletes nothing under
  `scheduled_runs/`, so a scheduler that runs each one by its path needs no change. It changes a
  line inside one only to rewrite an import of the Example database, marked `# UPGRADE 8.7:`; a
  Scheduled run connected to your own warehouse comes through as it was.
- **The pages are in the download's `docs` folder now**, not in `sqlglot_composer`:
  `docs/how_to.html`, `docs/examples.html`, `docs/workflows.html` and
  `docs/example_projects.html`. Nothing in your Project changes; open them from there.
- **If you kept a copy of an Example project**, or pasted a how-to's notebook into a Project,
  it can't run on 8.7: your download has no Example database. Read the Example projects on
  `docs/example_projects.html` instead, or delete the copy. A Project of your own that never
  used the Example database has nothing to do for the next two bullets.
- **The Example database has left the Toolbox**, so `from sqlglot_composer import
  example_database` no longer imports, and `from sqlglot_composer import *` no longer brings
  `example_database`. The Upgrade rewrites each line of yours that imported it, in a notebook
  or a `.py` file, as `import example_database`, which only the Toolbox's development copy
  has, so in your download the line fails until you take it out:
  - `from sqlglot_composer import example_database` becomes `import example_database`, and
    one naming it among other names keeps the others on their own line;
  - `from sqlglot_composer.example_database import jobs` becomes `from example_database import
    jobs`;
  - a use through the package, `sqlglot_composer.example_database.query`, becomes
    `example_database.query`, and a file using the name the star import brought gains
    `import example_database`.

  Each line it rewrote is marked `# UPGRADE 8.7:`, and a line in code Python can't read is
  marked, not rewritten.
- **What you do by hand, for each `# UPGRADE 8.7:` mark on an import of the Example
  database:** delete the import, and in the `connect(...)` line under it write your team's
  connection, such as `connect(conn)`, with `conn` imported as the comment above that line
  shows; read its tables through your own Table references.
- **warehouse.py's words are 8.7's**: its docstring and its two refusals no longer name the
  Example database, but say `connect(conn)`, where conn is your team's connection. They are
  rewritten even in a warehouse.py you changed; a line of yours still naming
  `connect(example_database)` is marked.
- **8.6's marks that offered the Example database now offer your own connection.** Where 8.6
  found `conn` was the Example database, its marks said to import it, or to connect to it;
  each such mark still in your files, and its line in `admin/upgrade_8.6.md`, now says to use
  your team's connection, or warehouse's `query` and `execute`.
- **The schedule Workflow's notebook is made**, `admin/workflows/schedule/schedule.ipynb`,
  its `connect(...)` line filled in as your other Workflow notebooks' are.
  `admin/scheduled_runs.ipynb` loses its `NEW_RUNS` cell, every other cell of yours kept, and
  its text is 8.7's. If `NEW_RUNS` named a run whose notebook isn't made, the schedule
  notebook's `NAME` line is marked with its name; a cell of yours that uses `NEW_RUNS` is
  marked to move it there.
- **A Copilot file may be 9,000 characters now**, not 8,000. If you keep an edited copy of
  one, `copilot/count_characters.py` counts it against 9,000.
- **A table converted before 8.7 keeps any `SORT_ARRAY(..., TRUE)`** it was written with:
  only a Conversion run from now on leaves the TRUE out.

### What's new

- **The Example database is the Toolbox's makers' alone.** The Toolbox no longer holds
  `example_database`, the made-up tables the how-tos and examples run on, and no public name
  is it. Each docstring's example uses the tables by name, such as `job_runs`, and `query` and
  `execute` alone, as a Project's notebook does; `help(sqlglot_composer)` says once that these
  are made-up tables, standing in for yours. warehouse.py's refusals, such as "No connection:
  call connect(...) first", say `connect(conn)`, where conn is your team's connection.
- **The pages, in the download's `docs` folder.** The download holds `docs/` beside
  `sqlglot_composer/`, with the how-tos, the Example gallery, the Workflows overview and the
  Example projects page, and each Example project's lineage pages. It holds no
  `example_projects/` folder: the Example projects page shows each one, its files, its
  notebooks' cells and what each printed when run, with a link to each table's lineage page.
  Each how-to shows, under its title, the tables it reads: their columns and types, and their
  first five rows. A how-to's step that needs a connection writes `connect(conn)`, and one
  that needs an Example project copies it with `example_project("intermediate")`, a line
  shown on the page only: the download has no such function. The README's tutorial is read, not run: each step shows its code and what it
  gave.
- **The Workflows overview, `docs/workflows.html`.** One drawing of every Workflow and the
  Excel path, with an arrow for each hand-off, such as a converted table going on to promote.
  Click a box, or Tab to it and press Enter, to see what it does, its notebook and names cell,
  its steps by name, its common tripping points, its hand-offs and the how-to that walks
  through it. `workflows.html#convert` opens on convert's part.
- **The schedule Workflow.** `admin/workflows/schedule/schedule.ipynb` makes a Scheduled run:
  type its name in `NAME`, one or a list, then run the notebook, whose one step is
  `project.new_scheduled_run(NAME)`. `project.start()` writes it with the other Workflow
  notebooks. `admin/scheduled_runs.ipynb` keeps its lineage, Hive and `describe_logic` cells,
  and `project.new_scheduled_run` stays, for code.
- **Hivevars.** A Script tag's Decision takes one more kind of answer,
  `hivevar("PERIOD_END", default="'2026-10-31'")`, after `from sqlglot_composer import
  hivevar`; `default=` takes text or a Run value's function, the text written as the Hive
  reads it, quotes and all. The Hive holds `'${hivevar:PERIOD_END}'` where the tag stood, the
  quotes kept there, so the value sent goes without them. `run_execute`, `run_tables` and a Scheduled
  run send `SET hivevar:PERIOD_END=2026-10-31` first; `run_query` writes the value in its
  place; `show_hive` prints the SET lines above the Statement. A Scheduled run's Build cell
  gives a run's own value with `hivevars={"PERIOD_END": ...}`. `export_hive` and
  `export_run_hive` write no SET line into the `.hql`, since a script's own SET beats one
  given on the command line, but a `<name>.hivevars` file beside it, each default as
  `--hivevar PERIOD_END=2026-10-31`, for your scheduler to pass or change. Script tags are
  otherwise read as before.
- **The lineage pages' look.** All three exports, `export_lineage`, `export_run_lineage` and
  `export_project_lineage`, draw in bold colours, chosen to stay apart for colour-blind
  readers, each box's text dark on every fill; red is the loops' alone, and a lit path is
  black.
- **The side panel.** Clicking a box, or Tab then Enter, lights up its path and opens a panel
  on the right: the Statement's Hive, whole, its long lines wrapped, with a Copy button; what
  it reads and writes; its Run values and Hivevars; the Session settings sent before it; and,
  on the Project's page, the Scheduled runs that write the table. Escape, the Close button or
  a click on empty space closes it. The report below the drawing is gone. The Project's page
  now lights paths, zooms and pans as the others do. The Markdown twin is each section as
  text, the Hive included, with no chart: everything it says is on the HTML page too.
- **SORT_ARRAY's TRUE.** A Conversion reading `SORT_ARRAY(x, TRUE)` writes `SORT_ARRAY(x)`,
  since ascending is Hive's own order, with a `changed` finding. Any other second argument,
  such as `FALSE`, is kept, with a finding of a new kind, `kept`: your Hive may refuse it, so
  if it does and ascending will do, take the second argument out.
- **Copilot file 19, `copilot/19_metric_request.txt`,** takes a vague ask for a metric to a
  Metric request: text for your chatbot that knows your databases, not SQL and no sums. Paste
  your column definitions with the ask. It asks one question at a time, each with a
  recommended answer, asks "one column or two?" of a column that could be two numbers, pushes
  back once and lets your answer stand. The request names each quantity by its table and
  column, the rows, the days counted, what is left out, the edge cases, how to check it and the
  questions still open. Where your tables can't give the metric, or a column's definition is
  too vague, it says what data is missing and what to ask or add, and invents nothing. The file
  is written to be looked up: numbered rules with short ids, a "when you say this, it does
  that" list, patterns to copy and a Self-check. `00_start_here.txt` names it.
- **Copilot files keep to 9,000 characters**, one message to Copilot, not 8,000, and each uses
  the room for what Copilot got wrong or the files left out. File 07 names `hivevar`, and
  `count_distinct` and `fill_null` again; file 18 lists the schedule Workflow's step. File 06
  teaches `write_days(first_day, last_day)`, and file 18 writes a Scheduled run's period with
  it and passes `hivevars=`. A Script tag is answered with your value, and a Hivevar only when
  you ask (files 07, 13 and 17); file 17 drops the advice for seeds before 8.4. File 00 says
  where to take your chatbot's Hive, and files 04, 05 and 16 each gain an example. File 17
  gives convert's other cells, through the compare, when you ask for them, and file 19's
  request says which rows appear, such as only the jobs with a finished run.
- **Copilot files 00 to 18 are written to be looked up.** Each opens on a Patterns table,
  "when the user says X, do Y", its rules numbered with short ids (A1 to A10 for the rules
  every code file holds, R1 and on for its own), worked patterns W1 and on to copy, and a
  Self-check, C1 and on, to tick, under the same headings in every file. File 00 opens on an
  Index of the words you'd type and the file each sends you to, with rules for when two lines
  fit. Files 11 and 12 give each mark its name, such as "text date" or "pivot", and file 17
  keeps `RENAME = {}` when you say the name convert gives.

## 8.6

8.6 has each notebook give warehouse.py its own connection, so each picks the account it runs
as at its top, and adds Scheduled runs: a notebook an outside scheduler runs top to bottom,
writing the tables it needs in order and reading back what it is for, its Hive built in one
cell and sent in the next.

### To update from 8.5

- **Copy in 8.6's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`**, step 1's cell of `admin/workflows/upgrade/upgrade.ipynb`, and work
  through `admin/upgrade_8.6.md`. A Project 8.3 or 8.4 last wrote upgrades straight to 8.6 the
  same way, each step in turn.
- **warehouse.py is written as 8.6 writes it**, with `connect`, and its `query` and `execute`
  passing each Hive string to the connection a notebook gives `connect(...)`; the file as it
  was is kept in `admin/removed/`.
  - If its `conn` was still the Example database, as `project.start()` set it, each notebook
    below is connected to the Example database, `connect(example_database)`, as `conn` was:
    nothing to do by hand. At work, write your connection in each one's `connect(...)` in its
    place.
  - If `conn` is your own, each line of yours, `conn = ...` (in a `try` or an `if` too) and
    what it imports, with your comments beside them, is kept in warehouse.py as you wrote it,
    under a comment, never rewritten, and marked `# UPGRADE 8.6:`; each notebook's line is
    left as `# connect(your_connection)`.
  - If you wrote warehouse.py's `query` or `execute` yourself, the file is kept as it is and
    marked: add a `connect(connection)` that keeps the connection they use, as the
    warehouse.py `project.start()` writes in an empty folder does. A `connect` of your own is
    kept and marked the same way.
- **Each notebook of the Toolbox's that reaches the warehouse gains `connect`** in its
  `from warehouse import` line, and the connect lines under it: each Workflow notebook,
  written again with each name and step cell you gave kept, `admin/check_references.ipynb`
  and each Table notebook, whose text cell's list of its code cells, where it is as the Example
  projects wrote it, now says cell 1 connects. `admin/run_tables.ipynb` gains its cell that connects, under the
  Project's path, and its last cell loses its commented-out import; `admin/remove.ipynb`
  gains `SCHEDULED_RUNS = []`, keeping what you named; each admin notebook's text is 8.6's.
  The `saved_table` and `quality_checks` Templates, if still as 8.5 wrote them, are written
  again with cell 1's `connect(...)`; one you changed is marked.
- **A notebook of your own** that imports from warehouse and doesn't connect is marked at
  that import, as is one of the Toolbox's whose import the Upgrade can't connect, such as one
  inside a `try`. A `.py` file of yours, such as a Run value's function in
  `building_blocks/`, is left: a module runs on the connection of the notebook that imports
  it. But where `conn` was the Example database, the new warehouse.py has no `conn`: each
  line of yours, in a `.py` file or a notebook, that imports `conn` from warehouse, or reads
  `warehouse.conn`, is marked: use `example_database` in its place, or `query` and
  `execute`. A prod copy's
  record in `promoted.json`, and an open batch's `written.json`, follow each file the Upgrade
  changed that was still as promote or convert wrote it, so `project.check()` doesn't report
  it as edited by hand.
- **What you do by hand, if `conn` was your own:** fill in each notebook's `connect(...)`
  line with your connection, such as `connect(my_api.connect())`, or the lines that import a
  connection kept in a file outside the Project, as the comment above that line shows; then
  delete your old lines from warehouse.py. Meanwhile `from warehouse import conn` and
  `connect(conn)` in a notebook connect it as before. Until a notebook connects, its `query`
  and `execute` refuse with "No connection: call connect(...) first".
- **Made for you**: `scheduled_runs/`, the `scheduled_run` Template in `admin/templates/`
  and `admin/scheduled_runs.ipynb`, whose cells you run by hand for your Scheduled runs; its
  `connect(...)` line is filled in as the others are.

### What's new

- **`connect(...)` in warehouse.py.** warehouse.py no longer sets `conn` when it is imported:
  each notebook that reaches the warehouse imports `connect` in its setup cell, near its top,
  and its line `connect(your_connection)` gives warehouse.py the connection that notebook uses, such as
  `connect(example_database)` in the Example projects. Until a notebook connects, `query` and
  `execute` refuse with "No connection: call connect(...) first", so a notebook never runs on
  a connection another notebook set. A Project from before 7.0, with a send.py and no
  warehouse.py, writes one: copy the warehouse.py `project.start()` writes into a new folder,
  move your connection into each notebook's `connect(...)` line, then delete send.py.
- **A `scheduled_runs/` folder.** `project.start()` makes `scheduled_runs/` beside `tables/`,
  and the `scheduled_run` Template in `admin/templates/`; run again in an older Project, it
  adds both.
- **Scheduled runs.** `project.new_scheduled_run("weekly")` makes
  `scheduled_runs/weekly/weekly.ipynb`, a Scheduled run: a notebook an outside scheduler, such
  as papermill, runs top to bottom. You fill in its `<...>` lines: its parameters, its
  `connect(...)` line and, in its `# scheduled` cell, `statements()`, the Statements it runs.
  `project.remove_scheduled_run("weekly")` moves one into `admin/removed/`, deleting nothing,
  and `admin/remove.ipynb` gains `SCHEDULED_RUNS = []` for the names to remove.
- **`register` and `check()` know a Scheduled run.** `project.check()` reports a folder in
  `scheduled_runs/` the registry doesn't list, with `project.register("weekly")`, which adopts
  it, and one the registry lists that isn't there, with `project.remove_scheduled_run(...)`.
  Its all-clear line now reads "Every Table folder, Table reference, Building block and
  Scheduled run is registered, and each one registered is there."
- **The parameters cell.** A Scheduled run's `# parameters` cell, tagged `parameters` so
  papermill puts the values it is given after it, holds each value a run is given, each with
  its type hint, such as `START_FROM: str = ""` and `RUN_DATE: datetime.date | None = None`.
  A scheduler passes text, so each is read by its hint (`datetime.date` from `2026-11-01`,
  `int`, `float`, `bool` from `true` or `false`, `str`, each in `list[...]` or with `| None`)
  before anything is built, and a value that can't be read, a hint outside those or a value
  left empty without `| None` is refused, naming the parameter, its hint and the value. A
  parameter cell of your own beside it is yours: it isn't read.
- **`project.build_run(statements)`** builds a run, in a Scheduled run's notebook: it reads
  the parameters, then calls your `statements()` and adds, before them, the writes of each
  Project table they read, all the way up, in lineage order, each table before the tables
  that read it. `run_values={"period_end": END}` gives a Run value of that function's name
  for this run in place of calling it; `leave_out=["mart.team_days"]` leaves a table out, and
  what only it reads; `START_FROM = "<table>"` passes over each Statement before that table's
  first write, and `START_FROM = "<SELECT's name>"` each before that SELECT. It prints the
  parameters, then each Statement's Hive under a heading such as
  `-- 3 of 7: mart.team_days (read by week_totals)`, and sends nothing. A Run value's function
  that reads the warehouse, such as a table's latest Partition, is called as it builds, so
  its notebook connects first.
- **Guards only warn in a Scheduled run's own cell.** While `project.build_run(statements)`
  calls the run's `statements()`, a Guard tripped by a Statement the run's own notebook composes
  warns, with its what, why, fix and opt-out, and the build lists each one it let through, with
  its line, so a quick Statement needs no opt-out. Those let through are the Guards Hive runs
  past as written: adding up what doesn't add up, a WHERE on a LEFT_JOIN's or a FULL_JOIN's
  table, a write whose Key is unproven, and ORDER_BY in a Derived table. Load limits, the
  other Guards and every other refusal still refuse there, and a Statement from a Table
  notebook's logic, through `project.load`, keeps every Guard.
- **`results = built.run(query, execute)`, a Scheduled run's Run cell**, sends each Statement
  `project.build_run` built, in its order, printing a line as each works, such as
  `2 of 4: mart.team_jobs  worked`: each write, Admin statement and Unchecked statement through
  `run_execute` and your execute, each SELECT through `run_query` and your query, its rows kept
  in `results` by its name, as `results["week_totals"]`; nothing is saved to a file. The
  Session setting "dynamic_partitions" goes once, before the first write that fills
  Partitions from its rows, and a table's `session_settings()` before its first write, as the
  build printed them.
  The first that fails stops the rest and raises its error, so the scheduler sees the notebook
  fail, once it has printed the tables written before it and the line to rerun from it, such
  as `START_FROM = "mart.teams"`, or, for a SELECT that failed, its name, so the rerun sends
  no write before it again. A Python step given `rows=`, the SELECT its function takes,
  as `python_step(add_margin, reads=[...], writes=margins, rows=rows())`, has its table
  written: its rows pulled through your query, given to the function, and what it gives back
  saved through your execute, each value cast to its column's type. One with no `rows=` is
  refused before anything is sent.
- **The Project's lineage, by hand.** `project.export_project_lineage()` writes an HTML page
  and its Markdown twin into `admin/lineage/`: every Saved table as a box, an arrow from each
  table to each that reads it, each Scheduled run that writes a table named on it, a table
  more than one run writes marked, and a loop drawn red, its tables listed at the top. It
  builds each Scheduled run as its Build cell does, sending nothing; a run that doesn't
  build is shown on the page with why. Of the cells above a run's `# scheduled` cell, the
  `# parameters` cell runs, but of the others only the imports, never their `connect(...)`,
  so a name one of those others defines and the `# scheduled` cell uses is refused, saying to
  move it into that cell. `project.check()` now reports a loop among your tables, naming each
  and the logic cell to mend, and each Table folder whose logic fails, with what stops it, a
  typo Python can't read among them, though not one still holding a `<...>` from its
  Template. Both are cells of the new `admin/scheduled_runs.ipynb`, run by hand, never by a
  Scheduled run, whose `NEW_RUNS = []` names Scheduled runs for
  `project.new_scheduled_run(...)` to make.
- **One run's lineage and Hive, and a table's logic described, by hand.**
  `project.export_run_lineage("weekly")` builds that Scheduled run as its Build cell does,
  with its parameters' defaults, sending nothing, and writes its lineage into
  `scheduled_runs/weekly/lineage/`, named by the time and the run.
  `project.export_run_hive("weekly")` writes its built Hive, in order, each Statement headed
  as the build prints it, into `scheduled_runs/weekly/weekly.hql`, to read, never to edit:
  the run builds its Hive again each time it runs.
  `project.describe_logic(["mart.team_days"])` lists each function of a table's logic cell,
  its hints and its docstring's first sentence, to paste into Copilot. Each takes one name or
  a list, and each is a cell of `admin/scheduled_runs.ipynb`.
- **A Scheduled run in the intermediate Example project.**
  `example_projects/intermediate/scheduled_runs/weekly_team/` adds up a week of
  `mart.team_days` with its logic's `week_totals`, the week given by its parameter
  `WEEK: datetime.date | None = None`, or, left as None, by a Run value of its own, the week of
  the latest day `ops.job_events` holds; its build writes `mart.job_day_costs`,
  `mart.job_day_facts` and `mart.team_days` first. Its built Hive, `weekly_team.hql`, and its
  `lineage/` were exported by hand, as `admin/scheduled_runs.ipynb` exports them.
- **The Example database runs week_start**, where it stopped saying its executor has no
  NEXT_DAY: its NEXT_DAY gives the first day after the given one that falls on the named day,
  `'MO'`, `'MON'` or `'MONDAY'` in any case, as Hive's does. So `weekly_team` runs on it, and
  the how-tos and the Example gallery show each week's result from it, not from pandas.
  month_start still can't run there: it has no TRUNC.
- **The docs say connect and Scheduled runs.** The README gains a Scheduled runs section, its
  cells, making one, the parameters and their hints, the build and the run, `START_FROM`,
  Guards only warning in the run's own cell, the cells of `admin/scheduled_runs.ipynb` and
  scheduling the notebook with papermill or your own scheduler; its file list names
  `admin/lineage/` and a run's `.hql` and `lineage/`. A new how-to, "Schedule a run", makes
  one in the Intermediate Example project, builds it, runs it and exports its Hive, and
  "Declare a change made in Python" says a Scheduled run writes a Python step's table given
  `rows=`.
- **Copilot file 18, `copilot/18_scheduled_runs.txt`**, fills in a Scheduled run's cells from
  what `project.describe_logic([...])` prints: the parameters cell and its hints,
  `statements()`, the Build cell's `run_values=` and `leave_out=`, and `START_FROM`.
  `00_start_here.txt` names it.

## 8.5

8.5 takes away steps you do by hand in the Workflows, each doing what it did before: the
Workflow notebooks read top to bottom, the names cell fills in what the code knows, proposals
are accepted at once, and a Run value is written for you. `admin/databases.py` holds each
Database's settings, its tables placed under its own folder, and promote gives prod its own
copies of your Building blocks.

### To update from 8.4

- **Copy in 8.5's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`**, step 1's cell of `admin/workflows/upgrade/upgrade.ipynb`, and work
  through `admin/upgrade_8.5.md`. A Project 8.3 last wrote upgrades straight to 8.5 the same
  way, each step in turn.
- **`admin/databases.py` is written again**, DEV and PROD each a dict of Database settings
  holding the name you gave: fill in each `"location_root"` its `# UPGRADE 8.5:` mark asks
  for, the folder that Database's tables go under. As an example of the folder you use
  today, the mark names one Table reference whose location is in that Database, and the
  folder its location starts with. Until you do, each new table's location is a Decision, as
  in 8.4.
- **Each Workflow notebook is written again top to bottom**, each name and answer you gave
  kept. convert's `PARTITION` is carried into `PARTITIONS`, a list of it.
- **Marked for you**: a `"location_root"` under `"all_tables"` in a decisions cell, now a
  Database setting; and, in a table you promoted before 8.5, its prod copy's notebook, at
  the first line importing a Building block from building_blocks/, which is dev's copy of it:
  promote its dev table again, and the prod table imports prod's own copy, in
  building_blocks/prod/; and each call of yours giving `compare_batch` 8.4's `partition=`,
  which 8.5 refuses: give `partitions=`, a list, instead.
- **A batch finished before 8.5 keeps its copy of its scripts**, as 8.4 wrote it.

### What's new

- **The convert, promote, new_table and references notebooks read top to bottom.** Each opens
  with its names cell, then "Run up to your Decisions", which runs every step up to the first
  only you can do and prints the DECISIONS to paste; the decisions cell, under it; and "Run
  the rest", which goes on from there. Each step's own cell is below, under "Step by step",
  and `project.do_next()` is the last cell. change_a_saved_table and upgrade keep their last
  cell, `project.run_workflow(...)`. Before, the decisions cell sat at the top, under the
  names cell, and `project.check()`, which prints what to paste into it, under the step that
  asks for the Decisions.
- **`project.new_run_value(name, latest_partition="ops.job_runs.dt")`** writes a Run value's
  function into `building_blocks/run_values.py`, the latest Partition of a table, with its
  imports, and registers the file: import it at the top of the decisions cell, by the line it
  prints. Run again as it was, it changes nothing. Any other kind of Run value is a function
  you write in the file, as before. The decisions cell's comment names it.
- **convert compares each Partition you list**: `PARTITIONS`, a list, takes the place of
  `PARTITION` in its names cell, and step 7, `project.compare_batch(..., partitions=...)`,
  compares the latest Partition and each you list, a compare.md section each. A finished batch
  compares again through the same cell, with no script of your own. `compare_batch`'s
  `partition=` is refused, naming `partitions=`.
- **convert's FILES left [] reads every .hql file beside the notebook**, in name order, and
  its report names each; none there is refused. FILES may name a script anywhere, by its
  path. Each script is read where it is, never copied into the batch's `scripts/`, and
  batch.md names its path; Hive pasted into HIVE is still kept in `scripts/hive.hql`.
- **`EACH_SCRIPT_ITS_OWN_BATCH = True`**, in convert's names cell, makes each file of FILES a
  batch of its own, named for its file without .hql, for simple, unrelated scripts: the run
  cells run each in turn and print one DECISIONS for them all, where `"all_tables"` spans
  every batch. Two scripts where one reads a table the other writes are refused, naming the
  pair, as are two files of one name.
- **promote's TABLES left [] promotes every finished table** not promoted yet, or changed in
  dev since, and each dev table one of those reads, naming each and why. The names cell's
  `[]` is read by the run cells, `project.run_workflow`, which work out those tables;
  `project.promote` itself takes the tables by name, so `project.promote([])` is refused,
  naming the run cells.
- **`"key": "proposed"` accepts each proposed Key as if typed**, under `"all_tables"` or a
  table's own name, where 8.4 refused any "key" under `"all_tables"`. A table's own Key
  wins; one with no proposal stays open, named. The DECISIONS to paste offer it for two
  tables or more, and `project.check()` names each line still marked `# proposed`. A type is
  still each table's own.
- **The references Workflow proposes each table's Key and checks it**: `project.add_references`
  counts each id column's values on the latest Partition through your query, proposes the
  one that names every row, and checks it with `check_key` on the latest two, printing each
  Verdict and the DECISIONS line that accepts it. The Key waits for that answer. It also
  writes what one row is ("One row per run_id.") and `does_not_add_up=`, from names such as
  `avg_*` and `*_ratio`, each marked `# proposed`, so you type no `check_key` line and edit no
  TODO to get started.
- **Database settings**: `DEV` and `PROD` in `admin/databases.py` are a dict each, such as
  `{"database": "mart_dev", "location_root": "/data/team/dev"}`, under the same names in
  both. A table with no folder of its own is placed in `<location_root>/<database>.db/<table>`
  by convert, new_table and promote, DEV's root for dev tables and PROD's for prod copies, so
  its location is no Decision; a table's own location is never written over. Any other
  setting is yours, read by your code through `database_settings(name)`, a new public name.
  A setting in one and not the other is refused, naming it. 8.4's two strings still read,
  placing nothing.
- **`"all_tables"`'s `"location_root"` is refused**, saying to give it in admin/databases.py,
  and promote no longer renames a dev location's `.db` folder: a prod copy keeps the
  location an earlier promote gave it, else is placed under PROD's root, else its location
  is a Decision.
- **promote copies each Building block a table imports** into `building_blocks/prod/`, Run
  values among them, and the prod table imports that copy, so dev's blocks change freely and
  prod's only when promoted again; promoting again archives the old copy in admin/removed/,
  and `project.check()` names a prod copy edited by hand.

### Fixed

- **A "seed" answer typed once every other answer was written is written too.** The step
  writing the decisions cell's answers counted as done once no Decision was open, so
  `project.run_workflow` skipped a seed limit given after the rest: in 8.4, promote's prod
  seed copied every Partition, though its decisions cell limited it.
- **A table changed in dev and promoted again is written again in prod.** The step writing
  each prod copy counted as done once any write was ever sent, so `project.run_workflow`
  left a table promoted again with the rows its old code wrote. It now waits for a write
  since the table was last promoted.

## 8.4

8.4 works out what a Script tag stands for each time a table is written, and copies only the
Partitions a Seed needs. A **Run value** is the value a function of yours gives each time a
table is written, such as the latest day a table holds: write the function in your Project,
answer a tag with it in the decisions cell, and the Hive sent holds the day it gave, with no
Hive variable to set. `"all_tables"` answers once for
every table of a Workflow's notebook, and a `"seed"` answer limits the one-time copy of a table
that reads itself to the Partitions you name. Reporting windows such as
`date_sub(<PARM="PERIOD_END"/>, 14)` now convert and bound their reads, and a Project that
Toolbox 8.3 or later last wrote upgrades straight to the newest Toolbox.

### To update from 8.3

- **Copy in 8.4's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`**, step 1's cell of `admin/workflows/upgrade/upgrade.ipynb`, and read
  `admin/upgrade_8.4.md`.
- **Each Workflow notebook** in `admin/workflows/` is written again, kept as it was in
  `admin/removed/`: each step 3 cell gives the notebook's tables to `project.write_decisions`,
  as `tables=project.batch_tables(NAME)` in convert's, which `"all_tables"` needs, and each
  decisions cell you hadn't answered in is written with 8.4's comment, which shows
  `"all_tables"`, a Run value and a seed limit; one you answered in is kept as you wrote it.
  Each name and answer you gave stays.
- **Each Workflow decision step has a `project.check()` cell** under it, which the Upgrade
  writes in with the rest of the notebook.
- **In a table converted before 8.4, each Script tag in a string**, which 8.3 wrote as
  `TAGS["NAME"]` itself, the Upgrade writes as `tag_text(TAGS["NAME"])`, or with
  `quoted=False` for a bare one in Hive kept whole, as 8.4 writes it, keeping the logic cell as
  it was in `admin/removed/`: the same Hive for every answer it took, and a Run value's
  function may answer it now.
- **A table converted before 8.4 keeps its seed() copying every Partition**, with no `SEED`
  for a `"seed"` answer to fill: the Upgrade marks its seed() so, and a `"seed"` answer for it
  is refused, saying so. To limit its
  seed, convert its scripts again as a new batch, with a new name for each table in RENAME,
  and remove the old table with `project.remove_table(...)`, in `admin/remove.ipynb`, once the
  new one's compare passes.
- **`last_n_days` counts from UTC's today**, where it counted from this computer's: a window
  run near midnight may move by a day. Where the warehouse keeps another day, bound the read
  with a Run value in its place, a function of yours that starts from the warehouse's day:

  ```python
  def days_ago(days: int) -> datetime.date:
      return today(utc_offset_hours=-6) - datetime.timedelta(days=days)

  WHERE(between(job_runs.dt, run_value(days_ago, 7), run_value(days_ago, 1)))
  ```

  which reads the 7 days before today, six hours behind UTC, as `last_n_days(job_runs.dt, 7)`
  does in UTC.

### What's new

- **date_sub and date_add convert** to `hive_function("date_sub", day, 14)` and
  `hive_function("date_add", day, 1)`, the Hive the original wrote. Before, a Conversion wrote
  a third argument, `unchecked_column("DAY")`, which the Toolbox refused, even on a plain
  date.
- **The Example database runs date_add and date_sub**, where it stopped saying its executor
  has no DATE_ADD. week_start and month_start still can't run there: it has no NEXT_DAY or
  TRUNC.
- **A partition read bounded by values works out its own Partitions**: `between(dt,
  date_sub(PERIOD_END, 14), PERIOD_END)`, or any condition holding a partition column to a
  Script tag, a literal, or `date_sub`/`date_add` of them, bounds the Partitions read, as a
  plain date does. Before, the Load limit refused it, as such an end bounded nothing, so
  a reporting window ending at a Script tag needed `reads_all_partitions=True`. Which end comes
  first is then Hive's to say: only two plain values are refused as backwards.
- **Run values**: a Script tag may be answered with a function of your own, written in the
  Project, such as `building_blocks/run_values.py`'s `period_end()`, which gives the latest day
  your warehouse holds. Import it in the decisions cell and answer with it, as in
  `{"tags": {"PERIOD_END": period_end}}`: the convert notebook's step 3 writes the import and the function's name into
  TAGS, and each time the table's write is built the function is called and what it gives is
  written into the Hive as plain text, a date as `'2026-10-31'`. A dry run shows the value; a
  function that fails leaves `<PERIOD_END failed>` in its place, with a Warning saying why,
  and `run_query` and `run_execute` refuse to send it.
- **`tag_text(TAGS["NAME"])`** is a tag inside quotes' place in a converted table's logic, where
  8.3 wrote `TAGS["NAME"]` itself: it calls a Run value's function too, and gives text as it
  is. A bare tag in Hive kept whole, an Unchecked statement, is
  `tag_text(TAGS["NAME"], quoted=False)`, which gives Hive, a date with its quotes.
- **A Script tag in PARTITION converts**: `PARTITION (dt=<PARM="RUN_DAY"/>)`, which a
  Conversion skipped before, becomes `partition={"dt": script_tag(TAGS["RUN_DAY"])}` in the
  table's write(), so a nightly script writes the day its Run value gives. A tag found only in
  PARTITION, bare or inside quotes, is a line of TAGS and a Decision too, where before a
  quoted one there was in no TAGS. `partition=` takes `script_tag(...)` or `run_value(...)`,
  one value worked out as the write is built, and lineage draws its Run value into the column.
- **`run_value(function, *args)`** puts what any Python function gives into a Statement, a
  date as `'2026-10-31'`, worked out each time the Statement is built, as a Script tag's Run
  value is. A partition column held to it is bounded.
- **Lineage traces each Run value that stands as a value**, `run_value`'s and a bare Script
  tag's in a Statement: a box naming the function, what it was given, the Script tag it answers and what it
  gave, with an arrow into it from each table the Toolbox read for it while it ran, the
  partition column `latest_partition` read and each table a Statement it sent through
  `run_query` read. A tag inside quotes gives text, part of a string, which lineage doesn't
  draw.
- **`today(utc_offset_hours=0)`**, **`latest_partition(column, query)`** and
  **`hive_date(day)`** help write a Run value's function: today's date in UTC or at an
  offset; the newest value of a partition column, from SHOW PARTITIONS, reading no row; and a
  date as Hive writes it, in quotes. `last_n_days` now counts its days from UTC's today, where
  it counted from this computer's.
- **A Hive variable in Unchecked text is Hive**: in `unchecked_column` and
  `unchecked_condition`, `${hivevar:run_day}` is written as it is, no longer read as a
  `{name}` placeholder, so it needs no doubled braces. A `${{...}}` written before 8.4 gives
  the same Hive, and a Conversion now writes `${...}` plainly.
- **Upgrade from any version since 8.3 straight to the newest**: `project.upgrade()` runs each
  version's step in turn, as before, and now ends by naming each step's
  `admin/upgrade_<version>.md`, in order. A test upgrades the Example projects of every
  version from 8.3 on straight to the newest, so you can skip versions.
- **Step 3 takes out the needless `many_matches=True`**: a Conversion builds each table
  before its Keys are answered, so it marks each join that might repeat rows with
  `many_matches=True` and a `# CONVERSION:` mark. Once `project.write_decisions` writes a
  Key, each marked one whose Repeated-rows Warning no longer fires is taken out, with its mark,
  its checklist note and its batch.md line, and the report names each. One you wrote yourself,
  with no mark, stays; a join on a table with no Key still only warns.
- **No cell of your own on a Workflow's path**: each decision step of the convert, promote,
  new_table and references notebooks now has a `project.check()` cell under it, which names
  each open Decision and prints a whole DECISIONS to paste, where before its text sent you to
  make one. The Upgrade writes the Workflow notebooks again with it.
- **Decisions for every table**: `DECISIONS["all_tables"]` answers `location_root`, `tags` and
  `seed` for every table a Workflow's notebook names, each table's own answer over it, kind by
  kind and tag by tag. `location_root` gives each table with no location of its own
  `<root>/<db>.db/<table>`. `project.write_decisions` takes the notebook's tables with
  `tables=`, as each Workflow's step cell now gives them, and `project.check()` offers
  `all_tables` for each Decision several tables share. A Key or a type stays each table's own.
- **The seed's limits**: a converted table that reads itself has `SEED` in its Table
  reference, and its `seed()` is `seed_copy(table, original, SEED)`. Answer `"seed"` in the
  decisions cell, per table or under `all_tables`, to copy only the Partitions you need: by
  partition column, a value, that value or later; `{"from": ..., "to": ...}`; or a list, those
  values alone, as `{"dt": {"from": "2026-01-01"}, "region": ["US", "CA"]}`. Any value may be
  a Run value's function. An `all_tables` limit applies to the tables with that column; a
  column that isn't a partition column is refused. With no limit, every Partition is copied,
  as before. A prod copy's seed is promote's own answer, every Partition until you give one.
  A table converted before 8.4 keeps its seed() copying everything: convert it again to limit
  it.

## 8.3

8.3 reads Script tags: a `<PARM="NAME"/>` in Hive someone else wrote, which the program that
ran it filled in before Hive read it, such as `<PARM="PERIOD_END"/>`. You answer each one in
the convert notebook, table by table; `project.check()` prints the open Decisions as a whole
DECISIONS to paste, and a names-cell setting compares another Partition, so you never leave
the notebook.

### To update from 8.2

- **Copy in 8.3's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`** in a new cell of `admin/check_project.ipynb`, or of
  `admin/workflows/upgrade/upgrade.ipynb`, and read `admin/upgrade_8.3.md`.
- **Each Workflow notebook** in `admin/workflows/` is written again, kept as it was in
  `admin/removed/`: convert's names cell has PARTITION, which step 7's cell passes on, and
  step 2 and each decisions cell now say to paste the DECISIONS `project.check()` prints. Each
  name you gave stays, and so does each step cell you wrote in: if you wrote in convert's step
  7, add `partition=PARTITION` to its call yourself.
- **A batch converted before 8.3 whose scripts hold Script tags** is left as it is, and marked
  `# UPGRADE 8.3:` at the top of the convert notebook, each one listed in
  `admin/upgrade_8.3.md`: 8.2 couldn't read its tags, so a table with a bare tag is an
  Unchecked statement, and one with a tag inside quotes compares its column with the tag's
  own text, matching no row. For each, put its scripts, kept in the mark's `scripts/` folder,
  beside the convert notebook, and convert them again as a new batch, with a new name for each
  table in RENAME, such as `RENAME = {"mart.daily_close": "daily_close_v2"}`; answer its tags
  in the decisions cell; once the new table's compare passes, remove the old one with
  `project.remove_table(...)`, then delete the mark.
- **Step 3 now refuses an answer that matches nothing**, writing nothing: if a DECISIONS you
  pasted before 8.3 holds a stray name, correct it as the refusal says, then run step 3 again.

### What's new

- **A Conversion reads past each Script tag** where a value goes, bare or inside quotes, so
  the statement holding it becomes a Saved table like any other, where before a bare tag left
  it an Unchecked statement. Its Table reference holds TAGS, what each tag stands for, and
  its logic reads it there: a bare tag becomes `script_tag(TAGS["PERIOD_END"])`, `script_tag`
  being new, and a tag inside quotes becomes `TAGS["PERIOD_END"]`. `script_tag`, and step 3
  of the convert notebook, refuse a bare tag's answer that isn't one value of a kind a
  program puts there, text or a date in quotes, a number, TRUE, FALSE, NULL or a Hive
  variable: a date with no quotes, `2026-09-24`, Hive reads as a subtraction, and a sum such
  as `5 - 3` it would read with what stands beside the tag. A tag of another
  shape, one where a table's name, a column's name or a whole condition goes, or one name both
  bare and inside quotes in one table, stops the Conversion, naming its line.
- **A Script tag is a Decision, answered in the convert notebook's decisions cell** under
  `"tags"`, by the table's dev name: `{"mart_dev.daily_close": {"tags": {"PERIOD_END":
  "'2026-10-31'"}}}`, a bare tag's answer with its quotes, a quoted one's with none. Step 3,
  `project.write_decisions`, writes it into TAGS, and writes a new answer over the old, saying
  what it replaced; an answer in a form that can't stand where its tag stood, such as a bare
  date with no quotes, is named and left unwritten. `project.check()` and each table's
  `conversion/checklist.md` name each open tag, whether it is bare or inside quotes, and its
  script and line; step 2 waits on each, and no table is created while one is open. An
  answer of `'${hivevar:NAME}'` takes its value from a `SET hivevar:NAME=...` line of the
  scripts, which the table's Session settings keep; write_decisions says when none sets it.
- **Step 3 refuses an answer that matches nothing**, in every Workflow with a decisions cell,
  and writes nothing: a table the Project doesn't have, a kind of answer the cell doesn't take,
  such as "tag" for "tags", a "types" or "tags" that isn't a dict, a column the table doesn't
  have or a tag it doesn't hold. The refusal names each, asking "did you mean ...?" with case
  set aside, or listing the table's columns or Script tags when no name is close. Before, it
  wrote the rest and named the stray answer in its report.
- **The open Decisions are printed as a whole `DECISIONS = {...}` to paste** into the decisions
  cell, by `project.check()` in every Workflow, and by step 1's report in convert and in
  new_table's step converting a query: each answer still to give `"<FILL IN>"`, a guessed
  type's proposal `"string"`, a comment beside each saying what to write. An answer left
  `"<FILL IN>"`, or what is left of it, is no answer: step 2 isn't done, and step 3 writes
  nothing for it and names it.
- **The convert notebook's names cell gains `PARTITION = None`**, which step 7 passes on,
  `project.compare_batch(NAME, query=query, partition=PARTITION)`: to compare another Partition,
  set it, such as `{"dt": "2026-09-23"}`, its value with no quotes of its own, and run step 7
  again; before 8.3 you typed that call in a new cell. The runner passes it too. A value in
  quotes of its own, or a PARTITION that isn't a dict, is refused, naming the fix.

## 8.2

8.2 puts each table's Hive in a file beside its notebook, and fixes what people new to the
Toolbox met when they ran each Workflow, and the Excel path, from the docs alone: a
Conversion keeps a calculation's type, turns a count written as a SUM into a count, and keeps
a list of rows typed in with its Key; the convert notebook's RENAME gives a table's copy in
dev a name of your own; and the README, the Steps sheet and the Copilot files now say what
those people found unsaid.

### To update from 8.1

- **Copy in 8.2's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`** in a new cell of `admin/check_project.ipynb`, or of
  `admin/workflows/upgrade/upgrade.ipynb`, and read `admin/upgrade_8.2.md`.
- **Each Table notebook** gains a cell after its lineage cell, `export_hive()`, which writes the
  table's Hive in `<db>__<table>.hql` beside it: run it to make the file. A notebook whose
  lineage cell you took out is marked `# UPGRADE 8.2:`, to add the cell by hand.
- **Each Workflow notebook** in `admin/workflows/` is written again, kept as it was in
  `admin/removed/`, so convert's names cell has RENAME, a name of your own for each table's
  copy in dev. Each name you gave stays, and so does each step cell you wrote in.
- **The Templates in `admin/templates/`** that new_table copies are written again with the
  Hive cell if they are still as 8.1 wrote them; one you changed is marked `# UPGRADE 8.2:`,
  saying what to copy.
- **A table new_table made from its query** has its notebook and `conversion/checklist.md`
  name new_table's notebook, `admin/workflows/new_table/new_table.ipynb`, for its Decisions,
  as 8.2 writes them: 8.1 named convert's. There is nothing for you to do.
- **`admin/check_references.ipynb`** is written again, kept as it was in `admin/removed/`: it
  checks each partitioned table's Key on its latest Partition itself.
- **`warehouse.py`**, if still as 8.0 or 8.1 wrote it, is written again, saying how to import a
  connection kept in a file outside the Project; one you changed is yours, and stays.

### What's new

- **Every doc written as steps you can check.** The README, the how-tos, the Copilot files,
  the Formula workbook's Steps sheet and the text cells of each Workflow and Table notebook
  now follow one shape (`docs/agents/instruction-rules.md`, from Microsoft's rules for
  Copilot instructions): the words they use defined first, each step's goal, what to do and
  how you know it is done, explicit if/then rules where you choose, and a closing check.
- **The Excel path loads files 15, 11 and 12, and Copilot answers with Hive alone.** A new
  Copilot file, 15, holds the steps of turning a Formula workbook into Hive: which Tables and
  queries become which queries, and the reply's shape; files 11 and 12 are now what each
  formula and Power Query step becomes. Copilot no longer writes Toolbox code for a workbook:
  the convert Workflow writes it from the Hive, checked. Files 03, 04 and 05 are no longer
  loaded with them.
- **Hive pasted any way converts the same.** `project.convert` and `project.scan_hive` keep
  Hive passed as text from its first line to its last, ending on one line break, so Hive pasted
  after `HIVE = """` and a line break gives the same batch and report, its line numbers yours.
- **Each table's Hive in a file beside its notebook.** `export_hive()`, in a new cell of each
  Table notebook beside its lineage cell, writes `<db>__<table>.hql` beside the notebook: the
  Hive its logic sends, `create()`, any `seed()`, the table's Session settings, then `write()`,
  in the order they are sent, each as `show_hive` shows it, under lines saying the file is
  generated. The Python stays the table's definition: edit the logic, save the notebook, and
  run the cell again, which writes the same text when nothing changed. `export_hive(s)` writes
  one Statement's Hive, named for its variable, beside your notebook or script: one call per
  variable, such as `export_hive(daily)` then `export_hive(weekly)`. The saved_table and
  quality_checks Templates, the Table notebooks `project.convert` writes, and the Example
  projects' Table notebooks have the cell.
- **A calculation's type, as Hive gives it.** A count is a `bigint`; a sum a `bigint` of whole
  numbers, a `double` of fractions; an average a `double`; a smallest or largest value its
  column's type; `if_else`, `first_match` and `mapped` the type their values share; `fill_null`
  its column's, else its value's; arithmetic the wider of its two sides, a division a
  `double`; a Hive function whose type is fixed, such as `upper` or `count`, its own. So a
  table converted from a query, or made from one by new_table, has its calculated columns'
  types in its Table reference, where before each was written "string" as a guess for you to
  answer. A calculation whose type nothing tells is still a Decision.
- **The Example database runs subtotals, and a value beside a total.** `rollup`, `cube` and
  `grouping_sets`, with `is_total` in `SELECT` or `HAVING`, and Hive's `WITH ROLLUP` and
  `ROLLUP(...)`, run there now, each set its own rows, so how-to 15 shows each one's rows as
  run. And a calculation that reads a group's own column beside an aggregate, such as `CASE
  WHEN job_id = 3 THEN 1000 ELSE SUM(...) END`, which a Formula workbook's value typed over a
  formula converts to, gives each row its own value, where sqlglot's executor gave every row
  the aggregate's.
- **A count written as a SUM converts.** `SUM(CASE WHEN c THEN 1 END)`, the way most Hive, and
  Copilot, counts the rows where a condition holds, converts to `count_rows(where=c)`, where
  before its conversion stopped on its own refusal. Inside `COALESCE(..., 0)` it gives the same
  rows; bare, it gives 0 where the SUM gave NULL, and the scan says so.
- **A count of a condition converts, over a window too.** `COUNT(CASE WHEN c THEN 1 END)`,
  how Copilot writes an Excel COUNTIFS, converts to `count_rows(where=c)`, and with `OVER
  (...)` to `count_rows(where=c, over=window(...))`, where the windowed one stayed Hive in
  `unchecked_column(...)`.
- **Hive a Conversion can't read says where, and why.** Hive sqlglot can't read, such as
  Excel's `IF(AND(a, b), 1, 0)` left in a query, is refused naming its file and line and what
  sqlglot found, and for an `AND(` or `OR(`, Hive's `a AND b`, where before the refusal said its
  Hive wrote no table. Copilot file 11 now says AND(), OR() and NOT() become operators, and
  how SUMPRODUCT over conditions, several conditions on one range, and a sum of -IFS forms
  convert.
- **A conversion's compare keeps each Partition's result.** `conversion/compare.md` keeps a
  result for each Partition compared, a compare of another adding its own, so the table passes
  only when each passed; a result from before the table was last written is dropped. The
  convert Workflow's compare step and the README say how to compare another Partition.
- **What people new to the Toolbox met a second time, said.** write_decisions counts a Table
  reference's docstring TODO line among those left; `project.do_next()` with no step left says
  each Workflow named is done, where it said none was started; new_table's first step says a
  query is converted in a batch of its own and each table it reads needs its Table reference
  first; the upgrade Workflow and the README's Update say naming DEV and PROD renames no table
  made before; the Steps sheet adds a Power Query as example 03 does, keeps its M when Excel
  isn't at hand, and leaves step 12 to the data team when they convert it; and file 12 and the
  README say a Total Row's query may be left out.
- **What people new to the Toolbox met a third time, said.** write_decisions and
  reference_from_logic name each TODO line a Table reference leaves, by its line number, such
  as its docstring's first line and `does_not_add_up=`, where they gave only a count; and
  new_table's step 3 says to fill them in by hand, in a Table reference it keeps too.
  change_a_saved_table's step 2 cell runs the check its `Check first` line names, such as
  `SHOW PARTITIONS`, through your query, and prints what it reads, as `run_workflow` does,
  where you ran the check yourself. A Key reference_from_logic proposes for a table made from
  a Template is marked `# proposed from its logic`, where it said "from its query". new_table's
  step 2 says what to read when `QUERIES` wrote a table's logic; promote's decisions step says
  there is nothing to answer when promote filled in each `location=`; the README says which
  name the convert Workflow gives each table, and that RENAME keeps the original's; and each
  of its first sections ends naming the next by its title. `project.write_decisions({})`, a
  decisions cell that answers no table, says so, where it printed nothing; and
  change_a_saved_table's step 2 says the Example database holds no Saved table, so there its
  check stops, naming the table: run the step at work.
- **A workbook as text, for Copilot: `copilot/workbook_text.py`.** `python
  copilot/workbook_text.py "costs.xlsx"`, in a terminal, writes costs.txt beside the
  workbook, with nothing but Python: each Table row by row with its formulas as typed, each
  Power Query's M as Excel saved it, or from a Power Query sheet, and an Order listing each
  piece after every piece it reads. A loop is refused, each link named. The README's Excel
  path attaches the text in place of the workbook, and Copilot file 15 reads each final's
  CTEs in that order.
- **What people new to the Toolbox met a fourth time, said.** A converted table's checklist
  note for a `# CONVERSION:` mark says what the Toolbox refuses without its opt-out, the
  refusal's first line beside its keyword, and batch.md and checklist.md give each note once,
  where a table read three times gave one three times. `project.check()` gives each
  Workflow's next step before the `# CONVERSION:` marks, which block nothing; says a batch
  whose folder is in `admin/workflows/convert/finished/` is done, where it said nothing; and
  says why the Reference sheet needs a refresh, such as which Table reference changed after
  it was last written. The convert and promote seed cells print that they seeded nothing
  when no table reads itself, sending nothing, where they sent a SET line and printed
  nothing. The compare step says it checks only the latest Partition both hold, unless
  partition= gives another; and the references Workflow says how to check a Key with
  `check_key` before you answer it, and that deleting `does_not_add_up=`'s TODO comment says
  no column is one.
- **Copilot file 16, the promote Workflow.** Promoting dev tables to prod has a Copilot file of
  its own, `copilot/16_workflows_promote.txt`, and file 13 holds convert alone, with room
  for its wording again. File 00 routes promoting to file 16.
- **Three queries stacked with UNION ALL convert.** `a UNION ALL b UNION ALL c` becomes one
  `UNION_ALL(a, b, c)`, where it wrote Python with a stray comma that `project.convert` stopped
  on.
- **The Steps sheet's step 6 keeps a value a formula matches on**, such as "FAILED" in a
  COUNTIFS, in the formula. Copilot file 11 names in the map a Parameters value or a summary's
  typed groups written into the Hive, since a changed value or a later day won't reach the
  table. README step 3 of section 1 says where a Project's folder goes.
- **`admin/check_references.ipynb` checks a partitioned table's Key** on its latest Partition,
  as SHOW PARTITIONS lists them, and prints the call for another, where it printed a call
  holding `<a value>`.
- **NOT of a condition converts.** `NOT (a OR b)` becomes `all_of(...)` of each part's opposite,
  `NOT (a AND b)` `any_of(...)` of them, `NOT x > 3` `at_most(x, 3)`, and `NOT (NOT a)` `a`,
  each keeping the rows NOT keeps, a NULL's too, where only `NOT IN`, `IS NOT NULL` and
  `NOT a = b` converted and the rest stayed Hive in `unchecked_condition(...)`. A part with no
  opposite, such as a `LIKE` neither function writes, stays Hive alone.
- **`project.check()` names a Decision still open after a later step.** A Workflow's step of
  Decisions, such as a Table reference's Key, is named until it is made, though a step after
  it, such as refreshing the Reference sheet, has run; before, check() said every step was
  done.
- **A conversion's files say what made the table.** A table new_table makes from its query
  has a notebook and checklist.md that send its Decisions to new_table's notebook, where they
  named convert's; batch.md names it by its copy in dev, "from its query", where it named
  `default.<name>`; and its scan says its query becomes the Saved table's write, where it
  named an INSERT OVERWRITE no script wrote. Every scan counts the lines of the Hive as its
  script wrote it, where it counted the one line it is rewritten as, and gives its findings
  without that one line's number.
- **Hive kept whole has its columns typed.** A query a Conversion keeps whole as an Unchecked
  statement, such as a query of values alone, `SELECT 'data' AS team UNION ALL SELECT 'web'`,
  which a Statement can't build, has its columns' types worked out from its values, or from
  the Table references of the tables it reads, where each was written "string" as a guess for
  you to answer. A column whose type nothing tells, such as one `explode` gives, is still a
  Decision.
- **RENAME in the convert notebook.** Its names cell has RENAME, each table's copy in dev named
  as you name it, such as `{"mart.team_fails": "team_fails"}` for `mart_dev.team_fails`, where
  you added `rename=` to the call by hand; left out, a copy is `<table>_<its database>`, such as
  `team_fails_mart`, as before.
- **What round one of the usability loop found unsaid, said.** A Workflow notebook's cells run
  one at a time, in four numbered steps the README gives, never Run All, which would write
  before the Decisions are answered. new_table's query needs each table it reads to have its
  Table reference first. compare_batch says how many Partitions both tables hold that it
  didn't compare, and that partition= compares one. change_a_saved_table's step cell imports
  equals and between, with an example of `where=`. A write's Key refusal says to give a table
  that declares no Key its key=, and create_table's no-location refusal to answer the location
  in the Workflow's decisions cell. In the Formula workbook's Steps sheet, step 2 says to name
  a Table after its database table without the database, step 4 that a saved file may hold
  `[@col]` as `Table[[#This Row],[col]]`, and step 5 which function each figure takes, and to
  total a Table with its own Total Row. Copilot file 12 writes a Total Row as a query of its
  own, never `WITH ROLLUP`, which a Saved table refuses; file 13 says what RENAME does.
- **A list of rows typed in keeps its Key.** A CTE that only lists values typed in, such as
  `SELECT 'data' AS team UNION ALL SELECT 'web'`, the way Copilot keeps a group with no data,
  stays Hive but has its first column as its Key when no value of it repeats, so a write keyed
  on it is let through with no opt-out, and each column has the type its values give. The
  same list as a sub-query, `FROM (SELECT 1 AS job_id UNION ALL ...) c`, or one joined, stays
  Hive alone in the same way, the query around it Toolbox code, where the whole query stayed
  Hive before.
- **An Upgrade keeps only a step cell you wrote in.** A Workflow step cell you fill in, such
  as change_a_saved_table's Admin statement, is kept when an Upgrade writes its notebook
  again only once you wrote in it: one still as an earlier version wrote it is written afresh.

## 8.1

8.1 takes the hand edits out of the Workflows. What only you decide of a table, a Decision, is
answered in the Workflow notebook's decisions cell and written in for you; a converted or new
table's Key is proposed from its query; a long script's staging table is folded; a new table is
made from its query, or its Table reference written from its logic; and each notebook's last
cell, `project.run_workflow(...)`, runs every step left.

### To update from 8.0

- **Copy in 8.1's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`** in a new cell of `admin/check_project.ipynb`, or of
  `admin/workflows/upgrade/upgrade.ipynb`, and read `admin/upgrade_8.1.md`. Each Workflow
  notebook in `admin/workflows/` is written again, kept as it was in `admin/removed/`: it gains a decisions cell where its steps wait on Decisions,
  its new inputs and steps, and its last cell, `project.run_workflow(...)`. Each name you gave
  in its names cell stays, and so does each step cell you write in, such as
  change_a_saved_table's Admin statement.
- **The Templates in `admin/templates/`** that new_table copies are written again where they
  are still as 8.0 wrote them; one you changed is marked `# UPGRADE 8.1:`, to copy what
  changed from a new Project's, such as the logic's `PARTITIONED_BY`.
- **Each converted table's `conversion/checklist.md`** is written again as the view of its
  Decisions, made or open: there are no boxes to tick. A Decision you made by editing its Table
  reference stays made.

### What's new

- **Decisions, answered in the Workflow's notebook.** What only you can decide of a table,
  its location, its Key, or a column type a Conversion could only guess, is a Decision: you
  answer each in the notebook's new decisions cell, `DECISIONS = {"mart_dev.weekly_ops":
  {"location": "/data/...", "key": ["job_id"]}}`, and the next step,
  `project.write_decisions(DECISIONS)`, writes each answer into the table's Table reference.
  You no longer open a Table reference to fill it in, nor tick a box: a Conversion's
  `checklist.md` is now written again each time, listing the open Decisions, and the convert,
  promote and references Workflows each wait on the Decisions themselves. `project.check()`
  names each one open. A `# CONVERSION:` mark is a note that blocks nothing: the compare step
  checks the rows.
- **A converted table's Key is proposed.** `project.convert` writes the Key it works out of a
  table's query into its Table reference, `key=[...],  # proposed ...`: the GROUP BY columns
  it returns, or the Key of the table a plain SELECT reads, with the table's partition
  columns, and its checklist.md says so. If it is wrong, answer `"key": [...]`, or `None`, in
  the decisions cell. `project.compare_batch` checks it on the dev copy's rows, on the
  Partition it compares, and a Key they break fails the compare, naming each key that
  repeats. A query with no Key leaves it for you to decide.
- **`project.run_workflow(workflow, query=query, execute=execute)` runs a Workflow.** Each
  Workflow notebook's last cell runs every step left, in place of their cells, the calls to
  the warehouse too, up to the first only you can do: an open Decision, which it names; a
  check of what a step printed, such as change_a_saved_table's Hive, whose change you then
  send with its own cell; a refusal or the warehouse's error; or a compare that failed. Mend
  what it says, save the notebook, and run the last cell again: each step done is skipped.
  `dry_run=True` sends nothing through your execute and says the Hive each step would send.
  It runs for real convert and the references Workflow's first step, which read DESCRIBE, and
  each step that changes only files up to the first that would send; after that, it names
  each such step, "would run: ...", and runs none. The
  convert Workflow runs the batch its names cell names, and NAME may be a list of batches
  converted already. `project.do_next()`, the cell before, still runs only the steps that
  change files.
- **A new table from a query.** new_table's names cell takes each table's query,
  `QUERIES = {"daily_runs": "daily_runs.hql"}`, as Hive text or a .hql file:
  `project.new_table(TABLES, queries=QUERIES)` converts it into your Dev Database, a batch
  of one, its logic written for you with no `<...>` to fill in, and the Workflow's last
  step compares it with its query, so the promote Workflow takes it to prod as it takes a
  Conversion's table.
- **A new table's Table reference is written from its logic.** new_table's steps run
  logic first: once its logic cell runs, `project.reference_from_logic(TABLES)` writes the
  table's Table reference, its columns and types from `preview()`, its partition columns
  from the logic's new `PARTITIONED_BY` line, and the Key its query makes, proposed; its
  location is a Decision, answered in the decisions cell. You type no column or type. A
  Table reference whose columns you wrote yourself is kept.
- **A long script's staging table is folded.** A staging table is one a CREATE TABLE ...
  AS SELECT of the batch writes and a statement after it reads. `project.convert` folds a
  temporary one, or one a DROP later in its script removes, into each table that reads it,
  a Derived table there, never created, written, compared or promoted, and keeps any other
  a Saved table, as something else may read it; its report names each. To choose otherwise,
  give `staging={"ops_reports.failed": "keep"}`, or `"fold"`, in the convert notebook's
  `STAGING`, and convert again with overwrite=True; batch.md says where each folded table
  went. A `staging=` that isn't a dict, such as a list of names, is refused: its example names
  one of the batch's staging tables, or, where it has none, it says to give `STAGING = {}`.
- **Promote ends with the prod tables referenced.** Its last step, a file step
  `project.do_next()` and the runner run, refreshes the Reference sheet and the Database
  modules for the prod copies: `project.refresh_reference_sheet(project.promoted_tables(TABLES))`.
- **The write step sends each table's SET lines.** `project.run_tables` sends a table's own
  Session settings, its logic's `session_settings()`, before its write: a Conversion's
  checklist no longer asks you to send the original's SET lines by hand.

## 8.0

8.0 adds Workflows: a notebook per job you do, such as a new table, a Conversion of someone
else's Hive into your Dev Database, or a Promotion to your Prod Database, each naming its next
step; and every Project action takes one name or many. `finish_conversion` is gone: a
Conversion now makes its Saved tables itself.

### Workflows

- **A notebook per Workflow, in `admin/workflows/`.** `project.start()` writes a folder for each
  Workflow, such as `new_table/`, `references/`, `convert/`, `promote/`,
  `change_a_saved_table/` and `upgrade/`, each holding its notebook: a names cell where you
  name what it works on, such as `TABLES = ["mart.daily_job_runs"]`, then a cell per step,
  each call reading those names, so there is no `"your_name"` left to edit.
- **`project.check()` names each started Workflow's next step**, and **`project.do_next()`**
  runs each next step it can for you, one that changes only files, in order, up to the first
  it can't: a decision, a call to the warehouse, a step done by hand, or one only its cell
  runs, which it names with its call. It never sends anything.
- **`admin/` holds only what is not one Workflow's**: `check_project.ipynb` (with a
  `project.do_next()` cell), `check_references.ipynb`, `refresh_reference_sheet.ipynb`,
  `run_tables.ipynb`, `new_block.ipynb`, and `remove.ipynb`, which archives the tables,
  Table references, Building blocks and Conversions named in its names cell.
- **`admin/databases.py`** holds the names of your Dev Database and Prod Database, `DEV` and
  `PROD`, for you to fill in.
- **`admin/sent.csv`** gets a row for each change a notebook of the Project sends with
  `run_execute`, `project.run_tables` among them: when, its kind (such as write), the tables
  it writes, and the notebook or script that sent it. A Workflow reads it to
  know a step that writes is done.

- **A Conversion reads a batch of scripts.** `project.convert("weekly", files=["daily.hql",
  "weekly.hql"], query=query)` splits each script into its statements, orders them by what
  reads what, and makes each table they write a Saved table in your Dev Database, named
  `<table>_<its database>`, with its Table folder and its Table reference, its types from the
  CREATE; a table they only create gets its Table reference alone. What reads it after its
  write reads that copy; the original tables are never touched. Of several scripts, each that
  holds one query alone becomes a Saved table named for its file, such as `mart_dev.sales` for
  `sales.hql`. Two files of one name, from different folders, are refused, and so is a query
  alone named as a table the batch reads or writes, such as `job_runs.hql` in a batch that
  reads `ops.job_runs`. `admin/workflows/convert/<name>/batch.md` lists what each
  statement became.
- **Many in, many out.** A FROM with several INSERTs gives a Saved table per target, each
  reading the shared FROM. Several writes to one table give one Saved table, its write
  stacking each one's query in script order with UNION ALL, each WHERE kept; a later
  INSERT OVERWRITE of the same Partition replaces the writes before it, and writes to
  different Partitions are all kept. A table whose write reads itself, as an
  incremental INSERT does, gets `seed()` in its notebook, which copies the original's rows into
  its dev copy once, and the convert Workflow seeds it before its first write.
- **Charts of every Workflow.** The README's new "The Workflows" section draws how the Toolbox
  runs and each Workflow, each a Mermaid chart beside its steps as a numbered list, which GitHub
  and VS Code draw and an LLM reads as text; "Have Copilot write it" draws the path from a
  workbook to prod. The new how-to "Follow a Workflow" gives each Workflow's chart, names cell
  and steps, and "Convert someone else's Hive" is now how-to 9, the README's ninth step, a
  batch of scripts from convert to promote. Each is written from the Workflows' steps.
- **The Copilot files, 8.0's way.** A new `copilot/13_workflows.txt` takes Copilot through a
  whole job, each Workflow's steps written from the steps its notebook runs. Files 01, 02 and
  06 name the Workflow notebooks and `project.do_next()`; file 07 runs the convert Workflow
  for any Hive, a query or scripts of any length, and converts by hand only to explain a
  piece; files 11 and 12 send a workbook's Hive to the convert Workflow as one batch, as the
  README's Excel steps do.
- **A Table reference by its name.** `project.table_reference(name)` gives a table's Table
  reference from its file in `references/`, for a notebook that has the table's name, such as
  the change_a_saved_table Workflow's, which hands it to an Admin statement.
- **Promotion.** `project.promote(tables)` writes a prod copy of dev Saved tables, named
  for `PROD` in `admin/databases.py`, their names kept unless `rename=` names them: each Table
  folder and Table reference, every notebook that reads another promoted table reading its
  prod copy; a table only created, by its Table reference alone. `rename=` gives the name alone,
  and is remembered when promoting again. It refuses, before writing anything, a table with a
  `<...>` left in its Table reference, a notebook whose logic doesn't build its write(), a box
  unticked, a Conversion's table whose compare hasn't passed, one that reads a dev table not
  promoted with it, or one whose Building block reads the Dev Database. Dev stays the source:
  promoting again archives the prod copy, and the one under an old name, and writes it afresh,
  keeping the `location=` you filled in, and `check()` reports a prod copy edited by hand.
  `project.promoted_tables(tables)` gives the prod names. The promote Workflow is now promote,
  fill in each `location=`, then create, seed and write each in prod: no step needs you to
  edit a file the Toolbox could write.
- **The compare step.** `project.compare_batch(name, query=query)`, the convert Workflow's
  last step, compares each Saved table a batch made in dev, once written, with the table it
  copies, on the latest Partition both hold, or the one `partition=` gives; a table with no
  Partitions is compared on every row, and a query alone with its query. Each result is in the table's
  `conversion/compare.md`, with the rows that differ. When the two hold no Partition in
  common, the table fails, naming the last each holds. Once every table passes, the batch
  moves to `admin/workflows/convert/finished/<name>/`, which `check()` no longer lists;
  `project.remove_conversion(name)` archives it, freeing its name.
- **A Conversion makes its Saved tables itself.** `project.convert` writes each table's Table
  folder and Table reference at once, one query alone too, as `<dev>.<name>`:
  `finish_conversion` is gone. Each Table folder's `conversion/` keeps each statement of its
  write as the script wrote it, the scan, and `checklist.md`, a box for each thing only you
  can decide: each `# CONVERSION:` mark, each column type it couldn't tell, `location=`, the
  Key, the SET lines to send first, with their call, each piece kept as Hive, and the seed of
  a table that reads itself. A CREATE's STORED AS and
  LOCATION reach the Table reference. The convert Workflow's notebook names the next step of
  each batch, and waits on every box; `project.batch_tables(name)` gives the Saved tables a
  batch made, which its write step passes to `run_tables`.
- **Running a Conversion again is safe.** It writes afresh each file still as it wrote it,
  keeping each box you ticked; it keeps one you changed, and writes a fresh copy of it into
  the batch's folder, under `fresh/`, for you to compare; with `overwrite=True` it writes
  over each, kept as it was in `admin/removed/`.

### To update from 7.2

- **Copy in 8.0's `sqlglot_composer` folder**, as the README's Update says, then **run
  `project.upgrade()`** in a new cell of `admin/check_project.ipynb`, and read
  `admin/upgrade_8.0.md`. It adds `admin/workflows/`, `admin/remove.ipynb`,
  `admin/databases.py` and `admin/sent.csv`; archives `new_table.ipynb`, `remove_table.ipynb`,
  `add_references.ipynb`, `change_a_saved_table.ipynb`, `convert.ipynb` and `upgrade.ipynb`
  from `admin/` into `admin/removed/`, since a Workflow's notebook takes the place of each; and
  writes `new_block.ipynb` again, keeping it as it was in `admin/removed/`.
  `check_project.ipynb`, where you run the Upgrade, is left as it is: run `project.do_next()`
  from any notebook. A `warehouse.py` still as 7.2 wrote it gets 8.0's, which holds `conn`; one
  you changed is yours, and stays.
- **Fill in `DEV` and `PROD`** in `admin/databases.py`, each marked `# UPGRADE 8.0:`:
  `project.convert` refuses until `DEV` is filled in, and `project.promote` until `PROD` is.
- **A Conversion left open in `admin/conversions/`** is yours to convert again, as a batch,
  since `finish_conversion` is gone. The Upgrade puts its Hive beside
  `admin/workflows/convert/convert.ipynb`, as `<name>.hql`, keeps its 7.2 folder in
  `admin/removed/`, and marks the notebook's names cell with the names to fill in. Run its
  steps: 8.0's convert writes the table's notebook afresh, so copy over any change you made to
  the 7.2 notebook from `admin/removed/`. Once `project.compare_batch` passes each table, the
  batch is finished.
- **A line of yours that calls `finish_conversion`** is marked `# UPGRADE 8.0:`: delete it.
  The table it named, such as `mart.team_runs`, is now your Prod copy: set `PROD` to its
  database, `mart`, and promote the batch's table with the promote Workflow.

### Also new

- **Tested on Python 3.13.** The Toolbox is tested on Python 3.13, in place of 3.12;
  `requirements.txt`'s pins are the same, and still install on 3.12.
- **warehouse.py holds your connection.** A new Project's warehouse.py holds `conn`, your
  connection to the warehouse, which you set once, in place of the Example database; its
  `query` and `execute` pass each Hive string to `conn.query`, which gives back a DataFrame, and
  `conn.execute`, which runs a change: whatever it gives back, `execute` drops. Every
  notebook still imports `query` and `execute` from it, and every Toolbox call takes them as before. A Project's own warehouse.py is yours:
  one written the 7.x way, with its own query and execute, keeps working as it is. A Project
  from before 7.0, which still holds send.py, writes a new warehouse.py, setting `conn` as
  above, and deletes send.py, as 7.0's notes said.
- **Every Project action takes one name or a list of them.** `project.new_table`,
  `remove_table`, `remove_reference`, `new_block`, `remove_block`, `register`,
  `remove_conversion`, `add_references` and `refresh_reference_sheet` each take a name, as
  before, or a list of names, done in turn and reported once. A name refused stops the rest:
  its refusal says which names were done before it, which stay done, and the call that runs
  the rest.

## 7.2

7.2 turns Hive someone else wrote into your own code, a Conversion, carries your Project's
files from one Toolbox version to the next for you, with `project.upgrade()`, and writes the
Toolbox's version in one place, its folder's `version.txt`, in place of a line in every file.

### To update from 7.1

- **Your sqlglot must be 30.19.0 or newer**, where 7.1 accepted 25.24.2.
  `import sqlglot; print(sqlglot.__version__)` in a notebook shows yours. If it is older, run
  `%pip install "sqlglot==30.23.0"`, the one the Toolbox is tested on, in a notebook cell, and
  restart the kernel. Otherwise the import stops, saying the same.
- **Delete the `sqlglot_composer` folder, copy in 7.2's whole folder**, and restart the kernel,
  as the README's Update says. A file left behind from an older folder stops the import.
- **Run `project.upgrade()`** in a new cell of `admin/check_project.ipynb`, then read
  `admin/upgrade_7.2.md`, which it writes. From 7.1 to 7.2 nothing of yours changes: it adds
  `admin/upgrade.ipynb`, where you run it next time, `admin/convert.ipynb` and
  `admin/conversions/`, and `admin/project_version.txt`. The how-to "Upgrade your Project to a
  new Toolbox version" walks through it.

### Also new

- **A Conversion: Hive someone else wrote, made your own code.** Paste one query into
  `admin/convert.ipynb`, or name its file. `project.scan_hive(...)` says what a Conversion of it
  would make, and changes nothing: the tables it reads, which have no Table reference yet, and,
  line by line, each long `IN` list and lookup `CASE` that becomes a named constant, and each
  piece no Toolbox function writes yet, which stays Hive, and each it writes another way, such
  as an if/else chain as `first_match`. `project.convert("name", HIVE,
  query=query)` adds the missing Table references and writes `admin/conversions/<name>/`: the
  Hive as given, what the scan found, and a notebook whose logic builds the same query from the
  Toolbox's own functions. Every CTE is a Derived table; every INSERT form is read, `INSERT INTO`
  or `INSERT OVERWRITE`, with or without `TABLE`, its `PARTITION(...)` and a column list, and
  your Saved table is written the same way. Where the original took a chance a Guard refuses,
  such as a join that may repeat rows, the Conversion takes it too, marked `# CONVERSION:` for
  you to decide; `project.check()` lists each mark left. It compares its Hive with the
  original's, and its notebook compares their rows through your query. Then
  `project.finish_conversion("name", table="mart.your_table")` makes it a Saved table of yours:
  its Table folder and its Table reference, with the columns it gives and `<LOCATION>`, any
  type it doesn't know and, without a `PARTITION(...)` to copy, a partition column to fill in.
  `project.remove_conversion("name")` archives one you no longer want. `project.load("name")`
  runs a Conversion's logic, as it does a Table notebook's. The how-to "Convert someone
  else's Hive" walks through one, from pasting the Hive to writing the Saved table.

- **`project.upgrade()`, an Upgrade.** From 7.2 on, each new version ships a step that carries
  your Project's files to it from the version before: the Table references, Building blocks,
  Table notebooks and the rest. It makes the changes that need no judgement itself, keeping each
  file it changes as it was in `admin/removed/`, and marks each change it leaves for you with
  an `# UPGRADE <version>: <what to change>` comment at the line and a box in
  `admin/upgrade_<version>.md`. `project.check()` lists every mark left. It changes files only,
  never the warehouse. `admin/project_version.txt` records the version that last wrote the
  Project; a Project 7.1 made has none, and is taken to be 7.1.
- **A Project an older Toolbox last wrote warns** when you import the Toolbox in it, and in
  `project.check()`, saying to run `project.upgrade()`. Nothing is refused: a Statement you run
  still runs. `project.check()` also says when a newer Toolbox than the one copied in last wrote
  the Project.
- **`first_match` and `mapped`, for an if/else chain as one CASE.**
  `first_match([(condition, value), ...], otherwise=...)` gives each row the value of the first
  condition that holds for it, where `if_else` nested many deep did the same less plainly.
  `mapped(column, {"FAILED": "failed", ...}, otherwise=...)` looks one column's values up in a
  dict. Left without `otherwise=`, a row nothing matches gets NULL. Each refuses values of types
  that don't mix, such as a string beside a number, and `mapped` a key its column can't hold,
  as `equals` does. The Worked example "Keep a long list and a lookup as constants, and an
  if/else chain as one CASE" (in the Example gallery) shows them beside
  `is_in(column, A_NAMED_LIST)`, a long list kept as a constant at the top of a script.
- **`version.txt`, the one place the version is written.** It names the Toolbox and its
  version, when this copy was exported and from which commit, and each file of the folder with
  a code worked out from its contents, which changes when the file does. No other file of the
  folder names the version any more. `TOOLBOX_VERSION` and `VERSION` still give the version,
  now 7.2, read from `version.txt`.
- **A file that differs from the download only warns.** When a file of the folder isn't the
  one `version.txt` lists, edited by hand or pasted from another download, the import warns,
  naming it, where 7.1 stopped on a file from another version: a change you made on purpose may
  be one you need, and the warning says where to keep it instead. A missing file, an extra one,
  or a missing or unreadable `version.txt` still stops the import.
- **Hive written by hand for one piece of a Statement, not the whole of it.**
  `unchecked_column(...)` and `unchecked_condition(...)` stand for one Column or one Condition
  that no Toolbox function writes yet, such as `{status} RLIKE '^FAIL'`: each column the text
  reads is a `{name}` placeholder, with the column itself passed by that name, so Lineage
  traces it and a renamed table still writes right. `unchecked_derived(name, text,
  columns={...})` is a Derived table whose SELECT you write by hand, such as one built on
  Hive's `LATERAL VIEW`, which gives a row for each item of a list, read as any Derived table
  is; its `key=[...]` says what tells its rows apart, where its Hive makes it so. Text sqlglot
  can't write back as Hive is refused when you make the piece. The rest of the Statement is
  checked as ever; where a Guard or a Load limit can't tell what the text does, it warns,
  saying what to check. Lineage marks each with the Unchecked statement's badge, and each run
  of a Statement holding one adds an entry to the Admin log. A search for `unchecked_` finds
  them all.
- **`compare_hive(s, original)` and `compare_with_original(s, original, query=...)` check a
  Statement against the original Hive it replaces.** `compare_hive` reads both with sqlglot
  and writes them out one way, so spacing, case, comments and the short names given to tables
  don't count, and shows where they first differ. `compare_with_original` sends one query
  through your `query` that matches the rows of both on every column, NULL with NULL, and says
  how many rows each gives and how many are in one and not the other, with a few of them to
  look at; `partition={...}` keeps the rows of one Partition, as a read of a partitioned table
  must say which, by a column the Statement gives or a partition column of a table it reads.
  SET lines before the original are passed over. A query in brackets in FROM or JOIN, as
  `FROM (SELECT ...) ranked`, is the same query as a Derived table named `ranked`, which the
  Toolbox writes as a WITH. An original that gives `*` or `t.*` is compared by the columns it
  stands for: those of a Derived table or a query in brackets of the original, or of a table
  the Statement reads, its partition columns last, as Hive gives them. Each gives back a
  `Verdict`, whose `ok` says whether they match.
- **A `Verdict` is true or false as its `ok` is**, so `if check_key(...):` passes only when
  the key holds, where before any Verdict was true.
- **The Example database stacks two reads of one table right.** A `UNION_ALL`, `UNION`,
  `INTERSECT` or `EXCEPT` of two Statements reading the same table, such as `job_runs` on two
  days, gave one Statement's rows in place of both; your warehouse was never affected.
- **The Copilot files, `copilot/`: have Microsoft Copilot write Toolbox code.** Thirteen plain
  text files, each under the 8,000 characters Copilot takes at once: one per objective,
  such as building a Statement, joins, saving a table, converting Hive, fixing a refusal or
  turning an Excel workbook into Hive, and `00_start_here.txt`, which says which to load.
  Paste one as a chat's first message, then ask. `copilot/count_characters.py` counts a copy you edit, spaces and line breaks included,
  and `copilot/all_in_one/all_copilot_files.txt` holds them all in one document, for reading or
  searching together.
- **An empty Formula workbook, `copilot/formula_workbook.xlsx`.** An Excel workbook to copy and
  move a spreadsheet's data and formulas into, so Copilot can read them as SQL: a sheet of
  steps, and two empty Excel Tables, `Parameters` for fixed values and `Keys` for a Table where
  a value was typed over a formula. Attach your copy in a chat with
  `copilot/11_excel_formula_workbooks.txt`, `12_excel_power_query.txt` and files 03, 04 and
  05 loaded, and Copilot writes its Hive. `copilot/examples/` holds three filled in, each
  with a last sheet, Hive, giving the conversion it should get.
- **sqlglot 30.19.0 or newer, below 31.** The Example database already needed 30.19.0 or
  newer to run queries; now the whole Toolbox does. The Hive it writes is the same as 7.1
  wrote on those versions.
- **The Example database runs Windows**: `row_number`, `rank`, `dense_rank`, `ntile`, `lag`,
  `lead`, `first_value`, `last_value`, and `sum_of`, `average_of`, `count_rows`, `min_of` and
  `max_of` with `over=`, as Hive works them out: a NULL comes first where the Window's
  ORDER_BY is ascending, and last where it is `descending`. The how-tos "The latest row of each
  group, and the top N", "Look things up as of a day" and "Look across rows, then finish in
  pandas", and the gallery, now show the rows it gives, where they showed the same rows worked
  out in pandas.
- **The Example database counts and sums after any join**, where it refused a GROUP_BY after a
  join of two tables that share a column's name, as `job_id`; and **it runs `mapped(...)`
  beside a count**, where it stopped with an error. Your warehouse was never affected.

## 7.1

7.1 stops choosing between your two calls: you send each Statement through `query` or
`execute` yourself, by the function you call. From 6.x, update as 7.0 says below, then as here,
leaving out the two 7.0 steps 7.1 takes back: `unchecked_hive(..., returns_rows=...)` and
`project.run_tables(query=...)`.

### To update from 7.0

- **Copy the `sqlglot_composer` folder in over 7.0's**, and restart the kernel.
- **`run(s, query=..., execute=...)` becomes `run_query(s, query)` or `run_execute(s, execute)`:
  you pick the call.** `run_query` sends a Statement through your `query` and gives back its
  rows: a read, `explain(s)`, whose plan comes back as text, and an Unchecked statement.
  `run_execute` sends one through your `execute` and gives back None: a write, `create_table`,
  `repair_partitions`, `compute_statistics`, an Admin statement, `hive_settings(...)`, each SET
  line in a call of its own, and an Unchecked statement. Each refuses the plain mix-up, a write
  handed to `run_query` or a read to `run_execute`, saying which to call, and neither sends
  anything to the other call; each refuses your other function given in its own's place, such
  as `run_query(s, execute)`, knowing it by its name. `run` is gone. Each takes your call
  second, by name or not: `run_query(s, query)` and `run_query(s, query=query)` are the same.
- **`unchecked_hive(text)` takes no `returns_rows=`**: your text goes through whichever you
  call, `run_query` for Hive that gives back rows, as a `SELECT` or `SHOW` does, `run_execute`
  for the rest, as an `ALTER` or `INSERT` does. The Toolbox doesn't read the text to choose, so
  a `SELECT` sent with `run_execute` goes to your execute.
- **`project.run_tables(execute=execute)` takes no `query=`.** Everything a `write()` gives is
  sent through your execute, so a read there is refused, naming the notebook, before anything is
  sent. With no `execute` it is the dry run, as before.
- **`admin.move_to_own_folder` gives the move's first two steps**: create the copy, and copy the
  rows into it. `admin.check_the_copy(t, query=query)` then compares the rows of the two,
  Partition by Partition, through your query, and stops the move if any differs; once they
  match, it gives the steps that finish it, keep the old files, drop and rename, so the drop
  can't be sent before the comparison. Send each list's steps with `run_execute(step,
  execute)`, the check between them.
- **The Templates and admin notebooks** that `project.start()` writes import `run_query` or
  `run_execute`. For a Project made with 7.0, change each `run` in your own notebooks, and in
  your copies of the Templates in `admin/templates/`, as above.

### Also new

- **`project.load` refuses a notebook Jupyter couldn't open**, naming its file: one that isn't
  JSON, where 7.0 stopped with Python's own JSON error, and one with no list of cells Jupyter
  can read, where 7.0 said it had no logic cell, or stopped with a Python error.
- **`compute_statistics(t, partition=...)` refuses what a write's `partition=` refuses**, with
  the same message for the same mistake. An empty `{}`, and a Column such as `t.region` as a
  value, which 7.0 let through, are refused now; a name that isn't a partition column, a value
  of None and names out of `partitioned_by`'s order were refused before, and now say so in the
  write's words.

## 7.0

7.0 changes how the Toolbox reaches your warehouse and drops its assumption that tables are
built a day at a time, so some of your files change: each change below says how.

### To update from 6.x

- **Copy the `sqlglot_composer` folder in over 6.1's**, and restart the kernel.
- **`send.py` becomes `warehouse.py`, with two functions in place of `send`**: `query(hive)`,
  which gives back rows as a pandas DataFrame, and `execute(hive)`, which gives back nothing, as
  your work's API has a query call and an execute call. Make `warehouse.py` beside `send.py`:

  ```python
  import pandas as pd


  def query(hive: str) -> pd.DataFrame:
      """Run a Hive string that gives back rows, and give them back as a pandas DataFrame."""
      ...  # what your send did for a SELECT


  def execute(hive: str) -> None:
      """Run a Hive string that changes something, such as a write, and give back nothing."""
      ...  # your API's execute call
  ```

  then change each `from send import send` to `from warehouse import query, execute` (only the
  ones the notebook uses), and delete `send.py`. `project.check()` reports a `send.py` left with
  no `warehouse.py` beside it.
- **`query` and `execute` raise when the warehouse reports a failure**, as your send did: the
  Toolbox knows a step failed only when your function raises.
- **Each `send=send` becomes the calls that function takes.** The Toolbox picks which one each
  step goes to, so you never choose:
  - `run(s, query=query, execute=execute)`: a read and `explain(s)` go to `query`; a write,
    `create_table`, `repair_partitions`, `compute_statistics`, `hive_settings(...)` and the
    Admin statements go to `execute`, and `run` gives back None for them, where it gave back
    what your send did. The one Admin statement that reads rows is the step of
    `admin.move_to_own_folder` that compares the counts, which goes to `query`: send that
    list's steps with `run(step, query=query, execute=execute)`. Pass only the one a Statement needs, if you like: `run` refuses one it
    needs and wasn't given, naming it.
  - `query=query` alone: `check_key`, `check_table_reference`, `write_table_reference`,
    `project.add_references`, `admin.add_columns` and `admin.move_to_own_folder`.
  - `project.run_tables(query=query, execute=execute)`; with no `execute` it is the dry
    run, as it was with no `send`.

  `send=` anywhere is refused, with a message naming what to pass, or saying to leave it out
  where a function takes neither call. These arguments are named only: `run(s, query)` is
  Python's TypeError.
- **`unchecked_hive(text, returns_rows=...)` says whether its text gives back rows**: `True`
  sends it through `query` and gives back the DataFrame, as for a `SELECT` or `SHOW`; `False`
  sends it through `execute`, as for an `ALTER` or `INSERT`. It has no default: the Toolbox
  doesn't read the text, so it can't tell.
- **`example_database.send` is now `example_database.query`**, which answers SELECT, DESCRIBE
  and SHOW PARTITIONS as `send` did; a `SET` goes to `example_database.execute`, which stands
  in for your execute, printing the first line of the Hive it is given and changing nothing,
  since the Example database is never written to.
- **A table's Partitions are its own: no column is a day to the Toolbox.** In each Table
  reference, `date_partition="dt"` becomes `partitioned_by=["dt"]`, a table partitioned by more
  columns lists them all in Hive's order, such as `partitioned_by=["region", "dt"]`, and
  `date_partition=None` goes. `date_format=` goes too: a date is compared as it is written, and
  a date the Toolbox writes is yyyy-MM-dd. `partitioned_by=` no longer needs `location=`, so a
  table someone else owns lists its Partitions too. `Table(...)` refuses `date_partition=` and
  `date_format=`, saying what to write. Its arguments after `columns` are named only.
- **A read of a partitioned table filters at least one of its partition columns**, with
  `equals`, `between`, `is_in`, `last_n_days` or a comparison, or says
  `FROM(t, reads_all_partitions=True)`. It needn't bound a date at both ends any more, and a
  table that isn't partitioned is never limited. `set_load_limits(dates=...)` is gone.
- **A write fills the Partitions its rows hold.** `INSERT_OVERWRITE(t)` and `INSERT_INTO(t)`
  into a partitioned table write `PARTITION(<its columns>)`, filled from each row's values,
  so its SELECT lists them; `partition={"region": "EU"}` names the first ones as values, which
  the SELECT then leaves out. A write that fills a partition column from its rows needs Hive's
  dynamic partitioning, which 6.x's one-day writes didn't: send
  `run(hive_settings("dynamic_partitions"), execute=execute)` first, as `show_hive` prints
  ahead of such a write and `project.run_tables` does for you, or name every partition column
  in `partition={...}`. A write may read from any table. `by_day` is gone, and so are the
  Guards that kept a write to one day: to write some Partitions at a time, loop over the
  values yourself, with `partition={...}` or a WHERE that picks them.
- **A write into a table someone else owns is refused**, as ADR 0007 says: `INSERT_OVERWRITE(t)`
  and `INSERT_INTO(t)` take only your Saved tables, those with `location=`, where 6.x let
  through a write into a table with a day and no `location=`. Give each table you write a
  `location=` of its own folder.
- **Not every table has a Key.** A Key no longer drops its day: it names one row of the table.
  A table with no Key is written unchecked. `check_key(t, query=query, where=...)` checks the
  rows `where=` picks, or, with `reads_all_partitions=True`, every Partition; it no longer reads
  the newest day by itself.
- **`write_day(day)` becomes `write()`, and `project.run_tables()` takes no day.** In each Table
  notebook's logic cell, rename `write_day(day)` to `write()`, with the value it needs, if
  any, as a constant in that cell. `run_tables(query=query, execute=execute)` runs each table's
  `write()`.
- **`location=` is the table's own folder, as written.** The Toolbox adds nothing to it, so a
  reference that said `location="/data/your_team/tables"` for `mart.daily_runs` now says
  `location="/data/your_team/tables/mart/daily_runs"`, where 6.x put it, or the folder you
  choose. It needn't start with `/`, so `${hivevar:root}/mart.db/daily_runs` is fine: send its
  `SET` first, with `hive_settings`, and `check_table_reference` notes such a table's folder
  rather than comparing it. Two Saved tables still can't share a folder.
- **Upkeep and the admin module.** `admin.drop_days(t, before=...)` becomes
  `admin.drop_partitions(t, where=less_than(t.dt, "2025-10-01"))`, from conditions on its
  partition columns. `compute_statistics(t, day)` becomes `compute_statistics(t, partition={...})`,
  or every Partition when it is left out. `repair_partitions` works on any partitioned table,
  and `admin.move_to_own_folder` copies a table whole.
- **`first_look(t)` reads 20 rows from any Partition**, where it read 20 of yesterday's: it
  has no WHERE, and reads a partitioned table with `reads_all_partitions=True`, since Hive stops
  reading at the 20th row.
- **The Reference sheet's `date_partition` column is now `partition`**, "yes" for each column
  the table is partitioned by.
- **Each Database has a file of its own in `references/`, so `from references import ops`
  gives `ops.jobs`, and `ops.jobs.job_id` its column**, with tab completion at each dot. To
  write them in a Project from 6.x, run `project.refresh_reference_sheet()` once, from
  `admin/refresh_reference_sheet.ipynb`; from then on `add_references`, `new_table`,
  `register`, `remove_reference` and `refresh_reference_sheet` write them again from your Table
  references, so never edit one. A Table reference still to fill in joins its Database's file
  once it is filled in and the sheet refreshed. A Database whose name Python can't import,
  such as `class`, gets no file, and the report says how to import its tables instead. Your
  `from references.ops__jobs import jobs` lines keep working.
- **A table's text is its Hive, as FROM writes it**: `str(jobs)` and `f"{jobs}"` give
  `ops.jobs AS jobs`, where they gave `Table('ops.jobs', columns: ...)`, so
  `f"SELECT {jobs.job_id} FROM {jobs}"` is Hive `unchecked_hive` can send. A column's text
  stays `jobs.job_id`, and both now take a format spec, as `f"{jobs.job_id:>20}"`, as a str
  does. A table on a cell's last line still shows as `Table('ops.jobs', columns: ...)`;
  `print(jobs)` prints its Hive text.
- **Two Table notebook Templates are left: `saved_table` and `quality_checks`.**
  `daily_table`, `incremental_load`, `weekly_rollup` and `as_of_lookup` are gone, and
  `project.new_table(...)` makes a notebook from `saved_table` unless `template=` names
  another. `saved_table` defines `create`, `rows`, `preview` and `write`, takes no day, and
  writes a table partitioned however its Table reference says, or not at all; `READS`, a
  condition at the top of its logic cell, picks the rows `write()` reads. `quality_checks`
  checks the rows its `READS` picks, so its `repeated_keys()` and `null_counts()` take no days.
  A Project's own copies in `admin/templates/` stay as they are until you delete them, and
  `new_table` still makes notebooks from them: delete the four that are gone. To get the new
  ones, run `project.start()` again in your Project: it adds only the Templates and admin
  notebooks, and anything else of what it makes, that the Project is missing, and writes over
  nothing. `new_table` with no `template=` looks for
  `saved_table.py` there, and refuses, naming the Templates it found, until it is. Notebooks
  already made from the old Templates keep working.
- **The `saved_table_reference` and `building_block` Templates hold no day either**, and each
  Template's first lines list its placeholders. The Saved table's Table reference starts
  `partitioned_by=[]` and `key=None`, for you to fill in; the Building block takes `reads`, a
  condition, in place of a first and last day.
- **The Example database has nine tables**: `ops.region_budgets`, each job's budget for a
  day's cost, partitioned by region alone, and `ops.team_notes`, the notes each team wrote,
  not partitioned and with no Key, join the seven. Nothing in your files changes.
- **The Example projects are made from the new Templates**: the starter one builds four Saved
  tables, among them the new `mart.alerts_per_severity`, which is the `saved_table` Template
  filled in and nothing else; the intermediate one builds six, among them one partitioned by
  region and one with no partitions and no Key.
  Three of their Building blocks are renamed: `runs_per_job_day`, `costs_per_job_day` and
  `events_per_job_day` are now `runs_per_job`, `costs_per_job` and `events_per_job`.
  Their Building blocks are made by `project.new_block`, as their Admin logs show:
  `runs_per_job` in the starter one, and `costs_per_job`, `days_rewritten`, `events_per_job`
  and `owner_on_day` in the intermediate one.
- **Your Building blocks join the registry.** `project.check()` now reports each file in
  `building_blocks/` that the registry doesn't list, so each one you wrote by hand before 7.0
  is reported: adopt it with `project.register("runs_per_job")`, given its name, as
  `admin/check_project.ipynb`'s last cell shows. `register` leaves the file as it is.
  `project.new_block` can't adopt one: it refuses a name already taken, so as never to write
  over your file. `check()` now gives the call that mends each thing it reports, one to a line,
  such as `references/ops__jobs.py: project.register("ops.jobs")`.
- **`project.start()`, run again in a Project, adds what the Project lacks** of what `start()`
  makes, such as an admin notebook or a Template a newer Toolbox ships, and writes over nothing.
  A Project still holding `send.py` gets no `warehouse.py` from it, but a line saying to write
  one by hand, as the `send.py` bullet above says.
- **Two new admin notebooks, `new_block.ipynb` and `check_references.ipynb`.** `project.start()`
  writes them into a new Project's `admin/`. For yours, run `project.start()` again in your
  Project, which adds only what the Project is missing, and writes over nothing.
  `new_block` makes a Building block from your own `admin/templates/building_block.py`, 6.x's
  among them, filling in its `<BLOCK>` and `<BLOCK_NAME>`.

### New

- **The how-tos are one story, then a menu: 26 where there were 41.** The README's eight
  steps are the eight Getting started how-tos, in order, each going on from the Project the one
  before left, through one Project, much like the Starter Example project: Start a Project, Add
  your tables' references, Build and run a first Statement, Count, join and stay safe, Share
  Building blocks, Save a table, Follow Lineage, and Keep the Project in order. The 18 Intermediate
  how-tos are a menu, each starting from the Intermediate Example project. How-tos that
  covered the same job are one now, and each job is done one way.
- **The README holds a map of every file of a Project**: its path, the Project action that
  makes it, and what you fill in. You make three things by hand: the Project's folder, the copy
  of `sqlglot_composer` in it, and the notebook you run `start()` from.
- **The chain of types is shown first**, in the README and atop the how-to page: a Table
  reference gives a Table, its attribute a Column, a test a Condition, the clause functions
  Clauses, `statement(...)` a Statement, `to_hive(...)` the Hive as text and `run(...)` a
  DataFrame. Each how-to labels the type of each value its steps make, as `# -> Statement`.
- **A how-to shows a file you edit as it is after the edit**, under a heading naming its path,
  where it changed files with code before. A how-to is named by its title, never by a number.
- **Every public name's help opens with an example call**, right after its first line. Where
  the Toolbox refuses an argument a function doesn't take, such as the `send=` 7.0 replaced, its
  message lists the arguments the function does take; elsewhere Python's own TypeError names the
  one it didn't expect.

- **`project.new_block("runs_per_job")` makes a Building block**: it writes
  `building_blocks/runs_per_job.py` from your Project's `admin/templates/building_block.py`,
  with its name filled in, registers it and logs it, as `new_table` does for a Table folder.
  It refuses a name already taken, by a file or by the registry, and a name Python can't
  import. `project.remove_block("runs_per_job")` archives one into `admin/removed/`, as
  `remove_table` does, and refuses while a Table notebook or another Building block imports
  it. Both run from `admin/new_block.ipynb`. Nothing in a Project is made by hand now but its
  folder and the copy of `sqlglot_composer` in it: a Project action makes every other file,
  for you to fill in.
- **`admin/check_references.ipynb` checks every Table reference against its table**: it
  refreshes the Reference sheet, then, for each table it lists, prints what
  `check_table_reference(..., query=query)` found and, for a table with a Key that isn't
  partitioned, what `check_key` found. A partitioned table's Key isn't checked there, since
  that reads every Partition: it prints the `check_key(..., where=...)` call to run in the
  notebook's last cell, which also checks a Saved table's storage, its folder and file format,
  on its own Table reference.

- **A Python step declares a change you make in pandas**, so Lineage shows where it lives:
  pull the rows with a Statement, change them with a function of yours, save them with your
  own call, then `python_step(add_margin, reads=[sales.price, sales.cost], writes=margins)`.
  It sends nothing, and the Toolbox never moves its data. `export_lineage` draws it as one
  box, from the columns it read to the table it wrote, with a section naming the function, its
  file from your Project's folder and its first line, such as "changed in Python by
  `building_blocks/margins.py:add_margin`, line 12"; a function defined in a Table notebook's
  logic cell is named by that notebook, and one in a cell you run by its notebook, when
  JupyterLab tells the Toolbox its name. A lambda, or anything that isn't a function written
  with def, is refused. `run` refuses the step, `show_hive` prints comment lines saying what it is, and a
  Table notebook's `write()` may give it beside its Statements: `project.run_tables` puts it
  in order and passes over it. `PythonStep` is the name a type hint uses. The how-to "Declare a
  change made in Python" walks through one.

## 6.1

Nothing to change in your notebooks or files: copy the `sqlglot_composer` folder in over 6.0's.

- **`Statement`, `Clause`, `Column`, `Named`, `Condition`, `Ordering`, `Window`, `Subtotals`,
  `Verdict`, `SessionSettings` and `UncheckedStatement` are public names**, so a function of
  yours can say in a type hint what it takes and gives back: `def failed_runs(first_day: str,
  last_day: str) -> Statement:`. Import them as any other name, `from sqlglot_composer import
  Statement`. Make each as before, with the function that gives it back, such as
  `statement(...)` for a Statement or `AS(...)` for a Named, never by calling the name itself:
  `help()` on each name says which.
- **Every function says in a type hint what it takes and gives back.** `help(FROM)` now
  starts `FROM(table: 'Table', reads_all_partitions: 'bool' = False) -> 'Clause'`: each hint is
  shown in quotes, and a name in it that isn't public, such as `ProjectReport` from the
  project module's functions, is only the name of what that function gives. The Templates
  `project.new_table` writes from, the how-tos, the Example gallery and the Example projects
  are hinted the same way, with public names only. A notebook made from a 6.0 Template still
  works as it is.
- **`project.run_tables` refuses a `write_day` that gives something it can't put in order**,
  such as Session settings or an empty list, with a message naming the table and what its
  `write_day` gave, before anything is sent. Session settings stopped with Python's
  AttributeError before, and an empty list skipped the table without a word.

## 6.0

6.0 is sqlglot Composer alone, tested on Python 3.12, pandas 3 and numpy 2.5.

### To update from 5.x

- **The README is a tutorial**: eight steps, from installing the Toolbox and starting a Project
  to keeping it in order, each pointing to the how-tos that walk through it. What it said about
  one version, such as updating from 4.x or 3.x, is in these notes, under that version's "To
  update".
- **The Toolbox is one folder, `sqlglot_composer`.** Delete both old folders, `composer_core`
  and `sqlglot_composer`, copy in the new `sqlglot_composer`, and restart the kernel. Imports
  `from sqlglot_composer import ...` stay as they are; one that named `composer_core`, such as
  `from composer_core.refusals import GuardRefused`, becomes `from sqlglot_composer import
  GuardRefused`. A traceback names a Toolbox error by its new home, such as
  `sqlglot_composer.refusals.GuardRefused`, where it said `composer_core.refusals.GuardRefused`.
  These change notes, `CHANGES.md`, are now at the top of the download, beside the README, and
  the Example projects sit in `example_projects/` itself, not in a folder named
  `sqlglot_composer` inside it.
- **Spark Composer is dropped.** If you used it: install sqlglot (`pip install -r
  requirements.txt`), delete the `spark_composer` and `composer_core` folders, copy in
  `sqlglot_composer`, change each `from spark_composer import` to `from
  sqlglot_composer import`, and restart the kernel.
- **The Toolbox writes Hive, and says nothing of Spark.** The README's "If your send runs the
  Hive on Spark" is gone, and so are the Toolbox's two refusals made only for Spark: of a send
  that gives back a Spark DataFrame, which is now refused as any send that gives back something
  other than a pandas DataFrame, and of a Saved table's `properties=` naming `comment`, `owner`,
  `provider`, `location` or `is_managed_location`. If a warehouse of yours runs the Hive on
  Spark, ask whoever looks after it where Spark reads Hive its own way.
- **`requirements.txt` is one list, pinned for Python 3.12**: pandas 3.0.6, numpy 2.5.4 and
  sqlglot 30.23.0, with what they need in turn, and pytz, which pandas 3 no longer needs but is
  kept for code of yours that imports it. On Python 3.11, change numpy's line to
  `numpy==2.4.6`, as the README's Install says. The Toolbox itself still runs on Python 3.11 or
  newer.
- **pandas 3 shows a missing text value as NaN**, where pandas 2 showed None: a run's result
  with a NULL in a text column reads NaN there. Test for it with `isna()`, never `== None`.
- **`write_table_reference` names its file for the database and the table**, such as
  `ops__job_runs.py` for `ops.job_runs`, so `from ops__job_runs import job_runs` imports it;
  `folder="references"` writes it into that folder. A column's DESCRIBE comment now goes in
  `Table`'s new `descriptions={...}`, not a `#` comment, and an Aliases heading below the Table
  reference shows how to add your own names for its columns and conditions. A table named
  like a Python word, such as class, still gets t_ in front of its variable, but a table named
  like a module, such as calendar, no longer does, since its file's name starts with its
  database. A name with no database, such as `"jobs"`, is refused: write `"ops.jobs"`. Files
  written before 6.0 keep their names: nothing to change.
- **The Templates ship inside the Toolbox**, in `sqlglot_composer/project_templates.py`, and
  the download's `templates/` folder is gone. `project.start()` copies them into a Project's
  `admin/templates/`: five Table notebook Templates (`daily_table`, `incremental_load`,
  `weekly_rollup`, `as_of_lookup`, `quality_checks`), the Saved table's Table reference, and a
  Building block. 5.x's Templates you copied stay yours, as they are. Of 5.x's,
  `notebook_start` and `keep_table_references_true` are how-to steps now; `daily_pipeline`
  and `incremental_pipeline` give way to `project.run_tables`; `saved_table` and
  `per_group_statement` to the Table notebook Templates; `settings_driven` and the
  intermediate `building_blocks` and `quality_statements` to `quality_checks` and
  `building_block`.
- **The how-tos start with a Project.** How-to 1 is "Start a Project" and how-to 2 "Add your
  tables' references", in place of "Start a notebook" and "Import a table's column names
  programmatically", so a link to `how_to.html#start_a_notebook` or `#import_column_names`
  now lands at the top of the page: link to `#start_a_project` or
  `#add_your_tables_references`. Three are new: "Add a Saved table", "Lineage across your
  tables" and "The Reference sheet". The Getting started how-tos are now 1 to 21, and the
  Intermediate ones 22 to 40, each moved along by as many as came before it; a how-to's link,
  by its name, is unchanged. The others name a Project's folders, `references/` and
  `building_blocks/`, where they named files beside your notebook.
- **The Example gallery reads as a Project does.** A Worked example imports its Table
  reference from `references/`, named for its database and table, as
  `from references.mart__runs_to_review import runs_to_review`, where it named
  `table_references/runs_to_review.py`; each script is named by its file alone.
- **The Example projects are Projects**: `admin/`, `references/`, `building_blocks/`, a
  Table folder per Saved table with its notebook and its lineage, and `send.py`, made by the
  `project` module's Project actions and filled in by hand. The starter project builds three
  Saved tables; the intermediate one four, one from each of the other Table notebook
  Templates. Their `table_references/`, `statements/` and `run_pipeline.py` are gone: a
  Table notebook holds its table's Statements, and `admin/run_tables.ipynb` runs them in
  order. Copy `sqlglot_composer` into a project's folder to open its notebooks.
- **New: the `project` module**, imported by name, as `from sqlglot_composer import project`.
  `project.start()`, run once from a notebook in a folder beside `sqlglot_composer`, lays out a
  Project: `admin/` (a notebook per Project action, the Templates, a registry and the Admin
  log), `references/`, `building_blocks/`, `tables/` and `send.py`, your send written once.
  `project.new_table("mart.daily_job_runs")` makes a Table folder, with a notebook made from a
  Template and a `lineage/` folder, and the table's Table reference to fill in;
  `project.add_references([...], send=send)` writes many tables' Table references at once,
  skipping any already there or that DESCRIBE can't read, and naming each skipped at the end;
  `project.refresh_reference_sheet()` writes `references/reference_sheet.csv`, a row per
  column of every Table reference, with its Aliases (a condition on the column shown as
  "failed (a condition)") and description;
  `project.load("mart.daily_job_runs")` gives a Table notebook's logic, its functions such as
  `write_day`, from anywhere in the Project. `project.run_tables(day, send=send)` writes a day
  of every table, each before the tables that read it; with no `send`, it prints each Hive and
  sends nothing. `remove_table` and `remove_reference` move what they remove into
  `admin/removed/`, deleting nothing; `register` adopts what you made by hand, and `check()`
  reports what the registry doesn't know. Inside a Project, Admin statements log to
  `admin/admin_log.md` too, wherever the notebook that runs them is, and `export_lineage` of
  writes that all fill one Saved table with a Table folder, or, run from a Table folder's
  notebook, of writes that fill its table among others, puts its files in that folder's
  `lineage/`, named by the time and the table, so each run adds to the table's past Lineage.
  Nothing to change in your notebooks: a folder that isn't a Project works as before.

## 5.1

Nothing to change in your notebooks or files: copy the two folders in over 5.0's.

- **`requirements.txt`, at the top of the download, lists what the Toolbox needs** beyond
  Python's standard library: every package pinned to the version it is tested on, with the
  packages pandas and pyspark need in turn. It has a section for both Editions and one for each
  Edition: delete the section of the Edition you don't use, then `pip install -r
  requirements.txt`. Its pins are for Python 3.11; the README's Install says what to do on a
  newer Python, or where your notebook already has pandas or pyspark.
- **Spark Composer supports pyspark up to 4.2**: 3.5.0 or newer, below 4.3, where it was below
  4.1, and it is tested on pyspark 4.2.0.
- **A column or table named collations, current_path or current_schema is written in
  backticks**, in both Editions: Spark 4.2 reserves those words, and both Editions write the same
  Hive.
- **hive_function knows Spark 4.2's new aggregates**, such as approx_top_k, as functions that
  turn many rows into one, so a SELECT with one beside a plain column needs GROUP_BY, as with
  sum_of.
- **sqlglot Composer is tested on sqlglot 30.23.0**, still within 25.24.2 or newer, below 31.
  That sqlglot writes a few characters of a value (NUL and SUB) differently, so both Editions now
  write a value's characters by one table of their own: your Hive is what 5.0 wrote on sqlglot
  30.19.0, whichever sqlglot you have.

## 5.0

5.0 fills in the SQL the Toolbox left out: Keys checked before each write, how your Saved tables
are stored, Session settings, Hive written by hand, an admin module for changing your own Saved
tables, more joins, Windows, Stacks and subtotals, and the Statements that keep reads fast. It
refuses some writes 4.x let through, so read To update first.

### To update from 4.x

Copy both folders in as 4.x's README said, then change these in your notebooks and
files. Each is listed again, with more, under New or Refused now below.

- **A write into a Saved table whose Table reference declares a Key is refused unless the
  Toolbox can see that each row it writes has a Key of its own.** Hive never checks a Key, so
  before 5.0 two rows with the same Key were saved without a word. A write 4.1 let through may
  be refused now: its message says why its rows may repeat a Key, such as which join repeats
  them.
  Fix the write, or, when the rows are one per Key for a reason the Toolbox can't see, write
  `INSERT_OVERWRITE(t, unproven_key=True)` or `INSERT_INTO(t, unproven_key=True)`. The how-to
  "Keys, checked before each write" shows each.
- **Give each of your Saved tables' Table references a `location=`**, the folder your Saved
  tables go in, such as `location="/data/your_team/tables"`. create_table now refuses a Table
  reference without one, and writes `CREATE EXTERNAL TABLE ... LOCATION '<folder>/<database>/<table>'`:
  every Saved table is an external table in a folder of its own, which the Toolbox adds to
  `location=`. A table you only read needs none. A table create_table made before 5.0 is a
  managed table, in a folder the warehouse chose, and a table made by hand may share a folder
  with another: check_table_reference(t, send=...) now reports both, and
  admin.move_to_own_folder(t, send=...) copies such a table's days into a new table, which
  create_table makes at its own folder. Writes don't need `location=`: until it is moved,
  writing it works as in 4.x.
- **`drop_table` moved into the admin module.** `from sqlglot_composer import *` no longer
  brings it. Add `from sqlglot_composer import admin` below your star import, and write
  `admin.drop_table(t)` where you wrote `drop_table(t)`; a line that imports `drop_table` by
  name now stops with an ImportError. It now refuses a table that isn't one of your Saved
  tables, a Table reference with no `location=`, and each `run` of it adds an entry to the
  Admin log, `admin_log.md` beside your notebook.
- **The star import brings 26 new names**: `ANTI_JOIN`, `EXCEPT`, `FULL_JOIN`, `INTERSECT`,
  `RIGHT_JOIN`, `SEMI_JOIN`, `UNION`, `UNION_ALL`, `compute_statistics`, `cube`, `dense_rank`,
  `explain`, `first_value`, `grouping_sets`, `hive_settings`, `is_total`, `lag`, `last_value`,
  `lead`, `ntile`, `rank`, `repair_partitions`, `rollup`, `set_admin_log`, `unchecked_hive`
  and `window`. A variable of your own with one of these names, set before the star import,
  is replaced by the Toolbox's: give it another name.

### New

**Keys**

- **create_table writes a Table reference's Key into the table** in sqlglot Composer, as
  `PRIMARY KEY (...) DISABLE NOVALIDATE`, which Hive keeps for whoever reads the table and
  never checks. Spark refuses a PRIMARY KEY, so Spark Composer leaves it out. Either way, the
  Toolbox checks the Key before each write (To update, above).
- **A Derived table's Key reaches further**: through a join that matches its joined table's
  whole Key, through a row_number(...) kept at 1, and past a column whose value another
  column already fixes, as a run's run_id fixes its job_id. JOIN's repeated-rows Warning asks
  for `many_matches=` less often, and when a Derived table has no Key it says where its
  Statement lost one.
- **Lineage shows Keys**: each column that is part of a Key is marked "in the Key" in the
  chart, and the report lists each step's Key, or where it lost one, and whether a write's Key
  holds.

**How a Saved table is stored**

- **A Saved table's Table reference says how it is stored**, and create_table writes it:
  `location=` (above), `purge=True` (dropping it deletes its files too), `properties={...}`
  (other table properties), `stored_as="ORC"` or `"PARQUET"`, `compression=`,
  `partitioned_by=[...]` (Partitions inside each day, filled from each write's rows), and
  `bucketed_by=[...]` with `buckets=` and `sorted_by=[...]` (Buckets, for big tables joined
  on those columns). help(Table) lists them, and the how-to "Choose how a Saved table is
  stored" walks through them, and why there are no indexes.
- **check_table_reference compares a Saved table's storage** with what DESCRIBE FORMATTED
  says: that it is external, its folder, purge, its file format and compression, its
  properties, its Partitions and its Buckets, each difference with the line to change.
- **A Saved table with no days can be written.** Give its Table reference
  `date_partition=None`, and `INSERT_OVERWRITE(t)` writes the whole table, replacing every row
  it holds, as `INSERT OVERWRITE TABLE t SELECT ...` with no PARTITION; `INSERT_INTO(t)` adds
  rows to it. Before 5.0, both refused such a table. The Statement may read several days of a
  table with days, its days bounded in WHERE as in any read, and every other check of a write
  still applies, its Key too. The table must be one of your Saved tables, with `location=`,
  since INSERT_OVERWRITE replaces all of it. by_day refuses such a write, which is sent whole, and so
  does a write that keeps one day in a step above. (`admin.drop_days` and `repair_partitions`
  refuse a table with no days, as before.) The how-to "Save a table" has a section on it.
- **show_hive prints the Session setting a write needs first**: a write into a table with
  `partitioned_by=` fills those Partitions from its rows, which needs Hive's dynamic
  partitioning, so its SET lines are printed ahead of it. run sends the write alone: send
  the setting first with `run(hive_settings("dynamic_partitions"), send=...)`.

**Session settings, Hive written by hand, and the Admin log**

- **Session settings: `hive_settings("name")` gives the `SET` lines of a named set**, for
  `run` to send before your Statements, one line at a time, as Hive takes them. Four sets come
  with the Toolbox, each documented with why: `"dynamic_partitions"`, `"map_joins"`,
  `"statistics_on_write"` and `"merge_small_files"`. Keep your own in a settings.py of yours as
  `HIVE_SETTINGS = {"nightly": {"hive.exec.parallel": True}}` and pass them:
  `hive_settings("nightly", sets=HIVE_SETTINGS)`. They hold only while your send keeps one
  session across its calls. `show_hive` prints them, and `export_lineage`, passed them with
  your Statements, writes them at the foot of both its files.
- **`unchecked_hive("...")` runs Hive you write by hand**, for the one statement you need now
  that no clause function writes yet. No Guard, Warning or Load limit looks inside it.
  `show_hive` marks it, `export_lineage` draws it as one step it can't see inside, linked to
  the tables its text names, and text that starts `DROP`, `ALTER` or `TRUNCATE` gets a note
  naming the admin function that does the same job with its checks, where one does.
- **The Admin log.** Each `run` of an Unchecked statement or an Admin statement adds an
  entry to `admin_log.md`, beside the script or notebook that runs it: when, the call, the
  Hive sent, the script and its git commit, and whether it worked. The Toolbox only ever adds
  to it. To keep it elsewhere, keep its path in a settings.py of your own as `ADMIN_LOG`, and
  call `set_admin_log(ADMIN_LOG)` at the top of each notebook or pipeline.

**The admin module**

- **`from sqlglot_composer import admin`** gives the changes to your own Saved tables, written
  and checked for you. The star import leaves it out, so a notebook that changes a table says
  so. `admin.drop_table(t)`; `admin.drop_days(t, before=...)`, which drops a Saved table's
  days before a given day, the job TRUNCATE can't do on an external table;
  `admin.add_columns(t, send=...)`, which adds the columns its Table reference lists and the
  table lacks; `admin.set_properties(t)`, which sets purge, compression and properties as its
  Table reference gives them; and `admin.move_to_own_folder(t, send=...)`, the steps that move
  a Saved table to its own folder: a copy made there, each day copied, the rows compared, the
  old table dropped and the copy given its name. Each makes an ordinary Statement, which `run`
  sends and logs in the Admin log (the move gives a list of them, to run one at a time, in
  order), and `show_hive` prints what it
  changes, what can't be undone and what to check first before its Hive. Each refuses a table
  that isn't one of your Saved tables. The how-to "Move a Saved table to its own folder" walks
  a table out of a folder it shares.

**Joins**

- **Three more joins.** `SEMI_JOIN(t, ON=...)` keeps each row that has a match in t, once,
  written `LEFT SEMI JOIN`; `ANTI_JOIN(t, ON=...)` keeps each row that has none, written as a
  `LEFT JOIN` with a `WHERE` that keeps the rows whose matched column is NULL, since Hive 3 has
  no anti join. Neither repeats rows, so both keep the reading table's Key and give no
  repeated-rows Warning, and only their `ON=` may read t's columns. `FULL_JOIN(t, ON=...)`
  pairs the rows that match and keeps the rows of each side that have none, to compare two
  records of the same things. A `WHERE` on either side, other than `is_null(...)`, is refused
  (opt-out `FULL_JOIN(t, ON=..., keeps_only_matches=True)`), since it would throw away the rows the join keeps; bound
  each side's days in a Derived table of its own instead. Its rows have no Key until a
  GROUP_BY gives them one. `RIGHT_JOIN` is refused, saying to swap the tables and write
  `LEFT_JOIN`. Lineage names each join's `ON=` with what it keeps. The how-to "Semi-, anti-
  and full joins" walks through them.
- **`broadcast=True` on JOIN, LEFT_JOIN, SEMI_JOIN and ANTI_JOIN** asks for a map join: the
  joined table is copied to every worker, written as Hive's `/*+ MAPJOIN(t) */` hint. Hive
  heeds the hint once the Session setting "map_joins" is sent, which sets
  `hive.ignore.mapjoin.hint=false`. That setting also lets Hive make map joins by itself.
  Spark always heeds the hint.
- The Example database has a seventh table, `ops.scheduler_runs`: the scheduler's own record
  of the runs it started on 2026-09-23 and 2026-09-24, which lacks run 99 and holds a run 100
  that job_runs lacks, for FULL_JOIN to find. sqlglot Composer's Example database can't run a
  `LEFT SEMI JOIN`, and says so.

**Windows**

- **`window(PARTITION_BY=..., ORDER_BY=..., rows=(-6, 0))`** names the rows a calculation looks
  across for each row. Pass it as `over=` to `sum_of`, `average_of`, `count_rows`, `min_of`
  and `max_of` for a running total, a moving average or a group's total beside each row; and
  to the new `rank`, `dense_rank`, `ntile`, `lag`, `lead`, `first_value` and `last_value`,
  which always take one. `row_number(over=window(...))` numbers rows the same as
  `row_number(PARTITION_BY=..., ORDER_BY=...)`, which still works. A Window keeps every row,
  so a Statement's Key stays what it was. A value worked out over a Window doesn't add up
  again: sum_of refuses it unless you pass `adds_up=True`. Lineage lists each Window's groups
  and order under "Rows that count". The how-to once called "Finish in pandas", now "Look
  across rows, then finish in pandas", works out lag, rank and a rolling sum this way. sqlglot
  Composer's Example database can't run a Window; Spark Composer's can.
- **A write whose Window looks back may read earlier days and write one day**: read the day and
  the days before it in a Derived table that keeps the day column, and keep only the day
  written in the Statement that writes, with `WHERE(equals(the_derived_table.dt, day))`. The
  Toolbox writes the day that Statement keeps. Only a write with a Window may do this: any
  other write that reads several days is refused, as in 4.x.

**Stacks and subtotals**

- **Stacks: `UNION_ALL`, `UNION`, `INTERSECT` and `EXCEPT` put whole Statements' rows
  together**, one Statement after another, their columns matched by name, so a column is never
  stacked under one of another name. A Statement that lacks a column, or returns it as
  another kind of value, is refused, with the column named. A Stack is a Statement: run,
  show_hive and derived(...) take it, and by_day splits each Statement it stacks (a `UNION`,
  `INTERSECT` or `EXCEPT` only when each Statement returns the day). `UNION`, `INTERSECT` and
  `EXCEPT` keep each different row once, so their rows have a Key; `UNION_ALL` keeps every
  row, so its rows have none. Lineage feeds each column of a `UNION_ALL` or `UNION` from every
  Statement, and each of an `INTERSECT` or `EXCEPT` from its first, the others deciding which
  of its rows are kept. The how-to "Reconcile two tables" runs `EXCEPT` both ways.
- **Subtotals: `GROUP_BY(rollup(...))`, `cube(...)` and `grouping_sets(...)`** add subtotal
  rows to the groups' rows, written as Hive's `GROUPING SETS`, and `is_total(column)` tells a
  subtotal row from a row whose column is really NULL. The Toolbox refuses to write subtotals
  into a Saved table, as their rows repeat the rows they total: write the plain GROUP_BY, and
  add the subtotals when you read it. sqlglot Composer's Example database can't make subtotals
  and says so; Spark Composer's can. The how-to "Subtotals and grand totals" walks through
  them.

**Keeping reads and joins fast**

- **Three Statements that keep reads and joins fast**, each safe to send again:
  - `repair_partitions(t)` writes `MSCK REPAIR TABLE`, which adds to the warehouse's list of
    a Saved table's days each day folder it finds that the list lacks, as after creating a
    table again where its old files stayed.
  - `compute_statistics(t, day)` writes `ANALYZE TABLE ... PARTITION(...) COMPUTE
    STATISTICS`, which counts a day's rows for Hive to plan joins from; `columns=True`, or a
    list of columns, counts columns too (`FOR COLUMNS ...`).
  - `explain(s)` writes `EXPLAIN` before a Statement's Hive, and `run` gives back Hive's plan
    for it as text.

  The first two take only your own Saved tables, Table references with `location=`. The
  how-to "Keep reads and joins fast" puts them beside Partitions, file sizes, Buckets and the
  Session settings `"map_joins"`, `"statistics_on_write"` and `"merge_small_files"`.
  help(create_table) now says that `create_table(t, may_exist=True)` is safe to send again
  too.
- Spark Composer's Example database answers an `EXPLAIN` of a query with Spark's plan;
  sqlglot Composer's says its small executor has none to give. Both answer a `SET` line, as
  Spark does, with the setting and its value.

### Refused now

- **A write into a Saved table with a Key the Toolbox can't see each row keeps**: see To
  update, above. The Toolbox sees it from a GROUP_BY over the Key's columns, a
  SELECT_DISTINCT, a row_number(...) kept at 1 for each Key in a Derived table, or a FROM
  table whose own Key gives one row per Key written, when each join matches its joined table's
  whole Key. The day written counts as one value, so a Key such as `key=["job_id", "dt"]` needs one
  row for each job_id.
- **create_table refuses a Table reference with no `location=`**, and **each admin function
  refuses a table that isn't one of your Saved tables**, a Table reference with no
  `location=`, such as a table another team fills: `admin.drop_table`, which as `drop_table`
  took any Table reference, included. See To update, above.
- Table(...) refuses storage options on a table with no `location=`, a `location=` that isn't
  a whole path from the top folder, such as `/data/your_team/tables`, or already ends with the
  table's own folder, two Saved tables whose folders
  are one or sit one inside the other, and any option create_table couldn't write.
- **by_day refuses a Statement whose Window looks across days**: one whose `PARTITION_BY=`
  leaves out the day, such as each job's `lag(...)`: split by day, each day's Statement would
  stop at its own day's edge. In 4.x a `row_number(...)` there was refused as grouping across
  days; the message now says how the Window would be cut off, and how to write one day that
  reads the earlier days it needs.
- `hive_function("lag", ...)`, and `"lead"`, `"rank"`, `"dense_rank"`, `"ntile"` and
  `"row_number"`, are refused as before, and the message now names the Toolbox's own function,
  such as `lag(column, over=window(...))`, where it gave a pandas line.

### The license

- **The Toolbox, its Example projects and its Templates are under the MIT No Attribution
  license** (`LICENSE`, at the top of the download): use, change, share or sell them, privately
  or commercially, with no need to name where they came from, so you needn't copy `LICENSE`
  along with the folders. Before, the download had no license at all. Nothing to change in
  your notebooks or files.
## 4.1

Nothing to change in your notebooks or files: copy the two folders in over 4.0's.

- **Spark Composer's Example database can't reach anything off your computer.** The Spark it
  starts for its made-up tables runs in a Python of its own, which now refuses any connection,
  or lookup of a name, that would leave this computer, and stops with a RuntimeError naming
  what it refused, in that process's log. It still talks to your notebook's Python and to its
  own Java on 127.0.0.1, as before. Nothing changes in your own Python, where your send still
  reaches your warehouse, and sqlglot Composer is unchanged.
- **Every Python file and page in the download is checked for code that could reach a
  network** before it is exported: the Toolbox reaches nothing but your send, and the Example projects and Templates
  reach nothing at all.

## 4.0

### To update from 3.x

These are the same steps whether you have 3.0, 3.1 or 3.2.

- **The Toolbox is now two folders: `composer_core`, the Composer core, which holds the code
  both Editions share, and your Edition's own.** Before 4.0, each Edition was one folder you
  copied on its own. Copy both, each whole, side by side where your notebooks are. An
  Edition's folder imported without `composer_core` beside it stops, and says to copy it in.
  To update later, delete both folders and copy both in again from one download. These change
  notes moved too: they were in `sql_composer/CHANGES.md` and `spark_composer/CHANGES.md`, and
  are now in `composer_core/CHANGES.md`.
- **SQL Composer is now sqlglot Composer, in the folder `sqlglot_composer`.** Delete your
  `sql_composer` folder, and copy in `sqlglot_composer` and `composer_core`. Then, in your
  notebooks and scripts, change each `from sql_composer import` to
  `from sqlglot_composer import`, and each `sql_composer.VERSION` to
  `sqlglot_composer.VERSION`. That includes every Table reference file write_table_reference
  wrote for you: each has the line `from sql_composer import Table` below its docstring.
  Restart the kernel last.
- **With Spark Composer, your `from spark_composer import` lines stay as they are.** Delete
  your `spark_composer` folder, copy in the new one and `composer_core` beside it, and restart
  the kernel.
- **Import every name from your Edition's folder itself**, as the README says. The
  files inside it moved to `composer_core`, so a line such as
  `from sql_composer.refusals import GuardRefused` or `import spark_composer.example_database`
  now stops with a ModuleNotFoundError. Write `from sqlglot_composer import GuardRefused` or
  `from spark_composer import example_database` instead.
- **One Edition per Python, such as one notebook.** Before 4.0, the README advised using one
  Edition per notebook, but importing both in one Python worked. Now importing the second
  stops, and says to make every import line name the same Edition, then restart the kernel:
  the two share the code that builds your Statements, which writes the Hive for one Edition at
  a time.
- **A Guard's traceback names `composer_core.refusals.GuardRefused`**, since the Guards are
  in the Composer core. Before 4.0 it named the Edition's folder, as in
  `sql_composer.refusals.GuardRefused`. To catch it, import it from your Edition's folder, as
  before: `from sqlglot_composer import GuardRefused`.
- **Two new refusals can stop code that ran before 4.0**, each listed under Refused now below:
  run refuses a read whose send gives back something other than a pandas DataFrame, such as a
  list of rows, and a comparison of two tables' days written different ways is refused. If your
  send gives back a list of rows, end it with `return pd.DataFrame(rows)`.

### New

- **show_hive prints the Hive that runs, ready to paste into another program**, such as Hue,
  DBeaver or spark-sql, and returns it, so `text = show_hive(...)` keeps it. Each Statement's
  Hive is what to_hive gives and run sends, with a `;` at the end. Given several Statements, or
  a list such as by_day(...) gives, it heads each with its number and the name of its
  variable. It is the Toolbox's 64th name.
- **A how-to page, `how_to.html`, beside `examples.html` in each Edition's folder.** Open it in
  your browser. Each of its 30 how-tos walks through one job from start to finish, in steps you
  paste into one notebook, each run on the Example database. Getting started (1-18) goes from a
  first notebook to a daily pipeline and its Lineage. Intermediate (19-30) covers a table whose
  days are written like 20260911, or that is partitioned first by something other than its
  days; looking a value up as of a day; week and month totals; rows that come in late; a
  pipeline of Saved tables; sharing Building blocks; data-quality checks; Statements made from
  settings; hive_function; finishing in pandas; reviewing a change with Lineage; and testing
  your own Statements. As with `examples.html`, importing the folder stops if `how_to.html` is
  missing.
- **The Example database has three more tables**, `job_events`, `job_owners` and
  `region_costs`, with rows on 14 days, 2026-09-11 to 2026-09-24, so you can practise week
  totals, a job that moves to another team (report_build, on 2026-09-18), and a table
  partitioned by region, then by a day written like 20260911. Its refusal of a table it doesn't
  hold names all six.
- **The download holds Example projects and Templates**, in the folders `example_projects`
  and `templates`, each with a folder per Edition. They are for reading and copying from, and
  the Toolbox doesn't need them. An Example project is a folder laid out as a project at work
  should be: Table references, Building blocks, Statements, and a `run_pipeline.py` that runs
  them in order. There are two, `starter` and `intermediate`, which builds on it. A Template is
  the empty shape of one of your own scripts to copy and fill in, each placeholder listed in its
  docstring: a starter set and an intermediate set, with a README giving the order to use them
  in. Each file's first line says to copy it, then edit your copy.
- **The README has four new sections**: Update from 3.x, How-tos, Example projects and
  Templates. Its "Where the two Editions' Hive differs" now says what Spark's ANSI mode is.
- **write_table_reference's docstring says it looks for the Date partition in the first
  partition column only.** A table partitioned first by something else, such as region, gets
  `date_partition=None` and a TODO naming its partition columns, as it did in 3.2.

### Refused now

- **Comparing two tables' days written different ways is refused**, a new Guard with no
  opt-out. `equals(region_costs.dt, job_events.dt)`, where region_costs writes its days like
  20260925 and job_events like 2026-09-25, was built without a word and matched no rows: Hive
  compares days as text. Any comparison of the two is refused, in `ON=` or in `WHERE`, and so
  is one through a Derived table's column that passes a Date partition on unchanged. The
  message names both date_formats, and the fix points to the intermediate Example project,
  which saves one table's days written the other's way.
- **run refuses a send that gives back something other than a pandas DataFrame** for a read,
  such as the plain list of rows a query API gives, or None from a send with no `return`. The
  fix says to turn the rows into a DataFrame at the end of your send: on Spark,
  `spark.sql(hive).toPandas()`, and from a query API, `pd.DataFrame(rows)`, or
  `pd.DataFrame(rows, columns=names)` when each row is a tuple. Before, run gave back the list
  as it was. A write's send may still give back anything.
- **run, to_hive and show_hive refuse what isn't a Statement, in their own name.** For a
  Derived table, the fix wraps it in `statement(SELECT(all_columns(d)), FROM(d))`, and for a
  list, such as by_day(...) gives, it loops over its Statements.
- **A day written the wrong way is shown as the Table reference writes it**, using your own
  day where it can be read. A day written another table's way also offers that table's
  date_format.
- **A calculation's name in a comparison gets a clearer fix.** For `HAVING(at_least("runs",
  3))`, where "runs" is the name AS gave `count_rows()`, the fix says to write the calculation
  itself, since WHERE and HAVING are worked out before SELECT names anything.
- **A calculation GROUP_BY leaves out is named as itself.** For
  `AS(week_start(job_events.dt), "week")`, the fix is `GROUP_BY("week")`, not the column inside
  it.
- **The repeated-rows Warning on a table whose key holds its Date partition** says to match
  the day too, with `all_of`.
- **write_table_reference names the file it won't overwrite**, not its whole path, and its TODO
  for a table partitioned first by something else says "its last region value" and "name it in
  date_partition=", not "its newest region" and "name it".

### Fixed

- **A Warning always shows.** A RepeatedRowsWarning from a scope with no `__name__`, as some
  notebook tools and `exec` give, was dropped unseen, and under `python -c` it stopped with
  "'__main__' is not a built-in module".
- **export_lineage lists a LEFT_JOIN's conditions only under the columns read from its
  table.** A LEFT_JOIN keeps every row before it, so its own ON=, and what decided the joined
  table's rows (its WHERE, or the WHERE and JOIN of the Statement that wrote it), decide only
  the columns that come from it. Before 4.0 they were listed under every column's "Rows that
  count", in the Statement that joins and in every Statement downstream of the Saved table it
  writes, as if they had dropped rows. They are still listed under every column with
  many_matches=True, since each row can then count several times, and when another condition
  that can drop rows reads the joined table, as a `WHERE(is_null(...))` that keeps only the rows
  with no match does.
- **export_lineage lists a write's condition on a joined table's day with the day written.**
  A write that reads job_day for the day it writes and JOINs job_owners with
  `equals(job_owners.dt, job_day.dt)` in its ON= may also have
  `WHERE(equals(job_owners.dt, day))`. That condition only picks the day, as the day written
  does, so it is now listed only in the write's own section, beside the day written, not under
  the rows that count in the Statements that read the Saved table.
- **A join that compares a column with itself stops.** A JOIN or LEFT_JOIN whose ON= sets a
  column of the joined table equal to the same column of a table of the same name, as when one
  Statement reads one Building block twice, stops with a ValueError saying to give the second
  a name of its own. Before 4.0 it warned that the join "matches on nothing".
- **sqlglot Composer's Example database refuses a query it would answer wrong**: one that
  works out GROUP_BY or a count or a sum after a join, where sqlglot's executor, the small
  engine that runs sqlglot Composer's Example database, would read a joined table's column in
  place of a same-named column of a table before it (NULL after a LEFT_JOIN). It says "The Example database can't run this Hive" and how to rename the column.
  Spark Composer's Example database runs it right.

## 3.2

- **hive_function("date_sub", ...) goes back by the whole day count.** With sqlglot older than
  version 30, hive_function("date_sub", job_runs.dt, job_runs.duration_mins + 1) moved the day
  forward by duration_mins - 1, not back by duration_mins + 1: the Hive left the count
  unbracketed. The Edition that prints its own Hive always wrote it right.
- **The Example database reads a table's name whatever its case**, as Hive and Spark do:
  OPS.jobs is ops.jobs.
- **write_table_reference points to the other partition columns** when the first holds no day
  it can bound, as for a table partitioned by region, then dt.
- **LEFT_JOIN lets through a WHERE that keeps the rows with no match**, such as
  any_of(is_null(job_runs.run_id), equals(job_runs.status, "FAILED")): jobs that never ran, or
  whose run failed. Before, only a bare is_null was let through, and the fix offered, moving
  the condition into ON=, changed the answer.
- **A join still sees its key when ON= puts it inside a saved condition**: if ON=all_of(...)
  holds a Building block that has the equals(...) on the key, the join no longer warns with a
  RepeatedRowsWarning.
- **The Example database refuses a query it can't run the same way in both Editions**,
  saying what went wrong and the tables to choose from. In the Edition that writes its Hive
  with sqlglot, a column or table name spelt wrong gave sqlglot's own error, and some queries
  it couldn't run gave a garbled message ("... has no what this needs").
- **The Example database has tables only in ops**: DESCRIBE mart.jobs and SELECT ... FROM
  mart.jobs are refused for the table. Before, DESCRIBE described ops.jobs, and in the Edition
  that writes its Hive with sqlglot the SELECT blamed a column.
- **example_database.send takes only Hive text**: given a Statement, it says to use run(...)
  or to_hive(...), where it gave a raw Python error.
- **With too old a sqlglot, the Example database's refusal says which version to install.**
- **A Saved table with no days yet matches its Table reference.** check_table_reference
  reported a Problem, "the newest dt, None, isn't written like ...", and said to set
  date_partition=None, which would stop every Statement's days being checked; now it notes
  that the date_format can be checked once the table has a day. write_table_reference names
  its Date partition, with a TODO to run check_table_reference once it has a day.
- **check_table_reference says a table matches when it finds only notes**, not problems.
- **A send that gives back nothing usable is refused**, saying what happened, why it
  matters and the usual fix, and a DESCRIBE that lists no columns is reported:
  write_table_reference, check_key and check_table_reference raised a raw Python error for an
  answer of None or an empty table, and check_table_reference said to delete every line.
- **check_table_reference reports a newest day written another way** than the date_format
  writes it, such as 2026-9-24, which Hive wouldn't match. It said the table matched, and
  write_table_reference named it the Date partition; now it writes date_partition=None, with
  a TODO saying why.
- **check_key on a day written another way** says so, and to run check_table_reference,
  where it used to stop with an error about a call inside the Toolbox.
- **first_look and all_columns refuse a table's name as text**, and Table refuses a Python
  type, such as int, as a column's type, saying what to write. Each raised a raw Python
  error.
- **write_table_reference never names a file like a module**: a table called calendar or
  pandas, or anything else Python can import, gets t_calendar.py, so Python's own calendar
  module isn't replaced by your file on the next import.
- **check_table_reference's report when SHOW PARTITIONS fails** is one readable line.
- **The GROUP BY Guard checks every column a grouped Statement shows, tests or sorts by.** It
  missed a column inside a grouped calculation, a column beside a count or a sum in one
  output, and the columns in HAVING and ORDER_BY, which Hive then refused.
- **A count or a sum is refused in ON= and GROUP_BY, and a row number in WHERE, HAVING, ON=
  and GROUP_BY**, as a count already was in WHERE. Each fix says where it goes instead. A
  count, a sum or a row number inside a count, a sum or a function such as collect_set is
  refused when it is made.
- **ORDER_BY's names are checked**, as GROUP_BY's are: a name SELECT doesn't have is refused.
- **row_number sorts by columns only.** Its ORDER_BY= refuses an empty list, and a name,
  which Hive can't see inside row_number. Before, the empty list gave a raw error.
- **GROUP_BY() with nothing to group by is refused**, as ORDER_BY() is. It was dropped.
- **fill_null with a count or a sum in it is checked by the GROUP BY Guard.**
- **When a Derived table deeper down drops the Date partition**, by_day names it, and says to
  keep the Date partition in every Derived table that reads from it.
- **by_day refuses a LIMIT**, in your Statement or in a Derived table it reads through FROM.
  LIMIT keeps rows of the whole Statement: split by day, a top 10 over a week became the top
  10 of each day, 70 rows.
- **by_day follows the Date partition itself, not its name.** It checked only the name dt, so
  grouping by any column called dt passed, and each day got part of a total; a dt renamed
  with AS in a Derived table was refused. Now it follows job_runs.dt itself, whatever it's
  called.
- **A FROM table with no Date partition is named plainly** when by_day or a write needs its
  days. by_day's fix named a column the table doesn't have.
- **export_lineage shows a write over several days even with set_load_limits(dates=...)**,
  using the first day's Hive, as it does without it. Before, set_load_limits(dates=...)
  refused it.
- **set_load_limits(dates=...)'s fix for a joined table** says to narrow that table's own
  days. It said to use by_day, which splits only the table in FROM.
- **A Date partition's day must be written exactly as its date_format writes it.** Before,
  `equals(job_runs.dt, "2026-9-24")` was taken as 2026-09-24, but Hive compared the text
  '2026-9-24', which matches no day, so the answer was empty. Now it is refused.
- **date_format must put the year first, then the month, then the day**, and hold no other
  letter. Hive compares a Date partition's days as text, so with the day first, BETWEEN,
  last_n_days and check_key's newest day read the wrong days. A table whose days are
  written another way can still be read with date_partition=None.
- **by_day skips a day not_equals or is_not_in leaves out.** Before, it dropped the condition
  and read or wrote that day anyway. set_load_limits(dates=...) doesn't count that day
  either. by_day now refuses a WHERE that leaves no day to read, where it gave back an empty
  list.
- **by_day reads only the days an any_of lets through.** Before,
  `any_of(equals(job_runs.dt, "2026-09-01"), between(job_runs.dt, "2026-09-23", "2026-09-24"))`
  counted every day from the first to the last: by_day gave 24 Statements, most reading no
  rows, and set_load_limits(dates=...) counted 24 days. Now both count 3. Split by day, an
  INSERT_OVERWRITE wrote each day between with no rows, which replaced what it held.

## 3.1

- The first lines of some docstrings, which the README's cheat sheet shows, say more
  plainly what a function does, such as where `write_table_reference` writes its file.
- With a sqlglot that writes a struct without the colons Hive needs, as 25.24.2 does, the
  Edition that writes its Hive with sqlglot refuses a struct column in `create_table`, and
  says which sqlglot to install. Before, it wrote `STRUCT<name STRING>`, which Hive refuses,
  where Hive reads `STRUCT<name: STRING>`.

## 3.0

- **Two Editions.** The Toolbox now comes as two folders, with the same functions and
  version: one writes its Hive with the sqlglot package, as before, and the other writes the
  same Hive itself, for a notebook that runs Spark, and runs its Example database on a Spark of
  its own. Copy one, the whole folder. The README says which to copy, what each needs, and the
  few places their Hive differs.
- **week_start and month_start give text on Spark too**. Their Hive is now
  `CAST(NEXT_DAY(...) AS STRING)` and `CAST(TRUNC(...) AS STRING)`: Spark's NEXT_DAY and TRUNC
  give a date, and the CAST makes it text, a day like "2026-09-21", as Hive gives it. On Hive
  the result is the same as before. On Spark, give a Saved table's column for either the type
  "string", not "date": Spark won't write text into a date column.
- **The words Spark reserves go in backticks too**, such as any, except, minus,
  semi and current_user, as column, table and Derived table names. Before, some of them made
  to_hive fail, and others were written plain, which Spark refuses.
- **create_table takes only the column types Hive and Spark share**, written as
  DESCRIBE prints them: string, bigint, int, smallint, tinyint, double, float, boolean, date,
  timestamp and binary; decimal, varchar and char with their sizes, such as decimal(10,2); and
  arrays, maps and structs of them. Before, it took any type sqlglot knew, such as json or uuid,
  which neither has, and wrote integer, real or numeric under other names, so the table didn't
  match its Table reference. For a type people often write, such as integer, the refusal says
  what to write instead.
- **hive_function checks a call by one list**, for about 110 common functions,
  such as upper, substr, date_add or max: it refuses a call with the wrong number of arguments,
  and treats a function that turns many rows into one, such as collect_set or percentile, as
  count_rows() is treated. A function that works only over a window of rows, such as lag or
  rank, is refused, since hive_function can't write OVER, and the refusal says how pandas does
  it. Before, sqlglot checked the call, and let through some counts Hive and Spark refuse, such
  as length with 2 arguments. For a function the list doesn't hold, the Edition that writes its
  Hive with sqlglot still has sqlglot check the call; the other writes it as given, and Spark
  checks it when it runs.
- **An object from the other Edition's folder is refused plainly**. Given, say, a
  Table reference whose file imports the other folder, the Toolbox function you give it to
  says which folder made the object, and how to import from one folder only, whichever your
  notebook uses.
- **A file from the other folder stops the import**. A file copied in from the
  other folder by mistake, even `__init__.py`, is named with the folder it came from, and the
  fix says to copy this folder in again from its own folder of the download.
- **One more Worked example:** one count divided by another as a percent.
- A value holding a bell, a form feed or a vertical tab is now refused, and so is a
  `date_format` holding one. In a Python string these are what `\a`, `\f` and `\v` give, as
  in a Windows path like `'D:\logs\alerts'`. The Hive would write them as `\a`, `\f` and
  `\v`, which Hive and Spark read back as the plain letters a, f and v, so the value would
  quietly be a different one. Write such a path with r before the quotes:
  `r'D:\logs\alerts'`.
- `write_table_reference`, `check_table_reference` and `check_key` now read a day written
  like 2026/09/24, which SHOW PARTITIONS lists as `2026%2F09%2F24`. Before, for such a table,
  `check_table_reference` said to change its line to `date_partition=None,` and
  `write_table_reference` wrote that line: if you have it, put the Date partition back, with
  `date_format="%Y/%m/%d",`, and run `check_key` again.
- SHOW PARTITIONS lists the rows with no day under the name `__HIVE_DEFAULT_PARTITION__`,
  which sorts after every day, and the three used to take it for the newest day. On a table
  with such rows, `check_table_reference` said to change its line to `date_partition=None,`,
  `write_table_reference` wrote that line, and `check_key` counted those rows instead of the
  newest day's: if you have that line, put the Date partition back, and run `check_key` again.
- `write_table_reference`, `check_table_reference` and `check_key` now work on a table named
  with a word Hive keeps for itself, such as `ops.order`: they put the name in backticks in
  what they send. Your Table reference names the table as before, `Table("ops.order", ...)`.
- When DESCRIBE lists more after a table's partition columns, such as the columns' default
  values, that is no longer taken for more partition columns.
- A send that gives back a Spark DataFrame, as `send=spark.sql` does without `.toPandas()`,
  is now refused wherever its rows are read, saying to make it give back pandas:
  `send=lambda hive: spark.sql(hive).toPandas()`. Before, `run` gave such a frame back without
  its row limit, and `write_table_reference` and `check_key` stopped with Python's own error,
  which `check_table_reference` reported. A write's frame is still given back, since Spark
  has carried out the write by then.
- A table Spark describes with a "# Partitioning" section, such as a Delta or Iceberg table,
  now has its partition column read from it. Before, `check_table_reference` said to change
  its line to `date_partition="Part 0",` and `write_table_reference` wrote
  `date_partition=None,`: if you have either line, put the Date partition back.
- The Example database gives a Statement's rows in the same order every time. When the
  Statement has no `ORDER_BY`, they are sorted by its first column, then its second, and so on,
  with None first. At work, rows still come back in no fixed order.
- A `hive_function(...)` call is now compared by the function you name, whatever its case, and
  by its arguments, so it no longer counts as the same calculation as another one that writes
  the same Hive: `hive_function("coalesce", x, 0)` and `fill_null(x, 0)` both write COALESCE,
  for example. It matters in one place: a `derived(...)` table that SELECTs one and groups by the
  other no longer knows its key, so a JOIN to it warns. Group by the calculation you SELECT.
- Refusals and docstrings that described Hive alone now say what holds on Spark as well, and
  call where Statements run at work "the warehouse".
- A refusal shows a calculation inside a Toolbox call the way you wrote it, as the lineage
  does: `equals(fill_null(job_runs.status, "none"), None)` rather than
  `equals(COALESCE(job_runs.status, 'none'), None)`. So an opt-out it gives can be pasted back
  as it is.

## 2.1

- **Adding to a day.** `INSERT_INTO(t)` adds a Statement's rows to one day of a Saved
  table and keeps the rows already there, for a day filled from more than one source. It
  follows every rule of `INSERT_OVERWRITE`, but sending it twice adds its rows twice, so
  the first write of a day is still `INSERT_OVERWRITE`.
- **Dropping a table.** `drop_table(t)` writes `DROP TABLE IF EXISTS` for a table, to
  send with `run`. It deletes every day of the table, and is for rebuilding a Saved table
  after changing its columns: drop it, create it again, and write its days again.
- **More Worked examples.** The Example gallery now starts with common jobs, each built in
  steps that say why: building a Saved table (create it, write a day, add to a day,
  backfill, drop and rebuild it), jobs with no runs, labels and counts by condition, counts
  per group with `HAVING` and the top N, filters by a list or by text, and a long Statement
  built from named steps. The Statements that give a wrong number beside their fix follow.
- A Statement with both `INSERT_OVERWRITE` and `INSERT_INTO`, or with both `SELECT` and
  `SELECT_DISTINCT`, is now refused.
- A write that reads a table with no Date partition now says so plainly.

## 2.0

The first version of the new Toolbox. Everything is new:

- **Table references.** `Table(...)` describes one table: its columns and their types, its
  Date partition, its key, and the columns that don't add up. `write_table_reference` writes one
  from Hive's own description, `check_table_reference` compares one with the table as it is now,
  and `check_key` checks a declared key on the newest day. `first_look(t)` shows a table's
  columns and 20 of yesterday's rows.
- **Statements.** Clause functions in SQL order (`SELECT`, `FROM`, `JOIN`, `WHERE`,
  `GROUP_BY`, ...) are assembled by `statement(...)` and written as Hive by `to_hive(...)`.
  `derived(name, statement)` names a Statement so another can read it. There is no `*`:
  `all_columns(t)` lists a table's columns instead.
- **Conditions and calculations** are named functions, such as `equals`, `between`,
  `count_rows` and `sum_of`. Arithmetic uses Python's `+ - * /`. `week_start` and
  `month_start` group days into weeks and months, `row_number` keeps the latest row or the top
  N per group, and `hive_function` calls any other Hive function.
- **Guards** refuse a Statement that would give a wrong number, and **Load limits** refuse one
  that would read or return too much. Each raises `GuardRefused` or `LoadRefused` and says
  what happened, why, the usual fix, and the keyword that lets it through where there is one.
  A join off the joined table's key gives a **Warning** instead.
- **Running.** `run(s, send=...)` sends a Statement through your own `send`, `by_day(s)` splits
  one into single days, and `set_load_limits(...)` switches on an automatic `LIMIT` and a cap
  on days per Statement, both off to start with.
- **Saved tables.** `INSERT_OVERWRITE(t)` writes one day of a Saved table, and
  `create_table(t)` creates it.
- **The folder checks itself.** On import, the Toolbox's folder stops if a file is missing or
  extra, or if its files come from different versions or different exports. It also stops on a
  Python older than 3.11, and on a sqlglot outside 25.24.2 up to (not including) 31 or one
  that behaves differently. Each stop says what happened, why it matters and the usual fix, in
  the same four parts as a refusal, and none of them can be switched off.
  `TOOLBOX_VERSION` is the feature number, and `VERSION` also says when this copy was exported.
- **Lineage.** `export_lineage(s)` writes where each column comes from, as an HTML page and
  a Markdown twin that needs no script, in a `lineage/` folder beside your script or
  notebook. Every step stays on screen, from the table columns through each Derived table to
  the outputs, with controls to expand, collapse or hide each table. Pass several Statements
  and the drawing follows each Saved table from the Statement that writes it to the ones that
  read it.
- **The Example database.** `example_database` holds three made-up tables and a `send` that
  runs Statements on them, to practise without touching the warehouse. What its small
  executor can't run, such as `row_number` or `week_start`, it says plainly.
- **The Example gallery.** `examples.html`, in the Toolbox's folder, holds every Worked example
  on one page: each docstring's example, and the Worked examples on their own, each showing a
  Statement that gives a wrong number beside its fix. Each shows its Python and, for each
  Statement it builds, the Hive and any result: from the Example database, or computed in pandas
  where the Example database can't run it. Open it in a browser; a box keeps only the entries
  holding every word you type, and Ctrl+F searches it without the box.
