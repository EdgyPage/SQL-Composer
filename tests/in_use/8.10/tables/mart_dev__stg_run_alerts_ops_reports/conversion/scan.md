# Conversion mart_dev.stg_run_alerts_ops_reports

- 5 lines of Hive, one query reading mart_dev.stg_run_jobs_ops_reports and mart_dev.stg_alerts_ops_reports.
- Found:
  - its INSERT OVERWRITE mart_dev.stg_run_alerts_ops_reports becomes your own Saved table's write, INSERT_OVERWRITE(...), with the same partitions
  - the whole query stays an Unchecked statement, unchecked_hive(...): the column stg_run_jobs.run_id, whose table the query doesn't read where it is used
- Not compared: the whole query stays Hive, as an Unchecked statement, so its Hive is the original's, as written.
