"""The Copilot files, `copilot/` (Toolbox 7.2, ticket 13).

Each file is what tools/copilot_files.py writes from its source, keeps to the 9,000 characters
each file is held to, spaces and line breaks included, and teaches only what is true:
every Python block in it runs on the Example database in a stand-in Project of 9 (a block
calling a Project action that needs files or tables the stand-in lacks is read and its names
checked, not run), every Toolbox name it uses is public, and it uses none of the words the
glossary avoids that can only mean the wrong thing here, AVOIDED below: others, such as "import"
or "case", are everyday words too.
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import datetime
import io
import re
import shutil
import sys
from pathlib import Path

import copilot_eval
import copilot_files
import excel_eval
import notebook_runner
import offline_policy
import pytest
import toolbox_registry

import example_database
import sqlglot_composer
from sqlglot_composer import Project, SavedTable, admin, notebooks, onboarding

ROOT = Path(__file__).resolve().parents[1]
COPILOT = ROOT / "copilot"
sys.path.insert(0, str(COPILOT))

import count_characters  # noqa: E402
import merge_copilot_files  # noqa: E402

FILES = sorted(COPILOT.glob("*.txt"))
OBJECTIVE_FILES = [path for path in FILES if not path.name.startswith("00_")]
BLOCK = re.compile(r"```python\n(.*?)```", re.DOTALL)
# The Project the blocks run in: a copy of this Example project, with every table of the Example
# database added to its tables/ops/.
STAND_IN = ROOT / "example_projects" / "intermediate"
# The modules of the Toolbox a block may import from sqlglot_composer, beside its public names.
TOOLBOX_MODULES = frozenset({"admin", "lineage", "onboarding"})
# What a block may import from: the Toolbox, the Project's own folders and warehouse.py, the
# Example database's connection and Python's own.
IMPORTED_FROM = frozenset({"sqlglot_composer", "tables", "building_blocks", "warehouse",
                           "datetime", "math", "pathlib", "re", "sys", "typing",
                           "collections"})
# Project actions a block is read for, not run: each needs a file, a table or an answer of the
# user's that the stand-in lacks. tests/test_copilot_files_teach_9.py checks their arguments.
ACTIONS = frozenset({"cancel_column_change", "change", "change_column", "compare",
                     "convert_workbook", "new_block", "new_scheduled_run", "promote", "remove",
                     "remove_block", "start", "upgrade", "write_decision"})
# Names the files call that the user's own code defines, or Python has.
OWN_CALLS = frozenset({"connect", "query", "execute", "rows", "preview", "write", "create",
                       "write_days", "converted", "recent_runs", "statements"}
                      ) | frozenset(dir(builtins))
# Hive's own functions, which file 07 quotes from the Hive it converts: allowed as Hive's
# words in backticks, so a file writing COUNT(x) as a Toolbox name would pass this test; the
# block tests, which run the code, are what catch it.
HIVE_WORDS = frozenset({"COALESCE", "IN", "UPPER", "COUNT", "SUM", "AVG", "MIN", "MAX",
                        "ROW_NUMBER"})
# The Excel files, which turn a Formula workbook into Hive, loaded together, as the Excel
# evaluation names them: those every workbook loads, and those for a workbook with a total, a
# pivot and a Pivot filter.
EXCEL_NUMBERS = excel_eval.ALL_EXCEL_FILES
EXCEL_FILES = tuple(path.name for number in EXCEL_NUMBERS
                    for path in sorted(COPILOT.glob(f"{number}_*.txt")))
# File 19 writes a Metric request, plain text for the user's chatbot: no code, and no SQL.
METRIC_REQUEST = "19_metric_request.txt"
# Files 21 and 22 grow a table convert made from a PivotTable, its add-ons and its Pivot
# filters, each loaded with the files whose functions it uses, as the Copilot evaluation loads
# them (Toolbox 8.9, ticket 12).
GROWING_A_PIVOT = "21_growing_a_converted_pivot.txt"
PIVOT_FILTERS = "22_pivot_filters_at_scale.txt"
# Words the glossary says to avoid that can only mean the wrong thing in these files.
AVOIDED = ("raw SQL", "guardrail", "predicate", "schema file", "table config", "snippet",
           "boilerplate", "materialized view", "temp table", "set operation", "OVER clause",
           "framework", "library", "helper", "analytic function")


def blocks() -> list[tuple[str, int, str]]:
    """Each Python block of each Copilot file: (file, its number in the file, its code)."""
    return [(path.name, number, code) for path in FILES
            for number, code in enumerate(BLOCK.findall(path.read_text(encoding="utf-8")), 1)]


def test_each_file_is_what_its_source_writes() -> None:
    written = copilot_files.copilot_files()
    assert sorted(written) == [path.name for path in FILES]
    for path in FILES:
        assert path.read_text(encoding="utf-8") == written[path.name], path.name


def test_the_folder_holds_the_files_the_counter_the_workbooks_and_all_in_one() -> None:
    assert sorted(path.name for path in COPILOT.iterdir() if path.name != "__pycache__") == (
        sorted([path.name for path in FILES]
               + ["all_in_one", "count_characters.py", "examples", "formula_workbook.xlsx",
                  "workbook_text.py"]))
    assert all(path.suffix == ".xlsx" for path in (COPILOT / "examples").iterdir())
    assert ([path.name for path in (COPILOT / "all_in_one").iterdir()]
            == ["all_copilot_files.txt"])
    # Toolbox 9 (ticket 31) cuts the Workflow files, 13, 14, 16 and 17; the others keep their
    # numbers.
    assert [path.name[:2] for path in FILES] == [
        f"{n:02d}" for n in range(26) if n not in (13, 14, 16, 17)]


def test_all_in_one_merges_every_file_in_order() -> None:
    text = merge_copilot_files.MERGED.read_text(encoding="utf-8")
    assert text == merge_copilot_files.merged()
    assert [line[6:-6] for line in text.splitlines() if line.startswith("===== ")] == [
        path.name for path in FILES]
    for path in FILES:
        assert path.read_text(encoding="utf-8").rstrip() in text


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_each_file_fits_what_copilot_takes_spaces_and_line_breaks_included(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert count_characters.characters(text) <= count_characters.LIMIT == 9000
    assert count_characters.characters_on_windows(text) <= count_characters.LIMIT


@pytest.mark.parametrize("path", OBJECTIVE_FILES, ids=lambda path: path.name)
def test_each_objective_file_has_the_same_parts(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    version = f"{toolbox_registry.PRODUCT} {sqlglot_composer.TOOLBOX_VERSION}"
    assert version in text.splitlines()[0]
    # Each is written to docs/agents/instruction-rules.md: it defines its Terms and ends on a
    # Self-check; each but the Excel files, which write Hive, and file 19, which writes a Metric
    # request, names its Toolbox functions.
    parts: tuple[str, ...] = ("Objective: ", "Load this file when", "## Terms", "## Self-check")
    if path.name not in (*EXCEL_FILES, METRIC_REQUEST):
        parts += ("## Names for this objective, with their arguments",)
    assert re.findall(r"^## (.+)$", text, re.MULTILINE)[-1] == "Self-check"
    for part in parts:
        assert part in text, part
    # The Excel files write Hive, no Toolbox code; file 18 gives a Scheduled run's cells, and
    # leaves a Statement of its own to file 03; file 19 writes no code at all; files 21 and 22
    # are loaded with files that hold the block, 03, 05 and 06, and 06, and hold A11 themselves
    # (Toolbox 8.9, ticket 12).
    if path.name in (GROWING_A_PIVOT, PIVOT_FILTERS):
        assert copilot_files.LEAN.read_text(encoding="utf-8").strip() in text
    if path.name not in (*EXCEL_FILES, "18_scheduled_runs.txt", METRIC_REQUEST,
                         GROWING_A_PIVOT, PIVOT_FILTERS):
        assert copilot_files.block(copilot_files.ALWAYS) in text
        # Ticket 17: rule A11, Hive that stays small, right after the block; the shared one,
        # or a file's own shorter one where the shared one doesn't fit.
        after = text.split(copilot_files.block(copilot_files.ALWAYS))[1]
        assert after.startswith("\n- **A11** Read each Derived table once; SELECT in it only")


# Toolbox 8.11, ticket 11: rule A12, Copilot says when it leaves what the Toolbox does, in each
# file holding the shared block, after A11; and A10 names file 25, which ticket 08 added.
@pytest.mark.parametrize("path", OBJECTIVE_FILES, ids=lambda path: path.name)
def test_rule_a12_is_in_each_file_that_writes_toolbox_code(
        path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    a12 = copilot_files.OUTSIDE_THE_TOOLBOX.read_text(encoding="utf-8").strip()
    always = copilot_files.block(copilot_files.ALWAYS)
    if always in text:
        assert "25 ALTER and removing" in " ".join(always.split())
        assert "in no file, A12." in always
        after = text.split(always)[1]
        assert after.index("- **A11** ") < after.index(a12)
    else:
        assert a12 not in text
    one_line = " ".join(a12.split())
    assert "Outside the Toolbox: <what>, because" in one_line
    for mark in ("[Toolbox], its call", "[by hand], what only the user does",
                 "[Copilot's own], the line's step, never refused"):
        assert mark in one_line


# Ticket 06's pivot rules, by their IDs (.scratch/toolbox-8-9/issues/06-pivots-in-code.md):
# file 20 holds each, but the Pivot filters' (PF), which file 24 holds since ticket 14 split
# them out to fit, so the Copilot path and the code path give the same Hive. Ticket 18 took
# out PV8 and PC3, a total's blank and its calculated item, which PL2 names now.
PIVOT_RULES = ([f"PR{n}" for n in range(1, 6)] + [f"PV{n}" for n in range(1, 8)]
               + ["PC1", "PC2", "PL1", "PL2"]
               + [f"PF{n}" for n in range(1, 6)] + ["PG1", "PG2"]
               + [f"PS{n}" for n in range(1, 5)] + ["PN1", "PN2"]
               + [f"PX{n}" for n in range(1, 8)])


def test_files_20_and_24_hold_every_pivot_rule() -> None:
    pivots = (COPILOT / "20_excel_pivot_tables.txt").read_text(encoding="utf-8")
    filters = (COPILOT / "24_excel_pivot_filters.txt").read_text(encoding="utf-8")
    for rule in PIVOT_RULES:
        holder, other = (filters, pivots) if rule.startswith("PF") else (pivots, filters)
        assert f"- **{rule}** " in holder and f"- **{rule}** " not in other, rule


def test_file_24_has_copilot_mark_each_pivot_filter() -> None:
    text = (COPILOT / "24_excel_pivot_filters.txt").read_text(encoding="utf-8")
    assert "`-- Pivot filter: <kind> <field>`" in text


def test_start_here_loads_the_excel_files_the_evaluation_loads() -> None:
    # Each Excel file a task of the Excel evaluation loads in arm C is in a row of file 00's
    # Index, beside the three every workbook loads, and R6 adds them up for a workbook with
    # several: 23 for a total, 20 for a pivot and 24 for its Pivot filter.
    text = (COPILOT / "00_start_here.txt").read_text(encoding="utf-8")
    every = excel_eval.EXCEL_FILES
    for extra in ((), (excel_eval.TOTALS_FILE,), (excel_eval.PIVOT_FILE,),
                  (excel_eval.PIVOT_FILE, excel_eval.PIVOT_FILTER_FILE)):
        assert f"| {', '.join((*every, *extra))} |" in text, extra
    loaded = {number for task in excel_eval.TASKS for number in excel_eval.workbook_files(task)}
    assert loaded == set(EXCEL_NUMBERS)
    assert "23 if it has a total; 20 if a PivotTable, 24 if one is filtered" in " ".join(
        text.split())


@pytest.mark.parametrize("objective", sorted(copilot_eval.LOADED_WITH))
def test_start_here_loads_files_21_and_22_with_the_files_the_evaluation_loads(
        objective: str) -> None:
    text = (COPILOT / "00_start_here.txt").read_text(encoding="utf-8")
    loaded = copilot_eval.objective_files(objective)
    assert f"| {', '.join(loaded)} |" in text


def test_file_22_says_what_the_pivot_filter_decision_does_and_the_users_words() -> None:
    # Ticket 08's four answers in its words, its counts and its names, both paths equal; and
    # the user's (2026-11-19): "emphasize how many different tables it would create". In 9 an
    # answer is convert_workbook's filters= (tests/test_convert_workbook_9.py).
    text = " ".join((COPILOT / PIVOT_FILTERS).read_text(encoding="utf-8").split())
    for said in ('"keep", proposed: 1 table', '"fold", like dragging the field from Filters '
                 "to Rows: 1 table", '"batch": 1 table partitioned on the field, a Partition '
                 "per value", '"tables", like Show Report Filter Pages: a table per value',
                 "Region 3 and Site 100 make at least 300",
                 "A filter with 100 conditions would make 100 tables, but the higher layer "
                 "filter may have only 3, which is manageable.",
                 "a blank `_blank`, a day `_2026_09_23`, a clash `_2`",
                 "A Timeline's days each make a table",
                 'A value filter (Top 10) has only "keep" or "fold"'):
        assert said in text, said


def test_file_21_says_convert_left_the_totals_out_and_what_months_gave() -> None:
    # Ticket 18's totals, left out of a pivot's table and named in its checklist, and ticket
    # 06's PR3 label for Months.
    text = " ".join((COPILOT / GROWING_A_PIVOT).read_text(encoding="utf-8").split())
    for said in ("where convert left the totals out of the pivot's table and named each in "
                 "its checklist", "where convert's Months grouping gave a label, Sep"):
        assert said in text, said


def test_file_20_has_copilot_name_each_total_left_out_as_the_code_does() -> None:
    # Ticket 18 (the user, 2026-11-19): a pivot is one table, each total named with the GROUP
    # BY that gives it, of its table or, for a total no sum of the rows gives, of the source.
    text = " ".join((COPILOT / "20_excel_pivot_tables.txt").read_text(encoding="utf-8").split())
    for said in ("**A pivot is one table, its totals left out**", "Never a total row, a ROLLUP "
                 "or a block for a total", "say it isn't a sum of the rows",
                 "say Excel shows it blank", "added into the total, counted twice",
                 "file 21's R9"):
        assert said in text, said
    assert "(grand total)" not in text and "PV8" not in text and "PC3" not in text


def test_start_here_names_every_other_file() -> None:
    text = (COPILOT / "00_start_here.txt").read_text(encoding="utf-8")
    for path in OBJECTIVE_FILES:
        assert f"`{path.name}`" in text


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_no_file_reaches_off_this_computer_or_hides_text(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert not offline_policy.URL.search(text)
    assert offline_policy.external_references(text) == []
    assert text.isascii()


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_no_file_uses_a_word_the_glossary_avoids(path: Path) -> None:
    text = path.read_text(encoding="utf-8").lower()
    assert [word for word in AVOIDED if word.lower() in text] == []


@pytest.mark.parametrize(("name", "number", "code"), blocks(),
                         ids=[f"{name}-{number}" for name, number, _ in blocks()])
def test_every_block_imports_public_names_by_name(name: str, number: int, code: str) -> None:
    public = set(sqlglot_composer.__all__) | TOOLBOX_MODULES
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Import):
            modules, names = [alias.name for alias in node.names], []
        elif isinstance(node, ast.ImportFrom):
            modules, names = [node.module or "."], [alias.name for alias in node.names]
        else:
            continue
        assert {module.split(".")[0] for module in modules} <= IMPORTED_FROM
        for module in modules:
            assert not module.startswith("sqlglot_composer."), module
            if module == "sqlglot_composer":
                assert set(names) <= public, sorted(set(names) - public)


def _called_names(text: str) -> set[str]:
    """Each function the Python in backticks calls, as name or module.name."""
    called = set()
    for span in re.findall(r"`([^`\n]+)`", text):
        try:
            tree = ast.parse(span.strip())
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                called.add(node.func.id)
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                  and isinstance(node.func.value, ast.Name)
                  and node.func.value.id in ("project", "Project", "onboarding", "admin")):
                called.add(f"{node.func.value.id}.{node.func.attr}")
    return called


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_every_function_named_in_backticks_is_the_toolboxs_or_the_users(path: Path) -> None:
    public = (set(sqlglot_composer.__all__) | OWN_CALLS | HIVE_WORDS
              | {f"{owner}.{n}" for owner in ("project", "Project") for n in dir(Project)}
              | {f"onboarding.{n}" for n in onboarding.__all__}
              | {f"admin.{n}" for n in admin.__all__})
    assert sorted(_called_names(path.read_text(encoding="utf-8")) - public) == []


def table_named_in(code: str) -> str | None:
    """The table a block defines, "mart_dev.job_days", if it is a table's own file."""
    for node in ast.parse(code).body:
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
                and node.value.func.id in ("Table", "SavedTable")
                and node.value.args and isinstance(node.value.args[0], ast.Constant)):
            return str(node.value.args[0].value)
    return None


