CREATE TABLE ops_reports.stg_run_alerts AS
SELECT stg_run_jobs.run_id, stg_run_jobs.job_id, stg_run_jobs.team,
       stg_run_jobs.duration_mins, COALESCE(stg_alerts.alerts, 0) AS alerts
FROM ops_reports.stg_run_jobs
LEFT JOIN ops_reports.stg_alerts ON stg_run_jobs.run_id = stg_alerts.run_id;
