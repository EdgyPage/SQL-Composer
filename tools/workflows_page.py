"""Write the Workflows overview, `docs/main/workflows.html`: every Workflow in one drawing, an
arrow for each hand-off, and, for the one you click, its call, its steps and its common
tripping points (Toolbox 8.7, ticket 07; toolbox-9-build ticket 30).

Run it on `dev` after changing a Workflow's call or steps, a hand-off or a tripping point:

    .venv/Scripts/python tools/workflows_page.py

A test fails while the committed page differs from what this writes.

The page is high level by the user's words: "Don't include all documentation, that's what the
search documents for Copilot are for. High level to bullet points." So each Workflow shows the
one call that does it, what it starts from and ends with, a few steps and a few tripping
points; each links its how-to for the rest.

- **The boxes** (`BOXES`) are the actions the README's "The Workflows" lists, and SQL Builder,
  which a table can be drawn in. **What each says** (`PART_TEXTS`), **the hand-offs**
  (`HAND_OFFS`) and **the tripping points** (`TRIPPING_POINTS`) are written here by hand, the
  tripping points drawn from the usability rounds' findings in
  `.eval-local/usability/results.md`: what tripped a run, said as what to do.
- **The page** is built with the page module, `sqlglot_composer/sql_builder/html_page.py`: its
  tokens, base CSS, legend and drawing script, which lights up a box's path when it is clicked.
  Its own script shows the clicked box's part of the side panel. With scripts off, every part
  shows, one under another.
"""

from __future__ import annotations

import html
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import toolbox_registry  # noqa: E402

from sqlglot_composer.sql_builder import html_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PAGE_PATH = ROOT / toolbox_registry.DOCS_ON_DEV / "workflows.html"
HOW_TOS = ROOT / "worked_examples" / "how_to"


class Box(NamedTuple):
    """One box of the drawing: its name, its title and the line under it; its column and row, a
    row's half a step apart; its kind, as html_page.KINDS names it; and the how-to that walks
    through it in full, by its link."""

    name: str
    title: str
    says: str
    column: int
    row: float
    kind: str
    how_to: str


BOXES = (
    Box("add_table", "add_table", "a source table, or one of your own", 0, 0, "workflow",
        "add_your_tables_references"),
    Box("builder", "SQL Builder", "draw a table's logic, in a notebook", 0, 2, "excel",
        "convert_an_excel_workbook"),
    Box("convert", "convert", "someone else's Hive, into dev", 1, 1, "workflow",
        "convert_someone_elses_hive"),
    Box("convert_workbook", "convert_workbook", "an Excel workbook, into dev", 1, 2, "workflow",
        "convert_an_excel_workbook"),
    Box("compare", "compare", "your rows beside the original's", 2, 1.5, "workflow",
        "convert_someone_elses_hive"),
    Box("change", "change", "a table's columns, or a drop", 2, 2.6, "workflow",
        "change_and_clean_up_a_saved_table"),
    Box("change_column", "change_column", "one column, down several tables", 2, 3.6, "workflow",
        "change_and_clean_up_a_saved_table"),
    Box("promote", "promote", "a dev table, copied to prod", 3, 0.6, "workflow",
        "keep_the_project_in_order"),
    Box("new_scheduled_run", "new_scheduled_run", "a notebook your scheduler runs", 4, 0.6,
        "workflow", "schedule_a_run"),
    Box("upgrade", "upgrade", "after a new Toolbox comes", 4, 2.6, "workflow",
        "upgrade_your_project_to_a_new_toolbox_version"),
)


class PartText(NamedTuple):
    """What a box's part of the panel says: what it does, the calls to make, or the page to
    open, what it starts from, what it ends with, and its steps in a few words."""

    about: str
    calls: tuple[str, ...]
    starts_from: tuple[str, ...]
    ends_with: tuple[str, ...]
    steps: tuple[str, ...]


