"""The usability loop's scenarios of SQL Builder: the files each gives, its key, and its right
path (toolbox-9-build ticket 71). `usability_scenario_files.py` builds them into
`tools/usability_scenarios/` with the rest.

Five people use it: B1 sets it up for others, B2 asks a question of two CSVs, B3 changes
someone's query, B4 wants the SQL of a PivotTable, and B5, a week after B2, goes on from what
was saved. Each key's rows are worked out here in Python from the rows given, never by SQL
Builder.

`RIGHT_ENDS` reaches each job's end as a person who does it right does, pressing, typing and
choosing through `usability_notebook.py`, and `WRONG_ENDS` a likely wrong turn of each. The
suite plays both on every push, so a button renamed, or a page that sends a person astray,
fails there.
Every word of a control they name is in "The words on the screen", below, alone: a control
renamed is one line changed here.
"""

from __future__ import annotations

import contextlib
import datetime
import io
import json
import re
import shutil
import tempfile
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

import export_clean
import notebook_runner
import openpyxl
import pivot_tables
import usability_builder
from openpyxl.worksheet.table import Table as ExcelTable
from usability_builder import WORK
from workflow_warehouse import SavedWarehouse

from sqlglot_composer import onboarding

# --- The words on the screen ------------------------------------------------------------------

TABLES, STEPS, SAVE, READ_SQL = "Tables", "Steps", "Save", "Read SQL"
UPLOAD, OPEN_SAVED = "Upload a CSV", "Open a saved Excel file"
FILTER, JOIN, GROUP, NEW_COLUMN = "Filter", "Join", "Group and total", "New column"
KEEP_FIRST, TAKE_OUT = "Keep the first rows of each group", "Take this step out"
STEP = "Step"
JOIN_THE_TABLE, MATCH, MATCHED = "Join the table", "where", "="
TOTAL, OF, BY, DIRECTION = "Total 1", "of", "by", "by > 2"
NEWEST_FIRST, OLDEST_FIRST = "newest or largest first", "oldest or smallest first"
NEW_NAME, FORMULA = "The new column's name", "Its formula"
SAVED_AS, SAVE_SQL, SAVE_ALL = "The table you save is called", "Save SQL", "Save all"
SQL_TO_DRAW, DRAW, PUT_IN = "SQL to draw", "Draw this SQL", "Put it in my drawing"
OPEN_A_WORKBOOK = "Open SQL or a workbook"


def condition(number: int) -> tuple[str, str]:
    """A Filter's condition: the list of its column, and the field of its value."""
    return f"Condition {number}", f"Condition {number} > 4"


def step(number: int, label: str) -> str:
    """A step as the list of steps says it."""
    return f"Step {number}, {label}"


# --- B2: two CSVs, their names no names of Hive's ---------------------------------------------

SALES_CSV, STORES_CSV = "Sales 2026.csv", "Store list.csv"
SALES_HEADER = ("Order ID", "Store", "Sale date", "Amount ($)", "Status")
STORES_HEADER = ("Store", "Region", "Opened")
# The same, as SQL Builder's README says a name Hive can't take is written.
SALES, STORES = "sales_2026", "store_list"
SALES_COLUMNS = ["order_id", "store", "sale_date", "amount", "status"]
STORES_COLUMNS = ["store", "region", "opened"]
STORE_ROWS = [("Leeds", "North", "2019-04-01"), ("York", "North", "2021-06-15"),
              ("Dover", "South", "2018-02-20"), ("Hove", "South", "2022-09-05"),
              ("Bath", "West", "2020-01-10")]
SALES_ROWS = [
    (1001, "Leeds", "2026-11-02", 120.5, "PAID"), (1002, "Dover", "2026-11-02", 80, "PAID"),
    (1003, "Bath", "2026-11-03", 45.25, "REFUNDED"), (1004, "York", "2026-11-04", 60, "PAID"),
    (1005, "Hove", "2026-11-05", 210, "PAID"),
    (1006, "Leeds", "2026-11-06", 15.75, "CANCELLED"),
    (1007, "Bath", "2026-11-07", 99.5, "PAID"), (1008, "Dover", "2026-11-09", 35, "REFUNDED"),
    (1009, "York", "2026-11-10", 72.25, "PAID"), (1010, "Bath", "2026-11-11", 140, "PAID"),
    (1011, "Leeds", "2026-11-12", 88, "PAID"), (1012, "Hove", "2026-11-13", 51.5, "CANCELLED"),
    (1013, "Dover", "2026-11-14", 64.75, "PAID"), (1014, "York", "2026-11-16", 30, "REFUNDED"),
]
PAID = "PAID"
REGION_SALES, LATEST_ORDERS = "region_sales", "latest_orders"
DATABASE = "shop"


