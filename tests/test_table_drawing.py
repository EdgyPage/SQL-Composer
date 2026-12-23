"""A table drawn as shapes: toolbox-9-build ticket 19 (planning 05, 10 Q2 and Q4).

Each Saved table's steps, drawn read-only as the builder's shapes, from its Statement in
Python: each table it reads, each Derived table (a CTE), each join and each stack a shape, the
table it saves the last, joined by arrows; an Unchecked statement one shape naming the tables
it reads. `sqlglot_composer.lineage.export_table_drawing(root, name)` writes the drawing beside
the table's file, `tables/<db>/<table>.drawing.json`, the file the builder opens; each shape's
kind is a kind of box `html_page` draws, and the table's lineage page, `t.lineage()`, holds the
same drawing. Every test drives a Project on disk the test writes.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from conftest import toolbox_module
from test_builder_page import FileChoices
from test_html_page import text_shown

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer.saved_tables import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["event_id"],
)
'''

ARCHIVED_EVENTS_FILE = '''"""ops.archived_events - the events of runs before the move."""
from sqlglot_composer.saved_tables import Table

archived_events = Table(
    "ops.archived_events",
    columns={"event_id": "bigint", "job_id": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["event_id"],
)
'''

JOBS_FILE = '''"""ops.jobs - one row per job."""
from sqlglot_composer.saved_tables import Table

jobs = Table(
    "ops.jobs",
    columns={"job_id": "bigint", "team": "string"},
    key=["job_id"],
)
'''

# A Derived table (a CTE) read, then joined to another table.
TEAM_MINUTES_FILE = '''"""mart_dev.team_minutes - each team's minutes on one day."""
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, JOIN, SELECT, WHERE, Statement, derived, equals,
    statement, sum_of,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events
from tables.ops.jobs import jobs

team_minutes = SavedTable(
    "mart_dev.team_minutes",
    columns={"team": "string", "minutes": "bigint"},
    key=["team"],
    location="/data/your_team/mart_dev.db/team_minutes",
)

KIND = "rebuilt"
WRITE = None


def write() -> Statement:
    per_job = derived("per_job", statement(
        SELECT(job_events.job_id, AS(sum_of(job_events.minutes), "minutes")),
        FROM(job_events),
        WHERE(equals(job_events.dt, "2026-09-24")),
        GROUP_BY(job_events.job_id),
    ))
    return statement(
        INSERT_OVERWRITE(team_minutes),
        SELECT(jobs.team, AS(sum_of(per_job.minutes), "minutes")),
        FROM(per_job),
        JOIN(jobs, ON=equals(jobs.job_id, per_job.job_id)),
        GROUP_BY(jobs.team),
    )
'''

# Two tables' rows stacked.
EVERY_EVENT_FILE = '''"""mart_dev.every_event - one day's events, before the move and after."""
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, UNION_ALL, WHERE, Statement, derived, equals, statement,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.archived_events import archived_events
from tables.ops.job_events import job_events

every_event = SavedTable(
    "mart_dev.every_event",
    columns={"event_id": "bigint", "job_id": "bigint"},
    key=["event_id"],
    location="/data/your_team/mart_dev.db/every_event",
)

KIND = "rebuilt"
WRITE = None


def write() -> Statement:
    both = derived("both", UNION_ALL(
        statement(SELECT(job_events.event_id, job_events.job_id), FROM(job_events),
                  WHERE(equals(job_events.dt, "2026-09-24"))),
        statement(SELECT(archived_events.event_id, archived_events.job_id),
                  FROM(archived_events), WHERE(equals(archived_events.dt, "2026-09-24"))),
    ))
    return statement(
        INSERT_OVERWRITE(every_event, unproven_key=True),
        SELECT(both.event_id, both.job_id),
        FROM(both),
    )
