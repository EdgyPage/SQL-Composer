# SQL Builder stands alone: files in, files out

Type: task
Status: open
Blocked by: 64
Size: M

## Question

The user, 2026-12-24: "I want to minimize that as much as possible such that the builder submodule can work independently. This would mean we'd have to get rid of
the connective tissue to the warehouse.py file, something that I'm ok with. I don't necessarily want to let users build and create files on their own or access live
data." Settled with them in three rounds the same day.

## Settled

- **No live data.** `SQLBuilder()` takes no `query`, and nothing in it can reach a warehouse. "Save as a table" goes too, with `rows_read`, and every import of
  `project_*`, `onboarding/`, `core/describe.py`, `core/tables.py` and `lineage/`. The Toolbox's SQL Builder and the one handed out are the same.
- **What it saves is what `convert` takes:** a `.hql` file with one SELECT, a comment line on top that says SQL Builder made it. "Check whatever convert or new_table accept
  and have that be the standard format ... I don't want to develop yet another parsing capability." Tried: `onboarding.convert("team_minutes", file="team_minutes.hql", query=query)`
  makes the table's files from one, with nothing else done to it. There is no file format of a drawing.
- **The buttons:** Save SQL (`.hql`), Save as text (the same SQL, `.txt`), Save as Excel (the drawing and its sample rows, the Formula workbook), and Save all, which writes the
  three. They go in `outputs/`, beside the notebook, made when first needed. A file that is there already is replaced only after a second press that names it; Save all
  asks once for all three. The result says each file's path, and the one line to give the person with the whole Toolbox.
- **Sample rows from files:** an `inputs/` folder beside the notebook, listed with a tick box for each CSV, a box for another folder, a button to read the folder again, and an upload
  button that puts a CSV there. A file's name is its table's: `ops.job_runs.csv` is `ops.job_runs`; `job_runs.csv` asks for its Database, once for all such. A header alone is a table with no
  rows. A file that can't be read is named with why, and the rest load. Large files: the first rows only, said beside the table. Pasting stays.
- Where a table's rows aren't given, its columns and shapes still work and the rows say which CSV would fill them; pasted SQL needs that (59).
- Clicks only: a person writes no code but the first cell.
- **On one screen.** Seen in JupyterLab on 2026-12-24, 64's controls are 2,300 pixels tall, so the picture is out of sight while a step is changed. The picture and Undo stay on top; under them, tabs or
  two columns, whichever holds up in JupyterLab, classic Notebook and a narrow window: Tables, Steps, SQL and rows, Save. The rows of the shape chosen stand beside its questions. The same rows aren't shown twice.
- It says **SQL** to the person, not Hive, but once in the help: "the SQL is Hive's".
- **Someone's later edits never touch your table,** as `convert` keeps its own copy, and converting again asks before it replaces anything. Nothing watches their file.
- **The glossary:** **SQL Builder** is "the controls a person draws one query with in a notebook, over sample rows from files or pasted, and saves as Hive that `convert` takes. It reads
  nothing from a warehouse." **Inputs folder** and **Outputs folder** are its two folders. An ADR says why it saves Hive and not a drawing: one reader does for both
  opening a drawing and drawing someone's SQL, and the Toolbox gains no format.

## Done when

- A test draws from two CSVs, presses Save all, and gives the `.hql` to `convert`, whose table's Hive holds that SELECT; the `.xlsx` opens again as the same drawing.
- A test finds no way from `sql_builder/` to a query, an execute, `warehouse.py` or a Project.
- Bad files, an empty folder, two files for one table, names Hive can't take, and a folder that can't be written are each said plainly.
- A beginner loads two CSVs, draws, and saves all, from the notebook alone (the beginner reader).

## Files

- `sqlglot_composer/sql_builder/`, `sqlglot_composer/workbooks/builder_answers.py`, `tests/`, `tools/`, docs, `CONTEXT.md`, `docs/adr/`, `CHANGES.md`; what the tools write

## Comments
