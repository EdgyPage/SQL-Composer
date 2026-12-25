"""What SQL Builder says of itself: on top of each file it saves, and on the screen once a thing
is done or where there is nothing yet (the user, 2026-12-24: "make sure there are helpful
messages in the builder outputs too").

A file is found by a person with nothing else, so it says what it gives, what it reads, what to
check and what to do next. Those lines cost nothing: convert keeps none, and Read SQL takes them
out and never doubles them.
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Any

import pytest
import test_convert as hive_conversion
from builder_notebook import (
    choose_shape, control, fill, give_file, grouped, keeping, keeping_first, new_builder,
    note_of, press, set_to, with_value, words_of,
)
from test_sql_builder_files import (
    FILTER, JOBS, JOIN, RUNS, TWO_TABLES, add_shapes, builder_with, folder, put_files,
)

from sqlglot_composer import Project, SQLBuilder, onboarding
from sqlglot_composer.sql_builder.saved_words import without_own_words
from sqlglot_composer.sql_builder.workbooks.reader import read_workbook

# A Project started on disk, the test in its admin/, with the Dev Database mart_dev.
project = hive_conversion.project
assert folder  # the fixture, by its name

MINUTES = grouped(["team"], ("minutes", "List.Sum", "duration_mins"))
LAST = " to the person with the whole Toolbox."


def drawn(folder: Path) -> Any:
    """Minutes for each team, from two CSVs."""
    builder = builder_with(folder, TWO_TABLES)
    set_to(builder, "The table you save is called", "team_minutes")
    add_shapes(builder, FILTER, JOIN, MINUTES)
    return builder


def on_top_of(sql: str) -> list[str]:
    """The lines on top of a file's SQL, with no dashes."""
    lines = []
    for line in sql.splitlines():
        if not line.startswith("-- "):
            break
        lines.append(line.removeprefix("-- "))
    return lines


def saved(folder: Path, builder: Any, button: str = "Save SQL", end: str = ".hql") -> bytes:
    press(builder, button)
    [path] = [path for path in (folder / "outputs").iterdir() if path.suffix == end]
    return path.read_bytes()


# --- On top of a file -------------------------------------------------------------------------


def test_a_file_says_what_it_gives_what_it_reads_and_what_to_do(folder: Path) -> None:
    builder = drawn(folder)
    sql = saved(folder, builder).decode()
    made, gives, reads, what_next = on_top_of(sql)
    assert re.fullmatch(r"Made with SQL Builder \d+\.\d+\.", made)
    assert gives == ("It gives minutes for each team, from ops.job_runs joined with ops.jobs "
                     "on job_id, where status = SUCCESS.")
    assert reads == ("It reads ops.job_runs (tried on 3 rows of ops.job_runs.csv) and ops.jobs "
                     "(tried on 2 rows of ops.jobs.csv).")
    assert what_next.startswith("Next: run it in your query tool.") and "Read SQL" in what_next
    assert what_next.endswith(LAST)
    assert saved(folder, drawn(folder), "Save as text", ".txt").decode() == sql


def test_a_file_names_no_folder_and_no_day(folder: Path, tmp_path: Path) -> None:
    """So the same drawing saves the same bytes, whichever folder its CSVs were in."""
    first = saved(folder, drawn(folder))
    put_files(tmp_path, TWO_TABLES, "elsewhere")
    builder = SQLBuilder()
    set_to(builder, "Folder of CSV files", (tmp_path / "elsewhere").as_posix())
    for name in TWO_TABLES:
        set_to(builder, name, True)
    set_to(builder, "The table you save is called", "team_minutes")
    add_shapes(builder, FILTER, JOIN, MINUTES)
    assert builder.drawing.sql_to_save().encode() == first
    assert b"elsewhere" not in builder.drawing.workbook()


def test_what_still_needs_a_person_is_on_top_of_the_file() -> None:
    builder = new_builder({"job_runs": RUNS.replace("40", "12").replace("11", "10")})
    add_shapes(builder, keeping("all", with_value("status", "<>", "'x;y'")),
               keeping_first(1, ["job_id"], ("duration_mins", "descending")),
               keeping("all", with_value("status", "=", "success")))
    checks = [line for line in on_top_of(builder.drawing.sql_to_save())
              if line.startswith("Check first: ")]
    assert len(checks) == 4
    assert "no database was given for job_runs" in checks[0]
    assert "Step 1, Filter: In condition 1, the quotes are read as part" in checks[1]
    assert "Step 3, Filter: No row meets this filter" in checks[2]
    assert "Step 2, Keep the first rows of each group: In the rows you gave" in checks[3]
    # Some query tools end a statement at any ;
    assert ";" not in "\n".join(on_top_of(builder.drawing.sql_to_save()))


