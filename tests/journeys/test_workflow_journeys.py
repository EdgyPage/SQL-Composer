"""End-to-end tests of each Workflow: its notebook run as the user runs it, to its end goal.

Toolbox 8.1's ticket 01. 8.0's tests check one step at a time; these start a Project, type each
Workflow's names into its notebook's names cell, run that notebook's code cells top to bottom,
the notebook the Project ships, and read the end goal back from the warehouse and the files. The
warehouse is a stand-in that keeps what each write gives it (tools/workflow_warehouse.py), given
to each notebook's connect(...), as the user gives theirs; each original a Conversion copies is
first written by running its script there, as its own team's job would.

Each journey runs a second way too, as the notebook's last cell runs it: one
project.run_workflow(...) call, once with dry_run=True, which must send nothing, then to the end
goal.

Each edit a journey makes by hand, other than typing into the names cell, goes through
`Journey.make_by_hand`, which refuses one KNOWN_FIDDLING doesn't list; at its end, a journey
must have made every edit KNOWN_FIDDLING lists for each Workflow it ran: so the list only
shrinks, as each 8.1 ticket takes a hand edit away.

Each action a journey takes for the user is counted too (Toolbox 8.5, ticket 01): each name
typed into a names or decisions cell, each cell run, each file saved by hand and each hand edit.
KNOWN_ACTIONS holds the count of the journeys 8.5 is measured on, which only falls: a journey
taking more fails, naming what it took.

A Scheduled run has its journey here too (Toolbox 8.6, ticket 09), in a copy of the
intermediate Example project: the run made and its cells filled in as the user does, then run
top to bottom as a scheduler runs it, each parameter given as text in a cell after the
parameters cell, as papermill gives it; once more with a warehouse that fails a write, and again
for the day that failed, by the `days = [...]` line that run printed (Toolbox 8.13, ticket 02).
Its actions are counted in KNOWN_ACTIONS too.
"""

from __future__ import annotations

import ast
import contextlib
import csv
import datetime
import io
import re
import shutil
import sys
import types
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import example_project
import notebook_runner
import pandas as pd
import pytest
from conftest import forget_the_projects_modules, rewrite_what_awaits_its_step, toolbox_module
from workflow_warehouse import Warehouse

from sqlglot_composer import project, to_hive

FILL_IN = toolbox_module("decisions").FILL_IN
# Each notebook's line for the user's connection, and the stand-in's, filled in as the user
# fills in theirs, from a file outside the Project.
CONNECT_PLACEHOLDER = toolbox_module("project_templates").CONNECT_PLACEHOLDER
CONNECTED = "from journey_conn import conn\nconnect(conn)"

ROOT = Path(__file__).resolve().parents[2]
notebooks = toolbox_module("notebooks")
# Each edit made by hand that a Workflow's journey needs today, other than typing its names:
# what Toolbox 8.1 removes, one ticket at a time. A journey may make no other, and must make
# every one listed for each Workflow it runs.
KNOWN_FIDDLING = {
    # Its Decisions are answered in the decisions cell, which is typing, not a hand edit.
    "convert": (),
    # Its prod copies are placed under PROD's location_root, in admin/databases.py.
    "promote": (),
    # A hand-started table's logic is what the user writes: its Table reference is written
    # from it.
    "new_table": (
        "fill in the logic's <...>",
    ),
    "references": (),
    # The Admin statement is the change itself, a decision the user writes (8.1's Q15).
    "change_a_saved_table": (
        "write step 1's change",
    ),
    "upgrade": (
        "make each change an UPGRADE mark asks for",
    ),
    # Its journey is the Scheduled run's, below, which makes the run in its notebook.
    "schedule": (),
}
# How many actions each measured journey takes for the user, by the test's name: what 8.5
# lowers, one ticket at a time (its ticket 01). A journey taking more fails; one taking fewer
# asks for its number to be lowered here.
KNOWN_ACTIONS: dict[str, int] = {
    "test_promote_a_seeded_table_limiting_its_prod_seed": 17,
    "test_convert_the_users_batch_with_run_values_through_the_runner": 12,
    # Toolbox 8.6, ticket 09: a Scheduled run, made, filled in, read and scheduled. 8.7's
    # ticket 08 makes it in the schedule Workflow's notebook, three cells run (the Project's
    # path, the names cell and the run_workflow cell), where 8.6 counted one call in a cell of
    # the user's own, which no notebook asks for. 8.13's ticket 02 reruns a failed day by
    # the days = [...] line log.done() prints, pasted into the Days cell and put back after:
    # two typed actions where START_FROM was one parameter passed. 8.13's ticket 04 has the
    # Example project make daily_team too, so its schedule notebook names both runs and the
    # journey types NAME for weekly_team: one more.
    "test_a_scheduled_run_made_filled_in_run_by_a_scheduler_and_rerun_from_a_failure": 15,
    # Toolbox 8.8, ticket 08: a Building block changed, its table's cell 5 and one write run,
    # then admin/lineage.ipynb's three cells.
    "test_a_building_block_changed_then_found_in_the_lineage_difference": 10,
    # Toolbox 8.10, ticket 02: new_table adds the Table reference its query reads, so the
    # references Workflow's 8 actions before it are gone: 21 in 8.9, through the runner. Ticket
    # 04, merged with it, has each table's kind typed in the decisions cell: one more each.
    "test_new_table_from_a_query_then_promote_it": 14,
    "test_new_table_from_a_query_cell_by_cell": 15,
}
# What a cell that runs the Workflow for the user holds: the intended path's two run cells
# (8.5), or a notebook's last cell.
RUNS_THE_WORKFLOW = "project.run_workflow("
# A Workflow's step heading in its notebook, such as "## 3. Create each table in dev".
STEP_HEADING = re.compile(r"^## (\d+)\. ")


@dataclass
class Started:
    """A Project a journey runs in: its folder, its warehouse, the hand edits made, by
    Workflow, and every action taken for the user, as (Workflow, kind, what)."""

    root: Path
    monkeypatch: pytest.MonkeyPatch
    warehouse: Warehouse
    hand_edits: dict[str, list[str]]
    actions: list[tuple[str, str, str]] = field(default_factory=list)

    def journey(self, workflow: str, by_hand: bool = True) -> Journey:
        """A Workflow's journey; one not `by_hand` may make no hand edit at all, as new_table
        from a query makes none, where the same Workflow started by hand makes those
        KNOWN_FIDDLING lists."""
        return Journey(self, workflow, by_hand)


class Journey:
    """One Workflow's notebook, run cell by cell as the user runs it, in one namespace."""

    def __init__(self, started: Started, workflow: str, by_hand: bool = True) -> None:
        self.started = started
        self.workflow = workflow
        self.by_hand = by_hand
        self.folder = started.root / "admin" / "workflows" / workflow
        self.notebook = self.folder / f"{workflow}.ipynb"
        self.scope: dict[str, object] = {}
        self.cells_run = 0
        if by_hand:
            started.hand_edits.setdefault(workflow, [])

    def type_names(self, **values: object) -> None:
        """Type each name into the names cell, or the decisions cell, and save the notebook,
        as the user does; once its cell has run, the name holds the new value, as when the
        user runs the cell they changed."""
        typed_names = set()
        for number, (kind, text) in enumerate(notebooks.read_cells(self.notebook), 1):
            if kind != "code":
                continue
            lines = text.split("\n")
            typed = [_typed(line, values) for line in lines]
            if typed != lines:
                notebooks.write_cell_text(self.notebook, number, "\n".join(typed))
                typed_names |= {name for name in values for line in lines
                                if line.startswith(f"{name} =")}
                if number <= self.cells_run:
                    self.scope.update({name: value for name, value in values.items()
                                       if any(line.startswith(f"{name} =") for line in lines)})
        assert typed_names == set(values), f"no names cell holds {set(values) - typed_names}"
        for name in values:
            self.took("typed", name)

    def run_to(self, step: int | None = None, again: tuple[int, ...] = ()) -> None:
        """Run each code cell not yet run, up to and including step `step`'s, or to the end;
        and each cell of the steps `again` names once more, though run before, as the user
        runs a step's cell again after changing what it reads. Going step by step, the user
        runs no cell that runs the Workflow for them, as run_workflow does."""
        self.started.monkeypatch.chdir(self.folder)
        current = 0
        for number, (kind, text) in enumerate(notebooks.read_cells(self.notebook), 1):
            heading = STEP_HEADING.match(text) if kind == "markdown" else None
            if heading:
                current = int(heading.group(1))
            if step is not None and current > step:
                return
            if kind == "code" and RUNS_THE_WORKFLOW in text:
                continue
            if kind == "code" and (number > self.cells_run or current in again):
                self.took("ran", f"cell {number}")
                exec(text, self.scope)
                self.cells_run = max(self.cells_run, number)

    def paste_decisions(self, filled: dict[str, dict[str, object]],
                        printed: str | None = None) -> None:
        """Paste the DECISIONS project.check() prints for this Workflow's next step into its
        decisions cell, or the last one `printed` holds, as a run cell prints it, each
        <FILL IN> filled in from `filled`, by table and kind, a tag's or a type's by its name
        too, as the user fills in what they pasted."""
        if printed is None:
            printed = repr(project.check())
            from_its_step = printed[printed.index(f"admin/workflows/{self.workflow}/"):]
        else:
            from_its_step = printed[printed.rindex("\nDECISIONS = {"):]
        # The block starts at "DECISIONS = {" and ends at the first line that is "}" alone.
        block = from_its_step[from_its_step.index("\nDECISIONS = {") + 1:]
        block = block[:block.index("\n}\n") + 2] if "\n}\n" in block else block
        pasted = ast.literal_eval(block.removeprefix("DECISIONS = "))
        for table, answer in pasted.items():
            for kind, value in answer.items():
                if isinstance(value, dict):
                    for name, each in value.items():
                        if each == FILL_IN:
                            value[name] = filled[table][kind][name]
                elif value == FILL_IN:
                    answer[kind] = filled[table][kind]
        assert FILL_IN not in repr(pasted), f"a <FILL IN> left unfilled: {pasted}"
        self.type_names(DECISIONS=pasted)

    def type_decisions_cell(self, code: str) -> None:
        """Type the whole decisions cell, as the user types an import above DECISIONS when an
        answer is a function of theirs, and save the notebook; once it has run, it is run
        again with the cells before step 1, as the user runs the cell they changed."""
        for number, (kind, text) in enumerate(notebooks.read_cells(self.notebook), 1):
            if kind == "code" and text.startswith("DECISIONS ="):
                self.took("typed", "the decisions cell")
                notebooks.write_cell_text(self.notebook, number, code)
                if number <= self.cells_run:
                    self.run_to(0, again=(0,))
                return
        raise AssertionError(f"{self.notebook} has no decisions cell")

    def run_again(self, *steps: int) -> None:
        """Run each code cell of each step in `steps` once more, in order."""
        self.run_to(again=steps)

    def run_workflow(self, **given: object) -> str:
        """Run the cells before step 1, the paths, names and decisions, then the Workflow, as
        the notebook's run cells run it, the intended path's or the last: what it reports."""
        self.run_to(0)
        call = (f'project.run_workflow("{self.workflow}"'
                + "".join(f", {name}={name}" for name in self._run_with()) + ")")
        assert any(text.endswith(call) for kind, text in notebooks.read_cells(self.notebook)
                   if kind == "code"), f"{self.notebook} has no cell running {call}"
        calls = {name: self.scope[name] for name in self._run_with() if name in self.scope}
        self.took("ran", "the run_workflow cell")
        return repr(project.run_workflow(self.workflow, **{**calls, **given}))

    def _run_with(self) -> tuple[str, ...]:
        workflows = toolbox_module("workflows")
        return next(each.run_with for each in workflows.WORKFLOWS if each.name == self.workflow)

    def make_by_hand(self, edit: str, make: Callable[..., object], *args: object) -> None:
        """Make an edit by hand that KNOWN_FIDDLING lists for this Workflow, and note it."""
        assert self.by_hand, f"{self.workflow}: this journey makes no hand edit: {edit}"
        assert edit in KNOWN_FIDDLING[self.workflow], (
            f"{self.workflow}: a hand edit KNOWN_FIDDLING doesn't list: {edit}")
        self.started.hand_edits[self.workflow].append(edit)
        self.took("by hand", edit)
        make(*args)

    def save_by_hand(self, path: Path, text: str) -> None:
        """Save a file the user writes or copies in by hand, such as a script beside the
        convert notebook or a Run value's file, and note it."""
        self.took("file", path.relative_to(self.started.root).as_posix())
        path.write_text(text, encoding="utf-8")

    def took(self, kind: str, what: str) -> None:
        """Note one action taken for the user in this Workflow."""
        self.started.actions.append((self.workflow, kind, what))


def _typed(line: str, values: dict[str, object]) -> str:
    """A names cell's line with its value typed in, if `values` names it."""
    for name, value in values.items():
        if line.startswith(f"{name} ="):
            return f"{name} = {value!r}"
    return line


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
            request: pytest.FixtureRequest) -> Iterator[Started]:
    """A Project whose notebooks connect to the stand-in warehouse, DEV's and PROD's settings
    filled in,
    each with its own root; at the end, each
    Workflow it ran made every hand edit KNOWN_FIDDLING lists for it, and a measured journey
    took the actions KNOWN_ACTIONS counts."""
    forget_the_projects_modules()
    monkeypatch.chdir(tmp_path)
    project.start()
    warehouse = Warehouse(database="ops")
    _connect_each_notebook(tmp_path, warehouse, monkeypatch)
    # Each Database's settings, as the user fills them in (Toolbox 8.5, ticket 09): a root
    # each, so each table is placed in a folder of its own, dev and prod alike.
    databases = tmp_path / "admin" / "databases.py"
    filled = databases.read_text(encoding="utf-8")
    for placeholder, value in (("<DEV_DATABASE>", "mart_dev"), ("<PROD_DATABASE>", "team_prod"),
                               ("<DEV_LOCATION_ROOT>", LOCATION_ROOT),
                               ("<PROD_LOCATION_ROOT>", PROD_LOCATION_ROOT)):
        filled = filled.replace(f'"{placeholder}"', f'"{value}"')
    assert 'DEV = {"database": "mart_dev", "location_root": "/data/team"}' in filled
    databases.write_text(filled, encoding="utf-8")
    hand_edits: dict[str, list[str]] = {}
    journeyed = Started(tmp_path, monkeypatch, warehouse, hand_edits)
    yield journeyed
    forget_the_projects_modules()
    _check_every_listed_edit_was_made(hand_edits)
    _check_the_actions_taken(request.node.name, journeyed.actions)


def _check_every_listed_edit_was_made(hand_edits: dict[str, list[str]]) -> None:
    for workflow, edits in hand_edits.items():
        assert sorted(set(edits)) == sorted(KNOWN_FIDDLING[workflow]), (
            f"{workflow}: KNOWN_FIDDLING lists a hand edit this journey no longer makes: "
            "take it out")


def _check_the_actions_taken(test: str, actions: list[tuple[str, str, str]]) -> None:
    """A measured journey takes no more actions than KNOWN_ACTIONS counts, and asks for the
    count to be lowered when it takes fewer."""
    if test not in KNOWN_ACTIONS:
        return
    known, taken = KNOWN_ACTIONS[test], len(actions)
    listed = "\n".join(f"  {workflow}: {kind} {what}" for workflow, kind, what in actions)
    assert taken <= known, f"{test} takes {taken} actions, more than {known}:\n{listed}"
    assert taken == known, f"{test} takes {taken} actions now: lower KNOWN_ACTIONS to {taken}"


def _connect_each_notebook(root: Path, warehouse: Warehouse,
                           monkeypatch: pytest.MonkeyPatch) -> None:
    """Fill in each notebook's line connect(...) with the stand-in, imported from a file outside
    the Project, as the user fills in theirs with their connection when the Project is new
    (Toolbox 8.6): the same work setting conn once in warehouse.py was, so it is no action."""
    conn = types.ModuleType("journey_conn")
    conn.conn = warehouse
    monkeypatch.setitem(sys.modules, "journey_conn", conn)
    for notebook in sorted(root.rglob("*.ipynb")):
        _edit_notebook(notebook, lambda text: text.replace(CONNECT_PLACEHOLDER, CONNECTED),
                       CONNECT_PLACEHOLDER)


# --- What the user does by hand ---------------------------------------------------------------


def _fill_in(path: Path, pattern: str, replacement: str) -> None:
    text = path.read_text(encoding="utf-8")
    filled, count = re.subn(pattern, replacement, text)
    assert count, f"{path}: nothing matched {pattern}"
    path.write_text(filled, encoding="utf-8")


def _edit_notebook(path: Path, edit: Callable[[str], str], marker: str) -> None:
    """Change each cell of a notebook that holds `marker`, as the user does in Jupyter."""
    for number, (_, text) in enumerate(notebooks.read_cells(path), 1):
        if marker in text:
            notebooks.write_cell_text(path, number, edit(text))


def _delete_lines_holding(path: Path, marker: str) -> None:
    """Delete each line of a notebook's cells that holds `marker`."""
    for number, (_, text) in enumerate(notebooks.read_cells(path), 1):
        if marker in text:
            kept = [line for line in text.split("\n") if marker not in line]
            notebooks.write_cell_text(path, number, "\n".join(kept))


def _stem(table: str) -> str:
    return toolbox_module("project_files").table_stem(table)


def _reference(root: Path, table: str) -> Path:
    return root / "references" / f"{_stem(table)}.py"


def _notebook(root: Path, table: str) -> Path:
    return root / "tables" / _stem(table) / f"{_stem(table)}.ipynb"


# admin/databases.py's two roots: DEV's places each dev table, PROD's each prod copy.
LOCATION_ROOT = "/data/team"
PROD_LOCATION_ROOT = "/data/team_prod"


def _location(table: str, root: str = LOCATION_ROOT) -> str:
    return f"{root}/" + table.replace(".", ".db/", 1)


def _check_each_placed(root: Path, tables: list[str], under: str = LOCATION_ROOT) -> None:
    """Each table's Table reference places it in its own folder under its Database's root,
    so no location is a Decision: the convert Workflow's decision step has nothing to ask
    when convert proposed each Key."""
    for table in tables:
        written = _reference(root, table).read_text(encoding="utf-8")
        assert f'    location="{_location(table, under)}",' in written, table


# --- convert, then promote --------------------------------------------------------------------