def table_path(root: Path, name: str) -> Path:
    """Where a Project keeps a table's file: tables/<database>/<table>.py."""
    database, _, table = name.partition(".")
    return root / "tables" / database / f"{table}.py"


def write_table(root: Path, name: str, code: str) -> None:
    path = table_path(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code, encoding="utf-8")


def write_stand_in(root: Path) -> None:
    """Write a Project of 9 in `root`: the Example project's, with a file for each table of the
    Example database and each table a block of the Copilot files defines, that it lacks."""
    shutil.copytree(STAND_IN, root)
    source = Path(example_database.__file__).read_text(encoding="utf-8")
    for node in ast.parse(source).body:
        text = ast.get_source_segment(source, node) or ""
        named = table_named_in(text) if isinstance(node, ast.Assign) else None
        if named is not None and not table_path(root, named).exists():
            write_table(root, named, f"from sqlglot_composer import Table\n\n{text}\n")
    for _, _, code in blocks():
        name = table_named_in(code)
        if name is not None and not table_path(root, name).exists():
            write_table(root, name, code)


def run_first_cells(root: Path, name: str) -> tuple[Path, dict[str, object]]:
    """Run a file's first cells, a Scheduled run's Setup cell for file 18 and the workbench's
    connection for the others, and give the folder they run in and the names they make."""
    folder = root / "admin"
    cells = "from warehouse import connect, execute, query\n"
    if name.startswith("18_"):
        folder = root / "scheduled_runs" / "daily_team"
        cells = next(text for kind, text in notebooks.read_cells(folder / "daily_team.ipynb")
                     if kind == "code" and text.startswith("# Setup"))
    scope: dict[str, object] = {"__name__": "__main__"}
    with contextlib.chdir(folder):
        notebook_runner.run_cell(cells, scope)
    scope["connect"](example_database)  # type: ignore[operator]
    scope.update(project=Project(root), days=[datetime.date(2026, 9, 23)])
    return folder, scope


