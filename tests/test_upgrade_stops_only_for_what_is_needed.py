"""The Upgrade to 9 stops only for a file that a working table or a Scheduled run needs.

Toolbox 9's tickets 86 and 93. A year of hurried work leaves an old notebook, a Template half
filled in and a script in another encoding, and each one used to stop the Upgrade, one at a try.
Nothing uses such a file, so the Upgrade goes on past it: the file stays, or is kept in
admin/removed/ where its folder goes, and a box says why. Where the Upgrade has to stop, it
names every such file at once, each with a step that works as printed. The Project is the small
one test_upgrade_keeps_each_tables_hive.py makes.
"""

from __future__ import annotations

import csv
import importlib
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest
import snapshot_recorder
import test_upgrade_keeps_each_tables_hive as keeping
from conftest import project_on_the_path, toolbox_module
from test_upgrade_keeps_each_tables_hive import (
    EVENTS_REFERENCE, FIRST_DAY, JOB_DAY, JOB_DAY_FILE, JOB_DAY_LOGIC, JOB_DAY_REFERENCE,
    PROJECT_MODULES, TEAM_DAY, add_cell, add_to_file, change_cell, file_text, given_by, refused,
    upgrade, write_database, write_file, write_reference, write_table_notebook,
)

from sqlglot_composer import onboarding, project, to_hive
from sqlglot_composer.saved_tables import SavedTable

notebooks = toolbox_module("notebooks")
upgrade_files = toolbox_module("upgrade_files")

small = keeping.small
SINCE = "dt >= '2026-09-20'"
EVENTS_IMPORT = "from references.ops__job_events import job_events\n"
HISTORY = 'KIND = "history"\nWRITE = "replace_partition"\n'
# The folders of 8.x that go, so a file left in one may be archived instead.
FOLDERS_THAT_GO = ("references", "tables", "admin")


def boxes_naming(root: Path, *words: str) -> list[str]:
    """Each box of the checklists that holds every one of `words`."""
    lines = [line for path in sorted(root.glob("admin/upgrade_*.md"))
             for line in path.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines
            if line.startswith("- [ ] ") and all(word in line for word in words)]


def is_kept(root: Path, relative: str, content: bytes) -> bool:
    """Whether a file is as it was, where it was or in an Upgrade's folder in admin/removed/."""
    places = [root / relative, *root.glob(f"admin/removed/*-upgrade_*/{relative}")]
    return any(place.is_file() and place.read_bytes() == content for place in places)


def checked(root: Path) -> list[str]:
    """What project.check() says, a line each."""
    with project_on_the_path(root, PROJECT_MODULES):
        return str(project.Project(root).check()).splitlines()


def table_names(root: Path) -> list[str]:
    with project_on_the_path(root, PROJECT_MODULES):
        return [table._name for table in project.Project(root).tables]


def write_run(root: Path, name: str, statements: str) -> str:
    """A Scheduled run, as 8.10's Template gives one, that sends what `statements` says."""
    relative = f"scheduled_runs/{name}/{name}.ipynb"
    (root / relative).parent.mkdir(parents=True, exist_ok=True)
    notebooks.write_notebook(root / relative, [
        ("code", "# parameters\nSTART_FROM: str = \"\""),
        ("code", "# Setup\nimport pathlib\nimport sys\n"
         "sys.path.insert(0, str(pathlib.Path.cwd().parents[1]))\n\n"
         "from sqlglot_composer import FROM, SELECT, project, statement\n"
         "from warehouse import connect, execute, query"),
        ("code", statements),
        ("code", "built = project.build_run(statements, run_values={}, leave_out=[])"),
        ("code", "results = built.run(query, execute)")])
    return relative


# --- Files nothing uses -----------------------------------------------------------------------

# What Git leaves around the two versions of a line, when both were changed.
OURS, THEIRS = "<<<<<<< HEAD\n", f"{'>' * 7} dana\n"


def a_copy_the_file_browser_made(root: Path) -> str:
    copy = "references/mart__job_day - Copy.py"
    (root / copy).write_bytes((root / JOB_DAY_REFERENCE).read_bytes())
    return copy


def a_reference_kept_under_an_old_name(root: Path) -> str:
    old = "references/ops__job_events_old.py"
    (root / old).write_bytes((root / EVENTS_REFERENCE).read_bytes())
    return old


def a_half_typed_reference(root: Path) -> str:
    half = "references/ops__old_events.py"
    write_file(root, half, "from sqlglot_composer import Table\n\n"
               'old_events = Table("ops.old_events", columns={"job_id": "bigint",\n')
    return half


def a_reference_in_another_encoding(root: Path) -> str:
    latin = "references/ops__old_costs.py"
    (root / latin).write_bytes(
        '"""ops.old_costs - créée en 2025."""\nfrom sqlglot_composer import Table\n\n'
        'old_costs = Table("ops.old_costs", columns={"job_id": "bigint"})\n'.encode("cp1252"))
    return latin


def a_copied_table_folder(root: Path) -> str:
    old = "tables/mart__job_day_old/mart__job_day_old.ipynb"
    write_table_notebook(root, old, JOB_DAY_LOGIC)
    return old


def a_table_nobody_filled_in(root: Path) -> str:
    # As 8.10's project.new_table("mart.later") makes one.
    write_file(root, "references/mart__later.py", "from sqlglot_composer import Table\n\n"
               'later = Table(\n    "mart.later",\n    columns={"<COLUMNS>": "string"},\n'
               '    location="/data/team/mart.db/later",\n)\n')
    notebook = "tables/mart__later/mart__later.ipynb"
    write_table_notebook(root, notebook, "# logic\nfrom sqlglot_composer import *\n"
                         "from references.mart__later import later\n"
                         "from references.<SOURCE_NAME> import <SOURCE_TABLE>\n\n"
                         "READS = <READS>\n\n\ndef create():\n"
                         "    return create_table(later, may_exist=True)\n")
    return notebook


def a_table_begun_by_hand(root: Path) -> str:
    # Its variable isn't the table's name, which 9 imports, and it never had any logic.
    write_file(root, "references/mart__spare.py", "from sqlglot_composer import Table\n\n"
               'spare_table = Table("mart.spare", columns={"job_id": "bigint"})\n')
    write_table_notebook(root, "tables/mart__spare/mart__spare.ipynb", "# logic\n")
    return "references/mart__spare.py"


def a_block_nobody_filled_in(root: Path) -> str:
    # As 8.10's project.new_block("spare") makes one.
    spare = "building_blocks/spare.py"
    write_file(root, spare, "from sqlglot_composer import FROM, SELECT, derived, statement\n"
               "from references.<SOURCE_NAME> import <SOURCE_TABLE>\n\n\n"
               "def spare(reads):\n    return derived(\"spare\", statement(\n"
               "        SELECT(<SOURCE_TABLE>.<GROUP_COLUMN>), FROM(<SOURCE_TABLE>)))\n")
    return spare


def a_run_nobody_filled_in(root: Path) -> str:
    # As 8.10's project.new_scheduled_run("adhoc") makes one.
    return write_run(root, "adhoc", "# scheduled\ndef statements():\n    return {\n"
                     '        "<RESULT_NAME>": project.load("<SAVED_TABLE>").'
                     "<LOGIC_FUNCTION>,\n    }")


def a_block_that_reads_a_table_taken_out(root: Path) -> str:
    old = "building_blocks/old_costs.py"
    write_file(root, old, "from sqlglot_composer import FROM, SELECT, statement\n"
               "from references import finance\n\n\ndef old_costs():\n"
               "    return statement(SELECT(finance.costs.id), FROM(finance.costs))\n")
    return old


def a_run_that_loads_a_table_taken_out(root: Path) -> str:
    return write_run(root, "daily_2025", "# scheduled\ndef statements():\n"
                     '    return {"fails": project.load("mart.old_fails").write()}')


