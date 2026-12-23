"""A warehouse's rows stood in for, for the tests of a compare.

The Example database holds no dev table, so a compare's test gives the Hive each table's rows
stand for, and the Partitions SHOW PARTITIONS lists.
"""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd

import example_database


def stand_in_query(partitions: dict[str, list[str]],
                   rows: dict[str, str]) -> Callable[[str], pd.DataFrame]:
    """A query reading the Example database, with each table `rows` names read as the Hive
    given for it, and SHOW PARTITIONS of each table `partitions` names answered from its
    list."""
    def query(hive: str) -> pd.DataFrame:
        words = hive.split()
        if words[:2] == ["SHOW", "PARTITIONS"]:
            return pd.DataFrame({"partition": partitions[words[2]]})
        for table, stands_for in rows.items():
            hive = hive.replace(table, f"({stands_for})")
        return example_database.query(hive)
    return query


def recording_query(rows: dict[str, str]) -> tuple[Callable[[str], pd.DataFrame], list[str]]:
    """A query reading the Example database, each table `rows` names read as its Hive, and
    the list it keeps of each Hive it is sent."""
    sent: list[str] = []
    read = stand_in_query({}, rows)

    def query(hive: str) -> pd.DataFrame:
        sent.append(hive)
        return read(hive)
    return query, sent
