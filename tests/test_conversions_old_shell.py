"""A Conversion of one query through 8.x's shell: ticket 28 of toolbox-9-build deletes this file
with the shell. tests/test_conversions.py holds what a converted query is in 9.
"""

from __future__ import annotations

import datetime
import json
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import toolbox_module

import example_database
from sqlglot_composer import compare_hive, project, set_admin_log, to_hive

NOW = datetime.datetime(2026, 10, 26, 9, 30, 0)
project_files = toolbox_module("project_files")

# Hive as someone else wrote it: a CTE, aliases, a long IN list, a lookup CASE and a join.
HIVE = """\
WITH base AS (
  SELECT r.job_id, r.status, r.duration_mins
  FROM ops.job_runs r
  WHERE r.dt = '2026-09-24' AND r.status IN ('FAILED', 'SUCCESS', 'RETRY', 'TEST')
)
SELECT j.job_name,
       CASE b.status WHEN 'FAILED' THEN 'failed' WHEN 'SUCCESS' THEN 'passed' END AS outcome,
       b.duration_mins
FROM base b JOIN ops.jobs j ON b.job_id = j.job_id
"""


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    # Left off Python's path afterwards with its modules, which a convert puts there.
    monkeypatch.setattr(sys, "path", list(sys.path))
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', '"mart_dev"'), encoding="utf-8")
    yield tmp_path
    for name in [name for name in sys.modules
                 if name.split(".")[0] in ("references", "building_blocks", "warehouse")]:
        del sys.modules[name]


@pytest.fixture
def converted(started: Path) -> Path:
    """The Table folder of the Conversion of HIVE, one query alone: mart_dev.job_outcomes."""
    project.convert("job_outcomes", HIVE, query=example_database.query, database="ops")
    return started / "tables" / "mart_dev__job_outcomes"


def conversion_file(root: Path, name: str, file: str) -> str:
    """A file of a one-query Conversion's conversion/ folder, in mart_dev.<name>'s Table
    folder."""
    return (root / "tables" / f"mart_dev__{name}" / "conversion" / file).read_text(
        encoding="utf-8")


def files(root: Path) -> list[str]:
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*")
                  if path.is_file())


# --- start and the admin notebook -------------------------------------------------------------


def test_start_makes_the_convert_workflows_notebook(started: Path) -> None:
    assert not (started / "admin" / "conversions").exists()
    cells = json.loads((started / "admin" / "workflows" / "convert" / "convert.ipynb")
                       .read_text(encoding="utf-8"))["cells"]
    code = "".join("".join(cell["source"]) for cell in cells)
    # Toolbox 8.0: the calls read the names cell; no finish_conversion is left to call.
    assert "NAME = ''" in code and "FILES = []" in code and "HIVE = None" in code
    assert "project.convert(NAME, HIVE, files=FILES, query=query, database=DATABASE," in code
    assert "staging=STAGING, overwrite=OVERWRITE)" in code
    assert "finish_conversion" not in code


# --- scan_hive --------------------------------------------------------------------------------


def test_a_scan_says_what_a_conversion_would_make_and_changes_nothing(started: Path) -> None:
    before = files(started)
    said = repr(project.scan_hive(HIVE, database="ops"))
    assert (said.splitlines()[0]
            == "9 lines of Hive, one query reading ops.job_runs and ops.jobs.")
    assert "No Table reference yet for ops.job_runs and ops.jobs" in said
    assert "line 4: the IN list of 4 values is the constant STATUS_VALUES" in said
    assert "the CASE on b.status is the constant OUTCOME_BY_STATUS" in said
    assert files(started) == before


def test_a_scan_reads_a_file(started: Path) -> None:
    (started / "report.hql").write_text(HIVE, encoding="utf-8")
    assert repr(project.scan_hive(file="report.hql", database="ops")).startswith("9 lines")


