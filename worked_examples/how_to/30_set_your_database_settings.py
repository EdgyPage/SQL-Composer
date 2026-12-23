"""Set your Database settings

For: Intermediate

## Goal

Fill in your Database settings, what differs between your Dev Database and your Prod Database,
once, in admin/databases.py: each one's name and the folder its tables' files go under. Your
Dev Database is where you build and check tables of your own; your Prod Database is
where others read your finished tables. With both filled in, each new Saved table, a table
your own Statements write, is placed in a folder of its own under its Database's folder, and
promote() knows where a finished one goes. A setting of your own, such as the account a
connection runs as, reaches your code the same way.

## When you'd use it

- If you have just started a Project, fill them in as the steps below do, before you add a table
  of your own, convert one or promote one: each reads them.
- If a new table's file has `location="<LOCATION>"`, its Database's "location_root" is not
  filled in yet: fill it in, as step 3 does, and each table after is placed for you.
- If your code needs a value that differs between dev and prod, such as the account it runs
  as, add it to both, as step 3 does, and read it with `database_settings`, as step 4 does.

## Steps

### 1. Start from the Intermediate Example project

Goal: a Project, your folder at work, whose settings to fill in. Work in your own Project, at
its top. This page works in a copy of the Intermediate Example project, which the download's
Example projects page shows file by file: `example_project("intermediate")` makes that copy in
the folder the page runs in. It is a line of this page alone, not a Toolbox name, as `conn` is
this page's connection: in your own Project leave it out.

>>> from pathlib import Path
>>> example_project("intermediate")
>>> from sqlglot_composer import Project, database_settings, onboarding
>>> project = Project(".")

Done when the folder you work in holds the Project's admin/ folder. Then step 2.

### 2. Read the settings it starts with

Goal: know what each setting is. `Project.start()` wrote admin/databases.py with DEV and PROD, a
dict each, under the same names, with a `<...>` for each value. This Project's are filled in,
and `project.dev` and `project.prod` give them:

>>> project.dev
{'database': 'mart_dev', 'location_root': '/data/your_team/dev'}
>>> project.prod
{'database': 'mart_prod', 'location_root': '/data/your_team/prod'}

Each setting, by its name:

- "database" is the Database's name, needed in both.
- "location_root" is the folder its tables' files go under, which your platform team names:
  a table with no folder of its own is placed in `<location_root>/<database>.db/<table>`.
  DEV's places your dev tables, PROD's their prod copies.
- "stored_as", which you may leave out, is the file format of each new Saved table: "ORC", which
  Hive reads fastest, or "PARQUET", which more tools outside Hive read. Left out, it is ORC.
- Any other setting is yours: the Toolbox carries it and never acts on it.

Done when you have read both. Then step 3.

### 3. Fill them in

Goal: both Databases' settings filled in. Open admin/databases.py in your editor and fill in
each `<...>`, keeping each name in both; only "stored_as" may be in one alone. Here a setting of
your own, "run_as", the account a connection runs as, is added to both, each with its own value:

The file `admin/databases.py`, after you fill it in:

    \"\"\"databases - the settings of the two Databases you own: DEV and PROD.\"\"\"

    DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev",
           "run_as": "svc_team_dev"}
    PROD = {"database": "mart_prod", "location_root": "/data/your_team/prod",
            "run_as": "svc_team_prod"}

Done when no `<...>` is left in it. Then step 4.

### 4. Read a setting from your code

Goal: your own setting reaching your code. `database_settings` gives the settings of the
Database a name is in: a Database's own name, such as "mart_dev", or a table's, such as
"mart_dev.job_day_facts", whose Database is the part before the dot. Give it the name of the
table your code writes. A dev table's code names it in your Dev Database,
mart_dev.job_day_facts; its prod copy, which promote writes, names it in your Prod Database,
mart_prod.job_day_facts. So the line you write in dev reads DEV's settings there, and its copy
in prod, with the prod name promote wrote, reads PROD's:

>>> database_settings("mart_dev.job_day_facts")["run_as"]
'svc_team_dev'
>>> database_settings("mart_prod.job_day_facts")["run_as"]
'svc_team_prod'
>>> database_settings("mart_dev")["run_as"]
'svc_team_dev'

Done when each gives its Database's "run_as". Then step 5.

### 5. See a new table placed

Goal: proof that a new table gets its folder. `onboarding.add_table` makes a Saved table's file;
its `location=` is under DEV's "location_root":

>>> onboarding.add_table("mart_dev.weekly_costs")
Wrote tables/mart_dev/weekly_costs.py.
...
>>> code = Path("tables/mart_dev/weekly_costs.py").read_text(encoding="utf-8")
>>> print(next(line.strip() for line in code.splitlines() if "location=" in line).split("  #")[0])
location="/data/your_team/dev/mart_dev.db/weekly_costs",

A conversion places each table it makes the same way, and promote() places each prod copy under
PROD's "location_root".

To store new tables as Parquet, add "stored_as": "PARQUET" to DEV. Each file
`onboarding.add_table` or a conversion makes then says so:

>>> databases = Path("admin/databases.py")
>>> settings = databases.read_text(encoding="utf-8")
>>> _ = databases.write_text(settings.replace('"run_as": "svc_team_dev"',
...     '"run_as": "svc_team_dev", "stored_as": "PARQUET"'), encoding="utf-8")
>>> onboarding.add_table("mart_dev.monthly_costs")
Wrote tables/mart_dev/monthly_costs.py.
...
>>> code = Path("tables/mart_dev/monthly_costs.py").read_text(encoding="utf-8")
>>> print(next(line.strip() for line in code.splitlines() if "stored_as=" in line))
stored_as="PARQUET",  # "ORC" or "PARQUET": choose before create()

The tables you have keep their format, and a promoted table keeps its dev file's. For one table
alone, change `stored_as=` in its own file before you create it.

Done when its `location=` is under /data/your_team/dev. Then check it worked, below.

## Check it worked

Before you go on, check that:

- admin/databases.py holds no `<...>`, and DEV and PROD hold the same names, "stored_as" apart;
- `database_settings("mart_dev")` gives DEV's settings;
- a new table's `location=` is under its Database's location_root.

## Common mistakes

### A setting in one Database and not the other

Carrying a table from dev to prod swaps each of DEV's settings for PROD's, name by name, so a
setting in one alone is refused, naming it, all but "stored_as", as a promoted table keeps its
format. Give it in both, each with its own value:

>>> databases = Path("admin/databases.py")
>>> _ = databases.write_text('DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev",'
...                          ' "run_as": "svc_team_dev"}\\n'
...                          'PROD = {"database": "mart_prod",'
...                          ' "location_root": "/data/your_team/prod"}\\n', encoding="utf-8")
>>> try:
...     database_settings("mart_dev")
... except ValueError as refused:
...     print(str(refused).strip().splitlines()[0])
What happened:  admin/databases.py: "run_as" is in DEV but not in PROD.

### Leaving "location_root" as it starts

A root left `<...>` places nothing: each new table's file keeps `location="<LOCATION>"` for you
to fill in, and `project.check()` names it. Fill the root in, and each table made after is
placed.

### Expecting a table to move

Filling in a setting moves no table and renames none: each Saved table made before keeps its
name and its folder. Only tables made, converted or promoted after use the new settings.

## Next

- [Convert someone else's Hive](#convert_someone_elses_hive): each table placed under DEV's
  root, then promoted under PROD's.
- [Follow a Workflow](#follow_a_workflow): each job, and the action that does it.
"""  # noqa: E501 - what a step prints or writes, shown as it is
