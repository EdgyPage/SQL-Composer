"""What 9's change notes and glossary say (toolbox-9-build ticket 30).

`CHANGES.md`'s 9.0 section is where a user of 8.10 or later finds their code after the Upgrade,
and `CONTEXT.md` holds 9's words: a table is one file, two notebooks take the place of the
Table and Workflow notebooks, and a Decision is a line of the table's file. They are read as a
user reads them: a bullet or a table's row at a time.
"""

from __future__ import annotations

import re

import pytest
from conftest import ROOT
from markdown_sections import CONTEXT, context_entry, markdown_section
from words_of_8_x import CALLS_OF_9, PROJECT_CALL, check_teaches_nothing_of_8_x

from sqlglot_composer import TOOLBOX_VERSION, onboarding

CHANGES = ROOT / "CHANGES.md"

# --- CHANGES.md -------------------------------------------------------------------------------

# Where each thing of 8.x went: what 8.x called it, and what 9 has in its place.
MOVED = [
    ("references/", "tables/"),
    ("Table notebook", "admin/workbench.ipynb"),
    ("logic cell", "tables/"),
    ("admin/workflows/", "admin/onboarding.ipynb"),
    ("admin/sent.csv", "admin/log.csv"),
    ("admin/admin_log.md", "admin/log.csv"),
    ("admin/registry.csv", "admin/removed/"),
    ("DECISIONS", "Decision line"),
    ("START_FROM", "days = ["),
    ("from sqlglot_composer import project",
     "from sqlglot_composer import Project, SavedTable, Table"),
    ("project.load", "from tables."),
    ("project.new_table", "onboarding.add_table("),
    ("project.add_references", "onboarding.add_table("),
    ("project.convert", "onboarding.convert("),
    ("project.compare_batch", "onboarding.compare("),
    ("project.promote", ".promote()"),
    ("project.remove_table", ".remove()"),
    ("project.run_tables", ".write(execute)"),
    ("project.write_decisions", "Decision line"),
    ("project.do_next", "project.check()"),
    ("project.new_run_value", "run_value("),
    ("project.seed_tables", "Scheduled run"),
    ("project.export_project_lineage", "the same call, on your Project"),
    ("project.export_lineage_difference", "the same call, on your Project"),
    ("project.record_lineage_state", "lineage.record_lineage_state("),
    ("export_hive", ".export()"),
    ("write_table_reference", "onboarding.add_table("),
]
# Each function of 8.13's project module that 9's Project has no method for.
GONE_FROM_PROJECT = (
    "new_table", "remove_table", "add_references", "remove_reference", "register", "load",
    "run_tables", "scan_hive", "convert", "remove_conversion", "do_next", "batch_tables",
    "compare_batch", "promote", "promoted_tables", "table_reference", "write_decisions",
    "run_workflow", "reference_from_logic", "new_run_value", "remove_scheduled_run",
    "export_project_lineage", "export_run_lineage", "export_run_hive", "describe_logic",
    "record_lineage_state", "export_lineage_difference", "seed_tables", "rename_table",
)
# What a user notices in 9 beside what moved, by a word its note can't do without.
NOTICED = [
    "SQLBuilder(", "onboarding.convert_workbook(", "onboarding.compare(", "ORC",
    "PARQUET", ".create(execute)", "project.change_column(", "project.cancel_column_change()",
    "project.check()", "Loop cell", "CURRENT_DATE", "seed_copy",
]


def flat(text: str) -> str:
    """The text on one line, its backticks out: a phrase may wrap, or end inside a mark."""
    return " ".join(text.replace("`", "").split())


def changes_in_9() -> str:
    return markdown_section(CHANGES, "9.0")


def notes() -> list[str]:
    """The section's bullets and table rows, each on one line."""
    return [flat(note) for note in re.findall(
        r"^(?:- .*?(?=^\S|\Z)|\|.*?$)", changes_in_9(), re.DOTALL | re.MULTILINE)]


def test_the_toolboxs_version_is_the_newest_section_of_the_change_notes() -> None:
    assert re.findall(r"^## (.+)$", CHANGES.read_text(encoding="utf-8"),
                      re.MULTILINE)[:2] == [TOOLBOX_VERSION, "8.13"]


@pytest.mark.parametrize(("old", "new"), MOVED, ids=[old for old, _ in MOVED])
def test_the_change_notes_say_where_each_thing_of_8_x_went(old: str, new: str) -> None:
    named = [note for note in notes() if old in note]
    assert named, f"no note of 9.0 names {old}"
    assert [note for note in named if new in note], f"no note says {old} is now {new}"


@pytest.mark.parametrize("call", GONE_FROM_PROJECT)
def test_the_change_notes_name_each_project_call_9_lacks(call: str) -> None:
    assert re.search(rf"\bproject\.{call}\b", changes_in_9())


@pytest.mark.parametrize("word", NOTICED)
def test_the_change_notes_say_what_a_user_notices(word: str) -> None:
    assert word in flat(changes_in_9())


def test_the_change_notes_say_how_to_update_from_8_10_on() -> None:
    words = flat(changes_in_9())
    for name in ("8.10", "project.upgrade()", "admin/upgrade_9.0.md", "admin/removed/",
                 "scheduled_runs/"):
        assert name in words, f"nothing names {name}"


def test_the_change_notes_name_no_call_that_neither_version_has() -> None:
    words = changes_in_9()
    known = CALLS_OF_9 | set(GONE_FROM_PROJECT) | {"start", "check_references"}
    assert sorted(set(PROJECT_CALL.findall(words)) - known) == []
    assert set(re.findall(r"\bonboarding\.(\w+)\(", words)) == set(onboarding.__all__)
    assert re.findall(r"\b(?:project|tables)_9\b", words) == []


# --- CONTEXT.md -------------------------------------------------------------------------------


def context_terms() -> list[str]:
    return re.findall(r"^\*\*(.+?)\*\*:$", CONTEXT.read_text(encoding="utf-8"), re.MULTILINE)


def avoided(name: str) -> str:
    """The words a term's entry says to avoid."""
    found = re.search(r"^_Avoid_: (.*?)(?=\n\n|\Z)", context_entry(name),
                      re.DOTALL | re.MULTILINE)
    assert found, f"{name}'s entry has no _Avoid_ line"
    return flat(found.group(1))


@pytest.mark.parametrize("term", ["Table reference", "Table notebook", "Workflow notebook"])
def test_the_glossary_retires_a_term_of_8_x(term: str) -> None:
    assert term not in context_terms()


def test_no_entry_of_the_glossary_speaks_of_8_x_s_layout() -> None:
    """An _Avoid_ line may name a retired term, so that none comes back."""
    said = re.sub(r"^_Avoid_: .*?(?=\n\n|\Z)", "", CONTEXT.read_text(encoding="utf-8"),
                  flags=re.DOTALL | re.MULTILINE)
    check_teaches_nothing_of_8_x(said)


@pytest.mark.parametrize(("term", "says"), [
    ("SQL Builder", "SQLBuilder("),
    ("SQL Builder", "reads nothing from a warehouse"),
    ("Inputs folder", "inputs/"),
    ("Outputs folder", "outputs/"),
    ("Workbench", "admin/workbench.ipynb"),
    ("Onboarding", "admin/onboarding.ipynb"),
    ("Source table", "tables/"),
    ("Decision line", "KIND"),
])
def test_the_glossary_defines_a_term_of_9(term: str, says: str) -> None:
    assert says in flat(context_entry(term))
    assert avoided(term)


def test_the_glossary_lets_a_source_table_be_called_one() -> None:
    assert "source table" not in avoided("Original")
