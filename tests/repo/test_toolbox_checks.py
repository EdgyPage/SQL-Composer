"""The checks `dev` holds the Toolbox to, as decided in "What does `dev` enforce?".

- each Toolbox file imports only the standard library, itself and what
  `tools/toolbox_registry.py` allows it: pandas and numpy, and sqlglot in the files that
  need it;
- the Toolbox's version is written in one place, its version.txt, and CHANGES.md, at the repo's
  top, has a section for it;
- the public names are exactly the list below, so a name is added or removed only here, and
  so are the admin module's and the project module's, which the star import leaves out;
- ruff passes, with its complexity limit (C901, at most 10) on every function, and the
  standard's rules, known_breaks.py listing no break;
- requirements.txt, what a user installs, names exactly the libraries the Toolbox may import,
  pinned to the version requirements-dev.txt pins;
- sqlglot's pin in requirements-dev.txt falls inside the range engine.py supports, and CI runs
  the tests at the pin and at the newest version engine.py says it is tested on, each of which
  keeps its own snapshot and Hive corpus golden, and no other version does.
"""

from __future__ import annotations

import ast
import inspect
import json
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType

import pytest

import ci_history
import hive_corpus
import snapshot_recorder
import toolbox_registry
import sqlglot_composer
from conftest import toolbox_folder, toolbox_module
from known_breaks import is_ruff_code, rose_and_fell

ROOT = Path(__file__).resolve().parents[2]
TOOLBOX = toolbox_folder()

# Every public name, as decided in the tracker. Add or remove a name only with the ticket
# that decided it.
PUBLIC_NAMES = [
    "TOOLBOX_VERSION", "VERSION",
    "Table", "first_look", "check_key", "check_table_reference",
    "create_table", "all_columns",
    "SELECT", "SELECT_DISTINCT", "AS", "FROM", "JOIN", "LEFT_JOIN", "CROSS_JOIN", "WHERE",
    "GROUP_BY", "HAVING", "ORDER_BY", "LIMIT", "INSERT_OVERWRITE", "INSERT_INTO", "statement",
    "derived",
    "equals", "not_equals", "is_null", "is_not_null", "at_least", "at_most", "more_than",
    "less_than", "between", "last_n_days", "is_in", "is_not_in", "contains", "starts_with",
    "any_of", "all_of",
    "count_rows", "count_distinct", "sum_of", "average_of", "min_of", "max_of", "if_else",
    "fill_null", "week_start", "month_start", "row_number", "descending", "hive_function",
    "to_hive", "show_hive", "set_load_limits",
    "GuardRefused", "LoadRefused",
    "export_lineage",
    # Toolbox 9, toolbox-9-build ticket 64: SQL Builder, in a notebook.
    "SQLBuilder",
    # Toolbox 5.0, ticket 03: Session settings, the Unchecked statement and the Admin log.
    "hive_settings", "unchecked_hive", "set_admin_log",
    # Toolbox 5.0, ticket 05: Joins.
    "SEMI_JOIN", "ANTI_JOIN", "FULL_JOIN", "RIGHT_JOIN",
    # Toolbox 5.0, ticket 06: windows.
    "window", "rank", "dense_rank", "ntile", "lag", "lead", "first_value", "last_value",
    # Toolbox 5.0, ticket 07: Stacks and subtotals.
    "UNION_ALL", "UNION", "INTERSECT", "EXCEPT", "rollup", "cube", "grouping_sets", "is_total",
    # Toolbox 5.0, ticket 08: upkeep and speed.
    "repair_partitions", "compute_statistics", "explain",
    # Toolbox 6.1, ticket 01: the types a hint names.
    "Statement", "Column", "Condition", "SessionSettings", "UncheckedStatement",
    # Toolbox 6.1, ticket 03: the types the public signatures name.
    "Clause", "Window",
    # Toolbox 6.1, ticket 08: the rest of the types the public signatures name.
    "Named", "Ordering", "Subtotals", "Verdict",
    # Toolbox 7.0, ticket 08: Python steps, declared for Lineage.
    "python_step", "PythonStep",
    # Toolbox 7.1 (7.0's map, ticket 09): you pick the call, so run_query and run_execute
    # replace run.
    "run_query", "run_execute",
    # Toolbox 7.2, ticket 03: Unchecked expressions and the Unchecked derived table.
    "unchecked_column", "unchecked_condition", "unchecked_derived",
    # Toolbox 7.2, ticket 04: an if/else chain, or a lookup on one column, as one CASE.
    "first_match", "mapped",
    # Toolbox 7.2, ticket 08: checking a Conversion against the Hive it was converted from.
    "compare_hive", "compare_with_original",
    # Toolbox 8.3, ticket 02: the value a Script tag stands for, where the tag stood.
    "script_tag",
    # Toolbox 8.4, tickets 05 to 07: Run values, a function's value each time a Statement is
    # built, and the helpers a Run value's function is written with.
    "tag_text", "run_value", "today", "latest_partition", "hive_date",
    # Toolbox 8.5, ticket 09: the settings of the Dev or Prod Database, for the user's code.
    "database_settings",
    # Toolbox 8.7, ticket 09: a Script tag answered with a Hivevar, filled in at run time.
    "hivevar",
    # Toolbox 8.13, ticket 01: the day helpers a catch-up loop's days are written with.
    "earliest_partition", "as_day", "today_in", "days_between", "as_of",
    # Toolbox 8.13, ticket 02: a Scheduled run's Run log, each Run day's line written.
    "run_log",
    # Toolbox 9, ticket 42: the one import a user learns, and what a table's file or a
    # Scheduled run 9 writes imports beside it. Table, above, is 9's.
    "Project", "SavedTable", "check_columns", "script_tag_answers", "script_tag_function",
]
# The admin module's names, `from sqlglot_composer import admin`, as decided in Toolbox 5.0's
# ticket 04: drop_table moved here from the names above. Toolbox 7.0, ticket 03: tables have no
# days, so drop_partitions replaced drop_days and by_day left the names above. Toolbox 7.0,
# ticket 09, 7.1: check_the_copy compares a move's copy through query, then gives its last
# steps. Toolbox 8.11, ticket 04: the ALTERs that had no Admin statement.
ADMIN_NAMES = ["drop_table", "drop_partitions", "add_columns", "set_properties",
               "move_to_own_folder", "check_the_copy", "change_column", "set_location",
               "add_partitions"]