def run_block(root: Path, folder: Path, scope: dict[str, object], code: str) -> str | None:
    """Run a block, giving None where it runs, else what stopped it: a table's file gives its
    Hive and, for a Saved table, its preview's rows; a cell runs after the cells above it, and
    none of its Run days fails."""
    name = table_named_in(code)
    called = copilot_eval.calls(ast.parse(code))
    needs_a_file = {"file", "files"} & {
        keyword.arg for node in ast.walk(ast.parse(code)) if isinstance(node, ast.Call)
        for keyword in node.keywords}
    if called & ACTIONS or ("convert" in called and needs_a_file):
        return None
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.chdir(folder):
            if name is None:
                notebook_runner.run_cell(code, scope)
            else:
                write_table(root, name, code)
                table = Project(root).table(name)
                if isinstance(table, SavedTable):
                    table.hive()
                    table.preview(example_database.query)
    except Exception as error:  # a block may fail in any way: the test shows which
        return f"{type(error).__name__}: {error}"
    log = folder / "run_log.csv"
    if not log.is_file():
        return None
    failed = [line for line in log.read_text(encoding="utf-8").splitlines() if "failed" in line]
    log.unlink()  # so the next block answers for its own Run days
    return "\n".join(failed) or None


@pytest.fixture(scope="module")
def ran(tmp_path_factory: pytest.TempPathFactory) -> dict[tuple[str, int], str | None]:
    """Each block run in a stand-in Project of its Copilot file's, as the user runs it: None
    where it ran, else what stopped it."""
    found = {}
    with pytest.MonkeyPatch.context() as path_kept:
        # A Scheduled run's Setup cell puts its Project on the path a second time, which would
        # stay there for the test files after this one.
        path_kept.setattr(sys, "path", list(sys.path))
        for path in FILES:
            codes = BLOCK.findall(path.read_text(encoding="utf-8"))
            if not codes:
                continue
            root = tmp_path_factory.mktemp(path.stem[:2]) / "project"
            write_stand_in(root)
            with (copilot_eval.example_setting(), copilot_eval.times_pinned(),
                  copilot_eval.project_on_the_path(root)):
                folder, scope = run_first_cells(root, path.name)
                for number, code in enumerate(codes, 1):
                    found[(path.name, number)] = run_block(root, folder, scope, code)
    return found


@pytest.mark.parametrize(("name", "number", "code"), blocks(),
                         ids=[f"{name}-{number}" for name, number, _ in blocks()])
def test_every_block_runs_on_the_example_database(
        ran: dict[tuple[str, int], str | None], name: str, number: int, code: str) -> None:
    assert ran[(name, number)] is None


HIVE_BLOCK = re.compile(r"```sql\n(.*?)```", re.DOTALL)


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_every_hive_block_runs_on_the_example_database_once_filled_in(path: Path) -> None:
    for hive in HIVE_BLOCK.findall(path.read_text(encoding="utf-8")):
        assert not example_database.query(
            hive.replace("<database>", "ops")).empty
