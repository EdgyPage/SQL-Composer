CREATE TABLE ops_reports.stg_run_jobs AS
SELECT stg_runs.run_id, stg_runs.job_id, stg_jobs.team, stg_runs.duration_mins
FROM ops_reports.stg_runs
JOIN ops_reports.stg_jobs ON stg_runs.job_id = stg_jobs.job_id;
