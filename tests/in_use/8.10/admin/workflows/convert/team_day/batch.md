# Batch team_day

1 script, kept as given in scripts/: hive.hql. Each table they write is a Saved table in the Dev Database, mart_dev; one they only create has its Table reference alone.

## Tables

- ops_reports.stg_runs: mart_dev.stg_runs_ops_reports, tables/mart_dev__stg_runs_ops_reports/, its checklist tables/mart_dev__stg_runs_ops_reports/conversion/checklist.md
- ops_reports.stg_jobs: mart_dev.stg_jobs_ops_reports, tables/mart_dev__stg_jobs_ops_reports/, its checklist tables/mart_dev__stg_jobs_ops_reports/conversion/checklist.md
- ops_reports.stg_alerts: mart_dev.stg_alerts_ops_reports, tables/mart_dev__stg_alerts_ops_reports/, its checklist tables/mart_dev__stg_alerts_ops_reports/conversion/checklist.md
- ops_reports.stg_events: mart_dev.stg_events_ops_reports, tables/mart_dev__stg_events_ops_reports/, its checklist tables/mart_dev__stg_events_ops_reports/conversion/checklist.md
- ops_reports.stg_run_jobs: mart_dev.stg_run_jobs_ops_reports, tables/mart_dev__stg_run_jobs_ops_reports/, its checklist tables/mart_dev__stg_run_jobs_ops_reports/conversion/checklist.md
- ops_reports.stg_run_alerts: mart_dev.stg_run_alerts_ops_reports, tables/mart_dev__stg_run_alerts_ops_reports/, its checklist tables/mart_dev__stg_run_alerts_ops_reports/conversion/checklist.md
- ops_reports.team_day: mart_dev.team_day_ops_reports, tables/mart_dev__team_day_ops_reports/, its checklist tables/mart_dev__team_day_ops_reports/conversion/checklist.md

## Each statement, in the order they run

1. hive.hql line 2, `CREATE TABLE ops_reports.stg_runs AS SELECT job_runs.run_id, job_runs.job_id,...`: mart_dev.stg_runs_ops_reports, written by its notebook
2. hive.hql line 7, `CREATE TABLE ops_reports.stg_jobs AS SELECT jobs.job_id, jobs.team FROM ops.jobs`: mart_dev.stg_jobs_ops_reports, written by its notebook
3. hive.hql line 11, `CREATE TABLE ops_reports.stg_alerts AS SELECT run_alerts.run_id, COUNT(*) AS ...`: mart_dev.stg_alerts_ops_reports, written by its notebook
4. hive.hql line 17, `CREATE TABLE ops_reports.stg_events AS SELECT job_events.job_id, COUNT(*) AS ...`: mart_dev.stg_events_ops_reports, written by its notebook
5. hive.hql line 23, `CREATE TABLE ops_reports.stg_run_jobs AS SELECT stg_runs.run_id, stg_runs.job...`: mart_dev.stg_run_jobs_ops_reports, written by its notebook
6. hive.hql line 28, `CREATE TABLE ops_reports.stg_run_alerts AS SELECT stg_run_jobs.run_id, stg_ru...`: mart_dev.stg_run_alerts_ops_reports, written by its notebook
7. hive.hql line 34, `INSERT OVERWRITE TABLE ops_reports.team_day SELECT stg_run_alerts.team, COUNT...`: mart_dev.team_day_ops_reports, written by its notebook
