# Batch daily_failures

1 script, kept as given in scripts/: hive.hql. Each table they write is a Saved table in the Dev Database, mart_dev; one they only create has its Table reference alone.

## Tables

- ops_reports.daily_failures: mart_dev.daily_failures, tables/mart_dev__daily_failures/, its checklist tables/mart_dev__daily_failures/conversion/checklist.md

## Each statement, in the order they run

1. hive.hql line 2, `INSERT OVERWRITE TABLE ops_reports.daily_failures PARTITION (dt = '2026-09-24...`: mart_dev.daily_failures, written by its notebook
