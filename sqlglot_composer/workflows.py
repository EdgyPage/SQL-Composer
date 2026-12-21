"""The Workflows: each ordered list of steps that takes a Project to one end goal.

A Workflow starts from its start materials, what the user brings, and ends at its end
artifacts. Each step takes what it needs, which earlier steps or the start materials gave, and
makes what it makes. Each is one of four kinds:

- a **file step**, which touches only files, or only prints, never the Warehouse, and can
  be run for the user: a Project action, or show_hive;
- a **permission**, a call to the Warehouse the user makes on purpose, which the user reads as
  "a call to the warehouse";
- a **decision**, which needs the user's judgement, such as a risk the original Hive took;
- **fiddling**, a step the user does by hand though the code already knows the answer: typing a
  name it knows, uncommenting a call, pasting or splitting a file, filling a placeholder.

Toolbox 8.0 removes the fiddling, Workflow by Workflow. Each Workflow's notebook,
admin/workflows/<name>/<name>.ipynb, is written from its list here: a names cell holding its
inputs, the start materials the user fills in once, then a cell for each step, whose call reads
them. Each step can say whether it is done, read from the Project's files and the inputs, and a
file step can run itself: project.check() names each started Workflow's next step, and
project.do_next() runs the file steps up to the first it can't run for the user. A step that
calls the Warehouse can send itself too, through the user's query and execute:
project.run_workflow(...) runs every step left, up to the first that needs the user.
`tools/workflow_graph.py`, on dev, draws the lists and counts each kind of step.
"""

from __future__ import annotations

import ast
import contextlib
import csv
import io
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from . import decisions
from .core import kinds
from .notebooks import cell_as_written, read_cells_if_readable, write_cell_text
from .project_files import REFERENCE, SCHEDULED_RUN, table_stem
from .core.run_values import hivevar
from .core.shared import escaped_literal, in_words, items_of, split_table_name
from .unchecked import SENT
from .upgrades import MARK_LINE, marks_in, project_version

if TYPE_CHECKING:  # project.py imports this file, so its name is for the hints alone
    import pandas as pd

    from .core.clauses import Statement
    from .project import ProjectReport
    from .unchecked import SessionSettings, UncheckedStatement

FILE_STEP = "file step"
PERMISSION = "permission"
DECISION = "decision"
# How a decision step's text opens: run the cell under it, which says what to answer.
RUN_THE_CHECK_CELL = ("Run the cell below, `project.check()`: it names each open Decision and "
                      "prints a whole `DECISIONS` to paste over the decisions cell's")
FIDDLING = "fiddling"
KINDS = (FILE_STEP, PERMISSION, DECISION, FIDDLING)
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

# Each Workflow's folder in a Project, and the file naming the user's two Databases.
WORKFLOWS_FOLDER = Path("admin") / "workflows"
DATABASES = Path("admin") / "databases.py"
# A batch's index, in the convert Workflow's folder: what each statement became, and its
# record, written.json, of the tables it made and each file it wrote, with its hash.
BATCHES = WORKFLOWS_FOLDER / "convert"
BATCH_LIST = "batch.md"
BATCH_RECORD = "written.json"
# A batch's folder once the compare step has compared every table it made, passed or not,
# which check names done; and each table's result, in its conversion/ folder, saying whether
# it passed.
FINISHED = "finished"
# Each table promote made in prod: its dev table, whether it reads itself, and each file of its
# prod Table folder, with its hash, to tell one edited by hand.
PROMOTED = WORKFLOWS_FOLDER / "promote" / "promoted.json"
COMPARED = "compare.md"
PASSED = "Passed: "
FAILED = "Failed: "
COMPARED_AT = "Compared at "
# A result of a compare that wasn't sent, as a query alone whose value only the user's program
# fills (Toolbox 8.10, ticket 03): why, then when it was checked.
NOT_COMPARED = "Not compared: "
CHECKED_AT = "Checked at "
# What compare_result says of a table, by its results.
RESULT_PASSED = "passed"
RESULT_FAILED = "failed"
RESULT_NOT_COMPARED = "not compared"
# Each result compare.md keeps, one for each Partition compared, starts on a line of its own:
# "## dt = '2026-09-24'", or "## Every row" for a table compared whole.
RESULT_HEADING = "## "
# A converted table's own folder, in its Table folder, and its checklist there, a view of its
# open Decisions.
CONVERSION = "conversion"
CHECKLIST = "checklist.md"
# The convert notebook's switch making each script of FILES a batch of its own (Toolbox 8.5).
EACH_SCRIPT_ITS_OWN_BATCH = "EACH_SCRIPT_ITS_OWN_BATCH"
# What admin/sent.csv calls each send of a Seed (Toolbox 8.10), so a write step tells it from
# a write.
SEED_SENT = "seed"
# A placeholder a Template leaves to fill in, such as <PARTITION_COLUMN>.
PLACEHOLDER = decisions.PLACEHOLDER_WORD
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
    notebook's names cell holds them."""

    name: str
    kind: str
    needs: tuple[str, ...]
    makes: tuple[str, ...]
    call: str = ""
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
    send: Callable[[dict[str, object], Calls], list[str]] | None = None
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


# --- What the Project's files say -------------------------------------------------------------


def names_in(inputs: dict[str, object], name: str) -> list[str]:
    """An input that names tables, as a list: one name as a list of it."""
    given = inputs.get(name)
    if isinstance(given, str):
        return [given]
    if isinstance(given, (list, tuple)):
        return [str(each) for each in given]
    return []


# The two Databases admin/databases.py gives, and the setting each must hold, its name, and the
# one the Toolbox reads beside it, the folder each of its tables' files go under.
DATABASE_NAMES = ("DEV", "PROD")
DATABASE_NAME = "database"
LOCATION_ROOT = "location_root"
# What a refusal of admin/databases.py says it should look like.
_SETTINGS_EXAMPLE = 'DEV = {"database": "mart_dev", "location_root": "/data/your_team/dev"}'


def read_database_settings(root: Path) -> dict[str, dict[str, str]]:
    """The Database settings admin/databases.py gives DEV and PROD, by name, each as written:
    "<DEV_DATABASE>" until the user fills it in. A name given as text alone, as 8.4 wrote
    them, such as DEV = "mart_dev", is read as {"database": "mart_dev"} (Toolbox 8.5). A
    Database it doesn't give is left out, and so is each when the file isn't Python. It
    refuses, naming it: a Database given as neither a dict nor text, a dict with no
    "database", a value that isn't text, and a name given in one and not the other."""
    text = file_text(root / DATABASES)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    found: dict[str, dict[str, str]] = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in DATABASE_NAMES):
            found[node.targets[0].id] = _database_settings_of(node.targets[0].id, node.value)
    if len(found) == len(DATABASE_NAMES):
        _check_the_same_names_in_both(found)
    return found


def _database_settings_of(name: str, value: ast.expr) -> dict[str, str]:
    """One Database's settings, DEV's or PROD's, from the code that gives them: refused unless
    it is text alone, or a dict of text holding "database"."""
    from .core.refusals import refuse  # it imports what imports this

    try:
        given = ast.literal_eval(value)
    except ValueError:
        given = ast.unparse(value)
    if isinstance(given, str) and isinstance(value, ast.Constant):
        return {DATABASE_NAME: given}
    if not isinstance(given, dict):
        refuse(what=f"admin/databases.py: {name} is {given!r}, which is neither the Database's "
               "settings, a dict, nor its name.",
               why="The Workflows read each Database's settings from it: its name, and the "
               "folder its tables' files go under.",
               fix=f"Write it as a dict, such as {_SETTINGS_EXAMPLE}.", error=ValueError)
    for setting, each in given.items():
        if not isinstance(setting, str) or not isinstance(each, str):
            refuse(what=f"admin/databases.py: {name}[{escaped_literal(setting)}] is "
                   f"{each!r}, which isn't text.",
                   why="Each Database setting is text the Toolbox, or your code, writes "
                   "where it is needed, such as a folder's path or an account's name.",
                   fix=f"Write each setting's name and value in quotes, such as "
                   f"{_SETTINGS_EXAMPLE}.", error=ValueError)
    if DATABASE_NAME not in given:
        refuse(what=f'admin/databases.py: {name} has no "{DATABASE_NAME}".',
               why=f'"{DATABASE_NAME}" is the Database\'s name, which every Workflow reads.',
               fix=f"Add it, such as {_SETTINGS_EXAMPLE}.", error=ValueError)
    return given


def _check_the_same_names_in_both(found: dict[str, dict[str, str]]) -> None:
    """Refuse a setting DEV gives and PROD doesn't, or PROD and not DEV, naming it."""
    from .core.refusals import refuse  # it imports what imports this

    for name, other in (DATABASE_NAMES, DATABASE_NAMES[::-1]):
        missing = [setting for setting in found[name] if setting not in found[other]]
        if missing:
            refuse(what=f'admin/databases.py: "{missing[0]}" is in {name} but not in '
                   f"{other}.",
                   why="Carrying a table from dev to prod swaps each of DEV's settings for "
                   "PROD's, name by name, so each needs its own value for it.",
                   fix=f'Add "{missing[0]}" to {other}, with its own value, or take it out of '
                   f"{name}.", error=ValueError)