def a_block_in_another_encoding(root: Path) -> str:
    latin = "building_blocks/old_owners.py"
    (root / latin).write_bytes("# créé en 2025\nOWNERS = ['Zoé']\n".encode("cp1252"))
    return latin


def a_script_in_another_encoding(root: Path) -> str:
    (root / "old_job.py").write_bytes(
        f"# créé en 2025, plus utilisé\n{EVENTS_IMPORT}".encode("cp1252"))
    return "old_job.py"


def a_workflow_notebook_with_a_conflict(root: Path) -> str:
    notebook = "admin/workflows/promote/promote.ipynb"
    write_file(root, notebook, f'{{\n{OURS} "cells": [\n=======\n "cells": [\n{THEIRS}'
               ' ],\n "metadata": {}, "nbformat": 4, "nbformat_minor": 5\n}\n')
    return notebook


def a_promote_record_with_a_conflict(root: Path) -> str:
    record = "admin/workflows/promote/promoted.json"
    write_file(root, record, f"{OURS}{{}}\n=======\n{{}}\n{THEIRS}")
    return record


LEFTOVERS = [
    a_copy_the_file_browser_made, a_reference_kept_under_an_old_name, a_half_typed_reference,
    a_reference_in_another_encoding, a_copied_table_folder, a_table_nobody_filled_in,
    a_table_begun_by_hand,
    a_block_nobody_filled_in, a_run_nobody_filled_in, a_block_that_reads_a_table_taken_out,
    a_run_that_loads_a_table_taken_out, a_block_in_another_encoding,
    a_script_in_another_encoding, a_workflow_notebook_with_a_conflict,
    a_promote_record_with_a_conflict,
]


def check_left(root: Path, relative: str, content: bytes) -> None:
    """Check that a leftover is as it was, with a box that names it."""
    assert boxes_naming(root, relative), relative
    assert is_kept(root, relative, content), relative
    if relative.split("/")[0] not in FOLDERS_THAT_GO:
        assert (root / relative).read_bytes() == content, relative


@pytest.mark.parametrize("leave", LEFTOVERS, ids=lambda leave: leave.__name__)
def test_a_file_nothing_uses_stops_nothing_and_gets_a_box(
        small: Path, monkeypatch: pytest.MonkeyPatch, leave: Callable[[Path], str]) -> None:
    relative = leave(small)
    content = (small / relative).read_bytes()
    upgrade(small, monkeypatch)
    check_left(small, relative, content)
    assert SINCE in given_by(small, "mart.job_day")


