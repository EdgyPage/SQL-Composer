"""The tests' own warehouse, tools/workflow_warehouse.py, against what a real one says."""

from __future__ import annotations

import pytest
from workflow_warehouse import Warehouse

from sqlglot_composer.project import NO_SUCH_TABLE


@pytest.mark.parametrize("hive", ["DESCRIBE mart.not_made", "SHOW PARTITIONS mart.not_made",
                                  "SELECT a.x FROM mart.not_made a"])
def test_a_table_not_made_is_refused_in_words_the_toolbox_knows(hive: str) -> None:
    with pytest.raises(ValueError, match="mart.not_made") as refused:
        Warehouse().query(hive)
    assert NO_SUCH_TABLE.search(str(refused.value))
