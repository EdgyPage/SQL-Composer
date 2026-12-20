# Admin log

Each Admin statement, Unchecked statement, Statement holding an Unchecked expression or Unchecked derived table, and Project action the Toolbox has run, oldest first. The Toolbox only ever adds to this file. Its Unchecked statements, expressions and derived tables are the list of what the Toolbox should learn to write next.

## 2026-09-24 07:00:00, Project action

- Call: `project.start()`
- Files: created admin/, references/, building_blocks/, tables/, scheduled_runs/, warehouse.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.add_references(["ops.jobs", "ops.job_runs", "ops.run_alerts", "ops.scheduler_runs", "ops.job_events", "ops.job_owners", "ops.region_costs", "ops.region_budgets", "ops.team_notes"], query=...)`
- Tables named: ops.jobs, ops.job_runs, ops.run_alerts, ops.scheduler_runs, ops.job_events, ops.job_owners, ops.region_costs, ops.region_budgets, ops.team_notes
- Files: created references/ops__jobs.py; created references/ops__job_runs.py; created references/ops__run_alerts.py; created references/ops__scheduler_runs.py; created references/ops__job_events.py; created references/ops__job_owners.py; created references/ops__region_costs.py; created references/ops__region_budgets.py; created references/ops__team_notes.py; wrote references/ops.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: ops.jobs, ops.job_runs, ops.run_alerts, ops.scheduler_runs, ops.job_events, ops.job_owners, ops.region_costs, ops.region_budgets, ops.team_notes
- Files: wrote references/ops__jobs.py; wrote references/ops__job_runs.py; wrote references/ops__run_alerts.py; wrote references/ops__scheduler_runs.py; wrote references/ops__job_events.py; wrote references/ops__job_owners.py; wrote references/ops__region_costs.py; wrote references/ops__region_budgets.py; wrote references/ops__team_notes.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_block("days")`
- Files: created building_blocks/days.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_block("failures")`
- Files: created building_blocks/failures.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_run_value("period_end", latest_partition="ops.job_runs.dt")`
- Tables named: ops.job_runs
- Files: created building_blocks/run_values.py; registered building_blocks/run_values.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.runs_per_job")`
- Tables named: mart_dev.runs_per_job
- Files: created tables/mart_dev__runs_per_job/ (mart_dev__runs_per_job.ipynb, lineage/); created references/mart_dev__runs_per_job.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.runs_per_job")`
- Tables named: mart_dev.runs_per_job
- Files: wrote references/mart_dev__runs_per_job.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.runs_per_job
- Files: wrote references/mart_dev__runs_per_job.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.runs_per_status")`
- Tables named: mart_dev.runs_per_status
- Files: created tables/mart_dev__runs_per_status/ (mart_dev__runs_per_status.ipynb, lineage/); created references/mart_dev__runs_per_status.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.runs_per_status")`
- Tables named: mart_dev.runs_per_status
- Files: wrote references/mart_dev__runs_per_status.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.runs_per_status
- Files: wrote references/mart_dev__runs_per_status.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.alerts_per_severity")`
- Tables named: mart_dev.alerts_per_severity
- Files: created tables/mart_dev__alerts_per_severity/ (mart_dev__alerts_per_severity.ipynb, lineage/); created references/mart_dev__alerts_per_severity.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.alerts_per_severity")`
- Tables named: mart_dev.alerts_per_severity
- Files: wrote references/mart_dev__alerts_per_severity.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.alerts_per_severity
- Files: wrote references/mart_dev__alerts_per_severity.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.alerts_per_run")`
- Tables named: mart_dev.alerts_per_run
- Files: created tables/mart_dev__alerts_per_run/ (mart_dev__alerts_per_run.ipynb, lineage/); created references/mart_dev__alerts_per_run.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.alerts_per_run")`
- Tables named: mart_dev.alerts_per_run
- Files: wrote references/mart_dev__alerts_per_run.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.alerts_per_run
- Files: wrote references/mart_dev__alerts_per_run.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.events_per_job")`
- Tables named: mart_dev.events_per_job
- Files: created tables/mart_dev__events_per_job/ (mart_dev__events_per_job.ipynb, lineage/); created references/mart_dev__events_per_job.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.events_per_job")`
- Tables named: mart_dev.events_per_job
- Files: wrote references/mart_dev__events_per_job.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.events_per_job
- Files: wrote references/mart_dev__events_per_job.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.jobs_per_owner_team")`
- Tables named: mart_dev.jobs_per_owner_team
- Files: created tables/mart_dev__jobs_per_owner_team/ (mart_dev__jobs_per_owner_team.ipynb, lineage/); created references/mart_dev__jobs_per_owner_team.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.jobs_per_owner_team")`
- Tables named: mart_dev.jobs_per_owner_team
- Files: wrote references/mart_dev__jobs_per_owner_team.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.jobs_per_owner_team
- Files: wrote references/mart_dev__jobs_per_owner_team.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.bills_per_job")`
- Tables named: mart_dev.bills_per_job
- Files: created tables/mart_dev__bills_per_job/ (mart_dev__bills_per_job.ipynb, lineage/); created references/mart_dev__bills_per_job.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.bills_per_job")`
- Tables named: mart_dev.bills_per_job
- Files: wrote references/mart_dev__bills_per_job.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.bills_per_job
- Files: wrote references/mart_dev__bills_per_job.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.budgets_per_job")`
- Tables named: mart_dev.budgets_per_job
- Files: created tables/mart_dev__budgets_per_job/ (mart_dev__budgets_per_job.ipynb, lineage/); created references/mart_dev__budgets_per_job.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.budgets_per_job")`
- Tables named: mart_dev.budgets_per_job
- Files: wrote references/mart_dev__budgets_per_job.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.budgets_per_job
- Files: wrote references/mart_dev__budgets_per_job.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.notes_per_team")`
- Tables named: mart_dev.notes_per_team
- Files: created tables/mart_dev__notes_per_team/ (mart_dev__notes_per_team.ipynb, lineage/); created references/mart_dev__notes_per_team.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.notes_per_team")`
- Tables named: mart_dev.notes_per_team
- Files: wrote references/mart_dev__notes_per_team.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.notes_per_team
- Files: wrote references/mart_dev__notes_per_team.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.jobs_per_team")`
- Tables named: mart_dev.jobs_per_team
- Files: created tables/mart_dev__jobs_per_team/ (mart_dev__jobs_per_team.ipynb, lineage/); created references/mart_dev__jobs_per_team.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.jobs_per_team")`
- Tables named: mart_dev.jobs_per_team
- Files: wrote references/mart_dev__jobs_per_team.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.jobs_per_team
- Files: wrote references/mart_dev__jobs_per_team.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.jobs_per_region")`
- Tables named: mart_dev.jobs_per_region
- Files: created tables/mart_dev__jobs_per_region/ (mart_dev__jobs_per_region.ipynb, lineage/); created references/mart_dev__jobs_per_region.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.jobs_per_region")`
- Tables named: mart_dev.jobs_per_region
- Files: wrote references/mart_dev__jobs_per_region.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.jobs_per_region
- Files: wrote references/mart_dev__jobs_per_region.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.failed_runs")`
- Tables named: mart_dev.failed_runs
- Files: created tables/mart_dev__failed_runs/ (mart_dev__failed_runs.ipynb, lineage/); created references/mart_dev__failed_runs.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.failed_runs")`
- Tables named: mart_dev.failed_runs
- Files: wrote references/mart_dev__failed_runs.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.failed_runs
- Files: wrote references/mart_dev__failed_runs.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.run_minutes")`
- Tables named: mart_dev.run_minutes
- Files: created tables/mart_dev__run_minutes/ (mart_dev__run_minutes.ipynb, lineage/); created references/mart_dev__run_minutes.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.run_minutes")`
- Tables named: mart_dev.run_minutes
- Files: wrote references/mart_dev__run_minutes.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.run_minutes
- Files: wrote references/mart_dev__run_minutes.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.day_report")`
- Tables named: mart_dev.day_report
- Files: created tables/mart_dev__day_report/ (mart_dev__day_report.ipynb, lineage/); created references/mart_dev__day_report.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.day_report")`
- Tables named: mart_dev.day_report
- Files: wrote references/mart_dev__day_report.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.day_report
- Files: wrote references/mart_dev__day_report.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.period_runs")`
- Tables named: mart_dev.period_runs
- Files: created tables/mart_dev__period_runs/ (mart_dev__period_runs.ipynb, lineage/); created references/mart_dev__period_runs.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.period_runs")`
- Tables named: mart_dev.period_runs
- Files: wrote references/mart_dev__period_runs.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.period_runs
- Files: wrote references/mart_dev__period_runs.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.new_table("mart_dev.busy_jobs")`
- Tables named: mart_dev.busy_jobs
- Files: created tables/mart_dev__busy_jobs/ (mart_dev__busy_jobs.ipynb, lineage/); created references/mart_dev__busy_jobs.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.reference_from_logic("mart_dev.busy_jobs")`
- Tables named: mart_dev.busy_jobs
- Files: wrote references/mart_dev__busy_jobs.py from its logic
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.busy_jobs
- Files: wrote references/mart_dev__busy_jobs.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.convert("daily_failures", ...)`
- Tables named: mart_dev.daily_failures
- Files: converted 1 script into 1 Saved table; wrote admin/workflows/convert/daily_failures/
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.daily_failures
- Files: wrote references/mart_dev__daily_failures.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.compare_batch("daily_failures")`
- Tables named: mart_dev.daily_failures
- Files: wrote tables/mart_dev__daily_failures/conversion/compare.md; moved admin/workflows/convert/daily_failures/ to admin/workflows/convert/finished/daily_failures/
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.convert("team_day", ...)`
- Tables named: mart_dev.stg_runs_ops_reports, mart_dev.stg_jobs_ops_reports, mart_dev.stg_alerts_ops_reports, mart_dev.stg_events_ops_reports, mart_dev.stg_run_jobs_ops_reports, mart_dev.stg_run_alerts_ops_reports, mart_dev.team_day_ops_reports
- Files: converted 1 script into 7 Saved tables; wrote admin/workflows/convert/team_day/
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.write_decisions(...)`
- Tables named: mart_dev.stg_runs_ops_reports, mart_dev.stg_jobs_ops_reports, mart_dev.stg_alerts_ops_reports, mart_dev.stg_events_ops_reports, mart_dev.stg_run_jobs_ops_reports, mart_dev.stg_run_alerts_ops_reports, mart_dev.team_day_ops_reports
- Files: wrote references/mart_dev__stg_runs_ops_reports.py; wrote references/mart_dev__stg_jobs_ops_reports.py; wrote references/mart_dev__stg_alerts_ops_reports.py; wrote references/mart_dev__stg_events_ops_reports.py; wrote references/mart_dev__stg_run_jobs_ops_reports.py; wrote references/mart_dev__stg_run_alerts_ops_reports.py; wrote references/mart_dev__team_day_ops_reports.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-24 07:00:00, Project action

