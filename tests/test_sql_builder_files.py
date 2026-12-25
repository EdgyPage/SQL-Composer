"""SQL Builder's files: sample rows in from CSVs, and what is drawn out as files
(toolbox-9-build ticket 67).

It stands alone. Its sample rows come from the Inputs folder, `inputs/` beside the notebook,
from another folder, from an upload, or pasted; and it saves to the Outputs folder, `outputs/`,
the SQL as a `.hql` that `onboarding.convert` takes, the same as a `.txt`, and the drawing as a
Formula workbook. Nothing in it can reach a warehouse or a Project.

Each test works in a folder of its own, as a notebook there would, through the controls and
their handlers; `builder_notebook.py`'s docstring names each control. What is said is asked for
in one line that holds every word given, wherever it is shown.
"""

from __future__ import annotations

import ast
import inspect
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import test_convert as hive_conversion
from builder_notebook import (
    LABELS, SAMPLES, choose_shape, control, controls, fill, give_file, grouped, keeping,
    keeping_first, markup_of, new_builder, note_of, open_workbook, press, set_to, shown_widgets,
    with_value, words_of,
)
from conftest import example_database, tree_state

from sqlglot_composer import SQLBuilder, onboarding
from sqlglot_composer.sql_builder.saved_words import without_own_words

ROOT = Path(__file__).resolve().parent.parent
TOOLBOX = ROOT / "sqlglot_composer"
# A Project started on disk, the test in its admin/, with the Dev Database mart_dev.
project = hive_conversion.project

RUNS = ("run_id,job_id,status,duration_mins\n1,10,SUCCESS,12\n2,10,FAILED,3\n"
        "3,11,SUCCESS,40\n")
JOBS = "job_id,job_name,team\n10,nightly_load,data\n11,billing_rollup,finance\n"
TWO_TABLES = {"ops.job_runs.csv": RUNS, "ops.jobs.csv": JOBS}
FILTER = keeping("all", with_value("status", "=", "SUCCESS"))
JOIN = ("join", {"other": "jobs", "keys": ["job_id"], "other_keys": ["job_id"],
                 "kind": "LeftOuter", "columns": ["team"]})
SAVED_ENDS = {"Save SQL": ".hql", "Save as text": ".txt", "Save as Excel": ".xlsx"}
UPLOAD = "Upload a CSV"


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The notebook's folder, the test in it, in one that holds nothing else."""
    beside = tmp_path / "work"
    beside.mkdir()
    monkeypatch.chdir(beside)
    return beside


def put_files(folder: Path, files: dict[str, str | bytes], inside: str = "inputs") -> None:
    (folder / inside).mkdir(exist_ok=True)
    for name, content in files.items():
        data = content.encode("utf-8") if isinstance(content, str) else content
        (folder / inside / name).write_bytes(data)


def builder_with(folder: Path, files: dict[str, str | bytes]) -> Any:
    """SQL Builder opened beside `files` in inputs/, each one ticked."""
    put_files(folder, files)
    builder = SQLBuilder()
    for name in files:
        set_to(builder, name, True)
    return builder


def add_shapes(builder: Any, *shapes: tuple[str, dict[str, Any]]) -> None:
    for kind, answers in shapes:
        press(builder, LABELS[kind])
        fill(builder, kind, answers)


def ready_to_save() -> Any:
    """A drawing that can be saved as good_runs, over pasted rows."""
    builder = new_builder({"job_runs": RUNS})
    set_to(builder, "The database they are in", "ops")
    set_to(builder, "The table you save is called", "good_runs")
    add_shapes(builder, FILTER)
    return builder


def files_listed(builder: Any) -> dict[str, bool]:
    """Each CSV listed, and whether its box is ticked."""
    return {widget.description: widget.value for widget in shown_widgets(builder.whole)
            if type(widget).__name__ == "Checkbox" and widget.description.endswith(".csv")}


def holds(line: str, word: str) -> bool:
    """Whether a line holds a word, in any case; ops.jobs.csv doesn't hold the file jobs.csv."""
    not_a_part = r"(?<![\w.])" if word.endswith(".csv") else ""
    return re.search(not_a_part + re.escape(word), line, re.IGNORECASE) is not None


def says(builder: Any, *words: str) -> bool:
    """Whether one line shown holds each of these words."""
    lines = words_of(builder.whole).split("\n")
    return any(all(holds(line, word) for word in words) for line in lines)


def assert_refused(builder: Any, *words: str) -> None:
    said = note_of(builder)
    assert said.startswith("Not done. "), said
    for word in words:
        assert holds(said, word), said


def sql_of(builder: Any) -> str:
    return control(builder, "The SQL").value


def replace_button(builder: Any) -> Any:
    """The one button shown that replaces a file, or None."""
    found = [widget for widget in shown_widgets(builder.whole)
             if type(widget).__name__ == "Button" and widget.description.startswith("Replace ")]
    assert len(found) <= 1, [each.description for each in found]
    return found[0] if found else None


def everything_in(folder: Path) -> set[str]:
    return {path.relative_to(folder).as_posix() for path in folder.rglob("*")
            if path.is_file()}


# --- Sample rows from files -------------------------------------------------------------------


def test_each_csv_of_the_inputs_folder_has_a_box_to_tick(folder: Path) -> None:
    put_files(folder, {**TWO_TABLES, "notes.txt": "not a table"})
    builder = SQLBuilder()
    assert files_listed(builder) == {"ops.job_runs.csv": False, "ops.jobs.csv": False}
    assert list(builder.drawing.sources) == list(SAMPLES)


def test_a_files_name_is_its_tables(folder: Path) -> None:
    builder = builder_with(folder, {"raw.runs.csv": RUNS, "ops.jobs.csv": JOBS})
    assert list(builder.drawing.sources) == ["runs", "jobs"]  # the samples made way
    set_to(builder, "Start from", "runs")
    add_shapes(builder, JOIN)
    assert "FROM raw.runs AS " in sql_of(builder)
    assert "LEFT JOIN ops.jobs AS " in sql_of(builder)


