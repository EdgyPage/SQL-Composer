"""The conversion chart: other people's Hive of each common shape, converted and checked both
ways in a started Project (Toolbox 7.2, ticket 10).

Each query is converted with onboarding.convert, as a user converts one, into a Saved table in
the Project's Dev Database, mart_dev, then checked: its Hive is the original's, once both are
written out the same way, on every sqlglot the Toolbox takes; and its rows are the original's
on a Partition that has rows, through the Example database. Hive with no rows to save is
refused.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import test_convert_9 as hive_conversion

import example_database
from sqlglot_composer import compare_hive, compare_with_original, onboarding, project_9
from sqlglot_composer.tables_9 import SavedTable

project = hive_conversion.project

# name: (the Hive as someone else wrote it, the Partition its rows are compared on)
CHART = {
    "filtered_events": ("""\
SELECT e.job_id, e.event_type, e.minutes, e.dt
FROM ops.job_events e
WHERE e.dt = '2026-09-24'
  AND e.event_type IN ('start', 'finish', 'retry', 'fail')
  AND e.minutes >= 5
ORDER BY e.job_id, e.minutes DESC
""", "2026-09-24"),
    "team_counts": ("""\
WITH owned AS (
  SELECT e.job_id, e.event_type, o.team, e.dt
  FROM ops.job_events e
  LEFT JOIN ops.job_owners o ON o.job_id = e.job_id AND o.dt = e.dt
  WHERE e.dt BETWEEN '2026-09-22' AND '2026-09-24'
)
SELECT owned.team,
       CASE owned.team WHEN 'data' THEN 'Data platform' WHEN 'web' THEN 'Web' ELSE 'Other' """
"""END AS team_name,
       COUNT(*) AS events,
       COUNT(DISTINCT owned.job_id) AS jobs,
       SUM(CASE WHEN owned.event_type = 'fail' THEN 1 ELSE 0 END) AS fails,
       owned.dt
FROM owned
GROUP BY owned.team, owned.dt
HAVING COUNT(*) > 1
""", "2026-09-24"),
    "latest_event": ("""\
SELECT * FROM (
  SELECT e.job_id, e.event_type, e.dt,
         ROW_NUMBER() OVER (PARTITION BY e.job_id ORDER BY e.minutes DESC, e.event_type) AS rn
  FROM ops.job_events e
  WHERE e.dt = '2026-09-24'
) ranked
WHERE ranked.rn = 1
""", "2026-09-24"),
    "costs_by_region": ("""\
SET hive.exec.parallel=true;
INSERT INTO TABLE ops_reports.region_totals PARTITION (dt)
SELECT c.region,
       SUM(c.cost_cents) AS cost_cents,
       COALESCE(MAX(c.cost_cents), 0) AS biggest,
       c.dt
FROM ops.region_costs c
WHERE c.dt BETWEEN '20260918' AND '20260921'
GROUP BY c.region, c.dt
""", "20260921"),
    "both_regions": ("""\
SELECT c.job_id, c.cost_cents, c.dt FROM ops.region_costs c WHERE c.dt = '20260921' AND """
"""c.region = 'eu'
UNION ALL
SELECT c.job_id, c.cost_cents, c.dt FROM ops.region_costs c WHERE c.dt = '20260921' AND """
"""c.region = 'us'
""", "20260921"),
}


# The Saved table each query becomes in mart_dev: the name given, but where its INSERT names
# the table it writes, <table>_<its database>.
MADE = {"costs_by_region": "region_totals_ops_reports"}


def converted(root: Path, name: str) -> SavedTable:
    """The Saved table a chart query becomes."""
    onboarding.convert(name, CHART[name][0], query=example_database.query)
    table = project_9.Project(root).table(f"mart_dev.{MADE.get(name, name)}")
    assert isinstance(table, SavedTable)
    return table


@pytest.mark.parametrize("name", list(CHART))
def test_each_query_of_the_chart_converts_to_the_same_hive_and_rows(
        project: Path, name: str) -> None:
    hive, day = CHART[name]
    preview = converted(project, name).logic.preview()

    query = hive[hive.index("SELECT c.region"):] if "INSERT" in hive else hive
    assert compare_hive(preview, query).ok
    verdict = compare_with_original(preview, hive, query=example_database.query,
                                    partition={"dt": day})
    assert verdict.ok, verdict
    rows = re.search(r": (\d+) rows? each\.", repr(verdict))
    assert rows and int(rows.group(1)) > 0, verdict  # a Partition with rows proves something


def test_the_window_and_the_query_in_brackets_convert_as_you_would_write_them(
        project: Path) -> None:
    converted(project, "latest_event")
    logic = (project / "tables/mart_dev/latest_event.py").read_text(encoding="utf-8")
    assert 'ranked = derived("ranked", statement(' in logic
    assert "row_number(over=window(PARTITION_BY=[e.job_id], ORDER_BY=[descending(e.minutes)" \
           in logic
    assert "SELECT(*all_columns(ranked))" in logic


def test_hive_that_reads_and_writes_no_rows_is_refused_saying_what_to_give(
        project: Path) -> None:
    before = hive_conversion.tree_but_the_log(project)

    with pytest.raises(ValueError) as refused:
        onboarding.convert("events", "DROP TABLE ops.job_events", query=example_database.query)

    assert "There is no query or table to save" in str(refused.value)
    assert "Give the script that reads or writes your rows" in str(refused.value)
    assert hive_conversion.tree_but_the_log(project) == before
