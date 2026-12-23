"""The admin notebooks and Workflow notebooks as Toolbox 8.13 wrote them, which the Upgrade's
steps to 8.13 write: a Workflow's and a step's shape, each cell's text, and what a notebook's
names cell and decisions cell hold. upgrade_workflows.py holds each Workflow's own text.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .conversion_batches import WORKFLOWS_FOLDER
from .core.run_values import hivevar
from .decision_types import DECISIONS_NAME, FILL_IN
from .notebooks import cell_as_written
from .project_files import file_text
from .project_shared import ProjectReport
from .project_templates import CONNECT_LINES
from .table_logic import run_logic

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
    """One step of a Workflow: what it is, its kind, what it needs and makes, the call that
    does it, if one does, as its notebook writes it, whether it is done (None when the
    Project's files can't tell), and, for a file step, the function that does it. A done or run
    function is given the Project's folder and the Workflow's inputs, by name, as its
    notebook's names cell holds them. workflows.py gives each step its functions: the Upgrade
    writes only its text."""

    name: str
    kind: str
    needs: tuple[str, ...]
    makes: tuple[str, ...]
    call: str = ""
    # Whether project.do_next() runs it for the user, as its cell says.
    do_next_runs: bool = False
    done: Callable[[Path, dict[str, object]], bool] | None = None
    run: Callable[[dict[str, object]], ProjectReport] | None = None
    # A decision step's kinds of Decision, which you answer in the decisions cell.
    decides: tuple[str, ...] = ()
    # A step that only reads, such as a preview: it waits on nothing, and check() names it
    # beside the step after it.
    reads_only: bool = False
    # Why the step is due, when its files can say, which check() gives beside it: such as
    # which Table reference changed after the Reference sheet was last written.
    why_due: Callable[[Path, dict[str, object]], str] | None = None
    # A step project.run_workflow runs that calls the warehouse, or only prints: what it did,
    # or, in a dry run, the Hive it would send.
    send: Callable[..., list[str]] | None = None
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
    # Its instances in a Project, each its inputs, when it has more than its notebook's
    # names cell: each batch the convert Workflow made, from its record.
    instances: Callable[[Path], list[dict[str, object]]] | None = None
    # What its notebook's last cell gives project.run_workflow, by name.
    run_with: tuple[str, ...] = ("query", "execute")
    # Its notebook's Self-check: what holds once its last step is done, each a line.
    checks: tuple[str, ...] = ()


# The decisions cell's name, the code cell beside the names cell of a Workflow whose step
# waits on Decisions.
DECISIONS = DECISIONS_NAME


def notebook_path(root: Path, workflow: Workflow) -> Path:
    """A Workflow's notebook in a Project: admin/workflows/<name>/<name>.ipynb."""
    return root / WORKFLOWS_FOLDER / workflow.name / f"{workflow.name}.ipynb"


def inputs_cell(workflow: Workflow) -> str:
    """The first code cell of a Workflow's notebook: each input, empty, with what to write."""
    return "\n".join(input_line(each, each.empty) for each in workflow.inputs)


def input_line(given: Input, value: object) -> str:
    """One input's line of a Workflow notebook's names cell, holding `value`."""
    return f"{given.name} = {value!r}  # {given.about}"


# The decisions cell of a Workflow whose step waits on Decisions.
DECISIONS_CELL = (
    f"{DECISIONS} = {{}}  # your answer to each open Decision, by the table's name as\n"
    "# project.check() writes it, such as\n"
    '# {"mart_dev.weekly_ops": {"key": ["job_id"], "types": {"fails": "bigint"},\n'
    '#                          "tags": {"PERIOD_END": "\'2026-10-31\'"}}}\n'
    '# "key": None says no columns name one row. project.check() names each one open, and\n'
    "# prints a whole DECISIONS to paste over this line: fill in each <FILL IN>. A Key\n"
    '# convert or new_table proposed, marked # proposed, is kept unless you answer "key"\n'
    "# here; one add_references proposed stays open until you accept it.\n"
    '# "key": "proposed" accepts either as if typed. "all_tables" answers for every table\n'
    "# of this notebook, and a table's own answer overwrites it, kind by kind and tag by\n"
    "# tag:\n"
    '# {"all_tables": {"key": "proposed",\n'
    '#                 "tags": {"PERIOD_END": "\'2026-10-31\'"}}}\n'
    "# accepts each table's proposed Key and gives each table holding PERIOD_END that\n"
    "# value. A table's location is placed under \"location_root\" in\n"
    '# admin/databases.py; answer "location" only for one it can\'t place.\n'
    '# "kind" says whether each write replaces the whole table, "rebuilt", or keeps the\n'
    '# rows already there, "history", as a daily table keeps each day: "proposed" accepts\n'
    "# the kind proposed from its write, which project.check() names, and under\n"
    '# "all_tables" accepts each table\'s. A History table\'s "write" says how each write\n'
    '# adds its rows: "append", every row; "replace_partition", replacing each Partition its\n'
    '# rows land in; "new_rows", only the rows the table doesn\'t hold yet; or\n'
    '# "newest_version", for each Key, only the row with the highest Version column. With\n'
    '# "new_rows", a row identical to one the table holds is left out, and the answer\n'
    "# rewrites its write() to call INSERT_INTO with only_new_rows=True. With\n"
    '# "newest_version", "version" names the Version column beside it, such as\n'
    '# "version_n", for each table on its own, never under "all_tables". "proposed"\n'
    '# accepts the write proposed, and under "all_tables" each table\'s, as "kind" does.\n'
    '# In convert\'s notebook, "keep": False leaves out the table made from a script\'s Final\n'
    "# query, its last query, and the batch's batch.md lists that query as Hive instead;\n"
    '# "keep": True makes it again. "original", such as "ops.job_history", names the table\n'
    "# outside the script that stores that query's rows, which its Seed copies and its\n"
    '# compare reads; "original": None takes away the one you named. "partition", such as\n'
    '# "dt" or ["region", "dt"], partitions that table on columns its query gives; answer it\n'
    "# before the table is created in dev, as Hive can't partition it again. An Original\n"
    "# partitioned on columns its query gives proposes them, which \"proposed\" accepts,\n"
    '# and "partition": None takes a Partition away. Three names alike: "replace_partition"\n'
    '# is a "write" answer, "partition" the columns a table is partitioned on, and\n'
    "# PARTITIONS, in convert's names cell, the Partitions its compare step compares.\n"
    "# A tag may be answered with a Run value's function of your Project's, imported above\n"
    '# DECISIONS, such as "PERIOD_END": period_end. For a table\'s latest Partition, write\n'
    '# project.new_run_value("period_end", latest_partition="ops.job_runs.dt",\n'
    "# query=query) at the top of this cell, the import it prints under it, and run the cell\n"
    '# once: it writes the function into building_blocks/run_values.py. And "seed", such as\n'
    '# {"months": 1}, limits the past rows a History table\'s Seed loads before its first\n'
    "# write: how-to 09 shows both, and how-to 34 the Seed.")