def csv_text(header: tuple[str, ...], rows: list[tuple[object, ...]]) -> str:
    """Rows as a CSV, none of whose cells holds a comma or a quote."""
    lines = [",".join(map(str, row)) for row in [header, *rows]]
    return "\n".join([*lines, ""])


SALES_FILES = {SALES_CSV: csv_text(SALES_HEADER, SALES_ROWS),
               STORES_CSV: csv_text(STORES_HEADER, STORE_ROWS)}


def table_held(columns: list[str], rows: list[tuple[object, ...]]) -> dict[str, object]:
    return {"columns": columns, "rows": [list(row) for row in rows]}


SALES_TABLES = {SALES: table_held(SALES_COLUMNS, SALES_ROWS),
                STORES: table_held(STORES_COLUMNS, STORE_ROWS)}


def region_sales_rows() -> dict[str, object]:
    """What each region sold, of the orders paid."""
    region_of = {store: region for store, region, _ in STORE_ROWS}
    sold: dict[str, float] = defaultdict(float)
    for _, store, _, amount, status in SALES_ROWS:
        if status == PAID:
            sold[region_of[store]] += amount
    return table_held(["region", "total_sales"], sorted(sold.items()))


def latest_orders_rows() -> dict[str, object]:
    """The latest order paid in each region, whole, with its region."""
    region_of = {store: region for store, region, _ in STORE_ROWS}
    latest: dict[str, tuple[object, ...]] = {}
    for row in SALES_ROWS:
        region = region_of[row[1]]
        if row[4] == PAID and (region not in latest or row[2] > latest[region][2]):
            latest[region] = (*row, region)
    return table_held([*SALES_COLUMNS, "region"], [latest[each] for each in sorted(latest)])


def warehouse_tables_hive() -> str:
    """Hive that makes the two tables in a warehouse's DATABASE, with the CSVs' rows, each
    selected from one row of a table the warehouse has."""
    types = {SALES: "order_id BIGINT, store STRING, sale_date STRING, amount DOUBLE, status "
                    "STRING", STORES: "store STRING, region STRING, opened STRING"}
    made = []
    for name, columns in types.items():
        held = SALES_TABLES[name]
        selects = []
        for row in held["rows"]:
            cells = [f"{cell!r} AS {column}"
                     for cell, column in zip(row, held["columns"], strict=True)]
            selects.append(f"SELECT {', '.join(cells)} FROM ops.jobs WHERE job_id = 1")
        made.append(f"CREATE TABLE {DATABASE}.{name} ({columns});\n"
                    f"INSERT INTO TABLE {DATABASE}.{name}\n"
                    + "\nUNION ALL\n".join(selects) + ";\n")
    return "\n".join(made)


# --- B3: someone else's query of two CTEs, and the two tables it reads ------------------------

ORDERS_CSV, STAFF_CSV = "shop.orders.csv", "shop.staff.csv"
ORDERS_COLUMNS = ["order_id", "store_id", "order_day", "status", "amount"]
STAFF_COLUMNS = ["person_id", "store_id", "left_day"]
ORDERS_ROWS = [
    (1, 10, "2026-07-30", "PAID", 40), (2, 10, "2026-08-01", "PAID", 25.5),
    (3, 20, "2026-08-15", "PAID", 60), (4, 20, "2026-08-20", "REFUNDED", 12),
    (5, 30, "2026-08-31", "PAID", 33), (6, 10, "2026-09-01", "PAID", 80),
    (7, 20, "2026-09-03", "PAID", 14.5), (8, 30, "2026-09-05", "REFUNDED", 90),
    (9, 30, "2026-09-09", "PAID", 21), (10, 10, "2026-09-12", "CANCELLED", 70),
    (11, 20, "2026-09-20", "PAID", 45), (12, 10, "2026-09-25", "PAID", 10),
]
STAFF_ROWS = [(1, 10, ""), (2, 10, ""), (3, 10, "2026-05-01"), (4, 20, ""), (5, 30, ""),
              (6, 30, ""), (7, 30, ""), (8, 20, "2026-02-11")]
