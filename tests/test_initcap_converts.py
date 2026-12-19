"""Hive's INITCAP, read from someone else's Hive and converted (Toolbox 8.12, ticket 05).

sqlglot's Hive reads INITCAP(x) with its own default delimiters beside x, then refuses to
write them back: "INITCAP does not support custom delimiters". Hive's INITCAP takes one
argument, so `read_hive` drops them, and convert takes Excel's PROPER and Power Query's
Text.Proper as Copilot files 11 and 12 write them.
"""

from __future__ import annotations

from conftest import toolbox_module

writing = toolbox_module("writing")
converting = toolbox_module("converting")


def test_someone_else_s_initcap_writes_back_as_it_was() -> None:
    hive = "SELECT INITCAP(job_name) AS n FROM ops.jobs"
    [read] = writing.read_hive(hive)
    assert writing.sql_text(read) == hive


def test_a_conversion_takes_initcap() -> None:
    converted = converting.convert_query(
        "SELECT j.job_id, INITCAP(j.job_name) AS job_name FROM ops.jobs j",
        {"ops.jobs": ["job_id", "job_name"]}.get, database="ops")
    assert 'hive_function("initcap", j.job_name)' in converted.query