'''

# Hive convert couldn't read, kept as an Unchecked statement (8.12).
HAND_WRITTEN_FILE = '''"""mart_dev.hand_written - each event's team, in Hive written by hand."""
from sqlglot_composer import UncheckedStatement, unchecked_hive
from sqlglot_composer.saved_tables import SavedTable

hand_written = SavedTable(
    "mart_dev.hand_written",
    columns={"job_id": "bigint", "team": "string"},
    location="/data/your_team/mart_dev.db/hand_written",
)

KIND = "rebuilt"
WRITE = None


def write() -> UncheckedStatement:
    return unchecked_hive(
        "INSERT OVERWRITE TABLE mart_dev.hand_written "
        "SELECT e.job_id, j.team FROM ops.job_events e "
        "JOIN ops.jobs j ON e.job_id = j.job_id WHERE e.dt = '2026-09-24'")
'''


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder holding three source tables and three Saved tables, each in its file,
    on Python's path as a notebook in it has it; its `tables` package forgotten before and
    after, so nothing the test does is imported already."""
    (tmp_path / "admin").mkdir()
    _write(tmp_path, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(tmp_path, "tables/ops/archived_events.py", ARCHIVED_EVENTS_FILE)
    _write(tmp_path, "tables/ops/jobs.py", JOBS_FILE)
    _write(tmp_path, "tables/mart_dev/team_minutes.py", TEAM_MINUTES_FILE)
    _write(tmp_path, "tables/mart_dev/every_event.py", EVERY_EVENT_FILE)
    _write(tmp_path, "tables/mart_dev/hand_written.py", HAND_WRITTEN_FILE)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    _forget_the_tables()
    yield tmp_path
    _forget_the_tables()


def _forget_the_tables() -> None:
    for name in [each for each in sys.modules if each.split(".")[0] == "tables"]:
        del sys.modules[name]


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return path


def _drawing(root: Path, name: str) -> dict[str, Any]:
    """The drawing export_table_drawing writes for the table `name`, read back from its file."""
    lineage = importlib.import_module("sqlglot_composer.lineage")
    path = lineage.export_table_drawing(root, name)
    database, table = name.split(".")
    assert Path(path).resolve() == (root / "tables" / database
                                    / f"{table}.drawing.json").resolve()
    drawing: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    return drawing


def _shape(drawing: dict[str, Any], kind: str, name: str | None = None) -> dict[str, Any]:
    found = [shape for shape in drawing["shapes"]
             if shape["kind"] == kind and (name is None or shape["name"] == name)]
    assert len(found) == 1, (kind, name, drawing["shapes"])
    return found[0]


def _reaches(drawing: dict[str, Any], start: dict[str, Any], end: dict[str, Any]) -> bool:
    """Whether the arrows lead from the shape `start` to the shape `end`."""
    seen, waiting = set(), [start["id"]]
    while waiting:
        at = waiting.pop()
        if at == end["id"]:
            return True
        if at not in seen:
            seen.add(at)
            waiting += [arrow["to"] for arrow in drawing["arrows"] if arrow["from"] == at]
    return False


# --- The drawing, from the table's Statement -------------------------------------------------


def test_the_drawing_is_written_beside_the_tables_file_and_names_the_table(
        project: Path) -> None:
    drawing = _drawing(project, "mart_dev.team_minutes")

    assert drawing["table"] == "mart_dev.team_minutes"
    ids = [shape["id"] for shape in drawing["shapes"]]
    assert len(ids) == len(set(ids))
    assert {arrow["from"] for arrow in drawing["arrows"]} <= set(ids)
    assert {arrow["to"] for arrow in drawing["arrows"]} <= set(ids)


def test_a_derived_table_is_a_shape_between_the_table_it_reads_and_the_saved_table(
        project: Path) -> None:
    drawing = _drawing(project, "mart_dev.team_minutes")

    events = _shape(drawing, "table", "ops.job_events")
    per_job = _shape(drawing, "derived", "per_job")
    saved = _shape(drawing, "output", "mart_dev.team_minutes")
    assert _reaches(drawing, events, per_job)
    assert _reaches(drawing, per_job, saved)


def test_a_join_is_a_shape_the_joined_table_comes_into(project: Path) -> None:
    drawing = _drawing(project, "mart_dev.team_minutes")

    join = _shape(drawing, "join")
    jobs = _shape(drawing, "table", "ops.jobs")
    per_job = _shape(drawing, "derived", "per_job")
    saved = _shape(drawing, "output", "mart_dev.team_minutes")
    assert {"from": jobs["id"], "to": join["id"]} in drawing["arrows"]
    assert _reaches(drawing, per_job, join)
    assert _reaches(drawing, join, saved)


def test_a_stack_is_a_shape_each_stacked_table_comes_into(project: Path) -> None:
    drawing = _drawing(project, "mart_dev.every_event")

    stack = _shape(drawing, "stack")
    saved = _shape(drawing, "output", "mart_dev.every_event")
    for source in ("ops.job_events", "ops.archived_events"):
        assert _reaches(drawing, _shape(drawing, "table", source), stack)
    assert _reaches(drawing, stack, saved)


def test_each_step_shape_carries_its_own_hive_for_the_side_panel(project: Path) -> None:
    drawing = _drawing(project, "mart_dev.team_minutes")

    per_job = _shape(drawing, "derived", "per_job")
    saved = _shape(drawing, "output", "mart_dev.team_minutes")
    assert "FROM ops.job_events" in per_job["code"]
    assert "INSERT OVERWRITE" not in per_job["code"]
    assert "INSERT OVERWRITE TABLE mart_dev.team_minutes" in saved["code"]


def test_an_unchecked_statement_is_one_shape_naming_the_tables_it_reads(project: Path) -> None:
    drawing = _drawing(project, "mart_dev.hand_written")

    assert len(drawing["shapes"]) == 1
    unchecked = _shape(drawing, "unchecked")
    assert set(unchecked["sources"]) == {"ops.job_events", "ops.jobs"}
    assert drawing["arrows"] == []


def test_every_shape_is_a_kind_of_box_the_page_module_draws(project: Path) -> None:
    kinds = toolbox_module("html_page").KINDS
    drawn = set()
    for name in ("mart_dev.team_minutes", "mart_dev.every_event", "mart_dev.hand_written"):
        drawn |= {shape["kind"] for shape in _drawing(project, name)["shapes"]}

    assert drawn == {"table", "derived", "join", "stack", "output", "unchecked"}
    assert drawn <= set(kinds)


# --- Opening the drawing in the builder (ticket 21, planning 10 Q1) -------------------------


def test_the_builder_offers_to_open_the_exported_drawing(project: Path) -> None:
    drawing = toolbox_module("lineage").export_table_drawing(project, "mart_dev.team_minutes")
    page = toolbox_module("builder_page").builder_page()
    assert any(drawing.name.endswith(choice) for choice in FileChoices(page).accepted)


def test_the_builder_explains_that_a_drawing_is_read_only_and_shows_its_code() -> None:
    page = toolbox_module("builder_page").builder_page()
    words = text_shown(page.split("<script", 1)[0]).lower()
    assert "drawing" in words
    assert re.search(r"\bread[ -]only\b", words)
    assert "code" in words
    assert "<aside" in page


# --- The table's lineage page shows it --------------------------------------------------------


def test_the_tables_lineage_page_holds_its_drawing(project: Path) -> None:
    drawing = _drawing(project, "mart_dev.team_minutes")
    from tables.mart_dev.team_minutes import team_minutes  # type: ignore[import-not-found]

    html_file, _ = team_minutes.lineage()

    page = html_file.read_text(encoding="utf-8")
    held = re.search(r'<script type="application/json" id="table-drawing">(.*?)</script>',
                     page, re.DOTALL)
    assert held is not None
    assert json.loads(held.group(1)) == drawing
