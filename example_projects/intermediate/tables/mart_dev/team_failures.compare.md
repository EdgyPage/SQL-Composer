# mart_dev.team_failures against ops_reports.team_failures

Below, the Statement is mart_dev.team_failures' rows, and the original ops_reports.team_failures'.

<!-- admin/log.csv write 33 at 2026-09-25T06:00:00 -->

## dt = '2026-09-24'

Passed: compared on dt = '2026-09-24', the latest Partition both hold; 4 other Partitions both tables hold were not compared.
Compared at 2026-09-25 06:00:00.

The Statement and the original give the same rows where dt = '2026-09-24': 2 rows each.
mart_dev.team_failures: the key (team, dt) holds where team_failures.dt = '2026-09-24'.