def test_a_table_loaded_from_a_file_has_its_rows(folder: Path) -> None:
    builder = builder_with(folder, {"ops.jobs.csv": JOBS})
    assert builder.drawing.table("jobs").rows == [
        {"job_id": 10, "job_name": "nightly_load", "team": "data"},
        {"job_id": 11, "job_name": "billing_rollup", "team": "finance"}]


def test_files_with_no_database_in_their_names_ask_for_it_once(folder: Path) -> None:
    builder = builder_with(folder, {
        "job_runs.csv": RUNS, "jobs.csv": JOBS, "raw.costs.csv": "cost_id,cost\n10,2\n"})
    assert says(builder, "database", "job_runs", "jobs")
    set_to(builder, "The database they are in", "ops")
    assert not says(builder, "database", "job_runs", "jobs")
    to_costs = {"other": "costs", "keys": ["job_id"], "other_keys": ["cost_id"],
                "kind": "LeftOuter", "columns": ["cost"]}
    add_shapes(builder, JOIN, ("join", to_costs))
    for name in ("ops.job_runs", "ops.jobs", "raw.costs"):
        assert name in sql_of(builder)


def test_an_unticked_files_table_goes(folder: Path) -> None:
    builder = builder_with(folder, TWO_TABLES)
    set_to(builder, "ops.jobs.csv", False)
    assert list(builder.drawing.sources) == ["job_runs"]


def test_a_file_a_shape_uses_stays_ticked_and_says_why(folder: Path) -> None:
    builder = builder_with(folder, TWO_TABLES)
    add_shapes(builder, JOIN)
    set_to(builder, "ops.jobs.csv", False)
    assert_refused(builder, "jobs", "Step 1")
    assert files_listed(builder)["ops.jobs.csv"]
    assert "jobs" in builder.drawing.sources


def test_the_only_file_can_be_unticked_and_the_drawing_has_no_rows(folder: Path) -> None:
    builder = builder_with(folder, {"ops.job_runs.csv": RUNS})
    add_shapes(builder, FILTER)
    drawn = sql_of(builder)
    set_to(builder, "ops.job_runs.csv", False)

    assert files_listed(builder) == {"ops.job_runs.csv": False}
    assert not note_of(builder).startswith("Not done")
    assert says(builder, "job_runs", "no rows", "ops.job_runs.csv")
    assert builder.drawing.table("job_runs").rows == []
    assert sql_of(builder) == drawn  # the columns stay, so the steps do too

    set_to(builder, "ops.job_runs.csv", True)
    assert len(builder.drawing.table("job_runs").rows) == 3
    assert list(builder.drawing.sources) == ["job_runs"]


def test_undo_ticks_the_only_file_again(folder: Path) -> None:
    builder = builder_with(folder, {"ops.jobs.csv": JOBS})
    set_to(builder, "ops.jobs.csv", False)
    press(builder, "Undo")
    assert files_listed(builder) == {"ops.jobs.csv": True}
    assert len(builder.drawing.table("jobs").rows) == 2


def test_the_only_file_is_swapped_for_another(folder: Path) -> None:
    """With nothing drawn, the table left with no rows makes way, as the samples do."""
    put_files(folder, TWO_TABLES)
    builder = SQLBuilder()
    set_to(builder, "ops.jobs.csv", True)
    set_to(builder, "ops.jobs.csv", False)
    set_to(builder, "ops.job_runs.csv", True)
    assert list(builder.drawing.sources) == ["job_runs"]
    assert builder.drawing.start == "job_runs"


@pytest.mark.parametrize("separator", [";", "\t"], ids=["semicolons", "tabs"])
def test_a_csv_separated_by_semicolons_or_tabs_is_read(folder: Path, separator: str) -> None:
    given = f"job_id{separator}name\n10{separator}\"a{separator}b, c\"\n11{separator}x\n"
    builder = builder_with(folder, {"ops.jobs.csv": given})
    assert builder.drawing.table("jobs").columns == ["job_id", "name"]
    assert builder.drawing.table("jobs").rows == [
        {"job_id": 10, "name": f"a{separator}b, c"}, {"job_id": 11, "name": "x"}]
    assert not says(builder, "one column")


def test_a_long_csv_of_semicolons_is_cut_between_two_rows(folder: Path) -> None:
    rows = "".join(f'{number};"two\nlines"\n' for number in range(600))
    builder = builder_with(folder, {"ops.jobs.csv": f"job_id;name\n{rows}"})
    table = builder.drawing.table("jobs")
    assert len(table.rows) == 500 and table.rows[-1] == {"job_id": 499, "name": "two\nlines"}


def test_a_csv_that_gives_one_column_says_so(folder: Path) -> None:
    builder = builder_with(folder, {"ops.jobs.csv": "job_id|team\n10|data\n"})
    assert says(builder, "ops.jobs.csv", "one column", "job_id|team", "semicolons")


def test_changing_a_loaded_tables_rows_leaves_its_file(folder: Path) -> None:
    builder = builder_with(folder, {"ops.jobs.csv": JOBS})
    set_to(builder, "Its rows", "job_id,team\n10,mine\n")
    assert (folder / "inputs/ops.jobs.csv").read_bytes() == JOBS.encode("utf-8")
    assert builder.drawing.table("jobs").rows == [{"job_id": 10, "team": "mine"}]


def test_a_file_saved_by_excel_starts_with_its_first_columns_name(folder: Path) -> None:
    """Excel's "CSV UTF-8" puts a mark no one sees before the first name."""
    builder = builder_with(folder, {"ops.jobs.csv": b"\xef\xbb\xbf" + JOBS.encode("utf-8")})
    assert builder.drawing.table("jobs").columns == ["job_id", "job_name", "team"]


def test_a_header_alone_is_a_table_whose_shapes_work(folder: Path) -> None:
    builder = builder_with(folder, {"ops.job_runs.csv": "run_id,job_id,status\n"})
    assert builder.drawing.table("job_runs").columns == ["run_id", "job_id", "status"]
    assert builder.drawing.table("job_runs").rows == []
    add_shapes(builder, FILTER)
    assert "FROM ops.job_runs\nWHERE\n  status = 'SUCCESS'" in sql_of(builder)