# In every call below, `table` is one of your tables, as the panel's first part says.
PART_TEXTS: dict[str, PartText] = {
    "add_table": PartText(
        "Writes one table's file. With your `query`, it describes a **source table**, one you "
        "read; without it, it makes the file of a **Saved table**, one you write.",
        ('onboarding.add_table("ops.jobs", query)',
         'onboarding.add_table("mart_dev.job_teams")'),
        ("A table's name, and for a source table your connection.",),
        ("`tables/ops/jobs.py`: its columns, Partitions and Key.",
         "Or `tables/mart_dev/job_teams.py`, for you to fill in.",),
        ("Run the call, such as in `admin/onboarding.ipynb`.",
         "A source table: check the Key it proposes.",
         "A table of your own: fill in each `<...>` and answer `KIND`, then look at its rows "
         "with `table.preview(query)`.",
         "Make it once with `table.create(execute)`, then write its rows with "
         "`table.write(execute)`."),
    ),
    "builder": PartText(
        "Draws a table's logic in a notebook cell, as steps joined by arrows. You see the rows "
        "and the SQL after each step. It never reads your warehouse.",
        ("SQLBuilder()",),
        ("A few rows of each table you read: CSV files in `inputs/`, or pasted.",
         "Or a workbook Copilot drafted, to check by eye."),
        ("The SQL as a `.hql` file in `outputs/`, which convert turns into a table.",
         "The drawing as a Formula workbook, which SQL Builder opens again."),
        ("Run the call in a cell of its own, and tick each table's CSV file, such as "
         "`inputs/ops.job_runs.csv`, or paste its rows.",
         "Add a step for each thing to do: filter, join, group and total, a new column.",
         "Choose a step to see the rows as they stand there.",
         "Press **Save all**, then give the `.hql` file to `onboarding.convert`."),
    ),
    "convert": PartText(
        "Turns Hive someone else wrote into your own code: one file for each table it writes. "
        "It writes files only, and sends nothing that changes the warehouse.",
        ('onboarding.convert("slow", file="slow.hql", query=query)',
         'onboarding.convert("nightly", files=["daily.hql", "weekly.hql"], query=query)'),
        ("One query, or one or more scripts of Hive.",
         "Your Dev Database, named in `admin/databases.py`.",
         "The tables the Hive reads: with `query=`, it adds a file for each one your Project "
         "lacks."),
        ("`tables/mart_dev/slow.py`, with its Hive and the Hive you gave beside "
         "it.",
         "From several scripts, a file for each table they write, named after that table. A "
         "SELECT that writes no table takes its script's name. `nightly` names the call "
         "alone."),
        ("Run the call. Read what it says it left out or changed.",
         "Answer each Decision line in the table's file, until `project.check()` names none.",
         "Look at the rows with `table.preview(query)`.",
         "Make the table with `table.create(execute)`, and write it with "
         "`table.write(execute)`."),
    ),
    "convert_workbook": PartText(
        "Turns a workbook's formulas, Power Query and PivotTables into your own code: one file "
        "for each result nothing else in the workbook reads. It then checks the Hive against "
        "the workbook's own values, on your computer.",
        ('onboarding.convert_workbook("costs.xlsx", database="ops", query=query)',),
        ("A workbook whose data and formulas are in Excel Tables: your team's, "
         "SQL Builder's or Copilot's.",
         "The Database its rows came from, as `database=`."),
        ("A Saved table's file for each result, and the Workbook check's report.",),
        ("Run the call, and read the Workbook check at the end of what it prints. Without "
         "`query=`, the columns' types come from the workbook's cells: check them.",
         "To accept a proposal, type `\"keep\"` on its Decision line. To change one, convert "
         "again with the change in the call.",
         "Then preview, create and write the table, as after convert."),
    ),
    "compare": PartText(
        "Checks a converted table's rows against the original's. It only reads the warehouse, "
        "and you may skip it.",
        ("onboarding.compare(table, query=query)",),
        ("A converted table, written in your Dev Database.",),
        ("`tables/mart_dev/slow.compare.md`: passed, or the rows only one side has.",),
        ("Write the table first, with `table.write(execute)`.",
         "Restart the kernel if you edited the table's file, then run the call.",
         "If it differs, mend the table's file, write it and compare again."),
    ),
    "change": PartText(
        "Adds, renames or retypes a table's columns, adds Partitions, or drops the table. It "
        "shows the Hive, sends it, and writes the same change into the table's file.",
        ('table.change(execute, add_columns={"region": "string"})',
         "table.change(execute, drop_table=True)"),
        ("A Saved table that is in the warehouse.",),
        ("The warehouse's table and its file, saying the same.",),
        ("Run the call with the change you want.",
         "For a new column, add it to the SELECT of `preview()` and `write()` in the file.",
         "Write the table again, so its rows fill the column.",
         "For a table you dropped, archive its files with `table.remove()`."),
    ),
    "change_column": PartText(
        "Carries one column from the table that gained it, through each table between, to the "
        "ones that need it, and writes their past days again.",
        ('change = project.change_column("priority", "string", from_table="ops.job_events", '
         'to="mart_dev.team_days")',
         'change.run(query, execute, days=days_between("2026-09-23", "2026-09-24"))'),
        ("A new column in a table your tables read.",),
        ("The column in every table on the way, in the warehouse and in the files.",),
        ("The first call shows each edit and each ALTER, and changes nothing.",
         "The second writes the edits and stops where only you can choose.",
         "Answer the Decision line it names, then run both calls again: the change goes on "
         "from where it stopped."),
    ),
    "promote": PartText(
        "Copies a finished table's file from your Dev Database's folder to your Prod "
        "Database's, with each Building block it uses. It sends nothing.",
        ("table.promote()",),
        ("A table written and checked in dev.",
         "Your Prod Database, named in `admin/databases.py`."),
        ("`tables/mart_prod/job_teams.py`, which writes the prod table.",),
        ("Promote the tables it reads first, then run the call.",
         "Name the prod copy, `prod = project.table(\"mart_prod.job_teams\")`, and make and "
         "write it as you did the dev one.",
         "Change the import it names in each Scheduled run that should write prod."),
    ),
    "new_scheduled_run": PartText(
        "Makes a notebook your scheduler runs top to bottom. It writes the tables it needs, in "
        "order, once for each day you list.",
        ('project.new_scheduled_run("daily")',),
        ("Saved tables, or a query of your own to run on a timetable.",),
        ("`scheduled_runs/daily/daily.ipynb`, and its Run log, `run_log.csv`, beside it.",),
        ("Fill in your connection, and give `statements()` the Statements the run is for.",
         "In the Days cell, set `first_day` and `last_day` to the first and last of the past "
         "days, and run the notebook once to catch up.",
         "Then set `first_day = last_day` there, and have your scheduler run it.",
         "Its Loop cell runs each day in turn; read `run_log.csv` for the days that failed."),
    ),
    "upgrade": PartText(
        "Carries your Project's files to the newer Toolbox you copied in, from 8.10 on. It "
        "sends nothing, and keeps each file it changes in `admin/removed/`.",
        ("project.upgrade()",),
        ("A Project an older Toolbox wrote, saved somewhere first.",
         "The new `sqlglot_composer` folder, copied in whole."),
        ("The Project in the new version's layout, and a checklist, "
         "`admin/upgrade_<version>.md`.",),
        ("Delete the old `sqlglot_composer` folder, copy in the new one, and restart the "
         "kernel.",
         "Run the call, and read each checklist it names.",
         "Make each change marked `# UPGRADE`, until `project.check()` names none."),
    ),
}