ONE_SCRIPT = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.team_fails (team STRING, fails BIGINT)
PARTITIONED BY (dt STRING);
WITH f AS (SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED')
INSERT OVERWRITE TABLE mart.team_fails PARTITION (dt)
SELECT o.team AS team, COUNT(*) AS fails, f.dt
FROM f JOIN ops.job_owners o ON f.job_id = o.job_id
GROUP BY o.team, f.dt;
"""
# The user's own case: a long script, CTEs, CREATE statements, a staging table it reads and
# DROPs, and a FROM with several INSERTs, writing into a Database the user can't write to.
LONG_SCRIPT = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.team_fails (team STRING, fails BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS mart.job_runs_counted (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS mart.job_fails_counted (job_id BIGINT, fails BIGINT)
PARTITIONED BY (dt STRING);
CREATE TEMPORARY TABLE failed_runs AS
SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED';
WITH owned AS (SELECT o.job_id, o.team FROM ops.job_owners o)
INSERT OVERWRITE TABLE mart.team_fails PARTITION (dt)
SELECT w.team AS team, COUNT(*) AS fails, f.dt
FROM failed_runs f JOIN owned w ON f.job_id = w.job_id
GROUP BY w.team, f.dt;
FROM ops.job_runs r
INSERT OVERWRITE TABLE mart.job_runs_counted PARTITION (dt)
SELECT r.job_id, COUNT(*) AS runs, r.dt GROUP BY r.job_id, r.dt
INSERT OVERWRITE TABLE mart.job_fails_counted PARTITION (dt)
SELECT r.job_id, COUNT(*) AS fails, r.dt WHERE r.status = 'FAILED' GROUP BY r.job_id, r.dt;
DROP TABLE IF EXISTS failed_runs;
"""


# The decisions cell answering History for each table of a batch (Toolbox 8.10, ticket 04),
# as a user whose daily loads fill dt from their rows' own values, PARTITION (dt), answers it.
HISTORY_FOR_ALL = {"all_tables": {"kind": "history"}}


def _convert(started: Started, script: str, keys: dict[str, list[str]]) -> list[str]:
    """The convert Workflow, from a script whose originals ran in the warehouse, to the Batch
    finished: the dev tables it made, each with the Key `keys` says convert proposes."""
    started.warehouse.execute(script)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", script)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    journey.run_to(1)
    tables = project.batch_tables("weekly")
    for table in tables:
        path = _reference(started.root, table)
        assert path.is_file(), f"convert made no Table reference for {table}"
        written = path.read_text(encoding="utf-8")
        assert f"    key={keys[table]!r},  # proposed".replace("'", '"') in written
    _check_each_placed(started.root, tables)
    # Toolbox 8.10, ticket 04: each write fills dt from its rows' own values, PARTITION (dt),
    # so nothing is proposed for its kind, the one Decision left: the user answers History.
    journey.paste_decisions(_kinds_answered(tables, "history"))
    journey.run_to()
    _check_converted(started, tables, keys)
    return tables


def _kinds_answered(tables: list[str], kind: str) -> dict[str, dict[str, object]]:
    """The answers a pasted DECISIONS fills in for each table's kind, nothing proposed for it:
    under all_tables, where several share it, or under its own name."""
    return {"all_tables": {"kind": kind}, **{table: {"kind": kind} for table in tables}}


def _check_converted(started: Started, tables: list[str], keys: dict[str, list[str]]) -> None:
    """The convert Workflow's end goal: each table its Key proposed, written and compared, and
    the Batch finished."""
    assert tables == list(keys)
    finished = started.root / "admin" / "workflows" / "convert" / "finished" / "weekly"
    assert finished.is_dir(), "the Batch isn't finished: a compare didn't pass"
    for table in tables:
        compared = started.root / "tables" / _stem(table) / "conversion" / "compare.md"
        assert "Passed: " in compared.read_text(encoding="utf-8")
        assert len(started.warehouse.rows_of(table)) > 0, f"{table} holds no row"


def _convert_through_the_runner(started: Started, script: str,
                                keys: dict[str, list[str]]) -> list[str]:
    """The convert Workflow as one project.run_workflow call: its names typed first, then a
    dry run, which sends nothing, then the run, to the Batch finished. Each location is
    placed under DEV's root, and each Key proposed, so the one Decision typed is each table's
    kind, which nothing is proposed for (Toolbox 8.10, ticket 04)."""
    started.warehouse.execute(script)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", script)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops",
                       DECISIONS=HISTORY_FOR_ALL)
    sent = list(started.warehouse.executed)
    dry_run = journey.run_workflow(dry_run=True)
    assert started.warehouse.executed == sent, "a dry run sent something"
    assert "would send: CREATE" in dry_run and "would send: INSERT OVERWRITE" in dry_run
    tables = project.batch_tables("weekly")
    assert "convert, weekly: every step is done." in journey.run_workflow()
    _check_converted(started, tables, keys)
    return tables


def _promote_through_the_runner(started: Started, tables: list[str]) -> list[str]:
    """The promote Workflow as one project.run_workflow call, after a dry run."""
    journey = started.journey("promote")
    journey.type_names(TABLES=tables)
    sent = list(started.warehouse.executed)
    dry_run = journey.run_workflow(dry_run=True)
    assert "would send: CREATE" in dry_run
    # The refresh after the writes is named, not run: its sheet would say they were done.
    assert "would run: project.refresh_reference_sheet(" in dry_run
    assert started.warehouse.executed == sent, "a dry run sent something"
    assert "promote: every step is done." in journey.run_workflow()
    return _check_promoted(started, tables)


def _promote(started: Started, tables: list[str]) -> list[str]:
    """The promote Workflow, from dev tables to each prod table written: the prod tables."""
    journey = started.journey("promote")
    journey.type_names(TABLES=tables)
    journey.run_to()
    return _check_promoted(started, tables)


def _check_promoted(started: Started, tables: list[str]) -> list[str]:
    """The promote Workflow's end goal: each prod copy holds its dev table's rows, is placed
    under PROD's root, and is in the Reference sheet and its Database module."""
    prod = project.promoted_tables(tables)
    _check_each_placed(started.root, prod, under=PROD_LOCATION_ROOT)
    sheet = (started.root / "references" / "reference_sheet.csv").read_text(encoding="utf-8")
    for prod_table in prod:
        assert f"{prod_table}," in sheet, f"{prod_table} isn't in the Reference sheet"
        database, name = toolbox_module("shared").split_table_name(prod_table)
        module = started.root / "references" / f"{database}.py"
        assert name in module.read_text(encoding="utf-8")
    for dev, prod_table in zip(tables, prod, strict=True):
        assert _sorted_rows(started.warehouse, prod_table) == _sorted_rows(started.warehouse,
                                                                           dev)
    return prod


def _sorted_rows(warehouse: Warehouse, table: str) -> list[list[object]]:
    return sorted(warehouse.rows_of(table).astype(str).values.tolist())


def test_convert_then_promote_one_script(started: Started) -> None:
    tables = _convert(started, ONE_SCRIPT, {"mart_dev.team_fails_mart": ["team", "dt"]})
    assert tables == ["mart_dev.team_fails_mart"]
    assert _sorted_rows(started.warehouse, tables[0]) == _sorted_rows(started.warehouse,
                                                                      "mart.team_fails")
    _promote(started, tables)


def test_convert_compares_another_partition_listed_in_partitions(started: Started) -> None:
    # Toolbox 8.3, ticket 06: another Partition is compared by setting it in the names cell
    # and running step 7 again, with no cell of the user's own; 8.5, ticket 04: PARTITIONS, a
    # list of them. 8.10, ticket 05: the compare is step 6, the seed step folded into the
    # write step.
    started.warehouse.execute(ONE_SCRIPT)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", ONE_SCRIPT)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    journey.run_to()
    compared = (started.root / "tables" / "mart_dev__team_fails_mart" / "conversion"
                / "compare.md")
    assert "dt = '2026-09-23'" not in compared.read_text(encoding="utf-8")
    journey.type_names(PARTITIONS=[{"dt": "2026-09-23"}])
    journey.run_again(6)
    text = compared.read_text(encoding="utf-8")
    assert "dt = '2026-09-23'" in text
    assert text.count("Passed: ") == 2


def test_the_runner_compares_the_partitions_listed(started: Started) -> None:
    started.warehouse.execute(ONE_SCRIPT)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", ONE_SCRIPT)
    table = "mart_dev.team_fails_mart"
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops",
                       PARTITIONS=[{"dt": "2026-09-23"}], DECISIONS=HISTORY_FOR_ALL)
    assert "convert, weekly: every step is done." in journey.run_workflow()
    compared = started.root / "tables" / _stem(table) / "conversion" / "compare.md"
    text = compared.read_text(encoding="utf-8")
    # The latest and the one listed, a section each.
    assert "## dt = '2026-09-23'" in text and "## dt = '2026-09-24'" in text


def test_the_runner_compares_a_finished_batch_again_on_the_partitions_listed(
        started: Started) -> None:
    # Toolbox 8.5, ticket 04: about 8 runs compared a backfill from a script of their own once
    # the batch was finished. Now it is the names cell and "Run the rest".
    table = "mart_dev.team_fails_mart"
    _convert_through_the_runner(started, ONE_SCRIPT, {table: ["team", "dt"]})
    journey = started.journey("convert")
    compared = started.root / "tables" / _stem(table) / "conversion" / "compare.md"
    assert "dt = '2026-09-23'" not in compared.read_text(encoding="utf-8")
    # Nothing listed, a finished batch has no step left.
    assert "convert: every step is done." in journey.run_workflow()
    journey.type_names(PARTITIONS=[{"dt": "2026-09-23"}])
    said = journey.run_workflow()
    assert "convert, weekly: 6. Compare each table with its original, again" in said
    assert "The batch was finished already, in admin/workflows/convert/finished/weekly/" in said
    assert "convert, weekly: every step is done." in said
    text = compared.read_text(encoding="utf-8")
    assert "## dt = '2026-09-23'\n\nPassed: " in text
    finished = started.root / "admin" / "workflows" / "convert" / "finished" / "weekly"
    assert finished.is_dir()


def test_the_runner_refuses_a_partition_in_quotes(started: Started) -> None:
    started.warehouse.execute(ONE_SCRIPT)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", ONE_SCRIPT)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops",
                       PARTITIONS=[{"dt": "'2026-09-23'"}], DECISIONS=HISTORY_FOR_ALL)
    said = journey.run_workflow()
    # The runner stops at step 6 on its refusal, as the cell's call does.
    assert "6. Compare each table with its original\n    Stopped by what this says" in said
    assert "partitions= gives dt in quotes of its own" in said


def test_convert_then_promote_one_script_through_the_runner(started: Started) -> None:
    tables = _convert_through_the_runner(started, ONE_SCRIPT,
                                         {"mart_dev.team_fails_mart": ["team", "dt"]})
    _promote_through_the_runner(started, tables)


def test_convert_then_promote_the_long_script(started: Started) -> None:
    tables = _convert(started, LONG_SCRIPT, {
        "mart_dev.team_fails_mart": ["team", "dt"],
        "mart_dev.job_runs_counted_mart": ["job_id", "dt"],
        "mart_dev.job_fails_counted_mart": ["job_id", "dt"]})
    _promote(started, tables)


# Toolbox 8.10, ticket 04: each table's kind, Rebuilt or History, a Decision proposed from what
# its write does to the rows already there. A daily load names its one Partition by value; a
# total its script drops, creates and fills again is written whole.
DAILY_LOAD = """CREATE TABLE IF NOT EXISTS mart.daily_runs (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.daily_runs PARTITION (dt = '2026-09-24')
SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r WHERE r.dt = '2026-09-24'
GROUP BY r.job_id;
"""
DROPPED_AND_FILLED = """DROP TABLE IF EXISTS mart.job_totals;
CREATE TABLE mart.job_totals (job_id BIGINT, runs BIGINT);
INSERT INTO TABLE mart.job_totals
SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r GROUP BY r.job_id;
"""


def _kind_of(root: Path, table: str) -> object:
    return toolbox_module("decisions").table_kind(
        _reference(root, table).read_text(encoding="utf-8"))


def test_convert_proposes_each_tables_kind_and_the_user_accepts_both(started: Started) -> None:
    started.warehouse.execute(DAILY_LOAD + DROPPED_AND_FILLED)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "daily.hql", DAILY_LOAD)
    journey.save_by_hand(journey.folder / "totals.hql", DROPPED_AND_FILLED)
    journey.type_names(NAME="kinds", FILES=["daily.hql", "totals.hql"], DATABASE="ops")
    said = journey.run_workflow()
    assert "2. Answer each table's open Decisions" in said
    daily, totals = "mart_dev.daily_runs_mart", "mart_dev.job_totals_mart"
    assert ("kind: proposed a History table, as its INSERT OVERWRITE replaces each Partition "
            "it writes, keeping the others") in said
    assert "kind: proposed a Rebuilt table, as its script drops it first" in said
    # The DECISIONS it prints holds each proposal: pasted as it is, it accepts both.
    journey.paste_decisions({}, printed=said)
    assert "convert, kinds: every step is done." in journey.run_workflow()
    assert _kind_of(started.root, daily) == "history"
    assert _kind_of(started.root, totals) == "rebuilt"


# A daily append, as the systems a Final query's rows go to make one (Toolbox 8.10, ticket 12):
# sent again for the same day, as a rerun is, it adds that day's rows twice.
DAILY_STATUSES = """CREATE TABLE IF NOT EXISTS mart.run_statuses (job_id BIGINT, status STRING)
PARTITIONED BY (dt STRING);
INSERT INTO TABLE mart.run_statuses PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.status FROM ops.job_runs r WHERE r.dt = '2026-09-24';
"""


def test_convert_proposes_an_append_and_the_user_answers_a_new_rows_write(
        started: Started) -> None:
    started.warehouse.execute(DAILY_STATUSES)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "statuses.hql", DAILY_STATUSES)
    journey.type_names(NAME="statuses", FILES=["statuses.hql"], DATABASE="ops")
    said = journey.run_workflow()
    table = "mart_dev.run_statuses_mart"
    assert "2. Answer each table's open Decisions" in said  # its Key, which none names
    assert ('WRITE = "append"  # proposed append: its INSERT INTO adds every row it gives'
            in _reference(started.root, table).read_text(encoding="utf-8"))
    # The user answers new_rows over the append proposed, before the first write.
    journey.type_names(DECISIONS={table: {"kind": "proposed", "write": "new_rows",
                                          "key": ["job_id", "status", "dt"]}})
    assert "convert, statuses: every step is done." in journey.run_workflow()
    logic = repr(notebooks.read_cells(_notebook(started.root, table)))
    assert ('INSERT_INTO(run_statuses_mart, partition={"dt": "2026-09-24"}, '
            "only_new_rows=True)") in logic
    # Its Seed copied the Original's 2026-09-24 as it is, job 1's two successes that day
    # among them, so its write, sent after, added none of that day's rows again, where an
    # append would have added each a second time.
    assert any("LEFT JOIN" in hive and f"INSERT INTO {table}" in hive
               for hive in started.warehouse.executed)
    original = started.warehouse.rows_of("mart.run_statuses")
    assert len(original) == 4
    assert started.warehouse.rows_of(table).values.tolist() == original.values.tolist()


# A Final query's Original (Toolbox 8.10, ticket 13): a long script ending in a SELECT, whose
# rows the system that runs it adds to ops.job_history, a table no statement of it names.
# Its Staging table is folded into the Final query, as the script drops it.
FINAL_QUERY_SCRIPT = """\
CREATE TABLE ops_reports.failed_runs AS
SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.status = 'FAILED';
SELECT f.job_id, COUNT(*) AS failures FROM ops_reports.failed_runs f
GROUP BY f.job_id;
DROP TABLE ops_reports.failed_runs;
"""
# ops.job_history as that system left it: today's rows, which the Final query gives, and a row
# from an earlier run, which no write of today gives.
JOB_HISTORY = """\
CREATE TABLE ops.job_history (job_id BIGINT, failures BIGINT);
INSERT INTO TABLE ops.job_history
SELECT f.job_id, COUNT(*) AS failures
FROM (SELECT r.run_id, r.job_id FROM ops.job_runs r WHERE r.status = 'FAILED') f
GROUP BY f.job_id;
INSERT INTO TABLE ops.job_history SELECT 99 AS job_id, 7 AS failures FROM ops.jobs j
WHERE j.job_id = 1;
"""
FINAL_TABLE = "mart_dev.fails"


def _convert_the_final_query(started: Started) -> Journey:
    """The convert journey of FINAL_QUERY_SCRIPT, run to its decision step."""
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "fails.hql", FINAL_QUERY_SCRIPT)
    journey.type_names(NAME="fails", FILES=["fails.hql"], DATABASE="ops")
    assert "2. Answer each table's open Decisions" in journey.run_workflow()
    return journey


def _run_the_final_query_to_its_end(journey: Journey) -> str:
    """The convert journey run to its end, its New-rows write giving the Warning a table with
    no Partition gives: what it reports."""
    with pytest.warns(UserWarning, match=r"only_new_rows=True\) reads every row"):
        said = journey.run_workflow()
    assert "convert, fails: every step is done." in said
    return said


def test_a_final_query_with_its_original_is_seeded_from_it_and_compared_with_it(
        started: Started) -> None:
    started.warehouse.execute(JOB_HISTORY)
    journey = _convert_the_final_query(started)
    journey.type_names(DECISIONS={FINAL_TABLE: {"kind": "proposed",
                                                "original": "ops.job_history"}})
    _run_the_final_query_to_its_end(journey)
    # Its Seed copied every row of its Original, the earlier run's among them; its New-rows
    # write, sent after, added none of today's again.
    assert ("INSERT OVERWRITE TABLE mart_dev.fails SELECT * FROM ops.job_history"
            in started.warehouse.executed)
    held = started.warehouse.rows_of("ops.job_history").values.tolist()
    assert len(held) == 3 and [99, 7] in held
    assert sorted(started.warehouse.rows_of(FINAL_TABLE).values.tolist()) == sorted(held)
    # Compared with its Original, not its query.
    compared = (started.root / "tables" / _stem(FINAL_TABLE) / "conversion" /
                "compare.md").read_text(encoding="utf-8")
    assert "# mart_dev.fails against ops.job_history" in compared
    assert "give the same rows: 3 rows each" in compared
    # Its SEED's proposal says what its Seed copies now.
    assert ("SEED = {}  # proposed: no Partitions: its Seed copies every row of "
            "ops.job_history") in _reference(started.root, FINAL_TABLE).read_text(
                encoding="utf-8")