def test_a_table_with_no_rows_names_the_csv_that_would_fill_it(folder: Path) -> None:
    builder = new_builder({"job_runs": "run_id,job_id,status"})
    set_to(builder, "The database they are in", "ops")
    add_shapes(builder, FILTER)
    assert "ops.job_runs.csv" in words_of(builder.panel)


def test_a_large_file_gives_its_first_rows_and_says_so(folder: Path) -> None:
    lines = "".join(f"{number},x\n" for number in range(1, 30_001))
    builder = builder_with(folder, {"ops.events.csv": f"event_id,kind\n{lines}"})
    rows = builder.drawing.table("events").rows
    assert 0 < len(rows) < 30_000
    assert [row["event_id"] for row in rows] == list(range(1, len(rows) + 1))
    beside_the_table = words_of(builder.tables).replace(",", "").lower()
    assert f"first {len(rows)} rows" in beside_the_table


def test_a_small_files_rows_are_all_there_and_nothing_says_otherwise(folder: Path) -> None:
    builder = builder_with(folder, {"ops.jobs.csv": JOBS})
    assert "first 2 rows" not in words_of(builder.tables)


# --- Files it can't take, each said plainly ---------------------------------------------------


@pytest.mark.parametrize(("content", "why"), [
    (b"", "empty"), (b"PK\x03\x04\x00\x00\xff\xfe\x81\x8d", "text"),
], ids=["an empty file", "no text"])
def test_a_file_that_cannot_be_read_is_named_with_why_and_the_rest_load(
        folder: Path, content: bytes, why: str) -> None:
    put_files(folder, {"ops.bad.csv": content, **TWO_TABLES})
    builder = SQLBuilder()
    set_to(builder, "ops.bad.csv", True)
    assert_refused(builder, "ops.bad.csv", why)
    assert not files_listed(builder)["ops.bad.csv"]
    for name in TWO_TABLES:
        set_to(builder, name, True)
    assert list(builder.drawing.sources) == ["job_runs", "jobs"]


def test_a_file_gone_since_it_was_listed_is_said(folder: Path) -> None:
    put_files(folder, TWO_TABLES)
    builder = SQLBuilder()
    (folder / "inputs/ops.jobs.csv").unlink()
    set_to(builder, "ops.jobs.csv", True)
    assert_refused(builder, "ops.jobs.csv")
    assert "Errno" not in note_of(builder)


@pytest.mark.parametrize(("name", "table"), [
    ("Sales 2026.csv", "sales_2026"), ("orders (1).csv", "orders_1"),
    ("ops.job-runs.csv", "ops.job_runs"), ("ops.Order Lines.csv", "ops.order_lines"),
    ("my db.jobs.csv", "my_db_jobs"), ("a.b.c.csv", "a_b_c"), ("runs.2026.csv", "runs_2026"),
    ("2026 sales.csv", "table_2026_sales"), ("ops.select.csv", "ops.table_select"),
    ("%.csv", "table_1"), ("Köln.csv", "koln")])
def test_a_file_whose_name_sql_cannot_take_loads_by_a_plain_one(
        folder: Path, name: str, table: str) -> None:
    builder = builder_with(folder, {name: RUNS})
    called = table.rpartition(".")[2]
    assert list(builder.drawing.sources) == [called] and files_listed(builder) == {name: True}
    assert note_of(builder).startswith("Done. ")
    assert name in note_of(builder) and f" {called} " in note_of(builder)
    add_shapes(builder, FILTER)
    assert f"FROM {table}\n" in sql_of(builder)


@pytest.mark.parametrize("name", ["Job_Runs.csv", "ops.JOB_RUNS.csv", "ops._runs.csv"])
def test_a_name_sql_takes_stays_whatever_its_case(folder: Path, name: str) -> None:
    builder = builder_with(folder, {name: RUNS})
    assert list(builder.drawing.sources) == [name.removesuffix(".csv").rpartition(".")[2]]
    assert "called" not in note_of(builder) and "3 rows" in note_of(builder)


@pytest.mark.parametrize("names", [
    ("orders (1).csv", "orders-1.csv"), ("orders_1.csv", "orders (1).csv"),
    ("orders (1).csv", "orders_1.csv")])
def test_files_that_would_be_one_table_are_numbered(
        folder: Path, names: tuple[str, str]) -> None:
    builder = builder_with(folder, dict.fromkeys(names, JOBS))
    assert list(builder.drawing.sources) == ["orders_1", "orders_1_2"]
    assert names[1] in note_of(builder) and "orders_1_2" in note_of(builder)
    set_to(builder, "Start from", "orders_1_2")
    add_shapes(builder, ("filter", keeping("all", with_value("team", "=", "data"))[1]))
    assert "FROM orders_1_2\n" in sql_of(builder)
    press(builder, "Read the folder again")
    assert "FROM orders_1_2\n" in sql_of(builder)
    assert not says(builder, *names, "Untick")


def test_columns_sql_cannot_take_get_plain_names_and_a_note_says_which(folder: Path) -> None:
    header = 'Order ID,order-id,order_id_2,"Total, net",Status,%'
    builder = builder_with(folder, {"orders.csv": f"{header}\n1,2,3,4,5,6\n"})
    assert builder.drawing.table("orders").rows == [
        {"order_id": 1, "order_id_3": 2, "order_id_2": 3, "total_net": 4, "Status": 5,
         "column_6": 6}]
    said = note_of(builder)
    for was, name in (("Order ID", "order_id"), ("order-id", "order_id_3"),
                      ("Total, net", "total_net"), ("%", "column_6")):
        assert f"{was} is called {name}" in said
    assert "Status is" not in said
    assert not says(builder, "still needs")


def test_pasted_rows_get_plain_column_names_too(folder: Path) -> None:
    builder = new_builder({"job_runs": RUNS})
    set_to(builder, "Its rows", "Order ID\tTotal\n1\t2\n")
    assert builder.drawing.table("job_runs").rows == [{"order_id": 1, "Total": 2}]
    assert "Order ID is called order_id" in note_of(builder)
    assert control(builder, "Its rows").value == "order_id\tTotal\n1\t2\n"


