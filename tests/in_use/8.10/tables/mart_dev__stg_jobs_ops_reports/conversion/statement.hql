CREATE TABLE ops_reports.stg_jobs AS
SELECT jobs.job_id, jobs.team
FROM ops.jobs;
