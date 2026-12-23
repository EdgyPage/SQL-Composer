# A reliable latest Partition and today

Research for Toolbox 9 ticket 03, 2026-12-19. No decision: ticket 06 decides. Every snippet
below was run, with its tests, on the dev `.venv` (Python 3.13.16, Windows 11, tzdata 2026.5);
nothing was run on a real Hive, so each Hive claim is what Hive's docs or source say.

## Sources

- **[S1]** Python docs, `zoneinfo`: https://docs.python.org/3/library/zoneinfo.html
- **[S2]** PyPI, `tzdata`: https://pypi.org/project/tzdata/
- **[S3]** Hive wiki, LanguageManual DDL, "Show Partitions":
  https://cwiki.apache.org/confluence/display/Hive/LanguageManual+DDL
- **[S4]** Hive source, `common/src/java/org/apache/hadoop/hive/conf/HiveConf.java` at tag
  `rel/release-3.1.3`, L2131-2134 (`hive.optimize.metadataonly`) and L2732-2735
  (`hive.compute.query.using.stats`):
  https://github.com/apache/hive/blob/rel/release-3.1.3/common/src/java/org/apache/hadoop/hive/conf/HiveConf.java
- **[S5]** Python docs, `datetime.date.fromisoformat` (accepts `YYYYMMDD` since 3.11):
  https://docs.python.org/3/library/datetime.html#datetime.date.fromisoformat
- **[R1]** This repo: `sqlglot_composer/run_values.py` (`latest_partition`, `_listed_value`),
  `sqlglot_composer/conditions.py` (`today`, `utc_now`), `requirements.txt`.
- **[R2]** The installed packages' own metadata: `pandas-3.0.6.dist-info/METADATA`,
  `tzdata-2026.5.dist-info/WHEEL` and `tzdata/__init__.py` in the dev `.venv`.

## Findings in brief

1. **tzdata is needed on Windows, and it is already paid for.** Windows has no IANA database,
   so `zoneinfo` there finds a zone only through the `tzdata` package [S1]; without it,
   `ZoneInfo("America/Chicago")` raises `ZoneInfoNotFoundError` and `available_timezones()` is
   empty (tried, by hiding `tzdata`). But pandas 3.0.6 already requires it on Windows,
   `Requires-Dist: tzdata; sys_platform == "win32"` [R2], and `requirements.txt` already pins
   `tzdata==2026.5` unconditionally under "what pandas needs in turn" [R1]. A 9 that uses
   `zoneinfo` adds no package, no pin and no registry entry (`zoneinfo` is standard library,
   which `tools/toolbox_registry.py` lets every file import).
2. **Its cost**: data only, no code that reaches anything: `tzdata/__init__.py` is two version
   strings [R2], the zone files are read from the package itself. Pure wheel, tagged
   `py2.py3-none-any`, `Root-Is-Purelib: true` [S2, R2]; 348 kB wheel, about 1.6 MB and 646
   zone files installed; Apache-2.0 [S2]. The only running cost is the pin's age: tzdata
   ships several times a year (2026.5 on 2026-10-03, 2026.6 on 2026-10-28 [S2]), and a pin
   misses a rule change a government makes after it. The US, India and the EU zones a user
   names are stable; bumping the pin is the existing dependency chore, nothing new.
3. **Linux** prefers the system's `/usr/share/zoneinfo` and falls back to `tzdata` only when a
   zone is missing there [S1]. The pin installs `tzdata` on Linux too, so a container without
   system zone data still works. `PYTHONTZPATH=""` makes every machine read `tzdata` alone,
   for identical answers [S1]; not needed for a day's date.
4. **The Toolbox's `today(utc_offset_hours=...)` is wrong for an hour a day for half the
   year** in a zone with daylight saving: a fixed `-6` for Chicago says 23:30 the day before
   at 00:30 CDT all summer. A named zone (Q7) fixes it.
5. **`latest_partition` holds up** for a date `yyyy-MM-dd` column, a `DATE` column and
   `yyyyMMdd`, but gives `yyyyMMdd` as an `int` (20261219), not a date, so the loop needs one
   conversion step, `as_day` below. SHOW PARTITIONS is the right read; `MAX(dt)` is not.

## The latest Partition

### What Hive gives

