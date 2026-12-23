"""A Self-read is never a loop: Toolbox 8.11, ticket 01.

The map's Q12, and CONTEXT.md's Self-read: a table's write reading its own rows reads the rows
held before this write, so the table never waits on itself, however its Statement reads them.
export_lineage leaves a table's read of itself out of what it waits on; a loop through two or
more tables is still refused. A Project's own Self-reads are in tests/test_table_methods.py,
tests/test_scheduled_runs.py, tests/test_project_check.py and tests/test_lineage_on_9.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sqlglot_composer import (
    FROM,
    INSERT_OVERWRITE,
    SELECT,
    WHERE,
    Table,
    at_least,
    derived,
    equals,
    export_lineage,
    statement,
)


# --- export_lineage ---------------------------------------------------------------------------

daily = Table("mart.daily", columns={"team": "string", "jobs": "bigint"},
              location="/data/your_team/mart.db/daily")


def test_export_lineage_draws_a_self_read_from_the_rows_held_before_the_write(
        tmp_path: Path) -> None:
    again = statement(INSERT_OVERWRITE(daily), SELECT(daily.team, daily.jobs), FROM(daily),
                      WHERE(equals(daily.team, "web")))
    html_file, markdown_file = export_lineage(again, to=tmp_path / "lineage.html")
    page = html_file.read_text(encoding="utf-8")
    markdown = markdown_file.read_text(encoding="utf-8")
    assert "It reads the rows that mart.daily held before this write: a Self-read." in markdown
    assert "`team` comes from mart.daily.team, held before this write" in markdown
    assert "mart.daily, before this write" in page
    assert "rows held before this write" in page


def test_a_self_read_in_a_derived_table_is_of_the_rows_held_before_the_write(
        tmp_path: Path) -> None:
    held = derived("held", statement(SELECT(daily.team, daily.jobs), FROM(daily)))
    again = statement(INSERT_OVERWRITE(daily), SELECT(held.team, held.jobs), FROM(held),
                      WHERE(at_least(held.jobs, 2)))
    html_file, markdown_file = export_lineage(again, to=tmp_path / "lineage.html")
    markdown = markdown_file.read_text(encoding="utf-8")
    assert "It reads the rows that mart.daily held before this write: a Self-read." in markdown
    assert "mart.daily, before this write" in html_file.read_text(encoding="utf-8")


other = Table("mart.other", columns={"team": "string", "jobs": "bigint"},
              location="/data/your_team/mart.db/other")


def test_a_self_read_waits_on_a_write_of_its_table_given_before_it(tmp_path: Path) -> None:
    # first writes mart.daily from mart.other, which fill writes after it; then keeps reads
    # mart.daily, its own table, and so the rows first left there.
    first = statement(INSERT_OVERWRITE(daily), SELECT(other.team, other.jobs), FROM(other))
    keeps = statement(INSERT_OVERWRITE(daily), SELECT(daily.team, daily.jobs), FROM(daily),
                      WHERE(at_least(daily.jobs, 2)))
    fill = statement(INSERT_OVERWRITE(other), SELECT(daily_of_jobs.team, daily_of_jobs.jobs),
                     FROM(daily_of_jobs))
    _, markdown_file = export_lineage(first, keeps, fill, to=tmp_path / "lineage.html")
    markdown = markdown_file.read_text(encoding="utf-8")
    order = [markdown.index(f"\n## {name}\n") for name in ("fill", "first", "keeps")]
    assert order == sorted(order)


daily_of_jobs = Table("ops.daily_of_jobs", columns={"team": "string", "jobs": "bigint"})


def test_export_lineage_still_refuses_a_loop_of_two_statements() -> None:
    one = statement(INSERT_OVERWRITE(other), SELECT(daily.team, daily.jobs), FROM(daily))
    two = statement(INSERT_OVERWRITE(daily), SELECT(other.team, other.jobs), FROM(other),
                    WHERE(at_least(other.jobs, 1)))
    with pytest.raises(ValueError, match="one writes mart.other, which two reads"):
        export_lineage(one, two)
