"""Each Workflow of Toolbox 8.13 as its notebook says it: its steps, each with its call and its
cell's text, its names cell's inputs, and the kinds of Decision its decisions cell answered.

The Upgrade writes the notebooks from these; no step runs in Toolbox 9.
"""

from __future__ import annotations

from dataclasses import dataclass

# The kinds of 8.x's Decisions, each by the name its decisions cell gave it.
LOCATION = "location"
KEY = "key"
GUESSED_TYPE = "guessed type"
COLUMN_NAME = "column name"
TAG = "tag"
NAME = "name"
SOURCE = "source"
PIVOT_FILTER = "Pivot filter"
TABLE_KIND = "table kind"
TABLE_WRITE = "table write"
TABLE_VERSION = "version column"
SEED_LIMIT = "seed limit"
# What check() and step 1's report write for each answer still to give, in the DECISIONS
# they print to paste: an answer left so is no answer.
FILL_IN = "<FILL IN>"
# The decisions cell's name, as a Workflow's notebook holds it.
DECISIONS_NAME = "DECISIONS"
# The kinds the decisions cell answers, each by its name there; a placeholder is filled in by
# hand.
ANSWERS = {LOCATION: "location", KEY: "key", GUESSED_TYPE: "types", COLUMN_NAME: "columns",
           TAG: "tags", NAME: "name",
           SOURCE: "sources", PIVOT_FILTER: "pivot_filters", TABLE_KIND: "kind",
           TABLE_WRITE: "write", TABLE_VERSION: "version", SEED_LIMIT: "seed"}
ANSWERED_KINDS = tuple(ANSWERS)

FILE_STEP = "file step"
PERMISSION = "permission"
DECISION = "decision"
# How a decision step's text opens: run the cell under it, which says what to answer.
RUN_THE_CHECK_CELL = ("Run the cell below, `project.check()`: it names each open Decision and "
                      "prints a whole `DECISIONS` to paste over the decisions cell's")
FIDDLING = "fiddling"
# The headings of the intended path's two run cells, and of the steps' own cells below them.
RUN_UP_TO_DECISIONS = "Run up to your Decisions"
RUN_THE_REST = "Run the rest"
STEP_BY_STEP = "Step by step"


@dataclass(frozen=True)
class Input:
    """One start material a Workflow's notebook asks for in its names cell: its variable's
    name, its value until the user fills it in, what to write there, and whether filling it in
    starts the Workflow, as naming the tables does."""

    name: str
    empty: object
    about: str
    starts: bool = False


@dataclass(frozen=True)
class Step:
    """One step of a Workflow: what it is, its kind, what it needs and makes, and the call that
    does it, if one does, as its notebook writes it. The Upgrade writes only its text."""

    name: str
    kind: str
    needs: tuple[str, ...]
    makes: tuple[str, ...]
    call: str = ""
    # Whether project.do_next() runs it for the user, as its cell says.
    do_next_runs: bool = False
    # A decision step's kinds of Decision, which you answer in the decisions cell.
    decides: tuple[str, ...] = ()
    # Its cell's text, for the person who runs it: what it is for, what to do, and what says
    # it is done, which step_cell writes as its Goal, Action and Done when.
    goal: str = ""
    action: str = ""
    done_when: str = ""


@dataclass(frozen=True)
class Workflow:
    """A Workflow: its name, its start materials, its end artifacts, its steps in order, and
    the inputs its notebook's names cell asks for."""

    name: str
    start_materials: tuple[str, ...]
    end_artifacts: tuple[str, ...]
    steps: tuple[Step, ...]
    inputs: tuple[Input, ...] = ()
    about: str = ""
    # The names in admin/databases.py it reads, which check() asks for once it is started.
    databases: tuple[str, ...] = ()
    # What its notebook's last cell gives project.run_workflow, by name.
    run_with: tuple[str, ...] = ("query", "execute")
    # Its notebook's Self-check: what holds once its last step is done, each a line.
    checks: tuple[str, ...] = ()


# How a dev write step's text opens, since its Seed runs first (Toolbox 8.10): what
# project.seed_tables does.
SEED_ACTION = ("run the cell below. `project.seed_tables` first loads each History table's "
               "past rows, its Seed, once, while it holds no Partitions yet, through your "
               "query and execute: copied from its original, or, for a table with none, by "
               "running its write as of each past day, as SEED in its Table reference picks "
               "them. Its report lists each day not loaded, with the warehouse's error, and "
               "each that wrote no rows. A Rebuilt table has no Seed, and running the cell "
               "again loads nothing twice.")
