"""Conversions: a query someone else wrote, turned into the Toolbox's code (Toolbox 7.2, ticket
07; Toolbox 9's onboarding.convert).

Each query here is converted in a started Project, and the Statement it became is the
original's: the same query once both are written out the same way, or the same rows on the
Example database where the Toolbox writes it another way. tests/test_convert_scripts.py holds
what a script of several statements becomes.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import test_convert_9 as hive_conversion

import example_database
from sqlglot_composer import (
    UncheckedStatement, compare_hive, onboarding, project_9, to_hive,
)
from sqlglot_composer.tables_9 import SavedTable

project = hive_conversion.project


def converted(root: Path, name: str, hive: str) -> SavedTable:
    """The Saved table a query becomes, converted by its name in the Dev Database."""
    onboarding.convert(name, hive, query=example_database.query, database="ops")
    table = project_9.Project(root).table(f"mart_dev.{name}")
    assert isinstance(table, SavedTable)
    return table


def code_of(root: Path, name: str) -> str:
    return (root / "tables/mart_dev" / f"{name}.py").read_text(encoding="utf-8")


def rows_given(hive: str) -> list[str]:
    """The rows Hive gives on the Example database, in a fixed order."""
    return sorted(map(repr, example_database.query(hive).to_numpy().tolist()))


# --- Each shape of Hive ----------------------------------------------------------------------

SAME_QUERY = {
    "deep_ctes": """\
WITH a AS (SELECT r.job_id, r.status FROM ops.job_runs r WHERE r.dt = '2026-09-24'),
b AS (SELECT a.job_id, a.status FROM a WHERE a.status = 'FAILED'),
c AS (SELECT b.job_id, COUNT(*) AS n FROM b GROUP BY b.job_id)
SELECT c.job_id, c.n FROM c""",
    "cte_read_twice": """\
WITH a AS (SELECT r.job_id, r.dt FROM ops.job_runs r WHERE r.dt = '2026-09-24')
SELECT x.job_id FROM a x JOIN a y ON x.job_id = y.job_id AND x.dt = y.dt""",
    "one_table_two_aliases": """\
SELECT r1.run_id, r2.run_id AS other FROM ops.job_runs r1
JOIN ops.job_runs r2 ON r1.job_id = r2.job_id AND r1.dt = r2.dt WHERE r1.dt = '2026-09-24'""",
    "quoted_names": "SELECT `j`.`job_id`, `j`.`team` AS `the team` FROM `ops`.`jobs` `j`",
    "comments": """\
-- top comment
SELECT j.job_id, /* inline */ j.team -- trailing
FROM ops.jobs j""",
    "mixed_case": "select J.Job_Id, j.TEAM from OPS.JOBS j Where j.Team = 'data'",
    "having": """\
SELECT r.job_id, COUNT(*) AS n FROM ops.job_runs r WHERE r.dt = '2026-09-24'
GROUP BY r.job_id HAVING COUNT(*) > 2""",
    "left_join": """\
SELECT j.job_id, r.status FROM ops.jobs j LEFT JOIN ops.job_runs r
ON j.job_id = r.job_id AND r.dt = '2026-09-24'""",
    "order_by_and_limit": "SELECT j.job_id FROM ops.jobs j ORDER BY j.job_id DESC LIMIT 10",
    "distinct": "SELECT DISTINCT j.team FROM ops.jobs j",
    "union_all": """\
