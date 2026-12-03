INSERT OVERWRITE TABLE reports.priority_staging
SELECT c.job_id, c.priority, c.version_n FROM reports.priority_changes c WHERE c.dt = '2026-09-24';
DROP VIEW IF EXISTS reports.priority_snapshot;
CREATE VIEW reports.priority_snapshot AS
SELECT u.job_id, MAX(u.version_n) AS version_n FROM (
  SELECT s.job_id, s.version_n FROM reports.priority_staging s
  UNION ALL
  SELECT h.job_id, h.version_n FROM reports.priority_history h WHERE h.dt = '2026-09-24') u
GROUP BY u.job_id;
INSERT OVERWRITE TABLE reports.priority_history PARTITION (dt = '2026-09-24')
SELECT u.job_id, u.priority, u.version_n FROM (
  SELECT s.job_id, s.priority, s.version_n FROM reports.priority_staging s
  UNION ALL
  SELECT h.job_id, h.priority, h.version_n FROM reports.priority_history h
  WHERE h.dt = '2026-09-24') u
JOIN reports.priority_snapshot n ON u.job_id = n.job_id AND u.version_n = n.version_n;
INSERT OVERWRITE TABLE reports.priority_staging
SELECT h.job_id, h.priority, h.version_n FROM reports.priority_history h WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS reports.priority_snapshot;
CREATE VIEW reports.priority_snapshot AS
SELECT h.job_id, MAX(h.version_n) AS version_n FROM reports.priority_history h
GROUP BY h.job_id;