# The same for promote's write step, whose prod copies copy their Seed from dev's side.
PROD_SEED_ACTION = ("run the cell below. `project.seed_tables` first loads each History "
                    "table's past rows, its Seed, once, while it holds no Partitions yet, "
                    "through your query and execute: copied from its dev copy's original, or, "
                    "where the dev copy has none, from the dev copy itself, the days you "
                    "checked there, as SEED in its Table reference picks them. Its report "
                    "lists what it loaded. A Rebuilt table has no Seed, and running the cell "
                    "again loads nothing twice.")
# The convert notebook's switch making each script of FILES a batch of its own (Toolbox 8.5).
EACH_SCRIPT_ITS_OWN_BATCH = "EACH_SCRIPT_ITS_OWN_BATCH"
# The kinds of Decision each Workflow's decision step waits on.
DEV_DECISIONS = ANSWERED_KINDS
PROD_DECISIONS = (LOCATION,)
SOURCE_DECISIONS = (KEY,)
TABLES_INPUT = Input("TABLES", [], 'the tables, by their names in the warehouse, such as '
                     '["mart.daily_job_runs"]', starts=True)

# Convert someone else's Hive: one query or a batch of scripts, each table they write a
# Saved table in dev.
CONVERT = Workflow(
    "convert",
    start_materials=("Hive scripts", "your Dev Database's name", "read access to the sources"),
    end_artifacts=("a dev Table folder per table the scripts write", "each written in dev",
                   "each compared with its original", "each answer written in"),
    steps=(
        Step("Convert the scripts into a Table folder per table they write", PERMISSION,
             ("Hive scripts", "your Dev Database's name", "read access to the sources"),
             ("a dev Table folder per table the scripts write",
              "a Table reference per table, each Script tag in its TAGS"),
             "project.convert(NAME, HIVE, files=FILES, query=query, database=DATABASE,\n"
             "                rename=RENAME, staging=STAGING, overwrite=OVERWRITE)",
             goal="a Table folder in tables/ and a Table reference in references/ for each "
             "table the scripts write. A workbook's calculation that no other calculation in "
             "it reads is such a table too. These are only files: step 4 creates each table "
             "in your Dev Database",
             action="run the cell below. Its call to the warehouse only reads: it sends the "
             "DESCRIBE of each table the scripts read through your query. It creates no "
             "table, and writes only files. If its report says it wrote none of the batch's "
             "tables, each skipped, as when the DESCRIBE of a table the scripts read failed, "
             "then mend what its Skipped line says and convert the batch again: run "
             f'"{RUN_UP_TO_DECISIONS}" again, which runs this step again.',
             done_when="admin/workflows/convert/ holds the batch's folder, under its name, "
             "with its batch.md, which convert writes last, and tables/ holds the Table "
             "folder of one of the batch's tables at least, or references/ the Table "
             "reference of a table the scripts only create, with a CREATE TABLE and no "
             "INSERT into it"),
        Step("Answer each table's open Decisions in the decisions cell", DECISION,
             ("a Table reference per table, each Script tag in its TAGS",),
             ("each answer in the decisions cell",), decides=DEV_DECISIONS,
             goal="an answer to each open Decision of the batch's tables, each Script tag's "
             "value among them",
             action=RUN_THE_CHECK_CELL + "; then write each answer in the decisions cell, "
             "`DECISIONS`, by the table's name as `project.check()` writes it, each "
             "`<FILL IN>` given its answer, then save the notebook. Each table's "
             "`conversion/checklist.md`, in its Table folder, lists its open Decisions. A "
             'Script tag, a `<PARM="NAME"/>` the program that ran the scripts, such as a '
             'scheduler, replaced with a value before Hive read it, is answered under `"tags"` '
             "with that value as Hive. A tag standing alone, as in "
             '`dt <= <PARM="PERIOD_END"/>`, is answered with the value\'s own quotes: '
             """`{"tags": {"PERIOD_END": "'2026-10-31'"}}`. A tag already inside quotes, as """
             "in "
             """`'<PARM="SKIP_TEAM"/>'`, is answered without them: """
             """`{"tags": {"SKIP_TEAM": "nobody"}}`. To change one, answer it again and run """
             "steps 3, 5 and 6 again: the table is created in dev already, so 4 stays done.",
             done_when="the decisions cell answers each Decision `project.check()` names for "
             "this batch"),
        Step("Write each answer into its table's Table reference", FILE_STEP,
             ("each answer in the decisions cell",), ("each answer written in",),
             "project.write_decisions(DECISIONS, tables=project.batch_tables(NAME),\n"
             "                        query=query)", do_next_runs=True,
             goal="each answer written into its table's Table reference",
             action="run the cell below. A table a `\"sources\"` answer gives that has no "
             "Table reference gets one, from its DESCRIBE through your query, its Key "
             "proposed: it names each file it added.",
             done_when="each table's `conversion/checklist.md` says None under Open Decisions"),
        Step("Create each table in dev", PERMISSION, ("each answer written in",),
             ("each made in dev",),
             "for table in project.batch_tables(NAME):\n"
             "    run_execute(project.load(table).create(), execute)",
             goal="each table of the batch made in your Dev Database",
             action="run the cell below. It sends each table's `create()` through your "
             "execute.",
             done_when="admin/sent.csv records a create of each table"),
        Step("Write each table in dev", PERMISSION, ("each made in dev",),
             ("each written in dev",),
             "print(project.seed_tables(project.batch_tables(NAME), query=query,\n"
             "                          execute=execute))\n"
             "project.run_tables(tables=project.batch_tables(NAME), execute=execute)",
             goal="each table's rows written in your Dev Database, each History table's past "
             "rows loaded first, its Seed",
             action=SEED_ACTION + " Then `project.run_tables` sends each table's `write()` "
             "through your execute.",
             done_when="admin/sent.csv records each table written"),
        Step("Compare each table with its original",
             PERMISSION, ("each written in dev",), ("each compared with its original",),
             "project.compare_batch(NAME, query=query, partitions=PARTITIONS)",
             goal="each table's rows checked against its original's: a partitioned table's "
             "on the latest Partition both hold, and on each other one PARTITIONS lists",
             action="run the cell below. `project.compare_batch` reads both through your query "
             "and writes each table's result in its `conversion/compare.md`. A partitioned "
             "table is compared on the latest Partition both tables hold, which its line in "
             "the report names, such as `on dt = '2026-09-24'`. If you want other "
             "Partitions compared too, each one your dev table holds as well as its original, "
             "then list them in `PARTITIONS` in the names cell, such as "
             "`[{\"dt\": \"2026-09-23\"}]`, each value with no quotes of its own, run the "
             "names cell, and run this step's cell again: each table partitioned by dt is "
             "compared on its latest and on each listed, the others on their latest, each "
             "result its own section, kept beside the ones before; a result that failed is "
             "replaced when that Partition is compared again. If the batch is finished "
             "already, then the same: list them in PARTITIONS and run this step's cell, or "
             '"Run the rest", which compares a finished batch again whenever PARTITIONS '
             "lists a Partition, and says the batch was finished.",
             done_when="each table's `conversion/compare.md` holds a result, and the "
             "batch's folder has moved to admin/workflows/convert/finished/. A result that "
             "failed, or a table not compared, stops nothing: its `compare.md` says so first, "
             "and promote promotes it all the same, naming it, as promoting is your call"),
    ),
    inputs=(Input("NAME", "", "the batch's name, plain lowercase, such as \"weekly\" (or, "
                  "for the run cells alone, a list of batches converted already); unused when "
                  "EACH_SCRIPT_ITS_OWN_BATCH is True, each batch named for its file",
                  starts=True),
            Input("FILES", [], 'the scripts\' files, such as ["daily.hql"], or an Excel '
                  'workbook\'s, such as ["runs.xlsx"], each calculation of it a Saved table, '
                  'each beside this notebook or a path anywhere, such as "C:/work/daily.hql", '
                  "read where it is: left [], every .hql file beside this notebook, never a "
                  "workbook, which you name here; or HIVE when it is given"),
            Input("HIVE", None, 'the Hive as text, such as """SELECT ...""", or None '
                  "to read FILES"),
            Input(EACH_SCRIPT_ITS_OWN_BATCH, False, "True makes each file of FILES a batch "
                  'of its own, named for its file without .hql, such as "daily" for '
                  "daily.hql, for simple scripts that read none of each other's tables: the "
                  "run cells run each in turn, and one decisions cell answers them all",
                  starts=True),
            Input("DATABASE", "default", "the database of a table the Hive names without one"),
            Input("RENAME", {}, "a name of your own for a table's copy in dev, by the table's "
                  'full name, such as {"mart.team_fails": "team_fails"} for '
                  "mart_dev.team_fails: left out, a copy is <table>_<its database>, such as "
                  "mart_dev.team_fails_mart"),
            Input("STAGING", {}, 'each staging table convert names, kept or folded, such as '
                  '{"ops_reports.failed": "keep"}: left out, a temporary or DROPped one is '
                  "folded, any other kept"),
            Input("OVERWRITE", {}, "while it is {}, step 1 stops before writing over any "
                  "file that holds something else, writing nothing, and prints an OVERWRITE = "
                  '{...} to paste here: each file "overwrite", which replaces it, the old one '
                  'moved to admin/removed/, or "keep", which leaves it as it is'),
            Input("PARTITIONS", [], "the Partitions for step 6 to compare besides the "
                  'latest, each a dict, such as [{"dt": "2026-09-23"}], each value with no '
                  "quotes of its own: [] compares only the latest Partition your dev table and "
                  "its original both hold")),
    about="Turns Hive someone else wrote, one query or a batch of scripts, into your own code: "
    "each table the scripts write becomes a Saved table in your Dev Database, with its Table "
    "folder, and what only you can decide of it, a Decision, answered in the decisions cell.",
    databases=("DEV",),
    checks=("Each table the scripts write has its Table folder in tables/ and its Table "
            "reference in references/.",
            "Each table's `conversion/checklist.md` says None under Open Decisions.",
            "admin/sent.csv records each table created and written, and each History table "
            "seeded first.",
            "Each table's `conversion/compare.md` holds a result, and you have read each that "
            "didn't pass, and the batch's folder is in admin/workflows/convert/finished/.",
            "`project.check()` names no next step of this batch, and names it under Done."),
)