def database_name(root: Path, which: str) -> str:
    """The name admin/databases.py gives DEV's or PROD's Database, `which`, as written, such
    as "<DEV_DATABASE>"; "" when it gives none."""
    return read_database_settings(root).get(which, {}).get(DATABASE_NAME, "")


def location_root(root: Path, database: str) -> str | None:
    """The folder admin/databases.py gives the tables of `database`, DEV's or PROD's by its
    name, to go under: None for any other Database, or one whose root isn't filled in."""
    for settings in read_database_settings(root).values():
        given = settings.get(LOCATION_ROOT, "")
        if settings[DATABASE_NAME] == database and given and not PLACEHOLDER.search(given):
            return given
    return None


def databases_to_fill(root: Path, names: tuple[str, ...]) -> list[str]:
    """Each setting of the Databases `names` gives, such as DEV, that admin/databases.py
    doesn't fill in yet, as DEV["database"]; the Database's name alone when it gives none."""
    given = read_database_settings(root)
    left = []
    for name in names:
        settings = given.get(name, {DATABASE_NAME: ""})
        left += [f'{name}["{setting}"]' for setting, value in settings.items()
                 if not value or PLACEHOLDER.search(value)]
    return left


def sent_rows(root: Path) -> list[dict[str, str]]:
    """Each Warehouse send admin/sent.csv records, oldest first; none when there is no file."""
    path = root / SENT
    if not path.is_file():
        return []
    with open(path, encoding="utf-8", newline="") as rows:
        return list(csv.DictReader(rows))


def was_sent(root: Path, kind: str, table: str) -> bool:
    """Whether admin/sent.csv records a send of `kind`, such as "write", for `table`."""
    return times_sent(root, kind, table) > 0


def times_sent(root: Path, kind: str, table: str) -> int:
    """How many sends of `kind`, such as "write", admin/sent.csv records for `table`."""
    return len([row for row in sent_rows(root)
                if row["kind"] == kind and table in row["tables"].split(";")])


def scripts_in(folder: Path) -> list[Path]:
    """Each .hql file in a folder, in name order: what convert's FILES, left [], reads beside
    the convert notebook."""
    return sorted(path for path in folder.glob("*.hql") if path.is_file())