# Each kind of step as the user reads it, in a step's cell and in check()'s next step.
KIND_SAID = {FILE_STEP: "changes only files, or only prints: run its cell",
             PERMISSION: "is a call to the warehouse, yours to run",
             DECISION: "is a decision, yours to make",
             FIDDLING: "is done by hand, since no call does it yet"}


def step_said(workflow: Workflow, step: Step) -> str:
    """What a step is, as its cell and check() say it: its kind in words, and, for a file step
    project.do_next() runs, that it does."""
    if step.kind == FILE_STEP and step.do_next_runs and is_startable(workflow):
        return "changes only files, so project.do_next() runs it for you"
    return KIND_SAID[step.kind]


def step_cell(number: int, workflow: Workflow, step: Step) -> str:
    """A step's markdown cell in its Workflow's notebook: its number, name and kind, then its
    Goal, Action and Done when, which names the step after it."""
    then = f"then step {number + 1}"
    if number == len(workflow.steps):
        then = "the Workflow is done: go through the Self-check at the top"
    return (f"## {number}. {step.name}\n\nIt {step_said(workflow, step)}.\n\n"
            f"- **Goal:** {step.goal}.\n- **Action:** {step.action[0].upper()}"
            f"{step.action[1:]}\n- **Done when** {step.done_when}; {then}.")


# The words of this repo a Workflow notebook's text uses, each defined in its Terms the first
# time its text uses it, in the order the text first does.
NOTEBOOK_TERMS = {
    "Hive": "the SQL your warehouse runs.",
    "Saved table": "a table in the warehouse that only your own code writes, its files in a "
                   "folder of its own.",
    "Dev Database": "the database where you create and write tables of your own, each built, "
                    "written and compared there first: `DEV` in admin/databases.py.",
    "Prod Database": "the database others read your finished Saved tables from, which a table "
                     "reaches only once promoted from the Dev Database: `PROD` in "
                     "admin/databases.py.",
    "Table folder": "the folder in tables/ that holds everything about one Saved table: its "
                    "Table notebook, its past lineage, and its Hive.",
    "Table notebook": "the notebook in a Table folder whose cells create, preview and write "
                      "its Saved table; its logic cell is the one whose first line is "
                      "`# logic`.",
    "Table reference": "a script in references/ describing one table: its columns and their "
                       "types, its Partitions and its Key.",
    "Decision": "one thing about one table that only you decide, such as its location or its "
                "Key; the table's files say whether it is answered yet.",
    "Key": "the columns whose values name exactly one row of a table.",
    "Partition": "the rows of a table that share one value of each column it is partitioned "
                 "by.",
    "Session setting": "a `SET` line sent before a Statement, which it needs to run.",
    "original": "the table a converted script writes, in the warehouse already, which its "
                "Saved table copies; for a query alone, such as one Copilot wrote from a "
                "workbook, the rows the query gives.",
    "reads itself": "a table whose own script reads it, such as a running total, seeded once "
                    "from its original before its first write.",
    "Rebuilt table": "a Saved table each write replaces whole, so its first write leaves it "
                     "complete.",
    "History table": "a Saved table each write keeps, adding rows or replacing some, such as "
                     "one day's Partition, so a new copy needs its past rows loaded first.",
    "Seed": "a History table's past rows, loaded once before its first write: copied from "
            "its original, or written by its own write as of each past day, as SEED in its "
            "Table reference picks them.",
    "staging table": "a table one script makes and a later one reads, folded into the table "
                     "that reads it or kept as a Saved table of its own.",
    "batch": "the scripts converted together, under one name.",
    "Template": "the empty shape of a Table notebook, in admin/templates/, each specific left "
                "as a `<...>` to fill in.",
    "Building block": "a piece of your own code several notebooks share, a file of its own in "
                      "building_blocks/.",
    "Reference sheet": "references/reference_sheet.csv, one table listing every column of "
                       "every table the Project has a Table reference for.",
    "Database module": "a file such as references/ops.py, which gives each table of one "
                       "database by name, such as ops.jobs.",
    "Admin statement": "a Statement from the Toolbox's admin module that changes a Saved "
                       "table's definition or deletes its data, such as dropping some of its "
                       "Partitions; it shows what it will change before its Hive.",
    "Unchecked statement": "Hive you write yourself with `unchecked_hive(...)`, sent as you "
                           "wrote it, with no check inside it; each send is logged.",
    "Statement": "a query your code builds, which becomes one Hive string.",
    "Project action": "a one-time change to a Project's files, run from the admin folder or a "
                      "Workflow's notebook, and recorded in admin/admin_log.md.",
    "Upgrade": "the Project action that carries a Project's files from the Toolbox version "
               "that last wrote them to the one copied in, one version at a time.",
    "UPGRADE mark": "a `# UPGRADE` comment the Upgrade puts at a line it leaves for you to "
                    "change.",
    "Scheduled run": "a notebook in scheduled_runs/<name>/ that an outside scheduler, such as "
                     "papermill, runs top to bottom: it writes the tables it needs, in order, "
                     "and gives back what you asked for.",
}