# Promote dev tables to prod, project.promote's copies reading each other's.
PROMOTE = Workflow(
    "promote",
    start_materials=("dev Table folders, each Decision made and compared",
                     "your Prod Database's name"),
    end_artifacts=("prod Table folders", "each written in prod",
                   "each in the Reference sheet"),
    steps=(
        Step("Promote each table: a prod copy of its folder and Table reference",
             FILE_STEP,
             ("dev Table folders, each Decision made and compared",
              "your Prod Database's name"),
             ("prod Table folders", "prod Table references"), "project.promote(TABLES)",
             do_next_runs=True,
             goal="a prod copy of each dev table in `TABLES`, its own Table folder and Table "
             "reference, each reading the prod copies of the others promoted with it",
             action="run the cell below.",
             done_when="each dev table in `TABLES` has its prod copy's Table folder in "
             "tables/"),
        Step("Answer each prod table's open Decisions in the decisions cell", DECISION,
             ("prod Table references",), ("each answer in the decisions cell",),
             decides=PROD_DECISIONS,
             goal="an answer to each prod copy's open Decision: its location, the folder its "
             "files go in",
             action=RUN_THE_CHECK_CELL + ". If it names no "
             "open Decision of a prod copy, there is nothing to answer: step 1 filled in each "
             "prod copy's `location=` from its dev one, its folder named for your Prod "
             "Database, or from the one it had when promoted before. Leave the decisions cell "
             "as it is, and go on. Else write each answer in the decisions cell, `DECISIONS`, "
             "by the prod table's name as `project.check()` writes it, then save the notebook.",
             done_when="the decisions cell answers each Decision `project.check()` names for "
             "the prod copies, or it names none"),
        Step("Write each answer into its prod table's Table reference", FILE_STEP,
             ("each answer in the decisions cell",), ("each with its location=",),
             "project.write_decisions(DECISIONS, tables=project.promoted_tables(TABLES))",
             do_next_runs=True,
             goal="each answer written into its prod copy's Table reference, which then has "
             "its `location=`",
             action="run the cell below.",
             done_when="each prod copy's Table reference leaves no Decision open"),
        Step("Create each table in prod", PERMISSION, ("each with its location=",),
             ("each made in prod",),
             "for table in project.promoted_tables(TABLES):\n"
             "    run_execute(project.load(table).create(), execute)",
             goal="each prod copy made in your Prod Database",
             action="run the cell below. It sends each prod copy's `create()` through your "
             "execute.",
             done_when="admin/sent.csv records a create of each prod copy"),
        Step("Write each table in prod", PERMISSION, ("each made in prod",),
             ("each written in prod",),
             "print(project.seed_tables(project.promoted_tables(TABLES), query=query,\n"
             "                          execute=execute))\n"
             "project.run_tables(tables=project.promoted_tables(TABLES), execute=execute)",
             goal="each prod copy's rows written in your Prod Database, each History table's "
             "past rows loaded first, its Seed: from its dev copy's original, or, where that "
             "has none, from its dev copy",
             action=PROD_SEED_ACTION + " Then `project.run_tables` sends each prod copy's "
             "`write()` through your execute.",
             done_when="admin/sent.csv records each prod copy written since it was last "
             "promoted"),
        Step("Refresh the Reference sheet and the Database modules", FILE_STEP,
             ("each written in prod",), ("each in the Reference sheet",),
             "project.refresh_reference_sheet(project.promoted_tables(TABLES))",
             do_next_runs=True,
             goal="each prod copy in the Reference sheet and in its Database module",
             action="run the cell below.",
             done_when="references/reference_sheet.csv is written again after each prod copy's "
             "Table reference last changed"),
    ),
    inputs=(Input("TABLES", [], 'the dev tables, by their names in your Dev Database, such '
                  'as ["mart_dev.daily_job_runs"]: left [], the run cells promote every '
                  "finished table not promoted yet, or changed in dev since, naming each and "
                  "why", starts=True),),
    databases=("DEV", "PROD"),
    about="Carries Saved tables from your Dev Database to your Prod Database.",
    checks=("Each dev table in `TABLES` has a prod copy: its Table folder in tables/ and its "
            "Table reference in references/.",
            "Each prod copy's Table reference has its `location=` and leaves no Decision open.",
            "admin/sent.csv records each prod copy created and written, and each History "
            "table seeded first.",
            "references/reference_sheet.csv lists each prod copy's columns.",
            "`project.check()` names no next step of this Workflow."),
)

