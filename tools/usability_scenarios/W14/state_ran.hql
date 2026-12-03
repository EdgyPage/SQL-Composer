CREATE TABLE IF NOT EXISTS reports.owner_changes (job_id BIGINT, owner STRING, version_n BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS reports.owner_history (job_id BIGINT, owner STRING, version_n BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS reports.owner_staging (job_id BIGINT, owner STRING, version_n BIGINT);
INSERT INTO TABLE reports.owner_history PARTITION (dt = '2026-09-23')
SELECT j.job_id, 'ann', 1 FROM ops.jobs j WHERE j.job_id = 1;
INSERT INTO TABLE reports.owner_history PARTITION (dt = '2026-09-24')
SELECT j.job_id, 'bo', 5 FROM ops.jobs j WHERE j.job_id = 2;
INSERT INTO TABLE reports.owner_changes PARTITION (dt = '2026-09-24')
SELECT j.job_id, 'cy', 2 FROM ops.jobs j WHERE j.job_id = 1 UNION ALL SELECT j.job_id, 'di', 4 FROM ops.jobs j WHERE j.job_id = 2;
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
CREATE TABLE IF NOT EXISTS reports.priority_changes (job_id BIGINT, priority STRING, version_n BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS reports.priority_history (job_id BIGINT, priority STRING, version_n BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE IF NOT EXISTS reports.priority_staging (job_id BIGINT, priority STRING, version_n BIGINT);
INSERT INTO TABLE reports.priority_history PARTITION (dt = '2026-09-23')
SELECT j.job_id, 'low', 1 FROM ops.jobs j WHERE j.job_id = 1;
INSERT INTO TABLE reports.priority_history PARTITION (dt = '2026-09-24')
SELECT j.job_id, 'high', 5 FROM ops.jobs j WHERE j.job_id = 2;
INSERT INTO TABLE reports.priority_changes PARTITION (dt = '2026-09-24')
SELECT j.job_id, 'mid', 2 FROM ops.jobs j WHERE j.job_id = 1 UNION ALL SELECT j.job_id, 'low', 4 FROM ops.jobs j WHERE j.job_id = 2;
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
