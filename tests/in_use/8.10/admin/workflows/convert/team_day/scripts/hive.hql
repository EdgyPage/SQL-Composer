-- The team day report, as the reporting team wrote it
CREATE TABLE ops_reports.stg_runs AS
SELECT job_runs.run_id, job_runs.job_id, job_runs.status, job_runs.duration_mins
FROM ops.job_runs
WHERE job_runs.dt = '2026-09-24';

CREATE TABLE ops_reports.stg_jobs AS
SELECT jobs.job_id, jobs.team
FROM ops.jobs;

CREATE TABLE ops_reports.stg_alerts AS
SELECT run_alerts.run_id, COUNT(*) AS alerts
FROM ops.run_alerts
WHERE run_alerts.dt = '2026-09-24'
GROUP BY run_alerts.run_id;

CREATE TABLE ops_reports.stg_events AS
SELECT job_events.job_id, COUNT(*) AS events
FROM ops.job_events
WHERE job_events.dt = '2026-09-24'
GROUP BY job_events.job_id;

CREATE TABLE ops_reports.stg_run_jobs AS
SELECT stg_runs.run_id, stg_runs.job_id, stg_jobs.team, stg_runs.duration_mins
FROM ops_reports.stg_runs
JOIN ops_reports.stg_jobs ON stg_runs.job_id = stg_jobs.job_id;

CREATE TABLE ops_reports.stg_run_alerts AS
SELECT stg_run_jobs.run_id, stg_run_jobs.job_id, stg_run_jobs.team,
       stg_run_jobs.duration_mins, COALESCE(stg_alerts.alerts, 0) AS alerts
FROM ops_reports.stg_run_jobs
LEFT JOIN ops_reports.stg_alerts ON stg_run_jobs.run_id = stg_alerts.run_id;

INSERT OVERWRITE TABLE ops_reports.team_day
SELECT stg_run_alerts.team, COUNT(*) AS runs, SUM(stg_run_alerts.duration_mins) AS minutes,
       SUM(stg_run_alerts.alerts) AS alerts, SUM(stg_events.events) AS events
FROM ops_reports.stg_run_alerts
LEFT JOIN ops_reports.stg_events ON stg_run_alerts.job_id = stg_events.job_id
GROUP BY stg_run_alerts.team;