def test_a_final_query_with_no_original_is_compared_with_its_query(started: Started) -> None:
    started.warehouse.execute(JOB_HISTORY)
    journey = _convert_the_final_query(started)
    sent = len(started.warehouse.executed)
    journey.type_names(DECISIONS={FINAL_TABLE: {"kind": "proposed"}})
    _run_the_final_query_to_its_end(journey)
    assert not any("ops.job_history" in hive for hive in started.warehouse.executed[sent:])
    assert len(started.warehouse.rows_of(FINAL_TABLE)) == 2
    compared = (started.root / "tables" / _stem(FINAL_TABLE) / "conversion" /
                "compare.md").read_text(encoding="utf-8")
    assert "# mart_dev.fails against its query" in compared


# The Final query with each failed run's day, dt among its columns (ticket 15), and the table
# outside the script that stores its rows, partitioned by dt: a day a month and more before
# 2026-09-24, and that day, as the system that runs it left them.
FINAL_QUERY_BY_DAY = """\
CREATE TABLE ops_reports.failed_runs AS
SELECT r.run_id, r.job_id, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED';
SELECT f.job_id, f.dt, COUNT(*) AS failures FROM ops_reports.failed_runs f
GROUP BY f.job_id, f.dt;
DROP TABLE ops_reports.failed_runs;
"""
JOB_HISTORY_BY_DAY = """\
CREATE TABLE ops.job_history (job_id BIGINT, failures BIGINT) PARTITIONED BY (dt STRING);
INSERT INTO TABLE ops.job_history PARTITION (dt = '2026-08-10')
SELECT 99 AS job_id, 7 AS failures FROM ops.jobs j WHERE j.job_id = 1;
INSERT INTO TABLE ops.job_history PARTITION (dt = '2026-09-24')
SELECT 98 AS job_id, 6 AS failures FROM ops.jobs j WHERE j.job_id = 1;
"""


def test_a_final_querys_table_partitioned_as_its_original_is_seeded_its_last_month(
        started: Started) -> None:
    # Ticket 15: its Original is partitioned by dt, which its Final query gives, so dt is
    # proposed as its Partition, and its Seed limited by it to one month, ticket 05's rule.
    started.warehouse.execute(JOB_HISTORY_BY_DAY)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "fails.hql", FINAL_QUERY_BY_DAY)
    journey.type_names(NAME="fails", FILES=["fails.hql"], DATABASE="ops")
    assert "2. Answer each table's open Decisions" in journey.run_workflow()
    journey.type_names(DECISIONS={FINAL_TABLE: {"kind": "proposed",
                                                "original": "ops.job_history"}})
    # A partitioned table's New-rows write gives no Warning.
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        said = journey.run_workflow()
    assert "convert, fails: every step is done." in said
    reference = _reference(started.root, FINAL_TABLE).read_text(encoding="utf-8")
    assert 'partitioned_by=["dt"],  # proposed: ops.job_history, its Original' in reference
    assert 'SEED = {"months": 1}  # proposed: dt holds dates in ops.job_history' in reference
    # Its Seed copied the last month of its Original alone, by dt, not the day before it.
    held = started.warehouse.rows_of(FINAL_TABLE)
    assert [98, 6, "2026-09-24"] in held.values.tolist()
    assert "2026-08-10" not in held["dt"].tolist()


def test_a_final_query_reading_a_typed_in_day_with_no_original_has_no_seed(
        started: Started) -> None:
    # Ticket 19: partitioned by dt with no Original, its SEED is the month proposed, but its
    # write reads a day typed into it, not today, so a run as of each past day would write that
    # day again each time: the Seed loads nothing and says so, and its first write loads it.
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "fails.hql", FINAL_QUERY_BY_DAY.replace(
        "WHERE r.status = 'FAILED'", "WHERE r.status = 'FAILED' AND r.dt = '2026-09-24'"))
    journey.type_names(NAME="fails", FILES=["fails.hql"], DATABASE="ops")
    assert "2. Answer each table's open Decisions" in journey.run_workflow()
    journey.type_names(DECISIONS={FINAL_TABLE: {"kind": "proposed", "partition": "dt"}})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        said = journey.run_workflow()
    assert "convert, fails: every step is done." in said
    reference = _reference(started.root, FINAL_TABLE).read_text(encoding="utf-8")
    assert 'SEED = {"months": 1}  # proposed: dt holds dates in ops.job_runs' in reference
    assert f"{FINAL_TABLE}: no Seed: its write reads no today" in said
    assert started.warehouse.rows_of(FINAL_TABLE)["dt"].unique().tolist() == ["2026-09-24"]


def test_a_final_querys_table_is_promoted_its_prod_seed_copying_its_original(
        started: Started) -> None:
    # Ticket 14, what tickets 12 and 13 left open: no journey promoted a Final query's table,
    # a History table with a New-rows write and every column its Key. Its prod copy's Seed
    # copies its dev copy's Original, as any prod copy's does, and its New-rows write, sent
    # after, adds none of today's rows again.
    started.warehouse.execute(JOB_HISTORY)
    journey = _convert_the_final_query(started)
    journey.type_names(DECISIONS={FINAL_TABLE: {"kind": "proposed",
                                                "original": "ops.job_history"}})
    _run_the_final_query_to_its_end(journey)
    with pytest.warns(UserWarning, match=r"only_new_rows=True\) reads every row"):
        (prod,) = _promote(started, [FINAL_TABLE])
    assert (f"INSERT OVERWRITE TABLE {prod} SELECT * FROM ops.job_history"
            in started.warehouse.executed)
    held = started.warehouse.rows_of("ops.job_history").values.tolist()
    assert sorted(started.warehouse.rows_of(prod).values.tolist()) == sorted(held)
    reference = _reference(started.root, prod).read_text(encoding="utf-8")
    assert 'WRITE = "new_rows"  # proposed new_rows: ' in reference


def test_the_runner_waits_on_a_kind_nothing_was_proposed_for(started: Started) -> None:
    # ONE_SCRIPT fills dt from its rows' own values, PARTITION (dt): it may replace every
    # Partition or only some, which only the user knows.
    started.warehouse.execute(ONE_SCRIPT)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", ONE_SCRIPT)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    sent = list(started.warehouse.executed)
    said = journey.run_workflow()
    table = "mart_dev.team_fails_mart"
    assert "2. Answer each table's open Decisions" in said
    assert f"{table}: kind: Rebuilt or History table, nothing proposed, as its INSERT " in said
    assert started.warehouse.executed == sent, "a table was created while its kind is open"
    journey.paste_decisions({table: {"kind": "history"}}, printed=said)
    assert "convert, weekly: every step is done." in journey.run_workflow()
    assert _kind_of(started.root, table) == "history"


# The user's snag (Toolbox 8.3): a script whose program fills in each Script tag,
# <PARM="NAME"/>, before Hive reads it. A tag stands for a value in one table's statements
# alone, and its NAME is any name that program gave it. Each statement is paired with the dev
# table its tags are a Decision of: the staging table is folded into monthly_fails, so its
# tag is monthly_fails'.
TAGGED_STATEMENTS = (
    (None, "SET hive.exec.dynamic.partition.mode=nonstrict;"),
    (None, "CREATE TABLE IF NOT EXISTS mart.daily_close (job_id BIGINT, runs BIGINT)\n"
           "PARTITIONED BY (dt STRING);"),
    (None, "CREATE TABLE IF NOT EXISTS mart.monthly_fails (team STRING, fails BIGINT)\n"
           "PARTITIONED BY (dt STRING);"),
    ("mart_dev.monthly_fails_mart",
     "CREATE TEMPORARY TABLE long_runs AS\n"
     'SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.duration_mins >= <PARM="MinMins"/>;'),
    # A bare tag, twice in one table.
    ("mart_dev.daily_close_mart",
     "INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)\n"
     "SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r\n"
     'WHERE r.dt >= <PARM="PERIOD_END"/> AND r.dt <= <PARM="PERIOD_END"/>\n'
     "GROUP BY r.job_id, r.dt;"),
    # A quoted tag, the same name standing for another date in another table.
    ("mart_dev.monthly_fails_mart",
     "INSERT OVERWRITE TABLE mart.monthly_fails PARTITION (dt)\n"
     "SELECT o.team AS team, COUNT(*) AS fails, l.dt\n"
     "FROM long_runs l JOIN ops.job_owners o ON l.job_id = o.job_id AND l.dt = o.dt\n"
     """WHERE l.dt <= '<PARM="PERIOD_END"/>' AND o.team <> '<PARM="skip_team_2"/>'\n"""
     "GROUP BY o.team, l.dt;"),
    (None, "DROP TABLE IF EXISTS long_runs;"),
)
# What each tag stands for, by table, as the program the user copies from fills it in: a bare
# tag's value brings its quotes, a quoted tag's doesn't.
TAG_VALUES = {
    "mart_dev.daily_close_mart": {"PERIOD_END": "'2026-09-23'"},
    "mart_dev.monthly_fails_mart": {"PERIOD_END": "2026-09-24", "MinMins": "5",
                                    "skip_team_2": "nobody"},
}


def _tagged_script() -> str:
    return "\n".join(text for _, text in TAGGED_STATEMENTS) + "\n"


def _filled_in_script() -> str:
    """The script as the program the user copies from runs it, each tag filled in with what it
    stands for in its table."""
    filled = []
    for table, text in TAGGED_STATEMENTS:
        for name, value in TAG_VALUES.get(table, {}).items():
            text = text.replace(f'<PARM="{name}"/>', value)
        filled.append(text)
    return "\n".join(filled) + "\n"


TAGGED_KEYS = {"mart_dev.daily_close_mart": ["job_id", "dt"],
               "mart_dev.monthly_fails_mart": ["team", "dt"]}


def _tag_answers(values: dict[str, dict[str, str]]) -> dict[str, dict[str, object]]:
    """The decisions cell for the tagged script: each table's tags, and History for each, which
    nothing is proposed for, as each fills dt from its rows' own values."""
    return {**HISTORY_FOR_ALL, **{table: {"tags": tags} for table, tags in values.items()}}


def _check_tagged_rows(started: Started, tables: list[str]) -> None:
    for table, original in zip(tables, ["mart.daily_close", "mart.monthly_fails"], strict=True):
        assert _sorted_rows(started.warehouse, table) == _sorted_rows(started.warehouse,
                                                                      original)


def test_convert_a_script_with_script_tags(started: Started) -> None:
    started.warehouse.execute(_filled_in_script())
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", _tagged_script())
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    journey.run_to(1)
    tables = project.batch_tables("weekly")
    assert tables == list(TAG_VALUES)
    for table in tables:
        assert _notebook(started.root, table).is_file(), f"no Table folder for {table}"
    # Each tag is an open Decision, which step 2 waits on and create too.
    said = repr(project.check())
    assert ("mart_dev.daily_close_mart: tags: PERIOD_END, bare at weekly.hql, line 10: "
            "the value with its own quotes") in said
    # The staging table's tag is a Decision of the table it is folded into.
    assert ("mart_dev.monthly_fails_mart: tags: MinMins, bare at weekly.hql, line 7") in said
    assert ("mart_dev.monthly_fails_mart: tags: skip_team_2, inside quotes at weekly.hql, "
            "line 15: the value with no quotes") in said
    journey.paste_decisions(_tag_answers(TAG_VALUES))
    journey.run_to()
    _check_converted(started, tables, TAGGED_KEYS)
    _check_tagged_rows(started, tables)


def test_convert_a_script_with_script_tags_through_the_runner(started: Started) -> None:
    started.warehouse.execute(_filled_in_script())
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", _tagged_script())
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops",
                       DECISIONS=_tag_answers(TAG_VALUES))
    assert "convert, weekly: every step is done." in journey.run_workflow()
    tables = project.batch_tables("weekly")
    _check_converted(started, tables, TAGGED_KEYS)
    _check_tagged_rows(started, tables)


def test_the_runner_creates_nothing_while_a_tag_is_open(started: Started) -> None:
    started.warehouse.execute(_filled_in_script())
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", _tagged_script())
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    said = journey.run_workflow()
    assert "2. Answer each table's open Decisions" in said
    assert "tags: PERIOD_END, bare at weekly.hql, line 10" in said
    assert not [hive for hive in started.warehouse.executed if "mart_dev." in hive]


def test_a_tag_answered_wrong_is_answered_again_in_the_decisions_cell(
        started: Started) -> None:
    started.warehouse.execute(_filled_in_script())
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", _tagged_script())
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    wrong = {**TAG_VALUES, "mart_dev.daily_close_mart": {"PERIOD_END": "'2026-09-24'"}}
    # Toolbox 8.10, ticket 05: its Seed limited to days before the original's, so it copies
    # none, and the compare reads what the write wrote.
    no_seed = {"all_tables": {**HISTORY_FOR_ALL["all_tables"],
                              "seed": {"dt": {"to": "2026-09-22"}}}}
    journey.type_names(DECISIONS={**_tag_answers(wrong), **no_seed})
    journey.run_to()
    compared = (started.root / "tables" / "mart_dev__daily_close_mart" / "conversion"
                / "compare.md")
    assert "Passed: " not in compared.read_text(encoding="utf-8")
    # The date answered again in the decisions cell, then steps 3, 5 and 6 run again: no file
    # is edited by hand. Ticket 05: the table holds Partitions, so no Seed is sent again.
    journey.type_names(DECISIONS={**_tag_answers(TAG_VALUES), **no_seed})
    journey.run_again(3, 5, 6)
    tables = project.batch_tables("weekly")
    _check_converted(started, tables, TAGGED_KEYS)
    # The first write's Partition, 2026-09-24, is still in dev, as an INSERT OVERWRITE leaves
    # each Partition it doesn't write; the one the original holds is the same.
    rows = started.warehouse.rows_of("mart_dev.daily_close_mart")
    rows = rows[rows["dt"] == "2026-09-23"]
    assert sorted(rows.astype(str).values.tolist()) == _sorted_rows(started.warehouse,
                                                                    "mart.daily_close")


HIVEVAR_SCRIPT = """SET hive.exec.dynamic.partition.mode=nonstrict;
SET hivevar:period_end=2026-09-23;
CREATE TABLE IF NOT EXISTS mart.daily_close (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)
SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r
WHERE r.dt = <PARM="PERIOD_END"/>
GROUP BY r.job_id, r.dt;
"""


def test_a_tag_answered_with_a_hive_variable_its_scripts_set(started: Started) -> None:
    started.warehouse.execute(HIVEVAR_SCRIPT.replace('<PARM="PERIOD_END"/>', "'2026-09-23'"))
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", HIVEVAR_SCRIPT)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    table = "mart_dev.daily_close_mart"
    journey.run_to(1)
    journey.paste_decisions({table: {"tags": {"PERIOD_END": "'${hivevar:period_end}'"},
                                     "kind": "history"}})
    journey.run_to()
    _check_converted(started, [table], {table: ["job_id", "dt"]})
    assert _sorted_rows(started.warehouse, table) == _sorted_rows(started.warehouse,
                                                                  "mart.daily_close")


# The user's batch (Toolbox 8.4): reporting windows ending at PERIOD_END, which should be the
# latest day the warehouse holds at each run, worked out by a function of the user's, a Run
# value; a table that reads itself, partitioned by a day and a team, whose seed needs only the
# latest day; and every table's PERIOD_END answered once, for all of them, each placed under
# DEV's root. A
# needless many_matches=True taken out at step 3 is tests/test_batches.py's: a Key only an
# answer gives, which the Toolbox can't prove from the query, its write refuses.
PERIOD_SCRIPT = """SET hive.exec.dynamic.partition.mode=nonstrict;
CREATE TABLE IF NOT EXISTS mart.job_teams (job_id BIGINT, team STRING);
CREATE TABLE IF NOT EXISTS mart.recent_runs (job_id BIGINT, team STRING, runs BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS mart.team_log (run_id BIGINT, job_id BIGINT)
PARTITIONED BY (dt STRING, team STRING);
INSERT OVERWRITE TABLE mart.job_teams
SELECT o.job_id, MAX(o.team) AS team FROM ops.job_owners o WHERE o.dt = <PARM="PERIOD_END"/>
GROUP BY o.job_id;
INSERT OVERWRITE TABLE mart.recent_runs PARTITION (dt)
SELECT r.job_id, t.team, COUNT(*) AS runs, r.dt
FROM ops.job_runs r JOIN mart.job_teams t ON r.job_id = t.job_id
WHERE r.dt BETWEEN date_sub(<PARM="PERIOD_END"/>, 14) AND <PARM="PERIOD_END"/>
GROUP BY r.job_id, t.team, r.dt;
INSERT INTO TABLE mart.team_log PARTITION (dt, team)
SELECT r.run_id, r.job_id, r.dt, t.team
FROM ops.job_runs r JOIN mart.job_teams t ON r.job_id = t.job_id
WHERE r.dt >= date_sub(<PARM="PERIOD_END"/>, 7)
AND r.run_id NOT IN (SELECT l.run_id FROM mart.team_log l);
"""
# The user's own function, in the Project: the latest day ops.job_runs holds.
RUN_VALUES = '''"""Run values: what a Script tag stands for, worked out each time a table is
written."""

import datetime

from sqlglot_composer import latest_partition
from references.ops__job_runs import job_runs
from warehouse import query


def period_end() -> datetime.date:
    """The latest day ops.job_runs holds."""
    return latest_partition(job_runs.dt, query)
'''
# The decisions cell, as the user types it: the function imported, and answers for every
# table given once. Each table's kind (Toolbox 8.10, ticket 04): job_teams' proposed Rebuilt,
# team_log's History, as it reads itself, each accepted, and recent_runs', which fills dt from
# its rows' own values, so nothing is proposed, answered History.
PERIOD_DECISIONS = """from building_blocks.run_values import period_end

DECISIONS = {
    "all_tables": {"tags": {"PERIOD_END": period_end}, "kind": "proposed"},
    "mart_dev.team_log_mart": {"key": None, "seed": {"dt": {"from": "2026-09-24"}}},
    "mart_dev.recent_runs_mart": {"kind": "history"},
}
"""
# The line above the import that writes the user's function for them (Toolbox 8.5, ticket 06).
NEW_RUN_VALUE = 'project.new_run_value("period_end", latest_partition="ops.job_runs.dt")\n'
PERIOD_TABLES = ["mart_dev.job_teams_mart", "mart_dev.recent_runs_mart",
                 "mart_dev.team_log_mart"]


