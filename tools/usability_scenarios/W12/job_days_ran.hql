CREATE TABLE IF NOT EXISTS reports.job_days (job_id BIGINT, team STRING)
PARTITIONED BY (dt STRING);
INSERT INTO TABLE reports.job_days PARTITION (dt = '2026-07-14')
SELECT j.job_id, j.team FROM ops.jobs j WHERE j.job_id = 1;
SET hive.exec.dynamic.partition.mode=nonstrict;
INSERT INTO TABLE reports.job_days PARTITION (dt)
SELECT DISTINCT e.job_id, o.team, e.dt
FROM ops.job_events e JOIN ops.job_owners o ON o.job_id = e.job_id AND o.dt = e.dt
WHERE e.dt BETWEEN '2026-09-20' AND '2026-09-23';
