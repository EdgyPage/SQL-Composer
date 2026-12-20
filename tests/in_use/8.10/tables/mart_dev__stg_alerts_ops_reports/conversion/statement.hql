CREATE TABLE ops_reports.stg_alerts AS
SELECT run_alerts.run_id, COUNT(*) AS alerts
FROM ops.run_alerts
WHERE run_alerts.dt = '2026-09-24'
GROUP BY run_alerts.run_id;