def test_convert_the_users_batch_with_run_values(started: Started) -> None:
    started.warehouse.execute(PERIOD_SCRIPT.replace('<PARM="PERIOD_END"/>', "'2026-09-24'"))
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", PERIOD_SCRIPT)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    journey.run_to(1)
    assert project.batch_tables("weekly") == PERIOD_TABLES
    recent = _notebook(started.root, "mart_dev.recent_runs_mart").read_text(encoding="utf-8")
    assert "unchecked_column" not in recent, "date_sub converted with an Unchecked part"
    # The user's function, written in the Project, answers PERIOD_END for every table.
    journey.save_by_hand(started.root / "building_blocks" / "run_values.py", RUN_VALUES)
    journey.type_decisions_cell(PERIOD_DECISIONS)
    journey.run_to()
    _check_converted(started, PERIOD_TABLES, dict.fromkeys(PERIOD_TABLES))
    # Each write holds the day period_end() gave, as plain Hive.
    writes = [hive for hive in started.warehouse.executed if "INSERT" in hive
              and "mart_dev." in hive]
    assert writes and not [hive for hive in writes if "<PARM" in hive]
    # date_sub as the Toolbox writes it, DATE_ADD(day, 14 * -1), which Hive reads the same.
    assert any("DATE_ADD('2026-09-24', 14 * -1)" in hive for hive in writes)
    # The seed copied only the latest day's Partitions of the original.
    seeds = [hive for hive in started.warehouse.executed
             if "SELECT * FROM mart.team_log" in hive]
    assert len(seeds) == 1 and "dt >= '2026-09-24'" in seeds[0]
    for table, original in zip(PERIOD_TABLES, ["mart.job_teams", "mart.recent_runs",
                                               "mart.team_log"], strict=True):
        assert _sorted_rows(started.warehouse, table) == _sorted_rows(started.warehouse,
                                                                      original)


def test_convert_the_users_batch_with_run_values_through_the_runner(started: Started) -> None:
    # Toolbox 8.4, ticket 14: the same batch as the notebook's last cell runs it, the decisions
    # cell importing the user's function as before. The runner stops at the Decisions first:
    # the function reads ops.job_runs through the Table reference convert's step 1 writes.
    # Toolbox 8.5, ticket 06: the function is written by project.new_run_value, at the top of
    # the decisions cell, which the user types and runs once, as its comment says. Ticket 03:
    # FILES left [], it reads every .hql beside the notebook.
    started.warehouse.execute(PERIOD_SCRIPT.replace('<PARM="PERIOD_END"/>', "'2026-09-24'"))
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", PERIOD_SCRIPT)
    journey.type_names(NAME="weekly", DATABASE="ops")
    said = journey.run_workflow()
    assert "convert, weekly: every step is done." not in said
    assert "FILES is left [], so it read every .hql file beside the notebook" in said
    assert "weekly.hql" in said
    journey.type_decisions_cell(NEW_RUN_VALUE + PERIOD_DECISIONS)
    assert "def period_end() -> datetime.date | int | str:" in (
        started.root / "building_blocks" / "run_values.py").read_text(encoding="utf-8")
    assert "convert, weekly: every step is done." in journey.run_workflow()
    _check_converted(started, PERIOD_TABLES, dict.fromkeys(PERIOD_TABLES))


# A nightly script whose Partition is the tag's day (Toolbox 8.4, ticket 15).
NIGHTLY_SCRIPT = """CREATE TABLE IF NOT EXISTS mart.daily_counts (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.daily_counts PARTITION (dt=<PARM="RUN_DAY"/>)
SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r WHERE r.dt = <PARM="RUN_DAY"/>
GROUP BY r.job_id;
"""


def test_convert_a_batch_whose_partition_is_a_tag_answered_by_a_run_value(
        started: Started) -> None:
    started.warehouse.execute(NIGHTLY_SCRIPT.replace('<PARM="RUN_DAY"/>', "'2026-09-24'"))
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql", NIGHTLY_SCRIPT)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    journey.run_to(1)
    # The Run value reads ops.job_runs through the Table reference step 1 wrote.
    journey.save_by_hand(started.root / "building_blocks" / "run_values.py", RUN_VALUES)
    journey.type_decisions_cell(PERIOD_DECISIONS.replace(
        '"PERIOD_END"', '"RUN_DAY"').split('    "mart_dev.team_log_mart"')[0] + "}\n")
    journey.run_to()
    table = "mart_dev.daily_counts_mart"
    _check_converted(started, [table], {table: None})
    # Toolbox 8.10, ticket 05: its Seed, a copy of the original's month, is sent first.
    writes = [hive for hive in started.warehouse.executed
              if hive.startswith(f"INSERT OVERWRITE TABLE {table} PARTITION")
              and "SELECT * FROM mart.daily_counts" not in hive]
    assert writes and all("PARTITION(dt = '2026-09-24')" in hive for hive in writes)
    assert _sorted_rows(started.warehouse, table) == _sorted_rows(started.warehouse,
                                                                  "mart.daily_counts")


# Scripts with params, each a batch of its own (Toolbox 8.10, ticket 03): a query alone whose
# bare tag, quoted tag, Hivevar answer and SET hivevar line are all filled for its compare,
# its RUN_DAY by the Run value's value its write used; a query alone holding a Hivevar only
# the user's program sets, whose compare isn't sent; and a table whose RUN_DAY is answered
# with another day than the original's last run read, whose compare fails. None stops the
# user: each batch finishes, and promote promotes each, naming the two that didn't pass.
PARAM_SCRIPTS = {
    "filled": """SET hivevar:min_mins=15;
SELECT r.run_id, r.status FROM ops.job_runs r
WHERE r.dt = <PARM="RUN_DAY"/> AND r.status <> '<PARM="SKIP"/>'
AND r.duration_mins >= ${hivevar:min_mins} AND r.job_id <> <PARM="NO_JOB"/>;
""",
    "unset": """SELECT r.run_id, r.status FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status <> '${hivevar:skip}';
""",
    "differs": """CREATE TABLE IF NOT EXISTS mart.team_runs (team STRING, runs BIGINT);
INSERT OVERWRITE TABLE mart.team_runs
SELECT o.team AS team, COUNT(*) AS runs
FROM ops.job_runs r JOIN ops.job_owners o ON r.job_id = o.job_id AND r.dt = o.dt
WHERE r.dt = <PARM="RUN_DAY"/>
GROUP BY o.team;
""",
}
PARAM_TABLES = {"filled": "mart_dev.filled", "unset": "mart_dev.unset",
                "differs": "mart_dev.team_runs_mart"}
# The decisions cell, as the user types it: RUN_DAY answered for every table by the Run value
# period_end, the day the original's last run read being the day before.
PARAM_DECISIONS = """from building_blocks.run_values import period_end
from sqlglot_composer import hivevar

DECISIONS = {
    "all_tables": {"tags": {"RUN_DAY": period_end}, "kind": "proposed"},
    "mart_dev.filled": {"key": None, "tags": {"SKIP": "FAILED",
                                              "NO_JOB": hivevar("NO_JOB", default="0")}},
    "mart_dev.unset": {"key": None},
}
"""


def _check_compared_with_params(started: Started) -> None:
    """Each batch with params finished, its compare.md saying what each table's compare
    did: passed, filled in; not compared, and why; failed, and the likely reason first."""
    finished = started.root / "admin" / "workflows" / "convert" / "finished"
    for name, table in PARAM_TABLES.items():
        assert (finished / name).is_dir(), f"the batch {name} isn't finished"
        assert len(started.warehouse.rows_of(table)) > 0, f"{table} holds no row"

    def compared(name: str) -> str:
        return (started.root / "tables" / _stem(PARAM_TABLES[name]) / "conversion"
                / "compare.md").read_text(encoding="utf-8")

    assert "## Every row\n\nPassed: every row" in compared("filled")
    assert "Warning" not in compared("filled")
    assert ("Warning: mart_dev.unset wasn't compared: it holds ${hivevar:skip}, which only "
            "your program fills") in compared("unset")
    assert "Not compared: it holds ${hivevar:skip}" in compared("unset")
    differs = compared("differs")
    assert differs.index("Warning: mart_dev.team_runs_mart failed its compare") < (
        differs.index("## Every row\n\nFailed: "))
    assert ("Its Script tags were answered in the decisions cell (RUN_DAY): the original's "
            "last run may have used other values for them") in differs


def _save_param_scripts(started: Started, journey: Journey) -> None:
    """Run the original whose table the "differs" batch copies, its RUN_DAY the day before
    the latest, as its own team's job ran it; then save each script beside the notebook."""
    started.warehouse.execute(PARAM_SCRIPTS["differs"].replace('<PARM="RUN_DAY"/>',
                                                               "'2026-09-23'"))
    for name, script in PARAM_SCRIPTS.items():
        journey.save_by_hand(journey.folder / f"{name}.hql", script)


def test_convert_then_promote_scripts_with_params_none_stopping_you(started: Started) -> None:
    journey = started.journey("convert")
    _save_param_scripts(started, journey)
    # Each script converted, then the one decisions cell typed for all their tables, then
    # each batch's other steps.
    for name in PARAM_SCRIPTS:
        journey.type_names(NAME=name, FILES=[f"{name}.hql"], DATABASE="ops")
        journey.run_to(1, again=(1,))
    journey.save_by_hand(started.root / "building_blocks" / "run_values.py", RUN_VALUES)
    journey.type_decisions_cell(PARAM_DECISIONS)
    for name in PARAM_SCRIPTS:
        journey.type_names(NAME=name, FILES=[f"{name}.hql"])
        journey.run_to(again=tuple(range(2, 8)))
    _check_compared_with_params(started)
    promote = started.journey("promote")
    promote.type_names(TABLES=list(PARAM_TABLES.values()))
    promote.run_to()
    _check_promoted(started, list(PARAM_TABLES.values()))


def test_convert_then_promote_scripts_with_params_through_the_runner(started: Started) -> None:
    journey = started.journey("convert")
    _save_param_scripts(started, journey)
    journey.save_by_hand(started.root / "building_blocks" / "run_values.py", RUN_VALUES)
    journey.type_names(EACH_SCRIPT_ITS_OWN_BATCH=True, DATABASE="ops")
    assert "every step is done" not in journey.run_workflow()
    journey.type_decisions_cell(PARAM_DECISIONS)
    said = journey.run_workflow()
    for name in PARAM_SCRIPTS:
        assert f"convert, {name}: every step is done." in said
    _check_compared_with_params(started)
    promote = started.journey("promote")
    said = promote.run_workflow()
    assert "promote: every step is done." in said
    assert ("Warning: promoting mart_dev.team_runs_mart, which failed its compare: "
            "tables/mart_dev__team_runs_mart/conversion/compare.md says why.") in said
    assert ("Warning: promoting mart_dev.unset, which wasn't compared: "
            "tables/mart_dev__unset/conversion/compare.md says why.") in said
    assert "Warning: promoting mart_dev.filled" not in said
    _check_promoted(started, list(PARAM_TABLES.values()))


def test_promote_a_seeded_table_limiting_its_prod_seed(started: Started) -> None:
    # Toolbox 8.4, ticket 14: a prod copy's seed is promote's own answer, given in promote's
    # decisions cell. Toolbox 8.5, ticket 02: the user's batch, each notebook read top to
    # bottom: convert through its two run cells, then promote's names and decisions, the seed
    # limited for every table under "all_tables", and its run cell.
    # Toolbox 8.5, ticket 03: TABLES left [], it promotes every finished table not promoted.
    test_convert_the_users_batch_with_run_values_through_the_runner(started)
    log = "mart_dev.team_log_mart"
    journey = started.journey("promote")
    journey.type_names(DECISIONS={"all_tables": {"seed": {"dt": "2026-09-24"}}})
    said = journey.run_workflow()
    assert "promote: every step is done." in said
    assert "TABLES is left [], so it promotes" in said
    for table in PERIOD_TABLES:
        assert f"    {table}: not promoted yet" in said
    # Run again, not as an action of the journey's: it finds nothing left, and says so.
    assert "nothing to promote" in repr(project.run_workflow("promote"))
    prod = project.promoted_tables([log])[0]
    seeds = [hive for hive in started.warehouse.executed
             if hive.startswith(f"INSERT OVERWRITE TABLE {prod}")]
    assert len(seeds) == 1 and seeds[0].endswith("WHERE dt >= '2026-09-24'")
    assert _sorted_rows(started.warehouse, prod) == _sorted_rows(started.warehouse, log)
    # Toolbox 8.5, ticket 10: the Run value's Building block has a prod copy, which the prod
    # table imports; and each prod copy is placed under PROD's root.
    assert _PROD_RUN_VALUES_IMPORT in _reference(started.root, prod).read_text(encoding="utf-8")
    assert _prod_run_values(started.root).read_text(encoding="utf-8").endswith(
        _dev_run_values(started.root).read_text(encoding="utf-8"))
    _check_each_placed(started.root, project.promoted_tables(["mart_dev.job_teams_mart", log]),
                       under=PROD_LOCATION_ROOT)


_PROD_RUN_VALUES_IMPORT = "from building_blocks.prod.run_values import period_end  # a Run"


def _prod_run_values(root: Path) -> Path:
    return root / "building_blocks" / "prod" / "run_values.py"


def _dev_run_values(root: Path) -> Path:
    return root / "building_blocks" / "run_values.py"


def test_a_run_value_changed_in_dev_reaches_prod_only_when_promoted_again(
        started: Started) -> None:
    # Toolbox 8.5, ticket 10: dev's Building blocks change freely, prod's only when promoted.
    test_promote_a_seeded_table_limiting_its_prod_seed(started)
    journey = started.journey("convert")
    promoted = _dev_run_values(started.root).read_text(encoding="utf-8")
    changed = promoted.replace("The latest Partition", "The last Partition")
    assert changed != promoted
    journey.save_by_hand(_dev_run_values(started.root), changed)
    assert _prod_run_values(started.root).read_text(encoding="utf-8").endswith(promoted)
    assert "Edited by hand" not in repr(project.check())
    # As step 1's cell of the promote notebook runs it again.
    project.promote(["mart_dev.job_teams_mart", "mart_dev.team_log_mart"])
    assert _prod_run_values(started.root).read_text(encoding="utf-8").endswith(changed)
    assert list((started.root / "admin" / "removed").glob("*-run_values.py"))


# Three simple scripts that read none of each other's tables (Toolbox 8.5, ticket 05), each
# converted as a batch of its own, by its file's name.
UNRELATED_SCRIPTS = {
    "team_fails": ONE_SCRIPT,
    "job_counts": """CREATE TABLE IF NOT EXISTS mart.job_counts (job_id BIGINT, runs BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.job_counts PARTITION (dt)
SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r GROUP BY r.job_id, r.dt;
""",
    "failed_counts": """CREATE TABLE IF NOT EXISTS mart.failed_counts
(job_id BIGINT, fails BIGINT) PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.failed_counts PARTITION (dt)
SELECT r.job_id, COUNT(*) AS fails, r.dt FROM ops.job_runs r WHERE r.status = 'FAILED'
GROUP BY r.job_id, r.dt;
""",
}


def test_convert_three_unrelated_scripts_each_its_own_batch(started: Started) -> None:
    journey = started.journey("convert")
    for name, script in UNRELATED_SCRIPTS.items():
        started.warehouse.execute(script)
        journey.save_by_hand(journey.folder / f"{name}.hql", script)
    journey.type_names(EACH_SCRIPT_ITS_OWN_BATCH=True, DATABASE="ops",
                       DECISIONS=HISTORY_FOR_ALL)
    said = journey.run_workflow()
    # Each converted, in name order, then each run to the end: with each location placed under
    # DEV's root (ticket 09) and each Key proposed from its query, the one Decision left is
    # each table's kind (Toolbox 8.10, ticket 04), which nothing is proposed for: convert's
    # report prints it to paste, and the decisions cell, typed once, answers it for every batch.
    for name in sorted(UNRELATED_SCRIPTS):
        assert f"convert, {name}: 1. Convert the scripts" in said
    assert "Still open" not in said and "Stopped" not in said
    finished = started.root / "admin" / "workflows" / "convert" / "finished"
    for name in UNRELATED_SCRIPTS:
        assert f"    {name}: finished, every step done" in said
        assert (finished / name).is_dir(), f"batch {name} isn't finished"
    tables = []
    for name in sorted(UNRELATED_SCRIPTS):
        tables += project.batch_tables(name)
    assert tables == ["mart_dev.failed_counts_mart", "mart_dev.job_counts_mart",
                      "mart_dev.team_fails_mart"]
    for table, original in zip(tables, ["mart.failed_counts", "mart.job_counts",
                                        "mart.team_fails"], strict=True):
        assert _sorted_rows(started.warehouse, table) == _sorted_rows(started.warehouse,
                                                                      original)


def test_promote_left_empty_finishes_a_promotion_its_cell_began(started: Started) -> None:
    # Toolbox 8.5, ticket 03: a promotion begun step by step, TABLES left [], is one check()
    # names and the run cells finish.
    tables = _convert(started, ONE_SCRIPT, {"mart_dev.team_fails_mart": ["team", "dt"]})
    journey = started.journey("promote")
    journey.run_to(0)
    project.promote(tables)  # as step 1's cell runs, its TABLES typed in the call
    checked = repr(project.check())
    assert "admin/workflows/promote/promote.ipynb: 4. Create each table in prod" in checked
    said = journey.run_workflow()
    assert ("    mart_dev.team_fails_mart: promoted, and not finished: its next step is "
            "4. Create each table in prod") in said
    assert "promote: every step is done." in said
    _check_promoted(started, tables)


def test_promote_left_empty_promotes_a_table_changed_in_dev_again(started: Started) -> None:
    tables = _convert(started, ONE_SCRIPT, {"mart_dev.team_fails_mart": ["team", "dt"]})
    journey = started.journey("promote")
    assert "promote: every step is done." in journey.run_workflow()
    reference = _reference(started.root, tables[0])
    # A change to the dev table, made where its code is, as the user makes it.
    reference.write_text(reference.read_text(encoding="utf-8").replace(
        "TODO: say in one line what one row is.", "One row per team and day."),
        encoding="utf-8")
    said = journey.run_workflow()
    assert "    mart_dev.team_fails_mart: changed in dev since it was promoted" in said
    assert "Promoted mart_dev.team_fails_mart to team_prod.team_fails_mart" in said
    prod = _reference(started.root, "team_prod.team_fails_mart").read_text(encoding="utf-8")
    assert "One row per team and day." in prod
    # Its prod rows are written again, by its new code; its Seed, a copy of its original's
    # month, was sent once, before the first (Toolbox 8.10, ticket 05).
    writes = [hive for hive in started.warehouse.executed
              if "INSERT OVERWRITE TABLE team_prod.team_fails_mart" in hive]
    assert len(writes) == 3
    assert len([hive for hive in writes if "SELECT * FROM mart.team_fails" in hive]) == 1
    assert "nothing to promote" in repr(project.run_workflow("promote"))


# --- new_table, then change_a_saved_table -----------------------------------------------------