# The project module's names, `from sqlglot_composer import project`: two for an 8.10 Project's
# own upgrade.ipynb (toolbox-9-build ticket 28), then the calls a Scheduled run or a script made
# before 9 makes (ticket 84; ADR 0022). In new code everything is a method of Project.
OF_THE_UPGRADE_NOTEBOOK = ["start", "upgrade"]
PROJECT_NAMES = [*OF_THE_UPGRADE_NOTEBOOK, "build_run", "check", "collate_run_logs",
                 "database_settings", "database_tables", "export_lineage_difference",
                 "export_project_lineage", "load", "record_lineage_state",
                 "refresh_reference_sheet", "run_tables", "table_reference"]
# The names that went with 8.x's shell, on the user's word (2026-12-23), though 9 could have
# kept them: the public ones, and what wrote a Scheduled run's own lineage page and Hive file.
GONE_WITH_THE_OLD_SHELL = ("seed_copy", "write_table_reference", "export_hive",
                           "write_run_lineage", "write_run_hive")
# The one file that may still hold one of them, outside the public names, so code made before 9
# that imports it doesn't stop there (ticket 84).
FOR_OLDER_CODE = "older_calls.py"


FOLDER = ROOT / toolbox_registry.FOLDER


def toolbox_files() -> list[Path]:
    """Every .py file of the Toolbox's folder, its core/ among them."""
    return sorted(FOLDER.rglob("*.py"))


def test_the_folder_holds_exactly_its_files() -> None:
    present = {path.name for path in FOLDER.iterdir() if path.name != "__pycache__"}
    assert present == set(toolbox_registry.FILES)


def test_the_public_names_are_the_decided_ones() -> None:
    assert len(PUBLIC_NAMES) == 127
    assert len(set(PUBLIC_NAMES)) == 127
    assert sorted(sqlglot_composer.__all__) == sorted(PUBLIC_NAMES)
    for name in sqlglot_composer.__all__:
        assert hasattr(sqlglot_composer, name), name


def _imports_of(path: Path) -> list[str]:
    """Every name a file's imports name: each module, and each name taken from one."""
    names = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names += [node.module or ""] + [alias.name for alias in node.names]
    return names


def test_the_example_database_is_not_in_the_toolbox() -> None:
    """The library holds nothing runnable for examples or demos: the Example database is
    dev's alone, beside the folder (Toolbox 8.7, ticket 12)."""
    name = toolbox_registry.EXAMPLE_DATABASE
    assert (ROOT / name / "__init__.py").is_file()
    assert not hasattr(sqlglot_composer, name)
    assert not hasattr(sqlglot_composer.engine, "run_query")
    importing = [path.name for path in toolbox_files()
                 if any(name in imported.split(".") for imported in _imports_of(path))]
    assert importing == []


def test_the_admin_modules_names_are_the_decided_ones() -> None:
    assert sqlglot_composer.admin.__all__ == ADMIN_NAMES
    for name in ADMIN_NAMES:
        assert callable(getattr(sqlglot_composer.admin, name)), name


def test_the_project_modules_names_are_the_decided_ones() -> None:
    assert sqlglot_composer.project.__all__ == PROJECT_NAMES
    for name in PROJECT_NAMES:
        assert callable(getattr(sqlglot_composer.project, name)), name


def test_each_toolbox_file_imports_only_what_toolbox_folder_allows() -> None:
    assert toolbox_registry.imports_outside(FOLDER) == []


def test_the_workbook_reader_may_import_the_standard_library_alone(tmp_path: Path) -> None:
    """copilot/workbook_text.py loads it alone, by the folder's path (Toolbox 8.9, ticket 01):
    pandas, or a file of its own folder, would stop the script."""
    reader = toolbox_registry.WORKBOOK_READER
    (tmp_path / reader).parent.mkdir(parents=True)
    (tmp_path / reader).write_text(
        "import re\nimport pandas\nfrom . import shared\nfrom .tables import Column\n",
        encoding="utf-8")
    (tmp_path / "joins.py").write_text("import pandas\nfrom .tables import Column\n",
                                       encoding="utf-8")
    assert toolbox_registry.imports_outside(tmp_path) == [
        f"{reader} imports pandas", f"{reader} imports .shared", f"{reader} imports .tables"]


def test_no_other_toolbox_file_imports_onboarding(tmp_path: Path) -> None:
    (tmp_path / "project.py").write_text("from . import onboarding\n", encoding="utf-8")
    folder = tmp_path / "lineage"
    folder.mkdir()
    (folder / "graph.py").write_text("from ..onboarding import add_table\n", encoding="utf-8")
    assert toolbox_registry.imports_outside(tmp_path) == [
        "lineage/graph.py imports ..onboarding", "project.py imports .onboarding"]