class HandOff(NamedTuple):
    """An arrow: what one box makes that the next starts from."""

    source: str
    target: str
    what: str


HAND_OFFS = (
    HandOff("add_table", "convert", "a file for each table the Hive reads"),
    HandOff("add_table", "promote", "a table of your own, written in dev"),
    HandOff("builder", "convert", "the `.hql` file you saved in it"),
    HandOff("builder", "convert_workbook", "the workbook you saved in it"),
    HandOff("convert", "compare", "a converted table, written in dev"),
    HandOff("convert_workbook", "compare", "a converted table, written in dev"),
    HandOff("compare", "promote", "a table whose rows match the original's"),
    HandOff("change", "promote", "a table changed in dev, to promote again"),
    HandOff("change_column", "promote", "each table that gained the column, to promote again"),
    HandOff("promote", "new_scheduled_run", "prod tables, for a run to write"),
)

# What tripped people up in the usability rounds, said as what to do: for every Workflow
# ("every"), then for each box. `code` is written in backticks.
TRIPPING_POINTS: dict[str, tuple[str, ...]] = {
    "every": (
        "Something waits on you? It is a **Decision line** in a table's file, such as "
        "`KIND = \"history\"`. `project.check()` names each one, and what to do next.",
        "Fill in `connect(...)` in each notebook's first cell: until you do, `query` and "
        "`execute` refuse.",
        "A table's own calls, such as `table.write(execute)`, read its file as you last saved "
        "it. Restart the kernel before a cell that uses a new column, and before compare.",
        "Edit the table's `.py`, never its `.hql`: `table.export()` writes the `.hql` again.",
        "In a script of your own, not a notebook, print what a call gives back, such as "
        "`print(project.check())`.",
    ),
    "add_table": (
        "For a source table, pass `query` itself, without brackets: `query()` would call it.",
        "Check the Key it proposes, the columns whose values name one row: it goes by their "
        "names alone.",
        "Import the table, not its file: `from tables.ops.jobs import jobs` names jobs twice.",
        "The file is there already? The call stops, so your edits are safe. Edit the file.",
    ),
    "builder": (
        "One line about ipywidgets in place of the controls: ask your workspace's owner for "
        "that package.",
        "Name each CSV file as its table, `ops.job_runs.csv`: a file named `job_runs.csv` asks "
        "for its Database.",
        "Each table's first line is its column names, in a file or pasted: the types are read "
        "from the rows under it.",
        "It doesn't open a workbook with a PivotTable: check one of those by the "
        "Workbook check.",
    ),
    "convert": (
        "Run again, it stops before it writes over any file, and prints an `OVERWRITE` "
        "to paste "
        "before the call: `\"overwrite\"` moves the old file to `admin/removed/`, `\"keep\"` "
        "leaves it. Answer `\"keep\"` for a file you edited.",
        "A column the Hive gives no name is a Decision line, `COLUMN_1_NAME`: take the name it "
        "proposes, or give your own.",
        "A Script tag, `<PARM=\"RUN_DAY\"/>`, is a Decision line too. A date needs its own "
        "quotes, `\"'2026-09-24'\"`; for a day that moves, give `run_value(period_end)`, "
        "naming a function of yours.",
        "What the Toolbox can't write stays Hive. Read it, then answer `REVIEWED = True`.",
        "Scripts that read each other's tables go in one call, as `files=[...]`.",
    ),
    "convert_workbook": (
        "Put each formula in an Excel Table: one in loose cells is refused.",
        "The Workbook check reads the workbook's own rows, never the warehouse: a difference "
        "means the Hive and the workbook disagree, so look at each.",
        "Editing a Pivot filter's Decision line changes no rows: convert again with "
        "`filters=`, and answer `\"overwrite\"` for the `.py` and the `.hql`.",
        "Once converted, change the table's Python, not the workbook.",
    ),
    "compare": (
        "It reads the rows your table holds, so write the table first.",
        "It uses the file as the notebook first imported it: restart the kernel after an edit.",
        "A table with Partitions is compared on the last one both tables hold.",
    ),
    "change": (
        "A column typed into the file alone isn't in the warehouse, and the next write fails: "
        "use the call, which does both.",
        "It leaves `preview()` and `write()` alone: add a new column there yourself, or change "
        "a renamed one.",
        "A type can only grow, as from int to bigint, or become text.",
        "`drop_table=True` deletes the table's rows for good. Only its file stays.",
    ),
    "change_column": (
        "Wait for the second call to pause before you edit a file it names.",
        "Leave a source table's file as it is: the first call shows the line it will add.",
        "Changed your mind? `project.cancel_column_change()` puts back each file whose ALTER "
        "wasn't sent.",
    ),
    "promote": (
        "Fill in `PROD` in `admin/databases.py` first.",
        "Edit the dev file, never the prod copy, then promote again.",
        "It writes a file, not a table: run the prod copy's `create(execute)` and "
        "`write(execute)`.",
        "A Scheduled run goes on writing the dev table until you change its import.",
    ),
    "new_scheduled_run": (
        "A day that fails is logged and the next one runs, so your scheduler sees a success: "
        "read `run_log.csv` for the days that failed.",
        "To run failed days again, paste the `days = [...]` line `log.done()` printed into the "
        "Days cell. A table whose `WRITE` is `\"append\"` would get its rows twice.",
        "Give `run_value(today)` the function without brackets, or the day never moves.",
        "Give each value your scheduler passes in a type hint, such as "
        "`RUN_DATE: datetime.date | None = None`.",
    ),
    "upgrade": (
        "Delete the old folder before you copy in the new one, then restart the kernel: until "
        "you do, it still holds the old code.",
        "A Project from before 8.10 goes to 8.10 first, with that Toolbox.",
        "Each `# UPGRADE` mark names a change only you can make: make it, then delete "
        "the mark.",
    ),
}