- Call: `project.compare_batch("team_day")`
- Tables named: mart_dev.stg_jobs_ops_reports, mart_dev.stg_runs_ops_reports
- Files: wrote tables/mart_dev__stg_jobs_ops_reports/conversion/compare.md; wrote tables/mart_dev__stg_runs_ops_reports/conversion/compare.md
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Unchecked statement

- Call: `unchecked_hive("INSERT OVERWRITE TABLE mart_dev.stg_run_jobs_ops_reports SELECT s" ...)`
- Tables named: mart_dev.stg_run_jobs_ops_reports, mart_dev.stg_runs_ops_reports, mart_dev.stg_jobs_ops_reports
- Script: a notebook, at commit nogit
- Result: worked

```sql
INSERT OVERWRITE TABLE mart_dev.stg_run_jobs_ops_reports SELECT stg_runs.run_id, stg_runs.job_id, stg_jobs.team, stg_runs.duration_mins FROM mart_dev.stg_runs_ops_reports JOIN mart_dev.stg_jobs_ops_reports ON stg_runs.job_id = stg_jobs.job_id
```

## 2026-09-25 07:00:00, Unchecked statement

- Call: `unchecked_hive("INSERT OVERWRITE TABLE mart_dev.stg_run_alerts_ops_reports SELECT" ...)`
- Tables named: mart_dev.stg_run_alerts_ops_reports, mart_dev.stg_run_jobs_ops_reports, mart_dev.stg_alerts_ops_reports
- Script: a notebook, at commit nogit
- Result: worked