@pytest.mark.parametrize(("hive", "file", "said"), [
    (None, None, "was given no Hive"),
    (HIVE, "report.hql", "was given both the Hive and file="),
])
def test_the_hive_is_given_once(started: Path, hive: str | None, file: str | None,
                                said: str) -> None:
    with pytest.raises(ValueError, match=said):
        project.scan_hive(hive, file=file)


def test_hive_a_conversion_cant_take_is_refused_saying_what_to_do(started: Path) -> None:
    with pytest.raises(ValueError, match="a Conversion can't take this Hive: it holds 2 "
                       "statements"):
        project.scan_hive("SELECT 1 FROM ops.jobs; SELECT 2 FROM ops.jobs")


# --- convert ----------------------------------------------------------------------------------


@pytest.mark.parametrize(("written", "operator"), [
    ("IF(AND(r.status <> 'TEST', r.dt <> '2026-09-23'), 1, 0)", "a AND b"),
    ("IF(OR(r.status = 'FAILED', r.status IS NULL), 1, 0)", "a OR b")])
def test_hive_sqlglot_cant_read_is_refused_naming_its_line_and_an_excel_function(
        started: Path, written: str, operator: str) -> None:
    hive = f"SELECT r.run_id,\n  {written} AS kept\nFROM ops.job_runs r"
    with pytest.raises(ValueError) as refused:
        project.convert("kept", hive, query=example_database.query, database="ops")
    said = str(refused.value)
    # sqlglot's line, from the Hive's first; no file named, as the Hive was given as text.
    assert "can't read its Hive (" in said and "line 2, Col:" in said and operator in said
    assert "writes no table" not in said and "hive.hql" not in said


def test_other_hive_sqlglot_cant_read_is_refused_without_the_excel_advice(
        started: Path) -> None:
    # Hive's own x AND (y OR z) is no Excel AND(...): the fix says to correct the Hive.
    hive = ("SELECT r.run_id FROM ops.job_runs r\nWHERE r.dt = '2026-09-24' AND (r.status = "
            "'FAILED' OR r.job_id IN (1,")
    with pytest.raises(ValueError) as refused:
        project.convert("broken", hive, query=example_database.query, database="ops")
    said = str(refused.value)
    assert "sqlglot can't read its Hive (" in said and "line 2, Col:" in said
    assert "Correct the Hive there" in said and "no AND() or OR() function" not in said


def test_convert_makes_one_query_a_saved_table_in_dev(converted: Path, started: Path) -> None:
    assert files(converted) == [
        "conversion/checklist.md", "conversion/in_dev.hql", "conversion/scan.md",
        "conversion/statement.hql", "mart_dev__job_outcomes.ipynb"]
    assert conversion_file(started, "job_outcomes", "statement.hql") == HIVE.strip() + ";\n"
    assert project_files.Registry(started).listed(project_files.CONVERSION_FOLDER,
                                                  "job_outcomes")
    assert (started / "references" / "ops__job_runs.py").is_file()
    log = (started / "admin" / "admin_log.md").read_text(encoding="utf-8")
    assert "- Call: `project.convert(\"job_outcomes\", ...)`" in log


def test_the_conversion_gives_the_same_query_as_the_original(converted: Path) -> None:
    statement = project.load("mart_dev.job_outcomes").preview()
    assert compare_hive(statement, HIVE).ok
    assert "WITH base AS" in to_hive(statement)


def test_the_opt_outs_the_original_took_are_added_and_marked(converted: Path,
                                                             started: Path) -> None:
    """ops.jobs's Table reference has no Key yet, so the join may repeat rows: the original
    took that chance, so the Conversion takes it too, marked for you to decide."""
    scan = conversion_file(started, "job_outcomes", "scan.md")
    assert "Opt-out added, marked # CONVERSION: at its line: JOIN(j, many_matches=True)" in scan
    checklist = conversion_file(started, "job_outcomes", "checklist.md")
    assert ("- JOIN(j, many_matches=True), in the logic cell, keeps what the original did, as "
            "its `# CONVERSION:` mark says") in checklist
    said = repr(project.check())
    assert "Noted by project.convert(...), which blocks nothing" in said
    assert "# CONVERSION: many_matches=True, as the original did; check it" in said