# Build new Saved tables from scratch.
NEW_TABLE = Workflow(
    "new_table",
    start_materials=("the tables' names", "what each table should hold"),
    end_artifacts=("a dev Table folder whose logic loads", "written in dev",
                   "its Table reference", "each from a query compared with it"),
    steps=(
        Step("Make each Table folder, converting each table's query QUERIES gives",
             FILE_STEP, ("the tables' names",), ("a Table folder",),
             "project.new_table(TABLES, queries=QUERIES, query=query)", do_next_runs=True,
             goal="a Table folder for each table in `TABLES`: from its query, when `QUERIES` "
             "gives one, its logic written for you; else from a Template, its logic for you to "
             "write",
             action="run the cell below. If `QUERIES` gives a query, each table it reads that "
             "has no Table reference gets one first, from its DESCRIBE through your query, its "
             "Key proposed, as the references Workflow writes one: it names each file it "
             "added. Each query is converted as the convert Workflow converts one: in a batch "
             "of its own, named for its table, in `admin/workflows/convert/`; the batch moves "
             "to `finished/` once compared.",
             done_when="each table in `TABLES` has its Table folder in tables/"),
        Step("Write each table's logic in its Table notebook, and save it", DECISION,
             ("a Table folder", "what each table should hold"), ("its logic",),
             "for table in TABLES:\n"
             "    project.load(table).preview()  # says what stops it, if anything does",
             goal="logic in each Table notebook that loads, so its `preview()` builds",
             action="for each table in `TABLES`, open its Table notebook, in its Table "
             "folder. If `QUERIES` gives the table's query, "
             "its logic is written already, from that query: read its logic cell, the one "
             "whose first line is `# logic`, and each `# CONVERSION:` line in it, which "
             "`project.check()` lists too, and change nothing unless you want to, since step 8 "
             "compares its rows with the query's. If `QUERIES` gives it no query, fill in each "
             "`<...>` in its code cells as its text cell says, and save it. Then run the cell "
             "below: it says what stops each table's logic, if anything does.",
             done_when="the cell below runs with no error"),
        Step("Write each Table reference from its logic", FILE_STEP, ("its logic",),
             ("its Table reference",), "project.reference_from_logic(TABLES, query=query)",
             do_next_runs=True,
             goal="each table's Table reference written from its logic: its columns and types "
             "from `preview()`, its partition columns from `PARTITIONED_BY`, and the Key its "
             "logic makes",
             action="run the cell below. It names each TODO line each Table reference leaves, "
             "such as its docstring's first line, which waits on nothing. If it says it kept a "
             "Table reference, as it does for a table made from its query, that file is yours "
             "already, its columns written. Either way, open each Table reference it names, "
             "fill in each TODO line it names by hand, such as one line saying what one row "
             "is, and save the file, now or when you like: no step waits on them.",
             done_when="each table's Table reference in references/ lists its columns, no "
             "longer the stand-in new_table wrote"),
        Step("Answer each table's open Decisions in the decisions cell", DECISION,
             ("its Table reference",), ("each answer in the decisions cell",),
             decides=DEV_DECISIONS,
             goal="an answer to each open Decision of the new tables",
             action=RUN_THE_CHECK_CELL + "; then write each answer in the decisions cell, "
             "`DECISIONS`, by the table's name as `project.check()` writes it, then save the "
             "notebook.",
             done_when="the decisions cell answers each Decision `project.check()` names for "
             "these tables"),
        Step("Write each answer into its table's Table reference", FILE_STEP,
             ("each answer in the decisions cell",), ("a dev Table folder whose logic loads",),
             "project.write_decisions(DECISIONS, tables=TABLES)", do_next_runs=True,
             goal="each answer written into its table's Table reference",
             action="run the cell below.",
             done_when="each table's Table reference leaves no Decision open"),
        Step("Check each table's rows with preview(), which writes nothing", PERMISSION,
             ("a dev Table folder whose logic loads",), ("its rows, checked",),
             "for table in TABLES:\n"
             "    print(run_query(project.load(table).preview(), query))",
             goal="each table's rows read and checked before anything is written",
             action="run the cell below. It prints the rows each table's `preview()` gives, "
             "read through your query. `project.check()` names this step beside step 7.",
             done_when="you have read each table's rows, and they are the rows it should "
             "hold"),
        Step("Create and write each in dev", PERMISSION,
             ("its rows, checked", "its Table reference"),
             ("written in dev",),
             "for table in TABLES:\n"
             "    run_execute(project.load(table).create(), execute)\n"
             "print(project.seed_tables(TABLES, query=query, execute=execute))\n"
             "project.run_tables(tables=TABLES, execute=execute)",
             goal="each table made and written in your Dev Database, each History table's past "
             "rows loaded first, its Seed",
             action="run the cell below. It sends each table's `create()`, through your "
             "execute. " + SEED_ACTION.removeprefix("run the cell below. ") + " Then "
             "`project.run_tables` sends each table's `write()`, through your execute.",
             done_when="admin/sent.csv records each table written"),
        Step("Compare each table made from a query with its query", PERMISSION,
             ("written in dev",), ("each from a query compared with it",),
             "for name in QUERIES:\n"
             "    print(project.compare_batch(name, query=query))",
             goal="each table made from a query checked against its query",
             action="run the cell below. `project.compare_batch` compares each with its query, "
             "through your query, and writes the result in its `conversion/compare.md`. If "
             "`QUERIES` gives no query, this step is done once step 7 is.",
             done_when="each table made from a query has a `conversion/compare.md` that "
             "holds a result. A result that failed, or a table not compared, stops nothing: "
             "its `compare.md` says so first, and promote promotes it all the same, naming it, "
             "as promoting is your call"),
    ),
    inputs=(Input("TABLES", [], 'the new tables, by their names in the warehouse, such as '
                  '["mart_dev.daily_job_runs"]', starts=True),
            Input("QUERIES", {}, "each table's query, by its name without its database, as "
                  "Hive text or a .hql file in admin/workflows/new_table/, such as "
                  '{"daily_job_runs": "daily_job_runs.hql"} for mart_dev.daily_job_runs: it is '
                  "made in your Dev Database, its logic written from its query")),
    about="Makes a Table folder for each new Saved table: from its query, when QUERIES gives "
    "one, its logic written for you; else from a Template, its logic for you to write. A "
    "Building block, a piece several notebooks share, is made with project.new_block(...).",
    checks=("Each table in `TABLES` has its Table folder in tables/, and its step 2 cell runs "
            "with no error.",
            "Each table's Table reference lists its columns and leaves no Decision open.",
            "admin/sent.csv records each table created and written.",
            "Each table made from a query has a `conversion/compare.md` that holds a result, "
            "one that failed or wasn't compared saying so first.",
            "`project.check()` names no next step of this Workflow."),
)