def test_the_upgrade_alone_reads_older_conversions_from_onboarding(tmp_path: Path) -> None:
    """Toolbox-9-build ticket 70: one file, and one module of onboarding/."""
    reads = "def f():\n    from .onboarding.{} import x\n"
    (tmp_path / "upgrade_driver.py").write_text(
        reads.format("older_conversions") + reads.format("conversion"), encoding="utf-8")
    (tmp_path / "project.py").write_text(reads.format("older_conversions"), encoding="utf-8")
    assert toolbox_registry.imports_outside(tmp_path) == [
        "project.py imports .onboarding.older_conversions",
        "upgrade_driver.py imports .onboarding.conversion"]


# The engine, settled in toolbox-9-build ticket 02's first phase from the registry: the modules
# that turn the user's logic into Hive (planning 08 Q1), and every one of the folder's files
# they import at their top. Those SQL Builder stands on too are in sql_builder/core/
# (toolbox-9-build ticket 65), so sql_builder/ works copied out alone.
ENGINE = ("__init__.py", "calculations.py", "clauses.py", "compared_hive.py",
          "conditions.py", "describe.py", "joins.py", "keys.py", "kinds.py", "refusals.py",
          "run_values.py", "script_tags.py", "stacking.py", "tables.py", "windows.py")
UNDER_BOTH = ("__init__.py", "engine.py", "hive_types.py", "lean_hive.py", "shared.py",
              "trees.py", "writing.py")


def test_the_engine_is_the_settled_list_of_core_files() -> None:
    assert toolbox_registry.CORE == "core"
    assert sorted(toolbox_registry.CORE_FILES) == sorted(ENGINE)
    assert sorted(toolbox_registry.SQL_BUILDER_CORE_FILES) == sorted(UNDER_BOTH)


def test_core_holds_exactly_the_engine() -> None:
    core = FOLDER / toolbox_registry.CORE
    present = {path.name for path in core.iterdir() if path.name != "__pycache__"}
    assert present == set(ENGINE)


def test_no_engine_module_is_left_at_the_folders_top() -> None:
    assert [name for name in ENGINE + UNDER_BOTH
            if name != "__init__.py" and (FOLDER / name).exists()] == []


def test_each_public_name_of_the_engine_comes_from_core() -> None:
    """Every public name is still imported from the folder, from core/ when the engine holds
    it."""
    engine = {name.removesuffix(".py") for name in ENGINE}
    wrong = []
    for name in sqlglot_composer.__all__:
        module = getattr(getattr(sqlglot_composer, name), "__module__", None) or ""
        stem = module.rsplit(".", 1)[-1]
        in_core = module.startswith(f"{toolbox_registry.FOLDER}.{toolbox_registry.CORE}.")
        if module.startswith(toolbox_registry.FOLDER) and (stem in engine) != in_core:
            wrong.append(f"{name} from {module}")
    assert wrong == []


# The Admin log (toolbox-9-build ticket 35, O3): what the one low module holds, and the
# modules that reach the log through it.
LOG_NAMES = ("LOG", "LOG_COLUMNS", "LoggedSend", "log_action", "logged_sends",
             "enclosing_project_folder", "open_csv_log")
READ_THE_LOG = ("unchecked.py", "schedule/logs.py", "scheduled_runs.py",
                "saved_tables.py")


def test_the_admin_log_is_one_low_module() -> None:
    path = FOLDER / "project_log.py"
    assert path.is_file()
    assert "project_log.py" in toolbox_registry.PYTHON_FILES
    log = toolbox_module("project_log")
    assert [name for name in LOG_NAMES if not hasattr(log, name)] == []
    above = [name for name in toolbox_registry._imported_relatively(path)
             if name.lstrip(".").split(".")[0] not in ("core", "sql_builder", "project_files")]
    assert above == []


@pytest.mark.parametrize("file", READ_THE_LOG)
def test_a_module_reaches_the_log_through_the_low_module_at_its_top(file: str) -> None:
    tree = ast.parse((FOLDER / file).read_text(encoding="utf-8"))

    def imported(nodes: Iterable[ast.AST]) -> set[str]:
        """The modules imported. project_files.py has a function called project_log too."""
        return {name for node in nodes if isinstance(node, ast.ImportFrom)
                for name in ([node.module] if node.module
                             else [alias.name for alias in node.names])}

    inside = imported(node for function in ast.walk(tree)
                      if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
                      for node in ast.walk(function))
    through_project = [node.attr for node in ast.walk(tree)
                       if isinstance(node, ast.Attribute) and node.attr in LOG_NAMES
                       and isinstance(node.value, ast.Name) and node.value.id == "project"]
    assert "project_log" in imported(tree.body)
    assert inside & {"project_log", "project"} == set()
    assert through_project == []


# The old shell (toolbox-9-build ticket 41): the modules ticket 28 deletes. seeding.py is 8.x's
# Seed action, which 9 drops (the map's B5) and only project.py imports.
OLD_SHELL = ("workflows", "decisions", "seeding")
# Every module of the Toolbox, by its path in the folder.
TOOLBOX_MODULES = [path for path in toolbox_registry.PATHS if path.endswith(".py")]
# What 28 names 9's modules, by the working name each had.
NAMED_IN_28 = {"project_9.py": "project.py", "tables_9.py": "saved_tables.py"}
# A working name's end, on a file, a function, a class or a constant. In a name such as to_9 or
# marks_for_9, 9 is the version the Upgrade carries a Project to.
WORKING_NAME = re.compile(r"(?<!\bto)(?<!_to)(?<!_for)(?<!_before)_9$")


