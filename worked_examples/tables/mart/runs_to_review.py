"""The description of mart.runs_to_review, a Saved table the Worked examples write.

A Saved table can't be described by the warehouse, since it doesn't exist until create_table
makes it from this, so you write it yourself, as here. In a Project it stands in the table's
own file, above its logic. It is partitioned by dt, and each day's Partition holds the runs
someone should look at that day. Its files live in a folder of its own, location=, a folder in
the warehouse, not one in your Project, written exactly as the Hive should name it. purge=True
makes dropping it delete its files too.
"""

from sqlglot_composer import SavedTable

runs_to_review = SavedTable(
    "mart.runs_to_review",
    columns={
        "run_id": "bigint",
        "job_id": "bigint",
        "dt": "string",  # the day the run happened, as yyyy-MM-dd
    },
    partitioned_by=["dt"],
    key=["run_id"],
    location="/data/your_team/mart.db/runs_to_review",
    purge=True,
)