def test_a_file_read_again_with_a_new_header_says_what_it_is_called(folder: Path) -> None:
    builder = builder_with(folder, {"ops.jobs.csv": JOBS})
    put_files(folder, {"ops.jobs.csv": JOBS.replace("team", "Team Name")})
    press(builder, "Read the folder again")
    assert builder.drawing.table("jobs").columns == ["job_id", "job_name", "team_name"]
    assert "Team Name is called team_name" in note_of(builder)


def test_an_uploaded_file_keeps_its_name_whatever_it_is(folder: Path) -> None:
    builder = SQLBuilder()
    give_file(builder, UPLOAD, "orders (1).csv", JOBS.encode("utf-8"))
    assert everything_in(folder) == {"inputs/orders (1).csv"}


def test_a_second_file_for_one_table_is_refused_naming_both(folder: Path) -> None:
    put_files(folder, {"ops.jobs.csv": JOBS, "jobs.csv": "job_id\n99\n"})
    builder = SQLBuilder()
    set_to(builder, "The database they are in", "ops")
    set_to(builder, "ops.jobs.csv", True)
    set_to(builder, "jobs.csv", True)
    assert_refused(builder, "ops.jobs.csv", "jobs.csv")
    assert files_listed(builder) == {"ops.jobs.csv": True, "jobs.csv": False}
    assert list(builder.drawing.sources) == ["jobs"]


def test_a_database_typed_that_makes_two_files_one_table_is_said(folder: Path) -> None:
    builder = builder_with(folder, {"ops.jobs.csv": JOBS, "jobs.csv": "job_id\n99\n"})
    assert not says(builder, "ops.jobs.csv", "jobs.csv")
    set_to(builder, "The database they are in", "ops")
    assert says(builder, "ops.jobs.csv", "jobs.csv")


# --- The folder -------------------------------------------------------------------------------


@pytest.mark.parametrize("is_there", [True, False], ids=["empty", "not there"])
def test_an_inputs_folder_with_no_csv_says_what_to_put_where(
        folder: Path, is_there: bool) -> None:
    if is_there:
        (folder / "inputs").mkdir()
    builder = SQLBuilder()
    assert files_listed(builder) == {}
    assert says(builder, "no csv", "inputs")


def test_the_folder_read_again_shows_a_new_file_and_new_rows(folder: Path) -> None:
    builder = builder_with(folder, {"ops.jobs.csv": JOBS})
    put_files(folder, {"ops.jobs.csv": JOBS + "12,weekly_report,data\n",
                       "ops.job_runs.csv": RUNS})
    assert "ops.job_runs.csv" not in files_listed(builder)
    press(builder, "Read the folder again")
    assert files_listed(builder) == {"ops.job_runs.csv": False, "ops.jobs.csv": True}
    assert [row["job_id"] for row in builder.drawing.table("jobs").rows] == [10, 11, 12]


def test_another_folders_files_are_listed(folder: Path) -> None:
    put_files(folder, {"ops.jobs.csv": JOBS}, inside="samples")
    builder = SQLBuilder()
    set_to(builder, "Folder of CSV files", "samples")
    assert files_listed(builder) == {"ops.jobs.csv": False}
    set_to(builder, "ops.jobs.csv", True)
    assert list(builder.drawing.sources) == ["jobs"]


def test_a_folder_that_is_not_there_is_named(folder: Path) -> None:
    builder = SQLBuilder()
    set_to(builder, "Folder of CSV files", "nowhere")
    assert says(builder, "nowhere", "no folder")


# --- Upload -----------------------------------------------------------------------------------


def test_an_uploaded_csv_goes_in_the_inputs_folder_and_is_listed(folder: Path) -> None:
    builder = SQLBuilder()
    give_file(builder, UPLOAD, "ops.jobs.csv", JOBS.encode("utf-8"))
    assert (folder / "inputs/ops.jobs.csv").read_bytes() == JOBS.encode("utf-8")
    assert "ops.jobs.csv" in files_listed(builder)
    assert says(builder, "inputs/ops.jobs.csv")


@pytest.mark.parametrize("name", [
    "../stolen.csv", "../../stolen.csv", "deep/er/stolen.csv", "..\\stolen.csv",
    "D:\\data\\stolen.csv"])
def test_an_uploads_name_never_leads_out_of_the_inputs_folder(folder: Path, name: str) -> None:
    builder = SQLBuilder()
    give_file(builder, UPLOAD, name, JOBS.encode("utf-8"))
    assert everything_in(folder.parent) <= {"work/inputs/stolen.csv"}


def test_an_upload_replaces_a_file_only_after_a_second_press(folder: Path) -> None:
    put_files(folder, {"ops.jobs.csv": JOBS})
    builder = SQLBuilder()
    give_file(builder, UPLOAD, "ops.jobs.csv", b"job_id\n99\n")
    assert_refused(builder, "inputs/ops.jobs.csv")
    assert (folder / "inputs/ops.jobs.csv").read_bytes() == JOBS.encode("utf-8")
    assert "ops.jobs.csv" in replace_button(builder).description
    replace_button(builder).click()
    assert (folder / "inputs/ops.jobs.csv").read_bytes() == b"job_id\n99\n"


def test_an_upload_that_is_no_csv_is_refused(folder: Path) -> None:
    builder = SQLBuilder()
    give_file(builder, UPLOAD, "jobs.xlsx", b"PK")
    assert_refused(builder, "jobs.xlsx", "csv")
    assert everything_in(folder) == set()


def test_an_inputs_folder_that_cannot_be_written_is_said(folder: Path) -> None:
    (folder / "inputs").write_text("a file in the folder's place", encoding="utf-8")
    builder = SQLBuilder()
    give_file(builder, UPLOAD, "ops.jobs.csv", JOBS.encode("utf-8"))
    assert_refused(builder, "inputs")
    assert "Errno" not in note_of(builder) and "WinError" not in note_of(builder)


# --- What it saves ----------------------------------------------------------------------------