def _old_shell_imports(path: Path, folder: Path) -> list[str]:
    """Each old shell module a file of the Toolbox at `folder` imports, at its top, inside a
    function or for its type hints alone, with its line, as "seeding at line 12", or, through
    importlib.import_module, as "seeding when asked for"."""
    found = []
    package = [folder.name, *path.relative_to(folder).parent.parts]
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            above = package[:len(package) - node.level + 1] if node.level else []
            source = ".".join([*above, *([node.module] if node.module else [])])
            modules = [source, *(f"{source}.{alias.name}" for alias in node.names)]
        elif (isinstance(node, ast.Call) and node.args
              and ast.unparse(node.func) == "importlib.import_module"
              and isinstance(node.args[0], ast.Constant)):
            found += [f"{old} when asked for" for old in OLD_SHELL
                      if node.args[0].value == f"{folder.name}.{old}"]
            continue
        else:
            continue
        for old in OLD_SHELL:
            if f"{folder.name}.{old}" in modules:
                found.append(f"{old} at line {node.lineno}")
    return found


def test_an_import_of_the_old_shell_is_found_however_it_is_written(tmp_path: Path) -> None:
    folder = tmp_path / toolbox_registry.FOLDER
    (folder / "lineage").mkdir(parents=True)
    path = folder / "lineage" / "graph.py"
    path.write_text(
        "from . import decisions\n"  # lineage's own, not the old shell's
        "from .. import workbook_check, project_log\n"
        "from ..project_files import seeding\n"
        "from .. import workflows\n"
        "def late():\n"
        "    from ..workflows import load\n"
        "import sqlglot_composer.decisions\n"
        "from sqlglot_composer import seeding\n"
        "importlib.import_module('sqlglot_composer.seeding')\n", encoding="utf-8")
    assert sorted(_old_shell_imports(path, folder)) == [
        "decisions at line 7", "seeding at line 8", "seeding when asked for",
        "workflows at line 4", "workflows at line 6"]


@pytest.mark.parametrize("file", TOOLBOX_MODULES)
def test_no_module_imports_the_old_shell(file: str) -> None:
    assert _old_shell_imports(FOLDER / file, FOLDER) == []


def test_the_old_shells_files_are_gone() -> None:
    left = [f"{name}.py" for name in OLD_SHELL
            if (FOLDER / f"{name}.py").exists() or f"{name}.py" in toolbox_registry.PATHS]
    assert left == []


@pytest.mark.parametrize(("working", "final"), NAMED_IN_28.items(), ids=NAMED_IN_28)
def test_a_module_of_9_has_its_own_name(working: str, final: str) -> None:
    assert not (FOLDER / working).exists()
    assert (FOLDER / final).is_file()


def test_no_name_in_the_toolbox_is_a_working_one() -> None:
    working = [path for path in TOOLBOX_MODULES
               if WORKING_NAME.search(path.removesuffix(".py"))]
    working += [f"{path}: {name}" for path in TOOLBOX_MODULES
                for name in sorted(_defined_at_the_top(FOLDER / path))
                if WORKING_NAME.search(name)]
    assert working == []


def test_the_project_module_is_9s_after_a_plain_import() -> None:
    assert sqlglot_composer.project.Project is sqlglot_composer.Project
    with pytest.raises(AttributeError, match="no attribute 'projects'"):
        sqlglot_composer.projects


@pytest.mark.parametrize("name", OF_THE_UPGRADE_NOTEBOOK)
def test_the_project_modules_help_sends_you_to_the_method_of_its_name(name: str) -> None:
    said = inspect.getdoc(getattr(sqlglot_composer.project, name)) or ""
    assert f"help(Project.{name})" in said


@pytest.mark.parametrize("name", GONE_WITH_THE_OLD_SHELL)
def test_what_the_user_let_go_is_defined_nowhere_but_for_older_code(name: str) -> None:
    assert [home for home in _homes_of(name) if home != FOR_OLDER_CODE] == []
    assert name not in sqlglot_composer.__all__


def _defined_at_the_top(path: Path) -> set[str]:
    """Each function, class and constant a file defines at its top level."""
    names = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names |= {target.id for target in targets if isinstance(target, ast.Name)}
    return names


def _homes_of(name: str) -> list[str]:
    """The Toolbox files that define `name`, such as ["core/tables.py"]."""
    return [path for path in toolbox_registry.PATHS
            if path.endswith(".py") and name in _defined_at_the_top(FOLDER / path)]


# What 9 uses of the old shell, each with the start of the path of the one file it moves to,
# "" for any file 9 keeps.
MOVED_OUT = {
    # The Decision types.
    "TableKind": "", "PivotFilterAnswer": "", "location_under": "",
    # What the Project, its tables, its runs and its lineage share.
    "writes_of": "", "one_line_message": "", "ProjectReport": "", "table_name_from_file": "",
    "read_database_settings": "", "warn_if_another_version_wrote_it": "",
    # Conversion and comparison.
    "conversion_plan": "", "conversion_columns": "", "fold_staging_tables": "",
    "scripts_given": "", "compare_table_rows": "", "write_compare_md": "",
    # What only the Upgrade needs of 8.x: its driver and the notebook writers.
    "upgrade_in": "upgrade", "admin_notebook_cells": "upgrade",
    "WORKFLOW_PATH_LINES": "upgrade",
}


