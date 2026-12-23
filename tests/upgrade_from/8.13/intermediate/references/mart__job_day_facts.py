"""mart.job_day_facts - one row per job and day: events, runs, minutes and team.

Why: its notebook saves each job's day beside the team that owned the job that day, so
mart.team_days counts each team's day from a few saved rows.

project.new_table wrote this file from admin/templates/saved_table_reference.py; it was
filled in by hand, since the table doesn't exist until its notebook's create() makes it.
"""

from sqlglot_composer import Table

job_day_facts = Table(
    "mart.job_day_facts",
    columns={
        "job_id": "bigint",
        "team": "string",
        "events": "bigint",
        "runs": "bigint",
        "minutes": "bigint",
        "dt": "string",
    },
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/your_team/mart.db/job_day_facts",  # its own folder
    descriptions={
        "team": "the team that owned the job that day; NULL if no snapshot says",
        "minutes": "the minutes of the runs that ended that day",
        "dt": "the day, as yyyy-MM-dd",
    },
)

# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if
# each write keeps the rows already there, adding rows or replacing some, such as one
# day's Partition, so the table needs its past rows loaded first, its Seed. Answer
# "kind" in the decisions cell: "proposed" accepts the kind proposed below.
KIND = "history"  # answered, nothing proposed: its INSERT OVERWRITE fills dt from its rows' own values, PARTITION (dt), so it may replace every Partition or only some

# How each write adds its rows: "append" adds every row it gives; "replace_partition"
# replaces each Partition its rows land in; "new_rows" adds only the rows the table
# doesn't hold yet, leaving out a row identical to one it holds; "newest_version"
# keeps, for each Key, only the row with the highest Version column, which a VERSION line
# names under it. The one proposed below is kept unless you answer "write" in the
# decisions cell, which writes it into the Table notebook's write() too. A Rebuilt table
# has none.
WRITE = "replace_partition"  # answered, accepting the proposed replace_partition: its INSERT OVERWRITE replaces each Partition it writes, keeping the others

# The Seed: if this is a History table, the past rows loaded once, before its first
# write. Answer "seed" in the decisions cell: {"months": 1} loads one month back from
# the newest Partition, by the partition column whose every value is a date; or, by
# partition column, a date: that day or later; any other value: that value alone; a range
# {"from": ..., "to": ...}; or a list, those values alone; {} loads every Partition. A
# Rebuilt table has no Seed.
SEED = {"months": 1}

# --- Aliases ------------------------------------------------------------------------------
# Your own names for this table's columns and conditions, written by hand below.
# Import one beside the table, such as:
#     from references.mart__job_day_facts import job_day_facts, <alias>
#
# A column Alias is a shorter name for one column, for you: the Hive, and the DataFrame you
# get back, still call the column by its own name. To rename an output, use AS(...).
#     <alias> = job_day_facts.<column>
# A condition Alias names a condition on this table alone, for WHERE or
# count_rows(where=...). Add what it calls, such as equals, to the import at the top.
#     <alias> = equals(job_day_facts.<column>, <value>)