@pytest.mark.parametrize("button", list(SAVED_ENDS))
def test_each_button_saves_its_file_in_the_outputs_folder(folder: Path, button: str) -> None:
    builder = ready_to_save()
    assert not (folder / "outputs").exists()  # made when first needed
    press(builder, button)
    path = f"outputs/good_runs{SAVED_ENDS[button]}"
    assert everything_in(folder) == {path}
    assert note_of(builder).startswith("Done. ") and path in note_of(builder)


def test_the_sql_saved_is_the_select_under_the_lines_that_say_what_it_is(folder: Path) -> None:
    builder = ready_to_save()
    press(builder, "Save SQL")
    text = (folder / "outputs/good_runs.hql").read_text("utf-8")
    assert text.startswith("-- Made with SQL Builder ")
    assert without_own_words(text).text.strip().removesuffix(";").strip() == sql_of(builder)


def test_the_text_file_holds_the_same_sql(folder: Path) -> None:
    builder = ready_to_save()
    press(builder, "Save SQL")
    press(builder, "Save as text")
    assert ((folder / "outputs/good_runs.txt").read_bytes()
            == (folder / "outputs/good_runs.hql").read_bytes())


def test_the_sql_saved_is_whole_where_the_sql_shown_has_a_limit(folder: Path) -> None:
    builder = ready_to_save()
    set_to(builder, "With LIMIT 100", True)
    press(builder, "Save SQL")
    assert "LIMIT" not in (folder / "outputs/good_runs.hql").read_text("utf-8")


def test_a_tie_is_said_in_the_sql_saved(folder: Path) -> None:
    builder = ready_to_save()
    add_shapes(builder, keeping_first(1, ["job_id"], ("status", "descending")))
    set_to(builder, "Its rows", RUNS.replace("FAILED", "SUCCESS"))
    press(builder, "Save SQL")
    comments = (folder / "outputs/good_runs.hql").read_text("utf-8").partition("SELECT")[0]
    assert "may keep either" in comments


def test_save_all_writes_the_three_and_gives_the_line_to_hand_over(folder: Path) -> None:
    builder = ready_to_save()
    press(builder, "Save all")
    paths = {f"outputs/good_runs{end}" for end in SAVED_ENDS.values()}
    assert everything_in(folder) == paths
    for path in paths:
        assert path in note_of(builder)
    assert ('onboarding.convert("good_runs", file="good_runs.hql", query=query)'
            in note_of(builder))


def test_a_file_there_already_is_replaced_only_by_a_second_press_that_names_it(
        folder: Path) -> None:
    put_files(folder, {"good_runs.hql": "-- My own SQL\n"}, inside="outputs")
    mine = folder / "outputs/good_runs.hql"
    builder = ready_to_save()
    assert replace_button(builder) is None
    press(builder, "Save SQL")
    assert_refused(builder, "outputs/good_runs.hql")
    press(builder, "Save SQL")
    assert mine.read_text("utf-8") == "-- My own SQL\n"
    assert replace_button(builder).description == "Replace good_runs.hql"
    replace_button(builder).click()
    assert sql_of(builder) in mine.read_text("utf-8")
    assert replace_button(builder) is None


def test_another_change_takes_the_replace_button_away(folder: Path) -> None:
    put_files(folder, {"good_runs.hql": "-- My own SQL\n"}, inside="outputs")
    builder = ready_to_save()
    press(builder, "Save SQL")
    set_to(builder, "The table you save is called", "other_runs")
    assert replace_button(builder) is None


def test_save_all_asks_once_for_every_file_there(folder: Path) -> None:
    mine = {"good_runs.hql": "-- My own SQL\n", "good_runs.xlsx": "my own workbook"}
    put_files(folder, mine, inside="outputs")
    before = tree_state(folder)
    builder = ready_to_save()
    press(builder, "Save all")
    assert_refused(builder, *mine)
    assert tree_state(folder) == before
    asked = replace_button(builder).description
    assert all(name in asked for name in mine) and "good_runs.txt" not in asked
    replace_button(builder).click()
    assert everything_in(folder) == {f"outputs/good_runs{end}" for end in SAVED_ENDS.values()}
    for name, content in mine.items():
        assert (folder / "outputs" / name).read_bytes() != content.encode("utf-8")


@pytest.mark.parametrize("button", [*SAVED_ENDS, "Save all"])
def test_an_unfinished_drawing_saves_nothing(folder: Path, button: str) -> None:
    builder = new_builder({"job_runs": RUNS})
    press(builder, "Filter")
    press(builder, button)
    assert_refused(builder, "unfinished")
    assert everything_in(folder) == set() and not (folder / "outputs").exists()


@pytest.mark.parametrize("button", ["Save SQL", "Save as text", "Save all"])
def test_sql_with_no_database_is_saved_and_one_line_says_so(folder: Path, button: str) -> None:
    builder = ready_to_save()
    set_to(builder, "The database they are in", "")
    press(builder, button)
    [saved] = {path.read_text("utf-8") for path in (folder / "outputs").iterdir()
               if path.suffix != ".xlsx"}
    assert "FROM job_runs\n" in saved
    assert saved.count("no database was given for job_runs") == 1
    [line] = [line for line in note_of(builder).split("\n") if "no database" in line]
    assert "job_runs" in line and "database=" in line


def test_a_database_sql_cannot_take_stops_the_save(folder: Path) -> None:
    builder = ready_to_save()
    set_to(builder, "The database they are in", "my db")
    press(builder, "Save SQL")
    assert_refused(builder, "another database for job_runs")
    assert everything_in(folder) == set()


@pytest.mark.parametrize("button", ["Save SQL", "Save as text", "Save all"])
def test_a_formula_that_is_refused_stops_the_save_and_names_its_step(
        folder: Path, button: str) -> None:
    builder = ready_to_save()
    add_shapes(builder, ("new_column", {"name": "x", "formula": "ROUNDX([@duration_mins])"}),
               ("filter", keeping("all", with_value("job_id", "=", "10"))[1]))
    press(builder, button)
    assert_refused(builder, "Step 2, New column: SQL Builder can't use ROUNDX",
                   "change the formula", "Save as Excel")
    assert note_of(builder).count("ROUNDX") == 1
    assert everything_in(folder) == set()
    press(builder, "Save as Excel")
    assert everything_in(folder) == {"outputs/good_runs.xlsx"}