@pytest.mark.parametrize(("name", "home"), MOVED_OUT.items(), ids=MOVED_OUT)
def test_each_thing_moved_out_of_the_old_shell_has_one_home(name: str, home: str) -> None:
    """A second definition is a copy one of them would drift from."""
    homes = _homes_of(name)
    assert len(homes) == 1, homes
    assert homes[0].startswith(home)


# Where toolbox-9-build ticket 49 puts each module that stood at the top only while 8.x's shell
# read it. onboarding/ holds the one reader of someone else's Hive. sql_builder/workbooks/
# holds the workbook modules (ticket 65), as SQL Builder may import nothing outside its folder.
WORKBOOKS = ("builder_answers", "check", "formula_reader", "formulas", "hive", "m_reader",
             "pivot_hive", "power_query", "reader", "totals")
MOVED_IN_49 = {
    "onboarding_conversion.py": "onboarding/scripts.py",
    "onboarding_comparison.py": "onboarding/compared_rows.py",
    "converting.py": "onboarding/converting.py",
    "pivot_filters.py": "onboarding/pivot_filters.py",
    "workbook_conversion.py": "onboarding/workbook_conversion.py",
    **{f"workbook_{name}.py": f"sql_builder/workbooks/{name}.py" for name in WORKBOOKS},
}


@pytest.mark.parametrize(("before", "now"), MOVED_IN_49.items(), ids=MOVED_IN_49)
def test_a_module_that_moved_is_in_its_folder_alone(before: str, now: str) -> None:
    assert not (FOLDER / before).exists()
    assert (FOLDER / now).is_file()
    assert now in toolbox_registry.PATHS


@pytest.mark.parametrize("folder", toolbox_registry.SUBFOLDERS)
def test_each_subfolder_holds_exactly_its_files(folder: str) -> None:
    present = {path.name for path in (FOLDER / folder).iterdir() if path.name != "__pycache__"}
    inside = {name.removeprefix(f"{folder}/") for name in toolbox_registry.SUBFOLDERS
              if name.startswith(f"{folder}/")}
    assert present == set(toolbox_registry.SUBFOLDERS[folder]) | inside


def test_workbooks_holds_the_workbook_modules_alone() -> None:
    assert sorted(toolbox_registry.SUBFOLDERS.get("sql_builder/workbooks", ())) == sorted(
        ["__init__.py", *(f"{name}.py" for name in WORKBOOKS)])
    assert toolbox_registry.WORKBOOK_READER == "sql_builder/workbooks/reader.py"


# Each name ticket 49 moves by itself, with the one file that defines it. TAG, NAME and SOURCE,
# 8.x's Decisions too, are left out: other modules have constants of those names.
NAMES_MOVED_IN_49 = {
    "answered_tags": "saved_tables.py",
    # Where 8.x kept a batch, which only the Upgrade reads.
    **dict.fromkeys(("WORKFLOWS_FOLDER", "BATCHES", "BATCH_RECORD", "FINISHED"),
                    "upgrade_files.py"),
    # The words of 8.x's Decisions, which only the Upgrade reads.
    **dict.fromkeys(("LOCATION", "KEY", "GUESSED_TYPE", "COLUMN_NAME", "PIVOT_FILTER",
                     "TABLE_KIND", "TABLE_WRITE", "TABLE_VERSION", "SEED_LIMIT", "FILL_IN",
                     "DECISIONS_NAME", "ANSWERS", "ANSWERED_KINDS"), "upgrade_workflows.py"),
}


@pytest.mark.parametrize(("name", "home"), NAMES_MOVED_IN_49.items(), ids=NAMES_MOVED_IN_49)
def test_a_name_that_moved_is_defined_in_its_new_file_alone(name: str, home: str) -> None:
    assert _homes_of(name) == [home]


def test_the_batches_have_no_module_of_their_own() -> None:
    assert not (FOLDER / "conversion_batches.py").exists()


def test_the_templates_are_9s_and_8_xs_are_the_upgrades() -> None:
    assert _homes_of("START_TEMPLATES") == []
    assert _homes_of("TEMPLATES") == ["project_templates.py", "upgrade_templates.py"]
    assert set(toolbox_module("project_templates").TEMPLATES) == {
        "saved_table", "building_block", "scheduled_run"}


# The flags that told 8.x's shell from 9 (the review's O6): each is gone, and what 9 gave it is
# the only way.
FLAGS_OF_TWO_PRODUCTS = {"for_batch", "every_batch", "batch", "table_files", "from_files"}


def test_no_function_takes_a_flag_that_told_8_x_from_9() -> None:
    taking = []
    for path in toolbox_files():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                taken = {each.arg for each in ast.walk(node.args) if isinstance(each, ast.arg)}
                taking += [f"{path.relative_to(FOLDER).as_posix()} {node.name}: {flag}"
                           for flag in sorted(taken & FLAGS_OF_TWO_PRODUCTS)]
    assert taking == []


def test_a_scheduled_run_is_always_built_in_a_project() -> None:
    """With no Project, the build read 8.x's registry."""
    tree = ast.parse((FOLDER / "scheduled_runs.py").read_text(encoding="utf-8"))
    without = [f"{node.name}: {each.arg}" for node in ast.walk(tree)
               if isinstance(node, ast.FunctionDef)
               for each in ast.walk(node.args) if isinstance(each, ast.arg) and each.annotation
               and re.search(r"\bProject \| None", ast.unparse(each.annotation))]
    assert without == []