def file_text(path: Path) -> str:
    """A file's text, or nothing when it isn't there."""
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def every_table_folder_made(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each table TABLES names has its Table folder."""
    tables = names_in(inputs, "TABLES")
    return bool(tables) and all((root / "tables" / table_stem(table)).is_dir()
                                for table in tables)


def every_reference_written(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each table TABLES names has its Table reference."""
    tables = names_in(inputs, "TABLES")
    return bool(tables) and all(reference_path(root, table).is_file() for table in tables)


def reference_path(root: Path, table: str) -> Path:
    """A table's Table reference in a Project."""
    return root / "references" / f"{table_stem(table)}.py"


# The decisions cell's name, the code cell beside the names cell of a Workflow whose step
# waits on Decisions.
DECISIONS = decisions.DECISIONS_NAME
# The kinds of Decision each Workflow's decision step waits on.
DEV_DECISIONS = decisions.ANSWERED_KINDS
PROD_DECISIONS = (decisions.LOCATION,)
SOURCE_DECISIONS = (decisions.KEY,)


def open_decisions_of(root: Path, tables: list[str],
                      kinds: tuple[str, ...]) -> list[decisions.Decision]:
    """Each Decision of `kinds` the Table references of `tables` leave open, table by table."""
    found = []
    for table in tables:
        found += decisions.open_decisions(file_text(reference_path(root, table)), table,
                                          kinds)
    return found


def _every_decision_answered(root: Path, tables: list[str], kinds: tuple[str, ...],
                             inputs: dict[str, object]) -> bool:
    """Whether the decisions cell answers each Decision of `kinds` the tables leave open,
    each table's Table reference written: none answers a Decision not yet asked."""
    if not tables or not all(reference_path(root, table).is_file() for table in tables):
        return False
    answers = inputs.get(DECISIONS)
    if not isinstance(answers, dict):
        answers = {}
    for table in tables:
        text = file_text(reference_path(root, table))
        # all_tables' answer first, then the table's own over it.
        answer = decisions.table_answer(answers, table, text)
        for decision in decisions.open_decisions(text, table, kinds):
            if not decisions.is_answered(decision, answer):
                return False
    return True


def _every_decision_made(root: Path, tables: list[str], kinds: tuple[str, ...],
                         inputs: dict[str, object] | None = None) -> bool:
    """Whether the tables' Table references leave no Decision of `kinds` open, and hold each
    seed limit the decisions cell of `inputs` gives, which no Decision asks for: a "seed"
    answer typed once the rest are written is written too."""
    if not tables or not all(reference_path(root, table).is_file() for table in tables):
        return False
    if open_decisions_of(root, tables, kinds):
        return False
    answers = (inputs or {}).get(DECISIONS)
    if not isinstance(answers, dict):
        return True
    return all(_has_seed_written(answers, table, file_text(reference_path(root, table)))
               for table in tables)


def _has_seed_written(answers: dict[str, object], table: str, text: str) -> bool:
    """Whether a table's Table reference, `text`, holds the seed limits the decisions cell's
    `answers` give it, all_tables' among them: true when they give none, or it has no SEED."""
    answer = decisions.seed_answer(answers, table, text,
                                   decisions.table_answer(answers, table, text))
    limits = answer.get(decisions.SEED)
    written = decisions.seed_line(text)
    if not isinstance(limits, dict) or written is None:
        return True
    return written == decisions.SEED_START.removesuffix("{") + decisions.seed_python(limits)


def every_dev_decision_answered(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the decisions cell answers each Decision the batch's tables leave open."""
    return every_batch_converted(root, inputs) and _every_decision_answered(
        root, names_in(inputs, "TABLES"), DEV_DECISIONS, inputs)


def every_dev_decision_made(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the batch's tables' Table references leave no Decision open, and hold the
    decisions cell's seed limits."""
    return every_batch_converted(root, inputs) and _every_decision_made(
        root, names_in(inputs, "TABLES"), DEV_DECISIONS, inputs)


def every_prod_decision_answered(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the decisions cell answers each Decision the prod copies leave open."""
    return _every_decision_answered(root, names_in(prod_inputs(root, inputs), "TABLES"),
                                    PROD_DECISIONS, inputs)


def every_prod_decision_made(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the prod copies' Table references leave no Decision open, and hold the
    decisions cell's seed limits."""
    return _every_decision_made(root, names_in(prod_inputs(root, inputs), "TABLES"),
                                PROD_DECISIONS, inputs)


def every_source_decision_answered(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the decisions cell answers each Key the tables' Table references leave open."""
    return _every_decision_answered(root, names_in(inputs, "TABLES"), SOURCE_DECISIONS,
                                    inputs)


def every_source_decision_made(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the tables' Table references leave no Key open."""
    return _every_decision_made(root, names_in(inputs, "TABLES"), SOURCE_DECISIONS)


def decisions_waited_on(root: Path, workflow: Workflow, inputs: dict[str, object],
                        step: Step) -> list[decisions.Decision]:
    """Each Decision a decision step waits on, for the tables of its Workflow's instance: the
    prod copies' for promote."""
    if not step.decides:
        return []
    if workflow.name == "promote":
        inputs = prod_inputs(root, inputs)
    return open_decisions_of(root, names_in(inputs, "TABLES"), step.decides)


def proposed_keys_waited_on(root: Path, workflow: Workflow, inputs: dict[str, object],
                            step: Step) -> list[str]:
    """Each table of a decision step that decides Keys whose Table reference holds a Key the
    Toolbox proposed, made or still open, which "all_tables": {"key": "proposed"} accepts:
    the prod copies' for promote."""
    if decisions.KEY not in step.decides:
        return []
    if workflow.name == "promote":
        inputs = prod_inputs(root, inputs)
    return [table for table in names_in(inputs, "TABLES")
            if decisions.proposed_key(file_text(reference_path(root, table))) is not None]


def write_the_decisions(inputs: dict[str, object]) -> ProjectReport:
    """The step that writes each answer of the decisions cell into its table's Table
    reference, all_tables' into each table TABLES names: a convert batch's own tables, or,
    when each script is its own batch, every batch's, as one decisions cell answers them all."""
    return write_the_decisions_through(inputs, None)


def write_the_batch_decisions(inputs: dict[str, object], calls: Calls) -> list[str]:
    """Convert's step that writes each answer, as write_the_decisions does, given your query,
    which writes the Table reference of a table a "sources" answer gives that has none
    (Toolbox 8.10). It writes files only, so a dry run runs it too, but where it would add a
    Table reference: then a dry run says the DESCRIBE it would send, and writes nothing."""
    from . import project  # project.py imports this file

    if calls.dry_run:
        answers = inputs.get(DECISIONS)
        missing = project.references_write_decisions_adds(
            answers if isinstance(answers, dict) else {})
        if missing:
            return say_references_would_be_added(missing, calls)
    return write_the_decisions_through(inputs, calls.query).lines


def say_references_would_be_added(missing: list[str], calls: Calls) -> list[str]:
    """What a dry run of a step that would add the Table reference of each of `missing` says,
    in place of running it: the DESCRIBE it would send for each through your query, and that
    it writes nothing, so the file steps after it are only named."""
    files = [REFERENCE.shown(table_stem(table)) for table in missing]
    lines = calls.say_would_send([f"would send: DESCRIBE {table}" for table in missing])
    return [*lines, f"would add {in_words(files)}, each from its DESCRIBE, then run this step: "
            "a dry run writes neither"]


def write_the_decisions_through(inputs: dict[str, object],
                                query: Callable[[str], pd.DataFrame] | None) -> ProjectReport:
    """project.write_decisions of the decisions cell, for the tables TABLES names or every
    batch's, given `query`, or None."""
    from . import project  # project.py imports this file

    answers = inputs.get(DECISIONS)
    tables = names_in(inputs, "TABLES_OF_EVERY_BATCH") or names_in(inputs, "TABLES")
    return project.write_decisions(answers if isinstance(answers, dict) else {},
                                   tables=tables, query=query)


def write_the_prod_decisions(inputs: dict[str, object]) -> ProjectReport:
    """The step that writes each answer of promote's decisions cell into its prod copy's Table
    reference, all_tables' into the prod copy of each table TABLES names, each Run value's
    import pointed at its Building block's prod copy (Toolbox 8.5)."""
    from . import project  # project.py imports this file

    answers = inputs.get(DECISIONS)
    tables = project.promoted_tables(names_in(inputs, "TABLES"))
    written = project.write_decisions(answers if isinstance(answers, dict) else {},
                                      tables=tables)
    return project.ProjectReport([*written.lines, *project.prod_run_values_pointed(tables)])


def every_preview_builds(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each table's notebook's logic runs and its preview() builds its Statement."""
    from . import project  # project.py imports this file

    tables = names_in(inputs, "TABLES")
    return bool(tables) and all(project.preview_builds(root, table) for table in tables)


def every_reference_from_logic(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each table's Table reference is written, its columns no longer new_table's
    <COLUMNS>."""
    paths = [reference_path(root, table) for table in names_in(inputs, "TABLES")]
    return bool(paths) and all(path.is_file() and decisions.has_columns_written(file_text(path))
                               for path in paths)


def every_new_table_decision_answered(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the decisions cell answers each Decision the new tables' Table references,
    written from their logic, leave open."""
    return every_reference_from_logic(root, inputs) and _every_decision_answered(
        root, names_in(inputs, "TABLES"), DEV_DECISIONS, inputs)


def every_new_table_decision_made(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the new tables' Table references, written from their logic, leave no Decision
    open."""
    return every_reference_from_logic(root, inputs) and _every_decision_made(
        root, names_in(inputs, "TABLES"), DEV_DECISIONS)


def every_batch_converted(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the batch NAME names has its batch.md, which convert writes last, and convert
    wrote the files of one of its tables at least. One that wrote none, each skipped, as when
    the DESCRIBE of a table it reads failed, isn't converted yet: its step runs again, and
    converts it again, once you mend what it said."""
    name = inputs.get("NAME")
    if not isinstance(name, str) or not name:
        return False
    if not (root / BATCHES / name / BATCH_LIST).is_file():
        return False
    tables = batch_record(root, name).get("tables", [])
    return not tables or any(_has_its_files(root, table) for table in tables)


def _has_its_files(root: Path, table: str) -> bool:
    """Whether convert wrote the files of a batch's `table`: its Table folder in tables/, or,
    for one the scripts only create, with a CREATE TABLE and no INSERT into it, its Table
    reference in references/ alone."""
    folder = root / "tables" / table_stem(table)
    return folder.is_dir() or reference_path(root, table).is_file()


def batch_instances(root: Path) -> list[dict[str, object]]:
    """Each batch convert made, as the convert Workflow's inputs: its name, and the tables
    its record lists. A finished one, in finished/, is among them, for its compare step to
    read when PARTITIONS has it compared again; instances_of passes it over."""
    found: list[dict[str, object]] = []
    folder = root / BATCHES
    if not folder.is_dir():
        return found
    records = [*folder.glob(f"*/{BATCH_RECORD}"), *folder.glob(f"{FINISHED}/*/{BATCH_RECORD}")]
    for record in sorted(records):
        kept = json.loads(record.read_text(encoding="utf-8"))
        # A table new_table made from its query: its own Workflow takes it on.
        if kept.get("made_for"):
            continue
        found.append({"NAME": record.parent.name, "TABLES": kept.get("tables", []),
                      "SEEDED": kept.get("seeded", []),
                      "MADE": list(kept.get("originals", {}))})
    return found


def batch_record_path(root: Path, name: str) -> Path | None:
    """Where the batch `name` keeps its record, written.json: in its folder in
    admin/workflows/convert/, or in finished/ once it is finished; None where it has none."""
    for folder in (root / BATCHES / name, root / BATCHES / FINISHED / name):
        if (folder / BATCH_RECORD).is_file():
            return folder / BATCH_RECORD
    return None


def batch_record(root: Path, name: str) -> dict[str, object]:
    """What the batch `name`'s written.json records, or nothing where it has none."""
    path = batch_record_path(root, name)
    if path is None:
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_batch_record(root: Path, name: str, record: dict[str, object]) -> None:
    """Write the batch `name`'s written.json, where batch_record reads it, its keys sorted."""
    batch_record_path(root, name).write_text(json.dumps(record, indent=1, sort_keys=True),
                                             encoding="utf-8")


def finished_batch_names(root: Path) -> list[str]:
    """Each batch the convert Workflow finished, by its name: its folder moved to
    admin/workflows/convert/finished/ once every table it wrote was compared. A table
    new_table made from its query is left out: its own Workflow takes it on."""
    names = []
    for record in sorted((root / BATCHES / FINISHED).glob(f"*/{BATCH_RECORD}")):
        if not json.loads(record.read_text(encoding="utf-8")).get("made_for"):
            names.append(record.parent.name)
    return names


def every_table_created(root: Path, inputs: dict[str, object]) -> bool:
    """Whether admin/sent.csv records a create of each table TABLES names."""
    tables = names_in(inputs, "TABLES")
    return bool(tables) and all(was_sent(root, "create", table) for table in tables)


def every_table_written(root: Path, inputs: dict[str, object]) -> bool:
    """Whether admin/sent.csv records a write of each table TABLES names: a write, or an
    Unchecked statement, its write kept as Hive, besides the seed of one SEEDED names, which a
    Workflow sent before 8.10 as an Unchecked statement too."""
    tables = names_in(inputs, "TABLES")
    seeded = names_in(inputs, "SEEDED")
    return bool(tables) and all(was_written(root, table, table in seeded) for table in tables)


def was_written(root: Path, table: str, seeded: bool) -> bool:
    """Whether admin/sent.csv records a write of `table`: a write, or an Unchecked statement
    besides its seed when it was `seeded` and its seed was sent as one, before 8.10. A Seed
    since, recorded as SEED_SENT, is no write."""
    if was_sent(root, "write", table):
        return True
    seeds = 0
    if seeded and not was_sent(root, SEED_SENT, table):
        seeds = 1
    return times_sent(root, "unchecked", table) > seeds


def every_table_compared(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each table MADE names, each a batch wrote, has a compare result since it was
    last written: passed, failed or not compared, since none stops the user (Toolbox 8.10)."""
    made = names_in(inputs, "MADE")
    return bool(made) and all(compare_result(root, table) is not None for table in made)


def compare_passed(root: Path, table: str) -> bool:
    """Whether each result a converted table's conversion/compare.md keeps says it passed,
    and admin/sent.csv records no write of it since."""
    return compare_result(root, table) == RESULT_PASSED


def compare_result(root: Path, table: str) -> str | None:
    """What a converted table's conversion/compare.md says of it: RESULT_FAILED when a result
    it keeps failed, else RESULT_NOT_COMPARED when one wasn't compared, else RESULT_PASSED;
    None when it keeps no result, or admin/sent.csv records a write of the table since one."""
    path = root / "tables" / table_stem(table) / CONVERSION / COMPARED
    text = file_text(path)
    said = [line for line in text.split("\n")
            if line.startswith((PASSED, FAILED, NOT_COMPARED))]
    times = compared_times(text)
    if not said or len(said) != len(times):
        return None
    if any(written > min(times) for written in write_times(root, table)):
        return None
    if any(line.startswith(FAILED) for line in said):
        return RESULT_FAILED
    if any(line.startswith(NOT_COMPARED) for line in said):
        return RESULT_NOT_COMPARED
    return RESULT_PASSED


def compared_times(text: str) -> list[str]:
    """When each result of a compare.md's text was compared, as its Compared at line says,
    such as 2026-10-31 09:30:00, or checked, for one not compared."""
    return [line.removeprefix(COMPARED_AT).removeprefix(CHECKED_AT).rstrip(".")
            for line in text.split("\n") if line.startswith((COMPARED_AT, CHECKED_AT))]


def write_times(root: Path, table: str) -> list[str]:
    """When admin/sent.csv records each write of `table`, as its time column holds it."""
    return [row["time"] for row in sent_rows(root)
            if row["kind"] in ("write", "unchecked") and table in row["tables"].split(";")]


def compare_results(text: str) -> dict[str, str]:
    """Each result a conversion/compare.md's text keeps, by the Partition it was compared on,
    as its RESULT_HEADING line names it. A compare.md from before 8.2 holds one result and no
    such line: it is kept under ""."""
    _, _, rest = text.partition(f"\n{RESULT_HEADING}")
    if rest:
        results = {}
        for block in rest.split(f"\n{RESULT_HEADING}"):
            compared_on, _, said = block.partition("\n")
            results[compared_on] = said.strip("\n")
        return results
    for status in (PASSED, FAILED):
        _, _, rest = text.partition(f"\n{status}")
        if rest:
            return {"": f"{status}{rest}".rstrip("\n")}
    return {}


def promoted_record(root: Path) -> dict[str, dict[str, object]]:
    """admin/workflows/promote/promoted.json: each prod table promote made, by its name; none
    before the first promote."""
    path = root / PROMOTED
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_promoted_record(root: Path, record: dict[str, dict[str, object]]) -> None:
    """Write admin/workflows/promote/promoted.json, as promoted_record reads it."""
    (root / PROMOTED).parent.mkdir(parents=True, exist_ok=True)
    (root / PROMOTED).write_text(json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")


def prod_inputs(root: Path, inputs: dict[str, object]) -> dict[str, object]:
    """The promote Workflow's inputs as its prod steps read them: TABLES, the prod copy of each
    dev table TABLES names, and SEEDED, those that read themselves; no TABLES when one isn't
    promoted yet, or is changed in dev since it was, which promote's first step promotes
    again."""
    from . import project  # project.py imports this file

    record = promoted_record(root)
    prod_of = {entry["dev"]: prod for prod, entry in record.items()}
    devs = names_in(inputs, "TABLES")
    if not devs or any(dev not in prod_of or project.changed_since_promoted(root, dev)
                       for dev in devs):
        return {"TABLES": [], "SEEDED": []}
    prods = [prod_of[dev] for dev in devs]
    return {"TABLES": prods, "SEEDED": [prod for prod in prods if record[prod]["seeded"]]}


def every_table_promoted(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each dev table TABLES names has its prod copy's Table folder."""
    prods = names_in(prod_inputs(root, inputs), "TABLES")
    return bool(prods) and all((root / "tables" / table_stem(prod)).is_dir() for prod in prods)


def every_prod_table_created(root: Path, inputs: dict[str, object]) -> bool:
    """Whether admin/sent.csv records a create of each prod copy."""
    return every_table_created(root, prod_inputs(root, inputs))


def every_prod_table_written(root: Path, inputs: dict[str, object]) -> bool:
    """Whether admin/sent.csv records a write of each prod copy since it was last promoted: a
    table changed in dev and promoted again is written again, its prod rows its new code's."""
    prods = prod_inputs(root, inputs)
    record = promoted_record(root)
    return every_table_written(root, prods) and all(
        _is_written_since_promoted(root, prod, record.get(prod, {}))
        for prod in names_in(prods, "TABLES"))


def _is_written_since_promoted(root: Path, prod: str, entry: dict[str, object]) -> bool:
    """Whether admin/sent.csv records more writes of a prod copy than it had when last
    promoted, as its promotion record, `entry`, counts them: true for a record from before
    8.5, which counts none."""
    before = entry.get("writes_when_promoted")
    if not isinstance(before, int):
        return True
    return len(write_times(root, prod)) > before


def promote_tables(inputs: dict[str, object]) -> ProjectReport:
    """project.promote for the tables TABLES names."""
    from . import project  # project.py imports this file

    return project.promote(names_in(inputs, "TABLES"))


# The Reference sheet: one row per column of every Table reference in references/.
REFERENCE_SHEET = Path("references") / "reference_sheet.csv"


def sheet_refresh_reason(root: Path, inputs: dict[str, object]) -> str:
    """Why the Reference sheet needs a refresh for the tables TABLES names, or "" when it
    needs none: no table named yet, as promote's before any prod copy is made; the sheet
    not written yet; or which Table references changed after it was, or aren't there."""
    tables = names_in(inputs, "TABLES")
    sheet = root / REFERENCE_SHEET
    if not tables:
        return "no table is named yet"
    if not sheet.is_file():
        return f"{REFERENCE_SHEET.as_posix()} isn't written yet"
    written = sheet.stat().st_mtime
    changed = []
    for table in tables:
        path = reference_path(root, table)
        if not path.is_file() or path.stat().st_mtime > written:
            changed.append(path.relative_to(root).as_posix())
    if not changed:
        return ""
    # A Table reference that isn't there counts as changed: the sheet can't match it either.
    return (f"{in_words(changed)} changed after {REFERENCE_SHEET.as_posix()} was last "
            "written")


def prod_sheet_refresh_reason(root: Path, inputs: dict[str, object]) -> str:
    """Why the Reference sheet needs a refresh for each prod copy; "" when it needs none."""
    return sheet_refresh_reason(root, prod_inputs(root, inputs))


def reference_sheet_is_fresh(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the Reference sheet was written after each of these tables' Table references:
    no when it names none, as promote's before any prod copy is made."""
    return not sheet_refresh_reason(root, inputs)


def prod_sheet_is_fresh(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the Reference sheet was written after each prod copy's Table reference."""
    return reference_sheet_is_fresh(root, prod_inputs(root, inputs))


def project_is_current(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the Project was last written by the Toolbox copied in."""
    from . import TOOLBOX_VERSION  # the package imports this file

    return project_version(root) == TOOLBOX_VERSION


def no_upgrade_mark_left(root: Path, inputs: dict[str, object]) -> bool:
    """Whether no # UPGRADE mark is left in the Project's own files."""
    return not marks_in(root, MARK_LINE)


def change_written(root: Path, inputs: dict[str, object]) -> bool:
    """Whether the change_a_saved_table notebook's code, as it was last saved, sets change to
    an Admin statement, an Unchecked statement or a list of them, each with its arguments, on
    one line or several, and no ... left in any of them, as the (...) it starts with."""
    path = root / WORKFLOWS_FOLDER / "change_a_saved_table" / "change_a_saved_table.ipynb"
    try:
        tree = ast.parse(notebook_code(path))
    except SyntaxError:
        return False
    # The last `change = ...` of the cells' top level, as the notebook runs them in order.
    assigned = [node.value for node in tree.body
                if isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "change"]
    return (bool(names_in(inputs, "TABLE")) and bool(assigned)
            and _is_a_change_written(assigned[-1]))


def _is_a_change_written(value: ast.expr) -> bool:
    """Whether `value` is a call of an admin function or unchecked_hive with arguments, or a
    list of such calls, with no ... anywhere inside it."""
    if any(isinstance(node, ast.Constant) and node.value is Ellipsis
           for node in ast.walk(value)):
        return False
    if isinstance(value, ast.List):
        return bool(value.elts) and all(_is_a_change_written(each) for each in value.elts)
    if not isinstance(value, ast.Call) or not (value.args or value.keywords):
        return False
    called = value.func
    if isinstance(called, ast.Name):
        return called.id == "unchecked_hive"
    return (isinstance(called, ast.Attribute) and isinstance(called.value, ast.Name)
            and called.value.id == "admin")


def notebook_code(path: Path) -> str:
    """A notebook's code cells, each as its lines, joined; nothing when there is none."""
    text = file_text(path)
    if not text:
        return ""
    cells = json.loads(text).get("cells", [])
    return "\n".join("".join(cell.get("source", [])) for cell in cells
                     if cell.get("cell_type") == "code")


def every_change_sent(root: Path, inputs: dict[str, object]) -> bool:
    """Whether admin/sent.csv records an Admin statement or an Unchecked statement on the
    Saved table TABLE names."""
    tables = names_in(inputs, "TABLE")
    return bool(tables) and all(was_sent(root, "admin", table)
                                or was_sent(root, "unchecked", table) for table in tables)


# --- What project.run_workflow sends --------------------------------------------------------

@dataclass(frozen=True)
class Calls:
    """What project.run_workflow gives a step that calls the warehouse: your query and
    execute, whether it is a dry run, which sends nothing through your execute and says the
    Hive each call would send, and, for change_a_saved_table, the change: a Statement, an
    Unchecked statement, or a list of them, such as admin.move_to_own_folder's."""

    query: Callable[[str], pd.DataFrame] | None
    execute: Callable[[str], None] | None
    dry_run: bool = False
    # change_a_saved_table's change, which its notebook's first step writes.
    change: Statement | UncheckedStatement | list[Statement | UncheckedStatement] | None = None
    # In a dry run, each line of Hive it said it would send, so far.
    hive_lines_said: list[str] = field(default_factory=list)

    def send(self, statement: Statement | SessionSettings) -> list[str]:
        """Send a Statement through your execute, as run_execute does; in a dry run, the Hive
        it would send, a line each."""
        from .running import run_execute  # running imports what imports this

        if self.dry_run:
            return self.say_would_send(hive_lines(statement, "would send"))
        run_execute(statement, self.execute)
        return []

    def say_would_send(self, lines: list[str]) -> list[str]:
        """Keep a dry run's lines of Hive it would send, and give them back to report."""
        self.hive_lines_said.extend(lines)
        return lines

    @property
    def would_have_sent(self) -> bool:
        """Whether a dry run has said it would send something."""
        return bool(self.hive_lines_said)


def hive_lines(statement: Statement | SessionSettings, said: str) -> list[str]:
    """A Statement's Hive, a line each, each after `said`, such as "would send: ..."."""
    from .running import to_hive  # running imports what imports this

    return [f"{said}: {line}" for line in to_hive(statement).split("\n")]


def batch_tables_of(inputs: dict[str, object], seeded: bool = False) -> list[str]:
    """The dev tables of the batch NAME names, or those that read themselves."""
    from . import project  # project.py imports this file

    return project.batch_tables(str(inputs.get("NAME")), seeded=seeded)


def prod_tables_of(inputs: dict[str, object], seeded: bool = False) -> list[str]:
    """The prod copies of the dev tables TABLES names, or those that read themselves."""
    from . import project  # project.py imports this file

    return project.promoted_tables(names_in(inputs, "TABLES"), seeded=seeded)


def convert_the_batch(inputs: dict[str, object], calls: Calls) -> list[str]:
    """project.convert for the batch NAME names, from FILES or HIVE, each copy RENAME names
    named so, each file it would write over answered as OVERWRITE says: FILES left [] with HIVE
    None reads every .hql file beside the notebook. It reads only, DESCRIBE through your query,
    and writes files, so a dry run runs it too."""
    from . import project  # project.py imports this file

    files = inputs.get("FILES")
    hive = inputs.get("HIVE")
    if isinstance(hive, str) and not files:
        files = None
    # STAGING goes as given, so convert refuses one that isn't a dict, as its cell does.
    report = project.convert(str(inputs.get("NAME")), hive if isinstance(hive, str) else None,
                             files=files, query=calls.query,
                             database=str(inputs.get("DATABASE", "default")),
                             rename=inputs.get("RENAME") or None,
                             overwrite=inputs.get("OVERWRITE"),
                             staging=inputs.get("STAGING"))
    return report.lines


def add_the_references(inputs: dict[str, object], calls: Calls) -> list[str]:
    """project.add_references for the tables TABLES names: it reads DESCRIBE through your
    query and writes files, so a dry run runs it too."""
    from . import project  # project.py imports this file

    return project.add_references(names_in(inputs, "TABLES"), query=calls.query).lines


def _send_creates(tables: list[str], calls: Calls) -> list[str]:
    """Send each table's create()."""
    from . import project  # project.py imports this file

    lines = []
    for table in tables:
        lines += calls.send(project.load(table).create())
    return lines


def _send_seeds(tables: list[str], calls: Calls) -> list[str]:
    """Load each History table's Seed with project.seed_tables, through your query and
    execute, before its first write (Toolbox 8.10); in a dry run, the Hive it would send."""
    from . import project  # project.py imports this file

    execute = calls.execute
    if calls.dry_run:
        execute = None
    lines = project.seed_tables(tables, query=calls.query, execute=execute).lines
    if calls.dry_run and any(line.startswith("would send: ") for line in lines):
        return calls.say_would_send(lines)
    return lines


def _send_writes(tables: list[str], calls: Calls) -> list[str]:
    """Write each table with project.run_tables; in a dry run, the Hive run_tables' own dry run
    prints, in its order, its SET lines with it, each line it would send marked so."""
    from . import project  # project.py imports this file

    if not calls.dry_run:
        return project.run_tables(tables=tables, execute=calls.execute).lines
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        project.run_tables(tables=tables)
    # Its heading lines start "--", as "-- 1 of 2: mart.daily_job_runs": the rest is Hive.
    return calls.say_would_send([line if line.startswith("--") else f"would send: {line}"
                             for line in printed.getvalue().rstrip("\n").split("\n")])


def create_the_batch(inputs: dict[str, object], calls: Calls) -> list[str]:
    """convert's create step: each table of the batch created in dev."""
    return _send_creates(batch_tables_of(inputs), calls)


def write_the_batch(inputs: dict[str, object], calls: Calls) -> list[str]:
    """convert's write step: each History table of the batch seeded, then each table written
    in dev."""
    tables = batch_tables_of(inputs)
    return _send_seeds(tables, calls) + _send_writes(tables, calls)


def create_the_prod_copies(inputs: dict[str, object], calls: Calls) -> list[str]:
    """promote's create step: each prod copy created."""
    return _send_creates(prod_tables_of(inputs), calls)


def write_the_prod_copies(inputs: dict[str, object], calls: Calls) -> list[str]:
    """promote's write step: each History prod copy seeded, then each prod copy written."""
    tables = prod_tables_of(inputs)
    return _send_seeds(tables, calls) + _send_writes(tables, calls)


def create_and_write_the_tables(inputs: dict[str, object], calls: Calls) -> list[str]:
    """new_table's last step: each table TABLES names created, each History one seeded, then
    each written."""
    tables = names_in(inputs, "TABLES")
    return _send_creates(tables, calls) + _send_seeds(tables, calls) + _send_writes(tables,
                                                                                     calls)


def compare_the_batch(inputs: dict[str, object], calls: Calls) -> list[str]:
    """project.compare_batch for the batch NAME names, on the latest Partition and each
    PARTITIONS lists; a dry run names what it would read, and each query alone as it would
    send it, filled in."""
    from . import project  # project.py imports this file

    if calls.dry_run:
        return ["would compare each with its original, through your query: "
                f"{in_words(batch_tables_of(inputs))}",
                *project.queries_alone_as_sent(str(inputs.get("NAME")))]
    # As given, so compare_batch refuses a PARTITIONS it can't use, as the cell's call does.
    return project.compare_batch(str(inputs.get("NAME")), query=calls.query,
                                 partitions=inputs.get("PARTITIONS")).lines


def preview_each(inputs: dict[str, object], calls: Calls) -> list[str]:
    """Each table's preview(), its rows read through your query; a dry run says its Hive."""
    from . import project  # project.py imports this file
    from .running import run_query  # running imports what imports this

    lines = []
    for table in names_in(inputs, "TABLES"):
        preview = project.load(table).preview()
        if calls.dry_run:
            lines += hive_lines(preview, "would read")
        else:
            lines += [f"{table}:", *str(run_query(preview, calls.query)).split("\n")]
    return lines


def the_changes(calls: Calls) -> list[Statement | UncheckedStatement]:
    """The steps change_a_saved_table sends, as project.run_workflow was given them: the one
    Statement or Unchecked statement as a list of one, or the list as it was given."""
    from .core.refusals import refuse  # it imports what imports this

    steps = [] if calls.change is None else items_of(calls.change)
    if not steps:
        refuse(what='project.run_workflow("change_a_saved_table", ...) was given no '
               "change=, or a list of no steps.",
               why="The change is the Admin statement, Unchecked statement or list of them "
               "your notebook's step 1 writes, which only your notebook holds.",
               fix="Run step 1's cell, then the last cell, which passes it: change=change.",
               error=ValueError)
    return steps


def show_the_change(inputs: dict[str, object], calls: Calls) -> list[str]:
    """change_a_saved_table's second step: the change's Hive as show_hive prints it, each
    step's Check first line with it, then what each check those lines name reads through your
    query, as the step's cell reads it, to read before you send it; a dry run says each
    check's Hive. A change that is an Unchecked statement has no Check first line, so this
    prints its Hive alone."""
    from .running import show_hive  # running imports what imports this

    # The list is named change, as the notebook's cell names it: show_hive heads each of its
    # Statements by that name, as change[0].
    change = the_changes(calls)
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        if len(change) == 1:
            show_hive(change[0])
        else:
            show_hive(change)
    lines = printed.getvalue().rstrip("\n").split("\n")
    for check in dict.fromkeys(first_check_hive(each) for each in change):
        if check is None:
            continue
        if calls.dry_run:
            lines.append(f"would read: {check}")
        else:
            lines += [f"{check}:", *str(calls.query(check)).split("\n")]
    return lines


# The check an Admin statement's Check first line names, such as
# "Check first: SHOW PARTITIONS mart.daily_runs lists its Partitions: ...".
CHECK_FIRST = re.compile(
    r"^Check first: (?P<check>(SHOW PARTITIONS|DESCRIBE FORMATTED|DESCRIBE) \S+) ")


def first_check_hive(change: Statement | UncheckedStatement) -> str | None:
    """The Hive of the check an Admin statement's Check first line names, such as
    SHOW PARTITIONS mart.daily_runs; None for one with no such line, as an Unchecked
    statement has none."""
    if kinds.kind(change) != kinds.ADMIN:
        return None
    for said in change._admin_about:
        found = CHECK_FIRST.match(said)
        if found:
            return found["check"]
    return None


# --- What a file step runs --------------------------------------------------------------------


def make_table_folders(inputs: dict[str, object]) -> ProjectReport:
    """project.new_table for each table TABLES names, from its query where QUERIES gives one,
    as project.do_next runs it, with no query of yours."""
    from . import project  # project.py imports this file

    return project.new_table(names_in(inputs, "TABLES"), queries=queries_given(inputs))


def make_table_folders_reading(inputs: dict[str, object], calls: Calls) -> list[str]:
    """project.new_table, as make_table_folders runs it, given your query, which writes the
    Table reference of a table a query of QUERIES reads that has none (Toolbox 8.10). It
    writes files only, so a dry run runs it too, but where it would add a Table reference:
    then a dry run says the DESCRIBE it would send, and writes nothing."""
    from . import project  # project.py imports this file

    if calls.dry_run:
        missing = project.references_new_table_adds(names_in(inputs, "TABLES"),
                                                     queries_given(inputs))
        if missing:
            return say_references_would_be_added(missing, calls)
    return project.new_table(names_in(inputs, "TABLES"), queries=queries_given(inputs),
                             query=calls.query).lines


def queries_given(inputs: dict[str, object]) -> dict[str, str]:
    """The queries QUERIES gives, by each table's name without its database; none when it
    holds no dict."""
    queries = inputs.get("QUERIES")
    if not isinstance(queries, dict):
        return {}
    return {str(name): str(query) for name, query in queries.items()}


def queries_of(inputs: dict[str, object]) -> list[str]:
    """The names QUERIES gives a query for that TABLES names too, each a batch of one
    new_table made: a name TABLES no longer holds is passed over."""
    named = {split_table_name(table)[1] for table in names_in(inputs, "TABLES")}
    return [name for name in queries_given(inputs) if name in named]


def every_query_table_compared(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each table is written, and each made from a query has a compare result
    since, passed or not, or is finished."""
    dev = database_name(root, "DEV")
    return every_table_written(root, inputs) and all(
        (root / BATCHES / FINISHED / name).is_dir()
        or compare_result(root, f"{dev}.{name}") is not None
        for name in queries_of(inputs))


def compare_the_queries(inputs: dict[str, object], calls: Calls) -> list[str]:
    """project.compare_batch for each table made from a query; a dry run names them."""
    from . import project  # project.py imports this file

    names = queries_of(inputs)
    if calls.dry_run:
        return [f"would compare each with its query, through your query: {in_words(names)}"]
    lines = []
    for name in names:
        lines += project.compare_batch(name, query=calls.query).lines
    return lines


def write_references_from_logic(inputs: dict[str, object]) -> ProjectReport:
    """project.reference_from_logic for each table TABLES names, as project.do_next runs it,
    with no query of yours."""
    from . import project  # project.py imports this file

    return project.reference_from_logic(names_in(inputs, "TABLES"))


def write_references_from_logic_reading(inputs: dict[str, object], calls: Calls) -> list[str]:
    """project.reference_from_logic, as write_references_from_logic runs it, given your
    query, which reads the Partitions of what each table reads to propose its seed limits
    (Toolbox 8.10). It reads SHOW PARTITIONS only, and writes files, so a dry run runs it
    too."""
    from . import project  # project.py imports this file

    return project.reference_from_logic(names_in(inputs, "TABLES"), query=calls.query).lines


def refresh_the_sheet(inputs: dict[str, object]) -> ProjectReport:
    """project.refresh_reference_sheet for each table TABLES names."""
    from . import project  # project.py imports this file

    return project.refresh_reference_sheet(names_in(inputs, "TABLES"))


def refresh_the_prod_sheet(inputs: dict[str, object]) -> ProjectReport:
    """project.refresh_reference_sheet for the prod copy of each table TABLES names."""
    from . import project  # project.py imports this file

    return project.refresh_reference_sheet(project.promoted_tables(names_in(inputs, "TABLES")))


def upgrade_the_project(inputs: dict[str, object]) -> ProjectReport:
    """project.upgrade()."""
    from . import project  # project.py imports this file

    return project.upgrade()


def every_run_made(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each Scheduled run NAME names has its notebook,
    scheduled_runs/<name>/<name>.ipynb, as project.new_scheduled_run makes it."""
    names = names_in(inputs, "NAME")
    return bool(names) and all(
        (SCHEDULED_RUN.path(root, name) / f"{name}.ipynb").is_file() for name in names)


def make_the_runs(inputs: dict[str, object]) -> ProjectReport:
    """project.new_scheduled_run for the Scheduled run NAME names, or each of a list of them."""
    from . import project  # project.py imports this file

    name = inputs.get("NAME")
    # One name is given as it is, so the Admin log records the call as the cell would make it.
    if isinstance(name, str):
        return project.new_scheduled_run(name)
    return project.new_scheduled_run(names_in(inputs, "NAME"))


# --- The Workflows ---------------------------------------------------------------------------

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
             every_batch_converted, send=convert_the_batch,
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
             ("each answer in the decisions cell",),
             done=every_dev_decision_answered, decides=DEV_DECISIONS,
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
             "                        query=query)",
             every_dev_decision_made, write_the_decisions, send=write_the_batch_decisions,
             goal="each answer written into its table's Table reference",
             action="run the cell below. A table a `\"sources\"` answer gives that has no "
             "Table reference gets one, from its DESCRIBE through your query, its Key "
             "proposed: it names each file it added.",
             done_when="each table's `conversion/checklist.md` says None under Open Decisions"),
        Step("Create each table in dev", PERMISSION, ("each answer written in",),
             ("each made in dev",),
             "for table in project.batch_tables(NAME):\n"
             "    run_execute(project.load(table).create(), execute)", every_table_created,
             send=create_the_batch,
             goal="each table of the batch made in your Dev Database",
             action="run the cell below. It sends each table's `create()` through your "
             "execute.",
             done_when="admin/sent.csv records a create of each table"),
        Step("Write each table in dev", PERMISSION, ("each made in dev",),
             ("each written in dev",),
             "print(project.seed_tables(project.batch_tables(NAME), query=query,\n"
             "                          execute=execute))\n"
             "project.run_tables(tables=project.batch_tables(NAME), execute=execute)",
             every_table_written, send=write_the_batch,
             goal="each table's rows written in your Dev Database, each History table's past "
             "rows loaded first, its Seed",
             action=SEED_ACTION + " Then `project.run_tables` sends each table's `write()` "
             "through your execute.",
             done_when="admin/sent.csv records each table written"),
        Step("Compare each table with its original",
             PERMISSION, ("each written in dev",), ("each compared with its original",),
             "project.compare_batch(NAME, query=query, partitions=PARTITIONS)",
             every_table_compared,
             send=compare_the_batch,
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
    instances=batch_instances,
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
             every_table_promoted,
             promote_tables,
             goal="a prod copy of each dev table in `TABLES`, its own Table folder and Table "
             "reference, each reading the prod copies of the others promoted with it",
             action="run the cell below.",
             done_when="each dev table in `TABLES` has its prod copy's Table folder in "
             "tables/"),
        Step("Answer each prod table's open Decisions in the decisions cell", DECISION,
             ("prod Table references",), ("each answer in the decisions cell",),
             done=every_prod_decision_answered, decides=PROD_DECISIONS,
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
             every_prod_decision_made, write_the_prod_decisions,
             goal="each answer written into its prod copy's Table reference, which then has "
             "its `location=`",
             action="run the cell below.",
             done_when="each prod copy's Table reference leaves no Decision open"),
        Step("Create each table in prod", PERMISSION, ("each with its location=",),
             ("each made in prod",),
             "for table in project.promoted_tables(TABLES):\n"
             "    run_execute(project.load(table).create(), execute)",
             every_prod_table_created, send=create_the_prod_copies,
             goal="each prod copy made in your Prod Database",
             action="run the cell below. It sends each prod copy's `create()` through your "
             "execute.",
             done_when="admin/sent.csv records a create of each prod copy"),
        Step("Write each table in prod", PERMISSION, ("each made in prod",),
             ("each written in prod",),
             "print(project.seed_tables(project.promoted_tables(TABLES), query=query,\n"
             "                          execute=execute))\n"
             "project.run_tables(tables=project.promoted_tables(TABLES), execute=execute)",
             every_prod_table_written, send=write_the_prod_copies,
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
             prod_sheet_is_fresh, refresh_the_prod_sheet, why_due=prod_sheet_refresh_reason,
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
             "project.new_table(TABLES, queries=QUERIES, query=query)",
             every_table_folder_made, make_table_folders, send=make_table_folders_reading,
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
             every_preview_builds,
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
             every_reference_from_logic, write_references_from_logic,
             send=write_references_from_logic_reading,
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
             done=every_new_table_decision_answered, decides=DEV_DECISIONS,
             goal="an answer to each open Decision of the new tables",
             action=RUN_THE_CHECK_CELL + "; then write each answer in the decisions cell, "
             "`DECISIONS`, by the table's name as `project.check()` writes it, then save the "
             "notebook.",
             done_when="the decisions cell answers each Decision `project.check()` names for "
             "these tables"),
        Step("Write each answer into its table's Table reference", FILE_STEP,
             ("each answer in the decisions cell",), ("a dev Table folder whose logic loads",),
             "project.write_decisions(DECISIONS, tables=TABLES)", every_new_table_decision_made,
             write_the_decisions,
             goal="each answer written into its table's Table reference",
             action="run the cell below.",
             done_when="each table's Table reference leaves no Decision open"),
        Step("Check each table's rows with preview(), which writes nothing", PERMISSION,
             ("a dev Table folder whose logic loads",), ("its rows, checked",),
             "for table in TABLES:\n"
             "    print(run_query(project.load(table).preview(), query))", reads_only=True,
             send=preview_each,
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
             "project.run_tables(tables=TABLES, execute=execute)", every_table_written,
             send=create_and_write_the_tables,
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
             every_query_table_compared, send=compare_the_queries,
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
             "project.add_references(TABLES, query=query)", every_reference_written,
             send=add_the_references,
             goal="a Table reference for each table in `TABLES`, its columns and their types "
             "read from its DESCRIBE, and its Key proposed and checked",
             action="run the cell below. It reads each table's DESCRIBE, counts the distinct "
             "values of each id column on its latest Partition, and checks the Key it proposes "
             "with `check_key`, all through your query, and writes only files.",
             done_when="each table in `TABLES` has its Table reference in references/"),
        Step("Answer each table's open Decisions in the decisions cell", DECISION,
             ("Table references with TODO lines",), ("each answer in the decisions cell",),
             done=every_source_decision_answered, decides=SOURCE_DECISIONS,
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
             "project.write_decisions(DECISIONS, tables=TABLES)", every_source_decision_made,
             write_the_decisions,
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
             "project.refresh_reference_sheet(TABLES)", reference_sheet_is_fresh,
             refresh_the_sheet, why_due=sheet_refresh_reason,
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
             project_is_current, upgrade_the_project,
             goal="the Project's files carried to the Toolbox version you copied in, each file "
             "it changes archived first",
             action="restart the kernel, then run the cell below.",
             done_when="admin/project_version.txt names the Toolbox version you copied in"),
        Step("Make each change an UPGRADE mark asks for, and delete the mark", DECISION,
             ("UPGRADE marks",), ("every UPGRADE mark dealt with",),
             done=no_upgrade_mark_left,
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
             change_written,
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
             send=show_the_change,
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
             every_change_sent,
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
             "project.new_scheduled_run(NAME)", every_run_made, make_the_runs,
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


# --- Each Workflow's notebook -----------------------------------------------------------------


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
    if step.kind == FILE_STEP and step.run is not None and is_startable(workflow):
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
         f"decisions cell under it, fill in each {decisions.FILL_IN}, and save the notebook. "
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
            given.update(_plain_assignments(source, names))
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
    # project.py imports this file, so its runner is read here.
    from .project import run_logic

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


def _plain_assignments(source: str, names: set[str]) -> dict[str, object]:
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


def is_started(workflow: Workflow, inputs: dict[str, object]) -> bool:
    """Whether a Workflow is started: an input that starts it, such as TABLES, holds
    something other than its empty value. A Workflow with no such input, such as upgrade, is
    never started: check() and do_next() pass it over."""
    for each in workflow.inputs:
        if each.starts and inputs.get(each.name, each.empty) != each.empty:
            return True
    return False


def is_startable(workflow: Workflow) -> bool:
    """Whether a Workflow has an input that starts it, so check() and do_next() read it."""
    return any(each.starts for each in workflow.inputs)


def instances_of(root: Path, workflow: Workflow) -> list[dict[str, object]]:
    """Each instance of a Workflow in a Project, as its inputs: its notebook's names cell,
    once started, with what convert recorded of a batch it names, and, for one that keeps
    instances, each other it made."""
    found = []
    if workflow.instances is not None:
        found = workflow.instances(root)
    started = started_inputs(root, workflow)
    if started is not None:
        # Each the names cell names, with what convert recorded of it, then each other made.
        from_cell = [read_again(root, workflow, each) for each in one_per_name(root, started)]
        named = {each.get("NAME") for each in from_cell}
        found = [*from_cell, *[each for each in found if each.get("NAME") not in named]]
    # Each instance reads the one decisions cell, which answers by table.
    answers = given_inputs(root, workflow).get(DECISIONS, {})
    return [{**each, DECISIONS: answers} for each in found
            if not is_finished(root, workflow, each)]


def is_finished(root: Path, workflow: Workflow, inputs: dict[str, object]) -> bool:
    """Whether the batch NAME names is finished: each table compared, passed or not, its
    folder moved to finished/, so no step of it is left. Only convert's batches finish: the
    schedule Workflow's NAME, a Scheduled run's, is never one, whatever batch shares its
    name."""
    name = inputs.get("NAME")
    return (workflow is CONVERT and isinstance(name, str) and bool(name)
            and (root / BATCHES / FINISHED / name).is_dir())


def is_compared_again(root: Path, workflow: Workflow, inputs: dict[str, object]) -> bool:
    """Whether project.run_workflow runs the compare step of the batch NAME names once more:
    it is finished, and PARTITIONS lists a Partition to compare."""
    return is_finished(root, workflow, inputs) and bool(inputs.get("PARTITIONS"))


def one_per_name(root: Path, inputs: dict[str, object]) -> list[dict[str, object]]:
    """A names cell's inputs, one instance per batch when NAME is a list of them. Each is one
    convert made already: FILES and HIVE convert the batch NAME names alone. With
    EACH_SCRIPT_ITS_OWN_BATCH True, one instance per file of FILES, every .hql file beside the
    convert notebook when it is left [], each a batch named for its file without .hql, NAME
    unused; BATCHES names them all, as one decisions cell answers every batch's tables."""
    if inputs.get(EACH_SCRIPT_ITS_OWN_BATCH) is True:
        files = names_in(inputs, "FILES")
        if not files:
            files = [path.name for path in scripts_in(notebook_path(root, CONVERT).parent)]
        names = [Path(file).stem for file in files]
        return [{**inputs, "NAME": Path(file).stem, "FILES": [file], "HIVE": None,
                 "BATCHES": names} for file in files]
    names = inputs.get("NAME")
    if not isinstance(names, list):
        return [inputs]
    return [{**inputs, "NAME": name, "FILES": [], "HIVE": None} for name in names]


def read_again(root: Path, workflow: Workflow, inputs: dict[str, object]) -> dict[str, object]:
    """An instance's inputs read again once a step has run, which may have made more of them:
    the tables of the batch convert has just recorded, beside the names cell's inputs."""
    if workflow.instances is None:
        return inputs
    found = workflow.instances(root)
    if "BATCHES" in inputs:
        inputs = {**inputs, "TABLES_OF_EVERY_BATCH": every_batch_table(found, inputs)}
    for each in found:
        if each.get("NAME") == inputs.get("NAME"):
            return {**inputs, **each}
    return inputs


def every_batch_table(found: list[dict[str, object]], inputs: dict[str, object]) -> list[str]:
    """The tables of each batch BATCHES names that convert has made, of the instances
    `found`, in BATCHES' order: what all_tables answers for when each script is its own
    batch."""
    tables: list[str] = []
    for name in names_in(inputs, "BATCHES"):
        for each in found:
            if each.get("NAME") == name:
                tables += names_in(each, "TABLES")
    return tables


def started_inputs(root: Path, workflow: Workflow) -> dict[str, object] | None:
    """A Workflow's inputs, once it is started; None until then. promote's TABLES, left [],
    is each table whose promotion is begun and not finished, which starts it (Toolbox 8.5):
    every finished table, which its run cells promote, it starts only once they run."""
    inputs = given_inputs(root, workflow)
    if workflow.name == "promote" and not names_in(inputs, "TABLES"):
        from . import project  # project.py imports this file

        inputs = {**inputs, "TABLES": list(project.unfinished_promotions(root))}
    if not is_started(workflow, inputs):
        return None
    return inputs


def next_step(root: Path, workflow: Workflow, inputs: dict[str, object]) -> Step | None:
    """The first step not done after the last one the Project's files say is done: a step
    whose done function says no, or that has none, but one that only reads, which waits on
    nothing. A step whose done function says yes means each one before it is done too,
    though the files can't tell of some, but for a step of Decisions still open, which the
    Table references tell exactly: it is named whatever ran after it."""
    for step in steps_left(root, workflow, inputs):
        if step.reads_only:
            continue
        if step.done is None or not step.done(root, inputs):
            return step
    return None


def steps_left(root: Path, workflow: Workflow, inputs: dict[str, object]) -> tuple[Step, ...]:
    """The steps after the last one the Project's files say is done, or from the first step
    of Decisions still open before it: its Table references say so exactly, whatever ran
    after it."""
    after = 0
    for number, step in enumerate(workflow.steps, 1):
        if step.done is not None and step.done(root, inputs):
            after = number
    for index, step in enumerate(workflow.steps[:after]):
        if step.decides and step.done is not None and not step.done(root, inputs):
            return workflow.steps[index:]
    return workflow.steps[after:]


def read_before(workflow: Workflow, step: Step) -> Step | None:
    """The step just before `step` when it only reads, which check() names beside it."""
    number = workflow.steps.index(step)
    if number and workflow.steps[number - 1].reads_only:
        return workflow.steps[number - 1]
    return None


def ready_call(call: str, inputs: dict[str, object]) -> str:
    """A step's call with each input it reads written out as its value, such as
    project.new_table(["mart.daily_job_runs"]), ready to run from any notebook."""
    if not inputs:
        return call
    # Split on every name at once, each kept, so a value's text is never read as a pattern,
    # nor a name inside one value, such as TABLE in Hive, taken for another input.
    names = "|".join(re.escape(name) for name in inputs)
    pieces = re.split(rf"\b({names})\b", call)
    return "".join(escaped_literal(inputs[piece]) if piece in inputs else piece
                   for piece in pieces)


# --- A removed name, taken out of the Workflow notebooks (Toolbox 8.11, ticket 06) -----------


def take_names_out(root: Path, tables: list[str], *, batches: list[str] | None = None,
                   runs: list[str] | None = None) -> dict[str, list[str]]:
    """Take each of `tables` out of every Workflow notebook's names cell and decisions cell,
    each of `batches` out of convert's NAME and each of `runs`, Scheduled runs, out of
    schedule's, as a Project action removes them, so check() names nothing removed. Each other
    line and character of each cell is kept as it was. Gives each notebook written, as
    messages show it, in path order, with the names taken out of it, in the order given."""
    named = [*(batches or []), *tables, *(runs or [])]
    taken: dict[str, list[str]] = {}
    for workflow in WORKFLOWS:
        path = notebook_path(root, workflow)
        cells = read_cells_if_readable(path) if path.is_file() else None
        if not cells or not workflow.inputs:
            continue
        first = f"{workflow.inputs[0].name} ="
        found: set[str] = set()
        for number, (kind, text) in enumerate(cells, 1):
            if kind != "code":
                continue
            lines = text.split("\n")
            edited = text
            if any(line.startswith(first) for line in lines):
                edited = _names_cell_without(edited, workflow, set(tables), set(batches or []),
                                             set(runs or []), found)
            elif any(line.startswith(f"{DECISIONS} =") for line in lines):
                edited = _cut_names(edited, DECISIONS, set(tables), found)
            if edited != text:
                write_cell_text(path, number, edited)
        if found:
            taken[path.relative_to(root).as_posix()] = [name for name in named
                                                        if name in found]
    return dict(sorted(taken.items()))


def _names_cell_without(text: str, workflow: Workflow, tables: set[str], batches: set[str],
                        runs: set[str], found: set[str]) -> str:
    """A Workflow notebook's names cell with each of `tables` out of TABLES, TABLE and, by its
    name without its database, out of QUERIES where TABLES named it; each of `batches` out of
    convert's NAME, and, for a batch named for its file, that file out of FILES; and each of
    `runs` out of schedule's NAME. Each name taken out is added to `found`."""
    given = _plain_assignments(text, {each.name for each in workflow.inputs})
    shorts = {split_table_name(table)[1]: table for table in tables
              if table in names_in(given, "TABLES")}
    text = _cut_names(text, "TABLES", tables, found)
    text = _cut_names(text, "TABLE", tables, found)
    text = _cut_names(text, "QUERIES", set(shorts), set())
    names = {CONVERT.name: batches, SCHEDULE.name: runs}.get(workflow.name, set())
    text = _cut_names(text, "NAME", names, found)
    if workflow is CONVERT and given.get(EACH_SCRIPT_ITS_OWN_BATCH) is True:
        files = {file for file in names_in(given, "FILES") if Path(file).stem in batches}
        text = _cut_names(text, "FILES", files, set())
        found.update(Path(file).stem for file in files)
    return text


def without_names(source: str, variable: str, names: set[str]) -> str:
    """`source`, a cell's code, with each of `names` taken out of what its line
    `variable = ...` assigns: text that is one of them becomes '', and an item of a list, or
    a key of a dict and its value, that is one of them goes, with its comma; a line left
    holding nothing but a comment goes too. Every other character is kept. A source that
    isn't Python, or assigns `variable` nothing, comes back as it is."""
    return _cut_names(source, variable, names, set())


def _cut_names(source: str, variable: str, names: set[str], found: set[str]) -> str:
    """without_names(source, variable, names), adding each name it took out to `found`."""
    if not names:
        return source
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return source
    data = source.encode("utf-8")
    starts = [0]
    for line in data.split(b"\n"):
        starts.append(starts[-1] + len(line) + 1)
    for node in reversed(tree.body):
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id == variable):
            data = _value_without(data, starts, node.value, names, found)
    return data.decode("utf-8")


def _value_without(data: bytes, starts: list[int], value: ast.expr, names: set[str],
                   found: set[str]) -> bytes:
    """`data`, a cell's code as bytes, each line starting at `starts`, with each of `names`
    taken out of `value`, as without_names says, each added to `found`."""

    def at(line: int | None, column: int | None) -> int:
        """A place in `data`, from ast's line, counted from 1, and its column, in bytes."""
        return starts[(line or 1) - 1] + (column or 0)

    if _is_one_of(value, names):
        found.add(value.value)
        return (data[:at(value.lineno, value.col_offset)] + b"''"
                + data[at(value.end_lineno, value.end_col_offset):])
    pairs: list[tuple[ast.expr, ast.expr]] = []
    if isinstance(value, (ast.List, ast.Tuple)):
        pairs = [(each, each) for each in value.elts]
    elif isinstance(value, ast.Dict):
        pairs = [(key, each) for key, each in zip(value.keys, value.values, strict=True)
                 if key is not None]
    for first, last in reversed(pairs):
        if _is_one_of(first, names):
            found.add(first.value)
            data = _cut(data, at(first.lineno, first.col_offset),
                        at(last.end_lineno, last.end_col_offset))
    return data


def _is_one_of(node: ast.expr, names: set[str]) -> bool:
    """Whether `node` is text that is one of `names`."""
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and (
        node.value in names)


def _cut(data: bytes, start: int, end: int) -> bytes:
    """`data` with an item of a list or dict, from `start` to `end`, cut out with its comma:
    the one after it, else the one before it on its line. A line left holding nothing but
    spaces and a comment goes, with its line break."""
    after = _past_spaces(data, end)
    if data[after:after + 1] == b",":
        end = after + 1
        past = _past_spaces(data, end)
        if data[past:past + 1] not in (b"#", b"\n", b"\r", b""):
            end = past
    else:
        before = start
        while before and data[before - 1:before] in (b" ", b"\t"):
            before -= 1
        if data[before - 1:before] == b",":
            start = before - 1
    line_start = data.rfind(b"\n", 0, start) + 1
    line_end = data.find(b"\n", end)
    if line_end == -1:
        line_end = len(data)
    rest = data[end:line_end].strip()
    if not data[line_start:start].strip() and (not rest or rest.startswith(b"#")):
        return data[:line_start] + data[line_end + 1:]
    return data[:start] + data[end:]


def _past_spaces(data: bytes, at: int) -> int:
    """The first place at or after `at` in `data` that isn't a space or a tab."""
    while data[at:at + 1] in (b" ", b"\t"):
        at += 1
    return at