```sql
INSERT OVERWRITE TABLE mart_dev.stg_run_alerts_ops_reports SELECT stg_run_jobs.run_id, stg_run_jobs.job_id, stg_run_jobs.team, stg_run_jobs.duration_mins, COALESCE(stg_alerts.alerts, 0) AS alerts FROM mart_dev.stg_run_jobs_ops_reports LEFT JOIN mart_dev.stg_alerts_ops_reports ON stg_run_jobs.run_id = stg_alerts.run_id
```

## 2026-09-25 07:00:00, Unchecked statement

- Call: `unchecked_hive("INSERT OVERWRITE TABLE mart_dev.team_day_ops_reports SELECT stg_r" ...)`
- Tables named: mart_dev.team_day_ops_reports, mart_dev.stg_run_alerts_ops_reports, mart_dev.stg_events_ops_reports
- Script: a notebook, at commit nogit
- Result: worked

```sql
INSERT OVERWRITE TABLE mart_dev.team_day_ops_reports SELECT stg_run_alerts.team, COUNT(*) AS runs, SUM(stg_run_alerts.duration_mins) AS minutes, SUM(stg_run_alerts.alerts) AS alerts, SUM(stg_events.events) AS events FROM mart_dev.stg_run_alerts_ops_reports LEFT JOIN mart_dev.stg_events_ops_reports ON stg_run_alerts.job_id = stg_events.job_id GROUP BY stg_run_alerts.team
```

