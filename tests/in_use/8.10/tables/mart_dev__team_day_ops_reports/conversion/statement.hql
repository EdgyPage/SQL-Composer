INSERT OVERWRITE TABLE ops_reports.team_day
SELECT stg_run_alerts.team, COUNT(*) AS runs, SUM(stg_run_alerts.duration_mins) AS minutes,
       SUM(stg_run_alerts.alerts) AS alerts, SUM(stg_events.events) AS events
FROM ops_reports.stg_run_alerts
LEFT JOIN ops_reports.stg_events ON stg_run_alerts.job_id = stg_events.job_id
GROUP BY stg_run_alerts.team;