def test_a_drawing_of_several_lines_says_what_each_gives(folder: Path) -> None:
    builder = builder_with(folder, TWO_TABLES)
    add_shapes(builder, grouped(["job_id"], ("runs", "Count rows", "")))
    press(builder, "Add a line")
    set_to(builder, "Start from", "job_runs")
    add_shapes(builder, ("join", {"other": builder.drawing.lines[0].name, "keys": ["job_id"],
                                  "other_keys": ["job_id"], "kind": "LeftOuter",
                                  "columns": ["runs"]}))
    first, second = [line.name for line in builder.drawing.lines]
    said = "\n".join(on_top_of(builder.drawing.sql_to_save()))
    assert f"The line {first} gives runs for each job_id, from ops.job_runs." in said
    assert f"{second} gives rows, from ops.job_runs joined with the line {first}" in said


def test_an_excel_file_says_the_same_on_its_first_sheet(folder: Path) -> None:
    """And no reader of a workbook sees that sheet."""
    builder = drawn(folder)
    book = saved(folder, builder, "Save as Excel", ".xlsx")
    with zipfile.ZipFile(io.BytesIO(book)) as parts:
        assert b'<sheet name="Read me" sheetId="1"' in parts.read("xl/workbook.xml")
        first = parts.read("xl/worksheets/sheet1.xml").decode()
    in_sql = on_top_of(builder.drawing.sql_to_save())
    cells = re.findall(r"<t[^>]*>([^<]*)</t>", first)
    assert cells[:3] == in_sql[:3] and cells[-1].endswith(LAST)
    assert "Read me" not in [sheet.title for sheet in read_workbook(book).sheets]
    again = SQLBuilder()
    give_file(again, "Open a saved Excel file", "team_minutes.xlsx", book)
    assert [shape.kind for shape in again.drawing.shapes] == ["filter", "join", "group"]


# --- They cost nothing ------------------------------------------------------------------------


def test_opened_again_the_lines_are_made_afresh(folder: Path) -> None:
    builder = drawn(folder)
    sql = saved(folder, builder)
    for text in (sql, sql.replace(b"\n", b"\r\n")):
        give_file(builder, "Open SQL or a workbook", "team_minutes.hql", text)
        assert "Left out" not in words_of(builder.whole)
        press(builder, "Put it in my drawing")
        assert builder.drawing.sql_to_save().encode() == sql


def test_a_persons_own_comments_are_not_taken_for_them() -> None:
    sql = ("-- It gives trouble on Mondays.\n-- Next: ask Ann\nSELECT job_id FROM job_runs "
           "-- Made with care\n")
    assert without_own_words(sql).text == sql
    builder = new_builder({"job_runs": RUNS})
    set_to(builder, "SQL to draw", sql)
    press(builder, "Draw this SQL")
    for comment in ("It gives trouble on Mondays.", "Next: ask Ann", "Made with care"):
        assert f"Left out: the comment “{comment}”." in words_of(builder.whole)


def test_convert_reads_past_them_and_keeps_none(
        project: Path, capsys: pytest.CaptureFixture) -> None:
    builder = new_builder({"job_runs": RUNS, "jobs": JOBS})
    set_to(builder, "The database they are in", "ops")
    add_shapes(builder, FILTER, JOIN, MINUTES)
    whole = builder.drawing.sql_to_save()
    alone = without_own_words(whole).text
    warehouse = hive_conversion.StandIn(
        hive_conversion.Table("ops.job_runs", columns={
            "run_id": "bigint", "job_id": "bigint", "status": "string",
            "duration_mins": "bigint"}),
        hive_conversion.Table("ops.jobs", columns={
            "job_id": "bigint", "job_name": "string", "team": "string"}))
    printed = []
    for name, sql in {"with_words": whole, "without": alone}.items():
        capsys.readouterr()
        onboarding.convert(name, sql, query=warehouse)
        printed.append(capsys.readouterr().out.replace(name, "x"))
    files = [Project(project).table(f"mart_dev.{name}").hive().replace(name, "x")
             for name in ("with_words", "without")]
    assert files[0] == files[1] and "--" not in files[0].replace("-- ", "", 2)
    folder = project / "tables/mart_dev"
    for end in (".py", ".original.hql"):
        assert "Made with" not in (folder / f"with_words{end}").read_text(encoding="utf-8")