## 2026-09-25 07:00:00, Project action

- Call: `project.promote("mart_dev.jobs_per_team")`
- Tables named: mart.jobs_per_team
- Files: wrote tables/mart__jobs_per_team/ and references/mart__jobs_per_team.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Project action

- Call: `project.remove_table("mart_dev.jobs_per_region")`
- Tables named: mart_dev.jobs_per_region
- Files: moved tables/mart_dev__jobs_per_region/ to admin/removed/20260925-070000-mart_dev__jobs_per_region/
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Project action

- Call: `project.remove_reference("mart_dev.jobs_per_region")`
- Tables named: mart_dev.jobs_per_region
- Files: moved references/mart_dev__jobs_per_region.py to admin/removed/20260925-070000-mart_dev__jobs_per_region.py; wrote references/mart_dev.py
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Project action

- Call: `project.new_scheduled_run("daily_runs")`
- Files: created scheduled_runs/daily_runs/ (daily_runs.ipynb)
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Project action

- Call: `project.new_scheduled_run("alerts_daily")`
- Files: created scheduled_runs/alerts_daily/ (alerts_daily.ipynb)
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Project action

- Call: `project.new_scheduled_run("period_close")`
- Files: created scheduled_runs/period_close/ (period_close.ipynb)
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Project action

- Call: `project.new_scheduled_run("day_report")`
- Files: created scheduled_runs/day_report/ (day_report.ipynb)
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Project action

- Call: `project.new_scheduled_run("team_costs")`
- Files: created scheduled_runs/team_costs/ (team_costs.ipynb)
- Script: a notebook, at commit nogit
- Result: worked

## 2026-09-25 07:00:00, Unchecked statement

- Call: `unchecked_hive("ANALYZE TABLE mart_dev.day_report COMPUTE STATISTICS")`
- Tables named: mart_dev.day_report
- Script: a notebook, at commit nogit
- Result: worked

```sql
ANALYZE TABLE mart_dev.day_report COMPUTE STATISTICS
```

## 2026-09-25 07:00:00, Unchecked statement

- Call: `unchecked_hive("INSERT OVERWRITE TABLE mart_dev.stg_run_jobs_ops_reports SELECT s" ...)`
- Tables named: mart_dev.stg_run_jobs_ops_reports, mart_dev.stg_runs_ops_reports, mart_dev.stg_jobs_ops_reports
- Script: a notebook, at commit nogit
- Result: worked

```sql
INSERT OVERWRITE TABLE mart_dev.stg_run_jobs_ops_reports SELECT stg_runs.run_id, stg_runs.job_id, stg_jobs.team, stg_runs.duration_mins FROM mart_dev.stg_runs_ops_reports JOIN mart_dev.stg_jobs_ops_reports ON stg_runs.job_id = stg_jobs.job_id
```

## 2026-09-25 07:00:00, Unchecked statement

- Call: `unchecked_hive("INSERT OVERWRITE TABLE mart_dev.stg_run_alerts_ops_reports SELECT" ...)`
- Tables named: mart_dev.stg_run_alerts_ops_reports, mart_dev.stg_run_jobs_ops_reports, mart_dev.stg_alerts_ops_reports
- Script: a notebook, at commit nogit
- Result: worked

```sql
INSERT OVERWRITE TABLE mart_dev.stg_run_alerts_ops_reports SELECT stg_run_jobs.run_id, stg_run_jobs.job_id, stg_run_jobs.team, stg_run_jobs.duration_mins, COALESCE(stg_alerts.alerts, 0) AS alerts FROM mart_dev.stg_run_jobs_ops_reports LEFT JOIN mart_dev.stg_alerts_ops_reports ON stg_run_jobs.run_id = stg_alerts.run_id
```

## 2026-09-25 07:00:00, Unchecked statement

- Call: `unchecked_hive("INSERT OVERWRITE TABLE mart_dev.team_day_ops_reports SELECT stg_r" ...)`
- Tables named: mart_dev.team_day_ops_reports, mart_dev.stg_run_alerts_ops_reports, mart_dev.stg_events_ops_reports
- Script: a notebook, at commit nogit
- Result: worked

```sql
INSERT OVERWRITE TABLE mart_dev.team_day_ops_reports SELECT stg_run_alerts.team, COUNT(*) AS runs, SUM(stg_run_alerts.duration_mins) AS minutes, SUM(stg_run_alerts.alerts) AS alerts, SUM(stg_events.events) AS events FROM mart_dev.stg_run_alerts_ops_reports LEFT JOIN mart_dev.stg_events_ops_reports ON stg_run_alerts.job_id = stg_events.job_id GROUP BY stg_run_alerts.team
```