def test_a_refused_formula_of_another_line_is_named_with_its_line(folder: Path) -> None:
    builder = ready_to_save()
    add_shapes(builder, ("new_column", {"name": "x", "formula": "ROUNDX([@duration_mins])"}))
    press(builder, "Add a line")
    set_to(builder, "Start from", "good_runs")
    add_shapes(builder, FILTER)
    press(builder, "Save SQL")
    assert_refused(builder, "Step 2, New column, of the line good_runs: ", "ROUNDX")
    assert note_of(builder).count("ROUNDX") == 1


@pytest.mark.parametrize("button", [*SAVED_ENDS, "Save all"])
def test_an_outputs_folder_that_cannot_be_written_is_said(folder: Path, button: str) -> None:
    (folder / "outputs").write_text("a file in the folder's place", encoding="utf-8")
    builder = ready_to_save()
    press(builder, button)
    assert_refused(builder, "outputs")
    assert "Errno" not in note_of(builder) and "WinError" not in note_of(builder)
    assert [shape.kind for shape in builder.drawing.shapes] == ["filter"]


# --- Handed to the person with the whole Toolbox ----------------------------------------------


@pytest.fixture
def handed_over(project: Path) -> Iterator[Any]:
    """SQL Builder in a Project's admin/, its drawing of two CSVs saved whole."""
    builder = builder_with(Path.cwd(), TWO_TABLES)
    add_shapes(builder, FILTER, JOIN)
    set_to(builder, "The table you save is called", "good_runs")
    press(builder, "Save all")
    yield builder


def convert_what_was_saved() -> None:
    onboarding.convert("good_runs", file="outputs/good_runs.hql",
                       query=example_database().query)


def test_two_csvs_drawn_and_saved_become_a_table_that_holds_that_select(
        project: Path, handed_over: Any) -> None:
    convert_what_was_saved()
    select = sql_of(handed_over)
    assert "FROM ops.job_runs AS " in select and "LEFT JOIN ops.jobs AS " in select
    hql = (project / "tables/mart_dev/good_runs.hql").read_text("utf-8")
    assert f"INSERT OVERWRITE TABLE mart_dev.good_runs\n{select};" in hql


@pytest.mark.parametrize("step", ["", "a line named as the table was"])
def test_sql_saved_with_no_database_converts_by_convert_s_own(project: Path, step: str) -> None:
    """The database= the note names is what convert takes for each table named alone."""
    builder = builder_with(Path.cwd(), {"job_runs.csv": RUNS, "jobs.csv": JOBS})
    if step:
        # Several queries, one of them named as the source it reads.
        add_shapes(builder, ("new_column", {"name": "x", "formula": "[@duration_mins]*2"}))
    add_shapes(builder, FILTER, JOIN)
    set_to(builder, "The table you save is called", "good_runs")
    press(builder, "Save SQL")
    saved = Path("outputs/good_runs.hql").read_text("utf-8")
    assert "ops" not in saved and "job_runs" in saved
    onboarding.convert("good_runs", file="outputs/good_runs.hql", database="ops",
                       query=example_database().query)
    hql = (project / "tables/mart_dev/good_runs.hql").read_text("utf-8")
    assert "FROM ops.job_runs" in hql and "LEFT JOIN ops.jobs AS " in hql


def test_sql_saved_with_no_database_opens_again_as_the_same_drawing(folder: Path) -> None:
    builder = builder_with(folder, {"job_runs.csv": RUNS, "jobs.csv": JOBS})
    add_shapes(builder, ("new_column", {"name": "x", "formula": "[@duration_mins]*2"}),
               FILTER, JOIN)
    press(builder, "Save SQL")
    saved = (folder / "outputs/result.hql").read_text("utf-8")
    again = SQLBuilder()
    for name in ("job_runs.csv", "jobs.csv"):
        set_to(again, name, True)
    give_file(again, "Open SQL or a workbook", "result.hql", saved.encode("utf-8"))
    press(again, "Put it in my drawing")
    assert sql_of(again) == sql_of(builder)


def test_two_lines_joined_become_a_table_too(project: Path) -> None:
    builder = new_builder({"job_runs": RUNS})
    set_to(builder, "The database they are in", "ops")
    add_shapes(builder, grouped(["job_id"], ("mins", "List.Sum", "duration_mins")))
    press(builder, "Add a line")
    add_shapes(builder, FILTER, ("join", {**JOIN[1], "other": "result", "columns": ["mins"]}))
    set_to(builder, "The table you save is called", "good_runs")
    press(builder, "Save SQL")
    convert_what_was_saved()
    hql = (project / "tables/mart_dev/good_runs.hql").read_text("utf-8")
    assert "WITH result AS (" in hql and "INSERT OVERWRITE TABLE mart_dev.good_runs" in hql
    assert "LEFT JOIN result AS " in hql


def test_the_excel_saved_opens_again_as_the_same_drawing(
        project: Path, handed_over: Any) -> None:
    again = SQLBuilder()
    open_workbook(again, Path("outputs/good_runs.xlsx").read_bytes())
    set_to(again, "The database they are in", "ops")
    drawn, opened = handed_over.drawing, again.drawing
    assert [shape.kind for shape in opened.shapes] == [shape.kind for shape in drawn.shapes]
    for number in range(len(drawn.shapes)):
        choose_shape(handed_over, number)
        choose_shape(again, number)
        assert words_of(again.panel) == words_of(handed_over.panel)
    assert opened.start == drawn.start and opened.result == drawn.result
    for name in drawn.sources:
        assert opened.table(name) == drawn.table(name)
    assert sql_of(again) == sql_of(handed_over)


