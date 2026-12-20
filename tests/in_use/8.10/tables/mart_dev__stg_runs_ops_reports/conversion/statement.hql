CREATE TABLE ops_reports.stg_runs AS
SELECT job_runs.run_id, job_runs.job_id, job_runs.status, job_runs.duration_mins
FROM ops.job_runs
WHERE job_runs.dt = '2026-09-24';
