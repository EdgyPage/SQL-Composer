# SQL Builder

Draw a query in a notebook, step by step, by clicking, and save its SQL. After each step it shows
you the rows that step gives, on a few sample rows, and the SQL so far. You write no code but one
cell.

## Set it up

You need Python 3.11 or newer, a Git repo your workspace can open, and a notebook that shows
controls, such as JupyterLab.

1. **Copy this folder into a repo of its own.** It is `sqlglot_composer/sql_builder/` in the repo
   of the Toolbox, the larger set of Hive tools it belongs to, on the branch `main`. In a terminal,
   in the folder that holds `sqlglot_composer`:

   ```bash
   git init sql-builder-work
   cp -r sqlglot_composer/sql_builder sql-builder-work/
   printf 'inputs/\noutputs/\n' > sql-builder-work/.gitignore
   ```

   Copy the folder whole and keep its name. The last line keeps two folders out of Git: the files
   people load and save there hold real rows.
2. **Commit and push it.** Put your new, empty repo's address in place of `<address>`:

   ```bash
   cd sql-builder-work
   git add .
   git commit -m "Add SQL Builder"
   git remote add origin <address>
   git push -u origin HEAD
   ```

3. **Open that repo in the workspace, and make a notebook in it,** beside the folder, not inside:

   ```text
   sql-builder-work/
     sql_builder/      this folder: change nothing in it
     draw.ipynb        your notebook
     inputs/           your CSV files, one for each table
     outputs/          what you save, made for you
   ```

4. **Install what it needs, there, once.** In a cell, then restart the kernel:

   ```text
   %pip install -r sql_builder/requirements.txt
   ```

5. **Run this one cell:**

   ```python
   from sql_builder import SQLBuilder

   SQLBuilder()
   ```

You should see a picture of the steps over five tabs: Tables, Steps, SQL and rows, Save, and Read
SQL. If you see one line about `ipywidgets` in their place, ask whoever looks after your workspace
for what it names.

## One question, start to finish

It opens with two small sample tables, `job_runs` and `jobs`. How many minutes did each team's
successful runs take?

1. At **Steps**, press **Filter**. Choose the column `status`, leave `=`, and type `SUCCESS`.
2. Press **Join**. Choose the table `jobs`, match `job_id` with `job_id`, and tick `team`.
3. Press **Group and total**. Untick `run_id` and tick `team`. The total is already the sum of
   `duration_mins`: name it `minutes`. The rows beside it say data 12 and finance 75.
4. At **Save**, name the table `team_minutes` and press **Save all**.

## A query you already have

1. At **Read SQL**, paste it and press **Draw this SQL**. It shows the query as steps.
2. Press **Put it in my drawing**. It takes the place of your drawing, and **Undo** brings yours
   back. **Steps** opens, the query's last step chosen.
3. Change what you want: choose another step at **Step**, such as a Filter, and type its new value,
   with no quotes around it.
4. At **Save**, name the table and press **Save all**.

Most queries need no CSV. One with `SELECT *` asks for one, and its first line, the column names, is
enough. **Open SQL or a workbook**, there too, opens a `.hql` you saved.

## An Excel workbook you already have

SQL Builder reads the workbook itself, its PivotTables and formulas too: don't copy its rows into a
CSV or make its PivotTable again.

1. At **Read SQL**, press **Open SQL or a workbook** and choose the `.xlsx` file. It shows a
   result of the workbook as steps, with its SQL. Where there are several, choose another in the
   list, Result.
2. To name or change it, press **Put it in my drawing**, then name the table at **Save** and press
   **Save all**. To save its SQL as it is, press **Save SQL**.

You see only the buttons that fit. A result it can't draw, such as a PivotTable's Top 10, shows its
SQL alone, to save as it is. A workbook whose every step it can draw, such as one it saved, opens as
those steps, with only **Put it in my drawing**.

## Your own tables

- **Load them at Tables.** Press **Upload a CSV**, which puts the file in `inputs/`, then tick it.
  Or paste rows, the column names on the first line. The samples go when you tick your first file.
- **Name each file as its table.** `ops.job_runs.csv` is `job_runs` in the database `ops`. A name
  SQL can't take, such as `Sales 2026.csv` or a column `Order ID`, becomes `sales_2026` or
  `order_id`, and a note says so.
- **A few rows are enough.** It reads the first 500 of a file. So its rows check your steps: they
  are not your real totals.
- **You may not know the database.** Save without it, and the SQL names the tables alone.

## What you save

Three files, in `outputs/`, named as your table. `.hql` is the SQL, to hand on: the person with the
whole Toolbox makes a table of it. `.txt` is the same SQL. `.xlsx` is the drawing with its rows:
**Open a saved Excel file**, at Save, brings it back. Each says what it is: the `.hql` and `.txt` on
their first lines, the `.xlsx` on its first sheet, **Read me**. They name what the query gives, the
tables it reads, what to check first and what to do next. What you don't save is gone when you close the
notebook.

If no one near you has the Toolbox, open the `.txt`, copy the query into whatever your team runs
Hive SQL with, and put the database before each table's name if it has none. It is one `SELECT`: it
reads, and changes nothing. A database that isn't Hive may not take it as it is.

## For whoever looks after the workspace

SQL Builder takes no login and asks no database for anything. It works the rows out on the computer
the notebook runs on, so an uploaded file is on that computer. But a notebook runs any code a person
types: what stops people from writing to your warehouse is a login that can only read, or none.

To update it, delete `sql_builder/`, copy the new one in from the same place, commit, push, and
restart the notebook's kernel. `version.txt` says which version it is, and in a copy from `main`
lists its files too, so an import stops if one is missing or isn't its own, and warns if one was
changed.

It is free to use, change and share, as `LICENSE` says.
