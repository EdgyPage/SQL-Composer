"""mart_dev.daily_failures - TODO: say in one line what one row is."""
from sqlglot_composer import Table

daily_failures = Table(
    "mart_dev.daily_failures",
    columns={
        "job_id": "bigint",
        "run_id": "bigint",
        "duration_mins": "int",
        "dt": "string",  # TODO: guessed: nothing told its type
    },
    partitioned_by=["dt"],
    key=["run_id", "dt"],
    location="/data/your_team/dev/mart_dev.db/daily_failures",  # under its Database's location_root, in admin/databases.py
    does_not_add_up=[],  # TODO: columns that are averages, ratios or distinct counts
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "history"  # answered, accepting the proposed history: its INSERT OVERWRITE replaces each Partition it writes, keeping the others

# How each write adds its rows: "append" adds every row it gives; "replace_partition"
# replaces each Partition its rows land in; "new_rows" adds only the rows the table
# doesn't hold yet, leaving out a row identical to one it holds. The one proposed below
# is kept unless you answer "write" in the decisions cell, which writes it into the
# Table notebook's write() too. A Rebuilt table has none.
WRITE = "replace_partition"  # proposed replace_partition: its INSERT OVERWRITE replaces each Partition it writes, keeping the others

# The Seed: if this is a History table, the past rows loaded once, before its first
# write. Answer "seed" in the decisions cell: {"months": 1} loads one month back from
# the newest Partition, by the partition column whose every value is a date; or, by
# partition column, a date: that day or later; any other value: that value alone; a range
# {"from": ..., "to": ...}; or a list, those values alone; {} loads every Partition. A
# Rebuilt table has no Seed.
SEED = {}  # TODO: nothing proposed: the Partitions of ops_reports.daily_failures couldn't be read through your query

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table: from references.mart_dev__daily_failures import daily_failures, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = daily_failures.duration_mins
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(daily_failures.duration_mins, <value>)