# Add Table references for tables a Project reads.
REFERENCES = Workflow(
    "references",
    start_materials=("table names your query can DESCRIBE",),
    end_artifacts=("filled-in Table references", "the Reference sheet", "the Database modules"),
    steps=(
        Step("Write the Table references from DESCRIBE", PERMISSION,
             ("table names your query can DESCRIBE",), ("Table references with TODO lines",),
             "project.add_references(TABLES, query=query)",
             goal="a Table reference for each table in `TABLES`, its columns and their types "
             "read from its DESCRIBE, and its Key proposed and checked",
             action="run the cell below. It reads each table's DESCRIBE, counts the distinct "
             "values of each id column on its latest Partition, and checks the Key it proposes "
             "with `check_key`, all through your query, and writes only files.",
             done_when="each table in `TABLES` has its Table reference in references/"),
        Step("Answer each table's open Decisions in the decisions cell", DECISION,
             ("Table references with TODO lines",), ("each answer in the decisions cell",),
             decides=SOURCE_DECISIONS,
             goal="an answer to each table's open Key: the Key step 1 proposed, accepted, or "
             "the columns whose values name exactly one row, or None when no columns do",
             action=RUN_THE_CHECK_CELL + "; then fill in each `<FILL IN>` in it, if any, and "
             "save the notebook. Step 1 proposed a Key for each table it could, from its "
             "columns and a count of each id column's distinct values, and checked it with "
             "`check_key`, printing each verdict. A proposed Key is pasted as it is, which "
             "accepts it; for two tables or more, `\"all_tables\": {\"key\": \"proposed\"}` "
             "accepts each. If no Key was proposed for a table, or its verdict says it "
             "repeats, then write its Key in place of its `<FILL IN>`, as a list such as "
             "`[\"run_id\"]`, or None when no columns name one row; how-to 21 shows how to "
             "check one with `check_key` first.",
             done_when="the decisions cell answers each Key `project.check()` names for these "
             "tables"),
        Step("Write each answer into its table's Table reference", FILE_STEP,
             ("each answer in the decisions cell",), ("filled-in Table references",),
             "project.write_decisions(DECISIONS, tables=TABLES)", do_next_runs=True,
             goal="each answer written into its table's Table reference",
             action="run the cell below. Step 1 proposed each Table reference's first line, "
             "what one row is, from its Key, and its `does_not_add_up=`, the columns whose "
             "names say their values can't be added up across rows, such as an average, each "
             "marked `# proposed`; writing a Key proposes its first line again. Read them, and "
             "change any that is wrong, such as a distinct count no name gives away. The cell "
             "names each TODO line left, as a table with no Key keeps its first line's; no "
             "step waits on them, so fill each in when you like.",
             done_when="each table's Table reference leaves no Key open"),
        Step("Refresh the Reference sheet and the Database modules", FILE_STEP,
             ("filled-in Table references",),
             ("the Reference sheet", "the Database modules"),
             "project.refresh_reference_sheet(TABLES)", do_next_runs=True,
             goal="each table in the Reference sheet and in its Database module",
             action="run the cell below. If you change a Table reference after it, such as "
             "filling in a TODO line, then run it again: `project.check()` names this step "
             "again, saying which Table reference changed.",
             done_when="references/reference_sheet.csv is written again after each table's "
             "Table reference last changed"),
    ),
    inputs=(TABLES_INPUT,),
    about="Writes a Table reference for each table your Project reads, from its DESCRIBE.",
    checks=("Each table in `TABLES` has its Table reference in references/, and leaves no Key "
            "open.",
            "references/reference_sheet.csv lists each table's columns.",
            "`project.check()` names no next step of this Workflow."),
)