def test_new_table_then_change_it(started: Started) -> None:
    table = "mart_dev.daily_runs"
    _run_references(started, "ops.job_runs", ["run_id"])
    journey = started.journey("new_table")
    journey.type_names(TABLES=[table])
    journey.run_to(1)
    journey.make_by_hand("fill in the logic's <...>", _edit_notebook,
                         _notebook(started.root, table), _fill_daily_runs_logic, "# logic")
    journey.run_to(4)
    # Toolbox 8.10, ticket 04: the Template's write fills dt from its rows' own values, so
    # nothing is proposed for its kind, which the decisions cell answers, as convert's does.
    assert (f"{table}: kind: Rebuilt or History table, nothing proposed, as its INSERT "
            "OVERWRITE fills dt") in repr(project.check())
    journey.paste_decisions({table: {"kind": "history"}})
    journey.run_to()
    assert _kind_of(started.root, table) == "history"
    written = _reference(started.root, table).read_text(encoding="utf-8")
    assert '    key=["job_id", "dt"],  # proposed' in written
    _check_each_placed(started.root, [table])
    written = started.warehouse.rows_of(table)
    assert sorted(written.columns) == ["dt", "job_id", "runs"]
    assert len(written) > 0

    change = started.journey("change_a_saved_table")
    change.type_names(TABLE=table)
    change.make_by_hand("write step 1's change", _edit_notebook, change.notebook,
                        _drop_one_partition, "admin.drop_partitions")
    change.run_to()
    days = set(started.warehouse.rows_of(table)["dt"])
    assert "2026-09-24" not in days
    assert "2026-09-23" in days
    sent = (started.root / "admin" / "sent.csv").read_text(encoding="utf-8")
    assert [row[1:3] for row in csv.reader(sent.splitlines())][-1] == ["admin", table]


def test_new_table_then_change_it_through_the_runner(started: Started) -> None:
    table = "mart_dev.daily_runs"
    _run_references_through_the_runner(started, "ops.job_runs", ["run_id"])
    journey = started.journey("new_table")
    journey.type_names(TABLES=[table])
    assert "2. Write each table's logic" in journey.run_workflow()
    journey.make_by_hand("fill in the logic's <...>", _edit_notebook,
                         _notebook(started.root, table), _fill_daily_runs_logic, "# logic")
    # Toolbox 8.10, ticket 04: the runner waits on its kind, which nothing is proposed for.
    said = journey.run_workflow()
    assert "4. Answer each table's open Decisions" in said
    journey.paste_decisions({table: {"kind": "history"}}, printed=said)
    sent = list(started.warehouse.executed)
    assert "would read: SELECT" in journey.run_workflow(dry_run=True)
    assert started.warehouse.executed == sent, "a dry run sent something"
    assert "new_table: every step is done." in journey.run_workflow()
    assert len(started.warehouse.rows_of(table)) > 0

    change = started.journey("change_a_saved_table")
    change.type_names(TABLE=table)
    change.make_by_hand("write step 1's change", _edit_notebook, change.notebook,
                        _drop_one_partition, "admin.drop_partitions")
    change.run_to(1)  # the change, which only the notebook holds, passed as change=change
    sent = list(started.warehouse.executed)
    assert "DROP" in change.run_workflow(dry_run=True)
    assert started.warehouse.executed == sent, "a dry run sent something"
    # It stops at the check of the change's Hive: step 3's cell, yours, sends it.
    stopped = change.run_workflow()
    assert "Stopped: read what it printed" in stopped and "Check first" in stopped
    assert started.warehouse.executed == sent, "the runner sent the change"
    change.run_to(3)
    assert "change_a_saved_table: every step is done." in change.run_workflow()
    assert "2026-09-24" not in set(started.warehouse.rows_of(table)["dt"])


def write_daily_runs(started: Started, table: str) -> None:
    """The Template's table made, its logic filled in, its kind answered, created and written
    in dev, as test_new_table_then_change_it does, to change it after."""
    _run_references(started, "ops.job_runs", ["run_id"])
    journey = started.journey("new_table")
    journey.type_names(TABLES=[table])
    journey.run_to(1)
    journey.make_by_hand("fill in the logic's <...>", _edit_notebook,
                         _notebook(started.root, table), _fill_daily_runs_logic, "# logic")
    journey.run_to(4)
    journey.paste_decisions({table: {"kind": "history"}})
    journey.run_to()
    assert len(started.warehouse.rows_of(table)) > 0


def _write_the_change(line: str) -> Callable[[str], str]:
    """An edit that writes `line` in place of step 1's change line, as the user does."""
    return lambda text: text.replace("change = admin.drop_partitions(table, where=...)", line)


DROP_THE_DAY = "ALTER TABLE {TABLE} DROP IF EXISTS PARTITION (dt = '2026-09-24')"
KEEP_A_NOTE = "ALTER TABLE {TABLE} SET TBLPROPERTIES ('comment' = 'changed by hand')"


def test_new_table_then_change_it_with_an_unchecked_alter(started: Started) -> None:
    """Toolbox 8.11, ticket 05: the Workflow finishes on `change = unchecked_hive(...)`, where
    no admin function does the job, each cell run in turn."""
    table = "mart_dev.daily_runs"
    write_daily_runs(started, table)
    change = started.journey("change_a_saved_table")
    change.type_names(TABLE=table)
    change.make_by_hand("write step 1's change", _edit_notebook, change.notebook,
                        _write_the_change(f'change = unchecked_hive(f"{DROP_THE_DAY}")'),
                        "admin.drop_partitions")
    with pytest.warns(UserWarning, match="This Unchecked statement alters a table"):
        change.run_to()
    assert "2026-09-24" not in set(started.warehouse.rows_of(table)["dt"])
    assert started.warehouse.executed[-1] == DROP_THE_DAY.format(TABLE=table)
    sent = (started.root / "admin" / "sent.csv").read_text(encoding="utf-8")
    assert [row[1:3] for row in csv.reader(sent.splitlines())][-1] == ["unchecked", table]
    assert "change_a_saved_table: every step is done." in change.run_workflow()


def test_new_table_then_change_it_with_an_unchecked_alter_through_the_runner(
        started: Started) -> None:
    table = "mart_dev.daily_runs"
    write_daily_runs(started, table)
    change = started.journey("change_a_saved_table")
    change.type_names(TABLE=table)
    change.make_by_hand("write step 1's change", _edit_notebook, change.notebook,
                        _write_the_change(f'change = unchecked_hive(f"{DROP_THE_DAY}")'),
                        "admin.drop_partitions")
    with pytest.warns(UserWarning, match="This Unchecked statement alters a table"):
        change.run_to(1)
    sent = list(started.warehouse.executed)
    dry = change.run_workflow(dry_run=True)
    assert "DROP IF EXISTS PARTITION" in dry
    assert started.warehouse.executed == sent, "a dry run sent something"
    # An Unchecked statement names no check to read, but the runner still stops at step 2,
    # for the user to read its Hive: step 3's cell, theirs, sends it.
    stopped = change.run_workflow()
    assert "Stopped: read what it printed" in stopped
    assert "-- Unchecked statement, written by hand" in stopped
    assert started.warehouse.executed == sent, "the runner sent the change"
    change.run_to(3)
    assert "change_a_saved_table: every step is done." in change.run_workflow()
    assert "2026-09-24" not in set(started.warehouse.rows_of(table)["dt"])


def test_new_table_then_change_it_with_a_list_of_steps_each_sent_in_turn(
        started: Started) -> None:
    table = "mart_dev.daily_runs"
    write_daily_runs(started, table)
    change = started.journey("change_a_saved_table")
    change.type_names(TABLE=table)
    steps = (f'change = [unchecked_hive(f"{KEEP_A_NOTE}"),\n'
             f'          unchecked_hive(f"{DROP_THE_DAY}")]')
    change.make_by_hand("write step 1's change", _edit_notebook, change.notebook,
                        _write_the_change(steps), "admin.drop_partitions")
    with pytest.warns(UserWarning, match="This Unchecked statement alters a table"):
        change.run_to(1)
    sent = list(started.warehouse.executed)
    stopped = change.run_workflow()
    assert "-- 1 of 2: change[0]" in stopped and "-- 2 of 2: change[1]" in stopped
    assert started.warehouse.executed == sent
    change.run_to(3)
    assert started.warehouse.executed[len(sent):] == [KEEP_A_NOTE.format(TABLE=table),
                                                      DROP_THE_DAY.format(TABLE=table)]
    assert "2026-09-24" not in set(started.warehouse.rows_of(table)["dt"])
    assert "change_a_saved_table: every step is done." in change.run_workflow()


def test_new_table_then_move_it_to_its_own_folder_each_step_sent_in_turn(
        started: Started) -> None:
    """The move, a list of steps, checked between its halves as the notebook says: step 1's
    cell is written again with admin.check_the_copy, and steps 2 and 3 run again."""
    table = "mart_dev.daily_runs"
    write_daily_runs(started, table)
    change = started.journey("change_a_saved_table")
    change.type_names(TABLE=table)
    change.make_by_hand("write step 1's change", _edit_notebook, change.notebook,
                        _write_the_change("change = admin.move_to_own_folder(table, "
                                          "query=query)"), "admin.drop_partitions")
    # As if its files sat in a folder shared with other tables, which is what a move is for:
    # the warehouse says so, and the folder the copy is made in is no longer taken.
    started.warehouse.tables[table].table._location = "/data/shared/tables"
    change.run_to(1)
    toolbox_module("tables")._FOLDERS[table] = "/data/shared/tables"
    change.run_to(2)
    shown = change.run_workflow()
    assert "-- 1 of 2: change[0]" in shown and "-- 2 of 2: change[1]" in shown
    # The copy needs the Session setting, which step 2's Hive says and the user sends first.
    change.took("ran", "the Session setting's cell")
    notebook_runner.run_cell('run_execute(hive_settings("dynamic_partitions"), execute)',
                             change.scope)
    change.run_to(3)
    copied = f"{table}_moving"
    assert any(hive.startswith(f"CREATE EXTERNAL TABLE IF NOT EXISTS {copied}")
               for hive in started.warehouse.executed)
    assert len(started.warehouse.rows_of(copied)) == len(started.warehouse.rows_of(table))
    assert table in started.warehouse.tables, "nothing is dropped before its check"
    # The check between the halves: step 1 again with admin.check_the_copy, then 2 and 3.
    # (The stand-in makes the copy in this Python, so its folder is taken here; at work it
    # is the warehouse's.)
    toolbox_module("tables")._FOLDERS.pop(copied)
    _edit_notebook(change.notebook,
                   lambda text: text.replace("admin.move_to_own_folder(table, query=query)",
                                             "admin.check_the_copy(table, query=query)"),
                   "admin.move_to_own_folder(table, query=query)")
    change.run_to(3, again=(1, 2, 3))
    assert any(hive.startswith(f"DROP TABLE IF EXISTS {table}")
               for hive in started.warehouse.executed)
    assert "change_a_saved_table: every step is done." in change.run_workflow()


def test_new_table_answered_a_new_rows_write_adds_nothing_written_again(
        started: Started) -> None:
    # Toolbox 8.10, ticket 12: the Template's write fills dt from its rows, replacing each
    # Partition they land in, as its WRITE proposes; answered "new_rows", write() is a New-rows
    # write, and a second write of the same rows adds none.
    table = "mart_dev.daily_runs"
    _run_references(started, "ops.job_runs", ["run_id"])
    journey = started.journey("new_table")
    journey.type_names(TABLES=[table])
    journey.run_to(1)
    journey.make_by_hand("fill in the logic's <...>", _edit_notebook,
                         _notebook(started.root, table), _fill_daily_runs_logic, "# logic")
    journey.run_to(4)
    assert ('WRITE = "replace_partition"  # proposed replace_partition: its INSERT OVERWRITE '
            "replaces each Partition it writes, keeping the others") in repr(project.check())
    journey.paste_decisions({table: {"kind": "history"}})
    journey.run_to()
    written = len(started.warehouse.rows_of(table))
    assert written > 0
    # Answered again, steps 5 and 7 run again: the answer is written into write(), which
    # adds only the rows the table doesn't hold, none of them.
    journey.type_names(DECISIONS={table: {"write": "new_rows"}})
    journey.run_to(7, again=(5, 7))
    logic = notebooks.read_cells(_notebook(started.root, table))
    assert "INSERT_INTO(daily_runs, only_new_rows=True)" in repr(logic)
    assert "LEFT JOIN" in started.warehouse.executed[-1]
    assert len(started.warehouse.rows_of(table)) == written


JOB_COUNTS = ("SELECT r.job_id, COUNT(*) AS runs FROM ops.job_runs r "
              "WHERE r.status = 'FAILED' GROUP BY r.job_id")


def test_new_table_from_a_query_then_promote_it(started: Started) -> None:
    """A query typed into new_table's names cell becomes a dev table, compared with its query
    and promoted, with no hand edit but its Decisions; the table it reads, which has no Table
    reference, gets one on the way (Toolbox 8.10, ticket 02)."""
    table = "mart_dev.job_counts"
    journey = started.journey("new_table", by_hand=False)
    # Toolbox 8.10, ticket 04: a query alone is written whole by each write, so a Rebuilt
    # table is proposed for it, accepted in the decisions cell.
    journey.type_names(TABLES=[table], QUERIES={"job_counts": JOB_COUNTS},
                       DECISIONS={"all_tables": {"kind": "proposed"}})
    sent = list(started.warehouse.executed)
    # A dry run shows the DESCRIBE of the reference it would add, and writes nothing (ticket
    # 02's story 13), so the steps after it, which read what it writes, are only named.
    dry_run = journey.run_workflow(dry_run=True)
    assert "would send: DESCRIBE ops.job_runs" in dry_run
    assert started.warehouse.executed == sent, "a dry run sent something"
    assert not (started.root / "references" / "ops__job_runs.py").exists()
    assert not (started.root / "tables" / "mart_dev__job_counts").exists()
    said = journey.run_workflow()
    assert ("Added references/ops__job_runs.py: ops.job_runs had no Table reference, so it "
            "was written from its DESCRIBE.") in said
    assert "new_table: every step is done." in said
    _check_made_from_its_query(started, table)
    _promote_through_the_runner(started, [table])


def test_new_table_from_a_query_cell_by_cell(started: Started) -> None:
    """The same, each step's cell run in turn, as the notebook reads top to bottom."""
    table = "mart_dev.job_counts"
    journey = started.journey("new_table", by_hand=False)
    journey.type_names(TABLES=[table], QUERIES={"job_counts": JOB_COUNTS},
                       DECISIONS={"all_tables": {"kind": "proposed"}})
    journey.run_to()
    _check_made_from_its_query(started, table)
    compared = started.root / "tables" / _stem(table) / "conversion" / "compare.md"
    assert "Passed: " in compared.read_text(encoding="utf-8")


def _check_made_from_its_query(started: Started, table: str) -> None:
    """new_table's end goal from a query: the table written with its query's rows, its Key
    proposed, and the Table reference of ops.job_runs, which it reads, added, its own Key
    proposed, and in the Reference sheet."""
    written = _reference(started.root, table).read_text(encoding="utf-8")
    assert '    key=["job_id"],  # proposed' in written
    assert _kind_of(started.root, table) == "rebuilt"
    read = _reference(started.root, "ops.job_runs").read_text(encoding="utf-8")
    assert '    key=None,  # TODO: proposed ["run_id"], checked' in read
    sheet = (started.root / "references" / "reference_sheet.csv").read_text(encoding="utf-8")
    assert "ops.job_runs,run_id," in sheet
    assert _sorted_rows(started.warehouse, table) == sorted(
        started.warehouse.query(JOB_COUNTS).astype(str).values.tolist())


def _fill_daily_runs_logic(text: str) -> str:
    for placeholder, value in (
            ("<SOURCE_NAME>", "ops__job_runs"), ("<SOURCE_TABLE>", "job_runs"),
            ("<READS>", 'between(job_runs.dt, "2026-09-23", "2026-09-24")'),
            ("<GROUP_COLUMN>", "job_id"), ("<COUNT_NAME>", '"runs"'),
            ("<PARTITION_COLUMN>", "dt")):
        text = text.replace(placeholder, value)
    return text.replace("create_table, equals,", "between, create_table, equals,", 1)


def _drop_one_partition(text: str) -> str:
    return text.replace(
        "change = admin.drop_partitions(table, where=...)",
        "from sqlglot_composer import equals\n"
        "change = admin.drop_partitions(table, where=equals(table.dt, '2026-09-24'))")


# --- The Seed widened: a History table usable from its first day (Toolbox 8.10, ticket 05) ---

# A daily load that reads only a source table, one Partition a day: its team's job has run it
# each day ops.job_events holds, 2026-09-11 to 2026-09-24.
DAILY_EVENTS_LOAD = """\
CREATE TABLE IF NOT EXISTS mart.daily_events (job_id BIGINT, events BIGINT)
PARTITIONED BY (dt STRING);
INSERT OVERWRITE TABLE mart.daily_events PARTITION (dt = '<DAY>')
SELECT e.job_id, COUNT(*) AS events FROM ops.job_events e WHERE e.dt = '<DAY>'
GROUP BY e.job_id;
"""
EVENT_DAYS = [f"2026-09-{day}" for day in range(11, 25)]
DAILY_EVENTS = "mart_dev.daily_events_mart"


def _daily_load(started: Started) -> Journey:
    """The daily load's original written for each of its days, as its team's job wrote it, and
    the script saved beside the convert notebook, as of its last day."""
    for day in EVENT_DAYS:
        started.warehouse.execute(DAILY_EVENTS_LOAD.replace("<DAY>", day))
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "weekly.hql",
                         DAILY_EVENTS_LOAD.replace("<DAY>", "2026-09-24"))
    return journey


def _seeds_sent(warehouse: Warehouse, table: str) -> list[str]:
    """Each Seed copied into `table` the warehouse was sent: a SELECT * of another table."""
    return [hive for hive in warehouse.executed
            if hive.startswith(f"INSERT OVERWRITE TABLE {table} ") and "SELECT * FROM" in hive]


def test_convert_a_daily_load_seeds_its_month_from_its_original(started: Started) -> None:
    journey = _daily_load(started)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops")
    journey.run_to(1)
    written = _reference(started.root, DAILY_EVENTS).read_text(encoding="utf-8")
    assert 'SEED = {"months": 1}  # proposed: dt holds dates in mart.daily_events\n' in written
    # Its write doesn't read itself, and it is still a History table: its kind is proposed,
    # accepted as pasted, and its SEED is proposed already.
    journey.paste_decisions({})
    journey.run_to()
    _check_converted(started, [DAILY_EVENTS], {DAILY_EVENTS: ["job_id", "dt"]})
    assert _seeds_sent(started.warehouse, DAILY_EVENTS) == [
        f"INSERT OVERWRITE TABLE {DAILY_EVENTS} PARTITION (dt) SELECT * FROM mart.daily_events "
        "WHERE dt >= '2026-08-24' AND dt <= '2026-09-24'"]
    rows = started.warehouse.rows_of(DAILY_EVENTS)
    assert sorted(set(rows["dt"])) == EVENT_DAYS
    assert _sorted_rows(started.warehouse, DAILY_EVENTS) == _sorted_rows(started.warehouse,
                                                                         "mart.daily_events")
    # The write step run again sends no Seed: the table holds Partitions now.
    journey.run_again(5)
    assert len(_seeds_sent(started.warehouse, DAILY_EVENTS)) == 1


