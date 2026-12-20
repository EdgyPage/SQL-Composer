# Conversion mart_dev.stg_events_ops_reports

- 5 lines of Hive, one query reading ops.job_events.
- Found:
  - its INSERT OVERWRITE mart_dev.stg_events_ops_reports becomes your own Saved table's write, INSERT_OVERWRITE(...), with the same partitions
- Its Hive and the original's: The Statement's Hive and the original are the same query, once both are written out the same way.
