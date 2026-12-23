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
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING

from . import decisions, upgrade_workflows
from .core import kinds
from .notebooks import read_cells_if_readable, write_cell_text
from .project_files import REFERENCE, SCHEDULED_RUN, file_text, table_stem
from .core.shared import escaped_literal, in_words, items_of, split_table_name
from .unchecked import SENT
from .upgrades import MARK_LINE, marks_in, project_version
from .conversion_batches import (
    BATCHES, BATCH_RECORD, FINISHED, WORKFLOWS_FOLDER, batch_record, batch_record_path,
)
from .decision_types import KEY, PLACEHOLDER_WORD, has_columns_written
from .onboarding_comparison import FAILED, NOT_COMPARED, PASSED, compared_times
from .onboarding_conversion import scripts_in
from .project_databases import DATABASE_NAME, database_name, read_database_settings
from .table_files import REFERENCE_SHEET
from .table_logic import load
from .upgrade_files import BATCH_LIST, COMPARED, CONVERSION, PROMOTED, promoted_record
from .upgrade_notebooks import (
    DECISION, DECISIONS, FIDDLING, FILE_STEP, PERMISSION, Step, Workflow, given_inputs,
    notebook_path, plain_assignments,
)
from .upgrade_workflows import (
    DEV_DECISIONS, EACH_SCRIPT_ITS_OWN_BATCH, PROD_DECISIONS, SOURCE_DECISIONS,
)
from .project_shared import ProjectReport
# Tests and tools still read these from here, until ticket 28 of
# .scratch/toolbox-9-build/ deletes this file.
from .upgrade_notebooks import (  # noqa: F401
    DECISIONS_CELL, DECISIONS_TO_ANSWER_CELL, RUN_THE_REST, RUN_UP_TO_DECISIONS, STEP_BY_STEP,
    notebook_cells, reads_straight_down, run_cell_text, step_said,
)

if TYPE_CHECKING:  # project.py imports this file, so its name is for the hints alone
    import pandas as pd

    from .core.clauses import Statement
    from .unchecked import SessionSettings, UncheckedStatement

KINDS = (FILE_STEP, PERMISSION, DECISION, FIDDLING)

# What compare_result says of a table, by its results.
RESULT_PASSED = "passed"
RESULT_FAILED = "failed"
RESULT_NOT_COMPARED = "not compared"
# What admin/sent.csv calls each send of a Seed (Toolbox 8.10), so a write step tells it from
# a write.
SEED_SENT = "seed"
# A placeholder a Template leaves to fill in, such as <PARTITION_COLUMN>.
PLACEHOLDER = PLACEHOLDER_WORD


# --- What the Project's files say -------------------------------------------------------------


def names_in(inputs: dict[str, object], name: str) -> list[str]:
    """An input that names tables, as a list: one name as a list of it."""
    given = inputs.get(name)
    if isinstance(given, str):
        return [given]
    if isinstance(given, (list, tuple)):
        return [str(each) for each in given]
    return []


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
    if KEY not in step.decides:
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
    return ProjectReport([*written.lines, *project.prod_run_values_pointed(tables)])


