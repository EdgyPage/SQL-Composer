CREATE TABLE ops_reports.stg_events AS
SELECT job_events.job_id, COUNT(*) AS events
FROM ops.job_events
WHERE job_events.dt = '2026-09-24'
GROUP BY job_events.job_id;