# --- On the screen ----------------------------------------------------------------------------


def test_each_file_ticked_says_its_rows_and_what_is_next(folder: Path) -> None:
    put_files(folder, TWO_TABLES)
    builder = SQLBuilder()
    set_to(builder, "ops.job_runs.csv", True)
    assert note_of(builder) == (
        "Done. Loaded 3 rows of job_runs from ops.job_runs.csv. Tick the file of each other "
        "table you need, then add a step at Steps.")
    set_to(builder, "ops.jobs.csv", True)
    assert note_of(builder).endswith("jobs from ops.jobs.csv. Next, add a step at Steps.")
    set_to(builder, "ops.jobs.csv", False)
    add_shapes(builder, FILTER)
    set_to(builder, "ops.jobs.csv", True)
    assert note_of(builder).endswith("2 rows of jobs from ops.jobs.csv. The steps use its "
                                     "rows now.")


def test_a_table_still_empty_is_named_once_a_file_is_in(folder: Path) -> None:
    put_files(folder, {"job_runs.csv": RUNS})
    builder = SQLBuilder()
    set_to(builder, "SQL to draw", "SELECT r.run_id, j.team FROM job_runs r JOIN jobs j ON "
                                   "r.job_id = j.job_id")
    press(builder, "Draw this SQL")
    assert re.search(r"Done\. Drew your SQL as \d+ steps, over 2 tables\. To change it, press "
                     r"Put it in my drawing\.", note_of(builder))
    press(builder, "Put it in my drawing")
    set_to(builder, "job_runs.csv", True)
    assert "Still with no rows: jobs." in note_of(builder)


def test_a_folder_says_how_many_files_it_holds(folder: Path) -> None:
    put_files(folder, TWO_TABLES, "samples")
    builder = SQLBuilder()
    set_to(builder, "Folder of CSV files", "samples")
    # "Tick each file whose rows you want." stands under the boxes already.
    assert note_of(builder) == "Done. samples/ holds 2 CSV files."
    set_to(builder, "Its rows", "a,b\n1,2\n")
    assert "has 1 row now." in note_of(builder)


@pytest.mark.parametrize(("runs", "jobs", "said"), [
    (RUNS, JOBS + "10,copy,sales\n", "The 3 rows before became 5, as some match more than one "
                                     "row of jobs. A total after this step counts those more"),
    (RUNS, JOBS.replace("10,", "x10,").replace("11,", "x11,"),
     "No row before matches a row of jobs."),
    (RUNS, JOBS, ""),
])
def test_a_join_that_repeats_rows_or_matches_none_says_so(runs: str, jobs: str,
                                                          said: str) -> None:
    builder = new_builder({"job_runs": runs, "jobs": jobs})
    add_shapes(builder, JOIN)
    if said:
        assert words_of(builder.panel).count(said) == 1
    assert ("matches a row of" in words_of(builder.panel)) == ("matches a row of" in said)
    assert ("became" in words_of(builder.panel)) == ("became" in said)


def test_a_filter_every_row_meets_says_so() -> None:
    builder = new_builder({"job_runs": RUNS})
    add_shapes(builder, FILTER)
    assert "Every row here" not in words_of(builder.panel)
    set_to(builder, "Condition 1: value", "PAUSED")
    set_to(builder, "Condition 1: comparison", "<>")
    assert "Every row here meets this filter: it takes none out of the 3 rows." in words_of(
        builder.panel)


def test_a_tie_is_said_once_beside_the_sql() -> None:
    builder = new_builder({"job_runs": RUNS.replace("12", "3")})
    add_shapes(builder, keeping_first(1, ["job_id"], ("duration_mins", "descending")))
    assert words_of(builder.hive).count("In the rows you gave") == 1
    choose_shape(builder, 0)
    assert control(builder, "The SQL").value.startswith("-- Step 1, Keep the first rows")
    fill(builder, *keeping_first(1, ["job_id"], ("run_id", "descending")))