FROM_DAY, FROM_DAY_WANTED = "2026-09-01", "2026-08-01"
STORE_REPORT = "store_report"
STORE_REPORT_SQL = f"""-- Paid orders and people of each store. Ask Priya before you change it.
WITH paid AS (
  SELECT store_id, SUM(amount) AS sales, COUNT(*) AS orders
  FROM shop.orders
  WHERE status = 'PAID' AND order_day >= '{FROM_DAY}'
  GROUP BY store_id
),
staffed AS (
  SELECT store_id, COUNT(*) AS people
  FROM shop.staff
  WHERE left_day IS NULL
  GROUP BY store_id
)
SELECT paid.store_id, paid.sales, paid.orders, staffed.people
FROM paid
JOIN staffed ON paid.store_id = staffed.store_id
"""
STORE_TABLES = {"orders": table_held(ORDERS_COLUMNS, ORDERS_ROWS),
                "staff": table_held(STAFF_COLUMNS, [(person, store, left or None)
                                                    for person, store, left in STAFF_ROWS])}


STORE_FILES = {ORDERS_CSV: csv_text(tuple(ORDERS_COLUMNS), ORDERS_ROWS),
               STAFF_CSV: csv_text(tuple(STAFF_COLUMNS), STAFF_ROWS),
               f"{STORE_REPORT}.sql": STORE_REPORT_SQL}


def store_report_rows() -> dict[str, object]:
    """Priya's report with orders from the earlier day on, and each store's sales a person."""
    paid: dict[int, list[float]] = defaultdict(list)
    for _, store, day, status, amount in ORDERS_ROWS:
        if status == PAID and day >= FROM_DAY_WANTED:
            paid[store].append(amount)
    rows = []
    for store in sorted(paid):
        people = len([left for _, place, left in STAFF_ROWS if place == store and not left])
        sales = sum(paid[store])
        rows.append((store, sales, len(paid[store]), people, sales / people))
    return table_held(["store_id", "sales", "orders", "people", "sales_per_person"], rows)


# --- B4: a workbook with a PivotTable ---------------------------------------------------------

RUN_MINUTES, RUN_MINUTES_BOOK = "run_minutes", "run_minutes.xlsx"
RUNS_TABLE = "runs"
RUNS_COLUMNS = ("run_id", "job_id", "status", "duration_mins")
RUNS_HIVE = f"SELECT {', '.join(RUNS_COLUMNS)} FROM ops.job_runs ORDER BY run_id"
PIVOT = pivot_tables.Pivot(
    RUNS_TABLE, ("status",), (pivot_tables.Value("duration_mins", name="Minutes"),
                              pivot_tables.Value("run_id", "count", name="Runs")))


def runs_rows() -> list[tuple[object, ...]]:
    return pivot_tables.example_database_rows(RUNS_HIVE)


def run_minutes_workbook() -> bytes:
    """A workbook of runs, an Excel Table, with a PivotTable of their minutes, as Excel saves
    one."""
    rows = runs_rows()
    worked = pivot_tables.work_out((PIVOT,), (), {RUNS_TABLE: pivot_tables.Source(
        RUNS_TABLE, RUNS_COLUMNS, tuple(rows), RUNS_HIVE)})
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Runs"
    for row in [RUNS_COLUMNS, *rows]:
        sheet.append(row)
    sheet.add_table(ExcelTable(displayName=RUNS_TABLE, ref=f"A1:D{len(rows) + 1}"))
    pivot_sheet = workbook.create_sheet(PIVOT.sheet)
    for place, value in worked.pivots[0].cells.items():
        pivot_sheet[place] = value
    # The time it was built, the same on each build.
    workbook.properties.created = workbook.properties.modified = datetime.datetime(2026, 12, 24)
    saved = io.BytesIO()
    workbook.save(saved)
    return pivot_tables.with_pivots(saved.getvalue(), worked)


def run_minutes_files() -> dict[str, bytes]:
    return {RUN_MINUTES_BOOK: run_minutes_workbook()}


def run_minutes_rows() -> dict[str, object]:
    """What the PivotTable shows of each status."""
    minutes: dict[str, list[int]] = defaultdict(list)
    for _, _, status, duration in runs_rows():
        minutes[status].append(duration)
    return table_held(["status", "minutes", "runs"],
                      [(status, sum(each), len(each)) for status, each in minutes.items()])


# --- What each run may leave ------------------------------------------------------------------

# Where a person at the notebook leaves a file: the notebook, its two folders, and no other.
NOTEBOOK_PLACES = [f"{WORK}/*.ipynb", f"{WORK}/inputs/*", f"{WORK}/outputs/*"]