def test_one_of_each_leftover_upgrades_at_the_first_try(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    left = {}
    for leave in LEFTOVERS:
        relative = leave(small)
        left[relative] = (small / relative).read_bytes()
    upgrade(small, monkeypatch)
    for relative, content in left.items():
        check_left(small, relative, content)
    assert {"mart.job_day", "mart.team_day", "ops.job_events"} <= set(table_names(small))
    assert SINCE in given_by(small, "mart.team_day")


def test_a_table_whose_logic_cannot_be_read_still_gives_its_columns_to_the_one_that_reads_it(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # mart.team_day reads mart.job_day by its Table reference alone, so it still works.
    change_cell(small, JOB_DAY, "GROUP_BY(job_events.job_id, job_events.dt),\n    ]",
                "GROUP_BY(job_events.job_id, job_events.dt),\n")
    half_typed = (small / JOB_DAY).read_bytes()
    upgrade(small, monkeypatch)
    check_left(small, JOB_DAY, half_typed)
    assert SINCE in given_by(small, "mart.team_day")


def test_the_first_of_two_logic_cells_is_the_tables_as_it_was(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_cell(small, JOB_DAY, '# logic\n# the one before, kept\nFIRST_DAY = "2025-01-01"\n',
             above_the_logic=False)
    upgrade(small, monkeypatch)
    assert SINCE in given_by(small, "mart.job_day")
    assert boxes_naming(small, JOB_DAY, "# logic")


def test_a_folder_that_holds_only_jupyters_copies_goes_with_the_tables_notebook(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Jupyter hides the copies, so the folder left behind would look empty there.
    copy = "tables/mart__job_day/.ipynb_checkpoints/mart__job_day-checkpoint.ipynb"
    write_file(small, copy, file_text(small, JOB_DAY))
    content = (small / copy).read_bytes()
    upgrade(small, monkeypatch)
    assert not (small / "tables/mart__job_day").exists()
    assert is_kept(small, copy, content)


# --- A log that was edited --------------------------------------------------------------------

SENT = "2026-09-24 06:00:00,write,mart.job_day,daily.ipynb\n"
SENT_LATER = "2026-09-25 06:00:00,write,mart.team_day,daily.ipynb\n"


@pytest.mark.parametrize("edited", [
    f"{SENT}{OURS}{SENT_LATER}=======\n{THEIRS}",
    f"{SENT}{SENT_LATER}9/25/2026 7:10,write,mart.job_day,daily.ipynb\n",
    f"{SENT}\n{SENT_LATER}",
], ids=["a Git conflict", "a time Excel wrote", "a blank line"])
def test_a_log_edited_by_hand_stops_nothing_and_each_row_it_can_read_is_carried(
        small: Path, monkeypatch: pytest.MonkeyPatch, edited: str) -> None:
    write_file(small, "admin/sent.csv", f"{upgrade_files.SENT_HEADER}{edited}")
    content = (small / "admin/sent.csv").read_bytes()
    upgrade(small, monkeypatch)
    assert is_kept(small, "admin/sent.csv", content)
    with (small / "admin/log.csv").open(encoding="utf-8", newline="") as log:
        sent = [(row["when"], row["table"]) for row in csv.DictReader(log)
                if row["kind"] == "sent"]
    assert sent == [("2026-09-24 06:00:00", "mart.job_day"),
                    ("2026-09-25 06:00:00", "mart.team_day")]
    if edited != f"{SENT}\n{SENT_LATER}":
        assert boxes_naming(small, "admin/sent.csv")


def test_a_note_of_yours_in_the_admin_log_stops_nothing(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "admin/admin_log.md", "# Admin log\n\n## Note from Dana\n\n"
               "we ran the 24th again by hand\n")
    content = (small / "admin/admin_log.md").read_bytes()
    upgrade(small, monkeypatch)
    check_left(small, "admin/admin_log.md", content)


# --- Files a working table uses, in the shapes 8.10 ran ---------------------------------------

LATIN = "# -*- coding: cp1252 -*-\n"


def test_a_building_block_in_another_encoding_keeps_it(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    block = small / "building_blocks/recent.py"
    block.write_bytes((f"{LATIN}# les jours de l'équipe\n{EVENTS_IMPORT}"
                       "from sqlglot_composer import at_least\n\n\ndef recent():\n"
                       '    return at_least(job_events.dt, "2026-09-20")\n').encode("cp1252"))
    change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.recent import recent\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)", "recent()")
    upgrade(small, monkeypatch)
    text = block.read_bytes().decode("cp1252")
    assert f"{LATIN}# les jours de l'équipe\n" in text
    assert "references" not in text
    assert SINCE in given_by(small, "mart.job_day")


def test_a_table_reference_in_another_encoding_keeps_its_words(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reference = small / EVENTS_REFERENCE
    text = reference.read_text(encoding="utf-8").replace("one row per event", "un événement")
    reference.write_bytes(f"{LATIN}{text}".encode("cp1252"))
    upgrade(small, monkeypatch)
    with project_on_the_path(small, PROJECT_MODULES):
        project.Project(small).table("ops.job_events")
        assert "un événement" in sys.modules["tables.ops.job_events"].__doc__


def test_a_script_of_yours_in_another_encoding_is_marked_in_it(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = small / "my_counts.py"
    script.write_bytes(f"{LATIN}# créé en 2025\n{EVENTS_IMPORT}".encode("cp1252"))
    upgrade(small, monkeypatch)
    before, mark, after = script.read_bytes().decode("cp1252").partition("# UPGRADE 9.0: ")
    assert mark
    assert before == f"{LATIN}# créé en 2025\n"
    assert after.endswith(f"\n{EVENTS_IMPORT}")


def test_a_reference_that_calls_table_through_the_toolboxs_name_is_carried(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for reference in (EVENTS_REFERENCE, JOB_DAY_REFERENCE):
        text = file_text(small, reference).replace("= Table(", "= sc.Table(")
        write_file(small, reference, text.replace("from sqlglot_composer import Table",
                                                  "import sqlglot_composer as sc"))
    upgrade(small, monkeypatch)
    assert SINCE in given_by(small, "mart.job_day")
    with project_on_the_path(small, PROJECT_MODULES):
        opened = project.Project(small)
        assert isinstance(opened.table("mart.job_day"), SavedTable)
        assert not isinstance(opened.table("ops.job_events"), SavedTable)


def test_a_file_of_constants_in_references_stays_where_it_is(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "references/common.py", FIRST_DAY)
    change_cell(small, JOB_DAY, FIRST_DAY, "from references.common import FIRST_DAY\n")
    upgrade(small, monkeypatch)
    assert file_text(small, "references/common.py") == FIRST_DAY
    assert SINCE in given_by(small, "mart.job_day")
    assert boxes_naming(small, "references/common.py")


SECOND_TABLE = '\nowners = Table("ops.job_owners", columns={"job_id": "bigint"})\n'


def test_a_second_table_in_a_reference_is_named_and_gives_the_hive_it_gave(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_to_file(small, EVENTS_REFERENCE, SECOND_TABLE)
    change_cell(small, JOB_DAY, EVENTS_IMPORT,
                "from references.ops__job_events import job_events, owners\n")
    change_cell(small, JOB_DAY, "FROM(job_events),", "FROM(job_events),\n"
                "        SEMI_JOIN(owners, ON=equals(owners.job_id, job_events.job_id)),")
    content = (small / EVENTS_REFERENCE).read_bytes()
    upgrade(small, monkeypatch)
    assert "ops.job_owners" in given_by(small, "mart.job_day")
    assert boxes_naming(small, EVENTS_REFERENCE, "ops.job_owners")
    assert is_kept(small, EVENTS_REFERENCE, content)


# --- What stops it, all of it named at once ---------------------------------------------------

NOT_FOR_PYTHON = [("ops.2024_runs", "t_2024_runs"), ("raw.global", "t_global")]


def write_source(root: Path, name: str, variable: str) -> str:
    """A Table reference as 8.10's add_references writes one, whose table's name Python can't
    import: the table is in a variable named t_<table>."""
    relative = f"references/{name.replace('.', '__')}.py"
    write_file(root, relative, f'"""{name} - one row per run."""\n\n'
               f"from sqlglot_composer import Table\n\n{variable} = Table(\n"
               f'    "{name}",\n    columns={{"job_id": "bigint", "minutes": "bigint", '
               '"dt": "string"},\n    partitioned_by=["dt"],\n)\n')
    return relative


def write_the_ops_database(root: Path, more: str = "") -> None:
    """references/ops.py, as 8.10 writes it for ops.job_events and ops.2024_runs, then `more`,
    a line of the user's."""
    write_database(root, "ops", ["job_events"])
    add_to_file(root, "references/ops.py",
                f"from references.ops__2024_runs import t_2024_runs\n{more}")


@pytest.mark.parametrize(("name", "variable"), NOT_FOR_PYTHON)
def test_a_table_python_cannot_import_that_nothing_reads_is_archived_with_a_box(
        small: Path, monkeypatch: pytest.MonkeyPatch, name: str, variable: str) -> None:
    relative = write_source(small, name, variable)
    content = (small / relative).read_bytes()
    if name.startswith("ops."):
        # Its Database's file names it, and the logic reads another table through that file.
        write_the_ops_database(small)
        change_cell(small, JOB_DAY, EVENTS_IMPORT, "from references import ops\n")
        change_cell(small, JOB_DAY, "FROM(job_events)", "FROM(ops.job_events)")
        change_cell(small, JOB_DAY, "at_least(job_events.dt", "at_least(ops.job_events.dt")
        change_cell(small, JOB_DAY, "SELECT(job_events.job_id, AS(sum_of(job_events.minutes), "
                    '"minutes"), job_events.dt)', "SELECT(ops.job_events.job_id, "
                    'AS(sum_of(ops.job_events.minutes), "minutes"), ops.job_events.dt)')
        change_cell(small, JOB_DAY, "GROUP_BY(job_events.job_id, job_events.dt)",
                    "GROUP_BY(ops.job_events.job_id, ops.job_events.dt)")
    upgrade(small, monkeypatch)
    assert SINCE in given_by(small, "mart.job_day")
    assert boxes_naming(small, name)
    assert is_kept(small, relative, content)
    assert not (small / relative).exists()
    assert name not in table_names(small)


def read_in_a_tables_logic(root: Path) -> None:
    change_cell(root, JOB_DAY, EVENTS_IMPORT,
                "from references.raw__global import t_global as job_events\n")


def read_in_a_building_block_a_table_imports(root: Path) -> None:
    write_file(root, "building_blocks/runs.py", "from references.raw__global import t_global\n")
    change_cell(root, JOB_DAY, EVENTS_IMPORT,
                "from building_blocks.runs import t_global as job_events\n")


def read_in_a_scheduled_run(root: Path) -> None:
    write_run(root, "daily", "# scheduled\nfrom references.raw__global import t_global\n\n\n"
              'def statements():\n    return {"runs": statement(SELECT(t_global.job_id), '
              "FROM(t_global, reads_all_partitions=True))}")


@pytest.mark.parametrize("read", [
    read_in_a_tables_logic, read_in_a_building_block_a_table_imports, read_in_a_scheduled_run,
], ids=lambda read: read.__name__)
def test_a_table_python_cannot_import_that_something_reads_is_refused_with_a_view_to_make(
        small: Path, monkeypatch: pytest.MonkeyPatch, read: Callable[[Path], None]) -> None:
    write_source(small, "raw.global", "t_global")
    read(small)
    said = refused(small, monkeypatch)
    assert "raw.global" in said
    assert " view" in said


def test_a_script_of_yours_that_reads_such_a_table_is_named_in_its_box(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # It stops nothing: no import from references/ in a script of yours works in 9.
    relative = write_source(small, "raw.global", "t_global")
    write_file(small, "weekly.py", "from references.raw__global import t_global\n")
    upgrade(small, monkeypatch)
    assert boxes_naming(small, relative, "weekly.py reads it")
    assert not boxes_naming(small, relative, "Nothing that works reads it")
    assert "# UPGRADE 9.0:" in file_text(small, "weekly.py")


YEARLY = "tables/mart__2024_fails/mart__2024_fails.ipynb"
YEARLY_LOGIC = """# logic
from sqlglot_composer import *
from references.mart__2024_fails import t_2024_fails


def write():
    return statement(INSERT_OVERWRITE(t_2024_fails), SELECT(t_2024_fails.job_id),
                     FROM(t_2024_fails, reads_all_partitions=True))
"""


def write_the_yearly_table(root: Path, logic: str) -> str:
    """mart.2024_fails, a table of the user's own whose name Python can't import, with its
    notebook, its Hive and a note of theirs beside it."""
    write_table_notebook(root, YEARLY, logic)
    write_file(root, "tables/mart__2024_fails/mart__2024_fails.hql", "SELECT 1\n")
    write_file(root, "tables/mart__2024_fails/notes.txt", "asked by the ops team\n")
    return write_source(root, "mart.2024_fails", "t_2024_fails")


def read_the_yearly_table(root: Path) -> None:
    change_cell(root, TEAM_DAY, FIRST_DAY,
                f"{FIRST_DAY}from references.mart__2024_fails import t_2024_fails\n")


@pytest.mark.parametrize("logic", [YEARLY_LOGIC, "# logic\n"], ids=["works", "blank"])
def test_a_table_of_yours_python_cannot_import_that_nothing_reads_is_archived_whole(
        small: Path, monkeypatch: pytest.MonkeyPatch, logic: str) -> None:
    relative = write_the_yearly_table(small, logic)
    files = [relative, *(path.relative_to(small).as_posix()
                         for path in (small / YEARLY).parent.iterdir())]
    before = {file: (small / file).read_bytes() for file in files}
    upgrade(small, monkeypatch)
    for file, content in before.items():
        assert is_kept(small, file, content), file
        assert not (small / file).exists(), file
    assert not (small / YEARLY).parent.exists()
    [box] = boxes_naming(small, relative, "tables/mart__2024_fails/", "warehouse")
    assert ("ALTER TABLE" in box) == (logic == YEARLY_LOGIC)
    assert boxes_naming(small, "tables/mart__2024_fails/mart__2024_fails.hql", "scheduler")
    assert "mart.2024_fails" not in table_names(small)
    assert SINCE in given_by(small, "mart.team_day")


@pytest.mark.parametrize(("logic", "step"), [
    (YEARLY_LOGIC, "RENAME TO mart.t_2024_fails"), ("# logic\n", "CREATE VIEW")],
    ids=["works", "blank"])
def test_a_table_of_yours_python_cannot_import_that_something_reads_is_refused(
        small: Path, monkeypatch: pytest.MonkeyPatch, logic: str, step: str) -> None:
    # A view of a table 8.x wrote would keep the rows it has: nothing would write it.
    write_the_yearly_table(small, logic)
    read_the_yearly_table(small)
    said = refused(small, monkeypatch)
    assert "mart.2024_fails" in said
    assert step in said


def test_a_table_of_yours_python_cannot_import_that_run_tables_writes_is_refused(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A scheduler may run it, and would write the table no more without a word.
    write_the_yearly_table(small, YEARLY_LOGIC)
    notebooks.write_notebook(small / "admin/run_tables.ipynb", [
        ("code", "from sqlglot_composer import project\nfrom warehouse import execute\n"
         "project.run_tables(execute=execute)")])
    said = refused(small, monkeypatch)
    assert "mart.2024_fails" in said
    assert "admin/run_tables.ipynb" in said


def test_a_table_that_works_under_another_name_in_its_file_is_refused(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, JOB_DAY_REFERENCE,
               file_text(small, JOB_DAY_REFERENCE).replace("job_day = Table(", "days = Table("))
    change_cell(small, JOB_DAY, "import job_day\n", "import days as job_day\n")
    change_cell(small, TEAM_DAY, "import job_day\n", "import days as job_day\n")
    said = refused(small, monkeypatch)
    assert "gives mart.job_day the name days" in said


def test_a_name_of_yours_in_a_databases_file_is_refused_with_where_to_move_it(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 9 has no such file, and 8.10 wrote it, so the name has nowhere to stay.
    write_database(small, "ops", ["job_events"])
    add_to_file(small, "references/ops.py", 'from sqlglot_composer import more_than\n'
                "long_ones = more_than(job_events.minutes, 60)\n")
    change_cell(small, JOB_DAY, EVENTS_IMPORT,
                "from references.ops import job_events, long_ones\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                "at_least(job_events.dt, FIRST_DAY), long_ones")
    said = refused(small, monkeypatch)
    assert "references/ops.py" in said
    assert "long_ones" in said
    assert "building_blocks/" in said


def test_one_refusal_names_every_file_that_stops_it_each_with_its_step(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name, variable in NOT_FOR_PYTHON:
        write_source(small, name, variable)
    write_the_ops_database(small, "from sqlglot_composer import more_than\n"
                           "long_ones = more_than(job_events.minutes, 60)\n")
    read_in_a_tables_logic(small)
    change_cell(small, TEAM_DAY, FIRST_DAY, f"{FIRST_DAY}"
                "from references.ops__2024_runs import t_2024_runs\n"
                "from references.ops import long_ones\n")
    said = refused(small, monkeypatch)
    for name, _ in NOT_FOR_PYTHON:
        assert name in said
    assert " view" in said
    assert "long_ones" in said
    assert "building_blocks/" in said


# --- What 8.10 knew, which 9 keeps elsewhere --------------------------------------------------


def promote_on_8_10(root: Path, dev: str, prod: str) -> None:
    """A prod copy of `dev` named `prod`, and its record, as 8.10's promote leaves them."""
    stem, prod_stem = dev.replace(".", "__"), prod.replace(".", "__")
    table, prod_table = dev.split(".")[1], prod.split(".")[1]

    def in_prod(text: str) -> str:
        for old, new in ((f"references.{stem} import {table}",
                          f"references.{prod_stem} import {prod_table}"),
                         (f'"{dev}"', f'"{prod}"'),
                         (f"{table} = Table", f"{prod_table} = Table"),
                         (f"({table},", f"({prod_table},"), (f"({table})", f"({prod_table})"),
                         (f"mart.db/{table}", f"gold.db/{prod_table}")):
            text = text.replace(old, new)
        return text

    reference = in_prod(file_text(root, f"references/{stem}.py"))
    write_file(root, f"references/{prod_stem}.py", reference)
    cells = notebooks.read_cells(root / f"tables/{stem}/{stem}.ipynb")
    notebook = f"tables/{prod_stem}/{prod_stem}.ipynb"
    (root / notebook).parent.mkdir(parents=True)
    notebooks.write_notebook(root / notebook, [(kind, in_prod(text)) for kind, text in cells])
    with (root / "admin/registry.csv").open("a", encoding="utf-8") as registry:
        for kind in ("reference", "table_folder"):
            registry.write(f"{kind},{prod},2026-09-25 06:00:00,\n")
    path = root / upgrade_files.PROMOTED
    record = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    record[prod] = {
        "dev": dev, "blocks": {}, "seeded": False, "writes_when_promoted": 0,
        "dev_code": upgrade_files.dev_code_hash(root, dev),
        "reference": upgrade_files.reference_hash(reference),
        "files": {notebook: upgrade_files.content_hash((root / notebook).read_bytes())}}
    write_file(root, upgrade_files.PROMOTED.as_posix(), json.dumps(record, indent=1))


@pytest.fixture
def promoted(small: Path) -> Path:
    """The small Project once 8.10 promoted mart.job_day, and mart.team_day by another name."""
    write_file(small, "admin/databases.py",
               'DEV = {"database": "mart", "location_root": "/data/team"}\n'
               'PROD = {"database": "gold", "location_root": "/data/team"}\n')
    promote_on_8_10(small, "mart.job_day", "gold.job_day")
    promote_on_8_10(small, "mart.team_day", "gold.team_daily")
    return small


def lines_on_hand_edits(root: Path) -> list[str]:
    """The files project.check() says were edited by hand after promote wrote them."""
    return [line.split()[0] for line in checked(root) if "edited by hand" in line]


def test_a_prod_copy_of_another_name_is_named_beside_its_dev_table(
        promoted: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    upgrade(promoted, monkeypatch)
    [box] = boxes_naming(promoted, "gold.team_daily", "mart.team_day")
    assert "promote" in box
    assert not boxes_naming(promoted, "gold.job_day", "mart.job_day")


def test_a_prod_copy_edited_by_hand_on_8_10_is_still_named_by_check(
        promoted: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    change_cell(promoted, "tables/gold__job_day/gold__job_day.ipynb",
                "WHERE(at_least(job_events.dt, FIRST_DAY))",
                "WHERE(at_least(job_events.dt, FIRST_DAY), at_least(job_events.minutes, 1))")
    upgrade(promoted, monkeypatch)
    assert lines_on_hand_edits(promoted) == ["tables/gold/job_day.py"]


def test_a_prod_copy_whose_notebook_was_only_run_and_saved_is_not_said_to_be_edited(
        promoted: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # As Jupyter saves one: its outputs, its counts, its own metadata and an order of its own.
    path = promoted / "tables/gold__job_day/gold__job_day.ipynb"
    saved = json.loads(path.read_text(encoding="utf-8"))
    for number, cell in enumerate(saved["cells"], start=1):
        if cell["cell_type"] == "code":
            cell["execution_count"] = number
            cell["outputs"] = [{"name": "stdout", "output_type": "stream", "text": ["Ran.\n"]}]
    saved["metadata"]["language_info"]["version"] = "3.13.1"
    path.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    upgrade(promoted, monkeypatch)
    assert lines_on_hand_edits(promoted) == []


@pytest.mark.parametrize(("before", "now"), [
    ("", ""), ("FIRST_DAY))", "FIRST_DAY), at_least(job_events.minutes, 1))"),
    ("connect(my_connection)", "connect(my_connection)\nimport os\nos.environ['DAY'] = '1'"),
], ids=["the_connection_alone", "its_logic_too", "a_line_more_in_its_setup_cell"])
def test_a_prod_copy_is_said_to_be_edited_for_more_than_its_connection(
        promoted: Path, monkeypatch: pytest.MonkeyPatch, before: str, now: str) -> None:
    notebook = "tables/gold__job_day/gold__job_day.ipynb"
    connects = "from warehouse import connect\nconnect(...)  # your connection"
    for each in ("tables/mart__job_day/mart__job_day.ipynb", notebook):
        cells = notebooks.read_cells(promoted / each)
        notebooks.write_notebook(promoted / each, [("code", connects), *cells])
    path = promoted / upgrade_files.PROMOTED
    record = json.loads(path.read_text(encoding="utf-8"))
    record["gold.job_day"]["files"][notebook] = upgrade_files.content_hash(
        (promoted / notebook).read_bytes())
    write_file(promoted, upgrade_files.PROMOTED.as_posix(), json.dumps(record))
    change_cell(promoted, notebook, "connect(...)", "connect(my_connection)")
    if now:
        change_cell(promoted, notebook, before, now)
    upgrade(promoted, monkeypatch)
    assert lines_on_hand_edits(promoted) == (["tables/gold/job_day.py"] if now else [])


def test_a_prod_copy_edited_by_hand_after_the_upgrade_is_named_by_check(
        promoted: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    upgrade(promoted, monkeypatch)
    assert lines_on_hand_edits(promoted) == []
    add_to_file(promoted, "tables/gold/team_daily.py", "\n# a hot fix\n")
    assert lines_on_hand_edits(promoted) == ["tables/gold/team_daily.py"]


ORIGINAL = ("INSERT OVERWRITE TABLE fails PARTITION (dt)\n"
            "SELECT job_id, minutes, dt FROM job_events WHERE minutes > 5\n")
COMPARE = ("# mart.fails against ops.fails\n\n## Every Partition\n\n"
           "Passed: the same rows, 3 each.\nCompared at 2026-09-24 07:00:00.\n")


@pytest.fixture
def converted(small: Path) -> Path:
    """The small Project once 8.10 converted a script, `project.convert("raj", files=[...],
    query=query, database="ops")`, into mart.fails and compared its rows."""
    write_reference(small, "mart.fails", "failure", {
        "job_id": "bigint", "minutes": "bigint", "dt": "string"}, ["job_id"], HISTORY)
    write_table_notebook(small, "tables/mart__fails/mart__fails.ipynb", (
        "# logic\nfrom sqlglot_composer import *\nfrom references.mart__fails import fails\n"
        f"{EVENTS_IMPORT}\n\ndef create():\n    return create_table(fails, may_exist=True)\n"
        "\n\ndef write():\n    return statement(\n        INSERT_OVERWRITE(fails),\n"
        "        SELECT(job_events.job_id, job_events.minutes, job_events.dt),\n"
        "        FROM(job_events, reads_all_partitions=True),\n"
        "        WHERE(more_than(job_events.minutes, 5)))\n"))
    in_dev = ORIGINAL.replace("TABLE fails", "TABLE mart.fails").replace("job_events",
                                                                         "ops.job_events")
    folder = "tables/mart__fails/conversion"
    script = "admin/workflows/convert/fails.hql"
    index = "admin/workflows/convert/finished/raj/batch.md"
    for relative, text in {
            f"{folder}/statement.hql": ORIGINAL, f"{folder}/in_dev.hql": in_dev,
            f"{folder}/compare.md": COMPARE, script: ORIGINAL,
            index: f"# Batch raj\n\n1 script, each read where it is: {script}. Each table they "
            "write is a Saved table in the Dev Database, mart.\n\n## Tables\n\n"
            "- ops.fails: mart.fails, tables/mart__fails/\n\n"
            "## Each statement, in the order they run\n\n"
            "1. fails.hql line 1, `INSERT OVERWRITE TABLE fails PARTITION (dt) SELECT...`: "
            "mart.fails, written by its notebook\n"}.items():
        write_file(small, relative, text)
    written = [index, "references/mart__fails.py", f"{folder}/statement.hql",
               f"{folder}/in_dev.hql", "tables/mart__fails/mart__fails.ipynb"]
    write_file(small, "admin/workflows/convert/finished/raj/written.json", json.dumps({
        "files": {path.replace("/finished", ""):
                  upgrade_files.content_hash((small / path).read_bytes()) for path in written},
        "originals": {"mart.fails": "ops.fails"}, "seeded": [], "tables": ["mart.fails"]}))
    return small


def test_a_converted_tables_script_and_compare_report_are_beside_its_file(
        converted: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    upgrade(converted, monkeypatch)
    assert file_text(converted, "tables/mart/fails.original.hql").endswith(ORIGINAL)
    assert file_text(converted, "tables/mart/fails.compare.md") == COMPARE


def test_a_table_converted_on_8_10_compares_with_its_original_in_the_scripts_database(
        converted: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    upgrade(converted, monkeypatch)
    asked: list[str] = []

    def query(hive: str) -> pd.DataFrame:
        asked.append(hive)
        if hive.startswith("SHOW PARTITIONS"):
            return pd.DataFrame({"partition": ["dt=2026-09-24"]})
        return pd.DataFrame()

    with project_on_the_path(converted, PROJECT_MODULES):
        opened = project.Project(converted)
        onboarding.compare(opened.table("mart.fails"), query=query)
    assert any("ops.fails" in hive for hive in asked)
    assert not any("default." in hive for hive in asked)


def test_each_hive_file_that_moved_is_in_one_box_by_its_old_path_and_its_new(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    moved = {"tables/mart__job_day/mart__job_day.hql": "tables/mart/job_day.hql",
             "tables/mart__job_day/mart__job_day.hivevars": "tables/mart/job_day.hivevars",
             "tables/mart__team_day/mart__team_day.hql": "tables/mart/team_day.hql"}
    for old in moved:
        write_file(small, old, "SELECT 1\n")
    upgrade(small, monkeypatch)
    paths = [path for pair in moved.items() for path in pair]
    assert len(boxes_naming(small, *paths)) == 1
    assert len(boxes_naming(small, ".hql")) == 1


# --- Folders that hold other code -------------------------------------------------------------

NOT_THE_PROJECTS = {
    "a hidden folder": (".venv/Lib/site-packages/lib/tool.py", ""),
    "an environment": ("my_env/Lib/site-packages/lib/tool.py", "my_env/pyvenv.cfg"),
    "another Toolbox": ("sqlglot_composer_810/tool.py", "sqlglot_composer_810/version.txt"),
}
OTHER_CODE = ("# UPGRADE 8.9: say which call this is\n"
              "from sqlglot_composer import project\n"
              f"{EVENTS_IMPORT}\nproject.promote('mart.job_day')\n"
              "client.upload('/data', 'extract.csv', overwrite=True)\n")


@pytest.mark.parametrize("where", NOT_THE_PROJECTS)
def test_a_folder_of_other_code_is_passed_over(
        small: Path, monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    relative, known_by = NOT_THE_PROJECTS[where]
    write_file(small, relative, OTHER_CODE)
    if known_by:
        write_file(small, known_by, "sqlglot Composer 8.10\n"
                   "exported 2026-11-29 17:37 from dev commit 56e8365\n")
    upgrade(small, monkeypatch)
    assert file_text(small, relative) == OTHER_CODE
    assert not boxes_naming(small, relative)
    assert not any(relative in line for line in checked(small))


def test_a_folder_of_yours_with_a_version_file_of_its_own_is_still_searched(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "team_lib/version.txt", "1.2\n")
    write_file(small, "team_lib/counts.py", EVENTS_IMPORT)
    upgrade(small, monkeypatch)
    assert boxes_naming(small, "team_lib/counts.py")


def test_overwrite_true_of_another_library_is_no_ones_to_change(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = ("from hdfs import InsecureClient\n\n"
              'client = InsecureClient("http://namenode:50070")\n'
              'client.upload("/data/landing", "extract.csv", overwrite=True)\n')
    write_file(small, "push_files.py", script)
    upgrade(small, monkeypatch)
    assert file_text(small, "push_files.py") == script


def test_no_mark_gives_an_overwrite_answer_9_refuses(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "convert_again.py", "from sqlglot_composer import project\n\n"
               'project.convert("raj", files=["fails.hql"], overwrite=True)\n')
    upgrade(small, monkeypatch)
    text = file_text(small, "convert_again.py")
    assert "# UPGRADE 9.0: " in text
    assert "all_files" not in text
    assert not boxes_naming(small, "all_files")


# --- A Database typed in capitals (ticket 93) -------------------------------------------------

RUN_COLUMNS = {"job_id": "bigint", "dt": "string"}
READS_RUNS = """from sqlglot_composer import FROM, SELECT, statement
from references.OPS__job_runs import job_runs


def runs():
    return statement(SELECT(job_runs.job_id), FROM(job_runs, reads_all_partitions=True))
"""


def no_file_reads_the_runs(root: Path) -> str:
    return ""


def a_table_reads_the_runs(root: Path) -> str:
    change_cell(root, TEAM_DAY, FIRST_DAY, f"{FIRST_DAY}{READS_RUNS}")
    return "tables/mart/team_day.py"


def a_building_block_reads_the_runs(root: Path) -> str:
    write_file(root, "building_blocks/runs.py", READS_RUNS)
    return "building_blocks/runs.py"


def a_scheduled_run_reads_the_runs(root: Path) -> str:
    return write_run(root, "daily", READS_RUNS)


def your_script_reads_the_runs(root: Path) -> str:
    write_file(root, "count_runs.py", READS_RUNS)
    return "count_runs.py"


def database_folders(root: Path) -> list[str]:
    """Each Database's folder in tables/, in the letters the disk keeps it in."""
    return sorted(path.name for path in (root / "tables").iterdir()
                  if path.is_dir() and path.name != "__pycache__")


@pytest.mark.parametrize("read", [
    no_file_reads_the_runs, a_table_reads_the_runs, a_building_block_reads_the_runs,
    a_scheduled_run_reads_the_runs, your_script_reads_the_runs])
def test_a_database_typed_in_two_cases_has_one_folder_in_small_letters(
        small: Path, monkeypatch: pytest.MonkeyPatch, read: Callable[[Path], str]) -> None:
    write_reference(small, "OPS.job_runs", "run", RUN_COLUMNS, ["job_id"])
    reader = read(small)
    upgrade(small, monkeypatch)
    assert database_folders(small) == ["mart", "ops"]
    assert '"OPS.job_runs"' in file_text(small, "tables/ops/job_runs.py")
    if reader:
        assert "from tables.ops.job_runs import job_runs" in file_text(small, reader)


def test_a_name_typed_in_capitals_stays_so_in_the_hive(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_reference(small, "OPS.Job_Owners", "job", RUN_COLUMNS, ["job_id"])
    change_cell(small, TEAM_DAY, FIRST_DAY, FIRST_DAY + READS_RUNS.replace(
        "OPS__job_runs", "OPS__Job_Owners").replace("job_runs", "Job_Owners"))
    upgrade(small, monkeypatch)
    assert database_folders(small) == ["mart", "ops"]
    assert "FROM OPS.Job_Owners" in given_by(small, "mart.team_day", "runs")
    assert SINCE in given_by(small, "mart.team_day")


def test_a_table_named_in_capitals_is_one_of_the_projects_tables_as_any_other(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_reference(small, "OPS.job_runs", "run", RUN_COLUMNS, ["job_id"])
    upgrade(small, monkeypatch)
    assert checked(small)[-1] == "Nothing to do: 4 tables checked."
    with project_on_the_path(small, PROJECT_MODULES):
        opened = project.Project(small)
        assert opened.table("ops.job_runs")._name == "OPS.job_runs"
        opened.refresh_reference_sheet()
    with (small / "tables/reference_sheet.csv").open(encoding="utf-8", newline="") as sheet:
        named = {row["table"].lower() for row in csv.DictReader(sheet)}
    assert "ops.job_runs" in named


def test_one_table_in_two_files_stops_the_upgrade_with_what_to_do(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Two such files are on a disk that tells capitals apart, as Linux's does.
    other = "references/OPS__job_events.py"
    if (small / other).is_file():
        pytest.skip("this disk reads OPS__job_events.py and ops__job_events.py as one file")
    write_file(small, other, file_text(small, EVENTS_REFERENCE).replace(
        '"ops.job_events"', '"OPS.job_events"'))
    change_cell(small, TEAM_DAY, FIRST_DAY,
                f"{FIRST_DAY}from references.OPS__job_events import job_events\n")
    said = refused(small, monkeypatch)
    assert other in said
    assert EVENTS_REFERENCE in said
    assert "tables/ops/job_events.py" in said

    # "Keep one of the two files, and write its name in each import of the other."
    (small / other).unlink()
    change_cell(small, TEAM_DAY, "references.OPS__job_events", "references.ops__job_events")
    upgrade(small, monkeypatch)
    assert database_folders(small) == ["mart", "ops"]
    # Windows writes the snapshots, and skips this test, so they can't know what it shows.
    snapshot_recorder.texts_made_by_this_test.clear()


KINDS_LOGIC = """# logic
from sqlglot_composer import *
from references.MART_DEV__kinds import kinds
{read}

def create():
    return create_table(kinds, may_exist=True)


def write():
    return statement(INSERT_OVERWRITE(kinds), SELECT({table}.job_id, {table}.dt),
                     FROM({table}, reads_all_partitions=True))
"""


@pytest.mark.parametrize("reads", ["mart_dev.lookup", "ops.job_events"])
def test_a_dev_database_typed_in_capitals_upgrades_and_takes_the_next_conversion(
        small: Path, monkeypatch: pytest.MonkeyPatch, reads: str) -> None:
    # 8.10's convert spelled its own tables as DEV does, and each it read in small letters.
    write_file(small, "admin/databases.py",
               'DEV = {"database": "MART_DEV", "location_root": "/data/team"}\n'
               'PROD = {"database": "mart_prod", "location_root": "/data/team"}\n')
    if reads == "mart_dev.lookup":
        write_reference(small, reads, "job", RUN_COLUMNS, ["job_id"])
    write_reference(small, "MART_DEV.kinds", "job and day", RUN_COLUMNS, ["job_id"], HISTORY)
    write_table_notebook(small, "tables/MART_DEV__kinds/MART_DEV__kinds.ipynb",
                         KINDS_LOGIC.format(
                             table=reads.split(".")[1],
                             read=f"from references.{reads.replace('.', '__')} import "
                                  f"{reads.split('.')[1]}\n"))
    upgrade(small, monkeypatch)
    assert database_folders(small) == ["mart", "mart_dev", "ops"]

    monkeypatch.chdir(small / "admin")
    with project_on_the_path(small, PROJECT_MODULES):
        onboarding.convert("late", "SELECT k.job_id, k.dt FROM mart_dev.kinds k")
        late = importlib.import_module("tables.mart_dev.late")
        assert "MART_DEV.kinds" in to_hive(late.preview())


# --- A name references/__init__.py gives (ticket 93) ------------------------------------------

LONG_ONES = "LONG = 60\n"


@pytest.mark.parametrize("reader", ["a table's logic", "a Building block"])
def test_a_name_from_a_references_init_file_of_yours_is_refused_with_the_line_to_write(
        small: Path, monkeypatch: pytest.MonkeyPatch, reader: str) -> None:
    write_file(small, "references/__init__.py",
               "from references.ops__job_events import job_events, LONG\n")
    add_to_file(small, EVENTS_REFERENCE, LONG_ONES)
    line, working = ("from references import job_events, LONG\n",
                     "from references.ops__job_events import job_events, LONG\n")
    if reader == "a table's logic":
        change_cell(small, JOB_DAY, EVENTS_IMPORT, line)
    else:
        write_file(small, "building_blocks/long.py", (
            f"from sqlglot_composer import more_than\n{line}\n"
            "is_long = more_than(job_events.minutes, LONG)\n"))
        change_cell(small, JOB_DAY, FIRST_DAY,
                    f"{FIRST_DAY}from building_blocks.long import is_long\n")
    said = refused(small, monkeypatch)
    assert working.strip() in said
    # job_events is a table there, so job_events.jobs names nothing.
    assert "job_events.jobs" not in said
    assert "without a table name" not in said

    if reader == "a table's logic":
        change_cell(small, JOB_DAY, line, working)
    else:
        block = file_text(small, "building_blocks/long.py")
        write_file(small, "building_blocks/long.py", block.replace(line, working))
    upgrade(small, monkeypatch)
    assert SINCE in given_by(small, "mart.job_day")


def test_a_star_import_of_a_references_init_file_of_yours_is_refused_with_the_line_to_write(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "references/__init__.py", "from .ops__job_events import job_events\n")
    change_cell(small, JOB_DAY, EVENTS_IMPORT, "from references import *\n")
    working = "from references.ops__job_events import job_events"
    assert working in refused(small, monkeypatch)

    change_cell(small, JOB_DAY, "from references import *", working)
    upgrade(small, monkeypatch)
    assert SINCE in given_by(small, "mart.job_day")


def test_a_name_references_never_gave_is_said_to_be_no_database(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    change_cell(small, JOB_DAY, EVENTS_IMPORT, "from references import job_events\n")
    upgrade(small, monkeypatch)
    [box] = boxes_naming(small, JOB_DAY)
    assert "references/ has no" in box
    assert "job_events" in box
    assert "without a table name" not in box


# --- Every loop of imports at once (ticket 93) ------------------------------------------------

# As 8.10's project.new_run_value("latest_job_day", latest_partition="mart.job_day.dt") and one
# for mart.team_day leave the one file they share.
RUN_VALUES = """from sqlglot_composer import latest_partition
from references.mart__job_day import job_day
from warehouse import query
from references.mart__team_day import team_day


def latest_job_day():
    return latest_partition(job_day.dt, query)


def latest_team_day():
    return latest_partition(team_day.dt, query)
"""
RUN_VALUES_FILE = "building_blocks/run_values.py"


def import_in_the_logic(root: Path, notebook: str, line: str) -> None:
    change_cell(root, notebook, "from sqlglot_composer import *\n",
                f"from sqlglot_composer import *\n{line}\n")


def test_one_refusal_names_each_table_in_a_loop_through_one_building_block(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, RUN_VALUES_FILE, RUN_VALUES)
    import_in_the_logic(small, JOB_DAY,
                        "from building_blocks.run_values import latest_job_day")
    import_in_the_logic(small, TEAM_DAY,
                        "from building_blocks.run_values import latest_team_day")
    said = refused(small, monkeypatch)
    assert f"{RUN_VALUES_FILE} imports mart.job_day" in said
    assert f"{RUN_VALUES_FILE} imports mart.team_day" in said

    # "Move one of these imports inside the function that uses it", for each.
    moved = RUN_VALUES
    for name in ("job_day", "team_day"):
        line = f"from references.mart__{name} import {name}\n"
        moved = moved.replace(line, "").replace(f"def latest_{name}():\n",
                                                f"def latest_{name}():\n    {line}")
    write_file(small, RUN_VALUES_FILE, moved)
    upgrade(small, monkeypatch)
    assert SINCE in given_by(small, "mart.team_day")


def test_one_refusal_names_each_loop_that_shares_no_file(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_reference(small, "mart.costs", "day", RUN_COLUMNS, ["dt"], HISTORY)
    write_table_notebook(small, "tables/mart__costs/mart__costs.ipynb", (
        f"# logic\nfrom sqlglot_composer import *\n{EVENTS_IMPORT}"
        "from references.mart__costs import costs\n\n\ndef write():\n"
        "    return statement(INSERT_OVERWRITE(costs), SELECT(job_events.job_id,\n"
        "                     job_events.dt), FROM(job_events, reads_all_partitions=True))\n"))
    looped = {"team_day": TEAM_DAY, "costs": "tables/mart__costs/mart__costs.ipynb"}
    for name, notebook in looped.items():
        write_file(small, f"building_blocks/{name}s.py", (
            f"from references.mart__{name} import {name}\n\nDAYS_KEPT = 30\n\n\n"
            f"def day_column():\n    return {name}.dt\n"))
        import_in_the_logic(small, notebook,
                            f"from building_blocks.{name}s import DAYS_KEPT")
    said = refused(small, monkeypatch)
    for name in looped:
        assert f"building_blocks/{name}s.py imports mart.{name}" in said

    for name in looped:
        write_file(small, f"building_blocks/{name}s.py", (
            f"DAYS_KEPT = 30\n\n\ndef day_column():\n"
            f"    from references.mart__{name} import {name}\n    return {name}.dt\n"))
    upgrade(small, monkeypatch)
    assert SINCE in given_by(small, "mart.team_day")


# --- A converted table that never worked (ticket 93) ------------------------------------------

ORDERS_REFERENCE = "references/mart__orders.py"
ORDERS = "tables/mart__orders/mart__orders.ipynb"
# What 8.10's convert wrote for a script that reads sales.orders under its own name, with
# rename={"team_x.orders": "orders"}: the source takes the place of the table's own name, so
# create() and write() are given sales.orders, which has no location=, and stop.
ORDERS_LOGIC = """# logic
from sqlglot_composer import *
from references import sales
from references.mart__orders import orders  # the Saved table's own Table reference

orders = sales.orders


def rows():
    return [SELECT(orders.job_id, orders.dt), FROM(orders, reads_all_partitions=True)]


def create():
    return create_table(orders, may_exist=True)


def preview():
    return statement(*rows())


def write():
    return statement(INSERT_OVERWRITE(orders), *rows())
"""


@pytest.fixture
def never_worked(small: Path) -> Path:
    """The small Project with a converted table whose create() and write() never worked."""
    write_reference(small, "sales.orders", "order", RUN_COLUMNS, ["job_id"])
    source = file_text(small, "references/sales__orders.py")
    write_file(small, "references/sales__orders.py", "\n".join(
        line for line in source.split("\n") if "location=" not in line))
    write_database(small, "sales", ["orders"])
    write_reference(small, "mart.orders", "order", RUN_COLUMNS, ["job_id"], HISTORY)
    write_table_notebook(small, ORDERS, ORDERS_LOGIC)
    write_file(small, "tables/mart__orders/conversion/statement.hql", "SELECT 1\n")
    return small


def test_a_converted_table_that_never_worked_and_nothing_reads_is_archived_with_a_box(
        never_worked: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = {relative: (never_worked / relative).read_bytes() for relative in (
        ORDERS_REFERENCE, ORDERS, "tables/mart__orders/conversion/statement.hql")}
    upgrade(never_worked, monkeypatch)
    for relative, content in files.items():
        assert not (never_worked / relative).exists()
        [archived] = never_worked.glob(f"admin/removed/*-upgrade_9.0/{relative}")
        assert archived.read_bytes() == content
    assert "mart.orders" not in table_names(never_worked)
    assert boxes_naming(never_worked, "mart.orders", "admin/removed/")
    assert SINCE in given_by(never_worked, "mart.job_day")


def test_a_converted_table_that_never_worked_is_converted_again_as_its_box_says(
        never_worked: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(never_worked, "tables/mart__orders/conversion/statement.hql", (
        "INSERT OVERWRITE TABLE team_x.orders\n"
        "SELECT orders.job_id, orders.dt FROM sales.orders;\n"))
    write_file(never_worked, "admin/databases.py",
               'DEV = {"database": "mart", "location_root": "/data/team"}\n'
               'PROD = {"database": "mart_prod", "location_root": "/data/team"}\n')
    upgrade(never_worked, monkeypatch)
    [box] = boxes_naming(never_worked, "mart.orders", "admin/removed/")
    [(name, script)] = re.findall(
        r'onboarding\.convert\("(\w+)", file="([^"]+)", query=query\)', box)
    monkeypatch.chdir(never_worked / "admin")  # where admin/onboarding.ipynb runs
    with project_on_the_path(never_worked, PROJECT_MODULES):
        onboarding.convert(name, file=script)
    assert "FROM sales.orders" in given_by(never_worked, "mart.orders_team_x", "preview")


def test_a_table_that_never_worked_and_has_no_script_is_made_by_hand_as_its_box_says(
        never_worked: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (never_worked / "tables/mart__orders/conversion/statement.hql").unlink()
    upgrade(never_worked, monkeypatch)
    [box] = boxes_naming(never_worked, "mart.orders", "admin/removed/")
    assert "make tables/mart/orders.py: the text of its Table reference" in box
    [archive] = never_worked.glob("admin/removed/*-upgrade_9.0")
    reference = file_text(archive, ORDERS_REFERENCE)
    [(_, logic)] = [cell for cell in notebooks.read_cells(archive / ORDERS)
                    if cell[1].startswith("# logic")]
    for old, new in (("orders = sales.orders\n", ""),
                     ("from references import sales",
                      "from tables.sales.orders import orders as source"),
                     ("from references.mart__orders import orders", ""),
                     ("orders.job_id, orders.dt", "source.job_id, source.dt"),
                     ("FROM(orders,", "FROM(source,")):
        logic = logic.replace(old, new)
    write_file(never_worked, "tables/mart/orders.py",
               re.sub(r"\bTable\b", "SavedTable", reference) + logic)
    hive = given_by(never_worked, "mart.orders")
    assert "INSERT OVERWRITE TABLE mart.orders" in hive
    assert "FROM sales.orders" in hive


def a_run_loads_the_orders(root: Path) -> None:
    write_run(root, "daily", "# scheduled\ndef statements():\n"
              '    return [project.load("mart.orders").preview()]')


def a_working_table_reads_the_orders(root: Path) -> None:
    change_cell(root, TEAM_DAY, FIRST_DAY, f"{FIRST_DAY}"
                "from references.mart__orders import orders\n\n\ndef late():\n"
                "    return statement(SELECT(orders.job_id), FROM(orders))\n\n\n")


def its_create_works(root: Path) -> None:
    change_cell(root, ORDERS, "\norders = sales.orders\n",
                "\nto_create = orders\norders = sales.orders\n")
    change_cell(root, ORDERS, "create_table(orders,", "create_table(to_create,")


def its_write_asks_the_warehouse(root: Path) -> None:
    # An Upgrade keeps the warehouse closed, so that write() stops here and works in 8.x.
    change_cell(root, ORDERS, "\norders = sales.orders\n",
                "\nfrom warehouse import query\nto_write = orders\norders = sales.orders\n")
    change_cell(root, ORDERS, "    return statement(INSERT_OVERWRITE(orders), *rows())",
                '    query("SHOW PARTITIONS sales.orders")\n'
                "    return statement(INSERT_OVERWRITE(to_write), *rows())")


@pytest.mark.parametrize("needed", [
    a_run_loads_the_orders, a_working_table_reads_the_orders, its_create_works,
    its_write_asks_the_warehouse])
def test_a_converted_table_that_something_needs_still_stops_the_upgrade(
        never_worked: Path, monkeypatch: pytest.MonkeyPatch, needed: Callable[[Path], None]
        ) -> None:
    needed(never_worked)
    said = refused(never_worked, monkeypatch)
    assert ORDERS in said
    assert "two meanings" in said


# --- A file of yours kept beside an old Table notebook (ticket 93) ----------------------------

REGION_MAP = "tables/mart__job_day/region_map.csv"
READS_THE_MAP = f'REGIONS = Path("{REGION_MAP}").read_text(encoding="utf-8")'
IMPORTS_PATH = "from pathlib import Path\n"


def a_table_reads_the_map(root: Path) -> str:
    change_cell(root, JOB_DAY, FIRST_DAY, f"{FIRST_DAY}{IMPORTS_PATH}{READS_THE_MAP}\n")
    return JOB_DAY_FILE


def a_building_block_reads_the_map(root: Path) -> str:
    write_file(root, "building_blocks/regions.py", f"{IMPORTS_PATH}\n{READS_THE_MAP}\n")
    return "building_blocks/regions.py"


def a_scheduled_run_reads_the_map(root: Path) -> str:
    return write_run(root, "daily", f"{IMPORTS_PATH}{READS_THE_MAP}")


def your_script_reads_the_map(root: Path) -> str:
    write_file(root, "regions.py", f"{IMPORTS_PATH}\n{READS_THE_MAP}\n")
    return "regions.py"


@pytest.mark.parametrize("read", [
    a_table_reads_the_map, a_building_block_reads_the_map, a_scheduled_run_reads_the_map,
    your_script_reads_the_map])
def test_a_file_kept_in_an_old_table_folder_that_something_reads_is_to_be_left_there(
        small: Path, monkeypatch: pytest.MonkeyPatch, read: Callable[[Path], str]) -> None:
    write_file(small, REGION_MAP, "region,zone\n")
    reader = read(small)
    upgrade(small, monkeypatch)
    [box] = boxes_naming(small, f"kept {REGION_MAP}")
    assert f"{reader} reads tables/mart__job_day/" in box
    assert "leave this file there, or change that line too" in box
    assert "wherever you like" not in box
    # No other box has that line name the table's new file, which isn't the one it reads.
    assert boxes_naming(small, "mart__job_day") == [box]


def test_a_file_moved_with_the_line_that_reads_it_changed_too_is_still_read(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The other half of what that box says, on the module's name a dynamic import gives.
    write_file(small, "tables/mart__job_day/helpers.py", 'SINCE = "2026-09-20"\n')
    change_cell(small, JOB_DAY, FIRST_DAY, "import importlib\nFIRST_DAY = importlib."
                'import_module("tables.mart__job_day.helpers").SINCE\n')
    upgrade(small, monkeypatch)
    [box] = boxes_naming(small, "kept tables/mart__job_day/helpers.py")
    assert f"{JOB_DAY_FILE} reads tables/mart__job_day/" in box
    assert SINCE in given_by(small, "mart.job_day")

    write_file(small, "building_blocks/helpers.py",
               file_text(small, "tables/mart__job_day/helpers.py"))
    (small / "tables/mart__job_day/helpers.py").unlink()
    write_file(small, JOB_DAY_FILE, file_text(small, JOB_DAY_FILE).replace(
        "tables.mart__job_day.helpers", "building_blocks.helpers"))
    assert SINCE in given_by(small, "mart.job_day")


def test_a_file_kept_in_an_old_table_folder_that_nothing_reads_may_go_anywhere(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, REGION_MAP, "region,zone\n")
    upgrade(small, monkeypatch)
    [box] = boxes_naming(small, f"kept {REGION_MAP}")
    assert "move the file wherever you like" in box