def terms_cell_lines(workflow: Workflow, text: str) -> list[str]:
    """The Terms of a Workflow's notebook: its step, names cell and decisions cell, then each
    word of NOTEBOOK_TERMS its text, or a Term before, uses, in the order the text first
    does."""
    lines = ["- **Step**: each numbered heading below, with the code cell under it. Its first "
             "line says its kind: it changes only files, or only prints; it is a call to the "
             "warehouse, yours to run; or it is a decision, yours to make."]
    if workflow.inputs:
        lines.append("- **Names cell**: the code cell after the one that finds the Project. It "
                     "holds this Workflow's inputs, the start materials you fill in once, each "
                     "with what to write in its comment; each step's call reads them.")
    if any(step.decides for step in workflow.steps):
        lines.append(f"- **Decisions cell**: `{DECISIONS}`, the code cell after the names "
                     "cell, where you answer each open Decision a step waits on, by the "
                     "table's name.")
    if reads_straight_down(workflow):
        lines.append(f'- **Run cells**: the two cells that run the steps for you, under "'
                     f'{RUN_UP_TO_DECISIONS}" and "{RUN_THE_REST}". Each is one call, '
                     "`project.run_workflow`: the first is run before you answer the "
                     "Decisions, the second after, and either may be run again.")
    used: list[str] = []
    # The cell's text, then each definition added, as each can use a term of its own.
    scanned_text = text
    while True:
        found = []
        for word in NOTEBOOK_TERMS:
            # A whole word, or its plural: batch, not compare_batch.
            first = re.search(rf"\b{re.escape(word)}s?\b", scanned_text)
            if first is not None and word not in used:
                found.append((first.start(), word))
        if not found:
            break
        word = min(found)[1]
        used.append(word)
        scanned_text += NOTEBOOK_TERMS[word]
    for word in used:
        lines.append(f"- **{word[0].upper()}{word[1:]}**: {NOTEBOOK_TERMS[word]}")
    return lines


def about_cell(workflow: Workflow) -> str:
    """A Workflow notebook's first cell: what it is for, its Terms, what to do before step 1,
    which cells to run, and its Self-check."""
    if reads_straight_down(workflow):
        return _about_straight_down(workflow)
    rules = ["- If you run the steps yourself, run each step's cell in turn, in order.",
             "- If you want them run for you, run the last cell, `project.run_workflow(...)`, "
             "in place of their cells. It runs every step left in turn, up to the first only "
             "you can do, and says where it stopped: go on from that step."]
    before: list[str] = []
    if workflow.inputs:
        rules.append("- If you want only the steps that change files run for you, run "
                     "`project.do_next()`, the cell before the last. It runs them up to the "
                     "first it can't.")
        before = ["## Before step 1", "",
                  "Fill in the names cell below and save the notebook: each call reads it, and "
                  "so do `project.check()`, which names the next step, and "
                  "`project.do_next()`, the cell before the last.", ""]
    return _about_text(workflow, rules, before)


def _about_text(workflow: Workflow, rules: list[str], before: list[str]) -> str:
    """A Workflow notebook's first cell, its Decision rules `rules` and what to do before its
    steps `before`: what it is for, its Terms, those, and its Self-check."""
    steps = "\n".join(step_cell(number, workflow, step)
                      for number, step in enumerate(workflow.steps, 1))
    head = [f"# {workflow.name}", "", workflow.about, ""]
    return "\n".join([
        *head, "## Terms", "", *terms_cell_lines(workflow, "\n".join([*head, *rules, steps])),
        "", *before, "## Decision rules", "", *rules, "", "## Self-check", "",
        "Once the last step is done, each of these holds:", "",
        *[f"- {check}" for check in workflow.checks]])