def test_convert_a_daily_load_seeds_its_month_through_the_runner(started: Started) -> None:
    journey = _daily_load(started)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops",
                       DECISIONS={"all_tables": {"kind": "proposed"}})
    dry_run = journey.run_workflow(dry_run=True)
    assert ("would send: INSERT OVERWRITE TABLE mart_dev.daily_events_mart PARTITION (dt) "
            "SELECT * FROM mart.daily_events WHERE dt >= '2026-08-24'") in dry_run
    assert not _seeds_sent(started.warehouse, DAILY_EVENTS), "a dry run sent a Seed"
    said = journey.run_workflow()
    assert "convert, weekly: every step is done." in said
    # The days it holds, as loaded, a run of days written as one range.
    assert (f"Seeded {DAILY_EVENTS}: 14 Partitions loaded, dt from 2026-09-11 to 2026-09-24."
            in said)
    assert _sorted_rows(started.warehouse, DAILY_EVENTS) == _sorted_rows(started.warehouse,
                                                                         "mart.daily_events")


# A new table whose write targets yesterday, as Hive works it out: date_sub(current_date, 1).
NEW_DAILY_EVENTS = "mart_dev.new_daily_events"


def _fill_daily_events_logic(text: str, reads: str) -> str:
    """The Template's logic for a count of ops.job_events per job and day, reading the day
    `reads` picks."""
    for placeholder, value in (
            ("<SOURCE_NAME>", "ops__job_events"), ("<SOURCE_TABLE>", "job_events"),
            ("<READS>", reads), ("<GROUP_COLUMN>", "job_id"), ("<COUNT_NAME>", '"events"'),
            ("<PARTITION_COLUMN>", "dt")):
        text = text.replace(placeholder, value)
    # Its day is in Hive's own text, so the read says it has checked that it filters dt.
    text = text.replace("FROM(job_events)", "FROM(job_events, reads_all_partitions=True)")
    return text.replace("create_table, equals,",
                        "create_table, equals, run_value, unchecked_condition,", 1)


def _fill_with_yesterday_in_hive(text: str) -> str:
    """The logic reading yesterday as Hive works it out, date_sub(current_date, 1)."""
    return _fill_daily_events_logic(
        text, 'unchecked_condition("{dt} = date_sub(current_date, 1)", dt=job_events.dt)')


def _fill_with_yesterday_as_a_run_value(text: str) -> str:
    """The logic reading yesterday as the user's Run value works it out, from today()."""
    text = text.replace("from references.<SOURCE_NAME> import <SOURCE_TABLE>",
                        "from references.<SOURCE_NAME> import <SOURCE_TABLE>\n"
                        "from building_blocks.run_values import yesterday", 1)
    return _fill_daily_events_logic(text, "equals(job_events.dt, run_value(yesterday))")


# The same day as a Run value of the user's, which today() starts from.
YESTERDAY_RUN_VALUE = '''"""Run values: what a table reads, worked out each time it is
written."""

import datetime

from sqlglot_composer import today


def yesterday() -> datetime.date:
    """The day before today."""
    return today() - datetime.timedelta(days=1)
'''


def _events_of(warehouse: Warehouse, day: str) -> list[list[str]]:
    """What the new table's write gives for one day: each job's events, read from the source."""
    return sorted(warehouse.query(
        f"SELECT e.job_id, COUNT(*) AS events, e.dt FROM ops.job_events e "
        f"WHERE e.dt = '{day}' GROUP BY e.job_id, e.dt").astype(str).values.tolist())


def _check_each_day_written(warehouse: Warehouse, table: str, days: list[str]) -> None:
    """Each Partition of `table` holds the rows its write gives as of the day after, for each
    of `days`, and no other."""
    rows = warehouse.rows_of(table)
    assert sorted(set(rows["dt"])) == days
    for day in days:
        held = rows[rows["dt"] == day][["job_id", "events", "dt"]]
        assert sorted(held.astype(str).values.tolist()) == _events_of(warehouse, day), day


def _source_missing_a_day_and_failing_on_another(started: Started) -> None:
    """ops.job_events with no rows on 2026-09-15, and a warehouse that refuses the run that
    writes 2026-09-20, as of 2026-09-21, as if a file of its source were unreadable."""
    events = started.warehouse.tables["ops.job_events"]
    events.rows = [row for row in events.rows if row[-1] != "2026-09-15"]
    sent = started.warehouse.execute

    def refusing_one_day(hive: str) -> None:
        if hive.startswith("INSERT") and "'2026-09-21'" in hive:
            raise ValueError("Error while compiling statement: FAILED: a file of "
                             "ops.job_events dt=2026-09-20 can't be read")
        sent(hive)

    started.monkeypatch.setattr(started.warehouse, "execute", refusing_one_day)


def test_new_table_runs_its_write_as_of_each_past_day(started: Started,
                                                      capsys: pytest.CaptureFixture[str]
                                                      ) -> None:
    _run_references(started, "ops.job_events", ["event_id"])
    _source_missing_a_day_and_failing_on_another(started)
    journey = started.journey("new_table")
    journey.type_names(TABLES=[NEW_DAILY_EVENTS])
    journey.run_to(1)
    journey.make_by_hand("fill in the logic's <...>", _edit_notebook,
                         _notebook(started.root, NEW_DAILY_EVENTS),
                         _fill_with_yesterday_in_hive, "# logic")
    journey.run_to(4)
    written = _reference(started.root, NEW_DAILY_EVENTS).read_text(encoding="utf-8")
    assert 'SEED = {"months": 1}  # proposed: dt holds dates in ops.job_events\n' in written
    journey.paste_decisions({NEW_DAILY_EVENTS: {"kind": "history"}})
    capsys.readouterr()
    journey.run_to()
    printed = capsys.readouterr().out
    # A month back from ops.job_events' newest day, 2026-09-24, each run as of the day after,
    # but the run as of today, 2026-09-25, which is the table's first write: the Seed leaves
    # 2026-09-24 to it, so no day is written twice (the beginner reader's stop 17). The
    # stand-in warehouse reads CURRENT_DATE as this computer's own today, so here the first
    # write adds no row of these days.
    loaded = [day for day in EVENT_DAYS
              if day not in ("2026-09-15", "2026-09-20", "2026-09-24")]
    _check_each_day_written(started.warehouse, NEW_DAILY_EVENTS, loaded)
    assert (f"{NEW_DAILY_EVENTS}: its Seed, its write run as of each past day, oldest first, "
            "dt from 2026-08-24 to 2026-09-23, each run as of the day after:") in printed
    # Each day loaded is listed, each run of days in a row as one range.
    assert (f"Seeded {NEW_DAILY_EVENTS}: 11 days loaded of 31, dt from 2026-09-11 to "
            "2026-09-14, from 2026-09-16 to 2026-09-19 and from 2026-09-21 to 2026-09-23."
            in printed)
    assert ("  dt = 2026-09-20: not loaded: Error while compiling statement: FAILED: a file of "
            "ops.job_events dt=2026-09-20 can't be read") in printed
    assert "  dt = 2026-09-15: no rows, its empty Partition kept" in printed
    assert "  dt from 2026-08-24 to 2026-09-10: no rows, each empty Partition kept" in printed
    assert "  dt = 2026-08-24: no rows" not in printed
    # Each run was the write's own Hive, its today alone written in, date_sub as the Toolbox
    # writes it.
    runs = [hive for hive in started.warehouse.executed
            if hive.startswith(f"INSERT OVERWRITE TABLE {NEW_DAILY_EVENTS}")]
    assert "DATE_ADD('2026-09-24', 1 * -1)" in runs[-2]
    assert "DATE_ADD(CURRENT_DATE, 1 * -1)" in runs[-1]
    assert not any("'2026-09-25'" in run for run in runs), "the Seed ran as of today"
    # The step run again sends no Seed.
    sent = len(runs)
    journey.run_again(7)
    assert f"{NEW_DAILY_EVENTS}: no Seed: it holds rows already" in capsys.readouterr().out
    assert len([hive for hive in started.warehouse.executed
                if hive.startswith(f"INSERT OVERWRITE TABLE {NEW_DAILY_EVENTS}")]) == sent + 1
    # Promoted, its prod copy has no Original: it copies its dev copy's Partitions, a month
    # back from the newest its dev copy holds, 2026-09-23 here.
    prod = _promote(started, [NEW_DAILY_EVENTS])[0]
    assert _seeds_sent(started.warehouse, prod) == [
        f"INSERT OVERWRITE TABLE {prod} PARTITION (dt) SELECT * FROM {NEW_DAILY_EVENTS} "
        "WHERE dt >= '2026-08-23' AND dt <= '2026-09-23'"]


def test_new_table_runs_its_write_as_of_each_past_day_through_the_runner(
        started: Started) -> None:
    _run_references_through_the_runner(started, "ops.job_events", ["event_id"])
    journey = started.journey("new_table")
    journey.save_by_hand(started.root / "building_blocks" / "run_values.py",
                         YESTERDAY_RUN_VALUE)
    journey.type_names(TABLES=[NEW_DAILY_EVENTS])
    assert "2. Write each table's logic" in journey.run_workflow()
    journey.make_by_hand("fill in the logic's <...>", _edit_notebook,
                         _notebook(started.root, NEW_DAILY_EVENTS),
                         _fill_with_yesterday_as_a_run_value, "# logic")
    said = journey.run_workflow()
    assert "4. Answer each table's open Decisions" in said
    journey.paste_decisions({NEW_DAILY_EVENTS: {"kind": "history"}}, printed=said)
    sent = list(started.warehouse.executed)
    dry_run = journey.run_workflow(dry_run=True)
    assert started.warehouse.executed == sent, "a dry run sent something"
    assert f"would send: INSERT OVERWRITE TABLE {NEW_DAILY_EVENTS}" in dry_run
    said = journey.run_workflow()
    assert "new_table: every step is done." in said
    assert (f"Seeded {NEW_DAILY_EVENTS}: 13 days loaded of 31, dt from 2026-09-11 to "
            "2026-09-23." in said)
    _check_each_day_written(started.warehouse, NEW_DAILY_EVENTS, EVENT_DAYS)
    # Promoted, prod's Partitions are dev's.
    prod = _promote_through_the_runner(started, [NEW_DAILY_EVENTS])[0]
    assert sorted(set(started.warehouse.rows_of(prod)["dt"])) == EVENT_DAYS


# --- check_project warns while a History table lacks its Seed's days (8.10, ticket 06) -------


def _check_project(started: Started) -> str:
    """admin/check_project.ipynb run top to bottom, its connect(...) filled in: what its
    check() cell printed."""
    notebook = started.root / "admin" / "check_project.ipynb"
    printed = _run_cells(started, notebook, [1, 2, 3])
    assert "project.check(query=query)" in notebook_runner.code_cells(notebook)[2]
    return printed


def _missing_days_warnings(said: str) -> list[str]:
    """Each Warning check() gave of a table lacking days its Seed loads, on one line."""
    return [line for line in said.split("\n")
            if line.startswith("Warning: ") and "days its Seed loads" in line]


def _seeded_daily_events(started: Started) -> None:
    """The daily load converted to its end, its Seed a copy of the 14 days its Original holds,
    2026-09-11 to 2026-09-24, within the month up to its newest."""
    journey = _daily_load(started)
    journey.type_names(NAME="weekly", FILES=["weekly.hql"], DATABASE="ops",
                       DECISIONS={"all_tables": {"kind": "proposed"}})
    assert "convert, weekly: every step is done." in journey.run_workflow()
    assert sorted(set(started.warehouse.rows_of(DAILY_EVENTS)["dt"])) == EVENT_DAYS


def _drop_days(started: Started, table: str, days: list[str]) -> None:
    for day in days:
        started.warehouse.execute(f"ALTER TABLE {table} DROP PARTITION (dt = '{day}')")


def test_check_project_warns_of_the_days_a_seeded_table_lacks(started: Started) -> None:
    _seeded_daily_events(started)
    # Whole, it gives no Warning.
    assert not _missing_days_warnings(repr(project.check(query=started.warehouse.query)))
    _drop_days(started, DAILY_EVENTS, ["2026-09-13", "2026-09-20"])
    assert _missing_days_warnings(repr(project.check(query=started.warehouse.query))) == [
        f"Warning: {DAILY_EVENTS} lacks 2 of the 14 days its Seed loads: 2026-09-13 and "
        "2026-09-20. That stops nothing, but what reads it finds no rows for those days "
        "until each is written."]
    # Without your query, check() reads nothing of the warehouse, and says nothing of them.
    assert not _missing_days_warnings(repr(project.check()))


def test_check_project_counts_an_empty_day_as_missing(started: Started) -> None:
    _seeded_daily_events(started)
    _drop_days(started, DAILY_EVENTS, ["2026-09-15"])
    # Hive keeps a Partition a write gave no rows: SHOW PARTITIONS still lists it.
    asked = started.warehouse.query

    def listing_an_empty_day(hive: str) -> pd.DataFrame:
        found = asked(hive)
        if hive == f"SHOW PARTITIONS {DAILY_EVENTS}":
            found = pd.DataFrame({"partition": sorted([*found["partition"], "dt=2026-09-15"])})
        return found

    assert _missing_days_warnings(repr(project.check(query=listing_an_empty_day))) == [
        f"Warning: {DAILY_EVENTS} lacks 1 of the 14 days its Seed loads: 2026-09-15 (no rows)."
        " That stops nothing, but what reads it finds no rows for those days until each is "
        "written."]


def test_check_project_reads_every_seed_limit_alike(started: Started) -> None:
    _seeded_daily_events(started)
    _drop_days(started, DAILY_EVENTS, ["2026-09-12", "2026-09-21"])
    # A value: that day or later; a day dropped before it is no day its Seed loads.
    project.write_decisions({DAILY_EVENTS: {"seed": {"dt": "2026-09-20"}}})
    assert _missing_days_warnings(repr(project.check(query=started.warehouse.query))) == [
        f"Warning: {DAILY_EVENTS} lacks 1 of the 5 days its Seed loads: 2026-09-21. That stops"
        " nothing, but what reads it finds no rows for those days until each is written."]
    project.write_decisions({DAILY_EVENTS: {"seed": {"dt": {"from": "2026-09-11",
                                                            "to": "2026-09-13"}}}})
    assert "lacks 1 of the 3 days its Seed loads: 2026-09-12." in repr(
        project.check(query=started.warehouse.query))
    project.write_decisions({DAILY_EVENTS: {"seed": {"dt": ["2026-09-11", "2026-09-24"]}}})
    assert not _missing_days_warnings(repr(project.check(query=started.warehouse.query)))


def test_check_project_gives_a_rebuilt_table_no_warning(started: Started) -> None:
    _seeded_daily_events(started)
    project.write_decisions({DAILY_EVENTS: {"kind": "rebuilt"}})
    _drop_days(started, DAILY_EVENTS, ["2026-09-13", "2026-09-20"])
    assert not _missing_days_warnings(repr(project.check(query=started.warehouse.query)))


def test_check_project_says_when_its_query_cant_list_a_tables_partitions(
        started: Started) -> None:
    _seeded_daily_events(started)

    def not_connected(hive: str) -> pd.DataFrame:
        raise RuntimeError("\n  What happened:  No connection: call connect(...) first.\n"
                           "  Why it matters: ...")

    said = repr(project.check(query=not_connected))
    assert (f"Not checked for the days its Seed loads: {DAILY_EVENTS}, as your query couldn't "
            "read its Partitions. Your query said: No connection: call connect(...) first."
            ) in said


def test_check_project_passes_over_a_history_table_that_has_no_seed(
        started: Started, capsys: pytest.CaptureFixture[str]) -> None:
    # A History table with no Original whose write reads a day typed in has no Seed, since each
    # day's run would write the same rows: check() has no days to count for it, so it never
    # reads its Partitions, and never says it couldn't (the beginner reader's stop A).
    _run_references(started, "ops.job_events", ["event_id"])
    journey = started.journey("new_table")
    journey.type_names(TABLES=[NEW_DAILY_EVENTS])
    journey.run_to(1)
    journey.make_by_hand("fill in the logic's <...>", _edit_notebook,
                         _notebook(started.root, NEW_DAILY_EVENTS),
                         lambda text: _fill_daily_events_logic(
                             text, 'equals(job_events.dt, "2026-09-24")'), "# logic")
    journey.run_to(4)
    journey.paste_decisions({NEW_DAILY_EVENTS: {"kind": "history", "seed": {"months": 1}}})
    capsys.readouterr()
    journey.run_to()
    assert (f"{NEW_DAILY_EVENTS}: no Seed: its write reads no today"
            in capsys.readouterr().out)

    def not_connected(hive: str) -> pd.DataFrame:
        raise RuntimeError("\n  What happened:  No connection: call connect(...) first.\n"
                           "  Why it matters: ...")

    said = repr(project.check(query=not_connected))
    assert "Not checked for the days" not in said
    assert not _missing_days_warnings(said)


def test_check_project_warns_until_a_seeds_missing_days_are_written(started: Started) -> None:
    # The new table whose write targets yesterday, its Seed run as of each day of the month up
    # to ops.job_events' newest: the days before ops.job_events' first, 2026-09-15, which it
    # lacks, and 2026-09-20, which the warehouse refused, are missing.
    _run_references(started, "ops.job_events", ["event_id"])
    _source_missing_a_day_and_failing_on_another(started)
    journey = started.journey("new_table")
    journey.type_names(TABLES=[NEW_DAILY_EVENTS])
    journey.run_to(1)
    journey.make_by_hand("fill in the logic's <...>", _edit_notebook,
                         _notebook(started.root, NEW_DAILY_EVENTS),
                         _fill_with_yesterday_in_hive, "# logic")
    journey.run_to(4)
    journey.paste_decisions({NEW_DAILY_EVENTS: {"kind": "history"}})
    journey.run_to()
    assert _missing_days_warnings(_check_project(started)) == [
        f"Warning: {NEW_DAILY_EVENTS} lacks 20 of the 31 days its Seed loads: 2026-08-24, "
        "2026-08-25, 2026-08-26, 2026-08-27, 2026-08-28 and 15 more. That stops nothing, but "
        "what reads it finds no rows for those days until each is written."]
    # Each missing day written, as a load of the user's writes it, the Warning is gone.
    loaded = set(started.warehouse.rows_of(NEW_DAILY_EVENTS)["dt"])
    first = datetime.date(2026, 8, 24)
    for each in range(32):
        day = (first + datetime.timedelta(days=each)).isoformat()
        if day not in loaded:
            started.warehouse.execute(
                f"INSERT INTO TABLE {NEW_DAILY_EVENTS} PARTITION (dt = '{day}') "
                "SELECT j.job_id, 0 AS events FROM ops.jobs j")
    assert not _missing_days_warnings(_check_project(started))