# The words the parts use most, as CONTEXT.md says them, shortened, for the panel's first
# part.
WORDS = (
    "**Source table**: a table you read and don't write.",
    "**Saved table**: a table in the warehouse that your code writes.",
    "**Decision line**: a line of a table's file, such as `KIND = None`, that only you can "
    "answer.",
    "**Key**: the columns whose values name exactly one row.",
    "**Partition**: a slice of a table, such as one day's rows.",
    "**Dev and Prod Database**: where your tables are built and checked first, and where "
    "others read them once promoted.",
)

# The drawing's sizes, in pixels: a box, the gap between two columns, a row's height, and
# where each of a box's two lines of text sits.
BOX_WIDTH, BOX_HEIGHT, COLUMN_GAP, ROW_HEIGHT = 230, 46, 70, 80
TITLE_Y, SAYS_Y = 19, 36
# How long an arrow's head is, and half its width.
HEAD_LENGTH, HEAD_HALF_WIDTH = 9, 5

CSS = """\
header p{margin:0 0 6px;max-width:70em}
.overview{display:grid;grid-template-columns:minmax(0,2fr) minmax(320px,1fr);gap:16px;\
align-items:start}
.overview .wrap{position:sticky;top:8px}
@media (max-width:860px){.overview{grid-template-columns:minmax(0,1fr)}\
 .overview .wrap{position:static}}
.n:focus{outline:none} .n:focus rect{stroke:var(--lit);stroke-width:2}
.e.head{fill:var(--arrow);stroke:none} .e.head.hit{fill:var(--lit)}
.panel section{border:1px solid var(--faint-rule);padding:2px 14px 10px;margin-bottom:12px}
.scripted .panel section:not(.shown){display:none}
.panel h2{font-size:17px;margin:10px 0 6px} .panel h3{font-size:14px;margin:14px 0 4px}
.panel ul,.panel ol{margin:4px 0;padding-left:22px} .panel li{margin:3px 0}
.call{margin:3px 0;overflow-wrap:anywhere}
code{font-family:ui-monospace,monospace;font-size:12.5px}"""