def test_saving_again_leaves_the_table_and_converting_again_asks_first(
        project: Path, handed_over: Any) -> None:
    convert_what_was_saved()
    before = tree_state(project / "tables")
    choose_shape(handed_over, 0)
    set_to(handed_over, "Condition 1: value", "FAILED")
    press(handed_over, "Save SQL")
    replace_button(handed_over).click()
    assert "'FAILED'" in Path("outputs/good_runs.hql").read_text("utf-8")
    with pytest.raises(FileExistsError, match="good_runs"):
        convert_what_was_saved()
    assert tree_state(project / "tables") == before


# --- It stands alone --------------------------------------------------------------------------

# What asks a warehouse, or works on a Project.
OUT_OF_REACH = ("warehouse", "project", "onboarding", "lineage", "admin", "schedule",
                "saved_tables", "table_files", "running", "core/describe", "core/tables")


def imported_from(path: Path) -> set[Path]:
    """The Toolbox's own files that a file of it imports, at its top or inside a function."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.ImportFrom) or not node.level:
            continue
        base = path.parents[node.level - 1].joinpath(*(node.module or "").split("."))
        for each in (base, *(base / alias.name for alias in node.names)):
            if each.with_suffix(".py").is_file():
                found.add(each.with_suffix(".py"))
    return found


def test_no_import_leads_from_sql_builder_to_a_warehouse_or_a_project() -> None:
    reached: set[Path] = set()
    to_read = set((TOOLBOX / "sql_builder").glob("*.py"))
    while to_read:
        path = to_read.pop()
        reached.add(path)
        to_read |= imported_from(path) - reached
    names = sorted(path.relative_to(TOOLBOX).as_posix() for path in reached)
    assert "sql_builder/workbooks/builder_answers.py" in names  # so the imports were followed
    assert [name for name in names if name.startswith(OUT_OF_REACH)] == []


def test_sql_builder_takes_no_query_and_names_none() -> None:
    assert list(inspect.signature(SQLBuilder).parameters) == []
    named = set()
    for path in (TOOLBOX / "sql_builder").glob("*.py"):
        if path.name == "hive_executor.py":
            continue  # a query there is sqlglot's tree of one, run on this computer
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            named |= {getattr(node, part, None) for part in ("id", "arg", "attr")}
    assert named & {"query", "_query", "execute", "_execute", "connect", "rows_read"} == set()


def test_no_control_offers_the_warehouse_or_a_projects_table(project: Path) -> None:
    builder = SQLBuilder()
    assert [name for name in ("Table to read", "Read this table", "Run the Hive", "Run the SQL",
                              "Save as a table") if controls(builder, name)] == []


# --- On one screen ----------------------------------------------------------------------------

PARTS = ["Tables", "Steps", "SQL and rows", "Save", "Read SQL"]


def tabs_of(builder: Any) -> list[Any]:
    return [widget for widget in shown_widgets(builder.whole) if type(widget).__name__ == "Tab"]


def on_screen(widget: Any) -> Iterator[Any]:
    """`widget` and what it shows now: of tabs, the open one's alone."""
    if getattr(getattr(widget, "layout", None), "display", None) == "none":
        return
    yield widget
    inside = getattr(widget, "children", ())
    if type(widget).__name__ == "Tab":
        inside = inside[widget.selected_index:widget.selected_index + 1]
    for child in inside:
        yield from on_screen(child)


def each_screen(builder: Any) -> Iterator[list[Any]]:
    """What is on screen with each tab open in turn, or all of it where there are none."""
    tabs = tabs_of(builder)
    assert len(tabs) <= 1
    for number in range(len(tabs[0].children)) if tabs else [None]:
        if number is not None:
            tabs[0].selected_index = number
        yield list(on_screen(builder.whole))


def test_the_picture_and_undo_stay_above_the_five_parts(folder: Path) -> None:
    builder = ready_to_save()
    headings = [line for line in words_of(builder.whole).split("\n") if line in PARTS]
    titles = [title for tab in tabs_of(builder) for title in tab.titles]
    assert PARTS in (headings, titles)
    parts = [builder.tables, builder.panel, builder.hive, control(builder, "Save all"),
             control(builder, "Draw this SQL")]
    stays = [builder.picture, control(builder, "Undo"), control(builder, "Redo")]
    for screen in each_screen(builder):
        first_part = min(screen.index(part) for part in parts if part in screen)
        assert all(each in screen and screen.index(each) < first_part for each in stays)
        assert builder.note in screen


def test_a_shapes_rows_stand_beside_its_questions(folder: Path) -> None:
    builder = ready_to_save()
    choose_shape(builder, 0)
    question = control(builder, "Condition 1: value")

    def has_rows(widget: Any) -> bool:
        return any("<table" in str(getattr(each, "value", ""))
                   for each in shown_widgets(widget))

    side_by_side = [
        box for box in shown_widgets(builder.whole)
        if type(box).__name__ in ("HBox", "GridBox")
        and any(question in shown_widgets(side) and not has_rows(side) for side in box.children)
        and any(has_rows(side) for side in box.children)]
    assert side_by_side != []


def test_the_same_rows_are_on_screen_once(folder: Path) -> None:
    builder = ready_to_save()
    add_shapes(builder, ("new_column", {"name": "x", "formula": "[@duration_mins]*7"}))
    times = [sum(getattr(widget, "value", "").count(">280<") for widget in screen
                 if type(widget).__name__.startswith("HTML"))
             for screen in each_screen(builder)]
    assert max(times) == 1


# --- Quotes that are part of a value, and a filter no row meets -------------------------------