# --- references -------------------------------------------------------------------------------


def test_references(started: Started) -> None:
    _run_references(started, "ops.job_events", ["event_id"])
    references = started.root / "references"
    written = (references / "ops__job_events.py").read_text(encoding="utf-8")
    assert 'key=["event_id"],' in written
    assert "job_events" in (references / "ops.py").read_text(encoding="utf-8")
    assert "ops.job_events" in (references / "reference_sheet.csv").read_text(encoding="utf-8")


def test_references_through_the_runner(started: Started) -> None:
    _run_references_through_the_runner(started, "ops.job_events", ["event_id"])
    written = (started.root / "references" / "ops__job_events.py").read_text(encoding="utf-8")
    assert 'key=["event_id"],' in written


def test_a_notebook_run_without_its_connect_line_refuses(started: Started) -> None:
    # Toolbox 8.6, ticket 01: a notebook whose line connect(...) is still as start() wrote it,
    # waiting for the user's connection, stops at its first call to the warehouse with the
    # refusal naming the line, not a traceback from a connection that is None.
    journey = started.journey("references")
    _edit_notebook(journey.notebook, lambda text: text.replace(CONNECTED, CONNECT_PLACEHOLDER),
                   CONNECTED)
    journey.type_names(TABLES=["ops.job_events"])
    # Step 1 stops at its first DESCRIBE, writing nothing, and says to fill in the line
    # (usability run W11, 2026-11-28: before, it named each table "DESCRIBE failed").
    with pytest.raises(RuntimeError) as refused:
        journey.run_to(1)
    said = " ".join(str(refused.value).split())
    assert ("wrote nothing: this notebook hasn't connected to the warehouse yet, so your query "
            "couldn't send DESCRIBE ops.job_events.") in said
    assert ("Delete the # and the space after it at the start of the line "
            "# connect(your_connection)") in said
    assert "NoneType" not in said and "AttributeError" not in said
    assert not (started.root / "references" / "ops__job_events.py").exists()
    # The same notebook, its Workflow run by its run cell, stops at the same step, saying so.
    stopped = journey.run_workflow()
    assert "references: 1. Write the Table references from DESCRIBE" in stopped
    assert "this notebook hasn't connected to the warehouse yet" in " ".join(stopped.split())
    assert "NoneType" not in stopped
    # Filled in and run again, from the top, it goes on.
    _edit_notebook(journey.notebook, lambda text: text.replace(CONNECT_PLACEHOLDER, CONNECTED),
                   CONNECT_PLACEHOLDER)
    journey.cells_run = 0
    journey.run_to(1)
    assert (started.root / "references" / "ops__job_events.py").is_file()


def test_references_of_many_tables_accept_every_proposed_key(started: Started) -> None:
    # Toolbox 8.5, tickets 07 and 08: each Key proposed from the rows and checked, accepted
    # for every table at once in what check() prints to paste.
    tables = ["ops.job_runs", "ops.job_owners"]
    journey = started.journey("references")
    journey.type_names(TABLES=tables)
    journey.run_to(1)
    journey.paste_decisions({})
    assert journey.scope["DECISIONS"] == {"all_tables": {"key": "proposed"}}
    journey.run_to()
    for table, key in zip(tables, ['["run_id"]', '["job_id", "dt"]'], strict=True):
        _check_no_todo_left(started, table, key)


def _run_references_through_the_runner(started: Started, table: str, key: list[str]) -> None:
    """The references Workflow read top to bottom: its names typed, run up to its Decisions,
    the Key it proposed pasted into the decisions cell, then the rest, after a dry run."""
    journey = started.journey("references")
    journey.type_names(TABLES=[table])
    assert "references: every step is done." not in journey.run_workflow()
    journey.paste_decisions({})
    sent = list(started.warehouse.executed)
    # It sends nothing through execute: a dry run takes it to its end goal.
    assert "references: each step left is shown above." in journey.run_workflow(dry_run=True)
    assert started.warehouse.executed == sent, "a dry run sent something"
    assert "references: every step is done." in journey.run_workflow()
    _check_no_todo_left(started, table, repr(key).replace("'", '"'))


def _run_references(started: Started, table: str, key: list[str]) -> None:
    """The references Workflow, from a table's name to its filled-in Table reference and the
    Reference sheet: the Key step 1 proposed and checked, pasted as check() prints it, with no
    check_key typed and no TODO line edited."""
    journey = started.journey("references")
    journey.type_names(TABLES=[table])
    journey.run_to(1)
    journey.paste_decisions({})
    journey.run_to()
    _check_no_todo_left(started, table, repr(key).replace("'", '"'))


def _check_no_todo_left(started: Started, table: str, key: str) -> None:
    """The references Workflow's Table reference: its Key the one proposed, and no TODO line
    left for the user to edit."""
    written = _reference(started.root, table).read_text(encoding="utf-8")
    assert f"    key={key},\n" in written
    assert "TODO" not in written, f"{table} keeps a TODO line"


# --- upgrade ----------------------------------------------------------------------------------


# Each version whose Upgrade step marks nothing in any Project, as 8.9's writes the convert
# notebook again and records, 8.10's gives each table its kind, leaving one with none
# proposed open, a Decision, 8.11's writes notebooks and comments again, 8.12's writes
# notebooks again and archives fresh copies, and 8.13's adds admin/run_logs.ipynb and writes
# the Scheduled run Template again: the upgrade journey starts before them, so its step 2 has
# marks.
MARKS_NOTHING = ("8.9", "8.10", "8.11", "8.12", "8.13")

@pytest.fixture
def left_by_the_version_before(tmp_path: Path, monkeypatch: pytest.MonkeyPatch
                               ) -> Iterator[Started]:
    """The Starter project as the newest version before this one whose Upgrade to it leaves a
    mark left it, with its own warehouse.py, and the hand edits made, checked at the end."""
    forget_the_projects_modules()
    upgrades = toolbox_module("upgrades")
    version = toolbox_module().TOOLBOX_VERSION
    steps = sorted((each for each in upgrades.STEPS
                    if not upgrades.is_older(version, than=each)), key=upgrades.version_numbers)
    at = len(steps) - 1
    while steps[at] in MARKS_NOTHING:
        at -= 1
    before = steps[at - 1]
    root = tmp_path / "starter"
    shutil.copytree(ROOT / "tests" / "upgrade_from" / before / "starter", root)
    # A Template the user changed, which an Upgrade that writes the Templates again marks; and
    # a batch whose scripts hold a Script tag, which 8.3's marks for converting again.
    template = root / "admin" / "templates" / "quality_checks.py"
    template.write_text(template.read_text(encoding="utf-8") + "# mine\n", encoding="utf-8")
    scripts = root / "admin" / "workflows" / "convert" / "closing" / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "close.hql").write_text(
        'SELECT r.run_id FROM ops.job_runs r WHERE r.dt = <PARM="RUN_DAY"/>;\n',
        encoding="utf-8")
    # A table converted before 8.4 whose write reads itself: its seed() copies every
    # Partition, which 8.4's step marks.
    seeded = root / "tables" / "mart_dev__grows_ops"
    seeded.mkdir(parents=True)
    notebooks.write_notebook(seeded / "mart_dev__grows_ops.ipynb", [("code", SEEDED_IN_8_3)])
    hand_edits: dict[str, list[str]] = {}
    yield Started(root, monkeypatch, Warehouse(database="ops"), hand_edits)
    forget_the_projects_modules()
    _check_every_listed_edit_was_made(hand_edits)


SEEDED_IN_8_3 = '''# logic
from sqlglot_composer import UncheckedStatement, unchecked_hive


def seed() -> UncheckedStatement:
    """Copy the original's rows into this table once, before its first write()."""
    return unchecked_hive("INSERT OVERWRITE TABLE mart_dev.grows_ops SELECT * FROM ops.grows")
'''


def test_upgrade_a_project_the_version_before_left(
        left_by_the_version_before: Started) -> None:
    started = left_by_the_version_before
    started.monkeypatch.chdir(started.root / "admin")
    project.upgrade()  # as admin/check_project.ipynb runs it, once the new Toolbox is in
    rewrite_what_awaits_its_step(started.root)
    started.monkeypatch.chdir(started.root)
    assert "Marked by project.upgrade()" in repr(project.check())
    journey = started.journey("upgrade")
    journey.run_to()
    journey.make_by_hand("make each change an UPGRADE mark asks for",
                         _answer_each_upgrade_mark, started.root)
    started.monkeypatch.chdir(started.root)
    assert "Marked by project.upgrade()" not in repr(project.check())


def test_upgrade_through_the_runner(left_by_the_version_before: Started) -> None:
    started = left_by_the_version_before
    started.monkeypatch.chdir(started.root / "admin")
    # As admin/check_project.ipynb runs it: the version before had no Workflow notebooks.
    project.upgrade()
    rewrite_what_awaits_its_step(started.root)
    journey = started.journey("upgrade")
    stopped = journey.run_workflow()
    assert "2. Make each change an UPGRADE mark asks for" in stopped
    journey.make_by_hand("make each change an UPGRADE mark asks for",
                         _answer_each_upgrade_mark, started.root)
    assert "upgrade: every step is done." in journey.run_workflow()


def _answer_each_upgrade_mark(root: Path) -> None:
    databases = root / "admin" / "databases.py"
    text = databases.read_text(encoding="utf-8")
    databases.write_text(text.replace('"<DEV_DATABASE>"', '"mart_dev"').replace(
        '"<PROD_DATABASE>"', '"mart"'), encoding="utf-8")
    for path in [*root.rglob("*.py"), *root.rglob("*.ipynb")]:
        if "removed" in path.parts or "# UPGRADE" not in path.read_text(encoding="utf-8"):
            continue
        if path.suffix == ".py":
            kept = [line for line in path.read_text(encoding="utf-8").splitlines(keepends=True)
                    if "# UPGRADE" not in line]
            path.write_text("".join(kept), encoding="utf-8")
        else:
            _delete_lines_holding(path, "# UPGRADE")


# --- the Newest-version write: a state-based script ------------------------------------------

# Toolbox 8.11, ticket 03: the user's state-based script (map Q13). The new rows land in a
# staging table, by INSERT INTO or INSERT OVERWRITE; a snapshot view finds each job's highest
# version_n, of staging and main; main overwrites the day's Partition with each job's newest
# row, of staging and itself; then staging and the snapshot are filled again from main, for
# the next run. Each load is paired with one of the two ways main keeps one row per job: a
# join to MAX(version_n), or ROW_NUMBER() kept at 1.
NEWEST_BY_MAX = """\
INSERT {load} TABLE ops_reports.owner_staging
SELECT c.job_id, c.owner, c.version_n FROM ops_reports.owner_changes c
WHERE c.dt = '2026-09-24';
DROP VIEW IF EXISTS ops_reports.owner_snapshot;
CREATE VIEW ops_reports.owner_snapshot AS
SELECT u.job_id, MAX(u.version_n) AS version_n FROM (
  SELECT s.job_id, s.version_n FROM ops_reports.owner_staging s
  UNION ALL
  SELECT h.job_id, h.version_n FROM ops_reports.owner_history h WHERE h.dt = '2026-09-24') u
GROUP BY u.job_id;
INSERT OVERWRITE TABLE ops_reports.owner_history PARTITION (dt = '2026-09-24')
SELECT u.job_id, u.owner, u.version_n FROM (
  SELECT s.job_id, s.owner, s.version_n FROM ops_reports.owner_staging s
  UNION ALL
  SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
  WHERE h.dt = '2026-09-24') u
JOIN ops_reports.owner_snapshot n ON u.job_id = n.job_id AND u.version_n = n.version_n;
INSERT OVERWRITE TABLE ops_reports.owner_staging
SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS ops_reports.owner_snapshot;
CREATE VIEW ops_reports.owner_snapshot AS
SELECT h.job_id, MAX(h.version_n) AS version_n FROM ops_reports.owner_history h
GROUP BY h.job_id;
"""
NEWEST_BY_ROW_NUMBER = """\
INSERT {load} TABLE ops_reports.owner_staging
SELECT c.job_id, c.owner, c.version_n FROM ops_reports.owner_changes c
WHERE c.dt = '2026-09-24';
DROP VIEW IF EXISTS ops_reports.owner_snapshot;
CREATE VIEW ops_reports.owner_snapshot AS
SELECT u.job_id, u.owner, u.version_n,
  ROW_NUMBER() OVER (PARTITION BY u.job_id ORDER BY u.version_n DESC) AS rn
FROM (
  SELECT s.job_id, s.owner, s.version_n FROM ops_reports.owner_staging s
  UNION ALL
  SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
  WHERE h.dt = '2026-09-24') u;
INSERT OVERWRITE TABLE ops_reports.owner_history PARTITION (dt = '2026-09-24')
SELECT n.job_id, n.owner, n.version_n FROM ops_reports.owner_snapshot n WHERE n.rn = 1;
INSERT OVERWRITE TABLE ops_reports.owner_staging
SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS ops_reports.owner_snapshot;
CREATE VIEW ops_reports.owner_snapshot AS
SELECT h.job_id, h.owner, h.version_n, 1 AS rn FROM ops_reports.owner_history h
WHERE h.dt = '2026-09-24';
"""
# The three tables as the user's warehouse holds them before the script runs: job 1's owner
# on the 23rd, job 2's on the 24th, and the 24th's changes, job 1's newer than the 23rd's and
# job 2's older than the 24th's.
OWNER_TABLES = """\
CREATE TABLE ops_reports.owner_changes (job_id BIGINT, owner STRING, version_n BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE ops_reports.owner_history (job_id BIGINT, owner STRING, version_n BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE ops_reports.owner_staging (job_id BIGINT, owner STRING, version_n BIGINT);
"""
OWNER_HISTORY = [(1, "ann", 1, "2026-09-23"), (2, "bo", 5, "2026-09-24")]
OWNER_CHANGES = [(1, "cy", 2, "2026-09-24"), (2, "di", 4, "2026-09-24")]
NEWEST = "mart_dev.owner_history_ops_reports"


def _owner_rows(started: Started) -> list[tuple[object, ...]]:
    return sorted(tuple(row) for row in started.warehouse.rows_of(NEWEST).values.tolist())


@pytest.mark.parametrize(("load", "script", "kept_by"), [
    ("INTO", NEWEST_BY_ROW_NUMBER, "by ROW_NUMBER() kept at 1"),
    ("OVERWRITE", NEWEST_BY_MAX, "by a join to MAX(version_n)"),
], ids=["insert_into_staging", "insert_overwrite_staging"])
def test_convert_a_state_based_script_into_a_newest_version_write(
        started: Started, load: str, script: str, kept_by: str) -> None:
    warehouse = started.warehouse
    warehouse.execute(OWNER_TABLES)
    warehouse.tables["ops_reports.owner_history"].rows = list(OWNER_HISTORY)
    warehouse.tables["ops_reports.owner_changes"].rows = list(OWNER_CHANGES)
    script = script.format(load=load)
    warehouse.execute(script)
    journey = started.journey("convert")
    journey.save_by_hand(journey.folder / "owners.hql", script)
    journey.type_names(NAME="owners", FILES=["owners.hql"], DATABASE="ops")
    journey.run_to(1)
    # The proposal: the staging table and the snapshot view folded into main, whose write is
    # a Newest-version write, its Version column version_n, its Key the job and the day.
    assert project.batch_tables("owners") == [NEWEST]
    index = (journey.folder / "owners" / "batch.md").read_text(encoding="utf-8")
    assert index.count("folded into ops_reports.owner_history: a Derived table there") == 6
    reference = _reference(started.root, NEWEST).read_text(encoding="utf-8")
    assert ('WRITE = "newest_version"  # proposed newest_version: its write keeps, of its new '
            "rows and the rows it holds, the row with the highest version_n for each job_id, "
            f"{kept_by}") in reference
    assert 'VERSION = "version_n"  # proposed version_n' in reference
    assert '    key=["job_id", "dt"],  # proposed' in reference
    logic = repr(notebooks.read_cells(_notebook(started.root, NEWEST)))
    assert "newest_version=owner_history_ops_reports.version_n" in logic
    assert "owner_staging" not in logic and "owner_snapshot" not in logic
    # The DECISIONS check() prints accepts each proposal, pasted as it is.
    journey.paste_decisions({})
    journey.run_to()
    compared = started.root / "tables" / _stem(NEWEST) / "conversion" / "compare.md"
    assert "Passed: " in compared.read_text(encoding="utf-8")
    # The Seed copied the Original as it was; the write after it, of the same changes, kept
    # it so, and the compare passed.
    assert _owner_rows(started) == [(1, "ann", 1, "2026-09-23"), (1, "cy", 2, "2026-09-24"),
                                    (2, "bo", 5, "2026-09-24")]
    # The next run's changes: job 1's newer still, job 2's a tie with the 5 it holds, job 3's
    # its first, beside job 2's older 4, which stays left out.
    warehouse.tables["ops_reports.owner_changes"].rows += [
        (1, "dee", 3, "2026-09-24"), (2, "eve", 5, "2026-09-24"), (3, "fay", 1, "2026-09-24")]
    for _ in range(2):  # written twice: the second keeps what the first wrote
        journey.run_again(5)
        assert _owner_rows(started) == [
            # Job 1's older row on the 23rd stays there, beside its newest on the 24th.
            (1, "ann", 1, "2026-09-23"), (1, "dee", 3, "2026-09-24"),
            (2, "eve", 5, "2026-09-24"), (3, "fay", 1, "2026-09-24")]


def test_every_workflow_has_a_journey() -> None:
    named = {workflow.name for workflow in toolbox_module("workflows").WORKFLOWS}
    assert set(KNOWN_FIDDLING) == named


# --- a Scheduled run --------------------------------------------------------------------------