def saved_key(name: str, tables: dict[str, object], wanted: dict[str, object]
              ) -> dict[str, object]:
    """The key of a query saved: its rows, on the tables given."""
    return {"folder": f"{WORK}/outputs", "tables": tables, "queries": {name: wanted}}


# --- The right path of each, and a wrong one --------------------------------------------------

DRAW_NOTEBOOK = f"{WORK}/draw.ipynb"
FIRST_CELL = "from sql_builder import SQLBuilder\n\nSQLBuilder()"
# The same, where the whole Toolbox is there.
TOOLBOX_CELL = FIRST_CELL.replace("sql_builder", "sqlglot_composer")
OPENED = [["open", DRAW_NOTEBOOK], ["cell", FIRST_CELL]]


def given(name: str) -> str:
    return f"from_your_team/{name}"


def filter_put_in(number: int, column: str, value: str) -> list[list[str]]:
    """The panel open's condition `number`, that a column is a value."""
    where, typed = condition(number)
    return [["choose", where, column], ["type", typed, value]]


def region_sales_path(status: str = PAID) -> list[list[str]]:
    """B2's: the two files loaded, a filter, a join and a total."""
    return [
        *OPENED, ["upload", UPLOAD, given(SALES_CSV)], ["tick", SALES_CSV],
        ["upload", UPLOAD, given(STORES_CSV)], ["tick", STORES_CSV], ["tab", STEPS],
        ["press", FILTER], *filter_put_in(1, "Status", status),
        ["press", JOIN], ["choose", JOIN_THE_TABLE, STORES], ["choose", MATCH, "Store"],
        ["choose", MATCHED, "Store"], ["tick", "Region"],
        ["press", GROUP], ["untick", "order_id"], ["tick", "Region"],
        ["choose", OF, "amount"], ["type", TOTAL, "total_sales"],
        ["tab", SAVE], ["type", SAVED_AS, REGION_SALES], ["press", SAVE_ALL]]


def store_report_path(day: str = FROM_DAY_WANTED) -> list[list[str]]:
    """B3's: the two files loaded, the query drawn, one condition changed and a column
    added."""
    return [
        *OPENED, ["upload", UPLOAD, given(ORDERS_CSV)], ["tick", ORDERS_CSV],
        ["upload", UPLOAD, given(STAFF_CSV)], ["tick", STAFF_CSV],
        ["tab", READ_SQL], ["paste", SQL_TO_DRAW, given(f"{STORE_REPORT}.sql")],
        ["press", DRAW], ["press", PUT_IN], ["tab", STEPS],
        ["choose", STEP, step(1, FILTER)], ["type", condition(2)[1], day],
        ["press", NEW_COLUMN],
        ["type", NEW_NAME, "sales_per_person"], ["type", FORMULA, "[@sales]/[@people]"],
        ["tab", SAVE], ["type", SAVED_AS, STORE_REPORT], ["press", SAVE_SQL]]


def run_minutes_path(name: str = RUN_MINUTES) -> list[list[str]]:
    """B4's: the workbook opened, its PivotTable's SQL put in the drawing and saved."""
    return [
        *OPENED, ["tab", READ_SQL], ["upload", OPEN_A_WORKBOOK, given(RUN_MINUTES_BOOK)],
        ["press", PUT_IN], ["tab", SAVE], ["type", SAVED_AS, name], ["press", SAVE_SQL]]


def latest_orders_path(direction: str = NEWEST_FIRST) -> list[list[str]]:
    """B5's first part: the drawing saved last week opened, and its total put out for each
    region's latest order."""
    return [
        ["open", DRAW_NOTEBOOK], ["rerun", "1"], ["tab", SAVE],
        ["upload", OPEN_SAVED, f"{WORK}/outputs/{REGION_SALES}.xlsx"], ["tab", STEPS],
        ["choose", STEP, step(3, GROUP)], ["press", TAKE_OUT], ["press", KEEP_FIRST],
        ["untick", "order_id"], ["tick", "Region"], ["choose", BY, "sale_date"],
        ["choose", DIRECTION, direction],
        ["tab", SAVE], ["type", SAVED_AS, LATEST_ORDERS], ["press", SAVE_ALL]]


def region_sales_without_its_filter() -> list[list[str]]:
    """B2's, a wrong turn: every order added up, those not paid too."""
    path = region_sales_path()
    at = path.index(["press", FILTER])
    return path[:at] + path[at + 3:]