def test_a_core_file_is_held_to_what_it_may_import(tmp_path: Path) -> None:
    """A file in a subfolder is read as one at the top is: sqlglot in writing.py, not in
    clauses.py."""
    core = tmp_path / toolbox_registry.CORE
    core.mkdir()
    under_both = tmp_path / toolbox_registry.SQL_BUILDER_CORE
    under_both.mkdir(parents=True)
    (under_both / "writing.py").write_text("import sqlglot\nfrom .shared import in_words\n",
                                           encoding="utf-8")
    (core / "clauses.py").write_text("import sqlglot\nfrom .tables import Column\n",
                                     encoding="utf-8")
    assert toolbox_registry.imports_outside(tmp_path) == [
        f"{toolbox_registry.CORE}/clauses.py imports sqlglot"]


def test_a_toolbox_module_is_found_by_name_wherever_it_is() -> None:
    """Tests find a file by its name alone, as "writing", in a subfolder or at the top."""
    assert toolbox_module("writing").__name__ == (
        f"{toolbox_registry.FOLDER}.sql_builder.core.writing")
    assert toolbox_module("project").__name__ == f"{toolbox_registry.FOLDER}.project"


def test_only_the_file_the_registry_names_loads_the_workbook_reader() -> None:
    stem = Path(toolbox_registry.WORKBOOK_READER).stem
    loading = []
    for folder in ("copilot", "tools", "worked_examples", toolbox_registry.EXAMPLE_DATABASE):
        for path in sorted((ROOT / folder).rglob("*.py")):
            if stem in [name.split(".")[-1] for name in _imports_of(path)]:
                loading.append(path.relative_to(ROOT).as_posix())
    assert loading == [toolbox_registry.WORKBOOK_READER_LOADED_BY]


def test_no_toolbox_file_is_named_as_a_standard_library_module() -> None:
    """The script that loads the reader puts the folder first on the path while it loads, so a
    file named as one of Python's own modules would stand in for it."""
    assert [path.name for path in toolbox_files()
            if path.stem in sys.stdlib_module_names] == []


@pytest.mark.parametrize("path", toolbox_files(), ids=lambda p: f"{p.parent.name}/{p.name}")
def test_no_toolbox_file_but_version_txt_names_the_version(path: Path) -> None:
    """The version is written in one place, version.txt (ADR 0013)."""
    assert not re.search(r'^TOOLBOX_VERSION = "', path.read_text(encoding="utf-8"),
                         re.MULTILINE)


def test_version_txt_holds_the_toolbox_and_its_version_alone() -> None:
    text = (FOLDER / toolbox_registry.VERSION_FILE).read_text(encoding="utf-8")
    assert text == f"{toolbox_registry.PRODUCT} {sqlglot_composer.TOOLBOX_VERSION}\n"


def test_changes_has_a_section_for_the_version() -> None:
    changes = (ROOT / "CHANGES.md").read_text(encoding="utf-8")
    assert f"\n## {sqlglot_composer.TOOLBOX_VERSION}\n" in changes


def test_ruff_passes_with_its_complexity_limit() -> None:
    """ruff passes, with no break but those known_breaks.py lists (none, since Toolbox 8.0's
    refactor), and with the complexity limit the standard keeps."""
    result = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--no-cache", "--output-format", "json",
         toolbox_registry.FOLDER, toolbox_registry.EXAMPLE_DATABASE, "tests", "tools",
         "worked_examples"],
        cwd=ROOT, capture_output=True, text=True,
    )
    # 1 is ruff's code for "found something"; anything else is ruff failing to run.
    assert result.returncode in (0, 1), result.stderr
    found: dict[str, Counter[str]] = {}
    for finding in json.loads(result.stdout):
        path = Path(finding["filename"]).relative_to(ROOT).as_posix()
        found.setdefault(path, Counter())[finding["code"]] += 1
    rose, fell = rose_and_fell(found, is_ruff_code)
    assert rose == [], "ruff finds breaks known_breaks.py doesn't list:\n" + "\n".join(rose)
    assert fell == [], "Fixed: lower each in tests/repo/known_breaks.py:\n" + "\n".join(fell)
    settings = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"C901"' in settings
    assert "max-complexity = 10" in settings


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in text.split("."))


def _engine() -> ModuleType:
    """engine.py, which holds the range of sqlglot the Toolbox supports."""
    return sqlglot_composer.engine


def _pin() -> tuple[int, ...]:
    requirements = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    return _version(re.search(rf"^{toolbox_registry.LIBRARY}==([\d.]+)$", requirements,
                              re.MULTILINE).group(1))


WORKFLOW = ROOT / ".github" / "workflows" / "dev.yml"


def _job() -> str:
    """The Toolbox's job in dev.yml, named for its folder, as sqlglot-composer: its lines."""
    workflow = WORKFLOW.read_text(encoding="utf-8")
    name = toolbox_registry.FOLDER.replace("_", "-")
    found = re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", workflow, re.MULTILINE | re.DOTALL)
    assert found, f"dev.yml has no job for {toolbox_registry.PRODUCT}"
    return found.group(1)


def _steps(job: str) -> list[str]:
    """What a job runs, each run: line as written, so nothing can be added to one unseen."""
    return re.findall(r"^\s+(?:- )?run: (.*)$", job, re.MULTILINE)