# The intermediate Example project's Scheduled run, which its journey makes again as the user
# made it, each cell it fills typed from the source the Example project's is filled from.
WEEKLY = "weekly_team"
# The tables its build writes, in its order, each read by the next, and its SELECT's name.
WEEKLY_WRITES = ["mart.job_day_costs", "mart.job_day_facts", "mart.team_days"]
WEEK_TOTALS = "week_totals"
# A day of the week the scheduler passes, as text, and the Monday that starts that week.
WEEK = "2026-09-23"
MONDAY = "2026-09-21"
# The first line of the cell papermill puts after a tagged parameters cell, and of the Days
# cell, the last the user runs before scheduling the run, which sends nothing.
INJECTED = "# Parameters"
DAYS_CELL = "# Days:"
# The Days cell's days line as the Template writes it, which a rerun's pasted line replaces.
DAYS_LINE = "days = days_between(first_day, last_day)"
# The Run day the Days cell gives, today in America/Chicago on the tests' clock.
RUN_DAY = "2026-09-25"


@dataclass
class ScheduledRunJourney:
    """A Scheduled run of a Project, made, filled in and run as the user does, and then by a
    scheduler, each of the user's actions noted in the Project's `actions`."""

    started: Started
    name: str

    @property
    def folder(self) -> Path:
        return self.started.root / "scheduled_runs" / self.name

    @property
    def notebook(self) -> Path:
        return self.folder / f"{self.name}.ipynb"

    def took(self, kind: str, what: str) -> None:
        """Note one action taken for the user in this Scheduled run."""
        self.started.actions.append(("scheduled_run", kind, what))

    def make(self) -> None:
        """Make the run in the schedule Workflow's notebook (Toolbox 8.7), as the user does: its
        names cell typed, unless it names the run already, as the Example project's does, then
        the cells before step 1 run, and its last cell, project.run_workflow("schedule"),
        which runs step 1's project.new_scheduled_run(NAME)."""
        schedule = self.started.journey("schedule", by_hand=False)
        if f"NAME = {self.name!r}" not in "\n".join(notebook_runner.code_cells(
                schedule.notebook)):
            schedule.type_names(NAME=self.name)
        said = schedule.run_workflow()
        assert said.endswith(f"schedule, {self.name}: every step is done."), said

    def type_cell(self, first_line: str, text: str, what: str) -> None:
        """Type the whole text of the code cell starting `first_line`, and save the notebook."""
        cells = notebooks.read_cells(self.notebook)
        number = example_project.cell_starting(cells, first_line) + 1
        self.took("typed", what)
        notebooks.write_cell_text(self.notebook, number, text)

    def run_to_the_days(self) -> dict[str, object]:
        """Run each code cell down to the Days cell, as the Template's step 4 says, to read
        the Run days before anything is sent: the cells' names."""
        self.started.monkeypatch.chdir(self.folder)
        namespace: dict[str, object] = {"__name__": "__main__"}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            for number, source in enumerate(notebook_runner.code_cells(self.notebook), 1):
                self.took("ran", f"cell {number}")
                notebook_runner.run_cell(source, namespace)
                if source.startswith(DAYS_CELL):
                    return namespace
        raise AssertionError(f"{self.notebook} has no Days cell")

    def type_days_line(self, line: str, what: str) -> None:
        """Type `line` in place of the Days cell's days line, and save the notebook."""
        cells = notebooks.read_cells(self.notebook)
        found = [index for index, (kind, text) in enumerate(cells, 1)
                 if kind == "code" and text.startswith(DAYS_CELL)]
        assert len(found) == 1, f"{self.notebook} has {len(found)} Days cells"
        number = found[0]
        text = cells[number - 1][1]
        days_line = [old for old in text.splitlines() if old.startswith("days = ")]
        assert len(days_line) == 1, text
        self.took("typed", what)
        notebooks.write_cell_text(self.notebook, number, text.replace(days_line[0], line))

    def run_log(self) -> list[tuple[str, str, str]]:
        """Each line of the run's Run log: its Run day, result and error type."""
        with open(self.folder / "run_log.csv", encoding="utf-8", newline="") as log:
            return [(row["run_day"], row["result"], row["error_type"])
                    for row in csv.DictReader(log)]

    def run_as_a_scheduler(self, **parameters: str) -> tuple[str, dict[str, object],
                                                             Exception | None]:
        """Run every code cell top to bottom, in a Python of its own, as papermill does: each
        parameter given as text in a cell put after the parameters cell. What it printed, its
        names, and what it raised, or None."""
        forget_the_projects_modules()  # a scheduler starts a Python of its own
        self.started.monkeypatch.chdir(self.folder)
        given = "\n".join(f"{name} = {value!r}" for name, value in parameters.items())
        cells = []
        for source in notebook_runner.code_cells(self.notebook):
            cells.append(source)
            if notebooks.first_line(source) == "# parameters":
                cells.append(f"{INJECTED}\n{given}")
        namespace: dict[str, object] = {"__name__": "__main__"}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            try:
                for source in cells:
                    notebook_runner.run_cell(source, namespace)
            except Exception as error:  # the scheduler sees the notebook fail
                return printed.getvalue(), namespace, error
        return printed.getvalue(), namespace, None


class FailingOneWrite:
    """The stand-in warehouse, failing each write of one table, as a warehouse at work fails
    a write when it loses a node."""

    def __init__(self, warehouse: Warehouse, table: str) -> None:
        self.warehouse = warehouse
        self.table = table

    def query(self, hive: str) -> pd.DataFrame:
        return self.warehouse.query(hive)

    def execute(self, hive: str) -> None:
        if f"INSERT OVERWRITE TABLE {self.table} " in hive:
            raise RuntimeError(f"The warehouse lost a node while writing {self.table}.")
        self.warehouse.execute(hive)


@pytest.fixture
def intermediate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                 request: pytest.FixtureRequest) -> Iterator[Started]:
    """The intermediate Example project as committed, less its Scheduled run, which a journey
    makes again; the tables the run writes created in the stand-in warehouse, as each Table
    notebook's step 1 created them, and the stand-in given to the run's connect(...) from a
    file outside the Project. At the end, a measured journey took the actions KNOWN_ACTIONS
    counts."""
    forget_the_projects_modules()
    monkeypatch.setattr(sys, "path", [*sys.path])
    root = tmp_path / "intermediate"
    shutil.copytree(ROOT / "example_projects" / "intermediate", root)
    sys.path.insert(0, str(root))
    monkeypatch.chdir(root)
    project.remove_scheduled_run(WEEKLY)
    # Removing takes its name out of the schedule notebook (8.11, ticket 06): the notebook is
    # put back as committed, naming it, as the journey makes the same run again.
    schedule = Path("admin") / "workflows" / "schedule" / "schedule.ipynb"
    shutil.copyfile(ROOT / "example_projects" / "intermediate" / schedule, root / schedule)
    warehouse = Warehouse(database="ops")
    conn = types.ModuleType("journey_conn")
    conn.conn = warehouse
    monkeypatch.setitem(sys.modules, "journey_conn", conn)
    for table in WEEKLY_WRITES:
        warehouse.execute(to_hive(project.load(table).create()))
    journeyed = Started(root, monkeypatch, warehouse, {})
    yield journeyed
    forget_the_projects_modules()
    _check_the_actions_taken(request.node.name, journeyed.actions)


def _week_totals_of(warehouse: Warehouse) -> list[list[object]]:
    """Each team's week, added up from mart.team_days' rows, as week_totals adds them up."""
    days = warehouse.rows_of("mart.team_days")
    week = days[days.dt.between(MONDAY, "2026-09-27")].groupby("team", as_index=False)[
        ["events", "runs", "minutes", "cost_cents"]].sum()
    week.insert(0, "week", MONDAY)
    return week.sort_values("team").values.tolist()


def _week_totals_given_back(names: dict[str, object],
                            day: datetime.date | str) -> list[list[object]]:
    """The rows of week_totals the run gave back in results for the Run day `day`, as the
    Days cell's days lists it: a date, or the text a pasted days line gives, by team."""
    results = names["results"]
    assert isinstance(results, dict), results
    return results[day][WEEK_TOTALS].sort_values("team").values.tolist()


def test_a_scheduled_run_made_filled_in_run_by_a_scheduler_and_rerun_from_a_failure(
        intermediate: Started) -> None:
    # Toolbox 8.6, ticket 09: the intermediate Example project's weekly_team, made and filled
    # in as the user does, each cell its Template left them typed, and its Run days read in the
    # Days cell; then run top to bottom by a scheduler, WEEK given as text. 8.13's ticket 02:
    # the Loop cell runs each Run day, and a failed day is run again by the days = [...] line
    # log.done() printed, pasted into the Days cell.
    run = ScheduledRunJourney(intermediate, WEEKLY)
    run.make()
    run.took("typed", "the setup cell's connect(...)")
    _edit_notebook(run.notebook, lambda text: text.replace(CONNECT_PLACEHOLDER, CONNECTED),
                   CONNECT_PLACEHOLDER)
    for first_line, text in example_project.scheduled_run_cells("intermediate", WEEKLY).items():
        run.type_cell(first_line, text, f"the {first_line} cell")
    example = ROOT / "example_projects" / "intermediate" / "scheduled_runs" / WEEKLY
    connected = [(kind, text.replace(CONNECTED, example_project.EXAMPLE_CONNECTION))
                 for kind, text in notebooks.read_cells(run.notebook)]
    assert connected == notebooks.read_cells(example / f"{WEEKLY}.ipynb")
    names = run.run_to_the_days()
    assert names["days"] == [datetime.date.fromisoformat(RUN_DAY)], names["days"]
    assert not intermediate.warehouse.executed[len(WEEKLY_WRITES):], "the Days cell sent some"

    run.took("scheduled", f'the notebook, WEEK passed as "{WEEK}"')
    printed, names, error = run.run_as_a_scheduler(WEEK=WEEK)
    assert error is None, printed
    assert f'WEEK = datetime.date(2026, 9, 23), read as datetime.date | None from "{WEEK}"' \
        in printed
    for number, table in enumerate(WEEKLY_WRITES, 1):
        assert f"-- {number} of 4: {table} (read by " in printed
        assert not intermediate.warehouse.rows_of(table).empty, table
    assert "-- 4 of 4: week_totals" in printed
    assert f"team_days.dt BETWEEN '{MONDAY}' AND '2026-09-27'" in printed
    run_day = datetime.date.fromisoformat(RUN_DAY)
    assert _week_totals_given_back(names, run_day), "week_totals gave back no row"
    assert _week_totals_given_back(names, run_day) == _week_totals_of(intermediate.warehouse)

    # The same run once more, by the scheduler alone: the warehouse fails mart.team_days'
    # write, so the Run day fails, the notebook doesn't, and log.done() prints the day to run
    # again; no START_FROM is printed inside log.day.
    conn = sys.modules["journey_conn"]
    conn.conn = FailingOneWrite(intermediate.warehouse, "mart.team_days")
    printed, names, error = run.run_as_a_scheduler(WEEK=WEEK)
    assert error is None, printed
    assert "3 of 4: mart.team_days" in printed and "lost a node" in printed
    assert 'START_FROM = "mart.team_days"' not in printed
    rerun = f'days = ["{RUN_DAY}"]'
    assert printed.splitlines()[-1] == rerun, printed
    assert names["results"] == {}, names["results"]
    # The user pastes that line into the Days cell, once the warehouse is mended, and the
    # scheduler runs the notebook again: the day's writes and its SELECT are sent once more.
    conn.conn = intermediate.warehouse
    sent_before = len(intermediate.warehouse.executed)
    run.type_days_line(rerun, "the Days cell's days line, as log.done() printed it")
    run.took("scheduled", f'the notebook once more, WEEK passed as "{WEEK}"')
    printed, names, error = run.run_as_a_scheduler(WEEK=WEEK)
    assert error is None, printed
    sent = intermediate.warehouse.executed[sent_before:]
    assert [hive for hive in sent if "INSERT OVERWRITE TABLE mart.team_days" in hive], sent
    assert _week_totals_given_back(names, RUN_DAY) == _week_totals_of(intermediate.warehouse)
    assert run.run_log() == [(RUN_DAY, "ok", ""), (RUN_DAY, "failed", "RuntimeError"),
                             (RUN_DAY, "ok", "")]
    # Then puts back the days line, so the next run runs its own days.
    run.type_days_line(DAYS_LINE, "the Days cell's days line put back")
    assert connected == [(kind, text.replace(CONNECTED, example_project.EXAMPLE_CONNECTION))
                         for kind, text in notebooks.read_cells(run.notebook)]


# --- the Lineage difference -------------------------------------------------------------------

# The intermediate Example project's later change (Toolbox 8.8, ticket 08): its Building block,
# changed an hour after the Project was made, and the Saved table whose cell 5 records it.
LATER_BLOCK, LATER_TABLE = example_project.LATER_CHANGES["intermediate"]
# The code cells of a Table notebook its journey runs: the Project and the connection, and
# cell 5, export_hive(), which records the Lineage state.
TABLE_SETUP_CELL, TABLE_HIVE_CELL = 1, 5


@pytest.fixture
def the_day_before(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                   request: pytest.FixtureRequest) -> Iterator[Started]:
    """The intermediate Example project as it was the day before its later change: its
    Building block as first written, its Lineage state's rows from before the change, no
    difference written and nothing in sent.csv; its notebooks connected to the stand-in
    warehouse, which holds the table the change reaches, and its clock a minute on at each
    reading. At the end, the journey took the actions KNOWN_ACTIONS counts."""
    forget_the_projects_modules()
    monkeypatch.setattr(sys, "path", [*sys.path])
    root = tmp_path / "intermediate"
    shutil.copytree(ROOT / "example_projects" / "intermediate", root)
    sys.path.insert(0, str(root))
    shutil.copyfile(
        example_project.SOURCES / "intermediate" / "building_blocks" / f"{LATER_BLOCK}.py",
        root / "building_blocks" / f"{LATER_BLOCK}.py")
    lineage_state = toolbox_module("lineage_state")
    changed_at = example_project.CHANGED_TIME.strftime("%Y-%m-%d %H:%M:%S")
    before = [row for row in lineage_state.read_rows(root) if row["recorded_at"] < changed_at]
    with open(root / lineage_state.STATE_FILE, "w", encoding="utf-8", newline="") as state:
        writer = csv.DictWriter(state, lineage_state.STATE_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(before)
    for page in (root / "admin" / "lineage").glob("*-difference.*"):
        page.unlink()
    sent = root / "admin" / "sent.csv"
    sent.write_text(sent.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    warehouse = Warehouse(database="ops")
    conn = types.ModuleType("journey_conn")
    conn.conn = warehouse
    monkeypatch.setitem(sys.modules, "journey_conn", conn)
    for notebook in (_notebook(root, LATER_TABLE), root / "admin" / "run_tables.ipynb"):
        _edit_notebook(notebook, lambda text: text.replace(example_project.EXAMPLE_CONNECTION,
                                                           CONNECTED),
                       example_project.EXAMPLE_CONNECTION)
    monkeypatch.chdir(root)
    warehouse.execute(to_hive(project.load(LATER_TABLE).create()))
    times = iter(example_project.CHANGED_TIME + datetime.timedelta(minutes=minutes)
                 for minutes in range(1000))
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: next(times))
    journeyed = Started(root, monkeypatch, warehouse, {})
    yield journeyed
    forget_the_projects_modules()
    _check_the_actions_taken(request.node.name, journeyed.actions)


def _run_cells(started: Started, notebook: Path, numbers: list[int]) -> str:
    """Run the code cells `numbers` of a notebook from its folder, in one namespace, as the
    user runs them in Jupyter, each one an action: what they printed."""
    started.monkeypatch.chdir(notebook.parent)
    cells = notebook_runner.code_cells(notebook)
    namespace: dict[str, object] = {"__name__": "__main__"}
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        for number in numbers:
            started.actions.append(("lineage", "ran", f"{notebook.name} cell {number}"))
            notebook_runner.run_cell(cells[number - 1], namespace)
    return printed.getvalue()


def _state_changes_of(root: Path, since: str) -> list[tuple[str, str, str, str]]:
    """Each row of a Project's Lineage state recorded at or after `since`: its table,
    column, change and because."""
    rows = toolbox_module("lineage_state").read_rows(root)
    return sorted((row["table"], row["column"], row["change"], row["because"])
                  for row in rows if row["recorded_at"] >= since)


def test_a_building_block_changed_then_found_in_the_lineage_difference(
        the_day_before: Started) -> None:
    # Toolbox 8.8, ticket 08: the intermediate Example project's later change, made as the
    # user makes it: the Building block saved, its table's cell 5 run, the table written once
    # through admin/run_tables.ipynb, then admin/lineage.ipynb run, whose difference names the
    # change, the tables it reached and when its table was written. Since 8.13 the Scheduled
    # run daily_team reads the Building block too: a second Own change.
    root = the_day_before.root
    the_day_before.actions.append(("lineage", "file", f"building_blocks/{LATER_BLOCK}.py"))
    shutil.copyfile(
        example_project.SOURCES / "intermediate" / "changed" / "building_blocks"
        / f"{LATER_BLOCK}.py", root / "building_blocks" / f"{LATER_BLOCK}.py")
    printed = _run_cells(the_day_before, _notebook(root, LATER_TABLE),
                         [TABLE_SETUP_CELL, TABLE_HIVE_CELL])
    assert "Lineage state: 4 columns changed (2 own, 2 inherited)" in printed, printed

    run_tables = root / "admin" / "run_tables.ipynb"
    the_day_before.actions.append(("lineage", "typed", "run_tables' last cell"))
    last = len(notebook_runner.code_cells(run_tables))
    notebooks.write_cell_text(run_tables, len(notebooks.read_cells(run_tables)),
                              f"project.run_tables(tables=[{LATER_TABLE!r}], execute=execute)")
    _run_cells(the_day_before, run_tables, [1, 2, last])
    assert not the_day_before.warehouse.rows_of(LATER_TABLE).empty

    printed = _run_cells(the_day_before, root / "admin" / "lineage.ipynb", [1, 2, 3])
    assert "Lineage state: no change since the last recording." in printed, printed
    markdown = next((root / "admin" / "lineage").glob("*-difference.md")).read_text(
        encoding="utf-8")
    assert f"## `{LATER_TABLE}`: own change" in markdown
    assert "## `mart.team_days`: inherited change only" in markdown
    assert "`mart.team_days.runs` ← `mart.job_day_facts.runs`" in markdown
    assert f"It came with a change to the Building block `{LATER_BLOCK}`." in markdown
    assert "First written with this logic: 2026-09-25 " in markdown
    # The same change the Example project records, at its CHANGED_TIME.
    changed_at = example_project.CHANGED_TIME.strftime("%Y-%m-%d %H:%M:%S")
    assert _state_changes_of(root, changed_at) == _state_changes_of(
        ROOT / "example_projects" / "intermediate", changed_at)