# Carry a Project to a new Toolbox version.
UPGRADE = Workflow(
    "upgrade",
    start_materials=("a Project at an older version", "the new Toolbox copied in"),
    end_artifacts=("the Project at the new version", "every UPGRADE mark dealt with"),
    steps=(
        Step("Upgrade the Project's files", FILE_STEP,
             ("a Project at an older version", "the new Toolbox copied in"),
             ("the Project at the new version", "UPGRADE marks"), "project.upgrade()",
             do_next_runs=True,
             goal="the Project's files carried to the Toolbox version you copied in, each file "
             "it changes archived first",
             action="restart the kernel, then run the cell below.",
             done_when="admin/project_version.txt names the Toolbox version you copied in"),
        Step("Make each change an UPGRADE mark asks for, and delete the mark", DECISION,
             ("UPGRADE marks",), ("every UPGRADE mark dealt with",),
             goal="each change the Upgrade left for you made",
             action="go to each `# UPGRADE` mark, which the Upgrade's report names, "
             "`admin/upgrade_<version>.md` lists and `project.check()` lists, make the change "
             "it asks for, then delete the mark. If a mark in `admin/databases.py` asks for "
             "your Dev and Prod Databases' names, naming them renames nothing: each Saved "
             "table made before keeps its name and its folder.",
             done_when="no `# UPGRADE` mark is left in the Project's own files"),
    ),
    about="Carries the Project's files to the Toolbox you copied in, once you have restarted "
    "the kernel.",
    run_with=(),
    checks=("admin/project_version.txt names the Toolbox version you copied in.",
            "No `# UPGRADE` mark is left in the Project's own files.",
            "`project.check()` lists no UPGRADE mark and no upgrade to make."),
)

