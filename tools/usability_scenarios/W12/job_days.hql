SET hive.exec.parallel=true;
DROP TABLE IF EXISTS ops_reports.recent_events;
CREATE TEMPORARY TABLE ops_reports.recent_events AS
SELECT e.job_id, e.dt FROM ops.job_events e
WHERE e.dt BETWEEN '2026-09-22' AND '2026-09-24';
DROP TABLE IF EXISTS ops_reports.owners_then;
CREATE TEMPORARY TABLE ops_reports.owners_then AS
SELECT o.job_id, o.team, o.dt FROM ops.job_owners o
WHERE o.dt BETWEEN '2026-09-22' AND '2026-09-24';
SELECT r.job_id, w.team, r.dt
FROM ops_reports.recent_events r
JOIN ops_reports.owners_then w ON w.job_id = r.job_id AND w.dt = r.dt;
DROP TABLE ops_reports.recent_events;
DROP TABLE ops_reports.owners_then;