def _about_straight_down(workflow: Workflow) -> str:
    """The first cell of a notebook that reads straight down: what it is for, its Terms, its
    intended path, top to bottom, and its Self-check."""
    rules = [
        "- If you want the steps run for you, as most do: fill in the names cell and save the "
        f'notebook, run "{RUN_UP_TO_DECISIONS}", paste what it prints into the decisions cell '
        f'under it, fill it in and save, then run "{RUN_THE_REST}". Each runs every step left '
        "in turn, up to the first only you can do, and says where it stopped.",
        f'- If you run the steps yourself, run each step\'s cell under "{STEP_BY_STEP}", in '
        "turn, in order.",
        "- If you want only the steps that change files run for you, run "
        "`project.do_next()`, the last cell. It runs them up to the first it can't."]
    before = ["## Before you start", "",
              "Fill in the names cell below and save the notebook: each call reads it, and so "
              "does `project.check()`, which names the next step.", ""]
    return _about_text(workflow, rules, before)


def step_name_of(cell: str) -> str | None:
    """The step's name a step's markdown cell, as step_cell writes it, heads; None for any
    other cell."""
    if not cell.startswith("## "):
        return None
    return cell.split("\n")[0].split(". ", 1)[-1]


# The cell under a decision step, which names each Decision open and prints a whole DECISIONS
# to paste into the decisions cell, so no step asks for a cell of your own (Toolbox 8.4).
DECISIONS_TO_ANSWER_CELL = "project.check()"


def reads_straight_down(workflow: Workflow) -> bool:
    """Whether a Workflow's notebook opens with its intended path, read top to bottom (Toolbox
    8.5): a Workflow with a names cell and a step that waits on Decisions. Its names cell, a
    cell running every step up to the Decisions, the decisions cell, and a cell running the
    rest come first; each step's own cell below, under Step by step."""
    return bool(workflow.inputs) and any(step.decides for step in workflow.steps)


def intended_path_cells(workflow: Workflow) -> list[tuple[str, str]]:
    """A notebook's intended path, after its names cell, as (kind, text) cells: a run of every
    step up to the first Decision, which prints the DECISIONS to paste; the decisions cell,
    directly below; and a run of the rest. Then the heading of the steps' own cells."""
    return [
        ("markdown", f"## {RUN_UP_TO_DECISIONS}\n\nThis cell and \"{RUN_THE_REST}\" are one "
         "call, `project.run_workflow`: this one is run before you answer, the other after, "
         "and either may be run again. Run the "
         "cell below: it runs every step left, up to the first only you can do, and says "
         "where it stopped. At a Decision, it prints a whole DECISIONS: paste it into the "
         f"decisions cell under it, fill in each {FILL_IN}, and save the notebook. "
         "With nothing waiting on you, it runs every step to the end, its calls to the "
         "warehouse too: give it dry_run=True first to see what it would send."),
        ("code", run_cell_text(workflow, RUN_UP_TO_DECISIONS)),
        ("code", DECISIONS_CELL),
        ("markdown", f"## {RUN_THE_REST}\n\nRun the cell below once the decisions cell above "
         "is filled in and saved: the same call again, it goes on from where the cell before "
         "stopped, and it too stops at the first step only you can do: a refusal or a "
         "Decision left open, each named; a compare that failed stops nothing. Mend what it "
         "names, such as an answer in the decisions cell, save, and run this cell again. If "
         f'"{RUN_UP_TO_DECISIONS}" stopped before it printed a DECISIONS, as at a refusal in '
         "step 1, then mend what it named and run that cell again: when either cell stops, "
         "its last line names the cell to run next."),
        ("code", run_cell_text(workflow, RUN_THE_REST)),
        ("markdown", f"# {STEP_BY_STEP}\n\nEach step's own cell, to run or run again one step "
         "on purpose; the cells above run them all for you."),
    ]


def notebook_cells(workflow: Workflow, path_lines: list[str]) -> list[tuple[str, str]]:
    """A Workflow's notebook, as (kind, text) cells: what it is for, the lines that find the
    Project, its inputs, then each step and its call, and the cell that runs what is next. One
    that reads straight down opens with its intended path, each step's cell below it. The
    lines that find the Project, its setup cell, are as write_notebook writes them."""
    cells = [("markdown", about_cell(workflow)), cell_as_written("code", "\n".join(path_lines))]
    if workflow.inputs:
        cells.append(("code", inputs_cell(workflow)))
    straight_down = reads_straight_down(workflow)
    if straight_down:
        cells += intended_path_cells(workflow)
    elif any(step.decides for step in workflow.steps):
        cells.append(("code", DECISIONS_CELL))
    for number, step in enumerate(workflow.steps, 1):
        cells.append(("markdown", step_cell(number, workflow, step)))
        if step.call:
            cells.append(("code", step.call))
        elif step.decides:
            cells.append(("code", DECISIONS_TO_ANSWER_CELL))
    if workflow.inputs:
        cells.append(("code", "project.do_next()"))
    if not straight_down:
        cells.append(("code", run_cell_text(workflow)))
    return cells