def test_the_sqlglot_pin_is_inside_the_range_the_toolbox_supports() -> None:
    engine, pin = _engine(), _pin()
    assert engine._LOWEST <= pin <= engine._NEWEST_TESTED < engine._BELOW
    assert pin == engine._PIN


def _requirements() -> dict[str, str]:
    """requirements.txt, what a user installs: each package with its exact pin, such as
    {"sqlglot": "30.23.0"}. A line that isn't an exact pin is refused here."""
    found = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            pinned = re.fullmatch(r"([A-Za-z0-9_.-]+)==([\w.]+)", line)
            assert pinned, (f"requirements.txt gives {line!r}, not an exact pin such as "
                            "name==1.2.3")
            found[pinned.group(1)] = pinned.group(2)
    return found


def _dev_pins() -> dict[str, str]:
    """requirements-dev.txt's exact pins, the versions dev and CI test on."""
    text = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    return dict(re.findall(r"^([A-Za-z0-9_.-]+)==([\w.]+)$", text, re.MULTILINE))


def _the_libraries() -> set[str]:
    """What tools/toolbox_registry.py lets the Toolbox import: pandas, numpy and sqlglot."""
    return set(toolbox_registry.SHARED_IMPORTS) | {toolbox_registry.LIBRARY}


def _normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _needs(package: str) -> set[str] | None:
    """The packages an installed `package` needs in turn, its extras left out, or None where
    this Python hasn't installed it."""
    import importlib.metadata
    try:
        requires = importlib.metadata.distribution(package).requires or []
    except importlib.metadata.PackageNotFoundError:
        return None
    return {_normal(re.match(r"[A-Za-z0-9_.-]+", line).group())
            for line in requires if "extra ==" not in line}


def test_requirements_names_every_library_the_toolbox_may_import() -> None:
    # A new library the Toolbox imports must be allowed in tools/toolbox_registry.py, and so
    # here.
    assert _the_libraries() <= set(_requirements())


# Pinned though nothing needs it: pandas 3 dropped pytz, which the user keeps (2026-10-20).
KEPT_UNNEEDED = {"pytz"}


def test_requirements_lists_what_each_listed_package_needs_in_turn() -> None:
    # So pip installs nothing requirements.txt doesn't pin, and it lists nothing nobody needs,
    # apart from KEPT_UNNEEDED.
    listed = {_normal(name) for name in _requirements()}
    needed = set()
    for name in listed:
        needs = _needs(name)
        if needs is not None:
            assert needs <= listed, (f"{name} needs {sorted(needs - listed)}, "
                                     "not in requirements.txt")
            needed |= needs
    if all(_needs(name) is not None for name in listed):
        assert listed == {_normal(name) for name in _the_libraries()} | needed | KEPT_UNNEEDED


def test_requirements_pins_the_versions_dev_tests_on() -> None:
    # So a user installs exactly what the tests and CI's pinned job passed on.
    dev = _dev_pins()
    assert _requirements() == {name: dev[name] for name in _requirements()}


def _matrix() -> list[str]:
    """The sqlglot versions dev.yml's matrix runs the Toolbox's job at, as written."""
    library = toolbox_registry.LIBRARY
    matrix = re.search(rf"^\s+{library}: \[(.*)\]$", _job(), re.MULTILINE).group(1)
    return [v.strip().strip('"') for v in matrix.split(",")]


def test_ci_runs_at_sqlglots_pin_and_at_the_newest_it_is_tested_on() -> None:
    # Toolbox 8.10, ticket 01: a second job, above the pin, so a break there shows on a push.
    job, library = _job(), toolbox_registry.LIBRARY
    versions = {_version(v) for v in _matrix()}
    assert versions == {_pin(), _engine()._NEWEST_TESTED}
    assert 'python-version: "3.13"' in job
    assert f'pip install "{library}==${{{{ matrix.{library} }}}}"' in _steps(job)
    assert "continue-on-error" not in job


def test_ci_runs_the_tests() -> None:
    assert _steps(_job())[-1] == (
        "python tools/run_tests.py push --shard ${{ matrix.shard }}/2 --durations=0")


def test_each_sqlglot_ci_tests_keeps_a_snapshot_and_a_golden_and_no_other_does() -> None:
    # Toolbox 8.10: a few texts differ between the two sqlglots CI tests, so each keeps its
    # own, and engine.py's _PIN and _NEWEST_TESTED say which they are. The user (2026-11-28):
    # "test for both."
    engine = _engine()
    tested = [".".join(str(n) for n in v) for v in (engine._PIN, engine._NEWEST_TESTED)]
    assert sorted(_matrix()) == sorted(tested)
    for files in (snapshot_recorder.snapshot_files(), hive_corpus.golden_files()):
        assert sorted(files) == sorted(tested)
        folder = {path.parent for path in files.values()}.pop()
        assert sorted(path.name for path in folder.iterdir() if path.is_file()) == sorted(
            path.name for path in files.values())


# --- The nightly run, from main (Build and CI, ticket 05) ------------------------------------
# GitHub runs a schedule only from main, which holds no tests, so nightly.yml, written to main
# by the export, checks out dev: sqlglot 30.19.0, the range's bottom; the newest release below
# 31; and coverage at the pin, each in two shards. It may only read the repo.

NIGHTLY = ROOT / ".github" / "workflows" / "nightly.yml"


