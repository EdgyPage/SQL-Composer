-- Failed runs per day, as the ops team wrote it
INSERT OVERWRITE TABLE ops_reports.daily_failures PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.run_id, r.duration_mins
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED'
