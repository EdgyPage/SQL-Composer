# The day helpers

Type: task
Status: open
Blocked by: -
Size: M
User-facing: yes

## Question

The functions a loop's Days cell is written with (map Q1 to Q3; Toolbox 9 ticket 06 Q4,
research 03's snippets).

## Settled

Map Q2, Q3; Toolbox 9 map Q6, Q7.

## Done when

- **`earliest_partition(column, query)`**, beside `latest_partition`, the same reading of
  SHOW PARTITIONS, `__HIVE_DEFAULT_PARTITION__` passed over, the oldest value given.
- **`as_day(value)`**: a `datetime.date` from a date, a `datetime.datetime`, digits such as
  20260924 or "20260924", or text such as "2026-09-24"; anything else refused, naming the
  value and the forms it reads.
- **`today_in(zone)`**: today in a named zone, such as "America/Chicago", from `zoneinfo`
  (with `tzdata`), right across a change of clocks; an unknown zone refused, naming it; inside
  `as_of`, that day.
- **`days_between(first_day, last_day)`**: each day from the first to the last, both
  included, each read by `as_day`; empty when the first is after the last.
- **`as_of(day)`**: public, the `run_as_of` an 8.10 Seed uses, its day read by `as_day`, so
  `today()`, `today_in()` and each Run value built on them give it.
- All five exported from `sqlglot_composer`, each with a doctest; research 03's tests carried
  over (zones, a change of clocks, a date given by the scheduler, digits).

## Files

- `sqlglot_composer/run_values.py`: `earliest_partition`, `as_day`.
- `sqlglot_composer/conditions.py`: `today_in`, `days_between`, `as_of`.
- `sqlglot_composer/__init__.py`: the exports.
- `tests/test_day_helpers.py`: new.

## Comments
