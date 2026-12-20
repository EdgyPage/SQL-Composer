# A reliable latest Partition and today

Type: research
Status: resolved
Blocked by: -
Findings: branch `research/toolbox-9-03`, `.scratch/toolbox-9/research/03-latest-partition-and-today.md`

## Question

The catch-up loop (Q6) runs a table's write once per day from the day after its latest
Partition to today. Find, with a tested snippet for each:

- **The latest Partition** of a Hive table, as reliably as Hive allows: `SHOW PARTITIONS` and
  its order, `MAX(<partition column>)` and its cost, a partition column that is a date, a
  string `yyyy-MM-dd`, or `yyyyMMdd`, and an empty table. How the Toolbox already reads
  Partitions (`latest_partition` and its kin) and whether it holds up.
- **Today** in a named timezone (Q7), offline, on Windows and Linux: `zoneinfo` needs the
  `tzdata` package on Windows; is it pure Python, offline, and what does a pin in
  `requirements.txt` cost? Daylight-saving edges: a run at 00:30 and 23:30 local on the
  change days.
- **The days between**, as Python dates, inclusive or not, when the latest Partition is today,
  in the future, or missing.

A snippet each, with tests the repo's suite could hold. No decision: ticket 06 decides.

## Answer

Researched 2026-12-19 (a subagent; 29 tests of its snippets passed on dev's interpreter,
outside the repo).

- **Today in a named zone needs `tzdata` on Windows, and it is pinned already**
  (`tzdata==2026.5`, which pandas needs there): no new package, only the pin kept current.
  Today's `today(utc_offset_hours=-6)` is a day off from 00:00 to 00:59 all summer in Chicago;
  `today_in(zone)`, the UTC instant read on the zone's clock, has one answer always.
- **The latest Partition**: `SHOW PARTITIONS`, one metastore call (alphabetical on Hive 3, no
  WHERE or LIMIT before Hive 4); `MAX(dt)` reads the data. The existing `latest_partition` holds
  for DATE and `yyyy-MM-dd`, and gives an int for `yyyyMMdd`.
- **Snippets**: `today_in(zone, now=None)`, `as_day(value)` (date, datetime, `'2026-12-19'`,
  `'20261219'`, `20261219`), and `days_to_run(latest, today, *, start=None,
  through_today=True)`: the days after `latest` through today; no Partition falls back to
  `start` (a Seed's early day) or refuses; a latest Partition today or later gives none.
- Left for ticket 06: does the loop end today or yesterday, and does a future Partition warn.