SELECT j.job_id FROM ops.jobs j UNION ALL
SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'""",
    "union_all_three_of_one_table": """\
SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-23' UNION ALL
SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-24' UNION ALL
SELECT r.job_id FROM ops.job_runs r WHERE r.dt = '2026-09-25'""",
    "rows_frame": """\
SELECT r.job_id, SUM(r.duration_mins) OVER (PARTITION BY r.job_id ORDER BY r.dt ASC
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS s FROM ops.job_runs r WHERE r.dt = '2026-09-24'""",
    "plain_values": "SELECT j.job_id, 1 AS one, 'x' AS tag, NULL AS nothing FROM ops.jobs j",
    "a_piece_kept_inside_a_case": """\
SELECT r.run_id,
  CASE
    WHEN r.status = 'FAILED' THEN regexp_replace(r.status, 'F', 'f')
    WHEN r.duration_mins > 5 THEN CAST(r.duration_mins AS STRING)
    ELSE 'x'
  END AS label
FROM ops.job_runs r WHERE r.dt = '2026-09-24'""",
    "hive_variable": "SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '${hivevar:run_date}'",
    "hive_variable_in_an_unchecked_condition": """\
SELECT r.run_id FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status RLIKE concat('^', ${hivevar:prefix})""",
    "in_sub_query_in_a_cte": """\
WITH a AS (SELECT r.run_id, r.job_id FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.job_id IN (SELECT j.job_id FROM ops.jobs j))
SELECT a.run_id FROM a""",
}


@pytest.mark.parametrize("name", list(SAME_QUERY))
def test_each_shape_converts_to_the_same_query(project: Path, name: str) -> None:
    table = converted(project, f"shape_{name}", SAME_QUERY[name])

    assert compare_hive(table.logic.preview(), SAME_QUERY[name]).ok


# Hive the Toolbox writes another way, each with the same rows.
WRITTEN_ANOTHER_WAY = {
    "select_star": "SELECT * FROM ops.jobs",
    "star_in_a_cte": ("WITH a AS (SELECT j.* FROM ops.jobs j WHERE j.team = 'data')\n"
                      "SELECT a.job_id, a.team FROM a"),
    "sub_query_in_from": "SELECT s.job_id FROM (SELECT j.job_id FROM ops.jobs j) s",
    "distribute_by": ("SELECT r.run_id FROM ops.job_runs r WHERE r.dt = '2026-09-24'\n"
                      "DISTRIBUTE BY r.job_id SORT BY r.run_id"),
    # Inside COALESCE(..., 0), count_rows(where=...) gives what the SUM gave (8.2, 10).
    "a_count_written_as_a_sum": (
        "SELECT r.job_id, COALESCE(SUM(CASE WHEN r.status = 'FAILED' THEN 1 END), 0) AS f\n"
        "FROM ops.job_runs r WHERE r.dt = '2026-09-24' GROUP BY r.job_id"),
}


@pytest.mark.parametrize("name", list(WRITTEN_ANOTHER_WAY))
def test_each_shape_written_another_way_gives_the_originals_rows(
        project: Path, name: str) -> None:
    hive = WRITTEN_ANOTHER_WAY[name]
    table = converted(project, f"shape_{name}", hive)

    preview = table.logic.preview()
    assert not isinstance(preview, UncheckedStatement)
    assert rows_given(to_hive(preview)) == rows_given(hive)


SUBTOTALS = {
    "with_rollup": "GROUP BY r.job_id, r.status WITH ROLLUP",
    "cube": "GROUP BY CUBE (r.job_id, r.status)",
    "grouping_sets": "GROUP BY r.job_id, r.status GROUPING SETS ((r.job_id), (r.status))",
}


@pytest.mark.parametrize("name", list(SUBTOTALS))
def test_subtotals_a_saved_table_cant_write_stay_the_originals_hive(
        project: Path, name: str) -> None:
    hive = ("SELECT r.job_id, r.status, COUNT(*) AS n FROM ops.job_runs AS r "
            f"WHERE r.dt = '2026-09-24' {SUBTOTALS[name]}")
    preview = converted(project, f"by_{name}", hive).logic.preview()

    assert isinstance(preview, UncheckedStatement)
    assert " ".join(to_hive(preview).split()) == hive


# --- Rows typed in ----------------------------------------------------------------------------

