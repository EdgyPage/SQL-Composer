# Conversion mart_dev.daily_failures

- 4 lines of Hive, one query reading ops.job_runs.
- Found:
  - its INSERT OVERWRITE mart_dev.daily_failures PARTITION(dt = '2026-09-24') becomes your own Saved table's write, INSERT_OVERWRITE(...), with the same partitions
- Its Hive and the original's: The Statement's Hive and the original are the same query, once both are written out the same way.