# Change a Saved table in the warehouse.
CHANGE_A_SAVED_TABLE = Workflow(
    "change_a_saved_table",
    start_materials=("a Saved table", "the change wanted"),
    end_artifacts=("the change sent", "the change logged"),
    steps=(
        Step("Write the change", DECISION,
             ("a Saved table", "the change wanted"), ("the change written",),
             "from sqlglot_composer import between, equals, unchecked_hive  # where= takes a "
             "Condition\n"
             "table = project.table_reference(TABLE)\n"
             '# such as where=equals(table.dt, "2026-09-24"), or a range of days,\n'
             '# where=between(table.dt, "2026-09-01", "2026-09-30"), dt its partition column\n'
             "change = admin.drop_partitions(table, where=...)  "
             "# or another, or unchecked_hive(...)",
             goal="`change`, what makes the change you want to `TABLE`: an Admin statement, "
             "an Unchecked statement, or a list of Statements to send in turn",
             action="in the cell below, write the Partitions to change in place of the `...` "
             "in `where=...`, or call another Admin statement in place of "
             "`admin.drop_partitions` (`help(admin)` lists them). Where no admin function does "
             "the job, write `change = unchecked_hive(...)`, the Hive of one command, in place "
             "of that line: an Unchecked statement is sent as you wrote it, with no check "
             "inside it, so read its Hive in step 2. `change` may also be a list of "
             "Statements, sent in turn: `[unchecked_hive(...), unchecked_hive(...)]` for "
             "several commands, or what `admin.move_to_own_folder(table, query=query)` gives, "
             "the first half of a move, which step 3 says how to finish. Then run the "
             "cell.",
             done_when="the cell sets `change` with its arguments, no `...` left, and runs "
             "with no error"),
        Step("Print its Hive, and run the check its Check first line names", PERMISSION,
             ("the change written",), ("its Hive, read and checked",),
             "show_hive(change)\n"
             'print(query("SHOW PARTITIONS " + TABLE))',
             goal="the change's Hive read and checked before you send it",
             action="run the cell below. It prints the change's Hive, with what it changes and "
             "its `Check first` line, then sends the check that line names through your "
             "query, a `SHOW PARTITIONS` for `admin.drop_partitions`, and prints what it "
             "reads. For a list, it prints each Statement. If you wrote another Admin "
             "statement in step 1, first write the check its "
             '`Check first` line names in place of `"SHOW PARTITIONS "`, such as '
             '`"DESCRIBE FORMATTED "` for `admin.drop_table` or `"DESCRIBE "` for '
             "`admin.add_columns`. An Unchecked statement, and the move, print no `Check "
             "first` line: write the check that suits the change, such as `SHOW PARTITIONS` "
             "or `DESCRIBE FORMATTED`. Read the Hive and the rows the check prints. The "
             "Example database holds no Saved table, so on it the check stops, naming the "
             "table it can't find: run this step at work.",
             done_when="that check shows the change reaches only what you mean it to"),
        Step("Send it, then any check after it, such as admin.check_the_copy", PERMISSION,
             ("its Hive, read and checked",),
             ("the change sent", "the change logged"),
             "for each in change if isinstance(change, list) else [change]:\n"
             "    run_execute(each, execute)\n"
             "project.record_lineage_state()",
             goal="the change made in the warehouse, and logged",
             action="run the cell below. It sends `change` through your execute, each "
             "Statement of a list in turn, then records the Project's Lineage state. If step "
             "2's Hive said a Session setting is needed first, as it does before the move's "
             "copy of the rows, write this line above the `for` in this cell, once: "
             '`run_execute(hive_settings("dynamic_partitions"), execute)`. Then run any check '
             "after it. The move has one: write `change = admin.check_the_copy(table, "
             "query=query)` in step 1's cell in place of `admin.move_to_own_folder` (that "
             "cell then reads through your query, though step 1 is a decision), run it, and "
             "run steps 2 and 3 again, to read and send the Statements that finish the move. "
             "If it stops the move, naming a Partition that differs, write "
             "`admin.move_to_own_folder` in step 1 again, run steps 2 and 3 to send the copy "
             "again, then check again. The move is done once those last Statements are sent.",
             done_when="admin/sent.csv records the Admin statement, or the Unchecked "
             "statement, on `TABLE`, and admin/admin_log.md logs it"),
    ),
    inputs=(Input("TABLE", "", 'the Saved table to change, such as "mart.daily_job_runs"',
                  starts=True),),
    about="Changes a Saved table in the warehouse with one of the admin module's Admin "
    "statements, or with Hive of your own where none does the job, each logged in "
    "admin/admin_log.md.",
    run_with=("query", "execute", "change"),
    checks=("Step 1's cell sets `change` with its arguments, no `...` left.",
            "admin/sent.csv records the Admin statement, or the Unchecked statement, on "
            "`TABLE`, and admin/admin_log.md logs it.",
            "You ran the check its `Check first` line names, and any check after it.",
            "`project.check()` names no next step of this Workflow."),
)

