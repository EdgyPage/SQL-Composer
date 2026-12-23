# Lineage: mart_dev.job_events_checks

Made by `job_events_checks.lineage()`. Each Statement has a section: what it reads and writes, its Run values and the Session settings sent before it, its Hive, then where each of its columns comes from.

Written as two files side by side, named alike: an HTML page, which draws the lineage, and a Markdown twin, the same sections as text, with no drawing. On the page, click a box, or press Tab until it is outlined and press Enter, to light up every box that feeds it and every box it feeds, and to open a panel on the right: for a calculated column, the column first, then the section of the Statement that makes it; for a table's column, the section of each Statement that writes or reads it. Escape, or a click on empty space, closes it.

## write()

It writes the Saved table mart_dev.job_events_checks, replacing each partition its rows fill.

- Reads: ops.job_events
- Writes: mart_dev.job_events_checks
- Session settings dynamic_partitions, sent before it: SET hive.exec.dynamic.partition=true; SET hive.exec.dynamic.partition.mode=nonstrict

### Hive as submitted

```sql
INSERT OVERWRITE TABLE mart_dev.job_events_checks PARTITION(dt)
SELECT
  COUNT(*) AS row_count,
  job_events.dt
FROM ops.job_events AS job_events
WHERE
  job_events.dt = '2026-09-24'
GROUP BY
  job_events.dt
```

### Calculated columns

Every column that is calculated rather than copied, in the order it is calculated.

#### `row_count`

Calculated in **write()** as `count_rows()`, which is `COUNT(*)`.

```text
write().row_count = count_rows()
└─ (no columns: it counts rows)
```

Rows that count:

- WHERE in write(): `equals(job_events.dt, "2026-09-24")`, which is `job_events.dt = '2026-09-24'` (reads ops.job_events.dt)

One value for each different `job_events.dt`.

### Copied columns

- `dt` comes from ops.job_events.dt

### Keys

The columns that tell each step's rows apart, as the Toolbox works them out. A column in one is marked "in the Key" on its box in the drawing.

- write(): one row, so it needs no Key: GROUP_BY makes one row for each dt, with dt held to one value.
- mart_dev.job_events_checks' Key (dt) holds: each row written has its own.

## Each shape of `mart_dev.job_events_checks`

Each table it reads, each Derived table, each join and each stack, as the builder draws them, and below, the Hive of each. On the page, click a shape to see its Hive.

### Saved: `mart_dev.job_events_checks`

```sql
INSERT OVERWRITE TABLE mart_dev.job_events_checks PARTITION(dt)
SELECT
  COUNT(*) AS row_count,
  job_events.dt
FROM ops.job_events AS job_events
WHERE
  job_events.dt = '2026-09-24'
GROUP BY
  job_events.dt
```

### Table: `ops.job_events`

`ops.job_events`: a table it reads.

---

Made by job_events_checks.lineage() on 2026-09-25 06:00, from your scripts at commit nogit, with sqlglot Composer 8.13.
