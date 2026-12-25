# SQL Builder

Draw a query in a notebook, step by step, by clicking, and save its SQL. You give it a few rows of
each table, from CSV files or pasted, and after each step it shows you the rows that step gives
and the SQL so far. You write no code but one cell.

This folder is all of it. It comes from a larger set of tools for Hive SQL, called the Toolbox, and
works without the rest. Some messages say "the Toolbox": here, that is the code in this folder.

## Set it up

You need Python 3.11 or newer, and a notebook that shows controls, such as JupyterLab.

1. **Make a repo of its own and copy this folder into it.** In a terminal, in the folder that
   holds the download's `sqlglot_composer`:

   ```bash
   git init sql-builder-work
   cp -r sqlglot_composer/sql_builder sql-builder-work/
   pip install -r sql-builder-work/sql_builder/requirements.txt
   ```

   Copy the folder whole, with every file in it, and keep its name, `sql_builder`. Copy it, don't
   move it: the Toolbox needs it where it is.
2. **Make a notebook beside the folder**, not inside it. The repo then looks like this:

   ```text
   sql-builder-work/
     sql_builder/      this folder: change nothing in it
     draw.ipynb        your notebook
     inputs/           your CSV files, one for each table
     outputs/          what you save, made for you
   ```

3. **Run this one cell:**

   ```python
   from sql_builder import SQLBuilder

   SQLBuilder()
   ```

You should see a heading, SQL Builder, a picture of the steps, and four tabs: Tables, Steps, SQL and
rows, and Save. If you see one line about `ipywidgets` in their place, the notebook can't show
controls: ask whoever looks after your workspace for what the line names.

## Use it

1. **Tables.** Put a CSV file of a few rows for each table in `inputs/`, and tick it. Name each file
   as its table: `ops.job_runs.csv` is the table `job_runs` in the database `ops`. If a name
   has no database, type it at **The database they are in**. **Upload a CSV** puts a file there
   for you, and makes the folder if there is none. Or paste the rows, with the column names on
   the first line.
2. **Steps.** Add a shape for each step, such as a **Filter**, a **Join** or a **Group and total**,
   and answer its questions. Its rows stand beside them. **Undo** takes back the last change.
3. **SQL and rows.** Read the whole query, and the rows it gives on the rows you gave.
4. **Save.** Give the table you save a name, and press **Save all**. It writes three files to
   `outputs/`:
   - `<name>.hql`: the SQL. This is the file to hand on: someone with the whole Toolbox makes a
     table of it.
   - `<name>.txt`: the same SQL, to read or to copy.
   - `<name>.xlsx`: the drawing with its rows. Open it in SQL Builder again to go on.

Save before you close the notebook: what isn't saved is gone. A file that is there already is
replaced only after a second press.

## What it can't do

- **It never connects to a warehouse.** It takes no login, asks no database for anything, and works
  the rows out on this computer, from the rows you gave it.
- **It makes, changes and drops no table.** It saves SQL that reads: one `SELECT`.
- **It writes only to `inputs/` and `outputs/`**, beside your notebook.
- **The rows it shows are not your real totals.** They come from your few rows.
- **The SQL is Hive's.** Another kind of database may not take it as it is.

## For whoever looks after the workspace

This folder has nothing that writes to your warehouse, but a notebook runs any code a person types.
What stops people from writing is the login they have: give them a login that can only read, or none.

To update it, delete `sql_builder/`, copy the new one in, and restart the notebook's kernel. The
folder checks itself each time it is imported: it stops if a file is missing or isn't its own, and
warns if one was changed. `version.txt` says which version it is.

It is free to use, change and share, as `LICENSE` says.