# Make a Scheduled run's notebook: project.new_scheduled_run, moved here from
# admin/scheduled_runs.ipynb (Toolbox 8.7), adding nothing to it.
SCHEDULE = Workflow(
    "schedule",
    start_materials=("the Scheduled run's name",),
    end_artifacts=("the Scheduled run's notebook",),
    steps=(
        Step("Make the Scheduled run's notebook", FILE_STEP,
             ("the Scheduled run's name",), ("the Scheduled run's notebook",),
             "project.new_scheduled_run(NAME)", do_next_runs=True,
             goal="the notebook of the Scheduled run `NAME` names, "
             "scheduled_runs/<name>/<name>.ipynb, made from admin/templates/scheduled_run.py "
             "and registered",
             action="run the cell below. It refuses a name already taken, or one Python "
             "can't import. Once the run's notebook is there, this step is done, and running "
             "the cell again is refused, as the name is taken. Then open the run's notebook "
             "and fill in its `<...>`: its parameters, its connection and the Statements it "
             "runs, as its own text cell says.",
             done_when="scheduled_runs/<name>/<name>.ipynb is there"),
    ),
    inputs=(Input("NAME", "", 'the Scheduled run\'s name, a Python name such as "weekly", '
                  "or a list of them", starts=True),),
    about="Makes a Scheduled run, a notebook an outside scheduler runs top to bottom, from "
    "admin/templates/scheduled_run.py: you fill in its cells in its own notebook, in "
    "scheduled_runs/.",
    run_with=(),
    checks=("scheduled_runs/<name>/<name>.ipynb is there for each name in `NAME`.",
            "`project.check()` names no next step of this Workflow."),
)

WORKFLOWS = (CONVERT, PROMOTE, NEW_TABLE, REFERENCES, UPGRADE, CHANGE_A_SAVED_TABLE, SCHEDULE)