SCRIPT = """\
// The overview's own script: clicking a box, or a link to one in the panel, shows that
// box's part of the panel in place of the one shown, and lights up its path.

// Show the part of the panel whose id is `name`, and hide the rest.
function showPart(name) {
  document.querySelectorAll('.panel section').forEach(section => {
    section.classList.toggle('shown', section.id === name);
  });
}

// The name of `box`: its id after box_.
function nameOfBox(box) {
  return box.id.slice('box_'.length);
}

// Click the box `name`, as the mouse would, so its path lights up too.
function clickBox(name) {
  const box = document.getElementById('box_' + name);
  if (box) {
    box.dispatchEvent(new MouseEvent('click', {bubbles: true}));
  } else {
    showPart(name);
  }
}

const svg = document.querySelector('.wrap svg');
addMouseHandlers(svg, VISIBLE);
document.body.classList.add('scripted');
svg.addEventListener('click', event => {
  const box = event.target.closest('.n');
  if (box) {
    showPart(nameOfBox(box));
  }
});
// Enter or the space bar on a box chosen with Tab clicks it.
svg.addEventListener('keydown', event => {
  const box = event.target.closest('.n');
  if (box && (event.key === 'Enter' || event.key === ' ')) {
    event.preventDefault();
    clickBox(nameOfBox(box));
  }
});
document.querySelectorAll('.panel a.go').forEach(link => {
  link.addEventListener('click', event => {
    event.preventDefault();
    clickBox(link.getAttribute('href').slice(1));
  });
});
// A link to a part, such as workflows.html#convert, opens on it; any other on the first.
const opened = window.location.hash.slice(1);
if (opened && document.getElementById(opened)) {
  clickBox(opened);
} else {
  showPart('every');
}"""


def how_to_title(slug: str) -> str:
    """A how-to's title, the first line of its docstring, by its link."""
    path = next(HOW_TOS.glob(f"[0-9][0-9]_{slug}.py"))
    return path.read_text(encoding="utf-8").split("\n", 1)[0].removeprefix('"""')