def run_cell_text(workflow: Workflow, heading: str = "") -> str:
    """A cell running project.run_workflow, which runs every step left: a notebook's last
    cell, or, under `heading`, one of its intended path's two run cells: the same call, its
    first lines saying which run it is."""
    given = "".join(f", {name}={name}" for name in workflow.run_with)
    first = "# Every step left, in place of their cells, up to the first only you can do.\n"
    if heading == RUN_UP_TO_DECISIONS:
        first = (f"# {heading}: every step left, up to the first only you can do, such as a\n"
                 "# Decision, whose DECISIONS it prints to paste into the cell under it.\n")
    elif heading == RUN_THE_REST:
        first = (f"# {heading}: the same call, run again once you have answered: it goes\n"
                 "# on from where it stopped, and stops again at a refusal or a Decision left\n"
                 "# open; a compare that failed stops nothing.\n")
    elif heading:
        first = f"# {heading}: every step left, up to the first only you can do.\n"
    return (first + "# Add dry_run=True to see the Hive it would send, sending nothing through "
            "your\n# execute: help(project.run_workflow) says the steps it still runs:\n"
            f'project.run_workflow("{workflow.name}"{given})')


def given_inputs(root: Path, workflow: Workflow) -> dict[str, object]:
    """A Workflow's inputs, as its notebook's names cell holds them: each name given a
    plain value there, and its decisions cell's DECISIONS, the cell holding a DECISIONS = line,
    when it has one, a Run value's function it imports from the Project's own files among its
    values. A value that isn't plain Python, but such a function, or a notebook that isn't
    there, gives none."""
    text = file_text(notebook_path(root, workflow))
    if not text or not workflow.inputs:
        return {}
    names = {each.name for each in workflow.inputs}
    first_line = f"{workflow.inputs[0].name} ="
    given: dict[str, object] = {}
    for cell in json.loads(text).get("cells", []):
        source = "".join(cell.get("source", []))
        if cell.get("cell_type") != "code":
            continue
        # A names cell may start with an UPGRADE mark an Upgrade put above its first line.
        lines = source.split("\n")
        if any(line.startswith(first_line) for line in lines):
            given.update(plain_assignments(source, names))
        elif any(line.startswith(f"{DECISIONS} =") for line in lines):
            given.update(_decisions_assignment(root, source))
    return given


def _decisions_assignment(root: Path, source: str) -> dict[str, object]:
    """The DECISIONS a decisions cell assigns: plain values, and each Run value's function it
    imports from a file of the Project's, such as building_blocks/run_values.py (Toolbox 8.4),
    read without running the cell. A name it doesn't import from the Project gives none."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    imported = _project_imports(root, tree)
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id == DECISIONS):
            try:
                return {DECISIONS: _value_of(node.value, imported)}
            except ValueError:
                return {}
    return {}


def _project_imports(root: Path, tree: ast.Module) -> dict[str, object]:
    """Each name a cell imports from a module of the Project's own, the module a file under
    `root`, such as building_blocks.run_values, by the name the cell gives it: those imports
    alone are run, as load runs a logic cell's."""
    own = [node for node in tree.body
           if isinstance(node, ast.ImportFrom) and node.module and not node.level
           and root.joinpath(*node.module.split(".")).with_suffix(".py").is_file()]
    if not own:
        return {}
    names = []
    for node in own:
        names += [alias.asname or alias.name for alias in node.names]
    ran = run_logic(root, "\n".join(ast.unparse(node) for node in own), "decisions_cell")
    return {name: ran[name] for name in names if name in ran}