def every_preview_builds(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each table's notebook's logic runs and its preview() builds its Statement."""
    from . import project  # project.py imports this file

    tables = names_in(inputs, "TABLES")
    return bool(tables) and all(project.preview_builds(root, table) for table in tables)


def every_reference_from_logic(root: Path, inputs: dict[str, object]) -> bool:
    """Whether each table's Table reference is written, its columns no longer new_table's
    <COLUMNS>."""
    paths = [reference_path(root, table) for table in names_in(inputs, "TABLES")]
    return bool(paths) and all(path.is_file() and has_columns_written(file_text(path))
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


def write_times(root: Path, table: str) -> list[str]:
    """When admin/sent.csv records each write of `table`, as its time column holds it."""
    return [row["time"] for row in sent_rows(root)
            if row["kind"] in ("write", "unchecked") and table in row["tables"].split(";")]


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

    lines = []
    for table in tables:
        lines += calls.send(load(table).create())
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
    from .running import run_query  # running imports what imports this

    lines = []
    for table in names_in(inputs, "TABLES"):
        preview = load(table).preview()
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


def _with_functions(workflow: Workflow,
                    functions: dict[str, dict[str, Callable[..., object]]],
                    instances: Callable[[Path], list[dict[str, object]]] | None = None
                    ) -> Workflow:
    """A Workflow as upgrade_workflows.py says it, each of its steps given its functions.
    `functions` gives them by the step's name, then by their field's name, such as done or
    run. It names each step once: a KeyError here is a step it leaves out."""
    steps = tuple(replace(step, **functions[step.name]) for step in workflow.steps)
    return replace(workflow, steps=steps, instances=instances)


# Convert someone else's Hive: one query or a batch of scripts, each table they write a
# Saved table in dev.
CONVERT = _with_functions(upgrade_workflows.CONVERT, {
    "Convert the scripts into a Table folder per table they write": {
        "done": every_batch_converted,
        "send": convert_the_batch,
    },
    "Answer each table's open Decisions in the decisions cell": {
        "done": every_dev_decision_answered,
    },
    "Write each answer into its table's Table reference": {
        "done": every_dev_decision_made,
        "run": write_the_decisions,
        "send": write_the_batch_decisions,
    },
    "Create each table in dev": {
        "done": every_table_created,
        "send": create_the_batch,
    },
    "Write each table in dev": {
        "done": every_table_written,
        "send": write_the_batch,
    },
    "Compare each table with its original": {
        "done": every_table_compared,
        "send": compare_the_batch,
    },
}, instances=batch_instances)

# Promote dev tables to prod, project.promote's copies reading each other's.
PROMOTE = _with_functions(upgrade_workflows.PROMOTE, {
    "Promote each table: a prod copy of its folder and Table reference": {
        "done": every_table_promoted,
        "run": promote_tables,
    },
    "Answer each prod table's open Decisions in the decisions cell": {
        "done": every_prod_decision_answered,
    },
    "Write each answer into its prod table's Table reference": {
        "done": every_prod_decision_made,
        "run": write_the_prod_decisions,
    },
    "Create each table in prod": {
        "done": every_prod_table_created,
        "send": create_the_prod_copies,
    },
    "Write each table in prod": {
        "done": every_prod_table_written,
        "send": write_the_prod_copies,
    },
    "Refresh the Reference sheet and the Database modules": {
        "done": prod_sheet_is_fresh,
        "run": refresh_the_prod_sheet,
        "why_due": prod_sheet_refresh_reason,
    },
})

# Build new Saved tables from scratch.
NEW_TABLE = _with_functions(upgrade_workflows.NEW_TABLE, {
    "Make each Table folder, converting each table's query QUERIES gives": {
        "done": every_table_folder_made,
        "run": make_table_folders,
        "send": make_table_folders_reading,
    },
    "Write each table's logic in its Table notebook, and save it": {
        "done": every_preview_builds,
    },
    "Write each Table reference from its logic": {
        "done": every_reference_from_logic,
        "run": write_references_from_logic,
        "send": write_references_from_logic_reading,
    },
    "Answer each table's open Decisions in the decisions cell": {
        "done": every_new_table_decision_answered,
    },
    "Write each answer into its table's Table reference": {
        "done": every_new_table_decision_made,
        "run": write_the_decisions,
    },
    "Check each table's rows with preview(), which writes nothing": {
        "send": preview_each,
    },
    "Create and write each in dev": {
        "done": every_table_written,
        "send": create_and_write_the_tables,
    },
    "Compare each table made from a query with its query": {
        "done": every_query_table_compared,
        "send": compare_the_queries,
    },
})

# Add Table references for tables a Project reads.
REFERENCES = _with_functions(upgrade_workflows.REFERENCES, {
    "Write the Table references from DESCRIBE": {
        "done": every_reference_written,
        "send": add_the_references,
    },
    "Answer each table's open Decisions in the decisions cell": {
        "done": every_source_decision_answered,
    },
    "Write each answer into its table's Table reference": {
        "done": every_source_decision_made,
        "run": write_the_decisions,
    },
    "Refresh the Reference sheet and the Database modules": {
        "done": reference_sheet_is_fresh,
        "run": refresh_the_sheet,
        "why_due": sheet_refresh_reason,
    },
})

# Carry a Project to a new Toolbox version.
UPGRADE = _with_functions(upgrade_workflows.UPGRADE, {
    "Upgrade the Project's files": {
        "done": project_is_current,
        "run": upgrade_the_project,
    },
    "Make each change an UPGRADE mark asks for, and delete the mark": {
        "done": no_upgrade_mark_left,
    },
})

# Change a Saved table in the warehouse.
CHANGE_A_SAVED_TABLE = _with_functions(upgrade_workflows.CHANGE_A_SAVED_TABLE, {
    "Write the change": {
        "done": change_written,
    },
    "Print its Hive, and run the check its Check first line names": {
        "send": show_the_change,
    },
    "Send it, then any check after it, such as admin.check_the_copy": {
        "done": every_change_sent,
    },
})

# Make a Scheduled run's notebook: project.new_scheduled_run, moved here from
# admin/scheduled_runs.ipynb (Toolbox 8.7), adding nothing to it.
SCHEDULE = _with_functions(upgrade_workflows.SCHEDULE, {
    "Make the Scheduled run's notebook": {
        "done": every_run_made,
        "run": make_the_runs,
    },
})

WORKFLOWS = (CONVERT, PROMOTE, NEW_TABLE, REFERENCES, UPGRADE, CHANGE_A_SAVED_TABLE, SCHEDULE)


# --- Each Workflow's notebook -----------------------------------------------------------------


def is_started(workflow: Workflow, inputs: dict[str, object]) -> bool:
    """Whether a Workflow is started: an input that starts it, such as TABLES, holds
    something other than its empty value. A Workflow with no such input, such as upgrade, is
    never started: check() and do_next() pass it over."""
    for each in workflow.inputs:
        if each.starts and inputs.get(each.name, each.empty) != each.empty:
            return True
    return False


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
    given = plain_assignments(text, {each.name for each in workflow.inputs})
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