def inline(text: str) -> str:
    """Text as the page shows it: escaped, each `code` in backticks as code and each **bold**
    in bold."""
    shown = html.escape(text, quote=False)
    shown = re.sub(r"`([^`]+)`", r"<code>\1</code>", shown)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", shown)


def bullets(items: Sequence[str], tag: str = "ul") -> str:
    """A list of the page's, each item shown as `inline` shows it."""
    return f"<{tag}>" + "".join(f"<li>{inline(item)}</li>" for item in items) + f"</{tag}>"


def tripping_points_html(name: str) -> str:
    """A part's common tripping points, under their heading: a box's, or every Workflow's."""
    return f"<h3>Common tripping points</h3>{bullets(TRIPPING_POINTS[name])}"


def top_left(box: Box) -> tuple[int, int]:
    """Where a box's top left corner is drawn."""
    return box.column * (BOX_WIDTH + COLUMN_GAP), round(box.row * ROW_HEIGHT)


def drawing() -> str:
    """The SVG: each box, and each hand-off a curve from the middle of one box's right side to
    the middle of the next one's left side, ending in its head."""
    boxes = {box.name: box for box in BOXES}
    parts = []
    for hand_off in HAND_OFFS:
        (x, y), (x2, y2) = top_left(boxes[hand_off.source]), top_left(boxes[hand_off.target])
        start, end = (x + BOX_WIDTH, y + BOX_HEIGHT // 2), (x2, y2 + BOX_HEIGHT // 2)
        middle = (start[0] + end[0]) // 2
        ends = f'data-a="box_{hand_off.source}" data-b="box_{hand_off.target}"'
        title = (f"<title>{html.escape(hand_off.source)} to {html.escape(hand_off.target)}: "
                 f"{html.escape(hand_off.what)}</title>")
        parts.append(f'<path class="e" {ends} d="M{start[0]},{start[1]} C{middle},{start[1]} '
                     f'{middle},{end[1]} {end[0] - HEAD_LENGTH},{end[1]}">{title}</path>')
        parts.append(f'<path class="e head" {ends} d="M{end[0]},{end[1]} '
                     f"l{-HEAD_LENGTH},{-HEAD_HALF_WIDTH} v{2 * HEAD_HALF_WIDTH} z\"/>")
    for box in BOXES:
        x, y = top_left(box)
        parts.append(f'<g class="n {box.kind}" id="box_{box.name}" tabindex="0" '
                     f'role="button" transform="translate({x},{y})">'
                     f'<rect width="{BOX_WIDTH}" height="{BOX_HEIGHT}" rx="4"/>'
                     f'<text x="10" y="{TITLE_Y}" class="l">{html.escape(box.title)}</text>'
                     f'<text x="10" y="{SAYS_Y}">{html.escape(box.says)}</text>'
                     f"<title>{html.escape(box.title)}: click for its call and tripping "
                     "points</title></g>")
    width, height = drawing_size()
    # A 10-pixel margin all round, as size_css says too.
    return f'<svg viewBox="-10 -10 {width + 20} {height + 20}">{"".join(parts)}</svg>'


def drawing_size() -> tuple[int, int]:
    """How wide and how high the boxes reach, from the drawing's top left corner."""
    return (max(top_left(box)[0] for box in BOXES) + BOX_WIDTH,
            max(top_left(box)[1] for box in BOXES) + BOX_HEIGHT)


def size_css() -> str:
    """The CSS that sizes the drawing: its viewBox's shape, never shrunk below half its full
    width."""
    width, height = drawing_size()
    return f".wrap svg{{min-width:{width // 2}px;aspect-ratio:{width + 20}/{height + 20}}}"


def hand_offs_html(name: str) -> str:
    """A part's hand-offs: where it comes from and where it goes on to, each a link to that
    part."""
    items = [f'From <a class="go" href="#{hand_off.source}">{hand_off.source}</a>: '
             f"{inline(hand_off.what)}." for hand_off in HAND_OFFS if hand_off.target == name]
    items += [f'On to <a class="go" href="#{hand_off.target}">{hand_off.target}</a>: '
              f"{inline(hand_off.what)}." for hand_off in HAND_OFFS if hand_off.source == name]
    if not items:
        return ("<p>None: run it on its own, whenever you copy in a new Toolbox, before "
                "any other Workflow.</p>")
    return "<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>"


def how_to_link(slug: str) -> str:
    """The line under a part that links the how-to walking through it in full."""
    return (f'<p>In full: the how-to <a href="how_to.html#{slug}">'
            f"{html.escape(how_to_title(slug))}</a>.</p>")


def box_part(box: Box) -> str:
    """A box's part of the panel: what it does, its call, what it starts from and ends with,
    its steps, its tripping points and its hand-offs."""
    part_text = PART_TEXTS[box.name]
    calls = "".join(f'<p class="call"><code>{html.escape(call, quote=False)}</code></p>'
                    for call in part_text.calls)
    heading = "Open it" if box.name == "builder" else "The call"
    return (f'<section id="{box.name}"><h2>{html.escape(box.title)}</h2>'
            f"<p>{inline(part_text.about)}</p>"
            f"<h3>{heading}</h3>{calls}"
            f"<h3>Starts from</h3>{bullets(part_text.starts_from)}"
            f"<h3>Ends with</h3>{bullets(part_text.ends_with)}"
            f'<h3>Its steps</h3>{bullets(part_text.steps, "ol")}'
            f"{tripping_points_html(box.name)}"
            f"<h3>Hand-offs</h3>{hand_offs_html(box.name)}{how_to_link(box.how_to)}</section>")


def every_part() -> str:
    """The panel's first part, shown until a box is clicked: what a Workflow is, which is for
    which job, where to run one, and what trips people up in every one."""
    choices = "".join(
        f'<li><a class="go" href="#{box.name}">{html.escape(box.title)}</a>: '
        f"{html.escape(box.says)}.</li>" for box in BOXES)
    return ('<section id="every"><h2>Every Workflow</h2>'
            "<p>A Workflow is the steps from what you have to one end goal. Each is one call, "
            "which writes or changes your Project's files and prints what is left to you. "
            "Click a box for its call.</p>"
            f"<h3>Which one</h3><ul>{choices}</ul>"
            "<h3>Where to run it</h3>"
            "<p>Two notebooks in your Project have a cell ready: "
            "<code>admin/onboarding.ipynb</code> brings a table in, and "
            "<code>admin/workbench.ipynb</code> shows any table's Hive, rows and lineage. Any "
            "other notebook in the Project's folder works too.</p>"
            f"<h3>Words</h3>{bullets(WORDS)}"
            "<p>In each call, <code>table</code> is one of your tables: "
            "<code>table = project.table(\"mart_dev.job_teams\")</code>. "
            "<code>project</code> is your Project: <code>project = Project(\".\")</code>.</p>"
            f"{tripping_points_html('every')}{how_to_link('follow_a_workflow')}</section>")


def page_text() -> str:
    """workflows.html, as this writes it."""
    parts = [every_part(), *(box_part(box) for box in BOXES)]
    visible = {"boxes": [{"id": f"box_{box.name}", "group": box.kind} for box in BOXES],
               "arrows": [[f"box_{hand_off.source}", f"box_{hand_off.target}", "e"]
                          for hand_off in HAND_OFFS]}
    legend = html_page.legend([
        ("workflow", "a Workflow: one call you make"),
        ("excel", "SQL Builder: a cell of a notebook"),
        (None, "an arrow: a hand-off, what one makes and the next starts from"),
        (None, "click a box for its call and tripping points")])
    body = ("<header><h1>The Workflows</h1>"
            "<p>Every job a Project goes through, the call that does it, and how one hands off "
            "to the next. High level only: each part links its how-to for the rest.</p>"
            f"{legend}</header>\n"
            f'<main class="overview"><div class="wrap">{drawing()}</div>\n'
            f'<aside class="panel">\n' + "\n".join(parts) + "\n</aside></main>")
    script = f"const VISIBLE = {html_page.script_json(visible)};\n{SCRIPT}"
    return html_page.page("The Workflows", body, [CSS, size_css(), html_page.DRAWING_CSS],
                          [html_page.DRAWING_SCRIPT, script])


def main() -> int:
    """Write the page, unless it holds what this writes already."""
    text = page_text()
    if not PAGE_PATH.exists() or PAGE_PATH.read_text(encoding="utf-8") != text:
        PAGE_PATH.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {PAGE_PATH.relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