def _nightly() -> str:
    assert NIGHTLY.is_file(), "no .github/workflows/nightly.yml"
    return NIGHTLY.read_text(encoding="utf-8")


def test_the_nightly_is_named_nightly_and_runs_on_a_schedule_or_when_asked() -> None:
    # ci_history.py's workflow column reads GitHub's workflow name: dev or nightly.
    nightly = _nightly()
    assert re.search(r"^name: nightly$", nightly, re.MULTILINE)
    assert re.search(r"^  schedule:\n    - cron: \"[^\"]+\"$", nightly, re.MULTILINE)
    assert re.search(r"^  workflow_dispatch:$", nightly, re.MULTILINE)
    assert '"$GITHUB_EVENT_NAME" = workflow_dispatch' in nightly
    assert not re.search(r"^  (push|pull_request):", nightly, re.MULTILINE)


def _nightly_jobs() -> dict[str, str]:
    """Each job of nightly.yml by its name, with its text: a job starts on a line indented two
    spaces under `jobs:`."""
    jobs: dict[str, list[str]] = {}
    for line in _nightly().split("\njobs:\n", 1)[1].splitlines():
        if line.startswith("  ") and not line.startswith("   "):
            jobs[line.strip().rstrip(":")] = []
        else:
            jobs[list(jobs)[-1]].append(line)
    return {name: "\n".join(lines) for name, lines in jobs.items()}


def test_the_nightly_checks_out_dev() -> None:
    jobs = _nightly_jobs().values()
    assert jobs and all("actions/checkout@" in job for job in jobs)
    assert all(job.count("actions/checkout@") == job.count("ref: dev") for job in jobs)


def test_the_nightly_may_only_read_the_repo_and_pins_each_action_by_commit() -> None:
    nightly = _nightly()
    assert re.search(r"^permissions:\n  contents: read$", nightly, re.MULTILINE)
    assert "write" not in nightly
    uses = re.findall(r"uses: (\S+)", nightly)
    assert uses and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", used) for used in uses)


def test_the_nightly_is_skipped_when_dev_is_a_day_unchanged() -> None:
    # One job reads dev's last commit; every test job needs it and runs only if it says so.
    jobs = _nightly_jobs().values()
    testing = [job for job in jobs if "run_tests.py" in job]
    assert len(jobs) > len(testing) >= 1
    for job in testing:
        lines = job.splitlines()
        assert any(line.startswith("    needs: ") for line in lines)
        assert any(line.startswith("    if: ") and "needs." in line for line in lines)


def test_the_nightly_runs_the_ranges_bottom_and_the_newest_release_in_two_shards() -> None:
    nightly, engine = _nightly(), _engine()
    lowest = ".".join(str(n) for n in engine._LOWEST)
    assert f"sqlglot=={lowest}" in nightly
    # -B: a compiled file it left in the Toolbox's folder fails the offline policy's read.
    # Without --upgrade pip keeps the pin requirements-dev.txt installed, which is below 31.
    assert f'pip install --upgrade "sqlglot<{engine._BELOW[0]}"' in nightly
    assert "python -B tools/run_tests.py newest" in _nightly_jobs()["newest"]
    assert "python-version: \"3.13\"" in nightly
    assert "--shard ${{ matrix.shard }}/2" in nightly
    assert re.search(r"^\s+shard: \[1, 2\]$", nightly, re.MULTILINE)


def test_the_nightly_measures_line_and_branch_coverage_into_the_jobs_summary() -> None:
    nightly = _nightly()
    assert "--cov=" in nightly and "--cov-branch" in nightly
    assert "$GITHUB_STEP_SUMMARY" in nightly


def test_the_nightly_fails_coverage_below_the_floor_ci_history_gives() -> None:
    assert "tools/ci_history.py floor" in _nightly() and "--cov-fail-under" in _nightly()


def _coverage_row(run: str, date: str, shard: str, coverage: str,
                  workflow: str = "nightly") -> dict[str, str]:
    row = dict.fromkeys(ci_history.COLUMNS, "")
    row.update(run=run, date=date, workflow=workflow, configuration="coverage", shard=shard,
               conclusion="success", coverage=coverage)
    return row


def test_no_recorded_coverage_gives_no_floor() -> None:
    # The first run's figure is recorded, and holds the runs after it.
    assert ci_history.coverage_floor([], "1") is None
    assert ci_history.coverage_floor([_coverage_row("1", "2026-12-20T03:00:00Z", "1", "")],
                                     "1") is None


def test_the_floor_is_the_last_recorded_figure_less_half_a_point() -> None:
    rows = [_coverage_row("2", "2026-12-21T03:00:00Z", "1", "91.2"),
            _coverage_row("1", "2026-12-20T03:00:00Z", "1", "88.0"),
            _coverage_row("2", "2026-12-21T03:00:00Z", "2", "70.0")]
    assert ci_history.coverage_floor(rows, "1") == pytest.approx(90.7)
    assert ci_history.coverage_floor(rows, "2") == pytest.approx(69.5)


def test_requirements_dev_alone_pins_pytest_cov() -> None:
    # Coverage is measured on dev's CI alone; a user never installs it.
    assert "pytest-cov" in _dev_pins()
    assert "pytest-cov" not in {_normal(name) for name in _requirements()}


def test_dev_yml_says_main_runs_the_nightly() -> None:
    header = WORKFLOW.read_text(encoding="utf-8").split("\nname:", 1)[0]
    assert "`main` has no CI" not in header
    assert "nightly.yml" in header