@pytest.mark.parametrize("button", ["Save SQL", "Save as text", "Save as Excel", "Save all"])
def test_quotes_typed_round_a_value_are_said_wherever_its_sql_is(folder: Path,
                                                                 button: str) -> None:
    """Beside the SQL, in it and in the file, by each button that saves, and at a later step."""
    builder = ready_to_save()
    set_to(builder, "Condition 1: value", "'SUCCESS'")
    add_shapes(builder, grouped(["job_id"], ("n", "Count rows", "")))
    said = ("Step 1, Filter: In condition 1, the quotes are read as part of the text. Type "
            "SUCCESS without the quotes.")
    assert said in words_of(builder.hive) and said in words_of(builder.panel)
    assert f"-- {said}" in sql_of(builder)
    press(builder, button)
    assert said in note_of(builder)
    if button == "Save SQL":
        saved_sql = (folder / "outputs/good_runs.hql").read_bytes()
        assert said.encode() in saved_sql
        again = SQLBuilder()
        give_file(again, "Open SQL or a workbook", "good_runs.hql", saved_sql)
        assert "Checked:" in words_of(again.whole) and "Left out" not in words_of(again.whole)
    choose_shape(builder, 0)
    set_to(builder, "Condition 1: value", "SUCCESS")
    assert not says(builder, "the quotes are read")


def test_a_filter_no_row_meets_says_so() -> None:
    builder = new_builder({"job_runs": RUNS})
    add_shapes(builder, FILTER)
    assert "No row meets this filter" not in words_of(builder.panel)
    set_to(builder, "Condition 1: value", "success")
    assert ("No row meets this filter, so none is left of the 3 rows before it."
            in words_of(builder.panel))
    press(builder, "Filter")  # its rows are none already, which it isn't the one to blame for
    fill(builder, *keeping("all", with_value("status", "=", "FAILED")))
    assert "No row meets this filter" not in words_of(builder.panel)


# --- A CSV ticked after its SQL was opened ----------------------------------------------------

SQL_OF_TWO = ("SELECT s.job_id, c.team FROM ops.sales_2026 s LEFT JOIN crm.jobs c ON "
              "s.job_id = c.job_id")


@pytest.mark.parametrize(("file", "table", "sql"), [
    ("Sales 2026.csv", "ops.sales_2026", SQL_OF_TWO),
    ("sales_2026.csv", "ops.sales_2026", SQL_OF_TWO),
    ("ops.sales_2026.csv", "ops.sales_2026", SQL_OF_TWO),
    # The file says the database, and the SQL doesn't.
    ("ops.sales_2026.csv", "ops.sales_2026", SQL_OF_TWO.replace("ops.", "")),
])
def test_a_csv_ticked_after_the_sql_fills_the_drawings_own_table(
        folder: Path, file: str, table: str, sql: str) -> None:
    put_files(folder, {file: RUNS})
    builder = SQLBuilder()
    set_to(builder, "SQL to draw", sql)
    press(builder, "Draw this SQL")
    press(builder, "Put it in my drawing")
    set_to(builder, file, True)
    assert list(builder.drawing.sources) == ["sales_2026", "jobs"]
    assert len(builder.drawing.table("sales_2026").rows) == 3
    assert f"{table} AS s" in sql_of(builder) and "crm.jobs" in sql_of(builder)


def test_a_csv_that_could_be_either_of_two_tables_is_numbered(folder: Path) -> None:
    put_files(folder, {"jobs.csv": JOBS, "hr.jobs.csv": JOBS})
    builder = SQLBuilder()
    set_to(builder, "SQL to draw", "SELECT a.team FROM ops.jobs a JOIN crm.jobs b ON a.job_id "
                                   "= b.job_id")
    press(builder, "Draw this SQL")
    press(builder, "Put it in my drawing")
    before = list(builder.drawing.sources)
    set_to(builder, "jobs.csv", True)
    set_to(builder, "hr.jobs.csv", True)  # a database the SQL doesn't name
    assert len(builder.drawing.sources) == len(before) + 2
    assert all(not builder.drawing.table(name).rows for name in before)


# --- It says SQL, not Hive --------------------------------------------------------------------


def said_when(state: str) -> Any:
    """SQL Builder with something to say of a drawing."""
    builder = ready_to_save()
    if state == "rows that tie":
        add_shapes(builder, keeping_first(1, ["job_id"], ("status", "descending")))
        set_to(builder, "Its rows", RUNS.replace("FAILED", "SUCCESS"))
    elif state in ("a refused formula", "a value not worked out"):
        formula = "NOW()" if state == "a refused formula" else "PROPER([@status])"
        add_shapes(builder, ("new_column", {"name": "x", "formula": formula}))
    elif state == "an unfinished shape":
        press(builder, "Join")
    elif state == "no database":
        set_to(builder, "The database they are in", "")
    elif state == "a database refused":
        set_to(builder, "The database they are in", "my db")
    elif state == "a shape in the middle":
        add_shapes(builder, grouped(["job_id"], ("n", "Count rows", "")))
        choose_shape(builder, 0)
    elif state == "saved":
        press(builder, "Save all")
    elif state in SQL_READ:
        set_to(builder, "SQL to draw", SQL_READ[state])
        press(builder, "Draw this SQL")
        assert SAID_OF_SQL[state] in words_of(builder.whole)
    return builder


# SQL that Read SQL refuses or leaves a part of out, and what it says of each.
SQL_READ = {
    "SQL it can't read": "SELECT FROM WHERE",
    "a hint": "SELECT /*+ MAPJOIN(job_runs) */ job_id FROM job_runs",
    "a recursion": "WITH RECURSIVE x AS (SELECT job_id FROM job_runs) SELECT job_id FROM x",
    "a UNION of unequal columns":
        "SELECT job_id FROM job_runs UNION ALL SELECT job_id, status FROM job_runs"}
SAID_OF_SQL = {
    "SQL it can't read": "isn't SQL it knows", "a hint": "changes how the query is run",
    "a recursion": "can't draw a WITH RECURSIVE",
    "a UNION of unequal columns": "needs the same number"}


@pytest.mark.parametrize("state", [
    "drawn", "rows that tie", "a refused formula", "a value not worked out",
    "an unfinished shape", "no database", "a database refused", "a shape in the middle",
    "saved", *SQL_READ])
def test_a_person_reads_sql_and_hive_only_once_in_the_help(folder: Path, state: str) -> None:
    builder = said_when(state)
    shown = [line for line in words_of(builder.whole).split("\n") if "Hive" in line]
    assert len(shown) == 1 and "the SQL is Hive's" in shown[0], shown
    assert shown[0].count("Hive") == 1
    assert "How SQL Builder works" in markup_of(builder)