def test_a_cte_of_rows_typed_in_keeps_its_key(project: Path) -> None:
    # Toolbox 8.2, 15: Copilot's team list as a CTE of typed-in rows, each team once, has its
    # Key, so the write keyed on team is let through with no opt-out.
    hive = """\
WITH team_names AS (SELECT 'data' AS team UNION ALL SELECT 'finance' UNION ALL SELECT 'web')
SELECT n.team, COUNT(r.run_id) AS runs FROM team_names n
LEFT JOIN ops.jobs j ON j.team = n.team
LEFT JOIN ops.job_runs r ON r.job_id = j.job_id AND r.dt = '2026-09-24'
GROUP BY n.team"""
    table = converted(project, "teams", hive)

    logic = code_of(project, "teams")
    assert '}, key=["team"])' in logic
    assert "unproven_key" not in logic
    table.logic.write()


@pytest.mark.parametrize(("rows", "key"), [
    ("SELECT 'data' AS team, 'a' AS kind UNION ALL SELECT 'web', 'a'", '}, key=["team"])'),
    ("SELECT 'data' AS team, 'a' AS kind UNION ALL SELECT 'data', 'b'",
     '}, key=["team", "kind"])'),
    ("SELECT 'data' AS team, 'a' AS kind UNION ALL SELECT 'data', 'a'", None),
    ("SELECT 1 AS n, 'a' AS kind UNION ALL SELECT 1.0, 'a'", None),
])
def test_a_cte_of_rows_typed_in_has_the_key_its_rows_show(project: Path, rows: str,
                                                           key: str | None) -> None:
    # Toolbox 8.2, 15: the first column alone when it never repeats, else every column when
    # no row repeats, else none; 1 and 1.0 are one value, as Hive compares them.
    first = rows.split(" AS ")[1].split(",")[0]
    hive = f"WITH listed AS ({rows})\nSELECT l.{first}, l.kind FROM listed l"
    converted(project, "typed", hive)
    logic = code_of(project, "typed")
    assert "unchecked_derived(" in logic
    if key is None:
        assert "}, key=[" not in logic
    else:
        assert key in logic


LISTED_JOBS = "(SELECT 1 AS job_id UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 99)"
MINUTES = ("(SELECT job_id, SUM(duration_mins) AS minutes FROM ops.job_runs "
           "WHERE dt = '2026-09-24' GROUP BY job_id)")


@pytest.mark.parametrize("hive", [
    f"SELECT c.job_id, COALESCE(m.minutes, 0) AS minutes\nFROM {LISTED_JOBS} c\n"
    f"LEFT JOIN {MINUTES} m ON c.job_id = m.job_id",
    f"SELECT c.job_id, COALESCE(m.minutes, 0) AS minutes\nFROM {MINUTES} m\n"
    f"JOIN {LISTED_JOBS} c ON c.job_id = m.job_id",
], ids=["in_from", "joined"])
def test_a_subquery_of_rows_typed_in_converts_as_a_cte_of_them_does(project: Path,
                                                                     hive: str) -> None:
    # Toolbox 8.2, 16: Copilot's job list as a subquery, in FROM or joined, stays Hive alone,
    # its column typed and its Key kept, and the query around it is Toolbox code giving the
    # original's rows.
    table = converted(project, "listed", hive)
    logic = code_of(project, "listed")
    assert 'unchecked_derived("c", ' in logic
    assert '"job_id": "int",' in logic
    assert '}, key=["job_id"])' in logic
    assert "unchecked_hive(" not in logic
    assert rows_given(to_hive(table.logic.preview())) == rows_given(hive)


def test_a_column_of_rows_typed_in_whose_values_differ_in_type_is_left_untyped(
        project: Path) -> None:
    # Toolbox 8.2, 16: 1 and 2.5 are an int and a double, so the list says no type of its own.
    hive = ("SELECT l.n, l.team FROM (SELECT 1 AS n, 'data' AS team UNION ALL SELECT 2.5, "
            "'web') l")
    converted(project, "mixed", hive)
    logic = code_of(project, "mixed")
    assert '"n": None,' in logic
    assert '"team": "string",' in logic