def _value_of(node: ast.expr, imported: dict[str, object]) -> object:
    """A plain value a decisions cell writes, as ast.literal_eval reads one, but a name it
    imported, which stands for what it imported, and a Script tag's answer hivevar(...),
    whose default is either (Toolbox 8.7)."""
    if isinstance(node, ast.Name) and node.id in imported:
        return imported[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and (
            node.func.id == "hivevar"):
        return _hivevar_of(node, imported)
    if isinstance(node, ast.Dict):
        return {_value_of(key, imported): _value_of(value, imported)
                for key, value in zip(node.keys, node.values, strict=True)}
    if isinstance(node, ast.List):
        return [_value_of(each, imported) for each in node.elts]
    return ast.literal_eval(node)


def _hivevar_of(node: ast.Call, imported: dict[str, object]) -> object:
    """The Hivevar a decisions cell's hivevar(...) makes, its NAME and default read as plain
    values or imported names; ValueError, as for any value it can't read, when they aren't,
    and when hivevar refuses them."""
    arguments = [_value_of(each, imported) for each in node.args]
    keywords = {each.arg: _value_of(each.value, imported) for each in node.keywords}
    try:
        return hivevar(*arguments, **keywords)
    except (TypeError, ValueError) as error:
        raise ValueError(f"hivevar(...) can't be read: {error}") from error


def plain_assignments(source: str, names: set[str]) -> dict[str, object]:
    """Each name in `names` a source assigns a plain value: text, a number, a list of them."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    found: dict[str, object] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if isinstance(target, ast.Name) and target.id in names:
            try:
                found[target.id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    return found


def is_startable(workflow: Workflow) -> bool:
    """Whether a Workflow has an input that starts it, so check() and do_next() read it."""
    return any(each.starts for each in workflow.inputs)


# The one file a Project held before 7.0, in warehouse.py's place: check() reports it.
OLD_SEND = "send.py"
# The first code cell of every admin notebook: the Project folder, one up, on Python's path.
ADMIN_PATH_LINES = [
    "import pathlib",
    "import sys",
    "sys.path.insert(0, str(pathlib.Path.cwd().parent))  # the Project: one up from admin/",
    "",
    "from sqlglot_composer import project",
]
# The first code cell of every Workflow's notebook: the Project folder, three up from
# admin/workflows/<name>/, on Python's path, the warehouse's two calls, and the line that
# connects them to the user's connection.
WORKFLOW_PATH_LINES = [
    "import pathlib",
    "import sys",
    "sys.path.insert(0, str(pathlib.Path.cwd().parents[2]))  # the Project: three up",
    "",
    "from sqlglot_composer import admin, hive_settings, project, run_execute, run_query, "
    "show_hive",
    "from warehouse import connect, query, execute",
    *CONNECT_LINES.split("\n"),
]
# The code cells of admin/check_references.ipynb, after the path: the Reference sheet read,
# each table it lists checked, and a last cell for a check on a table's own Table reference.
CHECK_REFERENCES_CELLS = [
    f'''import csv

from sqlglot_composer import Table, all_of, check_key, check_table_reference, equals
from warehouse import connect, query
{CONNECT_LINES}

# The Reference sheet: a row per column of every Table reference in references/, with its
# type, and "yes" for a partition column and for a column in the Key.
print(project.refresh_reference_sheet())
sheet = pathlib.Path.cwd().parent / "references" / "reference_sheet.csv"
with open(sheet, encoding="utf-8", newline="") as file:
    rows = list(csv.DictReader(file))''',
    r'''# Each table, as the Reference sheet holds it, compared with the table in the warehouse;
# then its Key, where it has one.
for name in sorted({row["table"] for row in rows}):
    columns = [row for row in rows if row["table"] == name]
    partitions = [row["column"] for row in columns if row["partition"] == "yes"]
    key = [row["column"] for row in columns if row["in_key"] == "yes"]
    table = Table(name, columns={row["column"]: row["type"] or None for row in columns},
                  partitioned_by=partitions, key=key or None)
    found = check_table_reference(table, query=query)
    print(found)
    database, _, short = name.rpartition(".")
    if not key:
        print(f"{name} has no Key, so there is no Key to check.")
    elif not found.ok:
        print(f"{name}: its Key is checked once the problems above are fixed.")
    elif partitions:
        # Its Key on its latest Partition, of those SHOW PARTITIONS lists, such as
        # dt=2026-09-24: checking every one would read the whole table.
        shown = query(f"SHOW PARTITIONS {name}")
        partition_names = sorted(str(each) for each in shown.iloc[:, 0])
        if not partition_names:
            print(f"{name} holds no Partition yet, so there are no rows to check its Key on.")
        else:
            print(f"{name} is partitioned by {' and '.join(partitions)}, so its Key is checked "
                  f"on its latest Partition, the last of {len(partition_names)} that SHOW "
                  "PARTITIONS lists: checking every one would read the whole table.")
            on_the_latest = []
            for pair in partition_names[-1].split("/"):
                column, value = pair.split("=", 1)
                on_the_latest.append(equals(getattr(table, column), value))
            print(check_key(table, query=query, where=all_of(*on_the_latest)))
        if len(partition_names) > 1:
            column, value = partition_names[0].split("/")[0].split("=", 1)
            print("To check it on another, in the last cell:\n"
                  f"    from references.{database}__{short} import {short}\n"
                  f"    print(check_key({short}, query=query, "
                  f'where=equals({short}.{column}, "{value}")))')
    else:
        print(check_key(table, query=query))
    print()''',
    '''\
# A table checked on its own Table reference: a Saved table's storage, its folder and file
# format, which the Reference sheet doesn't hold, and a partitioned table's Key on another
# Partition than the latest, the one where= picks. Uncomment, and write your table, and a
# value of its partition column, as the cell above printed:
# from sqlglot_composer import equals
# from references.ops__job_runs import job_runs
# print(check_table_reference(job_runs, query=query))
# print(check_key(job_runs, query=query, where=equals(job_runs.dt, "2026-09-24")))''',
]
# The admin notebooks start() writes: each one's text cell, then its code cells after the path.
ADMIN_NOTEBOOKS = {
    "new_block": (
        "# New Building block\n\nWrites a Building block, a piece several Table notebooks "
        "share, into `building_blocks/<name>.py`, from `templates/building_block.py`, and "
        "registers it. Its name is a Python name, such as `runs_per_job`, and a notebook's "
        "logic cell imports it by that name: `from building_blocks.runs_per_job import "
        "runs_per_job`. Refuses a name already taken. Never touches the warehouse. Name each "
        "in `BLOCKS`, run the cells, then fill in each new file's `<...>` and TODO lines. "
        "`remove.ipynb` archives one once no notebook imports it.",
        ['BLOCKS = []  # each Building block to make, by its Python name, such as '
         '["runs_per_job"]',
         "if BLOCKS:\n    print(project.new_block(BLOCKS))"],
    ),
    "remove": (
        "# Remove\n\nA fresh start: moves Table folders, Table references, Building blocks, "
        "Conversion folders and Scheduled runs into `admin/removed/`, each named by the time, "
        "and logs it. Nothing you wrote is deleted, so it can be undone. A table goes with its "
        "Table reference, and a Conversion with each Table folder and Table reference it made; "
        "one something else still reads is kept, and named. Each name removed is taken out of "
        "the Workflow notebooks, so `project.check()` names none of it: reload a notebook you "
        "have open before you save it. A table stays in the warehouse: for each created in "
        "your Dev Database, the report prints its `admin.drop_table` Hive, for you to send. "
        "Name one or many in each list below, then run the rest: each list left empty is "
        "passed over.",
        ['TABLES = []  # tables to archive, each with its Table reference, such as '
         '["mart.daily_job_runs"]\n'
         "REFERENCES = []  # Table references alone, by their tables' names, such as "
         '["ops.jobs"]\n'
         'BLOCKS = []  # Building blocks to archive, such as ["runs_per_job"]\n'
         "CONVERSIONS = []  # batches to archive, by the name you gave convert, each with what "
         'it made, such as ["weekly"]\n'
         'SCHEDULED_RUNS = []  # Scheduled runs to archive, such as ["weekly"]',
         "if TABLES:\n    print(project.remove_table(TABLES))",
         "if REFERENCES:\n    print(project.remove_reference(REFERENCES))",
         "if BLOCKS:\n    print(project.remove_block(BLOCKS))",
         "if CONVERSIONS:\n    print(project.remove_conversion(CONVERSIONS))",
         "if SCHEDULED_RUNS:\n    print(project.remove_scheduled_run(SCHEDULED_RUNS))"],
    ),
    "refresh_reference_sheet": (
        "# Refresh the Reference sheet\n\nRebuilds `references/reference_sheet.csv` from "
        "every file in `references/`: one row per column, with its type, whether it is a "
        "partition column or in the Key, its Aliases and its description. A Table notebook's "
        "last cell refreshes only its own table's rows. It also writes each Database's file "
        "again, such as `references/ops.py`, so that `from references import ops` gives "
        "`ops.jobs`: run it once a Table reference is filled in.",
        ["project.refresh_reference_sheet()"],
    ),
    "run_tables": (
        "# Run the tables\n\nWrites every table: each Table notebook's `write()`, read from "
        "its logic cell with `project.load`, each before the tables that read it. First, with "
        "no `execute`, it prints each Hive in that order and sends nothing; then, with your "
        "query and execute, it sends them. `tables=` picks some; leave it out for every Table "
        "folder the registry lists. The cell under the Project's path connects to the "
        "warehouse, as every notebook that reaches it does: a Run value that reads the "
        "warehouse needs it even to print.",
        [f"from warehouse import connect, execute\n{CONNECT_LINES}",
         "project.run_tables()  # first, with no execute: prints each Hive, sends nothing",
         "# project.run_tables(execute=execute)"],
    ),
    "scheduled_runs": (
        "# Scheduled runs, by hand\n\nWhat no Scheduled run does each time it runs, since it "
        "would be work for nothing each time: run these cells by hand, when you want them. "
        "To make a Scheduled run, use the schedule Workflow, "
        "`workflows/schedule/schedule.ipynb`. `project.check()` reports a loop "
        "among your tables, two or more each waiting on another so that none can be written "
        "first, naming the logic cell to mend, and changes nothing. "
        "`project.export_project_lineage()` writes `lineage/<time>-project.html` and its "
        "Markdown twin: every Saved table, what reads it, and which Scheduled runs write it, "
        "a table more than one writes marked and a loop drawn red. It builds each Scheduled "
        "run as its project.build_run(...) call does, as of today, with its parameters' "
        "defaults, and sends nothing. Name "
        "Scheduled runs in `RUNS` for each one's own: `project.export_run_lineage(RUNS)` "
        "writes its lineage into its folder's `lineage/`, and `project.export_run_hive(RUNS)` "
        "its built Hive, in order, into `<name>.hql` beside its notebook, to read, never to "
        "edit. Name tables in `TABLES` for `project.describe_logic(TABLES)`: each logic "
        "function of their Table notebooks, its hints and its docstring's first sentence, to "
        "paste under Copilot file 18. Each list left empty is passed over. The cell under the "
        "Project's path connects to the warehouse: a Run value that reads the warehouse needs "
        "it even to build.",
        [f"from warehouse import connect\n{CONNECT_LINES}",
         "project.check()  # a loop among your tables, and what else needs you",
         "project.export_project_lineage()  # every Saved table, and the runs that write each",
         'RUNS = []  # Scheduled runs, for each one\'s lineage and Hive, such as ["weekly"]\n'
         'TABLES = []  # tables whose logic to describe, such as ["mart.team_days"]',
         "if RUNS:\n    print(project.export_run_lineage(RUNS))  # in each one's lineage/",
         "if RUNS:\n    print(project.export_run_hive(RUNS))  # <name>.hql, to read",
         "if TABLES:\n    print(project.describe_logic(TABLES))  # to paste into Copilot"],
    ),
    "check_project": (
        "# Check the Project\n\nReports, and changes nothing: a Table folder, Table "
        "reference, Building block or Scheduled run the registry doesn't list (one made by "
        "hand, or left by a start you gave up), with the call that archives it; one the "
        "registry lists that isn't there; a Conversion folder no batch lists; a batch whose "
        "convert stopped before writing over files, with the `OVERWRITE` to answer them; "
        "and the next step of each Workflow you have started, in "
        "`workflows/`. Through your query, from the cell that connects, it also warns of each "
        "History table that lacks days its Seed loads, or holds one with no rows, naming "
        "them; a Warning stops nothing. `project.do_next()` runs the steps it can for you. "
        "Adopt one made by hand with `project.register(...)`, given its table's name, or the "
        "Building block's or Scheduled run's.",
        [f"from warehouse import connect, query\n{CONNECT_LINES}",
         "project.check(query=query)  # and a History table lacking days its Seed loads",
         "project.do_next()  # runs the next steps it can of each Workflow you have started",
         '# project.register("mart.your_table")\n# project.register("your_block")'],
    ),
    "lineage": (
        "# The Lineage state and the Lineage difference\n\n"
        "`admin/lineage/lineage_state.csv`, the Lineage state, records the logic of each "
        "column of your Project: its own logic and the rows that count for it, and its "
        "Effective logic, the same traced through every Saved table it reads, down to the "
        "tables the Project doesn't write. A row is added each time one changes, saying when, "
        "at which commit and from which call. Each Project action that changes a table or a "
        "Table reference records it already, and so does each Table notebook's cell 5, "
        "`export_hive()`: run the record cell below, `project.record_lineage_state()`, after a "
        "change made any other way, such as a Table reference edited by hand. "
        "`project.check()` says when the state is behind.\n\n"
        "The difference cell after it writes the Lineage difference, "
        "`admin/lineage/<time>-difference.html`, and its Markdown twin: each column with an "
        "Own change, its own logic changed, and each with an Inherited change, its own logic "
        "the same but something it reads, up its chain, changed, with that chain down to the "
        "change it comes from, and when `admin/sent.csv` shows each changed table was next "
        "written. `SINCE` takes a time, such as `\"2026-11-20\"`, or a commit, such as "
        "`\"1a2b3c4\"`: left `None`, it compares the newest recording with the one before. "
        "`TABLES` takes a table's name, such as `\"mart.team_days\"`, or a list of them, to "
        "show only those and the chains that reach them. Neither cell reaches the warehouse, "
        "so this notebook needs no `connect(...)`.",
        ["project.record_lineage_state()  # after a change no Project action or cell 5 made",
         "SINCE = None  # a time or a commit, such as \"2026-11-20\"; None: the one before\n"
         "TABLES = None  # a table's name or a list, such as \"mart.team_days\"; None: all\n"
         "project.export_lineage_difference(since=SINCE, tables=TABLES)"],
    ),
    "run_logs": (
        "# The Run logs, collated\n\nEach Scheduled run writes its Run log, `run_log.csv` "
        "beside its notebook, as its Loop cell runs: a line for each Run day, ok or failed, "
        "and the error of a day that failed. The cell below reads every "
        "`scheduled_runs/*/run_log.csv` and writes them into one, `admin/run_log.csv`, each "
        "line naming its Scheduled run, sorted by Run day, then by Scheduled run. It prints "
        "the lines that failed: to run a day again, find the `days = [...]` line in the output "
        "of the run that failed, and paste it into that run's Days cell. It reads no "
        "warehouse, so this notebook needs no `connect(...)`.",
        ["# writes admin/run_log.csv, and prints the failed lines\nproject.collate_run_logs()"],
    ),
    "check_references": (
        "# Check the Table references\n\nCompares every Table reference in `references/` "
        "with its table in the warehouse, through your query, and prints what differs, with "
        "the line to change. Then it checks the Key of each table that has one: that no two "
        "rows share it. It changes nothing in the warehouse; its first cell refreshes the "
        "Reference sheet, so it writes `references/reference_sheet.csv` and the Database "
        "modules again and records the Project's Lineage state, and no other file. A Saved "
        "table you haven't created yet reports that DESCRIBE failed, as each of the Example "
        "projects' does: that is expected. It "
        "reads each table from the Reference sheet: its columns, "
        "their types, its partition columns and its Key. A partitioned table's Key is checked "
        "on its latest Partition, the last SHOW PARTITIONS lists, since checking every one "
        "would read the whole table; the last cell checks it on another you name. A Saved "
        "table's storage, its folder and file format, isn't in the sheet: the last cell "
        "checks it on the table's own Table reference, and the check prints the lines to "
        "write there.",
        CHECK_REFERENCES_CELLS,
    ),
}


def admin_notebook_cells(name: str) -> list[tuple[str, str]]:
    """The cells of one admin notebook, such as check_project: what it is for, the lines that
    put the Project on Python's path, then its own code cells, each as write_notebook writes
    it."""
    about, cells = ADMIN_NOTEBOOKS[name]
    return [("markdown", about), ("code", "\n".join(ADMIN_PATH_LINES)),
            *[cell_as_written("code", cell) for cell in cells]]
