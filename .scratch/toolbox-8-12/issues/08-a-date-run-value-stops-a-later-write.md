# A Run value's date, recorded by an earlier write, stops a later one

Type: task
Status: ready-for-agent
Blocked by: 07
Size: S

## Question

A user on 8.10 had a scheduled run stop at its third of nine statements, after the warehouse
had written the table, with `TypeError: Object of type date is not JSON serializable`. What
fixes it in the Toolbox, and what does the 8.12 Upgrade do about the workaround the user
put in their scheduled notebook? (Grilled 2026-12-19; the user: "All as you said".)

## Reported (anonymized)

The user's write-up, with every team, database, table and function name replaced.

**Context.** A Project on Hive, with a Scheduled run that refreshes
`dev_reports.daily_performance` each day. The run's build gives nine statements, the final
table and eight it reads, among them a staging table of events, `stg_events`, which reads a
three-day window of `event_d`. The user wanted no edit to `sqlglot_composer`, no change to
validated metrics, and no `START_FROM` to break the nine statements up.

**What failed.** The Build cell passed:

    built = project.build_run(statements, run_values={}, leave_out=[])

The Run cell failed:

    results = built.run(query, execute)

At step 3 of 9, `stg_events`, after the warehouse call:

    TypeError: Object of type date is not JSON serializable

    BuiltRun.run -> run_built -> _send_step -> run_execute
      -> record_run_values in sqlglot_composer/unchecked.py
      -> json.dumps(kept, indent=1, sort_keys=True)

The error comes after `execute(hive)`, so the table may already have changed: the failed step
wasn't rolled back.

**The user's diagnosis.** The Statement's `_run_values_given` held:

- `building_blocks.run_values.period_end`: `"'2026-12-19'"`, a str, which `json.dumps` takes;
- `sqlglot_composer.conditions.today`: `datetime.date(2026, 12, 19)`, which it doesn't.

It happened on every build and for three of the writes. The Hive held no `today()` or
`CURRENT_DATE`, so no expression of the user's was to blame. Making `period_end()` give a
quoted date's text, and a `run_values` override in the build, didn't help.

**The workaround the user ran.** The scheduled notebook's Run cell, replaced whole:

    # Run: temporarily serialize Python date/datetime values in run metadata.
    import datetime
    import json

    original_dumps = json.dumps

    def dumps_with_dates(obj, *args, **kwargs):
        def serialize(value):
            if isinstance(value, (datetime.date, datetime.datetime)):
                return value.isoformat()
            raise TypeError(
                f"Object of type {type(value).__name__} "
                "is not JSON serializable"
            )

        kwargs.setdefault("default", serialize)
        return original_dumps(obj, *args, **kwargs)

    try:
        json.dumps = dumps_with_dates
        results = built.run(query, execute)
    finally:
        json.dumps = original_dumps

The whole run then finished. The write-up notes that this patches `json.dumps` for the whole
process while the run lasts, and asks for a Toolbox fix that writes a date in the record,
keeps refusing any other type, and is tested by reading the record back.

**Its reproduction.**

    import json
    from sqlglot_composer import project

    s = project.load("dev_reports.stg_events").write()
    for name, value in s._run_values_given.items():
        print(name, repr(value), type(value).__name__)
        try:
            json.dumps(value)
            print("JSON: OK")
        except TypeError:
            print("JSON: FAILED")

Its section on the user's own date windows (a calendar window in place of the latest
partition, and an upstream read wider than three days) is about their SQL, not the Toolbox,
and is left out.

## What's wrong (found 2026-12-19, still so on dev at 8.12)

`record_run_values` ([unchecked.py](../../../sqlglot_composer/unchecked.py)) keeps each Run
value in the table's `conversion/run_values.json`, a date as `{"date": "2026-12-19"}` (8.10,
ticket 03). It merges with what an earlier write recorded:

    kept = {**run_values_written(folder), **values}

`run_values_written` reads the file back for a compare, so it turns each date back into a
`datetime.date`. A Run value an earlier write recorded and this write doesn't give over again,
such as `conditions.today` above, stays a `date` in `kept`, and `json.dumps` refuses it. The
first write of a table, and any write that gives every recorded value again, passes, which is
why the tests never met it. `today()` isn't to blame by itself: any date in the record does
it.

## Done when

- **The merge**: `record_run_values` merges with the record as the file keeps it, never as a
  compare reads it, so a date an earlier write recorded is written back as it was. A test
  writes a converted table twice, the first write giving a date Run value the second doesn't,
  and reads `run_values.json` back: both values there, each as given; and a compare after it
  fills from them.
- **A failure while recording never stops a write that happened** (Q2 b): any error writing
  `run_values.json` becomes a Warning naming the table and saying its compare may not fill
  this write's values; the run goes on to its next statement. A test makes the record fail
  (an unreadable file) and sees the Warning and the run finish.
- **The workaround marked** (Q3 c): `upgrades.to_8_12` marks, in a Project's
  `scheduled_runs/<name>/` notebooks, a code cell that sets `json.dumps = `, with
  `# UPGRADE 8.12:` saying it is no longer needed and the Run cell can go back to
  `results = built.run(query, execute)`, and lists it in `admin/upgrade_8.12.md`; it rewrites
  or moves nothing (CLAUDE.md, Drift). A test upgrades an 8.11 Project whose scheduled run has
  the workaround above and finds the mark, every file at its path.
- **The change note** (Q5): a "Fixed:" bullet under 8.12 in `CHANGES.md`: a scheduled run, or
  any write, stopped with *Object of type date is not JSON serializable* after writing a
  converted table whose earlier write recorded a date; the table had been written and the
  statements after it hadn't run, so check that table and run the rest; and a scheduled
  notebook that patched `json.dumps` to get past it can drop the patch.
- The Definition of done's checks: the whole suite at both sqlglots, snapshots written again,
  the code review, the beginner reader on the Warning and the Upgrade's mark.

## Files

- `sqlglot_composer/unchecked.py` (`record_run_values`), `sqlglot_composer/running.py` (where
  it's called after `execute`).
- `sqlglot_composer/upgrades.py` (`to_8_12`), `tests/test_upgrades.py`.
- `CHANGES.md`; the 8.12 Upgrade's text in how-to 28 if it lists what 8.12 marks.
- Tests beside 8.10 ticket 03's (`run_values.json`).

## Comments