@pytest.mark.parametrize("pasted", [
    "\n\nSELECT r.job_id\nFROM ops.job_runs r\nWHERE r.dt = '2026-09-24'\n",
    "SELECT r.job_id\nFROM ops.job_runs r\nWHERE r.dt = '2026-09-24'",
    "SELECT r.job_id\nFROM ops.job_runs r\nWHERE r.dt = '2026-09-24'\n\n",
], ids=["after_a_line_break", "quotes_closed_on_its_last_line", "a_blank_line_after"])
def test_hive_pasted_any_way_is_kept_from_its_first_line_to_its_last(project: Path,
                                                                     pasted: str) -> None:
    # Toolbox 8.2, 18: HIVE = """ then a line break, as most people paste, gives Hive whose
    # first line is empty; the original is kept from its first line of Hive to its last.
    converted(project, "pasted", pasted)

    original = (project / "tables/mart_dev/pasted.original.hql").read_text(encoding="utf-8")
    assert original == "SELECT r.job_id\nFROM ops.job_runs r\nWHERE r.dt = '2026-09-24';\n"


# --- Each SQL mapping, run --------------------------------------------------------------------

# Both days of ops.job_runs, which each query below reads: nine runs, one TEST, two FAILED,
# run 98's status NULL, and durations from 5 to 40, so each condition keeps some rows and not
# others, and a NULL under a NOT shows whether the conversion keeps what Hive keeps.
DAYS = "FROM ops.job_runs r WHERE r.dt BETWEEN '2026-09-23' AND '2026-09-24'"
# Hive a Conversion writes as Toolbox code, with no piece of it left Hive, each by what it
# maps: Toolbox 8.2, 17.
MAPPED = {
    "a_negative_number": f"SELECT r.run_id, r.duration_mins * -1 AS negated {DAYS}",
    "true_and_false": ("SELECT r.run_id, CASE WHEN r.status = 'FAILED' THEN TRUE ELSE FALSE "
                       f"END AS failed {DAYS}"),
    "null_in_a_case": ("SELECT r.run_id, CASE WHEN r.status = 'TEST' THEN NULL ELSE "
                       f"r.duration_mins END AS mins {DAYS}"),
    "if": f"SELECT r.run_id, IF(r.duration_mins > 15, 'long', 'short') AS size {DAYS}",
    "brackets_round_arithmetic": ("SELECT r.run_id, (r.duration_mins + 1) * 2 AS doubled "
                                  f"{DAYS}"),
    "is_null": f"SELECT r.run_id {DAYS} AND r.status IS NULL",
    "is_not_null": f"SELECT r.run_id {DAYS} AND r.status IS NOT NULL",
    "not_of_an_or": (f"SELECT r.run_id {DAYS} AND NOT (r.status = 'TEST' OR "
                     "r.status = 'FAILED')"),
    "not_of_an_and": (f"SELECT r.run_id {DAYS} AND NOT (r.status = 'SUCCESS' AND "
                      "r.duration_mins < 20)"),
    "not_of_a_comparison": f"SELECT r.run_id {DAYS} AND NOT r.duration_mins > 20",
    "not_of_not": f"SELECT r.run_id {DAYS} AND NOT (NOT r.status = 'FAILED')",
    "and_inside_or": (f"SELECT r.run_id {DAYS} AND (r.status = 'FAILED' OR (r.status = "
                      "'SUCCESS' AND r.duration_mins > 15))"),
    # Conditions an Excel workbook filters its raw data by, as Copilot writes them in Hive
    # (Toolbox 8.2, 19).
    "if_over_an_and": ("SELECT r.run_id, IF(r.status <> '' AND r.status <> 'TEST', 1, 0) AS "
                       f"kept {DAYS}"),
    "if_over_and_or_not": ("SELECT r.run_id, IF((r.status = 'FAILED' OR r.duration_mins > 25) "
                           f"AND NOT r.job_id = 1, 1, 0) AS needs_look {DAYS}"),
    "case_over_an_or": ("SELECT r.run_id, CASE WHEN r.status = 'FAILED' OR r.status = 'TEST' "
                        f"THEN r.duration_mins ELSE 0 END AS flagged_mins {DAYS}"),
    "in_a_list": f"SELECT r.run_id {DAYS} AND r.status IN ('FAILED', 'TEST')",
    "not_in_a_list": f"SELECT r.run_id {DAYS} AND r.status NOT IN ('TEST', 'FAILED')",
    "a_range_on_one_column": (f"SELECT r.run_id {DAYS} AND r.duration_mins > 10 AND "
                              "r.duration_mins <= 30"),
    "between_and_an_or": (f"SELECT r.run_id {DAYS} AND r.duration_mins BETWEEN 10 AND 20 AND "
                          "(r.job_id = 2 OR r.status IS NULL)"),
    "an_or_of_ands": (f"SELECT r.run_id {DAYS} AND ((r.job_id = 2 AND r.duration_mins < 20) "
                      "OR (r.job_id = 3 AND NOT r.duration_mins >= 30))"),
    "a_pattern_any_case": f"SELECT r.run_id {DAYS} AND LOWER(r.status) LIKE '%ail%'",
    "a_count_of_a_condition_over_a_group": (
        "SELECT r.run_id, COUNT(CASE WHEN r.status = 'FAILED' AND r.duration_mins >= 20 THEN 1 "
        f"END) OVER (PARTITION BY r.job_id) AS long_failed {DAYS}"),
    "a_sum_of_a_condition_by_group": (
        "SELECT r.job_id, COALESCE(SUM(CASE WHEN r.duration_mins > 10 AND "
        "r.duration_mins <= 30 AND (r.status <> 'TEST' OR r.status IS NULL) THEN "
        f"r.duration_mins END), 0) AS mid_mins {DAYS} GROUP BY r.job_id"),
    "count_over_a_group": ("SELECT r.run_id, COUNT(*) OVER (PARTITION BY r.job_id) AS "
                           f"runs_of_job {DAYS}"),
    "first_value": ("SELECT r.run_id, FIRST_VALUE(r.run_id) OVER (PARTITION BY r.job_id "
                    f"ORDER BY r.run_id) AS first_run {DAYS}"),
    "a_running_total": ("SELECT r.run_id, SUM(r.duration_mins) OVER (PARTITION BY r.job_id "
                        "ORDER BY r.run_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) "
                        f"AS so_far {DAYS}"),
    "order_by_a_position": (f"SELECT r.job_id, COUNT(*) AS runs {DAYS} GROUP BY r.job_id "
                            "ORDER BY 2 DESC, 1 LIMIT 2"),
    "order_by_a_name": (f"SELECT r.job_id, COUNT(*) AS runs {DAYS} GROUP BY r.job_id "
                        "ORDER BY runs DESC, r.job_id LIMIT 2"),
}
# The mappings whose condition keeps some runs and drops others.
FILTERING = ("is_null", "is_not_null", "not_of_an_or", "not_of_an_and", "not_of_a_comparison",
             "not_of_not", "and_inside_or", "in_a_list", "not_in_a_list",
             "a_range_on_one_column", "between_and_an_or", "an_or_of_ands",
             "a_pattern_any_case")


@pytest.mark.parametrize("name", list(MAPPED))
def test_each_mapping_is_toolbox_code_giving_the_originals_rows(project: Path,
                                                                name: str) -> None:
    hive = MAPPED[name]
    table = converted(project, f"mapped_{name}", hive)

    assert "unchecked_" not in code_of(project, f"mapped_{name}")
    preview = to_hive(table.logic.preview())
    original = example_database.query(hive)
    # Each condition keeps some of the nine runs and drops others, so the rows tell.
    assert name not in FILTERING or 0 < len(original) < 9
    assert list(example_database.query(preview).columns) == list(original.columns)
    assert rows_given(preview) == rows_given(hive)