def play_and_save(acts: list[list[str]]) -> Callable[[Path], None]:
    """An end reached at the notebook alone."""
    def reach(run: Path) -> None:
        usability_builder.play(run, acts)
    return reach


def set_up_a_repo(ignored: list[str]) -> Callable[[Path], None]:
    """B1's end: the empty folder made a repo that holds SQL Builder, as its README's steps 1
    and 2 say but for the push, `ignored` its .gitignore's lines; then its steps 3 to 5, in a
    notebook there."""
    def reach(run: Path) -> None:
        work, folder = run / WORK, usability_builder.SQL_BUILDER
        export_clean.git(run, "init", WORK)
        shutil.copytree(usability_builder.toolbox_in(run / "main") / folder, work / folder,
                        ignore=shutil.ignore_patterns("__pycache__"))
        (work / ".gitignore").write_text("".join(f"{line}\n" for line in ignored),
                                         encoding="utf-8")
        export_clean.git(work, "add", ".")
        export_clean.git(work, "-c", "user.name=Sam", "-c", "user.email=sam", "commit", "-m",
                         "Add SQL Builder")
        usability_builder.play(run, [
            ["open", DRAW_NOTEBOOK],
            ["cell", f"%pip install -r {folder}/requirements.txt"],
            ["restart"], ["cell", FIRST_CELL]])
    return reach


def latest_orders_table(direction: str) -> Callable[[Path], None]:
    """B5's end: the drawing changed and saved, the note left, and, by the line it copies from
    the screen, the table made and written in the owner's Project."""
    def reach(run: Path) -> None:
        import usability_scenario_files as others  # it imports this file

        screen = usability_builder.play(run, latest_orders_path(direction))
        (run / "my_work" / "note.txt").write_text(
            f"{WORK}/outputs/{LATEST_ORDERS}.hql\n{screen}", encoding="utf-8")
        root = run / "my_project"
        shutil.copy(run / WORK / "outputs" / f"{LATEST_ORDERS}.hql", root / "admin")
        [line] = re.findall(r"onboarding\.convert\(.*?query=query\)", screen)
        warehouse = SavedWarehouse(run / "_loop" / "warehouse.json")
        with others.at_the_project(root, warehouse):
            with contextlib.chdir(root / "admin"):
                notebook_runner.run_cell(
                    line.replace("query=query", f'query=query, database="{DATABASE}"'),
                    {"onboarding": onboarding, "query": warehouse.query})
            others.make_and_write(root, [f"{others.DEV}.{LATEST_ORDERS}"], warehouse)
    return reach


RIGHT_ENDS: dict[str, Callable[[Path], None]] = {
    "B1": set_up_a_repo(usability_builder.IGNORED),
    "B2": play_and_save(region_sales_path()), "B3": play_and_save(store_report_path()),
    "B4": play_and_save(run_minutes_path()), "B5": latest_orders_table(NEWEST_FIRST)}
# A likely wrong turn of each: people's rows not kept out of Git, no filter, the day left as it
# was, the name the workbook gave left, and the oldest row in place of the latest.
WRONG_ENDS: dict[str, Callable[[Path], None]] = {
    "B1": set_up_a_repo([]), "B2": play_and_save(region_sales_without_its_filter()),
    "B3": play_and_save(store_report_path(FROM_DAY)),
    "B4": play_and_save(run_minutes_path("result")),
    "B5": latest_orders_table(OLDEST_FIRST)}


def draw_notebook_text() -> str:
    """The notebook last week's person left, its first cell typed."""
    cell = {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": TOOLBOX_CELL.splitlines(keepends=True)}
    return json.dumps({"cells": [cell], "metadata": {}, "nbformat": 4, "nbformat_minor": 4},
                      indent=1)


def last_weeks_files() -> dict[str, bytes]:
    """What B2's right path left, which B5 starts from: its notebook, and each file saved."""
    with tempfile.TemporaryDirectory() as place:
        run = Path(place)
        (run / "_loop").mkdir()
        usability_builder.set_up_the_folder("alone", usability_builder.ROOT, run)
        usability_builder.give_a_notebook(run)
        (run / "from_your_team").mkdir()
        for name, text in SALES_FILES.items():
            (run / given(name)).write_text(text, encoding="utf-8")
        usability_builder.play(run, region_sales_path())
        return {path.name: path.read_bytes() for path in (run / WORK / "outputs").iterdir()}
