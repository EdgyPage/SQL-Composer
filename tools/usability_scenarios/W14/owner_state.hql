INSERT INTO TABLE reports.owner_staging
SELECT c.job_id, c.owner, c.version_n FROM reports.owner_changes c WHERE c.dt = '2026-09-24';
DROP VIEW IF EXISTS reports.owner_snapshot;
CREATE VIEW reports.owner_snapshot AS
SELECT u.job_id, u.owner, u.version_n,
  ROW_NUMBER() OVER (PARTITION BY u.job_id ORDER BY u.version_n DESC) AS rn
FROM (
  SELECT s.job_id, s.owner, s.version_n FROM reports.owner_staging s
  UNION ALL
  SELECT h.job_id, h.owner, h.version_n FROM reports.owner_history h
  WHERE h.dt = '2026-09-24') u;
INSERT OVERWRITE TABLE reports.owner_history PARTITION (dt = '2026-09-24')
SELECT n.job_id, n.owner, n.version_n FROM reports.owner_snapshot n WHERE n.rn = 1;
INSERT OVERWRITE TABLE reports.owner_staging
SELECT h.job_id, h.owner, h.version_n FROM reports.owner_history h WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS reports.owner_snapshot;
CREATE VIEW reports.owner_snapshot AS
SELECT h.job_id, h.owner, h.version_n, 1 AS rn FROM reports.owner_history h
WHERE h.dt = '2026-09-24';