# The original reads ops.job_runs three times, filtering none of its Partitions: the
# Conversion adds reads_all_partitions=True to each read, as the original took that chance.
READS_THRICE = """\
WITH fails AS (SELECT job_id, COUNT(*) AS n FROM ops.job_runs WHERE status = 'FAILED'
               GROUP BY job_id),
     retries AS (SELECT job_id, COUNT(*) AS n FROM ops.job_runs WHERE status = 'RETRY'
                 GROUP BY job_id)
SELECT a.job_id, f.n AS fails, r.n AS retries
FROM ops.job_runs a
LEFT JOIN fails f ON a.job_id = f.job_id
LEFT JOIN retries r ON a.job_id = r.job_id
"""


def test_a_checklist_note_says_what_the_toolbox_refused_beside_its_opt_out(
        started: Path) -> None:
    # Toolbox 8.2, 23: W3-1 and E1-3 saw the note say only that the mark keeps what the
    # original did, not what the Toolbox would have refused without it.
    project.convert("thrice", READS_THRICE, query=example_database.query, database="ops")
    checklist = conversion_file(started, "thrice", "checklist.md")
    assert ("- FROM(job_runs, reads_all_partitions=True), in the logic cell, keeps what the "
            "original did, as its `# CONVERSION:` mark says until you delete it. Without "
            "reads_all_partitions=True the Toolbox refuses the logic, saying: FROM(job_runs) "
            "reads ops.job_runs, but filters none of its partition columns: dt. If you want "
            "to, change what made it needed, such as a WHERE on the partition column, then "
            "take the opt-out off; the compare step checks the rows either way.") in checklist


def test_batch_md_and_the_checklist_say_each_note_once(started: Path) -> None:
    # Toolbox 8.2, 23: a run saw one note three times, for a query reading one table thrice.
    project.convert("thrice", READS_THRICE, query=example_database.query, database="ops")
    checklist = conversion_file(started, "thrice", "checklist.md")
    assert checklist.count("- FROM(job_runs, reads_all_partitions=True), in the logic") == 1
    batch = (started / "admin" / "workflows" / "convert" / "thrice" / "batch.md").read_text(
        encoding="utf-8")
    assert batch.count("# CONVERSION: FROM(job_runs, reads_all_partitions=True)") == 1
    # Each mark in the logic cell is still listed by check(), at its own line.
    said = repr(project.check())
    assert said.count("# CONVERSION: reads_all_partitions=True, as the original did") >= 2


def test_check_gives_the_next_step_before_the_conversion_notes(started: Path) -> None:
    # Toolbox 8.2, 23: the notes came first, and read as a blocker.
    project.convert("thrice", READS_THRICE, query=example_database.query, database="ops")
    said = repr(project.check())
    next_step = said.index("The next step of each Workflow you have started")
    assert next_step < said.index("Noted by project.convert(...), which blocks nothing")


def test_convert_reads_a_file_where_it_is(started: Path) -> None:
    # Toolbox 8.5, ticket 03: never copied, batch.md naming where it is.
    (started / "report.hql").write_text(HIVE, encoding="utf-8")
    project.convert("from_file", file="report.hql", query=example_database.query,
                    database="ops")
    batch = started / "admin" / "workflows" / "convert" / "from_file"
    assert "1 script, each read where it is: report.hql." in (batch / "batch.md").read_text(
        encoding="utf-8")
    assert not (batch / "scripts").exists()


@pytest.mark.parametrize("name", ["Team", "team-runs", "mart.team", "class", "", 5])
def test_a_name_that_isnt_plain_is_refused(started: Path, name: object) -> None:
    with pytest.raises(ValueError, match="isn't a plain lowercase name"):
        project.convert(name, HIVE, query=example_database.query, database="ops")


