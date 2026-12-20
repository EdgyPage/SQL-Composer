# A reliable latest Partition and today

Type: research
Status: claimed
Blocked by: -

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