- `SHOW PARTITIONS t` lists from the metastore; "Partitions are listed in alphabetical
  order" [S3]. A partial spec, `SHOW PARTITIONS t PARTITION (region='us')`, filters it [S3].
  `WHERE` / `ORDER BY` / `LIMIT` on it arrive only in Hive 4.0.0 (HIVE-22458) [S3], so on
  Hive 3 the whole list comes back and the newest is picked in Python.
- Alphabetical is chronological only for zero-padded forms (`yyyy-MM-dd`, `yyyyMMdd`). An
  unpadded `2026-9-5` sorts after `2026-10-01`. The Toolbox already avoids trusting the order:
  it parses each value and takes `max` [R1].
- The metastore lists a Partition with no rows in it, and doesn't list files put on HDFS by
  hand until `MSCK REPAIR TABLE` [S3]. For a table the Toolbox writes, both hold; for an
  upstream table, "latest Partition" means "latest the metastore knows".
- `SELECT MAX(dt) FROM t` reads data on Hive 3 by default: answering it from metadata needs
  `hive.optimize.metadataonly`, default `false`, which its own description says "can produce
  incorrect results" on empty tables [S4]. `hive.compute.query.using.stats` (default `true`)
  answers only "a few queries like count(1)" from statistics [S4], and only when they are
  current. So `MAX(dt)`, by default, runs as a query over the table's Partitions where SHOW
  PARTITIONS costs one metastore call. The one thing `MAX(dt)` gives that SHOW PARTITIONS
  doesn't is "latest Partition that has rows".

### What the Toolbox does now [R1]

`latest_partition(column, query)` sends `SHOW PARTITIONS <table>`, splits each line on `/`
(so a `dt=.../hour=...` table works), keeps the named column's values, undoes `%XX` escapes,
skips `__HIVE_DEFAULT_PARTITION__`, and reads each value as a `date` (`\d{4}-\d{2}-\d{2}`), an
`int` (digits) or text. All one type: `max`; mixed: `max` of the text. No Partition: refuses
with a fix. It refuses a column that isn't a partition column before sending anything.

How each form fares:

| Partition column | SHOW PARTITIONS lists | `latest_partition` gives | For the loop |
| --- | --- | --- | --- |
| `DATE` | `dt=2026-12-19` | `date(2026, 12, 19)` | ready |
| `STRING` `yyyy-MM-dd` | `dt=2026-12-19` | `date(2026, 12, 19)` | ready |
| `STRING`/`INT` `yyyyMMdd` | `dt=20261219` | `20261219` (`int`) | `as_day` |
| unpadded or other text | `dt=2026-9-5` | text, latest by text order | out of scope (Q6: "I don't want to think too hard") |
| empty table | nothing | refuses `ValueError` | the Seed's start day (Q8) |

A gap worth a test: a table of mixed `2026-12-19` and `20261219` values gives the larger
text, which is a `yyyyMMdd` value whatever the dates; unlikely, and `as_day` reads either.

## Today in a named timezone

### Snippet

```python
import datetime
import zoneinfo


def today_in(zone: str, now: datetime.datetime | None = None) -> datetime.date:
    """Today's date where `zone` is, such as "America/Chicago": the instant now, in UTC,
    seen on that zone's clock. A date the scheduler passes in wins over this."""
    try:
        where = zoneinfo.ZoneInfo(zone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(f"{zone!r} isn't a timezone name, such as 'America/Chicago'.") from error
    instant = now if now is not None else utc_now()    # the Toolbox's own, which tests fix
    if instant.tzinfo is None:
        raise ValueError("now must carry its timezone, such as datetime.timezone.utc.")
    return instant.astimezone(where).date()
```

Why it is safe on the change days: it only goes from an instant to a wall clock
(`astimezone`), which is always one answer. Ambiguity (`fold`) and the skipped hour exist only
going the other way, from a wall clock to an instant [S1], which the loop never does. Every
day the loop works with after this is a `datetime.date`, which has no zone, so adding
`timedelta(days=1)` never meets daylight saving. `ZoneInfo("../etc/passwd")` and other path
tricks raise `ValueError`, caught above.

### Tests that would hold it

Each builds the instant from a wall clock in the zone, then checks the date:

- Chicago, 2026-03-08 (CST to CDT at 02:00) and 2026-11-01 (CDT to CST at 02:00): 00:30 and
  23:30 on each change day, and 23:30 the day before and 00:30 the day after, all give the
  wall clock's date (8 cases).
- 01:30 on 2026-11-01, the repeated hour, with `fold=0` and `fold=1`: both 2026-11-01.
- A zone that changes at midnight: America/Santiago goes back at 24:00 on 2026-04-04, so
  23:00-23:59 of 04-04 happens twice; 02:30 UTC on 04-05 gives 04-04, 04:30 UTC gives 04-05.
- Half-hour and far-east offsets: 18:45 UTC on 12-19 is 12-20 in Asia/Kolkata; 10:00 UTC on
  12-19 is 12-20 in Pacific/Kiritimati (+14).
- Against the fixed offset: 05:30 UTC on 2026-07-02 is 00:30 CDT on 07-02; `today_in` says
  07-02, a fixed `-6` says 07-01.
- Refusals: a misspelt name (`"America/Chicag"`), a path (`"../etc/passwd"`), a naive `now`.
- Offline data present: `"America/Chicago" in zoneinfo.available_timezones()`. A test that
  hides `tzdata` (`sys.modules["tzdata"] = None` in a subprocess, Windows only) would show the
  refusal message a user without it sees; worth it only if 9 wants to name the fix.

These run under the suite's network trap: nothing here looks anything up.

## The days between

### Snippets

```python
import datetime
import re


def as_day(value: object) -> datetime.date:
    """A Partition's value, or a day the scheduler passed, as a date: a date, a datetime,
    '2026-12-19', '20261219' or 20261219."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}|\d{8}", text):
            return datetime.date.fromisoformat(text)   # both forms, since Python 3.11 [S5]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}[ T].*", text):
            return datetime.date.fromisoformat(text[:10])
    raise ValueError(f"{value!r} isn't a day, such as '2026-12-19' or 20261219.")


def days_to_run(latest: datetime.date | None, today: datetime.date, *,
                start: datetime.date | None = None,
                through_today: bool = True) -> list[datetime.date]:
    """Each day from the day after `latest` to `today` (or yesterday), oldest first.
    No Partition yet: from `start`, a Seed's early day, or refused. A latest Partition on or
    after the last day: no day to run."""
    last = today if through_today else today - datetime.timedelta(days=1)
    if latest is None:
        if start is None:
            raise ValueError("The table holds no Partition yet: give a start day.")
        first = start
    else:
        first = latest + datetime.timedelta(days=1)
    return [first + datetime.timedelta(days=n) for n in range((last - first).days + 1)]
```

Put together, the loop's head is three lines:

```python
today = as_day(run_date) if run_date else today_in("America/Chicago")   # Q7
latest = as_day(latest_partition(job_runs.dt, query))                   # refuses when empty
for day in days_to_run(latest, today):
    ...
```

(An empty table: catch the refusal, or let `latest_partition` give `None` in 9, and pass
`start=`, which makes a Seed the same loop from an early day, Q8.)

Open for ticket 06, not settled here: whether the last day is today or yesterday
(`through_today`). A daily table's Partition for today is usually still filling; Q6's words
say "to today". A latest Partition in the future gives no day, silently: 06 may want a warning.

### Tests that would hold them

- `as_day` reads `date(2026, 12, 19)`, `datetime(2026, 12, 19, 6)`, `"2026-12-19"`,
  `"20261219"`, `20261219`, `" 2026-12-19 "` and `"2026-12-19 00:00:00"` as 2026-12-19; it
  refuses `"2026-13-01"`, `"2026121"`, `"12/19/2026"`, `True`, `None`, `2026.5` and
  `"__HIVE_DEFAULT_PARTITION__"`.
- `days_to_run(12-16, 12-19)` is 12-17, 12-18, 12-19; with `through_today=False`, 12-17 and
  12-18; latest today, `[]`; latest in the future, `[]`; no Partition with `start=12-18`,
  12-18 and 12-19; no Partition and no start refuses; 2023-12-31 to 2024-12-31 is 366 days.

All 29 of these tests passed (pytest, the dev interpreter, scratch files outside the repo).
They would sit in a new `tests/test_run_values.py` section or wherever 06 places the helpers;
`utc_now` is already the seam the suite fixes, so `today_in` needs no new seam.