def test_a_table_with_no_reference_needs_your_query(started: Path) -> None:
    with pytest.raises(TypeError, match="query"):
        project.convert("job_outcomes", HIVE, database="ops")
    assert not (started / "tables" / "mart_dev__job_outcomes").exists()


# --- The Saved table it makes -----------------------------------------------------------------


def test_its_table_reference_has_the_types_the_query_knows(converted: Path,
                                                           started: Path) -> None:
    reference = (started / "references" / "mart_dev__job_outcomes.py").read_text(
        encoding="utf-8")
    # A CASE of text values is a string, as Hive gives it (8.2's ticket 08): nothing to guess.
    assert '"outcome": "string",\n' in reference
    assert "<" not in reference.split("# --- Aliases")[0]
    checklist = conversion_file(started, "job_outcomes", "checklist.md")
    assert "- types:" not in checklist
    assert "- location: the folder its files go in" in checklist


def test_its_write_inserts_the_converted_rows(converted: Path, started: Path) -> None:
    # write() takes only a Saved table with its location=, the checklist's box for it.
    reference = started / "references" / "mart_dev__job_outcomes.py"
    lines = reference.read_text(encoding="utf-8").splitlines()
    lines = ['    location="/data/mart_dev.db/job_outcomes",' if line.startswith(
        "    location=None") else line for line in lines]
    reference.write_text("\n".join(lines) + "\n", encoding="utf-8")
    write = to_hive(project.load("mart_dev.job_outcomes").write())
    assert write.splitlines()[0] == "WITH base AS ("
    assert "INSERT OVERWRITE TABLE mart_dev.job_outcomes" in write


def test_a_partition_the_original_wrote_is_carried_over(started: Path) -> None:
    hive = ("INSERT OVERWRITE TABLE theirs.x PARTITION (dt='2026-09-24') "
            "SELECT run_id, status FROM ops.job_runs WHERE dt = '2026-09-24'")
    project.convert("runs", hive, query=example_database.query, database="ops")
    reference = (started / "references" / "mart_dev__x_theirs.py").read_text(encoding="utf-8")
    assert 'partitioned_by=["dt"],' in reference
    # dt is one of the table's columns, though the query doesn't give it, so Table takes it.
    assert '"dt": "string",' in reference
    cells = json.loads((started / "tables" / "mart_dev__x_theirs" / "mart_dev__x_theirs.ipynb")
                       .read_text(encoding="utf-8"))["cells"]
    logic = next("".join(cell["source"]) for cell in cells
                 if "".join(cell["source"]).startswith("# logic"))
    assert ('return statement(INSERT_OVERWRITE(x_theirs, partition={"dt": "2026-09-24"}), '
            "*rows())") in logic


def test_a_static_partitions_row_compare_reads_every_partition(started: Path) -> None:
    """Its query gives no dt, so the hint can't keep one Partition by it."""
    hive = ("INSERT OVERWRITE TABLE theirs.x PARTITION (dt='2026-09-24') "
            "SELECT run_id, status FROM ops.job_runs WHERE dt = '2026-09-24'")
    project.convert("runs", hive, query=example_database.query, database="ops")
    notebook = started / "tables" / "mart_dev__x_theirs" / "mart_dev__x_theirs.ipynb"
    code = "".join("".join(cell["source"]) for cell in
                   json.loads(notebook.read_text(encoding="utf-8"))["cells"])
    assert "reads_all_partitions=True))" in code
    assert "compare_with_original(preview(), ORIGINAL, query=query, partition=" not in code


def test_a_conversion_removed_is_archived_with_its_tables(converted: Path,
                                                          started: Path) -> None:
    # Toolbox 8.11, ticket 06: what the batch made goes with it (tests/test_fresh_start.py).
    said = repr(project.remove_conversion("job_outcomes"))
    assert said.startswith("Moved admin/workflows/convert/job_outcomes/ to admin/removed/")
    assert not converted.is_dir()
